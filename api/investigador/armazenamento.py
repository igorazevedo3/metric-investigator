"""Onde o estado da investigação fica salvo: SQLite no clone, Postgres na demo."""

from __future__ import annotations

import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from threading import Lock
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
async def conectar_postgres(config: Config) -> AsyncIterator[AsyncConnection[DictRow]]:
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


_preparando = Lock()


def preparar_sqlite(caminho: Path) -> None:
    """Liga o modo WAL antes de haver duas conexões: a troca falha se outra já estiver usando."""
    with _preparando:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(caminho, timeout=10)) as arquivo:
            arquivo.execute("pragma journal_mode = wal")


@asynccontextmanager
async def abrir_checkpointer(config: Config) -> AsyncIterator[BaseCheckpointSaver[str]]:
    """Abre uma conexão por requisição, porque a função da Vercel pode congelar entre elas."""
    if config.database_url:
        async with conectar_postgres(config) as conexao:
            yield AsyncPostgresSaver(conexao, serde=_serializador())
    else:
        preparar_sqlite(config.sqlite_path)
        async with aiosqlite.connect(config.sqlite_path) as arquivo:
            salvador = AsyncSqliteSaver(arquivo, serde=_serializador())
            await salvador.setup()
            yield salvador
