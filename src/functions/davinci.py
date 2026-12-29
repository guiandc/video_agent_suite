"""O DaVinci gratuito não aceita comandos de fora. Por isso o script vai para o menu dele."""
import hashlib, os
from pathlib import Path
from core import paths

NOME = "Video Agent Suite.lua"


def pasta_scripts():
    return Path(os.environ["APPDATA"]) / "Blackmagic Design/DaVinci Resolve/Support/Fusion/Scripts/Utility"


def script(pasta):
    """Lua que abre (ou cria) o projeto desta edição e importa a linha do tempo atual."""
    xml = paths.arq(pasta, "timeline.fcpxml")
    projeto = f"VAS {pasta.parent.parent.name} {pasta.name}"
    # cortes diferentes viram outra linha do tempo, sem apagar o que já foi editado
    linha = "corte " + hashlib.md5(xml.read_bytes()).hexdigest()[:6]
    saida = paths.saida(pasta, True)
    copia = saida / f"{projeto}.drp"  # o projeto vive no banco do DaVinci; isto é a cópia dele
    return f"""local r = resolve or Resolve()
local pm = r:GetProjectManager()
local nome, linha = [==[{projeto}]==], [==[{linha}]==]
local pasta, copia = [==[{saida}]==], [==[{copia}]==]
local atual = pm:GetCurrentProject()
if not atual or atual:GetName() ~= nome then
  if atual then pm:SaveProject() end
  atual = pm:LoadProject(nome)
  local arquivo = not atual and io.open(copia, "rb")
  if arquivo then  -- o DaVinci não tem o projeto: traz a cópia da pasta output
    arquivo:close()
    pm:ImportProject(copia, nome)
    atual = pm:LoadProject(nome)
  end
  atual = atual or pm:CreateProject(nome)
end
assert(atual, "Nao consegui abrir o projeto " .. nome)
local function guardar()  -- exporta para output e atualiza a cópia do projeto
  atual:SetRenderSettings({{TargetDir = pasta}})
  pm:SaveProject()
  pm:ExportProject(nome, copia)
end
for i = 1, atual:GetTimelineCount() do
  local t = atual:GetTimelineByIndex(i)
  if t:GetName() == linha then atual:SetCurrentTimeline(t) guardar() r:OpenPage("edit") return end
end
local nova = atual:GetMediaPool():ImportTimelineFromFile([==[{xml}]==], {{timelineName = linha}})
assert(nova, "Nao consegui importar a linha do tempo")
guardar()
r:OpenPage("edit")
"""


def instalar(pasta):
    destino = pasta_scripts()
    destino.mkdir(parents=True, exist_ok=True)
    (destino / NOME).write_text(script(pasta), encoding="utf-8")
