import type { Gravacao, Idioma } from './tipos.ts'

// O import sob demanda evita baixar as seis gravações para ver uma.
const ARQUIVOS: Record<string, Record<Idioma, () => Promise<{ default: unknown }>>> = {
  'checkout-mobile': {
    pt: () => import('../gravacoes/checkout-mobile.pt.json'),
    en: () => import('../gravacoes/checkout-mobile.en.json'),
  },
  'duas-causas': {
    pt: () => import('../gravacoes/duas-causas.pt.json'),
    en: () => import('../gravacoes/duas-causas.en.json'),
  },
  'queda-geral': {
    pt: () => import('../gravacoes/queda-geral.pt.json'),
    en: () => import('../gravacoes/queda-geral.en.json'),
  },
}

/** A variação de cada exemplo, conferida contra as gravações por teste. */
export const EXEMPLOS = [
  { id: 'checkout-mobile', variacao_pct: -18.6 },
  { id: 'duas-causas', variacao_pct: -19.1 },
  { id: 'queda-geral', variacao_pct: -12.2 },
] as const
export type IdExemplo = (typeof EXEMPLOS)[number]['id']

export const ehExemplo = (id: string | null): id is IdExemplo =>
  EXEMPLOS.some((exemplo) => exemplo.id === id)

export async function abrirGravacao(id: IdExemplo, idioma: Idioma): Promise<Gravacao> {
  const arquivo = await ARQUIVOS[id]?.[idioma]()
  return arquivo?.default as Gravacao
}

const MAIOR_ESPERA_MS = 700

/** Mantém o ritmo da execução real, com as esperas longas encurtadas. */
export function espera(anterior: number, atual: number): number {
  return Math.min(MAIOR_ESPERA_MS, Math.max(0, atual - anterior) / 3)
}
