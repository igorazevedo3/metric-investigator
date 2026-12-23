import type { Cenarios } from '@/lib/api'
import type { Textos } from '@/lib/textos'
import { CampoChave } from './CampoChave'

export type Pedido = { cenario: string; pergunta: string }

export function AoVivo({
  textos,
  cenarios,
  pedido,
  aviso,
  chave,
  mudarChave,
  pedirChave,
  investigar,
}: {
  textos: Textos
  cenarios: Cenarios | null
  pedido: Pedido | null
  aviso: string
  chave: string
  mudarChave: (chave: string) => void
  pedirChave: boolean
  investigar: (pedido: Pedido) => void
}) {
  const t = textos.aoVivo
  // Sem a chave da demo, ainda dá para investigar com a de quem visita.
  const desligado = cenarios !== null && !cenarios.ao_vivo
  const propria = chave.trim() !== ''
  return (
    <section className="ao-vivo">
      <h1>{t.titulo}</h1>
      {aviso && (
        <p className="aviso" role="alert">
          {aviso}
        </p>
      )}
      <p className="apoio">{desligado ? t.desligado : t.texto}</p>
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
          {propria ? t.avisoPropria : t.aviso}
        </p>
        <CampoChave
          textos={textos}
          chave={chave}
          mudar={mudarChave}
          aberto={pedirChave || desligado || propria}
        />
        <button type="submit" className="principal" disabled={!cenarios || (desligado && !propria)}>
          {propria ? t.enviarPropria : t.enviar}
        </button>
      </form>
    </section>
  )
}
