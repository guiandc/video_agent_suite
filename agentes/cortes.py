"""Guarda o que ficou fora do corte, para assistir e devolver sem usar IA."""
import hashlib, json
from fractions import Fraction
from pathlib import Path
from . import resolve
from .comum import rodar

ARQUIVO = "montagem.json"


def sobras(videos, infos, clipes, frases):
    """Intervalos fora do corte que têm fala cortada ou duram 2 s ou mais."""
    lista = []
    for video, info, falas in zip(videos, infos, frases):
        fim_anterior = 0
        mantidos = sorted((c["ini"], c["fim"]) for c in clipes if c["video"] == video)
        for ini, fim in mantidos + [(info["duracao"], info["duracao"])]:
            a, b = fim_anterior, min(ini, info["duracao"])
            fim_anterior = max(fim_anterior, fim)
            if b - a < 0.3:
                continue
            dentro = [f for f in falas if a <= (f["inicio"] + f["fim"]) / 2 < b]
            cortadas = [f for f in dentro if f.get("acao") == "cortar"]
            if cortadas or b - a >= 2:
                motivos = dict.fromkeys(f.get("motivo", "") for f in cortadas)
                lista.append({"id": len(lista), "video": video, "info": info, "ini": a, "fim": b,
                              "texto": " ".join(f["texto"] for f in dentro),
                              "motivo": "; ".join(m for m in motivos if m)})
    return lista


def ler(pasta):
    arq = pasta / ARQUIVO
    if not arq.exists():
        return None
    m = json.loads(arq.read_text(encoding="utf-8"))
    for item in m["clipes"] + m["removidos"]:
        item["info"]["fps"] = Fraction(item["info"]["fps"])
    return m


def escrever(pasta, montagem):
    # default=str cobre o fps (fração) e os caminhos das músicas
    (pasta / ARQUIVO).write_text(json.dumps(montagem, ensure_ascii=False, default=str),
                                 encoding="utf-8")


def guardar(pasta, videos, infos, clipes, frases, musicas):
    escrever(pasta, {"videos": videos, "clipes": clipes, "musicas": musicas,
                     "removidos": sobras(videos, infos, clipes, frases), "restaurados": []})


def montar(m):
    """Os clipes do corte mais os devolvidos, cada um perto dos vizinhos da mesma gravação."""
    clipes, ordem = list(m["clipes"]), m["videos"]
    for r in sorted((r for r in m["removidos"] if r["id"] in m["restaurados"]),
                    key=lambda r: (ordem.index(r["video"]), r["ini"])):
        mesmo = [i for i, c in enumerate(clipes) if c["video"] == r["video"]]
        antes = [i for i in mesmo if clipes[i]["ini"] < r["ini"]]
        if antes:
            pos = max(antes, key=lambda i: clipes[i]["ini"]) + 1
        elif mesmo:
            pos = min(mesmo, key=lambda i: clipes[i]["ini"])
        else:
            pos = max((i + 1 for i, c in enumerate(clipes)
                       if ordem.index(c["video"]) < ordem.index(r["video"])), default=0)
        clipes.insert(pos, {**r, "destaques": []})
    return clipes


def alternar(pasta, numero):
    """Devolve o trecho ao vídeo, ou tira de novo, e regrava a linha do tempo."""
    m = ler(pasta)
    if numero in m["restaurados"]:
        m["restaurados"].remove(numero)
    elif any(r["id"] == numero for r in m["removidos"]):
        m["restaurados"].append(numero)
    resolve.exportar(montar(m), m["musicas"], pasta / "timeline.fcpxml")
    escrever(pasta, m)


def renomear(pasta, movidos):
    """Acompanha os vídeos que foram para a pasta processados."""
    m = ler(pasta)
    if m:
        m["videos"] = [movidos.get(v, v) for v in m["videos"]]
        for item in m["clipes"] + m["removidos"]:
            item["video"] = movidos.get(item["video"], item["video"])
        escrever(pasta, m)


def previa(cfg, pasta, numero):
    """MP4 pequeno do trecho, que o navegador consegue tocar."""
    r = next(r for r in ler(pasta)["removidos"] if r["id"] == numero)
    saida = pasta / "previas" / f"{numero}.mp4"
    if not saida.exists():
        saida.parent.mkdir(exist_ok=True)
        parcial = saida.with_name(f"{numero}.parcial.mp4")
        rodar([cfg["ffmpeg"], "-y", "-ss", f'{r["ini"]:.3f}', "-i", r["video"],
               "-t", f'{r["fim"] - r["ini"]:.3f}', "-vf", "scale=-2:480",
               "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-ac", "2", parcial])
        parcial.replace(saida)
    return saida


