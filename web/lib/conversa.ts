// As mensagens da conversa. O grafo tem mais passos, e os testes podem repetir.
import type { Estado } from './estado.ts'
import { visaoGeral } from './medidas.ts'

export const TURNOS = ['medida', 'onde', 'suspeitas', 'testes', 'resposta', 'construcao'] as const
export type Turno = (typeof TURNOS)[number]

const DO_PASSO: Record<string, Turno> = {
  interpretar: 'medida',
  medir_variacao: 'medida',
  propor_hipoteses: 'suspeitas',
  redigir: 'resposta',
  verificar: 'resposta',
}
export const turnoDoPasso = (nome: string): Turno => DO_PASSO[nome] ?? 'testes'

/** Se já há o que mostrar nesta mensagem. Ao vivo, a pessoa pode chegar antes do agente. */
export function pronto(estado: Estado, turno: Turno): boolean {
  switch (turno) {
    case 'medida':
      return estado.evidencias.E1 !== undefined
    case 'onde':
      return visaoGeral(estado.evidencias).dimensoes.length > 0
    case 'suspeitas':
      return estado.hipoteses.length > 0
    case 'testes':
      return (estado.relatorio?.avaliacoes.length ?? 0) > 0
    case 'resposta':
      return estado.relatorio !== null
    case 'construcao':
      return estado.relatorio !== null
  }
}

/** Uma investigação que termina antes, ou para no meio, pula as mensagens que não aconteceram. */
export function turnos(estado: Estado): Turno[] {
  const acabou = estado.fase === 'concluida' || estado.fase === 'falhou'
  return acabou ? TURNOS.filter((turno) => pronto(estado, turno)) : [...TURNOS]
}

/** Em que mensagem a conversa está, para quem chega no meio dela. */
export function pontoAtual(estado: Estado): number {
  const lista = turnos(estado)
  if (estado.relatorio) return lista.indexOf('resposta') + 1
  if (estado.fase === 'falhou') return lista.length
  const testando = estado.passos.some((passo) => passo.hipoteses.length > 0)
  if (testando) return lista.indexOf('testes') + 1
  return estado.fase === 'aguardando' ? lista.indexOf('suspeitas') + 1 : 1
}

export type Registro = {
  /** Segundos gastos. Uma tela restaurada não tem os passos, então não tem tempo nem custo. */
  segundos: number | null
  chamadas: number
  custo_usd: number
  /** Análises pedidas pelo LLM e feitas por decisão do código, com a ferramenta de cada uma. */
  doLLM: string[]
  doCodigo: string[]
  passos: string[]
}

/** O que o agente fez para responder a esta mensagem. */
export function registro(estado: Estado, turno: Turno): Registro {
  let ms = 0
  let chamadas = 0
  let custo_usd = 0
  const passos: string[] = []
  estado.passos.forEach((passo, i) => {
    if (turnoDoPasso(passo.nome) !== turno) return
    ms += (estado.passos[i + 1]?.ms ?? estado.ms) - passo.ms
    chamadas += passo.chamadas
    custo_usd += passo.custo_usd
    passos.push(passo.nome)
  })
  // O código da evidência diz quem pediu: E na medição, H1E no teste da H1, A na avaliação.
  const ferramentas = (padrao: RegExp) =>
    Object.values(estado.evidencias)
      .filter((e) => padrao.test(e.id))
      .map((e) => e.ferramenta)
  return {
    segundos: passos.length ? ms / 1000 : null,
    chamadas,
    custo_usd,
    doLLM: turno === 'testes' ? ferramentas(/^H/) : [],
    doCodigo: turno === 'medida' ? ferramentas(/^E/) : turno === 'testes' ? ferramentas(/^A/) : [],
    passos,
  }
}

/** "decompor_dimensao ×4, analisar_funil" */
export function contar(nomes: string[]): string {
  const vezes = new Map<string, number>()
  for (const nome of nomes) vezes.set(nome, (vezes.get(nome) ?? 0) + 1)
  return [...vezes].map(([nome, n]) => (n > 1 ? `${nome} ×${n}` : nome)).join(', ')
}
