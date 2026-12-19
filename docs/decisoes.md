# Registro de decisões

Uma linha por decisão, rejeição ou correção. As decisões de desenho estão em `desenho-fluxo-v2.md`.

| Data | Onda | Quem | Decisão | Motivo |
|---|---|---|---|---|
| 2026-12-19 | Planejamento | Igor | Rejeitou reaproveitar o case anterior | Este é o case de prática real, e o anterior foi um teste |
| 2026-12-19 | Planejamento | Igor | Trocou aprovação automática por revisão humana das hipóteses | Controle sobre o que será investigado |
| 2026-12-19 | Planejamento | Igor | Pediu armazenamento local no clone | Evitar dependência externa para quem clona |
| 2026-12-19 | 1 | Claude | Session pooler no lugar do Transaction pooler do Supabase | Testado: o Transaction pooler ignora o `search_path`, e as tabelas cairiam no `public`. Custo: 15 conexões simultâneas |
| 2026-12-19 | 1 | Claude | Uma conexão por requisição, sem pool | A função da Vercel pode congelar entre requisições e deixar conexões mortas |
| 2026-12-19 | 1 | Claude | Rotas da prova de risco só existem com `PROVA_DE_RISCO=1` | Evitar escrita pública no banco |
| 2026-12-19 | 1 | Claude | SQLite criado só ao ser usado, não ao iniciar a API | O primeiro deploy quebrou: o disco da Vercel é somente leitura |
| 2026-12-19 | 2 | Igor | Chave "Tracing Only" para a Vercel | Menos permissões se a chave da demo vazar |
| 2026-12-19 | 2 | Claude | Cenários em `api/cenarios/`, não em `dados/` na raiz | A Vercel só empacota o que está na raiz do serviço `api/` |
| 2026-12-19 | 2 | Claude | Ferramentas informam a mudança fora do segmento | Na queda geral, mobile tem 56,5% do peso sem ser a causa |
| 2026-12-19 | 2 | Claude | Interseção de duas causas fica com a de maior peso isolado | Evita contar a mesma queda duas vezes |
