import { Investigador } from '@/componentes/Investigador'
import { TrocaIdioma } from '@/componentes/TrocaIdioma'
import { abrirGravacao, EXEMPLOS } from '@/lib/gravacoes'
import { TEXTOS } from '@/lib/textos'
import type { Idioma } from '@/lib/tipos'

const REPOSITORIO = 'https://github.com/igorazevedo3/metric-investigator'

export default async function Pagina({ params }: { params: Promise<{ idioma: string }> }) {
  const idioma = (await params).idioma as Idioma
  const t = TEXTOS[idioma]
  const outro = idioma === 'pt' ? 'en' : 'pt'
  return (
    <>
      <a className="pular" href="#investigacao">
        {t.topo.pular}
      </a>
      <header className="topo">
        <p className="marca">Metric Investigator</p>
        <nav>
          <a href={REPOSITORIO}>{t.topo.codigo}</a>
          <TrocaIdioma destino={outro} texto={t.topo.outroIdioma} />
        </nav>
      </header>
      <main>
        <div className="abertura">
          <h1>{t.abertura.titulo}</h1>
          <p>{t.abertura.texto}</p>
        </div>
        <div id="investigacao">
          <Investigador idioma={idioma} primeira={await abrirGravacao(EXEMPLOS[0].id, idioma)} />
        </div>
        <section className="medicao" aria-labelledby="titulo-medicao">
          <h2 id="titulo-medicao">{t.medicao.titulo}</h2>
          <div>
            <p>{t.medicao.texto}</p>
            <p>{t.medicao.conclusao}</p>
          </div>
          <table>
            <thead>
              <tr>
                <th scope="col">{t.medicao.sistema}</th>
                <th scope="col">{t.medicao.acertos}</th>
                <th scope="col">{t.medicao.custo}</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">{t.medicao.agente}</th>
                <td>{t.medicao.acertosAgente}</td>
                <td>{t.medicao.custoAgente}</td>
              </tr>
              <tr>
                <th scope="row">{t.medicao.chamada}</th>
                <td>{t.medicao.acertosChamada}</td>
                <td>{t.medicao.custoChamada}</td>
              </tr>
            </tbody>
          </table>
          <p className="nota">
            {t.medicao.ressalva}{' '}
            <a href={`${REPOSITORIO}/blob/main/evals/README.md`}>{t.medicao.link}</a>
          </p>
        </section>
      </main>
      <footer>
        <p>
          <strong>Igor Azevedo.</strong> {t.rodape.autoria}
        </p>
        <p>{t.rodape.feitoCom}</p>
        <nav>
          <a href="https://www.linkedin.com/in/igor-vaz/">LinkedIn</a>
          <a href="https://github.com/igorazevedo3">GitHub</a>
        </nav>
      </footer>
    </>
  )
}
