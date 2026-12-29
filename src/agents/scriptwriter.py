"""Agente roteirista: propõe a ordem das cenas. Reordena, mas não apaga."""
import json, re
from pathlib import Path
from core import paths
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


LIMITE = 24000  # caracteres enviados de uma vez, para caber no contexto de 16384


def enxugar(cenas, linhas):
    """Vídeo longo: cada cena vai encurtada, para a IA ainda ver todas num só pedido."""
    if len("\n".join(linhas)) <= LIMITE:
        return "\n".join(linhas)
    cada = LIMITE // len(cenas) - 1
    return "\n".join(
        f'{n}. fala: {" ".join(c["fala"] for c in g if c["fala"]) or "(sem fala)"} '
        f'| imagem: {g[0]["visao"] or "?"}'[:cada] for n, g in enumerate(cenas))


def roteirizar(cfg, cortes, pasta):
    cenas = agrupar(cortes)
    linhas = [f'{n}. [{Path(g[0]["video"]).name}] imagem: {g[0]["visao"] or "?"} | fala: '
              f'{" ".join(c["fala"] for c in g if c["fala"]) or "(sem fala)"}'
              for n, g in enumerate(cenas)]
    ordem, roteiro, mudancas = list(range(len(cenas))), "", []
    if cfg["usar_ia"]:
        resposta = perguntar_ia(cfg, SISTEMA, enxugar(cenas, linhas))
        try:
            r = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
            pedida = list(dict.fromkeys(n for n in r["ordem"]
                                        if isinstance(n, int) and 0 <= n < len(cenas)))
            # cena esquecida volta logo depois da sua antecessora cronológica
            for n in range(len(cenas)):
                if n not in pedida:
                    pedida.insert(pedida.index(n - 1) + 1 if n else 0, n)
            ordem, roteiro, mudancas = pedida, str(r.get("roteiro", "")), r.get("mudancas", [])
        except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
            print("  aviso: roteiro ilegível; mantive a ordem cronológica")
    texto = ["# Roteiro", "", roteiro, "", "## Mudanças de ordem"]
    texto += [f"- {m}" for m in mudancas] or ["- nenhuma"]
    texto += ["", "## Cenas na ordem final"] + [linhas[n] for n in ordem]
    paths.arq(pasta, "roteiro.md", True).write_text("\n".join(texto), encoding="utf-8")
    return [c for n in ordem for c in cenas[n]]
