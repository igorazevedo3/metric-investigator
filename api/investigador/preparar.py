"""Cria as tabelas: `python -m investigador.preparar`."""

import asyncio

from investigador.armazenamento import preparar
from investigador.config import Config

if __name__ == "__main__":
    config = Config.do_ambiente()
    asyncio.run(preparar(config))
    print("Pronto:", "Postgres" if config.database_url else config.sqlite_path)
