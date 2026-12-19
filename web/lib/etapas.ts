// As cinco etapas que a pessoa vê. O grafo tem mais passos, e os testes podem repetir.
import type { Estado } from './estado.ts'

export const ETAPAS = ['pergunta', 'medicao', 'hipoteses', 'testes', 'relatorio'] as const
export type Etapa = (typeof ETAPAS)[number]
export type Situacao = 'feita' | 'atual' | 'depois' | 'pulada'

const ONDE: Record<string, Etapa> = {
  interpretar: 'pergunta',
  medir_variacao: 'medicao',
  propor_hipoteses: 'hipoteses',
  testar_hipotese: 'testes',
  avaliar: 'testes',
  novas_hipoteses: 'testes',
  analise_direcionada: 'testes',
  redigir: 'relatorio',
  verificar: 'relatorio',
}

export const ehEtapa = (nome: string | null): nome is Etapa =>
  (ETAPAS as readonly (string | null)[]).includes(nome)

export const etapaDoPasso = (nome: string): Etapa => ONDE[nome] ?? 'testes'

export function etapaAtual(estado: Estado): Etapa {
  if (estado.fase === 'concluida') return 'relatorio'
  if (estado.fase === 'aguardando') return 'hipoteses'
  const ultimo = estado.passos.at(-1)
  return ultimo ? etapaDoPasso(ultimo.nome) : 'pergunta'
}

function aconteceu(estado: Estado, etapa: Etapa): boolean {
  if (etapa === 'medicao') return estado.evidencias.E1 !== undefined
  if (etapa === 'hipoteses') return estado.hipoteses.length > 0
  if (etapa === 'testes') return (estado.relatorio?.avaliacoes.length ?? 0) > 0
  return true
}

export function situacao(estado: Estado, etapa: Etapa): Situacao {
  if (estado.fase === 'concluida') return aconteceu(estado, etapa) ? 'feita' : 'pulada'
  const distancia = ETAPAS.indexOf(etapa) - ETAPAS.indexOf(etapaAtual(estado))
  return distancia < 0 ? 'feita' : distancia === 0 ? 'atual' : 'depois'
}

/** Segundos gastos na etapa. Uma tela restaurada não tem os passos, então não tem tempo. */
export function duracao(estado: Estado, etapa: Etapa): number | null {
  let total = 0
  let achou = false
  estado.passos.forEach((passo, i) => {
    if (etapaDoPasso(passo.nome) !== etapa) return
    achou = true
    total += (estado.passos[i + 1]?.ms ?? estado.ms) - passo.ms
  })
  return achou ? total / 1000 : null
}
