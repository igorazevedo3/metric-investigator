// O texto que transforma cada gravação em história. Os números nunca ficam aqui: vêm da gravação.
// Um teste confere que cada suspeita, evento e causa gravados têm a sua versão.
import type { IdExemplo } from './gravacoes.ts'
import type { Idioma } from './tipos.ts'

export type Historia = {
  quando: string
  titulo: string
  texto: string
  /** O botão que abre este caso a partir de outro. */
  convite: string
  onde: string
  eventos: Record<string, string>
  /** Por segmento. O texto original do agente fica nos bastidores. */
  suspeitas: Record<string, { nome: string; texto: string }>
  causas: Record<string, { frase: string; porque: string }>
}

const pt: Record<IdExemplo, Historia> = {
  'duas-causas': {
    quando: 'Quinta-feira, 9h. Você cuida de uma loja online.',
    titulo: 'As vendas por visita caíram {queda} em uma semana.',
    texto:
      'Ninguém sabe o motivo, e a diretoria quer uma resposta na reunião das 11h. Você abre o agente que investiga métricas e pergunta.',
    convite: 'Ver um caso com duas causas',
    onde: 'Dois grupos despencaram. O resto caiu bem menos.',
    eventos: {
      campanha: 'Campanha de alcance amplo em redes sociais',
      frete: 'Nova tabela de frete para o Nordeste',
    },
    suspeitas: {
      'canal=social': {
        nome: 'Campanha em redes sociais',
        texto: 'A campanha trouxe visitas com menos intenção de compra.',
      },
      'regiao=nordeste': {
        nome: 'Frete novo no Nordeste',
        texto: 'O frete novo fez clientes do Nordeste desistirem no checkout.',
      },
      'tipo_cliente=recorrente': {
        nome: 'Clientes recorrentes',
        texto: 'Quem já era cliente foi mais afetado.',
      },
    },
    causas: {
      'regiao=nordeste': {
        frase: 'O frete novo no Nordeste explica {peso} da queda.',
        porque: 'A perda está no checkout, a etapa em que o frete aparece.',
      },
      'canal=social': {
        frase: 'A campanha em redes sociais, {peso}.',
        porque: 'Sem contar o Nordeste, quase toda a queda restante vem daqui.',
      },
    },
  },
  'checkout-mobile': {
    quando: 'Quinta-feira, 9h. Outra loja, outra discussão.',
    titulo: 'As vendas por visita caíram {queda}, e cada time culpa o outro.',
    texto:
      'Produto trocou a tela de pagamento no celular. Marketing lançou uma campanha de e-mail. Antes da reunião das 11h, você pergunta ao agente.',
    convite: 'Ver um caso com uma causa só',
    onde: 'A queda está no celular. No computador, quase nada mudou.',
    eventos: {
      deploy: 'Nova tela de pagamento no site para celular',
      campanha: 'Nova campanha de e-mail para clientes recorrentes',
    },
    suspeitas: {
      'dispositivo=mobile': {
        nome: 'Tela de pagamento no celular',
        texto: 'A tela de pagamento nova atrapalha quem compra pelo celular.',
      },
      'regiao=centro_oeste': {
        nome: 'Problema no Centro-Oeste',
        texto: 'Algo regional dificultou as compras no Centro-Oeste.',
      },
      'canal=email': {
        nome: 'Campanha de e-mail',
        texto: 'A campanha de e-mail trouxe visitas com menos intenção de compra.',
      },
      'tipo_cliente=novo': {
        nome: 'Clientes novos',
        texto: 'A queda se concentra em clientes novos.',
      },
    },
    causas: {
      'dispositivo=mobile': {
        frase: 'A tela de pagamento nova no celular explica {peso} da queda.',
        porque: 'A perda está no fechamento do pedido, onde a tela nova entrou.',
      },
    },
  },
  'queda-geral': {
    quando: 'Quinta-feira, 9h. Desta vez, não há um suspeito óbvio.',
    titulo: 'As vendas por visita caíram {queda} em uma semana.',
    texto:
      'A única mudança registrada foi um ajuste no rodapé do site. A diretoria quer um culpado até as 11h. Você pergunta ao agente.',
    convite: 'Ver um caso sem resposta',
    onde: 'Caiu em todos os grupos, sem exceção.',
    eventos: { deploy: 'Ajuste de layout no rodapé do site' },
    suspeitas: {
      'regiao=norte': {
        nome: 'Problema no Norte',
        texto: 'Algo dificultou as compras na região Norte.',
      },
      'tipo_cliente=novo': {
        nome: 'Clientes novos',
        texto: 'A primeira compra ficou mais difícil para clientes novos.',
      },
      'canal=email': {
        nome: 'Visitas por e-mail',
        texto: 'As visitas vindas de e-mail perderam qualidade.',
      },
      'regiao=nordeste': {
        nome: 'Problema no Nordeste',
        texto: 'A queda é mais forte entre clientes do Nordeste.',
      },
    },
    causas: {},
  },
}

