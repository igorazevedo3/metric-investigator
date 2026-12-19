"""Roda os casos e grava os resultados. Gasta créditos da OpenAI.

Na raiz do projeto:
    uv run --project api --env-file .env python -m evals
    uv run --project api --env-file .env python -m evals --sistema base
    uv run --project api --env-file .env python -m evals --modelo openai:gpt-6.1-terra
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import tempfile
import time
from dataclasses import asdict
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "api"))

from langchain_core.runnables import RunnableConfig  # noqa: E402
from langchain_core.tracers.langchain import wait_for_all_tracers  # noqa: E402

from evals.base_simples import responder  # noqa: E402
from evals.casos import CASOS, Caso  # noqa: E402
from evals.nota import CausaObtida, Resposta, corrigir, numeros_do_agente, wilson  # noqa: E402
from investigador.agente.grafo import (  # noqa: E402
    Decisao,
    HipoteseRevisada,
    montar_grafo,
    retomar,
)
from investigador.agente.modelo import Modelo, ModeloLangChain  # noqa: E402
from investigador.agente.prompts import VERSAO  # noqa: E402
from investigador.agente.regras import Regras  # noqa: E402
from investigador.armazenamento import abrir_checkpointer  # noqa: E402
from investigador.config import Config  # noqa: E402
from investigador.dados.base import Base, carregar  # noqa: E402
from investigador.dados.gerador import Cenario, gravar  # noqa: E402

RESULTADOS = Path(__file__).parent / "resultados"
Linha = dict[str, Any]
SISTEMAS = {
    "agente": "AGENTE: investigação completa",
    "base": "CHAMADA ÚNICA, sem agente: base de comparação, em que erros são esperados",
}


@lru_cache
def _dados(serializado: str) -> Base:
    with tempfile.TemporaryDirectory() as pasta:
        gravar(Cenario.model_validate_json(serializado), Path(pasta))
        return carregar(Path(pasta))


async def investigar(caso: Caso, dados: Base, modelo: Modelo, regras: Regras) -> Resposta:
    """Aprova todas as hipóteses, sem editar, como define a especificação."""
    alvo: RunnableConfig = {
        "configurable": {"thread_id": str(uuid4())},
        "run_name": "investigacao",
        "tags": ["eval"],
        "metadata": {"caso": caso.id, "versao_prompt": VERSAO},
    }
    entrada: Any = {"pergunta": caso.pergunta, "idioma": caso.idioma}
    with tempfile.TemporaryDirectory() as pasta:
        config = Config(database_url=None, sqlite_path=Path(pasta) / "estado.sqlite")
        async with abrir_checkpointer(config) as salvador:
            grafo = montar_grafo(dados, modelo, regras, salvador)
            estado: Any = await grafo.ainvoke(entrada, alvo)
            if "__interrupt__" in estado:
                propostas = estado["__interrupt__"][0].value["hipoteses"]
                todas = [HipoteseRevisada(id=p["id"], descricao=p["descricao"]) for p in propostas]
                grafo = montar_grafo(dados, modelo, regras, salvador, estado["uso"].chamadas)
                decisao = Decisao(acao="aprovar", hipoteses=todas)
                estado = await grafo.ainvoke(retomar(decisao), alvo)
    relatorio = estado["relatorio"]
    avaliacoes = {a.hipotese_id: a for a in relatorio.avaliacoes}
    texto, certos, sem_origem = numeros_do_agente(estado)
    return Resposta(
        desfecho=relatorio.desfecho,
        causas=[
            CausaObtida(
                segmento=str(avaliacoes[c.hipotese_id].segmento),
                etapa=avaliacoes[c.hipotese_id].etapa_funil,
            )
            for c in relatorio.causas
        ],
        texto=texto,
        numeros_ok=certos,
        numeros_sem_origem=sem_origem,
        correcoes=estado.get("correcoes", 0),
        uso=estado.get("uso", Resposta(desfecho="erro").uso),
        detalhe="; ".join(
            [f"{a.segmento}: {a.motivo}" for a in relatorio.avaliacoes]
            + [str(estado[c]) for c in ("motivo", "reprovacao") if estado.get(c)]
        ),
    )


async def rodar_caso(caso: Caso, sistema: str, modelo: Modelo, regras: Regras) -> Linha:
    dados = _dados(caso.cenario.model_dump_json())
    inicio = time.monotonic()
    try:
        funcao = responder if sistema == "base" else investigar
        resposta = await funcao(caso, dados, modelo, regras)
    except Exception as erro:  # uma falha conta como erro do caso, sem parar os outros
        resposta = Resposta(desfecho="erro", detalhe=f"{type(erro).__name__}: {str(erro)[:200]}")
    resposta.segundos = round(time.monotonic() - inicio, 1)
    nota = corrigir(caso, resposta)
    return {"caso": caso.id, "tipo": caso.tipo, **nota.model_dump(), **resposta.model_dump()}


def resumir(linhas: list[Linha]) -> Linha:
    total = len(linhas)
    acertos = sum(x["acerto"] for x in linhas)
    ok = sum(x["numeros_ok"] for x in linhas)
    ruins = sum(len(x["numeros_sem_origem"]) for x in linhas)
    sem_causa = [x for x in linhas if x["tipo"] in ("inconclusivo", "sem_variacao")]
    tempos = sorted(x["segundos"] for x in linhas)
    # Repetir um caso mede estabilidade, não aumenta a amostra: o intervalo conta casos.
    casos = {x["caso"] for x in linhas}
    estaveis = len(casos - {x["caso"] for x in linhas if not x["acerto"]})
    baixo, alto = wilson(estaveis, len(casos))
    return {
        "execucoes": total,
        "acertos": acertos,
        "acerto_pct": round(100 * acertos / total, 1),
        "casos": len(casos),
        "casos_certos_em_todas": estaveis,
        "intervalo_95_pct": [round(100 * baixo, 1), round(100 * alto, 1)],
        "rastreabilidade_pct": round(100 * ok / (ok + ruins), 1) if ok + ruins else None,
        "numeros": ok + ruins,
        "relatorios_corrigidos": sum(x["correcoes"] for x in linhas),
        "falsas_certezas": sum(x["falsa_certeza"] for x in linhas),
        "execucoes_sem_causa": len(sem_causa),
        "custo_medio_usd": round(sum(x["uso"]["custo_usd"] for x in linhas) / total, 5),
        "segundos_mediana": tempos[total // 2],
        "segundos_max": tempos[-1],
    }


async def _enviar_ao_langsmith(
    casos: list[Caso], args: argparse.Namespace, modelo: Modelo, regras: Regras, nome: str
) -> list[Linha]:
    """Mesma execução, registrada como experimento para comparar versões na tela do LangSmith."""
    from langsmith import Client
    from langsmith.evaluation import aevaluate

    cliente, base = Client(), f"metric-investigator-{args.grupo}"
    if not cliente.has_dataset(dataset_name=base):
        conjunto = cliente.create_dataset(base, description="Casos de evals/casos.py")
        cliente.create_examples(
            dataset_id=conjunto.id,
            examples=[
                {
                    "inputs": {"caso": c.id, "pergunta": c.pergunta},
                    "outputs": {
                        "desfecho": c.desfecho,
                        "causas": [x.model_dump() for x in c.causas],
                    },
                    "metadata": {"tipo": c.tipo},
                }
                for c in casos
            ],
        )
    por_id, linhas = {c.id: c for c in casos}, []

    async def alvo(inputs: Linha) -> Linha:
        linha = await rodar_caso(por_id[inputs["caso"]], args.sistema, modelo, regras)
        linhas.append(linha)
        _mostrar(linha)
        return linha

    def notas(outputs: Linha) -> Linha:
        campos = ("acerto", "desfecho_certo", "falsa_certeza")
        rastreavel = not outputs["numeros_sem_origem"]
        return {
            "results": [
                *({"key": c, "score": int(outputs[c])} for c in campos),
                {"key": "rastreavel", "score": int(rastreavel)},
            ]
        }

    await aevaluate(
        alvo,
        data=base,
        evaluators=[notas],
        experiment_prefix=nome,
        max_concurrency=args.paralelo,
        num_repetitions=args.repeticoes,
        metadata={"modelo": getattr(modelo, "nome", ""), "versao_prompt": VERSAO},
    )
    return linhas


def _mostrar(linha: Linha) -> None:
    sinal = "ok  " if linha["acerto"] else "ERRO"
    detalhe = "" if linha["acerto"] else f"{'; '.join(linha['problemas'])} | {linha['detalhe']}"
    print(f"{sinal} {linha['caso']:7} {linha['segundos']:5.1f} s  {detalhe}", flush=True)


async def rodar(args: argparse.Namespace) -> int:
    casos = [c for c in CASOS if c.grupo == args.grupo and (not args.casos or c.id in args.casos)]
    if not casos:
        sys.exit("Nenhum caso com esses nomes.")
    modelo, regras = ModeloLangChain(args.modelo, args.esforco), Regras()
    nome = f"{args.sistema}-{modelo.nome.split(':')[-1]}-{args.grupo}"
    print(f"{SISTEMAS[args.sistema]}, com {modelo.nome}\n", flush=True)
    if args.langsmith:
        linhas = await _enviar_ao_langsmith(casos, args, modelo, regras, nome)
    else:
        vagas = asyncio.Semaphore(args.paralelo)

        async def com_vaga(caso: Caso) -> Linha:
            async with vagas:
                linha = await rodar_caso(caso, args.sistema, modelo, regras)
            _mostrar(linha)
            return linha

        linhas = await asyncio.gather(*(com_vaga(c) for c in casos * args.repeticoes))
    resumo = resumir(linhas)
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    if not args.casos:  # rodada parcial serve para depurar, não para publicar
        destino = args.saida or RESULTADOS / f"{nome}.json"
        registro = {
            "data": datetime.now(UTC).isoformat(timespec="seconds"),
            "sistema": args.sistema,
            "modelo": modelo.nome,
            "esforco": args.esforco or "padrão",
            "versao_prompt": VERSAO,
            "regras": asdict(regras),
            "repeticoes": args.repeticoes,
            "resumo": resumo,
            "linhas": sorted(linhas, key=lambda x: str(x["caso"])),
        }
        destino.write_text(json.dumps(registro, ensure_ascii=False, indent=1) + "\n", "utf-8")
        print("gravado:", destino)
    return 0 if args.sistema == "base" or resumo["acerto_pct"] >= 80 else 1


def main() -> None:
    leitor = argparse.ArgumentParser(prog="python -m evals", description="Avalia o agente.")
    leitor.add_argument("--grupo", choices=["dev", "reservado", "en"], default="dev")
    leitor.add_argument("--sistema", choices=["agente", "base"], default="agente")
    leitor.add_argument("--modelo", help="por exemplo openai:gpt-6.1-terra")
    leitor.add_argument("--esforco", help="esforço de raciocínio, por exemplo low ou medium")
    leitor.add_argument("--repeticoes", type=int, default=1)
    leitor.add_argument("--paralelo", type=int, default=5)
    leitor.add_argument("--casos", nargs="*", help="só estes casos, sem gravar resultado")
    leitor.add_argument("--saida", type=Path)
    leitor.add_argument("--langsmith", action="store_true", help="registra como experimento")
    args = leitor.parse_args()
    logging.getLogger("investigador").setLevel(logging.CRITICAL)  # o erro já sai na linha do caso
    try:
        codigo = asyncio.run(rodar(args))
    finally:
        wait_for_all_tracers()
    sys.exit(codigo)


if __name__ == "__main__":
    main()
