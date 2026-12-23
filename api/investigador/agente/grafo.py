"""O agente: um grafo em que o LLM propõe e explica, e o código mede e decide."""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable, Iterable, Sequence
from datetime import date, timedelta
from typing import Any, Literal, TypedDict

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, Send, interrupt
from pydantic import BaseModel, Field, ValidationError

from investigador.agente import prompts
from investigador.agente.estado import Estado, Rascunho, Relatorio, Teste, Uso
from investigador.agente.formatos import (
    FERRAMENTAS,
    AnalisarFunil,
    CompararPeriodos,
    ConcluirTeste,
    DecomporDimensao,
    Filtro,
    Interpretacao,
    ListarEventos,
    NovasHipoteses,
    SerieDiaria,
)
from investigador.agente.mensagens import PROXIMOS_PASSOS, RESUMOS, TITULOS
from investigador.agente.modelo import LimiteAtingido, Modelo, Orcamento
from investigador.agente.regras import Regras, avaliar, mudanca_relevante
from investigador.agente.texto import (
    numeros_escritos,
    preencher,
    problemas_do_rascunho,
    referencias,
    textos,
)
from investigador.analise.ferramentas import Analises, ErroDeAnalise
from investigador.contratos import Desfecho, Evidencia, Hipotese, Periodo, Segmento, TipoEvento
from investigador.dados.base import Base

logger = logging.getLogger(__name__)

MAX_HIPOTESES = 5
Parcial = dict[str, Any]
Grafo = CompiledStateGraph[Estado, None, Estado, Estado]


class HipoteseRevisada(BaseModel):
    """Uma hipótese como a pessoa a deixou: mantida, editada ou incluída."""

    id: str | None = None
    descricao: str = Field(min_length=1, max_length=200)


class Decisao(BaseModel):
    acao: Literal["aprovar", "cancelar"]
    hipoteses: list[HipoteseRevisada] = Field(default_factory=list, max_length=MAX_HIPOTESES)


class _Tarefa(TypedDict):
    hipotese: Hipotese
    metrica: str
    base: Periodo
    atual: Periodo
    evidencias: list[Evidencia]


def montar_grafo(
    dados: Base,
    modelo: Modelo,
    regras: Regras,
    salvador: BaseCheckpointSaver[str] | None = None,
    chamadas_ja_usadas: int = 0,
) -> Grafo:
    """Monta o grafo para um cenário. A pausa divide a execução, e cada trecho tem seu tempo."""
    agente = _Agente(dados, modelo, regras, Orcamento(regras, chamadas_ja_usadas))
    construtor = StateGraph(Estado)
    for nome in (
        "interpretar",
        "medir_variacao",
        "propor_hipoteses",
        "aguardar_aprovacao",
        "avaliar",
        "novas_hipoteses",
        "redigir",
        "verificar",
        "analise_direcionada",
        "testar_hipotese",
        "encerrar",
    ):
        no: Any = agente.protegido(getattr(agente, nome))
        construtor.add_node(nome, no)

    construtor.add_edge(START, "interpretar")
    construtor.add_conditional_edges("interpretar", _ou_encerrar("medir_variacao"))
    construtor.add_conditional_edges("medir_variacao", _ou_encerrar("propor_hipoteses"))
    construtor.add_conditional_edges("propor_hipoteses", _ou_encerrar("aguardar_aprovacao"))
    construtor.add_conditional_edges("aguardar_aprovacao", _distribuir, _DESTINOS_TESTE)
    construtor.add_edge("testar_hipotese", "avaliar")
    construtor.add_conditional_edges("avaliar", _depois_de_avaliar)
    construtor.add_conditional_edges("novas_hipoteses", _distribuir, _DESTINOS_TESTE)
    construtor.add_conditional_edges("redigir", _ou_encerrar("verificar"))
    construtor.add_conditional_edges("verificar", _depois_de_verificar)
    construtor.add_conditional_edges("analise_direcionada", _distribuir, _DESTINOS_TESTE)
    construtor.add_edge("encerrar", END)
    return construtor.compile(checkpointer=salvador)


