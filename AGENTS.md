# Memória do projeto: video_agent_suite

Leia este arquivo antes de qualquer tarefa. Ao terminar, atualize "Estado atual" e "Decisões".
Responda em português do Brasil.

## O que é
Esteira local e gratuita para editar vlogs no Windows (RX 9070 16 GB, Ryzen 7 7800X3D).
Entrada: pasta com vídeos. Saída: linha do tempo FCPXML para o DaVinci Resolve, 3 títulos,
3 descrições, 3 thumbnails, música de fundo, roteiro e relatório.

## Peças
- `esteira.py`: orquestrador (`editar.bat` recebe a pasta arrastada).
- `agentes/`: organizador, transcritor (whisper.cpp com Vulkan), observador (modelo com visão),
  cortador, fala (takes e hesitações), roteirista, redator, thumbnail, musica, resolve, comum.
- Thumbnail da interface em `agentes/capa.py`: plano + controles manuais; pedidos são removíveis.
- LM Studio com Qwen3-VL 8B Instruct, API compatível com OpenAI, contexto 16384.

## Regras definidas pelo dono
- Só usar IA onde é preciso julgamento; o resto é código comum. Sem mensalidades.
- O editor enxerga o vlog inteiro antes de cortar.
- Takes repetidos: ficar com o mais fluido.
- "ééé" longo: separar em um clipe e marcar para revisão, sem remover.
- Música escolhida pelas ondas sonoras, baixa e simples. Sem alinhamento de drop.
- Transição com estalo de dedos: o dono ajusta à mão quando precisar.

## Git
- Desenvolver local, enviar para `dev`, Pull Request para `main`.
- Conventional Commits: feat, fix, refactor, docs, chore.
- O repositório é público: nunca versionar `config.json`, `cache/`, `saida/`, músicas,
  logo, `estilo/estilo.json` ou `estilo/canal.txt`.

## Estado atual (23/12/2026)
- Um vlog real já gerou resultado. As correções de takes e hesitações só foram testadas
  com áudio artificial.
- Interface web local criada (`interface.py`, `interface.html`, `interface.bat`, `agentes/estudio.py`):
  um item por vez, com pedidos de ajuste guardados em `saida/<data>/estado.json`. Entregue em
  `interface-v1.zip`, ainda não testada no Windows. Link de músicas no README corrigido.
- Pendente: completar a instalação no `README.md` (opção "Desenvolvimento para desktop com C++"
  do Build Tools, compilar o whisper em caminho curto, baixar o modelo com
  `models\download-ggml-model.cmd large-v3-turbo`, carregar o modelo no LM Studio).
- Pendente, se o dono ainda quiser: padronizar as mensagens dos commits antigos (exige force push).

- Interface refeita com menu lateral (uma tela por item e chat de pedidos embaixo). Cliques testados
  em Chromium com geração simulada; ainda não testada no Windows.

- Tela "Cortes" (assistir o que saiu e devolver ao vídeo) e botão "Abrir no DaVinci".
  `agentes/cortes.py`, dados em `montagem.json` de cada edição. Não testado no Windows.

- Sessões `.vsession` na pasta dos vídeos: "Abrir sessão", retomar processamento interrompido e
  adicionar vídeos da mesma pasta (`agentes/sessao.py`). Não testado no Windows.

- Página inicial (Novo/Abrir projeto), menu na ordem das tarefas com status, aba Vídeo com prévia,
  vídeos ignorados e cortes revisáveis. Projeto em `.v-project` (`agentes/projeto.py`, substitui
  `sessao.py`). Não testado no Windows.

- Thumbnail em camadas (`agentes/camadas.py`, `editor.js`): o navegador desenha e salva o JPG;
  substituía `capa.py`. Ignorados em cartões. Prévia do vídeo inteiro removida. Não testado no Windows.

- Editor de thumbnail e `editor.js` removidos: `agentes/camadas.py` grava `thumbnail_N.ora` em camadas
  para o botão "Abrir no GIMP". Não testado no GIMP nem no Windows.

## Ideias futuras
Ver `IDEIAS.md`. Não implementar sem pedido.

## Decisões
- 23/12/2026: a interface gera 1 título, 1 descrição e 1 thumbnail, com opção de gerar outra
  ou ajustar por texto. Pedido do dono, para personalizar mais. Seguimos com o Claude por enquanto.
