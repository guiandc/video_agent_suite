"""Sem IA: compara a onda sonora de cada parte do vídeo com a das músicas."""
import array, math, statistics
from pathlib import Path
from .comum import rodar
from .redator import marcar_capitulos
from . import caminhos

EXTENSOES = (".mp3", ".wav", ".flac", ".m4a", ".ogg")


def energia(cfg, arq, inicio=0, dur=None):
    """Volume (RMS) a cada 0,1 s."""
    cmd = [cfg["ffmpeg"], "-v", "error", "-ss", f"{inicio:.3f}"]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    pcm = rodar(cmd + ["-i", arq, "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"])
    a = array.array("h", pcm[:len(pcm) // 2 * 2])
    return [math.sqrt(sum(x * x for x in a[i:i + 800]) / 800) for i in range(0, len(a) - 799, 800)]


def agitacao(cfg, musica):
    """Quanto o volume oscila: batida marcada dá valor alto, som contínuo dá baixo."""
    e = energia(cfg, musica)
    if len(e) < 2 or not sum(e):
        return 0.0
    return sum(abs(b - a) for a, b in zip(e, e[1:])) / sum(e)


def intensidades(cfg, clipes, partes):
    """Volume em dB de cada parte do vídeo (voz e ambiente)."""
    soma = [[0.0, 0] for _ in partes]
    pos = 0.0
    for c in clipes:
        i = max(n for n, p in enumerate(partes) if p["t"] <= pos + 0.001)
        if c["info"]["canais"]:
            e = energia(cfg, c["video"], c["ini"], c["fim"] - c["ini"])
            soma[i][0] += sum(x * x for x in e)
            soma[i][1] += len(e)
        pos += c["fim"] - c["ini"]
    return [10 * math.log10(s / n) if n and s else None for s, n in soma]


def aplicar(cfg, clipes, pasta_musicas, pasta):
    """Cobre o vídeo com música baixa. Só troca quando a intensidade muda bastante."""
    musicas = [p for p in Path(pasta_musicas).rglob("*") if p.suffix.lower() in EXTENSOES]
    if not musicas:
        print("  sem músicas na pasta; pulei")
        return []
    musicas.sort(key=lambda m: agitacao(cfg, m))  # da mais calma à mais agitada
    total = sum(c["fim"] - c["ini"] for c in clipes)
    partes = marcar_capitulos(clipes, minimo=90)
    db = intensidades(cfg, clipes, partes)
    validos = [d for d in db if d is not None]
    normal = statistics.median(validos) if validos else 0
    trechos = []
    for parte, d in zip(partes, db):
        dif = 0 if d is None else d - normal
        nivel = "calma" if dif < -4 else "agitada" if dif > 4 else "média"
        m = {"calma": 0, "média": (len(musicas) - 1) // 2, "agitada": len(musicas) - 1}[nivel]
        if not trechos or trechos[-1]["m"] != m:
            trechos.append({"m": m, "inicio": parte["t"], "nivel": nivel})
    saida = []
    for i, t in enumerate(trechos):
        fim = trechos[i + 1]["inicio"] if i + 1 < len(trechos) else total
        dur = fim - t["inicio"]
        fade = min(2, dur / 3)
        wav = caminhos.musicas(pasta, True) / f"musica_{i + 1:02d}.wav"
        rodar([cfg["ffmpeg"], "-y", "-stream_loop", "-1", "-i", musicas[t["m"]], "-t",
               f"{dur:.3f}", "-vn", "-af",
               f"loudnorm=I={cfg['volume_musica_lufs']}:TP=-6,afade=t=in:d={fade:.3f},"
               f"afade=t=out:st={dur - fade:.3f}:d={fade:.3f}",
               "-ar", "48000", "-ac", "2", wav])
        saida.append({"arquivo": wav, "inicio": t["inicio"], "dur": dur,
                      "nome": musicas[t["m"]].name, "nivel": t["nivel"]})
    return saida
