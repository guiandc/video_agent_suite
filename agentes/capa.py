"""Thumbnail da interface. A IA só propõe mudanças num plano; quem desenha é o código."""
import base64, copy, json, math, re, shutil
from pathlib import Path
from .comum import rodar, perguntar_ia

POSICOES = {"centro": ("(W-w)/2", "(H-h)/2"), "superior_esquerdo": ("30", "30"),
            "superior_centro": ("(W-w)/2", "30"), "superior_direito": ("W-w-30", "30"),
            "inferior_esquerdo": ("30", "H-h-30"), "inferior_centro": ("(W-w)/2", "H-h-30"),
            "inferior_direito": ("W-w-30", "H-h-30")}
TAMANHOS = {"pequeno": 160, "medio": 280, "grande": 560}

FORMATO = """Formato (inclua SOMENTE os campos que precisam mudar):
{"texto": "...", "layout": "...",
 "logo": {"mostrar": true, "posicao": "...", "tamanho": "..."},
 "seta": {"mostrar": true, "alvo": [x, y]}}
posicao: %s
tamanho: %s
alvo: ponto do objeto para onde a seta aponta, com x e y de 0 a 1000 sobre a imagem
(0,0 é o canto superior esquerdo). Se pedirem para remover algo, use "mostrar": false.""" % (
    ", ".join(POSICOES), ", ".join(TAMANHOS))


def validar(delta, estilo):
    """Aceita só campos e valores conhecidos."""
    limpo = {}
    if not isinstance(delta, dict):
        return limpo
    if isinstance(delta.get("texto"), str):
        limpo["texto"] = delta["texto"].strip()[:30]
    if delta.get("layout") in estilo["layouts"]:
        limpo["layout"] = delta["layout"]
    for nome in ("logo", "seta"):
        d, ok = delta.get(nome), {}
        if not isinstance(d, dict):
            continue
        if isinstance(d.get("mostrar"), bool):
            ok["mostrar"] = d["mostrar"]
        if d.get("posicao") in POSICOES:
            ok["posicao"] = d["posicao"]
        if d.get("tamanho") in TAMANHOS:
            ok["tamanho"] = d["tamanho"]
        a = d.get("alvo")
        if nome == "seta" and isinstance(a, list) and len(a) == 2 \
                and all(isinstance(v, (int, float)) and 0 <= v <= 1000 for v in a):
            ok["alvo"] = [int(a[0]), int(a[1])]
        if ok:
            limpo[nome] = ok
    return limpo


def juntar(plano, deltas):
    final = copy.deepcopy(plano)
    for d in deltas:
        for k, v in d.items():
            if isinstance(v, dict):
                final.setdefault(k, {}).update(v)
            else:
                final[k] = v
    return final


