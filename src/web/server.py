"""Interface no navegador. Uso: interface.bat"""
import json, os, re, subprocess, sys, threading, time, traceback, webbrowser, tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from functions import pipeline
from functions import cuts, davinci
from core import studio, project, versions
from utils import logger
from agents import timing
from utils import progress
from core import paths, modes, profiles
from agents import thumbnail, subtitles
from functions import rotation, music, soundtrack
from utils.common import info_video, rodar, RAIZ, USUARIO
from utils import migration

AQUI = Path(__file__).resolve().parent  # pasta da tela
PORTA = 8765
trava = threading.Lock()
situacao = {"ocupado": "", "erro": "", "pasta": None, "videos": [],
            "raiz": None, "projeto": None, "etapa": "", "aviso": "", "perfil": None,
            "sons": None, "modo": None}


def escolher_videos():
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilenames(title='Selecione os vídeos',"
              "filetypes=[('Vídeos','*.mp4 *.mov *.mkv *.m4v *.avi *.mts')]);"
              "sys.stdout.buffer.write('\\n'.join(a).encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")
    return [str(Path(v).resolve()) for v in saida.splitlines() if v]


def escolher_final():
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilename(title='Selecione o vídeo final exportado',"
              "filetypes=[('Vídeos','*.mp4 *.mov *.mkv *.m4v')]);"
              "sys.stdout.buffer.write(str(a or '').encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")
    return str(Path(saida.strip()).resolve()) if saida.strip() else ""


def escolher_projeto():
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilename(title='Abrir projeto',filetypes=[('Projeto','*.v-project')]);"
              "sys.stdout.buffer.write(str(a or '').encode('utf-8'))")
    return subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")


def escolher_arquivo_do_perfil(fonte):
    tipos = "[('Fontes','*.ttf *.otf')]" if fonte else "[('Imagens','*.png *.jpg *.jpeg')]"
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              f"a=f.askopenfilename(title='Escolha o arquivo',filetypes={tipos});"
              "sys.stdout.buffer.write(str(a or '').encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")
    return str(Path(saida.strip())) if saida.strip() else ""


def escolher_musicas():
    tipos = "[('Músicas','" + " ".join("*" + e for e in music.EXTENSOES) + "')]"
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              f"a=f.askopenfilenames(title='Escolha as músicas',filetypes={tipos});"
              "sys.stdout.buffer.write('\\n'.join(a).encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")
    return [str(Path(v)) for v in saida.splitlines() if v]


def pasta_musicas():
    return USUARIO / pipeline.carregar_config().get("pasta_musicas", "music")


def perfil_atual():
    return profiles.pasta(situacao["perfil"] if situacao["videos"] else profiles.ultimo()).name


def sons_do_video():
    """O que vale para este vídeo: o guardado no projeto ou, antes disso, o padrão do perfil."""
    return project.sons(situacao["projeto"]) or situacao["sons"] \
        or profiles.sons_padrao(perfil_atual(), pasta_musicas())


def guardar_sons(sons):
    situacao["sons"] = sons
    if situacao["projeto"]:
        project.anotar_sons(situacao["projeto"], sons)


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


def mudar_sons(dados):
    """Aba Sons: vale só para este vídeo, salvo ao pedir para virar o padrão."""
    op = dados.get("op")
    atual = sons_do_video()
    if op == "adicionar":
        for caminho in escolher_musicas():
            chave = profiles.adicionar_musica(perfil_atual(), caminho)
            atual = profiles.limpar_sons({"escolhas": {chave: {"usar": True}}}, atual)
    elif op == "restaurar":
        atual = profiles.sons_padrao(perfil_atual(), pasta_musicas())
    else:
        atual = profiles.limpar_sons(dados, atual)
    guardar_sons(atual)
    if op == "salvar_padrao":
        profiles.salvar_sons(perfil_atual(), atual)
        situacao["aviso"] = "Salvo como padrão do perfil."


def modo_atual():
    return project.modo(situacao["projeto"]) or situacao["modo"] or modes.PADRAO


def mudar_modo(ident):
    situacao["modo"] = modes.validar(ident)
    if situacao["projeto"]:
        project.anotar_modo(situacao["projeto"], ident)


