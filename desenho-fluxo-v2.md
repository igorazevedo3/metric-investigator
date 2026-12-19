# Investigador de métricas: desenho da solução (v2)

Um agente que investiga por que uma métrica de e-commerce mudou. Ele propõe hipóteses, a pessoa aprova ou ajusta, ele testa nos dados e entrega a causa com evidências, ou diz que não dá para concluir.

Versão anterior: `desenho-fluxo.md`. Para visualizar, cole cada bloco (sem as linhas com crases) em https://mermaid.live.

## 1. Fluxo do agente

```mermaid
flowchart TD
    inicio([Pessoa abre a demo]) --> modo{O que quer fazer?}
    modo -->|Ver exemplo| gravado[Mostra investigação gravada]
    modo -->|Executar ao vivo| pergunta[Escolhe um cenário e<br/>edita a pergunta pronta]

    pergunta --> limite{Tem execução disponível<br/>e saldo no teto diário?}
    limite -->|Não| gravado
    limite -->|Sim| entende[Identifica métrica,<br/>período e comparação]

    subgraph AGENTE[Agente investigador]
        entende --> responde{Está no escopo e os<br/>dados respondem?}
        responde -->|Sim| mede[Mede a variação real]
        mede --> mudou{A métrica mudou<br/>de forma relevante?}
        mudou -->|Sim| propoe[Propõe de 3 a 5 hipóteses<br/>e gasta a execução única]
        propoe --> revisa[/Pausa: pessoa aprova, edita,<br/>remove ou inclui hipóteses/]
        revisa -->|Aprova| testa[Testa em paralelo com<br/>ferramentas de análise prontas]
        testa --> sustenta{Alguma hipótese<br/>se sustenta?}
        sustenta -->|Não, 1ª vez| novas[Cria novas hipóteses,<br/>visíveis na tela]
        novas --> testa
        sustenta -->|Sim| redige[Redige: causa principal, até 2<br/>contribuintes e peso de cada uma]
        redige --> verifica{Verificador<br/>aprova?}
        verifica -->|Número sem origem,<br/>1ª reprovação| redige
        verifica -->|Evidência fraca,<br/>1ª reprovação| direcionada[Faz nova análise<br/>direcionada]
        direcionada --> redige
    end

    responde -->|Não| reformula[Explica o motivo e<br/>sugere outra pergunta]
    reformula -->|Até 3 tentativas| pergunta
    reformula -->|Depois disso| gravado
    mudou -->|Não| semvar([Sem variação relevante])
    revisa -->|Cancela ou expira| cancelada([Investigação cancelada])
    sustenta -->|Não, 2ª vez| inconclusivo([Inconclusivo:<br/>o que foi testado e o que falta])
    verifica -->|2ª reprovação| inconclusivo
    verifica -->|Sim| causa([Causa encontrada:<br/>relatório com evidências])
    testa -->|Erro ou limite atingido| erro([Encerra com aviso<br/>e resultado parcial])
```

## 2. Ciclo de qualidade

```mermaid
flowchart LR
    casos[(20 a 30 casos<br/>com causa conhecida)] --> roda[Roda o mesmo agente<br/>com aprovação automática]
    roda --> nota{Acerta 80% ou mais e<br/>todo número é rastreável?}
    nota -->|Sim| publica([Publica])
    nota -->|Não| corrige[Analisa falhas<br/>e corrige]
    corrige --> roda
    publica --> uso[Execuções ao vivo<br/>na demo]
    uso --> traces[(Tracing: etapas,<br/>custo, tempo e erros)]
    traces -->|Falhas reais viram casos| casos
```

## 3. Arquitetura

