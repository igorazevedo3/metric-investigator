'use client'

import type { Idioma } from '@/lib/tipos'

/** Leva junto o endereço da conversa aberta, para ninguém perder o ponto em que estava. */
export function TrocaIdioma({
  destino,
  texto,
  nome,
  caminho = '',
}: {
  destino: Idioma
  texto: string
  nome: string
  caminho?: string
}) {
  return (
    <a
      className="idioma"
      href={`/${destino}${caminho}`}
      hrefLang={destino}
      lang={destino === 'pt' ? 'pt-BR' : 'en'}
      aria-label={nome}
      onClick={(evento) => {
        evento.currentTarget.search = window.location.search
      }}
    >
      {texto}
    </a>
  )
}