def anotar():
    """Grava o arquivo do projeto com o que está carregado."""
    situacao["projeto"] = project.gravar(situacao["raiz"], situacao["videos"],
                                         situacao["pasta"], situacao["projeto"])
    project.anotar_perfil(situacao["projeto"], situacao["perfil"] or profiles.ultimo())
    if not project.modo(situacao["projeto"]):
        project.anotar_modo(situacao["projeto"], situacao["modo"] or modes.PADRAO)
    if not project.sons(situacao["projeto"]):  # o projeto copia o padrão e não muda com ele
        project.anotar_sons(situacao["projeto"], situacao["sons"] or profiles.sons_padrao(
            project.perfil(situacao["projeto"]), pasta_musicas()))


def abrir_projeto(arquivo):
    raiz, videos, edicao = project.ler(arquivo)
    situacao.update(raiz=raiz, videos=videos, pasta=edicao, projeto=Path(arquivo),
                    perfil=project.perfil(Path(arquivo)), sons=None, modo=None)
    faltam = [Path(v).name for v in videos if not Path(v).is_file()]
    if faltam:
        situacao["erro"] = "Não achei estes vídeos: " + ", ".join(faltam)


def incompleta():
    if not situacao["videos"]:
        return False
    estado = studio.carregar(situacao["pasta"]) if situacao["pasta"] else None
    return not estado or project.nomes(estado["videos"]) != project.nomes(situacao["videos"])


def executar(dados):
    acao, pedido = dados["acao"], dados.get("pedido", "").strip()
    inicio = time.time()
    print(f"Início: {acao} {pedido}".rstrip())
    progress.assumir()
    try:
        progress.verificar()
        if acao in ("video", "tudo"):
            situacao["ocupado"] = "Montando o vídeo (pode demorar)..."
            situacao["etapa"] = "analise"
            anotar()  # antes de processar, para poder retomar se parar no meio
            modes.validar(modo_atual())  # projeto de versão mais nova, com outro modo
            endireitar(situacao["videos"])
            if not situacao["pasta"]:  # a primeira passada é o pré-filtro, sem alvo
                project.escolher_alvo(situacao["projeto"], None)
            alvo = project.alvo(situacao["projeto"])
            alvo = alvo * 60 if alvo and alvo * 60 < total_selecionado() else None
            situacao["pasta"] = studio.gerar_video(
                situacao["videos"], pedido, situacao["pasta"],
                lambda e: situacao.update(etapa=e), alvo,
                project.tipo(situacao["projeto"]) if alvo else "full", situacao["projeto"].name)
            anotar()
        if acao in ("video", "tudo", "tempo"):
            progress.passo()
            situacao["ocupado"] = "Calculando a duração recomendada..."
            situacao["etapa"] = "tempo"
            sugerir_tempos(situacao["pasta"])
        if acao == "trilha":
            progress.passo("Montando a trilha")
            situacao["ocupado"] = "Montando a trilha..."
            situacao["etapa"] = "trilha"
            cfg = {**pipeline.carregar_config(), "cache": USUARIO / "cache"}
            situacao["aviso"] = soundtrack.processar(cfg, situacao["pasta"], para_montar()) \
                or "Trilha pronta. No DaVinci, importe a linha do tempo de novo."
        if acao == "publicar":
            progress.passo("transcrevendo", [dados["video"]])
            situacao["ocupado"] = "Transcrevendo o vídeo final (pode demorar)..."
            situacao["etapa"] = "final"
            studio.preparar_final(situacao["pasta"], dados["video"])
        nomes = {"titulo": "título", "descricao": "descrição e capítulos", "tags": "tags",
                 "legendas": "legendas em português e inglês", "thumbnail": "thumbnail"}
        falhas = []
        for item in (list(nomes) if acao == "publicar" else [acao] if acao in nomes else []):
            progress.passo()
            situacao["ocupado"] = f"Gerando {nomes[item]}..."
            situacao["etapa"] = item
            try:  # uma falha não impede os outros itens
                if item == "legendas":
                    falas = studio.carregar(situacao["pasta"]).get("falas_finais")
                    if falas is None:
                        raise RuntimeError("Escolha o vídeo final primeiro.")
                    subtitles.gerar(pipeline.carregar_config(), situacao["pasta"], falas,
                                   refazer=acao == "legendas"
                                   and bool(ver_legendas(situacao["pasta"])["en"]))
                elif item == "thumbnail":
                    momento = dados.get("momento")
                    if momento is not None:  # segundos no vídeo final
                        final = video_final()
                        if not final:
                            raise RuntimeError("Não achei o vídeo final. Escolha-o de novo.")
                        momento = (str(final), max(0.0, float(momento)))
                    studio.gerar_thumbnail(situacao["pasta"], momento, situacao["perfil"],
                                             project.cadeado(situacao["projeto"]))
                else:
                    studio.gerar_texto(situacao["pasta"], item,
                                        "" if acao == "publicar" else pedido, situacao["perfil"])
            except Exception as e:
                traceback.print_exc()
                falhas.append(f"{item}: {e}")
        if falhas:
            raise RuntimeError("\n".join(falhas))
    except progress.Cancelado:
        print(f"Cancelado: {acao}")
        situacao["aviso"] = "Cancelado. O que já tinha sido concluído foi mantido."
    except Exception as e:
        traceback.print_exc()
        situacao["erro"] = str(e)
    finally:
        progress.encerrar()
        print(f"Fim: {acao} em {time.time() - inicio:.0f} s")
        situacao["ocupado"] = situacao["etapa"] = ""
        trava.release()


