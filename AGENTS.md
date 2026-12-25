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
4. **Toda mudança de código gera versão:** atualize `VERSAO` e `CHANGELOG.md` (correção: 0.0.1;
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
  Abrir no DaVinci), Relatório. O primeiro processamento é sempre automático (pré-filtro);
  depois ele escolhe a duração e reprocessa.
- **Publicação:** parte do vídeo final exportado do DaVinci (MP4 H.264): Título, Descrição com
  capítulos, Legendas pt e en, Thumbnail (finalizada no GIMP).

## Peças
- `interface.py` e `interface.html`: a tela. `esteira.py`: monta o vídeo.
- `agentes/`: estudio (cada item da tela), projeto (`.v-project`), versoes (full, hack, short,
  mid, long, custom), caminhos (pastas de cada versão), cortes, cortador, fala, tempo,
  roteirista, publicacao, legendas, camadas (thumbnail `.ora`), giro, andamento (progresso e
  cancelar), registro (logs).

## Regras do dono
- IA só onde é preciso julgamento; o resto é código. Sem mensalidades.
- O editor enxerga o material inteiro antes de cortar. Takes repetidos: ficar com o mais fluido.
- "ééé" longo: separar e marcar para revisão, sem remover.
- Música escolhida pelas ondas sonoras, baixa e simples.
- Vídeos sempre na horizontal: celular marcado como vertical é virado no próprio arquivo.
- Falha da IA mostra o motivo e ⟳; nunca um número inventado no lugar.
- Versões antigas de projeto continuam abrindo; não mover os arquivos delas.
- O repositório é público: nunca versionar `config.json`, `cache/`, `saida/`, `logs/`,
  `*.v-project`, músicas, logo, `estilo/estilo.json` ou `estilo/canal.txt`, nem informações
  do canal ou pessoais do dono.

## Estado atual (25/12/2026)
- v1.10.0. Testada só com IA e Whisper simulados. Falta testar no Windows: v1.9.0 (MP4 H.264 na
  linha do tempo, giro no arquivo) e v1.10.0 (Cancelar; se o LM Studio para de gerar ao cancelar).
- Pendente, se o dono quiser: tempo personalizado em vídeos curtos (aceitar mm:ss).
- Script do DaVinci não funcionou no teste dele (motivo desconhecido).

## Próximas ideias (não implementar sem pedido)
Manter cortes devolvidos ao reprocessar; botões de copiar e tags;
Shorts verticais; marcar trechos para gameplay; lives. Ver também `IDEIAS.md`.

## Decisões
Anote aqui, com data e uma linha, só o que ainda não está descrito acima. O histórico das
versões está no `CHANGELOG.md`.

- 25/12/2026: tarefa demorada nova usa `comum.rodar` e `comum.perguntar_ia` (já canceláveis) e
  informa o progresso com `andamento.passo`. Sem previsão de término na tela.
