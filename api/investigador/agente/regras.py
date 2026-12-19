"""Decisões por código. O LLM investiga; quem diz se a evidência basta é este arquivo."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from investigador.agente.estado import Avaliacao, MotivoAvaliacao, Teste
from investigador.analise.ferramentas import Analises, ErroDeAnalise
from investigador.contratos import Causa, Evidencia, Periodo, Segmento


@dataclass(frozen=True)
class Regras:
    """Calibradas apenas com os casos de desenvolvimento da onda 4."""

    variacao_minima_pct: float = 5.0
    peso_minimo_pct: float = 25.0
    # A interseção fica toda com a causa maior, e o peso da segunda já vem descontado.
    # Exigir os mesmos 25% descartava contribuintes reais (casos d07 e d08).
    peso_minimo_contribuinte_pct: float = 15.0
    explicado_minimo_pct: float = 60.0
    fora_dentro_maximo: float = 0.5  # mudança fora do segmento / mudança dentro dele
    mix_minimo_pct: float = 15.0  # quanto a participação precisa mudar em uma causa de mix
    folga_dias: int = 2
    max_causas: int = 3
    max_chamadas: int = 30
    max_segundos: float = 240.0
    max_rodadas_por_hipotese: int = 3
    max_ferramentas_por_hipotese: int = 8


def mudanca_relevante(comparacao: Evidencia, regras: Regras) -> bool:
    variacao = abs(_numero(comparacao, "variacao_pct"))
    normal = _numero(comparacao, "variacao_normal_max_pct")
    return variacao >= regras.variacao_minima_pct and variacao > normal


def avaliar(
    analises: Analises,
    testes: list[Teste],
    metrica: str,
    base: Periodo,
    atual: Periodo,
    regras: Regras,
) -> tuple[list[Avaliacao], list[Causa], float]:
    """Aceita causas da mais forte para a mais fraca, sempre medindo o que ainda sobra."""
    avaliacoes: dict[str, Avaliacao] = {}
    por_segmento: dict[Segmento, str] = {}

    def concluir(
        ident: str,
        motivo: MotivoAvaliacao,
        segmento: Segmento | None = None,
        peso: float | None = None,
        evidencias: list[Evidencia] | None = None,
        etapa: str | None = None,
    ) -> None:
        if motivo == "sustentada":
            status = "sustentada"
        else:
            status = "insuficiente" if motivo == "nao_testavel" else "descartada"
        avaliacoes[ident] = Avaliacao(
            hipotese_id=ident,
            status=status,  # type: ignore[arg-type]
            motivo=motivo,
            segmento=segmento,
            etapa_funil=etapa,
            peso_pct=peso,
            evidencias=[e.id for e in evidencias or []],
        )

    pesos: dict[Segmento, tuple[float, Evidencia]] = {}
    for teste in testes:
        if teste.segmento is None:
            concluir(teste.hipotese_id, "nao_testavel")
        elif teste.segmento in por_segmento:
            concluir(teste.hipotese_id, "repetida", teste.segmento)
        else:
            try:
                isolado = analises.medir_contribuicao(metrica, base, atual, [teste.segmento])
            except ErroDeAnalise:
                concluir(teste.hipotese_id, "nao_testavel", teste.segmento)
                continue
            por_segmento[teste.segmento] = teste.hipotese_id
            pesos[teste.segmento] = (_numero(isolado, "1.peso_pct"), isolado)

    aceitas: list[Segmento] = []
    total: Evidencia | None = None
    for segmento in sorted(pesos, key=lambda s: (-pesos[s][0], str(s))):
        ident = por_segmento[segmento]
        peso, isolado = pesos[segmento]
        if peso < regras.peso_minimo_pct:
            concluir(ident, "peso_baixo", segmento, peso, [isolado])
            continue
        if len(aceitas) == regras.max_causas:
            concluir(ident, "ja_explicada", segmento, peso, [isolado])
            continue
        try:
            motivo, provas, etapa = _medir_segmento(
                analises.sem(aceitas), segmento, metrica, base, atual, regras, bool(aceitas)
            )
            if motivo == "sustentada" and aceitas:
                juntas = analises.medir_contribuicao(metrica, base, atual, [*aceitas, segmento])
                provas.append(juntas)
                peso = peso_de(juntas, segmento)
                if peso < regras.peso_minimo_contribuinte_pct:
                    motivo = "ja_explicada"
        except ErroDeAnalise:
            motivo, provas, etapa = "nao_testavel", [], None
        if motivo == "sustentada":
            aceitas.append(segmento)
            total = provas[-1] if len(aceitas) > 1 else isolado
        concluir(ident, motivo, segmento, peso, [isolado, *provas], etapa)

    if total is None:
        return _na_ordem(testes, avaliacoes), [], 0.0
    causas = []
    ordem = sorted(aceitas, key=lambda s: -peso_de(total, s))
    for posicao, segmento in enumerate(ordem):
        ident = por_segmento[segmento]
        peso = peso_de(total, segmento)
        avaliacoes[ident] = avaliacoes[ident].model_copy(update={"peso_pct": peso})
        causas.append(
            Causa(
                hipotese_id=ident,
                papel="contribuinte" if posicao else "principal",
                peso=peso / 100,
                evidencias=[*dict.fromkeys([total.id, *avaliacoes[ident].evidencias])],
            )
        )
    return _na_ordem(testes, avaliacoes), causas, _numero(total, "explicado_pct")


def _medir_segmento(
    analises: Analises,
    segmento: Segmento,
    metrica: str,
    base: Periodo,
    atual: Periodo,
    regras: Regras,
    ha_causa_aceita: bool,
) -> tuple[MotivoAvaliacao, list[Evidencia], str | None]:
    provas: list[Evidencia] = []
    if ha_causa_aceita:
        # Mede o que sobrou sem a causa já aceita, comparado com o total original.
        sobra = analises.comparar_periodos(metrica, base, atual)
        provas.append(sobra)
        if abs(_numero(sobra, "variacao_pct")) < regras.variacao_minima_pct:
            return "ja_explicada", provas, None
    partes = analises.decompor_dimensao(metrica, segmento.dimensao, base, atual)
    provas.append(partes)
    valor = segmento.valor
    e_mix = abs(_numero(partes, f"{valor}.efeito_mix_pp")) > abs(
        _numero(partes, f"{valor}.efeito_taxa_pp")
    )
    if e_mix:
        antes = _numero(partes, f"{valor}.participacao_base_pct")
        depois = _numero(partes, f"{valor}.participacao_atual_pct")
        if not antes or abs(100 * (depois / antes - 1)) < regras.mix_minimo_pct:
            return "nao_concentrada", provas, None
        return "sustentada", provas, None
    dentro = abs(_numero(partes, f"{valor}.variacao_pct"))
    fora = abs(_numero(partes, f"{valor}.variacao_fora_pct"))
    if not dentro or fora / dentro > regras.fora_dentro_maximo:
        return "nao_concentrada", provas, None
    serie = analises.serie_diaria(metrica, base, atual, [segmento])
    provas.append(serie)
    inicio = serie.valores.get("inicio_da_mudanca")
    if inicio is None or not (
        atual.inicio - timedelta(days=regras.folga_dias)
        <= date.fromisoformat(str(inicio))
        <= atual.fim
    ):
        return "data_incompativel", provas, None
    funil = analises.analisar_funil(base, atual, [segmento])
    provas.append(funil)
    return "sustentada", provas, str(funil.valores.get("etapa_principal", "")) or None


def peso_de(contribuicao: Evidencia, segmento: Segmento) -> float:
    for chave, valor in contribuicao.valores.items():
        if chave.endswith(".segmento") and valor == str(segmento):
            return _numero(contribuicao, chave.replace(".segmento", ".peso_pct"))
    raise KeyError(str(segmento))


def _numero(evidencia: Evidencia, chave: str) -> float:
    valor = evidencia.valores.get(chave, 0.0)
    return float(valor)


def _na_ordem(testes: list[Teste], avaliacoes: dict[str, Avaliacao]) -> list[Avaliacao]:
    return [avaliacoes[t.hipotese_id] for t in testes]
