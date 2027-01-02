# Video Agent Suite

Abra o `interface.bat`, escolha os arquivos e processe. O resultado fica na pasta dos vídeos,
em `edicao/<versão>/`, com a linha do tempo para o DaVinci Resolve, o roteiro e o relatório.

## Perfis
Logo, textos da thumbnail, sons e texto fixo da descrição ficam em **Configurações**, por perfil.

## Antes de rodar
Abra o `interface.bat` uma vez: se não houver `user/config.json`, ele é criado. Ajuste nele os caminhos
do whisper e os dados do LM Studio. Esse arquivo não vai para o GitHub.

Músicas livres de direitos podem ficar em `user/music/` ou ser adicionadas pela tela.

## Instalação (Windows)
1. Python 3.11 ou mais novo (marque "Add to PATH").
2. FFmpeg no PATH: `winget install Gyan.FFmpeg`
3. whisper.cpp com Vulkan (precisa de Git, CMake, Visual Studio Build Tools e Vulkan SDK):

       git clone https://github.com/ggml-org/whisper.cpp
       cd whisper.cpp
       cmake -B build -DGGML_VULKAN=ON
       cmake --build build --config Release

   Baixe o modelo `ggml-large-v3-turbo.bin` e ajuste os dois caminhos no `user/config.json`.
4. LM Studio: baixe um modelo **com visão** que caiba em 16 GB e ligue o servidor local (porta 1234).
   Aumente o contexto do modelo para pelo menos 16384. Sem IA, use `"usar_ia": false`
   (nesse modo ele só tira os silêncios).
5. Coloque músicas **livres de direitos** na pasta `user/music/`. Umas três já bastam (uma calma,
   uma média e uma agitada).

## Pastas
- `src/`: o programa (`agents` decide com IA, `core` projetos e perfis, `functions` vídeo e áudio,
  `utils` apoio, `web` a tela).
- `user/`: configuração, perfis, músicas, cache e logs. Não vai para o GitHub.
- `docs/`: histórico de versões e ideias.

## No DaVinci Resolve
File > Import > Timeline, escolha o `video/timeline.fcpxml`. Os destaques viram marcadores.
Não mova os arquivos originais nem a pasta de saída antes de importar.

## Cuidados
- Vídeo de celular costuma ter taxa de quadros variável e pode dessincronizar. Converta antes:
  `ffmpeg -i entrada.mp4 -vf fps=60 -c:v libx264 -crf 18 -c:a aac saida.mp4`
- Todos os vídeos de uma mesma edição devem ter a mesma taxa de quadros e resolução.
- Arquivo sem fala entra com até 8 s. Dentro de um arquivo com fala, as partes mudas saem.
- Confira a data e a hora das câmeras: é por elas que a ordem é definida.

## Ainda não faz
Checar enquadramento, B-roll e o modo live (Path of Exile).

## Padrões de Desenvolvimento
O projeto adota a convenção de Conventional Commits:

feat: Novas funcionalidades.

fix: Correções de bugs.

refactor: Melhorias no código sem alteração de funcionalidade.

docs: Atualizações na documentação.
