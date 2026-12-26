"""Orquestrador. Uso: python esteira.py video1.mp4 video2.mp4 ..."""
import json, shutil, sys, tempfile, time
from pathlib import Path
from agentes import fala as audio
from agentes import organizador, transcritor, observador, cortador, roteirista, redator, musica, thumbnail, resolve
from agentes import cortes as montagem
from agentes import andamento, caminhos, tempo, versoes
from agentes.comum import info_video

AQUI = Path(__file__).resolve().parent


def carregar_config():
    return json.loads((AQUI / "config.json").read_text(encoding="utf-8"))


def nova_saida(origem, tipo="full"):
    """A saída fica dentro da própria pasta dos vídeos, numerada por versão."""
    return versoes.nova(origem, tipo)


def raiz(videos):
    """Pasta do projeto. Só aceita arquivos, todos da mesma pasta."""
    arquivos = [Path(v).resolve() for v in videos]
    if not arquivos or not all(a.is_file() and a.suffix.lower() in organizador.EXTENSOES
                               for a in arquivos):
        raise RuntimeError("Selecione arquivos de vídeo, não uma pasta.")
    pastas = {a.parent.parent if a.parent.name == "processados" else a.parent for a in arquivos}
    if len(pastas) != 1:
        raise RuntimeError("Os vídeos precisam ser da mesma pasta.")
    return pastas.pop()


