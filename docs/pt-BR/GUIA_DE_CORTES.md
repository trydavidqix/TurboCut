# Como escolher e editar boas cenas

Abra **Configurações → Cenas de referência** no TurboCut. Reproduza as cenas marcadas como **Aproveitar** e **Descartar**. Cada uma traz o intervalo no vídeo original, a evidência que sustenta a decisão e a orientação de edição. Os MP4 locais preservam o enquadramento do original para você poder comparar onde enquadraria a versão vertical.

## Decisão em três passos

1. **Ache o que acontece.** Procure uma jogada concluída, uma descoberta visual, uma reação com causa identificável, uma história com desfecho ou uma dica que chega a um resultado utilizável. Chat, música e volume ajudam a localizar candidatos. Veja ou ouça o que aconteceu antes de descrever a cena.
2. **Marque início e fim.** Comece na primeira fala ou imagem que deixa claro o que está em jogo. Mantenha a tentativa e o resultado. Termine quando a primeira reação ou a frase final terminar. Se precisar encurtar, tire apresentação, espera e repetição do começo. Respeite os limites do trabalho.
3. **Revise o corte vertical.** Confira o rosto e o elemento que comprova a cena, como placar, objeto, botão ou cursor. Quando os dois importam, preserve-os com enquadramento ou layout dividido. Mantenha as legendas sincronizadas e fora das áreas importantes. Escreva um gancho curto e verdadeiro que cria curiosidade sem revelar o desfecho.

## O que vale observar

| Tipo de vídeo | Aproveite quando | Descarte na seleção automática quando |
|---|---|---|
| Gameplay | Dá para ver a tentativa e a mudança de estado, como um objetivo concluído ou um placar que vira. A reação ajuda a mostrar por que importou. | Há apenas menu, carregamento, transição, montagem sem resultado claro ou reação cuja causa ficou fora do corte. |
| Conversa ou podcast | A audiência entende a pergunta ou premissa e recebe uma resposta concreta, uma descoberta ou um desfecho. | O trecho é só saudação, depende de contexto ausente, repete outro corte ou termina antes de a pessoa concluir. |
| Tutorial | A pergunta é clara, os passos cabem no corte e o espectador vê a opção ou o resultado. | É uma vinheta, lista de tópicos ou promessa de uma demonstração que nunca entra no intervalo. |
| Acontecimento visual | Os quadros mostram o estado inicial, a mudança e o resultado mesmo sem fala. | Música alta, corte rápido ou imagem bonita são a única evidência. |
| Live | A causa e a reação já aconteceram. Se o trecho acaba antes do resultado, espere pela próxima janela. | Tem só pico no chat, agradecimento rotineiro, propaganda ou clipe repetido. |

Na **busca por um momento**, procure a descrição pedida. Um momento comum pode ser a resposta certa. Para busca por movimento visual, use um provedor que aceite quadros. Sem quadros, confirme a ocorrência pelas palavras faladas.

Em **Referências que você enviou**, use as anotações dos Shorts e TikToks para praticar. Em partidas competitivas, preserve placar, cronômetro e o primeiro instante em que o resultado fica claro. Em desafios longos, mantenha a premissa e os marcos que provam o avanço. Quando a facecam é a graça do corte, mantenha a causa visível antes de abrir o plano da reação. Se a transmissão repetir a jogada, escolha a versão que melhor mostra a ação inteira.

## Como o agente usa os exemplos

O TurboCut inclui exemplos anotados nos pedidos ao diretor de IA em vídeos, busca de um momento e revisões de lives. Codex, Claude Code, Antigravity e APIs recebem a orientação editorial quando selecionados nessas funções. O agente deve buscar no vídeo atual o mesmo **tipo de evidência**, com seus próprios tempos, título e palavras. Ele recebe as anotações junto ao material do trabalho atual. Os pesos dos modelos permanecem sob controle dos provedores.

Para as referências enviadas por você, o diretor recebe orientações de edição selecionadas a partir da revisão. Os vídeos de referência e as anotações individuais ficam na sua biblioteca local. As orientações das referências ficam disponíveis para a seleção automática e a revisão de lives.

O motor local continua a usar som, fala e chat pelos mecanismos que já oferece. Use o catálogo para revisar suas sugestões, especialmente quando o acontecimento só pode ser visto.

## Preparar a biblioteca em outra instalação

Na pasta do TurboCut, rode `python tools/scene_lab.py` com seu ambiente Python preparado. O comando baixa os originais autorizados, verifica tamanho e SHA-256 e gera os MP4 em `data/editorial/cenas`, ou na pasta correspondente se você usa `TURBOCUT_DATA`. Use `--originais CAMINHO` para aproveitar uma cópia local já baixada. Os créditos ficam junto aos MP4 em `CREDITOS.md`.

Para acrescentar um exemplo, escolha uma fonte com permissão de uso, registre autor, licença e URL, assista ao original, confirme início e fim e descreva a evidência em palavras próprias. Inclua também casos que pareçam bons pelo som ou pelo tema e que falhem na revisão. A biblioteca é material de avaliação. Use vídeos próprios ou autorizados para publicar.

Para completar o download de uma referência já listada, guarde o MP4 em `data/users/u_local/referencias-enviadas` na instalação local. Use o nome `tiktok-ID.mp4` ou `youtube-ID.mp4`, com o ID que aparece no fim do link original. Reabra **Cenas de referência** para carregar a prévia.
