"""Quem pode gastar a chave da demo, e de quem é cada investigação."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any, Literal, Protocol
from uuid import uuid4

import aiosqlite
from psycopg import AsyncConnection
from psycopg.rows import DictRow

from investigador.armazenamento import conectar_postgres, preparar_sqlite
from investigador.config import Config

Codigo = Literal["ja_usou", "muitas_tentativas", "teto_diario", "muitas_proprias"]
PROPRIA = "propria"  # situação de quem paga com a própria chave: não conta nos limites da demo
TRAVA = 5_071_919  # número fixo e arbitrário, que identifica esta trava no Postgres

# Datas em segundos desde 1970: o mesmo SQL serve para SQLite e Postgres.
TABELA = """create table if not exists investigacoes (
    id text primary key,
    visitante text not null,
    ip_hash text not null,
    cenario text not null,
    situacao text not null,
    criada_em double precision not null,
    decidida_em double precision
)"""


@dataclass(frozen=True)
class Limites:
    por_pessoa: int = 1
    tentativas: int = 3  # perguntas recusadas por escopo, que não gastam a execução
    por_dia: int = 30
    chamadas_por_dia: int = 90  # inclui as recusadas, que também custam uma chamada
    # Com a chave do visitante, o gasto não é da demo. O teto só protege o banco e o servidor.
    proprias_por_pessoa: int = 20
    proprias_por_dia: int = 300
    validade_s: float = 24 * 3600
    reserva_s: float = 600  # função derrubada no meio não pode prender a pessoa


class Recusa(Exception):
    def __init__(self, codigo: Codigo) -> None:
        self.codigo = codigo
        super().__init__(codigo)


class _Banco(Protocol):
    async def executar(self, comando: str, valores: Sequence[Any] = ()) -> list[dict[str, Any]]: ...

    def exclusivo(self) -> Any: ...


class _SQLite:
    def __init__(self, conexao: aiosqlite.Connection) -> None:
        self.conexao = conexao

    async def executar(self, comando: str, valores: Sequence[Any] = ()) -> list[dict[str, Any]]:
        async with self.conexao.execute(comando, valores) as cursor:
            return [dict(linha) for linha in await cursor.fetchall()]

    @asynccontextmanager
    async def exclusivo(self) -> AsyncIterator[None]:
        await self.conexao.execute("begin immediate")
        try:
            yield
        except BaseException:
            await self.conexao.execute("rollback")
            raise
        await self.conexao.execute("commit")


class _Postgres:
    def __init__(self, conexao: AsyncConnection[DictRow]) -> None:
        self.conexao = conexao

    async def executar(self, comando: str, valores: Sequence[Any] = ()) -> list[dict[str, Any]]:
        cursor = await self.conexao.execute(comando.replace("?", "%s").encode(), valores)
        return await cursor.fetchall() if cursor.description else []

    @asynccontextmanager
    async def exclusivo(self) -> AsyncIterator[None]:
        async with self.conexao.transaction():
            await self.executar("select pg_advisory_xact_lock(?)", [TRAVA])
            yield


class Registro:
    def __init__(self, banco: _Banco, limites: Limites, agora: Callable[[], float]) -> None:
        self.banco = banco
        self.limites = limites
        self.agora = agora

    async def reservar(
        self, visitante: str, ip_hash: str, cenario: str, *, limitar: bool, propria: bool = False
    ) -> str:
        """Conta e grava sob a mesma trava: duas requisições juntas não passam as duas."""
        ident = str(uuid4())
        async with self.banco.exclusivo():
            if limitar:
                await self._conferir(visitante, ip_hash, propria)
            await self.banco.executar(
                "insert into investigacoes (id, visitante, ip_hash, cenario, situacao, criada_em)"
                " values (?, ?, ?, ?, ?, ?)",
                [
                    ident,
                    visitante,
                    ip_hash,
                    cenario,
                    PROPRIA if propria else "reservada",
                    self.agora(),
                ],
            )
        return ident

    async def _conferir(self, visitante: str, ip_hash: str, propria: bool) -> None:
        agora, limites = self.agora(), self.limites
        linhas = await self.banco.executar(
            "select visitante, ip_hash, situacao, criada_em from investigacoes where criada_em > ?",
            [agora - limites.validade_s],
        )
        linhas = [x for x in linhas if (x["situacao"] == PROPRIA) == propria]
        minhas = [x for x in linhas if x["visitante"] == visitante or x["ip_hash"] == ip_hash]
        if propria:
            if (
                len(minhas) >= limites.proprias_por_pessoa
                or len(linhas) >= limites.proprias_por_dia
            ):
                raise Recusa("muitas_proprias")
            return
        gastas = [x for x in linhas if x["situacao"] != "devolvida"]
        usadas = [
            x
            for x in minhas
            if x["situacao"] == "confirmada"
            or (x["situacao"] == "reservada" and x["criada_em"] > agora - limites.reserva_s)
        ]
        if len(usadas) >= limites.por_pessoa:
            raise Recusa("ja_usou")
        if len(minhas) - len(usadas) >= limites.tentativas:
            raise Recusa("muitas_tentativas")
        if len(gastas) >= limites.por_dia or len(linhas) >= limites.chamadas_por_dia:
            raise Recusa("teto_diario")

    async def confirmar(self, ident: str) -> None:
        await self._mudar(ident, "confirmada")

    async def devolver(self, ident: str) -> None:
        await self._mudar(ident, "devolvida")

    async def _mudar(self, ident: str, situacao: str) -> None:
        await self.banco.executar(
            "update investigacoes set situacao = ? where id = ? and situacao = 'reservada'",
            [situacao, ident],
        )

    async def buscar(self, ident: str, visitante: str) -> dict[str, Any] | None:
        linhas = await self.banco.executar(
            "select cenario, situacao, decidida_em from investigacoes"
            " where id = ? and visitante = ? and criada_em > ?",
            [ident, visitante, self.agora() - self.limites.validade_s],
        )
        return linhas[0] if linhas else None

    async def decidir(self, ident: str) -> bool:
        """Verdadeiro só para a primeira decisão, mesmo com duas ao mesmo tempo."""
        linhas = await self.banco.executar(
            "update investigacoes set decidida_em = ?"
            " where id = ? and decidida_em is null returning id",
            [self.agora(), ident],
        )
        return bool(linhas)

    async def vencidas(self) -> list[str]:
        linhas = await self.banco.executar(
            "select id from investigacoes where criada_em <= ? order by criada_em limit 20",
            [self.agora() - self.limites.validade_s],
        )
        return [x["id"] for x in linhas]

    async def apagar(self, ident: str) -> None:
        await self.banco.executar("delete from investigacoes where id = ?", [ident])


@asynccontextmanager
async def abrir_registro(
    config: Config, limites: Limites | None = None, agora: Callable[[], float] = time.time
) -> AsyncIterator[Registro]:
    """Conexão curta e separada da do LangGraph, que fica ocupada durante a investigação."""
    limites = limites or Limites()
    if config.database_url:
        async with conectar_postgres(config) as conexao:
            yield Registro(_Postgres(conexao), limites, agora)
    else:
        preparar_sqlite(config.sqlite_path)
        async with aiosqlite.connect(
            config.sqlite_path, isolation_level=None, timeout=10
        ) as arquivo:
            arquivo.row_factory = aiosqlite.Row
            await arquivo.execute(TABELA)
            yield Registro(_SQLite(arquivo), limites, agora)
