import type { Medida } from '@/lib/medidas'
import { formatar } from '@/lib/numeros'
import type { Textos } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'
import type { Abrir } from './Numero'

/** Barras horizontais de variação. A linha inteira abre a conta. */
export function Barras({
  textos,
  idioma,
  titulo,
  medidas,
  maximo,
  cores = {},
  abrir,
}: {
  textos: Textos
  idioma: Idioma
  titulo?: string
  medidas: (Medida & { rotulo: string; escrito?: string })[]
  maximo: number
  cores?: Record<string, number | string>
  abrir: Abrir
}) {
  return (
    <div className="barras">
      {titulo && <h3>{titulo}</h3>}
      <ul>
        {medidas.map((m) => (
          <li key={m.ref.chave}>
            <button type="button" onClick={() => abrir(m.ref)}>
              <span className="rotulo">{m.rotulo}</span>
              <span className="pista-da-barra" aria-hidden="true">
                <span
                  className={`medida causa-${cores[m.nome] ?? 0} ${m.valor > 0 && !m.escrito ? 'subiu' : ''}`}
                  style={{ width: `${Math.max(1, (100 * Math.abs(m.valor)) / maximo)}%` }}
                />
              </span>
              <span className="valor">
                {m.escrito ?? formatar('variacao_pct', m.valor, idioma)}
              </span>
              <span className="so-leitor">. {textos.relatorio.verConta}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}
