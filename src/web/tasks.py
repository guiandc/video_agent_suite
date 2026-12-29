"""Tarefas demoradas, que rodam em segundo plano."""
import time
import traceback
from agents import timing, subtitles
from core import studio, project, paths, modes
from functions import pipeline, cuts, soundtrack
from utils import progress
from utils.common import USUARIO
from web import actions, views
from web.state import situacao, trava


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
            actions.anotar()  # antes de processar, para poder retomar se parar no meio
            modes.validar(views.modo_atual())  # projeto de versão mais nova, com outro modo
            actions.endireitar(situacao["videos"])
            if not situacao["pasta"]:  # a primeira passada é o pré-filtro, sem alvo
                project.escolher_alvo(situacao["projeto"], None)
            alvo = project.alvo(situacao["projeto"])
            alvo = alvo * 60 if alvo and alvo * 60 < views.total_selecionado() else None
            situacao["pasta"] = studio.gerar_video(
                situacao["videos"], pedido, situacao["pasta"],
                lambda e: situacao.update(etapa=e), alvo,
                project.tipo(situacao["projeto"]) if alvo else "full", situacao["projeto"].name)
            paths.saida(situacao["pasta"], True)
            actions.anotar()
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
            situacao["aviso"] = soundtrack.processar(cfg, situacao["pasta"], views.para_montar()) \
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
                                   and bool(views.ver_legendas(situacao["pasta"])["en"]))
                elif item == "thumbnail":
                    momento = dados.get("momento")
                    if momento is not None:  # segundos no vídeo final
                        final = views.video_final()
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
            pipeline.carregar_config(), views.total_selecionado(), atual, ler("roteiro.md"),
            ler("material.txt") or studio.resumo(estado))
        estado.pop("tempos_erro", None)
    except Exception as e:
        traceback.print_exc()
        estado["tempos_erro"] = str(e)
    studio.salvar(pasta, estado)
