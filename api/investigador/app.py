"""Monta a aplicação FastAPI."""

from __future__ import annotations

from fastapi import FastAPI

from investigador.config import Config
from investigador.prova import criar_rotas


def criar_app(config: Config) -> FastAPI:
    app = FastAPI(title="Metric Investigator")

    @app.get("/api/saude")
    async def saude() -> dict[str, str]:
        return {"status": "ok"}

    if config.prova_ativa:
        app.include_router(criar_rotas(config))
    return app


app = criar_app(Config.do_ambiente())
