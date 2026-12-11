"""Sai com código 0 se os dados mudaram de verdade (ignora só a data da coleta)."""
import json
import sys

IGNORAR = {"gerado_em", "coleta"}


def carregar(caminho):
    try:
        d = json.load(open(caminho, encoding="utf-8"))
    except Exception:
        return None
    return {k: v for k, v in d.items() if k not in IGNORAR}


sys.exit(0 if carregar(sys.argv[1]) != carregar(sys.argv[2]) else 1)