_DESTINOS_TESTE = ["testar_hipotese", "encerrar"]


def _ou_encerrar(proximo: str) -> Callable[[Estado], str]:
    def rota(state: Estado) -> str:
        return "encerrar" if state.get("desfecho") else proximo

    return rota


def _distribuir(state: Estado) -> list[Send] | str:
    """Uma hipótese por ramo, em paralelo."""
    if state.get("desfecho"):
        return "encerrar"
    ativas = set(state["em_teste"])
    return [
        Send(
            "testar_hipotese",
            _Tarefa(
                hipotese=h,
                metrica=state["metrica"],
                base=state["base"],
                atual=state["atual"],
                evidencias=[e for e in state["evidencias"] if e.id.startswith("E")],
            ),
        )
        for h in state["hipoteses"]
        if h.id in ativas
    ]


def _depois_de_avaliar(state: Estado) -> str:
    if state.get("desfecho"):
        return "encerrar"
    if state["causas"]:
        return "redigir"
    return "novas_hipoteses" if state["rodada"] == 1 and not state["correcoes"] else "encerrar"


def _depois_de_verificar(state: Estado) -> str:
    reprovacao = state.get("reprovacao")
    if state.get("desfecho") or not reprovacao:
        return "encerrar"
    return "analise_direcionada" if reprovacao == "evidencia_fraca" else "redigir"


