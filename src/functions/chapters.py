"""Capítulos do vídeo: marcação e horários, sem IA."""


def marcar_capitulos(clipes, minimo=45):
    """Os horários vêm da linha do tempo, nunca da IA."""
    total = sum(c["fim"] - c["ini"] for c in clipes)
    caps, pos = [], 0.0
    for c in clipes:
        if not caps or (pos - caps[-1]["t"] >= minimo and total - pos >= 10):
            caps.append({"t": pos, "conteudo": ""})
        caps[-1]["conteudo"] += f' {c["fala"] or c["visao"]}'
        pos += c["fim"] - c["ini"]
    return caps


def hora(s):
    h, resto = divmod(int(s), 3600)
    m, s = divmod(resto, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
