// Espelha os contratos da API, em api/investigador/contratos.py.
export type Idioma = 'pt' | 'en'
export const IDIOMAS: Idioma[] = ['pt', 'en']

export type Valor = string | number
export type Evidencia = {
  id: string
  ferramenta: string
  parametros: Record<string, string | string[]>
  valores: Record<string, Valor>
}
export type Hipotese = {
  id: string
  descricao: string
  dimensao: string | null
  segmento: string | null
  origem: string
}
export type Causa = { hipotese_id: string; papel: string; peso: number; evidencias: string[] }
export type Avaliacao = {
  hipotese_id: string
  status: string
  motivo: string
  segmento: { dimensao: string; valor: string } | null
  etapa_funil: string | null
  peso_pct: number | null
  evidencias: string[]
}
export type Relatorio = {
  desfecho: string
  titulo: string
  resumo: string
  causas: Causa[]
  explicacoes: Record<string, string>
  avaliacoes: Avaliacao[]
  proximos_passos: string[]
  referencias: string[]
}
export type Uso = {
  chamadas: number
  tokens_entrada: number
  tokens_saida: number
  custo_usd: number
}
export type Evento =
  | { tipo: 'etapa'; dados: { nome: string; id?: string; hipotese?: string } }
  | { tipo: 'hipoteses'; dados: { hipoteses: Hipotese[] } }
  | { tipo: 'evidencia'; dados: Evidencia }
  | { tipo: 'relatorio'; dados: Relatorio }
  | { tipo: 'custo'; dados: Uso }
  | { tipo: 'erro'; dados: Recusa }
export type Recusa = { codigo: string; mensagem: Record<Idioma, string> }
export type EventoGravado = Evento & { ms: number }
export type Gravacao = {
  cenario: string
  idioma: Idioma
  pergunta: string
  modelo: string
  gravado_em: string
  antes: EventoGravado[]
  depois: EventoGravado[]
}
export type HipoteseRevisada = { id?: string; descricao: string }
export type Tela = {
  id: string
  cenario: string
  situacao: 'aguardando' | 'executando' | 'concluida'
  pergunta: string | null
  idioma: Idioma
  hipoteses: Hipotese[]
  evidencias: Evidencia[]
  relatorio: Relatorio | null
  uso: Uso | null
  chave_propria: boolean
}
