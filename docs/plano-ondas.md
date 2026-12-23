# Plano de ondas: metric-investigator

[Especificação](especificacao.md), aprovada em 2026-12-19. [Desenho](desenho-v2.md).

**Status:** as 7 ondas foram concluídas em 2026-12-19.

## 1. Como cada onda funciona

1. Tarefas detalhadas escritas na abertura da onda, com o que a anterior ensinou.
2. Teste antes do código para cálculos, regras de decisão e limites.
3. `./scripts/verify.sh`, depois o judge (5 checks, no máximo 3 rodadas).
4. Uma PR por onda, com roteiro de teste. **O merge é sempre do Igor.**
5. Uma linha em `docs/decisoes.md` para cada decisão, rejeição ou correção do Igor.

Critério de aceite não muda depois do fato. Se estiver errado, a onda para e o Igor decide.

## 2. Visão geral

| Onda | Entrega | MoSCoW | Depende de |
|---|---|---|---|
| 1. Fundação e prova de risco | Grafo mínimo na Vercel que pausa e retoma | must | nenhuma |
| 2. Dados e análises | Cenários gerados e 6 ferramentas testadas | must | 1 |
| 3. Agente | Investigação completa por linha de comando | must | 2 |
| 4. Evals | Nota do agente contra a base simples | must | 3 |
| 5. API e proteções | Rotas com streaming e limites da demo | must | 3 |
| 6. Interface | App em PT e EN com exemplos gravados | must | 5 |
| 7. Publicação | Demo no ar, README e clone testado | must | 4 e 6 |
| 8. Página do case e chave do visitante | Apresentação no endereço principal e uso além da cota grátis | must | 7 |

As ondas 4 e 5 podem andar em paralelo: não escrevem nos mesmos arquivos.

**Should:** gráfico no relatório, 6 casos em inglês.
**Could:** edição do texto das hipóteses. Aprovar, remover e incluir continuam na onda 6.
**Won't:** login, upload na demo, banco externo como fonte, SQL livre, chat, LLM como juiz.

## 3. Ondas

### Onda 1: Fundação e prova de risco

**Objetivo:** provar que o desenho roda na Vercel antes de investir no agente.
**Superfície:** raiz do repositório, `api/`, `web/` (mínimo), `scripts/`, `docs/`.

- [x] Um grafo de 3 etapas transmite eventos em tempo real na URL da Vercel.
- [x] Ele pausa, a função encerra e uma nova requisição retoma do mesmo ponto, com o estado no Supabase.
- [x] O mesmo teste passa localmente com SQLite, sem `DATABASE_URL`.
- [x] As tabelas ficam em schema próprio, fora do `public`.
- [x] Um trace da execução aparece no LangSmith.
- [x] `./scripts/verify.sh` passa local e no GitHub Actions.

**Pontos de atenção:** Services da Vercel está em Beta, e o pooler perde configurações de sessão entre transações, o que afeta a escolha do schema. Se Services falhar, usar dois projetos na Vercel. Se o pooler falhar, testar o Session pooler.

### Onda 2: Dados e análises

**Objetivo:** ter números corretos antes de envolver um LLM.
**Superfície:** `dados/`, `api/analise/`, testes correspondentes.

- [x] O gerador cria o mesmo cenário para a mesma semente.
- [x] As 6 ferramentas retornam evidências com ID, parâmetros e valores.
- [x] A soma dos efeitos taxa e mix é igual à mudança total, com tolerância de 1e-9.
- [x] Com duas causas plantadas e sobrepostas, a soma dos pesos não passa da mudança explicada.
- [x] O validador aponta coluna ausente, data inválida, contagem negativa e histórico curto.

### Onda 3: Agente

**Objetivo:** investigar um cenário do início ao fim pelo terminal.
**Superfície:** `api/agente/`, testes correspondentes. Ampliada em 2026-12-19, com aprovação do Igor, para `analise/ferramentas.py`, `armazenamento.py`, `contratos.py` e `dados/base.py`.

- [x] Um cenário de causa única chega a `causa_encontrada` com o segmento correto.
- [x] Os 6 desfechos têm teste com LLM simulado.
- [x] Um relatório com número sem evidência é reprovado pelo verificador.
- [x] A segunda reprovação encerra como `inconclusivo`.
- [x] Atingir o limite de chamadas encerra com resultado parcial, sem exceção.

### Onda 4: Evals

**Objetivo:** saber se o agente é bom e se supera uma chamada simples ao LLM.
**Superfície:** `evals/`; ajustes em prompts e limites de `api/agente/`. Ampliada em 2026-12-19, com aprovação do Igor, para `agente/texto.py`, `api/pyproject.toml`, `scripts/verify.sh` e `especificacao.md`.

- [x] Os 25 casos seguem a distribuição da especificação, com 10 reservados.
- [x] Um comando roda os casos e grava acerto, rastreabilidade, falsa certeza, custo e tempo.
- [x] A base simples roda nos mesmos casos de desenvolvimento.
- [x] Pelo menos 2 modelos são comparados, com a escolha registrada.
- [x] Nos 15 casos de desenvolvimento: acerto de 80% ou mais e rastreabilidade de 100%.

