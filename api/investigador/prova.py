"""Prova de risco da onda 1: transmitir, pausar e retomar. Removida na onda 5."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated, Any, TypedDict
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.runnables import RunnableConfig
from langchain_core.tracers.langchain import wait_for_all_tracers
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, StringConstraints

from investigador.armazenamento import abrir_checkpointer
from investigador.config import Config

INSTANCIA = uuid4().hex[:8]  # muda a cada processo: mostra se a retomada trocou de função


class Estado(TypedDict):
    caminho: list[str]


class Decisao(BaseModel):
    decisao: Annotated[str, StringConstraints(min_length=1, max_length=200)]


def _grafo(
    salvador: BaseCheckpointSaver[str], pausa_s: float
) -> CompiledStateGraph[Estado, None, Estado, Estado]:
    async def preparar(state: Estado) -> Estado:
        await asyncio.sleep(pausa_s)
        return {"caminho": ["preparar"]}

    async def decidir(state: Estado) -> Estado:
        return {"caminho": [*state["caminho"], interrupt("Aprova?")]}

    async def concluir(state: Estado) -> Estado:
        await asyncio.sleep(pausa_s)
        return {"caminho": [*state["caminho"], "concluir"]}

    construtor = StateGraph(Estado)
    construtor.add_node("preparar", preparar)
    construtor.add_node("decidir", decidir)
    construtor.add_node("concluir", concluir)
    construtor.add_edge(START, "preparar")
    construtor.add_edge("preparar", "decidir")
    construtor.add_edge("decidir", "concluir")
    construtor.add_edge("concluir", END)
    return construtor.compile(checkpointer=salvador)


def _sse(dados: dict[str, Any]) -> str:
    return f"event: etapa\ndata: {json.dumps(dados | {'instancia': INSTANCIA})}\n\n"


def criar_rotas(config: Config) -> APIRouter:
    rotas = APIRouter(prefix="/api/prova")

    async def transmitir(ident: str, entrada: Any) -> AsyncIterator[str]:
        alvo: RunnableConfig = {"configurable": {"thread_id": ident}, "run_name": "prova-de-risco"}
        try:
            async with abrir_checkpointer(config) as salvador:
                grafo = _grafo(salvador, config.pausa_s)
                async for parte in grafo.astream(entrada, alvo, stream_mode="updates"):
                    for etapa in parte:
                        if etapa == "__interrupt__":
                            yield _sse({"etapa": "pausa", "id": ident})
                        else:
                            yield _sse({"etapa": etapa})
                final = await grafo.aget_state(alvo)
                if not final.next:
                    yield _sse({"etapa": "fim", "resultado": " > ".join(final.values["caminho"])})
        finally:
            # Sem esperar, a função pode congelar antes de enviar o trace.
            await asyncio.to_thread(wait_for_all_tracers)

    def resposta(ident: str, entrada: Any) -> StreamingResponse:
        return StreamingResponse(
            transmitir(ident, entrada),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache, no-transform"},
        )

    @rotas.post("")
    async def iniciar() -> StreamingResponse:
        return resposta(str(uuid4()), {"caminho": []})

    @rotas.post("/{ident}/retomar")
    async def retomar(ident: UUID, corpo: Decisao) -> StreamingResponse:
        alvo: RunnableConfig = {"configurable": {"thread_id": str(ident)}}
        async with abrir_checkpointer(config) as salvador:
            estado = await _grafo(salvador, 0).aget_state(alvo)
        if not estado.values:
            raise HTTPException(404, "Execução não encontrada")
        if not estado.next:
            raise HTTPException(409, "Execução já concluída")
        return resposta(str(ident), Command(resume=corpo.decisao))

    return rotas
