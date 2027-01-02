"""Agente editor: decide o que sai, revisa os próprios cortes e trata transições."""
import array, json, math, re
from pathlib import Path
from utils.common import rodar, perguntar_ia, entrada_audio
from utils import progress
from functions import speech

SISTEMA = """Você é editor de vlogs. Recebe frases numeradas, na ordem em que foram gravadas.
Elas são do vlog inteiro, separadas por gravação. Um assunto pode começar numa gravação e
continuar em outra.
Na dúvida, MANTENHA. Marque "cortar" somente em: erro com nova tentativa logo depois (corte a
tentativa pior), repetição ou conversa claramente sem relação com o vídeo.
Nunca corte a frase que apresenta o assunto de outra: se mantiver "ela chega dia 10", mantenha
a frase que diz o que é "ela".
Marque "destaque" nos poucos momentos realmente fortes.
Marque "transicao" quando a pessoa anuncia uma mudança mágica para a próxima gravação
(ex.: "vou fazer assim" seguido de um estalar de dedos).
Responda apenas com JSON: [{"n": 3, "acao": "cortar", "motivo": "frase repetida"}]"""

REVISAO = """Você revisa a edição de um vlog. As frases marcadas com [CORTADA] vão sair.
Leia apenas o que sobra, como um espectador que nunca viu o material. Se faltar informação
para entender alguma frase (de quem ou do que se fala), devolva os números das frases cortadas
que precisam voltar. Responda apenas com JSON: [2, 5] ou []."""


def juntar_frases(trechos):
    """O whisper quebra frases no meio; o editor precisa vê-las inteiras."""
    frases = []
    for t in trechos:
        u = frases[-1] if frases else None
        if u and not u["texto"].rstrip().endswith((".", "!", "?")) \
                and t["inicio"] - u["fim"] < 1.0 and t["fim"] - u["inicio"] < 25:
            u["fim"] = t["fim"]
            u["texto"] += " " + t["texto"]
        else:
            frases.append(dict(t))
    return frases


def lista_json(resposta):
    try:
        r = json.loads(re.search(r"\[.*\]", resposta, re.S).group(0))
        return r if isinstance(r, list) else None
    except (AttributeError, json.JSONDecodeError):
        return None


RESUMO = """Resuma em até 10 linhas os assuntos deste trecho de vlog, dizendo quem e o que é
citado. Não invente nada."""
TAKES = """Você recebe frases numeradas de um vlog. Às vezes a pessoa acha que ficou ruim e grava
de novo, dizendo a mesma coisa, talvez com outras palavras. Ache esses casos.
Cada caso é uma lista de takes, e cada take é a lista dos números das suas frases.
Assunto apenas parecido NÃO é take. Responda só com JSON, por exemplo
[[[3, 4], [9, 10]]] ou []."""


def takes_da_ia(cfg, cabeca, bloco):
    achados = []
    for caso in lista_json(perguntar_ia(cfg, TAKES, cabeca + escrever_bloco(bloco))) or []:
        if not isinstance(caso, list) or len(caso) < 2 or not all(
                isinstance(t, list) and t and all(isinstance(n, int) and 0 <= n < len(bloco)
                                                  for n in t) for t in caso):
            continue
        numeros = [n for t in caso for n in t]
        textos = [" ".join(bloco[n]["texto"] for n in t) for t in caso]
        # trava: só aceita se os takes de fato repetem palavras
        if len(numeros) == len(set(numeros)) and \
                all(speech.parecidas(textos[0], x) >= 0.3 for x in textos[1:]):
            achados.append(caso)
    return achados


LIMITE = 18000  # caracteres por bloco, para caber no contexto de 16384


def dividir(frases):
    blocos, tamanho = [[]], 0
    for f in frases:
        if blocos[-1] and tamanho + len(f["texto"]) > LIMITE:
            blocos.append([])
            tamanho = 0
        blocos[-1].append(f)
        tamanho += len(f["texto"]) + 10
    return blocos


def escrever_bloco(bloco, marcar=False):
    linhas, arquivo = [], None
    for n, f in enumerate(bloco):
        if f["arquivo"] != arquivo:
            arquivo = f["arquivo"]
            linhas.append(f"=== Gravação: {Path(arquivo).name} ===")
        cortada = "[CORTADA] " if marcar and f["acao"] == "cortar" else ""
        linhas.append(f'{n}. {cortada}{f["texto"]}')
    return "\n".join(linhas)


