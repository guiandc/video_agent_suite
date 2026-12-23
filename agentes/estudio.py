"""Gera um item por vez para a interface e guarda os pedidos de ajuste."""
import base64, json, re, shutil
from pathlib import Path
import esteira
from . import redator, thumbnail
from .comum import perguntar_ia

AQUI = esteira.AQUI

TEXTOS = {
    "titulo": "Escreva UM título de YouTube em português do Brasil, até 70 caracteres, fiel ao "
              "vídeo. Responda só com o título.",
    "descricao": "Escreva UMA descrição de YouTube em português do Brasil, com 2 parágrafos curtos. "
                 "Não invente fatos nem links. Responda só com a descrição.",
}


def carregar(pasta):
    arq = pasta / "estado.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None


def salvar(pasta, estado):
    (pasta / "estado.json").write_text(json.dumps(estado, ensure_ascii=False, indent=1),
                                       encoding="utf-8")


def ultimo_projeto(videos):
    """O projeto é o grupo de vídeos: a última edição feita com exatamente os mesmos."""
    for pasta in sorted((esteira.raiz(videos) / "edicao").glob("*"), reverse=True):
        estado = carregar(pasta)
        if estado and set(estado.get("videos", [])) == set(videos):
            return pasta
    return None


def gerar_video(videos, pedido="", com_musica=True):
    cfg = esteira.carregar_config()
    videos = [str(Path(v).resolve()) for v in videos]
    origem = esteira.raiz(videos)
    anterior = ultimo_projeto(videos)
    estado = carregar(anterior) if anterior else {"pedidos": {}, "itens": {}}
    if pedido:
        estado["pedidos"].setdefault("video", []).append(pedido)
    pasta = esteira.nova_saida(origem)
    cfg["pedido"] = "\n".join(estado["pedidos"].get("video", []))
    clipes = esteira.montar_video(cfg, videos, pasta, com_musica)
    estado["clipes"] = [{k: c[k] for k in ("video", "ini", "fim", "fala", "visao", "destaques")}
                        for c in clipes]
    # leva a thumbnail e o texto já aprovados para a pasta nova
    imagem = estado["itens"].get("thumbnail")
    if imagem and (anterior / imagem["arquivo"]).exists():
        shutil.copy(anterior / imagem["arquivo"], pasta / imagem["arquivo"])
    for tipo in TEXTOS:
        if estado["itens"].get(tipo):
            gravar_texto(pasta, tipo, estado["itens"][tipo])
    movidos = esteira.arquivar(videos)
    if movidos:
        for c in estado["clipes"]:
            c["video"] = movidos.get(c["video"], c["video"])
        estado.pop("momentos", None)
    estado["videos"] = [movidos.get(v, v) for v in videos]
    salvar(pasta, estado)
    return pasta


def gravar_texto(pasta, tipo, texto):
    """O arquivo .txt da descrição leva também o texto fixo do canal."""
    fixo = AQUI / "estilo" / "canal.txt"
    if tipo == "descricao" and fixo.exists():
        texto = f"{texto}\n\n{fixo.read_text(encoding='utf-8').strip()}".strip()
    (pasta / f"{tipo}.txt").write_text(texto, encoding="utf-8")


def resumo(estado):
    return "\n".join(c["fala"] or c["visao"] for c in estado["clipes"])[:9000]


def gerar_texto(pasta, tipo, pedido=""):
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    if pedido:
        estado["pedidos"].setdefault(tipo, []).append(pedido)
    cfg["pedido"] = "\n".join(estado["pedidos"].get(tipo, []))
    anterior = estado["itens"].get(tipo, "")
    usuario = "VÍDEO:\n" + resumo(estado)
    if anterior:
        usuario += "\n\nVERSÃO ANTERIOR:\n" + anterior
        usuario += "\n\nAjuste só o que foi pedido." if pedido else "\n\nEscreva uma versão diferente."
    texto = perguntar_ia(cfg, TEXTOS[tipo], usuario).strip().strip('"')
    estado["itens"][tipo] = texto
    gravar_texto(pasta, tipo, texto)
    salvar(pasta, estado)


def gerar_thumbnail(pasta, pedido=""):
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    if pedido:
        estado["pedidos"].setdefault("thumbnail", []).append(pedido)
    estilo = json.loads((AQUI / "estilo" / "estilo.json").read_text(encoding="utf-8"))
    fonte = Path(cfg["fonte_thumb"])
    if fonte.exists():
        shutil.copy(fonte, pasta / "fonte.ttf")
    anterior = estado["itens"].get("thumbnail")
    momentos = esteira.momentos_para_thumbnail(estado["clipes"])
    if not pedido:  # "gerar outra" olha quadros diferentes
        giro = estado.get("giro", 0) % max(1, len(momentos))
        momentos = momentos[giro:] + momentos[:giro]
        estado["giro"] = giro + 2
        estado["momentos"] = momentos[:6]
    quadros = thumbnail.candidatos(cfg, estado.get("momentos") or momentos, pasta)
    if not quadros:
        raise RuntimeError("Não consegui extrair quadros dos vídeos.")

    nomes = [e["arquivo"] for e in estilo["elementos"]]
    sistema = (
        "Você é designer de thumbnails do YouTube. Monte UMA thumbnail.\n"
        f"Regras: {estilo['regras']}\nLayouts: {', '.join(estilo['layouts'])}\n"
        f"Elementos: {', '.join(nomes)}\n"
        "Em 'elementos' liste os que devem aparecer. Em 'sem', os que o dono mandou remover.\n"
        'Responda só com JSON: {"quadro": 0, "texto": "...", "layout": "...", '
        '"elementos": [], "sem": []}')
    cfg["pedido"] = "\n".join(estado["pedidos"].get("thumbnail", []))
    conteudo = [{"type": "text", "text": "VÍDEO:\n" + resumo(estado)[:2000]}]
    if anterior:
        instrucao = "Devolva o mesmo plano mudando só o que foi pedido." if pedido \
            else "Faça uma thumbnail diferente desta."
        conteudo.append({"type": "text",
                         "text": f"PLANO ATUAL: {json.dumps(anterior['plano'])}\n{instrucao}"})
    for n, q in enumerate(quadros):
        conteudo += [{"type": "text", "text": f"Quadro {n}:"}, {"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(q.read_bytes()).decode()}}]
    resposta = perguntar_ia(cfg, sistema, conteudo)
    try:
        plano = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("O modelo não devolveu um plano válido. Tente de novo.") from None
    q = plano.get("quadro")
    q = q if isinstance(q, int) and 0 <= q < len(quadros) else 0
    fora = plano.get("sem") or []
    usado = {**estilo, "elementos": [e for e in estilo["elementos"] if e["arquivo"] not in fora]}
    numero = estado.get("versao", 0) + 1
    thumbnail.desenhar(cfg, usado, quadros[q], plano, AQUI / "estilo", pasta, numero)
    estado["versao"] = numero
    estado["itens"]["thumbnail"] = {"arquivo": f"thumbnail_{numero}.jpg", "plano": plano}
    salvar(pasta, estado)
