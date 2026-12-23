'use client'

import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { pontoAtual, pronto, type Turno, turnoDoPasso, turnos } from '@/lib/conversa'
import { reproduzir, VAZIO } from '@/lib/estado'
import { abrirGravacao, EXEMPLOS, ehExemplo, type IdExemplo } from '@/lib/gravacoes'
import { HISTORIAS } from '@/lib/historias'
import { MARCA } from '@/lib/marca'
import { formatar, type Referencia } from '@/lib/numeros'
import { TEXTOS, type Textos } from '@/lib/textos'
import type { Gravacao, HipoteseRevisada, Idioma } from '@/lib/tipos'
import { AoVivo } from './AoVivo'
import { Bastidores, Painel } from './Bastidores'
import { ChaveDeNovo } from './CampoChave'
import { Evidencia } from './Evidencia'
import type { Rascunho } from './Hipoteses'
import { Construcao, type Contexto, Medida, Onde, Resposta, Suspeitas } from './Respostas'
import { Testes } from './Testes'
import { Topo } from './Topo'
import { TrocaIdioma } from './TrocaIdioma'
import { marcarEndereco, useAoVivo } from './useAoVivo'

type Caso = IdExemplo | 'sua'
/** Pausa curta antes de cada resposta gravada, para a troca de mensagens ser percebida. */
const PAUSA = 700
const FORMULARIO = 'revisao'
/** Tempo mínimo com a revisão à vista. Sem ele, um clique duplo em Enviar aprovaria tudo. */
const MINIMO_REVISAO = 600

const calmo = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

function Icone() {
  return (
    <svg className="icone" viewBox="0 0 32 32" aria-hidden="true">
      <rect width="32" height="32" rx="9" fill="#1E3A6B" />
      <rect x="7" y="17" width="4" height="8" rx="1" fill="#fff" />
      <rect x="14" y="7" width="4" height="18" rx="1" fill="#F48A3E" />
      <rect x="21" y="13" width="4" height="12" rx="1" fill="#fff" />
    </svg>
  )
}

/** Ao vivo, a espera mostra o que o agente já fez e o que está fazendo. */
function Espera({ textos, passos }: { textos: Textos; passos: string[] }) {
  const nomes: Record<string, string> = textos.execucao.passos
  const lista = passos.length ? passos : ['iniciar']
  return (
    <ol className="espera">
      {lista.map((passo, i) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: um passo pode se repetir, e a ordem é fixa
        <li key={i} className={i === lista.length - 1 ? 'trabalhando' : 'feito'}>
          {nomes[passo]}
        </li>
      ))}
    </ol>
  )
}

