# Esteira de vlogs, versão 1

Arraste a pasta do vlog no `editar.bat`, ou rode `python esteira.py C:/vlogs/dia1`.
Os arquivos são ordenados pela data de gravação. O resultado fica em `saida/<data_hora>/`:
`video/timeline.fcpxml` (ordem do roteiro), `video/timeline_cronologica.fcpxml` (para comparar),
`roteiro/`, `textos/`, `legendas/` (português e inglês), `thumbnail/` (com as camadas), `relatorio.md` e a música em `video/musicas/`.

## Perfis
Na página inicial da interface, escolha o perfil do canal ou clique em **Configurações** para
criar e editar: orientações da thumbnail (em texto), elementos como logo e moldura, fonte e o
texto fixo da descrição. O projeto guarda o perfil usado.

Os perfis ficam em `perfis/`, só no seu computador: **faça cópia dessa pasta**. Na primeira vez,
o perfil Padrão é criado a partir de `estilo/`; depois disso, a interface usa só `perfis/`.
O `editar.bat` (linha de comando) continua usando os arquivos de `estilo/`.

## Arquivos obrigatórios (crie antes de rodar)

Eles guardam os dados do seu computador e a identidade do seu canal, por isso não vão para
o GitHub. Copie cada modelo, renomeie tirando o `.exemplo` e ajuste.

| Modelo | Crie | Para que serve | Sem ele |
|---|---|---|---|
| `config.exemplo.json` | `config.json` | Caminhos do whisper e dados do LM Studio | Não roda |
| `estilo/estilo.exemplo.json` | `estilo/estilo.json` | Regras, cores e posições da thumbnail | Para na thumbnail |
| `estilo/canal.exemplo.txt` | `estilo/canal.txt` | Texto fixo de toda descrição | Sai sem o texto fixo |
| `estilo/elementos/logo.exemplo.png` | `estilo/elementos/logo.png` | Sua logo (PNG transparente) | Thumbnail sem logo |
| `estilo/elementos/seta.exemplo.png` | `estilo/elementos/seta.png` | Seta opcional (PNG transparente) | Thumbnail sem seta |
| `musicas/README.md` (instruções) | 3 ou mais músicas em `musicas/` | Música de fundo | Vídeo sem música |

No PowerShell, dentro da pasta do projeto, **somente na primeira vez** (sobrescreve o que existir):

    Copy-Item config.exemplo.json config.json
    Copy-Item estilo/estilo.exemplo.json estilo/estilo.json
    Copy-Item estilo/canal.exemplo.txt estilo/canal.txt
    Copy-Item estilo/elementos/logo.exemplo.png estilo/elementos/logo.png
    Copy-Item estilo/elementos/seta.exemplo.png estilo/elementos/seta.png

## Instalação (Windows)
1. Python 3.11 ou mais novo (marque "Add to PATH").
2. FFmpeg no PATH: `winget install Gyan.FFmpeg`
3. whisper.cpp com Vulkan (precisa de Git, CMake, Visual Studio Build Tools e Vulkan SDK):

       git clone https://github.com/ggml-org/whisper.cpp
       cd whisper.cpp
       cmake -B build -DGGML_VULKAN=ON
       cmake --build build --config Release

   Baixe o modelo `ggml-large-v3-turbo.bin` e ajuste os dois caminhos no `config.json`.
4. LM Studio: baixe um modelo **com visão** que caiba em 16 GB e ligue o servidor local (porta 1234).
   Aumente o contexto do modelo para pelo menos 16384. Sem IA, use `"usar_ia": false`
   (nesse modo ele só tira os silêncios).
5. Coloque músicas **livres de direitos** na pasta `musicas/`. Umas três já bastam (uma calma,
   uma média e uma agitada). A escolha é feita pela onda sonora, sem IA.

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
Checar enquadramento, B-roll, legendas e o modo live (Path of Exile).

## Padrões de Desenvolvimento
O projeto adota a convenção de Conventional Commits:

feat: Novas funcionalidades.

fix: Correções de bugs.

refactor: Melhorias no código sem alteração de funcionalidade.

docs: Atualizações na documentação.
## Interface
Dê dois cliques em `interface.bat`. Selecione os vídeos (Ctrl+clique), clique em "Gerar tudo" e peça ajustes
em cada item. Os vídeos continuam onde estão,
e o resultado fica em `edicao/`; importe o `video/timeline.fcpxml` no DaVinci Resolve.
