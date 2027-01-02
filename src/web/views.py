"""Junta o que a tela mostra. Só lê, não muda o projeto."""
import traceback
import tomllib
from pathlib import Path
from urllib.parse import parse_qs
from agents import timing
from core import studio, project, versions, paths, modes, profiles
from functions import pipeline, cuts, music, soundtrack
from utils import progress
from utils.common import info_video, RAIZ, USUARIO
from web.state import situacao


def pasta_musicas():
    return USUARIO / pipeline.carregar_config().get("pasta_musicas", "music")


def perfil_atual():
    return profiles.pasta(situacao["perfil"] if situacao["videos"] else profiles.ultimo()).name


def sons_do_video():
    """O que vale para este vídeo: o guardado no projeto ou, antes disso, o padrão do perfil."""
    return project.sons(situacao["projeto"]) or situacao["sons"] \
        or profiles.sons_padrao(perfil_atual(), pasta_musicas())


def para_montar():
    """Só as músicas marcadas, com o que o montador precisa."""
    sons = sons_do_video()
    marcadas = [{**m, **sons["escolhas"][m["id"]]}
                for m in profiles.biblioteca(perfil_atual(), pasta_musicas())
                if sons["escolhas"].get(m["id"], {}).get("usar")]
    return {"volume": sons["volume"], "musicas": marcadas}


def ver_sons(sons, ident):
    """Lista para a tela. Música que não está nas escolhas (nova no perfil) vem desmarcada."""
    return {"volume": sons["volume"], "lista": [
        {"id": m["id"], "nome": m["nome"], "origem": m["origem"], "propria": m["propria"],
         **sons["escolhas"].get(m["id"], {**profiles.SOM, "usar": False})}
        for m in profiles.biblioteca(ident, pasta_musicas())], "momentos": music.MOMENTOS}


def audio_atual():
    """As faixas do perfil, com o que o dono mudou só neste projeto. -> (faixas, mudou)"""
    faixas = profiles.ler(perfil_atual())["faixas"]
    usos = situacao["videos"] and (project.audio(situacao["projeto"]) or situacao["audio"])
    if not usos:
        return faixas, False
    novas = [{**f, "uso": u} for f, u in zip(faixas, usos)]
    return novas, novas != faixas


def modo_atual():
    return project.modo(situacao["projeto"]) or situacao["modo"] or modes.PADRAO


def incompleta():
    if not situacao["videos"]:
        return False
    estado = studio.carregar(situacao["pasta"]) if situacao["pasta"] else None
    return not estado or project.nomes(estado["videos"]) != project.nomes(situacao["videos"])


DURACOES = {}  # (caminho, tamanho) -> segundos, para não chamar o ffprobe a cada atualização


def preparar(raiz, videos):
    """Lê os vídeos um a um antes de abrir o projeto, para a tela mostrar o avanço."""
    todos = [*videos, *(str(raiz / n) for n in project.de_fora(raiz, videos))]
    try:
        for n, video in enumerate(todos):
            situacao["carregando"] = {"atual": n, "total": len(todos)}
            duracao(video)
    finally:
        situacao["carregando"] = None


def duracao(video):
    """Segundos do vídeo, ou 0 se não der para ler."""
    p = Path(video)
    if not p.is_file():
        return 0
    chave = (str(video), p.stat().st_size)
    if chave not in DURACOES:
        try:
            DURACOES[chave] = info_video(pipeline.carregar_config(), str(video))["duracao"]
        except Exception:
            traceback.print_exc()
            DURACOES[chave] = 0
    return DURACOES[chave]


def total_selecionado():
    return sum(duracao(v) for v in situacao["videos"])


def ignorados(m):
    """Vídeos fora do projeto e vídeos sem nenhum trecho no resultado."""
    raiz = situacao["raiz"]
    lista = [(n, True) for n in project.de_fora(raiz, situacao["videos"])] if raiz else []
    if m:
        usados = {c["video"] for c in cuts.montar(m)}
        lista += [(project.relativo(v, raiz), False) for v in m["videos"] if v not in usados]
    vistos = project.revisados(situacao["projeto"])
    return [{"nome": n, "fora": fora, "revisado": Path(n).name in vistos} for n, fora in lista]


