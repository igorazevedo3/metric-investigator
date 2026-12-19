"""Investiga pelo terminal.

uv run --env-file ../.env python -m investigador.agente.cli cenarios/checkout-mobile
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from langchain_core.runnables import RunnableConfig
from langchain_core.tracers.langchain import wait_for_all_tracers

from investigador.agente.estado import Estado
from investigador.agente.grafo import Decisao, HipoteseRevisada, montar_grafo, retomar
from investigador.agente.mensagens import MOTIVOS
from investigador.agente.modelo import ModeloLangChain
from investigador.agente.prompts import VERSAO
from investigador.agente.regras import Regras
from investigador.armazenamento import abrir_checkpointer
from investigador.config import Config
from investigador.dados.base import ErroDeDados, carregar

PERGUNTAS = {
    "pt": "Por que a conversão caiu na última semana?",
    "en": "Why did conversion drop last week?",
}


def _perguntar_decisao(propostas: list[dict[str, Any]], aprovar: bool) -> Decisao:
    print("\nHipóteses:")
    for p in propostas:
        print(f"  {p['id']}. {p['descricao']}")
    todas = [HipoteseRevisada(id=p["id"], descricao=p["descricao"]) for p in propostas]
    if aprovar:
        return Decisao(acao="aprovar", hipoteses=todas)
    print("Enter aprova todas. 'c' cancela. Ou liste as que ficam, por exemplo: H1 H3")
    resposta = input("> ").strip()
    if resposta.lower() == "c":
        return Decisao(acao="cancelar")
    mantidas = {i.upper() for i in resposta.split()}
    if mantidas:
        todas = [h for h in todas if h.id in mantidas]
    nova = input("Quer incluir uma hipótese sua? Escreva, ou Enter para seguir: ").strip()
    if nova:
        todas.append(HipoteseRevisada(descricao=nova[:200]))
    return Decisao(acao="aprovar", hipoteses=todas)


async def investigar(args: argparse.Namespace) -> None:
    dados = carregar(args.cenario)
    modelo, regras = ModeloLangChain(args.modelo), Regras()
    config = Config(database_url=None, sqlite_path=Path(".estado/estado.sqlite"))
    alvo: RunnableConfig = {
        "configurable": {"thread_id": str(uuid4())},
        "run_name": "investigacao",
        "metadata": {
            "cenario": args.cenario.name,
            "idioma": args.idioma,
            "modelo": modelo.nome,
            "versao_prompt": VERSAO,
        },
    }
    inicio = time.monotonic()
    entrada: Any = {"pergunta": args.pergunta or PERGUNTAS[args.idioma], "idioma": args.idioma}
    async with abrir_checkpointer(config) as salvador:
        usadas = 0
        while entrada is not None:
            grafo = montar_grafo(dados, modelo, regras, salvador, usadas)
            async for evento in grafo.astream(entrada, alvo, stream_mode="custom"):
                if evento["tipo"] == "etapa":
                    print("·", *evento["dados"].values())
            estado = await grafo.aget_state(alvo)
            entrada = None
            if estado.next:
                usadas = estado.values["uso"].chamadas
                propostas = estado.tasks[0].interrupts[0].value["hipoteses"]
                entrada = retomar(_perguntar_decisao(propostas, args.aprovar))
    _mostrar(estado.values, args.idioma)  # type: ignore[arg-type]
    print(f"Tempo: {time.monotonic() - inicio:.0f} s")


def _mostrar(estado: Estado, idioma: Any) -> None:
    relatorio = estado["relatorio"]
    print(f"\n== {relatorio.titulo}\n[{relatorio.desfecho}] {relatorio.resumo}")
    for causa in relatorio.causas:
        print(f"\n{causa.papel}, {100 * causa.peso:.0f}%: ", end="")
        print(relatorio.explicacoes[causa.hipotese_id])
    descricoes = {h.id: h.descricao for h in estado.get("hipoteses", [])}
    for a in relatorio.avaliacoes:
        alvo = f" [{a.segmento}]" if a.segmento else ""
        print(f"- {a.hipotese_id} {descricoes[a.hipotese_id]}{alvo}: {MOTIVOS[a.motivo][idioma]}")
    for passo in relatorio.proximos_passos:
        print(f"> {passo}")
    uso = estado["uso"]
    print(
        f"\nLLM: {uso.chamadas} chamadas, {uso.tokens_entrada} tokens de entrada, "
        f"{uso.tokens_saida} de saída, US$ {uso.custo_usd:.4f}"
    )


def main() -> None:
    leitor = argparse.ArgumentParser(description="Investiga por que uma métrica mudou.")
    leitor.add_argument("cenario", type=Path)
    leitor.add_argument("pergunta", nargs="?")
    leitor.add_argument("--idioma", choices=["pt", "en"], default="pt")
    leitor.add_argument("--modelo", help="por exemplo openai:gpt-6.2-sol")
    leitor.add_argument("--aprovar", action="store_true", help="aprova todas as hipóteses")
    args = leitor.parse_args()
    try:
        asyncio.run(investigar(args))
    except ErroDeDados as erro:
        sys.exit(f"Corrija antes de investigar:\n{erro}")
    finally:
        wait_for_all_tracers()


if __name__ == "__main__":
    main()
