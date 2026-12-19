import { nomearSegmento, type Textos } from '@/lib/textos'

export type Fatia = { segmento: string; peso: number; abrir: () => void }

/** A mudança inteira. Só ganha cor a parte que tem causa com evidência. */
export function Barra({
  textos,
  total,
  fatias,
  concluida,
}: {
  textos: Textos
  total: string
  fatias: Fatia[]
  concluida: boolean
}) {
  const explicado = fatias.reduce((soma, f) => soma + f.peso, 0)
  const resto = Math.max(0, 100 - explicado)
  const pct = (valor: number) => `${Math.round(valor)}%`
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
            {concluida ? textos.barra.resto : textos.barra.tudo} <strong>{pct(resto)}</strong>
          </li>
        )}
      </ul>
    </figure>
  )
}
