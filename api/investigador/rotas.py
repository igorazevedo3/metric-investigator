"""API da investigação: inicia, pausa para a pessoa decidir e transmite até o relatório."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator, Callable
from contextlib import nullcontext
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, NoReturn
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain_core.runnables import RunnableConfig
from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import tracing_context
from pydantic import BaseModel, StringConstraints

from investigador.agente.cli import PERGUNTAS
from investigador.agente.estado import Idioma
from investigador.agente.grafo import Decisao, montar_grafo, retomar
from investigador.agente.modelo import Modelo
from investigador.agente.prompts import VERSAO
from investigador.agente.regras import Regras
from investigador.armazenamento import abrir_checkpointer
from investigador.config import Config
from investigador.dados.base import Base, carregar
from investigador.identidade import gravar_cookie, hash_do_ip, ler_visitante, novo_visitante
from investigador.limites import PROPRIA, Limites, Recusa, abrir_registro

logger = logging.getLogger(__name__)

# A chave vem no cabeçalho, e não no corpo: um erro de validação devolveria o corpo na resposta.
CABECALHO_DA_CHAVE = "x-openai-key"
FORMATO_DA_CHAVE = re.compile(r"sk-[A-Za-z0-9_-]{16,300}")

ERROS: dict[str, tuple[int, str, str]] = {
    "ja_usou": (
        429,
        "Você já usou sua investigação ao vivo. Uma nova fica disponível em até 24 horas. "
        "Para continuar agora, use a sua chave da OpenAI.",
        "You have already used your live investigation. A new one becomes available within "
        "24 hours. To continue now, use your own OpenAI key.",
    ),
    "muitas_tentativas": (
        429,
        "Você atingiu o limite de perguntas fora do escopo. Tente de novo em até 24 horas "
        "ou use a sua chave da OpenAI.",
        "You have reached the limit of out-of-scope questions. Try again within 24 hours "
        "or use your own OpenAI key.",
    ),
    "teto_diario": (
        429,
        "A demo atingiu o limite de investigações ao vivo de hoje. "
        "Para continuar agora, use a sua chave da OpenAI.",
        "The demo has reached today's limit of live investigations. "
        "To continue now, use your own OpenAI key.",
    ),
    "muitas_proprias": (
        429,
        "O limite de investigações com chave própria foi atingido. Tente de novo em até 24 horas "
        "ou rode o projeto na sua máquina, sem limite.",
        "The limit of investigations with your own key has been reached. Try again within "
        "24 hours, or run the project on your machine, with no limit.",
    ),
    "chave_invalida": (
        422,
        "Isso não parece uma chave da OpenAI. Ela começa com sk- e não tem espaços.",
        "This does not look like an OpenAI key. It starts with sk- and has no spaces.",
    ),
    "chave_recusada": (
        401,
        "A OpenAI recusou a chave. Confira se ela foi copiada inteira e se ainda vale.",
        "OpenAI rejected the key. Check that you copied all of it and that it is still valid.",
    ),
    "chave_sem_credito": (
        402,
        "A OpenAI não aceitou a chamada. A conta pode estar sem crédito, ou a chave chegou ao "
        "limite de gasto ou de uso.",
        "OpenAI did not accept the call. The account may be out of credit, or the key has "
        "reached its spend or usage limit.",
    ),
    "chave_sem_acesso": (
        403,
        "A sua chave não tem permissão para usar o modelo desta demo. Confira as permissões dela "
        "na OpenAI.",
        "Your key does not have permission to use this demo's model. Check its permissions "
        "at OpenAI.",
    ),
    "precisa_da_chave": (
        422,
        "Esta investigação começou com a sua chave. Informe a chave de novo para continuar.",
        "This investigation started with your key. Enter the key again to continue.",
    ),
    "ao_vivo_indisponivel": (
        503,
        "A investigação ao vivo não está disponível agora. Veja os exemplos gravados.",
        "Live investigation is not available right now. See the recorded examples.",
    ),
    "cenario_desconhecido": (404, "Esse cenário não existe.", "That scenario does not exist."),
    "nao_encontrada": (
        404,
        "Investigação não encontrada. Ela pode ter expirado.",
        "Investigation not found. It may have expired.",
    ),
    "ja_decidida": (
        409,
        "Essa investigação já recebeu uma decisão.",
        "This investigation has already received a decision.",
    ),
    "nao_aguarda_decisao": (
        409,
        "Essa investigação não está esperando uma decisão.",
        "This investigation is not waiting for a decision.",
    ),
    "sem_hipoteses": (
        422,
        "Mantenha pelo menos uma hipótese, ou cancele.",
        "Keep at least one hypothesis, or cancel.",
    ),
    "falha": (
        500,
        "A investigação falhou por um problema nosso.",
        "The investigation failed because of a problem on our side.",
    ),
}


class Pedido(BaseModel):
    cenario: Annotated[str, StringConstraints(max_length=100)]
    pergunta: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
    idioma: Idioma = "pt"


def _erro(codigo: str) -> dict[str, Any]:
    _, pt, en = ERROS[codigo]
    return {"codigo": codigo, "mensagem": {"pt": pt, "en": en}}


def _recusar(codigo: str) -> NoReturn:
    raise HTTPException(ERROS[codigo][0], _erro(codigo))


def _sse(tipo: str, dados: dict[str, Any]) -> str:
    return f"event: {tipo}\ndata: {json.dumps(dados, ensure_ascii=False)}\n\n"


def _ler_chave(request: Request) -> str | None:
    """A chave do visitante vale só para esta requisição. Não vai para o banco nem para o log."""
    chave = request.headers.get(CABECALHO_DA_CHAVE, "").strip()
    if not chave:
        return None
    if not FORMATO_DA_CHAVE.fullmatch(chave):
        _recusar("chave_invalida")
    return chave


@lru_cache(maxsize=8)
def _carregar(pasta: Path) -> Base:
    return carregar(pasta)


def criar_rotas(
    config: Config, criar_modelo: Callable[[str | None], Modelo], limites: Limites | None = None
) -> APIRouter:
    rotas = APIRouter(prefix="/api")

    def cenarios() -> dict[str, Path]:
        # O nome vindo de fora só é comparado com esta lista, nunca vira caminho.
        pastas = sorted(p for p in config.cenarios.iterdir() if (p / "config.yaml").is_file())
        return {p.name: p for p in pastas}

    async def transmitir(
        ident: str,
        cenario: str,
        idioma: Idioma,
        entrada: Any,
        usadas: int,
        nova: bool,
        modelo_da_vez: Callable[[], Modelo],
        propria: bool,
    ) -> AsyncIterator[str]:
        a_confirmar = nova
        falha_da_chave: str | None = None
        try:
            yield _sse("etapa", {"nome": "inicio", "id": ident})
            modelo = modelo_da_vez()
            alvo: RunnableConfig = {
                "configurable": {"thread_id": ident},
                "run_name": "investigacao",
                "metadata": {
                    "cenario": cenario,
                    "idioma": idioma,
                    "modelo": getattr(modelo, "nome", "simulado"),
                    "versao_prompt": VERSAO,
                },
            }
            # O LangSmith é da demo. Quem usa a própria chave não deixa rastro nele.
            rastro = tracing_context(enabled=False) if propria else nullcontext()
            with rastro:
                async with abrir_checkpointer(config) as salvador:
                    dados = _carregar(cenarios()[cenario])
                    grafo = montar_grafo(dados, modelo, Regras(), salvador, usadas)
                    async for evento in grafo.astream(entrada, alvo, stream_mode="custom"):
                        if evento["tipo"] == "erro":
                            # Detalhe técnico: fica no log, e o relatório diz que parou.
                            falha_da_chave = evento["dados"].get("codigo") or falha_da_chave
                            continue
                        if evento["tipo"] == "relatorio" and falha_da_chave:
                            # Quem pode resolver é a pessoa: ela precisa saber o que houve.
                            yield _sse("erro", _erro(falha_da_chave))
                            continue
                        if evento["tipo"] == "hipoteses" and a_confirmar:
                            # Antes de mostrar: fechar a página depois não devolve a execução.
                            async with abrir_registro(config, limites) as registro:
                                await registro.confirmar(ident)
                            a_confirmar = False
                        yield _sse(evento["tipo"], evento["dados"])
                    if (await grafo.aget_state(alvo)).next:
                        yield _sse("etapa", {"nome": "aguardar_aprovacao"})
            if a_confirmar:
                await devolver(ident)
        except Exception:
            logger.exception("falha na investigação %s", ident)
            if a_confirmar:
                await devolver(ident)
            yield _sse("erro", _erro("falha"))
        finally:
            # Sem esperar, a função pode congelar antes de enviar o trace.
            await asyncio.to_thread(wait_for_all_tracers)

    async def devolver(ident: str) -> None:
        try:
            async with abrir_registro(config, limites) as registro:
                await registro.devolver(ident)
        except Exception:  # a reserva vence sozinha em minutos
            logger.exception("falha ao devolver a reserva %s", ident)

    async def limpar() -> None:
        """Apaga o que venceu. Roda a cada início e nos horários agendados no vercel.json."""
        async with abrir_registro(config, limites) as registro:
            vencidas = await registro.vencidas()
            if not vencidas:
                return
            async with abrir_checkpointer(config) as salvador:
                for ident in vencidas:
                    await salvador.adelete_thread(ident)
                    await registro.apagar(ident)

    def resposta(fluxo: AsyncIterator[str]) -> StreamingResponse:
        return StreamingResponse(
            fluxo,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
        )

    async def ler(ident: UUID, request: Request) -> tuple[dict[str, Any], Any]:
        """Responde 404 tanto para o que não existe quanto para o que é de outra pessoa."""
        visitante = ler_visitante(config, request)
        if visitante is None:
            _recusar("nao_encontrada")
        async with abrir_registro(config, limites) as registro:
            linha = await registro.buscar(str(ident), visitante)
        if linha is None or linha["cenario"] not in cenarios():
            _recusar("nao_encontrada")
        alvo: RunnableConfig = {"configurable": {"thread_id": str(ident)}}
        async with abrir_checkpointer(config) as salvador:
            dados = _carregar(cenarios()[linha["cenario"]])
            grafo = montar_grafo(dados, _SemModelo(), Regras(), salvador)
            return linha, await grafo.aget_state(alvo)

    @rotas.get("/manutencao")
    async def manutencao() -> dict[str, str]:
        """Aberta de propósito: só apaga o que já venceu, o mesmo que cada início faz."""
        await limpar()
        return {"status": "ok"}

    @rotas.get("/cenarios")
    async def listar() -> dict[str, Any]:
        return {
            "ao_vivo": config.ao_vivo,
            "cenarios": [
                {
                    "id": nome,
                    "nome": _carregar(pasta).config.nome,
                    "metricas": list(_carregar(pasta).config.metricas),
                    "perguntas": PERGUNTAS,
                }
                for nome, pasta in cenarios().items()
            ],
        }

    @rotas.post("/investigacoes")
    async def iniciar(pedido: Pedido, request: Request) -> StreamingResponse:
        chave = _ler_chave(request)
        if not config.ao_vivo and chave is None:
            _recusar("ao_vivo_indisponivel")
        if pedido.cenario not in cenarios():
            _recusar("cenario_desconhecido")
        visitante = ler_visitante(config, request) or novo_visitante()
        ip_hash = hash_do_ip(config, request)
        await limpar()
        async with abrir_registro(config, limites) as registro:
            try:
                ident = await registro.reservar(
                    visitante,
                    ip_hash,
                    pedido.cenario,
                    limitar=config.limites_ativos,
                    propria=chave is not None,
                )
            except Recusa as recusa:
                _recusar(recusa.codigo)
        entrada = {"pergunta": pedido.pergunta, "idioma": pedido.idioma}
        saida = resposta(
            transmitir(
                ident,
                pedido.cenario,
                pedido.idioma,
                entrada,
                0,
                True,
                lambda: criar_modelo(chave),
                chave is not None,
            )
        )
        gravar_cookie(config, saida, visitante)
        return saida

    @rotas.get("/investigacoes/{ident}")
    async def retomar_tela(ident: UUID, request: Request) -> dict[str, Any]:
        linha, estado = await ler(ident, request)
        valores = estado.values
        relatorio = valores.get("relatorio")
        if relatorio:
            situacao = "concluida"
        elif _aguarda(estado) and linha["decidida_em"] is None:
            situacao = "aguardando"
        else:
            situacao = "executando"
        return {
            "id": str(ident),
            "cenario": linha["cenario"],
            "situacao": situacao,
            "pergunta": valores.get("pergunta"),
            "idioma": valores.get("idioma"),
            "hipoteses": valores.get("hipoteses", []),
            "evidencias": valores.get("evidencias", []),
            "relatorio": relatorio,
            "uso": valores.get("uso"),
            "chave_propria": linha["situacao"] == PROPRIA,
        }

    @rotas.post("/investigacoes/{ident}/decisao")
    async def decidir(ident: UUID, decisao: Decisao, request: Request) -> StreamingResponse:
        if decisao.acao == "aprovar" and not decisao.hipoteses:
            _recusar("sem_hipoteses")
        linha, estado = await ler(ident, request)
        # Quem começou com a própria chave termina com ela. A da demo nunca entra no lugar.
        propria = linha["situacao"] == PROPRIA
        chave = _ler_chave(request) if propria else None
        if not propria and not config.ao_vivo:
            _recusar("ao_vivo_indisponivel")
        if linha["decidida_em"] is not None:
            _recusar("ja_decidida")
        if not _aguarda(estado):
            _recusar("nao_aguarda_decisao")
        cancelar = decisao.acao == "cancelar"  # não chama o LLM, então não precisa de chave
        if propria and chave is None and not cancelar:
            _recusar("precisa_da_chave")
        async with abrir_registro(config, limites) as registro:
            if not await registro.decidir(str(ident)):
                _recusar("ja_decidida")
        valores = estado.values
        return resposta(
            transmitir(
                str(ident),
                linha["cenario"],
                valores["idioma"],
                retomar(decisao),
                valores["uso"].chamadas,
                False,
                _SemModelo if cancelar else lambda: criar_modelo(chave),
                propria,
            )
        )

    return rotas


def _aguarda(estado: Any) -> bool:
    return any(tarefa.interrupts for tarefa in estado.tasks)


class _SemModelo:
    """Ler uma investigação salva não chama o LLM, então não precisa de chave."""

    async def estruturado(self, *_: Any) -> NoReturn:
        raise AssertionError("leitura não chama o LLM")

    com_ferramentas = estruturado
