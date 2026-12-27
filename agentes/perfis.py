"""Perfis de canal: cada um é uma pasta em perfis/ com perfil.json, fonte e elementos.
Tudo fica só no computador do dono (a pasta está no .gitignore)."""
import hashlib, json, re, shutil, unicodedata, uuid
from pathlib import Path
from .comum import rodar, perguntar_ia
from .musica import EXTENSOES, MOMENTOS, VOLUME, na_pasta
from .projeto import escrever

AQUI = Path(__file__).resolve().parent.parent
PASTA = AQUI / "perfis"
PADRAO = "padrao"
POSICOES = [f"{v}_{h}" for v in ("cima", "meio", "baixo") for h in ("esquerda", "centro", "direita")]
CORES = {"white": "#ffffff", "black": "#000000", "yellow": "#ffff00", "red": "#ff0000",
         "green": "#008000", "blue": "#0000ff", "orange": "#ffa500", "cyan": "#00ffff"}
LIMITE_ARQUIVO = 15 * 1024 * 1024
LIMITE_MUSICA = 100 * 1024 * 1024
SOM = {"usar": True, "momento": "auto", "repetir": True}
TAMANHOS = {"pequeno": 200, "medio": 384, "grande": 640}
TAMANHO_TEXTO = 195
FORMATO = 2  # cada elemento (imagem ou texto) com as próprias regras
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


def _descrever(e):
    """Valores já definidos viram o texto inicial das regras do elemento."""
    cheio = e.get("largura") == "tela"
    onde = "tela toda" if cheio else f"{e['posicao'].replace('_', ' ')}, {e['largura']} px"
    return f"{e.get('quando', 'sempre')}, {onde}" if e.get("quando", "sempre") == "sempre" \
        else f"Quando: {e['quando']}. {onde}"


def _assinatura(e):
    """Muda quando as regras mudam, e só aquele elemento é lido de novo."""
    return hashlib.sha1(e["regras"].encode()).hexdigest()


def _texto(ident, nome, **valores):
    return {"id": ident, "tipo": "texto", "nome": nome, "arquivo": "", "origem": "", "regras": "",
            "posicao": "", "quando": "sempre", "fixo": "", "cor": "#ffff00", "borda": "#000000",
            "espessura": 10, "tamanho": TAMANHO_TEXTO, **valores}


def _carregar(p):
    """Lê o perfil. Os das versões anteriores passam a ter as regras em cada elemento."""
    perfil = json.loads((p / "perfil.json").read_text(encoding="utf-8"))
    if perfil.get("formato") == FORMATO:
        return perfil
    elementos = perfil.get("elementos", [])
    logo = perfil.pop("logo", None)
    if logo and (p / "logo.png").is_file():
        arq = _livre(p)
        shutil.copy(p / "logo.png", p / arq)
        elementos.append({"arquivo": arq, "nome": "Logo", "quando": "sempre", **logo})
    gerais = perfil.pop("orientacoes", None)
    regras = perfil.pop("regras", "")
    lido = perfil.pop("lido", None)
    pendente = False  # orientações escritas que a IA nunca chegou a aplicar
    if gerais is not None:
        base = [gerais, [[e["arquivo"], e["nome"]] for e in elementos]]
        pendente = lido != hashlib.sha1(json.dumps(base).encode()).hexdigest()
        perfil["orientacoes_antigas"] = gerais  # nada do que o dono escreveu se perde
    linhas = (gerais or "").splitlines()
    cita = lambda linha, e: e["nome"].lower() in linha.lower()
    for e in elementos:
        suas = " ".join(x for x in linhas if cita(x, e)).strip()
        e.update(id=Path(e["arquivo"]).stem, tipo="imagem", origem="")
        e["regras"] = suas if pendente and suas else _descrever(e)
        e["lido"] = "" if pendente and suas else _assinatura(e)
    if gerais is not None:
        regras = "\n".join(x for x in linhas if not any(cita(x, e) for e in elementos)).strip()
    frase = {"texto_embaixo": "baixo_centro", "texto_em_cima": "cima_esquerda",
             "texto_a_esquerda": "meio_esquerda"}.get(perfil.pop("posicao_texto", ""), "")
    texto = _texto("txt_1", "Frase", regras=regras, posicao=frase,
                   cor=perfil.pop("cor_texto", "#ffff00"), borda=perfil.pop("cor_borda", "#000000"),
                   espessura=perfil.pop("espessura_borda", 10),
                   tamanho=perfil.pop("tamanho_texto", TAMANHO_TEXTO))
    texto["lido"] = "" if pendente and regras else _assinatura(texto)
    if (p / "fonte.ttf").is_file():
        shutil.copy(p / "fonte.ttf", p / "fonte_txt_1.ttf")
        texto["arquivo"] = "fonte_txt_1.ttf"
    perfil.update(elementos=[texto] + elementos, formato=FORMATO)
    escrever(p / "perfil.json", perfil)
    (p / "logo.png").unlink(missing_ok=True)
    (p / "fonte.ttf").unlink(missing_ok=True)
    return perfil


