import json
from pathlib import Path
from utils.common import rodar, ouvidas, entrada_audio


def transcrever(cfg, video, pasta):
    """Devolve [{inicio, fim, texto}] em segundos. Reaproveita se já existir."""
    # o tamanho no nome evita confundir arquivos homônimos de cartões diferentes
    nome = f"{Path(video).stem}_{Path(video).stat().st_size}"
    faixas = ouvidas(cfg, video)
    if faixas != [0]:  # outra escolha de faixas é outra transcrição
        nome += "_a" + "".join(str(i + 1) for i in faixas)
    destino = pasta / f"{nome}.transcricao.json"
    if destino.exists():
        return json.loads(destino.read_text(encoding="utf-8"))
    wav = pasta / f"{nome}.wav"
    rodar([cfg["ffmpeg"], "-y", "-i", video, "-vn", *entrada_audio(cfg, video),
           "-ar", "16000", "-ac", "1",
           "-c:a", "pcm_s16le", wav])
    base = pasta / f"{nome}.whisper"
    rodar([cfg["whisper_exe"], "-m", cfg["whisper_modelo"], "-l", cfg["idioma"],
           "-f", wav, "-oj", "-of", base])
    bruto = json.loads(Path(f"{base}.json").read_text(encoding="utf-8", errors="replace"))
    trechos = [{"inicio": t["offsets"]["from"] / 1000, "fim": t["offsets"]["to"] / 1000,
                "texto": t["text"].strip()}
               for t in bruto["transcription"]
               if t["text"].strip() and not t["text"].strip().startswith(("[", "("))]
    destino.write_text(json.dumps(trechos, ensure_ascii=False, indent=1), encoding="utf-8")
    return trechos
