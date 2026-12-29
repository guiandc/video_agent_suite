"""Janelas do sistema: escolher arquivos e abrir pasta, DaVinci e GIMP."""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from core import studio, paths
from functions import pipeline, davinci, music
from web.state import situacao


def escolher_videos():
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilenames(title='Selecione os vídeos',"
              "filetypes=[('Vídeos','*.mp4 *.mov *.mkv *.m4v *.avi *.mts')]);"
              "sys.stdout.buffer.write('\\n'.join(a).encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo], capture_output=True).stdout.decode("utf-8")
    return [str(Path(v).resolve()) for v in saida.splitlines() if v]


def escolher_final(inicial=""):
    codigo = ("import sys,tkinter as tk;from tkinter import filedialog as f;r=tk.Tk();"
              "r.withdraw();r.attributes('-topmost',True);"
              "a=f.askopenfilename(title='Selecione o vídeo final exportado',initialdir=sys.argv[1] or None,"
              "filetypes=[('Vídeos','*.mp4 *.mov *.mkv *.m4v')]);"
              "sys.stdout.buffer.write(str(a or '').encode('utf-8'))")
    saida = subprocess.run([sys.executable, "-c", codigo, str(inicial)],
                           capture_output=True).stdout.decode("utf-8")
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


def abrir_gimp(pasta):
    item = (studio.carregar(pasta) or {}).get("itens", {}).get("thumbnail") or {}
    ora = paths.ora(pasta, Path(item.get("arquivo", "x")).stem)
    destino = paths.saida(pasta, True) / f"{pasta.name}_{ora.stem}.ora"
    xcf = destino.with_suffix(".xcf")  # o que o dono salvou no GIMP vale mais que o gerado
    if not xcf.exists() and not destino.exists():
        if not ora.exists():
            raise RuntimeError("Gere a thumbnail de novo (⟳) para criar o arquivo do GIMP.")
        shutil.copyfile(ora, destino)
    exe = pipeline.carregar_config().get("gimp_exe") or procurar_gimp()
    if not exe or not Path(exe).is_file():
        raise RuntimeError('Não achei o GIMP. Instale-o ou informe "gimp_exe" no config.json.')
    subprocess.Popen([str(exe), str(xcf if xcf.exists() else destino)])


def procurar_gimp():
    pastas = [os.environ.get("ProgramFiles"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")]
    achados = [p for base in pastas if base for p in Path(base).glob("GIMP*/bin/gimp-[0-9]*.exe")
               if "console" not in p.name]
    return max(achados, default=None)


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
