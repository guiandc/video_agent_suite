import json, subprocess, urllib.error, urllib.request
from fractions import Fraction


def rodar(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, **kw)
    if r.returncode != 0:
        completo = r.stderr.decode("utf-8", "replace")
        erro = completo if len(completo) < 3000 else completo[:2000] + "\n...\n" + completo[-1000:]
        raise RuntimeError(f"Falhou: {cmd[0]}\n{erro}")
    return r.stdout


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
            "taxa": int(a.get("sample_rate", 48000)) if a else 0}


def perguntar_ia(cfg, sistema, usuario):
    if cfg.get("pedido"):  # ajustes escritos na interface
        sistema += "\n\nPEDIDOS DO DONO DO CANAL (têm prioridade, mantenha o formato pedido):\n" \
                   + cfg["pedido"]
    corpo = json.dumps({"model": cfg["llm_modelo"], "temperature": 0.2, "messages": [
        {"role": "system", "content": sistema},
        {"role": "user", "content": usuario}]}).encode()
    req = urllib.request.Request(cfg["llm_url"], corpo, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            resposta = json.load(r)
    except urllib.error.HTTPError as e:
        motivo = e.read().decode("utf-8", "replace")[:2000]
        raise RuntimeError(f"O LM Studio recusou o pedido (HTTP {e.code}): {motivo}") from None
    if "choices" not in resposta:
        raise RuntimeError(f"O LM Studio respondeu sem texto: {resposta}")
    return resposta["choices"][0]["message"]["content"]
