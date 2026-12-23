import type { Evento, HipoteseRevisada, Idioma, Recusa, Tela } from './tipos.ts'

export class Recusada extends Error {
  readonly recusa: Recusa | null
  readonly status: number | null
  constructor(recusa: Recusa | null, status: number | null = null) {
    super(recusa?.codigo ?? 'sem_conexao')
    this.recusa = recusa
    this.status = status
  }
}

async function conferir(resposta: Response): Promise<Response> {
  if (resposta.ok) return resposta
  const corpo = await resposta.json().catch(() => null)
  const detalhe = corpo?.detail
  throw new Recusada(detalhe?.mensagem ? detalhe : null, resposta.status)
}

/** Lê eventos SSE de uma resposta POST, o que o EventSource do navegador não faz. */
export async function* lerEventos(corpo: ReadableStream<Uint8Array>): AsyncGenerator<Evento> {
  const leitor = corpo.pipeThrough(new TextDecoderStream() as never) as ReadableStream<string>
  const fluxo = leitor.getReader()
  let resto = ''
  while (true) {
    const { done, value } = await fluxo.read()
    if (done) return
    const blocos = (resto + value).split('\n\n')
    resto = blocos.pop() ?? ''
    for (const bloco of blocos) {
      const campos = bloco.split('\n')
      const tipo = campos.find((c) => c.startsWith('event: '))?.slice(7)
      const dados = campos.find((c) => c.startsWith('data: '))?.slice(6)
      if (tipo && dados) yield { tipo, dados: JSON.parse(dados) } as Evento
    }
  }
}

/** Vai no cabeçalho porque o corpo pode voltar em mensagens de erro. Um caractere que não cabe em
 * cabeçalho vira %XX, e a API responde que a chave não é válida. */
const comChave = (chave: string): Record<string, string> =>
  chave.trim() ? { 'X-OpenAI-Key': encodeURIComponent(chave.trim()) } : {}

async function* transmitir(rota: string, corpo: unknown, sinal: AbortSignal, chave: string) {
  const resposta = await conferir(
    await fetch(rota, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...comChave(chave) },
      body: JSON.stringify(corpo),
      signal: sinal,
    }),
  )
  if (resposta.body) yield* lerEventos(resposta.body)
}

export function iniciar(
  pedido: { cenario: string; pergunta: string; idioma: Idioma },
  sinal: AbortSignal,
  chave = '',
) {
  return transmitir('/api/investigacoes', pedido, sinal, chave)
}

export function decidir(
  id: string,
  acao: 'aprovar' | 'cancelar',
  hipoteses: HipoteseRevisada[],
  sinal: AbortSignal,
  chave = '',
) {
  return transmitir(`/api/investigacoes/${id}/decisao`, { acao, hipoteses }, sinal, chave)
}

export async function buscar(id: string, sinal: AbortSignal): Promise<Tela> {
  const rota = `/api/investigacoes/${encodeURIComponent(id)}`
  return (await conferir(await fetch(rota, { signal: sinal }))).json()
}

export type Cenarios = { ao_vivo: boolean; cenarios: { id: string; nome: string }[] }
export async function listarCenarios(sinal: AbortSignal): Promise<Cenarios> {
  return (await conferir(await fetch('/api/cenarios', { signal: sinal }))).json()
}
