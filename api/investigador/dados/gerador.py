"""Gera cenários com causa plantada. O gabarito vive aqui e nunca vai para a pasta do cenário.

Para regravar os cenários versionados: `python -m investigador.dados.gerador`.
"""

from __future__ import annotations

from datetime import date
from itertools import product
from math import prod
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
import yaml
from pydantic import BaseModel, ConfigDict

from investigador.contratos import Desfecho
from investigador.dados.base import COLUNAS_EVENTOS, intervalo

DIMENSOES: dict[str, dict[str, float]] = {  # participação de cada valor nas sessões
    "dispositivo": {"mobile": 0.62, "desktop": 0.33, "tablet": 0.05},
    "canal": {"busca_paga": 0.30, "organico": 0.34, "social": 0.22, "email": 0.14},
    "regiao": {
        "sudeste": 0.44,
        "sul": 0.17,
        "nordeste": 0.23,
        "centro_oeste": 0.09,
        "norte": 0.07,
    },
    "tipo_cliente": {"novo": 0.64, "recorrente": 0.36},
}
FUNIL = ["sessoes", "produto", "carrinho", "checkout", "pedidos"]
TAXAS = {"produto": 0.60, "carrinho": 0.26, "checkout": 0.56, "pedidos": 0.62}
# Diferenças normais entre segmentos, aplicadas à taxa de carrinho.
AJUSTES = {"mobile": 0.90, "desktop": 1.18, "social": 0.80, "email": 1.25, "recorrente": 1.30}
DIA_DA_SEMANA = [1.04, 1.02, 1.0, 0.99, 1.0, 0.95, 0.98]


class Efeito(BaseModel):
    """O que foi plantado: multiplica uma taxa ou o tráfego de um segmento."""

    model_config = ConfigDict(frozen=True)

    filtro: dict[str, str]  # vazio atinge todo mundo
    etapa: str  # etapa do funil, ou "sessoes" para mudança de mix
    fator: float
    inicio: date
    dias_ate_pleno: int = 0  # 0 é súbito; acima disso, cresce dia a dia


class Evento(BaseModel):
    model_config = ConfigDict(frozen=True)

    data: date
    tipo: str
    descricao: str
    dimensao: str = ""
    valor: str = ""


class Cenario(BaseModel):
    model_config = ConfigDict(frozen=True)

    nome: str
    titulo: str
    semente: int
    desfecho: Desfecho
    efeitos: list[Efeito]
    eventos: list[Evento]
    tipo: Literal["uma_causa", "duas_causas", "pista_falsa", "inconclusivo", "sem_variacao"]
    inicio: date = date(2026, 10, 1)
    dias: int = 70
    sessoes_por_dia: int = 60_000


def _intensidade(efeito: Efeito, dia: date) -> float:
    passados = (dia - efeito.inicio).days
    if passados < 0:
        return 1.0
    parcela = 1.0 if not efeito.dias_ate_pleno else min(1.0, (passados + 1) / efeito.dias_ate_pleno)
    return 1 + (efeito.fator - 1) * parcela


def gerar(cenario: Cenario) -> pd.DataFrame:
    sorteio = np.random.default_rng(cenario.semente)
    combinacoes = [
        dict(zip(DIMENSOES, valores, strict=True)) for valores in product(*DIMENSOES.values())
    ]
    linhas = []
    for dia in intervalo(cenario.inicio, cenario.dias):
        for combo in combinacoes:
            ajustes = dict.fromkeys(FUNIL, 1.0)
            ajustes["carrinho"] = prod(AJUSTES.get(v, 1.0) for v in combo.values())
            for efeito in cenario.efeitos:
                if all(combo[d] == v for d, v in efeito.filtro.items()):
                    ajustes[efeito.etapa] *= _intensidade(efeito, dia)
            participacao = prod(DIMENSOES[d][v] for d, v in combo.items())
            esperadas = cenario.sessoes_por_dia * participacao * DIA_DA_SEMANA[dia.weekday()]
            contagem = int(sorteio.poisson(esperadas * ajustes["sessoes"]))
            linha: dict[str, str | int] = {"data": dia.isoformat(), **combo, "sessoes": contagem}
            for etapa, taxa in TAXAS.items():
                contagem = int(sorteio.binomial(contagem, min(0.98, taxa * ajustes[etapa])))
                linha[etapa] = contagem
            linhas.append(linha)
    return pd.DataFrame(linhas)


