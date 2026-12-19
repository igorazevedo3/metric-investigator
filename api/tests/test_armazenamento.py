import os
from pathlib import Path

import pytest

from investigador.armazenamento import ErroDeConfiguracao, abrir_checkpointer, preparar
from investigador.config import Config


async def test_sem_database_url_usa_arquivo_local(tmp_path: Path) -> None:
    config = Config(database_url=None, sqlite_path=tmp_path / "sub" / "estado.sqlite")
    await preparar(config)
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
    assert [linha["table_schema"] for linha in linhas] == [config.schema]