def montar_video(cfg, videos, pasta, fixos=()):
    """Gera as linhas do tempo, o roteiro e o relatório. Devolve os clipes na ordem final."""
    andamento.passo("Lendo as datas de gravação")
    videos = organizador.listar(cfg, videos)
    if not videos:
        raise RuntimeError("Nenhum vídeo encontrado.")
    # transcrições e descrições ficam num cache, para não refazer
    cache = AQUI / "cache"
    pasta.mkdir(parents=True, exist_ok=True)
    cache.mkdir(exist_ok=True)

    cortes, todos, relatorio = [], [], []
    analises = []
    for n, video in enumerate(videos):
        print(f"Analisando {Path(video).name}...")
        andamento.passo("lendo o arquivo", videos, n)
        info = info_video(cfg, video)
        andamento.passo("transcrevendo", videos, n)
        trechos = transcritor.transcrever(cfg, video, cache) if info["canais"] else []
        andamento.passo("olhando a imagem", videos, n)
        visao = observador.descrever(cfg, video, info["duracao"], cache)
        analises.append((video, info, trechos, visao))

    # o editor só decide depois de ter o vlog inteiro transcrito
    print("Decidindo os cortes com o vlog inteiro...")
    andamento.passo("Decidindo os cortes com o material inteiro")
    frases = cortador.decidir(cfg, [(a[0], a[2]) for a in analises])
    # o que o dono já decidiu vale mais que a IA
    montagem.fixar_frases(fixos, videos, frases)
    # o texto de tudo o que foi gravado, para a sugestão de duração
    caminhos.arq(pasta, "material.txt", True).write_text(tempo.material(cfg, frases), encoding="utf-8")
    duracoes = [a[1]["duracao"] for a in analises]
    # quanto daria só com os cortes essenciais, antes de encurtar para um alvo
    cfg["duracao_auto"] = tempo.duracao_estimada(cfg, frases, duracoes)
    if cfg.get("alvo_seg"):
        andamento.passo("Encaixando no tempo escolhido")
    tempo.encaixar(cfg, frases, duracoes)

    colar = False  # a gravação anterior terminou em transição
    for n, ((video, info, _, visao), trechos) in enumerate(zip(analises, frases)):
        andamento.passo("ajustando cortes e hesitações", videos, n)
        if trechos:
            novos = cortador.montar_cortes(cfg, trechos, info["duracao"])
            cortador.aplicar_transicao(cfg, video, trechos, novos, info["duracao"])
            hesitou = audio.hesitacoes(cfg, video)
            novos = audio.isolar(novos, hesitou)
        else:  # sem fala: guarda até 8 s do meio como imagem de apoio
            meio, metade = info["duracao"] / 2, min(info["duracao"], 8) / 2
            novos = [{"ini": meio - metade, "fim": meio + metade, "destaques": []}]
        if colar and novos:  # mostra desde o primeiro quadro, como num passe de mágica
            if not trechos:
                novos[0]["fim"] = min(info["duracao"], 8)
            novos[0]["ini"] = 0
        colar = bool(novos) and novos[-1].get("cola", False)
        novos = montagem.separar(novos, montagem.do_video(fixos, video))
        todos += trechos
        relatorio.append(f"\n## {Path(video).name}\n")
        relatorio += [f'- {x["inicio"]:.1f}s **{x["acao"]}** ({x["motivo"]}): {x["texto"]}'
                      for x in trechos if x["acao"] != "manter" or x["motivo"]]
        if trechos:
            relatorio += [f"- {a:.1f}s a {b:.1f}s **hesitação marcada para revisar**" for a, b in hesitou]
        for c in novos:
            fala = " ".join(x["texto"] for x in trechos
                            if x["acao"] != "cortar" and c["ini"] <= x["inicio"] < c["fim"])
            cortes.append({"video": video, "info": info, "visao": visao, "fala": fala, **c})
    if not cortes and not any(d["voltou"] for d in fixos):
        raise RuntimeError("Nada para montar.")

    # versão cronológica fica salva para comparar com a do roteirista
    resolve.exportar(cortes, [], caminhos.arq(pasta, "timeline_cronologica.fcpxml", True))
    cfg.get("progresso", lambda _: None)("roteiro")
    print("Escrevendo o roteiro...")
    andamento.passo("Escrevendo o roteiro")
    clipes = roteirista.roteirizar(cfg, cortes, pasta)

    cfg.get("progresso", lambda _: None)("montagem")
    m = montagem.nova_montagem(videos, [a[1] for a in analises], clipes, frases, fixos)
    clipes = montagem.montar(m)  # com os trechos que o dono devolveu
    for c in clipes:
        c.setdefault("fala", c.get("texto", ""))
        c.setdefault("visao", "")
    if not clipes:
        raise RuntimeError("Nada para montar.")
    pos = sum(c["fim"] - c["ini"] for c in clipes)
    print("Escolhendo as músicas...")
    andamento.passo("Escolhendo as músicas")
    sons = cfg.get("sons") or {"volume": musica.VOLUME, "musicas": [  # pelo editar.bat
        {"id": str(p), "nome": p.name, "arquivo": p, "momento": "auto", "repetir": True}
        for p in musica.na_pasta(AQUI / cfg["pasta_musicas"])]}
    cfg["cache"] = cache
    musicas, linhas_musica, cfg["aviso_musica"] = musica.aplicar(cfg, clipes, sons, pasta)
    andamento.passo("Gravando a linha do tempo")
    resolve.exportar(clipes, musicas, caminhos.arq(pasta, "timeline.fcpxml", True))

    cab = [f"# Relatório\n\nDuração final: {pos / 60:.1f} min, {len(clipes)} cortes"]
    cab += linhas_musica
    montagem.escrever(pasta, {**m, "musicas": musicas})

    caminhos.arq(pasta, "relatorio.md", True).write_text("\n".join(cab + relatorio), encoding="utf-8")
    return clipes


def momentos_para_thumbnail(clipes):
    momentos = [(c["video"], seg + 0.5) for c in clipes for seg, _ in c["destaques"]]
    passo = max(1, len(clipes) // 6)
    return momentos + [(c["video"], (c["ini"] + c["fim"]) / 2) for c in clipes[::passo]]


def main(videos):
    cfg = carregar_config()
    try:
        pasta = nova_saida(raiz(videos))
        clipes = montar_video(cfg, videos, pasta)
    except RuntimeError as e:
        sys.exit(str(e))
    print("Escrevendo título e descrição...")
    titulo = redator.escrever(cfg, clipes, pasta, AQUI / "estilo" / "canal.txt")
    print("Gerando thumbnails...")
    with tempfile.TemporaryDirectory() as temp:  # os arquivos de trabalho somem no fim
        thumbnail.gerar(cfg, momentos_para_thumbnail(clipes), titulo, AQUI / "estilo", Path(temp))
        for arq in Path(temp).glob("thumbnail_*.jpg"):
            shutil.copy(arq, caminhos.thumbs(pasta, True) / arq.name)
    print(f"Pronto: {pasta}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
