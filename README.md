# Metric Investigator

[Leia em português](README.pt.md) · **[See the case](https://metric-investigator.vercel.app/en)** · [Open the demo](https://metric-investigator.vercel.app/en/demo)

**An agent that finds the likely cause when an e-commerce metric changes. On synthetic data, it got 75 of 75 eval runs right, against 54 for a single call to the same LLM.**

- **Problem.** When conversion drops, someone has to explain why, and quickly. Checking segment by segment takes time, and an LLM on its own can name a cause that does not exist.
- **Solution.** The agent measures the drop, forms suspicions, waits for your approval and tests them against the data. When the data does not point to a cause, it says it does not know.
- **What makes it different.** The LLM decides what to investigate, and code does all the math. Every investigated number can be traced to its source.
- **Results.** It solved 15 of 15 runs with two causes, where the single call solved none. Each question costs about US$0.003 and takes 12 seconds (median).
- **Limits.** The evals cover only 25 cases, and the answer is a likely cause, not proof. For drops with a single cause, one LLM call is cheaper and nearly as accurate.

| You want to | Start here |
|---|---|
| Understand the value, with no code | [Case page](https://metric-investigator.vercel.app/en), then the [two-minute demo](https://metric-investigator.vercel.app/en/demo) |
| Review the engineering | [Technical mode](https://metric-investigator.vercel.app/en/demo?tecnico=1), [agent graph](api/investigador/agente/grafo.py), [evals](evals/README.md) and [decision log](docs/decisoes.md) |
| Ask your own question | [Live demo](https://metric-investigator.vercel.app/en/demo?caso=sua): one free run a day, then [your own OpenAI key](#your-own-openai-key) |
| Clone and adapt | [Run it on your machine](#run-it-on-your-machine), [use your own data](#use-your-own-data) and [change the brand](#change-the-brand) |

![The agent's answer, with technical mode open next to it](docs/imagens/resposta.en.png)

The demo tells the story in five messages and takes about two minutes. The examples are recordings of real runs, with shorter text for the story. The agent's original text is one click away. You can also run the agent live: once a day for free, or as often as you need with your own OpenAI key.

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

<details>
<summary><strong>See the full LangGraph graph</strong></summary>

There are 11 nodes, with the names used in the [code](api/investigador/agente/grafo.py). Blue calls the LLM, white is code only, and orange is the person.

```mermaid
flowchart TD
    inicio([Question]) --> interpretar
    interpretar["<b>interpretar</b><br/>metric and periods"]
    medir_variacao["<b>medir_variacao</b><br/>is the change real?"]
    propor_hipoteses["<b>propor_hipoteses</b><br/>3 to 5 suspicions"]
    aguardar_aprovacao[/"<b>aguardar_aprovacao</b><br/>interrupt: saves the state and stops"/]
    testar_hipotese[["<b>testar_hipotese</b><br/>LLM chooses, code computes"]]
    avaliar["<b>avaliar</b><br/>weights and causes"]
    novas_hipoteses["<b>novas_hipoteses</b><br/>up to 3, with no new pause"]
    redigir["<b>redigir</b><br/>text without numbers"]
    verificar["<b>verificar</b><br/>source of each number"]
    analise_direcionada["<b>analise_direcionada</b><br/>one more suspicion"]
    encerrar["<b>encerrar</b><br/>fills in the numbers"]

    interpretar --> medir_variacao
    medir_variacao --> propor_hipoteses
    propor_hipoteses --> aguardar_aprovacao
    aguardar_aprovacao ==>|one run per suspicion, in parallel| testar_hipotese
    testar_hipotese --> avaliar
    avaliar -->|a cause was found| redigir
    avaliar -->|nothing holds up, 1st time| novas_hipoteses
    novas_hipoteses ==> testar_hipotese
    redigir --> verificar
    verificar -->|text rejected, 1st time| redigir
    verificar -->|weak evidence, 1st time| analise_direcionada
    analise_direcionada ==> testar_hipotese
    verificar -->|approved, or rejected twice| encerrar

    interpretar -.->|out of scope| encerrar
    medir_variacao -.->|no real change| encerrar
    aguardar_aprovacao -.->|cancelled| encerrar
    avaliar -.->|nothing holds up again| encerrar
    encerrar --> fim([Report])

    classDef llm fill:#dfe6ff,stroke:#2b4acb,color:#16233a
    classDef codigo fill:#ffffff,stroke:#16233a,color:#16233a
    classDef pessoa fill:#ffe3c2,stroke:#e07a12,color:#16233a
    classDef ponta fill:#16233a,stroke:#16233a,color:#ffffff
    class interpretar,propor_hipoteses,testar_hipotese,novas_hipoteses,redigir,analise_direcionada llm
    class medir_variacao,avaliar,verificar,encerrar codigo
    class aguardar_aprovacao pessoa
    class inicio,fim ponta
```

Any node can also go straight to `encerrar` (finish) when the LLM fails or the call limit runs out. The person then gets a partial result instead of an error. A test compares this diagram with the routes in the code.

</details>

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

## From zero to production

I defined the product, made the decisions and directed coding agents. They wrote the code, using Claude Code. Each delivery moved forward only after my own test and my merge.

![Process map in nine stages: problem, design, risk check, math, agent, evals, API, interface and release. It shows my seven merges, four abandoned paths and what I decided at each stage. The table below has the details.](docs/imagens/processo.en.png)

| Stage | What happened | Where to look |
|---|---|---|
| **1. Problem** | I compared options such as a data analyst, company profiles and feedback analysis. I chose to investigate metrics: it combines analysis and research, and the right answer can be checked | [Design, v1](docs/desenho-v1.md) |
| **2. Design** | I was interviewed about the weak points of the first flow and settled each one. Only then did I approve the specification and the plan | [Design, v2](docs/desenho-v2.md), [specification](docs/especificacao.md), [plan](docs/plano-ondas.md) |
| **3. Risk check** | Before investing in the agent, a minimal graph proved that it could pause and resume on Vercel | [PR 1](https://github.com/igorazevedo3/metric-investigator/pull/1) |
| **4. Math** | Sample data and six tested analyses, still without an LLM | [PR 2](https://github.com/igorazevedo3/metric-investigator/pull/2) |
| **5. Agent** | A full investigation in the terminal, with a number checker | [PR 3](https://github.com/igorazevedo3/metric-investigator/pull/3) |
| **6. Evals** | Cases with a known answer, written before the first run, and the comparison with a single call | [PR 4](https://github.com/igorazevedo3/metric-investigator/pull/4) |
| **7. API** | Streaming, a limit per person and a daily cap to protect the key | [PR 5](https://github.com/igorazevedo3/metric-investigator/pull/5) |
| **8. Interface** | I rejected two versions. The third came from a prototype approved before the code | [PR 6](https://github.com/igorazevedo3/metric-investigator/pull/6) |
| **9. Release** | Final measurement on the 10 held-back cases, a clean-clone test and this README | [PR 7](https://github.com/igorazevedo3/metric-investigator/pull/7) |

Every coding stage followed the same cycle: acceptance criteria written first, tests, an automated check, one pull request and a test script that I ran myself.

### The decisions that shaped the product

| I chose | Instead of | Why |
|---|---|---|
| A person approves the suspicions before testing | The person only watching, as the coding agent recommended | Control over what gets investigated. Cost: saving the state during the pause |
| Ready-made analyses that the LLM only picks | The LLM writing SQL | Safe, traceable and easy to evaluate. Cost: it only investigates what they cover |
| A main cause plus contributors, with weights | A single cause | Real drops can have more than one. This is where the single call fails |
| Releasing only at 80% accuracy with every number traceable | Releasing with any score | Evals become the release bar. It was set before the code |
| Recorded examples and one free live run a day. After that, the visitor's own key | Asking for a key up front, or showing only recordings | Anyone can see the value without setup, my spending stays capped, and whoever wants more can continue. At first I had ruled out visitor keys |
| SQLite in a clone and Supabase in the demo | An external database for everyone | A clone needs only the OpenAI key |

### What went wrong and changed the path

- **The approval was being skipped.** In my test, the page approved the suspicions by itself. The agent's tests missed it because they always clicked before the suspicions were ready.
- **The interface passed the tests and was bad to use.** The first version jumped around the screen, and the second told no story. I started requiring a prototype before the code.
- **The eval comparison was unfair.** I questioned an odd output, and it turned out the single call could answer with a blank segment. Once fixed, it was measured again.
- **The second cause was being dropped.** The evals showed that its cutoff was the same as the main cause's, even after removing the overlap.
- **A model 13 times more expensive was not more accurate.** The cheaper one stayed.
- **The database and the first deploy failed early.** One of the Supabase connections ignored the project's schema, and Vercel's disk is read-only. That is what the risk check was for.

The [decision log](docs/decisoes.md) has the full list, with who decided and why. It is in Portuguese.

## Your own OpenAI key

After the free run, the demo accepts your key. An investigation costs about US$0.003, on your account.

- **It is not stored.** The key stays in the page's memory and is gone when you reload. It goes through the demo server at each step, over HTTPS, and is not written to the database, the logs or LangSmith. [Tests](api/tests/test_rotas.py) check this.
- **It is never swapped.** An investigation that starts with your key only continues with your key.
- **Create a key just for this,** with a [short expiration and a spend limit](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety), and revoke it afterwards. If you would rather not send a key to someone else's server, run the project on your machine.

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

Open http://localhost:3000/en/demo?caso=sua to ask your question. A clone has no run limit, and the state lives in a SQLite file.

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

## Change the brand

| What | Where |
|---|---|
| Name, signature and links | `web/lib/marca.ts` |
| Colors | top of `web/app/estilos.css` |
| Fonts | `web/app/[idioma]/layout.tsx` |
| Logo and icon | `web/public/logo-iamv.png` and `web/app/icon.svg` |
| Case page text | `web/lib/textos-lp.ts` |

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
docs/      design, specification, plan and decisions
scripts/   verify.sh: lint, types, tests and build, without calling the LLM
```

To deploy your own version, follow sections 3 to 5 of [.env.example](.env.example).

## Limitations

- **It points to a likely cause, not proof.** It shows where the drop is concentrated and what coincides with it.
- **It does not look for crossed causes**, such as "mobile, and only in the Northeast".
- **It compares the last 7 days with the 7 before them**, unless the question gives dates. Slow changes over months were not tested.
- **The demo limit can be bypassed** by switching networks and browsers. There is a daily cap for everyone.
- **Tested only in Chrome.** Safari, Firefox and screen readers have not been tested yet.

## Contributing

Forks and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem in private, see [SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE) for the code. The IAMV Consulting name and logo are not included: replace them in your copy.

Made by [Igor Vaz](https://www.linkedin.com/in/igor-vaz/) · [IAMV Consulting](https://lp.iamv-consulting.com.br/).
