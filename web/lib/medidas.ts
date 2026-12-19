// Tira das evidências o que os gráficos mostram. Nenhuma conta é refeita aqui.
import type { Referencia } from './numeros.ts'
import type { Avaliacao, Evidencia, Relatorio } from './tipos.ts'

export type Medida = { nome: string; valor: number; ref: Referencia }

const FIM = '.variacao_pct'

/** A variação de cada item de uma evidência: segmentos ou etapas do funil. */
export function variacoes(evidencia: Evidencia): Medida[] {
  return Object.entries(evidencia.valores).flatMap(([chave, valor]) =>
    chave.endsWith(FIM) && typeof valor === 'number'
      ? [{ nome: chave.slice(0, -FIM.length), valor, ref: { evidencia: evidencia.id, chave } }]
      : [],
  )
}

/** A visão geral é a primeira medição, feita antes das hipóteses. Os códigos dela são E1, E2... */
export function visaoGeral(evidencias: Record<string, Evidencia>) {
  const gerais = Object.values(evidencias).filter((e) => /^E\d+$/.test(e.id))
  return {
    comparacao: gerais.find((e) => e.ferramenta === 'comparar_periodos'),
    funil: gerais.find((e) => e.ferramenta === 'analisar_funil'),
    eventos: gerais.find((e) => e.ferramenta === 'listar_eventos'),
    dimensoes: gerais.filter((e) => e.ferramenta === 'decompor_dimensao'),
  }
}

/** Os segmentos que mais mudaram, de todas as dimensões, na direção da mudança total. */
export function maiores(evidencias: Record<string, Evidencia>, quantos: number): Medida[] {
  const { comparacao, dimensoes } = visaoGeral(evidencias)
  const sentido = Number(comparacao?.valores.variacao_pct) < 0 ? -1 : 1
  return dimensoes
    .flatMap(variacoes)
    .sort((a, b) => sentido * (b.valor - a.valor))
    .slice(0, quantos)
}

export type Ocorrencia = { data: string; tipo: string; descricao: string; ref: Referencia }
export function ocorrencias(evidencia: Evidencia): Ocorrencia[] {
  const { valores, id } = evidencia
  return Object.keys(valores).flatMap((chave) =>
    chave.endsWith('.data')
      ? [
          {
            data: String(valores[chave]),
            tipo: String(valores[chave.replace('.data', '.tipo')]),
            descricao: String(valores[chave.replace('.data', '.descricao')]),
            ref: { evidencia: id, chave: chave.replace('.data', '.descricao') },
          },
        ]
      : [],
  )
}

export type Prova = { dentro: Medida; fora: Medida; excluindo: string[] }

/** Dentro e fora do segmento, na última comparação feita: é ela que decide. */
export function prova(avaliacao: Avaliacao, evidencias: Record<string, Evidencia>): Prova | null {
  const nome = avaliacao.segmento?.valor
  if (!nome) return null
  // Quem caiu por peso baixo não chegou a ser comparada de novo: vale a visão geral.
  const feitas = [...avaliacao.evidencias].reverse().map((id) => evidencias[id])
  for (const evidencia of [...feitas, ...visaoGeral(evidencias).dimensoes]) {
    if (evidencia?.ferramenta !== 'decompor_dimensao') continue
    const { id } = evidencia
    const [dentro, fora] = ['variacao_pct', 'variacao_fora_pct'].map((fim) => {
      const chave = `${nome}.${fim}`
      const valor = evidencia.valores[chave]
      return typeof valor === 'number' ? { nome, valor, ref: { evidencia: id, chave } } : null
    })
    if (!dentro || !fora) continue
    const excluindo = evidencia.parametros.excluindo
    return { dentro, fora, excluindo: Array.isArray(excluindo) ? excluindo : [] }
  }
  return null
}

/** A cor acompanha a causa em todas as etapas: 1 para a principal, 2 para a seguinte. */
export function coresDasCausas(relatorio: Relatorio | null): Record<string, number> {
  return Object.fromEntries(
    (relatorio?.causas ?? []).flatMap((causa, i) => {
      const alvo = relatorio?.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)
      return alvo?.segmento ? [[alvo.segmento.valor, i + 1]] : []
    }),
  )
}
