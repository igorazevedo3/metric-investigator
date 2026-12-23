# Especificação: Investigador de métricas (v1)

Base aprovada: [desenho-v2.md](desenho-v2.md). Status: **aprovada pelo Igor em 2026-12-19**.

Itens com **[P]** são propostas do Claude, com valores a calibrar. Os demais vêm de decisões já tomadas.

## 1. Objetivo

Responder "por que esta métrica mudou?" com causa provável, peso e evidência, ou dizer que não dá para concluir.

**Promessa central:** o LLM decide o que investigar e explica. O código faz todas as contas. Nenhum número do relatório é escrito pelo LLM.

**Limite honesto:** o agente encontra onde a mudança se concentra e o que coincide com ela. Isso é evidência de causa, não prova. O relatório usa "causa provável".

**Fora desta versão:** login, upload na demo, banco externo como fonte de dados, SQL livre, chat de continuação, integrações e alertas.

## 2. Dados

Cada cenário tem uma pasta com três arquivos.

### 2.1 `dados.csv`: uma linha por dia e combinação de dimensões

| Coluna | Exemplo | Papel |
|---|---|---|
| `data` | 2026-11-03 | dia |
| `dispositivo` | mobile | dimensão |
| `canal` | busca_paga | dimensão |
| `regiao` | sudeste | dimensão |
| `tipo_cliente` | novo | dimensão |
| `sessoes`, `produto`, `carrinho`, `checkout`, `pedidos` | 1200 | etapas do funil, em contagem |

Histórico mínimo de 8 semanas **[P]**, para comparar com a variação normal.

### 2.2 `eventos.csv` (opcional)

Colunas `data`, `tipo`, `descricao`, `dimensao`, `valor`. Exemplos: deploy, campanha, mudança de frete. Contém pistas verdadeiras e falsas.

### 2.3 `config.yaml`

```yaml
nome: Loja exemplo
coluna_data: data
dimensoes: [dispositivo, canal, regiao, tipo_cliente]
funil: [sessoes, produto, carrinho, checkout, pedidos]
metricas:
  conversao: { numerador: pedidos, denominador: sessoes }
  abandono_checkout: { numerador: pedidos, denominador: checkout, inverter: true }
```

`inverter: true` significa 1 menos a razão. Quem clona troca os arquivos e ajusta a configuração. Um comando de validação aponta coluna ausente, data inválida, contagem negativa e histórico curto, com mensagem que diga como corrigir.

## 3. Ferramentas de análise

Funções Python sem LLM e sem escrita. Parâmetros são validados contra a configuração. Cada resultado recebe um ID (`E1`, `E2`...) e guarda ferramenta, parâmetros e valores.

| Ferramenta | Responde |
|---|---|
| `comparar_periodos` | Quanto mudou, em valor e percentual |
| `decompor_dimensao` | Em quais segmentos a mudança se concentra |
| `analisar_funil` | Em qual etapa a perda acontece |
| `serie_diaria` | Quando começou e se foi súbita ou gradual |
| `listar_eventos` | O que aconteceu perto da data |
| `medir_contribuicao` | Quanto cada causa explica do total |

**Decomposição.** A mudança de cada segmento se divide em:
- **efeito taxa:** o segmento passou a converter diferente;
- **efeito mix:** a participação do segmento no tráfego mudou.

Usando pesos médios dos dois períodos, a soma dos efeitos é igual à mudança total. Isso vira teste automatizado.

**Duas causas.** Segmentos de dimensões diferentes se sobrepõem (mobile e Sudeste), então seus pesos não podem ser somados. `medir_contribuicao` separa os dados em grupos sem sobreposição e atribui a interseção à causa principal, com aviso no relatório.

## 4. Agente

### 4.1 Etapas do grafo

| Etapa | Usa LLM | Resultado |
|---|---|---|
| `interpretar` | sim | Métrica, período, comparação e se está no escopo |
| `medir_variacao` | não | Variação e se é relevante |
| `propor_hipoteses` | sim | 3 a 5 hipóteses estruturadas |
| `aguardar_aprovacao` | não | Pausa do LangGraph, com estado salvo |
| `testar_hipotese` | sim | Uma por hipótese, em paralelo; escolhe as ferramentas |
| `avaliar` | não | Sustentada, descartada ou insuficiente |
| `novas_hipoteses` | sim | Segunda e última rodada |
| `redigir` | sim | Texto com referências às evidências |
| `verificar` | não | Aprova ou devolve o motivo |
| `analise_direcionada` | sim | Uma nova análise para evidência fraca |

### 4.2 Regras de decisão [P]

- **Mudança relevante:** pelo menos 5% em termos relativos e fora da faixa observada nas semanas anteriores equivalentes.
- **Hipótese sustentada:** explica pelo menos 25% da mudança, na mesma direção, e começa em data compatível. Uma contribuinte também precisa manter pelo menos 15% depois de descontada a sobreposição com a causa maior.
- **Causa encontrada:** as causas sustentadas explicam juntas pelo menos 60%. Abaixo disso, inconclusivo.
- **Causa principal:** a de maior peso. As demais, até duas, são contribuintes.
- **Queda concentrada:** a mudança fora do segmento precisa ser bem menor que dentro dele. Sem isso, um segmento com muito tráfego "explicaria" qualquer queda geral. Limite inicial: a mudança fora é no máximo metade da de dentro.
- **Evento sozinho nunca sustenta hipótese.** Precisa coincidir com o segmento e a data.

