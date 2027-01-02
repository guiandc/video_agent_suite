# Versões

Para usar uma versão antiga: `git checkout vX.Y.Z`. Para voltar à atual: `git checkout dev`.

## 1.37.0 (01/01/2027)
- Arquivos: um clique no ícone de áudio alterna Fala, Som e Ignorar só naquele projeto; o botão ↺ volta ao do perfil.

## 1.36.0 (01/01/2027)
- Perfil: cada uma das 6 faixas de áudio é marcada como Fala, Som ou Ignorar. Os cortes ouvem só as de Fala.
- A linha do tempo passa a declarar todas as faixas do arquivo para o DaVinci (falta conferir no Resolve).
- Arquivos: Modo, Duração, áudio e Processar numa barra fixa embaixo; o tempo total foi para junto da contagem de vídeos.

## 1.35.0 (31/12/2026)
- Ícone "i" ao lado de Modo e de Duração explica as opções; a lista de duração voltou a mostrar só os nomes.

## 1.34.1 (30/12/2026)
- A lista de duração mostra as faixas: Curto 3 a 7 min, Médio 7 a 15 min e Longo 15 a 25 min. Voltaram os mínimos de material: 4, 10 e 19 min.

## 1.34.0 (30/12/2026)
- Criar e abrir projeto mostram uma barra de progresso.
- As versões passam a se chamar v001-full, v002-mid, com o número na frente. As antigas mantêm o nome.
- Saiu a pasta `output/`: a thumbnail volta a ser editada na pasta da versão e o vídeo final é escolhido pelo botão. As pastas `output/` já criadas não são apagadas.

## 1.33.0 (30/12/2026)
- Corte por take repetido ganhou o botão "Comparar": mostra o trecho cortado ao lado do que ficou no vídeo, com "Usar este no lugar". Para aparecer, reprocesse o vídeo.
- Corte sem nota mostra um traço cinza no canto.

## 1.32.0 (30/12/2026)
- A duração do vídeo passou para a aba Arquivos, ao lado do Modo: Automático, Curto (5 min), Médio (10 min), Longo (20 min) ou Personalizado. Já vale no primeiro processamento.
- Saiu a sugestão de tempo da IA (opção "Recomendado"), o que poupa uma chamada ao modelo.

## 1.31.0 (30/12/2026)
- Novo visual do filtro dos cortes: botão "Todos / Com fala", lista "Ordenar por" (Tempo ou Nota) e seta de crescente ou decrescente.

## 1.30.0 (30/12/2026)
- A lista de cortes ganhou o filtro "Só com fala" e a ordem por maior nota, menor nota ou cronológica.
- Corte sem fala voltou a se comportar como os outros: não vem mais recolhido nem contado como revisado.

## 1.29.1 (30/12/2026)
- Corrigido o erro que interrompia o reprocessamento com tempo escolhido (`TypeError` ao mostrar o progresso).
- O plano das partes aceita resposta incompleta da IA, em vez de descartá-la.

## 1.29.0 (30/12/2026)
- A nota dos cortes vai de 0 a 100 e aparece no canto superior direito, com uma cor por faixa (vermelho, laranja, amarelo, verde, azul, rosa e roxo). Para ver as notas, reprocesse o vídeo.

## 1.28.0 (30/12/2026)
- Na lista de cortes, os trechos cortados pelo tempo mostram a nota dada pela IA.
- Corte sem fala vem marcado como "sem fala", já recolhido e contado como revisado.

## 1.27.1 (30/12/2026)
- Corrigido: o tempo escolhido não era aplicado em vídeos longos (13 min pedidos, 111 entregues). A IA agora dá nota aos trechos e o programa corta os piores até chegar ao tempo.

## 1.27.0 (29/12/2026)
- Pasta `output/` em cada projeto. O GIMP abre o arquivo de lá (o `.xcf`, se você tiver salvo), o script do DaVinci exporta para lá e guarda a cópia `.drp` do projeto, e o vídeo final pode ser usado direto dela.

## 1.26.0 (29/12/2026)
- Material muito longo é processado em três níveis: limpeza por partes, plano do tempo que cada parte merece e encurtamento de cada uma.
- O roteiro passa a ser feito em partes, com as cenas inteiras (substitui o encurtamento de cenas da 1.25.8).

## 1.25.8 (29/12/2026)
- Vídeo longo não estoura mais o contexto do modelo no roteiro: as cenas são encurtadas no pedido à IA. O `roteiro.md` continua completo.

## 1.25.7 (29/12/2026)
- O botão "Abrir no DaVinci" ganhou o visual do botão da pasta do projeto e fica junto dele, no rodapé do menu. Só habilita com um vídeo processado.

## 1.25.6 (29/12/2026)
- "Abrir no DaVinci" passou a ser um botão só, no menu lateral, no fim da seção Edição. Saiu das telas Vídeo e Trilha.

## 1.25.5 (28/12/2026)
- Corrigida a falha da trilha (`KeyError: 'visao'`) depois de devolver ao vídeo um corte sem fala.

