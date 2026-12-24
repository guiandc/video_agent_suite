"""Gera um item por vez para a interface e guarda os pedidos de ajuste."""
import json, shutil
from pathlib import Path
import esteira
from . import camadas, cortes, thumbnail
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


def gerar_video(videos, pedido="", com_musica=True, anterior=None, progresso=None):
    cfg = esteira.carregar_config()
    if progresso:
        cfg["progresso"] = progresso
    videos = [str(Path(v).resolve()) for v in videos]
    origem = esteira.raiz(videos)
    # ao acrescentar vídeos, o projeto continua: leva pedidos, textos e thumbnail
    anterior = anterior or ultimo_projeto(videos)
    estado = carregar(anterior) if anterior else {"pedidos": {}, "itens": {}}
    if pedido:
        estado["pedidos"].setdefault("video", []).append(pedido)
    pasta = esteira.nova_saida(origem)
    cfg["pedido"] = "\n".join(estado["pedidos"].get("video", []))
    clipes = esteira.montar_video(cfg, videos, pasta, com_musica)
    estado["clipes"] = [{k: c[k] for k in ("video", "ini", "fim", "fala", "visao", "destaques")}
                        for c in clipes]
    if anterior:
        cortes.herdar_revisados(anterior, pasta)
    # leva a thumbnail e o texto já aprovados para a pasta nova
    imagem = estado["itens"].get("thumbnail")
    if imagem:
        for arq in [*anterior.glob("base_*.jpg"), anterior / "thumbnail.jpg"]:
            if arq.exists():
                shutil.copy(arq, pasta / arq.name)
    for tipo in TEXTOS:
        if estado["itens"].get(tipo):
            gravar_texto(pasta, tipo, estado["itens"][tipo])
    movidos = esteira.arquivar(videos)
    if movidos:
        cortes.renomear(pasta, movidos)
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
        usuario += "\n\nAjuste só o que foi pedido." if pedido else \
            "\n\nEscreva outra, sem imitar o estilo da anterior. Valem só os pedidos atuais."
    texto = perguntar_ia(cfg, TEXTOS[tipo], usuario).strip().strip('"')
    estado["itens"][tipo] = texto
    gravar_texto(pasta, tipo, texto)
    salvar(pasta, estado)


def elementos():
    return sorted(p.name for p in (AQUI / "estilo" / "elementos").glob("*.png"))


def thumb_de(estado):
    """A thumbnail em camadas; converte a do formato anterior."""
    t = estado["itens"].get("thumbnail")
    if t and "camadas" not in t:
        if not t.get("base"):
            return None
        lista = camadas_iniciais((t.get("final") or {}).get("texto", ""))
        t.update(camadas=lista, historico=[], versao=1, desenhada=False)
    return t


def camadas_iniciais(texto):
    lista = [{"id": 1, "tipo": "fundo", "x": 640, "y": 360, "w": 1280, "giro": 0, "visivel": True}]
    if "logo.png" in elementos():
        lista.append({"id": 2, "tipo": "imagem", "arquivo": "logo.png", "x": 1170, "y": 110,
                      "w": 160, "giro": 0, "visivel": True})
    if texto:
        lista.append({**camadas.TEXTO_NOVO, "id": 3, "texto": texto.upper(),
                      "tam": max(60, min(130, int(1400 / len(texto))))})
    return lista


def mudar(item, lista):
    """Guarda a versão anterior para o Desfazer."""
    if item.get("camadas") and item["camadas"] != lista:
        item["historico"] = (item.get("historico", []) + [item["camadas"]])[-30:]
    item["camadas"] = lista


def gerar_thumbnail(pasta, pedido=""):
    """Sem pedido: thumbnail nova. Com pedido: muda as camadas da atual."""
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    estilo = json.loads((AQUI / "estilo" / "estilo.json").read_text(encoding="utf-8"))
    item = thumb_de(estado)
    tem_base = item and (pasta / item["base"]).exists()
    if not (pedido and tem_base):
        momentos = esteira.momentos_para_thumbnail(estado["clipes"])
        giro = estado.get("giro", 0) % max(1, len(momentos))
        estado["giro"] = giro + 2
        quadros = thumbnail.candidatos(cfg, momentos[giro:] + momentos[:giro], pasta)
        if not quadros:
            raise RuntimeError("Não consegui extrair quadros dos vídeos.")
        antes = " ".join(c.get("texto", "") for c in item["camadas"]) if item else ""
        proposto = camadas.plano_novo(cfg, estilo, quadros, resumo(estado), antes.strip())
        q = proposto.get("quadro")
        q = q if isinstance(q, int) and 0 <= q < len(quadros) else 0
        item = item or {"versao": 0, "historico": []}
        # cada fundo tem seu arquivo, para o Desfazer voltar também à imagem
        base = f"base_{item['versao'] + 1}.jpg"
        shutil.copy(quadros[q], pasta / base)
        lista = camadas_iniciais(str(proposto.get("texto", ""))[:40])
        lista[0]["arquivo"] = base
        mudar(item, lista)
        item.update(base=base, arquivo="thumbnail.jpg")
        estado["itens"]["thumbnail"] = item
    else:
        imagem = pasta / item["arquivo"]
        mudar(item, camadas.interpretar(
            cfg, imagem if imagem.exists() else pasta / item["base"], item["camadas"],
            elementos(), pedido))
    item.update(versao=item["versao"] + 1, desenhada=False)
    salvar(pasta, estado)


def salvar_thumbnail(pasta, lista, jpg):
    """A tela mandou as camadas editadas e o desenho pronto."""
    estado = carregar(pasta)
    item = thumb_de(estado)
    mudar(item, lista)
    item.update(arquivo="thumbnail.jpg", desenhada=True)
    (pasta / "thumbnail.jpg").write_bytes(jpg)
    salvar(pasta, estado)


def desfazer_thumbnail(pasta):
    estado = carregar(pasta)
    item = thumb_de(estado)
    if item and item.get("historico"):
        item["camadas"] = item["historico"].pop()
        item.update(versao=item["versao"] + 1, desenhada=False)
        salvar(pasta, estado)


def remover_pedido(pasta, tipo, indice):
    estado = carregar(pasta)
    lista = estado["pedidos"].get(tipo, [])
    if 0 <= indice < len(lista):
        lista.pop(indice)
    salvar(pasta, estado)
