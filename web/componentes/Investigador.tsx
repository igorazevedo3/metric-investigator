'use client'

import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from 'react'
import {
  buscar,
  type Cenarios,
  decidir as enviarDecisao,
  iniciar,
  listarCenarios,
  Recusada,
} from '@/lib/api'
import { aplicar, type Estado, reproduzir, restaurar, VAZIO } from '@/lib/estado'
import { type Etapa, ehEtapa, etapaAtual } from '@/lib/etapas'
import { abrirGravacao, EXEMPLOS, ehExemplo, type IdExemplo } from '@/lib/gravacoes'
import { formatar } from '@/lib/numeros'
import { TEXTOS, type Textos } from '@/lib/textos'
import type { Evento, Gravacao, HipoteseRevisada, Idioma, Uso } from '@/lib/tipos'
import { AoVivo, type Pedido } from './AoVivo'
import { Painel } from './Painel'

type Aba = IdExemplo | 'sua'
type Acao =
  { tipo: 'trocar'; estado: Estado } | { tipo: 'evento'; evento: Evento & { ms?: number } }

function reduzir(estado: Estado, acao: Acao): Estado {
  return acao.tipo === 'trocar' ? acao.estado : aplicar(estado, acao.evento)
}

/** O endereço guarda o que está aberto: recarregar ou enviar o link volta ao mesmo ponto. */
function marcarEndereco(partes: Record<string, string | null>) {
  const url = new URL(window.location.href)
  for (const [chave, valor] of Object.entries(partes)) {
    if (valor) url.searchParams.set(chave, valor)
    else url.searchParams.delete(chave)
  }
  window.history.replaceState(null, '', url)
}

function Consumo({
  textos,
  idioma,
  uso,
  ms,
}: {
  textos: Textos
  idioma: Idioma
  uso: Uso
  ms: number
}) {
  const t = textos.relatorio.uso
  const custo = uso.custo_usd.toLocaleString(idioma === 'pt' ? 'pt-BR' : 'en-US', {
    minimumFractionDigits: 4,
    maximumFractionDigits: 4,
  })
  return (
    <>
      {uso.chamadas} {t.chamadas}, US$&nbsp;{custo}
      {ms > 0 && `, ${Math.round(ms / 1000)} ${t.segundos}`}
    </>
  )
}

function Cronometro({ base }: { base: number }) {
  const [ms, setMs] = useState(base)
  useEffect(() => {
    const inicio = performance.now()
    const relogio = setInterval(() => setMs(base + performance.now() - inicio), 1000)
    return () => clearInterval(relogio)
  }, [base])
  return <span aria-hidden="true">, {Math.round(ms / 1000)} s</span>
}