## 1.25.4 (28/12/2026)
- O `server.py` foi dividido por assunto em `src/web/`. Nada muda no uso.

## 1.25.3 (27/12/2026)
- Pastas reorganizadas: código em `src/`, documentos em `docs/`, e tudo o que é do usuário em `user/`. Na primeira abertura, o programa move `config.json`, `perfis`, `musicas`, `cache` e `logs` para lá. A versão passa a ficar no `pyproject.toml`.
- Para voltar a uma versão anterior a esta, é preciso devolver esses itens à raiz com os nomes antigos.

## 1.25.2 (27/12/2026)
- Removido o `config.exemplo.json`. Se não existir `config.json`, o programa cria um com os valores iniciais. Um `config.json` existente não muda.

## 1.25.1 (27/12/2026)
- Os valores iniciais de um perfil ficam no próprio programa. Removidos a pasta `estilo/` e a importação do estilo anterior aos perfis. Perfis já criados não mudam.

## 1.25.0 (27/12/2026)
- Removidos o `editar.bat` (edição por linha de comando), o gerador antigo de thumbnail, o texto antigo de título e descrição e os modelos `canal.exemplo.txt`, logo e seta. Tudo se faz pelo `interface.bat`.

## 1.24.1 (27/12/2026)
- Limpeza de código sem uso (importações, uma lista e uma constante que ninguém lia). Nada muda no uso.

## 1.24.0 (27/12/2026)
- Configurações > Sons mostra o caminho do arquivo de cada música, como nos elementos da thumbnail.

## 1.23.1 (27/12/2026)
- Removido o ponto amarelo da aba Trilha; o ícone de não processado já indica a pendência. O ponto no ⟳ continua.

## 1.23.0 (27/12/2026)
- Trilha: o botão virou o ⟳ do topo, como nas outras telas. No lugar dos textos, um ponto amarelo na aba e no ⟳ indica que a trilha falta ou precisa ser refeita.

## 1.22.0 (27/12/2026)
- A aba Sons agora se chama Trilha, fica depois de Vídeo e abre só com o vídeo processado. Ela também tem o botão "Abrir no DaVinci".

## 1.21.0 (27/12/2026)
- A trilha é processada à parte, pelo botão da tela Sons, sobre os cortes prontos. Processar o vídeo não coloca mais música.
- A tela avisa quando os cortes ou as músicas mudam depois da trilha.
- Na linha do tempo, o áudio das gravações e o das músicas saem marcados como faixas diferentes (diálogo e música).

## 1.20.0 (27/12/2026)
- Thumbnail: cadeado ao lado da linha do tempo. Fechado, o ⟳ mantém a imagem e troca só os textos.

## 1.19.0 (26/12/2026)
- Configurações: "Testar thumbnail" fica na seção Thumbnail e testa o que está na tela, sem salvar. O único botão que salva é o Salvar, que agora vale também para os sons do perfil.
- Ao sair do perfil com alterações não salvas, o programa pergunta se quer salvar.
- Botão de play em cada música, na aba Sons e nas Configurações.
- Voltar virou um ícone, e um lápis ao lado do seletor de perfil abre a edição dele.

## 1.18.0 (26/12/2026)
- Seletor de modo na tela Arquivos, salvo no projeto. Por enquanto só Vlog está disponível; Gameplay história, Gameplay competitivo e Edit com música aparecem como "em breve".

## 1.17.0 (26/12/2026)
- Tela Sons: volume geral da música e, para cada uma, usar ou não, o momento (automático, tranquilo, animado, triste, tensão) e se pode repetir. Vale só para o vídeo.
- Configurações > Sons: o padrão do perfil, que os projetos novos copiam. Dá para adicionar, renomear e remover músicas.
- Todas as músicas são igualadas pelo volume percebido. A caixinha "com música" saiu: desmarque tudo para um vídeo sem trilha.

## 1.16.1 (26/12/2026)
- Corrigido o erro "posição que não existe (tela)" ao pedir um elemento na tela inteira.
- A opacidade escrita nas regras (ex.: "50% de opacidade") agora é aplicada.

## 1.16.0 (26/12/2026)
- Cada elemento da thumbnail tem a própria caixa "Regras de aplicação", no lugar do texto único de orientações.
- Textos viraram elementos: dá para ter vários, cada um com fonte, cores, tamanho e regras. Entre aspas sai exatamente igual.
- Cada elemento mostra a miniatura e o caminho original do arquivo, escolhido pela janela do Windows.
- A tabela "O que foi entendido" saiu; o erro de leitura aparece no próprio elemento.
- Perfis anteriores são convertidos sozinhos.

## 1.15.0 (26/12/2026)
- Copiar virou um ícone no canto da própria caixa de texto.
- Página inicial: sem o seletor de perfil; Configurações virou um botão de engrenagem. O perfil é escolhido dentro do projeto, e o próximo projeto começa com o último escolhido.
- Configurações separadas em Perfil, Thumbnail e Descrição do vídeo; Novo, Duplicar e Excluir viraram ícones com explicação ao passar o mouse.
- Corrigido o erro "posição que não existe": o programa entende outras formas que a IA usa (ex.: "superior direito", "direita", "vazio").

