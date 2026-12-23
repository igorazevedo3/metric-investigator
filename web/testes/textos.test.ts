import assert from 'node:assert/strict'
import { readdirSync, readFileSync } from 'node:fs'
import { test } from 'node:test'
import { decidir, iniciar, lerEventos } from '../lib/api.ts'
import { HISTORIAS } from '../lib/historias.ts'
import { formatar } from '../lib/numeros.ts'
import { TEXTOS } from '../lib/textos.ts'
import { TEXTOS_LP } from '../lib/textos-lp.ts'

const ler = (caminho: string) => readFileSync(new URL(caminho, import.meta.url), 'utf8')

function folhas(valor: unknown, caminho = ''): [string, unknown][] {
  if (typeof valor !== 'object' || valor === null) return [[caminho, valor]]
  return Object.entries(valor).flatMap(([chave, v]) => folhas(v, `${caminho}.${chave}`))
}

test('PT e EN têm as mesmas chaves, todas preenchidas', () => {
  const pt = folhas([TEXTOS.pt, HISTORIAS.pt, TEXTOS_LP.pt])
  const en = folhas([TEXTOS.en, HISTORIAS.en, TEXTOS_LP.en])
  assert.deepEqual(
    en.map(([chave]) => chave),
    pt.map(([chave]) => chave),
  )
  for (const [chave, texto] of [...pt, ...en]) {
    assert.ok(typeof texto === 'string' && texto.trim(), chave)
  }
  // Um {espaço} esquecido na tradução apareceria na tela, ou sumiria com o número.
  const espacos = (texto: unknown) =>
    String(texto)
      .match(/\{\w+\}/g)
      ?.sort() ?? []
  pt.forEach(([chave, texto], i) => {
    assert.deepEqual(espacos(en[i]?.[1]), espacos(texto), chave)
  })
  // Os números das histórias vêm das gravações, menos a hora da reunião.
  for (const [chave, texto] of folhas(HISTORIAS)) {
    assert.doesNotMatch(String(texto).replace(/\b(9|11) ?(h|a\.m\.)/g, ''), /\d/, chave)
  }
})

