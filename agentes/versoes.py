"""Cada processamento é uma versão: edicao/<tipo>-vN. O número só aumenta."""
import json, re
from pathlib import Path
from . import caminhos

TIPOS = ("full", "rec", "short", "mid", "long", "custom")


def numero(pasta):
    r = re.search(r"-v(\d+)$", pasta.name)
    return int(r[1]) if r else 0


def pastas(raiz):
    """Da mais nova para a mais antiga (as de antes, com nome de data, ficam no fim)."""
    return sorted((p for p in (Path(raiz) / "edicao").glob("*")
                   if p.is_dir() and p.name not in ("_sistema", "previas")),
                  key=lambda p: (numero(p), p.name), reverse=True)


def nova(raiz, tipo="full"):
    n = max((numero(p) for p in pastas(raiz)), default=0) + 1
    return Path(raiz) / "edicao" / f"{tipo if tipo in TIPOS else 'full'}-v{n}"


def do_projeto(raiz, projeto, videos):
    """Versões de um projeto; a pasta edicao pode ter as de outros."""
    nomes = {Path(v).name for v in videos}
    for pasta in pastas(raiz):
        arq = caminhos.arq(pasta, "estado.json")
        if not arq.is_file():
            continue
        estado = json.loads(arq.read_text(encoding="utf-8"))
        deles = {Path(v).name for v in estado.get("videos", [])}
        if estado.get("projeto") == projeto if estado.get("projeto") else deles & nomes:
            yield pasta, estado
