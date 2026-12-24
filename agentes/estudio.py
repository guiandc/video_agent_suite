"""Gera um item por vez para a interface e guarda os pedidos de ajuste."""
import json, shutil
from pathlib import Path
import esteira
from . import capa, cortes, thumbnail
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
    for chave in ("arquivo", "base"):
        if imagem and imagem.get(chave) and (anterior / imagem[chave]).exists():
            shutil.copy(anterior / imagem[chave], pasta / imagem[chave])
    if imagem and (anterior / "fonte.ttf").exists():
        shutil.copy(anterior / "fonte.ttf", pasta / "fonte.ttf")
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


def pedidos_thumb(estado):
    # pedidos da versão antiga eram só texto e não têm como ser reaplicados
    return [p for p in estado["pedidos"].get("thumbnail", []) if isinstance(p, dict)]


def redesenhar(pasta, estado):
    cfg = esteira.carregar_config()
    estilo = json.loads((AQUI / "estilo" / "estilo.json").read_text(encoding="utf-8"))
    item = estado["itens"]["thumbnail"]
    pedidos = pedidos_thumb(estado)
    plano = capa.juntar(item["plano"], [p["delta"] for p in pedidos])
    numero = estado.get("versao", 0) + 1
    nome = f"thumbnail_{numero}.jpg"
    capa.desenhar(cfg, estilo, plano, pasta / item["base"], AQUI / "estilo", pasta, nome)
    estado["versao"] = numero
    estado["pedidos"]["thumbnail"] = pedidos
    item.update(arquivo=nome, final=plano)
    salvar(pasta, estado)


def gerar_thumbnail(pasta, pedido="", manual=None):
    """Sem pedido: thumbnail nova. Com pedido ou controle manual: muda a atual."""
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    estilo = json.loads((AQUI / "estilo" / "estilo.json").read_text(encoding="utf-8"))
    if Path(cfg["fonte_thumb"]).exists():
        shutil.copy(cfg["fonte_thumb"], pasta / "fonte.ttf")
    item = estado["itens"].get("thumbnail")
    tem_base = item and item.get("base") and (pasta / item["base"]).exists()
    if not tem_base or not (pedido or manual):
        momentos = esteira.momentos_para_thumbnail(estado["clipes"])
        giro = estado.get("giro", 0) % max(1, len(momentos))
        estado["giro"] = giro + 2
        quadros = thumbnail.candidatos(cfg, momentos[giro:] + momentos[:giro], pasta)
        if not quadros:
            raise RuntimeError("Não consegui extrair quadros dos vídeos.")
        proposto = capa.plano_novo(cfg, estilo, quadros, resumo(estado), item and item.get("final"))
        q = proposto.get("quadro")
        q = q if isinstance(q, int) and 0 <= q < len(quadros) else 0
        base = f"base_{estado.get('versao', 0) + 1}.jpg"
        shutil.copy(quadros[q], pasta / base)
        logo = (AQUI / "estilo" / "elementos" / "logo.png").exists()
        plano = capa.juntar({"texto": "", "layout": next(iter(estilo["layouts"])),
                             "logo": {"mostrar": logo, "posicao": "superior_direito",
                                      "tamanho": "pequeno"},
                             "seta": {"mostrar": False, "alvo": [500, 500]}},
                            [capa.validar(proposto, estilo)])
        item = estado["itens"]["thumbnail"] = {"base": base, "plano": plano}
        estado["itens"]["thumbnail"]["final"] = plano
    if pedido or manual:
        atual = capa.juntar(item["plano"], [p["delta"] for p in pedidos_thumb(estado)])
        if manual:
            delta = capa.validar(manual, estilo)
            delta = {k: v for k, v in delta.items()
                     if capa.juntar(atual, [{k: v}]) != atual}
            if not delta:
                raise RuntimeError("Nada mudou nos controles.")
            pedido = "manual: " + json.dumps(delta, ensure_ascii=False)
        else:
            delta = capa.interpretar(cfg, estilo, pasta / item["base"], atual, pedido)
        estado["pedidos"]["thumbnail"] = pedidos_thumb(estado) + [{"texto": pedido, "delta": delta}]
    redesenhar(pasta, estado)


def remover_pedido(pasta, tipo, indice):
    estado = carregar(pasta)
    lista = estado["pedidos"].get(tipo, [])
    if 0 <= indice < len(lista):
        lista.pop(indice)
    salvar(pasta, estado)
    if tipo == "thumbnail" and estado["itens"].get("thumbnail", {}).get("base"):
        redesenhar(pasta, estado)  # desfaz o efeito na hora, sem IA
