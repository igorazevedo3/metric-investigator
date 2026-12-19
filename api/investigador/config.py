"""Configuração lida do ambiente em um único lugar."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    database_url: str | None
    sqlite_path: Path
    schema: str = "metric_investigator"
    prova_ativa: bool = False
    pausa_s: float = 1.0

    @classmethod
    def do_ambiente(cls, *, prova_ativa: bool | None = None, pausa_s: float = 1.0) -> Config:
        ativa = os.getenv("PROVA_DE_RISCO") == "1" if prova_ativa is None else prova_ativa
        return cls(
            database_url=os.getenv("DATABASE_URL") or None,
            sqlite_path=Path(os.getenv("SQLITE_PATH") or ".estado/estado.sqlite"),
            prova_ativa=ativa,
            pausa_s=pausa_s,
        )
