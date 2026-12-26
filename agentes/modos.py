"""Modos de edição. O modo diz como decidir o que importa no vídeo; a duração é outra escolha."""

PADRAO = "vlog"
# id: (nome na tela, já disponível)
MODOS = {"vlog": ("Vlog", True), "historia": ("Gameplay história", False),
         "competitivo": ("Gameplay competitivo", False), "edit": ("Edit com música", False)}


def validar(modo):
    if not MODOS.get(modo, ("", False))[1]:
        raise RuntimeError("Esse modo de edição ainda não está disponível.")
    return modo