## 1.14.0 (26/12/2026)
- Perfil: a thumbnail é descrita num texto de orientações; a IA o lê ao salvar e mostra o que entendeu (posição, tamanho e quando usar).
- A logo virou um elemento da lista. A fonte ganhou tamanho máximo. Contraste e saturação saíram da tela.

## 1.13.0 (26/12/2026)
- Perfis de canal: seletor e Configurações na página inicial, e troca de perfil dentro do projeto.
- Cada perfil tem logo, fonte, cores, regras e posição da frase, contraste, saturação e texto fixo da descrição.
- Elementos extras na thumbnail, com posição, tamanho e quando usar ("sempre" ou uma situação que a IA julga).
- Botão Salvar e testar, que mostra uma thumbnail de exemplo sem usar a IA.
- O estilo que já era usado vira o perfil Padrão.

## 1.12.0 (26/12/2026)
- Ao montar o vídeo de novo, as decisões nos cortes são mantidas: os devolvidos continuam no vídeo e os revisados continuam dentro ou fora, como estavam.

## 1.11.1 (26/12/2026)
- Corrigido o clique no nome do programa, que não voltava à página inicial (desde a v1.8.0).

## 1.11.0 (25/12/2026)
- Publicação: tela de Tags, geradas pela IA e limitadas aos 500 caracteres do YouTube.
- Botão Copiar no título, na descrição e nas tags.
- A descrição na tela já inclui o texto fixo do canal, como vai para o YouTube.

## 1.10.0 (25/12/2026)
- Painel de progresso: etapa, vídeo em análise, lista do que já foi e do que falta, e tempo decorrido.
- Botão Cancelar em todas as tarefas demoradas; a versão pela metade é apagada e o que já foi analisado fica guardado.
- Corrigida a linha de status da tela, que nunca aparecia (inclusive a instrução do DaVinci).

## 1.9.0 (25/12/2026)
- Vídeos de celular marcados como verticais são virados no próprio arquivo, sem perda; botões Girar e Desfazer.
- Thumbnail: a linha do tempo usa o vídeo final direto no navegador, sem gerar miniaturas.

## 1.8.0 (25/12/2026)
- Thumbnail: linha do tempo com o material bruto para escolher o quadro do fundo, mantendo a frase.

## 1.7.0 (25/12/2026)
- Menu em duas etapas: Edição e Publicação.
- A Publicação parte do vídeo final exportado do DaVinci: título, descrição com capítulos, legendas e thumbnail.
- O primeiro processamento faz só o necessário para editar.

## 1.6.0 (25/12/2026)
- Legendas `.srt` em português e inglês, em aba própria, sincronizadas com o vídeo editado.

## 1.5.1 (25/12/2026)
- Duração: o botão Automático também mostra o tempo do vídeo.

## 1.5.0 (25/12/2026)
- O primeiro processamento é um pré-filtro automático; a duração é escolhida depois, na aba Vídeo.
- A aba Vídeo também fica bloqueada até o primeiro processamento.
- A tela é carregada junto com o programa, para não misturar versões depois de atualizar.

## 1.4.0 (25/12/2026)
- Arquivos: minutos selecionados no topo e duração em cada vídeo.
- Vídeo: a lista de cortes começa fechada.
- Antes do primeiro processamento, só Arquivos e Vídeo podem ser abertas.

## 1.3.0 (25/12/2026)
- Cada versão organizada em `video/`, `roteiro/`, `textos/`, `thumbnail/` (com `camadas/`), `relatorio.md` e `_sistema/`.
- Os arquivos de trabalho da thumbnail são apagados depois do uso.
- Versões antigas continuam abrindo como estão.

## 1.2.1 (24/12/2026)
- Thumbnail: removidos os botões de fundo e frase; o ⟳ do topo gera os dois.
- Fundo: quadros nítidos e diferentes dos já usados; a IA escolhe o que explica o vídeo.
- Frase: a IA propõe várias e o programa descarta as repetidas.

## 1.2.0 (24/12/2026)
- Thumbnail: botões para trocar só o fundo ou só a frase; o fundo novo vem de um momento ainda não usado.
- O fundo é extraído na resolução original do vídeo.
- Logs do programa, pela palavra "logs" ao lado da versão.

## 1.1.0 (24/12/2026)
- Menu de versões do projeto, com prefixo (`full`, `rec`, `short`, `mid`, `long`, `custom`), data e duração.
- Sugestão de tempo automática, considerando todo o material, com ⟳ quando falha.
- Faixas: curto 3–7, médio 7–15, longo 15–25 min. Removido o botão de pedir sugestão.

## 1.0.0 (24/12/2026)
- Primeira versão numerada: interface com projetos, cortes, duração e thumbnail para o GIMP.
- Os vídeos brutos não são mais movidos para `processados/`.
- Número da versão visível na interface.
