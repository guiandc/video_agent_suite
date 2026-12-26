"""Perfis de canal: cada um é uma pasta em perfis/ com perfil.json, logo, fonte e elementos.
Tudo fica só no computador do dono (a pasta está no .gitignore)."""
import json, re, shutil, unicodedata
from pathlib import Path
from .comum import rodar
from .projeto import escrever

AQUI = Path(__file__).resolve().parent.parent
PASTA = AQUI / "perfis"
PADRAO = "padrao"
POSICOES = [f"{v}_{h}" for v in ("cima", "meio", "baixo") for h in ("esquerda", "centro", "direita")]
CORES = {"white": "#ffffff", "black": "#000000", "yellow": "#ffff00", "red": "#ff0000",
         "green": "#008000", "blue": "#0000ff", "orange": "#ffa500", "cyan": "#00ffff"}
LIMITE_ARQUIVO = 15 * 1024 * 1024


def _exemplo():
    return json.loads((AQUI / "estilo" / "estilo.exemplo.json").read_text(encoding="utf-8"))


def _novo(nome, estilo):
    return {"nome": nome, "regras": estilo["regras"],
            "cor_texto": _cor(estilo.get("cor_texto"), "#ffff00"),
            "cor_borda": _cor(estilo.get("cor_borda"), "#000000"),
            "espessura_borda": estilo.get("espessura_borda", 10),
            "contraste": estilo.get("contraste", 1.1), "saturacao": estilo.get("saturacao", 1.3),
            "layouts": estilo["layouts"], "posicao_texto": "",
            "logo": {"posicao": "cima_direita", "largura": 240}, "elementos": [], "texto_fixo": ""}


def _cor(valor, reserva):
    valor = CORES.get(str(valor).lower(), str(valor))
    return valor if re.fullmatch(r"#[0-9a-fA-F]{6}", valor) else reserva


def _posicao(x, y):
    """Aproxima as contas do estilo.json antigo para uma das nove posições."""
    h = "direita" if "W-w" in x and "/2" not in x else "centro" if "W-w" in x else "esquerda"
    v = "meio" if "H-h" in y and "/2" in y else "baixo" if "H-h" in y else "cima"
    return f"{v}_{h}"


def garantir():
    """Na primeira vez, o perfil Padrão é uma cópia do estilo que já era usado."""
    destino = PASTA / PADRAO
    if (destino / "perfil.json").is_file():
        return
    destino.mkdir(parents=True, exist_ok=True)
    antigo = AQUI / "estilo"
    estilo = _exemplo()
    meu = antigo / "estilo.json"
    if meu.is_file():
        estilo.update(json.loads(meu.read_text(encoding="utf-8")))
    perfil = _novo("Padrão", estilo)
    if (antigo / "canal.txt").is_file():
        perfil["texto_fixo"] = (antigo / "canal.txt").read_text(encoding="utf-8").strip()
    if (antigo / "elementos" / "logo.png").is_file():
        shutil.copy(antigo / "elementos" / "logo.png", destino / "logo.png")
    for e in estilo.get("elementos", []):
        origem = antigo / "elementos" / Path(e.get("arquivo", "")).name
        if origem.name == "logo.png" or not origem.is_file():
            continue
        arq = f"el_{len(perfil['elementos']) + 1}.png"
        shutil.copy(origem, destino / arq)
        perfil["elementos"].append({
            "arquivo": arq, "nome": origem.stem, "largura": e.get("largura", 250),
            "posicao": _posicao(str(e.get("x", "")), str(e.get("y", ""))),
            "quando": e.get("quando_usar", "sempre")})
    escrever(destino / "perfil.json", perfil)


def pasta(ident):
    """Pasta do perfil; um perfil excluído ou inválido cai no Padrão."""
    garantir()
    if re.fullmatch(r"[a-z0-9_-]+", ident or "") and (PASTA / ident / "perfil.json").is_file():
        return PASTA / ident
    return PASTA / PADRAO


def ler(ident):
    p = pasta(ident)
    perfil = json.loads((p / "perfil.json").read_text(encoding="utf-8"))
    return {**perfil, "id": p.name, "tem_logo": (p / "logo.png").is_file(),
            "tem_fonte": (p / "fonte.ttf").is_file()}


def listar():
    garantir()
    lista = [ler(p.parent.name) for p in PASTA.glob("*/perfil.json")]
    lista.sort(key=lambda p: (p["id"] != PADRAO, p["nome"].lower()))
    return [{"id": p["id"], "nome": p["nome"]} for p in lista]


def _nome(nome, menos=""):
    nome = " ".join(str(nome).split())[:40]
    if not nome:
        raise RuntimeError("Dê um nome ao perfil.")
    if any(p["nome"].lower() == nome.lower() and p["id"] != menos for p in listar()):
        raise RuntimeError("Já existe um perfil com esse nome.")
    return nome


def criar(nome, copiar_de=None):
    """Em branco (sem logo nem texto fixo) ou como cópia de outro. -> id"""
    nome = _nome(nome)
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", sem_acento).strip("-") or "perfil"
    ident, n = base, 1
    while (PASTA / ident).exists():
        n += 1
        ident = f"{base}-{n}"
    if copiar_de:
        shutil.copytree(pasta(copiar_de), PASTA / ident)
        perfil = json.loads((PASTA / ident / "perfil.json").read_text(encoding="utf-8"))
        perfil["nome"] = nome
    else:
        (PASTA / ident).mkdir(parents=True)
        perfil = _novo(nome, _exemplo())
    escrever(PASTA / ident / "perfil.json", perfil)
    return ident


