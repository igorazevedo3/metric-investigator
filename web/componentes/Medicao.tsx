import type { Estado } from '@/lib/estado'
import { coresDasCausas, ocorrencias, variacoes, visaoGeral } from '@/lib/medidas'
import { formatar } from '@/lib/numeros'
import { nomear, type Textos } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'
import { Barras } from './Barras'
import { type Abrir, Numero } from './Numero'

export function Medicao({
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
  const t = textos.medida
  const { comparacao, funil, eventos, dimensoes } = visaoGeral(estado.evidencias)
  if (!comparacao) return null
  const cores = coresDasCausas(estado.relatorio)
  const nomeadas = (evidencia: (typeof dimensoes)[number]) =>
    variacoes(evidencia).map((m) => ({ ...m, rotulo: nomear(textos, m.nome) }))
  const grupos = [
    ...dimensoes.map((d) => ({
      id: d.id,
      titulo: nomear(textos, String(d.parametros.dimensao)),
      medidas: nomeadas(d),
    })),
    ...(funil ? [{ id: funil.id, titulo: t.funil, medidas: nomeadas(funil) }] : []),
  ]
  const maximo = Math.max(1, ...grupos.flatMap((g) => g.medidas.map((m) => Math.abs(m.valor))))
  const destaque = [
    [t.antes, 'valor_base_pct'],
    [t.depois, 'valor_atual_pct'],
    [t.variacao, 'variacao_pct'],
    [t.normal, 'variacao_normal_max_pct'],
  ] as const
  const lista = eventos ? ocorrencias(eventos) : []
  return (
    <>
      <dl className="destaques">
        {destaque.map(([rotulo, chave]) => {
          const valor = comparacao.valores[chave]
          return valor === undefined ? null : (
            <div key={chave}>
              <dt>{rotulo}</dt>
              <dd>
                <Numero textos={textos} ref_={{ evidencia: comparacao.id, chave }} abrir={abrir}>
                  {formatar(chave, valor, idioma)}
                </Numero>
              </dd>
            </div>
          )
        })}
      </dl>
      {grupos.length > 0 && (
        <div className="grade">
          {grupos.map((g) => (
            <Barras
              key={g.id}
              textos={textos}
              idioma={idioma}
              titulo={g.titulo}
              medidas={g.medidas}
              maximo={maximo}
              cores={cores}
              abrir={abrir}
            />
          ))}
          {lista.length > 0 && (
            <div className="ocorrencias">
              <h3>{t.eventos}</h3>
              <ul>
                {lista.map((o) => (
                  <li key={o.ref.chave}>
                    <time dateTime={o.data}>{formatar('data', o.data, idioma)}</time> {o.descricao}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </>
  )
}
