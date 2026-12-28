"""Progresso e cancelamento da tarefa em andamento. Sem tarefa iniciada, tudo aqui é inerte."""
import threading, time
from contextlib import contextmanager


class Cancelado(BaseException):
    """BaseException para os "except Exception" (falha da IA, por exemplo) não engolirem."""


class Tarefa:
    def __init__(self):
        self.cancelada, self.parar, self.trava = False, None, threading.Lock()
        self.inicio, self.fase, self.videos, self.atual = time.time(), "", [], 0


atual = None              # a tarefa que a tela acompanha
_minha = threading.local()  # só a thread da tarefa pode ser interrompida, não as da tela


def iniciar():
    """Chamada antes de abrir a thread, para um Cancelar imediato não se perder."""
    global atual
    atual = Tarefa()
    return atual


def assumir():
    _minha.tarefa = atual


def encerrar():
    global atual
    _minha.tarefa = atual = None


def cancelar():
    tarefa = atual
    if not tarefa:
        return
    with tarefa.trava:
        tarefa.cancelada = True
        if tarefa.parar:
            tarefa.parar()


def verificar():
    tarefa = getattr(_minha, "tarefa", None)
    if tarefa and tarefa.cancelada:
        raise Cancelado()


@contextmanager
def interrompivel(parar):
    """Enquanto o bloco roda, Cancelar chama parar()."""
    tarefa = getattr(_minha, "tarefa", None)
    if tarefa:
        with tarefa.trava:
            tarefa.parar = parar
    try:
        verificar()
        yield
    finally:
        if tarefa:
            with tarefa.trava:
                tarefa.parar = None
        verificar()  # o que foi interrompido vira cancelamento, não erro


def passo(fase="", videos=None, indice=0):
    """O que a tela mostra. Com videos, indice diz qual deles está em andamento."""
    verificar()
    tarefa = getattr(_minha, "tarefa", None)
    if tarefa:
        tarefa.fase = fase
        tarefa.videos = [str(v).replace("\\", "/").split("/")[-1] for v in videos or []]
        tarefa.atual = indice


def ver():
    tarefa = atual
    if not tarefa:
        return None
    return {"fase": tarefa.fase, "videos": tarefa.videos, "atual": tarefa.atual,
            "segundos": time.time() - tarefa.inicio, "cancelando": tarefa.cancelada}
