# Metric Investigator

[Read in English](README.md) · **[Ver o case](https://metric-investigator.vercel.app/pt)** · [Abrir a demo](https://metric-investigator.vercel.app/pt/demo)

**Um agente que encontra a causa provável quando uma métrica de e-commerce muda. Em dados sintéticos, ele acertou 75 de 75 execuções dos evals, contra 54 de uma única chamada ao mesmo LLM.**

- **Problema.** Quando a conversão cai, alguém precisa explicar o motivo, e rápido. Conferir segmento por segmento leva tempo, e um LLM sozinho pode apontar uma causa que não existe.
- **Solução.** O agente mede a queda, levanta suspeitas, espera você aprovar e testa nos dados. Quando os dados não apontam uma causa, ele diz que não sabe.
- **Diferencial.** O LLM decide o que investigar, e o código faz todas as contas. Todo número investigado tem origem rastreável.
- **Resultados.** Ele acertou 15 de 15 execuções com duas causas, e a chamada única não acertou nenhuma. Cada pergunta custa cerca de US$ 0,003 e leva 12 segundos (mediana).
- **Limites.** Os evals cobrem só 25 casos, e a resposta é uma causa provável, não uma prova. Para quedas com uma causa só, uma chamada ao LLM é mais barata e acerta quase o mesmo.

| Você quer | Comece por aqui |
|---|---|
| Entender o valor, sem código | [Página do case](https://metric-investigator.vercel.app/pt) e depois a [demo de dois minutos](https://metric-investigator.vercel.app/pt/demo) |
| Avaliar a engenharia | [Modo técnico](https://metric-investigator.vercel.app/pt/demo?tecnico=1), [grafo do agente](api/investigador/agente/grafo.py), [evals](evals/README.md) e [registro de decisões](docs/decisoes.md) |
| Fazer a sua pergunta | [Demo ao vivo](https://metric-investigator.vercel.app/pt/demo?caso=sua): uma execução grátis por dia e, depois, a [sua chave da OpenAI](#a-sua-chave-da-openai) |
| Clonar e adaptar | [Rodar na sua máquina](#rodar-na-sua-máquina), [usar os seus dados](#usar-os-seus-dados) e [trocar a marca](#trocar-a-marca) |

![A resposta do agente, com o modo técnico aberto ao lado](docs/imagens/resposta.pt.png)

A demo conta a história em cinco mensagens e leva uns dois minutos. Os exemplos são gravações de execuções reais, com um texto mais curto para a história. O original do agente fica a um clique. Também dá para rodar o agente ao vivo: uma vez por dia de graça, ou quantas precisar com a sua chave da OpenAI.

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

<details>
<summary><strong>Ver o grafo completo do LangGraph</strong></summary>

São 11 nós, com os nomes usados no [código](api/investigador/agente/grafo.py). Azul chama o LLM, branco é só código, e laranja é a pessoa.

```mermaid
flowchart TD
    inicio([Pergunta]) --> interpretar
    interpretar["<b>interpretar</b><br/>métrica e períodos"]
    medir_variacao["<b>medir_variacao</b><br/>a mudança é real?"]
    propor_hipoteses["<b>propor_hipoteses</b><br/>de 3 a 5 suspeitas"]
    aguardar_aprovacao[/"<b>aguardar_aprovacao</b><br/>interrupt: salva o estado e para"/]
    testar_hipotese[["<b>testar_hipotese</b><br/>LLM escolhe, código calcula"]]
    avaliar["<b>avaliar</b><br/>pesos e causas"]
    novas_hipoteses["<b>novas_hipoteses</b><br/>até 3, sem nova pausa"]
    redigir["<b>redigir</b><br/>texto sem números"]
    verificar["<b>verificar</b><br/>origem de cada número"]
    analise_direcionada["<b>analise_direcionada</b><br/>mais uma suspeita"]
    encerrar["<b>encerrar</b><br/>preenche os números"]

    interpretar --> medir_variacao
    medir_variacao --> propor_hipoteses
    propor_hipoteses --> aguardar_aprovacao
    aguardar_aprovacao ==>|uma execução por suspeita, em paralelo| testar_hipotese
    testar_hipotese --> avaliar
    avaliar -->|há causa| redigir
    avaliar -->|nada se sustenta, 1ª vez| novas_hipoteses
    novas_hipoteses ==> testar_hipotese
    redigir --> verificar
    verificar -->|texto reprovado, 1ª vez| redigir
    verificar -->|evidência fraca, 1ª vez| analise_direcionada
    analise_direcionada ==> testar_hipotese
    verificar -->|aprovado ou 2ª reprovação| encerrar

    interpretar -.->|fora do escopo| encerrar
    medir_variacao -.->|sem variação| encerrar
    aguardar_aprovacao -.->|cancelada| encerrar
    avaliar -.->|nada se sustenta de novo| encerrar
    encerrar --> fim([Relatório])

    classDef llm fill:#dfe6ff,stroke:#2b4acb,color:#16233a
    classDef codigo fill:#ffffff,stroke:#16233a,color:#16233a
    classDef pessoa fill:#ffe3c2,stroke:#e07a12,color:#16233a
    classDef ponta fill:#16233a,stroke:#16233a,color:#ffffff
    class interpretar,propor_hipoteses,testar_hipotese,novas_hipoteses,redigir,analise_direcionada llm
    class medir_variacao,avaliar,verificar,encerrar codigo
    class aguardar_aprovacao pessoa
    class inicio,fim ponta
```

Qualquer nó também pode ir direto para `encerrar` quando o LLM falha ou o limite de chamadas acaba. Nesse caso, a pessoa recebe um resultado parcial, e não um erro. Um teste compara este diagrama com as rotas do código.

</details>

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

## Do zero à produção

Defini o produto, tomei as decisões e dirigi agentes de código. Eles escreveram o código, com o Claude Code. Cada entrega só avançou depois do meu teste e do meu merge.

![Mapa do processo em nove etapas: problema, desenho, prova de risco, contas, agente, evals, API, interface e publicação. Há sete merges meus, quatro caminhos abandonados e o que decidi em cada etapa. A tabela abaixo traz os detalhes.](docs/imagens/processo.pt.png)

| Etapa | O que aconteceu | Onde ver |
|---|---|---|
| **1. Problema** | Comparei opções, como analista de dados, dossiê de empresas e análise de feedback. Escolhi investigar métricas: une análise e pesquisa, e a resposta certa pode ser conferida | [Desenho, v1](docs/desenho-v1.md) |
| **2. Desenho** | Fui entrevistado sobre os pontos fracos do primeiro fluxo e decidi cada um. Só então aprovei a especificação e o plano | [Desenho, v2](docs/desenho-v2.md), [especificação](docs/especificacao.md), [plano](docs/plano-ondas.md) |
| **3. Prova de risco** | Antes de investir no agente, um grafo mínimo provou que dava para pausar e retomar na Vercel | [PR 1](https://github.com/igorazevedo3/metric-investigator/pull/1) |
| **4. Contas** | Dados de exemplo e seis análises testadas, ainda sem LLM | [PR 2](https://github.com/igorazevedo3/metric-investigator/pull/2) |
| **5. Agente** | Investigação completa no terminal, com verificador de números | [PR 3](https://github.com/igorazevedo3/metric-investigator/pull/3) |
| **6. Evals** | Casos com resposta conhecida, escritos antes da primeira execução, e a comparação com uma chamada única | [PR 4](https://github.com/igorazevedo3/metric-investigator/pull/4) |
| **7. API** | Streaming, limite por pessoa e teto diário para proteger a chave | [PR 5](https://github.com/igorazevedo3/metric-investigator/pull/5) |
| **8. Interface** | Reprovei duas versões. A terceira nasceu de um protótipo aprovado antes do código | [PR 6](https://github.com/igorazevedo3/metric-investigator/pull/6) |
| **9. Publicação** | Medição final com os 10 casos guardados, teste de clone limpo e este README | [PR 7](https://github.com/igorazevedo3/metric-investigator/pull/7) |

Toda etapa de código seguiu o mesmo ciclo: critérios de aceite escritos antes, testes, verificação automática, uma PR e um roteiro de teste que eu executei.

### As decisões que definiram o produto

| Decidi | Em vez de | Por quê |
|---|---|---|
| A pessoa aprova as suspeitas antes do teste | A pessoa só acompanhar, como o agente de código recomendou | Controle sobre o que é investigado. Custo: salvar o estado durante a pausa |
| Análises prontas, e o LLM só escolhe | O LLM escrever SQL | Seguro, rastreável e fácil de avaliar. Custo: só investiga o que elas cobrem |
| Causa principal e contribuintes, com peso | Uma causa só | Quedas reais podem ter mais de uma. É onde a chamada única falha |
| Publicar só com 80% de acerto e todo número rastreável | Publicar com qualquer nota | Os evals viram critério de lançamento. A meta foi definida antes do código |
| Exemplos gravados e uma execução grátis por dia. Depois dela, a chave do visitante | Pedir a chave logo de início ou mostrar só gravações | Qualquer pessoa vê o valor sem configurar nada, o meu gasto fica limitado, e quem quer mais continua. No começo, eu tinha descartado a chave do visitante |
| SQLite no clone e Supabase na demo | Banco externo para todos | Quem clona só precisa da chave da OpenAI |

### O que deu errado e mudou o caminho

- **A aprovação era pulada.** No meu teste, a página aprovava as suspeitas sozinha. Os testes do agente não pegavam, porque sempre clicavam antes de as suspeitas ficarem prontas.
- **A interface passava nos testes e era ruim de usar.** A primeira versão pulava na tela, e a segunda não contava uma história. Passei a exigir um protótipo antes do código.
- **A comparação dos evals estava injusta.** Questionei uma saída estranha, e a chamada única podia responder com um segmento em branco. Depois da correção, ela foi medida de novo.
- **A segunda causa era descartada.** Os evals mostraram que o corte era o mesmo da causa principal, mesmo depois do desconto da sobreposição.
- **Um modelo 13 vezes mais caro não acertou mais.** Ficou o mais barato.
- **O banco e o primeiro deploy falharam cedo.** Uma das conexões do Supabase ignorava o schema do projeto, e o disco da Vercel é somente leitura. A prova de risco existia para isso.

O [registro de decisões](docs/decisoes.md) tem a lista completa, com quem decidiu e o motivo.

## A sua chave da OpenAI

Depois da execução grátis, a demo aceita a sua chave. Uma investigação custa cerca de US$ 0,003, na sua conta.

- **Ela não é gravada.** A chave fica na memória da página e some ao recarregar. Ela passa pelo servidor da demo a cada etapa, por HTTPS, e não vai para o banco, o log nem o LangSmith. Há [testes](api/tests/test_rotas.py) para isso.
- **Ela nunca é trocada.** Uma investigação que começa com a sua chave só continua com ela.
- **Crie uma chave só para isso,** com [validade curta e limite de gasto](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety), e revogue no fim. Se preferir não enviar uma chave ao servidor de outra pessoa, rode o projeto na sua máquina.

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

Abra http://localhost:3000/pt/demo?caso=sua para fazer a sua pergunta. No clone não há limite de execuções, e o estado fica em um arquivo SQLite.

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

## Trocar a marca

| O quê | Onde |
|---|---|
| Nome, assinatura e links | `web/lib/marca.ts` |
| Cores | topo de `web/app/estilos.css` |
| Fontes | `web/app/[idioma]/layout.tsx` |
| Logo e ícone | `web/public/logo-iamv.png` e `web/app/icon.svg` |
| Textos da página do case | `web/lib/textos-lp.ts` |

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
docs/      desenho, especificação, plano e decisões
scripts/   verify.sh: lint, tipos, testes e build, sem chamar o LLM
```

Para publicar a sua própria versão, siga as seções 3 a 5 do [.env.example](.env.example).

## Limitações

- **Aponta causa provável, e não prova.** Ele mostra onde a queda se concentra e o que coincide com ela.
- **Não procura causas cruzadas**, como "celular, e só no Nordeste".
- **Compara os últimos 7 dias com os 7 anteriores**, se a pergunta não citar datas. Mudanças lentas, ao longo de meses, não foram testadas.
- **O limite da demo pode ser burlado** por quem troca de rede e de navegador. Há um teto diário para todos.
- **Testado só no Chrome.** Safari, Firefox e leitores de tela ainda não foram testados.

## Contribuir

Forks e pull requests são bem-vindos: veja o [CONTRIBUTING.md](CONTRIBUTING.md#como-contribuir). Para avisar de um problema de segurança em particular, veja o [SECURITY.md](SECURITY.md#segurança).

## Licença

[MIT](LICENSE) para o código. O nome e o logo da IAMV Consulting não entram na licença: troque na sua cópia.

Feito por [Igor Vaz](https://www.linkedin.com/in/igor-vaz/) · [IAMV Consulting](https://lp.iamv-consulting.com.br/).
