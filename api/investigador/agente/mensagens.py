"""Relatórios escritos por código, para os desfechos em que não há causa a explicar."""

from __future__ import annotations

from investigador.agente.estado import Idioma

TITULOS: dict[str, dict[Idioma, str]] = {
    "inconclusivo": {
        "pt": "Não dá para concluir a causa com estes dados",
        "en": "These data do not support a conclusion",
    },
    "sem_variacao": {
        "pt": "A métrica não mudou de forma relevante",
        "en": "The metric did not change in a meaningful way",
    },
    "fora_do_escopo": {
        "pt": "Não consigo responder a essa pergunta com estes dados",
        "en": "I cannot answer that question with these data",
    },
    "cancelada": {"pt": "Investigação cancelada", "en": "Investigation cancelled"},
    "erro": {
        "pt": "A investigação parou antes do fim",
        "en": "The investigation stopped before finishing",
    },
}

RESUMOS: dict[str, dict[Idioma, str]] = {
    "inconclusivo": {
        "pt": "A métrica variou {{E1.variacao_pct}}, mas nenhuma hipótese testada explica a "
        "mudança com evidência suficiente. Veja abaixo o que foi descartado e por quê.",
        "en": "The metric changed by {{E1.variacao_pct}}, but no tested hypothesis explains it "
        "with enough evidence. See below what was ruled out and why.",
    },
    "sem_variacao": {
        "pt": "A variação foi de {{E1.variacao_pct}}, dentro do que esta métrica costuma oscilar.",
        "en": "The change was {{E1.variacao_pct}}, within this metric's usual fluctuation.",
    },
    "cancelada": {
        "pt": "Nenhuma hipótese foi testada.",
        "en": "No hypothesis was tested.",
    },
}

MOTIVOS: dict[str, dict[Idioma, str]] = {
    "sustentada": {"pt": "A evidência sustenta", "en": "Supported by the evidence"},
    "peso_baixo": {
        "pt": "Explica uma parte pequena da mudança",
        "en": "Explains only a small share of the change",
    },
    "nao_concentrada": {
        "pt": "A mudança fora deste segmento é parecida com a de dentro",
        "en": "The change outside this segment is similar to the change inside it",
    },
    "data_incompativel": {
        "pt": "A mudança no segmento não começou no período analisado",
        "en": "The segment's change did not start in the analyzed period",
    },
    "ja_explicada": {
        "pt": "Outra causa já explica esta mudança",
        "en": "Another cause already explains this change",
    },
    "repetida": {
        "pt": "Aponta o mesmo segmento de outra hipótese",
        "en": "Points to the same segment as another hypothesis",
    },
    "nao_testavel": {
        "pt": "Não pode ser testada com as dimensões destes dados",
        "en": "Cannot be tested with the dimensions in these data",
    },
}

PROXIMOS_PASSOS: dict[Idioma, list[str]] = {
    "pt": [
        "Verifique mudanças que atingem todos os clientes, como preço, medição ou sazonalidade.",
        "Inclua novas dimensões nos dados, como versão do site ou meio de pagamento.",
    ],
    "en": [
        "Check for changes that affect every customer, such as pricing, tracking or seasonality.",
        "Add new dimensions to the data, such as site version or payment method.",
    ],
}
