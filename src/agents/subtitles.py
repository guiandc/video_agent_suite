"""Legendas .srt em português e inglês. Os tempos vêm da linha do tempo, nunca da IA."""
import json, re
from utils import progress
from core import paths
from utils.common import perguntar_ia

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


def montar(falas):
    """[(início, fim, texto)] a partir da transcrição do vídeo final."""
    linhas = [list(p) for f in falas for p in pedacos(f)]
    for atual, proxima in zip(linhas, linhas[1:]):
        atual[1] = min(atual[1], proxima[0])
    return [(a, b, t) for a, b, t in linhas if b > a]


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


def gerar(cfg, pasta, falas, refazer=False):
    """Grava as duas legendas. A em inglês só é gravada se estiver completa."""
    linhas = montar(falas)
    paths.arq(pasta, "legendas_pt.srt", True).write_text(srt(linhas), encoding="utf-8")
    ingles = paths.arq(pasta, "legendas_en.srt", True)
    antes = ingles.read_text(encoding="utf-8") if ingles.exists() else None
    ingles.unlink(missing_ok=True)
    if not cfg.get("usar_ia"):
        return
    guardado = paths.arq(pasta, "traducoes.json", True)
    memoria = json.loads(guardado.read_text(encoding="utf-8")) \
        if guardado.exists() and not refazer else {}
    try:
        traducoes(cfg, [t for _, _, t in linhas], memoria)
    except progress.Cancelado:  # a legenda em inglês que já existia volta
        if antes is not None:
            ingles.write_text(antes, encoding="utf-8")
        raise
    finally:  # o que já foi traduzido não volta para a IA
        guardado.write_text(json.dumps(memoria, ensure_ascii=False), encoding="utf-8")
    if not all(t in memoria for _, _, t in linhas):
        raise RuntimeError("A legenda em português ficou pronta, mas a IA não traduziu todas as "
                           "linhas. Clique em ⟳ para tentar de novo.")
    ingles.write_text(srt([(a, b, memoria[t]) for a, b, t in linhas]), encoding="utf-8")
