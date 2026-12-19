# Investigador de métricas: desenho do fluxo (v1)

Rascunho para ajustar. Para visualizar, cole cada bloco (sem as linhas com crases) em https://mermaid.live.

## 1. Fluxo do agente

```mermaid
flowchart TD
    inicio([Pessoa abre a demo]) --> modo{O que quer fazer?}
    modo -->|Ver exemplo| gravado[Mostra investigação gravada]
    modo -->|Executar ao vivo| pergunta[Escolhe um cenário<br/>e ajusta a pergunta]

    pergunta --> limite{Tem execução disponível<br/>e saldo no teto diário?}
    limite -->|Não| gravado
    limite -->|Sim| entende[Identifica métrica,<br/>período e comparação]

    subgraph AGENTE[Agente investigador]
        entende --> responde{Os dados permitem<br/>responder?}
        responde -->|Sim| mede[Mede a variação real]
        mede --> mudou{A métrica mudou<br/>de forma relevante?}
        mudou -->|Sim| propoe[Propõe de 3 a 5 hipóteses]
        propoe --> revisa[/Pessoa aprova, edita,<br/>remove ou inclui hipóteses/]
        revisa -->|Aprova| consome[Consome a execução única]
        consome --> testa[Testa hipóteses em paralelo<br/>com consultas aos dados]
        testa --> sustenta{Alguma hipótese<br/>se sustenta?}
        sustenta -->|Não, 1ª vez| novas[Cria novas hipóteses<br/>com o que aprendeu]
        novas --> testa
        sustenta -->|Sim| verifica{Verificador: números rastreáveis<br/>e causa explica a variação?}
        verifica -->|Reprova, 1ª vez| testa
    end

    responde -->|Não| reformula[Explica o motivo<br/>e sugere outra pergunta]
    reformula --> pergunta
    mudou -->|Não| semvar([Sem variação relevante])
    revisa -->|Cancela ou expira| cancelada([Investigação cancelada])
    sustenta -->|Não, 2ª vez| inconclusivo([Inconclusivo:<br/>o que foi testado e o que falta])
    verifica -->|Reprova, 2ª vez| inconclusivo
    verifica -->|Aprova| causa([Causa encontrada:<br/>relatório com evidências])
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

## 3. Pontos para decidir

Preencha a decisão e o porquê. Isso vira o primeiro registro de decisões do repositório.

### 3.1 Quando a execução única é gasta
- Na v1: só na aprovação das hipóteses. Gerar hipóteses já custa, e só o teto diário protege essa parte.
- Decisão:
- Por quê:

### 3.2 Segunda rodada de hipóteses
- Na v1: roda sem nova aprovação, então o agente testa algo que a pessoa não viu.
- Decisão:
- Por quê:

### 3.3 Reprovação do verificador
- Na v1: volta para testar as mesmas hipóteses, o que tende a dar o mesmo resultado. É o ponto mais fraco.
- Decisão:
- Por quê:

### 3.4 Mais de uma causa
- Na v1: supõe uma causa principal. Na prática, uma queda pode ter duas.
- Decisão:
- Por quê:

### 3.5 Pergunta livre
- Na v1: a pessoa pode ajustar o texto, o que abre espaço para perguntas fora do escopo e manipulação do agente.
- Decisão:
- Por quê:

## 4. Pendências

- Provedor de LLM com chave e saldo:
- LangSmith acessível hoje (sim/não):
- Vercel acessível hoje (sim/não):
- GitHub acessível hoje (sim/não):