def abrir_davinci(pasta):
    """Grava o script do projeto no menu do DaVinci e abre o programa."""
    xml = paths.arq(pasta, "timeline.fcpxml")
    if sys.platform != "win32" or not xml.exists():
        raise RuntimeError("Gere o vídeo primeiro (o botão funciona no Windows).")
    exe = Path(pipeline.carregar_config().get("resolve_exe")
               or r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe")
    abertos = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe"],
                             capture_output=True).stdout
    if b"Resolve.exe" not in abertos and exe.exists():
        davinci.instalar(pasta)
        subprocess.Popen([str(exe)], cwd=exe.parent)
    else:
        davinci.instalar(pasta)
    if not exe.exists():
        raise RuntimeError('Não achei o DaVinci. Informe o caminho em "resolve_exe" no config.json.')


def ignorados(m):
    """Vídeos fora do projeto e vídeos sem nenhum trecho no resultado."""
    raiz = situacao["raiz"]
    lista = [(n, True) for n in project.de_fora(raiz, situacao["videos"])] if raiz else []
    if m:
        usados = {c["video"] for c in cuts.montar(m)}
        lista += [(project.relativo(v, raiz), False) for v in m["videos"] if v not in usados]
    vistos = project.revisados(situacao["projeto"])
    return [{"nome": n, "fora": fora, "revisado": Path(n).name in vistos} for n, fora in lista]


def ver_video(pasta):
    m = cuts.ler(pasta) if pasta else None
    lista = None
    if m:
        lista = [{"id": r["id"], "video": Path(r["video"]).name, "ini": r["ini"], "fim": r["fim"],
                  "texto": r["texto"], "motivo": r["motivo"], "voltou": r["id"] in m["restaurados"],
                  "revisado": r["id"] in m.get("revisados", [])} for r in m["removidos"]]
    return {"cortes": lista, "ignorados": ignorados(m)}


DURACOES = {}  # (caminho, tamanho) -> segundos, para não chamar o ffprobe a cada atualização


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


def ver_tempo(pasta, estado):
    total = total_selecionado()
    m = cuts.ler(pasta) if pasta else None
    return {"total": total, "alvo": project.alvo(situacao["projeto"]),
            "tipo": project.tipo(situacao["projeto"]),
            "atual": sum(c["fim"] - c["ini"] for c in cuts.montar(m)) if m else 0,
            "opcoes": timing.opcoes(total, estado.get("tempos")),
            # versões de antes não guardavam: nas "full" é a própria duração
            "auto": estado.get("duracao_auto") or (
                estado.get("duracao", 0) if pasta and pasta.name.startswith("full") else 0),
            "sugerido": bool(estado.get("tempos")), "erro": estado.get("tempos_erro", "")}


def sugerir_tempos(pasta):
    """Uma falha não estraga o vídeo: fica anotada para a tela mostrar o motivo."""
    estado = studio.carregar(pasta)
    def ler(nome):
        arq = paths.arq(pasta, nome)
        return arq.read_text(encoding="utf-8") if arq.exists() else ""
    try:
        m = cuts.ler(pasta)
        atual = sum(c["fim"] - c["ini"] for c in cuts.montar(m)) if m else 0
        estado["tempos"] = timing.sugerir(
            pipeline.carregar_config(), total_selecionado(), atual, ler("roteiro.md"),
            ler("material.txt") or studio.resumo(estado))
        estado.pop("tempos_erro", None)
    except Exception as e:
        traceback.print_exc()
        estado["tempos_erro"] = str(e)
    studio.salvar(pasta, estado)


def ver_versoes():
    if not situacao["raiz"] or not situacao["projeto"]:
        return []
    return [{"nome": pasta.name, "criado": estado.get("criado") or pasta.stat().st_mtime,
             "duracao": estado.get("duracao", 0), "atual": pasta == situacao["pasta"]}
            for pasta, estado in versions.do_projeto(
                situacao["raiz"], situacao["projeto"].name, situacao["videos"])]


