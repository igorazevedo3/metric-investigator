"""Cria as tabelas do Postgres, uma vez, antes do deploy: `python -m investigador.preparar`."""

import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg import sql

from investigador.armazenamento import conectar_postgres
from investigador.config import Config
from investigador.limites import TABELA


async def preparar(config: Config) -> None:
    """Pode rodar de novo sem perder dados. O SQLite se prepara sozinho ao abrir."""
    if not config.database_url:
        return
    async with conectar_postgres(config) as conexao:
        await conexao.execute(
            sql.SQL("create schema if not exists {}").format(sql.Identifier(config.schema))
        )
        await AsyncPostgresSaver(conexao).setup()
        await conexao.execute(TABELA)


if __name__ == "__main__":
    config = Config.do_ambiente()
    asyncio.run(preparar(config))
    print("Tabelas prontas" if config.database_url else "Sem DATABASE_URL: nada a fazer no SQLite")
