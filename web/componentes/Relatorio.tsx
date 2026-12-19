import type { Estado } from '@/lib/estado'
import { citar, formatar, type Parte, pesoDaCausa } from '@/lib/numeros'
import { nomearSegmento, type Textos } from '@/lib/textos'
import type { Idioma, Relatorio as TipoRelatorio } from '@/lib/tipos'
import { Barra } from './Barra'
import { type Abrir, Numero } from './Numero'

const PONTO = /^[.,;:)]+/

function Citado({ textos, partes, abrir }: { textos: Textos; partes: Parte[]; abrir: Abrir }) {
  return partes.map((parte, i) => {
    const antes = partes[i - 1]
    if (typeof parte === 'string') {
      return typeof antes === 'object' ? parte.replace(PONTO, '') : parte
    }
    const seguinte = partes[i + 1]
    return (
      // A pontuação fica presa ao número, para não cair sozinha na linha de baixo.
      // biome-ignore lint/suspicious/noArrayIndexKey: o texto não muda depois de pronto
      <span key={i} className="junto">
        <Numero textos={textos} ref_={parte.ref} abrir={abrir}>
          {parte.texto}
        </Numero>
        {typeof seguinte === 'string' && seguinte.match(PONTO)?.[0]}
      </span>
    )
  })
}

export function Relatorio({
  textos,
  idioma,
  idiomaDoTexto,
  estado,
  relatorio,
  abrir,
  verTestes,
}: {
  textos: Textos
  idioma: Idioma
  idiomaDoTexto: Idioma
  estado: Estado
  relatorio: TipoRelatorio
  abrir: Abrir
  verTestes: () => void
}) {
  const t = textos.relatorio
  const citado = citar(relatorio, estado.evidencias, idiomaDoTexto)
  const desfechos: Record<string, string> = t.desfechos
  const papeis: Record<string, string> = t.papeis
  const ferramentas: Record<string, string> = textos.evidencia.ferramentas
  const descartadas = relatorio.avaliacoes.filter((a) => a.status !== 'sustentada').length
  const variacao = estado.evidencias.E1?.valores.variacao_pct
  const mostrar = (partes: Parte[]) => <Citado textos={textos} partes={partes} abrir={abrir} />
  const causas = relatorio.causas.map((causa) => {
    const alvo = relatorio.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)?.segmento
    const segmento = alvo ? `${alvo.dimensao}=${alvo.valor}` : ''
    return { ...causa, segmento, ref: pesoDaCausa(causa, segmento, estado.evidencias) }
  })
  return (
    <div className="relatorio">
      <p className={`desfecho ${relatorio.desfecho}`}>
        {desfechos[relatorio.desfecho] ?? relatorio.desfecho}
      </p>
      <h2 tabIndex={-1}>{mostrar(citado.titulo)}</h2>
      <p className="resumo">{mostrar(citado.resumo)}</p>

      {typeof variacao === 'number' && relatorio.avaliacoes.length > 0 && (
        <Barra
          textos={textos}
          idioma={idioma}
          total={formatar('variacao_pct', variacao, idioma)}
          fatias={causas.flatMap(({ segmento, peso, ref }) =>
            ref ? [{ segmento, peso: 100 * peso, abrir: () => abrir(ref) }] : [],
          )}
        />
      )}

      {causas.length > 0 && (
        <ol className="causas">
          {causas.map((causa, i) => (
            <li key={causa.hipotese_id}>
              <p className="papel">
                <span className={`amostra causa-${i + 1}`} aria-hidden="true" />
                {papeis[causa.papel]}
              </p>
              <h3>
                {nomearSegmento(textos, causa.segmento)}{' '}
                {causa.ref && (
                  <Numero textos={textos} ref_={causa.ref} abrir={abrir}>
                    {formatar('peso_pct', 100 * causa.peso, idioma)}
                  </Numero>
                )}
              </h3>
              <p>{mostrar(citado.explicacoes[causa.hipotese_id] ?? [])}</p>
            </li>
          ))}
        </ol>
      )}

      {descartadas > 0 && (
        <p>
          {descartadas} {descartadas === 1 ? t.descartadas.um : t.descartadas.varios}.{' '}
          <button type="button" className="ligacao" onClick={verTestes}>
            {t.verTestes}
          </button>
        </p>
      )}

      {citado.passos.length > 0 && (
        <section>
          <h3>{t.passos}</h3>
          <ul className="proximos">
            {citado.passos.map((passo, i) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: a lista não muda depois de pronta
              <li key={i}>{mostrar(passo)}</li>
            ))}
          </ul>
        </section>
      )}

      {causas.length > 0 && <p className="nota">{t.limite}</p>}

      {Object.keys(estado.evidencias).length > 0 && (
        <details>
          <summary>
            {t.todas} ({Object.keys(estado.evidencias).length})
          </summary>
          <ul className="analises">
            {Object.values(estado.evidencias).map((e) => (
              <li key={e.id}>
                <button
                  type="button"
                  className="ligacao"
                  onClick={() => abrir({ evidencia: e.id, chave: '' })}
                >
                  {ferramentas[e.ferramenta] ?? e.ferramenta}
                </button>{' '}
                <code>{e.id}</code>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