class _Agente:
    def __init__(self, dados: Base, modelo: Modelo, regras: Regras, orcamento: Orcamento) -> None:
        self.dados = dados
        self.modelo = modelo
        self.regras = regras
        self.orcamento = orcamento
        colunas = dados.config.dimensoes
        self.valores = {d: sorted(dados.tabela[d].unique()) for d in colunas}
        self.nomes = [v for valores in self.valores.values() for v in valores] + colunas

    # ------------------------------------------------------------ infraestrutura

    def protegido(
        self, no: Callable[[Any], Awaitable[Parcial]]
    ) -> Callable[[Any], Awaitable[Parcial]]:
        """Limite ou falha do LLM encerra com resultado parcial, nunca com exceção."""

        async def executar(state: Any) -> Parcial:
            try:
                return await no(state)
            except LimiteAtingido as erro:
                return {"desfecho": "erro", "motivo": str(erro)}
            except Exception as erro:
                if type(erro).__module__.startswith("langgraph"):
                    raise  # a pausa do LangGraph é implementada como exceção
                logger.exception("falha na etapa %s", no.__name__)
                codigo = getattr(erro, "codigo", None)
                _emitir("erro", {"tipo": type(erro).__name__, "codigo": codigo})
                return {"desfecho": "erro", "motivo": "falha ao consultar o modelo"}

        executar.__name__ = no.__name__
        return executar

    async def _perguntar[T: BaseModel](
        self, etapa: str, instrucao: str, conteudo: str, formato: type[T]
    ) -> tuple[T, Uso]:
        self.orcamento.gastar()
        mensagens = [
            SystemMessage(f"{prompts.REGRAS_GERAIS}\n\n{instrucao}"),
            HumanMessage(conteudo),
        ]
        resposta, uso = await self.modelo.estruturado(etapa, mensagens, formato)
        _emitir("custo", uso.model_dump())
        return resposta, uso

    def _contexto(self) -> str:
        config = self.dados.config
        return json.dumps(
            {
                "metricas": list(config.metricas),
                "dimensoes": self.valores,
                "funil": config.funil,
                "dados_de": str(self.dados.primeiro_dia),
                "dados_ate": str(self.dados.ultimo_dia),
            },
            ensure_ascii=False,
        )

    # ------------------------------------------------------------ etapas

    async def interpretar(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "interpretar"})
        idioma = state["idioma"]
        instrucao = prompts.INTERPRETAR.format(idioma=prompts.IDIOMAS[idioma])
        conteudo = f"Base disponível: {self._contexto()}\n\n{_externo(state['pergunta'])}"
        uso = Uso()
        erro = ""
        for _ in range(2):  # uma chance de corrigir período ou métrica inválidos
            lida, gasto = await self._perguntar(
                "interpretar", instrucao, conteudo + erro, Interpretacao
            )
            uso += gasto
            if not lida.dentro_do_escopo:
                return {"uso": uso, "desfecho": "fora_do_escopo", "motivo": lida.motivo}
            try:
                base = _periodo(lida.base_inicio, lida.base_fim)
                atual = _periodo(lida.atual_inicio, lida.atual_fim)
                Analises(self.dados).comparar_periodos(lida.metrica, base, atual)
            except (ValueError, ErroDeAnalise) as problema:
                erro = f"\n\nSua resposta anterior era inválida: {problema}"
                continue
            return {"uso": uso, "metrica": lida.metrica, "base": base, "atual": atual}
        return {"uso": uso, "desfecho": "fora_do_escopo", "motivo": ""}

    async def medir_variacao(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "medir_variacao"})
        analises = Analises(self.dados)
        metrica, base, atual = state["metrica"], state["base"], state["atual"]
        comparacao = analises.comparar_periodos(metrica, base, atual)
        if not mudanca_relevante(comparacao, self.regras):
            _emitir_evidencias(analises.evidencias)
            return {"evidencias": analises.evidencias, "desfecho": "sem_variacao"}
        analises.analisar_funil(base, atual)
        analises.listar_eventos(self._perto(atual))
        for dimensao in self.dados.config.dimensoes:
            analises.decompor_dimensao(metrica, dimensao, base, atual)
        _emitir_evidencias(analises.evidencias)
        return {"evidencias": analises.evidencias}

    async def propor_hipoteses(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "propor_hipoteses"})
        conteudo = f"Evidências:\n{_listar(state['evidencias'])}"
        hipoteses, uso = await self._propor(state, "de 3 a 5 hipóteses", conteudo, MAX_HIPOTESES)
        if not hipoteses:
            return {"uso": uso, "desfecho": "inconclusivo"}
        return {"uso": uso, "hipoteses": hipoteses}

    async def aguardar_aprovacao(self, state: Estado) -> Parcial:
        propostas = {h.id: h for h in state["hipoteses"]}
        resposta = interrupt({"hipoteses": [h.model_dump() for h in propostas.values()]})
        decisao = Decisao.model_validate(resposta)
        if decisao.acao == "cancelar" or not decisao.hipoteses:
            return {"desfecho": "cancelada"}
        ativas: list[str] = []
        incluidas: list[Hipotese] = []
        for revisada in decisao.hipoteses:
            original = propostas.get(revisada.id or "")
            if original and original.descricao == revisada.descricao:
                ativas.append(original.id)
                continue
            # Texto editado ou novo: a pessoa descreve, e o teste descobre o segmento.
            nova = Hipotese(
                id=f"H{len(propostas) + len(incluidas) + 1}",
                descricao=revisada.descricao,
                dimensao=None,
                segmento=None,
                etapa_funil=None,
                origem="pessoa",
            )
            incluidas.append(nova)
            ativas.append(nova.id)
        return {
            "hipoteses": incluidas,
            "em_teste": list(dict.fromkeys(ativas)),
            "rodada": 1,
            "correcoes": 0,
        }

    async def testar_hipotese(self, state: _Tarefa) -> Parcial:
        hipotese = state["hipotese"]
        _emitir("etapa", {"nome": "testar_hipotese", "hipotese": hipotese.id})
        analises = Analises(self.dados, prefixo=f"{hipotese.id}E")
        mensagens: list[BaseMessage] = [
            SystemMessage(f"{prompts.REGRAS_GERAIS}\n\n{prompts.TESTAR}"),
            HumanMessage(
                f"Base disponível: {self._contexto()}\n\n"
                f"Visão geral já medida:\n{_listar(state['evidencias'])}\n\n"
                f"Hipótese a testar, sobre {hipotese.dimensao or 'segmento a descobrir'}"
                f"={hipotese.segmento or '?'}:\n{_externo(hipotese.descricao)}"
            ),
        ]
        uso, usadas = Uso(), 0
        conclusao: ConcluirTeste | None = None
        for _ in range(self.regras.max_rodadas_por_hipotese):
            self.orcamento.gastar()
            resposta, gasto = await self.modelo.com_ferramentas(
                "testar_hipotese", mensagens, FERRAMENTAS
            )
            uso += gasto
            _emitir("custo", gasto.model_dump())
            mensagens.append(resposta)
            for chamada in resposta.tool_calls:
                if chamada["name"] == ConcluirTeste.__name__:
                    conclusao = _ler(ConcluirTeste, chamada["args"])
                    continue
                usadas += 1
                if usadas > self.regras.max_ferramentas_por_hipotese:
                    texto = "Limite de análises atingido. Chame ConcluirTeste."
                else:
                    texto = self._executar(analises, state, chamada["name"], chamada["args"])
                mensagens.append(ToolMessage(texto, tool_call_id=chamada["id"] or ""))
            if conclusao or not resposta.tool_calls:
                break
        proprio, achado = self._segmentos_do_teste(hipotese, conclusao)
        _emitir_evidencias(analises.evidencias)
        teste = Teste(
            hipotese_id=hipotese.id,
            segmento=proprio,
            evidencias=[e.id for e in analises.evidencias],
            outro_suspeito=achado,
        )
        return {"uso": uso, "evidencias": analises.evidencias, "testes": [teste]}

    async def avaliar(self, state: Estado) -> Parcial:
        # Também roda se algum teste parou por limite: o que terminou vira resultado parcial.
        _emitir("etapa", {"nome": "avaliar"})
        vez = state["rodada"] + state["correcoes"]
        analises = Analises(self.dados, prefixo=f"A{vez}E")
        # Os ramos paralelos terminam em ordem variável. Ordenar mantém o resultado estável.
        testes = sorted(state.get("testes", []), key=lambda t: int(t.hipotese_id[1:]))
        descobertas = self._descobertas(state["hipoteses"], testes)
        testes += [
            Teste(hipotese_id=h.id, segmento=_segmento(h), evidencias=[]) for h in descobertas
        ]
        avaliacoes, causas, explicado = avaliar(
            analises, testes, state["metrica"], state["base"], state["atual"], self.regras
        )
        _emitir_evidencias(analises.evidencias)
        return {
            "evidencias": analises.evidencias,
            "hipoteses": descobertas,
            "testes": testes[len(testes) - len(descobertas) :],
            "avaliacoes": avaliacoes,
            "causas": causas,
            "explicado_pct": explicado,
        }

    async def novas_hipoteses(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "novas_hipoteses"})
        return await self._mais_hipoteses(state, "até 3 hipóteses novas", 3, {"rodada": 2})

    async def analise_direcionada(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "analise_direcionada"})
        return await self._mais_hipoteses(state, "uma hipótese nova", 1, {})

    async def redigir(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "redigir"})
        evidencias = {e.id: e for e in state["evidencias"]}
        descricoes = {h.id: h.descricao for h in state["hipoteses"]}
        avaliacoes = {a.hipotese_id: a for a in state["avaliacoes"]}
        partes = ["Mudança total:", _listar([evidencias["E1"]])]
        for causa in state["causas"]:
            avaliacao = avaliacoes[causa.hipotese_id]
            partes += [
                f"\nCausa {causa.hipotese_id}, {causa.papel}, segmento {avaliacao.segmento}, "
                f"etapa {avaliacao.etapa_funil or 'mix de tráfego'}:",
                _externo(descricoes[causa.hipotese_id]),
                _listar(_para_redigir([evidencias[i] for i in causa.evidencias])),
            ]
        eventos = [e for e in state["evidencias"] if e.ferramenta == "listar_eventos"][:1]
        partes += ["\nEventos próximos:", _listar(eventos)]
        if state.get("reprovacao"):
            partes.append(f"\nCorrija o texto anterior. Problemas: {state['reprovacao']}")
        instrucao = prompts.REDIGIR.format(idioma=prompts.IDIOMAS[state["idioma"]])
        rascunho, uso = await self._perguntar("redigir", instrucao, "\n".join(partes), Rascunho)
        return {"uso": uso, "rascunho": rascunho}

    async def verificar(self, state: Estado) -> Parcial:
        _emitir("etapa", {"nome": "verificar"})
        problemas = problemas_do_rascunho(
            state["rascunho"],
            {e.id: e for e in state["evidencias"]},
            {c.hipotese_id for c in state["causas"]},
            self.nomes,
        )
        if state["explicado_pct"] < self.regras.explicado_minimo_pct:
            reprovacao = "evidencia_fraca"
        elif problemas:
            reprovacao = " ".join(problemas)
        else:
            return {"reprovacao": None, "desfecho": "causa_encontrada"}
        if state["correcoes"]:
            return {"reprovacao": reprovacao, "desfecho": "inconclusivo"}
        return {"reprovacao": reprovacao, "correcoes": 1}

    async def encerrar(self, state: Estado) -> Parcial:
        desfecho: Desfecho = state.get("desfecho") or "inconclusivo"
        evidencias = {e.id: e for e in state.get("evidencias", [])}
        idioma = state["idioma"]
        avaliacoes = state.get("avaliacoes", [])
        if desfecho == "causa_encontrada":
            rascunho = state["rascunho"]

            def pronto(texto: str) -> str:
                return preencher(texto, evidencias, idioma)

            relatorio = Relatorio(
                desfecho=desfecho,
                titulo=pronto(rascunho.titulo),
                resumo=pronto(rascunho.resumo),
                causas=state["causas"],
                explicacoes={c.hipotese_id: pronto(c.explicacao) for c in rascunho.causas},
                avaliacoes=avaliacoes,
                proximos_passos=[pronto(p) for p in rascunho.proximos_passos],
                referencias=[r for t in textos(rascunho) for r in referencias(t)],
            )
        else:
            modelo = RESUMOS.get(desfecho, {}).get(idioma, state.get("motivo", ""))
            if desfecho == "inconclusivo" and "E1" not in evidencias:
                modelo = ""
            relatorio = Relatorio(
                desfecho=desfecho,
                titulo=TITULOS[desfecho][idioma],
                resumo=preencher(modelo, evidencias, idioma),
                avaliacoes=avaliacoes,
                proximos_passos=PROXIMOS_PASSOS[idioma] if desfecho == "inconclusivo" else [],
                referencias=referencias(modelo),
            )
        _emitir("relatorio", relatorio.model_dump(mode="json"))
        return {"desfecho": desfecho, "relatorio": relatorio}

    # ------------------------------------------------------------ apoio

    async def _propor(
        self, state: Estado, quantidade: str, conteudo: str, maximo: int
    ) -> tuple[list[Hipotese], Uso]:
        instrucao = prompts.PROPOR.format(
            quantidade=quantidade, idioma=prompts.IDIOMAS[state["idioma"]]
        )
        resposta, uso = await self._perguntar(
            "propor_hipoteses",
            instrucao,
            f"Base disponível: {self._contexto()}\n\n{conteudo}",
            NovasHipoteses,
        )
        existentes = state.get("hipoteses", [])
        vistos = {(h.dimensao, h.segmento) for h in existentes}
        hipoteses: list[Hipotese] = []
        for nova in resposta.hipoteses:
            par = (nova.dimensao, nova.segmento)
            if par in vistos or nova.segmento not in self.valores.get(nova.dimensao, []):
                continue
            vistos.add(par)
            descricao = nova.descricao.strip()[:200]
            if not descricao or numeros_escritos(descricao, self.nomes):
                descricao = f"{nova.dimensao}: {nova.segmento}"
            hipoteses.append(
                Hipotese(
                    id=f"H{len(existentes) + len(hipoteses) + 1}",
                    descricao=descricao,
                    dimensao=nova.dimensao,
                    segmento=nova.segmento,
                    etapa_funil=(
                        nova.etapa_funil if nova.etapa_funil in self.dados.config.funil else None
                    ),
                    origem="segunda_rodada" if existentes else "agente",
                )
            )
        hipoteses = hipoteses[:maximo]
        _emitir("hipoteses", {"hipoteses": [h.model_dump() for h in hipoteses]})
        return hipoteses, uso

    async def _mais_hipoteses(
        self, state: Estado, quantidade: str, maximo: int, extra: Parcial
    ) -> Parcial:
        """Olha o que sobra depois das causas já aceitas e propõe algo que ainda não foi testado."""
        aceitos = [a.segmento for a in state["avaliacoes"] if a.status == "sustentada"]
        analises = Analises(self.dados, prefixo=f"S{state['rodada'] + state['correcoes']}E")
        sobra = analises.sem([s for s in aceitos if s])
        for dimensao in self.dados.config.dimensoes:
            sobra.decompor_dimensao(state["metrica"], dimensao, state["base"], state["atual"])
        testadas = [
            f"{a.segmento or a.hipotese_id}: {a.status} ({a.motivo})" for a in state["avaliacoes"]
        ]
        conteudo = (
            f"Já testadas, não repita: {testadas}\n\n"
            f"O que sobra sem as causas já aceitas:\n{_listar(analises.evidencias)}\n\n"
            f"Visão geral:\n{_listar([e for e in state['evidencias'] if e.id.startswith('E')])}"
        )
        hipoteses, uso = await self._propor(state, quantidade, conteudo, maximo)
        saida: Parcial = {"uso": uso, "evidencias": analises.evidencias, **extra}
        if not hipoteses:
            return saida | {"desfecho": "inconclusivo"}
        return saida | {"hipoteses": hipoteses, "em_teste": [h.id for h in hipoteses]}

    def _perto(self, atual: Periodo) -> Periodo:
        """Inclui eventos de pouco antes da mudança, sem sair dos dados."""
        inicio = max(self.dados.primeiro_dia, atual.inicio - timedelta(days=3))
        return Periodo(inicio=inicio, fim=atual.fim)

    def _executar(
        self, analises: Analises, tarefa: _Tarefa, nome: str, argumentos: dict[str, Any]
    ) -> str:
        metrica, base, atual = tarefa["metrica"], tarefa["base"], tarefa["atual"]
        tipos = {f.__name__: f for f in FERRAMENTAS}
        if nome not in tipos:
            return f"Ferramenta '{nome}' não existe."
        try:
            match tipos[nome].model_validate(argumentos):
                case DecomporDimensao(dimensao=dimensao, filtros=filtros):
                    feita = analises.decompor_dimensao(
                        metrica, dimensao, base, atual, _segmentos(filtros)
                    )
                case AnalisarFunil(filtros=filtros):
                    feita = analises.analisar_funil(base, atual, _segmentos(filtros))
                case SerieDiaria(filtros=filtros):
                    feita = analises.serie_diaria(metrica, base, atual, _segmentos(filtros))
                case CompararPeriodos(filtros=filtros):
                    feita = analises.comparar_periodos(metrica, base, atual, _segmentos(filtros))
                case ListarEventos():
                    feita = analises.listar_eventos(self._perto(atual))
                case _:
                    return f"Ferramenta '{nome}' não disponível aqui."
        except (ErroDeAnalise, ValidationError) as erro:
            return f"Erro: {erro}"
        return _listar([feita])

    def _segmentos_do_teste(
        self, hipotese: Hipotese, conclusao: ConcluirTeste | None
    ) -> tuple[Segmento | None, Segmento | None]:
        """O segmento da hipótese e, se o teste apontou outro, o achado à parte."""
        proprio = _segmento(hipotese)
        if conclusao is None or conclusao.resultado == "nao_testavel":
            return proprio, None
        lido = self._existente(conclusao.dimensao, conclusao.segmento)
        achado = self._existente(conclusao.outra_dimensao, conclusao.outro_segmento)
        if proprio is None:  # hipótese escrita pela pessoa: o LLM diz de qual segmento ela fala
            proprio = lido
        elif achado is None:
            achado = lido
        return proprio, achado if achado != proprio else None

    def _existente(self, dimensao: str, valor: str) -> Segmento | None:
        if valor in self.valores.get(dimensao, []):
            return Segmento(dimensao=dimensao, valor=valor)
        return None

    def _descobertas(self, hipoteses: list[Hipotese], testes: list[Teste]) -> list[Hipotese]:
        vistos = {t.segmento for t in testes}
        novas: list[Hipotese] = []
        for teste in testes:
            achado = teste.outro_suspeito
            if achado is None or achado in vistos:
                continue
            vistos.add(achado)
            novas.append(
                Hipotese(
                    id=f"H{len(hipoteses) + len(novas) + 1}",
                    descricao=f"{achado.dimensao}: {achado.valor}",
                    dimensao=achado.dimensao,
                    segmento=achado.valor,
                    etapa_funil=None,
                    origem="descoberta",
                )
            )
        if novas:
            _emitir("hipoteses", {"hipoteses": [h.model_dump() for h in novas]})
        return novas