- 23/12/2026: saída em `<pasta>/edicao/`; os vídeos vão para `<pasta>/processados/` após o vídeo
  ser gerado. Pedidos de ajuste valem só para aquele projeto. Entregue em `interface-v4.zip`.
- 23/12/2026: o dono seleciona arquivos, nunca pastas (medo de processar demais). Cada grupo é um projeto.
- 23/12/2026: o dono não quer tudo numa página só. Interface com menu lateral, prévia, ícone de
  recarregar e chat por item. O chat do Roteiro vale para o vídeo (ele é montado de novo).
- 24/12/2026: ao terminar alterações, o Claude faz o commit, envia para a `dev` e abre o Pull Request.
  Se não puder, nem alterar os arquivos na máquina do dono, entrega as mensagens de commit prontas.
- 24/12/2026: DaVinci gratuito não aceita comandos de fora; o botão abre o programa e mostra o
  arquivo para importar. Trechos devolvidos não são mantidos se o vídeo for gerado de novo.
- 24/12/2026: o dono edita não só vlogs; o arquivo de projeto é `.vsession` (escolha dele).
- 24/12/2026: arquivo de projeto `.v-project` (substitui `.vsession`); na tela se diz "projeto".
- 24/12/2026: o dono não gostou dos controles prontos (seta etc.); quer lista de elementos em camadas,
  editáveis com o mouse.
- 24/12/2026: sem prévia do vídeo inteiro na tela (processamento demais); revisar no DaVinci.
- 24/12/2026: thumbnail é finalizada no GIMP (como o vídeo no DaVinci); a interface só gera e refaz.
- 24/12/2026: chat com IA só em Roteiro, Título e Descrição. O Vídeo não tem chat.
- 24/12/2026: "Abrir no DaVinci" grava `Video Agent Suite.lua` no menu Scripts do Resolve (cria o projeto e
  importa). Experimental: não testado no Resolve.
- 24/12/2026: tela Arquivos tem "Abrir pasta do projeto". DaVinci gratuito: o script no menu não funcionou
  no teste do dono (motivo ainda desconhecido).
- 24/12/2026: Arquivos mostra cartões com prévia e seleção; o botão é "Processar". Ações da plataforma (abrir
  pasta) não se parecem com botões comuns: ficam no rodapé do menu.
- 24/12/2026: duração do vídeo é um alvo único aproximado (±10%), sem cortar frase no meio
  (`agentes/tempo.py`). Faixas sugeridas pelo Claude: curto 3–6, médio 8–12, longo 15–25 min; só
  aparecem se o material passar do mínimo em 25%. Proposta a confirmar com o dono.
- 24/12/2026: os vídeos brutos ficam na raiz (substitui a regra de `processados/`; pastas antigas
  continuam sendo lidas).
- 24/12/2026: **toda mudança de código gera versão nova.** Atualizar `VERSAO` e `CHANGELOG.md`
  (correção: 0.0.1; função nova: 0.1.0), terminar o assunto do commit e o título do PR com `(vX.Y.Z)`
  e criar a tag `vX.Y.Z`.
- 24/12/2026: o dono quer conversar e definir antes de programar quando pedir; nomes de versão e faixas
  foram aprovados por ele (v1.1.0, `agentes/versoes.py`). Falha da IA mostra motivo e ⟳, sem número substituto.
- 24/12/2026: a thumbnail tem só o ⟳ do topo (fundo e frase novos). O fundo é um quadro real do vídeo que explique o assunto (v1.2.1).
- 25/12/2026: arquivos de cada versão organizados por pasta, definido em `agentes/caminhos.py`; versões antigas não são movidas (v1.3.0).
- 25/12/2026: primeiro processamento sempre automático (pré-filtro); só depois o dono escolhe a duração e reprocessa (v1.5.0).
- 25/12/2026: legendas .srt em português e inglês (`agentes/legendas.py`); tempos calculados por código, IA só traduz (v1.6.0).
- 25/12/2026: duas etapas. Edição (arquivos, roteiro, vídeo, relatório) e Publicação, a partir do vídeo final exportado: título, descrição com capítulos, legendas, thumbnail (v1.7.0).
- 25/12/2026: thumbnail com linha do tempo dos brutos (`agentes/tira.py`); quadro escolhido mantém a frase, ⟳ gera fundo e frase (v1.8.0).
- 25/12/2026: vídeo deitado marcado como vertical é virado no original (só a marcação, `agentes/giro.py`); linha do tempo da thumbnail usa o vídeo final no navegador, sem miniaturas (v1.9.0).