export function Investigador({ idioma, primeira }: { idioma: Idioma; primeira: Gravacao }) {
  const textos = TEXTOS[idioma]
  const t = textos.execucao
  const [aba, setAba] = useState<Aba>(primeira.cenario as IdExemplo)
  const [abertas, setAbertas] = useState<Record<string, Gravacao>>({ [primeira.cenario]: primeira })
  const [etapa, setEtapa] = useState<Etapa>('relatorio')
  const [cenarios, setCenarios] = useState<Cenarios | null>(null)

  // A investigação ao vivo tem estado próprio: ver uma gravação não a interrompe.
  const [vivo, despachar] = useReducer(reduzir, VAZIO)
  const [sessao, setSessao] = useState<{ pergunta: string; idioma: Idioma } | null>(null)
  const [pedido, setPedido] = useState<Pedido | null>(null)
  const [aviso, setAviso] = useState('')
  const [fixada, setFixada] = useState<Etapa | null>(null)
  const [base, setBase] = useState(0)
  const corrente = useRef<AbortController | null>(null)

  const gravacao = aba === 'sua' ? undefined : abertas[aba]
  const gravado = useMemo(() => (gravacao ? reproduzir(gravacao) : VAZIO), [gravacao])

  const escolher = useCallback(
    async (nova: Aba) => {
      if (nova !== 'sua') {
        try {
          const aberta = await abrirGravacao(nova, idioma)
          setAbertas((antes) => ({ ...antes, [nova]: aberta }))
        } catch {
          return
        }
      }
      setAba(nova)
      marcarEndereco({ exemplo: nova === 'sua' ? null : nova })
    },
    [idioma],
  )

  const explicar = useCallback(
    (erro: unknown) => {
      const recusa = erro instanceof Recusada ? erro.recusa : null
      setAviso(recusa?.mensagem[idioma] ?? textos.erros.conexao)
    },
    [idioma, textos],
  )

  async function consumir(fluxo: AsyncGenerator<Evento>, sinal: AbortSignal, decorrido: number) {
    const inicio = performance.now()
    setBase(decorrido)
    let terminou = false
    for await (const evento of fluxo) {
      if (sinal.aborted) return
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
    setFixada(null)
    setSessao(null)
    despachar({ tipo: 'trocar', estado: VAZIO })
    marcarEndereco({ investigacao: null })
    return controle.signal
  }

  async function investigar(novo: Pedido) {
    const sinal = recomecar()
    setPedido(novo)
    setSessao({ pergunta: novo.pergunta, idioma })
    try {
      await consumir(iniciar({ ...novo, idioma }, sinal), sinal, 0)
    } catch (erro) {
      if (sinal.aborted) return
      explicar(erro)
      // O formulário volta preenchido, com o motivo.
      setSessao(null)
      despachar({ tipo: 'trocar', estado: VAZIO })
    }
  }

  async function decidir(acao: 'aprovar' | 'cancelar', hipoteses: HipoteseRevisada[]) {
    const sinal = corrente.current?.signal
    if (!sinal) return
    const antes = vivo
    setAviso('')
    setFixada(null)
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
      await consumir(enviarDecisao(antes.id ?? '', acao, hipoteses, sinal), sinal, antes.ms)
    } catch (erro) {
      if (sinal.aborted) return
      explicar(erro)
      // Sem resposta da API, a decisão pode não ter chegado: a revisão volta, para tentar de novo.
      const recusada = erro instanceof Recusada && erro.recusa !== null
      despachar({ tipo: 'trocar', estado: recusada ? { ...antes, fase: 'falhou' } : antes })
    }
  }

  useEffect(() => {
    const controle = new AbortController()
    corrente.current = controle
    const { signal } = controle
    listarCenarios(signal)
      .then(setCenarios)
      .catch(() => setCenarios({ ao_vivo: false, cenarios: [] }))
    const endereco = new URLSearchParams(window.location.search)
    const exemplo = endereco.get('exemplo')
    const pedida = endereco.get('etapa')
    const id = endereco.get('investigacao')
    if (ehEtapa(pedida)) setEtapa(pedida)
    if (ehExemplo(exemplo)) void escolher(exemplo)
    else if (id) setAba('sua')
    if (id) {
      buscar(id, signal)
        .then((tela) => {
          setSessao({ pergunta: tela.pergunta ?? '', idioma: tela.idioma })
          despachar({ tipo: 'trocar', estado: restaurar(tela) })
          if (tela.situacao === 'executando') setAviso(textos.erros.interrompida)
        })
        .catch((erro) => {
          if (signal.aborted) return
          // 422: o endereço foi digitado errado. Para quem lê, é o mesmo que não existir.
          if (erro instanceof Recusada && (erro.status === 404 || erro.status === 422)) {
            setAviso(textos.erros.expirada)
            marcarEndereco({ investigacao: null })
          } else explicar(erro)
        })
    }
    // Baixa as outras gravações logo, para a troca ser imediata.
    for (const { id: outra } of EXEMPLOS) void abrirGravacao(outra, idioma).catch(() => null)
    return () => corrente.current?.abort()
  }, [escolher, explicar, idioma, textos])

  const rodando = sessao !== null && vivo.fase === 'rodando'

  // Recarregar no meio interrompe a execução. Na aprovação não: ela é retomada.
  useEffect(() => {
    if (!rodando) return
    const segurar = (evento: BeforeUnloadEvent) => evento.preventDefault()
    window.addEventListener('beforeunload', segurar)
    return () => window.removeEventListener('beforeunload', segurar)
  }, [rodando])

  const passos: Record<string, string> = t.passos
  const passo =
    vivo.fase === 'aguardando' ? t.passos.aguardar : passos[vivo.passos.at(-1)?.nome ?? 'iniciar']
  const atual = etapaAtual(vivo)
  // Depois de recarregar, falta o tempo da primeira parte, e o total seria falso.
  const medido = vivo.passos[0]?.nome === 'interpretar'

  return (
    <>
      <nav className="abas" aria-label={textos.abertura.escolher}>
        {EXEMPLOS.map((exemplo) => (
          <button
            type="button"
            key={exemplo.id}
            aria-current={aba === exemplo.id ? 'true' : undefined}
            onClick={() => void escolher(exemplo.id)}
          >
            <strong>{formatar('variacao_pct', exemplo.variacao_pct, idioma)}</strong>
            <span>{textos.abertura.casos[exemplo.id]}</span>
          </button>
        ))}
        <button
          type="button"
          aria-current={aba === 'sua' ? 'true' : undefined}
          onClick={() => void escolher('sua')}
        >
          <strong>{textos.abertura.sua}</strong>
          <span className={rodando ? 'trabalhando' : ''}>
            {textos.abertura.suaSituacao[sessao ? vivo.fase : 'livre']}
          </span>
        </button>
      </nav>

      {gravacao && (
        <Painel
          key={aba}
          textos={textos}
          idioma={idioma}
          idiomaDoTexto={idioma}
          pergunta={gravacao.pergunta}
          cabecalho={
            <p>
              {t.gravada} {formatar('', gravacao.gravado_em.slice(0, 10), idioma)},{' '}
              {gravacao.modelo}.{' '}
              <Consumo textos={textos} idioma={idioma} uso={gravado.uso} ms={gravado.ms} />
            </p>
          }
          estado={gravado}
          vista={etapa}
          ver={(nova) => {
            setEtapa(nova)
            marcarEndereco({ etapa: nova })
          }}
        />
      )}

      {aba === 'sua' && !sessao && (
        <AoVivo
          textos={textos}
          cenarios={cenarios}
          pedido={pedido}
          aviso={aviso}
          investigar={(novo) => void investigar(novo)}
        />
      )}

      {aba === 'sua' && sessao && (
        <>
          {(aviso || vivo.erro) && (
            <p className="aviso" role="alert">
              {aviso || vivo.erro?.mensagem[idioma]}
            </p>
          )}
          <Painel
            textos={textos}
            idioma={idioma}
            idiomaDoTexto={sessao.idioma}
            pergunta={sessao.pergunta}
            cabecalho={
              vivo.fase === 'rodando' || vivo.fase === 'aguardando' ? (
                <p role="status" className={rodando ? 'trabalhando' : ''}>
                  {passo}
                  {rodando && <Cronometro base={base} />}
                </p>
              ) : (
                <>
                  <p>
                    {t.aoVivo}.{' '}
                    <Consumo
                      textos={textos}
                      idioma={idioma}
                      uso={vivo.uso}
                      ms={medido ? vivo.ms : 0}
                    />
                  </p>
                  <button type="button" className="ligacao" onClick={recomecar}>
                    {t.nova}
                  </button>
                </>
              )
            }
            estado={vivo}
            vista={fixada ?? atual}
            ver={(nova) => setFixada(nova === atual ? null : nova)}
            decidir={(acao, hipoteses) => void decidir(acao, hipoteses)}
          />
        </>
      )}
      {gravacao && <p className="nota rodape-das-abas">{textos.abertura.nota}</p>}
    </>
  )
}
