"""LLM simulado: responde por roteiro, sem rede e sem custo."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel

from investigador.agente.estado import Rascunho, TextoCausa, Uso
from investigador.agente.formatos import Interpretacao, NovaHipotese, NovasHipoteses

UM = Uso(chamadas=1, tokens_entrada=100, tokens_saida=10, custo_usd=0.001)
INTERPRETACAO = Interpretacao(
    dentro_do_escopo=True,
    motivo="",
    metrica="conversao",
    base_inicio="2026-11-26",
    base_fim="2026-12-02",
    atual_inicio="2026-12-03",
    atual_fim="2026-12-09",
)


def hipoteses(*segmentos: str) -> NovasHipoteses:
    return NovasHipoteses(
        hipoteses=[
            NovaHipotese(
                descricao=f"Algo mudou em {s.split('=')[1]}",
                dimensao=s.split("=")[0],
                segmento=s.split("=")[1],
                etapa_funil="pedidos",
            )
            for s in segmentos
        ]
    )


def rascunho(*causas: str, resumo: str = "Variação de {{E1.variacao_pct}}.") -> Rascunho:
    return Rascunho(
        titulo="O checkout no celular piorou",
        resumo=resumo,
        causas=[TextoCausa(hipotese_id=c, explicacao="Causa provável.") for c in causas],
        proximos_passos=["Reverter a nova tela de pagamento."],
    )


def concluir(segmento: str = "", outro: str = "") -> AIMessage:
    dimensao, _, valor = segmento.partition("=")
    outra_dimensao, _, outro_valor = outro.partition("=")
    argumentos = {
        "resultado": "segmento_definido" if segmento else "nao_testavel",
        "dimensao": dimensao,
        "segmento": valor,
        "outra_dimensao": outra_dimensao,
        "outro_segmento": outro_valor,
    }
    return chamar("ConcluirTeste", argumentos)


def chamar(nome: str, argumentos: dict[str, Any]) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": nome, "args": argumentos, "id": f"c-{nome}"}])


class ModeloFalso:
    """`roteiro` tem uma fila de respostas por etapa. A última se repete."""

    def __init__(
        self,
        testar: Callable[[str], AIMessage] | None = None,
        **roteiro: Sequence[BaseModel | Exception],
    ) -> None:
        self.roteiro = {"interpretar": [INTERPRETACAO], **roteiro}
        self.testar = testar or (lambda _: AIMessage("sem ferramentas"))
        self.recebido: dict[str, list[str]] = defaultdict(list)

    async def estruturado[T: BaseModel](
        self, etapa: str, mensagens: Sequence[BaseMessage], formato: type[T]
    ) -> tuple[T, Uso]:
        self.recebido[etapa].append("\n".join(str(m.content) for m in mensagens))
        fila = self.roteiro[etapa]
        resposta = fila[min(len(self.recebido[etapa]), len(fila)) - 1]
        if isinstance(resposta, Exception):
            raise resposta
        assert isinstance(resposta, formato)
        return resposta, UM

    async def com_ferramentas(
        self, etapa: str, mensagens: Sequence[BaseMessage], ferramentas: Sequence[type[BaseModel]]
    ) -> tuple[AIMessage, Uso]:
        ultima = str(mensagens[-1].content)
        self.recebido[etapa].append(ultima)
        return self.testar(ultima), UM