def gravar(cenario: Cenario, pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    gerar(cenario).to_csv(pasta / "dados.csv", index=False, lineterminator="\n")
    eventos = sorted(cenario.eventos, key=lambda e: (e.data, e.descricao))
    pd.DataFrame([e.model_dump() for e in eventos], columns=COLUNAS_EVENTOS).to_csv(
        pasta / "eventos.csv", index=False, lineterminator="\n"
    )
    config = {
        "nome": cenario.titulo,
        "coluna_data": "data",
        "dimensoes": list(DIMENSOES),
        "funil": FUNIL,
        "metricas": {
            "conversao": {"numerador": "pedidos", "denominador": "sessoes"},
            "abandono_checkout": {
                "numerador": "pedidos",
                "denominador": "checkout",
                "inverter": True,
            },
        },
    }
    texto = yaml.safe_dump(config, allow_unicode=True, sort_keys=False)
    (pasta / "config.yaml").write_text(texto, encoding="utf-8")


VIRADA = date(2026, 12, 3)
CENARIOS: dict[str, Cenario] = {
    c.nome: c
    for c in [
        Cenario(
            nome="checkout-mobile",
            titulo="Loja Aurora: queda no checkout",
            semente=11,
            tipo="uma_causa",
            desfecho="causa_encontrada",
            efeitos=[
                Efeito(filtro={"dispositivo": "mobile"}, etapa="pedidos", fator=0.68, inicio=VIRADA)
            ],
            eventos=[
                Evento(
                    data=VIRADA,
                    tipo="deploy",
                    descricao="Nova tela de pagamento no site mobile",
                    dimensao="dispositivo",
                    valor="mobile",
                ),
                Evento(
                    data=date(2026, 12, 4),
                    tipo="campanha",
                    descricao="Nova campanha de e-mail para clientes recorrentes",
                    dimensao="canal",
                    valor="email",
                ),
                Evento(
                    data=date(2026, 11, 10),
                    tipo="preco",
                    descricao="Reajuste de preços no catálogo",
                ),
            ],
        ),
        Cenario(
            nome="duas-causas",
            titulo="Loja Aurora: frete e tráfego social",
            semente=23,
            tipo="duas_causas",
            desfecho="causa_encontrada",
            efeitos=[
                Efeito(filtro={"regiao": "nordeste"}, etapa="checkout", fator=0.45, inicio=VIRADA),
                Efeito(filtro={"canal": "social"}, etapa="carrinho", fator=0.60, inicio=VIRADA),
            ],
            eventos=[
                Evento(
                    data=VIRADA,
                    tipo="frete",
                    descricao="Nova tabela de frete para o Nordeste",
                    dimensao="regiao",
                    valor="nordeste",
                ),
                Evento(
                    data=date(2026, 12, 2),
                    tipo="campanha",
                    descricao="Campanha de alcance amplo em redes sociais",
                    dimensao="canal",
                    valor="social",
                ),
            ],
        ),
        Cenario(
            nome="queda-geral",
            titulo="Loja Aurora: queda sem origem clara",
            semente=37,
            tipo="inconclusivo",
            desfecho="inconclusivo",
            efeitos=[
                Efeito(filtro={}, etapa=etapa, fator=0.95, inicio=VIRADA, dias_ate_pleno=7)
                for etapa in TAXAS
            ],
            eventos=[
                Evento(
                    data=date(2026, 12, 5),
                    tipo="deploy",
                    descricao="Ajuste de layout no rodapé do site",
                )
            ],
        ),
    ]
}

if __name__ == "__main__":
    raiz = Path(__file__).resolve().parents[2] / "cenarios"
    for nome, cenario in CENARIOS.items():
        gravar(cenario, raiz / nome)
        print("gravado:", raiz / nome)
