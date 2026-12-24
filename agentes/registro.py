"""Guarda em logs/ tudo o que o programa escreve na janela preta, com o horário."""
import sys, threading, time
from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "logs"
trava = threading.Lock()


def arquivo():
    return PASTA / time.strftime("%Y-%m-%d.log")


class Copia:
    """Repassa para a janela e grava no arquivo do dia."""
    def __init__(self, original):
        self.original, self.inicio = original, True

    def write(self, texto):
        if self.original:
            self.original.write(texto)
        with trava:
            PASTA.mkdir(exist_ok=True)
            with arquivo().open("a", encoding="utf-8", errors="replace") as f:
                for parte in texto.splitlines(True):
                    if self.inicio:
                        f.write(time.strftime("%H:%M:%S  "))
                    f.write(parte)
                    self.inicio = parte.endswith("\n")
        return len(texto)

    def flush(self):
        if self.original:
            self.original.flush()


def instalar():
    sys.stdout, sys.stderr = Copia(sys.stdout), Copia(sys.stderr)


def ler(linhas=500):
    if not arquivo().exists():
        return "Nada registrado hoje."
    return "\n".join(arquivo().read_text(encoding="utf-8", errors="replace").splitlines()[-linhas:])
