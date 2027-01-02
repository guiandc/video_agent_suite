"""A trilha é processada à parte: usa os cortes prontos e não mexe no vídeo."""
from utils import progress
from core import paths
from functions import cuts, music, fcpxml

TITULO = "\n## Trilha\n"


def _duracao(clipes):
    return sum(c["fim"] - c["ini"] for c in clipes)


def _escolhas(sons):
    """O que muda o resultado: volume e as músicas marcadas."""
    return {"volume": sons["volume"], "musicas": sorted(
        [str(m["id"]), m["momento"], bool(m["repetir"])] for m in sons["musicas"])}


def situacao(pasta, sons):
    """"" sem cortes prontos, "sem" trilha, "feita" ou "velha" (cortes ou escolhas mudaram)."""
    m = cuts.ler(pasta) if pasta else None
    if not m:
        return ""
    feita = m.get("trilha")
    if not feita:  # versões de antes já saíam com a música
        return "feita" if m.get("musicas") else "sem"
    igual = abs(feita["duracao"] - _duracao(cuts.montar(m))) < 0.5 \
        and feita["sons"] == _escolhas(sons)
    return "feita" if igual else "velha"


def processar(cfg, pasta, sons):
    """Gera as músicas e regrava a linha do tempo. -> aviso para o dono"""
    m = cuts.ler(pasta)
    if not m:
        raise RuntimeError("Processe o vídeo primeiro: a trilha é montada sobre os cortes.")
    clipes = cuts.montar(m)
    for c in clipes:
        c.setdefault("fala", c.get("texto", ""))
    cfg = {**cfg, "ouvir": m.get("ouvir", [0])}
    musicas, linhas, aviso = music.aplicar(cfg, clipes, sons, pasta)
    progress.passo("Gravando a linha do tempo")
    fcpxml.exportar(clipes, musicas, paths.arq(pasta, "timeline.fcpxml", True))
    m.update(musicas=musicas, trilha={"duracao": _duracao(clipes), "sons": _escolhas(sons)})
    cuts.escrever(pasta, m)
    arq = paths.arq(pasta, "relatorio.md", True)
    antes = arq.read_text(encoding="utf-8").split(TITULO)[0] if arq.exists() else "# Relatório"
    arq.write_text(antes.rstrip("\n") + "\n" + TITULO
                   + "\n".join(linhas or ["- sem música"]) + "\n", encoding="utf-8")
    return aviso