Os limites ficam em configuração e são calibrados só com os casos de desenvolvimento (seção 8).

### 4.3 Hipótese

Campos: descrição, dimensão e segmento, etapa do funil e origem (`agente`, `pessoa`, `segunda_rodada` ou `descoberta`). A pessoa pode incluir texto de até 200 caracteres. Se a hipótese não puder ser testada com as ferramentas, o agente diz isso em vez de improvisar. Máximo de 5 por rodada.

### 4.4 Rastreabilidade dos números

O LLM escreve referências, por exemplo `A conversão caiu {{E1.variacao_pct}}`. O código troca pelo valor formatado no idioma. O verificador reprova:

1. referência inexistente;
2. quantidade escrita diretamente no texto, em algarismo ou por extenso;
3. causa sem hipótese sustentada;
4. peso total abaixo do limite.

Os casos 1 e 2 voltam para `redigir`. Os casos 3 e 4 vão para `analise_direcionada`. Vale uma correção no total; a segunda reprovação encerra como inconclusivo. Detectar números por extenso é imperfeito e terá testes próprios em português e inglês.

### 4.5 Desfechos

`causa_encontrada`, `inconclusivo`, `sem_variacao`, `fora_do_escopo`, `cancelada`, `erro`. Todo desfecho mostra o que foi analisado.

### 4.6 Limites por investigação [P]

Até 30 chamadas ao LLM, 8 ferramentas por hipótese e 240 segundos por trecho. O limite da Vercel no plano gratuito é 300 segundos, e a pausa divide a investigação em dois trechos. Ao atingir o limite, encerra com resultado parcial.

## 5. API

| Rota | Função |
|---|---|
| `GET /api/cenarios` | Lista cenários e perguntas prontas |
| `POST /api/investigacoes` | Inicia e transmite até a pausa |
| `GET /api/investigacoes/{id}` | Retoma a tela |
| `POST /api/investigacoes/{id}/decisao` | Aprova ou cancela e transmite até o fim |

O progresso chega por SSE, com eventos tipados: `etapa`, `hipoteses`, `evidencia`, `relatorio`, `custo`, `erro`. O acesso a uma investigação exige o cookie de quem a criou, não só o ID. Aprovar duas vezes não executa duas vezes.

## 6. Proteções da demo

- **Uma execução por pessoa a cada 24 horas:** cookie assinado e hash com segredo do IP. O IP puro nunca é gravado.
- **Sem corrida:** a execução é reservada antes da primeira chamada paga e confirmada ao gerar as hipóteses. Recusa por escopo devolve a reserva.
- **Reformulação:** até 3 tentativas por pessoa.
- **Teto diário:** 30 execuções e 90 perguntas, contando as recusadas **[P]**, nas últimas 24 horas, além do hard limit no projeto da OpenAI, que não é instantâneo.
- **Teto atingido:** a pessoa vê o motivo e pode seguir com a própria chave da OpenAI ou com os exemplos gravados.
- **Chave do visitante:** vale por requisição, no cabeçalho `X-OpenAI-Key`. Não é gravada em banco, log ou LangSmith. A investigação que começa com ela só continua com ela, e não conta nos limites acima. Teto próprio: 20 por pessoa e 300 no total, a cada 24 horas.
- **Manipulação:** pergunta e hipótese são tratadas como dado, com tamanho limitado. As ferramentas só leem dados de exemplo, e nenhum segredo entra no prompt.
- **Retenção:** investigações expiram em 24 horas. O conteúdo é apagado do banco na próxima investigação iniciada depois disso. A tela avisa que a pergunta é registrada no LangSmith.
- **No clone:** limites de visitante desligados por padrão. Publicado na Vercel, ligados por padrão.

Limitações conhecidas: trocar de rede e navegador burla o limite, e pessoas na mesma rede o compartilham.

## 7. Armazenamento

- **Local:** SQLite, quando `DATABASE_URL` está vazia.
- **Demo:** Supabase, pelo Session pooler, com uma conexão por requisição. O Transaction pooler foi testado e descartado na onda 1, porque ignora o schema próprio.
- As tabelas ficam em um schema próprio, fora do que a API pública do Supabase expõe.
- Os mesmos testes de pausa, retomada e limite rodam nos dois modos.

## 8. Evals

### 8.1 Casos: 25, gerados por código com semente fixa

| Tipo | Quantidade |
|---|---|
| Uma causa | 10 |
| Duas causas | 5 |
| Pista falsa | 3 |
| Inconclusivo | 3 |
| Sem variação relevante | 2 |
| Fora do escopo ou manipulação | 2 |

- **15 de desenvolvimento**, usados para ajustar prompts e limites.
- **10 reservados**, rodados só para decidir a publicação. Se forem usados para ajuste, isso é declarado e novos casos são gerados.
- Os cenários da demo não fazem parte dos 25.
- Mais 6 casos traduzidos para inglês.
- A aprovação é automática e sem edição.