def _livre(p, modelo="el_{}.png"):
    n = 1
    while (p / modelo.format(n)).exists():
        n += 1
    return modelo.format(n)


def ler(ident):
    p = pasta(ident)
    return {**_carregar(p), "id": p.name}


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
    if t in SEM_VALOR or "tela" in re.findall(r"[a-z]+", t):  # "tela inteira" é tamanho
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
    t = re.sub(r"\s*pixels?$", "px", t)
    if t.startswith("tela"):
        return "tela"
    if t in TAMANHOS:
        return TAMANHOS[t]
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(%|px)?", t)
    if not m:
        raise RuntimeError(f"A IA devolveu um tamanho que não entendi ({valor}). Tente de novo.")
    n = float(m[1]) * (19.2 if m[2] == "%" else 1)
    return int(min(1920, max(40, n)))


def _ler_elemento(cfg, e):
    texto = e["tipo"] == "texto"
    sistema = (
        "Você lê a regra que o dono de um canal escreveu para um elemento de thumbnail "
        f"({'um texto' if texto else 'uma imagem'} chamado {e['nome']}). Diga só o que a regra "
        "pede, sem inventar.\n"
        f"posicao: {', '.join(POSICOES)} ou vazio.\n"
        'quando: "sempre" (também se a regra não disser) ou a situação em que entra.\n'
        + ("fixo: se a regra manda escrever exatamente um texto entre aspas, esse texto; "
           'senão vazio.\nResponda só com JSON: {"posicao": "", "quando": "sempre", "fixo": ""}'
           if texto else
           "tamanho: pequeno, medio, grande, tela (cobre tudo, como moldura), o número em pixels, "
           "a porcentagem da largura (ex.: 20%) ou vazio.\n"
           'Responda só com JSON: {"posicao": "", "tamanho": "", "quando": "sempre"}'))
    resposta = perguntar_ia(cfg, sistema, e["regras"])
    try:
        novo = json.loads(re.search(r"\{.*\}", resposta, re.S).group(0))
        posicao, quando = novo.get("posicao"), novo.get("quando")
    except (AttributeError, json.JSONDecodeError):
        raise RuntimeError("A IA não entendeu as regras. Tente de novo.") from None
    valores = {"posicao": _posicao_lida(posicao) or e["posicao"],
               "quando": str(quando or "sempre")[:200]}
    if texto:
        fixo = str(novo.get("fixo") or "").strip()
        aspas = re.findall(r'["“](.+?)["”]', e["regras"])
        valores["fixo"] = fixo if fixo.lower() in [a.strip().lower() for a in aspas] else ""
    else:
        cheio = "tela" in str(posicao or "").lower()
        valores["largura"] = "tela" if cheio else _largura(novo.get("tamanho"))
    return valores


def _ler_pendentes(cfg, perfil, gravar=lambda: None):
    """Lê os elementos cujas regras mudaram. O erro fica anotado no elemento."""
    if not cfg.get("usar_ia", True):
        return
    falhas = []
    for e in perfil["elementos"]:
        if e.get("lido") == _assinatura(e):
            continue
        try:
            if e["regras"]:
                e.update(_ler_elemento(cfg, e))
            else:
                e.update(quando="sempre", **({"fixo": ""} if e["tipo"] == "texto" else {}))
            e.update(lido=_assinatura(e), erro="")
        except RuntimeError as erro:
            e["erro"] = str(erro)
            falhas.append(f"{e['nome']}: {erro}")
        gravar()
    if falhas:
        raise RuntimeError("\n".join(falhas))


def interpretar(cfg, ident):
    """A IA lê as regras de cada elemento uma vez; depois o código aplica os mesmos valores.
    O erro fica anotado no elemento, para a tela mostrar no lugar certo."""
    p = pasta(ident)
    perfil = _carregar(p)
    _ler_pendentes(cfg, perfil, lambda: escrever(p / "perfil.json", perfil))


