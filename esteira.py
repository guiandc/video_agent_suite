"""Orquestrador. Uso: python esteira.py PASTA_DO_VLOG (ou uma lista de vídeos)"""
import json, sys, time
from pathlib import Path
from agentes import fala as audio
from agentes import organizador, transcritor, observador, cortador, roteirista, redator, musica, thumbnail, resolve
from agentes.comum import info_video

AQUI = Path(__file__).resolve().parent


def main(videos):
    cfg = json.loads((AQUI / "config.json").read_text(encoding="utf-8"))
    videos = organizador.listar(cfg, videos)
    if not videos:
        sys.exit("Nenhum vídeo encontrado.")
    pasta = AQUI / "saida" / time.strftime("%Y-%m-%d_%H%M")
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
        sys.exit("Nada para montar.")

    # versão cronológica fica salva para comparar com a do roteirista
    resolve.exportar(cortes, [], pasta / "timeline_cronologica.fcpxml")
    print("Escrevendo o roteiro...")
    clipes = roteirista.roteirizar(cfg, cortes, pasta)

    momentos, pos = [], 0.0
    for c in clipes:
        for seg, motivo in c["destaques"]:
            momentos.append((c["video"], seg + 0.5))
        pos += c["fim"] - c["ini"]

    print("Escolhendo as músicas...")
    musicas = musica.aplicar(cfg, clipes, AQUI / cfg["pasta_musicas"], pasta)
    print("Escrevendo título e descrição...")
    titulo = redator.escrever(cfg, clipes, pasta, AQUI / "estilo" / "canal.txt")
    print("Gerando thumbnails...")
    # destaques primeiro, depois cortes espalhados, para haver o que escolher
    passo = max(1, len(clipes) // 6)
    momentos += [(c["video"], (c["ini"] + c["fim"]) / 2) for c in clipes[::passo]]
    thumbnail.gerar(cfg, momentos, titulo, AQUI / "estilo", pasta)
    resolve.exportar(clipes, musicas, pasta / "timeline.fcpxml")

    cab = [f"# Relatório\n\nDuração final: {pos / 60:.1f} min, {len(clipes)} cortes"]
    cab += [f'- música {m["nome"]} a partir de {m["inicio"]:.0f}s ({m["nivel"]})' for m in musicas]
    (pasta / "relatorio.md").write_text("\n".join(cab + relatorio), encoding="utf-8")
    print(f"Pronto: {pasta}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
