"""Sem IA: mede o áudio para achar hesitações longas e comparar takes."""
import array, difflib, math, re, unicodedata
from functools import lru_cache
from utils.common import rodar, entrada_audio

Q = 0.02  # quadro de 20 ms


@lru_cache(maxsize=64)
def _medir(ffmpeg, video, audio=()):
    pcm = rodar([ffmpeg, "-v", "error", "-i", video, "-vn", *audio, "-ac", "1", "-ar", "16000",
                 "-f", "s16le", "-"])
    a = array.array("h", pcm[:len(pcm) // 2 * 2])
    vol, cruz = [], []
    for i in range(0, len(a) - 319, 320):
        q = a[i:i + 320]
        vol.append(math.sqrt(sum(x * x for x in q) / 320))
        cruz.append(sum((x < 0) != (y < 0) for x, y in zip(q, q[1:])) / 320)
    if not vol:
        return vol, cruz, 0
    ordem = sorted(vol)
    chao, voz = ordem[len(ordem) // 10], ordem[len(ordem) * 9 // 10]
    return vol, cruz, max(chao * 2.5, voz * 0.12)


def hesitacoes(cfg, video):
    """[(ini, fim)] para revisar: vogal arrastada ('ééé') seguida de pausa silenciosa."""
    vol, cruz, silencio = _medir(cfg["ffmpeg"], video, entrada_audio(cfg, video))
    n_som = round(cfg.get("hesitacao_min_seg", 0.6) / Q)
    n_pausa = round(cfg.get("pausa_min_seg", 0.35) / Q)

    def estavel(i):  # fala normal oscila a cada sílaba; uma vogal presa quase não muda
        v, c = vol[i:i + n_som], cruz[i:i + n_som]
        media = sum(v) / len(v)
        if min(v) <= silencio or sum(c) / len(c) > 0.2:
            return False
        desvio = math.sqrt(sum((x - media) ** 2 for x in v) / len(v))
        return desvio / media < 0.25 and max(c) - min(c) < 0.08

    achados, i = [], 0
    while i + n_som <= len(vol):
        if not estavel(i):
            i += 1
            continue
        j = i  # acompanha o som enquanto ele continua estável
        while j + 1 + n_som <= len(vol) and estavel(j + 1):
            j += 1
        fim = j + n_som
        while fim < len(vol) and vol[fim] > silencio:
            fim += 1
        pausa = fim
        while pausa < len(vol) and vol[pausa] <= silencio:
            pausa += 1
        # o som arrastado precisa ser quase tudo até a pausa
        if pausa - fim >= n_pausa and fim - (j + n_som) <= 10:
            achados.append((i * Q + 0.05, pausa * Q - 0.1))
        i = max(pausa, i + 1)
    return achados


def isolar(cortes, trechos):
    """Separa cada hesitação num clipe próprio, marcado para revisão. Nada é removido."""
    for ini, fim in trechos:
        novos = []
        for c in cortes:
            de, ate = max(ini, c["ini"]), min(fim, c["fim"])
            if ate - de < 0.2:
                novos.append(c)
                continue
            limites = sorted({c["ini"], de, ate, c["fim"]})
            partes = list(zip(limites, limites[1:]))
            for n, (x, y) in enumerate(partes):
                p = {**c, "ini": x, "fim": y,
                     "destaques": [d for d in c["destaques"] if x <= d[0] < y],
                     "revisar": [r for r in c.get("revisar", []) if x <= r[0] < y]}
                if x == de:
                    p["revisar"].append((x, "REVISAR: hesitação (apague se quiser)"))
                if n < len(partes) - 1:
                    p["cola"] = True  # o roteirista não pode separar os pedaços
                novos.append(p)
        cortes = novos
    return cortes


def palavras(texto):
    limpo = unicodedata.normalize("NFD", texto.lower())
    return re.findall(r"[a-z0-9]+", "".join(c for c in limpo if not unicodedata.combining(c)))


def parecidas(a, b):
    return difflib.SequenceMatcher(None, palavras(a), palavras(b), autojunk=False).ratio()


def takes_obvios(frases):
    """Acha frases quase iguais e próximas. Devolve grupos [[take1], [take2]]."""
    grupos, usadas = [], set()
    for i in range(len(frases)):
        for j in range(i + 1, min(i + 15, len(frases))):
            if i in usadas or j in usadas or len(palavras(frases[i]["texto"])) < 5 \
                    or parecidas(frases[i]["texto"], frases[j]["texto"]) < 0.6:
                continue
            a, b = [i], [j]
            while a[-1] + 1 < b[0] and b[-1] + 1 < len(frases) and \
                    parecidas(frases[a[-1] + 1]["texto"], frases[b[-1] + 1]["texto"]) >= 0.6:
                a.append(a[-1] + 1)
                b.append(b[-1] + 1)
            usadas.update(a + b)
            grupos.append([a, b])
    return grupos


def tropeco(cfg, take):
    """Quanto menor, mais fluido: pausas, hesitações e palavras repetidas por segundo."""
    parado, total, vicios = 0.0, 0.0, 0
    for f in take:
        vol, _, silencio = _medir(cfg["ffmpeg"], f["arquivo"], entrada_audio(cfg, f["arquivo"]))
        v = vol[int(f["inicio"] / Q):int(f["fim"] / Q)]
        parado += sum(x <= silencio for x in v) * Q
        parado += 2 * sum(max(0, min(b, f["fim"]) - max(a, f["inicio"]))
                          for a, b in hesitacoes(cfg, f["arquivo"]))
        total += f["fim"] - f["inicio"]
        p = palavras(f["texto"])
        vicios += sum(x == y for x, y in zip(p, p[1:])) + sum(x in ("ah", "hum", "ahn") for x in p)
    return (parado + 0.4 * vicios) / max(total, 0.1)


def escolher_take(cfg, bloco, takes):
    """Marca para cortar todos os takes menos o melhor."""
    grupos = [[bloco[n] for n in take] for take in takes]
    tamanhos = [sum(len(palavras(f["texto"])) for f in g) for g in grupos]
    # take interrompido no meio não concorre
    completos = [i for i, t in enumerate(tamanhos) if t >= 0.65 * max(tamanhos)]
    notas = {i: tropeco(cfg, grupos[i]) for i in completos}
    limite = min(notas.values()) + 0.03
    melhor = max(i for i in completos if notas[i] <= limite)  # empate: o mais recente
    escolhido = {"arquivo": grupos[melhor][0]["arquivo"], "ini": grupos[melhor][0]["inicio"],
                 "fim": grupos[melhor][-1]["fim"],
                 "texto": " ".join(f["texto"] for f in grupos[melhor])}
    for i, g in enumerate(grupos):
        for f in g:
            if i != melhor:  # a lista de cortes compara e troca pelos dois
                f.update(take=i, melhor=escolhido)
            if i == melhor:
                f.update(acao="manter" if f["acao"] == "cortar" else f["acao"],
                         motivo="melhor take")
            else:
                f.update(acao="cortar", motivo="take repetido, há um mais fluido")
