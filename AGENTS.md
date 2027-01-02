# Memória do projeto: video_agent_suite

Leia este arquivo antes de qualquer tarefa. Ao terminar, atualize "Estado atual" e "Decisões".
Responda em português do Brasil, simples e direto. O dono usa o plano gratuito: economize
(leia só o necessário e evite testes e respostas longos).

## Como trabalhar
1. O dono traz ideias. Se ele pedir para conversar ou definir antes, **não programe**. Se a ideia
   tiver escolhas em aberto, proponha, recomende uma e espere o "pode fazer".
2. Trabalhe na branch `dev`. Ao terminar: commit, push para `dev` e Pull Request para `main`
   (ou atualize o PR aberto). O dono faz o merge depois de testar.
3. Commits no padrão Conventional Commits (feat, fix, refactor, docs, chore), em português.
4. **Toda mudança de código gera versão:** atualize a versão no `pyproject.toml` e o `docs/CHANGELOG.md` (correção: 0.0.1;
   função nova: 0.1.0) e termine o assunto do commit e o título do PR com `(vX.Y.Z)`.
   Mudança só em documentação não gera versão.
5. Na resposta final, diga o que mudou, o que não foi testado, o link do PR e os comandos do CMD
   para o dono baixar e criar a tag (o envio de tags pelo ambiente do Claude é recusado):
   ```
   cd /d "<pasta do projeto no computador do dono>"
   git checkout dev
   git pull
   git tag vX.Y.Z <hash do commit>
   git push origin vX.Y.Z
   ```
   Ele precisa fechar a janela preta antes e reabrir o `interface.bat` depois.
6. Teste no navegador (Playwright) com a IA simulada. Nunca diga que testou no Windows, com o
   Qwen, no GIMP ou no DaVinci.

## O que é
Esteira local e gratuita para editar vídeos para o YouTube no Windows (RX 9070 16 GB,
Ryzen 7 7800X3D). Só Python padrão, FFmpeg, whisper.cpp (Vulkan) e LM Studio com Qwen3-VL 8B
(API compatível com OpenAI, contexto 16384). Interface web local: `interface.bat`.

## Fluxo
- **Edição:** Arquivos (o dono escolhe arquivos, nunca pastas), Roteiro, Vídeo (cortes, duração,
  Abrir no DaVinci), Trilha, Relatório. O primeiro processamento é sempre automático (pré-filtro);
  depois ele escolhe a duração e reprocessa.
- **Publicação:** parte do vídeo final exportado do DaVinci (MP4 H.264): Título, Descrição com
  capítulos, Tags, Legendas pt e en, Thumbnail (finalizada no GIMP).

## Peças
Código em `src/` (o `interface.bat` põe essa pasta no PYTHONPATH). Pastas e arquivos com nomes em
inglês; o código, a tela e os documentos continuam em português.
- `web/`: `index.html` (a tela), server (liga o site), routes (o que cada botão chama), tasks
  (tarefas demoradas), views (o que a tela mostra), actions (ações rápidas), dialogs (janelas e
  programas externos), state (projeto aberto).
- `agents/` (decide com IA): observer, editor, scriptwriter, timing, publisher, subtitles,
  thumbnail (`.ora`).
- `core/`: studio (cada item da tela), project (`.v-project`), profiles (um por canal), versions
  (full, hack, short, mid, long, custom), paths (pastas de cada versão), modes.
- `functions/`: pipeline (monta o vídeo), organizer, transcriber, speech, cuts, rotation,
  soundtrack, music, fcpxml, davinci, chapters.
- `utils/`: common (raiz e `user/`), progress (andamento e cancelar), logger, migration
  (temporário).
- `user/` (só no computador do dono): config.json, profiles, music, cache, logs.
- `pyproject.toml`: nome e versão. `docs/`: CHANGELOG e IDEIAS.

## Regras do dono
- IA só onde é preciso julgamento; o resto é código. Sem mensalidades.
- O editor enxerga o material inteiro antes de cortar. Takes repetidos: ficar com o mais fluido.
- "ééé" longo: separar e marcar para revisão, sem remover.
- Música baixa e simples, igualada pelo volume percebido. Pela onda sonora; a IA só julga o
  clima quando há músicas marcadas para momentos diferentes.
- Vídeos sempre na horizontal: celular marcado como vertical é virado no próprio arquivo.
- Falha da IA mostra o motivo e ⟳; nunca um número inventado no lugar.
- Versões antigas de projeto continuam abrindo; não mover os arquivos delas.
- O repositório é público: nunca versionar `user/`, `config.json`, `cache/`, `saida/`, `logs/`,
  `*.v-project`, `perfis/`, músicas, logo, `estilo/estilo.json` ou `estilo/canal.txt`, nem informações
  do canal ou pessoais do dono.

## Estado atual (01/01/2027)
- v1.37.0 (áudio ajustável por projeto na barra de Arquivos), testada só com IA e Whisper simulados.
- v1.36.0 (faixas de áudio no perfil e barra fixa em Arquivos), testada só com IA e Whisper
  simulados. Falta o dono ver no Resolve se as 6 faixas chegam separadas.
