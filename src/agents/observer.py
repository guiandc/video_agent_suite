"""Usa um modelo com visão para descrever o que aparece em cada arquivo."""
import base64
from pathlib import Path
from utils.common import rodar, perguntar_ia


def descrever(cfg, video, duracao, cache):
    destino = cache / f"{Path(video).stem}_{Path(video).stat().st_size}.visao.txt"
    if destino.exists():
        return destino.read_text(encoding="utf-8")
    if not cfg["usar_ia"]:
        return ""
    conteudo = [{"type": "text", "text": "Quadros de um mesmo vídeo, em ordem."}]
    for parte in (0.15, 0.5, 0.85):
        jpg = rodar([cfg["ffmpeg"], "-v", "error", "-ss", f"{duracao * parte:.3f}", "-i", video,
                     "-frames:v", "1", "-vf", "scale=640:-2", "-f", "image2pipe",
                     "-c:v", "mjpeg", "-"])
        conteudo.append({"type": "image_url", "image_url": {
            "url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode()}})
    texto = perguntar_ia(cfg, "Descreva em uma frase curta, em português, o lugar e a ação "
                              "que aparecem. Não invente o que não dá para ver.", conteudo).strip()
    destino.write_text(texto, encoding="utf-8")
    return texto
