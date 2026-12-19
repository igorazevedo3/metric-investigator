"""Contas puras, sem estado e sem LLM."""

from __future__ import annotations

from dataclasses import dataclass
from math import log

import numpy as np


@dataclass(frozen=True)
class Parte:
    """Numerador e denominador de um grupo nos dois períodos."""

    num_base: float
    den_base: float
    num_atual: float
    den_atual: float

    @property
    def taxas(self) -> tuple[float, float]:
        # Grupo ausente em um período: repete a taxa do outro, e tudo vira efeito de mix.
        base = self.num_base / self.den_base if self.den_base else None
        atual = self.num_atual / self.den_atual if self.den_atual else None
        if base is None and atual is None:
            return 0.0, 0.0
        return (
            base if base is not None else atual or 0.0,
            atual if atual is not None else base or 0.0,
        )


@dataclass(frozen=True)
class EfeitoParte:
    taxa: float
    mix: float

    @property
    def total(self) -> float:
        return self.taxa + self.mix


def decompor(partes: dict[str, Parte], referencia: str | None = None) -> dict[str, EfeitoParte]:
    """Divide a mudança da razão total entre os grupos, em efeito taxa e efeito mix.

    Com pesos médios dos dois períodos, a soma dos efeitos é exatamente a mudança total.
    O mix é medido contra a média geral ou, se houver `referencia`, contra aquele grupo.
    """
    den_base = sum(p.den_base for p in partes.values())
    den_atual = sum(p.den_atual for p in partes.values())
    total_base = sum(p.num_base for p in partes.values()) / den_base
    total_atual = sum(p.num_atual for p in partes.values()) / den_atual
    if referencia is None:
        comparada = (total_base + total_atual) / 2
    else:
        comparada = sum(partes[referencia].taxas) / 2
    efeitos = {}
    for nome, parte in partes.items():
        peso_base, peso_atual = parte.den_base / den_base, parte.den_atual / den_atual
        taxa_base, taxa_atual = parte.taxas
        efeitos[nome] = EfeitoParte(
            taxa=(peso_base + peso_atual) / 2 * (taxa_atual - taxa_base),
            mix=(peso_atual - peso_base) * ((taxa_base + taxa_atual) / 2 - comparada),
        )
    return efeitos


def pesos_do_funil(taxas_base: list[float], taxas_atual: list[float]) -> list[float] | None:
    """Parcela de cada etapa na mudança da conversão total. Em log, as etapas se somam."""
    if min(*taxas_base, *taxas_atual) <= 0:
        return None
    logs = [log(a / b) for b, a in zip(taxas_base, taxas_atual, strict=True)]
    total = sum(logs)
    return [x / total for x in logs] if abs(total) > 1e-12 else None


@dataclass(frozen=True)
class Virada:
    indice: int
    formato: str  # subita, gradual ou sem_mudanca
    antes: float
    depois: float


def achar_virada(serie: list[float]) -> Virada:
    """Escolhe entre degrau e rampa pelo menor erro quadrático."""
    y = np.asarray(serie, dtype=float)
    n = len(y)

    def erro(modelo: np.ndarray) -> float:
        return float(((y - modelo) ** 2).sum())

    plano = erro(np.full(n, y.mean()))
    melhores: dict[str, tuple[float, int]] = {}
    for i in range(3, n - 1):
        degrau = np.where(np.arange(n) < i, y[:i].mean(), y[i:].mean())
        candidatos = {"subita": erro(degrau)}
        if n - i >= 3:
            x = np.clip(np.arange(n) - i + 1, 0, None).astype(float)
            matriz = np.column_stack([np.ones(n), x])
            coeficientes = np.linalg.lstsq(matriz, y, rcond=None)[0]
            candidatos["gradual"] = erro(matriz @ coeficientes)
        for formato, valor in candidatos.items():
            if formato not in melhores or valor < melhores[formato][0]:
                melhores[formato] = (valor, i)
    formato, (menor, indice) = min(melhores.items(), key=lambda item: item[1][0])
    if plano == 0 or menor > 0.5 * plano:  # o melhor ajuste explica menos da metade da variação
        return Virada(0, "sem_mudanca", float(y.mean()), float(y.mean()))
    return Virada(indice, formato, float(y[:indice].mean()), float(y[indice:].mean()))
