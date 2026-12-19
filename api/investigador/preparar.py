"""Cria as tabelas do Postgres, uma vez, antes do deploy: `python -m investigador.preparar`."""

import asyncio

from investigador.armazenamento import preparar
from investigador.config import Config

if __name__ == "__main__":
    config = Config.do_ambiente()
    asyncio.run(preparar(config))
    print("Tabelas prontas" if config.database_url else "Sem DATABASE_URL: nada a fazer no SQLite")
