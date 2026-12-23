import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { contar, pontoAtual, pronto, registro, TURNOS, turnos } from '../lib/conversa.ts'
import { aplicar, reproduzir, restaurar, VAZIO } from '../lib/estado.ts'
import { EXEMPLOS } from '../lib/gravacoes.ts'
import { HISTORIAS } from '../lib/historias.ts'
import {
  coresDasCausas,
  maiores,
  ocorrencias,
  prova,
  variacoes,
  visaoGeral,
} from '../lib/medidas.ts'
import { citar, formatar, type Parte, pesoDaCausa, preencher } from '../lib/numeros.ts'
import { nomear, TEXTOS } from '../lib/textos.ts'
import { type Gravacao, IDIOMAS, type Tela } from '../lib/tipos.ts'

const ler = (id: string, idioma: string): Gravacao =>
  JSON.parse(readFileSync(new URL(`../gravacoes/${id}.${idioma}.json`, import.meta.url), 'utf8'))

for (const { id, variacao_pct } of EXEMPLOS) {
  for (const idioma of IDIOMAS) {
    const gravacao = ler(id, idioma)
    const pausa = gravacao.antes.reduce(aplicar, VAZIO)
    const fim = reproduzir(gravacao)
    const textos = TEXTOS[idioma]

    test(`${id} ${idioma}: pausa para aprovação e termina com relatório`, () => {
      assert.equal(pausa.fase, 'aguardando')
      assert.ok(pausa.hipoteses.length > 0)
      assert.equal(pausa.relatorio, null)
      assert.equal(fim.fase, 'concluida')
      assert.equal(gravacao.idioma, idioma)
      assert.ok(gravacao.modelo && gravacao.gravado_em)
    })

    test(`${id} ${idioma}: o cartão mostra a variação da gravação`, () => {
      const medida = fim.evidencias.E1?.valores.variacao_pct ?? 0
      assert.equal(
        formatar('variacao_pct', medida, idioma),
        formatar('variacao_pct', variacao_pct, idioma),
      )
      const nome = textos.aoVivo.nomes[id] ?? ''
      assert.ok(nome.includes(formatar('variacao_pct', -variacao_pct, idioma)), nome)
    })

    test(`${id} ${idioma}: cada número do relatório abre sua evidência`, () => {
      const { relatorio, evidencias } = fim
      assert.ok(relatorio)
      const citado = citar(relatorio, evidencias, idioma)
      const partes: Parte[] = [
        citado.titulo,
        citado.resumo,
        ...Object.values(citado.explicacoes),
        ...citado.passos,
      ].flat()
      const refs = partes.flatMap((p) => (typeof p === 'string' ? [] : [p.ref]))
      assert.deepEqual(
        refs.map((r) => `${r.evidencia}.${r.chave}`),
        relatorio.referencias,
      )
      const soltos = partes.filter((p) => typeof p === 'string' && /\d/.test(p))
      assert.deepEqual(soltos, [], 'número sem evidência')
      for (const causa of relatorio.causas) {
        const alvo = relatorio.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)
        const segmento = `${alvo?.segmento?.dimensao}=${alvo?.segmento?.valor}`
        const ref = pesoDaCausa(causa, segmento, evidencias)
        assert.ok(ref, `${causa.hipotese_id} sem a conta do peso`)
        const peso = evidencias[ref.evidencia]?.valores[ref.chave]
        assert.ok(Math.abs(Number(peso) - 100 * causa.peso) < 0.01)
      }
    })

    test(`${id} ${idioma}: todo nome que aparece na tela tem tradução`, () => {
      const faltam = new Set<string>()
      const conferir = (grupo: Record<string, string>, nome: string) => {
        if (!grupo[nome]) faltam.add(nome)
      }
      for (const passo of fim.passos) conferir(textos.execucao.passos, passo.nome)
      for (const { motivo } of fim.relatorio?.avaliacoes ?? []) {
        conferir(textos.relatorio.motivos, motivo)
      }
      for (const { ferramenta, parametros, valores } of Object.values(fim.evidencias)) {
        conferir(textos.evidencia.ferramentas, ferramenta)
        for (const nome of Object.keys(parametros)) conferir(textos.evidencia.parametros, nome)
        for (const [chave, valor] of Object.entries(valores)) {
          const partes = chave.split('.')
          conferir(textos.evidencia.chaves, partes.at(-1) ?? '')
          if (partes[0] && partes.length > 1 && !/^\d+$/.test(partes[0])) {
            conferir(textos.dados, partes[0])
          }
          if (/(formato|etapa_principal)$/.test(chave)) conferir(textos.dados, String(valor))
        }
      }
      assert.deepEqual([...faltam], [])
    })
  }
}

