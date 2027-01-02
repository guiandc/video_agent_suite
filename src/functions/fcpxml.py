"""Gera uma linha do tempo FCPXML 1.9, que o DaVinci Resolve importa."""
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET


def t(frames, fps):
    v = Fraction(frames) / fps
    return f"{v.numerator}/{v.denominator}s"


def exportar(clipes, musicas, destino):
    """clipes = [{video, info, ini, fim, destaques}] na ordem final."""
    fps = clipes[0]["info"]["fps"]  # a linha do tempo usa o formato do 1º arquivo
    info = clipes[0]["info"]
    raiz = ET.Element("fcpxml", version="1.9")
    res = ET.SubElement(raiz, "resources")
    ET.SubElement(res, "format", id="f1", name="Linha", frameDuration=t(1, fps),
                  width=str(info["largura"]), height=str(info["altura"]))
    ids = {}

    def asset(caminho, dur_frames, inicio, video, canais, taxa, faixas=1):
        if caminho in ids:
            return ids[caminho]
        ids[caminho] = i = f"r{len(ids) + 2}"
        attrs = dict(id=i, name=Path(caminho).name, start=t(inicio, fps),
                     duration=t(dur_frames, fps))
        if canais:
            attrs.update(hasAudio="1", audioSources=str(faixas or 1), audioChannels=str(canais),
                         audioRate=str(taxa))
        if video:
            attrs.update(hasVideo="1", format="f1", videoSources="1")
        a = ET.SubElement(res, "asset", attrs)
        ET.SubElement(a, "media-rep", kind="original-media", src=Path(caminho).resolve().as_uri())
        return i

    evento = ET.SubElement(ET.SubElement(raiz, "library"), "event", name="Esteira")
    seq = ET.SubElement(ET.SubElement(evento, "project", name=destino.stem),
                        "sequence", format="f1", tcStart="0s", tcFormat="NDF")
    spine = ET.SubElement(seq, "spine")
    pos, primeiro = 0, None
    for c in clipes:
        i = c["info"]
        ini, fim = round(c["ini"] * fps), round(c["fim"] * fps)
        fim = min(fim, int(i["duracao"] * fps))
        if fim <= ini:
            continue
        ref = asset(c["video"], int(i["duracao"] * fps), i["tc"], True, i["canais"], i["taxa"],
                    i.get("faixas", 1))
        el = ET.SubElement(spine, "asset-clip", ref=ref, name=Path(c["video"]).name,
                           offset=t(pos, fps), start=t(i["tc"] + ini, fps),
                           duration=t(fim - ini, fps), format="f1")
        if i["canais"]:
            el.set("audioRole", "dialogue")
        for seg, motivo in c["destaques"] + c.get("revisar", []):
            ET.SubElement(el, "marker", start=t(i["tc"] + round(seg * fps), fps),
                          duration=t(1, fps), value=motivo[:80])
        if primeiro is None:
            primeiro = (el, i["tc"] + ini)
        pos += fim - ini
    seq.set("duration", t(pos, fps))

    # músicas: clipes conectados ao primeiro corte, numa faixa de áudio própria, abaixo do vídeo
    for m in musicas:
        el, inicio_primeiro = primeiro
        dur = round((m["inicio"] + m["dur"]) * fps) - round(m["inicio"] * fps)
        ref = asset(str(m["arquivo"]), dur, 0, False, 2, 48000)
        clipe = ET.Element("asset-clip", ref=ref, name=m["nome"], lane="-1",
                           offset=t(inicio_primeiro + round(m["inicio"] * fps), fps),
                           start="0s", duration=t(dur, fps), audioRole="music")
        # no FCPXML, clipes conectados vêm antes dos marcadores
        marcadores = el.findall("marker")
        indice = list(el).index(marcadores[0]) if marcadores else len(el)
        el.insert(indice, clipe)

    destino.write_bytes(b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n'
                        + ET.tostring(raiz, encoding="utf-8"))
