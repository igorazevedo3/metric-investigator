"""Monta a aplicação FastAPI."""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from investigador.agente.modelo import Modelo, ModeloLangChain
from investigador.config import Config
from investigador.limites import Limites
from investigador.rotas import ERROS, criar_rotas

logger = logging.getLogger(__name__)


def _criar_modelo(chave: str | None) -> Modelo:
    """Sem chave do visitante, vale a do ambiente."""
    return ModeloLangChain(chave=chave)


def criar_app(
    config: Config,
    criar_modelo: Callable[[str | None], Modelo] = _criar_modelo,
    limites: Limites | None = None,
) -> FastAPI:
    app = FastAPI(title="Metric Investigator")

    @app.get("/api/saude")
    async def saude() -> dict[str, str]:
        return {"status": "ok"}

    @app.exception_handler(Exception)
    async def inesperado(request: Request, erro: Exception) -> JSONResponse:
        """Banco fora do ar ou configuração errada: o motivo fica no log, não na resposta."""
        logger.error("falha em %s", request.url.path, exc_info=erro)
        _, pt, en = ERROS["falha"]
        detalhe = {"codigo": "falha", "mensagem": {"pt": pt, "en": en}}
        return JSONResponse({"detail": detalhe}, status_code=500)

    app.include_router(criar_rotas(config, criar_modelo, limites))
    return app


app = criar_app(Config.do_ambiente())