def revisar(pasta, numero):
    """Marca ou desmarca um corte como já revisado."""
    m = ler(pasta)
    lista = m.setdefault("revisados", [])
    lista.remove(numero) if numero in lista else lista.append(numero)
    escrever(pasta, m)


def herdar_revisados(anterior, pasta):
    """Ao montar de novo, o mesmo corte continua revisado."""
    velha, nova = ler(anterior), ler(pasta)
    if not velha or not nova:
        return
    vistos = [r for r in velha["removidos"] if r["id"] in velha.get("revisados", [])]
    nova["revisados"] = [
        r["id"] for r in nova["removidos"]
        if any(Path(v["video"]).name == Path(r["video"]).name and abs(v["ini"] - r["ini"]) < 0.5
               and abs(v["fim"] - r["fim"]) < 0.5 for v in vistos)]
    escrever(pasta, nova)


def quadro(cfg, pasta, numero):
    """Imagem do meio do trecho, para a lista."""
    r = next(r for r in ler(pasta)["removidos"] if r["id"] == numero)
    saida = pasta / "previas" / f"{numero}.jpg"
    if not saida.exists():
        saida.parent.mkdir(exist_ok=True)
        rodar([cfg["ffmpeg"], "-y", "-ss", f'{(r["ini"] + r["fim"]) / 2:.3f}', "-i", r["video"],
               "-frames:v", "1", "-vf", "scale=-2:180", saida])
    return saida


def assinatura(*dados):
    return hashlib.md5(json.dumps(dados, default=str).encode()).hexdigest()[:12]


def caminho_previa(pasta, m):
    """O nome muda quando os cortes mudam, então uma prévia velha não é reaproveitada."""
    partes = [(c["video"], c["ini"], c["fim"]) for c in montar(m)]
    return pasta / "previas" / f"video_{assinatura(partes, m['musicas'])}.mp4"


def renderizar(cfg, pasta, avisar=lambda _: None):
    """Vídeo inteiro em baixa resolução, com os cortes e a música, para assistir na tela."""
    m = ler(pasta)
    final = caminho_previa(pasta, m)
    if final.exists():
        return final
    final.parent.mkdir(exist_ok=True)
    clipes, partes = montar(m), []
    for n, c in enumerate(clipes, 1):
        avisar(f"Gerando a prévia: trecho {n} de {len(clipes)}...")
        parte = final.parent / f"parte_{assinatura(c['video'], c['ini'], c['fim'])}.mp4"
        if not parte.exists():
            som = c["info"]["canais"]
            mudo = [] if som else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            parcial = parte.with_name("parcial_" + parte.name)
            rodar([cfg["ffmpeg"], "-y", "-ss", f'{c["ini"]:.3f}', "-i", c["video"], *mudo,
                   "-t", f'{c["fim"] - c["ini"]:.3f}', "-map", "0:v:0",
                   "-map", "0:a:0" if som else "1:a:0", "-vf",
                   "scale=854:480:force_original_aspect_ratio=decrease,"
                   "pad=854:480:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30",
                   "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-ar", "48000", "-ac", "2", parcial])
            parcial.replace(parte)
        partes.append(parte)
    lista = final.parent / "partes.txt"
    # caminho completo: com nome relativo, o ffmpeg se perde em pastas com "#" (ex.: #1)
    lista.write_text("".join("file '{}'\n".format(p.resolve().as_posix().replace("'", "'\\''"))
                             for p in partes), encoding="utf-8")
    junto = final.parent / "junto.mp4"
    rodar([cfg["ffmpeg"], "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", junto])
    musicas, parcial = m["musicas"], final.with_name("parcial_" + final.name)
    if musicas:
        entradas = [x for mu in musicas for x in ("-i", mu["arquivo"])]
        filtros = [f"[{i}:a]adelay={int(mu['inicio'] * 1000)}:all=1[m{i}]"
                   for i, mu in enumerate(musicas, 1)]
        mistura = "[0:a]" + "".join(f"[m{i}]" for i in range(1, len(musicas) + 1))
        filtros.append(f"{mistura}amix=inputs={len(musicas) + 1}:duration=first:normalize=0[a]")
        rodar([cfg["ffmpeg"], "-y", "-i", junto, *entradas, "-filter_complex", ";".join(filtros),
               "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
               "-movflags", "+faststart", parcial])
        parcial.replace(final)
    else:
        junto.replace(final)
    return final
