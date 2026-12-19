"""As seis análises que o agente pode pedir. Cada uma registra uma evidência com ID."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta

import pandas as pd

from investigador.analise.calculo import Parte, achar_virada, decompor, pesos_do_funil
from investigador.contratos import Evidencia, Periodo, Segmento, Valor
from investigador.dados.base import Base, Metrica

DIAS_ANTES_NA_SERIE = 14
MAX_CAUSAS = 3


class ErroDeAnalise(ValueError):
    """Parâmetro inválido. A mensagem é devolvida ao agente para ele se corrigir."""


class Analises:
    """`prefixo` evita IDs repetidos quando hipóteses são testadas em paralelo."""

    def __init__(self, base: Base, prefixo: str = "E") -> None:
        self.base = base
        self.prefixo = prefixo
        self.evidencias: list[Evidencia] = []
        self._excluidos: tuple[Segmento, ...] = ()

    def sem(self, segmentos: Sequence[Segmento]) -> Analises:
        """As mesmas análises sem esses segmentos, registrando na mesma lista."""
        mascara = pd.Series(False, index=self.base.tabela.index)
        for segmento in segmentos:
            mascara |= self._mascara(segmento)
        outra = Analises(replace(self.base, tabela=self.base.tabela[~mascara]), self.prefixo)
        outra.evidencias = self.evidencias
        outra._excluidos = (*self._excluidos, *segmentos)
        return outra

    # ---------------------------------------------------------------- ferramentas

    def comparar_periodos(
        self, metrica: str, base: Periodo, atual: Periodo, filtros: Sequence[Segmento] = ()
    ) -> Evidencia:
        """Quanto a métrica mudou, e quanto ela costuma mudar em janelas anteriores."""
        definicao = self._metrica(metrica)
        self._periodos(base, atual)
        tabela = self._filtrar(filtros)
        antes, den_antes = self._razao(tabela, definicao, base)
        depois, den_depois = self._razao(tabela, definicao, atual)
        normais = self._variacoes_normais(tabela, definicao, base)
        valores: dict[str, Valor] = {
            "valor_base_pct": 100 * antes,
            "valor_atual_pct": 100 * depois,
            "variacao_pp": 100 * (depois - antes),
            f"{definicao.denominador}_base": den_antes,
            f"{definicao.denominador}_atual": den_depois,
            "semanas_comparadas": len(normais),
        }
        if antes:
            valores["variacao_pct"] = 100 * (depois / antes - 1)
        if normais:
            valores["variacao_normal_max_pct"] = max(abs(v) for v in normais)
        return self._registrar(
            "comparar_periodos", valores, filtros, metrica=metrica, base=base, atual=atual
        )

    def decompor_dimensao(
        self,
        metrica: str,
        dimensao: str,
        base: Periodo,
        atual: Periodo,
        filtros: Sequence[Segmento] = (),
    ) -> Evidencia:
        """Em quais segmentos a mudança se concentra.

        `variacao_fora_pct` é a mudança no restante da base. Se for parecida com a do
        segmento, a queda é geral, mesmo que o peso dele seja alto.
        """
        definicao = self._metrica(metrica)
        self._dimensao(dimensao)
        self._periodos(base, atual)
        tabela = self._filtrar(filtros)
        partes = {
            str(valor): self._parte(grupo, definicao, base, atual)
            for valor, grupo in tabela.groupby(dimensao, sort=True)
        }
        partes = {v: p for v, p in partes.items() if p.den_base or p.den_atual}
        efeitos = decompor(partes)
        sinal = -1 if definicao.inverter else 1
        total = sum(e.total for e in efeitos.values())
        inteiro = self._parte(tabela, definicao, base, atual)
        valores: dict[str, Valor] = {}
        for nome, efeito in efeitos.items():
            parte = partes[nome]
            fora = Parte(
                inteiro.num_base - parte.num_base,
                inteiro.den_base - parte.den_base,
                inteiro.num_atual - parte.num_atual,
                inteiro.den_atual - parte.den_atual,
            )
            valores[f"{nome}.participacao_base_pct"] = 100 * parte.den_base / inteiro.den_base
            valores[f"{nome}.participacao_atual_pct"] = 100 * parte.den_atual / inteiro.den_atual
            valores[f"{nome}.efeito_taxa_pp"] = 100 * sinal * efeito.taxa
            valores[f"{nome}.efeito_mix_pp"] = 100 * sinal * efeito.mix
            if total:
                valores[f"{nome}.peso_pct"] = 100 * efeito.total / total
            for campo, grupo in (("variacao_pct", parte), ("variacao_fora_pct", fora)):
                variacao = _variacao(grupo, definicao)
                if variacao is not None:
                    valores[f"{nome}.{campo}"] = variacao
        return self._registrar(
            "decompor_dimensao",
            valores,
            filtros,
            metrica=metrica,
            dimensao=dimensao,
            base=base,
            atual=atual,
        )

    def analisar_funil(
        self, base: Periodo, atual: Periodo, filtros: Sequence[Segmento] = ()
    ) -> Evidencia:
        """Em qual etapa do funil a perda acontece. Os pesos somam 100%."""
        self._periodos(base, atual)
        tabela = self._filtrar(filtros)
        funil = self.base.config.funil
        passos = list(zip(funil, funil[1:], strict=False))
        taxas = [
            [
                self._razao(tabela, Metrica(numerador=depois, denominador=antes), p)[0]
                for antes, depois in passos
            ]
            for p in (base, atual)
        ]
        pesos = pesos_do_funil(taxas[0], taxas[1])
        valores: dict[str, Valor] = {}
        for i, (_, etapa) in enumerate(passos):
            valores[f"{etapa}.taxa_base_pct"] = 100 * taxas[0][i]
            valores[f"{etapa}.taxa_atual_pct"] = 100 * taxas[1][i]
            if taxas[0][i]:
                valores[f"{etapa}.variacao_pct"] = 100 * (taxas[1][i] / taxas[0][i] - 1)
            if pesos:
                valores[f"{etapa}.peso_pct"] = 100 * pesos[i]
        if pesos:
            valores["etapa_principal"] = passos[pesos.index(max(pesos))][1]
        return self._registrar("analisar_funil", valores, filtros, base=base, atual=atual)

    def serie_diaria(
        self, metrica: str, base: Periodo, atual: Periodo, filtros: Sequence[Segmento] = ()
    ) -> Evidencia:
        """Quando a mudança começou e se foi súbita ou gradual, sem o efeito do dia da semana."""
        definicao = self._metrica(metrica)
        self._periodos(base, atual)
        tabela = self._filtrar(filtros)
        colunas = [definicao.numerador, definicao.denominador]
        diaria = tabela.groupby("data")[colunas].sum().sort_index()
        razao = diaria[colunas[0]] / diaria[colunas[1]].where(diaria[colunas[1]] > 0)
        if definicao.inverter:
            razao = 1 - razao
        razao = razao.dropna()
        inicio = pd.Timestamp(base.inicio - timedelta(days=DIAS_ANTES_NA_SERIE))
        historico = razao[razao.index < pd.Timestamp(base.inicio)]
        dia_da_semana = pd.DatetimeIndex(historico.index).day_of_week
        medias = historico.groupby(dia_da_semana).mean()
        if len(medias) == 7 and historico.mean():
            indice = pd.DatetimeIndex(razao.index).day_of_week
            fatores = [float(medias.loc[d]) / float(historico.mean()) for d in indice]
            razao = razao / pd.Series(fatores, index=razao.index)
        janela = razao[(razao.index >= inicio) & (razao.index <= pd.Timestamp(atual.fim))]
        if len(janela) < 7:
            raise ErroDeAnalise("São necessários pelo menos 7 dias com dados para a série diária.")
        virada = achar_virada([float(v) for v in janela])
        valores: dict[str, Valor] = {"formato": virada.formato, "dias_analisados": len(janela)}
        if virada.formato != "sem_mudanca":
            dia = pd.DatetimeIndex(janela.index)[virada.indice]
            valores["inicio_da_mudanca"] = dia.date().isoformat()
            valores["media_antes_pct"] = 100 * virada.antes
            valores["media_depois_pct"] = 100 * virada.depois
        return self._registrar(
            "serie_diaria", valores, filtros, metrica=metrica, base=base, atual=atual
        )

    def listar_eventos(self, periodo: Periodo) -> Evidencia:
        """O que aconteceu no período. Coincidência de data não prova causa."""
        eventos = self.base.eventos
        if not eventos.empty:
            dentro = (eventos["data"] >= pd.Timestamp(periodo.inicio)) & (
                eventos["data"] <= pd.Timestamp(periodo.fim)
            )
            eventos = eventos[dentro].sort_values("data")
        valores: dict[str, Valor] = {"total": len(eventos)}
        for i, evento in enumerate(eventos.to_dict("records"), start=1):
            valores[f"{i}.data"] = pd.Timestamp(evento["data"]).date().isoformat()
            valores[f"{i}.tipo"] = str(evento["tipo"])
            valores[f"{i}.descricao"] = str(evento["descricao"])
            if evento["dimensao"]:
                valores[f"{i}.segmento"] = f"{evento['dimensao']}={evento['valor']}"
        return self._registrar("listar_eventos", valores, (), periodo=periodo)

    def medir_contribuicao(
        self, metrica: str, base: Periodo, atual: Periodo, causas: Sequence[Segmento]
    ) -> Evidencia:
        """Quanto cada causa explica, sem contar duas vezes onde elas se sobrepõem.

        A interseção fica com a causa de maior peso isolado.
        """
        definicao = self._metrica(metrica)
        self._periodos(base, atual)
        if not 1 <= len(causas) <= MAX_CAUSAS:
            raise ErroDeAnalise(f"Informe de 1 a {MAX_CAUSAS} causas.")
        if len(set(causas)) < len(causas):
            raise ErroDeAnalise("Há causa repetida na lista.")
        tabela = self.base.tabela
        mascaras = {str(c): self._mascara(c) for c in causas}

        def pesos(grupos: dict[str, pd.Series]) -> dict[str, float]:
            resto = pd.Series(True, index=tabela.index)
            partes = {}
            for nome, mascara in grupos.items():
                partes[nome] = self._parte(tabela[mascara & resto], definicao, base, atual)
                resto &= ~mascara
            partes["resto"] = self._parte(tabela[resto], definicao, base, atual)
            tem_resto = partes["resto"].den_base and partes["resto"].den_atual
            efeitos = decompor(partes, "resto" if tem_resto else None)
            total = sum(e.total for e in efeitos.values())
            if not total:
                raise ErroDeAnalise("A métrica não mudou entre os períodos.")
            return {n: 100 * e.total / total for n, e in efeitos.items()}

        isolados = {nome: pesos({nome: m})[nome] for nome, m in mascaras.items()}
        ordem = sorted(mascaras, key=lambda nome: (-isolados[nome], nome))
        juntos = pesos({nome: mascaras[nome] for nome in ordem})
        # A ordem final é a do peso sem sobreposição, que é o que aparece no relatório.
        ordem.sort(key=lambda nome: (-juntos[nome], nome))
        valores: dict[str, Valor] = {}
        for i, nome in enumerate(ordem, start=1):
            valores[f"{i}.segmento"] = nome
            valores[f"{i}.peso_pct"] = juntos[nome]
            valores[f"{i}.peso_isolado_pct"] = isolados[nome]
        valores["explicado_pct"] = sum(juntos[n] for n in ordem)
        valores["resto.peso_pct"] = juntos["resto"]
        valores["sobreposicao_pct"] = sum(isolados.values()) - sum(juntos[n] for n in ordem)
        return self._registrar(
            "medir_contribuicao",
            valores,
            (),
            metrica=metrica,
            base=base,
            atual=atual,
            causas=sorted(mascaras),
        )

    # ---------------------------------------------------------------- apoio

    def _registrar(
        self,
        ferramenta: str,
        valores: dict[str, Valor],
        filtros: Sequence[Segmento],
        **parametros: object,
    ) -> Evidencia:
        textos: dict[str, str | list[str]] = {
            chave: valor if isinstance(valor, list) else str(valor)
            for chave, valor in parametros.items()
        }
        if filtros:
            textos["filtros"] = [str(f) for f in filtros]
        if self._excluidos:
            textos["excluindo"] = [str(s) for s in self._excluidos]
        evidencia = Evidencia(
            id=f"{self.prefixo}{len(self.evidencias) + 1}",
            ferramenta=ferramenta,
            parametros=textos,
            valores=valores,
        )
        self.evidencias.append(evidencia)
        return evidencia

    def _metrica(self, nome: str) -> Metrica:
        metricas = self.base.config.metricas
        if nome not in metricas:
            raise ErroDeAnalise(f"Métrica '{nome}' não existe. Disponíveis: {', '.join(metricas)}.")
        return metricas[nome]

    def _dimensao(self, nome: str) -> None:
        dimensoes = self.base.config.dimensoes
        if nome not in dimensoes:
            raise ErroDeAnalise(
                f"Dimensão '{nome}' não existe. Disponíveis: {', '.join(dimensoes)}."
            )

    def _periodos(self, base: Periodo, atual: Periodo) -> None:
        primeiro, ultimo = self.base.primeiro_dia, self.base.ultimo_dia
        for periodo in (base, atual):
            if periodo.inicio < primeiro or periodo.fim > ultimo:
                raise ErroDeAnalise(f"Período {periodo} fora dos dados: {primeiro}..{ultimo}.")
        if base.fim >= atual.inicio:
            raise ErroDeAnalise("Os períodos se sobrepõem ou estão invertidos.")

    def _mascara(self, segmento: Segmento) -> pd.Series:
        self._dimensao(segmento.dimensao)
        coluna = self.base.tabela[segmento.dimensao]
        mascara = coluna == segmento.valor
        if not mascara.any():
            opcoes = ", ".join(sorted(coluna.unique()))
            raise ErroDeAnalise(f"Segmento '{segmento}' não existe. Disponíveis: {opcoes}.")
        return mascara

    def _filtrar(self, filtros: Sequence[Segmento]) -> pd.DataFrame:
        mascara = pd.Series(True, index=self.base.tabela.index)
        for filtro in filtros:
            mascara &= self._mascara(filtro)
        return self.base.tabela[mascara]

    @staticmethod
    def _somar(tabela: pd.DataFrame, definicao: Metrica, periodo: Periodo) -> tuple[int, int]:
        dentro = tabela["data"].between(pd.Timestamp(periodo.inicio), pd.Timestamp(periodo.fim))
        recorte = tabela[dentro]
        return int(recorte[definicao.numerador].sum()), int(recorte[definicao.denominador].sum())

    def _parte(
        self, tabela: pd.DataFrame, definicao: Metrica, base: Periodo, atual: Periodo
    ) -> Parte:
        return Parte(*self._somar(tabela, definicao, base), *self._somar(tabela, definicao, atual))

    def _razao(
        self, tabela: pd.DataFrame, definicao: Metrica, periodo: Periodo
    ) -> tuple[float, int]:
        numerador, denominador = self._somar(tabela, definicao, periodo)
        if not denominador:
            raise ErroDeAnalise(f"Sem '{definicao.denominador}' no período {periodo}.")
        razao = numerador / denominador
        return (1 - razao if definicao.inverter else razao), denominador

    def _variacoes_normais(
        self, tabela: pd.DataFrame, definicao: Metrica, base: Periodo
    ) -> list[float]:
        """Variação entre janelas vizinhas antes da mudança, em porcentagem."""
        variacoes = []
        passo = base.dias
        depois = base
        while (antes := depois.deslocar(-passo)).inicio >= self.base.primeiro_dia:
            try:
                valor_antes = self._razao(tabela, definicao, antes)[0]
                valor_depois = self._razao(tabela, definicao, depois)[0]
            except ErroDeAnalise:
                break
            if valor_antes:
                variacoes.append(100 * (valor_depois / valor_antes - 1))
            depois = antes
        return variacoes


def _variacao(parte: Parte, definicao: Metrica) -> float | None:
    if not (parte.den_base and parte.den_atual):
        return None
    antes, depois = parte.taxas
    if definicao.inverter:
        antes, depois = 1 - antes, 1 - depois
    return 100 * (depois / antes - 1) if antes else None
