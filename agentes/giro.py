"""Conserta vídeo de celular gravado deitado e marcado como "em pé".

Só os 36 bytes da marcação de orientação mudam, no próprio arquivo: imagem e som não são
tocados. A marcação antiga fica guardada no projeto, para desfazer."""
import os, struct
from pathlib import Path

UM, W = 0x10000, 0x40000000


def caixas(f, ini, fim):
    """(tipo, início do conteúdo, fim) das caixas de um MP4/MOV entre dois pontos."""
    while ini + 8 <= fim:
        f.seek(ini)
        tam, tipo = struct.unpack(">I4s", f.read(8))
        cabeca = 8
        if tam == 1:
            tam, cabeca = struct.unpack(">Q", f.read(8))[0], 16
        elif tam == 0:
            tam = fim - ini
        if tam < cabeca:
            return
        yield tipo, ini + cabeca, ini + tam
        ini += tam


def ler(arq):
    """(posição, 36 bytes, largura, altura) da orientação da trilha de vídeo, ou None."""
    with open(arq, "rb") as f:
        for tipo, a, b in caixas(f, 0, os.path.getsize(arq)):
            if tipo != b"moov":
                continue
            for tipo2, c, d in caixas(f, a, b):
                if tipo2 != b"trak":
                    continue
                for tipo3, e, _ in caixas(f, c, d):
                    if tipo3 != b"tkhd":
                        continue
                    f.seek(e)
                    pos = e + (52 if f.read(1) == b"\x01" else 40)
                    f.seek(pos)
                    matriz, medidas = f.read(36), f.read(8)
                    largura, altura = (x >> 16 for x in struct.unpack(">II", medidas))
                    if largura and altura:  # trilha de áudio tem 0x0
                        return pos, matriz, largura, altura
    return None


def gravar(arq, pos, matriz):
    antes = os.stat(arq)
    with open(arq, "r+b") as f:
        f.seek(pos)
        f.write(matriz)
    os.utime(arq, ns=(antes.st_atime_ns, antes.st_mtime_ns))  # a ordem dos vídeos usa a data


def montar(a, x=0, y=0):
    return struct.pack(">9i", a, 0, 0, 0, a, 0, x << 16, y << 16, W)


def em_pe(info):
    """Imagem deitada (mais larga que alta) exibida em pé."""
    if not info:
        return False
    _, matriz, largura, altura = info
    a, b, _, c, d = struct.unpack(">9i", matriz)[:5]
    return largura > altura and a == 0 and d == 0 and b != 0 and c != 0


def de_cabeca_para_baixo(info):
    """A matriz que vira o vídeo 180° a partir da orientação atual (deitado)."""
    _, matriz, largura, altura = info
    return montar(UM) if struct.unpack(">i", matriz[:4])[0] < 0 else montar(-UM, largura, altura)


DEITADO = montar(UM)
