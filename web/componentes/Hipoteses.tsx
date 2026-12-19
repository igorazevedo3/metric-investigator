'use client'

import { type RefObject, useState } from 'react'
import type { Textos } from '@/lib/textos'
import type { Hipotese, HipoteseRevisada } from '@/lib/tipos'

const MAXIMO = 5

export type Rascunho = {
  linhas: { id: string; descricao: string; manter: boolean }[]
  nova: string
}

/** A lista pronta, depois da decisão. */
export function Hipoteses({
  textos,
  hipoteses,
  testadas,
}: {
  textos: Textos
  hipoteses: Hipotese[]
  testadas: Set<string>
}) {
  const t = textos.hipoteses
  const origens = textos.testes.origens
  return (
    <ul className="lista">
      {hipoteses
        .filter((h) => h.origem === 'agente' || h.origem === 'pessoa')
        .map((h) => (
          <li key={h.id} className={testadas.has(h.id) ? '' : 'fora'}>
            <span>{h.descricao}</span>
            <span className="selo">
              {testadas.has(h.id) ? (origens[h.origem] ?? t.aprovada) : t.removida}
            </span>
          </li>
        ))}
    </ul>
  )
}

/** A revisão: o agente só continua depois daqui. Quem envia é o botão da conversa. */
export function Revisao({
  textos,
  hipoteses,
  rascunho,
  decidir,
}: {
  textos: Textos
  hipoteses: Hipotese[]
  /** Guarda o que a pessoa escreveu, para a revisão voltar igual se o envio falhar. */
  rascunho: RefObject<Rascunho | null>
  decidir: (acao: 'aprovar' | 'cancelar', hipoteses: HipoteseRevisada[]) => void
}) {
  const t = textos.hipoteses
  const [linhas, setLinhas] = useState(
    () =>
      rascunho.current?.linhas ??
      hipoteses.map((h) => ({ id: h.id, descricao: h.descricao, manter: true })),
  )
  const [nova, setNova] = useState(rascunho.current?.nova ?? '')
  const mudar = (id: string, parte: { descricao?: string; manter?: boolean }) =>
    setLinhas(linhas.map((l) => (l.id === id ? { ...l, ...parte } : l)))

  const escolhidas: HipoteseRevisada[] = linhas
    .filter((l) => l.manter && l.descricao.trim())
    .map(({ id, descricao }) => ({ id, descricao: descricao.trim() }))
  const cabeMais = escolhidas.length < MAXIMO
  if (nova.trim() && cabeMais) escolhidas.push({ descricao: nova.trim() })

  return (
    <form
      id="revisao"
      className="revisao"
      onSubmit={(evento) => {
        evento.preventDefault()
        if (!escolhidas.length) return
        rascunho.current = { linhas, nova }
        decidir('aprovar', escolhidas)
      }}
    >
      <ul>
        {linhas.map((linha) => (
          <li key={linha.id} className={linha.manter ? '' : 'fora'}>
            <input
              type="checkbox"
              checked={linha.manter}
              aria-label={`${t.manter}: ${linha.descricao}`}
              onChange={(e) => mudar(linha.id, { manter: e.target.checked })}
            />
            <textarea
              value={linha.descricao}
              aria-label={t.editar}
              rows={2}
              maxLength={200}
              disabled={!linha.manter}
              onChange={(e) => mudar(linha.id, { descricao: e.target.value })}
            />
          </li>
        ))}
      </ul>
      <label className="campo">
        {t.nova}
        <input
          type="text"
          value={nova}
          maxLength={200}
          disabled={!cabeMais}
          placeholder={t.novaExemplo}
          onChange={(e) => setNova(e.target.value)}
        />
      </label>
      {!escolhidas.length && <p role="alert">{t.nenhuma}</p>}
      <button type="button" className="ligacao" onClick={() => decidir('cancelar', [])}>
        {t.cancelar}
      </button>
    </form>
  )
}