test('nenhum texto visível fica escrito direto no componente', () => {
  const permitidos = new Set(['Metric Investigator', 'LinkedIn', 'GitHub', 'US$'])
  const pastas = ['../componentes/', '../app/[idioma]/']
  for (const pasta of pastas) {
    const nomes = readdirSync(new URL(pasta, import.meta.url)).filter((n) => n.endsWith('.tsx'))
    assert.ok(nomes.length > 0)
    for (const nome of nomes) {
      const codigo = ler(pasta + nome)
      const entreTags = [...codigo.matchAll(/(?<!=)>([^<>{}=;()]*\p{L}{2,}[^<>{}=;()]*)<\//gu)]
      const atributos = [...codigo.matchAll(/(?:aria-label|placeholder|title|alt)="([^"]+)"/g)]
      for (const [, achado = ''] of [...entreTags, ...atributos]) {
        assert.ok(permitidos.has(achado.trim()), `${nome}: "${achado.trim()}"`)
      }
    }
  }
})

test('os resultados na tela são os do relatório de evals', () => {
  const linhas = ler('../../evals/README.md').split('\n')
  const codigo = ler('../componentes/Respostas.tsx')
  const numero = (nome: string) => codigo.match(new RegExp(`ACERTOS = .*${nome}: (\\d+)`))?.[1]
  for (const [nome, campo, chave] of [
    ['Agente', 'agente', 0],
    ['Uma chamada', 'chamada', 1],
  ] as const) {
    const linha = linhas.find((l) => l.includes(nome) && l.includes('gpt-6-luna')) ?? ''
    assert.ok(linha.includes(`${numero(campo)} de ${numero('total')}`), linha)
    const custo = linha.match(/US\$ ([\d,]+)/)?.[1] ?? 'ausente'
    const { pt, en } = TEXTOS
    assert.equal(pt.construcao.custo.match(/US\$ ([\d,]+\d)/g)?.[chave], `US$ ${custo}`)
    const ingles = en.construcao.custo.match(/US\$([\d.]+\d)/g)?.[chave]
    assert.equal(ingles, `US$${custo.replace(',', '.')}`)
    // O README repete os mesmos resultados, nos dois idiomas.
    assert.ok(ler('../../README.pt.md').includes(`${numero(campo)} de ${numero('total')}`))
    assert.ok(ler('../../README.md').includes(`${numero(campo)} of ${numero('total')}`))
    assert.ok(ler('../../README.pt.md').includes(`US$ ${custo}`))
    assert.ok(ler('../../README.md').includes(`US$${custo.replace(',', '.')}`))
  }
})

test('os números da apresentação são os do relatório de evals e do README', () => {
  const evals = ler('../../evals/README.md')
  const agente = evals.split('\n').find((l) => l.includes('**Agente**')) ?? ''
  const chamada = evals.split('\n').find((l) => l.startsWith('| Uma chamada')) ?? ''
  const duas = evals.split('\n').find((l) => l.startsWith('| Duas causas')) ?? ''
  const certas = (linha: string) =>
    linha
      .match(/(\d+) de (\d+)/)
      ?.slice(1)
      .join('/')
  const custo = (linha: string) => linha.match(/US\$ ([\d,]+)/)?.[1] ?? 'ausente'
  const tempo = (linha: string) => linha.match(/(\d+ s) \|$/)?.[1] ?? 'ausente'
  for (const [idioma, moeda, ponto, leiame] of [
    ['pt', 'US$ ', ',', 'README.pt.md'],
    ['en', 'US$', '.', 'README.md'],
  ] as const) {
    const { titulo, numeros, ressalva } = TEXTOS_LP[idioma].resultado
    const emTela = (valor: string) => moeda + valor.replace(',', ponto)
    assert.equal(numeros.acertos.valor, certas(agente))
    assert.equal(numeros.duas.valor, certas(duas))
    assert.ok(titulo.includes('75') && titulo.includes(certas(chamada)?.split('/')[0] ?? 'x'))
    assert.equal(numeros.custo.valor, emTela(custo(agente)))
    assert.ok(numeros.custo.texto.includes(emTela(custo(chamada))))
    assert.equal(numeros.tempo.valor, tempo(agente))
    assert.ok(numeros.tempo.texto.includes(tempo(chamada)))
    for (const limite of ['87%', '100%']) {
      assert.ok(ressalva.includes(limite) && ler(`../../${leiame}`).includes(limite))
    }
  }
})

test('os arquivos que a apresentação cita existem, e as seções do README também', () => {
  const codigo = ler('../componentes/Apresentacao.tsx')
  const citados = [...codigo.matchAll(/arquivo\('([^']+)'\)/g)].map((m) => m[1] ?? '')
  assert.ok(citados.length >= 5)
  for (const citado of citados) {
    const [caminho, secao] = citado.split('#')
    const texto = ler(`../../${caminho}`)
    if (!secao) continue
    const secoes = [...texto.matchAll(/^#+ (.+)$/gm)].map((m) =>
      (m[1] ?? '')
        .toLowerCase()
        .replace(/[^\p{L}\d -]/gu, '')
        .replaceAll(' ', '-'),
    )
    assert.ok(secoes.includes(secao), citado)
  }
})

test('a chave do visitante não é guardada no navegador nem no endereço', () => {
  const pastas = ['../componentes/', '../lib/']
  for (const pasta of pastas) {
    for (const nome of readdirSync(new URL(pasta, import.meta.url))) {
      const codigo = ler(pasta + nome).replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')
      assert.doesNotMatch(codigo, /localStorage|sessionStorage|indexedDB|document\.cookie/, nome)
    }
  }
  const marcados = [...ler('../componentes/useAoVivo.ts').matchAll(/marcarEndereco\(([^)]*)\)/g)]
  assert.ok(marcados.length > 0)
  for (const [, partes = ''] of marcados) assert.doesNotMatch(partes, /chave[^:]/)
})

test('a chave vai no cabeçalho, e só quando existe', async (t) => {
  const pedidos: RequestInit[] = []
  t.mock.method(globalThis, 'fetch', async (_: string, pedido: RequestInit) => {
    pedidos.push(pedido)
    return new Response('event: etapa\ndata: {"nome":"inicio"}\n\n')
  })
  const sinal = new AbortController().signal
  const pedido = { cenario: 'c', pergunta: 'Por quê?', idioma: 'pt' } as const
  for (const chave of [' sk-abc_DEF-123 ', '', 'sk-ação']) {
    for await (const _ of iniciar(pedido, sinal, chave));
    for await (const _ of decidir('id', 'aprovar', [], sinal, chave));
  }
  const cabecalhos = pedidos.map((p) => new Headers(p.headers).get('x-openai-key'))
  const errada = encodeURIComponent('sk-ação')
  assert.deepEqual(cabecalhos, ['sk-abc_DEF-123', 'sk-abc_DEF-123', null, null, errada, errada])
  for (const { body } of pedidos) assert.doesNotMatch(String(body), /sk-/)
})

test('a API e a tela conhecem os mesmos motivos e desfechos', () => {
  const contratos = ler('../../api/investigador/contratos.py')
  const mensagens = ler('../../api/investigador/agente/mensagens.py')
  const literais = contratos.match(/^Desfecho = Literal\[([^\]]+)\]/m)?.[1] ?? ''
  const desfechos = [...literais.matchAll(/"(\w+)"/g)].map((m) => m[1])
  const trecho = mensagens.match(/^MOTIVOS[^{]*\{([\s\S]*?)^\}/m)?.[1] ?? ''
  const motivos = [...trecho.matchAll(/^ {4}"(\w+)"/gm)].map((m) => m[1])
  assert.ok(desfechos.length > 0 && motivos.length > 0)
  for (const { relatorio } of Object.values(TEXTOS)) {
    assert.deepEqual(Object.keys(relatorio.desfechos).sort(), desfechos.sort())
    for (const motivo of motivos) assert.ok(motivo && motivo in relatorio.motivos, motivo)
  }
})

test('a tela formata os números como a API', () => {
  const casos: [string, number | string][] = [
    ['variacao_pct', -18.619980999729403],
    ['x.peso_pct', 1234.56],
    ['variacao_pp', -1.1381],
    ['sessoes_base', 418842],
    ['inicio_da_mudanca', '2026-12-03'],
    ['1.segmento', 'canal=social'],
  ]
  const esperados = {
    pt: ['−18,6%', '1.234,6%', '−1,14 p.p.', '418.842', '03/12/2026', 'social'],
    en: ['−18.6%', '1,234.6%', '−1.14 pp', '418,842', 'Dec 3, 2026', 'social'],
  }
  for (const idioma of ['pt', 'en'] as const) {
    assert.deepEqual(
      casos.map(([chave, valor]) => formatar(chave, valor, idioma)),
      esperados[idioma],
    )
  }
})

test('eventos partidos no meio chegam inteiros', async () => {
  const bytes = new TextEncoder().encode(
    'event: etapa\ndata: {"nome":"início","id":"x"}\n\nevent: erro\ndata: {"codigo":"falha"}\n\n',
  )
  const corpo = new ReadableStream<Uint8Array>({
    start(controle) {
      for (let i = 0; i < bytes.length; i += 7) controle.enqueue(bytes.slice(i, i + 7))
      controle.close()
    },
  })
  const eventos = []
  for await (const evento of lerEventos(corpo)) eventos.push(evento)
  assert.deepEqual(eventos, [
    { tipo: 'etapa', dados: { nome: 'início', id: 'x' } },
    { tipo: 'erro', dados: { codigo: 'falha' } },
  ])
})

test('só um clique próprio aprova as suspeitas', () => {
  // Um botão que vira submit durante o clique em Enviar aprova antes de a pessoa ver a lista.
  const conversa = ler('../componentes/Conversa.tsx')
  assert.doesNotMatch(conversa, /['"]submit['"]/)
  assert.match(conversa, /onClick=\{revisando \? aprovar : enviar\}/)
})
