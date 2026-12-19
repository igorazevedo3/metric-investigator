// O que o agente responde em cada mensagem, tirado do estado da investigação.
import type { ReactNode, RefObject } from 'react'
import type { Estado } from '@/lib/estado'
import type { Historia } from '@/lib/historias'
import { coresDasCausas, maiores, ocorrencias, variacoes, visaoGeral } from '@/lib/medidas'
import {
  citar,
  dolares,
  formatar,
  type Parte,
  pesoDaCausa,
  preencher,
  type Referencia,
} from '@/lib/numeros'
import { nomear, nomearGrupo, nomearSegmento, type Textos } from '@/lib/textos'
import type { HipoteseRevisada, Idioma } from '@/lib/tipos'
import { Barra } from './Barra'
import { Barras } from './Barras'
import { Hipoteses, type Rascunho, Revisao } from './Hipoteses'
import { type Abrir, Citado } from './Numero'

export const REPOSITORIO = 'https://github.com/igorazevedo3/metric-investigator'

export type Contexto = {
  textos: Textos
  idioma: Idioma
  /** Idioma em que o relatório foi escrito: pode não ser o da página. */
  idiomaDoTexto: Idioma
  estado: Estado
  /** Só as gravações têm história. Ao vivo, a conversa usa as palavras do agente. */
  historia: Historia | null
  abrir: Abrir
}

const porExtenso = (textos: Textos, n: number) => textos.quantas[n] ?? String(n)
const maiuscula = (texto: string) => texto.charAt(0).toUpperCase() + texto.slice(1)

function Titulo({ children }: { children: ReactNode }) {
  return <h2 tabIndex={-1}>{children}</h2>
}

const DIA = 86_400_000
/** Se os dois períodos são semanas inteiras. */
function ehSemana(...periodos: (string | string[] | undefined)[]): boolean {
  return periodos.every((periodo) => {
    const [inicio = '', fim = ''] = String(periodo).split('..')
    return Date.parse(fim) - Date.parse(inicio) === 6 * DIA
  })
}

export function Medida({ textos, idioma, estado, abrir }: Contexto) {
  const t = textos.medida
  const { comparacao } = visaoGeral(estado.evidencias)
  if (!comparacao) return null
  const { valores, parametros } = comparacao
  const citado = (chave: string, texto?: string): Parte => ({
    texto: texto ?? formatar(chave, valores[chave] ?? '', idioma),
    ref: { evidencia: comparacao.id, chave },
  })
  const variacao = Number(valores.variacao_pct)
  const normal = valores.variacao_normal_max_pct
  const comum = typeof normal === 'number' && Math.abs(variacao) <= normal
  const metrica = String(parametros.metrica)
  const semPct = (chave: string) =>
    citado(chave, formatar(chave, valores[chave] ?? '', idioma).replace('%', ''))
  const conversao = metrica === 'conversao'
  const maximo = Math.max(Math.abs(variacao), Number(normal ?? 0), 1)
  return (
    <>
      <Titulo>
        <Citado
          textos={textos}
          abrir={abrir}
          partes={preencher(comum ? t.normal : variacao < 0 ? t.queda : t.alta, {
            variacao: citado('variacao_pct'),
            periodo: ehSemana(parametros.base, parametros.atual) ? t.semana : '',
          })}
        />
      </Titulo>
      <p>
        <Citado
          textos={textos}
          abrir={abrir}
          partes={preencher(
            (conversao ? t.conversao : t.outras) + (normal === undefined ? '' : t.oscila),
            {
              metrica: maiuscula(nomear(textos, metrica)),
              antes: conversao ? semPct('valor_base_pct') : citado('valor_base_pct'),
              depois: conversao ? semPct('valor_atual_pct') : citado('valor_atual_pct'),
              normal: citado('variacao_normal_max_pct'),
            },
          )}
        />
      </p>
      {typeof normal === 'number' && (
        <Barras
          textos={textos}
          idioma={idioma}
          maximo={maximo}
          cores={{ atual: 'total' }}
          medidas={[
            {
              nome: 'comum',
              rotulo: t.comum,
              valor: normal,
              escrito: `${t.ate} ${formatar('variacao_pct', normal, idioma)}`,
              ref: { evidencia: comparacao.id, chave: 'variacao_normal_max_pct' },
            },
            {
              nome: 'atual',
              rotulo: t.esta,
              valor: variacao,
              ref: { evidencia: comparacao.id, chave: 'variacao_pct' },
            },
          ]}
          abrir={abrir}
        />
      )}
    </>
  )
}