const en: Record<IdExemplo, Historia> = {
  'duas-causas': {
    quando: 'Thursday, 9 a.m. You run an online store.',
    titulo: 'Sales per visit fell {queda} in one week.',
    texto:
      'Nobody knows why, and leadership wants an answer at the 11 a.m. meeting. You open the agent that investigates metrics and ask.',
    convite: 'See a case with two causes',
    onde: 'Two groups collapsed. The rest fell far less.',
    eventos: {
      campanha: 'Broad-reach social media campaign',
      frete: 'New shipping rates for the Northeast',
    },
    suspeitas: {
      'canal=social': {
        nome: 'Social media campaign',
        texto: 'The campaign brought visitors with less intent to buy.',
      },
      'regiao=nordeste': {
        nome: 'New shipping rates in the Northeast',
        texto: 'The new shipping rates made Northeast customers give up at checkout.',
      },
      'tipo_cliente=recorrente': {
        nome: 'Returning customers',
        texto: 'Returning customers were hit harder.',
      },
    },
    causas: {
      'regiao=nordeste': {
        frase: 'The new shipping rates in the Northeast explain {peso} of the drop.',
        porque: 'The loss is at checkout, the stage where shipping shows up.',
      },
      'canal=social': {
        frase: 'The social media campaign, {peso}.',
        porque: 'Leaving out the Northeast, almost all of the remaining drop comes from here.',
      },
    },
  },
  'checkout-mobile': {
    quando: 'Thursday, 9 a.m. Another store, another argument.',
    titulo: 'Sales per visit fell {queda}, and each team blames the other.',
    texto:
      'Product replaced the payment screen on phones. Marketing launched an email campaign. Before the 11 a.m. meeting, you ask the agent.',
    convite: 'See a case with a single cause',
    onde: 'The drop is on phones. On computers, almost nothing changed.',
    eventos: {
      deploy: 'New payment screen on the mobile site',
      campanha: 'New email campaign for returning customers',
    },
    suspeitas: {
      'dispositivo=mobile': {
        nome: 'Payment screen on phones',
        texto: 'The new payment screen gets in the way of people buying on phones.',
      },
      'regiao=centro_oeste': {
        nome: 'Problem in the Central-West',
        texto: 'Something regional made it harder to buy in the Central-West.',
      },
      'canal=email': {
        nome: 'Email campaign',
        texto: 'The email campaign brought visitors with less intent to buy.',
      },
      'tipo_cliente=novo': {
        nome: 'New customers',
        texto: 'The drop is concentrated in new customers.',
      },
    },
    causas: {
      'dispositivo=mobile': {
        frase: 'The new payment screen on phones explains {peso} of the drop.',
        porque: 'The loss is at order completion, where the new screen went in.',
      },
    },
  },
  'queda-geral': {
    quando: 'Thursday, 9 a.m. This time there is no obvious suspect.',
    titulo: 'Sales per visit fell {queda} in one week.',
    texto:
      'The only recorded change was a tweak to the site footer. Leadership wants someone to blame by 11 a.m. You ask the agent.',
    convite: 'See a case without an answer',
    onde: 'It fell in every group, without exception.',
    eventos: { deploy: 'Layout tweak in the site footer' },
    suspeitas: {
      'regiao=norte': {
        nome: 'Problem in the North',
        texto: 'Something made it harder to buy in the North.',
      },
      'tipo_cliente=novo': {
        nome: 'New customers',
        texto: 'The first purchase got harder for new customers.',
      },
      'canal=email': {
        nome: 'Visits from email',
        texto: 'Visits coming from email lost quality.',
      },
      'regiao=nordeste': {
        nome: 'Problem in the Northeast',
        texto: 'The drop is stronger among Northeast customers.',
      },
    },
    causas: {},
  },
}

export const HISTORIAS: Record<Idioma, Record<IdExemplo, Historia>> = { pt, en }
