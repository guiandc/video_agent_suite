"""Agente roteirista: propõe a ordem das cenas. Reordena, mas não apaga."""
import json, re
from pathlib import Path
from core import paths
from utils import progress
from utils.common import perguntar_ia

SISTEMA = """Você é roteirista de vlogs. Recebe cenas numeradas em ordem cronológica, com a
fala e a descrição da imagem. Monte um vídeo com começo, meio e fim. Mantenha a cronologia
como padrão e só mude a ordem quando isso melhorar claramente a história (por exemplo, abrir
com um trecho forte). Não mude se a mudança confundir o espectador ou quebrar uma frase.
Use só o que está nas cenas, sem inventar acontecimentos.
Responda apenas com JSON:
{"roteiro": "resumo da história em poucos parágrafos", "ordem": [0, 1, 2],
 "mudancas": ["o que mudou de lugar e por quê"]}
"ordem" deve conter todos os números, cada um uma vez."""


def agrupar(cortes, maximo=45):
    """Cena = cortes seguidos do mesmo arquivo, até ~45 s."""
    cenas = []
    for c in cortes:
        ult = cenas[-1] if cenas else None
        dur = c["fim"] - c["ini"]
        # transição: a gravação seguinte não pode se separar desta
        if ult and (ult[-1].get("cola") or ult[-1]["video"] == c["video"] and
                    sum(x["fim"] - x["ini"] for x in ult) + dur <= maximo):
            ult.append(c)
        else:
            cenas.append([c])
    return cenas


LIMITE = 18000  # caracteres por pedido, para caber no contexto de 16384


def dividir(linhas):
    """Números das cenas de cada parte. Vídeo curto é uma parte só."""
    partes, tamanho = [[]], 0
    for n, linha in enumerate(linhas):
        if partes[-1] and tamanho + len(linha) > LIMITE:
            partes.append([])
            tamanho = 0
        partes[-1].append(n)
        tamanho += len(linha) + 1
    return partes


def ordenar(resposta, total):
    """-> (ordem, resumo, mudanças) de uma parte, ou None se a resposta não der para ler."""
    try:
        r = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
        pedida = list(dict.fromkeys(n for n in r["ordem"] if isinstance(n, int) and 0 <= n < total))
        # cena esquecida volta logo depois da sua antecessora cronológica
        for n in range(total):
            if n not in pedida:
                pedida.insert(pedida.index(n - 1) + 1 if n else 0, n)
        return pedida, str(r.get("roteiro", "")), list(r.get("mudancas", []))
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        return None


def roteirizar(cfg, cortes, pasta):
    cenas = agrupar(cortes)
    linhas = [f'{n}. [{Path(g[0]["video"]).name}] imagem: {g[0]["visao"] or "?"} | fala: '
              f'{" ".join(c["fala"] for c in g if c["fala"]) or "(sem fala)"}'
              for n, g in enumerate(cenas)]
    ordem, resumos, mudancas = [], [], []
    partes = dividir(linhas) if cenas else []
    for i, parte in enumerate(partes, 1):
        feito = None
        if cfg["usar_ia"]:
            antes = ""
            if len(partes) > 1:
                progress.passo(f"Escrevendo o roteiro (parte {i} de {len(partes)})")
                antes = (f"Esta é a parte {i} de {len(partes)} do vídeo. Ordene só estas cenas.\n"
                         + (f"ANTES DELAS (só contexto): {' '.join(resumos)[-2000:]}\n" if resumos else ""))
            # na parte os números começam em zero
            cenas_ia = "\n".join(f'{j}. {linhas[n].split(". ", 1)[1]}'[:LIMITE] for j, n in enumerate(parte))
            feito = ordenar(perguntar_ia(cfg, SISTEMA, antes + cenas_ia), len(parte))
            if not feito:
                print("  aviso: roteiro ilegível; mantive a ordem cronológica")
        local, resumo, mudou = feito or (range(len(parte)), "", [])
        ordem += [parte[j] for j in local]
        resumos += [resumo] if resumo else []
        mudancas += mudou
    roteiro = "\n\n".join(resumos)
    texto = ["# Roteiro", "", roteiro, "", "## Mudanças de ordem"]
    texto += [f"- {m}" for m in mudancas] or ["- nenhuma"]
    texto += ["", "## Cenas na ordem final"] + [linhas[n] for n in ordem]
    paths.arq(pasta, "roteiro.md", True).write_text("\n".join(texto), encoding="utf-8")
    return [c for n in ordem for c in cenas[n]]
