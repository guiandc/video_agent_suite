"""Gera um item por vez para a interface e guarda os pedidos de ajuste."""
import time, json, operator, shutil, tempfile
from pathlib import Path
import esteira
from . import andamento, caminhos, camadas, cortes, perfis, publicacao, versoes
from .projeto import escrever
from .comum import perguntar_ia, rodar

AQUI = esteira.AQUI

TEXTOS = {
    "titulo": "Escreva UM título de YouTube em português do Brasil, até 70 caracteres, fiel ao "
              "vídeo. Responda só com o título.",
    "descricao": "Escreva UMA descrição de YouTube em português do Brasil, com 2 parágrafos curtos. "
                 "Não invente fatos nem links. Responda só com a descrição.",
    "tags": "Escreva de 10 a 15 tags de YouTube em português do Brasil, fiéis ao vídeo, da mais "
            "importante para a menos. Sem # e sem inventar assuntos. Responda só com as tags, "
            "separadas por vírgula.",
}


def limpar_tags(texto, limite=500):
    """Separadas por vírgula, sem repetir e dentro do limite do YouTube."""
    tags, vistas, total = [], set(), 0
    for tag in texto.replace("\n", ",").split(","):
        tag = " ".join(tag.strip(" \t\"'#.-*<>").split())
        # o YouTube conta a vírgula e, em tag com espaço, também duas aspas
        custo = len(tag) + (2 if " " in tag else 0) + bool(tags)
        if tag and tag.lower() not in vistas and total + custo <= limite:
            tags.append(tag)
            vistas.add(tag.lower())
            total += custo
    return ", ".join(tags)


def carregar(pasta):
    arq = caminhos.arq(pasta, "estado.json")
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None


def salvar(pasta, estado):
    escrever(caminhos.arq(pasta, "estado.json", True), estado)



def ultimo_projeto(videos):
    """O projeto é o grupo de vídeos: a última edição feita com exatamente os mesmos."""
    for pasta in versoes.pastas(esteira.raiz(videos)):
        estado = carregar(pasta)
        if estado and set(estado.get("videos", [])) == set(videos):
            return pasta
    return None


def gerar_video(videos, pedido="", sons=None, anterior=None, progresso=None, alvo_seg=None,
                tipo="full", projeto=""):
    cfg = esteira.carregar_config()
    if progresso:
        cfg["progresso"] = progresso
    cfg["alvo_seg"] = alvo_seg
    cfg["sons"] = sons
    videos = [str(Path(v).resolve()) for v in videos]
    origem = esteira.raiz(videos)
    # o projeto continua: pedidos e histórico da thumbnail passam para a versão nova.
    # Título, descrição, legendas e thumbnail dependem do vídeo final, que vai mudar.
    anterior = anterior or ultimo_projeto(videos)
    estado = carregar(anterior) if anterior else {"pedidos": {}}
    estado = {k: v for k, v in estado.items()
              if k in ("pedidos", "fundos_usados", "fundos_vistos", "frases_usadas")}
    estado["itens"] = {}
    if pedido:
        estado["pedidos"].setdefault("video", []).append(pedido)
    pasta = esteira.nova_saida(origem, tipo)
    cfg["pedido"] = "\n".join(estado["pedidos"].get("video", []))
    try:
        clipes = esteira.montar_video(cfg, videos, pasta, cortes.decisoes(anterior))
    except andamento.Cancelado:  # a versão pela metade sai; o cache das análises fica
        shutil.rmtree(pasta, ignore_errors=True)
        raise
    estado["clipes"] = [{k: c[k] for k in ("video", "ini", "fim", "fala", "visao", "destaques")}
                        for c in clipes]
    estado.update(videos=videos, projeto=projeto, criado=time.time(),
                  duracao=sum(c["fim"] - c["ini"] for c in clipes))
    # sem alvo, vale o tamanho real; com alvo, a estimativa feita antes de encurtar
    estado["duracao_auto"] = cfg.get("duracao_auto", 0) if alvo_seg else estado["duracao"]
    estado["aviso_musica"] = cfg.get("aviso_musica", "")
    salvar(pasta, estado)
    return pasta


def descricao_completa(texto, capitulos, perfil):
    """Como vai para o YouTube: com os capítulos e o texto fixo do canal."""
    texto = publicacao.com_capitulos(texto, capitulos)
    fixo = perfis.ler(perfil)["texto_fixo"]
    return f"{texto}\n\n{fixo}".strip() if fixo else texto


def gravar_texto(pasta, tipo, texto, perfil):
    if tipo == "descricao":
        texto = descricao_completa(texto, (carregar(pasta) or {}).get("capitulos"), perfil)
    caminhos.arq(pasta, f"{tipo}.txt", True).write_text(texto, encoding="utf-8")


