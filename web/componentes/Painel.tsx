'use client'

import { type ReactNode, useEffect, useRef, useState } from 'react'
import type { Estado } from '@/lib/estado'
import { ETAPAS, type Etapa, etapaAtual, situacao } from '@/lib/etapas'
import { periodo, type Referencia } from '@/lib/numeros'
import { nomear, type Textos } from '@/lib/textos'
import type { HipoteseRevisada, Idioma } from '@/lib/tipos'
import { Etapas } from './Etapas'
import { Evidencia } from './Evidencia'
import { Hipoteses, Revisao } from './Hipoteses'
import { Medicao } from './Medicao'
import { Relatorio } from './Relatorio'
import { Testes } from './Testes'

function Espera() {
  return (
    <div className="espera" aria-hidden="true">
      <span />
      <span />
      <span />
    </div>
  )
}

/** Uma investigação, gravada ou ao vivo. Só o conteúdo da etapa muda, e a moldura não se move. */
export function Painel({
  textos,
  idioma,
  idiomaDoTexto,
  pergunta,
  cabecalho,
  estado,
  vista,
  ver,
  decidir,
}: {
  textos: Textos
  idioma: Idioma
  idiomaDoTexto: Idioma
  pergunta: string
  cabecalho: ReactNode
  estado: Estado
  vista: Etapa
  ver: (etapa: Etapa) => void
  decidir?: (acao: 'aprovar' | 'cancelar', hipoteses: HipoteseRevisada[]) => void
}) {
  const [foco, setFoco] = useState<Referencia | null>(null)
  const moldura = useRef<HTMLDivElement>(null)
  const t = textos.execucao
  const { relatorio, evidencias } = estado
  const visiveis = ETAPAS.filter((e) => ['feita', 'atual'].includes(situacao(estado, e)))
  const posicao = visiveis.indexOf(vista)
  const anterior = visiveis[posicao - 1]
  const proxima = visiveis[posicao + 1]
  const testadas = new Set([
    ...estado.passos.flatMap((p) => p.hipoteses),
    ...(relatorio?.avaliacoes.map((a) => a.hipotese_id) ?? []),
  ])

  // A página só rola depois de um clique, e só se o começo do painel tiver saído da tela.
  function mostrarTopo() {
    const topo = moldura.current
    if (topo && topo.getBoundingClientRect().top < 0) topo.scrollIntoView({ block: 'start' })
  }
  function irPara(etapa: Etapa) {
    ver(etapa)
    mostrarTopo()
    requestAnimationFrame(() =>
      moldura.current?.querySelector<HTMLElement>('h2')?.focus({ preventScroll: true }),
    )
  }

  // A pausa pede uma ação: o leitor de tela e o teclado vão até ela, sem mover a página.
  const pausada = estado.fase === 'aguardando' && vista === 'hipoteses'
  useEffect(() => {
    if (pausada) moldura.current?.querySelector('h2')?.focus({ preventScroll: true })
  }, [pausada])

  // Só começa a rodar quando a pessoa envia ou aprova, em geral no fim de um formulário.
  const rodando = estado.fase === 'rodando'
  // biome-ignore lint/correctness/useExhaustiveDependencies: só quando começa a rodar
  useEffect(() => {
    if (rodando) mostrarTopo()
  }, [rodando])

  const medida = evidencias.E1
  const titulos: Record<Etapa, [string, string]> = {
    pergunta: [textos.pergunta.titulo, textos.pergunta.texto],
    medicao: [textos.medida.titulo, textos.medida.texto],
    hipoteses: [
      textos.hipoteses.titulo,
      estado.fase === 'aguardando' ? textos.hipoteses.pedir : textos.hipoteses.texto,
    ],
    testes: [textos.testes.titulo, textos.testes.texto],
    relatorio: ['', ''],
  }
  const conteudo: Record<Etapa, ReactNode> = {
    pergunta: medida && (
      <dl className="entendido">
        <div>
          <dt>{textos.pergunta.metrica}</dt>
          <dd>{nomear(textos, String(medida.parametros.metrica))}</dd>
        </div>
        <div>
          <dt>{textos.pergunta.antes}</dt>
          <dd>{periodo(String(medida.parametros.base), idioma)}</dd>
        </div>
        <div>
          <dt>{textos.pergunta.depois}</dt>
          <dd>{periodo(String(medida.parametros.atual), idioma)}</dd>
        </div>
      </dl>
    ),
    medicao: medida && <Medicao textos={textos} idioma={idioma} estado={estado} abrir={setFoco} />,
    hipoteses:
      estado.hipoteses.length > 0 &&
      (estado.fase === 'aguardando' && decidir ? (
        <Revisao textos={textos} hipoteses={estado.hipoteses} decidir={decidir} />
      ) : (
        <Hipoteses textos={textos} hipoteses={estado.hipoteses} testadas={testadas} />
      )),
    testes: testadas.size > 0 && (
      <Testes textos={textos} idioma={idioma} estado={estado} abrir={setFoco} />
    ),
    relatorio: relatorio && (
      <Relatorio
        textos={textos}
        idioma={idioma}
        idiomaDoTexto={idiomaDoTexto}
        estado={estado}
        relatorio={relatorio}
        abrir={setFoco}
        verTestes={() => irPara('testes')}
      />
    ),
  }
  const [titulo, texto] = titulos[vista]
  const falta = !conteudo[vista] && rodando && vista === etapaAtual(estado)

  return (
    <div ref={moldura} className="moldura">
      <header>
        <p className="pergunta">{pergunta}</p>
        <div className="origem">{cabecalho}</div>
      </header>
      <Etapas textos={textos} idioma={idioma} estado={estado} vista={vista} ver={irPara} />
      <div className="painel">
        <div className="conteudo" key={vista}>
          {titulo && (
            <>
              <h2 tabIndex={-1}>{titulo}</h2>
              <p className="apoio">{texto}</p>
            </>
          )}
          {conteudo[vista]}
          {falta && <Espera />}
        </div>
        {!rodando && (
          <div className="passagem">
            {anterior && (
              <button type="button" className="discreto" onClick={() => irPara(anterior)}>
                {t.anterior}: {t.nomes[anterior]}
              </button>
            )}
            {proxima && (
              <button type="button" className="discreto seguinte" onClick={() => irPara(proxima)}>
                {t.proxima}: {t.nomes[proxima]}
              </button>
            )}
          </div>
        )}
      </div>
      <Evidencia
        textos={textos}
        idioma={idioma}
        evidencia={foco ? (evidencias[foco.evidencia] ?? null) : null}
        foco={foco}
        fechar={() => setFoco(null)}
      />
    </div>
  )
}
