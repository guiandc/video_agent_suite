"""Duração do vídeo: se houver alvo, tira as frases menos importantes."""
from agents import editor
from utils import progress
from utils.common import perguntar_ia

# nome na tela, tipo (prefixo da versão), faixa em minutos (de, até), o tempo que o programa mira
# e os minutos gravados a partir dos quais dá para escolher
DURACOES = {"curto": ("Curto", "short", 3, 7, 5, 4), "medio": ("Médio", "mid", 7, 15, 10, 10),
            "longo": ("Longo", "long", 15, 25, 20, 19)}


def opcoes(total_seg):
    """As faixas prontas; com pouco material, mira abaixo do padrão, sem sair da faixa."""
    total = total_seg / 60
    return [{"tipo": tipo, "nome": nome, "de": de, "ate": ate, "minimo": minimo,
             "minutos": round(max(de, min(padrao, total * 0.8)), 1), "cabe": total >= minimo}
            for nome, tipo, de, ate, padrao, minimo in DURACOES.values()]


def alvo(tipo, minutos, total_seg):
    """Minutos que valem para este material, ou None (automático)."""
    if tipo == "full":
        return None
    pronta = next((o for o in opcoes(total_seg) if o["tipo"] == tipo), None)
    if pronta:
        return pronta["minutos"] if pronta["cabe"] else None
    return minutos if minutos and minutos * 60 < total_seg else None


def duracao_estimada(cfg, por_arquivo, duracoes):
    total = 0
    for frases, dur in zip(por_arquivo, duracoes):
        if frases:
            total += sum(c["fim"] - c["ini"] for c in editor.montar_cortes(cfg, frases, dur))
        else:  # sem fala entram até 8 s
            total += min(dur, 8)
    return total


def planejar(cfg, resumos):
    """Uma nota por parte do material: quanto ela merece do vídeo final."""
    cada = max(80, 12000 // len(resumos))
    usuario = "\n".join(f"{n}. " + " ".join(r.split())[:cada] for n, r in enumerate(resumos, 1))
    sistema = (
        f"Você planeja um vlog longo, dividido em {len(resumos)} partes em ordem. Dê a cada parte "
        "uma nota de 0 a 10 pelo quanto ela rende no vídeo final: assunto, novidade, emoção ou "
        "humor. Parte parada ou repetitiva recebe nota baixa. Responda só com JSON, um par "
        "[número da parte, nota] para cada parte: [[1, 7], [2, 2]]")
    notas = [None] * len(resumos)
    for par in editor.lista_json(perguntar_ia(cfg, sistema, usuario)) or []:
        if isinstance(par, list) and len(par) == 2 and isinstance(par[0], int) \
                and 1 <= par[0] <= len(resumos) and isinstance(par[1], (int, float)):
            notas[par[0] - 1] = min(10, max(0, par[1]))
    if None in notas:
        print(f"  aviso: {notas.count(None)} parte(s) sem nota no plano; entraram como nota média")
    return [5 if n is None else n for n in notas]


def agrupar(frases, segundos=25):
    """Trechos de frases seguidas da mesma gravação: a nota e o corte valem para o trecho."""
    trechos, atual, tempo = [], [], 0
    for f in frases:
        livre = f["acao"] in ("manter", "destaque") and not f.get("fixa")
        if atual and (not livre or f["arquivo"] != atual[0]["arquivo"] or tempo >= segundos):
            trechos.append(atual)
            atual, tempo = [], 0
        if livre:
            atual.append(f)
            tempo += f["fim"] - f["inicio"]
    return trechos + [atual] if atual else trechos


def pontuar(cfg, trechos, por_vez=30):
    """Nota de 0 a 100 para cada trecho. Trecho que a IA pular fica no meio da escala."""
    sistema = (
        "Você edita um vlog que precisa ficar bem mais curto. Dê a cada trecho numerado uma nota "
        "de 0 a 100 pelo quanto ele faz falta: assunto principal, acontecimento, emoção ou humor "
        "valem muito; enrolação, repetição e detalhe sem interesse valem pouco. Responda só com "
        "JSON, um par [número, nota] para cada trecho: [[0, 72], [1, 18]]")
    notas = [None] * len(trechos)
    for ini in range(0, len(trechos), por_vez):
        progress.passo("Escolhendo o que fica no vídeo "
                       f"(parte {ini // por_vez + 1} de {-(-len(trechos) // por_vez)})")
        lote = trechos[ini:ini + por_vez]
        usuario = "\n".join(f"{n}. " + " ".join(f["texto"] for f in t)[:400]
                            for n, t in enumerate(lote))
        for par in editor.lista_json(perguntar_ia(cfg, sistema, usuario)) or []:
            if isinstance(par, list) and len(par) == 2 and isinstance(par[0], int) \
                    and 0 <= par[0] < len(lote) and isinstance(par[1], (int, float)):
                notas[ini + par[0]] = min(100, max(0, round(par[1])))
    faltam = notas.count(None)
    if faltam > len(notas) / 2:
        raise RuntimeError("A IA não deu notas aos trechos, então não dá para encurtar o vídeo. "
                           "Processe de novo ou escolha a duração Automático.")
    if faltam:
        print(f"  aviso: {faltam} trecho(s) sem nota da IA; entraram como nota média")
    return [50 if n is None else n for n in notas]


def encaixar(cfg, por_arquivo, duracoes):
    """Aproxima do alvo tirando frases inteiras, das menos importantes para as mais."""
    alvo = cfg.get("alvo_seg")
    if not alvo or not cfg["usar_ia"] or duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.1:
        return
    frases = [f for lista in por_arquivo for f in lista]
    partes = editor.dividir(frases)  # as mesmas da limpeza
    peso = {}
    if len(partes) > 1:
        progress.passo("Planejando o tempo de cada parte")
        resumos = cfg.get("resumos") or [perguntar_ia(cfg, editor.RESUMO, editor.escrever_bloco(p))
                                         for p in partes]
        for parte, nota in zip(partes, planejar(cfg, resumos)):
            peso.update({id(f): nota for f in parte})
    trechos = agrupar(frases)
    notas = pontuar(cfg, trechos)
    for trecho, nota in zip(trechos, notas):
        for f in trecho:
            f["pontos"] = nota  # aparece na lista de cortes
    # o código corta, do pior para o melhor, até caber: a IA só dá as notas
    fila = sorted(range(len(trechos)),
                  key=lambda i: notas[i] + 4 * peso.get(id(trechos[i][0]), 0))
    for i in fila:
        if duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.05:
            return
        for f in trechos[i]:
            f.update(acao="cortar", motivo="para caber no tempo escolhido")
    if duracao_estimada(cfg, por_arquivo, duracoes) > alvo * 1.1:
        print("  aviso: o que você devolveu ou revisou já passa do tempo escolhido")
