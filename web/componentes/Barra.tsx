import { formatar } from '@/lib/numeros'
import { nomearSegmento, type Textos } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'

export type Fatia = { segmento: string; peso: number; abrir: () => void }

/** A mudança inteira. Só ganha cor a parte que tem causa com evidência. */
export function Barra({
  textos,
  idioma,
  total,
  fatias,
}: {
  textos: Textos
  idioma: Idioma
  total: string
  fatias: Fatia[]
}) {
  const resto = Math.max(0, 100 - fatias.reduce((soma, f) => soma + f.peso, 0))
  const pct = (valor: number) => formatar('peso_pct', valor, idioma)
  return (
    <figure className="barra">
      <figcaption>
        {textos.barra.total}: <strong>{total}</strong>
      </figcaption>
      <div className="trilho">
        {fatias.map((fatia, i) => (
          <button
            type="button"
            key={fatia.segmento}
            className={`fatia causa-${i + 1}`}
            style={{ flexGrow: fatia.peso }}
            onClick={fatia.abrir}
            aria-label={`${nomearSegmento(textos, fatia.segmento)}: ${pct(fatia.peso)}. ${textos.relatorio.verConta}`}
          />
        ))}
        {resto > 0.5 && <span className="resto" style={{ flexGrow: resto }} />}
      </div>
      <ul className="legenda">
        {fatias.map((fatia, i) => (
          <li key={fatia.segmento}>
            <span className={`amostra causa-${i + 1}`} aria-hidden="true" />
            <span className="nome">{nomearSegmento(textos, fatia.segmento)}</span>{' '}
            <strong>{pct(fatia.peso)}</strong>
          </li>
        ))}
        {resto > 0.5 && (
          <li>
            <span className="amostra resto" aria-hidden="true" />
            {textos.barra.resto} <strong>{pct(resto)}</strong>
          </li>
        )}
      </ul>
    </figure>
  )
}
