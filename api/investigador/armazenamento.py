"""Onde o estado da investigação fica salvo: SQLite no clone, Postgres na demo."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from psycopg import AsyncConnection, sql
from psycopg.rows import DictRow, dict_row

from investigador.config import Config


class ErroDeConfiguracao(RuntimeError):
    """Configuração que funcionaria de forma insegura ou silenciosamente errada."""


def _validar(url: str) -> None:
    partes = urlsplit(url)
    if (partes.hostname or "").endswith("pooler.supabase.com") and partes.port == 6543:
        # Esse modo ignora o search_path, e as tabelas cairiam no schema public.
        raise ErroDeConfiguracao(
            "DATABASE_URL usa o Transaction pooler (porta 6543). "
            "Use o Session pooler do Supabase, na porta 5432."
        )


@asynccontextmanager
async def _conectar(config: Config) -> AsyncIterator[AsyncConnection[DictRow]]:
    assert config.database_url is not None
    _validar(config.database_url)
    conexao = await AsyncConnection.connect(
        config.database_url, autocommit=True, row_factory=dict_row, connect_timeout=10
    )
    async with conexao:
        await conexao.execute(
            sql.SQL("set search_path to {}").format(sql.Identifier(config.schema))
        )
        yield conexao


@asynccontextmanager
async def abrir_checkpointer(config: Config) -> AsyncIterator[BaseCheckpointSaver[str]]:
    """Abre uma conexão por requisição, porque a função da Vercel pode congelar entre elas."""
    if config.database_url:
        async with _conectar(config) as conexao:
            yield AsyncPostgresSaver(conexao)
    else:
        config.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(config.sqlite_path)) as salvador:
            yield salvador


async def preparar(config: Config) -> None:
    """Cria o schema e as tabelas. Pode rodar mais de uma vez."""
    if config.database_url:
        async with _conectar(config) as conexao:
            await conexao.execute(
                sql.SQL("create schema if not exists {}").format(sql.Identifier(config.schema))
            )
            await AsyncPostgresSaver(conexao).setup()
    else:
        async with abrir_checkpointer(config) as salvador:
            assert isinstance(salvador, AsyncSqliteSaver)
            await salvador.setup()
