'use client'

import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import {
  buscar,
  type Cenarios,
  decidir as enviarDecisao,
  iniciar,
  listarCenarios,
  Recusada,
} from '@/lib/api'
import { aplicar, type Estado, restaurar, VAZIO } from '@/lib/estado'
import type { Textos } from '@/lib/textos'
import type { Evento, HipoteseRevisada, Idioma } from '@/lib/tipos'
import type { Pedido } from './AoVivo'

type Acao =
  { tipo: 'trocar'; estado: Estado } | { tipo: 'evento'; evento: Evento & { ms?: number } }

function reduzir(estado: Estado, acao: Acao): Estado {
  return acao.tipo === 'trocar' ? acao.estado : aplicar(estado, acao.evento)
}

/** Recusas que a chave do visitante resolve: a cota acabou, ou a chave precisa de conserto. */
const PEDEM_CHAVE = new Set([
  'ja_usou',
  'muitas_tentativas',
  'teto_diario',
  'ao_vivo_indisponivel',
  'chave_invalida',
  'chave_recusada',
  'chave_sem_credito',
  'chave_sem_acesso',
  'precisa_da_chave',
])
/** A API recusou antes de aceitar a decisão: dá para corrigir a chave e enviar de novo. */
const ANTES_DA_DECISAO = new Set(['precisa_da_chave', 'chave_invalida'])

/** O endereço guarda o que está aberto: recarregar ou enviar o link volta ao mesmo ponto. */
export function marcarEndereco(partes: Record<string, string | null>) {
  const url = new URL(window.location.href)
  for (const [chave, valor] of Object.entries(partes)) {
    if (valor) url.searchParams.set(chave, valor)
    else url.searchParams.delete(chave)
  }
  window.history.replaceState(null, '', url)
}

