"""Duração do vídeo: sugere tempos e, se houver alvo, tira as frases menos importantes."""
import json, re
from agents import editor
from utils import progress
from utils.common import perguntar_ia

# minutos: mínimo, máximo e o valor usado enquanto a IA não sugere outro
FAIXAS = {"curto": (3, 7, 5), "medio": (7, 15, 10), "longo": (15, 25, 20)}
# minutos gravados a partir dos quais a opção aparece
MINIMO = {"curto": 4, "medio": 10, "longo": 19}


def opcoes(total_seg, sugestoes=None):
    """Só oferece o que o material comporta: nunca mais que o total selecionado."""
    total, s = total_seg / 60, sugestoes or {}
    res = {}
    for nome, (menor, maior, padrao) in FAIXAS.items():
        if total >= MINIMO[nome]:
            teto = min(maior, total * 0.8)
            valor = s.get(nome, {}).get("minutos", padrao)
            res[nome] = {"minutos": round(max(menor, min(teto, valor)), 1),
                         "motivo": s.get(nome, {}).get("motivo", "")}
    r = s.get("recomendado")
    if r and total:
        res = {"recomendado": {"minutos": round(min(r["minutos"], total * 0.9), 1),
                               "motivo": r.get("motivo", "")}, **res}
    return res


def material(cfg, por_arquivo):
    """Tudo o que foi falado; se não couber no modelo, o resumo de cada parte."""
    frases = [f for lista in por_arquivo for f in lista]
    texto = "\n".join(f["texto"] for f in frases)
    if len(texto) <= editor.LIMITE or not cfg["usar_ia"]:
        return texto[:editor.LIMITE]
    resumos = cfg.get("resumos") or [perguntar_ia(cfg, editor.RESUMO, editor.escrever_bloco(b))
                                     for b in editor.dividir(frases)]
    cada = editor.LIMITE // len(resumos)  # nenhuma parte fica de fora
    return "\n\n".join(r[:cada] for r in resumos)


def sugerir(cfg, total_seg, atual_seg, roteiro, falado):
    sistema = (
        "Você é editor de vlogs no YouTube. Avalie a densidade do material (quanto dele rende) e "
        "sugira durações em minutos: recomendado (a melhor para este conteúdo), curto (entre 3 e "
        "7), medio (entre 7 e 15) e longo (entre 15 e 25). Nunca mais que o material gravado. O "
        "motivo é uma frase curta sobre o conteúdo, sem citar números. Responda só com JSON, com "
        'as chaves "recomendado", "curto", "medio" e "longo", cada uma no formato '
        '{"minutos": NUMERO, "motivo": "TEXTO"}.')
    usuario = (f"GRAVADO: {total_seg / 60:.1f} min\nVÍDEO JÁ SEM ERROS: {atual_seg / 60:.1f} min\n"
               f"ROTEIRO:\n{roteiro[:3000]}\nO QUE FOI FALADO:\n{falado}")
    for tentativa in (1, 2):
        try:
            resposta = perguntar_ia(cfg, sistema, usuario)
            dados = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
            res = {}
            for k in (*FAIXAS, "recomendado"):
                v = dados.get(k)
                if isinstance(v, dict) and isinstance(v.get("minutos"), (int, float)):
                    motivo = str(v.get("motivo", ""))[:160]
                    if re.search(r"\d+\s*(min|h\b|hora)", motivo):  # não contradiz o número
                        motivo = ""
                    res[k] = {"minutos": float(v["minutos"]), "motivo": motivo}
            r = res.get("recomendado")
            if not r or not 0 < r["minutos"] <= total_seg / 60:
                raise ValueError("o modelo sugeriu um tempo impossível para este material")
            return res
        except (AttributeError, json.JSONDecodeError):
            erro = "o modelo não respondeu no formato esperado"
        except Exception as e:
            erro = str(e)
    raise RuntimeError(erro)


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
    usuario = "\n".join(f"Parte {n}: " + " ".join(r.split())[:cada] for n, r in enumerate(resumos, 1))
    sistema = (
        f"Você planeja um vlog longo, dividido em {len(resumos)} partes em ordem. Dê a cada parte "
        "uma nota de 0 a 10 pelo quanto ela rende no vídeo final: assunto, novidade, emoção ou "
        "humor. Parte parada ou repetitiva recebe nota baixa. Responda só com JSON, uma nota por "
        "parte, na ordem: [7, 2, 9]")
    notas = editor.lista_json(perguntar_ia(cfg, sistema, usuario))
    if not notas or len(notas) != len(resumos) or \
            not all(isinstance(n, (int, float)) for n in notas) or max(notas) <= 0:
        print("  aviso: plano das partes ilegível; dividi o tempo pelo tamanho de cada uma")
        return [1] * len(resumos)
    return [min(10, max(0.5, n)) for n in notas]


