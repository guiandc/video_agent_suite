"""Legendas .srt em português e inglês. Os tempos vêm da linha do tempo, nunca da IA."""
import json, re
from . import caminhos, cortes
from .comum import perguntar_ia

MAXIMO = 84  # caracteres na tela: duas linhas de 42
TRADUZIR = ("Traduza para o inglês as linhas de legenda de um vídeo brasileiro. Elas estão em "
            "ordem; use as vizinhas como contexto. Inglês natural e curto, sem juntar nem pular "
            'linhas. Responda só com JSON: {"0": "...", "1": "..."}')


def pedacos(fala):
    """Quebra falas longas e reparte o tempo pelo número de letras."""
    partes = [""]
    for palavra in fala["texto"].split():
        if partes[-1] and len(partes[-1]) + len(palavra) + 1 > MAXIMO:
            partes.append("")
        partes[-1] = f"{partes[-1]} {palavra}".strip()
    letras = sum(map(len, partes))
    inicio = fala["inicio"]
    for p in partes:
        fim = inicio + (fala["fim"] - fala["inicio"]) * len(p) / max(letras, 1)
        yield inicio, fim, p
        inicio = fim


def montar(m):
    """[(início, fim, texto)] no tempo do vídeo editado, com os mesmos quadros do FCPXML."""
    clipes = cortes.montar(m)
    if not clipes:
        return []
    fps = clipes[0]["info"]["fps"]
    falas = {v: [p for f in lista for p in pedacos(f)] for v, lista in zip(m["videos"], m["falas"])}
    linhas, pos = [], 0
    for c in clipes:
        ini = round(c["ini"] * fps)
        fim = min(round(c["fim"] * fps), int(c["info"]["duracao"] * fps))
        if fim <= ini:
            continue
        for n, (a, b, texto) in enumerate(falas.get(c["video"], [])):
            de, ate = max(a, float(ini / fps)), min(b, float(fim / fps))
            if ate - de < min(0.25, (b - a) / 2):
                continue
            x = float((pos - ini) / fps) + de
            y = x + ate - de
            chave = (c["video"], n)
            # a mesma fala dividida em dois clipes seguidos vira uma legenda só
            if linhas and linhas[-1][3] == chave and x - linhas[-1][1] < 0.3:
                linhas[-1][1] = y
            else:
                linhas.append([x, y, texto, chave])
        pos += fim - ini
    for atual, proxima in zip(linhas, linhas[1:]):
        atual[1] = min(atual[1], proxima[0])
    return [(x, y, t) for x, y, t, _ in linhas if y > x]


def hora(s):
    ms = round(s * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt(linhas):
    return "".join(f"{n}\n{hora(a)} --> {hora(b)}\n{t}\n\n" for n, (a, b, t) in enumerate(linhas, 1))


def traducoes(cfg, textos, memoria):
    """Completa a memória de traduções; o que já foi traduzido não volta para a IA."""
    for _ in range(2):
        faltam = [t for t in dict.fromkeys(textos) if t not in memoria]
        for i in range(0, len(faltam), 25):
            lote = faltam[i:i + 25]
            resposta = perguntar_ia(cfg, TRADUZIR, "\n".join(f"{n}. {t}" for n, t in enumerate(lote)))
            try:
                dados = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
            except (AttributeError, json.JSONDecodeError):
                continue
            for n, t in enumerate(lote):
                if isinstance(dados.get(str(n)), str) and dados[str(n)].strip():
                    memoria[t] = " ".join(dados[str(n)].split())


def gerar(cfg, pasta, traduzir=True, refazer=False):
    """Grava as duas legendas. Com traduzir=False não chama a IA: se faltar alguma linha em
    inglês, apaga a legenda em inglês para não sobrar uma fora de sincronia."""
    m = cortes.ler(pasta)
    if not m or "falas" not in m:
        raise RuntimeError("Monte o vídeo de novo para gerar as legendas.")
    linhas = montar(m)
    caminhos.arq(pasta, "legendas_pt.srt", True).write_text(srt(linhas), encoding="utf-8")
    ingles = caminhos.arq(pasta, "legendas_en.srt", True)
    ingles.unlink(missing_ok=True)
    guardado = caminhos.arq(pasta, "traducoes.json", True)
    memoria = json.loads(guardado.read_text(encoding="utf-8")) \
        if guardado.exists() and not refazer else {}
    if traduzir and cfg.get("usar_ia"):
        traducoes(cfg, [t for _, _, t in linhas], memoria)
        guardado.write_text(json.dumps(memoria, ensure_ascii=False), encoding="utf-8")
    if all(t in memoria for _, _, t in linhas) and (memoria or not linhas):
        ingles.write_text(srt([(a, b, memoria[t]) for a, b, t in linhas]), encoding="utf-8")
    elif traduzir and cfg.get("usar_ia"):
        raise RuntimeError("A legenda em português ficou pronta, mas a IA não traduziu todas as "
                           "linhas. Clique em ⟳ para tentar de novo.")
