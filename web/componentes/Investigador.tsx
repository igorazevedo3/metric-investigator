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
import { abrirGravacao, EXEMPLOS, ehExemplo, espera, type IdExemplo } from '@/lib/gravacoes'
import { formatar, pesoDaCausa, type Referencia } from '@/lib/numeros'
import { TEXTOS } from '@/lib/textos'
import type { Evento, EventoGravado, Gravacao, HipoteseRevisada, Idioma } from '@/lib/tipos'
import { Barra } from './Barra'
import { Evidencia } from './Evidencia'
import { Hipoteses } from './Hipoteses'
import { Passos } from './Passos'
import { Relatorio } from './Relatorio'

type Sessao = { pergunta: string; idioma: Idioma; gravacao: Gravacao | null }
type Acao = { tipo: 'trocar'; estado: Estado } | { tipo: 'evento'; evento: Evento }

function reduzir(estado: Estado, acao: Acao): Estado {
  return acao.tipo === 'trocar' ? acao.estado : aplicar(estado, acao.evento)
}

/** O endereço guarda o que está aberto: recarregar volta ao mesmo ponto. */
function marcarEndereco(chave?: 'exemplo' | 'investigacao', valor?: string) {
  const url = new URL(window.location.href)
  url.search = chave && valor ? `?${chave}=${encodeURIComponent(valor)}` : ''
  window.history.replaceState(null, '', url)
}

function dormir(ms: number, sinal: AbortSignal): Promise<void> {
  return new Promise((pronto) => {
    const alarme = setTimeout(pronto, ms)
    sinal.addEventListener('abort', () => {
      clearTimeout(alarme)
      pronto()
    })
  })
}

