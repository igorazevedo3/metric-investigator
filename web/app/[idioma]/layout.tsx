import type { Metadata } from 'next'
import { Inter, Montserrat } from 'next/font/google'
import type { ReactNode } from 'react'
import { TEXTOS } from '@/lib/textos'
import { IDIOMAS, type Idioma } from '@/lib/tipos'
import '../estilos.css'

const inter = Inter({ subsets: ['latin'], variable: '--fonte-texto' })
const montserrat = Montserrat({ subsets: ['latin'], variable: '--fonte-titulo' })

type Props = { children: ReactNode; params: Promise<{ idioma: string }> }

export const dynamicParams = false
export function generateStaticParams() {
  return IDIOMAS.map((idioma) => ({ idioma }))
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { meta } = TEXTOS[(await params).idioma as Idioma]
  return {
    title: meta.titulo,
    description: meta.descricao,
    alternates: { languages: { 'pt-BR': '/pt', en: '/en' } },
  }
}

export default async function Layout({ children, params }: Props) {
  const idioma = (await params).idioma as Idioma
  return (
    <html
      lang={idioma === 'pt' ? 'pt-BR' : 'en'}
      className={`${inter.variable} ${montserrat.variable}`}
    >
      <body>{children}</body>
    </html>
  )
}
