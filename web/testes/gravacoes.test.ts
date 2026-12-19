import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { aplicar, reproduzir, restaurar, VAZIO } from '../lib/estado.ts'
import { duracao, ETAPAS, etapaAtual, situacao } from '../lib/etapas.ts'
import { EXEMPLOS } from '../lib/gravacoes.ts'
import { coresDasCausas, ocorrencias, prova, variacoes, visaoGeral } from '../lib/medidas.ts'
import { citar, formatar, type Parte, pesoDaCausa } from '../lib/numeros.ts'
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

test('depois de concluída, todas as etapas abrem e o tempo delas fecha com o total', () => {
  for (const { id } of EXEMPLOS) {
    const fim = reproduzir(ler(id, 'pt'))
    assert.deepEqual(
      ETAPAS.map((e) => situacao(fim, e)),
      ETAPAS.map(() => 'feita'),
    )
    const soma = ETAPAS.reduce((total, e) => total + (duracao(fim, e) ?? 0), 0)
    assert.ok(soma <= fim.ms / 1000 && soma > 0.8 * (fim.ms / 1000), `${id}: ${soma}`)
  }
})

test('durante a execução, só abre a etapa atual e as que já passaram', () => {
  const eventos = ler('duas-causas', 'pt').antes
  const medindo = eventos
    .slice(
      0,
      eventos.findIndex((e) => e.tipo === 'evidencia'),
    )
    .reduce(aplicar, VAZIO)
  assert.equal(etapaAtual(medindo), 'medicao')
  assert.deepEqual(
    ETAPAS.map((e) => situacao(medindo, e)),
    ['feita', 'atual', 'depois', 'depois', 'depois'],
  )
  assert.equal(etapaAtual(eventos.reduce(aplicar, VAZIO)), 'hipoteses')
})

test('sem mudança relevante, as etapas que não aconteceram ficam fechadas', () => {
  const fim = reproduzir(ler('duas-causas', 'pt'))
  assert.ok(fim.relatorio && fim.evidencias.E1)
  const parado = {
    ...fim,
    hipoteses: [],
    evidencias: { E1: fim.evidencias.E1 },
    relatorio: { ...fim.relatorio, avaliacoes: [], causas: [] },
  }
  assert.deepEqual(
    ETAPAS.map((e) => situacao(parado, e)),
    ['feita', 'feita', 'pulada', 'pulada', 'feita'],
  )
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
  const causas = coresDasCausas(reproduzir(ler('duas-causas', 'pt')).relatorio)
  assert.deepEqual(causas, { nordeste: 1, social: 2 })
})
