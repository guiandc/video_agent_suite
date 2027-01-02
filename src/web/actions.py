"""Ações rápidas pedidas pela tela: projeto, sons, modo, giro e perfis."""
from pathlib import Path
from core import studio, project, versions, modes, profiles
from functions import pipeline, rotation
from utils import progress
from utils.common import USUARIO
from web import dialogs, views
from web.state import situacao


def guardar_sons(sons):
    situacao["sons"] = sons
    if situacao["projeto"]:
        project.anotar_sons(situacao["projeto"], sons)


def mudar_sons(dados):
    """Aba Sons: vale só para este vídeo, salvo ao pedir para virar o padrão."""
    op = dados.get("op")
    atual = views.sons_do_video()
    if op == "adicionar":
        for caminho in dialogs.escolher_musicas():
            chave = profiles.adicionar_musica(views.perfil_atual(), caminho)
            atual = profiles.limpar_sons({"escolhas": {chave: {"usar": True}}}, atual)
    elif op == "restaurar":
        atual = profiles.sons_padrao(views.perfil_atual(), views.pasta_musicas())
    else:
        atual = profiles.limpar_sons(dados, atual)
    guardar_sons(atual)
    if op == "salvar_padrao":
        profiles.salvar_sons(views.perfil_atual(), atual)
        situacao["aviso"] = "Salvo como padrão do perfil."


def mudar_modo(ident):
    situacao["modo"] = modes.validar(ident)
    if situacao["projeto"]:
        project.anotar_modo(situacao["projeto"], ident)


def mudar_audio(dados):
    """Um clique alterna Fala, Som e Ignorar só neste projeto; sem faixa, volta ao padrão."""
    faixas = profiles.ler(views.perfil_atual())["faixas"]
    padrao = [f["uso"] for f in faixas]
    usos = None
    if "faixa" in dados:
        usos = [f["uso"] for f in views.audio_atual()[0]]
        i = int(dados["faixa"])
        usos[i] = profiles.USOS[(profiles.USOS.index(usos[i]) + 1) % len(profiles.USOS)]
        if usos == padrao:  # de volta ao padrão: o projeto torna a seguir o perfil
            usos = None
    situacao["audio"] = usos
    if situacao["projeto"]:
        project.anotar_audio(situacao["projeto"], usos)


def anotar():
    """Grava o arquivo do projeto com o que está carregado."""
    situacao["projeto"] = project.gravar(situacao["raiz"], situacao["videos"],
                                         situacao["pasta"], situacao["projeto"])
    project.anotar_perfil(situacao["projeto"], situacao["perfil"] or profiles.ultimo())
    if not project.modo(situacao["projeto"]):
        project.anotar_modo(situacao["projeto"], situacao["modo"] or modes.PADRAO)
    if situacao["audio"]:
        project.anotar_audio(situacao["projeto"], situacao["audio"])
    if not project.sons(situacao["projeto"]):  # o projeto copia o padrão e não muda com ele
        project.anotar_sons(situacao["projeto"], situacao["sons"] or profiles.sons_padrao(
            project.perfil(situacao["projeto"]), views.pasta_musicas()))


def abrir_projeto(arquivo):
    raiz, videos, edicao = project.ler(arquivo)
    views.preparar(raiz, videos)
    situacao.update(raiz=raiz, videos=videos, pasta=edicao, projeto=Path(arquivo),
                    perfil=project.perfil(Path(arquivo)), sons=None, modo=None, audio=None)
    faltam = [Path(v).name for v in videos if not Path(v).is_file()]
    if faltam:
        situacao["erro"] = "Não achei estes vídeos: " + ", ".join(faltam)


def abrir_versao(nome):
    """Volta a um processamento: vídeos, cortes, textos e thumbnail daquela versão."""
    achada = next(((p, e) for p, e in versions.do_projeto(
        situacao["raiz"], situacao["projeto"].name, situacao["videos"]) if p.name == nome), None)
    if not achada:
        raise RuntimeError("Versão não encontrada.")
    pasta, estado = achada
    situacao["pasta"] = pasta
    situacao["videos"] = [project.achar_video(situacao["raiz"], Path(v).name)
                          for v in estado["videos"]]
    anotar()


def escolher_arquivo(nome, incluir):
    """Põe ou tira um vídeo do processamento. Nenhum arquivo é apagado nem movido."""
    atual = next((a for a in views.arquivos() if a["nome"] == nome), None)
    if not atual or atual["incluido"] == incluir:
        return
    raiz = situacao["raiz"]
    if incluir:
        situacao["videos"] = situacao["videos"] + [str(raiz / nome)]
    else:
        restantes = [v for v in situacao["videos"] if Path(v).name != Path(nome).name]
        if not restantes:
            raise RuntimeError("O projeto precisa de pelo menos um vídeo.")
        situacao["videos"] = restantes
    if situacao["projeto"]:
        anotar()


