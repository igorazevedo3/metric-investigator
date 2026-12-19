import json
import os
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from investigador.app import criar_app
from investigador.config import Config


def eventos(corpo: str) -> list[dict[str, Any]]:
    return [
        json.loads(linha.removeprefix("data: "))
        for linha in corpo.splitlines()
        if linha.startswith("data: ")
    ]


def configs(tmp_path: Path) -> Config:
    if os.getenv("TESTAR_POSTGRES"):
        return Config.do_ambiente(prova_ativa=True, pausa_s=0)
    return Config(database_url=None, sqlite_path=tmp_path / "e.sqlite", prova_ativa=True, pausa_s=0)


def test_pausa_e_retoma_em_outro_processo_logico(tmp_path: Path) -> None:
    config = configs(tmp_path)
    with TestClient(criar_app(config)) as primeiro:
        inicio = eventos(primeiro.post("/api/prova").text)
    assert [e["etapa"] for e in inicio] == ["preparar", "pausa"]
    ident = inicio[-1]["id"]

    # Um app novo não compartilha memória com o primeiro: só o banco.
    with TestClient(criar_app(config)) as segundo:
        fim = eventos(segundo.post(f"/api/prova/{ident}/retomar", json={"decisao": "ok"}).text)
    assert [e["etapa"] for e in fim] == ["decidir", "concluir", "fim"]
    assert fim[-1]["resultado"] == "preparar > ok > concluir"


def test_retomar_id_inexistente_responde_404(tmp_path: Path) -> None:
    with TestClient(criar_app(configs(tmp_path))) as cliente:
        resposta = cliente.post(
            "/api/prova/00000000-0000-0000-0000-000000000000/retomar", json={"decisao": "ok"}
        )
    assert resposta.status_code == 404


def test_retomar_duas_vezes_responde_409(tmp_path: Path) -> None:
    with TestClient(criar_app(configs(tmp_path))) as cliente:
        ident = eventos(cliente.post("/api/prova").text)[-1]["id"]
        rota = f"/api/prova/{ident}/retomar"
        assert cliente.post(rota, json={"decisao": "ok"}).status_code == 200
        assert cliente.post(rota, json={"decisao": "ok"}).status_code == 409


def test_prova_desligada_por_padrao(tmp_path: Path) -> None:
    config = Config(database_url=None, sqlite_path=tmp_path / "e.sqlite")
    with TestClient(criar_app(config)) as cliente:
        assert cliente.post("/api/prova").status_code == 404
        assert cliente.get("/api/saude").json() == {"status": "ok"}


@pytest.mark.parametrize("decisao", ["", "x" * 201])
def test_decisao_tem_tamanho_limitado(tmp_path: Path, decisao: str) -> None:
    with TestClient(criar_app(configs(tmp_path))) as cliente:
        ident = eventos(cliente.post("/api/prova").text)[-1]["id"]
        resposta = cliente.post(f"/api/prova/{ident}/retomar", json={"decisao": decisao})
    assert resposta.status_code == 422
