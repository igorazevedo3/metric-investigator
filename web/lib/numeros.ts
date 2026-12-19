// Formata valores e encontra, no texto pronto, de qual evidência veio cada número.
import type { Causa, Evidencia, Idioma, Relatorio, Valor } from './tipos.ts'

const LOCAL = { pt: 'pt-BR', en: 'en-US' } as const
const DATA = /^\d{4}-\d{2}-\d{2}$/

function data(iso: string, idioma: Idioma): string {
  const dia = new Date(`${iso}T00:00:00Z`)
  return idioma === 'pt'
    ? dia.toLocaleDateString('pt-BR', { timeZone: 'UTC' })
    : dia.toLocaleDateString('en-US', {
        timeZone: 'UTC',
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
}

/** O mesmo resultado de `formatar`, em api/investigador/agente/texto.py. */
export function formatar(chave: string, valor: Valor, idioma: Idioma): string {
  if (typeof valor === 'string') {
    if (DATA.test(valor)) return data(valor, idioma)
    return valor.includes('=') ? valor.slice(valor.indexOf('=') + 1) : valor
  }
  const pct = chave.endsWith('_pct')
  const pp = chave.endsWith('_pp')
  const casas = pct ? 1 : pp ? 2 : 0
  const numero = valor.toLocaleString(LOCAL[idioma], {
    minimumFractionDigits: casas,
    maximumFractionDigits: casas,
  })
  const sufixo = pct ? '%' : pp ? (idioma === 'pt' ? ' p.p.' : ' pp') : ''
  return numero.replace('-', '−') + sufixo
}

export function dolares(valor: number, idioma: Idioma): string {
  const numero = valor.toLocaleString(LOCAL[idioma], {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  })
  return idioma === 'pt' ? `US$\u00a0${numero}` : `US$${numero}`
}

export function periodo(texto: string, idioma: Idioma): string {
  const [inicio = '', fim = ''] = texto.split('..')
  return `${data(inicio, idioma)} ${idioma === 'pt' ? 'a' : 'to'} ${data(fim, idioma)}`
}

export type Referencia = { evidencia: string; chave: string }
export type Parte = string | { texto: string; ref: Referencia }

/** Troca cada {nome} do modelo por um texto ou por um número que abre a conta. */
export function preencher(modelo: string, valores: Record<string, Parte>): Parte[] {
  return modelo
    .split(/\{(\w+)\}/)
    .map((parte, i) => (i % 2 ? (valores[parte] ?? '') : parte))
    .filter((parte) => parte !== '')
}

export type Citado = {
  titulo: Parte[]
  resumo: Parte[]
  explicacoes: Record<string, Parte[]>
  passos: Parte[][]
}

/**
 * As referências chegam na ordem em que aparecem no relatório inteiro.
 * Percorrer os textos nessa mesma ordem diz qual evidência gerou cada número.
 */
export function citar(
  relatorio: Relatorio,
  evidencias: Record<string, Evidencia>,
  idioma: Idioma,
): Citado {
  const fila = relatorio.referencias.map((bruta) => {
    const ponto = bruta.indexOf('.')
    return { evidencia: bruta.slice(0, ponto), chave: bruta.slice(ponto + 1) }
  })
  const partir = (texto: string): Parte[] => {
    const partes: Parte[] = []
    let resto = texto
    while (fila[0]) {
      const ref = fila[0]
      const valor = evidencias[ref.evidencia]?.valores[ref.chave]
      const escrito = valor === undefined ? '' : formatar(ref.chave, valor, idioma)
      const onde = escrito ? resto.indexOf(escrito) : -1
      if (onde < 0) break
      if (onde > 0) partes.push(resto.slice(0, onde))
      partes.push({ texto: escrito, ref })
      resto = resto.slice(onde + escrito.length)
      fila.shift()
    }
    return resto ? [...partes, resto] : partes
  }
  return {
    titulo: partir(relatorio.titulo),
    resumo: partir(relatorio.resumo),
    explicacoes: Object.fromEntries(
      Object.entries(relatorio.explicacoes).map(([id, texto]) => [id, partir(texto)]),
    ),
    passos: relatorio.proximos_passos.map(partir),
  }
}

/** Onde está o peso de uma causa na conta que a mediu. */
export function pesoDaCausa(
  causa: Causa,
  segmento: string,
  evidencias: Record<string, Evidencia>,
): Referencia | null {
  for (const id of causa.evidencias) {
    const conta = evidencias[id]
    if (conta?.ferramenta !== 'medir_contribuicao') continue
    const achado = Object.entries(conta.valores).find(
      ([chave, valor]) => chave.endsWith('.segmento') && valor === segmento,
    )
    if (achado) return { evidencia: id, chave: achado[0].replace('.segmento', '.peso_pct') }
  }
  return null
}
