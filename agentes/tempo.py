"""Duração do vídeo: sugere tempos e, se houver alvo, tira as frases menos importantes."""
import json, re
from . import cortador
from .comum import perguntar_ia

# minutos: mínimo, máximo e o valor usado enquanto a IA não sugere outro
FAIXAS = {"curto": (3, 6, 4), "medio": (8, 12, 10), "longo": (15, 25, 20)}


def opcoes(total_seg, sugestoes=None):
    """Só oferece o que o material comporta: nunca mais que o total selecionado."""
    total, s = total_seg / 60, sugestoes or {}
    res = {}
    for nome, (menor, maior, padrao) in FAIXAS.items():
        if total >= menor * 1.25:
            teto = min(maior, total * 0.8)
            valor = s.get(nome, {}).get("minutos", padrao)
            res[nome] = {"minutos": round(max(menor, min(teto, valor)), 1),
                         "motivo": s.get(nome, {}).get("motivo", "")}
    r = s.get("recomendado")
    if r and total:
        res = {"recomendado": {"minutos": round(min(r["minutos"], total * 0.9), 1),
                               "motivo": r.get("motivo", "")}, **res}
    return res


def sugerir(cfg, total_seg, roteiro, falas):
    sistema = (
        "Você é editor de vlogs no YouTube. Pelo material, sugira a duração ideal em minutos: "
        "recomendado (a melhor para este conteúdo e o quanto ele é dinâmico), curto (3 a 6), "
        "medio (8 a 12) e longo (15 a 25). Nunca mais que o material bruto. Motivo em uma frase "
        'curta. Responda só com JSON: {"recomendado": {"minutos": 7, "motivo": "..."}, '
        '"curto": {...}, "medio": {...}, "longo": {...}}')
    resposta = perguntar_ia(cfg, sistema, f"MATERIAL BRUTO: {total_seg / 60:.1f} min\n"
                                          f"ROTEIRO:\n{roteiro[:3000]}\nFALAS:\n{falas[:6000]}")
    try:
        dados = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("O modelo não respondeu no formato esperado. Tente de novo.") from None
    return {k: {"minutos": float(v["minutos"]), "motivo": str(v.get("motivo", ""))[:160]}
            for k, v in dados.items()
            if k in (*FAIXAS, "recomendado") and isinstance(v, dict)
            and isinstance(v.get("minutos"), (int, float)) and v["minutos"] > 0}


def duracao_estimada(cfg, por_arquivo, duracoes):
    total = 0
    for frases, dur in zip(por_arquivo, duracoes):
        if frases:
            total += sum(c["fim"] - c["ini"] for c in cortador.montar_cortes(cfg, frases, dur))
        else:  # sem fala entram até 8 s
            total += min(dur, 8)
    return total


def encaixar(cfg, por_arquivo, duracoes):
    """Aproxima do alvo tirando frases inteiras, das menos importantes para as mais."""
    alvo = cfg.get("alvo_seg")
    if not alvo or not cfg["usar_ia"] or duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.1:
        return
    mantidas = [f for frases in por_arquivo for f in frases
                if f["acao"] in ("manter", "destaque")]
    filas = []
    for bloco in cortador.dividir(mantidas):
        sistema = (
            "Você encurta um vlog. Liste os números das frases que podem sair sem prejudicar o "
            "entendimento, da MENOS importante para a mais importante. Não liste frases que "
            "apresentam um assunto ou de que outras dependem. Responda só com JSON: [4, 9, 2]")
        lista = cortador.lista_json(perguntar_ia(cfg, sistema,
                                                 cortador.escrever_bloco(bloco))) or []
        filas.append([bloco[n] for n in dict.fromkeys(
            n for n in lista if isinstance(n, int) and 0 <= n < len(bloco))])
    # alterna os blocos, para não esvaziar só o começo do vídeo
    while any(filas):
        for fila in filas:
            if fila:
                fila.pop(0).update(acao="cortar", motivo="para caber no tempo escolhido")
                if duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.05:
                    return
    print("  aviso: não deu para chegar ao tempo escolhido sem perder o sentido")