def retomar(decisao: Decisao) -> Command[Any]:
    return Command(resume=decisao.model_dump())


def _ler[T: BaseModel](formato: type[T], argumentos: dict[str, Any]) -> T | None:
    try:
        return formato.model_validate(argumentos)
    except ValidationError:
        return None


def _segmento(hipotese: Hipotese) -> Segmento | None:
    if hipotese.dimensao and hipotese.segmento:
        return Segmento(dimensao=hipotese.dimensao, valor=hipotese.segmento)
    return None


def _para_redigir(evidencias: list[Evidencia]) -> list[Evidencia]:
    """Deixa só o peso final. O isolado conta a interseção duas vezes e já confundiu o LLM."""
    total, *outras = evidencias
    valores = {c: v for c, v in total.valores.items() if "isolado" not in c and "sobrep" not in c}
    return [
        total.model_copy(update={"valores": valores}),
        *(e for e in outras if e.ferramenta != "medir_contribuicao"),
    ]


def _segmentos(filtros: Iterable[Filtro]) -> list[Segmento]:
    return [Segmento(dimensao=f.dimensao, valor=f.valor) for f in filtros]


def _periodo(inicio: str, fim: str) -> Periodo:
    return Periodo(inicio=date.fromisoformat(inicio), fim=date.fromisoformat(fim))


