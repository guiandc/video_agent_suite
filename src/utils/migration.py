"""Uma vez só: leva para user/ o que ficava na raiz até a v1.25.2. Sairá numa versão futura."""
import json, os, shutil
from utils.common import RAIZ, USUARIO

ITENS = (("config.json", "config.json"), ("perfis", "profiles"), ("musicas", "music"),
         ("cache", "cache"), ("logs", "logs"))


def mover():
    """Se algo não puder ser movido, o erro para o programa: abrir sem os perfis seria pior."""
    USUARIO.mkdir(exist_ok=True)
    for velho, novo in ITENS:
        origem, destino = RAIZ / velho, USUARIO / novo
        if not origem.exists():
            continue
        if destino.exists():
            print(f"Atenção: {velho} não foi movido, porque user/{novo} já existe.")
            continue
        os.rename(origem, destino)
        print(f"Movido: {velho} -> user/{novo}")
    config = USUARIO / "config.json"
    if config.is_file():
        dados = json.loads(config.read_text(encoding="utf-8"))
        if dados.get("pasta_musicas") == "musicas":
            dados["pasta_musicas"] = "music"
            config.write_text(json.dumps(dados, indent=2, ensure_ascii=False) + "\n",
                              encoding="utf-8")
    (USUARIO / "music").mkdir(exist_ok=True)
    antiga = RAIZ / "agentes"  # sobra só o cache do Python depois do git pull
    shutil.rmtree(RAIZ / "__pycache__", ignore_errors=True)
    shutil.rmtree(antiga / "__pycache__", ignore_errors=True)
    if antiga.is_dir() and not any(antiga.iterdir()):
        antiga.rmdir()
