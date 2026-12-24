"""Orquestrador. Uso: python esteira.py video1.mp4 video2.mp4 ..."""
import json, shutil, sys, time
from pathlib import Path
from agentes import fala as audio
from agentes import organizador, transcritor, observador, cortador, roteirista, redator, musica, thumbnail, resolve
from agentes import cortes as montagem
from agentes import tempo
from agentes.comum import info_video

AQUI = Path(__file__).resolve().parent


def carregar_config():
    return json.loads((AQUI / "config.json").read_text(encoding="utf-8"))


def nova_saida(origem):
    """A saída fica dentro da própria pasta dos vídeos."""
    base = Path(origem) / "edicao" / time.strftime("%Y-%m-%d_%H%M%S")
    pasta, n = base, 1
    while pasta.exists():
        n += 1
        pasta = base.with_name(f"{base.name}_{n}")
    return pasta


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


def arquivar(videos):
    """Move só os vídeos escolhidos para <pasta>/processados. Devolve {antigo: novo}."""
    origem = raiz(videos)
    destino = origem / "processados"
    soltos = [Path(v).resolve() for v in videos]
    soltos = [p for p in soltos if p.parent == origem]
    if not soltos:
        return {}
    destino.mkdir(exist_ok=True)
    movidos = {}
    try:
        for video in soltos:
            novo, n = destino / video.name, 1
            while novo.exists():
                n += 1
                novo = destino / f"{video.stem} ({n}){video.suffix}"
            video.rename(novo)
            movidos[video] = novo
    except OSError as e:  # arquivo aberto: desfaz para não deixar pela metade
        for antigo, novo in movidos.items():
            novo.rename(antigo)
        print(f"  aviso: não consegui mover os vídeos (há arquivo aberto?): {e}")
        return {}
    for xml in origem.glob("edicao/*/*.fcpxml"):
        texto = xml.read_text(encoding="utf-8")
        for antigo, novo in movidos.items():
            texto = texto.replace(f'"{antigo.as_uri()}"', f'"{novo.as_uri()}"')
        xml.write_text(texto, encoding="utf-8")
    return {str(a): str(n) for a, n in movidos.items()}


def montar_video(cfg, videos, pasta, com_musica=True):
    """Gera as linhas do tempo, o roteiro e o relatório. Devolve os clipes na ordem final."""
    videos = organizador.listar(cfg, videos)
    if not videos:
        raise RuntimeError("Nenhum vídeo encontrado.")
    # transcrições e descrições ficam num cache, para não refazer
    cache = AQUI / "cache"
    pasta.mkdir(parents=True, exist_ok=True)
    cache.mkdir(exist_ok=True)

    cortes, todos, relatorio = [], [], []
    analises = []
    for video in videos:
        print(f"Analisando {Path(video).name}...")
        info = info_video(cfg, video)
        trechos = transcritor.transcrever(cfg, video, cache) if info["canais"] else []
        visao = observador.descrever(cfg, video, info["duracao"], cache)
        analises.append((video, info, trechos, visao))

    # o editor só decide depois de ter o vlog inteiro transcrito
    print("Decidindo os cortes com o vlog inteiro...")
    frases = cortador.decidir(cfg, [(a[0], a[2]) for a in analises])
    tempo.encaixar(cfg, frases, [a[1]["duracao"] for a in analises])

    colar = False  # a gravação anterior terminou em transição
    for (video, info, _, visao), trechos in zip(analises, frases):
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
    if not cortes:
        raise RuntimeError("Nada para montar.")

    # versão cronológica fica salva para comparar com a do roteirista
    resolve.exportar(cortes, [], pasta / "timeline_cronologica.fcpxml")
    cfg.get("progresso", lambda _: None)("roteiro")
    print("Escrevendo o roteiro...")
    clipes = roteirista.roteirizar(cfg, cortes, pasta)

    cfg.get("progresso", lambda _: None)("montagem")
    pos = sum(c["fim"] - c["ini"] for c in clipes)
    musicas = []
    if com_musica:
        print("Escolhendo as músicas...")
        musicas = musica.aplicar(cfg, clipes, AQUI / cfg["pasta_musicas"], pasta)
    resolve.exportar(clipes, musicas, pasta / "timeline.fcpxml")

    cab = [f"# Relatório\n\nDuração final: {pos / 60:.1f} min, {len(clipes)} cortes"]
    cab += [f'- música {m["nome"]} a partir de {m["inicio"]:.0f}s ({m["nivel"]})' for m in musicas]
    montagem.guardar(pasta, videos, [a[1] for a in analises], clipes, frases, musicas)

    (pasta / "relatorio.md").write_text("\n".join(cab + relatorio), encoding="utf-8")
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
    thumbnail.gerar(cfg, momentos_para_thumbnail(clipes), titulo, AQUI / "estilo", pasta)
    arquivar(videos)
    print(f"Pronto: {pasta}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
