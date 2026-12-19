import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from investigador.app import criar_app
from investigador.armazenamento import ErroDeConfiguracao, abrir_checkpointer
from investigador.config import Config
from investigador.preparar import preparar


async def test_sem_database_url_usa_arquivo_local(tmp_path: Path) -> None:
    config = Config(database_url=None, sqlite_path=tmp_path / "sub" / "estado.sqlite")
    async with abrir_checkpointer(config) as salvador:
        assert type(salvador).__name__ == "AsyncSqliteSaver"
    assert config.sqlite_path.exists()


async def test_recusa_transaction_pooler_do_supabase(tmp_path: Path) -> None:
    config = Config(
        database_url="postgresql://u:senha-secreta@aws-0-x.pooler.supabase.com:6543/postgres",
        sqlite_path=tmp_path / "x.sqlite",
    )
    with pytest.raises(ErroDeConfiguracao) as erro:
        async with abrir_checkpointer(config):
            pass
    assert "5432" in str(erro.value)
    assert "senha-secreta" not in str(erro.value)


@pytest.mark.postgres
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="sem DATABASE_URL")
async def test_tabelas_ficam_fora_do_public() -> None:
    config = Config.do_ambiente()
    await preparar(config)
    async with abrir_checkpointer(config) as salvador:
        async with salvador.conn.cursor() as cur:  # type: ignore[attr-defined]
            await cur.execute(
                "select table_schema, count(*) as n from information_schema.tables "
                "where table_name like 'checkpoint%' group by 1"
            )
            linhas = await cur.fetchall()
    # Outros testes criam schemas temporários ao mesmo tempo. O que importa é o public ficar limpo.
    schemas = {linha["table_schema"] for linha in linhas}
    assert config.schema in schemas and "public" not in schemas


def test_api_sobe_com_disco_somente_leitura(tmp_path: Path) -> None:
    # Reproduz a Vercel sem DATABASE_URL: criar o diretório falha com OSError.
    bloqueio = tmp_path / "arquivo"
    bloqueio.write_text("")
    config = Config(database_url=None, sqlite_path=bloqueio / "estado.sqlite")
    with TestClient(criar_app(config)) as cliente:
        assert cliente.get("/api/saude").status_code == 200
