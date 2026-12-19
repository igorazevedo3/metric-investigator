import { coresDasCausas, prova } from '@/lib/medidas'
import { nomear, nomearGrupo, nomearSegmento, type Textos } from '@/lib/textos'
import type { Avaliacao } from '@/lib/tipos'
import { Barras } from './Barras'
import type { Contexto } from './Respostas'

function resumir(textos: Textos, avaliacoes: Avaliacao[]): string {
  const t = textos.testes
  const sim = avaliacoes.filter((a) => a.status === 'sustentada').length
  const nao = avaliacoes.length - sim
  const contar = (modelo: string, n: number) => {
    const frase = modelo.replace('{n}', textos.quantas[n] ?? String(n))
    return frase.charAt(0).toUpperCase() + frase.slice(1)
  }
  if (!sim) return t.nenhuma
  const partes = [sim === 1 ? t.umaSustentada : contar(t.sustentadas, sim)]
  if (nao) partes.push(nao === 1 ? t.umaDescartada : contar(t.descartadas, nao))
  return partes.join(' ')
}

export function Testes({ textos, idioma, estado, historia, abrir }: Contexto) {
  const t = textos.testes
  const motivos: Record<string, string> = textos.relatorio.motivos
  const avaliacoes = estado.relatorio?.avaliacoes ?? []
  const cores = coresDasCausas(estado.relatorio)
  // As sustentadas primeiro, da maior para a menor: a mesma ordem da resposta.
  const lista = [...avaliacoes]
    .sort((a, b) => {
      const sim = Number(b.status === 'sustentada') - Number(a.status === 'sustentada')
      return sim || (a.status === 'sustentada' ? (b.peso_pct ?? 0) - (a.peso_pct ?? 0) : 0)
    })
    .map((avaliacao) => ({
      avaliacao,
      hipotese: estado.hipoteses.find((h) => h.id === avaliacao.hipotese_id),
      p: prova(avaliacao, estado.evidencias),
    }))
  const maximo = Math.max(
    1,
    ...lista.flatMap(({ p }) => (p ? [Math.abs(p.dentro.valor), Math.abs(p.fora.valor)] : [])),
  )

  return (
    <>
      <h2 tabIndex={-1}>{resumir(textos, avaliacoes)}</h2>
      <p>{t.texto}</p>
      <ul className="testes">
        {lista.map(({ avaliacao, hipotese, p }) => {
          const alvo = avaliacao.segmento
          const segmento = alvo ? `${alvo.dimensao}=${alvo.valor}` : ''
          const sustentada = avaliacao.status === 'sustentada'
          const origem = t.origens[hipotese?.origem ?? '']
          const nome =
            historia?.suspeitas[segmento]?.nome ??
            (hipotese?.origem === 'descoberta' && alvo
              ? `${nomear(textos, alvo.dimensao)}: ${nomear(textos, alvo.valor)}`
              : hipotese?.descricao)
          const porque = sustentada ? historia?.causas[segmento]?.porque : undefined
          const semContar = p?.excluindo.map((e) => nomearSegmento(textos, e)).join(', ')
          return (
            <li key={avaliacao.hipotese_id}>
              <div>
                <h3>{nome}</h3>
                <span className={sustentada ? 'selo sim' : 'selo'}>
                  {sustentada ? t.sustentada : t.descartada}
                </span>
              </div>
              {origem && <p className="nota">{origem}</p>}
              {p && alvo && (
                <Barras
                  textos={textos}
                  idioma={idioma}
                  medidas={[
                    { ...p.dentro, rotulo: nomearGrupo(textos, p.dentro.nome) },
                    { ...p.fora, nome: '', rotulo: t.outros[alvo.dimensao] ?? t.fora },
                  ]}
                  maximo={maximo}
                  cores={cores}
                  abrir={abrir}
                />
              )}
              <p className="nota">
                {porque ?? motivos[avaliacao.motivo] ?? avaliacao.motivo}
                {!porque && semContar && ` ${t.semContar} ${semContar}.`}
              </p>
            </li>
          )
        })}
      </ul>
    </>
  )
}
