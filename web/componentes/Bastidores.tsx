'use client'

import { useEffect, useRef } from 'react'
import { contar, registro, type Turno } from '@/lib/conversa'
import type { Estado } from '@/lib/estado'
import type { Historia } from '@/lib/historias'
import { dolares, formatar, periodo } from '@/lib/numeros'
import { nomear, type Textos } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'

type Linha = { quem: string; fez: string; detalhe?: string; lista?: string[] }
type Props = { textos: Textos; idioma: Idioma; estado: Estado; historia: Historia | null }

/** Quem fez o quê para responder a uma mensagem: LLM, código ou grafo. */
function linhas({ textos, idioma, estado, historia }: Props, turno: Turno): Linha[] {
  const t = textos.bastidores
  const { llm, codigo, grafo } = t.quem
  const feito = registro(estado, turno)
  const com = (modelo: string, n: number) => modelo.replace('{n}', String(n))
  switch (turno) {
    case 'medida': {
      const p = estado.evidencias.E1?.parametros
      if (!p) return []
      const detalhe = t.contra
        .replace('{metrica}', nomear(textos, String(p.metrica)))
        .replace('{base}', periodo(String(p.base), idioma))
        .replace('{atual}', periodo(String(p.atual), idioma))
      const ferramentas = feito.doCodigo
      return [
        { quem: llm, fez: t.traduziu, detalhe },
        { quem: codigo, fez: com(t.mediu, ferramentas.length), detalhe: contar(ferramentas) },
      ]
    }
    case 'onde':
      return [{ quem: codigo, fez: t.jaTinha, detalhe: 'decompor_dimensao, listar_eventos' }]
    case 'suspeitas': {
      const propostas = estado.hipoteses.filter((h) => h.origem === 'agente')
      const n = propostas.length
      return [
        {
          quem: llm,
          fez: n === 1 ? t.proposUma : com(t.propos, n),
          detalhe: 'propor_hipoteses',
          ...(historia && { lista: [t.original, ...propostas.map((h) => h.descricao)] }),
        },
        { quem: grafo, fez: t.pausou, detalhe: 'LangGraph: interrupt + checkpoint' },
      ]
    }
    case 'testes': {
      const segunda = feito.passos.includes('novas_hipoteses')
      return [
        { quem: llm, fez: com(t.escolheu, feito.doLLM.length), detalhe: contar(feito.doLLM) },
        ...(segunda ? [{ quem: llm, fez: t.segunda, detalhe: 'novas_hipoteses' }] : []),
        {
          quem: codigo,
          fez: com(t.avaliou, feito.doCodigo.length),
          detalhe: contar(feito.doCodigo),
        },
      ]
    }
    case 'resposta': {
      const referencias = estado.relatorio?.referencias ?? []
      // Sem causa, quem escreve é o código. Uma tela restaurada não diz os passos, mas diz as causas.
      if (!estado.relatorio?.causas.length) return [{ quem: codigo, fez: t.semLLM }]
      return [
        { quem: llm, fez: t.redigiu, detalhe: `redigir: {{${referencias[0]}}}` },
        { quem: codigo, fez: com(t.conferiu, referencias.length), detalhe: 'verificar' },
      ]
    }
    case 'construcao':
      return [
        { quem: 'LangGraph', fez: t.langgraph, detalhe: 'FastAPI + SSE, Supabase, Vercel' },
        { quem: 'LangSmith', fez: t.langsmith, detalhe: t.casos },
      ]
  }
}

function Linhas({ turno, ...props }: Props & { turno: Turno }) {
  return (
    <ul className="feitos">
      {linhas(props, turno).map(({ quem, fez, detalhe, lista }) => (
        <li key={fez}>
          <strong>{quem}</strong> {fez}
          {detalhe && <code>{detalhe}</code>}
          {lista?.map((texto) => (
            <span key={texto} className="citado">
              {texto}
            </span>
          ))}
        </li>
      ))}
    </ul>
  )
}

function Medidor({ estado, turno, idioma }: { estado: Estado; turno: Turno; idioma: Idioma }) {
  const { segundos, chamadas, custo_usd } = registro(estado, turno)
  if (segundos === null) return null
  return (
    <code>
      {formatar('_pct', segundos, idioma).replace('%', ' s')}
      {chamadas > 0 && `, ${dolares(custo_usd, idioma)}`}
    </code>
  )
}

/** Recolhido em cada mensagem. No celular, o modo técnico abre todos. */
export function Bastidores({ aberto, ...props }: Props & { turno: Turno; aberto: boolean }) {
  return (
    <details className="bastidores" open={aberto}>
      <summary>{props.textos.bastidores.ver}</summary>
      <div>
        <Medidor {...props} />
        <Linhas {...props} />
      </div>
    </details>
  )
}

/** O painel do modo técnico, que acompanha a conversa. */
export function Painel({ turnos, ...props }: Props & { turnos: Turno[] }) {
  const { textos, idioma, estado } = props
  const t = textos.bastidores
  const painel = useRef<HTMLElement>(null)
  const n = turnos.length

  // Só muda de lugar junto com a conversa, depois de um clique.
  useEffect(() => {
    const ultimo = n ? painel.current?.querySelector<HTMLElement>('ol > li:last-child') : null
    if (ultimo && painel.current) painel.current.scrollTop = ultimo.offsetTop - 16
  }, [n])

  return (
    // biome-ignore lint/a11y/noNoninteractiveTabindex: o painel rola, e o teclado precisa alcançar
    <aside ref={painel} className="lateral" aria-label={t.titulo} tabIndex={0}>
      <p className="grande">{t.titulo}</p>
      <p className="nota">{n ? t.texto : t.vazio}</p>
      <ol>
        {turnos.map((turno) => (
          <li key={turno}>
            <p>
              <strong>{t.etapas[turno]}</strong>
              <Medidor estado={estado} turno={turno} idioma={idioma} />
            </p>
            <Linhas {...props} turno={turno} />
          </li>
        ))}
      </ol>
      {turnos.includes('resposta') && estado.uso.chamadas > 0 && (
        <p className="nota">
          {t.total
            .replace('{chamadas}', String(estado.uso.chamadas))
            .replace('{analises}', String(Object.keys(estado.evidencias).length))
            .replace('{custo}', dolares(estado.uso.custo_usd, idioma))}
        </p>
      )}
    </aside>
  )
}
