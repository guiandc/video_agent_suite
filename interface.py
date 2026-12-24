"""Interface no navegador. Uso: python interface.py"""
import json, subprocess, sys, threading, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
import esteira
from agentes import cortes, estudio, sessao

AQUI = Path(__file__).resolve().parent
PORTA = 8765
trava = threading.Lock()
situacao = {"ocupado": "", "erro": "", "pasta": None, "videos": [],
            "raiz": None, "sessao": None}


def escolher_videos():
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilenames(title='Selecione os vídeos',"
              "filetypes=[('Vídeos','*.mp4 *.mov *.mkv *.m4v *.avi *.mts')]);"
              "sys.stdout.buffer.write('\\n'.join(a).encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")
    return [str(Path(v).resolve()) for v in saida.splitlines() if v]


def escolher_sessao():
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilename(title='Abrir sessão',filetypes=[('Sessão','*.vsession'),"
              "('Projeto antigo (estado.json)','*.json')]);"
              "sys.stdout.buffer.write(str(a or '').encode('utf-8'))")
    return subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")


def anotar():
    """Grava a sessão com o que está carregado."""
    situacao["sessao"] = sessao.gravar(situacao["raiz"], situacao["videos"],
                                       situacao["pasta"], situacao["sessao"])


def abrir_sessao(arquivo):
    raiz, videos, edicao, arq = sessao.ler(arquivo)
    arq = arq or sessao.achar(raiz, videos)
    situacao.update(raiz=raiz, videos=videos, pasta=edicao, sessao=arq)
    faltam = [Path(v).name for v in videos if not Path(v).is_file()]
    if faltam:
        situacao["erro"] = "Não achei estes vídeos: " + ", ".join(faltam)
    elif not arq:
        anotar()  # projeto antigo ganha o arquivo .vsession


def incompleta():
    if not situacao["videos"]:
        return False
    estado = estudio.carregar(situacao["pasta"]) if situacao["pasta"] else None
    return not estado or sessao.nomes(estado["videos"]) != sessao.nomes(situacao["videos"])


def executar(dados):
    acao, pedido = dados["acao"], dados.get("pedido", "").strip()
    try:
        if acao in ("video", "tudo"):
            situacao["ocupado"] = "Montando o vídeo (pode demorar)..."
            anotar()  # antes de processar, para poder retomar se parar no meio
            situacao["pasta"] = estudio.gerar_video(situacao["videos"], pedido,
                                                    dados.get("musica", True), situacao["pasta"])
            situacao["videos"] = estudio.carregar(situacao["pasta"])["videos"]  # foram movidos
            anotar()
        nomes = {"titulo": "título", "descricao": "descrição", "thumbnail": "thumbnail"}
        for item in (list(nomes) if acao == "tudo" else [acao] if acao in nomes else []):
            situacao["ocupado"] = f"Gerando {nomes[item]}..."
            if item == "thumbnail":
                estudio.gerar_thumbnail(situacao["pasta"], "" if acao == "tudo" else pedido,
                                        dados.get("manual"))
            else:
                estudio.gerar_texto(situacao["pasta"], item, "" if acao == "tudo" else pedido)
    except Exception as e:
        traceback.print_exc()
        situacao["erro"] = str(e)
    finally:
        situacao["ocupado"] = ""
        trava.release()


def abrir_davinci(pasta):
    """O DaVinci gratuito não aceita comandos de fora: abre o programa e mostra o arquivo."""
    xml = pasta / "timeline.fcpxml"
    if sys.platform != "win32" or not xml.exists():
        raise RuntimeError("Gere o vídeo primeiro (o botão funciona no Windows).")
    exe = Path(esteira.carregar_config().get("resolve_exe")
               or r"C:\Program Files\Blackmagic Design\DaVinci Resolve\Resolve.exe")
    abertos = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Resolve.exe"],
                             capture_output=True).stdout
    if b"Resolve.exe" not in abertos and exe.exists():
        subprocess.Popen([str(exe)], cwd=exe.parent)
    subprocess.Popen(f'explorer /select,"{xml}"')
    if not exe.exists():
        raise RuntimeError('Não achei o DaVinci. Informe o caminho em "resolve_exe" no config.json.')


def ver_cortes(pasta):
    m = cortes.ler(pasta) if pasta else None
    if not m:
        return None  # projeto feito antes desta versão
    return [{"id": r["id"], "video": Path(r["video"]).name, "ini": r["ini"], "fim": r["fim"],
             "texto": r["texto"], "motivo": r["motivo"], "voltou": r["id"] in m["restaurados"]}
            for r in m["removidos"]]


def layouts():
    try:
        return list(json.loads((AQUI / "estilo" / "estilo.json").read_text(encoding="utf-8"))["layouts"])
    except OSError:
        return []


