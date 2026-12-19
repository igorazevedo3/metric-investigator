"""Formatos que o LLM preenche: saídas estruturadas e chamadas de ferramenta."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Interpretacao(BaseModel):
    """Como a pergunta se traduz em uma análise."""

    # O nome antigo, "no_escopo", era lido pelo LLM como "no" em inglês e invertia a resposta.
    dentro_do_escopo: bool = Field(
        description="Verdadeiro se a pergunta busca a causa de uma mudança em uma das métricas"
    )
    motivo: str = Field(description="Se fora do escopo, por quê, em uma frase e sem números")
    metrica: str = Field(description="Nome exato de uma métrica disponível, ou vazio")
    base_inicio: str = Field(description="AAAA-MM-DD, ou vazio")
    base_fim: str
    atual_inicio: str
    atual_fim: str


class NovaHipotese(BaseModel):
    descricao: str = Field(description="Uma frase, sem nenhum número")
    dimensao: str = Field(description="Nome exato de uma dimensão")
    segmento: str = Field(description="Valor exato dessa dimensão")
    etapa_funil: str = Field(description="Etapa suspeita do funil, ou vazio")


class NovasHipoteses(BaseModel):
    hipoteses: list[NovaHipotese]


class Filtro(BaseModel):
    dimensao: str
    valor: str


class DecomporDimensao(BaseModel):
    """Mostra em quais segmentos de uma dimensão a mudança se concentra."""

    dimensao: str
    filtros: list[Filtro] = Field(default_factory=list)


class AnalisarFunil(BaseModel):
    """Mostra em qual etapa do funil a perda acontece."""

    filtros: list[Filtro] = Field(default_factory=list)


class SerieDiaria(BaseModel):
    """Mostra quando a mudança começou e se foi súbita ou gradual."""

    filtros: list[Filtro] = Field(default_factory=list)


class CompararPeriodos(BaseModel):
    """Mede quanto a métrica mudou em um recorte."""

    filtros: list[Filtro] = Field(default_factory=list)


class ListarEventos(BaseModel):
    """Lista deploys, campanhas e outros eventos próximos da mudança."""


class ConcluirTeste(BaseModel):
    """Encerra o teste. O código mede depois os segmentos informados."""

    resultado: Literal["segmento_definido", "nao_testavel"]
    dimensao: str = Field("", description="Dimensão do segmento de que a hipótese fala")
    segmento: str = Field("", description="Valor de que a hipótese fala, mesmo que não se confirme")
    outra_dimensao: str = Field("", description="Se a mudança se concentra em outro lugar, onde")
    outro_segmento: str = Field("", description="Valor dessa outra dimensão, ou vazio")


FERRAMENTAS: list[type[BaseModel]] = [
    DecomporDimensao,
    AnalisarFunil,
    SerieDiaria,
    CompararPeriodos,
    ListarEventos,
    ConcluirTeste,
]
