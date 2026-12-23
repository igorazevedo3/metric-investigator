// Textos da apresentação do case. As seções são as mesmas em todos os cases da IAMV.
import type { Idioma } from './tipos.ts'

const pt = {
  meta: {
    titulo: 'Metric Investigator: um agente que investiga por que a métrica mudou',
    descricao:
      'Case de AI Engineering da IAMV Consulting. Veja a demo, os resultados medidos e o código.',
  },
  pular: 'Ir para o conteúdo',
  menu: { nome: 'Seções', resultado: 'Resultado', avaliar: 'Como avaliar', usar: 'Como usar' },
  abertura: {
    tipo: 'Case de AI Engineering',
    titulo: 'A conversão caiu {queda}.',
    destaque: 'Por quê?',
    texto:
      'O Metric Investigator é um agente de IA que mede a mudança, testa suspeitas nos dados e responde com a causa provável. Cada número da resposta abre a conta que o gerou.',
    demo: 'Ver a investigação',
    pergunta: 'Fazer a minha pergunta',
    apoio:
      'A investigação é gravada e leva uns dois minutos. Não precisa de cadastro nem de chave.',
  },
  prova: {
    titulo: 'O que explica a queda',
    fonte: 'Execução real do agente, gravada em {data}. A loja é fictícia.',
  },
  problema: {
    titulo: 'O problema',
    texto:
      'Quando a conversão cai, alguém precisa explicar o motivo, e rápido. Olhar segmento por segmento leva tempo. Um LLM sozinho pode apontar uma causa que não existe.',
  },
  solucao: {
    titulo: 'A solução',
    texto:
      'O LLM decide o que investigar, e o código faz todas as contas. Você aprova as suspeitas antes do teste. Quando os dados não apontam uma causa, o agente diz que não sabe.',
  },
  resultado: {
    titulo: 'O agente acertou 75 de 75 execuções. Uma única chamada ao mesmo LLM acertou 54.',
    numeros: {
      acertos: { valor: '75/75', texto: 'execuções certas, em 25 casos com resposta conhecida' },
      duas: {
        valor: '15/15',
        texto: 'execuções com duas causas. A chamada única não acertou nenhuma',
      },
      custo: { valor: 'US$ 0,0026', texto: 'por pergunta, contra US$ 0,0004 da chamada única' },
      tempo: { valor: '12 s', texto: 'de tempo mediano, contra 4 s da chamada única' },
    },
    limites: 'O que esses números não dizem',
    ressalva:
      'Os dados são sintéticos, e 25 casos são poucos: o desempenho real está entre cerca de 87% e 100%. A resposta é uma causa provável, não uma prova. Quando a queda tem uma causa só, a chamada única quase empata e custa menos.',
    metodo: 'Ver o método e os casos',
  },
  avaliar: {
    titulo: 'Como avaliar',
    valor: {
      titulo: 'Quero entender o valor',
      apoio: 'Dois minutos, sem código',
      passos: {
        abrir: 'Abra a demo e envie as cinco mensagens.',
        conta: 'Clique em um número da resposta para ver a conta.',
        incerteza: 'Abra depois o exemplo em que o agente não aponta uma causa.',
      },
      acao: 'Abrir a demo',
    },
    engenharia: {
      titulo: 'Quero avaliar a engenharia',
      apoio: 'Código, medição e decisões',
      passos: {
        tecnico: 'Demo com o modo técnico aberto',
        grafo: 'Grafo do agente, em LangGraph',
        evals: 'Evals, com 10 casos guardados até o fim',
        decisoes: 'Registro de decisões e do que deu errado',
      },
      acao: 'Abrir o repositório',
    },
  },
  usar: {
    titulo: 'Como usar',
    gratis: {
      titulo: 'De graça, na demo',
      texto: 'Uma investigação ao vivo por pessoa a cada 24 horas, com as lojas fictícias.',
      acao: 'Fazer a minha pergunta',
    },
    chave: {
      titulo: 'Com a sua chave da OpenAI',
      texto:
        'Para continuar depois da cota grátis. Custa cerca de US$ 0,003 por investigação, na sua conta. A chave não é gravada.',
      acao: 'Usar a minha chave',
    },
    dados: {
      titulo: 'Com os seus dados',
      texto:
        'Clone o projeto e inclua um CSV e um arquivo de configuração. Não é preciso mudar código.',
      acao: 'Ver o passo a passo',
    },
  },
  rodape: {
    papel: 'Definição do produto, decisões e direção dos agentes que escreveram o código.',
    site: 'Site da IAMV',
    licenca: 'Código aberto sob licença MIT.',
  },
}

