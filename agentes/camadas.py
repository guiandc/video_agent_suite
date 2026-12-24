"""Thumbnail em camadas. A IA só propõe mudanças; a tela desenha e salva o JPG."""
import base64, copy, json, re
from pathlib import Path
from .comum import perguntar_ia

FONTES = ["canal", "Impact", "Arial Black", "Segoe UI Black", "Bahnschrift", "Verdana",
          "Trebuchet MS", "Georgia", "Comic Sans MS"]
NUMEROS = {"x": (-640, 1920), "y": (-360, 1080), "w": (10, 3000), "tam": (10, 500),
           "giro": (-180, 180), "espessura": (0, 60)}
TEXTO_NOVO = {"tipo": "texto", "texto": "TEXTO", "fonte": "canal", "tam": 110, "cor": "#ffff00",
              "borda": "#000000", "espessura": 10, "x": 640, "y": 600, "giro": 0, "visivel": True}


def limpar(mudancas, camada, elementos):
    """Aceita só campos e valores conhecidos para o tipo da camada."""
    ok = {}
    campos = ["x", "y", "giro"] + (["tam", "espessura"] if camada["tipo"] == "texto" else ["w"])
    for k in campos:
        v = mudancas.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            ok[k] = max(NUMEROS[k][0], min(NUMEROS[k][1], v))
    if isinstance(mudancas.get("visivel"), bool):
        ok["visivel"] = mudancas["visivel"]
    if camada["tipo"] == "texto":
        if isinstance(mudancas.get("texto"), str):
            ok["texto"] = mudancas["texto"][:80]
        if mudancas.get("fonte") in FONTES:
            ok["fonte"] = mudancas["fonte"]
        for k in ("cor", "borda"):
            if re.fullmatch(r"#[0-9a-fA-F]{6}", str(mudancas.get(k))):
                ok[k] = mudancas[k]
    return ok


def novo_id(camadas):
    return max((c["id"] for c in camadas), default=0) + 1


def aplicar(camadas, ops, elementos):
    """ops: editar, remover ou adicionar."""
    final = copy.deepcopy(camadas)
    for o in ops if isinstance(ops, list) else []:
        if not isinstance(o, dict):
            continue
        alvo = next((c for c in final if c["id"] == o.get("id")), None)
        if o.get("op") == "editar" and alvo:
            alvo.update(limpar(o, alvo, elementos))
        elif o.get("op") == "remover" and alvo and alvo["tipo"] != "fundo":
            final.remove(alvo)
        elif o.get("op") == "adicionar" and o.get("tipo") == "texto":
            c = {**TEXTO_NOVO, "id": novo_id(final)}
            c.update(limpar(o, c, elementos))
            final.append(c)
        elif o.get("op") == "adicionar" and o.get("arquivo") in elementos:
            c = {"id": novo_id(final), "tipo": "imagem", "arquivo": o["arquivo"], "x": 640,
                 "y": 360, "w": 300, "giro": 0, "visivel": True}
            c.update(limpar(o, c, elementos))
            final.append(c)
    return final


def perguntar_json(cfg, sistema, texto, imagens):
    conteudo = [{"type": "text", "text": texto}]
    for n, q in enumerate(imagens):
        conteudo += [{"type": "text", "text": f"Imagem {n}:"}, {"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(q.read_bytes()).decode()}}]
    resposta = perguntar_ia(cfg, sistema, conteudo)
    try:
        return json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("O modelo não entendeu. Reescreva o pedido ou edite os "
                           "elementos.") from None


def plano_novo(cfg, estilo, quadros, assunto, anterior):
    sistema = ("Você é designer de thumbnails. Escolha o quadro mais nítido e expressivo.\n"
               f"Regras: {estilo['regras']}\n"
               'Responda só com JSON: {"quadro": 0, "texto": "..."}')
    texto = f"VÍDEO:\n{assunto[:2000]}"
    if anterior:
        texto += f"\nFaça diferente de: {anterior}"
    return perguntar_json(cfg, sistema, texto, quadros)


def interpretar(cfg, imagem, camadas, elementos, pedido):
    """Transforma um pedido escrito em mudanças nas camadas."""
    sistema = (
        "Você edita uma thumbnail de 1280x720 feita de camadas (a última fica por cima). "
        "x e y são o centro da camada em pixels; w é a largura de uma imagem; tam é o tamanho "
        "da letra; cores em #rrggbb.\n"
        f"Fontes: {', '.join(FONTES)}\nImagens que podem ser adicionadas: "
        f"{', '.join(elementos) or 'nenhuma'}\n"
        'Responda só com JSON: {"ops": [{"op": "editar", "id": 1, "x": 640}, '
        '{"op": "remover", "id": 2}, {"op": "adicionar", "tipo": "texto", "texto": "..."}, '
        '{"op": "adicionar", "tipo": "imagem", "arquivo": "..."}]}')
    r = perguntar_json(cfg, sistema, f"CAMADAS: {json.dumps(camadas, ensure_ascii=False)}\n"
                                     f"PEDIDO: {pedido}", [imagem])
    final = aplicar(camadas, r.get("ops"), elementos)
    if final == camadas:
        raise RuntimeError("Esse pedido não mudou nada. Reescreva ou edite os elementos.")
    return final
