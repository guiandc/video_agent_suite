"""Agente de thumbnail: escolhe quadro, texto, layout e elementos. O FFmpeg desenha."""
import base64, json, re, shutil
from pathlib import Path
from .comum import rodar, perguntar_ia


def candidatos(cfg, momentos, pasta):
    quadros = []
    for i, (video, seg) in enumerate(momentos[:6]):
        arq = pasta / f"quadro_{i}.jpg"
        rodar([cfg["ffmpeg"], "-y", "-ss", f"{seg:.3f}", "-i", video, "-frames:v", "1", "-vf",
               "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
               "-q:v", "2", arq])
        if arq.exists():
            quadros.append(arq)
    return quadros


def planejar(cfg, estilo, quadros, titulo):
    opcionais = [e for e in estilo["elementos"] if not e["obrigatorio"]]
    sistema = (
        "Você é designer de thumbnails do YouTube. Siga o estilo do canal. Escolha os quadros "
        "mais nítidos e expressivos e monte 3 opções diferentes. Coloque o texto onde não cubra "
        f"rostos.\nRegras: {estilo['regras']}\nLayouts: {', '.join(estilo['layouts'])}\n"
        "Elementos opcionais: "
        + "; ".join(f"{e['arquivo']} ({e['quando_usar']})" for e in opcionais)
        + '\nResponda apenas com JSON: [{"quadro": 0, "texto": "...", "layout": "...", '
          '"elementos": []}]')
    conteudo = [{"type": "text", "text": f"Título do vídeo: {titulo}"}]
    for n, q in enumerate(quadros):
        conteudo += [{"type": "text", "text": f"Quadro {n}:"},
                     {"type": "image_url", "image_url": {
                         "url": "data:image/jpeg;base64," + base64.b64encode(q.read_bytes()).decode()}}]
    resposta = perguntar_ia(cfg, sistema, conteudo)
    try:
        return json.loads(re.search(r"\[.*\]", resposta, re.S).group(0))
    except (AttributeError, json.JSONDecodeError):
        print("  aviso: plano de thumbnail ilegível; usei o padrão")
        return []


def desenhar(cfg, estilo, quadro, plano, pasta_estilo, pasta, numero):
    nome_layout = plano.get("layout") if plano.get("layout") in estilo["layouts"] \
        else next(iter(estilo["layouts"]))
    layout = estilo["layouts"][nome_layout]
    pedidos = plano.get("elementos") or []
    entradas, filtros, atual = [quadro.name], [], "[0:v]"
    filtros.append(f"{atual}eq=contrast={estilo['contraste']}:saturation={estilo['saturacao']}[b0]")
    atual = "[b0]"
    for e in estilo["elementos"]:
        if not (e["obrigatorio"] or e["arquivo"] in pedidos):
            continue
        arq = pasta_estilo / "elementos" / e["arquivo"]
        if not arq.exists():
            if e["obrigatorio"]:
                print(f"  aviso: falta o elemento obrigatório {e['arquivo']}")
            continue
        n = len(entradas)
        entradas.append(arq.resolve())
        filtros.append(f"[{n}:v]scale={e['largura']}:-1[e{n}]")
        filtros.append(f"{atual}[e{n}]overlay=x={e['x']}:y={e['y']}[b{n}]")
        atual = f"[b{n}]"
    texto = str(plano.get("texto", "")).strip().upper()[:30]
    if texto and (pasta / "fonte.ttf").exists():
        (pasta / f"texto_{numero}.txt").write_text(texto, encoding="utf-8")
        tam = min(130, int(1400 / len(texto)))
        filtros.append(f"{atual}drawtext=fontfile=fonte.ttf:textfile=texto_{numero}.txt:"
                       f"expansion=none:fontsize={tam}:fontcolor={estilo['cor_texto']}:"
                       f"borderw={estilo['espessura_borda']}:bordercolor={estilo['cor_borda']}:"
                       f"x={layout['x']}:y={layout['y']}[fim]")
        atual = "[fim]"
    cmd = [cfg["ffmpeg"], "-y"]
    for entrada in entradas:
        cmd += ["-i", entrada]
    rodar(cmd + ["-filter_complex", ";".join(filtros), "-map", atual, "-frames:v", "1",
                 "-q:v", "2", f"thumbnail_{numero}.jpg"], cwd=pasta)


def gerar(cfg, momentos, titulo, pasta_estilo, pasta):
    estilo = json.loads((pasta_estilo / "estilo.json").read_text(encoding="utf-8"))
    if Path(cfg["fonte_thumb"]).exists():
        shutil.copy(cfg["fonte_thumb"], pasta / "fonte.ttf")
    else:
        print("  fonte não encontrada; thumbnails sem texto")
    quadros = candidatos(cfg, momentos, pasta)
    if not quadros:
        return
    planos = planejar(cfg, estilo, quadros, titulo) if cfg["usar_ia"] else []
    planos = [p for p in planos if isinstance(p, dict)][:3]
    # completa até 3 opções, variando quadro e layout
    curto = " ".join(titulo.split()[:4])
    layouts = list(estilo["layouts"])
    for i in range(len(planos), 3):
        planos.append({"quadro": i % len(quadros), "texto": curto,
                       "layout": layouts[i % len(layouts)]})
    for numero, p in enumerate(planos, 1):
        q = p.get("quadro")
        q = q if isinstance(q, int) and 0 <= q < len(quadros) else 0
        desenhar(cfg, estilo, quadros[q], p, pasta_estilo, pasta, numero)
