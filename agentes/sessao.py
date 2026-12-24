"""Arquivo .vsession: marca um projeto na pasta dos vídeos, para continuar depois."""
import json, os, time
from pathlib import Path
from . import organizador

EXT = ".vsession"


def relativo(caminho, raiz):
    return Path(caminho).resolve().relative_to(raiz).as_posix()


def nomes(videos):
    return {Path(v).name for v in videos}


def achar(raiz, videos):
    """A sessão que tem exatamente estes vídeos."""
    for arq in sorted(raiz.glob("*" + EXT), reverse=True):
        if nomes(json.loads(arq.read_text(encoding="utf-8"))["videos"]) == nomes(videos):
            return arq
    return None


def gravar(raiz, videos, edicao=None, arq=None):
    if not arq:
        base, n = time.strftime("sessao_%Y-%m-%d_%H%M"), 1
        arq = raiz / (base + EXT)
        while arq.exists():
            n += 1
            arq = raiz / f"{base}_{n}{EXT}"
    dados = {"videos": [relativo(v, raiz) for v in videos],
             "edicao": relativo(edicao, raiz) if edicao else None}
    parcial = arq.with_suffix(".parcial")
    parcial.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(parcial, arq)  # uma queda no meio não corrompe a sessão
    return arq


def achar_video(raiz, nome):
    """O vídeo pode ter ido para processados depois que a sessão foi gravada."""
    so_nome = Path(nome).name
    for p in (raiz / nome, raiz / "processados" / so_nome, raiz / so_nome):
        if p.is_file():
            return str(p.resolve())
    return str(raiz / nome)


def ler(arq):
    """Aceita .vsession ou o estado.json dos projetos antigos. -> (raiz, videos, edicao, sessão)"""
    arq = Path(arq).resolve()
    dados = json.loads(arq.read_text(encoding="utf-8"))
    if arq.name == "estado.json":
        raiz, edicao, sessao = arq.parent.parent.parent, arq.parent, None
    elif arq.suffix == EXT:
        raiz, sessao = arq.parent, arq
        edicao = raiz / dados["edicao"] if dados["edicao"] else None
        if edicao and not (edicao / "estado.json").is_file():
            edicao = None
    else:
        raise RuntimeError("Escolha um arquivo .vsession ou estado.json.")
    videos = [achar_video(raiz, Path(v).relative_to(raiz) if Path(v).is_absolute() else v)
              for v in dados["videos"]]
    return raiz, videos, edicao, sessao


def de_fora(raiz, videos):
    """Vídeos da pasta que não estão na sessão."""
    dentro = nomes(videos)
    return [p.relative_to(raiz).as_posix()
            for pasta in (raiz, raiz / "processados") if pasta.is_dir()
            for p in sorted(pasta.iterdir())
            if p.is_file() and p.suffix.lower() in organizador.EXTENSOES and p.name not in dentro]
