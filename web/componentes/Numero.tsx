import type { ReactNode } from 'react'
import type { Referencia } from '@/lib/numeros'
import type { Textos } from '@/lib/textos'

export type Abrir = (ref: Referencia) => void

/** Todo número da tela é um botão que abre a conta que o gerou. */
export function Numero({
  textos,
  children,
  ref_,
  abrir,
}: {
  textos: Textos
  children: ReactNode
  ref_: Referencia
  abrir: Abrir
}) {
  return (
    <button type="button" className="citacao" onClick={() => abrir(ref_)}>
      {children}
      <span className="so-leitor">. {textos.relatorio.verConta}</span>
    </button>
  )
}
