"""O que cada endereço pedido pela tela chama."""
import json
import threading
import traceback
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from agents import thumbnail
from core import studio, project, paths, profiles
from functions import pipeline, cuts
from utils import logger, progress
from utils.common import rodar
from web import actions, dialogs, tasks, views
from web.state import situacao, trava


AQUI = Path(__file__).resolve().parent  # pasta da tela
# lida junto com o programa: depois de um git pull, a tela nova não se mistura com o programa velho
TELA = (AQUI / "index.html").read_bytes()


def midia(pagina):
    """Vídeos ignorados."""
    url = urlsplit(pagina.path)
    partes = [unquote(p) for p in url.path.split("/")[1:]]
    cfg = pipeline.carregar_config()
    if partes[0] in ("ign_quadro", "ign_video", "ign_leve"):
        video = views.ignorado(url.query)
        if partes[0] == "ign_video":
            return pagina.transmitir(video)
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
        return pagina.transmitir(saida) if leve else pagina.responder(saida.read_bytes(), "image/jpeg")
    pagina.responder({}, codigo=404)


def get(pagina):
    if not pagina.local():
        return pagina.responder({}, codigo=403)
    if pagina.path == "/":
        return pagina.responder(TELA, "text/html; charset=utf-8")
    if pagina.path == "/logs":
        return pagina.responder({"texto": logger.ler()})
    if pagina.path == "/estado":
        return pagina.responder(views.ver_estado())
    url = urlsplit(pagina.path)
    if url.path == "/perfil_elemento":
        q = parse_qs(url.query)
        try:
            arq = profiles.imagem_de(q.get("id", [""])[0], q.get("el", [""])[0])
            return pagina.responder(arq.read_bytes(), "image/png")
        except Exception:
            return pagina.responder({}, codigo=404)
    if url.path == "/musica":
        q = parse_qs(url.query)
        ident, chave = q.get("perfil", [""])[0], q.get("id", [""])[0]
        arq = next((m["arquivo"] for m in profiles.biblioteca(ident, views.pasta_musicas())
                    if m["id"] == chave), None)
        return pagina.transmitir(arq) if arq else pagina.responder({}, codigo=404)
    if url.path == "/perfil":
        ident = parse_qs(url.query).get("id", [""])[0]
        try:
            ident = profiles.pasta(ident).name
            return pagina.responder({**profiles.ler(ident), "biblioteca": views.ver_sons(
                profiles.sons_padrao(ident, views.pasta_musicas()), ident)})
        except Exception as e:
            traceback.print_exc()
            return pagina.responder({"erro": str(e)}, codigo=500)
    if pagina.path.startswith("/imagem/") and situacao["pasta"]:
        arq = paths.jpg(situacao["pasta"], Path(unquote(pagina.path.split("?")[0])).name)
        if arq.suffix == ".jpg" and arq.exists():
            return pagina.responder(arq.read_bytes(), "image/jpeg")
    if pagina.path.split("?")[0] == "/final_video" and views.video_final():
        return pagina.transmitir(views.video_final())
    if pagina.path.startswith("/quadro/") and situacao["pasta"]:
        try:
            arq = cuts.quadro(pipeline.carregar_config(), situacao["pasta"],
                                pagina.path.split("?")[0].split("/")[2])
            return pagina.responder(arq.read_bytes(), "image/jpeg")
        except Exception:
            traceback.print_exc()
    if pagina.path.startswith("/ign_"):
        try:
            return midia(pagina)
        except Exception:
            traceback.print_exc()
            return pagina.responder({}, codigo=404)
    if pagina.path.startswith("/previa/") and situacao["pasta"]:
        try:
            arq = cuts.previa(pipeline.carregar_config(), situacao["pasta"],
                                pagina.path.split("?")[0].split("/")[2])
            return pagina.responder(arq.read_bytes(), "video/mp4")
        except Exception:
            traceback.print_exc()
    pagina.responder({}, codigo=404)


