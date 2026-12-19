import type { Cenarios } from '@/lib/api'
import type { Textos } from '@/lib/textos'

export type Pedido = { cenario: string; pergunta: string }

export function AoVivo({
  textos,
  cenarios,
  pedido,
  aviso,
  investigar,
}: {
  textos: Textos
  cenarios: Cenarios | null
  pedido: Pedido | null
  aviso: string
  investigar: (pedido: Pedido) => void
}) {
  const t = textos.aoVivo
  const desligado = cenarios !== null && !cenarios.ao_vivo
  return (
    <div className="moldura simples">
      <div className="conteudo">
        <h2>{t.titulo}</h2>
        {aviso && (
          <p className="aviso" role="alert">
            {aviso}
          </p>
        )}
        <p className="apoio">{desligado ? t.desligado : t.texto}</p>
        {!desligado && (
          <form
            onSubmit={(evento) => {
              evento.preventDefault()
              const dados = new FormData(evento.currentTarget)
              investigar({
                cenario: String(dados.get('cenario')),
                pergunta: String(dados.get('pergunta')).trim(),
              })
            }}
          >
            <label className="campo">
              {t.cenario}
              <select name="cenario" defaultValue={pedido?.cenario} key={cenarios ? 'sim' : 'nao'}>
                {(cenarios?.cenarios ?? []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {t.nomes[c.id] ?? c.nome}
                  </option>
                ))}
              </select>
            </label>
            <label className="campo">
              {t.pergunta}
              <textarea
                name="pergunta"
                rows={2}
                minLength={5}
                maxLength={300}
                required
                defaultValue={pedido?.pergunta ?? t.perguntaPadrao}
                aria-describedby="aviso-pergunta"
              />
            </label>
            <p id="aviso-pergunta" className="nota">
              {t.aviso}
            </p>
            <button type="submit" className="principal" disabled={!cenarios}>
              {t.enviar}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