def excluir(ident):
    p = pasta(ident)
    if p.name == PADRAO:
        raise RuntimeError("O perfil Padrão não pode ser excluído.")
    shutil.rmtree(p)


def _numero(valor, minimo, maximo, reserva):
    try:
        n = float(valor)
    except (TypeError, ValueError):
        return reserva
    n = min(maximo, max(minimo, n))
    return int(n) if n == int(n) else n


def salvar(ident, dados):
    """Só grava os campos conhecidos, dentro dos limites."""
    p = pasta(ident)
    perfil = json.loads((p / "perfil.json").read_text(encoding="utf-8"))
    perfil["nome"] = _nome(dados.get("nome", perfil["nome"]), p.name)
    for campo, limite in (("regras", 1000), ("texto_fixo", 3000)):
        perfil[campo] = str(dados.get(campo, perfil[campo]))[:limite].strip()
    for campo in ("cor_texto", "cor_borda"):
        perfil[campo] = _cor(dados.get(campo), perfil[campo])
    for campo, minimo, maximo in (("espessura_borda", 0, 30), ("contraste", 0.5, 2),
                                  ("saturacao", 0, 3)):
        perfil[campo] = _numero(dados.get(campo), minimo, maximo, perfil[campo])
    posicao = dados.get("posicao_texto", perfil["posicao_texto"])
    perfil["posicao_texto"] = posicao if posicao in perfil["layouts"] else ""

    def lugar(novo, antes):
        return {"posicao": novo.get("posicao") if novo.get("posicao") in POSICOES else antes["posicao"],
                "largura": _numero(novo.get("largura"), 40, 1920, antes["largura"])}

    perfil["logo"] = lugar(dados.get("logo") or {}, perfil["logo"])
    novos = {e.get("arquivo"): e for e in dados.get("elementos", [])}
    for e in perfil["elementos"]:
        novo = novos.get(e["arquivo"], {})
        e.update(lugar(novo, e), quando=str(novo.get("quando", e["quando"]))[:200].strip() or "sempre")
    escrever(p / "perfil.json", perfil)


def _imagem(cfg, dados, destino):
    """Qualquer PNG ou JPG vira PNG, para as camadas terem sempre o mesmo formato."""
    if not (dados.startswith(b"\x89PNG") or dados.startswith(b"\xff\xd8")):
        raise RuntimeError("Use uma imagem PNG ou JPG.")
    origem = destino.with_name("envio.tmp")
    parcial = destino.with_name("parcial.png")
    origem.write_bytes(dados)
    try:
        rodar([cfg["ffmpeg"], "-y", "-i", origem, "-vf", "format=rgba", "-frames:v", "1", parcial])
        parcial.replace(destino)
    finally:
        origem.unlink(missing_ok=True)
        parcial.unlink(missing_ok=True)


def enviar_arquivo(cfg, ident, tipo, nome, dados):
    """tipo: logo, fonte ou elemento."""
    if len(dados) > LIMITE_ARQUIVO:
        raise RuntimeError("Arquivo grande demais (máximo de 15 MB).")
    p = pasta(ident)
    if tipo == "logo":
        _imagem(cfg, dados, p / "logo.png")
    elif tipo == "fonte":
        if dados[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            raise RuntimeError("Use um arquivo de fonte TTF ou OTF.")
        (p / "fonte.ttf").write_bytes(dados)
    elif tipo == "elemento":
        perfil = json.loads((p / "perfil.json").read_text(encoding="utf-8"))
        n = 1
        while (p / f"el_{n}.png").exists():
            n += 1
        _imagem(cfg, dados, p / f"el_{n}.png")
        perfil["elementos"].append({"arquivo": f"el_{n}.png", "nome": Path(nome).stem[:40],
                                    "posicao": "meio_direita", "largura": 300, "quando": "sempre"})
        escrever(p / "perfil.json", perfil)
    else:
        raise RuntimeError("Tipo de arquivo desconhecido.")


def remover_arquivo(ident, arquivo):
    p = pasta(ident)
    perfil = json.loads((p / "perfil.json").read_text(encoding="utf-8"))
    validos = {"logo.png", "fonte.ttf"} | {e["arquivo"] for e in perfil["elementos"]}
    if arquivo not in validos:
        raise RuntimeError("Arquivo desconhecido.")
    perfil["elementos"] = [e for e in perfil["elementos"] if e["arquivo"] != arquivo]
    escrever(p / "perfil.json", perfil)
    (p / arquivo).unlink(missing_ok=True)


def ultimo():
    """Perfil escolhido na página inicial da última vez."""
    arq = PASTA / "ultimo.txt"
    return pasta(arq.read_text(encoding="utf-8").strip() if arq.is_file() else PADRAO).name


def escolher(ident):
    nome = pasta(ident).name
    (PASTA / "ultimo.txt").write_text(nome, encoding="utf-8")
    return nome