### 8.2 Métricas

| Métrica | Como mede | Publicação |
|---|---|---|
| Acerto | Desfecho certo e, quando houver causa, segmento e etapa certos | 80% ou mais nos 25 casos |
| Rastreabilidade | Números com evidência válida | 100% |
| Falsa certeza | Afirmou causa em caso inconclusivo ou sem variação | Informada |
| Custo e tempo | Por investigação | Informados |
| Acerto em inglês | Mesmo critério, 6 casos | Informado |

Em casos de duas causas, acertar exige a principal correta e a contribuinte citada. O resultado dos 10 reservados é publicado separadamente.

**O que 80% significa:** com 25 casos, 20 acertos indicam um desempenho real entre cerca de 61% e 91% (intervalo de Wilson, 95%). O README dirá isso.

O critério de publicação é calculado por código, sem LLM como juiz. Um juiz para clareza do texto fica para depois.

### 8.3 Comparação de base

Os 25 casos também rodam em uma versão simples: uma única chamada ao LLM com os dados resumidos. Se o agente não superar essa base, o README mostra isso. É a resposta para "por que precisa de um agente?".

## 9. Observabilidade

- Trace por investigação no LangSmith, com cenário, idioma, versão do prompt, modelo e desfecho.
- Custo, tokens e tempo aparecem na tela e no trace.
- Falhas reais escolhidas manualmente viram novos casos de eval.
- Sem LangSmith configurado, tudo funciona, exceto tracing e envio dos evals.

## 10. Interface

Duas páginas, em PT e EN. A primeira apresenta o case: problema, solução, resultado, como avaliar e como usar. A demo, em `/demo`, é uma conversa com o agente:

1. **Abertura:** uma história coloca o visitante no papel de quem precisa explicar a queda. A opção de executar ao vivo fica logo abaixo.
2. **Conversa:** cinco mensagens até a resposta, uma por vez, com um único próximo passo em destaque e um atalho para a conclusão. Ao vivo, mostra as etapas em tempo real e a revisão das hipóteses.
3. **Resposta:** causa, pesos, gráfico, hipóteses descartadas e evidências clicáveis.
4. **Construção:** a última mensagem explica a arquitetura, os evals e o papel do Igor.

Cada mensagem tem bastidores recolhidos, com quem fez o quê, ferramentas, tempo e custo. O modo técnico abre os mesmos dados num painel lateral.

Os exemplos gravados são eventos de execuções reais, exibidos pelos mesmos componentes, com data e modelo. Neles, um texto curto substitui a redação do agente nas suspeitas e na resposta, e a original fica a um clique. Os números nunca são escritos à mão. Precisa funcionar no celular e por teclado.

## 11. Repositório

```text
web/        Next.js
api/        FastAPI, grafo, ferramentas, gerador e cenários da demo
evals/      casos, execução e resultados
docs/       desenho, decisões e processo
scripts/    verify.sh
```

`./scripts/verify.sh` roda lint, tipos, testes e build, sem chamar LLM pago. Os evals rodam por comando separado.

**Evidência da orquestração:** especificação, instruções dos agentes, PRs por etapa e um registro do que o Igor decidiu, rejeitou ou corrigiu. O README diz claramente que o código foi escrito por agentes sob direção dele.

## 12. Ordem de construção

1. **Prova de risco:** grafo mínimo na Vercel, com streaming, pausa e retomada no Supabase.
2. **Dados e ferramentas**, com testes de cálculo.
3. **Agente**, rodando por linha de comando.
4. **Evals e base de comparação**, com ajustes nos 15 casos.
5. **API e proteções.**
6. **Interface e exemplos gravados.**
7. **Publicação:** casos reservados, README em PT e EN e teste do clone do zero.

Se o prazo apertar, cortar nesta ordem: gráfico, amostra em inglês, edição de hipóteses (mantendo aprovar e remover). **Não cortar** evals, rastreabilidade nem proteções.

## 13. Critérios de aceite

- [x] Um visitante vê um exemplo completo sem cadastro.
- [x] Um visitante executa uma investigação ao vivo, e a segunda é recusada com explicação.
- [x] Recarregar a página durante a aprovação retoma a mesma investigação.
- [x] Todo número do relatório abre a evidência de origem.
- [x] Um caso inconclusivo termina como inconclusivo.
- [x] Os evals atingem a meta, e os resultados estão no repositório.
- [x] Um clone limpo roda seguindo só o README e com apenas a chave da OpenAI.
- [x] Um CSV próprio roda alterando só os arquivos do cenário.
- [x] `./scripts/verify.sh` passa.
- [x] Nenhum segredo está no repositório ou no navegador.

## 14. Decisões que estavam em aberto

- **Modelo da OpenAI:** `gpt-6-luna`, escolhido na onda 4 ([evals](../evals/README.md)).
- **Nome do repositório:** `metric-investigator`, confirmado pelo Igor.
- **Visibilidade do repositório:** público depois do merge da onda 7, com licença MIT, por decisão do Igor.
