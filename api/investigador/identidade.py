"""Reconhece a mesma pessoa sem cadastro: cookie assinado e hash do IP. O IP puro não sai daqui."""

from __future__ import annotations

import hmac
from hashlib import sha256
from ipaddress import IPv6Address, ip_address, ip_network
from uuid import uuid4

from fastapi import Request, Response

from investigador.armazenamento import ErroDeConfiguracao
from investigador.config import Config

COOKIE = "mi_visitante"
SEGREDO_LOCAL = "somente-para-uso-local"
TAMANHO_MINIMO = 32


def _assinar(config: Config, uso: str, texto: str) -> str:
    segredo = config.segredo or SEGREDO_LOCAL
    if config.limites_ativos and (not config.segredo or len(segredo) < TAMANHO_MINIMO):
        raise ErroDeConfiguracao(
            f"Defina SEGREDO_DEMO com pelo menos {TAMANHO_MINIMO} caracteres para usar os limites."
        )
    return hmac.new(segredo.encode(), f"{uso}:{texto}".encode(), sha256).hexdigest()


def ler_visitante(config: Config, request: Request) -> str | None:
    """O visitante do cookie, ou None se não houver cookie ou se ele foi alterado."""
    ident, _, assinatura = request.cookies.get(COOKIE, "").partition(".")
    esperada = _assinar(config, "cookie", ident)
    valida = hmac.compare_digest(assinatura.encode(), esperada.encode())
    return ident if ident and valida else None


def novo_visitante() -> str:
    return uuid4().hex


def gravar_cookie(config: Config, resposta: Response, visitante: str) -> None:
    resposta.set_cookie(
        COOKIE,
        f"{visitante}.{_assinar(config, 'cookie', visitante)}",
        max_age=24 * 3600,
        path="/api",
        httponly=True,
        samesite="lax",
        secure=config.na_vercel,
    )


def hash_do_ip(config: Config, request: Request) -> str:
    """Só a Vercel garante o cabeçalho. Fora dela, qualquer um poderia inventar um IP."""
    bruto = request.client.host if request.client else ""
    if config.na_vercel:
        bruto = request.headers.get("x-forwarded-for", bruto).split(",")[0].strip()
    try:
        endereco = ip_address(bruto)
    except ValueError:
        return _assinar(config, "ip", "desconhecido")
    if isinstance(endereco, IPv6Address):
        # Uma única casa recebe um bloco /64 inteiro de endereços.
        bruto = str(ip_network(f"{endereco}/64", strict=False))
    return _assinar(config, "ip", bruto)
