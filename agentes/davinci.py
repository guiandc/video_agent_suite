"""O DaVinci gratuito não aceita comandos de fora. Por isso o script vai para o menu dele."""
import hashlib, os
from pathlib import Path
from . import caminhos

NOME = "Video Agent Suite.lua"


def pasta_scripts():
    return Path(os.environ["APPDATA"]) / "Blackmagic Design/DaVinci Resolve/Support/Fusion/Scripts/Utility"


def script(pasta):
    """Lua que abre (ou cria) o projeto desta edição e importa a linha do tempo atual."""
    xml = caminhos.arq(pasta, "timeline.fcpxml")
    projeto = f"VAS {pasta.parent.parent.name} {pasta.name}"
    # cortes diferentes viram outra linha do tempo, sem apagar o que já foi editado
    linha = "corte " + hashlib.md5(xml.read_bytes()).hexdigest()[:6]
    return f"""local r = resolve or Resolve()
local pm = r:GetProjectManager()
local nome, linha = [==[{projeto}]==], [==[{linha}]==]
local atual = pm:GetCurrentProject()
if not atual or atual:GetName() ~= nome then
  if atual then pm:SaveProject() end
  atual = pm:LoadProject(nome) or pm:CreateProject(nome)
end
assert(atual, "Nao consegui abrir o projeto " .. nome)
for i = 1, atual:GetTimelineCount() do
  local t = atual:GetTimelineByIndex(i)
  if t:GetName() == linha then atual:SetCurrentTimeline(t) r:OpenPage("edit") return end
end
local nova = atual:GetMediaPool():ImportTimelineFromFile([==[{xml}]==], {{timelineName = linha}})
assert(nova, "Nao consegui importar a linha do tempo")
pm:SaveProject()
r:OpenPage("edit")
"""


def instalar(pasta):
    destino = pasta_scripts()
    destino.mkdir(parents=True, exist_ok=True)
    (destino / NOME).write_text(script(pasta), encoding="utf-8")