def _externo(texto: str) -> str:
    """Delimita texto de fora. Remove a própria marca, para ninguém fechar o bloco antes da hora."""
    limpo = texto.replace("<dados_externos>", "").replace("</dados_externos>", "")
    return f"<dados_externos>{limpo}</dados_externos>"


def _listar(evidencias: Sequence[Evidencia]) -> str:
    """Uma linha por valor, já com a referência que o LLM deve citar."""
    linhas = []
    for e in evidencias:
        parametros = ", ".join(f"{k}={v}" for k, v in e.parametros.items())
        linhas.append(f"[{e.id}] {e.ferramenta}({parametros})")
        for chave, valor in e.valores.items():
            mostrado = round(valor, 2) if isinstance(valor, float) else valor
            if chave.endswith("descricao"):
                mostrado = _externo(str(valor))
            linhas.append(f"  {{{{{e.id}.{chave}}}}} = {mostrado}")
    return "\n".join(linhas)


def _emitir(tipo: TipoEvento, dados: dict[str, Any]) -> None:
    get_stream_writer()({"tipo": tipo, "dados": dados})


def _emitir_evidencias(evidencias: Iterable[Evidencia]) -> None:
    for evidencia in evidencias:
        _emitir("evidencia", evidencia.model_dump())


__all__ = ["Decisao", "HipoteseRevisada", "montar_grafo", "retomar"]
