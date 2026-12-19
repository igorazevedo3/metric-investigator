# Metric Investigator

[Read in English](README.en.md) · **[Abrir a demo](https://metric-investigator.vercel.app/pt)**

Um agente que investiga por que uma métrica de e-commerce mudou. Ele mede a queda, propõe suspeitas, espera você aprovar, testa nos dados e responde com a causa provável. Quando os dados não apontam uma causa, ele diz que não sabe.

![A resposta do agente, com o modo técnico aberto ao lado](docs/imagens/resposta.pt.png)

A demo conta a história em cinco mensagens e leva uns dois minutos. Os exemplos são gravações de execuções reais, com um texto mais curto para a história. O original do agente fica a um clique. Também dá para rodar o agente ao vivo, uma vez por dia.

## Como funciona

**O LLM decide o que investigar. O código faz todas as contas.**

```mermaid
flowchart LR
    pergunta([Pergunta]) --> entende[Entende a pergunta<br/>LLM]
    entende --> mede[Mede a mudança<br/>código]
    mede --> suspeita[Levanta suspeitas<br/>LLM]
    suspeita --> aprova[/Você aprova, edita<br/>ou inclui/]
    aprova --> testa[Testa em paralelo<br/>LLM escolhe, código calcula]
    testa --> escreve[Escreve<br/>LLM]
    escreve --> confere{Todo número<br/>tem origem?<br/>código}
    confere -->|Não| escreve
    confere -->|Sim| resposta([Resposta])
    testa -.->|Nada se sustenta| suspeita2[Segunda rodada<br/>de suspeitas]
    suspeita2 -.-> testa
```

- **Números rastreáveis.** O LLM nunca digita um número. Ele escreve códigos como `{{E1.variacao_pct}}`, e o código preenche o valor. Na página, cada número investigado abre a conta que o gerou.
- **Pausa de verdade.** O LangGraph salva o estado e encerra a função enquanto você decide. A retomada acontece em outra requisição.
- **Causas sem contagem dupla.** Se duas causas atingem os mesmos clientes, essa parte da queda é contada uma vez só.
- **Sem SQL do LLM.** Ele escolhe entre seis análises prontas e testadas.

## Precisava mesmo de um agente?

Comparei com uma única chamada ao mesmo LLM, que recebe as contas já prontas. São 25 casos com resposta conhecida, 3 vezes cada:

| | Agente | Uma chamada |
|---|---|---|
| **Execuções certas** | **75 de 75** | 54 de 75 |
| Só os 10 casos guardados até o fim | 30 de 30 | 21 de 30 |
| Casos com duas causas | 15 de 15 | 0 de 15 |
| Afirmou uma causa que não existia | 0 | 4 |
| Custo por pergunta | US$ 0,0026 | US$ 0,0004 |
| Tempo mediano | 12 s | 4 s |

Para quedas com uma causa só, a chamada única quase empata e custa menos. O agente se paga quando há mais de uma causa ou quando nada mudou de verdade.

**Leia com cuidado:** os dados são sintéticos, e 25 casos são poucos. O desempenho real está entre cerca de 87% e 100% (intervalo de 95%). Método, casos e limitações estão em [evals/README.md](evals/README.md).

## Rodar na sua máquina

Você precisa de [uv](https://docs.astral.sh/uv/getting-started/installation/), [Node.js 24](https://nodejs.org) e uma [chave da OpenAI](https://platform.openai.com/api-keys) com crédito. Uma investigação custa cerca de US$ 0,003.

```bash
git clone https://github.com/igorazevedo3/metric-investigator.git
cd metric-investigator
cp .env.example .env
```

Abra o `.env`, preencha `OPENAI_API_KEY` e deixe o resto como está. Depois, use dois terminais, os dois a partir da pasta do projeto.

Terminal 1, a API:

```bash
cd api
uv run --env-file ../.env uvicorn main:app --port 8123
```

Terminal 2, a página:

```bash
cd web
corepack pnpm install
corepack pnpm dev
```

Abra http://localhost:3000 e clique em "Prefere fazer a sua pergunta?". No clone não há limite de execuções, e o estado fica em um arquivo SQLite.

Também funciona só pelo terminal:

```bash
cd api
uv run --env-file ../.env python -m investigador.agente.cli cenarios/duas-causas
```

## Usar os seus dados

Crie uma pasta em `api/cenarios/`, por exemplo `minha-loja`, com dois arquivos e um opcional. Não é preciso mudar código.

**`dados.csv`**: uma linha por dia e combinação de segmentos, com pelo menos 8 semanas.

```csv
dia,plano,origem,visitas,cadastros,assinaturas
2026-09-01,basico,parceiros,905,271,108
2026-09-01,basico,site,1512,455,181
```

**`config.yaml`**: diz o que é cada coluna. O funil vai da etapa maior para a menor.

```yaml
nome: Minha loja
coluna_data: dia
dimensoes: [plano, origem]
funil: [visitas, cadastros, assinaturas]
metricas:
  taxa_assinatura: { numerador: assinaturas, denominador: visitas }
```

**`eventos.csv`** (opcional): o que aconteceu no período, como uma campanha ou um deploy. Ajuda o agente a levantar suspeitas.

```csv
data,tipo,descricao,dimensao,valor
2026-11-10,site,Novo formulário para quem vem de parceiros,origem,parceiros
```

Confira a pasta antes de investigar. O comando mostra cada problema e como corrigir:

```bash
cd api
uv run python -m investigador.dados.validar cenarios/minha-loja
```

Depois, reinicie a API, escolha a sua loja na página e cite a sua métrica na pergunta: "Por que a taxa de assinatura caiu na última semana?".

**Privacidade:** o CSV fica na sua máquina, mas os totais por segmento e os eventos vão para a OpenAI. Não inclua dados pessoais.

## Como foi construído

O produto e as decisões são do Igor Azevedo, que dirigiu agentes de código. O código foi escrito pelos agentes, com o Claude Code.

1. **Antes do código:** entrevista, desenho do fluxo e [especificação](especificacao.md) com critérios de aceite.
2. **Sete ondas**, cada uma com escopo fechado, testes, uma PR e um roteiro de teste manual ([plano](plano-ondas.md)). Nenhum merge foi feito por agente.
3. **Registro de quem decidiu o quê**, com o motivo ([decisões](docs/decisoes.md)).

O que a revisão humana mudou:

- **A aprovação pulada.** No teste manual, o Igor viu que a página aprovava as suspeitas sozinha. Os testes do agente não pegavam, porque sempre clicavam antes de as suspeitas ficarem prontas.
- **A interface refeita duas vezes.** As duas primeiras versões passavam nos testes e foram reprovadas no uso. A terceira nasceu de um protótipo aprovado antes do código.
- **Uma comparação injusta.** Uma dúvida sobre a saída dos evals revelou que a chamada única podia responder com um segmento em branco.

## Tecnologias

| Parte | Com o quê |
|---|---|
| Agente | LangGraph, LangChain, OpenAI `gpt-6-luna` |
| API | FastAPI, com respostas em streaming |
| Página | Next.js, React, TypeScript |
| Observabilidade | LangSmith, opcional no clone |
| Estado e limites | Supabase na demo, SQLite no clone |
| Publicação | Vercel, com verificação no GitHub Actions |

```text
api/       agente, análises, limites e cenários de exemplo
web/       a página, em português e inglês
evals/     casos, notas e resultados
docs/      registro de decisões
scripts/   verify.sh: lint, tipos, testes e build, sem chamar o LLM
```

Para publicar a sua própria versão, siga as seções 3 a 5 do [.env.example](.env.example).

## Limitações

- **Aponta causa provável, e não prova.** Ele mostra onde a queda se concentra e o que coincide com ela.
- **Não procura causas cruzadas**, como "celular, e só no Nordeste".
- **Compara os últimos 7 dias com os 7 anteriores**, se a pergunta não citar datas. Mudanças lentas, ao longo de meses, não foram testadas.
- **O limite da demo pode ser burlado** por quem troca de rede e de navegador. Há um teto diário para todos.
- **Testado só no Chrome.** Safari, Firefox e leitores de tela ainda não foram testados.

## Licença

[MIT](LICENSE). Feito por [Igor Azevedo](https://www.linkedin.com/in/igor-vaz/).