test('recarregar durante a aprovação devolve as mesmas hipóteses', () => {
  const pausa = ler('duas-causas', 'pt').antes.reduce(aplicar, VAZIO)
  const tela: Tela = {
    id: 'abc',
    cenario: 'duas-causas',
    situacao: 'aguardando',
    pergunta: 'Por que caiu?',
    idioma: 'pt',
    hipoteses: pausa.hipoteses,
    evidencias: Object.values(pausa.evidencias),
    relatorio: null,
    uso: pausa.uso,
    chave_propria: false,
  }
  const volta = restaurar(tela)
  assert.equal(volta.fase, 'aguardando')
  assert.deepEqual(volta.hipoteses, pausa.hipoteses)
  assert.deepEqual(volta.evidencias, pausa.evidencias)
  assert.equal(restaurar({ ...tela, situacao: 'executando' }).fase, 'falhou')
})

test('nome desconhecido, de um CSV próprio, aparece legível', () => {
  assert.equal(nomear(TEXTOS.pt, 'app_android'), 'app android')
})

test('a conversa gravada tem todas as mensagens, e os bastidores fecham com o total', () => {
  for (const { id } of EXEMPLOS) {
    for (const idioma of IDIOMAS) {
      const fim = reproduzir(ler(id, idioma))
      assert.deepEqual(turnos(fim), [...TURNOS])
      const partes = TURNOS.map((turno) => registro(fim, turno))
      const somar = (valor: (parte: (typeof partes)[number]) => number) =>
        partes.reduce((total, parte) => total + valor(parte), 0)
      assert.equal(
        somar((p) => p.chamadas),
        fim.uso.chamadas,
      )
      assert.ok(Math.abs(somar((p) => p.custo_usd) - fim.uso.custo_usd) < 1e-9)
      assert.equal(
        somar((p) => p.doLLM.length + p.doCodigo.length),
        Object.keys(fim.evidencias).length,
      )
      const tempo = somar((p) => p.segundos ?? 0)
      assert.ok(tempo <= fim.ms / 1000 && tempo > 0.8 * (fim.ms / 1000), `${id}: ${tempo}`)
    }
  }
  // Cada passo do grafo conta na mensagem certa, e não só no total.
  const duas = reproduzir(ler('duas-causas', 'pt'))
  assert.deepEqual(
    TURNOS.map((turno) => registro(duas, turno).passos),
    [
      ['interpretar', 'medir_variacao'],
      [],
      ['propor_hipoteses'],
      ['testar_hipotese', 'avaliar'],
      ['redigir', 'verificar'],
      [],
    ],
  )
  assert.deepEqual(
    TURNOS.map((turno) => registro(duas, turno).chamadas),
    [1, 0, 1, 6, 1, 0],
  )
  assert.equal(contar(['a', 'b', 'a']), 'a ×2, b')
})

test('a história cobre tudo o que foi gravado, e nada além disso', () => {
  for (const idioma of IDIOMAS) {
    for (const { id } of EXEMPLOS) {
      const historia = HISTORIAS[idioma][id]
      const { relatorio, evidencias, hipoteses } = reproduzir(ler(id, idioma))
      // A fala e a nota da aprovação dizem "as três".
      assert.equal(hipoteses.filter((h) => h.origem === 'agente').length, 3)
      for (const h of hipoteses) {
        assert.ok(historia.suspeitas[`${h.dimensao}=${h.segmento}`], `${id} ${idioma} ${h.id}`)
      }
      const causas = (relatorio?.causas ?? []).map((causa) => {
        const alvo = relatorio?.avaliacoes.find((a) => a.hipotese_id === causa.hipotese_id)
        return `${alvo?.segmento?.dimensao}=${alvo?.segmento?.valor}`
      })
      assert.deepEqual(Object.keys(historia.causas), causas, `${id} ${idioma}`)
      const { eventos } = visaoGeral(evidencias)
      assert.ok(eventos)
      assert.deepEqual(
        ocorrencias(eventos)
          .map((o) => o.tipo)
          .sort(),
        Object.keys(historia.eventos).sort(),
      )
    }
  }
})

