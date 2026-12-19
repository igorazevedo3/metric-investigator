import type { ReactNode } from 'react'
import type { Parte, Referencia } from '@/lib/numeros'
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

const PONTO = /^[.,;:)]+/

/** Um texto com os números clicáveis no lugar. */
export function Citado({
  textos,
  partes,
  abrir,
}: {
  textos: Textos
  partes: Parte[]
  abrir: Abrir
}) {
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