```mermaid
flowchart LR
    pessoa([Visitante]) --> front[Next.js<br/>interface PT e EN]
    front --> gravadas[(Investigações<br/>gravadas)]
    front -->|Execução ao vivo,<br/>resposta em streaming| api[FastAPI<br/>limites e validação]
    api --> grafo[LangGraph<br/>agente investigador]
    grafo --> llm[OpenAI<br/>via LangChain]
    grafo --> ferramentas[Ferramentas de análise<br/>em Python]
    ferramentas --> dados[(CSV e<br/>configuração)]
    api --> banco[(Estado e limites<br/>demo: Supabase<br/>clone: SQLite)]
    grafo --> banco
    grafo -.-> langsmith[LangSmith<br/>tracing e evals]
    evals[Casos de eval] -->|Aprovação automática| grafo
```

## 4. Decisões do Igor

| Tema | Decisão | Por quê | Custo aceito |
|---|---|---|---|
| Público | Líder técnico avaliando para vaga de AI Engineer | Define quem vence em caso de conflito | Mais rigor de engenharia |
| Escopo da 1ª versão | Um fluxo completo e enxuto | Mostra o ciclo inteiro da profissão | Sem login, upload na demo, banco externo, chat livre ou integrações |
| Demo | Exemplos gravados por padrão e uma execução ao vivo por pessoa | Qualquer um vê valor sem gastar a chave | Sem login, o limite pode ser burlado |
| Aprovação humana | A pessoa revisa as hipóteses antes do teste | Dá controle sobre o que será investigado | O estado precisa ser salvo durante a pausa |
| Reprovação do verificador | Corrigir conforme o motivo, uma vez | Repetir o mesmo teste tende a dar o mesmo resultado | Mais caminhos para testar |
| 2ª rodada de hipóteses | Sem nova aprovação, mas visível | Evita uma segunda pausa | Testa algo que a pessoa não autorizou |
| Várias causas | Principal e até 2 contribuintes, com o peso de cada uma | Quedas reais podem ter mais de uma causa | Cálculo cuidadoso e casos com 2 causas nos evals |
| Consumo da execução | Ao gerar as hipóteses, podendo retomar a mesma investigação | Protege o gasto da chave | Quem cancela não ganha outra |
| Consultas | Ferramentas de análise prontas, sem SQL do LLM | Seguro, rastreável e fácil de avaliar | Só investiga o que as ferramentas cobrem |
| Provedor | OpenAI, trocável por configuração | Já usado no case anterior | Modelo exato ainda será medido |
| Estado e limites | Local no clone, Supabase na demo | Clone sem dependência de banco externo | Dois modos de armazenamento para testar |
| Pergunta | Pronta e editável | Mostra interpretação sem deixar a pessoa perdida | Evals de fora do escopo e manipulação |
| Dados próprios | CSV com arquivo de configuração, no clone | Uso real com comportamento previsível | Alguns minutos de preparação |
| Idioma | App e README em PT e EN | Alcança Brasil e exterior | Dobra os textos |
| Meta para publicar | Causa correta em 80% ou mais e todo número rastreável | Evals como critério de lançamento | Se não atingir, a publicação espera ou a meta muda de forma explícita |

### Por que a demo não usa armazenamento local

Na Vercel, o código roda em funções temporárias: o que uma grava em disco não é durável nem compartilhado com as outras. A investigação pausada poderia sumir, e o limite por pessoa não funcionaria. No clone, o processo roda em uma máquina só, então um arquivo SQLite resolve.

## 5. Propostas do Claude, a confirmar

- Até 3 tentativas de reformular a pergunta. Interpretar a pergunta já usa o LLM, antes de gastar a execução única.
- Evals completos em português e uma amostra menor em inglês.
- Next.js e FastAPI no mesmo projeto da Vercel, via Services (Beta). Plano B: dois projetos.

## 6. Riscos para testar primeiro

1. LangGraph rodando na Vercel com streaming.
2. Pausa e retomada com o estado salvo no Supabase.
3. Dados de exemplo difíceis o bastante: pistas falsas, duas causas e casos inconclusivos.

## 7. Acessos

- [x] GitHub: CLI autenticada nesta máquina
- [ ] Vercel: CLI não encontrada nesta máquina
- [ ] Supabase: CLI não encontrada nesta máquina; criar o projeto
- [ ] OpenAI: chave com saldo
- [ ] LangSmith: chave
