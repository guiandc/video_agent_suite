"""Miniaturas ao longo de todo o material bruto, para escolher o fundo da thumbnail a mão."""
import shutil, threading, traceback
from pathlib import Path
from .comum import info_video, rodar

trabalhos = {}  # (pasta, vídeos) -> situação
trava = threading.Lock()


def quadros_chave_frequentes(cfg, video):
    """Câmeras com um quadro-chave a cada 2 s ou menos permitem pular o resto, bem mais rápido."""
    saida = rodar([cfg["ffprobe"], "-v", "error", "-select_streams", "v:0", "-skip_frame", "nokey",
                   "-read_intervals", "%+20", "-show_entries", "frame=pts_time", "-of", "csv=p=0",
                   video]).decode()
    tempos = [float(x.split(",")[0]) for x in saida.split() if x[0].isdigit()]
    return len(tempos) > 1 and max(b - a for a, b in zip(tempos, tempos[1:])) <= 2.5


def extrair_video(cfg, video, destino, passo):
    pronto = destino / "pronto"
    if pronto.exists():
        return
    shutil.rmtree(destino, ignore_errors=True)
    destino.mkdir(parents=True)
    atalho = ["-skip_frame", "nokey"] if quadros_chave_frequentes(cfg, video) else []
    # nomes relativos: um % no caminho do Windows confundiria o padrão %05d
    rodar([cfg["ffmpeg"], "-v", "error", *atalho, "-i", Path(video).resolve(), "-an", "-vf",
           f"fps=1/{passo}:start_time=0,scale=320:-2", "-q:v", "5", "%05d.jpg"], cwd=destino)
    pronto.touch()


def preparar(cfg, videos, cache):
    """Começa (uma vez) a gerar em segundo plano e devolve a situação atual."""
    chave = (str(cache), tuple(videos))
    with trava:
        t = trabalhos.get(chave)
        if t and not t["erro"]:
            return t
        duracoes = [info_video(cfg, v)["duracao"] for v in videos]
        passo = max(2, round(sum(duracoes) / 900 + 0.5))  # no máximo ~900 imagens
        itens = [{"nome": Path(v).name, "duracao": d, "n": 0,
                  "pasta": str(cache / f"{Path(v).stem}_{Path(v).stat().st_size}_{passo}")}
                 for v, d in zip(videos, duracoes)]
        t = trabalhos[chave] = {"passo": passo, "videos": itens, "pronto": False, "erro": ""}

    def gerar():
        try:
            for video, item in zip(videos, itens):
                extrair_video(cfg, video, Path(item["pasta"]), passo)
                item["n"] = len(list(Path(item["pasta"]).glob("*.jpg")))
            t["pronto"] = True
        except Exception as e:
            traceback.print_exc()
            t["erro"] = str(e)

    threading.Thread(target=gerar, daemon=True).start()
    return t