def abrir_versao(nome):
    """Volta a um processamento: vídeos, cortes, textos e thumbnail daquela versão."""
    achada = next(((p, e) for p, e in versions.do_projeto(
        situacao["raiz"], situacao["projeto"].name, situacao["videos"]) if p.name == nome), None)
    if not achada:
        raise RuntimeError("Versão não encontrada.")
    pasta, estado = achada
    situacao["pasta"] = pasta
    situacao["videos"] = [project.achar_video(situacao["raiz"], Path(v).name)
                          for v in estado["videos"]]
    anotar()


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


def escolher_arquivo(nome, incluir):
    """Põe ou tira um vídeo do processamento. Nenhum arquivo é apagado nem movido."""
    atual = next((a for a in arquivos() if a["nome"] == nome), None)
    if not atual or atual["incluido"] == incluir:
        return
    raiz = situacao["raiz"]
    if incluir:
        situacao["videos"] = situacao["videos"] + [str(raiz / nome)]
    else:
        restantes = [v for v in situacao["videos"] if Path(v).name != Path(nome).name]
        if not restantes:
            raise RuntimeError("O projeto precisa de pelo menos um vídeo.")
        situacao["videos"] = restantes
    if situacao["projeto"]:
        anotar()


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
    if agora == "tempo":
        res["video"] = "rodando"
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


def abrir_gimp(pasta):
    item = (studio.carregar(pasta) or {}).get("itens", {}).get("thumbnail") or {}
    ora = paths.ora(pasta, Path(item.get("arquivo", "x")).stem)
    if not ora.exists():
        raise RuntimeError("Gere a thumbnail de novo (⟳) para criar o arquivo do GIMP.")
    exe = pipeline.carregar_config().get("gimp_exe") or procurar_gimp()
    if not exe or not Path(exe).is_file():
        raise RuntimeError('Não achei o GIMP. Instale-o ou informe "gimp_exe" no config.json.')
    subprocess.Popen([str(exe), str(ora)])


