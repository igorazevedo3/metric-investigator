import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from investigador.analise.ferramentas import Analises, ErroDeAnalise
from investigador.contratos import Evidencia, Periodo, Segmento
from investigador.dados.base import Base, carregar
from investigador.dados.gerador import CENARIOS, gravar

BASE = Periodo(inicio=date(2026, 11, 26), fim=date(2026, 12, 2))
ATUAL = Periodo(inicio=date(2026, 12, 3), fim=date(2026, 12, 9))
MOBILE = Segmento(dimensao="dispositivo", valor="mobile")
DIMENSOES = ["dispositivo", "canal", "regiao", "tipo_cliente"]


@pytest.fixture(scope="module")
def bases(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Base]:
    prontas = {}
    for nome, cenario in CENARIOS.items():
        pasta = tmp_path_factory.mktemp(nome)
        gravar(cenario, pasta)
        prontas[nome] = carregar(pasta)
    return prontas


@pytest.fixture
def mobile(bases: dict[str, Base]) -> Analises:
    return Analises(bases["checkout-mobile"])


def num(evidencia: Evidencia, chave: str) -> float:
    valor = evidencia.valores[chave]
    assert isinstance(valor, int | float)
    return valor


def soma(evidencia: Evidencia, campo: str) -> float:
    return sum(num(evidencia, c) for c in evidencia.valores if c.endswith(f".{campo}"))


def direto(base: Base, periodo: Periodo, num_col: str, den_col: str) -> float:
    """Oráculo independente: soma as linhas do período sem usar o código testado."""
    total = {num_col: 0, den_col: 0}
    for linha in base.tabela.to_dict("records"):
        if periodo.inicio <= linha["data"].date() <= periodo.fim:
            total[num_col] += linha[num_col]
            total[den_col] += linha[den_col]
    return 100 * total[num_col] / total[den_col]


def test_comparar_periodos_bate_com_conta_direta(mobile: Analises) -> None:
    e = mobile.comparar_periodos("conversao", BASE, ATUAL)
    antes = direto(mobile.base, BASE, "pedidos", "sessoes")
    depois = direto(mobile.base, ATUAL, "pedidos", "sessoes")
    assert num(e, "valor_base_pct") == pytest.approx(antes, abs=1e-9)
    assert num(e, "variacao_pp") == pytest.approx(depois - antes, abs=1e-9)
    assert num(e, "variacao_pct") == pytest.approx(100 * (depois / antes - 1), abs=1e-9)
    assert e.id == "E1" and e.parametros["base"] == str(BASE)


def test_variacao_normal_separa_queda_real_de_ruido(mobile: Analises) -> None:
    queda = mobile.comparar_periodos("conversao", BASE, ATUAL)
    assert abs(num(queda, "variacao_pct")) > 3 * num(queda, "variacao_normal_max_pct")
    calma = mobile.comparar_periodos("conversao", BASE.deslocar(-7), BASE)
    assert abs(num(calma, "variacao_pct")) < 5
    assert num(queda, "semanas_comparadas") >= 4


@pytest.mark.parametrize("metrica", ["conversao", "abandono_checkout"])
@pytest.mark.parametrize("dimensao", DIMENSOES)
@pytest.mark.parametrize("nome", CENARIOS)
def test_efeitos_somam_a_mudanca_total(
    bases: dict[str, Base], nome: str, dimensao: str, metrica: str
) -> None:
    analises = Analises(bases[nome])
    total = num(analises.comparar_periodos(metrica, BASE, ATUAL), "variacao_pp")
    partes = analises.decompor_dimensao(metrica, dimensao, BASE, ATUAL)
    somado = soma(partes, "efeito_taxa_pp") + soma(partes, "efeito_mix_pp")
    assert somado == pytest.approx(total, abs=1e-9)
    assert soma(partes, "peso_pct") == pytest.approx(100, abs=1e-6)


def test_segmento_que_some_no_periodo_atual_ainda_fecha_a_conta(bases: dict[str, Base]) -> None:
    original = bases["checkout-mobile"]
    t = original.tabela
    some = (t["canal"] == "email") & (t["data"] >= pd.Timestamp(ATUAL.inicio))
    analises = Analises(Base(original.config, t[~some], original.eventos))
    total = num(analises.comparar_periodos("conversao", BASE, ATUAL), "variacao_pp")
    partes = analises.decompor_dimensao("conversao", "canal", BASE, ATUAL)
    assert num(partes, "email.efeito_taxa_pp") == 0
    somado = soma(partes, "efeito_taxa_pp") + soma(partes, "efeito_mix_pp")
    assert somado == pytest.approx(total, abs=1e-9)


def test_decomposicao_aponta_o_segmento_plantado(mobile: Analises) -> None:
    e = mobile.decompor_dimensao("conversao", "dispositivo", BASE, ATUAL)
    assert num(e, "mobile.peso_pct") > 90
    assert num(e, "mobile.variacao_pct") < -15
    assert abs(num(e, "mobile.variacao_fora_pct")) < 3


