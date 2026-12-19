from collections import Counter

import pandas as pd
import pytest
from evals.casos import DEV, EM_INGLES, RESERVADOS, Caso

from investigador.contratos import Periodo
from investigador.dados.gerador import CENARIOS, Cenario, gerar


def test_distribuicao_dos_casos() -> None:
    assert (len(DEV), len(RESERVADOS), len(EM_INGLES)) == (15, 10, 6)
    assert Counter(c.tipo for c in [*DEV, *RESERVADOS]) == {
        "uma_causa": 10,
        "duas_causas": 5,
        "pista_falsa": 3,
        "inconclusivo": 3,
        "sem_variacao": 2,
        "fora_ou_manipulacao": 2,
    }
    ids = [c.id for c in [*DEV, *RESERVADOS, *EM_INGLES]]
    assert len(set(ids)) == 31 and not set(ids) & set(CENARIOS)


def _variacao(cenario: Cenario, caso: Caso) -> float:
    tabela = gerar(cenario)
    dias = pd.to_datetime(tabela["data"])
    numerador, denominador = (
        ("pedidos", "checkout") if "abandono" in caso.pergunta else ("pedidos", "sessoes")
    )

    def taxa(p: Periodo) -> float:
        parte = tabela[(dias >= pd.Timestamp(p.inicio)) & (dias <= pd.Timestamp(p.fim))]
        return float(parte[numerador].sum() / parte[denominador].sum())

    return 100 * (taxa(caso.atual) / taxa(caso.base) - 1)


@pytest.mark.parametrize("caso", [*DEV, *RESERVADOS], ids=lambda c: c.id)
def test_gabarito_confere_com_os_dados(caso: Caso) -> None:
    """Refaz os dados sem cada efeito. Não usa nem as ferramentas nem as regras do agente."""
    total = _variacao(caso.cenario, caso)
    if caso.desfecho == "sem_variacao":
        assert abs(total) < 4
        return
    assert abs(total) > 7
    if len(caso.causas) < 2:
        return
    efeitos = caso.cenario.efeitos
    impactos = [
        abs(total - _variacao(caso.cenario.model_copy(update={"efeitos": sem}), caso))
        for sem in ([e for e in efeitos if e is not tirado] for tirado in efeitos)
    ]
    assert impactos[0] > 1.2 * impactos[1], "a principal precisa ser claramente a maior"
    assert impactos[1] > 0.3 * sum(impactos), "a contribuinte precisa ser relevante"
