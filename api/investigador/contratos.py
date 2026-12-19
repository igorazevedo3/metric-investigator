"""Contratos congelados na onda 2. Mudança exige registro em docs/decisoes.md.

Convenção dos valores de evidência, para ninguém confundir 0,18 com 18%:
`_pct` já está em porcentagem, `_pp` em pontos percentuais, datas em ISO 8601.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, model_validator

Valor = float | int | str
Desfecho = Literal[
    "causa_encontrada", "inconclusivo", "sem_variacao", "fora_do_escopo", "cancelada", "erro"
]
TipoEvento = Literal["etapa", "hipoteses", "evidencia", "relatorio", "custo", "erro"]


class Contrato(BaseModel):
    model_config = ConfigDict(frozen=True)


class Evidencia(Contrato):
    id: str
    ferramenta: str
    parametros: dict[str, str | list[str]]
    valores: dict[str, Valor]


class Hipotese(Contrato):
    id: str
    descricao: str
    dimensao: str | None
    segmento: str | None
    etapa_funil: str | None
    origem: Literal["agente", "pessoa", "segunda_rodada", "descoberta"]


class Causa(Contrato):
    hipotese_id: str
    papel: Literal["principal", "contribuinte"]
    peso: float
    evidencias: list[str]


class Segmento(Contrato):
    dimensao: str
    valor: str

    def __str__(self) -> str:
        return f"{self.dimensao}={self.valor}"


class Periodo(Contrato):
    """Intervalo de dias, com as duas pontas incluídas."""

    inicio: date
    fim: date

    @model_validator(mode="after")
    def _em_ordem(self) -> Self:
        if self.fim < self.inicio:
            raise ValueError("o fim do período é anterior ao início")
        return self

    @property
    def dias(self) -> int:
        return (self.fim - self.inicio).days + 1

    def deslocar(self, dias: int) -> Periodo:
        passo = timedelta(days=dias)
        return Periodo(inicio=self.inicio + passo, fim=self.fim + passo)

    def __str__(self) -> str:
        return f"{self.inicio}..{self.fim}"
