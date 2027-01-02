"""Segunda etapa: tudo que depende do vídeo final exportado do DaVinci."""
import json, re
from functions import transcriber
from utils.common import info_video, perguntar_ia
from functions.chapters import hora

CAPITULOS = ("Você cria os capítulos de um vídeo do YouTube. Recebe a transcrição em blocos "
             "numerados, com o horário. Escolha os blocos onde o assunto muda (de 3 a 10), "
             "começando pelo bloco 0, e dê a cada um um título curto em português. Não invente "
             'assuntos. Responda só com JSON: [{"bloco": 0, "titulo": "..."}]')


def transcrever(cfg, video, cache):
    """-> (falas, duração). Reaproveita a transcrição se o arquivo não mudou."""
    info = info_video(cfg, video)
    if not info["canais"]:
        raise RuntimeError("O vídeo final não tem áudio.")
    cache.mkdir(parents=True, exist_ok=True)
    return transcriber.transcrever(cfg, video, cache), info["duracao"]


def blocos(falas, duracao):
    """Junta as falas em até ~120 blocos, para um vídeo longo caber no modelo."""
    passo, res = max(10, duracao / 120), []
    for f in falas:
        if res and f["inicio"] - res[-1][0] < passo:
            res[-1][1] += " " + f["texto"]
        else:
            res.append([f["inicio"], f["texto"]])
    return res


def capitulos(cfg, falas, duracao):
    """[[segundos, título]]. O horário vem sempre da transcrição, nunca da IA. O YouTube exige
    começar em 00:00, ter ao menos 3 e 10 s entre um e outro."""
    lista = blocos(falas, duracao)
    if duracao < 30 or len(lista) < 3 or not cfg.get("usar_ia"):
        return []
    texto = "\n".join(f"{n}. [{hora(t)}] {fala[:90]}" for n, (t, fala) in enumerate(lista))
    resposta = perguntar_ia(cfg, CAPITULOS, texto)
    try:
        itens = json.loads(re.search(r"\[.*\]", resposta, re.S).group(0))
        itens = sorted((i["bloco"], str(i["titulo"]).strip()) for i in itens
                       if isinstance(i["bloco"], int) and 0 <= i["bloco"] < len(lista))
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        itens = []
    res = []
    for bloco, titulo in itens:
        t = 0 if not res else lista[bloco][0]
        if titulo and (not res or t - res[-1][0] >= 10) and duracao - t >= 10:
            res.append([t, titulo])
    if len(res) < 3:
        raise RuntimeError("A IA não montou os capítulos (o YouTube exige ao menos 3). "
                           "Clique em ⟳ na Descrição para tentar de novo.")
    return res


def com_capitulos(texto, lista):
    if not texto or not lista:
        return texto
    return texto + "\n\n" + "\n".join(f"{hora(t)} {titulo}" for t, titulo in lista)
