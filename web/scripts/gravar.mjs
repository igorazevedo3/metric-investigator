// Grava execuções reais para os exemplos da página. Gasta cerca de US$ 0,02 da sua chave.
//
// 1. Na pasta api:  uv run --env-file ../.env uvicorn main:app --port 8123
// 2. Na pasta web:  node scripts/gravar.mjs
import { writeFile } from 'node:fs/promises'

const API = process.env.API ?? 'http://127.0.0.1:8123'
const MODELO = process.env.MODELO ?? 'gpt-6-luna'
const CENARIOS = ['checkout-mobile', 'duas-causas', 'queda-geral']
const PERGUNTAS = {
  pt: 'Por que a conversão caiu na última semana?',
  en: 'Why did conversion drop last week?',
}

async function transmitir(rota, corpo, cookie) {
  const inicio = performance.now()
  const resposta = await fetch(API + rota, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(cookie && { cookie }) },
    body: JSON.stringify(corpo),
  })
  if (!resposta.ok) throw new Error(`${resposta.status} ${await resposta.text()}`)
  const eventos = []
  let resto = ''
  for await (const parte of resposta.body.pipeThrough(new TextDecoderStream())) {
    const blocos = (resto + parte).split('\n\n')
    resto = blocos.pop()
    for (const bloco of blocos) {
      const [tipo, dados] = bloco.split('\n').map((l) => l.slice(l.indexOf(': ') + 2))
      eventos.push({ ms: Math.round(performance.now() - inicio), tipo, dados: JSON.parse(dados) })
    }
  }
  return { eventos, cookie: resposta.headers.get('set-cookie')?.split(';')[0] }
}

async function gravar(cenario, idioma) {
  const pergunta = PERGUNTAS[idioma]
  const antes = await transmitir('/api/investigacoes', { cenario, pergunta, idioma })
  const id = antes.eventos[0].dados.id
  const hipoteses = antes.eventos
    .filter((e) => e.tipo === 'hipoteses')
    .flatMap((e) => e.dados.hipoteses)
    .map(({ id, descricao }) => ({ id, descricao }))
  const rota = `/api/investigacoes/${id}/decisao`
  const depois = await transmitir(rota, { acao: 'aprovar', hipoteses }, antes.cookie)
  const fim = depois.eventos.at(-1)
  if (fim.tipo !== 'relatorio') throw new Error(`${cenario} ${idioma} terminou em ${fim.tipo}`)
  const gravacao = {
    cenario,
    idioma,
    pergunta,
    modelo: MODELO,
    gravado_em: new Date().toISOString(),
    antes: antes.eventos,
    depois: depois.eventos,
  }
  const arquivo = new URL(`../gravacoes/${cenario}.${idioma}.json`, import.meta.url)
  await writeFile(arquivo, `${JSON.stringify(gravacao)}\n`)
  console.log(cenario, idioma, fim.dados.desfecho, '|', fim.dados.titulo)
}

await Promise.all(CENARIOS.flatMap((c) => ['pt', 'en'].map((i) => gravar(c, i))))