def condensar(cfg, resumos, limite):
    """Junta os resumos das partes; se não couberem, resume os resumos. Nada é cortado fora."""
    while len(texto := "\n".join(resumos)) > limite and len(resumos) > 1:
        grupos = [[]]
        for r in resumos:
            if grupos[-1] and len("\n".join(grupos[-1] + [r])) > LIMITE:
                grupos.append([])
            grupos[-1].append(r)
        cada = max(200, limite // len(grupos))
        resumos = [perguntar_ia(cfg, RESUMO, "\n".join(g))[:cada] for g in grupos]
    return texto[:limite]


def decidir(cfg, gravacoes):
    """gravacoes = [(nome, trechos)] em ordem cronológica. Devolve as frases de cada uma."""
    por_arquivo = []
    for nome, trechos in gravacoes:
        frases = juntar_frases(trechos)
        for f in frases:
            f.update(acao="manter", motivo="", arquivo=nome)
        por_arquivo.append(frases)
    todas = [f for frases in por_arquivo for f in frases]
    if not cfg["usar_ia"] or not todas:
        return por_arquivo

    blocos = dividir(todas)
    contexto = ""
    if len(blocos) > 1:  # vlog longo: cada bloco leva o resumo do vlog inteiro
        resumos = [perguntar_ia(cfg, RESUMO, escrever_bloco(b)) for b in blocos]
        cfg["resumos"] = resumos  # reaproveitado ao encurtar
        contexto = "RESUMO DO VLOG INTEIRO (só para contexto):\n" \
                   + condensar(cfg, resumos, 5000) + "\n\n"
    anterior = []
    for numero, bloco in enumerate(blocos, 1):
        progress.passo("Decidindo os cortes com o material inteiro"
                        + (f" (parte {numero} de {len(blocos)})" if len(blocos) > 1 else ""))
        antes = ""
        if anterior:
            antes = "FIM DO BLOCO ANTERIOR (não numerar):\n" \
                    + " ".join(f["texto"] for f in anterior[-10:]) + "\n\n"
        cabeca = contexto + antes + "FRASES PARA EDITAR:\n"
        anterior = bloco
        itens = lista_json(perguntar_ia(cfg, SISTEMA, cabeca + escrever_bloco(bloco)))
        if itens is None:
            print("  aviso: resposta do editor ilegível; mantive o bloco inteiro")
            continue
        for item in itens:
            if not isinstance(item, dict):
                continue
            n = item.get("n")
            if isinstance(n, int) and 0 <= n < len(bloco) \
                    and item.get("acao") in ("cortar", "destaque", "transicao"):
                bloco[n]["acao"] = item["acao"]
                bloco[n]["motivo"] = str(item.get("motivo", ""))
        if any(f["acao"] == "cortar" for f in bloco):
            resposta = perguntar_ia(cfg, REVISAO, cabeca + escrever_bloco(bloco, marcar=True))
            for n in lista_json(resposta) or []:
                if isinstance(n, int) and 0 <= n < len(bloco) and bloco[n]["acao"] == "cortar":
                    bloco[n].update(acao="manter", motivo="voltou na revisão")
        # por último, para a revisão não trazer de volta um take descartado
        casos, vistos = [], set()
        for caso in takes_da_ia(cfg, cabeca, bloco) + speech.takes_obvios(bloco):
            numeros = {n for t in caso for n in t}
            if not numeros & vistos:
                vistos |= numeros
                casos.append(caso)
        for caso in casos:
            speech.escolher_take(cfg, bloco, caso)
    return por_arquivo


def montar_cortes(cfg, trechos, duracao):
    """Junta falas mantidas em intervalos, sem invadir o que foi cortado."""
    folga, pausa = cfg["folga_seg"], cfg["juntar_pausas_menores_que"]
    cortes, cortou = [], False
    for i, t in enumerate(trechos):
        if t["acao"] == "cortar":
            cortou = True
            continue
        ini, fim = max(0, t["inicio"] - folga), min(duracao, t["fim"] + folga)
        if i and trechos[i - 1]["acao"] == "cortar":
            ini = max(ini, min(trechos[i - 1]["fim"], t["inicio"]))
        if i + 1 < len(trechos) and trechos[i + 1]["acao"] == "cortar":
            fim = min(fim, max(trechos[i + 1]["inicio"], t["fim"]))
        if cortes and not cortou and ini - cortes[-1]["fim"] < pausa:
            cortes[-1]["fim"] = max(cortes[-1]["fim"], fim)
        else:
            if cortes:
                ini = max(ini, cortes[-1]["fim"])
            cortes.append({"ini": ini, "fim": fim, "destaques": []})
        if t["acao"] == "destaque":
            cortes[-1]["destaques"].append((t["inicio"], t["motivo"] or t["texto"]))
        cortou = False
    return [c for c in cortes if c["fim"] > c["ini"]]


def achar_estalo(cfg, video, de, ate):
    """Estalo = salto seco de volume em relação aos 100 ms anteriores."""
    pcm = rodar([cfg["ffmpeg"], "-v", "error", "-ss", f"{de:.3f}", "-t", f"{ate - de:.3f}",
                 "-i", video, "-vn", *entrada_audio(cfg, video), "-ac", "1", "-ar", "16000",
                 "-f", "s16le", "-"])
    a = array.array("h", pcm[:len(pcm) // 2 * 2])
    e = [math.sqrt(sum(x * x for x in a[i:i + 160]) / 160) for i in range(0, len(a) - 159, 160)]
    saltos = [(e[i] / (sum(e[i - 10:i]) / 10 + 100), i) for i in range(10, len(e)) if e[i] > 1500]
    if not saltos or max(saltos)[0] < 4:
        return None
    return de + max(saltos)[1] / 100


def aplicar_transicao(cfg, video, frases, cortes, duracao):
    """Se o arquivo termina numa transição, estende até o estalo e cola no próximo."""
    mantidas = [f for f in frases if f["acao"] != "cortar"]
    if not cortes or not mantidas or all(f["acao"] != "transicao" for f in mantidas[-2:]):
        return
    fim_fala = mantidas[-1]["fim"]
    estalo = achar_estalo(cfg, video, max(0, fim_fala - 1.5), min(duracao, fim_fala + 6))
    if estalo is None:
        print("  aviso: transição sem estalo claro; deixei 2 s depois da fala")
    cortes[-1]["fim"] = min(duracao, estalo + 0.15 if estalo is not None else fim_fala + 2)
    cortes[-1]["cola"] = True
    cortes[-1]["destaques"].append((mantidas[-1]["inicio"], "transição: conferir o estalo"))
