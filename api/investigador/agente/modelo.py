"""Único ponto de contato com o LLM: limites, custo e troca de provedor."""

from __future__ import annotations

import os
import time
from collections.abc import Sequence
from typing import Any, Literal, Protocol

import openai
from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel

from investigador.agente.estado import Uso
from investigador.agente.regras import Regras

# US$ por milhão de tokens: entrada, entrada em cache, saída.
# Fonte: developers.openai.com/api/docs/pricing, lida em 2026-12-19.
PRECOS = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
}
MODELO_PADRAO = "openai:gpt-6-luna"


class LimiteAtingido(RuntimeError):
    """A investigação passou do teto de chamadas ou de tempo."""


CodigoDaChave = Literal["chave_recusada", "chave_sem_credito", "chave_sem_acesso"]


class FalhaComChaveDoVisitante(RuntimeError):
    """A OpenAI repete parte da chave na mensagem de erro. Aqui só passa o tipo da falha."""

    def __init__(self, erro: openai.OpenAIError) -> None:
        self.codigo: CodigoDaChave | None = None
        if isinstance(erro, openai.AuthenticationError):
            self.codigo = "chave_recusada"
        elif isinstance(erro, openai.PermissionDeniedError | openai.NotFoundError):
            self.codigo = "chave_sem_acesso"
        elif isinstance(erro, openai.RateLimitError):
            self.codigo = "chave_sem_credito"
        super().__init__(type(erro).__name__)


class Modelo(Protocol):
    async def estruturado[T: BaseModel](
        self, etapa: str, mensagens: Sequence[BaseMessage], formato: type[T]
    ) -> tuple[T, Uso]: ...

    async def com_ferramentas(
        self, etapa: str, mensagens: Sequence[BaseMessage], ferramentas: Sequence[type[BaseModel]]
    ) -> tuple[AIMessage, Uso]: ...


class Orcamento:
    """Conta chamadas e tempo de um trecho da investigação, inclusive em paralelo."""

    def __init__(self, regras: Regras, ja_usadas: int = 0) -> None:
        self.restantes = regras.max_chamadas - ja_usadas
        self.fim = time.monotonic() + regras.max_segundos

    def gastar(self) -> float:
        tempo = self.fim - time.monotonic()
        if self.restantes <= 0:
            raise LimiteAtingido("limite de chamadas ao LLM")
        if tempo <= 0:
            raise LimiteAtingido("limite de tempo")
        self.restantes -= 1
        return tempo


class ModeloLangChain:
    def __init__(
        self, nome: str | None = None, esforco: str | None = None, chave: str | None = None
    ) -> None:
        self.nome = nome or os.getenv("MODELO") or MODELO_PADRAO
        self._do_visitante = chave is not None
        opcoes: dict[str, Any] = {"max_retries": 2, "timeout": 60}
        if chave is not None:
            # A chave é da OpenAI: não serve para outro provedor configurado em MODELO.
            if not self.nome.startswith("openai:"):
                self.nome = MODELO_PADRAO
            opcoes["api_key"] = chave
        if self.nome.startswith("openai:"):
            # Com raciocínio ligado, estes modelos só aceitam ferramentas pela Responses API.
            opcoes["use_responses_api"] = True
            opcoes["reasoning_effort"] = esforco or os.getenv("ESFORCO") or "low"
        self._llm = init_chat_model(self.nome, **opcoes)

    async def estruturado[T: BaseModel](
        self, etapa: str, mensagens: Sequence[BaseMessage], formato: type[T]
    ) -> tuple[T, Uso]:
        cadeia = self._llm.with_structured_output(formato, include_raw=True, strict=True)
        saida: Any = await self._chamar(cadeia, mensagens, etapa)
        if saida["parsing_error"] or saida["parsed"] is None:
            raise ValueError(f"resposta fora do formato em {etapa}") from saida["parsing_error"]
        return saida["parsed"], self._uso(saida["raw"])

    async def com_ferramentas(
        self, etapa: str, mensagens: Sequence[BaseMessage], ferramentas: Sequence[type[BaseModel]]
    ) -> tuple[AIMessage, Uso]:
        cadeia = self._llm.bind_tools(list(ferramentas))
        resposta = await self._chamar(cadeia, mensagens, etapa)
        assert isinstance(resposta, AIMessage)
        return resposta, self._uso(resposta)

    async def _chamar(self, cadeia: Any, mensagens: Sequence[BaseMessage], etapa: str) -> Any:
        try:
            return await cadeia.ainvoke(list(mensagens), {"run_name": etapa})
        except openai.OpenAIError as erro:
            if self._do_visitante:
                raise FalhaComChaveDoVisitante(erro) from None
            raise

    def _uso(self, mensagem: AIMessage) -> Uso:
        dados = mensagem.usage_metadata
        if dados is None:
            return Uso(chamadas=1)
        cache = dados.get("input_token_details", {}).get("cache_read", 0) or 0
        entrada, saida = dados["input_tokens"], dados["output_tokens"]
        precos = PRECOS.get(self.nome.split(":", 1)[-1], (0.0, 0.0, 0.0))
        custo = (entrada - cache) * precos[0] + cache * precos[1] + saida * precos[2]
        return Uso(
            chamadas=1,
            tokens_entrada=entrada,
            tokens_cache=cache,
            tokens_saida=saida,
            custo_usd=custo / 1_000_000,
        )
