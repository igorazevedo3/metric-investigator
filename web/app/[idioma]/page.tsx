import type { Metadata } from 'next'
import { Apresentacao } from '@/componentes/Apresentacao'
import { abrirGravacao, EXEMPLOS } from '@/lib/gravacoes'
import { TEXTOS_LP } from '@/lib/textos-lp'
import type { Idioma } from '@/lib/tipos'
import '../lp.css'

type Props = { params: Promise<{ idioma: string }> }

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { meta } = TEXTOS_LP[(await params).idioma as Idioma]
  return { title: meta.titulo, description: meta.descricao }
}

export default async function Pagina({ params }: Props) {
  const idioma = (await params).idioma as Idioma
  return <Apresentacao idioma={idioma} gravacao={await abrirGravacao(EXEMPLOS[0].id, idioma)} />
}
