"""Guarda o que ficou fora do corte, para assistir e devolver sem usar IA."""
import json
import re
from fractions import Fraction
from pathlib import Path
from core import paths
from functions import fcpxml
from utils.common import rodar, entrada_audio

ARQUIVO = "montagem.json"


def melhores(m):
    """Os takes que perderam o lugar para um cortado que o dono escolheu."""
    return [{"video": r["melhor"]["video"], "ini": r["melhor"]["corte"][0], "fim": r["melhor"]["corte"][1]}
            for r in m["removidos"] if str(r["id"]) in m.get("trocas", {})]


def usadas(m):
    """As tentativas que o dono pôs no vídeo no lugar da escolhida pelo programa."""
    return [{**r, **r["tentativas"][m["trocas"][str(r["id"])]]}
            for r in m["removidos"] if str(r["id"]) in m.get("trocas", {})]


def decisoes(pasta):
    """O que o dono já decidiu numa versão: trechos devolvidos e cortes revisados."""
    m = ler(pasta) if pasta else None
    if not m:
        return []
    trocadas = m.get("trocas", {})
    lista = [{"nome": Path(r["video"]).name, "ini": r["ini"], "fim": r["fim"], "motivo": r["motivo"],
              "pontos": r.get("pontos"), "voltou": r["id"] in m["restaurados"],
              "revisado": r["id"] in m.get("revisados", [])}
             for r in m["removidos"] if str(r["id"]) not in trocadas
             and (r["id"] in m["restaurados"] or r["id"] in m.get("revisados", []))]
    # uma troca vale na próxima montagem: a tentativa fica e a outra sai
    for r, antiga in zip(usadas(m), melhores(m)):
        base = {"pontos": None, "revisado": True}
        lista.append({**base, "nome": Path(r["video"]).name, "ini": r["ini"], "fim": r["fim"],
                      "motivo": "trocado por você", "voltou": True})
        lista.append({**base, "nome": Path(antiga["video"]).name, "ini": antiga["ini"],
                      "fim": antiga["fim"], "motivo": "trocado por você", "voltou": False})
    return lista


def do_video(fixos, video):
    return [d for d in fixos if d["nome"] == Path(video).name]


def no_trecho(frase, a, b):
    return a <= (frase["inicio"] + frase["fim"]) / 2 < b


def fixar_frases(fixos, videos, por_arquivo):
    """As frases dos trechos decididos seguem o dono, não a IA."""
    for video, frases in zip(videos, por_arquivo):
        for d in do_video(fixos, video):
            for f in frases:
                if no_trecho(f, d["ini"], d["fim"]):
                    f.update(acao="manter" if d["voltou"] else "cortar",
                             motivo="devolvido por você" if d["voltou"] else d["motivo"], fixa=True)


def separar(clipes, fixos):
    """Tira dos clipes de uma gravação os trechos decididos; eles entram à parte."""
    for d in fixos:
        novos = []
        for c in clipes:
            if d["fim"] <= c["ini"] or d["ini"] >= c["fim"]:
                novos.append(c)
                continue
            for x, y in ((c["ini"], d["ini"]), (d["fim"], c["fim"])):
                if y - x >= 0.3:
                    p = {**c, "ini": x, "fim": y,
                         "destaques": [m for m in c["destaques"] if x <= m[0] < y],
                         "revisar": [m for m in c.get("revisar", []) if x <= m[0] < y]}
                    if y != c["fim"]:
                        p.pop("cola", None)
                    novos.append(p)
        clipes = novos
    return clipes


def folga(take, falas, margem):
    """Os limites do take com a sobra em volta, sem entrar nas frases vizinhas."""
    ini, fim = take[0]["inicio"], take[-1]["fim"]
    antes = max((f["fim"] for f in falas if f["fim"] <= ini), default=0)
    depois = min((f["inicio"] for f in falas if f["inicio"] >= fim), default=fim + margem)
    return max(antes, ini - margem), min(depois, fim + margem)