test('durante a execução, cada mensagem espera o que ela mostra', () => {
  const eventos = ler('duas-causas', 'pt').antes
  const medindo = eventos
    .slice(
      0,
      eventos.findIndex((e) => e.tipo === 'evidencia'),
    )
    .reduce(aplicar, VAZIO)
  assert.deepEqual(
    TURNOS.filter((turno) => pronto(medindo, turno)),
    [],
  )
  assert.equal(pontoAtual(medindo), 1)
  const pausa = eventos.reduce(aplicar, VAZIO)
  assert.deepEqual(
    TURNOS.filter((turno) => pronto(pausa, turno)),
    ['medida', 'onde', 'suspeitas'],
  )
  assert.equal(pontoAtual(pausa), 3)
  assert.equal(pontoAtual(reproduzir(ler('duas-causas', 'pt'))), 5)
})

test('uma investigação que termina antes pula as mensagens que não aconteceram', () => {
  const fim = reproduzir(ler('duas-causas', 'pt'))
  assert.ok(fim.relatorio && fim.evidencias.E1)
  const relatorio = { ...fim.relatorio, avaliacoes: [], causas: [] }
  const semMudanca = { ...fim, hipoteses: [], evidencias: { E1: fim.evidencias.E1 }, relatorio }
  assert.deepEqual(turnos(semMudanca), ['medida', 'resposta', 'construcao'])
  const foraDoEscopo = { ...semMudanca, evidencias: {} }
  assert.deepEqual(turnos(foraDoEscopo), ['resposta', 'construcao'])
  const cancelada = { ...fim, relatorio }
  assert.deepEqual(turnos(cancelada), ['medida', 'onde', 'suspeitas', 'resposta', 'construcao'])
  const parou = { ...fim, fase: 'falhou' as const, relatorio: null }
  assert.deepEqual(turnos(parou), ['medida', 'onde', 'suspeitas'])
})

test('os gráficos mostram os valores das evidências', () => {
  for (const { id } of EXEMPLOS) {
    const fim = reproduzir(ler(id, 'pt'))
    const { comparacao, funil, eventos, dimensoes } = visaoGeral(fim.evidencias)
    assert.ok(comparacao && funil && eventos)
    assert.equal(dimensoes.length, 4)
    assert.equal(variacoes(funil).length, 4)
    assert.equal(ocorrencias(eventos).length, eventos.valores.total)
    for (const evidencia of [...dimensoes, funil]) {
      for (const m of variacoes(evidencia)) {
        assert.equal(fim.evidencias[m.ref.evidencia]?.valores[m.ref.chave], m.valor)
      }
    }
    for (const avaliacao of fim.relatorio?.avaliacoes ?? []) {
      const p = prova(avaliacao, fim.evidencias)
      assert.ok(p, `${id} ${avaliacao.hipotese_id} sem comparação de dentro e fora`)
      assert.equal(p.dentro.nome, avaliacao.segmento?.valor)
    }
  }
  const duas = reproduzir(ler('duas-causas', 'pt'))
  assert.deepEqual(
    maiores(duas.evidencias, 3).map((m) => m.nome),
    ['nordeste', 'social', 'recorrente'],
  )
  const subindo = structuredClone(duas.evidencias)
  if (subindo.E1) subindo.E1.valores.variacao_pct = 5
  assert.equal(maiores(subindo, 1)[0]?.nome, 'centro_oeste')
  const causas = coresDasCausas(reproduzir(ler('duas-causas', 'pt')).relatorio)
  assert.deepEqual(causas, { nordeste: 1, social: 2 })
})

test('o modelo de frase recebe textos e números no lugar certo', () => {
  const numero = { texto: '69,4%', ref: { evidencia: 'E1', chave: 'x' } }
  assert.deepEqual(preencher('O frete explica {peso} da queda{fim}.', { peso: numero, fim: '' }), [
    'O frete explica ',
    numero,
    ' da queda',
    '.',
  ])
})
