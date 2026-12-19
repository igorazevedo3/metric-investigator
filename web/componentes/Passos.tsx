import type { Estado } from '@/lib/estado'
import type { Textos } from '@/lib/textos'

const FEITO_PELO_LLM = new Set([
  'interpretar',
  'propor_hipoteses',
  'testar_hipotese',
  'novas_hipoteses',
  'analise_direcionada',
  'redigir',
])

export function Passos({ textos, estado }: { textos: Textos; estado: Estado }) {
  if (!estado.passos.length) return null
  const t = textos.execucao
  const nomes: Record<string, string> = t.etapas
  return (
    <section className="passos">
      <h3>{estado.fase === 'concluida' ? t.passosFeitos : t.passos}</h3>
      <ol aria-live="polite">
        {estado.passos.map((passo, i) => {
          const atual = estado.fase === 'rodando' && i === estado.passos.length - 1
          const llm = FEITO_PELO_LLM.has(passo.nome)
          return (
            // Os passos só entram no fim da lista, então a posição identifica cada um.
            // biome-ignore lint/suspicious/noArrayIndexKey: a mesma etapa pode repetir
            <li key={i} aria-current={atual ? 'step' : undefined}>
              <span className="nome">{nomes[passo.nome] ?? passo.nome}</span>
              <span className={llm ? 'quem llm' : 'quem'}>{llm ? t.quem.llm : t.quem.codigo}</span>
              {passo.analises > 0 && (
                <span className="contagem">
                  {passo.analises} {passo.analises === 1 ? t.analises.um : t.analises.varios}
                </span>
              )}
            </li>
          )
        })}
      </ol>
    </section>
  )
}
