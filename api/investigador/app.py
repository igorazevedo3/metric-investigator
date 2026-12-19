"""Monta a aplicação FastAPI."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from investigador.armazenamento import preparar
from investigador.config import Config
from investigador.prova import criar_rotas


def criar_app(config: Config) -> FastAPI:
    @asynccontextmanager
    async def ciclo(_: FastAPI) -> AsyncIterator[None]:
        if not config.database_url:  # no Postgres, as tabelas são criadas antes do deploy
            await preparar(config)
        yield

    app = FastAPI(title="Metric Investigator", lifespan=ciclo)

    @app.get("/api/saude")
    async def saude() -> dict[str, str]:
        return {"status": "ok"}

    if config.prova_ativa:
        app.include_router(criar_rotas(config))
    return app


app = criar_app(Config.do_ambiente())
