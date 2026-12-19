import type { Estado } from '@/lib/estado'
import { citar, formatar, type Parte, pesoDaCausa, type Referencia } from '@/lib/numeros'
import { nomear, nomearSegmento, type Textos } from '@/lib/textos'
import type { Idioma, Relatorio as TipoRelatorio } from '@/lib/tipos'

type Abrir = (ref: Referencia) => void
const PONTO = /^[.,;:)]+/

function Citado({ partes, abrir, rotulo }: { partes: Parte[]; abrir: Abrir; rotulo: string }) {
  return partes.map((parte, i) => {
    const antes = partes[i - 1]
    if (typeof parte === 'string')
      return typeof antes === 'object' ? parte.replace(PONTO, '') : parte
    const seguinte = partes[i + 1]
    return (
      // A pontuação fica presa ao número, para não cair sozinha na linha de baixo.
      // biome-ignore lint/suspicious/noArrayIndexKey: o texto não muda depois de pronto
      <span key={i} className="junto">
        <button
          type="button"
          className="citacao"
          aria-label={`${parte.texto}. ${rotulo}`}
          onClick={() => abrir(parte.ref)}
        >
          {parte.texto}
        </button>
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
  segundos,
  abrir,
}: {
  textos: Textos
  idioma: Idioma
  idiomaDoTexto: Idioma
  estado: Estado
  relatorio: TipoRelatorio
  segundos: number | null
  abrir: Abrir
}) {
  const t = textos.relatorio
  const citado = citar(relatorio, estado.evidencias, idiomaDoTexto)
  // As descobertas pelo agente não têm frase própria: o nome é o segmento.
  const descricoes = Object.fromEntries(
    estado.hipoteses.map((h) => [
      h.id,
      h.origem === 'descoberta' ? nomear(textos, h.segmento ?? h.descricao) : h.descricao,
    ]),
  )
  const avaliacoes = Object.fromEntries(relatorio.avaliacoes.map((a) => [a.hipotese_id, a]))
  const descartadas = relatorio.avaliacoes.filter((a) => a.status !== 'sustentada')
  const desfechos: Record<string, string> = t.desfechos
  const papeis: Record<string, string> = t.papeis
  const motivos: Record<string, string> = t.motivos
  const ferramentas: Record<string, string> = textos.evidencia.ferramentas
  const mostrar = (partes: Parte[]) => <Citado partes={partes} abrir={abrir} rotulo={t.verConta} />
  const { uso } = estado
  return (
    <div className="relatorio">
      <p className={`desfecho ${relatorio.desfecho}`}>
        {desfechos[relatorio.desfecho] ?? relatorio.desfecho}
      </p>
      <h3 tabIndex={-1}>{mostrar(citado.titulo)}</h3>
      <p className="resumo">{mostrar(citado.resumo)}</p>

      {relatorio.causas.length > 0 && (
        <section>
          <h4>{t.causas}</h4>
          <ol className="causas">
            {relatorio.causas.map((causa, i) => {
              const alvo = avaliacoes[causa.hipotese_id]?.segmento
              const segmento = alvo ? `${alvo.dimensao}=${alvo.valor}` : ''
              const peso = pesoDaCausa(causa, segmento, estado.evidencias)
              return (
                <li key={causa.hipotese_id}>
                  <p className="papel">
                    <span className={`amostra causa-${i + 1}`} aria-hidden="true" />
                    {papeis[causa.papel]}
                  </p>
                  <h5>
                    {nomearSegmento(textos, segmento)}{' '}
                    {peso &&
                      mostrar([
                        { texto: formatar('peso_pct', 100 * causa.peso, idioma), ref: peso },
                      ])}
                  </h5>
                  <p>{mostrar(citado.explicacoes[causa.hipotese_id] ?? [])}</p>
                </li>
              )
            })}
          </ol>
        </section>
      )}

      {descartadas.length > 0 && (
        <section>
          <h4>{t.descartadas}</h4>
          <ul className="descartadas">
            {descartadas.map((a) => {
              // A última análise é a que decidiu o descarte.
              const prova = a.evidencias.at(-1)
              const chave = a.segmento ? `${a.segmento.valor}.variacao_fora_pct` : ''
              return (
                <li key={a.hipotese_id}>
                  <p className="hipotese">{descricoes[a.hipotese_id]}</p>
                  <p className="motivo">
                    {motivos[a.motivo] ?? a.motivo}{' '}
                    {prova && (
                      <button
                        type="button"
                        className="ligacao"
                        onClick={() => abrir({ evidencia: prova, chave })}
                      >
                        {t.verConta}
                        <span className="so-leitor">: {descricoes[a.hipotese_id]}</span>
                      </button>
                    )}
                  </p>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      {citado.passos.length > 0 && (
        <section>
          <h4>{t.passos}</h4>
          <ul className="proximos">
            {citado.passos.map((passo, i) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: a lista não muda depois de pronta
              <li key={i}>{mostrar(passo)}</li>
            ))}
          </ul>
        </section>
      )}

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

      {relatorio.causas.length > 0 && <p className="limite">{t.limite}</p>}
      <p className="uso">
        {uso.chamadas} {t.uso.chamadas},{' '}
        {formatar('', uso.tokens_entrada + uso.tokens_saida, idioma)} {t.uso.tokens}, US${'\u00a0'}
        {uso.custo_usd.toLocaleString(idioma === 'pt' ? 'pt-BR' : 'en-US', {
          minimumFractionDigits: 4,
          maximumFractionDigits: 4,
        })}
        {segundos !== null && `, ${Math.round(segundos)} ${t.uso.segundos}`}
      </p>
    </div>
  )
}