def comparacao(m, r, clipes):
    """O que está no vídeo e as outras tentativas da mesma fala, para escolher."""
    if not r.get("tentativas"):
        return None
    def versao(chave, trecho, id_corte=None, tentativa=None):
        return {"chave": chave, "video": Path(trecho["video"]).name, "ini": trecho["ini"],
                "fim": trecho["fim"], "texto": trecho["texto"], "id": id_corte,
                "tentativa": tentativa}
    melhor = r["melhor"]
    todas = [versao(f'{r["id"]}t{n}', {**r, **t}, r["id"], n) for n, t in enumerate(r["tentativas"])]
    original = versao(f'{r["id"]}m', melhor, r["id"])
    usada = next((o for o in m["removidos"]
                  if o.get("melhor") == melhor and str(o["id"]) in m.get("trocas", {})), None)
    if usada:
        n = m["trocas"][str(usada["id"])]
        atual = versao(f'{usada["id"]}t{n}', {**usada, **usada["tentativas"][n]}, usada["id"], n)
    else:
        atual = original
    meio = (atual["ini"] + atual["fim"]) / 2
    return {"atual": atual, "trocado": bool(usada),
            "no_video": any(Path(c["video"]).name == atual["video"] and c["ini"] <= meio < c["fim"]
                            for c in clipes),
            "outras": [v for v in [*todas, original] if v["chave"] != atual["chave"]]}


def ver_video(pasta):
    m = cuts.ler(pasta) if pasta else None
    lista = None
    if m:
        clipes = cuts.montar(m)
        lista = [{"id": r["id"], "video": Path(r["video"]).name, "ini": r["ini"], "fim": r["fim"],
                  "texto": r["texto"], "motivo": r["motivo"], "voltou": r["id"] in m["restaurados"],
                  "nota": r.get("pontos"),
                  "revisado": r["id"] in m.get("revisados", []),
                  "comparar": comparacao(m, r, clipes)}
                 for r in m["removidos"]]
    return {"cortes": lista, "ignorados": ignorados(m)}


def ver_tempo():
    total = total_selecionado()
    return {"total": total, "alvo": project.alvo(situacao["projeto"]),
            "tipo": project.tipo(situacao["projeto"]), "opcoes": timing.opcoes(total)}


def ver_versoes():
    if not situacao["raiz"] or not situacao["projeto"]:
        return []
    return [{"nome": pasta.name, "criado": estado.get("criado") or pasta.stat().st_mtime,
             "duracao": estado.get("duracao", 0), "atual": pasta == situacao["pasta"]}
            for pasta, estado in versions.do_projeto(
                situacao["raiz"], situacao["projeto"].name, situacao["videos"])]


def arquivos():
    """Todos os vídeos da pasta, dizendo quais entram no processamento."""
    raiz = situacao["raiz"]
    if not raiz:
        return []
    lista = [(project.relativo(v, raiz), True) for v in situacao["videos"]]
    finais = project.finais(situacao["projeto"])
    lista += [(n, False) for n in project.de_fora(raiz, situacao["videos"])
              if str((raiz / n).resolve()) not in finais]
    estado = studio.carregar(situacao["pasta"]) if situacao["pasta"] else None
    feitos = project.nomes(estado["videos"]) if estado else set()
    giros = project.giros(situacao["projeto"])
    return [{"nome": n, "incluido": dentro, "processado": Path(n).name in feitos,
             "girado": not giros.get(Path(n).name, {}).get("desfeito", True),
             "giro": giros.get(Path(n).name, {}).get("vez", 0),
             "duracao": duracao(raiz / n)}
            for n, dentro in sorted(lista, key=lambda x: Path(x[0]).name.lower())]


def ignorado(consulta):
    """Caminho de um vídeo da pasta do projeto (só aceita os que aparecem na tela)."""
    nome = parse_qs(consulta).get("n", [""])[0]
    if nome not in [a["nome"] for a in arquivos()]:
        raise RuntimeError("Vídeo desconhecido.")
    return situacao["raiz"] / nome


def ver_trilha(pasta):
    return soundtrack.situacao(pasta, para_montar()) if pasta and situacao["videos"] else ""