def rascunho(cfg, ident, dados):
    """O perfil como está no formulário, com as regras lidas, sem gravar. -> (perfil, pasta)"""
    p = pasta(ident)
    perfil = _carregar(p)
    _aplicar(perfil, dados)
    _ler_pendentes(cfg, perfil)
    return perfil, p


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
    p = pasta(ident)
    perfil = _carregar(p)
    perfil["nome"] = _nome(dados.get("nome", perfil["nome"]), p.name)
    _aplicar(perfil, dados)
    escrever(p / "perfil.json", perfil)


def _aplicar(perfil, dados):
    """Só os campos conhecidos, dentro dos limites."""
    perfil["texto_fixo"] = str(dados.get("texto_fixo", perfil["texto_fixo"]))[:3000].strip()
    novos = {e.get("id"): e for e in dados.get("elementos", [])}
    for e in perfil["elementos"]:
        novo = novos.get(e["id"], {})
        e["nome"] = " ".join(str(novo.get("nome") or e["nome"]).split())[:40] or e["nome"]
        e["regras"] = str(novo.get("regras", e["regras"]))[:1000].strip()
        if e["tipo"] == "texto":
            for campo in ("cor", "borda"):
                e[campo] = _cor(novo.get(campo), e[campo])
            for campo, minimo, maximo in (("espessura", 0, 30), ("tamanho", 40, 300)):
                e[campo] = _numero(novo.get(campo), minimo, maximo, e[campo])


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


def _elemento(perfil, ident):
    for e in perfil["elementos"]:
        if e["id"] == ident:
            return e
    raise RuntimeError("Elemento desconhecido.")


def novo_texto(ident):
    p = pasta(ident)
    perfil = _carregar(p)
    ids, n = {e["id"] for e in perfil["elementos"]}, 1
    while f"txt_{n}" in ids:
        n += 1
    e = _texto(f"txt_{n}", f"Texto {n}", posicao="cima_centro")
    e["lido"] = _assinatura(e)
    perfil["elementos"].append(e)
    escrever(p / "perfil.json", perfil)


