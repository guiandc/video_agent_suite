"""Onde cada arquivo fica dentro de uma versão.

Versões feitas antes da v1.3.0 têm tudo solto e continuam assim: mover arquivos
quebraria o caminho das músicas em linhas do tempo já importadas no DaVinci."""
from pathlib import Path

PASTAS = {"timeline.fcpxml": "video", "timeline_cronologica.fcpxml": "video",
          "roteiro.md": "roteiro", "titulo.txt": "textos", "descricao.txt": "textos",
          "tags.txt": "textos",
          "relatorio.md": "", "estado.json": "_sistema", "montagem.json": "_sistema",
          "material.txt": "_sistema", "previas": "_sistema", "traducoes.json": "_sistema",
          "legendas_pt.srt": "legendas", "legendas_en.srt": "legendas"}


def antiga(pasta):
    return (Path(pasta) / "estado.json").is_file()


def _dentro(pasta, sub, criar):
    destino = Path(pasta) if antiga(pasta) else Path(pasta) / sub
    if criar:
        destino.mkdir(parents=True, exist_ok=True)
    return destino


def arq(pasta, nome, criar=False):
    """Caminho de um arquivo da versão; criar=True prepara a pasta antes de gravar."""
    return _dentro(pasta, PASTAS[nome], criar) / nome


def musicas(pasta, criar=False):
    return _dentro(pasta, "video/musicas", criar)


def thumbs(pasta, criar=False):
    return _dentro(pasta, "thumbnail", criar)


def camadas(pasta, nome, criar=False):
    """Pasta com as camadas de uma thumbnail."""
    sub = f"{nome}_camadas" if antiga(pasta) else f"thumbnail/camadas/{nome}"
    destino = Path(pasta) / sub
    if criar:
        destino.mkdir(parents=True, exist_ok=True)
    return destino


def ora(pasta, nome):
    return (Path(pasta) if antiga(pasta) else camadas(pasta, nome)) / f"{nome}.ora"


FINAIS = (".mp4", ".mov", ".mkv", ".m4v")


def saida(pasta, criar=False):
    """output/ do projeto: o que o dono salva do DaVinci e do GIMP, e o vídeo exportado."""
    pasta = Path(pasta)
    destino = (pasta.parent if pasta.name == "edicao" else pasta.parent.parent) / "output"
    if criar:
        destino.mkdir(parents=True, exist_ok=True)
    return destino


def video_na_saida(pasta):
    """O vídeo exportado mais recente, ou None."""
    achados = [p for p in saida(pasta).glob("*") if p.is_file() and p.suffix.lower() in FINAIS]
    return max(achados, key=lambda p: p.stat().st_mtime, default=None)


def jpg(pasta, nome):
    """A thumbnail: a exportada pelo GIMP em output/, se for mais nova que a gerada."""
    gerada, exportada = thumbs(pasta) / nome, saida(pasta) / f"{Path(pasta).name}_{nome}"
    if exportada.is_file() and gerada.is_file() and exportada.stat().st_mtime > gerada.stat().st_mtime:
        return exportada
    return gerada
