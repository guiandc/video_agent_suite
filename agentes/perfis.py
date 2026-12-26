"""Perfis de canal: cada um é uma pasta em perfis/ com perfil.json, fonte e elementos.
Tudo fica só no computador do dono (a pasta está no .gitignore)."""
import hashlib, json, re, shutil, unicodedata
from pathlib import Path
from .comum import rodar, perguntar_ia
from .projeto import escrever

AQUI = Path(__file__).resolve().parent.parent
PASTA = AQUI / "perfis"
PADRAO = "padrao"
POSICOES = [f"{v}_{h}" for v in ("cima", "meio", "baixo") for h in ("esquerda", "centro", "direita")]
CORES = {"white": "#ffffff", "black": "#000000", "yellow": "#ffff00", "red": "#ff0000",
         "green": "#008000", "blue": "#0000ff", "orange": "#ffa500", "cyan": "#00ffff"}
LIMITE_ARQUIVO = 15 * 1024 * 1024
TAMANHOS = {"pequeno": 200, "medio": 384, "grande": 640}
TAMANHO_TEXTO = 195
FRASE = {"embaixo": "texto_embaixo", "em_cima": "texto_em_cima", "esquerda": "texto_a_esquerda"}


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


def _descrever(nome, e):
    v, h = e["posicao"].split("_")
    quando = e["quando"] if e["quando"] == "sempre" else f"quando: {e['quando']}"
    return f"{nome}: {v}, {h}, {e['largura']} px de largura, {quando}."


def _carregar(p):
    """Lê o perfil. Os da v1.13 passam a ter a logo como elemento e um texto de orientações."""
    perfil = json.loads((p / "perfil.json").read_text(encoding="utf-8"))
    if "orientacoes" in perfil:
        return perfil
    logo = perfil.pop("logo", None)
    if logo and (p / "logo.png").is_file():
        arq = _livre(p)
        shutil.copy(p / "logo.png", p / arq)
        perfil["elementos"].append({"arquivo": arq, "nome": "Logo", "quando": "sempre", **logo})
    linhas = [perfil.pop("regras", "")]
    linhas += [_descrever(e["nome"], e) for e in perfil["elementos"]]
    frase = {v: k for k, v in FRASE.items()}.get(perfil.get("posicao_texto"))
    if frase:
        linhas.append(f"Frase: {frase.replace('_', ' ')}.")
    perfil["orientacoes"] = "\n".join(x for x in linhas if x)
    perfil["tamanho_texto"] = TAMANHO_TEXTO
    perfil["lido"] = _assinatura(perfil)  # os valores já são os que o dono tinha
    escrever(p / "perfil.json", perfil)
    (p / "logo.png").unlink(missing_ok=True)
    return perfil


def _livre(p):
    n = 1
    while (p / f"el_{n}.png").exists():
        n += 1
    return f"el_{n}.png"


def _assinatura(perfil):
    """Muda quando o texto ou a lista de elementos muda, e a leitura precisa ser refeita."""
    base = [perfil["orientacoes"], [[e["arquivo"], e["nome"]] for e in perfil["elementos"]]]
    return hashlib.sha1(json.dumps(base).encode()).hexdigest()


def ler(ident):
    p = pasta(ident)
    perfil = _carregar(p)
    return {**perfil, "id": p.name, "tem_fonte": (p / "fonte.ttf").is_file(),
            "atualizado": perfil.get("lido") == _assinatura(perfil)}


PALAVRAS = {**dict.fromkeys(("cima", "topo", "superior", "alto", "acima"), "cima"),
            **dict.fromkeys(("baixo", "embaixo", "abaixo", "inferior", "rodape"), "baixo"),
            **dict.fromkeys(("esquerda", "esquerdo"), "esquerda"),
            **dict.fromkeys(("direita", "direito"), "direita"),
            **dict.fromkeys(("meio", "centro", "central", "centralizado", "centralizada"), "centro")}
SEM_VALOR = {"", "vazio", "nenhum", "nenhuma", "null", "none"}
LIGACOES = {"canto", "lado", "parte", "no", "na", "em", "a", "o", "ao", "do", "da", "de", "e"}


def _posicao_lida(valor):
    """"Superior direito", "cima-direita" ou só "direita" -> uma das nove posições.
    Devolve "" se a IA não informou."""
    t = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode().lower()
    t = t.strip()
    if t in SEM_VALOR:
        return ""
    lidas, sobra = set(), False
    for palavra in re.findall(r"[a-z]+", t):
        if palavra in PALAVRAS:
            lidas.add(PALAVRAS[palavra])
        elif palavra not in LIGACOES:
            sobra = True
    v, h = lidas & {"cima", "baixo"}, lidas & {"esquerda", "direita"}
    if sobra or not lidas or len(v) > 1 or len(h) > 1:
        raise RuntimeError(f"A IA devolveu uma posição que não existe ({valor}). Tente de novo.")
    return f"{min(v, default='meio')}_{min(h, default='centro')}"


