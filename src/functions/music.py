"""Músicas de fundo. O volume, a repetição e o ritmo são código; a IA só julga o clima das
partes, e só quando há músicas marcadas para momentos diferentes."""
import array, hashlib, json, math, re, statistics
from pathlib import Path
from utils import progress
from core import paths
from utils.common import rodar, perguntar_ia, entrada_audio
from functions.chapters import marcar_capitulos

EXTENSOES = (".mp3", ".wav", ".flac", ".m4a", ".ogg")
MOMENTOS = {"auto": "Automático", "tranquilo": "Tranquilo", "animado": "Animado",
            "triste": "Triste", "tensao": "Tensão"}
VOLUME = 50  # o meio da barra é o nível de config.json ("volume_musica_lufs")

SISTEMA = """Você escolhe o clima da trilha de um vídeo. Recebe partes numeradas, cada uma com o
volume da gravação e um trecho do que foi falado. Para cada parte, escolha um destes momentos:
{opcoes}. Julgue pelo que foi falado, sem inventar acontecimentos.
Responda só com JSON: {{"momentos": ["um para cada parte, na ordem"]}}"""


def na_pasta(pasta):
    return sorted(p for p in Path(pasta).rglob("*") if p.suffix.lower() in EXTENSOES)


def energia(cfg, arq, inicio=0, dur=None, audio=()):
    """Volume (RMS) a cada 0,1 s."""
    cmd = [cfg["ffmpeg"], "-v", "error", "-ss", f"{inicio:.3f}"]
    if dur:
        cmd += ["-t", f"{dur:.3f}"]
    pcm = rodar(cmd + ["-i", arq, "-vn", *audio, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"])
    a = array.array("h", pcm[:len(pcm) // 2 * 2])
    return [math.sqrt(sum(x * x for x in a[i:i + 800]) / 800) for i in range(0, len(a) - 799, 800)]


def agitacao(e):
    """Quanto o volume oscila: batida marcada dá valor alto, som contínuo dá baixo."""
    if len(e) < 2 or not sum(e):
        return 0.0
    return sum(abs(b - a) for a, b in zip(e, e[1:])) / sum(e)


def loudness(cfg, arq):
    """Volume percebido do arquivo inteiro, em LUFS. None se for só silêncio."""
    saida = rodar([cfg["ffmpeg"], "-v", "error", "-i", arq, "-vn", "-af",
                   "ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.I:file=-",
                   "-f", "null", "-"]).decode("utf-8", "replace")
    achados = re.findall(r"lavfi\.r128\.I=(-?\d+(?:\.\d+)?)", saida)
    valor = float(achados[-1]) if achados else -70.0
    return valor if valor > -69 else None


def alvo_lufs(cfg, volume):
    return cfg["volume_musica_lufs"] + (volume - VOLUME) * 0.4


def intensidades(cfg, clipes, partes):
    """Volume em dB de cada parte do vídeo (voz e ambiente) e o que foi falado nela."""
    soma = [[0.0, 0] for _ in partes]
    falas = [[] for _ in partes]
    pos = 0.0
    for c in clipes:
        i = max(n for n, p in enumerate(partes) if p["t"] <= pos + 0.001)
        if c.get("fala"):
            falas[i].append(c["fala"])
        if c["info"]["canais"]:
            e = energia(cfg, c["video"], c["ini"], c["fim"] - c["ini"],
                        entrada_audio(cfg, c["video"]))
            soma[i][0] += sum(x * x for x in e)
            soma[i][1] += len(e)
        pos += c["fim"] - c["ini"]
    return ([10 * math.log10(s / n) if n and s else None for s, n in soma],
            [" ".join(f) for f in falas])


def amostra(texto, limite):
    """Começo, meio e fim, para caber no contexto sem olhar só o início."""
    if len(texto) <= limite:
        return texto
    n = limite // 3
    meio = (len(texto) - n) // 2
    return " ... ".join((texto[:n], texto[meio:meio + n], texto[-n:]))


def classificar(cfg, niveis, falas, opcoes):
    """Um pedido à IA para o vídeo inteiro. A resposta fica guardada no cache."""
    limite = max(200, 9000 // len(falas))
    usuario = "\n".join(f"{n}. volume {v} | fala: {amostra(f, limite) or '(sem fala)'}"
                        for n, (v, f) in enumerate(zip(niveis, falas), 1))
    sistema = SISTEMA.format(opcoes=", ".join(opcoes))
    guardado = None
    if cfg.get("cache"):
        chave = hashlib.sha1((sistema + usuario + cfg.get("pedido", "")).encode()).hexdigest()
        guardado = Path(cfg["cache"]) / f"{chave}.momentos.json"
        if guardado.is_file():
            return json.loads(guardado.read_text(encoding="utf-8"))
    resposta = perguntar_ia(cfg, sistema, usuario)
    try:
        lidos = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))["momentos"]
        lidos = [str(m).strip().lower().replace("ã", "a") for m in lidos]
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        lidos = []
    if len(lidos) != len(falas) or any(m not in opcoes for m in lidos):
        raise RuntimeError("A IA não devolveu um momento válido para cada parte.")
    if guardado:
        guardado.parent.mkdir(parents=True, exist_ok=True)
        guardado.write_text(json.dumps(lidos), encoding="utf-8")
    return lidos


def planejar(cfg, musicas, niveis, falas):
    """-> (momento de cada parte, músicas que servem a cada momento em ordem de preferência,
    aviso para o dono)"""
    if all(m["momento"] == "auto" for m in musicas):  # só pela onda sonora, sem IA
        ordem = sorted(musicas, key=lambda m: m["agitacao"])  # da mais calma à mais agitada
        meio = {"calma": 0, "média": (len(ordem) - 1) // 2, "agitada": len(ordem) - 1}
        return niveis, {nivel: sorted(ordem, key=lambda m: abs(ordem.index(m) - i))
                        for nivel, i in meio.items()}, ""
    # as automáticas viram tranquilas ou animadas pela onda sonora
    autos = sorted((m for m in musicas if m["momento"] == "auto"), key=lambda m: m["agitacao"])
    for i, m in enumerate(autos):
        m["momento"] = "tranquilo" if i < (len(autos) + 1) // 2 else "animado"
    grupos = {}
    for m in musicas:
        grupos.setdefault(m["momento"], []).append(m)
    opcoes = list(grupos)
    if len(opcoes) == 1:
        return opcoes * len(niveis), grupos, ""
    aviso, momentos = "", None
    if cfg.get("usar_ia"):
        try:
            progress.passo("Escolhendo o clima das músicas")
            momentos = classificar(cfg, niveis, falas, opcoes)
        except progress.Cancelado:
            raise
        except RuntimeError as erro:
            aviso = f"Músicas escolhidas só pelo volume: {erro} Reprocesse para tentar de novo."
    if not momentos:
        def pelo_volume(nivel):
            ordem = ("animado", "tensao") if nivel == "agitada" else ("tranquilo", "animado")
            return next((m for m in ordem if m in grupos), opcoes[0])
        momentos = [pelo_volume(n) for n in niveis]
    return momentos, grupos, aviso


def preencher(trechos, grupos, total):
    """Música que não pode repetir toca no máximo uma vez; o que sobrar vai para a próxima
    que servir ou fica em silêncio. -> (faixas, silêncios)"""
    usos, faixas, silencios = {}, [], []
    for i, t in enumerate(trechos):
        pos = t["inicio"]
        fim = trechos[i + 1]["inicio"] if i + 1 < len(trechos) else total
        while fim - pos > 1:
            livres = [m for m in grupos[t["momento"]]
                      if m["repetir"] or not usos.get(m["id"])]
            if not livres:
                silencios.append((pos, fim, t["momento"]))
                break
            if t["momento"] not in ("calma", "média", "agitada"):  # alterna as do mesmo momento
                livres.sort(key=lambda m: usos.get(m["id"], 0))
            m = livres[0]
            usos[m["id"]] = usos.get(m["id"], 0) + 1
            dur = fim - pos if m["repetir"] else min(fim - pos, m["duracao"])
            faixas.append({"musica": m, "inicio": pos, "dur": dur, "nivel": t["momento"]})
            pos += dur
    return faixas, silencios


def aplicar(cfg, clipes, sons, pasta):
    """Cobre o vídeo com música baixa. sons = {"volume": 0 a 100, "musicas": [as marcadas]}.
    -> (faixas geradas, linhas para o relatório, aviso para o dono)"""
    musicas = []
    for m in sons["musicas"]:
        progress.verificar()
        e = energia(cfg, m["arquivo"])
        if e:
            musicas.append({**m, "agitacao": agitacao(e), "duracao": len(e) / 10})
    if not musicas:
        print("  nenhuma música marcada; o vídeo fica sem trilha")
        return [], [], ""
    total = sum(c["fim"] - c["ini"] for c in clipes)
    partes = marcar_capitulos(clipes, minimo=90)
    db, falas = intensidades(cfg, clipes, partes)
    validos = [d for d in db if d is not None]
    normal = statistics.median(validos) if validos else 0
    difs = [0 if d is None else d - normal for d in db]
    niveis = ["calma" if d < -4 else "agitada" if d > 4 else "média" for d in difs]
    momentos, grupos, aviso = planejar(cfg, musicas, niveis, falas)
    trechos = []  # só troca quando o momento muda
    for parte, momento in zip(partes, momentos):
        if not trechos or trechos[-1]["momento"] != momento:
            trechos.append({"momento": momento, "inicio": parte["t"]})
    faixas, silencios = preencher(trechos, grupos, total)
    alvo, medidas, saida = alvo_lufs(cfg, sons["volume"]), {}, []
    # nome novo a cada vez: uma linha do tempo já importada continua com as músicas dela
    vez = 1
    while any(paths.musicas(pasta).glob(f"trilha{vez}_*.wav")):
        vez += 1
    for i, t in enumerate(faixas):
        m, dur = t["musica"], t["dur"]
        if m["id"] not in medidas:
            medidas[m["id"]] = loudness(cfg, m["arquivo"])
        ganho = 0 if medidas[m["id"]] is None else alvo - medidas[m["id"]]
        fade = min(2, dur / 3)
        wav = paths.musicas(pasta, True) / f"trilha{vez}_{i + 1:02d}.wav"
        rodar([cfg["ffmpeg"], "-y", *(["-stream_loop", "-1"] if m["repetir"] else []),
               "-i", m["arquivo"], "-t", f"{dur:.3f}", "-vn", "-af",
               f"volume={ganho:.2f}dB,alimiter=limit=0.5:level=false,"
               f"afade=t=in:d={fade:.3f},afade=t=out:st={dur - fade:.3f}:d={fade:.3f}",
               "-ar", "48000", "-ac", "2", wav])
        saida.append({"arquivo": wav, "inicio": t["inicio"], "dur": dur,
                      "nome": m["nome"], "nivel": t["nivel"]})
    linhas = [f'- música {s["nome"]} a partir de {s["inicio"]:.0f}s '
              f'({MOMENTOS.get(s["nivel"], s["nivel"]).lower()})' for s in saida]
    linhas += [f"- sem música de {a:.0f}s a {b:.0f}s: as que serviam não podem repetir"
               for a, b, _ in silencios]
    if aviso:
        linhas.append(f"- aviso: {aviso}")
    return saida, linhas, aviso