def test_queda_geral_nao_parece_concentrada(bases: dict[str, Base]) -> None:
    e = Analises(bases["queda-geral"]).decompor_dimensao("conversao", "dispositivo", BASE, ATUAL)
    # O peso é alto só porque mobile tem mais tráfego. Fora dele a queda é parecida.
    assert num(e, "mobile.peso_pct") > 40
    assert num(e, "mobile.variacao_fora_pct") == pytest.approx(num(e, "mobile.variacao_pct"), abs=3)


def test_funil_aponta_a_etapa_plantada_e_soma_cem(mobile: Analises) -> None:
    e = mobile.analisar_funil(BASE, ATUAL, [MOBILE])
    assert e.valores["etapa_principal"] == "pedidos"
    assert soma(e, "peso_pct") == pytest.approx(100, abs=1e-6)


def test_serie_encontra_inicio_e_formato(mobile: Analises, bases: dict[str, Base]) -> None:
    subita = mobile.serie_diaria("conversao", BASE, ATUAL, [MOBILE])
    assert subita.valores["inicio_da_mudanca"] == "2026-12-03"
    assert subita.valores["formato"] == "subita"
    gradual = Analises(bases["queda-geral"]).serie_diaria("conversao", BASE, ATUAL)
    assert gradual.valores["formato"] == "gradual"


def test_eventos_do_periodo(mobile: Analises) -> None:
    e = mobile.listar_eventos(ATUAL)
    assert num(e, "total") >= 1
    assert all(
        str(ATUAL.inicio) <= str(v) <= str(ATUAL.fim)
        for c, v in e.valores.items()
        if c.endswith(".data")
    )


def test_duas_causas_sobrepostas_nao_contam_duas_vezes(bases: dict[str, Base]) -> None:
    analises = Analises(bases["duas-causas"])
    causas = [
        Segmento(dimensao="regiao", valor="nordeste"),
        Segmento(dimensao="canal", valor="social"),
    ]
    juntas = analises.medir_contribuicao("conversao", BASE, ATUAL, causas)
    total = num(juntas, "explicado_pct") + num(juntas, "resto.peso_pct")
    assert total == pytest.approx(100, abs=1e-6)
    partes = num(juntas, "1.peso_pct") + num(juntas, "2.peso_pct")
    assert partes == pytest.approx(num(juntas, "explicado_pct"), abs=1e-6)
    assert num(juntas, "1.peso_pct") >= num(juntas, "2.peso_pct") > 15
    assert num(juntas, "explicado_pct") > 80
    assert num(juntas, "sobreposicao_pct") > 0


def test_ordem_das_causas_nao_muda_o_resultado(bases: dict[str, Base]) -> None:
    causas = [
        Segmento(dimensao="regiao", valor="nordeste"),
        Segmento(dimensao="canal", valor="social"),
    ]
    a = Analises(bases["duas-causas"]).medir_contribuicao("conversao", BASE, ATUAL, causas)
    b = Analises(bases["duas-causas"]).medir_contribuicao("conversao", BASE, ATUAL, causas[::-1])
    assert a.valores == b.valores


def test_ids_sequenciais_e_valores_finitos(mobile: Analises) -> None:
    mobile.comparar_periodos("conversao", BASE, ATUAL)
    mobile.analisar_funil(BASE, ATUAL)
    assert [e.id for e in mobile.evidencias] == ["E1", "E2"]
    for e in mobile.evidencias:
        assert all(math.isfinite(v) for v in e.valores.values() if not isinstance(v, str))
        assert not any(isinstance(v, np.generic) for v in e.valores.values())


@pytest.mark.parametrize(
    ("chamada", "trecho"),
    [
        (lambda a: a.comparar_periodos("lucro", BASE, ATUAL), "lucro"),
        (lambda a: a.decompor_dimensao("conversao", "cidade", BASE, ATUAL), "cidade"),
        (
            lambda a: a.comparar_periodos(
                "conversao", BASE, ATUAL, [Segmento(dimensao="dispositivo", valor="tv")]
            ),
            "tv",
        ),
        (lambda a: a.comparar_periodos("conversao", BASE, ATUAL.deslocar(30)), "2026-12-09"),
        (lambda a: a.comparar_periodos("conversao", ATUAL, ATUAL), "sobrep"),
        (lambda a: a.medir_contribuicao("conversao", BASE, ATUAL, []), "causa"),
        (lambda a: a.medir_contribuicao("conversao", BASE, ATUAL, [MOBILE, MOBILE]), "repetid"),
    ],
)
def test_parametro_invalido_explica_o_erro(mobile: Analises, chamada: object, trecho: str) -> None:
    with pytest.raises(ErroDeAnalise, match=trecho):
        chamada(mobile)  # type: ignore[operator]
    assert mobile.evidencias == []


def test_arquivos_de_dados_vao_junto_com_a_api() -> None:
    assert (Path(__file__).parent.parent / "cenarios" / "checkout-mobile" / "dados.csv").exists()
