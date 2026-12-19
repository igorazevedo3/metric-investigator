"""Onde o estado da investigação fica salvo: SQLite no clone, Postgres na demo."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import aiosqlite
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from psycopg import AsyncConnection, sql
from psycopg.rows import DictRow, dict_row
from pydantic import BaseModel

from investigador.agente.estado import Avaliacao, Rascunho, Relatorio, Teste, TextoCausa, Uso
from investigador.config import Config
from investigador.contratos import Causa, Evidencia, Hipotese, Periodo, Segmento

# Só estes tipos são reconstruídos a partir do banco. Os demais são recusados.
TIPOS_DO_ESTADO: list[type[BaseModel]] = [
    Avaliacao,
    Causa,
    Evidencia,
    Hipotese,
    Periodo,
    Rascunho,
    Relatorio,
    Segmento,
    Teste,
    TextoCausa,
    Uso,
]


def _serializador() -> JsonPlusSerializer:
    permitidos = [(t.__module__, t.__name__) for t in TIPOS_DO_ESTADO]
    return JsonPlusSerializer(allowed_msgpack_modules=permitidos)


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
            yield AsyncPostgresSaver(conexao, serde=_serializador())
    else:
        config.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(config.sqlite_path) as arquivo:
            salvador = AsyncSqliteSaver(arquivo, serde=_serializador())
            await salvador.setup()
            yield salvador


async def preparar(config: Config) -> None:
    """Cria o schema e as tabelas do Postgres. O SQLite se prepara sozinho ao abrir."""
    if not config.database_url:
        return
    async with _conectar(config) as conexao:
        await conexao.execute(
            sql.SQL("create schema if not exists {}").format(sql.Identifier(config.schema))
        )
        await AsyncPostgresSaver(conexao).setup()
