"""Orquestrador: monta o vídeo a partir das gravações."""
import json
from pathlib import Path
from functions import speech as audio
from functions import organizer, transcriber, fcpxml
from agents import observer, editor, scriptwriter
from functions import cuts as montagem
from utils import progress
from core import paths, versions
from agents import timing
from utils.common import info_video, USUARIO

# usado para criar o config.json na primeira vez
CONFIG_INICIAL = {
    "ffmpeg": 'ffmpeg',
    "ffprobe": 'ffprobe',
    "whisper_exe": 'C:/whisper/build/bin/Release/whisper-cli.exe',
    "whisper_modelo": 'C:/whisper/models/ggml-large-v3-turbo.bin',
    "idioma": 'pt',
    "llm_url": 'http://localhost:1234/v1/chat/completions',
    "llm_modelo": 'nome-do-modelo-no-lm-studio',
    "usar_ia": True,
    "folga_seg": 0.15,
    "juntar_pausas_menores_que": 0.4,
    "pasta_musicas": 'music',
    "volume_musica_lufs": -32,
    "fonte_thumb": 'C:/Windows/Fonts/impact.ttf',
}


def carregar_config():
    arq = USUARIO / "config.json"
    if not arq.is_file():
        USUARIO.mkdir(exist_ok=True)
        arq.write_text(json.dumps(CONFIG_INICIAL, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8")
    return json.loads(arq.read_text(encoding="utf-8"))


def nova_saida(origem, tipo="full"):
    """A saída fica dentro da própria pasta dos vídeos, numerada por versão."""
    return versions.nova(origem, tipo)


def raiz(videos):
    """Pasta do projeto. Só aceita arquivos, todos da mesma pasta."""
    arquivos = [Path(v).resolve() for v in videos]
    if not arquivos or not all(a.is_file() and a.suffix.lower() in organizer.EXTENSOES
                               for a in arquivos):
        raise RuntimeError("Selecione arquivos de vídeo, não uma pasta.")
    pastas = {a.parent.parent if a.parent.name == "processados" else a.parent for a in arquivos}
    if len(pastas) != 1:
        raise RuntimeError("Os vídeos precisam ser da mesma pasta.")
    return pastas.pop()


def montar_video(cfg, videos, pasta, fixos=()):
    """Gera as linhas do tempo, o roteiro e o relatório. Devolve os clipes na ordem final."""
    progress.passo("Lendo as datas de gravação")
    videos = organizer.listar(cfg, videos)
    if not videos:
        raise RuntimeError("Nenhum vídeo encontrado.")
    # transcrições e descrições ficam num cache, para não refazer
    cache = USUARIO / "cache"
    pasta.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)

    cortes, relatorio = [], []
    analises = []
    for n, video in enumerate(videos):
        print(f"Analisando {Path(video).name}...")
        progress.passo("lendo o arquivo", videos, n)
        info = info_video(cfg, video)
        progress.passo("transcrevendo", videos, n)
        trechos = transcriber.transcrever(cfg, video, cache) if info["canais"] else []
        progress.passo("olhando a imagem", videos, n)
        visao = observer.descrever(cfg, video, info["duracao"], cache)
        analises.append((video, info, trechos, visao))

    # o editor só decide depois de ter o vlog inteiro transcrito
    print("Decidindo os cortes com o vlog inteiro...")
    progress.passo("Decidindo os cortes com o material inteiro")
    frases = editor.decidir(cfg, [(a[0], a[2]) for a in analises])
    # o que o dono já decidiu vale mais que a IA
    montagem.fixar_frases(fixos, videos, frases)
    # o texto de tudo o que foi gravado, para a sugestão de duração
    paths.arq(pasta, "material.txt", True).write_text(timing.material(cfg, frases), encoding="utf-8")
    duracoes = [a[1]["duracao"] for a in analises]
    # quanto daria só com os cortes essenciais, antes de encurtar para um alvo
    cfg["duracao_auto"] = timing.duracao_estimada(cfg, frases, duracoes)
    if cfg.get("alvo_seg"):
        progress.passo("Encaixando no tempo escolhido")
    timing.encaixar(cfg, frases, duracoes)

    colar = False  # a gravação anterior terminou em transição
    for n, ((video, info, _, visao), trechos) in enumerate(zip(analises, frases)):
        progress.passo("ajustando cortes e hesitações", videos, n)
        if trechos:
            novos = editor.montar_cortes(cfg, trechos, info["duracao"])
            editor.aplicar_transicao(cfg, video, trechos, novos, info["duracao"])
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
    fcpxml.exportar(cortes, [], paths.arq(pasta, "timeline_cronologica.fcpxml", True))
    cfg.get("progresso", lambda _: None)("roteiro")
    print("Escrevendo o roteiro...")
    progress.passo("Escrevendo o roteiro")
    clipes = scriptwriter.roteirizar(cfg, cortes, pasta)

    cfg.get("progresso", lambda _: None)("montagem")
    m = montagem.nova_montagem(videos, [a[1] for a in analises], clipes, frases, fixos)
    clipes = montagem.montar(m)  # com os trechos que o dono devolveu
    for c in clipes:
        c.setdefault("fala", c.get("texto", ""))
        c.setdefault("visao", "")
    if not clipes:
        raise RuntimeError("Nada para montar.")
    pos = sum(c["fim"] - c["ini"] for c in clipes)
    progress.passo("Gravando a linha do tempo")
    fcpxml.exportar(clipes, [], paths.arq(pasta, "timeline.fcpxml", True))

    cab = [f"# Relatório\n\nDuração final: {pos / 60:.1f} min, {len(clipes)} cortes"]
    montagem.escrever(pasta, {**m, "musicas": []})

    paths.arq(pasta, "relatorio.md", True).write_text("\n".join(cab + relatorio), encoding="utf-8")
    return clipes
