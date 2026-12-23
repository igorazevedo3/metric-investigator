import type { Metadata } from 'next'
import { Conversa } from '@/componentes/Conversa'
import { abrirGravacao, EXEMPLOS } from '@/lib/gravacoes'
import { TEXTOS } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'

export const metadata: Metadata = {
  alternates: { languages: { 'pt-BR': '/pt/demo', en: '/en/demo' } },
}

export default async function Pagina({ params }: { params: Promise<{ idioma: string }> }) {
  const idioma = (await params).idioma as Idioma
  return (
    <>
      <a className="pular" href="#conversa">
        {TEXTOS[idioma].topo.pular}
      </a>
      <Conversa idioma={idioma} primeira={await abrirGravacao(EXEMPLOS[0].id, idioma)} />
    </>
  )
}
