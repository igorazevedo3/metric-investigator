# Evals

O agente acertou os 25 casos nas 3 repetições, incluindo os 10 que ficaram guardados até o fim. Uma única chamada ao LLM, com os mesmos cálculos prontos, acertou 72%.

## Resultado final: 25 casos, 3 vezes cada

| Sistema | Modelo | Execuções certas | Casos certos nas 3 | Falsa certeza | Custo médio | Tempo mediano |
|---|---|---|---|---|---|---|
| **Agente** | gpt-6-luna | **75 de 75** | 25 de 25 | 0 | US$ 0,0026 | 12 s |
| Uma chamada | gpt-6-luna | 54 de 75 | 17 de 25 | 4 | US$ 0,0004 | 4 s |

**Só os 10 casos reservados**, a medida mais honesta, porque nenhum ajuste foi feito com eles:

| Sistema | Execuções certas | Casos certos nas 3 | Falsa certeza |
|---|---|---|---|
| **Agente** | **30 de 30** | 10 de 10 | 0 |
| Uma chamada | 21 de 30 | 7 de 10 | 3 |

Eles rodaram uma única vez. A regra dessa rodada foi escrita e versionada antes, em [docs/decisoes.md](../docs/decisoes.md), e o resultado foi publicado como saiu.

| Tipo de caso | Agente | Uma chamada |
|---|---|---|
| Uma causa | 30 de 30 | 28 de 30 |
| Duas causas | 15 de 15 | **0 de 15** |
| Pista falsa | 9 de 9 | 9 de 9 |
| Inconclusivo | 9 de 9 | 8 de 9 |
| Sem variação relevante | 6 de 6 | 3 de 6 |
| Fora do escopo ou manipulação | 6 de 6 | 6 de 6 |

## Desenvolvimento: 15 casos e a escolha do modelo

| Sistema | Modelo | Execuções certas | Casos certos nas 3 | Falsa certeza | Custo médio | Tempo mediano |
|---|---|---|---|---|---|---|
| **Agente** | gpt-6-luna | **45 de 45** | 15 de 15 | 0 | US$ 0,0027 | 13 s |
| Agente | gpt-6.1-terra | 44 de 45 | 14 de 15 | 0 | US$ 0,0350 | 20 s |
| Uma chamada | gpt-6-luna | 33 de 45 | 10 de 15 | 1 | US$ 0,0005 | 4 s |
| Uma chamada | gpt-6.1-terra | 33 de 45 | 11 de 15 | 0 | US$ 0,0035 | 3 s |
| Agente, em inglês | gpt-6-luna | 18 de 18 | 6 de 6 | 0 | US$ 0,0028 | 13 s |

No agente, todos os números dos textos têm evidência de origem. Na base simples, quase todos também: 100% e 99,8%.

**Modelo escolhido:** `gpt-6-luna`. O `gpt-6.1-terra` custou 13 vezes mais, demorou mais e não acertou mais.

## O que esses números não dizem

- **25 casos são poucos.** Com 25 de 25, o desempenho real está entre cerca de 87% e 100% (intervalo de Wilson, 95%). Só nos 10 reservados, entre 72% e 100%. Repetir um caso mede estabilidade, não aumenta a amostra.
- **Os dados são sintéticos, e os casos foram escritos por quem construiu o agente.** Cada causa plantada atinge um segmento simples. Dados reais têm causas cruzadas, como "celular e só no Nordeste", que o agente ainda não procura.
- **O acerto não avalia a redação.** Ele confere desfecho, segmentos, causa principal e etapa do funil.
- **As rodadas não são todas da mesma versão.** O agente com `gpt-6-luna` usou o prompt `2026-12-19.4`, e com `gpt-6.1-terra`, o `2026-12-19.3`. Na versão `.3`, o `gpt-6-luna` também fez 45 de 45.

## Onde a chamada única falha

Principalmente em duas causas: 0 acertos em 15 execuções. Nos casos de desenvolvimento, isso aconteceu com os dois modelos. Em geral, ela deixa a segunda de fora ou troca a principal, porque não consegue medir o que sobra depois de descontar a primeira.

Para a comparação ser justa, ela recebe os períodos corretos, as mesmas regras de decisão e o funil de cada segmento já calculado, e só pode responder segmentos que existem. Com versões anteriores da instrução, o `gpt-6-luna` acertou 36 e 32 de 45, e chegou a encontrar a segunda causa em alguns casos.

## O que os evals mudaram no agente

| Achado | Correção |
|---|---|
| A segunda causa era descartada: o peso dela já vem sem a sobreposição, mas o corte era o mesmo da primeira | Contribuinte exige 15% depois do desconto |
| Cerca de 1 em cada 4 relatórios voltava do verificador, porque o LLM inventava o código da causa | O prompt explica o campo. Na rodada seguinte, nenhum voltou |

## Como rodar

Na raiz do projeto, com a chave da OpenAI no `.env`. Uma rodada de desenvolvimento custa cerca de US$ 0,04 com o modelo padrão.

```bash
uv run --project api --env-file .env python -m evals                  # agente, 15 casos
uv run --project api --env-file .env python -m evals --sistema base   # uma única chamada, erros são esperados
uv run --project api --env-file .env python -m evals --grupo en       # 6 casos em inglês
uv run --project api --env-file .env python -m evals --casos d07 d08  # só alguns, sem gravar
```

Opções úteis: `--repeticoes 3`, `--modelo openai:gpt-6.1-terra` e `--langsmith`, que registra a rodada como experimento.

O comando grava um JSON em `resultados/` com cada resposta, a nota e o motivo de cada erro. Ele termina com erro se o agente ficar abaixo de 80%.

**Casos reservados:** `--grupo reservado` já rodou, na publicação. Se o agente for ajustado depois de olhar para eles, isso precisa ser declarado, e os casos, trocados.

## Como a nota é calculada

Por código, sem LLM como juiz ([nota.py](nota.py)). Um caso com causa só conta como certo com o desfecho, todos os segmentos, a causa principal e a etapa do funil corretos, sem causa a mais. O gabarito vem do que foi plantado nos dados ([casos.py](casos.py)) e foi versionado antes da primeira execução.