def repartir(total, pesos, tamanhos):
    """Divide o tempo pelas notas e tamanhos; o que sobra de uma parte curta vai para as outras."""
    cotas, abertas = [0] * len(tamanhos), [i for i, t in enumerate(tamanhos) if t > 0]
    while abertas and total > 0:
        soma = sum(pesos[i] * tamanhos[i] for i in abertas)
        partes = {i: total * pesos[i] * tamanhos[i] / soma for i in abertas}
        cheias = [i for i in abertas if partes[i] >= tamanhos[i]]
        if not cheias:
            for i in abertas:
                cotas[i] = partes[i]
            break
        for i in cheias:
            cotas[i] = tamanhos[i]
            total -= tamanhos[i]
            abertas.remove(i)
    return cotas


def encaixar(cfg, por_arquivo, duracoes):
    """Aproxima do alvo tirando frases inteiras, das menos importantes para as mais."""
    alvo = cfg.get("alvo_seg")
    if not alvo or not cfg["usar_ia"] or duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.1:
        return
    partes = editor.dividir([f for frases in por_arquivo for f in frases])  # as mesmas da limpeza
    blocos = [[f for f in p if f["acao"] in ("manter", "destaque") and not f.get("fixa")]
              for p in partes]
    cotas = None
    if len(partes) > 1:
        progress.passo("Planejando o tempo de cada parte")
        resumos = cfg.get("resumos") or [perguntar_ia(cfg, editor.RESUMO, editor.escrever_bloco(p))
                                         for p in partes]
        tamanhos = [sum(f["fim"] - f["inicio"] for f in b) for b in blocos]
        falado = sum(tamanhos) * alvo / duracao_estimada(cfg, por_arquivo, duracoes)
        cotas = repartir(falado, planejar(cfg, resumos), tamanhos)
    filas = []
    for i, bloco in enumerate(blocos):
        progress.passo("Encaixando no tempo escolhido"
                       + (f" (parte {i + 1} de {len(blocos)})" if len(blocos) > 1 else ""))
        if not bloco or cotas and tamanhos[i] <= cotas[i]:
            continue
        sistema = (
            "Você encurta um vlog. Liste os números das frases que podem sair sem prejudicar o "
            "entendimento, da MENOS importante para a mais importante. Não liste frases que "
            "apresentam um assunto ou de que outras dependem. Responda só com JSON: [4, 9, 2]")
        lista = editor.lista_json(perguntar_ia(cfg, sistema,
                                                 editor.escrever_bloco(bloco))) or []
        fila = [bloco[n] for n in dict.fromkeys(
            n for n in lista if isinstance(n, int) and 0 <= n < len(bloco))]
        sobra = tamanhos[i] - cotas[i] if cotas else 0
        while sobra > 0 and fila:  # cada parte encurta até a sua cota
            f = fila.pop(0)
            f.update(acao="cortar", motivo="para caber no tempo escolhido")
            sobra -= f["fim"] - f["inicio"]
        filas.append(fila)
    if duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.05:
        return
    # alterna os blocos, para não esvaziar só o começo do vídeo
    while any(filas):
        for fila in filas:
            if fila:
                fila.pop(0).update(acao="cortar", motivo="para caber no tempo escolhido")
                if duracao_estimada(cfg, por_arquivo, duracoes) <= alvo * 1.05:
                    return
    print("  aviso: não deu para chegar ao tempo escolhido sem perder o sentido")
