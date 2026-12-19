import type { Estado } from '@/lib/estado'
import { coresDasCausas, prova } from '@/lib/medidas'
import { formatar } from '@/lib/numeros'
import { nomear, nomearSegmento, type Textos } from '@/lib/textos'
import type { Avaliacao, Hipotese, Idioma } from '@/lib/tipos'
import { Barras } from './Barras'
import type { Abrir } from './Numero'

export function Testes({
  textos,
  idioma,
  estado,
  abrir,
}: {
  textos: Textos
  idioma: Idioma
  estado: Estado
  abrir: Abrir
}) {
  const t = textos.testes
  const motivos: Record<string, string> = textos.relatorio.motivos
  const cores = coresDasCausas(estado.relatorio)
  const emTeste = new Set(estado.passos.flatMap((p) => p.hipoteses))
  const avaliadas = new Map(estado.relatorio?.avaliacoes.map((a) => [a.hipotese_id, a]))
  const lista: { hipotese: Hipotese; avaliacao?: Avaliacao }[] = estado.hipoteses
    .filter((h) => (estado.relatorio ? avaliadas.has(h.id) : emTeste.has(h.id)))
    .map((hipotese) => ({ hipotese, avaliacao: avaliadas.get(hipotese.id) }))
  const provas = lista.map(({ avaliacao }) => avaliacao && prova(avaliacao, estado.evidencias))
  const maximo = Math.max(
    1,
    ...provas.flatMap((p) => (p ? [Math.abs(p.dentro.valor), Math.abs(p.fora.valor)] : [])),
  )

  return (
    <ul className="testes">
      {lista.map(({ hipotese, avaliacao }, i) => {
        const p = provas[i]
        const sustentada = avaliacao?.status === 'sustentada'
        const testada = Object.keys(estado.evidencias).some((id) =>
          id.startsWith(`${hipotese.id}E`),
        )
        const origem = t.origens[hipotese.origem]
        return (
          <li key={hipotese.id}>
            <p className="selos">
              {avaliacao ? (
                <span className={sustentada ? 'selo sim' : 'selo nao'}>
                  {sustentada ? t.sustentada : t.descartada}
                </span>
              ) : (
                <span className={testada ? 'selo' : 'selo trabalhando'}>
                  {testada ? t.testada : t.testando}
                </span>
              )}
              {origem && <span className="origem">{origem}</span>}
            </p>
            <h3>
              {hipotese.origem === 'descoberta' && avaliacao?.segmento
                ? `${nomear(textos, avaliacao.segmento.dimensao)}: ${nomear(textos, avaliacao.segmento.valor)}`
                : hipotese.descricao}
            </h3>
            {avaliacao && !sustentada && (
              <p className="motivo">{motivos[avaliacao.motivo] ?? avaliacao.motivo}</p>
            )}
            {p && (
              <Barras
                textos={textos}
                idioma={idioma}
                medidas={[
                  { ...p.dentro, rotulo: nomear(textos, p.dentro.nome) },
                  { ...p.fora, nome: '', rotulo: t.fora },
                ]}
                maximo={maximo}
                cores={cores}
                abrir={abrir}
              />
            )}
            {avaliacao && (
              <p className="nota">
                {avaliacao.peso_pct !== null &&
                  (sustentada || avaliacao.motivo === 'peso_baixo') &&
                  `${t.peso}: ${formatar('peso_pct', avaliacao.peso_pct, idioma)}. `}
                {p &&
                  p.excluindo.length > 0 &&
                  `${t.semContar} ${p.excluindo.map((e) => nomearSegmento(textos, e)).join(', ')}.`}
              </p>
            )}
          </li>
        )
      })}
    </ul>
  )
}
