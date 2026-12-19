"""Confere uma pasta de cenário: `python -m investigador.dados.validar cenarios/minha-loja`."""

import sys
from pathlib import Path

from investigador.dados.base import validar

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: python -m investigador.dados.validar PASTA")
    problemas = validar(Path(sys.argv[1]))
    if problemas:
        sys.exit("Corrija antes de investigar:\n" + "\n".join(f"- {p}" for p in problemas))
    print("Tudo certo: o cenário pode ser investigado.")
