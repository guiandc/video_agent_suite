"""Agente redator: títulos, descrição, tags e nomes dos capítulos."""
import json, re
from pathlib import Path
from .comum import perguntar_ia
from . import caminhos

SISTEMA = """Você escreve para um canal de vlogs no YouTube, em português do Brasil.
Use apenas o que está nas cenas; não invente fatos, lugares, marcas ou links.
Faça exatamente 3 títulos e 3 descrições, com abordagens diferentes entre si (por exemplo:
curiosidade, direta e pessoal).
Responda apenas com JSON:
{"titulos": ["3 opções de até 70 caracteres"], "descricoes": ["3 opções, cada uma com 2 parágrafos curtos"],
 "tags": ["até 10"], "capitulos": ["um nome curto para cada capítulo listado, na ordem"]}"""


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


def escrever(cfg, clipes, pasta, canal):
    caps = marcar_capitulos(clipes)
    r = {}
    if cfg["usar_ia"]:
        texto = "\n".join(f'Capítulo {i}: {c["conteudo"][:1500]}' for i, c in enumerate(caps, 1))
        resposta = perguntar_ia(cfg, SISTEMA, texto)
        try:
            r = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
        except (AttributeError, json.JSONDecodeError):
            print("  aviso: resposta do redator ilegível")
    titulos = [str(t) for t in r.get("titulos", [])][:3] or ["Novo vlog"]
    descricoes = [str(d) for d in r.get("descricoes", [])][:3]
    if cfg["usar_ia"] and min(len(r.get("titulos", [])), len(descricoes)) < 3:
        print("  aviso: o redator entregou menos de 3 opções; rode de novo se quiser mais")
    partes = ["TÍTULOS"] + [f"{i}. {t}" for i, t in enumerate(titulos, 1)]
    for i, d in enumerate(descricoes, 1):
        partes += ["", f"DESCRIÇÃO {i}", d]
    nomes = r.get("capitulos", [])
    if len(caps) >= 3 and len(nomes) == len(caps):  # o YouTube exige ao menos 3
        partes += ["", "CAPÍTULOS (cole junto da descrição escolhida)"] + [f'{hora(c["t"])} {n}' for c, n in zip(caps, nomes)]
    fixo = Path(canal).read_text(encoding="utf-8").strip() if Path(canal).exists() else ""
    if fixo:
        partes += ["", "TEXTO FIXO DO CANAL", fixo]
    partes += ["", "TAGS", ", ".join(str(t) for t in r.get("tags", []))]
    caminhos.arq(pasta, "descricao.txt", True).write_text("\n".join(partes), encoding="utf-8")
    return titulos[0]