def etapas(estado):
    """Estado de cada tarefa do menu: pendente, rodando ou feito."""
    agora, pasta = situacao["etapa"], situacao["pasta"]
    pronto = bool(estado) and not incompleta()
    res = {"arquivos": "feito" if situacao["videos"] else "pendente"}
    res["sons"] = "rodando" if agora == "trilha" else \
        "feito" if ver_trilha(pasta) == "feita" else "pendente"
    for nome in ("roteiro", "video", "relatorio"):
        res[nome] = "feito" if pronto and (nome == "video" or paths.arq(pasta, f"{nome}.md").exists()) \
            else "pendente"
    if agora in ("analise", "roteiro", "montagem"):
        res.update(video="rodando",
                   roteiro={"analise": "pendente", "roteiro": "rodando", "montagem": "feito"}[agora],
                   relatorio="rodando" if agora == "montagem" else "pendente")
    res["legendas"] = "rodando" if agora == "legendas" else \
        "feito" if pasta and paths.arq(pasta, "legendas_pt.srt").exists() else "pendente"
    res["final"] = "rodando" if agora == "final" else \
        "feito" if estado.get("falas_finais") is not None else "pendente"
    for item in ("titulo", "descricao", "tags", "thumbnail"):
        res[item] = "rodando" if agora == item else \
            "feito" if estado.get("itens", {}).get(item) else "pendente"
    return res


def data_thumb(pasta, estado):
    """Muda quando o JPG é exportado de novo pelo GIMP, e a tela recarrega."""
    item = estado.get("itens", {}).get("thumbnail")
    arq = paths.thumbs(pasta) / item["arquivo"] if item else None
    return arq.stat().st_mtime if arq and arq.exists() else 0


def ver_legendas(pasta):
    res = {}
    for idioma in ("pt", "en"):
        arq = paths.arq(pasta, f"legendas_{idioma}.srt") if pasta else None
        res[idioma] = arq.read_text(encoding="utf-8") if arq and arq.exists() else ""
    return res


VERSAO = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]


def itens_da_tela(estado):
    """A descrição aparece como vai para o YouTube, para o Copiar levar tudo."""
    itens = dict(estado.get("itens", {}))
    if itens.get("descricao"):
        itens["descricao"] = studio.descricao_completa(itens["descricao"], estado.get("capitulos"),
                                                        situacao["perfil"])
    return itens


def video_final():
    estado = studio.carregar(situacao["pasta"]) if situacao["pasta"] else None
    arq = Path(estado["final"]) if estado and estado.get("final") else None
    return arq if arq and arq.is_file() else None


def ver_estado():
    # lido antes dos arquivos: se a tarefa já acabou, o que vem depois é o resultado final
    agora, ocupado, aviso = progress.ver(), situacao["ocupado"], situacao["aviso"]
    pasta = situacao["pasta"]
    estado = (studio.carregar(pasta) if pasta else None) or {}
    roteiro = paths.arq(pasta, "roteiro.md") if pasta else None
    relatorio = paths.arq(pasta, "relatorio.md") if pasta else None
    return {**ver_video(pasta), "etapas": etapas(estado), "carregando": situacao["carregando"],
            "projeto": situacao["projeto"].name if situacao["projeto"] else "",
            "incompleta": incompleta() and not ocupado,
            "thumb_data": data_thumb(pasta, estado), "legendas": ver_legendas(pasta), "arquivos": arquivos(),
            "raiz": str(situacao["raiz"] or ""), "versao": VERSAO, "versoes": ver_versoes(), "tempo": ver_tempo(),
            "perfis": profiles.listar(), "cadeado": project.cadeado(situacao["projeto"]),
            "trilha": ver_trilha(pasta), "modo": modo_atual(), "modos": [[k, n, pronto] for k, (n, pronto) in modes.MODOS.items()],
            "perfil": perfil_atual(), **dict(zip(("audio", "audio_mudou"), audio_atual())),
            "sons": ver_sons(sons_do_video(), perfil_atual()) if situacao["videos"] else None,
            "ocupado": ocupado, "andamento": agora, "aviso": aviso, "erro": situacao["erro"], "videos": [Path(v).name for v in situacao["videos"]],
            "xml": str(paths.arq(pasta, "timeline.fcpxml")) if pasta else "",
            "pasta": str(pasta or ""), "itens": itens_da_tela(estado),
            "final": {"arquivo": Path(estado["final"]).name, "duracao": estado["duracao_final"],
                      "data": video_final().stat().st_mtime if video_final() else 0}
                     if estado.get("final") else None,
            "pedidos": estado.get("pedidos", {}),
            "roteiro": roteiro.read_text(encoding="utf-8") if roteiro and roteiro.exists() else "",
            "relatorio": relatorio.read_text(encoding="utf-8") if relatorio and relatorio.exists() else ""}