export function Investigador({ idioma }: { idioma: Idioma }) {
  const textos = TEXTOS[idioma]
  const [estado, despachar] = useReducer(reduzir, VAZIO)
  const [sessao, setSessao] = useState<Sessao | null>(null)
  const [aviso, setAviso] = useState('')
  const [foco, setFoco] = useState<Referencia | null>(null)
  const [cenarios, setCenarios] = useState<Cenarios | null>(null)
  const [segundos, setSegundos] = useState<number | null>(null)
  const corrente = useRef<AbortController | null>(null)
  const pulo = useRef<AbortController | null>(null)
  const zona = useRef<HTMLElement>(null)

  const comecar = useCallback((nova: Sessao | null, inicial: Estado = VAZIO) => {
    corrente.current?.abort()
    const controle = new AbortController()
    corrente.current = controle
    setAviso('')
    setFoco(null)
    setSegundos(null)
    setSessao(nova)
    despachar({ tipo: 'trocar', estado: inicial })
    return controle.signal
  }, [])

  const tocar = useCallback(async (eventos: EventoGravado[], sinal: AbortSignal) => {
    pulo.current = new AbortController()
    const pular = pulo.current.signal
    let anterior = 0
    for (const evento of eventos) {
      if (!pular.aborted) await dormir(espera(anterior, evento.ms), pular)
      if (sinal.aborted) return
      anterior = evento.ms
      despachar({ tipo: 'evento', evento })
    }
  }, [])

  const explicar = useCallback(
    (erro: unknown, sinal: AbortSignal) => {
      if (sinal.aborted) return
      const recusa = erro instanceof Recusada ? erro.recusa : null
      setAviso(recusa?.mensagem[idioma] ?? textos.erros.conexao)
    },
    [idioma, textos],
  )

  const abrirExemplo = useCallback(
    async (id: IdExemplo) => {
      const sinal = comecar(null)
      try {
        const gravacao = await abrirGravacao(id, idioma)
        if (sinal.aborted) return
        setSessao({ pergunta: gravacao.pergunta, idioma, gravacao })
        marcarEndereco('exemplo', id)
        await tocar(gravacao.antes, sinal)
      } catch (erro) {
        explicar(erro, sinal)
      }
    },
    [comecar, explicar, idioma, tocar],
  )

  async function consumir(fluxo: AsyncGenerator<Evento>, sinal: AbortSignal) {
    const inicio = performance.now()
    let terminou = false
    for await (const evento of fluxo) {
      if (sinal.aborted) return
      if (evento.tipo === 'etapa' && evento.dados.nome === 'inicio' && evento.dados.id) {
        marcarEndereco('investigacao', evento.dados.id)
      }
      terminou =
        evento.tipo === 'relatorio' ||
        evento.tipo === 'erro' ||
        (evento.tipo === 'etapa' && evento.dados.nome === 'aguardar_aprovacao')
      despachar({ tipo: 'evento', evento })
    }
    setSegundos((antes) => (antes ?? 0) + (performance.now() - inicio) / 1000)
    if (!terminou) throw new Recusada(null)
  }

  async function investigar(dados: FormData) {
    const pergunta = String(dados.get('pergunta') ?? '').trim()
    const cenario = String(dados.get('cenario') ?? '')
    const sinal = comecar({ pergunta, idioma, gravacao: null })
    try {
      await consumir(iniciar({ cenario, pergunta, idioma }, sinal), sinal)
    } catch (erro) {
      explicar(erro, sinal)
      // Recusada antes de começar: não há investigação para mostrar.
      if (erro instanceof Recusada && erro.recusa && !sinal.aborted) setSessao(null)
      else if (!sinal.aborted) despachar({ tipo: 'trocar', estado: { ...VAZIO, fase: 'falhou' } })
    }
  }

  async function decidir(acao: 'aprovar' | 'cancelar', hipoteses: HipoteseRevisada[]) {
    const sinal = corrente.current?.signal
    if (!sinal || !sessao) return
    const antes = estado
    despachar({ tipo: 'evento', evento: { tipo: 'etapa', dados: { nome: 'inicio' } } })
    if (sessao.gravacao) {
      await tocar(sessao.gravacao.depois, sinal)
      return
    }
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
    if (acao === 'aprovar' && proprias.length) {
      despachar({ tipo: 'evento', evento: { tipo: 'hipoteses', dados: { hipoteses: proprias } } })
    }
    try {
      await consumir(enviarDecisao(antes.id ?? '', acao, hipoteses, sinal), sinal)
    } catch (erro) {
      explicar(erro, sinal)
      // Sem resposta da API, a decisão pode não ter chegado: a revisão volta, para tentar de novo.
      const recusada = erro instanceof Recusada && erro.recusa !== null
      const estado: Estado = recusada ? { ...antes, fase: 'falhou' } : antes
      if (!sinal.aborted) despachar({ tipo: 'trocar', estado })
    }
  }

  const aoVivoAberta = sessao !== null && !sessao.gravacao
  const ocupado = aoVivoAberta && estado.fase === 'rodando'
  const podeSair = () =>
    !(ocupado || (aoVivoAberta && estado.fase === 'aguardando')) ||
    window.confirm(textos.erros.sair)

  function fechar() {
    if (!podeSair()) return
    comecar(null)
    marcarEndereco()
  }

  useEffect(() => {
    const controle = new AbortController()
    listarCenarios(controle.signal)
      .then(setCenarios)
      .catch(() => setCenarios({ ao_vivo: false, cenarios: [] }))
    const endereco = new URLSearchParams(window.location.search)
    const exemplo = endereco.get('exemplo')
    const id = endereco.get('investigacao')
    if (ehExemplo(exemplo)) void abrirExemplo(exemplo)
    else if (id) {
      const sinal = comecar(null)
      buscar(id, sinal)
        .then((tela) => {
          if (sinal.aborted) return
          setSessao({ pergunta: tela.pergunta ?? '', idioma: tela.idioma, gravacao: null })
          despachar({ tipo: 'trocar', estado: restaurar(tela) })
          if (tela.situacao === 'executando') setAviso(textos.erros.interrompida)
        })
        .catch((erro) => {
          if (sinal.aborted) return
          // 422: o endereço foi digitado errado. Para quem lê, é o mesmo que não existir.
          if (erro instanceof Recusada && (erro.status === 404 || erro.status === 422)) {
            setAviso(textos.erros.expirada)
            marcarEndereco()
          } else explicar(erro, sinal)
        })
    }
    return () => {
      controle.abort()
      corrente.current?.abort()
    }
  }, [abrirExemplo, comecar, explicar, textos])

  // Recarregar no meio interrompe a execução. Na aprovação não: ela é retomada.
  useEffect(() => {
    if (!ocupado) return
    const segurar = (evento: BeforeUnloadEvent) => evento.preventDefault()
    window.addEventListener('beforeunload', segurar)
    return () => window.removeEventListener('beforeunload', segurar)
  }, [ocupado])

  // Leva a pessoa, e o leitor de tela, ao ponto que pede atenção.
  useEffect(() => {
    if (!sessao || estado.fase === 'falhou') return
    const alvo = {
      rodando: 'h2',
      aguardando: '.revisao h3',
      concluida: '.relatorio h3',
    }[estado.fase]
    const titulo = zona.current?.querySelector<HTMLElement>(alvo)
    titulo?.focus({ preventScroll: true })
    titulo?.scrollIntoView({ block: estado.fase === 'rodando' ? 'start' : 'center' })
  }, [estado.fase, sessao])

  const { relatorio, evidencias } = estado
  const gravacao = sessao?.gravacao
  const variacao = evidencias.E1?.valores.variacao_pct
  const fatias = (relatorio?.causas ?? []).flatMap((causa) => {
    const alvo = relatorio?.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)?.segmento
    const segmento = alvo ? `${alvo.dimensao}=${alvo.valor}` : ''
    const ref = pesoDaCausa(causa, segmento, evidencias)
    return ref ? [{ segmento, peso: 100 * causa.peso, abrir: () => setFoco(ref) }] : []
  })
  const tempoGravado = gravacao
    ? ((gravacao.antes.at(-1)?.ms ?? 0) + (gravacao.depois.at(-1)?.ms ?? 0)) / 1000
    : null

  return (
    <>
      <section id="exemplos" className="exemplos" aria-labelledby="titulo-exemplos">
        <h2 id="titulo-exemplos">{textos.abertura.exemplos}</h2>
        <ul>
          {EXEMPLOS.map((exemplo) => (
            <li key={exemplo.id}>
              <button
                type="button"
                aria-pressed={gravacao?.cenario === exemplo.id}
                onClick={() => {
                  if (podeSair()) void abrirExemplo(exemplo.id)
                }}
              >
                <span className="queda">
                  {formatar('variacao_pct', exemplo.variacao_pct, idioma)}
                </span>
                <span className="pista">{textos.abertura.casos[exemplo.id]}</span>
                <span
                  className="resto faixa"
                  style={{ width: `${-exemplo.variacao_pct * 5}%` }}
                  aria-hidden="true"
                />
                <span className="convite">{textos.abertura.ver}</span>
              </button>
            </li>
          ))}
        </ul>
        <p className="nota">{textos.abertura.nota}</p>
      </section>

      {aviso && (
        <p className="aviso" role="alert">
          {aviso}
        </p>
      )}

      {sessao && (
        <section ref={zona} className="investigacao" aria-labelledby="titulo-investigacao">
          <header>
            <div className="chamada">
              <p className="origem">
                {gravacao ? (
                  <>
                    {textos.execucao.gravada}{' '}
                    {formatar('', gravacao.gravado_em.slice(0, 10), idioma)},{' '}
                    {textos.execucao.modelo} {gravacao.modelo}, {textos.execucao.ritmo}
                  </>
                ) : (
                  textos.execucao.aoVivo
                )}
              </p>
              <h2 id="titulo-investigacao" tabIndex={-1}>
                <span className="so-leitor">{textos.execucao.titulo}: </span>
                {sessao.pergunta}
              </h2>
            </div>
            <div className="acoes">
              {gravacao && estado.fase === 'rodando' && (
                <button type="button" className="discreto" onClick={() => pulo.current?.abort()}>
                  {textos.execucao.pular}
                </button>
              )}
              <button type="button" className="discreto" onClick={fechar}>
                {textos.execucao.fechar}
              </button>
            </div>
          </header>

          {typeof variacao === 'number' && relatorio?.desfecho !== 'sem_variacao' && (
            <Barra
              textos={textos}
              total={formatar('variacao_pct', variacao, idioma)}
              fatias={fatias}
              concluida={estado.fase === 'concluida'}
            />
          )}

          <div className="corpo">
            <Passos textos={textos} estado={estado} />
            <div className="resultado">
              {estado.fase === 'aguardando' && (
                <section className="revisao">
                  <h3 tabIndex={-1}>{textos.hipoteses.titulo}</h3>
                  <Hipoteses
                    textos={textos}
                    hipoteses={estado.hipoteses}
                    gravada={gravacao !== null}
                    decidir={decidir}
                  />
                </section>
              )}
              {estado.fase === 'falhou' && estado.erro && (
                <p className="aviso" role="alert">
                  {estado.erro.mensagem[idioma]}
                </p>
              )}
              {relatorio && (
                <Relatorio
                  textos={textos}
                  idioma={idioma}
                  idiomaDoTexto={sessao.idioma}
                  estado={estado}
                  relatorio={relatorio}
                  segundos={tempoGravado ?? segundos}
                  abrir={setFoco}
                />
              )}
            </div>
          </div>
        </section>
      )}

      <section className="ao-vivo" aria-labelledby="titulo-ao-vivo">
        <h2 id="titulo-ao-vivo">{textos.aoVivo.titulo}</h2>
        {cenarios && !cenarios.ao_vivo ? (
          <p>{textos.aoVivo.desligado}</p>
        ) : (
          <>
            <p>{textos.aoVivo.texto}</p>
            <form
              onSubmit={(evento) => {
                evento.preventDefault()
                if (podeSair()) void investigar(new FormData(evento.currentTarget))
              }}
            >
              <label className="campo">
                {textos.aoVivo.cenario}
                <select name="cenario">
                  {(cenarios?.cenarios ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {textos.aoVivo.nomes[c.id] ?? c.nome}
                    </option>
                  ))}
                </select>
              </label>
              <label className="campo">
                {textos.aoVivo.pergunta}
                <textarea
                  name="pergunta"
                  rows={2}
                  minLength={5}
                  maxLength={300}
                  required
                  defaultValue={textos.aoVivo.perguntaPadrao}
                  aria-describedby="aviso-pergunta"
                />
              </label>
              <p id="aviso-pergunta" className="nota">
                {textos.aoVivo.aviso}
              </p>
              <button type="submit" className="principal" disabled={!cenarios || ocupado}>
                {ocupado ? textos.aoVivo.ocupado : textos.aoVivo.enviar}
              </button>
            </form>
          </>
        )}
      </section>

      <Evidencia
        textos={textos}
        idioma={idioma}
        evidencia={foco ? (evidencias[foco.evidencia] ?? null) : null}
        foco={foco}
        fechar={() => setFoco(null)}
      />
    </>
  )
}