def perguntar_json(cfg, sistema, texto, imagens):
    conteudo = [{"type": "text", "text": texto}]
    for n, q in enumerate(imagens):
        conteudo += [{"type": "text", "text": f"Quadro {n}:"}, {"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(q.read_bytes()).decode()}}]
    resposta = perguntar_ia(cfg, sistema, conteudo)
    try:
        return json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("O modelo não entendeu. Reescreva o pedido ou use os controles "
                           "manuais.") from None


def plano_novo(cfg, estilo, quadros, assunto, anterior):
    sistema = ("Você é designer de thumbnails. Escolha o quadro mais nítido e expressivo.\n"
               f"Regras: {estilo['regras']}\nLayouts: {', '.join(estilo['layouts'])}\n"
               'Responda só com JSON: {"quadro": 0, "texto": "...", "layout": "..."}')
    texto = f"VÍDEO:\n{assunto[:2000]}"
    if anterior:
        texto += f"\nFaça diferente de: {anterior.get('texto', '')}"
    return perguntar_json(cfg, sistema, texto, quadros)


def interpretar(cfg, estilo, base, plano, pedido):
    """Transforma um pedido escrito em uma mudança no plano."""
    sistema = ("Você altera uma thumbnail. A imagem é o fundo, ainda sem texto e sem elementos.\n"
               f"Layouts do texto: {', '.join(estilo['layouts'])}\n{FORMATO}\nResponda só com JSON.")
    delta = validar(perguntar_json(cfg, sistema,
                                   f"PLANO ATUAL: {json.dumps(plano)}\nPEDIDO: {pedido}", [base]),
                    estilo)
    if not delta or juntar(plano, [delta]) == plano:
        raise RuntimeError("Esse pedido não mudou nada. Reescreva ou use os controles manuais.")
    return delta


def seta_padrao(cfg, pasta):
    """Seta vermelha apontando para a direita, usada se não houver estilo/elementos/seta.png."""
    arq = pasta / "seta_padrao.png"
    if not arq.exists():
        forma = "if(lt(X,230),lt(abs(Y-80),32),lt(abs(Y-80),(400-X)*80/170))"
        rodar([cfg["ffmpeg"], "-y", "-f", "lavfi", "-i", "color=c=red:s=400x160,format=rgba",
               "-vf", f"geq=r=255:g=30:b=30:a='255*{forma}'", "-frames:v", "1", arq])
    return arq


def desenhar(cfg, estilo, plano, base, pasta_estilo, pasta, saida):
    entradas = [base]
    filtros = [f"[0:v]eq=contrast={estilo['contraste']}:saturation={estilo['saturacao']}[v0]"]
    atual = "[v0]"

    def sobrepor(arq, preparo, x, y):
        nonlocal atual
        n = len(entradas)
        entradas.append(arq.resolve())
        filtros.append(f"[{n}:v]format=rgba,{preparo}[e{n}]")
        filtros.append(f"{atual}[e{n}]overlay=x='{x}':y='{y}'[v{n}]")
        atual = f"[v{n}]"

    logo = plano.get("logo", {})
    arq = pasta_estilo / "elementos" / "logo.png"
    if logo.get("mostrar"):
        if not arq.exists():
            raise RuntimeError("Não encontrei estilo/elementos/logo.png")
        lado = TAMANHOS[logo.get("tamanho", "pequeno")]
        sobrepor(arq, f"scale={lado}:{lado}:force_original_aspect_ratio=decrease",
                 *POSICOES[logo.get("posicao", "superior_direito")])

    seta = plano.get("seta", {})
    if seta.get("mostrar"):
        arq = pasta_estilo / "elementos" / "seta.png"
        arq = arq if arq.exists() else seta_padrao(cfg, pasta)
        ax, ay = seta.get("alvo", [500, 500])
        ax, ay = ax * 1.28, ay * 0.72
        dx, dy = ax - 640, ay - 360  # a seta vem do lado do centro da imagem
        if math.hypot(dx, dy) < 120:
            dx, dy = 1, 1
        ang, largura = math.atan2(dy, dx), 300
        cx = ax - (largura / 2 + 20) * math.cos(ang)
        cy = ay - (largura / 2 + 20) * math.sin(ang)
        sobrepor(arq, f"scale={largura}:-1,rotate={ang:.4f}:ow='hypot(iw,ih)':oh=ow:c=none",
                 f"{cx:.0f}-w/2", f"{cy:.0f}-h/2")

    texto = plano.get("texto", "").strip().upper()
    if texto and (pasta / "fonte.ttf").exists():
        (pasta / "texto_capa.txt").write_text(texto, encoding="utf-8")
        layout = estilo["layouts"].get(plano.get("layout")) or next(iter(estilo["layouts"].values()))
        filtros.append(f"{atual}drawtext=fontfile=fonte.ttf:textfile=texto_capa.txt:expansion=none:"
                       f"fontsize={min(130, int(1400 / len(texto)))}:fontcolor={estilo['cor_texto']}:"
                       f"borderw={estilo['espessura_borda']}:bordercolor={estilo['cor_borda']}:"
                       f"x={layout['x']}:y={layout['y']}[fim]")
        atual = "[fim]"
    cmd = [cfg["ffmpeg"], "-y"]
    for e in entradas:
        cmd += ["-i", e]
    rodar(cmd + ["-filter_complex", ";".join(filtros), "-map", atual, "-frames:v", "1",
                 "-q:v", "2", saida], cwd=pasta)
