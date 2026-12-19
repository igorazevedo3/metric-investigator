from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from investigador.dados.base import ErroDeDados, carregar, validar
from investigador.dados.gerador import CENARIOS, gerar, gravar

CHECKOUT = CENARIOS["checkout-mobile"]


@pytest.fixture
def pasta(tmp_path: Path) -> Path:
    gravar(CHECKOUT, tmp_path)
    return tmp_path


def alterar(pasta: Path, mudanca: object) -> list[str]:
    tabela = pd.read_csv(pasta / "dados.csv")
    nova = mudanca(tabela)  # type: ignore[operator]
    (tabela if nova is None else nova).to_csv(pasta / "dados.csv", index=False)
    return validar(pasta)


def test_mesma_semente_gera_o_mesmo_cenario() -> None:
    pd.testing.assert_frame_equal(gerar(CHECKOUT), gerar(CHECKOUT))


def test_semente_diferente_muda_os_dados() -> None:
    outro = CHECKOUT.model_copy(update={"semente": CHECKOUT.semente + 1})
    assert not gerar(CHECKOUT).equals(gerar(outro))


@pytest.mark.parametrize("nome", CENARIOS)
def test_cenarios_versionados_batem_com_o_gerador(nome: str, tmp_path: Path) -> None:
    gravar(CENARIOS[nome], tmp_path)
    versionado = Path(__file__).parent.parent / "cenarios" / nome
    for arquivo in ("dados.csv", "eventos.csv", "config.yaml"):
        assert (versionado / arquivo).read_text() == (tmp_path / arquivo).read_text()


@pytest.mark.parametrize("nome", CENARIOS)
def test_cenarios_sao_validos_e_nao_revelam_o_gabarito(nome: str, tmp_path: Path) -> None:
    gravar(CENARIOS[nome], tmp_path)
    assert validar(tmp_path) == []
    assert {p.name for p in tmp_path.iterdir()} == {"dados.csv", "eventos.csv", "config.yaml"}


def test_aponta_coluna_ausente(pasta: Path) -> None:
    problemas = alterar(pasta, lambda t: t.drop(columns="checkout"))
    assert any("checkout" in p and "config.yaml" in p for p in problemas)


def test_aponta_data_invalida_com_a_linha(pasta: Path) -> None:
    def mudar(t: pd.DataFrame) -> None:
        t.loc[3, "data"] = "31/02/2026"

    problemas = alterar(pasta, mudar)
    assert any("31/02/2026" in p and "linha 5" in p for p in problemas)


def test_aponta_contagem_negativa(pasta: Path) -> None:
    def mudar(t: pd.DataFrame) -> None:
        t.loc[0, "pedidos"] = -1

    assert any("pedidos" in p and "negativ" in p for p in alterar(pasta, mudar))


def test_aponta_contagem_que_nao_e_numero(pasta: Path) -> None:
    def mudar(t: pd.DataFrame) -> pd.DataFrame:
        t["sessoes"] = t["sessoes"].astype(str)
        t.loc[0, "sessoes"] = "mil"
        return t

    assert any("sessoes" in p and "número" in p for p in alterar(pasta, mudar))


def test_aponta_historico_curto(pasta: Path) -> None:
    problemas = alterar(pasta, lambda t: t[t["data"] >= t["data"].max()[:8] + "01"])
    assert any("56 dias" in p for p in problemas)


def test_aponta_dia_faltando(pasta: Path) -> None:
    problemas = alterar(pasta, lambda t: t[t["data"] != "2026-10-20"])
    assert any("2026-10-20" in p for p in problemas)


def test_aponta_linha_repetida(pasta: Path) -> None:
    problemas = alterar(pasta, lambda t: pd.concat([t, t.head(1)]))
    assert any("repetida" in p for p in problemas)


def test_aponta_funil_que_cresce(pasta: Path) -> None:
    def mudar(t: pd.DataFrame) -> None:
        t.loc[0, "pedidos"] = int(t["checkout"].iloc[0]) + 1

    assert any("pedidos" in p and "checkout" in p for p in alterar(pasta, mudar))


def test_config_com_metrica_fora_do_funil(pasta: Path) -> None:
    caminho = pasta / "config.yaml"
    caminho.write_text(caminho.read_text().replace("numerador: pedidos", "numerador: lucro"))
    assert any("lucro" in p for p in validar(pasta))


def test_arquivo_ausente_e_pasta_sem_eventos(pasta: Path) -> None:
    (pasta / "eventos.csv").unlink()
    assert validar(pasta) == []
    assert carregar(pasta).eventos.empty
    (pasta / "dados.csv").unlink()
    with pytest.raises(ErroDeDados, match="dados.csv"):
        carregar(pasta)


def test_carregar_converte_datas(pasta: Path) -> None:
    base = carregar(pasta)
    assert base.primeiro_dia == date(2026, 10, 1)
    assert base.ultimo_dia == date(2026, 12, 9)


@pytest.mark.parametrize("conteudo", [b"PK\x03\x04\x00\x96Index/Document.iwa", b"\xff\xfe\x00\x96"])
def test_planilha_salva_com_extensao_csv_explica_como_exportar(
    pasta: Path, conteudo: bytes
) -> None:
    (pasta / "dados.csv").write_bytes(conteudo)
    (problema,) = validar(pasta)
    assert "dados.csv" in problema and "Exporte" in problema


def test_csv_com_ponto_e_virgula_sugere_o_separador(pasta: Path) -> None:
    caminho = pasta / "dados.csv"
    caminho.write_text(caminho.read_text().replace(",", ";"))
    assert any("vírgula" in p for p in validar(pasta))
