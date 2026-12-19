import type { Estado } from '@/lib/estado'
import { duracao, ETAPAS, type Etapa, situacao } from '@/lib/etapas'
import { formatar } from '@/lib/numeros'
import { nomear, type Textos } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'

function resumo(textos: Textos, idioma: Idioma, estado: Estado, etapa: Etapa): string {
  const { evidencias, hipoteses, relatorio } = estado
  const medida = evidencias.E1
  if (etapa === 'pergunta') return medida ? nomear(textos, String(medida.parametros.metrica)) : ''
  if (etapa === 'medicao') {
    const variacao = medida?.valores.variacao_pct
    return variacao === undefined ? '' : formatar('variacao_pct', variacao, idioma)
  }
  if (etapa === 'hipoteses') {
    const total = hipoteses.filter((h) => h.origem === 'agente').length
    return total ? String(total) : ''
  }
  if (!relatorio) return ''
  if (etapa === 'testes') {
    const certas = relatorio.avaliacoes.filter((a) => a.status === 'sustentada').length
    return `${certas}/${relatorio.avaliacoes.length}`
  }
  return ''
}

function tempo(segundos: number, idioma: Idioma): string {
  const [valor, sinal] = segundos < 0.1 ? [0.1, '< '] : [segundos, '']
  const casas = { minimumFractionDigits: 1, maximumFractionDigits: 1 }
  return `${sinal}${valor.toLocaleString(idioma === 'pt' ? 'pt-BR' : 'en-US', casas)} s`
}

/** As cinco etapas, sempre à vista: onde está, o que já foi e o que falta. */
export function Etapas({
  textos,
  idioma,
  estado,
  vista,
  ver,
}: {
  textos: Textos
  idioma: Idioma
  estado: Estado
  vista: Etapa
  ver: (etapa: Etapa) => void
}) {
  const t = textos.execucao
  return (
    <nav className="etapas" aria-label={t.navegacao}>
      <ol>
        {ETAPAS.map((etapa) => {
          const estadoDaEtapa = situacao(estado, etapa)
          const segundos = duracao(estado, etapa)
          const trabalhando = estado.fase === 'rodando' && estadoDaEtapa === 'atual'
          return (
            <li key={etapa}>
              <button
                type="button"
                className={`${estadoDaEtapa} ${trabalhando ? 'trabalhando' : ''}`}
                aria-current={etapa === vista ? 'step' : undefined}
                disabled={estadoDaEtapa === 'depois' || estadoDaEtapa === 'pulada'}
                onClick={() => ver(etapa)}
              >
                <span className="marca-da-etapa" aria-hidden="true" />
                <span className="nome">{t.nomes[etapa]}</span>
                <span className="saldo">{resumo(textos, idioma, estado, etapa)}</span>
                <span className="quem">
                  {estadoDaEtapa === 'pulada'
                    ? t.pulada
                    : segundos === null || trabalhando
                      ? t.quem[etapa]
                      : `${t.quem[etapa]}, ${tempo(segundos, idioma)}`}
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