const DESTAQUES = 6

export function Onde({ textos, idioma, estado, historia, abrir }: Contexto) {
  const t = textos.onde
  const { eventos, dimensoes, funil } = visaoGeral(estado.evidencias)
  const destaques = maiores(estado.evidencias, DESTAQUES)
  const [maior] = destaques
  if (!maior) return null
  const cores = coresDasCausas(estado.relatorio)
  const lista = eventos ? ocorrencias(eventos) : []
  const grupos = [
    ...dimensoes.map((d) => ({ d, titulo: nomear(textos, String(d.parametros.dimensao)) })),
    ...(funil ? [{ d: funil, titulo: t.funil }] : []),
  ].map(({ d, titulo }) => ({
    id: d.id,
    titulo,
    medidas: variacoes(d).map((m) => ({ ...m, rotulo: nomear(textos, m.nome) })),
  }))
  const maximo = Math.max(1, ...grupos.flatMap((g) => g.medidas.map((m) => Math.abs(m.valor))))
  const total = dimensoes.flatMap(variacoes).length
  return (
    <>
      <Titulo>
        {historia ? (
          historia.onde
        ) : (
          <Citado
            textos={textos}
            abrir={abrir}
            partes={preencher(t.titulo, {
              grupo: nomearGrupo(textos, maior.nome),
              variacao: { texto: formatar('variacao_pct', maior.valor, idioma), ref: maior.ref },
            })}
          />
        )}
      </Titulo>
      <Barras
        textos={textos}
        idioma={idioma}
        maximo={maximo}
        cores={cores}
        medidas={destaques.map((m) => ({ ...m, rotulo: nomearGrupo(textos, m.nome) }))}
        abrir={abrir}
      />
      {lista.length > 0 && (
        <div className="ocorrencias">
          <p>{t.eventos}</p>
          <ul>
            {lista.map((o) => (
              <li key={o.ref.chave}>
                <time dateTime={o.data}>{formatar('data', o.data, idioma)}</time>
                {historia?.eventos[o.tipo] ?? o.descricao}
              </li>
            ))}
          </ul>
        </div>
      )}
      <details className="mais">
        <summary>{t.todos.replace('{n}', String(total))}</summary>
        <div className="grade">
          {grupos.map((g) => (
            <Barras
              key={g.id}
              textos={textos}
              idioma={idioma}
              titulo={g.titulo}
              medidas={g.medidas}
              maximo={maximo}
              cores={cores}
              abrir={abrir}
            />
          ))}
        </div>
      </details>
    </>
  )
}

export function Suspeitas({
  textos,
  estado,
  historia,
  rascunho,
  decidir,
}: Contexto & {
  rascunho: RefObject<Rascunho | null>
  decidir: (acao: 'aprovar' | 'cancelar', h: HipoteseRevisada[]) => void
}) {
  const t = textos.suspeitas
  const doAgente = estado.hipoteses.filter((h) => h.origem === 'agente')
  const testadas = new Set([
    ...estado.passos.flatMap((p) => p.hipoteses),
    ...(estado.relatorio?.avaliacoes.map((a) => a.hipotese_id) ?? []),
  ])
  const n = doAgente.length
  return (
    <>
      <Titulo>{n === 1 ? t.uma : t.varias.replace('{n}', porExtenso(textos, n))}</Titulo>
      {historia ? (
        <>
          <ol className="suspeitas">
            {doAgente.map((h) => (
              <li key={h.id}>
                {historia.suspeitas[`${h.dimensao}=${h.segmento}`]?.texto ?? h.descricao}
              </li>
            ))}
          </ol>
          <p className="nota">{t.gravada}</p>
        </>
      ) : estado.fase === 'aguardando' ? (
        <>
          <p className="nota">{t.pedir}</p>
          <Revisao
            textos={textos}
            hipoteses={estado.hipoteses}
            rascunho={rascunho}
            decidir={decidir}
          />
        </>
      ) : (
        <Hipoteses textos={textos} hipoteses={estado.hipoteses} testadas={testadas} />
      )}
    </>
  )
}