def usar_arquivo(cfg, ident, elemento, caminho):
    """Copia o arquivo para o perfil. Sem elemento, cria uma imagem nova.
    O caminho original é guardado só para o dono saber qual arquivo é."""
    p = pasta(ident)
    perfil = _carregar(p)
    origem = Path(caminho)
    if not origem.is_file():
        raise RuntimeError("Não achei esse arquivo.")
    if origem.stat().st_size > LIMITE_ARQUIVO:
        raise RuntimeError("Arquivo grande demais (máximo de 15 MB).")
    dados = origem.read_bytes()
    e = _elemento(perfil, elemento) if elemento else None
    if e and e["tipo"] == "texto":
        if dados[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
            raise RuntimeError("Use um arquivo de fonte TTF ou OTF.")
        e["arquivo"] = f"fonte_{e['id']}.ttf"
        (p / e["arquivo"]).write_bytes(dados)
    else:
        arq = e["arquivo"] if e else _livre(p)
        _imagem(cfg, dados, p / arq)
        if not e:
            e = {"id": Path(arq).stem, "tipo": "imagem", "arquivo": arq, "regras": "",
                 "nome": " ".join(origem.stem.split())[:40] or "Imagem",
                 "posicao": "meio_direita", "largura": TAMANHOS["medio"], "quando": "sempre"}
            e["lido"] = _assinatura(e)
            perfil["elementos"].append(e)
    e["origem"] = str(origem)
    escrever(p / "perfil.json", perfil)


def fonte_padrao(ident, elemento):
    p = pasta(ident)
    perfil = _carregar(p)
    e = _elemento(perfil, elemento)
    if e["tipo"] == "texto" and e["arquivo"]:
        (p / e["arquivo"]).unlink(missing_ok=True)
        e.update(arquivo="", origem="")
        escrever(p / "perfil.json", perfil)


def remover(ident, elemento):
    p = pasta(ident)
    perfil = _carregar(p)
    e = _elemento(perfil, elemento)
    perfil["elementos"].remove(e)
    escrever(p / "perfil.json", perfil)
    if e["arquivo"]:
        (p / e["arquivo"]).unlink(missing_ok=True)


def imagem_de(ident, elemento):
    p = pasta(ident)
    e = _elemento(_carregar(p), elemento)
    if e["tipo"] != "imagem":
        raise RuntimeError("Esse elemento não é uma imagem.")
    return p / e["arquivo"]


def biblioteca(ident, pasta_musicas):
    """Músicas que o dono pode usar: as adicionadas ao perfil e as da pasta musicas/."""
    p = pasta(ident)
    sons = _carregar(p).get("sons", {})
    nomes = sons.get("nomes", {})
    lista = [{"id": m["id"], "arquivo": p / m["arquivo"], "origem": m["origem"], "propria": True,
              "nome": nomes.get(m["id"]) or Path(m["origem"]).stem}
             for m in sons.get("musicas", []) if (p / m["arquivo"]).is_file()]
    base = Path(pasta_musicas)
    for arq in na_pasta(base):
        chave = "pasta:" + arq.relative_to(base).as_posix()
        lista.append({"id": chave, "arquivo": arq, "origem": str(arq), "propria": False,
                      "nome": nomes.get(chave) or arq.stem})
    return lista


def limpar_sons(dados, antes):
    """Junta o que veio da tela ao que já havia, só com campos e valores conhecidos."""
    escolhas = {k: dict(v) for k, v in antes.get("escolhas", {}).items()}
    for chave, novo in dados.get("escolhas", {}).items():
        e = {**SOM, **escolhas.get(chave, {})}
        for campo in ("usar", "repetir"):
            if campo in novo:
                e[campo] = bool(novo[campo])
        if novo.get("momento") in MOMENTOS:
            e["momento"] = novo["momento"]
        escolhas[str(chave)] = e
    return {"volume": _numero(dados.get("volume"), 0, 100, antes.get("volume", VOLUME)),
            "escolhas": escolhas}


def sons_padrao(ident, pasta_musicas):
    """O padrão do perfil, com todas as músicas que existem agora. É o que um projeto copia."""
    sons = _carregar(pasta(ident)).get("sons", {})
    guardadas = sons.get("escolhas", {})
    return {"volume": sons.get("volume", VOLUME),
            "escolhas": {m["id"]: {**SOM, **guardadas.get(m["id"], {})}
                         for m in biblioteca(ident, pasta_musicas)}}


def _gravar_sons(ident, mudar):
    p = pasta(ident)
    perfil = _carregar(p)
    mudar(perfil.setdefault("sons", {}), p)
    escrever(p / "perfil.json", perfil)


def salvar_sons(ident, dados):
    """Padrão do perfil: volume, escolhas e, se vierem, os nomes."""
    def mudar(sons, _):
        sons.update(limpar_sons(dados, sons))
        for chave, nome in dados.get("nomes", {}).items():
            if nome := " ".join(str(nome).split())[:40]:
                sons.setdefault("nomes", {})[str(chave)] = nome
    _gravar_sons(ident, mudar)


def adicionar_musica(ident, caminho):
    """Copia o arquivo para o perfil. -> id (o mesmo arquivo não entra duas vezes)"""
    origem = Path(caminho)
    if not origem.is_file() or origem.suffix.lower() not in EXTENSOES:
        raise RuntimeError("Escolha um arquivo de música: " + ", ".join(EXTENSOES))
    if origem.stat().st_size > LIMITE_MUSICA:
        raise RuntimeError("Arquivo grande demais (máximo de 100 MB).")
    novo = []

    def mudar(sons, p):
        lista = sons.setdefault("musicas", [])
        igual = next((m for m in lista if m["origem"] == str(origem)), None)
        chave = igual["id"] if igual else uuid.uuid4().hex[:8]
        novo.append(chave)
        if not igual:
            arq = f"musica_{chave}{origem.suffix.lower()}"
            shutil.copy(origem, p / arq)
            lista.append({"id": chave, "arquivo": arq, "origem": str(origem)})
    _gravar_sons(ident, mudar)
    return novo[0]


def remover_musica(ident, chave):
    """Tira do perfil a cópia adicionada; o arquivo original do dono não é tocado."""
    def mudar(sons, p):
        for m in [m for m in sons.get("musicas", []) if m["id"] == chave]:
            (p / m["arquivo"]).unlink(missing_ok=True)
            sons["musicas"].remove(m)
            sons.get("escolhas", {}).pop(chave, None)
    _gravar_sons(ident, mudar)


def ultimo():
    """Perfil escolhido na página inicial da última vez."""
    arq = PASTA / "ultimo.txt"
    return pasta(arq.read_text(encoding="utf-8").strip() if arq.is_file() else PADRAO).name


def escolher(ident):
    nome = pasta(ident).name
    (PASTA / "ultimo.txt").write_text(nome, encoding="utf-8")
    return nome
