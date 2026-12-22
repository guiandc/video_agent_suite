"""Sem IA: acha os vídeos e ordena pela data de gravação."""
import json
from datetime import datetime
from pathlib import Path
from .comum import rodar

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
        arquivos += [p for p in e.iterdir() if p.suffix.lower() in EXTENSOES] if e.is_dir() else [e]
    return sorted((str(a.resolve()) for a in arquivos), key=lambda a: (quando(cfg, a), a))