def _largura(valor):
    """pequeno, medio, grande, tela, "200" (px) ou "20%" -> pixels ou "tela"."""
    t = str(valor or "medio").strip().lower().replace("é", "e").replace(",", ".")
    if t in SEM_VALOR:
        t = "medio"
    if t.startswith("tela"):
        return "tela"
    if t in TAMANHOS:
        return TAMANHOS[t]
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(%|px)?", t)
    if not m:
        raise RuntimeError(f"A IA devolveu um tamanho que não entendi ({valor}). Tente de novo.")
    n = float(m[1]) * (19.2 if m[2] == "%" else 1)
    return int(min(1920, max(40, n)))


def interpretar(cfg, ident):
    """A IA lê as orientações uma vez; depois o código aplica sempre os mesmos valores."""
    p = pasta(ident)
    perfil = _carregar(p)
    if perfil.get("lido") == _assinatura(perfil) or not cfg.get("usar_ia", True):
        return
    elementos, frase = perfil["elementos"], ""
    sistema = (
        "Você lê as orientações do dono de um canal para montar thumbnails. Para cada elemento, "
        "diga o que o texto pede, sem inventar.\n"
        + "\n".join(f"{n}: {e['nome']}" for n, e in enumerate(elementos))
        + f"\nposicao: {', '.join(POSICOES)} ou vazio.\n"
        "tamanho: pequeno, medio, grande, tela (cobre tudo, como moldura), o número em pixels, a "
        "porcentagem da largura (ex.: 20%) ou vazio.\n"
        'quando: "sempre" (também se o texto não disser) ou a situação em que entra.\n'
        f"frase_posicao (onde vai o texto): {', '.join(FRASE)} ou vazio.\n"
        'Responda só com JSON: {"elementos": [{"n": 0, "posicao": "", "tamanho": "", '
        '"quando": "sempre"}], "frase_posicao": ""}')
    resposta = perguntar_ia(cfg, sistema, perfil["orientacoes"] or "(sem orientações)")
    try:
        dados = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
        lidos = {i["n"]: i for i in dados["elementos"]}
        novos = [lidos[n] for n in range(len(elementos))]
        frase = str(dados.get("frase_posicao") or "")
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        raise RuntimeError("A IA não entendeu todos os elementos. Tente de novo.") from None
    for e, novo in zip(elementos, novos):
        posicao = _posicao_lida(novo.get("posicao"))
        e.update(posicao=posicao or e["posicao"], largura=_largura(novo.get("tamanho")),
                 quando=str(novo.get("quando") or "sempre")[:200])
    perfil["posicao_texto"] = FRASE.get(frase, "")
    perfil["lido"] = _assinatura(perfil)
    escrever(p / "perfil.json", perfil)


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
    perfil = _carregar(p)
    perfil["nome"] = _nome(dados.get("nome", perfil["nome"]), p.name)
    for campo, limite in (("orientacoes", 3000), ("texto_fixo", 3000)):
        perfil[campo] = str(dados.get(campo, perfil[campo]))[:limite].strip()
    for campo in ("cor_texto", "cor_borda"):
        perfil[campo] = _cor(dados.get(campo), perfil[campo])
    for campo, minimo, maximo in (("espessura_borda", 0, 30), ("tamanho_texto", 40, 300)):
        perfil[campo] = _numero(dados.get(campo), minimo, maximo, perfil[campo])
    nomes = {e.get("arquivo"): e.get("nome") for e in dados.get("elementos", [])}
    for e in perfil["elementos"]:
        e["nome"] = " ".join(str(nomes.get(e["arquivo"]) or e["nome"]).split())[:40] or e["nome"]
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
    """tipo: fonte ou elemento."""
    if len(dados) > LIMITE_ARQUIVO:
        raise RuntimeError("Arquivo grande demais (máximo de 15 MB).")
    p = pasta(ident)
    if tipo == "fonte":
        if dados[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            raise RuntimeError("Use um arquivo de fonte TTF ou OTF.")
        (p / "fonte.ttf").write_bytes(dados)
    elif tipo == "elemento":
        perfil = _carregar(p)
        arq = _livre(p)
        _imagem(cfg, dados, p / arq)
        nome = " ".join(Path(nome).stem.split())[:40] or "Elemento"
        perfil["elementos"].append({"arquivo": arq, "nome": nome, "posicao": "meio_direita",
                                    "largura": TAMANHOS["medio"], "quando": "sempre"})
        escrever(p / "perfil.json", perfil)
    else:
        raise RuntimeError("Tipo de arquivo desconhecido.")


def remover_arquivo(ident, arquivo):
    p = pasta(ident)
    perfil = _carregar(p)
    validos = {"fonte.ttf"} | {e["arquivo"] for e in perfil["elementos"]}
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
