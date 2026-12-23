import { reproduzir } from '@/lib/estado'
import { MARCA, REPOSITORIO } from '@/lib/marca'
import { formatar } from '@/lib/numeros'
import { nomearSegmento, TEXTOS } from '@/lib/textos'
import { TEXTOS_LP } from '@/lib/textos-lp'
import type { Gravacao, Idioma } from '@/lib/tipos'
import { Topo } from './Topo'
import { TrocaIdioma } from './TrocaIdioma'

const arquivo = (caminho: string) => `${REPOSITORIO}/blob/main/${caminho}`

/** A apresentação do case. Os números da abertura saem da gravação, e não do texto. */
export function Apresentacao({ idioma, gravacao }: { idioma: Idioma; gravacao: Gravacao }) {
  const t = TEXTOS_LP[idioma]
  const textos = TEXTOS[idioma]
  const demo = `/${idioma}/demo`
  const outro = idioma === 'pt' ? 'en' : 'pt'
  const passoAPasso =
    idioma === 'pt'
      ? arquivo('README.pt.md#usar-os-seus-dados')
      : arquivo('README.md#use-your-own-data')

  const { evidencias, relatorio } = reproduzir(gravacao)
  const queda = Math.abs(Number(evidencias.E1?.valores.variacao_pct))
  const partes = (relatorio?.causas ?? []).map((causa, i) => {
    const alvo = relatorio?.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)
    const nome = nomearSegmento(textos, alvo?.segmento?.valor ?? '')
    return { nome, peso: 100 * causa.peso, classe: `causa-${i + 1}` }
  })
  const explicado = partes.reduce((soma, parte) => soma + parte.peso, 0)
  partes.push({ nome: textos.barra.resto, peso: 100 - explicado, classe: 'resto' })

  const { valor, engenharia } = t.avaliar
  const { gratis, chave, dados } = t.usar
  return (
    <div className="lp">
      <a className="pular" href="#conteudo">
        {t.pular}
      </a>
      <Topo idioma={idioma}>
        <nav aria-label={t.menu.nome}>
          <a href="#resultado">{t.menu.resultado}</a>
          <a href="#avaliar">{t.menu.avaliar}</a>
          <a href="#usar">{t.menu.usar}</a>
        </nav>
        <TrocaIdioma
          destino={outro}
          texto={textos.topo.outroIdioma}
          nome={textos.topo.nomeDoIdioma}
        />
      </Topo>

      <main id="conteudo">
        <section className="faixa escura">
          <div className="heroi">
            <div>
              <p className="etiqueta">{t.abertura.tipo}</p>
              <h1>
                {t.abertura.titulo.replace('{queda}', `${formatar('', queda, idioma)}%`)}{' '}
                <span>{t.abertura.destaque}</span>
              </h1>
              <p className="chamada">{t.abertura.texto}</p>
              <div className="acoes">
                <a className="botao" href={demo}>
                  {t.abertura.demo}
                </a>
                <a className="botao vazado" href={`${demo}?caso=sua`}>
                  {t.abertura.pergunta}
                </a>
              </div>
              <p className="apoio">{t.abertura.apoio}</p>
            </div>
            <figure className="prova">
              <h2>{t.prova.titulo}</h2>
              <ul>
                {partes.map(({ nome, peso, classe }) => (
                  <li key={classe}>
                    <span className="nome">{nome}</span>
                    <strong>{formatar('peso_pct', peso, idioma)}</strong>
                    <span className="trilha" aria-hidden="true">
                      <span className={classe} style={{ width: `${peso}%` }} />
                    </span>
                  </li>
                ))}
              </ul>
              <figcaption>
                {t.prova.fonte.replace(
                  '{data}',
                  formatar('', gravacao.gravado_em.slice(0, 10), idioma),
                )}
              </figcaption>
            </figure>
          </div>
        </section>

        <section className="faixa">
          <div className="par">
            {[t.problema, t.solucao].map(({ titulo, texto }) => (
              <div key={titulo}>
                <h2>{titulo}</h2>
                <p>{texto}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="faixa clara" id="resultado">
          <div>
            <h2>{t.resultado.titulo}</h2>
            <dl className="numeros">
              {Object.values(t.resultado.numeros).map((numero) => (
                <div key={numero.valor}>
                  <dt>{numero.texto}</dt>
                  <dd>{numero.valor}</dd>
                </div>
              ))}
            </dl>
            <div className="ressalva">
              <h3>{t.resultado.limites}</h3>
              <p>{t.resultado.ressalva}</p>
              <a href={arquivo('evals/README.md')}>{t.resultado.metodo}</a>
            </div>
          </div>
        </section>

        <section className="faixa" id="avaliar">
          <div>
            <h2>{t.avaliar.titulo}</h2>
            <div className="par cartoes">
              <div>
                <h3>{valor.titulo}</h3>
                <p className="apoio">{valor.apoio}</p>
                <ol>
                  <li>{valor.passos.abrir}</li>
                  <li>{valor.passos.conta}</li>
                  <li>
                    <a href={`${demo}?caso=queda-geral`}>{valor.passos.incerteza}</a>
                  </li>
                </ol>
                <a className="botao" href={demo}>
                  {valor.acao}
                </a>
              </div>
              <div>
                <h3>{engenharia.titulo}</h3>
                <p className="apoio">{engenharia.apoio}</p>
                <ul>
                  <li>
                    <a href={`${demo}?tecnico=1`}>{engenharia.passos.tecnico}</a>
                  </li>
                  <li>
                    <a href={arquivo('api/investigador/agente/grafo.py')}>
                      {engenharia.passos.grafo}
                    </a>
                  </li>
                  <li>
                    <a href={arquivo('evals/README.md')}>{engenharia.passos.evals}</a>
                  </li>
                  <li>
                    <a href={arquivo('docs/decisoes.md')}>{engenharia.passos.decisoes}</a>
                  </li>
                </ul>
                <a className="botao contorno" href={REPOSITORIO}>
                  {engenharia.acao}
                </a>
              </div>
            </div>
          </div>
        </section>

        <section className="faixa clara" id="usar">
          <div>
            <h2>{t.usar.titulo}</h2>
            <ul className="formas">
              {[
                { ...gratis, destino: `${demo}?caso=sua` },
                { ...chave, destino: `${demo}?caso=sua&chave=1` },
                { ...dados, destino: passoAPasso },
              ].map(({ titulo, texto, acao, destino }) => (
                <li key={titulo}>
                  <h3>{titulo}</h3>
                  <p>{texto}</p>
                  <a href={destino}>{acao}</a>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>

      <footer className="faixa escura">
        <div className="rodape">
          <div>
            <p className="assinatura">{MARCA.assinatura}</p>
            <p>{t.rodape.papel}</p>
            <p>{t.rodape.licenca}</p>
          </div>
          <nav aria-label={MARCA.empresa}>
            <a href={MARCA.site}>{t.rodape.site}</a>
            <a href={MARCA.linkedin}>LinkedIn</a>
            <a href={REPOSITORIO}>GitHub</a>
          </nav>
        </div>
      </footer>
    </div>
  )
}