### Onda 5: API e proteções

**Objetivo:** expor o agente sem expor a chave nem o orçamento.
**Superfície:** `api/rotas/`, `api/limites/`, testes correspondentes. Ampliada em 2026-12-19, com aprovação do Igor, para `app.py`, `config.py`, `armazenamento.py`, `preparar.py`, `.env.example`, docs e a remoção de `prova.py`.

- [x] A segunda execução da mesma pessoa é recusada com motivo legível.
- [x] Duas requisições simultâneas consomem uma única execução.
- [x] Atingir o teto diário bloqueia novas execuções antes de chamar o LLM.
- [x] Sem o cookie de quem criou, a investigação responde 404.
- [x] Aprovar duas vezes não executa duas vezes.
- [x] Nenhum IP puro é gravado.

### Onda 6: Interface

**Objetivo:** quem avalia o case entender o valor em 2 minutos.
**Superfície:** `web/`, com as gravações em `web/gravacoes/`. Ampliada com a aprovação do Igor: `scripts/verify.sh`, para o gate rodar os testes da interface.

- [x] Um exemplo gravado roda sem cadastro e sem chamar o LLM.
- [x] A investigação ao vivo mostra etapas, revisão de hipóteses e relatório.
- [x] Recarregar durante a aprovação retoma a investigação.
- [x] Cada número do relatório abre sua evidência.
- [x] PT e EN cobrem todos os textos, conferido por teste.
- [x] O fluxo funciona em tela de 375 px e só com teclado.

### Onda 7: Publicação

**Objetivo:** tornar o case público e utilizável por outra pessoa.
**Superfície:** README, `docs/`, resultados em `evals/`, configuração de produção. Ampliada em 2026-12-19, com aprovação do Igor, para `web/`, `LICENSE`, `.env.example`, `especificacao.md` e `plano-ondas.md`.

- [x] Os 10 casos reservados rodam uma vez, e o total dos 25 atinge 80% ou mais.
- [x] Um clone limpo roda seguindo só o README e com apenas a chave da OpenAI.
- [x] Um CSV próprio roda alterando só os arquivos do cenário.
- [x] O README em PT e EN traz resultados, limitações e o papel do Igor na orquestração.
- [x] Uma busca por segredos no histórico do Git não encontra nada.

### Onda 8: Página do case e chave do visitante

**Objetivo:** quem chega entender a proposta e conseguir testar além da cota grátis, sem gastar a chave da demo.
**Superfície:** `web/`, `api/investigador/` (`modelo.py`, `grafo.py`, `app.py`, `limites.py`, `rotas.py`), `api/tests/test_rotas.py`, README e `docs/`.

- [x] `/pt` e `/en` abrem na página do case, e links antigos de investigação continuam funcionando.
- [x] A cota grátis segue igual. Quando acaba, a tela oferece a chave do visitante, que não consome o teto da demo.
- [x] A chave do visitante não é gravada em banco, log ou LangSmith, conferido por teste.
- [x] Uma investigação iniciada com a chave do visitante nunca termina com a da demo.
- [x] Cores, fontes, logo e assinatura seguem a IAMV.
- [x] O `verify.sh` passa.

## 4. Contratos congelados a partir da onda 2

Mudança exige registro e aviso ao Igor.

```python
class Evidencia(BaseModel):
    id: str                      # "E1"
    ferramenta: str
    parametros: dict[str, str | list[str]]
    valores: dict[str, float | int | str]

class Hipotese(BaseModel):
    id: str                      # "H1"
    descricao: str
    dimensao: str | None
    segmento: str | None
    etapa_funil: str | None
    origem: Literal["agente", "pessoa", "segunda_rodada", "descoberta"]

class Causa(BaseModel):
    hipotese_id: str
    papel: Literal["principal", "contribuinte"]
    peso: float                  # parcela da mudança total
    evidencias: list[str]

Desfecho = Literal["causa_encontrada", "inconclusivo", "sem_variacao",
                   "fora_do_escopo", "cancelada", "erro"]
TipoEvento = Literal["etapa", "hipoteses", "evidencia", "relatorio", "custo", "erro"]
```

## 5. Dependências de produção

| Pacote | Por que precisa |
|---|---|
| `langgraph`, `langchain`, `langchain-openai`, `langsmith` | Núcleo do case |
| `langgraph-checkpoint-postgres`, `langgraph-checkpoint-sqlite` | Salvar a pausa na demo e no clone |
| `psycopg` | Acesso ao Supabase e controle de limites |
| `fastapi`, `uvicorn` | API e servidor local |
| `pandas`, `pyyaml` | Agregar os dados e ler a configuração |
| `next`, `react` | Interface. O `tailwindcss`, aprovado no plano, não foi necessário |

Sem biblioteca de gráfico, de tradução ou de SSE: o volume não justifica.