def post(pagina):
    # o cabeçalho X-Esteira impede que outros sites disparem ações
    if not pagina.local() or pagina.headers.get("X-Esteira") != "1":
        return pagina.responder({}, codigo=403)
    tamanho = int(pagina.headers.get("Content-Length", 0))
    if tamanho > 1024 * 1024:
        return pagina.responder({"erro": "Pedido grande demais."}, codigo=413)
    dados = json.loads(pagina.rfile.read(tamanho) or b"{}")
    if pagina.path == "/cancelar":  # tem de passar mesmo com a tarefa ocupando a trava
        progress.cancelar()
        return pagina.responder(views.ver_estado())
    if not trava.acquire(blocking=False):
        return pagina.responder({"erro": "Aguarde a tarefa atual terminar."}, codigo=409)
    situacao["erro"] = situacao["aviso"] = ""
    if pagina.path == "/perfil_previa":  # testa o que está no formulário, sem salvar
        try:
            cfg = pipeline.carregar_config()
            perfil, pasta_do_perfil = profiles.rascunho(cfg, dados.get("id", ""),
                                                      dados.get("perfil", {}))
            return pagina.responder(thumbnail.exemplo(cfg, perfil, pasta_do_perfil), "image/jpeg")
        except Exception as e:
            traceback.print_exc()
            return pagina.responder({"erro": str(e)}, codigo=400)
        finally:
            trava.release()
    if pagina.path == "/perfis":  # responde só o resultado, sem o estado inteiro
        try:
            return pagina.responder({"id": actions.acao_perfil(dados)})
        except Exception as e:
            traceback.print_exc()
            return pagina.responder({"erro": str(e)}, codigo=400)
        finally:
            trava.release()
    if pagina.path == "/videos":
        try:
            videos = dialogs.escolher_videos()
            if videos:
                pasta = studio.ultimo_projeto(videos)  # valida a seleção
                raiz = pipeline.raiz(videos)
                situacao.update(raiz=raiz, videos=videos, pasta=pasta, perfil=profiles.ultimo(),
                                sons=None, modo=None,
                                projeto=project.achar(raiz, videos))
                if situacao["projeto"]:
                    actions.abrir_projeto(situacao["projeto"])
                elif pasta:
                    actions.anotar()
        except RuntimeError as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/abrir":
        try:
            if arquivo := dialogs.escolher_projeto():
                actions.abrir_projeto(arquivo)
        except Exception as e:
            traceback.print_exc()
            situacao["erro"] = f"Não consegui abrir: {e}"
        finally:
            trava.release()
    elif pagina.path == "/adicionar" and situacao["raiz"]:
        livres = project.de_fora(situacao["raiz"], situacao["videos"])
        novos = [str(situacao["raiz"] / n) for n in dados.get("nomes", []) if n in livres]
        if novos:
            situacao["videos"] = situacao["videos"] + novos
            situacao["ocupado"] = "Começando..."
            acao = {"acao": "video" if situacao["pasta"] else "tudo"}
            progress.iniciar()
            threading.Thread(target=tasks.executar, args=(acao,), daemon=True).start()
        else:
            situacao["erro"] = "Marque ao menos um vídeo."
            trava.release()
    elif pagina.path in ("/ign_revisar", "/ign_adicionar") and situacao["projeto"]:
        try:
            nome = Path(dados["nome"]).name
            if pagina.path == "/ign_revisar":
                project.revisar(situacao["projeto"], nome)
            else:
                cuts.devolver_video(situacao["pasta"], nome)
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/final" and situacao["pasta"]:
        try:
            saida = paths.saida(situacao["pasta"], True)
            if dados.get("da_saida"):
                video = str(paths.video_na_saida(situacao["pasta"]) or "")
                if not video:
                    raise RuntimeError("Não há vídeo na pasta output.")
            else:
                video = dialogs.escolher_final(saida)
            if video and Path(video).name in project.nomes(situacao["videos"]):
                raise RuntimeError("Escolha o vídeo exportado do DaVinci, não uma gravação bruta.")
            if video:
                project.anotar_final(situacao["projeto"], video)
                situacao["ocupado"] = "Começando..."
                progress.iniciar()
                threading.Thread(target=tasks.executar, args=({"acao": "publicar", "video": video},),
                                 daemon=True).start()
            else:
                trava.release()
        except Exception as e:
            situacao["erro"] = str(e)
            trava.release()
    elif pagina.path == "/pasta_legendas" and situacao["pasta"]:
        try:
            dialogs.abrir_legendas(situacao["pasta"])
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/girar" and situacao["raiz"]:
        try:
            actions.girar(dados["nome"], bool(dados.get("desfazer")))
        except Exception as e:
            traceback.print_exc()
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/pasta" and situacao["raiz"]:
        try:
            dialogs.abrir_pasta()
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/incluir" and situacao["raiz"]:
        try:
            actions.escolher_arquivo(dados["nome"], bool(dados["incluir"]))
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/alvo" and situacao["raiz"]:
        try:
            minutos, tipo = dados.get("minutos"), dados.get("tipo", "full")
            if tipo == "custom" and minutos is not None:
                minutos, total = round(float(minutos), 1), views.total_selecionado() / 60
                if not 0.5 <= minutos < total:
                    raise RuntimeError(f"Escolha entre 0,5 min e menos que o material ({total:.1f} min).")
            actions.anotar()
            project.escolher_alvo(situacao["projeto"], minutos if tipo == "custom" else None, tipo)
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/versao" and situacao["projeto"]:
        try:
            actions.abrir_versao(dados["nome"])
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/remover" and situacao["pasta"]:
        try:
            studio.remover_pedido(situacao["pasta"], dados["tipo"], int(dados["indice"]))
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/cadeado" and situacao["projeto"]:
        try:
            project.travar(situacao["projeto"], dados.get("fechado"))
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/modo" and situacao["videos"]:
        try:
            actions.mudar_modo(dados.get("modo"))
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/sons" and situacao["videos"]:
        try:
            actions.mudar_sons(dados)
        except Exception as e:
            traceback.print_exc()
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/perfil":
        try:
            actions.mudar_perfil(dados["id"])
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/fechar":
        situacao.update(pasta=None, videos=[], raiz=None, projeto=None, perfil=None, sons=None, modo=None)
        trava.release()
    elif pagina.path in ("/cortes", "/trocar", "/revisado", "/davinci", "/gimp") and situacao["pasta"]:
        try:
            if pagina.path == "/cortes":
                cuts.alternar(situacao["pasta"], int(dados["id"]))
            elif pagina.path == "/trocar":
                cuts.trocar(situacao["pasta"], int(dados["id"]), dados.get("tentativa"))
            elif pagina.path == "/revisado":
                cuts.revisar(situacao["pasta"], int(dados["id"]))
            elif pagina.path == "/gimp":
                dialogs.abrir_gimp(situacao["pasta"])
            else:
                dialogs.abrir_davinci(situacao["pasta"])
        except Exception as e:
            situacao["erro"] = str(e)
        finally:
            trava.release()
    elif pagina.path == "/acao" and situacao["videos"] and \
            (dados.get("acao") in ("tudo", "video") or situacao["pasta"]):
        situacao["ocupado"] = "Começando..."
        progress.iniciar()
        threading.Thread(target=tasks.executar, args=(dados,), daemon=True).start()
    else:
        situacao["erro"] = "Selecione os vídeos e gere o vídeo primeiro."
        trava.release()
    pagina.responder(views.ver_estado())