def ver_estado():
    pasta = situacao["pasta"]
    estado = (estudio.carregar(pasta) if pasta else None) or {}
    roteiro = pasta / "roteiro.md" if pasta else None
    relatorio = pasta / "relatorio.md" if pasta else None
    raiz = situacao["raiz"]
    return {"sessao": situacao["sessao"].name if situacao["sessao"] else "",
            "incompleta": incompleta() and not situacao["ocupado"],
            "fora": sessao.de_fora(raiz, situacao["videos"]) if raiz else [],
            "ocupado": situacao["ocupado"], "erro": situacao["erro"], "videos": [Path(v).name for v in situacao["videos"]],
            "layouts": layouts(), "cortes": ver_cortes(pasta), "pasta": str(pasta or ""), "itens": estado.get("itens", {}),
            "pedidos": estado.get("pedidos", {}),
            "roteiro": roteiro.read_text(encoding="utf-8") if roteiro and roteiro.exists() else "",
            "relatorio": relatorio.read_text(encoding="utf-8") if relatorio and relatorio.exists() else ""}


class Pagina(BaseHTTPRequestHandler):
    def responder(self, corpo, tipo="application/json", codigo=200):
        if tipo == "application/json":
            corpo = json.dumps(corpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def local(self):  # só aceita o próprio computador
        return self.headers.get("Host") in (f"127.0.0.1:{PORTA}", f"localhost:{PORTA}")

    def do_GET(self):
        if not self.local():
            return self.responder({}, codigo=403)
        if self.path == "/":
            return self.responder((AQUI / "interface.html").read_bytes(), "text/html; charset=utf-8")
        if self.path == "/estado":
            return self.responder(ver_estado())
        if self.path.startswith("/imagem/") and situacao["pasta"]:
            arq = situacao["pasta"] / Path(unquote(self.path.split("?")[0])).name
            if arq.suffix == ".jpg" and arq.exists():
                return self.responder(arq.read_bytes(), "image/jpeg")
        if self.path.startswith("/previa/") and situacao["pasta"]:
            try:
                arq = cortes.previa(esteira.carregar_config(), situacao["pasta"],
                                    int(self.path.split("?")[0].split("/")[2]))
                return self.responder(arq.read_bytes(), "video/mp4")
            except Exception:
                traceback.print_exc()
        self.responder({}, codigo=404)

    def do_POST(self):
        # o cabeçalho X-Esteira impede que outros sites disparem ações
        if not self.local() or self.headers.get("X-Esteira") != "1":
            return self.responder({}, codigo=403)
        dados = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if not trava.acquire(blocking=False):
            return self.responder({"erro": "Aguarde a tarefa atual terminar."}, codigo=409)
        situacao["erro"] = ""
        if self.path == "/videos":
            try:
                videos = escolher_videos()
                if videos:
                    pasta = estudio.ultimo_projeto(videos)  # valida a seleção
                    raiz = esteira.raiz(videos)
                    situacao.update(raiz=raiz, videos=videos, pasta=pasta,
                                    sessao=sessao.achar(raiz, videos))
                    if situacao["sessao"]:
                        abrir_sessao(situacao["sessao"])
                    elif pasta:
                        anotar()
            except RuntimeError as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/abrir":
            try:
                if arquivo := escolher_sessao():
                    abrir_sessao(arquivo)
            except Exception as e:
                traceback.print_exc()
                situacao["erro"] = f"Não consegui abrir: {e}"
            finally:
                trava.release()
        elif self.path == "/adicionar" and situacao["raiz"]:
            livres = sessao.de_fora(situacao["raiz"], situacao["videos"])
            novos = [str(situacao["raiz"] / n) for n in dados.get("nomes", []) if n in livres]
            if novos:
                situacao["videos"] = situacao["videos"] + novos
                situacao["ocupado"] = "Começando..."
                acao = {"acao": "video" if situacao["pasta"] else "tudo",
                        "musica": dados.get("musica", True)}
                threading.Thread(target=executar, args=(acao,), daemon=True).start()
            else:
                situacao["erro"] = "Marque ao menos um vídeo."
                trava.release()
        elif self.path == "/remover" and situacao["pasta"]:
            try:
                estudio.remover_pedido(situacao["pasta"], dados["tipo"], int(dados["indice"]))
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path in ("/cortes", "/davinci") and situacao["pasta"]:
            try:
                if self.path == "/cortes":
                    cortes.alternar(situacao["pasta"], int(dados["id"]))
                else:
                    abrir_davinci(situacao["pasta"])
            except Exception as e:
                situacao["erro"] = str(e)
            finally:
                trava.release()
        elif self.path == "/acao" and situacao["videos"] and \
                (dados.get("acao") in ("tudo", "video") or situacao["pasta"]):
            situacao["ocupado"] = "Começando..."
            threading.Thread(target=executar, args=(dados,), daemon=True).start()
        else:
            situacao["erro"] = "Selecione os vídeos e gere o vídeo primeiro."
            trava.release()
        self.responder(ver_estado())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Pagina)
    print(f"Interface em http://127.0.0.1:{PORTA} (feche esta janela para sair)")
    webbrowser.open(f"http://127.0.0.1:{PORTA}")
    servidor.serve_forever()
