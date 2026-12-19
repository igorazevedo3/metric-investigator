"""Estado do grafo. Tudo aqui precisa sobreviver à pausa, então é serializável."""

from __future__ import annotations

from operator import add
from typing import Annotated, ClassVar, Literal, TypedDict

from pydantic import BaseModel, Field

from investigador.contratos import (
    Causa,
    Contrato,
    Desfecho,
    Evidencia,
    Hipotese,
    Periodo,
    Segmento,
)

Idioma = Literal["pt", "en"]
MotivoAvaliacao = Literal[
    "sustentada",
    "peso_baixo",
    "nao_concentrada",
    "data_incompativel",
    "ja_explicada",
    "repetida",
    "nao_testavel",
]


class Uso(Contrato):
    chamadas: int = 0
    tokens_entrada: int = 0
    tokens_cache: int = 0
    tokens_saida: int = 0
    custo_usd: float = 0.0

    def __add__(self, outro: Uso) -> Uso:
        return Uso(**{c: getattr(self, c) + getattr(outro, c) for c in Uso.model_fields})


class Teste(Contrato):
    """O que a investigação de uma hipótese concluiu que deve ser medido."""

    __test__: ClassVar[bool] = False  # o pytest confundiria com uma classe de teste

    hipotese_id: str
    segmento: Segmento | None
    evidencias: list[str]
    outro_suspeito: Segmento | None = None  # achado durante o teste, vira hipótese própria


class Avaliacao(Contrato):
    hipotese_id: str
    status: Literal["sustentada", "descartada", "insuficiente"]
    motivo: MotivoAvaliacao
    segmento: Segmento | None = None
    etapa_funil: str | None = None
    peso_pct: float | None = None
    evidencias: list[str] = Field(default_factory=list)


class TextoCausa(BaseModel):
    hipotese_id: str = Field(description="Código da causa, copiado da entrada, como H1")
    explicacao: str


class Rascunho(BaseModel):
    """Texto do LLM. Números só entram como referência a evidência: {{E1.variacao_pct}}."""

    titulo: str
    resumo: str
    causas: list[TextoCausa]
    proximos_passos: list[str]


class Relatorio(Contrato):
    desfecho: Desfecho
    titulo: str
    resumo: str
    causas: list[Causa] = Field(default_factory=list)
    explicacoes: dict[str, str] = Field(default_factory=dict)
    avaliacoes: list[Avaliacao] = Field(default_factory=list)
    proximos_passos: list[str] = Field(default_factory=list)
    referencias: list[str] = Field(default_factory=list)


def _ultimo[T](_: T, novo: T) -> T:
    """Dois testes em paralelo podem falhar juntos e escrever no mesmo campo."""
    return novo


class Estado(TypedDict, total=False):
    pergunta: str
    idioma: Idioma
    metrica: str
    base: Periodo
    atual: Periodo
    evidencias: Annotated[list[Evidencia], add]
    hipoteses: Annotated[list[Hipotese], add]
    em_teste: list[str]
    testes: Annotated[list[Teste], add]
    avaliacoes: list[Avaliacao]
    causas: list[Causa]
    explicado_pct: float
    rodada: int
    correcoes: int
    reprovacao: str | None
    rascunho: Rascunho
    relatorio: Relatorio
    desfecho: Annotated[Desfecho, _ultimo]
    motivo: Annotated[str, _ultimo]
    uso: Annotated[Uso, Uso.__add__]