/** A investigação ao vivo tem estado próprio: ver uma gravação não a interrompe. */
export function useAoVivo(idioma: Idioma, textos: Textos) {
  const [estado, despachar] = useReducer(reduzir, VAZIO)
  const [sessao, setSessao] = useState<{ pergunta: string; idioma: Idioma } | null>(null)
  const [pedido, setPedido] = useState<Pedido | null>(null)
  const [aviso, setAviso] = useState('')
  const [cenarios, setCenarios] = useState<Cenarios | null>(null)
  /** A chave do visitante vive só aqui. Nunca vai para o endereço nem para o navegador guardar. */
  const [chave, setChave] = useState('')
  const [pedirChave, setPedirChave] = useState(false)
  /** A investigação aberta começou com a chave do visitante, e a página foi recarregada. */
  const [chaveDeNovo, setChaveDeNovo] = useState(false)
  const corrente = useRef<AbortController | null>(null)

  const explicar = useCallback(
    (erro: unknown) => {
      const recusa = erro instanceof Recusada ? erro.recusa : null
      if (recusa && PEDEM_CHAVE.has(recusa.codigo)) setPedirChave(true)
      setAviso(recusa?.mensagem[idioma] ?? textos.erros.conexao)
    },
    [idioma, textos],
  )

  async function consumir(fluxo: AsyncGenerator<Evento>, sinal: AbortSignal, decorrido: number) {
    const inicio = performance.now()
    let terminou = false
    for await (const evento of fluxo) {
      if (sinal.aborted) return
      // Um problema com a chave é da pessoa resolver: volta ao formulário, com o motivo.
      if (evento.tipo === 'erro' && PEDEM_CHAVE.has(evento.dados.codigo)) {
        marcarEndereco({ investigacao: null })
        throw new Recusada(evento.dados)
      }
      if (evento.tipo === 'etapa' && evento.dados.nome === 'inicio' && evento.dados.id) {
        marcarEndereco({ investigacao: evento.dados.id })
      }
      terminou =
        evento.tipo === 'relatorio' ||
        evento.tipo === 'erro' ||
        (evento.tipo === 'etapa' && evento.dados.nome === 'aguardar_aprovacao')
      const ms = decorrido + performance.now() - inicio
      despachar({ tipo: 'evento', evento: { ...evento, ms } })
    }
    if (!terminou) throw new Recusada(null)
  }

  function recomecar() {
    corrente.current?.abort()
    const controle = new AbortController()
    corrente.current = controle
    setAviso('')
    setSessao(null)
    setChaveDeNovo(false)
    despachar({ tipo: 'trocar', estado: VAZIO })
    marcarEndereco({ investigacao: null })
    return controle.signal
  }

  /** Devolve se a investigação começou. Quando não começa, o formulário volta preenchido. */
  async function investigar(novo: Pedido): Promise<boolean> {
    const sinal = recomecar()
    setPedido(novo)
    setSessao({ pergunta: novo.pergunta, idioma })
    try {
      await consumir(iniciar({ ...novo, idioma }, sinal, chave), sinal, 0)
      return true
    } catch (erro) {
      if (sinal.aborted) return true
      explicar(erro)
      setSessao(null)
      despachar({ tipo: 'trocar', estado: VAZIO })
      return false
    }
  }

  /** Devolve se a decisão chegou. Quando não chega, a revisão volta, para tentar de novo. */
  async function decidir(
    acao: 'aprovar' | 'cancelar',
    hipoteses: HipoteseRevisada[],
  ): Promise<boolean> {
    const sinal = corrente.current?.signal
    if (!sinal) return false
    const antes = estado
    setAviso('')
    despachar({ tipo: 'evento', evento: { tipo: 'etapa', dados: { nome: 'inicio' } } })
    // As incluídas e editadas ganham código novo na API, na ordem em que foram enviadas.
    const originais = new Map(antes.hipoteses.map((h) => [h.id, h.descricao]))
    const proprias = hipoteses
      .filter((h) => !h.id || originais.get(h.id) !== h.descricao)
      .map((h, i) => ({
        id: `H${antes.hipoteses.length + i + 1}`,
        descricao: h.descricao,
        dimensao: null,
        segmento: null,
        origem: 'pessoa',
      }))
    if (proprias.length) {
      despachar({ tipo: 'evento', evento: { tipo: 'hipoteses', dados: { hipoteses: proprias } } })
    }
    try {
      await consumir(enviarDecisao(antes.id ?? '', acao, hipoteses, sinal, chave), sinal, antes.ms)
      return true
    } catch (erro) {
      if (sinal.aborted) return true
      explicar(erro)
      const recusa = erro instanceof Recusada ? erro.recusa : null
      if (recusa && ANTES_DA_DECISAO.has(recusa.codigo)) setChaveDeNovo(true)
      const recusada = recusa !== null && !ANTES_DA_DECISAO.has(recusa.codigo)
      despachar({ tipo: 'trocar', estado: recusada ? { ...antes, fase: 'falhou' } : antes })
      return false
    }
  }

  /** Volta a uma investigação pelo endereço. */
  const abrir = useCallback(
    async (id: string): Promise<Estado | null> => {
      const sinal = corrente.current?.signal
      if (!sinal) return null
      try {
        const tela = await buscar(id, sinal)
        const volta = restaurar(tela)
        setSessao({ pergunta: tela.pergunta ?? '', idioma: tela.idioma })
        despachar({ tipo: 'trocar', estado: volta })
        // Recarregar apaga a chave, e quem começou com a sua termina com ela.
        setChaveDeNovo(tela.chave_propria && tela.situacao === 'aguardando')
        if (tela.situacao === 'executando') setAviso(textos.erros.interrompida)
        return volta
      } catch (erro) {
        if (sinal.aborted) return null
        // 422: o endereço foi digitado errado. Para quem lê, é o mesmo que não existir.
        if (erro instanceof Recusada && (erro.status === 404 || erro.status === 422)) {
          setAviso(textos.erros.expirada)
          marcarEndereco({ investigacao: null })
        } else explicar(erro)
        return null
      }
    },
    [explicar, textos],
  )

  useEffect(() => {
    const controle = new AbortController()
    corrente.current = controle
    listarCenarios(controle.signal)
      .then(setCenarios)
      .catch(() => {
        if (!controle.signal.aborted) setCenarios({ ao_vivo: false, cenarios: [] })
      })
    return () => corrente.current?.abort()
  }, [])

  // Recarregar no meio interrompe a execução. Na aprovação não: ela é retomada.
  const rodando = sessao !== null && estado.fase === 'rodando'
  useEffect(() => {
    if (!rodando) return
    const segurar = (evento: BeforeUnloadEvent) => evento.preventDefault()
    window.addEventListener('beforeunload', segurar)
    return () => window.removeEventListener('beforeunload', segurar)
  }, [rodando])

  const erro = aviso || (estado.erro?.mensagem[idioma] ?? '')
  return {
    estado,
    sessao,
    pedido,
    cenarios,
    aviso: erro,
    chave,
    setChave,
    pedirChave,
    setPedirChave,
    chaveDeNovo,
    investigar,
    decidir,
    abrir,
    recomecar,
  }
}
