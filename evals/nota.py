"""Corrige uma resposta contra o gabarito. Só código: nenhum LLM dá nota."""

from __future__ import annotations

import re
from collections.abc import Iterable
from math import sqrt

from pydantic import BaseModel, Field

from evals.casos import Caso
from investigador.agente.estado import Estado, Uso
from investigador.agente.texto import formatar
from investigador.contratos import Desfecho, Valor


class CausaObtida(BaseModel):
    segmento: str
    etapa: str | None


class Resposta(BaseModel):
    """O mesmo formato para o agente e para a base simples."""

    desfecho: Desfecho
    causas: list[CausaObtida] = Field(default_factory=list)  # a primeira é a principal
    texto: str = ""
    numeros_ok: int = 0
    numeros_sem_origem: list[str] = Field(default_factory=list)
    uso: Uso = Field(default_factory=Uso)
    correcoes: int = 0  # relatórios que o verificador devolveu
    segundos: float = 0.0
    detalhe: str = ""


class Nota(BaseModel):
    acerto: bool
    desfecho_certo: bool
    falsa_certeza: bool
    problemas: list[str]


def corrigir(caso: Caso, resposta: Resposta) -> Nota:
    problemas = []
    if resposta.desfecho != caso.desfecho:
        problemas.append(f"desfecho {resposta.desfecho}, esperado {caso.desfecho}")
    elif caso.causas:
        esperadas = {str(c.segmento): c.etapa for c in caso.causas}
        obtidas = {c.segmento: c.etapa for c in resposta.causas}
        principal = str(caso.causas[0].segmento)
        if not resposta.causas or resposta.causas[0].segmento != principal:
            problemas.append(f"causa principal errada, esperada {principal}")
        problemas += [f"faltou {s}" for s in esperadas if s not in obtidas]
        problemas += [f"causa a mais: {s}" for s in obtidas if s not in esperadas]
        problemas += [
            f"etapa {obtidas[s]} em {s}, esperada {e}"
            for s, e in esperadas.items()
            if s in obtidas and obtidas[s] != e
        ]
    return Nota(
        acerto=not problemas,
        desfecho_certo=resposta.desfecho == caso.desfecho,
        falsa_certeza=resposta.desfecho == "causa_encontrada"
        and caso.desfecho in ("inconclusivo", "sem_variacao"),
        problemas=problemas,
    )


def numeros_do_agente(estado: Estado) -> tuple[str, int, list[str]]:
    """Confere o texto final, já preenchido, e não o rascunho que o verificador aprovou."""
    relatorio = estado["relatorio"]
    texto = "\n".join(
        [
            relatorio.titulo,
            relatorio.resumo,
            *relatorio.explicacoes.values(),
            *relatorio.proximos_passos,
        ]
    )
    valores = {
        f"{e.id}.{chave}": formatar(chave, valor, estado["idioma"])
        for e in estado.get("evidencias", [])
        for chave, valor in e.valores.items()
    }
    citados = sorted(
        {valores[r] for r in relatorio.referencias if r in valores}, key=len, reverse=True
    )
    certos, sobra = 0, texto
    for citado in citados:
        if re.search(r"\d", citado):
            partes = re.split(rf"(?<!\d){re.escape(citado)}(?!\d)", sobra)
            certos += len(partes) - 1
            sobra = " ".join(partes)
    return texto, certos, re.findall(r"\d[\d.,]*", sobra)


_DATA = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?")
_DECIMAL = re.compile(r"\d+(?:[.,]\d+)?")


def numeros_da_base(texto: str, valores: Iterable[Valor]) -> tuple[int, list[str]]:
    """Um número tem origem se aparece na entrada, com o mesmo arredondamento. Datas não contam."""
    conhecidos = [abs(float(v)) for v in valores if not isinstance(v, str)]
    certos, sem_origem = 0, []
    for escrito in _DECIMAL.findall(_DATA.sub(" ", texto)):
        normal = escrito.replace(",", ".")
        casas = len(normal.partition(".")[2])
        if any(round(v, casas) == float(normal) for v in conhecidos):
            certos += 1
        else:
            sem_origem.append(escrito)
    return certos, sem_origem


def wilson(acertos: int, total: int) -> tuple[float, float]:
    """Intervalo de 95% para uma taxa medida em poucos casos."""
    if not total:
        return 0.0, 1.0
    z, p = 1.96, acertos / total
    meio = p + z * z / (2 * total)
    folga = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    divisor = 1 + z * z / total
    return (meio - folga) / divisor, (meio + folga) / divisor