def limpar_caches(video):
    """O tamanho não muda ao girar, então as imagens guardadas precisam sair na mão."""
    nome = f"{video.stem}_{video.stat().st_size}"
    for pasta, padrao in ((situacao["raiz"] / "edicao" / "_sistema" / "previas", nome + ".*"),
                          (USUARIO / "cache", nome + ".visao.txt")):
        for arq in pasta.glob("*"):
            if arq.match(padrao) or arq.name == padrao:
                arq.unlink()


def mudar_giro(video, matriz, info, **marca):
    """Guarda a marcação original antes de escrever no arquivo."""
    nome = video.name
    antes = project.giros(situacao["projeto"]).get(nome, {})
    dados = {"original": antes.get("original") or info[1].hex(), "vez": antes.get("vez", 0) + 1,
             **marca}
    project.anotar_giro(situacao["projeto"], nome, dados)
    rotation.gravar(video, info[0], matriz)
    limpar_caches(video)


def endireitar(videos):
    """Pré-processamento: deita os vídeos de celular marcados como "em pé"."""
    for video in map(Path, videos):
        progress.verificar()  # entre um vídeo e outro, nunca no meio da gravação
        if video.suffix.lower() not in (".mp4", ".mov", ".m4v") or \
                video.name in project.giros(situacao["projeto"]):
            continue  # já mexido: não refaz o que o dono desfez
        info = rotation.ler(video)
        if rotation.em_pe(info):
            mudar_giro(video, rotation.DEITADO, info, desfeito=False)
            print(f"Vídeo virado para horizontal: {video.name}")


def girar(nome, desfazer):
    video = Path(project.achar_video(situacao["raiz"], Path(nome).name))
    info = rotation.ler(video)
    if not info:
        raise RuntimeError("Só dá para girar vídeos MP4 ou MOV.")
    if not situacao["projeto"]:
        anotar()
    if desfazer:
        original = bytes.fromhex(project.giros(situacao["projeto"])[video.name]["original"])
        mudar_giro(video, original, info, desfeito=True)
    else:
        mudar_giro(video, rotation.DEITADO if rotation.em_pe(info) else rotation.de_cabeca_para_baixo(info),
                   info, desfeito=False)


def mudar_perfil(ident):
    """Vale para o projeto aberto; os próximos projetos começam com o último escolhido."""
    profiles.escolher(ident)
    if not situacao["videos"]:
        return
    if profiles.pasta(ident).name != views.perfil_atual():  # as músicas são do perfil
        situacao["sons"] = profiles.sons_padrao(ident, views.pasta_musicas())
        mudar_audio({})  # outro perfil, outro padrão
        if situacao["projeto"]:
            project.anotar_sons(situacao["projeto"], situacao["sons"])
    situacao["perfil"] = profiles.pasta(ident).name
    if situacao["projeto"]:
        anotar()
    pasta = situacao["pasta"]
    estado = studio.carregar(pasta) if pasta else None
    if estado and estado.get("itens", {}).get("descricao"):  # o texto fixo muda junto
        studio.gravar_texto(pasta, "descricao", estado["itens"]["descricao"], situacao["perfil"])


def acao_perfil(dados):
    """Tela de Configurações. -> perfil que a tela deve mostrar"""
    op, ident = dados.get("op"), dados.get("id", "")
    if op == "criar":
        return profiles.criar(dados.get("nome", ""), ident if dados.get("copiar") else None)
    if op == "excluir":
        profiles.excluir(ident)
        return profiles.PADRAO
    if op == "salvar":
        profiles.salvar(ident, dados.get("perfil", {}))
        if "sons" in dados:
            profiles.salvar_sons(ident, dados["sons"])
    elif op == "interpretar":
        profiles.interpretar(pipeline.carregar_config(), ident)
    elif op == "arquivo":  # imagem nova (sem elemento) ou troca do arquivo de um
        if caminho := dialogs.escolher_arquivo_do_perfil(dados.get("fonte")):
            profiles.usar_arquivo(pipeline.carregar_config(), ident, dados.get("elemento"), caminho)
    elif op == "texto":
        profiles.novo_texto(ident)
    elif op == "fonte_padrao":
        profiles.fonte_padrao(ident, dados.get("elemento"))
    elif op == "remover":
        profiles.remover(ident, dados.get("elemento"))
    elif op == "musica_add":
        for caminho in dialogs.escolher_musicas():
            profiles.adicionar_musica(ident, caminho)
    elif op == "musica_remover":
        profiles.remover_musica(ident, dados.get("musica"))
    else:
        raise RuntimeError("Ação desconhecida.")
    return profiles.pasta(ident).name
