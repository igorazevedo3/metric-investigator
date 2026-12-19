# Metric Investigator

[Leia em português](README.md) · **[Open the demo](https://metric-investigator.vercel.app/en)**

An agent that investigates why an e-commerce metric changed. It measures the drop, forms suspicions, waits for your approval, tests them against the data and answers with the likely cause. When the data does not point to a cause, it says it does not know.

![The agent's answer, with technical mode open next to it](docs/imagens/resposta.en.png)

The demo tells the story in five messages and takes about two minutes. The examples are recordings of real runs, with shorter text for the story. The agent's original text is one click away. You can also run the agent live, once a day.

The code, the docs and the pull requests are in Portuguese. The app works in both languages.

## How it works

**The LLM decides what to investigate. Code does all the math.**

```mermaid
flowchart LR
    question([Question]) --> understand[Understands the question<br/>LLM]
    understand --> measure[Measures the change<br/>code]
    measure --> suspect[Forms suspicions<br/>LLM]
    suspect --> approve[/You approve, edit<br/>or add/]
    approve --> test[Tests in parallel<br/>LLM chooses, code computes]
    test --> write[Writes<br/>LLM]
    write --> check{Does every number<br/>have a source?<br/>code}
    check -->|No| write
    check -->|Yes| answer([Answer])
    test -.->|Nothing holds up| second[Second round<br/>of suspicions]
    second -.-> test
```

- **Traceable numbers.** The LLM never types a number. It writes codes such as `{{E1.variacao_pct}}`, and code fills in the value. On the page, each investigated number opens the math behind it.
- **A real pause.** LangGraph saves the state and the function ends while you decide. The run resumes in a separate request.
- **No double counting.** If two causes hit the same customers, that part of the drop is counted only once.
- **No SQL from the LLM.** It chooses among six ready-made, tested analyses.

## Did this really need an agent?

I compared it with a single call to the same LLM, which gets the math already done. There are 25 cases with a known answer, 3 runs each:

| | Agent | Single call |
|---|---|---|
| **Correct runs** | **75 of 75** | 54 of 75 |
| Only the 10 cases held back until the end | 30 of 30 | 21 of 30 |
| Cases with two causes | 15 of 15 | 0 of 15 |
| Claimed a cause that did not exist | 0 | 4 |
| Cost per question | US$0.0026 | US$0.0004 |
| Median time | 12 s | 4 s |

For drops with a single cause, the single call nearly ties and costs less. The agent pays off when there is more than one cause, or when nothing really changed.

**Read with care:** the data is synthetic, and 25 cases are few. Real performance is somewhere between about 87% and 100% (95% interval). The method, cases and limitations are in [evals/README.md](evals/README.md), in Portuguese.

## Run it on your machine

You need [uv](https://docs.astral.sh/uv/getting-started/installation/), [Node.js 24](https://nodejs.org) and an [OpenAI key](https://platform.openai.com/api-keys) with credit. One investigation costs about US$0.003.

```bash
git clone https://github.com/igorazevedo3/metric-investigator.git
cd metric-investigator
cp .env.example .env
```

Open `.env`, fill in `OPENAI_API_KEY` and leave the rest as it is. Then use two terminals, both starting from the project folder.

Terminal 1, the API:

```bash
cd api
uv run --env-file ../.env uvicorn main:app --port 8123
```

Terminal 2, the page:

```bash
cd web
corepack pnpm install
corepack pnpm dev
```

Open http://localhost:3000 and click "Rather ask your own question?". A clone has no run limit, and the state lives in a SQLite file.

It also works from the terminal alone:

```bash
cd api
uv run --env-file ../.env python -m investigador.agente.cli cenarios/duas-causas --idioma en
```

## Use your own data

Create a folder in `api/cenarios/`, for example `my-store`, with two files and an optional third. No code changes are needed.

**`dados.csv`**: one row per day and combination of segments, covering at least 8 weeks.

```csv
day,plan,source,visits,signups,subscriptions
2026-09-01,basic,partners,905,271,108
2026-09-01,basic,site,1512,455,181
```

**`config.yaml`**: says what each column is. The funnel goes from the largest step to the smallest. The keys stay in Portuguese.

```yaml
nome: My store
coluna_data: day
dimensoes: [plan, source]
funil: [visits, signups, subscriptions]
metricas:
  subscription_rate: { numerador: subscriptions, denominador: visits }
```

**`eventos.csv`** (optional): what happened in the period, such as a campaign or a deploy. It helps the agent form suspicions.

```csv
data,tipo,descricao,dimensao,valor
2026-11-10,site,New form for people coming from partners,source,partners
```

Check the folder before investigating. The command lists each problem and how to fix it, in Portuguese:

```bash
cd api
uv run python -m investigador.dados.validar cenarios/my-store
```

Then restart the API, pick your store on the page and name your metric in the question: "Why did the subscription rate drop last week?".

**Privacy:** the CSV stays on your machine, but totals per segment and the events are sent to OpenAI. Do not include personal data.

## How it was built

The product and the decisions are Igor Azevedo's, who directed coding agents. The agents wrote the code, using Claude Code.

1. **Before any code:** an interview, a flow design and a [specification](especificacao.md) with acceptance criteria.
2. **Seven waves**, each with a fixed scope, tests, one pull request and a manual test script ([plan](plano-ondas.md)). No agent merged anything.
3. **A record of who decided what**, and why ([decisions](docs/decisoes.md)).

What human review changed:

- **The skipped approval.** In a manual test, Igor noticed that the page approved the suspicions by itself. The agent's tests missed it because they always clicked before the suspicions were ready.
- **The interface, rebuilt twice.** The first two versions passed the tests and were rejected in use. The third came from a prototype approved before the code.
- **An unfair comparison.** A question about the eval output revealed that the single call could answer with a blank segment.

## Stack

| Part | Built with |
|---|---|
| Agent | LangGraph, LangChain, OpenAI `gpt-6-luna` |
| API | FastAPI, with streamed responses |
| Page | Next.js, React, TypeScript |
| Observability | LangSmith, optional in a clone |
| State and limits | Supabase in the demo, SQLite in a clone |
| Deployment | Vercel, checked by GitHub Actions |

```text
api/       agent, analyses, limits and sample scenarios
web/       the page, in Portuguese and English
evals/     cases, scores and results
docs/      decision log
scripts/   verify.sh: lint, types, tests and build, without calling the LLM
```

To deploy your own version, follow sections 3 to 5 of [.env.example](.env.example).

## Limitations

- **It points to a likely cause, not proof.** It shows where the drop is concentrated and what coincides with it.
- **It does not look for crossed causes**, such as "mobile, and only in the Northeast".
- **It compares the last 7 days with the 7 before them**, unless the question gives dates. Slow changes over months were not tested.
- **The demo limit can be bypassed** by switching networks and browsers. There is a daily cap for everyone.
- **Tested only in Chrome.** Safari, Firefox and screen readers have not been tested yet.

## License

[MIT](LICENSE). Made by [Igor Azevedo](https://www.linkedin.com/in/igor-vaz/).
