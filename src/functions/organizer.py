"""Sem IA: acha os vídeos e ordena pela data de gravação."""
import json
from datetime import datetime
from pathlib import Path
from utils.common import rodar

EXTENSOES = (".mp4", ".mov", ".mkv", ".m4v", ".avi", ".mts")


def quando(cfg, arq):
    d = json.loads(rodar([cfg["ffprobe"], "-v", "error", "-show_entries",
                          "format_tags=creation_time", "-of", "json", arq]))
    data = d.get("format", {}).get("tags", {}).get("creation_time")
    if data:
        return datetime.fromisoformat(data.replace("Z", "+00:00")).timestamp()
    print(f"  aviso: {Path(arq).name} sem data de gravação; usei a data do arquivo")
    return Path(arq).stat().st_mtime


def listar(cfg, entradas):
    arquivos = []
    for e in map(Path, entradas):
        if not e.is_dir():
            arquivos.append(e)
            continue
        for pasta in (e, e / "processados"):  # os já processados continuam no projeto
            if pasta.is_dir():
                arquivos += [p for p in pasta.iterdir() if p.suffix.lower() in EXTENSOES]
    return sorted((str(a.resolve()) for a in arquivos), key=lambda a: (quando(cfg, a), a))
