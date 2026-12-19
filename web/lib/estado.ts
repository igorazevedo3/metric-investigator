// O que a tela sabe da investigação. Gravação, execução ao vivo e recarga usam a mesma função.
import type {
  Evento,
  Evidencia,
  Gravacao,
  Hipotese,
  Recusa,
  Relatorio,
  Tela,
  Uso,
} from './tipos.ts'

export type Passo = {
  nome: string
  hipoteses: string[]
  ms: number
  chamadas: number
  custo_usd: number
}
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
  /** Tempo de execução até o último evento, sem contar a espera pela pessoa. */
  ms: number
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
  ms: 0,
}

export function aplicar(anterior: Estado, evento: Evento & { ms?: number }): Estado {
  const estado = { ...anterior, ms: evento.ms ?? anterior.ms }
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
      const passo = { nome, hipoteses: novas, ms: estado.ms, chamadas: 0, custo_usd: 0 }
      return { ...estado, passos: [...estado.passos, passo] }
    }
    case 'hipoteses':
      return { ...estado, hipoteses: [...estado.hipoteses, ...evento.dados.hipoteses] }
    case 'evidencia':
      return {
        ...estado,
        evidencias: { ...estado.evidencias, [evento.dados.id]: evento.dados },
      }
    case 'custo': {
      const ultimo = estado.passos.at(-1)
      const { chamadas, custo_usd } = evento.dados
      const cobrado = ultimo && {
        ...ultimo,
        chamadas: ultimo.chamadas + chamadas,
        custo_usd: ultimo.custo_usd + custo_usd,
      }
      return {
        ...estado,
        passos: cobrado ? [...estado.passos.slice(0, -1), cobrado] : estado.passos,
        uso: {
          chamadas: estado.uso.chamadas + evento.dados.chamadas,
          tokens_entrada: estado.uso.tokens_entrada + evento.dados.tokens_entrada,
          tokens_saida: estado.uso.tokens_saida + evento.dados.tokens_saida,
          custo_usd: estado.uso.custo_usd + evento.dados.custo_usd,
        },
      }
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

/** A execução gravada inteira, com o tempo da segunda parte somado ao da primeira. */
export function reproduzir({ antes, depois }: Gravacao): Estado {
  const pausa = antes.reduce(aplicar, VAZIO)
  return depois.map((e) => ({ ...e, ms: e.ms + pausa.ms })).reduce(aplicar, pausa)
}