def tentativas(cortadas, videos, por_arquivo):
    """Das frases cortadas por repetição, cada take e o que ficou no lugar."""
    perdidas = [f for f in cortadas if "melhor" in f]
    if not perdidas:
        return {}
    melhor = perdidas[0]["melhor"]
    takes = {}
    for f in perdidas:
        if f["melhor"] == melhor:
            takes.setdefault(f["take"], []).append(f)
    n = next(n for n, v in enumerate(videos) if Path(v).name == Path(melhor["arquivo"]).name)
    ganhador = [{"inicio": melhor["ini"], "fim": melhor["fim"]}]
    lista = []
    for t in takes.values():
        ini, fim = folga(t, por_arquivo[[Path(v).name for v in videos].index(Path(t[0]["arquivo"]).name)], 0.2)
        lista.append({"ini": ini, "fim": fim, "texto": " ".join(f["texto"] for f in t)})
    return {"melhor": {"video": videos[n], "ini": melhor["ini"], "fim": melhor["fim"],
                       "corte": folga(ganhador, por_arquivo[n], 1.5), "texto": melhor["texto"]},
            "tentativas": lista}


def sobras(videos, infos, clipes, frases, fixos=()):
    """Intervalos fora do corte que têm fala cortada ou duram 2 s ou mais.

    Os trechos já decididos entram sempre, com os mesmos limites de antes.
    """
    lista = []
    for video, info, falas in zip(videos, infos, frases):
        fim_anterior = 0
        decididos = do_video(fixos, video)
        mantidos = sorted((c["ini"], c["fim"]) for c in [*clipes, *decididos]
                          if c.get("video", video) == video)
        achados = []
        for ini, fim in mantidos + [(info["duracao"], info["duracao"])]:
            a, b = fim_anterior, min(ini, info["duracao"])
            fim_anterior = max(fim_anterior, fim)
            if b - a < 0.3:
                continue
            dentro = [f for f in falas if no_trecho(f, a, b)]
            cortadas = [f for f in dentro if f.get("acao") == "cortar"]
            if cortadas or b - a >= 2:
                motivos = dict.fromkeys(f.get("motivo", "") for f in cortadas)
                notas = [f["pontos"] for f in cortadas if "pontos" in f]
                achados.append({"ini": a, "fim": b, "motivo": "; ".join(m for m in motivos if m),
                                "pontos": max(notas, default=None), **tentativas(cortadas, videos, frases)})
        for r in sorted(achados + decididos, key=lambda r: r["ini"]):
            texto = " ".join(f["texto"] for f in falas if no_trecho(f, r["ini"], r["fim"]))
            lista.append({"id": len(lista), "video": video, "info": info, "ini": r["ini"],
                          "fim": r["fim"], "texto": texto, "motivo": r["motivo"], "pontos": r.get("pontos"),
                          "voltou": r.get("voltou", False), "revisado": r.get("revisado", False),
                          **{k: r[k] for k in ("melhor", "tentativas") if k in r}})
    return lista


def ler(pasta):
    arq = paths.arq(pasta, ARQUIVO)
    if not arq.exists():
        return None
    m = json.loads(arq.read_text(encoding="utf-8"))
    for item in m["clipes"] + m["removidos"]:
        item["info"]["fps"] = Fraction(item["info"]["fps"])
    return m


def escrever(pasta, montagem):
    # default=str cobre o fps (fração) e os caminhos das músicas
    paths.arq(pasta, ARQUIVO, True).write_text(json.dumps(montagem, ensure_ascii=False, default=str),
                                 encoding="utf-8")


def nova_montagem(videos, infos, clipes, frases, fixos=()):
    removidos = sobras(videos, infos, clipes, frases, fixos)
    marcas = {k: [r["id"] for r in removidos if r.pop(k)] for k in ("voltou", "revisado")}
    return {"videos": videos, "clipes": clipes, "removidos": removidos,
            "restaurados": marcas["voltou"], "revisados": marcas["revisado"]}


