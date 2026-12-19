from pathlib import Path

import pytest

from investigador.agente.estado import Rascunho, Teste, TextoCausa
from investigador.agente.regras import Regras, avaliar, mudanca_relevante
from investigador.agente.texto import (
    formatar,
    numeros_escritos,
    preencher,
    problemas_do_rascunho,
)
from investigador.analise.ferramentas import Analises
from investigador.contratos import Causa, Evidencia, Segmento, Valor
from investigador.dados.base import carregar
from tests.test_analise import ATUAL, BASE

CENARIOS = Path(__file__).parent.parent / "cenarios"


def julgar(nome: str, *segmentos: str | None) -> tuple[dict[str, str], list[Causa], float]:
    testes = []
    for i, texto in enumerate(segmentos, start=1):
        dimensao, _, valor = (texto or "").partition("=")
        segmento = Segmento(dimensao=dimensao, valor=valor) if texto else None
        testes.append(Teste(hipotese_id=f"H{i}", segmento=segmento, evidencias=[]))
    avaliacoes, causas, explicado = avaliar(
        Analises(carregar(CENARIOS / nome), "A"), testes, "conversao", BASE, ATUAL, Regras()
    )
    return {a.hipotese_id: a.motivo for a in avaliacoes}, causas, explicado


def test_aceita_a_causa_plantada_e_descarta_as_demais() -> None:
    motivos, causas, explicado = julgar(
        "checkout-mobile", "canal=email", "dispositivo=mobile", "regiao=sudeste"
    )
    assert motivos == {"H1": "peso_baixo", "H2": "sustentada", "H3": "ja_explicada"}
    assert [(c.hipotese_id, c.papel) for c in causas] == [("H2", "principal")]
    assert explicado > 90


@pytest.mark.parametrize("ordem", [(0, 1), (1, 0)])
def test_duas_causas_com_papeis_certos(ordem: tuple[int, int]) -> None:
    segmentos = ["regiao=nordeste", "canal=social"]
    motivos, causas, _ = julgar("duas-causas", *(segmentos[i] for i in ordem))
    assert set(motivos.values()) == {"sustentada"}
    principal = next(c for c in causas if c.papel == "principal")
    assert principal.hipotese_id == f"H{ordem.index(0) + 1}"
    assert sum(c.peso for c in causas) <= 1.05


def test_queda_geral_nao_tem_causa() -> None:
    motivos, causas, explicado = julgar(
        "queda-geral", "dispositivo=mobile", "tipo_cliente=novo", "regiao=sudeste"
    )
    assert causas == [] and explicado == 0
    assert "sustentada" not in motivos.values()


def test_hipotese_sem_segmento_repetida_ou_inexistente() -> None:
    motivos, _, _ = julgar(
        "checkout-mobile", None, "dispositivo=mobile", "dispositivo=mobile", "dispositivo=tv"
    )
    assert motivos == {
        "H1": "nao_testavel",
        "H2": "sustentada",
        "H3": "repetida",
        "H4": "nao_testavel",
    }


def test_relevancia_exige_minimo_e_passar_do_normal() -> None:
    def comparacao(variacao: float, normal: float) -> Evidencia:
        valores: dict[str, Valor] = {"variacao_pct": variacao, "variacao_normal_max_pct": normal}
        return Evidencia(id="E1", ferramenta="comparar_periodos", parametros={}, valores=valores)

    assert mudanca_relevante(comparacao(-18, 2), Regras())
    assert not mudanca_relevante(comparacao(-4, 1), Regras())
    assert not mudanca_relevante(comparacao(-8, 9), Regras())


E1 = Evidencia(
    id="E1",
    ferramenta="x",
    parametros={},
    valores={"variacao_pct": -18.62, "mobile.peso_pct": 1234.5, "dia": "2026-12-03", "n": 41935},
)


@pytest.mark.parametrize(
    "texto",
    [
        "caiu 18%",
        "caiu dezoito por cento",
        "quase metade",
        "dropped by half",
        "two causes",
        "3 dias",
    ],
)
def test_detecta_numero_escrito(texto: str) -> None:
    assert numeros_escritos(texto)


@pytest.mark.parametrize(
    "texto",
    ["variou {{E1.variacao_pct}}", "uma mudança no setembro", "one segment changed", "canal ios17"],
)
def test_nao_acusa_texto_legitimo(texto: str) -> None:
    assert numeros_escritos(texto, ["ios17"]) == []


def test_preencher_nos_dois_idiomas() -> None:
    texto = "{{E1.variacao_pct}} | {{E1.mobile.peso_pct}} | {{E1.dia}} | {{ E1.n }}"
    assert preencher(texto, {"E1": E1}, "pt") == "−18,6% | 1.234,5% | 03/12/2026 | 41.935"
    assert preencher(texto, {"E1": E1}, "en") == "−18.6% | 1,234.5% | Dec 3, 2026 | 41,935"
    assert formatar("segmento", "dispositivo=mobile", "pt") == "mobile"


def test_problemas_do_rascunho() -> None:
    def rascunho(resumo: str, *causas: str) -> Rascunho:
        return Rascunho(
            titulo="Queda no celular",
            resumo=resumo,
            causas=[TextoCausa(hipotese_id=c, explicacao="Mudou.") for c in causas],
            proximos_passos=[],
        )

    def problemas(r: Rascunho) -> list[str]:
        return problemas_do_rascunho(r, {"E1": E1}, {"H1"}, [])

    assert problemas(rascunho("Variou {{E1.variacao_pct}}.", "H1")) == []
    assert "E9.x" in problemas(rascunho("{{E9.x}}", "H1"))[0]
    assert "18" in problemas(rascunho("Caiu 18%.", "H1"))[0]
    assert "H2" in problemas(rascunho("Mudou.", "H1", "H2"))[0]
