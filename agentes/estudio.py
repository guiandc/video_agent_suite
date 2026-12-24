"""Gera um item por vez para a interface e guarda os pedidos de ajuste."""
import time, json, shutil
from pathlib import Path
import esteira
from . import camadas, cortes, versoes
from .comum import perguntar_ia, rodar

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
    for pasta in versoes.pastas(esteira.raiz(videos)):
        estado = carregar(pasta)
        if estado and set(estado.get("videos", [])) == set(videos):
            return pasta
    return None


def gerar_video(videos, pedido="", com_musica=True, anterior=None, progresso=None, alvo_seg=None,
                tipo="full", projeto=""):
    cfg = esteira.carregar_config()
    if progresso:
        cfg["progresso"] = progresso
    cfg["alvo_seg"] = alvo_seg
    videos = [str(Path(v).resolve()) for v in videos]
    origem = esteira.raiz(videos)
    # ao acrescentar vídeos, o projeto continua: leva pedidos, textos e thumbnail
    anterior = anterior or ultimo_projeto(videos)
    estado = carregar(anterior) if anterior else {"pedidos": {}, "itens": {}}
    if pedido:
        estado["pedidos"].setdefault("video", []).append(pedido)
    pasta = esteira.nova_saida(origem, tipo)
    cfg["pedido"] = "\n".join(estado["pedidos"].get("video", []))
    clipes = esteira.montar_video(cfg, videos, pasta, com_musica)
    estado["clipes"] = [{k: c[k] for k in ("video", "ini", "fim", "fala", "visao", "destaques")}
                        for c in clipes]
    if anterior:
        cortes.herdar_revisados(anterior, pasta)
    # leva a thumbnail e o texto já aprovados para a pasta nova
    imagem = estado["itens"].get("thumbnail")
    if imagem:
        for arq in anterior.glob("thumbnail*.*"):
            shutil.copy(arq, pasta / arq.name)
    for tipo in TEXTOS:
        if estado["itens"].get(tipo):
            gravar_texto(pasta, tipo, estado["itens"][tipo])
    for velho in ("tempos", "tempos_erro"):
        estado.pop(velho, None)
    estado.update(videos=videos, projeto=projeto, criado=time.time(),
                  duracao=sum(c["fim"] - c["ini"] for c in clipes))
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


def momentos_livres(clipes, usados, quantos=6):
    """Quadros ainda não usados como fundo, espalhados pelo vídeo inteiro."""
    passo = max(1.0, sum(c["fim"] - c["ini"] for c in clipes) / 40)
    todos = []
    for c in clipes:
        t = c["ini"] + min(passo, c["fim"] - c["ini"]) / 2
        while t < c["fim"]:
            todos.append([c["video"], round(t, 2)])
            t += passo
    nome = lambda v: Path(v).name
    livres = [m for m in todos if not any(nome(m[0]) == nome(v) and abs(m[1] - t) < passo / 2
                                          for v, t in usados)]
    if not livres:  # acabaram: recomeça, menos o último
        livres = [m for m in todos if not usados or m != usados[-1]] or todos
        usados.clear()
    salto = max(1, len(livres) // quantos)
    return livres[salto // 2::salto][:quantos]


def extrair(cfg, video, seg, arq, filtro=()):
    rodar([cfg["ffmpeg"], "-y", "-ss", f"{seg:.3f}", "-i", video, "-frames:v", "1", *filtro,
           "-q:v", "2", arq])
    return arq.exists()


def gerar_thumbnail(pasta, parte=""):
    """parte: "fundo" troca só a imagem, "frase" só o texto, vazio troca os dois.
    Cada geração tem número próprio, para nunca apagar o que foi editado no GIMP."""
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    estilo = json.loads((AQUI / "estilo" / "estilo.json").read_text(encoding="utf-8"))
    item = estado["itens"].get("thumbnail") or {}
    atual = pasta / item.get("quadro", "nao_existe")
    if parte and not atual.is_file():
        raise RuntimeError("Gere uma thumbnail nova (⟳ no topo) antes de trocar só uma parte.")
    usados, momentos, quadros = estado.get("fundos_usados", []), [], []
    if parte != "frase":
        for video, seg in momentos_livres(estado["clipes"], usados):
            arq = pasta / f"quadro_{len(quadros)}.jpg"
            arq.unlink(missing_ok=True)
            if extrair(cfg, video, seg, arq, ("-vf", "scale=640:-2")):
                momentos.append([video, seg])
                quadros.append(arq)
    else:
        quadros = [atual]
    if not quadros:
        raise RuntimeError("Não consegui extrair quadros dos vídeos.")

    frases = estado.get("frases_usadas", [])
    for tentativa in (1, 2):
        plano = camadas.planejar(cfg, estilo, quadros, resumo(estado), "; ".join(frases[-8:]))
        nova = str(plano.get("texto", "")).strip()
        if parte == "fundo" or nova.upper() not in [f.upper() for f in frases]:
            break
    else:
        if parte == "frase":
            raise RuntimeError("A IA repetiu uma frase já usada. Tente de novo.")

    numero = item.get("numero", 0) + 1
    while (pasta / f"thumbnail_{numero}.jpg").exists():
        numero += 1
    nome = f"thumbnail_{numero}"
    quadro = pasta / f"{nome}_quadro.jpg"
    if parte == "frase":
        shutil.copy(atual, quadro)
    else:
        q = plano.get("quadro")
        q = q if isinstance(q, int) and 0 <= q < len(quadros) else 0
        extrair(cfg, *momentos[q], quadro)  # o escolhido, na resolução original
        estado["fundos_usados"] = usados + [momentos[q]]
    if parte == "fundo":
        plano = {"texto": item.get("texto", ""), "layout": item.get("layout")}
    elif nova:
        estado["frases_usadas"] = (frases + [nova])[-30:]
    camadas.montar(cfg, estilo, plano, quadro, AQUI / "estilo", pasta, nome)
    estado["itens"]["thumbnail"] = {"numero": numero, "arquivo": nome + ".jpg",
                                    "quadro": quadro.name, "texto": str(plano.get("texto", "")),
                                    "layout": plano.get("layout")}
    salvar(pasta, estado)


def remover_pedido(pasta, tipo, indice):
    estado = carregar(pasta)
    lista = estado["pedidos"].get(tipo, [])
    if 0 <= indice < len(lista):
        lista.pop(indice)
    salvar(pasta, estado)