export type TextosLp = typeof pt

const en: TextosLp = {
  meta: {
    titulo: 'Metric Investigator: an agent that finds out why a metric changed',
    descricao:
      'An AI engineering case by IAMV Consulting. See the demo, the measured results and the code.',
  },
  pular: 'Skip to content',
  menu: { nome: 'Sections', resultado: 'Results', avaliar: 'How to review', usar: 'How to use' },
  abertura: {
    tipo: 'AI engineering case',
    titulo: 'Conversion dropped {queda}.',
    destaque: 'Why?',
    texto:
      'Metric Investigator is an AI agent that measures the change, tests suspicions against the data and answers with the likely cause. Every number in the answer opens the math behind it.',
    demo: 'See the investigation',
    pergunta: 'Ask my own question',
    apoio: 'The investigation is recorded and takes about two minutes. No sign-up, no key.',
  },
  prova: {
    titulo: 'What explains the drop',
    fonte: 'A real run of the agent, recorded on {data}. The store is fictional.',
  },
  problema: {
    titulo: 'The problem',
    texto:
      'When conversion drops, someone has to explain why, and quickly. Checking segment by segment takes time. An LLM on its own can name a cause that does not exist.',
  },
  solucao: {
    titulo: 'The solution',
    texto:
      'The LLM decides what to investigate, and code does all the math. You approve the suspicions before the test. When the data does not point to a cause, the agent says it does not know.',
  },
  resultado: {
    titulo: 'The agent got 75 of 75 runs right. A single call to the same LLM got 54.',
    numeros: {
      acertos: { valor: '75/75', texto: 'correct runs, on 25 cases with a known answer' },
      duas: { valor: '15/15', texto: 'runs with two causes. The single call got none right' },
      custo: { valor: 'US$0.0026', texto: 'per question, against US$0.0004 for the single call' },
      tempo: { valor: '12 s', texto: 'median time, against 4 s for the single call' },
    },
    limites: 'What these numbers do not say',
    ressalva:
      'The data is synthetic, and 25 cases are few: real performance is between about 87% and 100%. The answer is a likely cause, not proof. When a drop has a single cause, the single call nearly ties and costs less.',
    metodo: 'See the method and the cases (in Portuguese)',
  },
  avaliar: {
    titulo: 'How to review',
    valor: {
      titulo: 'I want to see the value',
      apoio: 'Two minutes, no code',
      passos: {
        abrir: 'Open the demo and send the five messages.',
        conta: 'Click a number in the answer to see the math.',
        incerteza: 'Then open the example where the agent does not name a cause.',
      },
      acao: 'Open the demo',
    },
    engenharia: {
      titulo: 'I want to review the engineering',
      apoio: 'Code, measurement and decisions',
      passos: {
        tecnico: 'Demo with technical mode on',
        grafo: 'The agent graph, in LangGraph',
        evals: 'Evals, with 10 cases held back until the end',
        decisoes: 'Log of decisions and of what went wrong',
      },
      acao: 'Open the repository',
    },
  },
  usar: {
    titulo: 'How to use',
    gratis: {
      titulo: 'Free, on the demo',
      texto: 'One live investigation per person every 24 hours, on the fictional stores.',
      acao: 'Ask my own question',
    },
    chave: {
      titulo: 'With your OpenAI key',
      texto:
        'To continue after the free run. It costs about US$0.003 per investigation, on your account. The key is not stored.',
      acao: 'Use my key',
    },
    dados: {
      titulo: 'With your own data',
      texto: 'Clone the project and add a CSV and a configuration file. No code changes needed.',
      acao: 'See the steps',
    },
  },
  rodape: {
    papel: 'Product definition, decisions and direction of the agents that wrote the code.',
    site: 'IAMV website',
    licenca: 'Open source under the MIT license.',
  },
}

export const TEXTOS_LP: Record<Idioma, TextosLp> = { pt, en }