def resumo(estado):
    finais = estado.get("falas_finais")
    if finais:  # amostra do vídeo final inteiro, não só do começo
        linhas = [f["texto"] for f in finais]
        passo = max(1, -(-len("\n".join(linhas)) // 9000))
        return "\n".join(linhas[::passo])[:9000]
    return "\n".join(c["fala"] or c["visao"] for c in estado["clipes"])[:9000]


def gerar_texto(pasta, tipo, pedido="", perfil=None):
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
    if tipo == "tags":
        texto = limpar_tags(texto)
        if not texto:
            raise RuntimeError("A IA não devolveu tags. Clique em ⟳ para tentar de novo.")
    estado["itens"][tipo] = texto
    salvar(pasta, estado)
    gravar_texto(pasta, tipo, texto, perfil)
    if tipo == "descricao" and estado.get("falas_finais") and not estado.get("capitulos"):
        estado["capitulos"] = publicacao.capitulos(cfg, estado["falas_finais"],
                                                   estado["duracao_final"])
        salvar(pasta, estado)
        gravar_texto(pasta, tipo, texto, perfil)


def preparar_final(pasta, video):
    """Transcreve o vídeo final. O que foi feito para outro arquivo deixa de valer."""
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    falas, duracao = publicacao.transcrever(cfg, video, AQUI / "cache")
    estado.update(final=str(video), falas_finais=falas, duracao_final=duracao, itens={})
    estado.pop("capitulos", None)
    salvar(pasta, estado)


def momentos_livres(clipes, usados, quantos=24):
    """Momentos ainda não usados como fundo, espalhados pelo vídeo inteiro."""
    passo = max(0.5, sum(c["fim"] - c["ini"] for c in clipes) / 96)
    todos = []
    for c in clipes:
        t = c["ini"] + min(passo, c["fim"] - c["ini"]) / 2
        while t < c["fim"]:
            todos.append([c["video"], round(t, 2)])
            t += passo
    nome = lambda v: Path(v).name
    livres = [m for m in todos if not any(nome(m[0]) == nome(v) and abs(m[1] - t) < passo / 2
                                          for v, t in usados)]
    if not livres:  # acabaram: recomeça
        livres = todos
        usados.clear()
    n = min(quantos, len(livres))
    return [livres[int((i + 0.5) * len(livres) / n)] for i in range(n)]


def extrair(cfg, video, seg, arq, filtro=()):
    rodar([cfg["ffmpeg"], "-y", "-ss", f"{seg:.3f}", "-i", video, "-frames:v", "1", *filtro,
           "-q:v", "2", arq])
    return arq.exists()


def medir(cfg, arq):
    """Nitidez, brilho e uma miniatura 16x9 em cinza para comparar imagens."""
    px = rodar([cfg["ffmpeg"], "-v", "error", "-i", arq, "-vf", "scale=640:360,format=gray",
                "-f", "rawvideo", "-"])
    nitidez = sum(map(abs, map(operator.sub, px, px[1:]))) / len(px)
    mini = [sum(px[y * 640 + x] for y in range(l * 40 + 4, l * 40 + 40, 8)
                for x in range(c * 40 + 4, c * 40 + 40, 8)) // 25
            for l in range(9) for c in range(16)]
    return nitidez, sum(px) / len(px), mini


def distancia(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def quadros_para_escolher(cfg, estado, temp, quantos=8):
    """Sem IA: descarta quadros escuros, estourados ou parecidos com fundos já usados e,
    em cada trecho do vídeo, fica com o mais nítido."""
    usados, vistos = estado.get("fundos_usados", []), estado.get("fundos_vistos", [])
    lista = []
    for n, (video, seg) in enumerate(momentos_livres(estado["clipes"], usados)):
        arq = temp / f"quadro_{n}.jpg"
        if extrair(cfg, video, seg, arq, ("-vf", "scale=768:-2")):
            nitidez, brilho, mini = medir(cfg, arq)
            novidade = min((distancia(mini, v) for v in vistos), default=255)
            lista.append({"momento": [video, seg], "arq": arq, "nitidez": nitidez,
                          "brilho": brilho, "mini": mini, "novidade": novidade})
    claros = [q for q in lista if 35 < q["brilho"] < 220] or lista
    novos = [q for q in claros if q["novidade"] >= 8]
    if not novos:  # vídeo muito parado: vale o que for mais diferente do que já saiu
        novos = sorted(claros, key=lambda q: -q["novidade"])[:quantos]
        novos.sort(key=lambda q: lista.index(q))
    n = min(quantos, len(novos))
    return [max(novos[i * len(novos) // n:(i + 1) * len(novos) // n], key=lambda q: q["nitidez"])
            for i in range(n)], usados


def assunto(estado):
    """Título e amostra do vídeo inteiro, não só do começo."""
    if estado.get("falas_finais"):
        partes = [resumo(estado)[:4500]]
    else:
        partes = [f"{c['visao']} | {c['fala']}"[:300] for c in estado["clipes"]]
    passo = max(1, -(-len(partes) // 14))
    titulo = estado["itens"].get("titulo", "")
    return (f"TÍTULO: {titulo}\n" if titulo else "") + "VÍDEO:\n" + "\n".join(partes[::passo])[:4500]


def gerar_thumbnail(pasta, momento=None, perfil=None, travar=False):
    """Sem momento: fundo e frase novos. Com (vídeo, segundos): o dono escolheu o quadro e a
    frase atual é mantida. Com travar (cadeado): mesmo fundo e frase nova. Cada geração tem número próprio, para nunca apagar o que foi
    editado no GIMP."""
    with tempfile.TemporaryDirectory() as temp:  # os quadros de trabalho somem no fim
        _gerar_thumbnail(pasta, Path(temp), momento, perfil, travar)


def _gerar_thumbnail(pasta, temp, momento, perfil, travar):
    cfg, estado = esteira.carregar_config(), carregar(pasta)
    perfis.interpretar(cfg, perfil)  # só chama a IA se as orientações mudaram
    estilo, pasta_perfil = perfis.ler(perfil), perfis.pasta(perfil)
    item = estado["itens"].get("thumbnail") or {}
    frases = estado.get("frases_usadas", [])
    primeiro = next((e["id"] for e in estilo["elementos"] if e["tipo"] == "texto"), None)
    # thumbnails antigas guardavam uma frase só
    atuais = item.get("textos") or ({primeiro: item["texto"]} if item.get("texto") else {})
    frases = list(dict.fromkeys(frases + list(atuais.values())))
    do_dono = momento is not None  # quadro escolhido na linha do tempo: mantém os textos
    if travar and not do_dono and item:  # as de antes não guardavam o momento: é o último usado
        momento = item.get("momento") or (estado.get("fundos_usados") or [None])[-1]
    if momento:
        usados = estado.get("fundos_usados", [])
        amostra = temp / "amostra.jpg"
        if not extrair(cfg, *momento, amostra, ("-vf", "scale=768:-2")):
            raise RuntimeError("Não consegui extrair esse quadro. Escolha um pouco antes.")
        escolhido = {"momento": list(momento), "mini": medir(cfg, amostra)[2]}
        plano = {"layout": item.get("layout")}
        sobre = assunto(estado)
    else:
        opcoes, usados = quadros_para_escolher(cfg, estado, temp)
        if not opcoes:
            raise RuntimeError("Não consegui extrair quadros dos vídeos.")
        sobre = assunto(estado)
        plano = camadas.escolher_quadro(cfg, estilo, [q["arq"] for q in opcoes], sobre)
        q = plano.get("quadro")
        escolhido = opcoes[q if isinstance(q, int) and 0 <= q < len(opcoes) else 0]
        print(f"Fundo escolhido em {escolhido['momento'][1]} s: {plano.get('motivo', '')}")

    numero = item.get("numero", 0) + 1
    while (caminhos.thumbs(pasta) / f"thumbnail_{numero}.jpg").exists():
        numero += 1
    nome = f"thumbnail_{numero}"
    quadro = temp / "escolhido.jpg"
    extrair(cfg, *escolhido["momento"], quadro)  # o escolhido, na resolução original
    try:
        elementos = camadas.elementos_para(cfg, estilo, quadro, sobre)
        textos = {}
        for e in (e for e in elementos if e["tipo"] == "texto"):
            # quadro escolhido pelo dono mantém os textos; o ⟳ gera outros
            textos[e["id"]] = e["fixo"] or (do_dono and atuais.get(e["id"])) \
                or camadas.criar_frase(cfg, e["regras"], sobre, frases + list(textos.values()))
        plano["textos"] = textos
        camadas.montar(cfg, estilo, plano, quadro, pasta_perfil, pasta, nome, elementos)
    except andamento.Cancelado:  # não deixa uma thumbnail pela metade
        (caminhos.thumbs(pasta) / f"{nome}.jpg").unlink(missing_ok=True)
        if not caminhos.antiga(pasta):
            shutil.rmtree(caminhos.camadas(pasta, nome), ignore_errors=True)
        raise
    estado["fundos_usados"] = [m for m in usados if list(m) != list(escolhido["momento"])] \
        + [escolhido["momento"]]
    estado["fundos_vistos"] = (estado.get("fundos_vistos", []) + [escolhido["mini"]])[-40:]
    estado["frases_usadas"] = list(dict.fromkeys(frases + list(textos.values())))[-30:]
    estado["itens"]["thumbnail"] = {"numero": numero, "arquivo": nome + ".jpg",
                                    "textos": textos, "momento": list(escolhido["momento"]),
                                    "layout": plano.get("layout")}
    salvar(pasta, estado)


def remover_pedido(pasta, tipo, indice):
    estado = carregar(pasta)
    lista = estado["pedidos"].get(tipo, [])
    if 0 <= indice < len(lista):
        lista.pop(indice)
    salvar(pasta, estado)
