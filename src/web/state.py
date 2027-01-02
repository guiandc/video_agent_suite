"""O projeto aberto e o que está em andamento, compartilhados pela tela."""
import threading

trava = threading.Lock()
situacao = {"ocupado": "", "erro": "", "pasta": None, "videos": [],
            "raiz": None, "projeto": None, "etapa": "", "aviso": "", "perfil": None,
            "sons": None, "modo": None, "carregando": None,
            "audio": None}