def montar(m):
    """Os clipes do corte mais os devolvidos, cada um perto dos vizinhos da mesma gravação."""
    clipes, ordem = list(m["clipes"]), m["videos"]
    devolvidos = [r for r in m["removidos"] if r["id"] in m["restaurados"]] + usadas(m)
    for r in sorted(devolvidos,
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
        clipes.insert(pos, {"visao": "", **r, "destaques": []})  # o cortado não tem descrição
    for fora in melhores(m):
        clipes = [p for c in clipes
                  for p in (separar([c], [fora]) if c["video"] == fora["video"] else [c])]
    return clipes


def alternar(pasta, numero):
    """Devolve o trecho ao vídeo, ou tira de novo, e regrava a linha do tempo."""
    m = ler(pasta)
    m.get("trocas", {}).pop(str(numero), None)
    if numero in m["restaurados"]:
        m["restaurados"].remove(numero)
    elif any(r["id"] == numero for r in m["removidos"]):
        m["restaurados"].append(numero)
    fcpxml.exportar(montar(m), m["musicas"], paths.arq(pasta, "timeline.fcpxml", True))
    escrever(pasta, m)


def trocar(pasta, numero, tentativa):
    """Põe a tentativa no lugar da que está no vídeo; sem tentativa, volta à do programa."""
    m = ler(pasta)
    r = next(r for r in m["removidos"] if r["id"] == numero)
    trocas = m.setdefault("trocas", {})
    for outro in m["removidos"]:  # só uma tentativa de cada fala fica no vídeo
        if outro.get("melhor") == r["melhor"]:
            trocas.pop(str(outro["id"]), None)
            if outro["id"] in m["restaurados"]:
                m["restaurados"].remove(outro["id"])
    if tentativa is not None:
        trocas[str(numero)] = tentativa
    fcpxml.exportar(montar(m), m["musicas"], paths.arq(pasta, "timeline.fcpxml", True))
    escrever(pasta, m)


def trecho(m, chave):
    """"3" é o corte 3; "3t0", a primeira tentativa dele; "3m", a escolhida pelo programa."""
    numero, parte, indice = re.fullmatch(r"(\d+)([tm]?)(\d*)", chave).groups()
    r = next(r for r in m["removidos"] if r["id"] == int(numero))
    if parte == "m":
        return r["melhor"]
    return {**r, **r["tentativas"][int(indice)]} if parte == "t" else r


def previa(cfg, pasta, chave):
    """MP4 pequeno do trecho, que o navegador consegue tocar."""
    m = ler(pasta)
    r = trecho(m, chave)
    audio = entrada_audio({**cfg, "ouvir": m.get("ouvir", [0])}, r["video"])
    saida = paths.arq(pasta, "previas") / f"{chave}.mp4"
    if not saida.exists():
        saida.parent.mkdir(parents=True, exist_ok=True)
        parcial = saida.with_name(f"{chave}.parcial.mp4")
        rodar([cfg["ffmpeg"], "-y", "-ss", f'{r["ini"]:.3f}', "-i", r["video"],
               "-t", f'{r["fim"] - r["ini"]:.3f}', "-vf", "scale=-2:480",
               "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
               "-map", "0:v:0", *audio, "-c:a", "aac", "-ac", "2", parcial])
        parcial.replace(saida)
    return saida


def revisar(pasta, numero):
    """Marca ou desmarca um corte como já revisado."""
    m = ler(pasta)
    lista = m.setdefault("revisados", [])
    lista.remove(numero) if numero in lista else lista.append(numero)
    escrever(pasta, m)


def quadro(cfg, pasta, chave):
    """Imagem do meio do trecho, para a lista."""
    r = trecho(ler(pasta), chave)
    saida = paths.arq(pasta, "previas") / f"{chave}.jpg"
    if not saida.exists():
        saida.parent.mkdir(parents=True, exist_ok=True)
        rodar([cfg["ffmpeg"], "-y", "-ss", f'{(r["ini"] + r["fim"]) / 2:.3f}', "-i", r["video"],
               "-frames:v", "1", "-vf", "scale=-2:180", saida])
    return saida


def devolver_video(pasta, nome):
    """Devolve ao vídeo tudo o que foi cortado de uma gravação."""
    m = ler(pasta)
    for r in m["removidos"]:
        if Path(r["video"]).name == nome:
            m.get("trocas", {}).pop(str(r["id"]), None)
        if Path(r["video"]).name == nome and r["id"] not in m["restaurados"]:
            m["restaurados"].append(r["id"])
    fcpxml.exportar(montar(m), m["musicas"], paths.arq(pasta, "timeline.fcpxml", True))
    escrever(pasta, m)
