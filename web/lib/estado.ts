// O que a tela sabe da investigação. Gravação, execução ao vivo e recarga usam a mesma função.
import type { Evento, Evidencia, Hipotese, Recusa, Relatorio, Tela, Uso } from './tipos.ts'

export type Passo = { nome: string; hipoteses: string[]; analises: number }
export type Fase = 'rodando' | 'aguardando' | 'concluida' | 'falhou'
export type Estado = {
  fase: Fase
  id: string | null
  passos: Passo[]
  hipoteses: Hipotese[]
  evidencias: Record<string, Evidencia>
  relatorio: Relatorio | null
  uso: Uso
  erro: Recusa | null
}

const SEM_USO: Uso = { chamadas: 0, tokens_entrada: 0, tokens_saida: 0, custo_usd: 0 }
export const VAZIO: Estado = {
  fase: 'rodando',
  id: null,
  passos: [],
  hipoteses: [],
  evidencias: {},
  relatorio: null,
  uso: SEM_USO,
  erro: null,
}

export function aplicar(estado: Estado, evento: Evento): Estado {
  switch (evento.tipo) {
    case 'etapa': {
      const { nome, id, hipotese } = evento.dados
      if (nome === 'inicio') return { ...estado, fase: 'rodando', id: id ?? estado.id }
      if (nome === 'aguardar_aprovacao') return { ...estado, fase: 'aguardando' }
      const novas = hipotese ? [hipotese] : []
      const ultimo = estado.passos.at(-1)
      // Hipóteses são testadas em paralelo: um passo só, com todas elas.
      if (ultimo?.nome === nome && hipotese) {
        const junto = { ...ultimo, hipoteses: [...ultimo.hipoteses, hipotese] }
        return { ...estado, passos: [...estado.passos.slice(0, -1), junto] }
      }
      return { ...estado, passos: [...estado.passos, { nome, hipoteses: novas, analises: 0 }] }
    }
    case 'hipoteses':
      return { ...estado, hipoteses: [...estado.hipoteses, ...evento.dados.hipoteses] }
    case 'evidencia': {
      const ultimo = estado.passos.at(-1)
      return {
        ...estado,
        evidencias: { ...estado.evidencias, [evento.dados.id]: evento.dados },
        passos: ultimo
          ? [...estado.passos.slice(0, -1), { ...ultimo, analises: ultimo.analises + 1 }]
          : estado.passos,
      }
    }
    case 'custo':
      return {
        ...estado,
        uso: {
          chamadas: estado.uso.chamadas + evento.dados.chamadas,
          tokens_entrada: estado.uso.tokens_entrada + evento.dados.tokens_entrada,
          tokens_saida: estado.uso.tokens_saida + evento.dados.tokens_saida,
          custo_usd: estado.uso.custo_usd + evento.dados.custo_usd,
        },
      }
    case 'relatorio':
      return { ...estado, fase: 'concluida', relatorio: evento.dados }
    case 'erro':
      return { ...estado, fase: 'falhou', erro: evento.dados }
  }
}

/** Reconstrói a tela a partir do que a API guardou. Os passos não são guardados. */
export function restaurar(tela: Tela): Estado {
  const fases = { aguardando: 'aguardando', executando: 'falhou', concluida: 'concluida' } as const
  return {
    ...VAZIO,
    fase: fases[tela.situacao],
    id: tela.id,
    hipoteses: tela.hipoteses,
    evidencias: Object.fromEntries(tela.evidencias.map((e) => [e.id, e])),
    relatorio: tela.relatorio,
    uso: tela.uso ?? SEM_USO,
  }
}
