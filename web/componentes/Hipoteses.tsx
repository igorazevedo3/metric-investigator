'use client'

import { useState } from 'react'
import type { Textos } from '@/lib/textos'
import type { Hipotese, HipoteseRevisada } from '@/lib/tipos'

const MAXIMO = 5

export function Hipoteses({
  textos,
  hipoteses,
  gravada,
  decidir,
}: {
  textos: Textos
  hipoteses: Hipotese[]
  gravada: boolean
  decidir: (acao: 'aprovar' | 'cancelar', hipoteses: HipoteseRevisada[]) => void
}) {
  const t = textos.hipoteses
  const [linhas, setLinhas] = useState(() =>
    hipoteses.map((h) => ({ id: h.id, descricao: h.descricao, manter: true })),
  )
  const [nova, setNova] = useState('')
  const mudar = (id: string, parte: { descricao?: string; manter?: boolean }) =>
    setLinhas(linhas.map((l) => (l.id === id ? { ...l, ...parte } : l)))

  const escolhidas: HipoteseRevisada[] = linhas
    .filter((l) => l.manter && l.descricao.trim())
    .map(({ id, descricao }) => ({ id, descricao: descricao.trim() }))
  const cabeMais = escolhidas.length < MAXIMO
  if (nova.trim() && cabeMais) escolhidas.push({ descricao: nova.trim() })

  return (
    <form
      className="hipoteses"
      onSubmit={(evento) => {
        evento.preventDefault()
        if (escolhidas.length) decidir('aprovar', escolhidas)
      }}
    >
      <p>{gravada ? t.gravada : t.pedir}</p>
      <ul>
        {linhas.map((linha) =>
          gravada ? (
            <li key={linha.id} className="fixa">
              {linha.descricao}
            </li>
          ) : (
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
          ),
        )}
      </ul>
      {!gravada && cabeMais && (
        <label className="campo">
          {t.nova}
          <input
            type="text"
            value={nova}
            maxLength={200}
            placeholder={t.novaExemplo}
            onChange={(e) => setNova(e.target.value)}
          />
        </label>
      )}
      {!escolhidas.length && <p role="alert">{t.nenhuma}</p>}
      <div className="acoes">
        <button type="submit" className="principal" disabled={!escolhidas.length}>
          {t.aprovar}
        </button>
        {!gravada && (
          <button type="button" className="discreto" onClick={() => decidir('cancelar', [])}>
            {t.cancelar}
          </button>
        )}
      </div>
    </form>
  )
}
