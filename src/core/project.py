"""Arquivo .v-project: marca um projeto na pasta dos vídeos, para continuar depois."""
import json, os, time
from pathlib import Path
from core import paths
from functions import organizer

EXT = ".v-project"


def relativo(caminho, raiz):
    return Path(caminho).resolve().relative_to(raiz).as_posix()


def nomes(videos):
    return {Path(v).name for v in videos}


def achar(raiz, videos):
    """O projeto que tem exatamente estes vídeos."""
    for antigo in raiz.glob("*.vsession"):  # nome usado por um dia
        os.replace(antigo, antigo.with_suffix(EXT))
    for arq in sorted(raiz.glob("*" + EXT), reverse=True):
        if nomes(json.loads(arq.read_text(encoding="utf-8"))["videos"]) == nomes(videos):
            return arq
    return None


def gravar(raiz, videos, edicao=None, arq=None):
    if not arq:
        base, n = time.strftime("projeto_%Y-%m-%d_%H%M"), 1
        arq = raiz / (base + EXT)
        while arq.exists():
            n += 1
            arq = raiz / f"{base}_{n}{EXT}"
    dados = {"videos": [relativo(v, raiz) for v in videos],
             "edicao": relativo(edicao, raiz) if edicao else None}
    if arq.exists():  # mantém o que já foi revisado
        antes = json.loads(arq.read_text(encoding="utf-8"))
        dados.update({k: antes[k] for k in ("revisados", "alvo", "tipo", "finais", "giros",
                                              "perfil", "sons", "modo", "cadeado",
                                              "audio") if k in antes})
    escrever(arq, dados)
    return arq


def escrever(arq, dados):
    """Troca o arquivo de uma vez: a tela nunca lê pela metade e uma queda não o corrompe."""
    parcial = arq.with_name(arq.name + ".parcial")
    parcial.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    for tentativa in range(20):  # no Windows, a troca falha enquanto alguém está lendo
        try:
            return os.replace(parcial, arq)
        except PermissionError:
            if tentativa == 19:
                raise
            time.sleep(0.05)


def achar_video(raiz, nome):
    """O vídeo pode ter ido para processados depois que o projeto foi gravado."""
    so_nome = Path(nome).name
    for p in (raiz / nome, raiz / "processados" / so_nome, raiz / so_nome):
        if p.is_file():
            return str(p.resolve())
    return str(raiz / nome)


def ler(arq):
    """-> (raiz, videos, edicao)"""
    arq = Path(arq).resolve()
    if arq.suffix != EXT:
        raise RuntimeError("Escolha um arquivo .v-project.")
    dados = json.loads(arq.read_text(encoding="utf-8"))
    raiz = arq.parent
    edicao = raiz / dados["edicao"] if dados["edicao"] else None
    if edicao and not paths.arq(edicao, "estado.json").is_file():
        edicao = None
    return raiz, [achar_video(raiz, v) for v in dados["videos"]], edicao


def revisados(arq):
    return json.loads(arq.read_text(encoding="utf-8")).get("revisados", []) if arq else []


def revisar(arq, nome):
    """Marca ou desmarca um vídeo ignorado como revisado."""
    dados = json.loads(arq.read_text(encoding="utf-8"))
    lista = dados.setdefault("revisados", [])
    lista.remove(nome) if nome in lista else lista.append(nome)
    escrever(arq, dados)


def alvo(arq):
    """Minutos do tempo personalizado, ou None."""
    return json.loads(arq.read_text(encoding="utf-8")).get("alvo") if arq and arq.exists() else None


def tipo(arq):
    """Tipo do tempo escolhido: vira o prefixo da versão."""
    return (json.loads(arq.read_text(encoding="utf-8")).get("tipo") if arq and arq.exists()
            else None) or "full"


def escolher_alvo(arq, minutos, tipo="full"):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados.update(alvo=minutos, tipo=tipo)
    escrever(arq, dados)


def finais(arq):
    """Vídeos finais já escolhidos: não podem entrar como gravação bruta."""
    return json.loads(arq.read_text(encoding="utf-8")).get("finais", []) if arq and arq.exists() else []


def anotar_final(arq, video):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["finais"] = sorted(set(dados.get("finais", [])) | {str(video)})
    escrever(arq, dados)


def giros(arq):
    return json.loads(arq.read_text(encoding="utf-8")).get("giros", {}) if arq and arq.exists() else {}


def anotar_giro(arq, nome, giro):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados.setdefault("giros", {})[nome] = giro
    escrever(arq, dados)


def perfil(arq):
    """Perfil do canal usado no projeto. Os de antes da v1.13.0 usam o Padrão."""
    return (json.loads(arq.read_text(encoding="utf-8")).get("perfil") if arq and arq.exists()
            else None) or "padrao"


def anotar_perfil(arq, ident):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["perfil"] = ident
    escrever(arq, dados)


def sons(arq):
    """Volume e escolhas de música deste vídeo, ou None se ainda não foram guardados."""
    return json.loads(arq.read_text(encoding="utf-8")).get("sons") if arq and arq.exists() else None


def anotar_sons(arq, dados_sons):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["sons"] = dados_sons
    escrever(arq, dados)


def audio(arq):
    """Uso de cada faixa só neste projeto, ou None quando vale o padrão do perfil."""
    return json.loads(arq.read_text(encoding="utf-8")).get("audio") if arq and arq.exists() else None


def anotar_audio(arq, usos):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados.pop("audio", None)
    if usos:
        dados["audio"] = usos
    escrever(arq, dados)


def modo(arq):
    """Modo de edição escolhido, ou None. Os projetos de antes da v1.18.0 são vlog."""
    return json.loads(arq.read_text(encoding="utf-8")).get("modo") if arq and arq.exists() else None


def anotar_modo(arq, ident):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["modo"] = ident
    escrever(arq, dados)


def cadeado(arq):
    """Cadeado fechado: o ⟳ da thumbnail mantém o fundo."""
    return bool(arq and arq.exists() and json.loads(arq.read_text(encoding="utf-8")).get("cadeado"))


def travar(arq, fechado):
    dados = json.loads(arq.read_text(encoding="utf-8"))
    dados["cadeado"] = bool(fechado)
    escrever(arq, dados)


def de_fora(raiz, videos):
    """Vídeos da pasta que não estão no projeto."""
    dentro = nomes(videos)
    return [p.relative_to(raiz).as_posix()
            for pasta in (raiz, raiz / "processados") if pasta.is_dir()
            for p in sorted(pasta.iterdir())
            if p.is_file() and p.suffix.lower() in organizer.EXTENSOES and p.name not in dentro]
