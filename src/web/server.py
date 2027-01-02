"""Interface no navegador: liga o site e responde à tela. Uso: interface.bat"""
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from core import profiles
from functions import pipeline
from utils import logger, migration
from web import routes, views


PORTA = 8765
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

    def local(self):  # só aceita o próprio computador
        return self.headers.get("Host") in (f"127.0.0.1:{PORTA}", f"localhost:{PORTA}")

    def do_GET(self):
        routes.get(self)

    def do_POST(self):
        routes.post(self)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    migration.mover()  # antes de tudo: os logs já são gravados em user/
    logger.instalar()
    pipeline.carregar_config()  # cria user/config.json na primeira vez
    profiles.garantir()  # uma vez só, antes de a tela pedir o estado em paralelo
    print(f"Video Agent Suite v{views.VERSAO}")
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Pagina)
    print(f"Interface em http://127.0.0.1:{PORTA} (feche esta janela para sair)")
    webbrowser.open(f"http://127.0.0.1:{PORTA}")
    servidor.serve_forever()
