'use client'

import { useEffect, useRef } from 'react'
import { formatar, periodo, type Referencia } from '@/lib/numeros'
import { nomear, nomearSegmento, type Textos } from '@/lib/textos'
import type { Idioma, Evidencia as TipoEvidencia, Valor } from '@/lib/tipos'

export function Evidencia({
  textos,
  idioma,
  evidencia,
  foco,
  fechar,
}: {
  textos: Textos
  idioma: Idioma
  evidencia: TipoEvidencia | null
  foco: Referencia | null
  fechar: () => void
}) {
  const dialogo = useRef<HTMLDialogElement>(null)
  const t = textos.evidencia
  const chaves: Record<string, string> = t.chaves
  const parametros: Record<string, string> = t.parametros
  const ferramentas: Record<string, string> = t.ferramentas

  useEffect(() => {
    if (!evidencia) return
    // O <dialog> nativo prende o foco, fecha com Esc e devolve o foco ao número clicado.
    dialogo.current?.showModal()
    dialogo.current?.querySelector('tr[data-foco]')?.scrollIntoView({ block: 'center' })
  }, [evidencia])

  const contribuicao = evidencia?.ferramenta === 'medir_contribuicao'
  // "mobile.variacao_pct" é a variação do item "mobile". Em causas e eventos, o item é um número.
  const item = (chave: string) => {
    const corte = chave.lastIndexOf('.')
    const dono = corte < 0 ? '' : chave.slice(0, corte)
    const segmento = evidencia?.valores[`${dono}.segmento`]
    const nome =
      contribuicao && typeof segmento === 'string'
        ? nomearSegmento(textos, segmento)
        : nomear(textos, dono)
    const medida = chave.slice(corte + 1)
    return { nome, medida: chaves[medida] ?? nomear(textos, medida) }
  }
  const valor = (chave: string, bruto: Valor) => {
    const texto = formatar(chave, bruto, idioma)
    return typeof bruto === 'string' && !chave.endsWith('descricao') ? nomear(textos, texto) : texto
  }
  const parametro = (bruto: string | string[]) => {
    if (Array.isArray(bruto)) return bruto.map((b) => nomearSegmento(textos, b)).join(', ')
    return bruto.includes('..') ? periodo(bruto, idioma) : nomear(textos, bruto)
  }

  return (
    <dialog ref={dialogo} className="evidencia" aria-labelledby="titulo-evidencia" onClose={fechar}>
      {evidencia && (
        <>
          <header>
            <h2 id="titulo-evidencia">{t.titulo}</h2>
            <form method="dialog">
              <button type="submit" className="discreto">
                {t.fechar}
              </button>
            </form>
          </header>
          <p className="ferramenta">
            {ferramentas[evidencia.ferramenta] ?? evidencia.ferramenta} <code>{evidencia.id}</code>
          </p>
          <dl>
            {Object.entries(evidencia.parametros).map(([nome, bruto]) => (
              <div key={nome}>
                <dt>{parametros[nome] ?? nome}</dt>
                <dd>{parametro(bruto)}</dd>
              </div>
            ))}
          </dl>
          <table>
            <thead>
              <tr>
                <th scope="col">{t.item}</th>
                <th scope="col">{t.valor}</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(evidencia.valores).map(([chave, bruto]) => {
                // O segmento já dá nome às linhas da causa.
                if (contribuicao && chave.endsWith('.segmento')) return null
                const { nome, medida } = item(chave)
                return (
                  <tr key={chave} data-foco={foco?.chave === chave || undefined}>
                    <th scope="row">
                      {nome && <strong>{nome}</strong>} {medida}
                    </th>
                    <td>{valor(chave, bruto)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          <p className="limite">{t.calculado}</p>
        </>
      )}
    </dialog>
  )
}