export function Conversa({ idioma, primeira }: { idioma: Idioma; primeira: Gravacao }) {
  const textos = TEXTOS[idioma]
  const t = textos.conversa
  const [caso, setCaso] = useState<Caso>(primeira.cenario as IdExemplo)
  const [gravacao, setGravacao] = useState(primeira)
  /** Quantas mensagens já foram trocadas. */
  const [passo, setPasso] = useState(0)
  const [pensando, setPensando] = useState(false)
  const [tecnico, setTecnico] = useState(false)
  const [foco, setFoco] = useState<Referencia | null>(null)
  const [anuncio, setAnuncio] = useState('')
  const aoVivo = useAoVivo(idioma, textos)
  const secoes = useRef<HTMLDivElement>(null)
  const rascunho = useRef<Rascunho | null>(null)
  const relogio = useRef<ReturnType<typeof setTimeout> | null>(null)
  const rolar = useRef<'suave' | 'direto' | null>(null)

  const gravado = useMemo(() => reproduzir(gravacao), [gravacao])
  const sua = caso === 'sua'
  const { sessao } = aoVivo
  const comecou = !sua || sessao !== null
  const estado = !sua ? gravado : sessao ? aoVivo.estado : VAZIO
  const historia = sua ? null : HISTORIAS[idioma][caso]
  const lista = turnos(estado)
  const n = comecou ? Math.min(passo, lista.length) : 0
  const visiveis = lista.slice(0, n)
  const ultimo = visiveis.at(-1)
  const proximo = lista[n]
  const respondeu = (turno: Turno) =>
    sua ? pronto(estado, turno) : !(pensando && turno === ultimo)
  const esperando = ultimo !== undefined && !respondeu(ultimo)
  const revisando = sua && ultimo === 'suspeitas' && estado.fase === 'aguardando'
  const acabou = comecou && n > 0 && !proximo

  const revisaoDesde = useRef(0)
  useEffect(() => {
    if (revisando) revisaoDesde.current = performance.now()
  }, [revisando])

  const contexto: Contexto = {
    textos,
    idioma,
    idiomaDoTexto: sua ? (sessao?.idioma ?? idioma) : idioma,
    estado,
    historia,
    abrir: setFoco,
  }

  /** Mostra até a mensagem de número `alvo`. A página só rola aqui, sempre por um clique. */
  const ir = useCallback((alvo: number, pausa = 0) => {
    if (relogio.current) clearTimeout(relogio.current)
    rolar.current = calmo() ? 'direto' : 'suave'
    setPasso(alvo)
    setPensando(pausa > 0)
    if (pausa > 0) relogio.current = setTimeout(() => setPensando(false), pausa)
    marcarEndereco({ mensagem: alvo ? String(alvo) : null })
  }, [])

  function abrirCaso(novo: Caso) {
    const mudar = () => {
      setCaso(novo)
      ir(0)
      rolar.current = null
      marcarEndereco({ caso: novo === EXEMPLOS[0].id ? null : novo })
      window.scrollTo(0, 0)
    }
    if (novo === 'sua') {
      mudar()
      // Já há uma investigação: volta ao ponto em que ela está.
      if (sessao) ir(pontoAtual(aoVivo.estado))
      return
    }
    abrirGravacao(novo, idioma)
      .then((aberta) => {
        setGravacao(aberta)
        mudar()
      })
      .catch(() => undefined)
  }

  function enviar() {
    if (esperando || !proximo) return
    ir(n + 1, sua ? 0 : PAUSA)
  }

  // O botão nunca é do tipo submit: ele vira "Testar" durante o clique em "Enviar", e o
  // navegador enviaria o formulário nesse mesmo clique, sem a pessoa ver as suspeitas.
  function aprovar() {
    if (performance.now() - revisaoDesde.current < MINIMO_REVISAO) return
    const formulario = document.getElementById(FORMULARIO)
    if (formulario instanceof HTMLFormElement) formulario.requestSubmit()
  }

  async function investigar(pedido: { cenario: string; pergunta: string }) {
    rascunho.current = null
    const comecando = aoVivo.investigar(pedido)
    ir(1)
    if (!(await comecando)) {
      ir(0)
      rolar.current = null
    }
  }

  async function decidir(acao: 'aprovar' | 'cancelar', hipoteses: HipoteseRevisada[]) {
    const decidindo = aoVivo.decidir(acao, hipoteses)
    ir(n + 1)
    if (!(await decidindo)) ir(n)
  }

  // O endereço diz onde a conversa estava. Recarregar ou enviar o link volta ao mesmo ponto.
  const { abrir, setPedirChave } = aoVivo
  useEffect(() => {
    const endereco = new URLSearchParams(window.location.search)
    const pedido = endereco.get('caso')
    const id = endereco.get('investigacao')
    const mensagem = Number(endereco.get('mensagem')) || 0
    if (endereco.get('tecnico')) setTecnico(true)
    if (endereco.get('chave')) setPedirChave(true)
    let valido = true
    if (pedido === 'sua') {
      setCaso('sua')
      if (id) {
        void abrir(id).then((volta) => {
          if (!valido || !volta) return
          rolar.current = 'direto'
          setPasso(pontoAtual(volta))
        })
      }
    } else {
      const aberto = ehExemplo(pedido) ? pedido : EXEMPLOS[0].id
      void abrirGravacao(aberto, idioma)
        .then((aberta) => {
          if (!valido) return
          setGravacao(aberta)
          setCaso(aberto)
          if (mensagem > 0) rolar.current = 'direto'
          setPasso(mensagem)
        })
        .catch(() => undefined)
    }
    // Baixa as outras gravações logo, para a troca ser imediata.
    for (const { id: outra } of EXEMPLOS) void abrirGravacao(outra, idioma).catch(() => null)
    return () => {
      valido = false
    }
  }, [abrir, idioma, setPedirChave])

  // biome-ignore lint/correctness/useExhaustiveDependencies: roda quando uma mensagem entra
  useLayoutEffect(() => {
    const alvo = secoes.current?.querySelector<HTMLElement>('section:last-of-type')
    if (!alvo || !rolar.current) return
    alvo.scrollIntoView({
      block: 'start',
      behavior: rolar.current === 'suave' ? 'smooth' : 'instant',
    })
    rolar.current = null
  }, [n, caso])

  // Quem usa leitor de tela ouve o começo da resposta. O foco só muda se o botão sumiu.
  const { verConta } = textos.relatorio
  // biome-ignore lint/correctness/useExhaustiveDependencies: o texto vem da tela já pronta
  useEffect(() => {
    if (!ultimo) return setAnuncio('')
    if (esperando) return setAnuncio(t.pensando[ultimo])
    const titulo = secoes.current?.querySelector<HTMLElement>('section:last-of-type h2')
    setAnuncio(titulo?.textContent?.replaceAll(`. ${verConta}`, '') ?? '')
    if (document.activeElement === document.body) titulo?.focus({ preventScroll: true })
  }, [ultimo, esperando, caso, revisando])

  function fala(turno: Turno): string {
    if (turno === lista[0]) return sua ? (sessao?.pergunta ?? '') : gravacao.pergunta
    const proprias: Partial<Record<Turno, string>> = sua ? t.falasAoVivo : {}
    return proprias[turno] ?? (turno === 'medida' ? gravacao.pergunta : t.falas[turno])
  }

  const conteudo = {
    medida: <Medida {...contexto} />,
    onde: <Onde {...contexto} />,
    suspeitas: (
      <Suspeitas {...contexto} rascunho={rascunho} decidir={(a, h) => void decidir(a, h)} />
    ),
    testes: <Testes {...contexto} />,
    resposta: <Resposta {...contexto} />,
    construcao: <Construcao textos={textos} />,
  }

  const queda = Math.abs(Number(gravado.evidencias.E1?.valores.variacao_pct))
  const respostaEm = lista.indexOf('resposta') + 1
  const podePular = estado.relatorio !== null && n < respostaEm
  const [antes, depois] = textos.abertura.nota
    .replace('{data}', formatar('', gravacao.gravado_em.slice(0, 10), idioma))
    .split('{modelo}')
  // Antes da aprovação e depois dela são duas execuções: cada espera mostra a sua.
  const feitos = estado.passos
    .map((p) => p.nome)
    .filter((nome) => {
      const depoisDaPausa = ['testes', 'resposta'].includes(turnoDoPasso(nome))
      return depoisDaPausa === (ultimo === 'testes' || ultimo === 'resposta')
    })
  const alerta =
    sua && aoVivo.aviso ? (
      <p className="aviso" role="alert">
        {aoVivo.aviso}
      </p>
    ) : null
  const desfechos: Record<string, string> = textos.relatorio.desfechos
  const desfecho = estado.relatorio?.desfecho ?? ''
  const bastidores = { textos, idioma, estado, historia }

  return (
    <div className={tecnico ? 'tecnico' : undefined}>
      <Topo idioma={idioma}>
        <button
          type="button"
          role="switch"
          aria-checked={tecnico}
          className="chave"
          onClick={() => {
            setTecnico(!tecnico)
            marcarEndereco({ tecnico: tecnico ? null : '1' })
          }}
        >
          {textos.topo.tecnico}
          <span aria-hidden="true" />
        </button>
        <TrocaIdioma
          destino={idioma === 'pt' ? 'en' : 'pt'}
          texto={textos.topo.outroIdioma}
          nome={textos.topo.nomeDoIdioma}
          caminho="/demo"
        />
      </Topo>

      <div className="palco">
        <main id="conversa">
          <div className="coluna">
            {historia && (
              <div className="abertura">
                <p>{historia.quando}</p>
                <h1>{historia.titulo.replace('{queda}', `${formatar('', queda, idioma)}%`)}</h1>
                <p className="enredo">{historia.texto}</p>
                <p className="nota">
                  {antes}
                  <span className="junto">{gravacao.modelo}</span>
                  {depois} {textos.abertura.autoria} <a href={MARCA.linkedin}>{MARCA.assinatura}</a>
                  .
                </p>
              </div>
            )}
            {sua && !sessao && (
              <AoVivo
                textos={textos}
                cenarios={aoVivo.cenarios}
                pedido={aoVivo.pedido}
                aviso={aoVivo.aviso}
                chave={aoVivo.chave}
                mudarChave={aoVivo.setChave}
                pedirChave={aoVivo.pedirChave}
                investigar={(pedido) => void investigar(pedido)}
              />
            )}

            <div ref={secoes} className="mensagens">
              {visiveis.map((turno) => (
                <section key={turno} aria-label={fala(turno)}>
                  <p className="pessoa">{fala(turno)}</p>
                  <div className="agente">
                    <Icone />
                    <div>
                      {respondeu(turno) ? (
                        <>
                          {conteudo[turno]}
                          <Bastidores {...bastidores} turno={turno} aberto={tecnico} />
                        </>
                      ) : sua ? (
                        <Espera textos={textos} passos={feitos} />
                      ) : (
                        <p className="trabalhando">{t.pensando[turno]}</p>
                      )}
                    </div>
                  </div>
                </section>
              ))}
            </div>
            <p className="so-leitor" role="status">
              {anuncio}
            </p>

            {comecou && proximo && (
              <div className="compositor">
                {alerta}
                {revisando && aoVivo.chaveDeNovo && (
                  <ChaveDeNovo textos={textos} chave={aoVivo.chave} mudar={aoVivo.setChave} />
                )}
                <div className="caixa">
                  <span id="proxima">{fala(proximo)}</span>
                  <button
                    type="button"
                    className="principal"
                    aria-describedby="proxima"
                    aria-disabled={esperando}
                    onClick={revisando ? aprovar : enviar}
                  >
                    {revisando ? t.testar : n === 0 ? t.perguntar : t.enviar}
                  </button>
                </div>
                <p>
                  <span>
                    {n === 0
                      ? t.inicio
                      : proximo === 'construcao'
                        ? historia
                          ? t.concluida
                          : desfechos[desfecho]
                        : t.progresso.replace('{n}', String(n))}
                  </span>
                  {podePular && (
                    <button type="button" className="ligacao" onClick={() => ir(respostaEm)}>
                      {t.pular}
                    </button>
                  )}
                </p>
                {n === 0 && (
                  <button type="button" className="ligacao" onClick={() => abrirCaso('sua')}>
                    {textos.abertura.aoVivo}
                  </button>
                )}
              </div>
            )}

            {(acabou || (sua && !sessao) || (sua && estado.fase === 'falhou' && !proximo)) && (
              <div className="fim">
                {!(sua && !sessao) && (alerta ?? <p>{t.agora}</p>)}
                <div>
                  {sua && sessao && (
                    <button
                      type="button"
                      className="principal"
                      onClick={() => {
                        aoVivo.recomecar()
                        ir(0)
                        window.scrollTo(0, 0)
                      }}
                    >
                      {t.outra}
                    </button>
                  )}
                  {!sua && (
                    <button type="button" className="principal" onClick={() => abrirCaso('sua')}>
                      {t.minha}
                    </button>
                  )}
                  {sua ? (
                    <button
                      type="button"
                      className="discreto"
                      onClick={() => abrirCaso(EXEMPLOS[0].id)}
                    >
                      {t.exemplo}
                    </button>
                  ) : (
                    [...EXEMPLOS]
                      .reverse()
                      .filter(({ id }) => id !== caso)
                      .map(({ id }) => (
                        <button
                          type="button"
                          key={id}
                          className="discreto"
                          onClick={() => abrirCaso(id)}
                        >
                          {HISTORIAS[idioma][id].convite}
                        </button>
                      ))
                  )}
                </div>
                {!sua && (
                  <button type="button" className="ligacao" onClick={() => abrirCaso(caso)}>
                    {t.recomecar}
                  </button>
                )}
              </div>
            )}
          </div>
        </main>
        {tecnico && (
          <Painel {...bastidores} turnos={visiveis.filter((turno) => respondeu(turno))} />
        )}
      </div>

      <Evidencia
        textos={textos}
        idioma={idioma}
        evidencia={foco ? (estado.evidencias[foco.evidencia] ?? null) : null}
        foco={foco}
        fechar={() => setFoco(null)}
      />
    </div>
  )
}
