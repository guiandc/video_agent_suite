"""Monta a thumbnail em camadas e grava um .ora (OpenRaster), que o GIMP abre."""
import base64, json, re, shutil, struct, tempfile, zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr
from .comum import rodar, perguntar_ia
from . import caminhos

L, A = 1920, 1080


def _json(resposta):
    try:
        return json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("O modelo não respondeu no formato esperado. Tente de novo.") from None


def escolher_quadro(cfg, estilo, quadros, assunto):
    """A IA olha os quadros e fica com o que melhor explica o vídeo."""
    sistema = ("Você escolhe o fundo de uma thumbnail. Primeiro entenda do que o vídeo trata. "
               "Depois escolha o quadro que, sozinho, mostra esse assunto: a pessoa, o objeto, o "
               "lugar ou a ação principal, bem visível, nítido e sem transição.\n"
               f"Layouts para o texto (não cubra rostos): {', '.join(estilo['layouts'])}\n"
               "Regras dos textos (use o que valer para o fundo): "
               f"{' | '.join(e['regras'] for e in estilo['elementos'] if e['tipo'] == 'texto')}\n"
               'Responda só com JSON: {"quadro": 0, "motivo": "...", "layout": "..."}')
    conteudo = [{"type": "text", "text": assunto}]
    for n, q in enumerate(quadros):
        conteudo += [{"type": "text", "text": f"Quadro {n}:"}, {"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(q.read_bytes()).decode()}}]
    return _json(perguntar_ia(cfg, sistema, conteudo))


def criar_frase(cfg, regras, assunto, usadas):
    """Pede várias frases e fica com a primeira inédita: quem barra repetição é o código."""
    chave = lambda f: re.sub(r"\W+", "", f).upper()
    vistas = {chave(f) for f in usadas}
    sistema = ("Você escreve um texto de thumbnail. Regra do dono para este texto (use o que valer para "
               f"o que escrever):\n{regras or 'Frase curta e fiel ao vídeo.'}\n"
               "Não invente números nem nomes que não estejam no material.\n"
               "Proponha 8 frases bem diferentes entre si, com outras palavras e outros ângulos.\n"
               'Responda só com JSON: {"frases": ["..."]}')
    texto = assunto
    if usadas:
        texto += "\n\nJÁ USADAS (não repita): " + "; ".join(usadas[-15:])
    for _ in range(2):
        for f in _json(perguntar_ia(cfg, sistema, texto)).get("frases", []):
            if chave(str(f)) and chave(str(f)) not in vistas:
                return str(f).strip()
    raise RuntimeError("A IA só repetiu frases já usadas. Tente de novo.")


def tamanho_png(arq):
    return struct.unpack(">II", arq.read_bytes()[16:24])


def escolher_elementos(cfg, condicionais, quadro, assunto):
    """A IA olha o fundo e diz em quais elementos a regra do dono se aplica."""
    sistema = ("Você decide quais elementos entram numa thumbnail. Cada um tem a regra de uso "
               "escrita pelo dono. Na dúvida, não use.\n"
               + "\n".join(f"{n}: {e['nome']} - usar quando: {e['quando']}"
                           for n, e in enumerate(condicionais))
               + '\nResponda só com JSON: {"usar": [0]}')
    conteudo = [{"type": "text", "text": assunto}, {"type": "image_url", "image_url": {
        "url": "data:image/jpeg;base64," + base64.b64encode(quadro.read_bytes()).decode()}}]
    usar = _json(perguntar_ia(cfg, sistema, conteudo)).get("usar")
    if not isinstance(usar, list):
        raise RuntimeError("O modelo não respondeu no formato esperado. Tente de novo.")
    return [e for n, e in enumerate(condicionais) if n in usar]


def elementos_para(cfg, perfil, quadro, assunto):
    """Os de "sempre" entram direto; só os com regra passam pela IA."""
    fixos = [e for e in perfil["elementos"] if e["quando"].strip().lower() == "sempre"]
    outros = [e for e in perfil["elementos"] if e not in fixos]
    if outros and cfg.get("usar_ia", True):
        with tempfile.TemporaryDirectory() as temp:
            mini = Path(temp) / "mini.jpg"
            rodar([cfg["ffmpeg"], "-y", "-i", quadro, "-vf", "scale=768:-2", "-frames:v", "1", mini])
            fixos = fixos + escolher_elementos(cfg, outros, mini, assunto)
    return fixos


def tela_toda(regras):
    return bool(re.search(r"tela\s+(inteira|toda|cheia)|toda\s+a\s+tela", regras, re.I))


def opacidade(regras):
    """"50% de opacidade", "opacidade de 50%" ou "30% de transparência" -> 0.0 a 1.0.
    É lido pelo código, direto das regras, sem depender da IA."""
    m = re.search(r"(\d{1,3})\s*%\s*(?:de\s+)?(opacidade|transpar[eê]ncia)"
                  r"|(opacidade|transpar[eê]ncia)\s*(?:de|em|:)?\s*(\d{1,3})\s*%", regras, re.I)
    if not m:
        return 1.0
    n = min(100, int(m[1] or m[4])) / 100
    return 1 - n if (m[2] or m[3]).lower().startswith("transp") else n


def transparente(regras):
    """Pedaço de filtro do FFmpeg que aplica a opacidade, se houver."""
    o = opacidade(regras)
    return "" if o == 1 else f",colorchannelmixer=aa={o:.2f}"


def lugar(posicao, largura, altura, margem=45):
    v, h = posicao.split("_")
    x = {"esquerda": margem, "centro": (L - largura) // 2, "direita": L - largura - margem}[h]
    y = {"cima": margem, "meio": (A - altura) // 2, "baixo": A - altura - margem}[v]
    return x, y


def lugar_texto(perfil, posicao, layout):
    """Sem posição nas regras, vale o layout que a IA escolheu olhando o fundo."""
    if not posicao:
        onde = perfil["layouts"].get(layout) or next(iter(perfil["layouts"].values()))
        return f"x={onde['x']}:y={onde['y']}"
    v, h = posicao.split("_")
    x = {"esquerda": "50", "centro": "(w-text_w)/2", "direita": "w-text_w-50"}[h]
    y = {"cima": "60", "meio": "(h-text_h)/2", "baixo": "h-text_h-50"}[v]
    return f"x={x}:y={y}"


def montar(cfg, perfil, plano, quadro, pasta_perfil, pasta, nome, elementos):
    """Grava <nome>.jpg (como ficou), o <nome>.ora do GIMP e uma imagem por camada."""
    with tempfile.TemporaryDirectory() as temp:
        lista, junto = compor(cfg, perfil, plano, quadro, pasta_perfil, Path(temp), elementos)
        rodar([cfg["ffmpeg"], "-y", "-i", junto, "-q:v", "2",
               caminhos.thumbs(pasta, True) / f"{nome}.jpg"])
        destino = caminhos.camadas(pasta, nome, True)
        for _, arq, _, _ in lista:  # o resto da pasta temporária é descartado
            shutil.copy(arq, destino / arq.name)
        escrever_ora(caminhos.ora(pasta, nome), lista, junto, cfg)


def compor(cfg, perfil, plano, quadro, pasta_perfil, trabalho, elementos):
    """-> (camadas de baixo para cima, imagem final)"""
    ff = [cfg["ffmpeg"], "-y"]
    fundo = trabalho / "fundo.png"
    rodar(ff + ["-i", quadro, "-vf", f"scale={L}:{A}:force_original_aspect_ratio=increase,"
                f"crop={L}:{A},eq=contrast={perfil['contraste']}:saturation={perfil['saturacao']}",
                "-frames:v", "1", fundo])
    lista = [("Fundo", fundo, 0, 0)]

    imagens = [e for e in elementos if e["tipo"] == "imagem"]
    # o que cobre a tela toda (moldura) fica por baixo dos outros
    for e in sorted(imagens, key=lambda e: not (e["largura"] == "tela" or tela_toda(e["regras"]))):
        origem = pasta_perfil / e["arquivo"]
        if not origem.is_file():
            continue
        cheio = e["largura"] == "tela" or tela_toda(e["regras"])
        escala = f"{L}:{A}" if cheio else f"{int(e['largura'])}:{A}:force_original_aspect_ratio=decrease"
        arq = trabalho / origem.name
        rodar(ff + ["-i", origem, "-vf", f"scale={escala},format=rgba{transparente(e['regras'])}", "-frames:v", "1", arq])
        lista.append((e["nome"], arq, *((0, 0) if cheio else lugar(e["posicao"], *tamanho_png(arq)))))

    for n, e in enumerate(e for e in elementos if e["tipo"] == "texto"):
        texto = str(plano.get("textos", {}).get(e["id"], "")).strip().upper()[:40]
        fonte = pasta_perfil / e["arquivo"] if e["arquivo"] else Path(cfg.get("fonte_thumb", ""))
        if not texto or not fonte.is_file():
            continue
        # nomes relativos evitam ter de escapar caminhos do Windows no filtro
        shutil.copy(fonte, trabalho / f"fonte_{n}.ttf")
        (trabalho / f"texto_{n}.txt").write_text(texto, encoding="utf-8")
        rodar(ff + ["-f", "lavfi", "-i", f"color=c=black@0.0:s={L}x{A},format=rgba", "-vf",
                    f"drawtext=fontfile=fonte_{n}.ttf:textfile=texto_{n}.txt:expansion=none:"
                    f"fontsize={min(int(e['tamanho']), int(2100 / len(texto)))}:fontcolor={e['cor']}:"
                    f"borderw={round(e['espessura'] * 1.5)}:bordercolor={e['borda']}:"
                    + lugar_texto(perfil, e["posicao"], plano.get("layout")) + transparente(e["regras"]),
                    "-frames:v", "1", f"texto_{n}.png"], cwd=trabalho)
        lista.append((f"Texto - {texto}", trabalho / f"texto_{n}.png", 0, 0))

    junto = trabalho / "junto.png"
    cmd, atual, filtros = ff[:], "[0:v]", []
    for n, (_, arq, x, y) in enumerate(lista):
        cmd += ["-i", arq]
        if n:
            filtros.append(f"{atual}[{n}:v]overlay={x}:{y}[v{n}]")
            atual = f"[v{n}]"
    if filtros:
        cmd += ["-filter_complex", ";".join(filtros), "-map", atual]
    rodar(cmd + ["-frames:v", "1", junto])
    return lista, junto


def exemplo(cfg, perfil, pasta_perfil):
    """Thumbnail de teste com fundo liso, todos os elementos e sem IA. -> bytes do JPG"""
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        quadro = temp / "quadro.png"
        rodar([cfg["ffmpeg"], "-y", "-f", "lavfi", "-i", f"color=c=0x5a6b85:s={L}x{A}",
               "-frames:v", "1", quadro])
        textos = [e for e in perfil["elementos"] if e["tipo"] == "texto"]
        plano = {"textos": {e["id"]: e["fixo"] or ("TEXTO DE EXEMPLO" if not n else e["nome"])
                            for n, e in enumerate(textos)},
                 "layout": next(iter(perfil["layouts"]))}
        _, junto = compor(cfg, perfil, plano, quadro, pasta_perfil, temp, perfil["elementos"])
        rodar([cfg["ffmpeg"], "-y", "-i", junto, "-q:v", "3", temp / "previa.jpg"])
        return (temp / "previa.jpg").read_bytes()


def escrever_ora(destino, lista, junto, cfg):
    mini = junto.with_name("mini.png")
    rodar([cfg["ffmpeg"], "-y", "-i", junto, "-vf", "scale=256:144", "-frames:v", "1", mini])
    camadas = "".join(
        f'<layer name={quoteattr(nome)} src="data/{n}.png" x="{x}" y="{y}" opacity="1.0" '
        'visibility="visible"/>' for n, (nome, _, x, y) in reversed(list(enumerate(lista))))
    with zipfile.ZipFile(destino, "w") as z:
        z.writestr("mimetype", "image/openraster")  # precisa ser o primeiro e sem compressão
        z.writestr("stack.xml", '<?xml version="1.0" encoding="UTF-8"?>'
                   f'<image version="0.0.3" w="{L}" h="{A}"><stack>{camadas}</stack></image>')
        for n, (_, arq, _, _) in enumerate(lista):
            z.write(arq, f"data/{n}.png")
        z.write(junto, "mergedimage.png")
        z.write(mini, "Thumbnails/thumbnail.png")