- v1.35.0 (ícone "i" em Modo e Duração, aprovado em imagem; se ficarem as duas linhas do tempo, os nomes serão raw_timeline e final_timeline); v1.34.1 (faixas na lista de duração; o dono preferiu manter as notas como estão; dúvida aberta: manter só uma linha do tempo); v1.34.0 (barra ao criar/abrir projeto; versões vNNN-tipo; saiu a `output/`); v1.33.0 (comparar e trocar take repetido; traço cinza sem nota); v1.32.0 (duração na aba Arquivos, sem a sugestão da IA; aprovada a comparação de takes); v1.31.0 (visual do filtro aprovado pelo dono em imagem; ideia aberta: comparar corte com o trecho que ficou no lugar); v1.30.0 (filtro "Só com fala" e ordem por nota nos cortes; o dono não quis o sem fala já revisado, que saiu); v1.29.1 (erro no progresso ao encurtar); v1.29.0 (nota de 0 a 100 com cor por faixa); v1.28.0 (nota nos cortes; sem fala já revisado); v1.27.1 (tempo escolhido por notas; falta o dono repetir o teste de 2 h); v1.27.0 (pasta `output/` por projeto; DaVinci e GIMP não testados); v1.26.0 (material longo em três níveis; falta teste real); v1.25.8 (roteiro de vídeo longo cabe no contexto; falta o dono confirmar); v1.25.7 (botão do DaVinci no rodapé, como o da pasta); v1.25.6 (um só "Abrir no DaVinci", no menu); v1.25.5 (falha da trilha com corte devolvido); v1.25.4 (`server.py` dividido); v1.25.3 (reorganização das pastas; falta o dono testar no Windows); v1.25.2 (saiu o `config.exemplo.json`); v1.25.1 (saiu a pasta `estilo/`); v1.25.0 (saíram o `editar.bat` e o que só ele usava); v1.24.1 (limpeza); v1.24.0 (caminho das músicas); na v1.23.1, ⟳ com ponto amarelo na Trilha , sobre a v1.22.0 (aba Trilha depois de Vídeo), a v1.21.0 (trilha processada à parte) e a v1.20.0 (cadeado na thumbnail); testadas só com IA
  e Whisper simulados. Falta o dono ver no DaVinci se a música entra em faixa de áudio separada.
- O dono aprovou a tela da v1.19.0 (testar thumbnail, salvar, play, voltar, lápis). Falta testar
  um vídeo real com a tela Sons (momento escolhido pelo Qwen e volume no DaVinci).
- v1.16.1 (regras por elemento; tela inteira e opacidade): falta o dono testar no Windows (janela
  de escolher arquivo) e ver se o Qwen entende as regras.
- O dono confirmou: giro no arquivo, Cancelar, Copiar e decisões nos cortes ao montar de novo.
  Falta confirmar: tags. Perfis: em ajuste conforme o uso dele.
- Pendente, se o dono quiser: tempo personalizado em vídeos curtos (aceitar mm:ss).
- Script do DaVinci não funcionou no teste dele (motivo desconhecido).

## Próximas ideias (não implementar sem pedido)
Cortes por frase na linha do tempo, com o silêncio em trecho próprio (opcional, conversar antes);
Shorts verticais; marcar trechos para gameplay; lives; etiquetas (jogo, série, episódio); modo
gameplay no mesmo repositório; identidade no vídeo (vinheta, marca-d'água). Ver também `docs/IDEIAS.md`.

## Decisões
Anote aqui, com data e uma linha, só o que ainda não está descrito acima. O histórico das
versões está no `docs/CHANGELOG.md`.

- 25/12/2026: tarefa demorada nova usa `common.rodar` e `common.perguntar_ia` (já canceláveis) e
  informa o progresso com `progress.passo`. Sem previsão de término na tela.
- 26/12/2026: ao montar de novo, devolvidos e revisados ficam como o dono decidiu (acima da IA e do
  tempo escolhido); devolvido não precisa ser revisado. Corte nem devolvido nem revisado: a IA decide.
- 26/12/2026: identidade do canal fica no perfil (`user/profiles/<id>/perfil.json`), e o `.v-project` guarda o id.
  Opção nova de estilo entra no perfil.
- 26/12/2026: cada elemento da thumbnail (imagem ou texto) tem `regras` próprias; a IA lê um por vez, só quando
  as regras mudam (`profiles.interpretar`), e o código aplica os valores guardados.
- 26/12/2026: modos de edição ficam neste projeto; a ordem é história, competitivo e edit. O vlog não
  muda. Modo (como cortar) é separado da duração (full, short...).
- 26/12/2026: nas Configurações, só o Salvar grava o formulário; adicionar, trocar e remover arquivo
  valem na hora, sem salvar o resto.
- 27/12/2026: vídeo e trilha são processamentos separados (`functions/soundtrack.py`); música sempre em faixa
  própria (`lane="-1"`).
- 26/12/2026: som tem padrão no perfil e ajuste por vídeo (`.v-project`, cópia feita na criação).
- 27/12/2026: função substituída por outra é removida, sem manter a forma antiga (projetos antigos
  continuam abrindo).
- 30/12/2026: sem pasta `output/` (o dono não usou); tudo fica na versão, em `edicao/vNNN-<tipo>`.
- 01/01/2027: as faixas do perfil só dizem o que o programa ouve (Fala é misturada num áudio só); a
  linha do tempo leva todas. Sem aviso de faixa muda ou ausente (ausente: ouve a primeira).
- 01/01/2027: o perfil é o padrão do áudio; o `.v-project` só guarda `audio` quando o dono muda na barra
  (sem mudança, segue o perfil; trocar de perfil apaga o ajuste).
