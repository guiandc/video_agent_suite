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