export function Resposta({ textos, idioma, idiomaDoTexto, estado, historia, abrir }: Contexto) {
  const t = textos.resposta
  const r = textos.relatorio
  const { relatorio, evidencias, uso, passos } = estado
  if (!relatorio) return null
  const citado = citar(relatorio, evidencias, idiomaDoTexto)
  const papeis: Record<string, string> = r.papeis
  const desfechos: Record<string, string> = r.desfechos
  const ferramentas: Record<string, string> = textos.evidencia.ferramentas
  const variacao = evidencias.E1?.valores.variacao_pct
  const mostrar = (partes: Parte[]) => <Citado textos={textos} partes={partes} abrir={abrir} />
  const causas = relatorio.causas.map((causa) => {
    const alvo = relatorio.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)?.segmento
    const segmento = alvo ? `${alvo.dimensao}=${alvo.valor}` : ''
    return { ...causa, segmento, ref: pesoDaCausa(causa, segmento, evidencias) }
  })
  const peso = (causa: (typeof causas)[number], ref: Referencia): Parte => ({
    texto: formatar('peso_pct', 100 * causa.peso, idioma),
    ref,
  })
  const frases = causas.flatMap((causa) => {
    const frase = historia?.causas[causa.segmento]?.frase
    return frase && causa.ref ? [preencher(frase, { peso: peso(causa, causa.ref) })] : []
  })
  const [primeiro] = citado.passos
  const motivos: Record<string, string> = r.motivos
  const descartadas = relatorio.avaliacoes.filter((a) => a.status !== 'sustentada')
  // Depois de recarregar, falta o tempo da primeira parte, e o total seria falso.
  const medido = passos[0]?.nome === 'interpretar'
  const consumo = (medido ? t.consumo : t.consumoSemTempo)
    .replace('{segundos}', String(Math.round(estado.ms / 1000)))
    .replace('{custo}', dolares(uso.custo_usd, idioma))
  const analises = Object.values(evidencias)
  return (
    <>
      <div className="cartao">
        {relatorio.desfecho !== 'causa_encontrada' && (
          <p className="desfecho">{desfechos[relatorio.desfecho] ?? relatorio.desfecho}</p>
        )}
        <Titulo>
          {frases.length
            ? frases.map((frase, i) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: o texto não muda depois de pronto
                <span key={i}>{mostrar(frase)} </span>
              ))
            : mostrar(citado.titulo)}
        </Titulo>
        {!frases.length && (
          <p>
            {mostrar(
              // O texto da API diz "veja abaixo", que só vale no relatório completo.
              relatorio.desfecho === 'inconclusivo' && typeof variacao === 'number'
                ? preencher(t.inconclusivo, {
                    variacao: {
                      texto: formatar('variacao_pct', variacao, idioma),
                      ref: { evidencia: 'E1', chave: 'variacao_pct' },
                    },
                  })
                : citado.resumo,
            )}
          </p>
        )}
        {typeof variacao === 'number' && relatorio.avaliacoes.length > 0 && (
          <Barra
            textos={textos}
            idioma={idioma}
            total={formatar('variacao_pct', variacao, idioma)}
            fatias={causas.flatMap(({ segmento, peso: parte, ref }) =>
              ref ? [{ segmento, peso: 100 * parte, abrir: () => abrir(ref) }] : [],
            )}
          />
        )}
        {primeiro && (
          <p>
            <strong>{t.primeiroPasso}</strong> {mostrar(primeiro)}
          </p>
        )}
      </div>
      {causas.length > 0 && <p className="nota">{t.limite}</p>}
      <p>
        {t.fim[relatorio.desfecho]} {uso.chamadas > 0 && consumo}
      </p>
      {analises.length > 0 && (
        <details className="mais">
          <summary>{t.completo}</summary>
          <div className="relatorio">
            <h3>{mostrar(citado.titulo)}</h3>
            <p>{mostrar(citado.resumo)}</p>
            {causas.map((causa, i) => (
              <div key={causa.hipotese_id}>
                <p className="papel">
                  <span className={`amostra causa-${i + 1}`} aria-hidden="true" />
                  {papeis[causa.papel]}: {nomearSegmento(textos, causa.segmento)}
                  {causa.ref && <>, {mostrar([peso(causa, causa.ref)])}</>}
                </p>
                <p>{mostrar(citado.explicacoes[causa.hipotese_id] ?? [])}</p>
              </div>
            ))}
            {descartadas.length > 0 && (
              <div>
                <h3>{r.descartadas}</h3>
                <ul className="proximos">
                  {descartadas.map((a) => (
                    <li key={a.hipotese_id}>
                      {estado.hipoteses.find((h) => h.id === a.hipotese_id)?.descricao}{' '}
                      <strong>{motivos[a.motivo] ?? a.motivo}</strong>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {citado.passos.length > 0 && (
              <div>
                <h3>{r.passos}</h3>
                <ul className="proximos">
                  {citado.passos.map((passo, i) => (
                    // biome-ignore lint/suspicious/noArrayIndexKey: a lista não muda depois de pronta
                    <li key={i}>{mostrar(passo)}</li>
                  ))}
                </ul>
              </div>
            )}
            <div>
              <h3>
                {r.todas} ({analises.length})
              </h3>
              <ul className="analises">
                {analises.map((e) => (
                  <li key={e.id}>
                    <button
                      type="button"
                      className="ligacao"
                      onClick={() => abrir({ evidencia: e.id, chave: '' })}
                    >
                      {ferramentas[e.ferramenta] ?? e.ferramenta}
                    </button>{' '}
                    <code>{e.id}</code>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </details>
      )}
    </>
  )
}

const ETAPAS = [
  ['entende', 'llm'],
  ['mede', 'codigo'],
  ['suspeita', 'llm'],
  ['aprova', 'voce'],
  ['testa', 'ambos'],
  ['escreve', 'llm'],
  ['confere', 'codigo'],
] as const

const FEITO_COM = 'LangGraph, LangChain, LangSmith, FastAPI, Next.js, Supabase'

// Resultados de evals/README.md. Um teste confere que são os mesmos.
export const ACERTOS = { agente: 75, chamada: 54, total: 75 }

export function Construcao({ textos }: { textos: Textos }) {
  const t = textos.construcao
  const linhas = [
    { nome: t.agente, acertos: ACERTOS.agente, cor: 1 },
    { nome: t.chamada, acertos: ACERTOS.chamada, cor: 0 },
  ]
  return (
    <>
      <Titulo>{t.titulo}</Titulo>
      <ol className="arquitetura">
        {ETAPAS.map(([etapa, quem]) => (
          <li key={etapa}>
            <span>{t.etapas[etapa]}</span>
            <span className={`quem ${quem}`}>{t.quem[quem]}</span>
          </li>
        ))}
      </ol>
      <p>{t.confere}</p>
      <h3 className="grande">{t.pergunta}</h3>
      <p>{t.medicao}</p>
      <ul className="acertos">
        {linhas.map(({ nome, acertos, cor }) => (
          <li key={nome}>
            <span>{nome}</span>
            <span aria-hidden="true">
              <span
                className={`medida causa-${cor}`}
                style={{ width: `${(100 * acertos) / ACERTOS.total}%` }}
              />
            </span>
            <strong>
              {acertos}/{ACERTOS.total}
            </strong>
          </li>
        ))}
      </ul>
      <p>{t.custo}</p>
      <p className="nota">
        {t.ressalva} <a href={`${REPOSITORIO}/blob/main/evals/README.md`}>{t.casos}</a>
      </p>
      <div className="autoria">
        <h3 className="grande">Igor Azevedo</h3>
        <p>{t.papel}</p>
        <p>
          <code>{FEITO_COM}</code>
        </p>
        <nav>
          <a href={REPOSITORIO}>{t.codigo}</a>
          <a href="https://www.linkedin.com/in/igor-vaz/">LinkedIn</a>
          <a href="https://github.com/igorazevedo3">GitHub</a>
        </nav>
      </div>
    </>
  )
}
