# Registro de decisões

Uma linha por decisão, rejeição ou correção. As decisões de desenho estão em [desenho-v2.md](desenho-v2.md).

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
| 2026-12-19 | 3 | Igor | Encontrou o erro do validador com planilha salva como `.csv` | Testou com um arquivo real, caso que os testes não previam |
| 2026-12-19 | 3 | Claude | Campo `no_escopo` renomeado para `dentro_do_escopo` | O LLM recusava perguntas válidas: "no" soava como negação em inglês |
| 2026-12-19 | 3 | Claude | Quem redige não recebe o peso isolado das causas | O texto citou 43,4% quando o peso real era 29%: número verdadeiro em frase errada |
| 2026-12-19 | 3 | Claude | Hipótese é julgada no próprio segmento. Achado do teste vira hipótese à parte, com a origem `descoberta` | O teste trocava a hipótese aprovada pela pessoa. **Muda um contrato congelado** |
| 2026-12-19 | 3 | Claude | Limite de 30 chamadas ao LLM por investigação, não 20 | Duas rodadas com 5 hipóteses passam de 20. O uso medido ficou entre 7 e 13 |
| 2026-12-19 | 3 | Claude | O estado salvo só reconstrói tipos de uma lista | Versões futuras do LangGraph vão bloquear tipos não registrados |
| 2026-12-19 | 3 | Igor | Aprovou ampliar a superfície da onda e incluir a origem `descoberta` no contrato | O agente precisou de mudanças em 4 arquivos fora de `agente/` |
| 2026-12-19 | 4 | Claude | Casos e gabarito versionados antes da primeira execução dos evals | O histórico do Git mostra que o gabarito não foi ajustado ao resultado |
| 2026-12-19 | 4 | Claude | Contribuinte exige 15% de peso depois do desconto da sobreposição, não 25% | Segunda causa real era descartada em 2 dos 15 casos |
| 2026-12-19 | 4 | Claude | Modelo `gpt-6-luna` mantido | 45 de 45 acertos, contra 44 de 45 do `gpt-6.1-terra`, que custa 13 vezes mais |
| 2026-12-19 | 4 | Claude | Intervalo de confiança conta casos, não repetições | Repetir o mesmo caso não aumenta a amostra |
| 2026-12-19 | 4 | Claude | Base simples recebe os períodos certos, os cálculos prontos e as mesmas regras | Uma comparação com base fraca não provaria nada |
| 2026-12-19 | 4 | Igor | Aprovou ampliar a superfície da onda | O gate não cobriria `evals/` sem mudar o `verify.sh` e a configuração de testes |
| 2026-12-19 | 4 | Igor | Apontou que a saída dos evals não atendia o esperado no roteiro | Revelou que a saída não dizia qual sistema rodou e que a chamada única podia responder um segmento em branco, o que deixava a comparação injusta |
| 2026-12-19 | 5 | Igor | Limite de 1 execução por pessoa a cada 24 horas, e não a cada 30 dias | Guarda menos dados e é mais simpático a quem volta no dia seguinte |
| 2026-12-19 | 5 | Igor | Aprovou a tabela `investigacoes`, a chave da OpenAI no Preview da Vercel e a superfície ampliada | As três coisas exigem autorização dele |
| 2026-12-19 | 5 | Claude | Na Vercel, os limites vêm ligados, e sem segredo a API recusa investigar | Esquecer uma variável não pode liberar o gasto da chave |
| 2026-12-19 | 5 | Claude | Conexão curta e separada para os limites | A conexão do LangGraph fica ocupada durante toda a investigação |
| 2026-12-19 | 5 | Claude | O arquivo SQLite é preparado uma vez, sob trava | Duas requisições no primeiro uso davam "database is locked" |
| 2026-12-19 | 6 | Igor | Página mostra nome, papel, GitHub e LinkedIn | Quem abre só a demo precisa saber de quem é e o que foi feito por agentes |
| 2026-12-19 | 6 | Igor | Aprovou ampliar a superfície da onda para o `verify.sh` | Sem isso, uma tradução faltando passaria no CI |
| 2026-12-19 | 6 | Claude | A barra da mudança só ganha cor onde há causa com evidência, e o resto fica hachurado | Mostra de relance quanto foi explicado, e o inconclusivo continua hachurado |
| 2026-12-19 | 6 | Claude | CSS comum, sem Tailwind, e testes com o executor do Node | Uma página só não justifica as dependências |
| 2026-12-19 | 6 | Claude | Gravações em `web/gravacoes/`, baixadas só ao abrir um exemplo | Os exemplos funcionam mesmo com a API fora do ar |
| 2026-12-19 | 6 | Claude | `pnpm dev` e `pnpm start` só aceitam conexões da própria máquina | O padrão do Next expõe a página na rede, e com ela a chave da OpenAI de quem clonou |
| 2026-12-19 | 6 | Igor | Reprovou a primeira versão da interface no roteiro: a página pulava e parecia travada | A medição confirmou saltos de 770 e 170 px, cartão vazio e nenhuma indicação de progresso |
| 2026-12-19 | 6 | Igor | Exemplos abrem com o resultado pronto, e as etapas são navegáveis | Quem avalia tem cerca de 2 minutos, e a espera encenada escondia o valor |
| 2026-12-19 | 6 | Igor | Visual de ferramenta de trabalho, e não de página de apresentação | Mostra um produto em uso para um líder técnico |
| 2026-12-19 | 6 | Claude | A página só rola depois de um clique, e a moldura não muda de lugar | Conteúdo que se move sozinho foi a causa da reprovação |
| 2026-12-19 | 6 | Claude | A investigação ao vivo tem aba e estado próprios | Ver um exemplo não interrompe a única execução do dia |
| 2026-12-19 | 6 | Igor | Reprovou a segunda versão: pouco intuitiva e sem história. Pediu um protótipo antes do código | Aprovou o protótipo em conversa no canvas, e só então a interface foi refeita |
| 2026-12-19 | 6 | Igor | A interface é uma conversa com o agente, com uma mensagem por vez. Substitui as etapas navegáveis e o visual de ferramenta | Quem chega vive o problema e sempre sabe qual é o próximo passo |
| 2026-12-19 | 6 | Igor | Detalhes técnicos recolhidos por padrão, com um modo técnico que abre um painel lateral | A história não fica poluída, e quem avalia tecnicamente vê tudo |
| 2026-12-19 | 6 | Claude | O texto das histórias fica separado e não contém números | Um teste confere que ele cobre tudo o que foi gravado, e os números continuam vindo das evidências |
| 2026-12-19 | 6 | Claude | Ao vivo, a pessoa avança no ritmo dela enquanto o agente trabalha | A resposta entra no espaço já reservado, sem mover a página |
| 2026-12-19 | 6 | Igor | Encontrou no teste: a investigação ao vivo aprovava as suspeitas sozinha | O botão Enviar virava Testar durante o mesmo clique. Agora a aprovação exige um clique próprio, e um clique duplo não aprova |
| 2026-12-19 | 7 | Igor | Repositório aberto só depois do merge da onda 7, com licença MIT | Quem chega encontra README, resultados e permissão clara de uso |
| 2026-12-19 | 7 | Igor | Investigação ao vivo ligada na demo pública, com os limites de 1 por pessoa e 30 no total a cada 24 horas | O avaliador usa o agente de verdade, por cerca de US$ 0,10 por dia no pior caso |
| 2026-12-19 | 7 | Igor | Aprovou ampliar a superfície da onda | A nota final precisa aparecer igual na demo, no README e nos evals |
| 2026-12-19 | 7 | Claude | Regra dos casos reservados, escrita antes de rodar: uma única rodada com 3 repetições, agente e chamada única, `gpt-6-luna`, prompt `2026-12-19.4`. O resultado é publicado como sair | Sem regra prévia, seria possível repetir até o número agradar |
| 2026-12-19 | Pós-entrega | Igor | Pediu uma revisão do repositório e o processo completo no README | Quem avalia precisa entender os caminhos seguidos e as decisões, e não só o resultado. Os documentos do processo foram para `docs/` |
| 2026-12-19 | Pós-entrega | Igor | Pediu um agendamento para o Supabase gratuito não pausar a demo | Quatro vezes por dia, a Vercel chama a limpeza do que passou de 24 horas. Antes, ela só rodava quando alguém iniciava uma investigação |
| 2026-12-23 | 8 | Igor | A demo aceita a chave da OpenAI do visitante depois da execução grátis. Muda a decisão de não pedir chave | Quem quer testar mais consegue, sem aumentar o gasto da demo |
| 2026-12-23 | 8 | Igor | O endereço abre em uma página do case, e a conversa passa para `/demo`. Links antigos são redirecionados | Quem chega entende a proposta e escolhe como avaliar: pelo valor ou pela engenharia |
| 2026-12-23 | 8 | Igor | Marca da IAMV e assinatura "Igor Vaz · IAMV Consulting" em todos os cases | Os quatro cases tinham assinaturas e visuais diferentes |
| 2026-12-23 | 8 | Claude | A chave do visitante vai no cabeçalho, e o erro da OpenAI é trocado por um código antes do log | Um erro de validação devolve o corpo do pedido, e a OpenAI repete parte da chave na mensagem de erro |
| 2026-12-23 | 8 | Claude | Investigação com chave própria usa `situacao = 'propria'`, sem mudar a tabela. Teto de 20 por pessoa e 300 no total por dia | Não conta nos limites da demo, mas o banco e o servidor continuam protegidos |
