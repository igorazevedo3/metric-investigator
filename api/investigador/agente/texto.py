"""Garante que nenhum número do relatório foi escrito pelo LLM."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date

from investigador.agente.estado import Idioma, Rascunho
from investigador.contratos import Evidencia, Valor

REFERENCIA = re.compile(r"\{\{\s*([A-Za-z0-9]+)\.([^{}]+?)\s*\}\}")
# "um", "uma", "one" e ordinais ficam de fora: são artigos e conectivos, não medidas.
_EXTENSO = (
    "zero|dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|quatorze|catorze|"
    "quinze|dezesseis|dezessete|dezoito|dezenove|vinte|trinta|quarenta|cinquenta|sessenta|setenta|"
    "oitenta|noventa|cem|cento|centenas?|duzent[oa]s|trezent[oa]s|quinhent[oa]s|mil|milhares|"
    "milhão|milhões|metade|dobro|dobrou|triplo|triplicou|terço|por cento|"
    "two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
    "seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|"
    "thousands?|millions?|half|halved|double|doubled|twice|triple|tripled|percent"
)
NUMERO = re.compile(rf"\d[\d.,]*|(?<!\w)(?:{_EXTENSO})(?!\w)", re.IGNORECASE)


def numeros_escritos(texto: str, permitidos: Iterable[str] = ()) -> list[str]:
    """Números fora de referências. `permitidos` são nomes vindos dos dados, como 'ios17'."""
    limpo = REFERENCIA.sub(" ", texto)
    for nome in sorted(permitidos, key=len, reverse=True):
        limpo = re.sub(rf"(?<!\w){re.escape(nome)}(?!\w)", " ", limpo)
    return NUMERO.findall(limpo)


def textos(rascunho: Rascunho) -> list[str]:
    return [
        rascunho.titulo,
        rascunho.resumo,
        *(c.explicacao for c in rascunho.causas),
        *rascunho.proximos_passos,
    ]


def problemas_do_rascunho(
    rascunho: Rascunho,
    evidencias: dict[str, Evidencia],
    causas: set[str],
    permitidos: Iterable[str],
) -> list[str]:
    problemas = []
    permitidos = list(permitidos)
    for texto in textos(rascunho):
        for ident, chave in REFERENCIA.findall(texto):
            if ident not in evidencias or chave not in evidencias[ident].valores:
                problemas.append(f"A referência {{{{{ident}.{chave}}}}} não existe.")
        for numero in numeros_escritos(texto, permitidos):
            trecho = _em_volta(texto, numero)
            problemas.append(
                f"'{numero}' foi escrito direto no texto, em \"{trecho}\". Use uma referência."
            )
    citadas = {c.hipotese_id for c in rascunho.causas}
    if citadas != causas:
        problemas.append(
            f"As causas devem ser exatamente {sorted(causas)}, e o texto trouxe {sorted(citadas)}."
        )
    return list(dict.fromkeys(problemas))


def _em_volta(texto: str, numero: str) -> str:
    """O trecho, para o LLM localizar o erro. '1' sozinho não diz que o problema era 'H1'."""
    limpo = REFERENCIA.sub("…", texto)
    achado = re.search(rf"\S*{re.escape(numero)}\S*", limpo)
    if achado is None:
        return numero
    return limpo[max(0, achado.start() - 20) : achado.end() + 20].strip()


def formatar(chave: str, valor: Valor, idioma: Idioma) -> str:
    if isinstance(valor, str):
        try:
            dia = date.fromisoformat(valor)
        except ValueError:
            return valor.split("=", 1)[-1]
        return dia.strftime("%d/%m/%Y") if idioma == "pt" else f"{dia:%b} {dia.day}, {dia.year}"
    if chave.endswith("_pct"):
        numero, sufixo = f"{valor:,.1f}", "%"
    elif chave.endswith("_pp"):
        numero, sufixo = f"{valor:,.2f}", " p.p." if idioma == "pt" else " pp"
    else:
        numero, sufixo = f"{valor:,.0f}", ""
    if idioma == "pt":
        numero = numero.translate(str.maketrans(",.", ".,"))
    return numero.replace("-", "−") + sufixo


def preencher(texto: str, evidencias: dict[str, Evidencia], idioma: Idioma) -> str:
    def trocar(achado: re.Match[str]) -> str:
        ident, chave = achado.groups()
        return formatar(chave, evidencias[ident].valores[chave], idioma)

    return REFERENCIA.sub(trocar, texto)


def referencias(texto: str) -> list[str]:
    return [f"{ident}.{chave}" for ident, chave in REFERENCIA.findall(texto)]
