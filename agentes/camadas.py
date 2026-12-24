"""Monta a thumbnail em camadas e grava um .ora (OpenRaster), que o GIMP abre."""
import base64, json, re, shutil, struct, zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr
from .comum import rodar, perguntar_ia

L, A = 1920, 1080


def planejar(cfg, estilo, quadros, assunto, anterior):
    """A IA escolhe o quadro, o texto e onde ele fica."""
    sistema = ("Você é designer de thumbnails. Escolha o quadro mais nítido e expressivo.\n"
               f"Regras: {estilo['regras']}\nLayouts: {', '.join(estilo['layouts'])}\n"
               'Responda só com JSON: {"quadro": 0, "texto": "...", "layout": "..."}')
    texto = f"VÍDEO:\n{assunto[:2000]}"
    if anterior:
        texto += f"\nFaça diferente de: {anterior}"
    conteudo = [{"type": "text", "text": texto}]
    for n, q in enumerate(quadros):
        conteudo += [{"type": "text", "text": f"Quadro {n}:"}, {"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(q.read_bytes()).decode()}}]
    resposta = perguntar_ia(cfg, sistema, conteudo)
    try:
        return json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("O modelo não respondeu no formato esperado. Tente de novo.") from None


def tamanho_png(arq):
    return struct.unpack(">II", arq.read_bytes()[16:24])


def montar(cfg, estilo, plano, quadro, pasta_estilo, pasta, nome):
    """Grava <nome>.ora (camadas) e <nome>.jpg (como ficou) dentro de pasta."""
    trabalho = pasta / f"{nome}_camadas"
    trabalho.mkdir(exist_ok=True)
    ff = [cfg["ffmpeg"], "-y"]
    fundo = trabalho / "fundo.png"
    rodar(ff + ["-i", quadro, "-vf", f"scale={L}:{A}:force_original_aspect_ratio=increase,"
                f"crop={L}:{A},eq=contrast={estilo['contraste']}:saturation={estilo['saturacao']}",
                "-frames:v", "1", fundo])
    lista = [("Fundo", fundo, 0, 0)]  # de baixo para cima

    logo = pasta_estilo / "elementos" / "logo.png"
    if logo.exists():
        arq = trabalho / "logo.png"
        rodar(ff + ["-i", logo, "-vf", "scale=240:240:force_original_aspect_ratio=decrease,"
                    "format=rgba", "-frames:v", "1", arq])
        lista.append(("Logo", arq, L - tamanho_png(arq)[0] - 45, 45))

    texto = str(plano.get("texto", "")).strip().upper()[:40]
    fonte = Path(cfg.get("fonte_thumb", ""))
    if texto and fonte.is_file():
        # nomes relativos evitam ter de escapar caminhos do Windows no filtro
        shutil.copy(fonte, trabalho / "fonte.ttf")
        (trabalho / "texto.txt").write_text(texto, encoding="utf-8")
        layout = estilo["layouts"].get(plano.get("layout")) or next(iter(estilo["layouts"].values()))
        rodar(ff + ["-f", "lavfi", "-i", f"color=c=black@0.0:s={L}x{A},format=rgba", "-vf",
                    "drawtext=fontfile=fonte.ttf:textfile=texto.txt:expansion=none:"
                    f"fontsize={min(195, int(2100 / len(texto)))}:fontcolor={estilo['cor_texto']}:"
                    f"borderw={round(estilo['espessura_borda'] * 1.5)}:"
                    f"bordercolor={estilo['cor_borda']}:x={layout['x']}:y={layout['y']}",
                    "-frames:v", "1", "texto.png"], cwd=trabalho)
        lista.append((f"Texto - {texto}", trabalho / "texto.png", 0, 0))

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
    rodar(ff + ["-i", junto, "-q:v", "2", pasta / f"{nome}.jpg"])
    escrever_ora(pasta / f"{nome}.ora", lista, junto, cfg)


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
