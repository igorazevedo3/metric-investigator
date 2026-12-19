'use client'

import type { Idioma } from '@/lib/tipos'

/** Leva junto o endereço da investigação aberta, para ninguém perder a execução do dia. */
export function TrocaIdioma({ destino, texto }: { destino: Idioma; texto: string }) {
  return (
    <a
      href={`/${destino}`}
      hrefLang={destino}
      lang={destino === 'pt' ? 'pt-BR' : 'en'}
      onClick={(evento) => {
        evento.currentTarget.search = window.location.search
      }}
    >
      {texto}
    </a>
  )
}
