"""Configuração lida do ambiente em um único lugar."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

CENARIOS = Path(__file__).resolve().parent.parent / "cenarios"


@dataclass(frozen=True)
class Config:
    database_url: str | None
    sqlite_path: Path
    schema: str = "metric_investigator"
    cenarios: Path = CENARIOS
    limites_ativos: bool = False
    segredo: str | None = None
    na_vercel: bool = False
    ao_vivo: bool = True  # falso quando não há chave do LLM: só os exemplos gravados funcionam

    @classmethod
    def do_ambiente(cls) -> Config:
        na_vercel = bool(os.getenv("VERCEL"))
        modelo = os.getenv("MODELO") or "openai:"
        return cls(
            database_url=os.getenv("DATABASE_URL") or None,
            sqlite_path=Path(os.getenv("SQLITE_PATH") or ".estado/estado.sqlite"),
            # Publicado, o limite vem ligado: esquecer a variável não pode liberar o gasto.
            limites_ativos=os.getenv("LIMITES_DEMO", "1" if na_vercel else "0") != "0",
            segredo=os.getenv("SEGREDO_DEMO") or None,
            na_vercel=na_vercel,
            ao_vivo=not modelo.startswith("openai:") or bool(os.getenv("OPENAI_API_KEY")),
        )
