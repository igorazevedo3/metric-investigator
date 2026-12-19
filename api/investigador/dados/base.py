"""Lê e valida a pasta de um cenário: dados.csv, config.yaml e eventos.csv."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml
from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

HISTORICO_MINIMO_DIAS = 56
COLUNAS_EVENTOS = ["data", "tipo", "descricao", "dimensao", "valor"]


class ErroDeDados(ValueError):
    """Reúne todos os problemas encontrados, para a pessoa corrigir de uma vez."""

    def __init__(self, problemas: list[str]) -> None:
        self.problemas = problemas
        super().__init__("\n".join(f"- {p}" for p in problemas))


class Metrica(BaseModel):
    model_config = ConfigDict(extra="forbid")

    numerador: str
    denominador: str
    inverter: bool = False


class ConfigCenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nome: str
    coluna_data: str = "data"
    dimensoes: list[str]
    funil: list[str]
    metricas: dict[str, Metrica]

    @model_validator(mode="after")
    def _coerente(self) -> ConfigCenario:
        if len(self.funil) < 2:
            raise ValueError("o funil precisa de pelo menos 2 etapas")
        for nome, metrica in self.metricas.items():
            for coluna in (metrica.numerador, metrica.denominador):
                if coluna not in self.funil:
                    raise ValueError(f"a métrica '{nome}' usa '{coluna}', que não está no funil")
        return self


@dataclass(frozen=True)
class Base:
    config: ConfigCenario
    tabela: pd.DataFrame  # a coluna de data sempre se chama "data", como datetime
    eventos: pd.DataFrame

    @property
    def primeiro_dia(self) -> date:
        dia: date = pd.Timestamp(self.tabela["data"].min()).date()
        return dia

    @property
    def ultimo_dia(self) -> date:
        dia: date = pd.Timestamp(self.tabela["data"].max()).date()
        return dia


def _ler_config(pasta: Path) -> ConfigCenario:
    caminho = pasta / "config.yaml"
    if not caminho.exists():
        raise ErroDeDados([f"config.yaml não encontrado em {pasta}."])
    try:
        return ConfigCenario.model_validate(yaml.safe_load(caminho.read_text(encoding="utf-8")))
    except yaml.YAMLError as erro:
        raise ErroDeDados([f"config.yaml não é um YAML válido: {erro}"]) from erro
    except ValidationError as erro:
        raise ErroDeDados(
            [
                f"config.yaml, {'.'.join(map(str, e['loc'])) or 'arquivo'}: {e['msg']}"
                for e in erro.errors()
            ]
        ) from erro


def _ler_csv(caminho: Path, texto: list[str]) -> pd.DataFrame:
    """Planilhas do Excel e do Numbers às vezes são salvas com extensão .csv sem serem CSV."""
    try:
        if caminho.read_bytes()[:2] == b"PK":
            raise ValueError("pacote de planilha")
        tabela = pd.read_csv(caminho, dtype={c: str for c in texto}, keep_default_na=False)
    except ValueError as erro:  # inclui UnicodeDecodeError e ParserError
        raise ErroDeDados(
            [
                f"{caminho.name} não é um CSV válido. Se veio do Excel ou do Numbers, "
                "não use Salvar: Exporte como CSV (UTF-8)."
            ]
        ) from erro
    if len(tabela.columns) == 1 and ";" in str(tabela.columns[0]):
        raise ErroDeDados([f"{caminho.name} usa ponto e vírgula. Exporte separando por vírgula."])
    return tabela


def _ler_datas(coluna: pd.Series, arquivo: str, problemas: list[str]) -> pd.Series:
    datas = pd.to_datetime(coluna, format="%Y-%m-%d", errors="coerce")
    for indice in coluna.index[datas.isna()][:3]:
        problemas.append(
            f"{arquivo}, linha {indice + 2}: data inválida '{coluna[indice]}'. Use AAAA-MM-DD."
        )
    return datas


def _checar_contagens(tabela: pd.DataFrame, funil: list[str], problemas: list[str]) -> bool:
    inicio = len(problemas)
    for coluna in funil:
        numeros = pd.to_numeric(tabela[coluna], errors="coerce")
        if numeros.isna().any():
            linha = numeros.index[numeros.isna()][0] + 2
            problemas.append(f"dados.csv, linha {linha}: '{coluna}' não é um número.")
        elif (numeros < 0).any():
            linha = numeros.index[numeros < 0][0] + 2
            problemas.append(f"dados.csv, linha {linha}: '{coluna}' tem contagem negativa.")
        tabela[coluna] = numeros
    if len(problemas) > inicio:
        return False
    for anterior, etapa in zip(funil, funil[1:], strict=False):
        maior = tabela[etapa] > tabela[anterior]
        if maior.any():
            problemas.append(
                f"dados.csv, linha {maior.index[maior][0] + 2}: '{etapa}' é maior que "
                f"'{anterior}'. Confira a ordem do funil no config.yaml."
            )
    return len(problemas) == inicio


def _checar_calendario(tabela: pd.DataFrame, config: ConfigCenario, problemas: list[str]) -> None:
    dias = pd.DatetimeIndex(tabela["data"].unique()).sort_values()
    total = (dias[-1] - dias[0]).days + 1
    if total < HISTORICO_MINIMO_DIAS:
        problemas.append(
            f"dados.csv cobre {total} dias. São necessários pelo menos {HISTORICO_MINIMO_DIAS} "
            "dias para comparar a mudança com a variação normal."
        )
    faltando = pd.date_range(dias[0], dias[-1]).difference(dias)
    if len(faltando):
        exemplo = ", ".join(d.date().isoformat() for d in faltando[:3])
        problemas.append(f"dados.csv não tem dados em {len(faltando)} dia(s): {exemplo}.")
    repetidas = tabela.duplicated(["data", *config.dimensoes])
    if repetidas.any():
        problemas.append(
            f"dados.csv, linha {tabela.index[repetidas][0] + 2}: combinação de data e dimensões "
            "repetida. Some as linhas iguais em uma só."
        )


def carregar(pasta: Path) -> Base:
    config = _ler_config(pasta)
    caminho = pasta / "dados.csv"
    if not caminho.exists():
        raise ErroDeDados([f"dados.csv não encontrado em {pasta}."])
    tabela = _ler_csv(caminho, config.dimensoes)
    if tabela.empty:
        raise ErroDeDados(["dados.csv está vazio."])

    esperadas = [config.coluna_data, *config.dimensoes, *config.funil]
    ausentes = [c for c in esperadas if c not in tabela.columns]
    if ausentes:
        raise ErroDeDados(
            [
                f"dados.csv não tem a coluna '{c}', citada no config.yaml. "
                f"Colunas encontradas: {', '.join(tabela.columns)}."
                for c in ausentes
            ]
        )

    problemas: list[str] = []
    tabela = tabela[esperadas].rename(columns={config.coluna_data: "data"})
    tabela["data"] = _ler_datas(tabela["data"].astype(str), "dados.csv", problemas)
    datas_ok = not problemas
    _checar_contagens(tabela, config.funil, problemas)
    if datas_ok:
        _checar_calendario(tabela, config, problemas)

    eventos = pd.DataFrame(columns=COLUNAS_EVENTOS)
    if (pasta / "eventos.csv").exists():
        eventos = _ler_csv(pasta / "eventos.csv", COLUNAS_EVENTOS)
        faltam = [c for c in COLUNAS_EVENTOS if c not in eventos.columns]
        if faltam:
            problemas.append(f"eventos.csv não tem a(s) coluna(s): {', '.join(faltam)}.")
        else:
            eventos["data"] = _ler_datas(eventos["data"], "eventos.csv", problemas)
    if problemas:
        raise ErroDeDados(problemas)
    return Base(config=config, tabela=tabela, eventos=eventos)


def validar(pasta: Path) -> list[str]:
    try:
        carregar(pasta)
    except ErroDeDados as erro:
        return erro.problemas
    return []


def intervalo(inicio: date, dias: int) -> list[date]:
    return [inicio + timedelta(days=i) for i in range(dias)]