def procurar_gimp():
    pastas = [os.environ.get("ProgramFiles"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")]
    achados = [p for base in pastas if base for p in Path(base).glob("GIMP*/bin/gimp-[0-9]*.exe")
               if "console" not in p.name]
    return max(achados, default=None)


def ver_legendas(pasta):
    res = {}
    for idioma in ("pt", "en"):
        arq = paths.arq(pasta, f"legendas_{idioma}.srt") if pasta else None
        res[idioma] = arq.read_text(encoding="utf-8") if arq and arq.exists() else ""
    return res


def abrir_legendas(pasta):
    if sys.platform != "win32":
        raise RuntimeError("O botão funciona no Windows.")
    alvo = paths.arq(pasta, "legendas_pt.srt")
    if not alvo.exists():
        raise RuntimeError("Gere as legendas primeiro (⟳).")
    subprocess.Popen(f'explorer /select,"{alvo}"')


def abrir_pasta():
    """Explorador na pasta do projeto, com o .v-project selecionado."""
    if sys.platform != "win32":
        raise RuntimeError("O botão funciona no Windows.")
    arq = situacao["projeto"]
    alvo = f'/select,"{arq}"' if arq and arq.exists() else f'"{situacao["raiz"]}"'
    subprocess.Popen(f"explorer {alvo}")


VERSAO = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
# lida junto com o programa: depois de um git pull, a tela nova não se mistura com o programa velho
TELA = (AQUI / "index.html").read_bytes()


def itens_da_tela(estado):
    """A descrição aparece como vai para o YouTube, para o Copiar levar tudo."""
    itens = dict(estado.get("itens", {}))
    if itens.get("descricao"):
        itens["descricao"] = studio.descricao_completa(itens["descricao"], estado.get("capitulos"),
                                                        situacao["perfil"])
    return itens


def limpar_caches(video):
    """O tamanho não muda ao girar, então as imagens guardadas precisam sair na mão."""
    nome = f"{video.stem}_{video.stat().st_size}"
    for pasta, padrao in ((situacao["raiz"] / "edicao" / "_sistema" / "previas", nome + ".*"),
                          (USUARIO / "cache", nome + ".visao.txt")):
        for arq in pasta.glob("*"):
            if arq.match(padrao) or arq.name == padrao:
                arq.unlink()


def mudar_giro(video, matriz, info, **marca):
    """Guarda a marcação original antes de escrever no arquivo."""
    nome = video.name
    antes = project.giros(situacao["projeto"]).get(nome, {})
    dados = {"original": antes.get("original") or info[1].hex(), "vez": antes.get("vez", 0) + 1,
             **marca}
    project.anotar_giro(situacao["projeto"], nome, dados)
    rotation.gravar(video, info[0], matriz)
    limpar_caches(video)


def endireitar(videos):
    """Pré-processamento: deita os vídeos de celular marcados como "em pé"."""
    for video in map(Path, videos):
        progress.verificar()  # entre um vídeo e outro, nunca no meio da gravação
        if video.suffix.lower() not in (".mp4", ".mov", ".m4v") or \
                video.name in project.giros(situacao["projeto"]):
            continue  # já mexido: não refaz o que o dono desfez
        info = rotation.ler(video)
        if rotation.em_pe(info):
            mudar_giro(video, rotation.DEITADO, info, desfeito=False)
            print(f"Vídeo virado para horizontal: {video.name}")


def girar(nome, desfazer):
    video = Path(project.achar_video(situacao["raiz"], Path(nome).name))
    info = rotation.ler(video)
    if not info:
        raise RuntimeError("Só dá para girar vídeos MP4 ou MOV.")
    if not situacao["projeto"]:
        anotar()
    if desfazer:
        original = bytes.fromhex(project.giros(situacao["projeto"])[video.name]["original"])
        mudar_giro(video, original, info, desfeito=True)
    else:
        mudar_giro(video, rotation.DEITADO if rotation.em_pe(info) else rotation.de_cabeca_para_baixo(info),
                   info, desfeito=False)


def mudar_perfil(ident):
    """Vale para o projeto aberto; os próximos projetos começam com o último escolhido."""
    profiles.escolher(ident)
    if not situacao["videos"]:
        return
    if profiles.pasta(ident).name != perfil_atual():  # as músicas são do perfil
        situacao["sons"] = profiles.sons_padrao(ident, pasta_musicas())
        if situacao["projeto"]:
            project.anotar_sons(situacao["projeto"], situacao["sons"])
    situacao["perfil"] = profiles.pasta(ident).name
    if situacao["projeto"]:
        anotar()
    pasta = situacao["pasta"]
    estado = studio.carregar(pasta) if pasta else None
    if estado and estado.get("itens", {}).get("descricao"):  # o texto fixo muda junto
        studio.gravar_texto(pasta, "descricao", estado["itens"]["descricao"], situacao["perfil"])


def acao_perfil(dados):
    """Tela de Configurações. -> perfil que a tela deve mostrar"""
    op, ident = dados.get("op"), dados.get("id", "")
    if op == "criar":
        return profiles.criar(dados.get("nome", ""), ident if dados.get("copiar") else None)
    if op == "excluir":
        profiles.excluir(ident)
        return profiles.PADRAO
    if op == "salvar":
        profiles.salvar(ident, dados.get("perfil", {}))
        if "sons" in dados:
            profiles.salvar_sons(ident, dados["sons"])
    elif op == "interpretar":
        profiles.interpretar(pipeline.carregar_config(), ident)
    elif op == "arquivo":  # imagem nova (sem elemento) ou troca do arquivo de um
        if caminho := escolher_arquivo_do_perfil(dados.get("fonte")):
            profiles.usar_arquivo(pipeline.carregar_config(), ident, dados.get("elemento"), caminho)
    elif op == "texto":
        profiles.novo_texto(ident)
    elif op == "fonte_padrao":
        profiles.fonte_padrao(ident, dados.get("elemento"))
    elif op == "remover":
        profiles.remover(ident, dados.get("elemento"))
    elif op == "musica_add":
        for caminho in escolher_musicas():
            profiles.adicionar_musica(ident, caminho)
    elif op == "musica_remover":
        profiles.remover_musica(ident, dados.get("musica"))
    else:
        raise RuntimeError("Ação desconhecida.")
    return profiles.pasta(ident).name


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
    return {**ver_video(pasta), "etapas": etapas(estado),
            "projeto": situacao["projeto"].name if situacao["projeto"] else "",
            "incompleta": incompleta() and not ocupado,
            "thumb_data": data_thumb(pasta, estado), "legendas": ver_legendas(pasta), "arquivos": arquivos(),
            "raiz": str(situacao["raiz"] or ""), "versao": VERSAO, "versoes": ver_versoes(), "tempo": ver_tempo(pasta, estado),
            "perfis": profiles.listar(), "cadeado": project.cadeado(situacao["projeto"]),
            "trilha": ver_trilha(pasta), "modo": modo_atual(), "modos": [[k, n, pronto] for k, (n, pronto) in modes.MODOS.items()],
            "perfil": perfil_atual(),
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


TIPOS_MIDIA = {".webm": "video/webm", ".mkv": "video/webm", ".mp3": "audio/mpeg",
               ".wav": "audio/wav", ".flac": "audio/flac", ".m4a": "audio/mp4", ".ogg": "audio/ogg"}


class Pagina(BaseHTTPRequestHandler):
    def responder(self, corpo, tipo="application/json", codigo=200):
        if tipo == "application/json":
            corpo = json.dumps(corpo).encode()
        total, faixa = len(corpo), None
        # o navegador só deixa avançar um vídeo se o servidor aceitar pedir pedaços
        pedido = self.headers.get("Range", "")
        if codigo == 200 and tipo == "video/mp4" and (r := re.match(r"bytes=(\d+)-(\d*)", pedido)):
            ini = int(r[1])
            fim = min(int(r[2] or total - 1), total - 1)
            if ini <= fim:
                corpo, faixa, codigo = corpo[ini:fim + 1], f"bytes {ini}-{fim}/{total}", 206
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corpo)))
        if tipo == "video/mp4":
            self.send_header("Accept-Ranges", "bytes")
        if faixa:
            self.send_header("Content-Range", faixa)
        self.end_headers()
        try:
            self.wfile.write(corpo)
        except ConnectionError:  # o navegador desistiu do pedaço do vídeo
            pass

    def transmitir(self, arq):
        """Manda um vídeo grande aos pedaços, sem carregar tudo na memória."""
        total = arq.stat().st_size
        r = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        ini = int(r[1]) if r else 0
        fim = min(int(r[2] or total - 1) if r else total - 1, total - 1)
        self.send_response(206 if r else 200)
        self.send_header("Content-Type", TIPOS_MIDIA.get(arq.suffix.lower(), "video/mp4"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fim - ini + 1))
        if r:
            self.send_header("Content-Range", f"bytes {ini}-{fim}/{total}")
        self.end_headers()
        try:
            with arq.open("rb") as f:
                f.seek(ini)
                resta = fim - ini + 1
                while resta > 0 and (bloco := f.read(min(resta, 1 << 20))):
                    self.wfile.write(bloco)
                    resta -= len(bloco)
        except ConnectionError:
            pass

    def midia(self):
        """Vídeos ignorados."""
        url = urlsplit(self.path)
        partes = [unquote(p) for p in url.path.split("/")[1:]]
        cfg = pipeline.carregar_config()
        if partes[0] in ("ign_quadro", "ign_video", "ign_leve"):
            video = ignorado(url.query)
            if partes[0] == "ign_video":
                return self.transmitir(video)
            pasta = situacao["raiz"] / "edicao" / "_sistema" / "previas"
            pasta.mkdir(parents=True, exist_ok=True)
            leve = partes[0] == "ign_leve"
            saida = pasta / f"{video.stem}_{video.stat().st_size}.{'mp4' if leve else 'jpg'}"
            if not saida.exists():
                parcial = saida.with_name("parcial_" + saida.name)
                opcoes = ["-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2"] if leve \
                    else ["-vf", "thumbnail,scale=-2:180", "-frames:v", "1"]
                rodar([cfg["ffmpeg"], "-y", "-i", video, *opcoes, parcial])
                parcial.replace(saida)
            return self.transmitir(saida) if leve else self.responder(saida.read_bytes(), "image/jpeg")
        self.responder({}, codigo=404)

    def local(self):  # só aceita o próprio computador
        return self.headers.get("Host") in (f"127.0.0.1:{PORTA}", f"localhost:{PORTA}")

    def do_GET(self):
        if not self.local():
            return self.responder({}, codigo=403)
        if self.path == "/":
            return self.responder(TELA, "text/html; charset=utf-8")
        if self.path == "/logs":
            return self.responder({"texto": logger.ler()})
        if self.path == "/estado":
            return self.responder(ver_estado())
        url = urlsplit(self.path)
        if url.path == "/perfil_elemento":
            q = parse_qs(url.query)
            try:
                arq = profiles.imagem_de(q.get("id", [""])[0], q.get("el", [""])[0])
                return self.responder(arq.read_bytes(), "image/png")
            except Exception:
                return self.responder({}, codigo=404)
        if url.path == "/musica":
            q = parse_qs(url.query)
            ident, chave = q.get("perfil", [""])[0], q.get("id", [""])[0]
            arq = next((m["arquivo"] for m in profiles.biblioteca(ident, pasta_musicas())
                        if m["id"] == chave), None)
            return self.transmitir(arq) if arq else self.responder({}, codigo=404)
        if url.path == "/perfil":
            ident = parse_qs(url.query).get("id", [""])[0]
            try:
                ident = profiles.pasta(ident).name
                return self.responder({**profiles.ler(ident), "biblioteca": ver_sons(
                    profiles.sons_padrao(ident, pasta_musicas()), ident)})
            except Exception as e:
                traceback.print_exc()
                return self.responder({"erro": str(e)}, codigo=500)
        if self.path.startswith("/imagem/") and situacao["pasta"]:
            arq = paths.thumbs(situacao["pasta"]) / Path(unquote(self.path.split("?")[0])).name
            if arq.suffix == ".jpg" and arq.exists():
                return self.responder(arq.read_bytes(), "image/jpeg")
        if self.path.split("?")[0] == "/final_video" and video_final():
            return self.transmitir(video_final())
        if self.path.startswith("/quadro/") and situacao["pasta"]:
            try:
                arq = cuts.quadro(pipeline.carregar_config(), situacao["pasta"],
                                    int(self.path.split("?")[0].split("/")[2]))
                return self.responder(arq.read_bytes(), "image/jpeg")
            except Exception:
                traceback.print_exc()
        if self.path.startswith("/ign_"):
            try:
                return self.midia()
            except Exception:
                traceback.print_exc()
                return self.responder({}, codigo=404)
        if self.path.startswith("/previa/") and situacao["pasta"]:
            try:
                arq = cuts.previa(pipeline.carregar_config(), situacao["pasta"],
                                    int(self.path.split("?")[0].split("/")[2]))
                return self.responder(arq.read_bytes(), "video/mp4")
            except Exception:
                traceback.print_exc()
        self.responder({}, codigo=404)

    def do_POST(self):
        # o cabeçalho X-Esteira impede que outros sites disparem ações
        if not self.local() or self.headers.get("X-Esteira") != "1":
            return self.responder({}, codigo=403)
        tamanho = int(self.headers.get("Content-Length", 0))
        if tamanho > 1024 * 1024:
            return self.responder({"erro": "Pedido grande demais."}, codigo=413)
        dados = json.loads(self.rfile.read(tamanho) or b"{}")
        if self.path == "/cancelar":  # tem de passar mesmo com a tarefa ocupando a trava
            progress.cancelar()
            return self.responder(ver_estado())
        if not trava.acquire(blocking=False):
            return self.responder({"erro": "Aguarde a tarefa atual terminar."}, codigo=409)
        situacao["erro"] = situacao["aviso"] = ""
        if self.path == "/perfil_previa":  # testa o que está no formulário, sem salvar
            try:
                cfg = pipeline.carregar_config()
                perfil, pasta_do_perfil = profiles.rascunho(cfg, dados.get("id", ""),
                                                          dados.get("perfil", {}))
                return self.responder(thumbnail.exemplo(cfg, perfil, pasta_do_perfil), "image/jpeg")
            except Exception as e:
                traceback.print_exc()
                return self.responder({"erro": str(e)}, codigo=400)
            finally:
                trava.release()
        if self.path == "/perfis":  # responde só o resultado, sem o estado inteiro
            try:
                return self.responder({"id": acao_perfil(dados)})
            except Exception as e:
                traceback.print_exc()
                return self.responder({"erro": str(e)}, codigo=400)
            finally:
                trava.release()
        if self.path == "/videos":
            try:
                videos = escolher_videos()
                if videos:
                    pasta = studio.ultimo_projeto(videos)  # valida a seleção
                    raiz = pipeline.raiz(videos)
                    situacao.update(raiz=raiz, videos=videos, pasta=pasta, perfil=profiles.ultimo(),
                                    sons=None, modo=None,
                                    projeto=project.achar(raiz, videos))
                    if situacao["projeto"]:
                        abrir_projeto(situacao["projeto"])
                    elif pasta:
                        anotar()
            except RuntimeError as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/abrir":
            try:
                if arquivo := escolher_projeto():
                    abrir_projeto(arquivo)
            except Exception as e:
                traceback.print_exc()
                situacao["erro"] = f"Não consegui abrir: {e}"
            finally:
                trava.release()
        elif self.path == "/adicionar" and situacao["raiz"]:
            livres = project.de_fora(situacao["raiz"], situacao["videos"])
            novos = [str(situacao["raiz"] / n) for n in dados.get("nomes", []) if n in livres]
            if novos:
                situacao["videos"] = situacao["videos"] + novos
                situacao["ocupado"] = "Começando..."
                acao = {"acao": "video" if situacao["pasta"] else "tudo"}
                progress.iniciar()
                threading.Thread(target=executar, args=(acao,), daemon=True).start()
            else:
                situacao["erro"] = "Marque ao menos um vídeo."
                trava.release()
        elif self.path in ("/ign_revisar", "/ign_adicionar") and situacao["projeto"]:
            try:
                nome = Path(dados["nome"]).name
                if self.path == "/ign_revisar":
                    project.revisar(situacao["projeto"], nome)
                else:
                    cuts.devolver_video(situacao["pasta"], nome)
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/final" and situacao["pasta"]:
            try:
                video = escolher_final()
                if video and Path(video).name in project.nomes(situacao["videos"]):
                    raise RuntimeError("Escolha o vídeo exportado do DaVinci, não uma gravação bruta.")
                if video:
                    project.anotar_final(situacao["projeto"], video)
                    situacao["ocupado"] = "Começando..."
                    progress.iniciar()
                    threading.Thread(target=executar, args=({"acao": "publicar", "video": video},),
                                     daemon=True).start()
                else:
                    trava.release()
            except Exception as e:
                situacao["erro"] = str(e)
                trava.release()
        elif self.path == "/pasta_legendas" and situacao["pasta"]:
            try:
                abrir_legendas(situacao["pasta"])
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/girar" and situacao["raiz"]:
            try:
                girar(dados["nome"], bool(dados.get("desfazer")))
            except Exception as e:
                traceback.print_exc()
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/pasta" and situacao["raiz"]:
            try:
                abrir_pasta()
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/incluir" and situacao["raiz"]:
            try:
                escolher_arquivo(dados["nome"], bool(dados["incluir"]))
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/alvo" and situacao["raiz"]:
            try:
                minutos = dados.get("minutos")
                if minutos is not None:
                    minutos, total = round(float(minutos), 1), total_selecionado() / 60
                    if not 0.5 <= minutos < total:
                        raise RuntimeError(f"Escolha entre 0,5 min e menos que o material ({total:.1f} min).")
                anotar()
                project.escolher_alvo(situacao["projeto"], minutos, dados.get("tipo", "custom"))
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/versao" and situacao["projeto"]:
            try:
                abrir_versao(dados["nome"])
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/remover" and situacao["pasta"]:
            try:
                studio.remover_pedido(situacao["pasta"], dados["tipo"], int(dados["indice"]))
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/cadeado" and situacao["projeto"]:
            try:
                project.travar(situacao["projeto"], dados.get("fechado"))
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/modo" and situacao["videos"]:
            try:
                mudar_modo(dados.get("modo"))
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/sons" and situacao["videos"]:
            try:
                mudar_sons(dados)
            except Exception as e:
                traceback.print_exc()
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/perfil":
            try:
                mudar_perfil(dados["id"])
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/fechar":
            situacao.update(pasta=None, videos=[], raiz=None, projeto=None, perfil=None, sons=None, modo=None)
            trava.release()
        elif self.path in ("/cortes", "/revisado", "/davinci", "/gimp") and situacao["pasta"]:
            try:
                if self.path == "/cortes":
                    cuts.alternar(situacao["pasta"], int(dados["id"]))
                elif self.path == "/revisado":
                    cuts.revisar(situacao["pasta"], int(dados["id"]))
                elif self.path == "/gimp":
                    abrir_gimp(situacao["pasta"])
                else:
                    abrir_davinci(situacao["pasta"])
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/acao" and situacao["videos"] and \
                (dados.get("acao") in ("tudo", "video") or situacao["pasta"]):
            situacao["ocupado"] = "Começando..."
            progress.iniciar()
            threading.Thread(target=executar, args=(dados,), daemon=True).start()
        else:
            situacao["erro"] = "Selecione os vídeos e gere o vídeo primeiro."
            trava.release()
        self.responder(ver_estado())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    migration.mover()  # antes de tudo: os logs já são gravados em user/
    logger.instalar()
    pipeline.carregar_config()  # cria user/config.json na primeira vez
    profiles.garantir()  # uma vez só, antes de a tela pedir o estado em paralelo
    print(f"Video Agent Suite v{VERSAO}")
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Pagina)
    print(f"Interface em http://127.0.0.1:{PORTA} (feche esta janela para sair)")
    webbrowser.open(f"http://127.0.0.1:{PORTA}")
    servidor.serve_forever()
