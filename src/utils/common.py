import http.client, json, socket, subprocess
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from utils import progress

RAIZ = Path(__file__).resolve().parents[2]
USUARIO = RAIZ / "user"  # tudo o que é do dono: configuração, perfis, músicas, cache e logs


def rodar(cmd, **kw):
    progress.verificar()
    with subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, **kw) as r:
        try:
            with progress.interrompivel(r.kill):
                saida, erros = r.communicate()
        except BaseException:
            r.kill()
            raise
    if r.returncode != 0:
        completo = erros.decode("utf-8", "replace")
        erro = completo if len(completo) < 3000 else completo[:2000] + "\n...\n" + completo[-1000:]
        raise RuntimeError(f"Falhou: {cmd[0]}\n{erro}")
    return saida


@lru_cache(maxsize=512)
def contar_faixas(ffprobe, arq):
    d = json.loads(rodar([ffprobe, "-v", "error", "-select_streams", "a",
                          "-show_entries", "stream=index", "-of", "json", arq]))
    return len(d.get("streams", []))


def ouvidas(cfg, video):
    """Faixas de áudio (a partir de 0) que o programa ouve neste arquivo."""
    n = contar_faixas(cfg.get("ffprobe", "ffprobe"), str(video))
    if n <= 1:  # celular e afins: só há uma, qualquer que seja o perfil
        return list(range(n))
    return [i for i in cfg.get("ouvir", [0]) if i < n] or [0]


def entrada_audio(cfg, video):
    """Argumentos do FFmpeg, depois do -i, que entregam só o que deve ser ouvido."""
    faixas = ouvidas(cfg, video)
    if len(faixas) < 2:
        return tuple(x for i in faixas for x in ("-map", f"0:a:{i}"))
    entradas = "".join(f"[0:a:{i}]" for i in faixas)
    return ("-filter_complex", f"{entradas}amix=inputs={len(faixas)}:normalize=0[ouvir]",
            "-map", "[ouvir]")


def info_video(cfg, arq):
    d = json.loads(rodar([cfg["ffprobe"], "-v", "error", "-show_streams",
                          "-show_format", "-of", "json", arq]))
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    fps = Fraction(v["avg_frame_rate"])
    for padrao in (Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001),
                   Fraction(30), Fraction(50), Fraction(60000, 1001), Fraction(60),
                   Fraction(120)):
        if abs(float(fps) - float(padrao)) < 0.01:
            fps = padrao
    # câmeras gravam um timecode inicial; o Resolve precisa dele para achar o trecho certo
    tc = None
    for s in d["streams"] + [d["format"]]:
        tc = tc or s.get("tags", {}).get("timecode")
    inicio_tc = 0
    if tc:
        h, m, s, f = map(int, tc.replace(";", ":").split(":"))
        base = round(float(fps))
        inicio_tc = (h * 3600 + m * 60 + s) * base + f
        if ";" in tc:  # drop-frame
            minutos = h * 60 + m
            inicio_tc -= round(base / 15) * (minutos - minutos // 10)
    return {"fps": fps, "largura": v["width"], "altura": v["height"],
            "duracao": float(d["format"]["duration"]), "tc": inicio_tc,
            "canais": a.get("channels", 2) if a else 0,
            "faixas": sum(s["codec_type"] == "audio" for s in d["streams"]),
            "taxa": int(a.get("sample_rate", 48000)) if a else 0}


def enviar(url, corpo):
    """POST que o Cancelar consegue interromper, fechando a conexão. -> (status, texto)"""
    u = urlsplit(url)
    tipo = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    conexao = tipo(u.netloc, timeout=900)
    try:
        conexao.connect()
        linha = conexao.sock

        def desligar():
            try:
                linha.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        with progress.interrompivel(desligar):
            conexao.request("POST", u.path + (f"?{u.query}" if u.query else ""), corpo,
                            {"Content-Type": "application/json"})
            r = conexao.getresponse()
            return r.status, r.read().decode("utf-8", "replace")
    except OSError as e:
        raise RuntimeError(f"Não consegui falar com o LM Studio: {e}") from None
    finally:
        conexao.close()


def perguntar_ia(cfg, sistema, usuario):
    if cfg.get("pedido"):  # ajustes escritos na interface
        sistema += "\n\nPEDIDOS DO DONO DO CANAL (têm prioridade, mantenha o formato pedido):\n" \
                   + cfg["pedido"]
    corpo = json.dumps({"model": cfg["llm_modelo"], "temperature": 0.2, "messages": [
        {"role": "system", "content": sistema},
        {"role": "user", "content": usuario}]}).encode()
    status, texto = enviar(cfg["llm_url"], corpo)
    if status >= 400:
        raise RuntimeError(f"O LM Studio recusou o pedido (HTTP {status}): {texto[:2000]}")
    resposta = json.loads(texto)
    if "choices" not in resposta:
        raise RuntimeError(f"O LM Studio respondeu sem texto: {resposta}")
    return resposta["choices"][0]["message"]["content"]
