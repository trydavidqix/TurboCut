# TurboCut e Cortador Automático v2.0.8

> Documento histórico, de antes deste repositório. A suíte de testes citada não faz parte dele; os testes atuais estão em [`tests/`](../../tests).

[Read in English](COMPARISON.en.md)

A referência recuperada do histórico é o **Cortador Automático, do Gabriel Workspace**, versão **2.0.8** observada no Windows com a identificação de build `85d15ef`. O GitHub exibe `b064f4e` na tag pública. A comparação usa o comportamento observado na instalação, o painel Pro e a documentação pública da versão. [Repositório oficial](https://github.com/gabrielworkspace/cortador-automatico) · [Versão 2.0.8](https://github.com/gabrielworkspace/cortador-automatico/releases/tag/v2.0.8) · [Manual da versão](https://github.com/gabrielworkspace/cortador-automatico/blob/v2.0.8/LEIA-ME.txt)

| Recurso | Cortador Automático 2.0.8 | TurboCut nesta pasta |
|---|---|---|
| Cortes de vídeos sem IA externa | Motor local usa transcrição, áudio e sinais de jogo. | Novo **Motor local** combina áudio e palavras do idioma selecionado. O teste roda o processamento e grava MP4 sem chamada a provedor ou ASR remoto. |
| Lives e chat | Usa sinais do áudio e chat compatível para detectar momentos. Tem captura manual com C. | O motor local usa os sinais disponíveis e o atalho **C**. O chat público pode ser desativado por criador para novas gravações. Há monitoramento por criador, retomada de gravação e revisão opcional em lotes. |
| Momento por descrição | Busca por pedido no modo Pro. | Busca pelo texto falado no motor local. Com IA visual, usa quadros com horário e exige uma evidência dentro do intervalo final. Em um teste com um objeto em um vídeo sintético, o MP4 contém o quadro selecionado. |
| IA por assinatura ou chave | O painel Pro oferece Gemini incluído e aceita chaves próprias de Claude e OpenAI. | APIs configuráveis, Ollama, LM Studio, Codex CLI, Claude Code e Antigravity CLI (`agy`). Codex aceita quadros. O executável real `agy` 1.5.27 devolveu JSON estruturado pelo adaptador do TurboCut no Windows. |
| Abertura e formato | Texto de abertura de quatro segundos no Pro, com controles de estilo e quebra de linha. | Duração ajustável, cor, posição, captura 9:16, modelos reutilizáveis e quebra de linha explícita no texto da abertura. |
| Legendas | Transcrição local e correção ou remoção de palavras. | Transcrição em português, inglês ou árabe, revisão por palavra com preservação dos horários e tradução opcional com IA. A exclusão de uma palavra e a nova renderização passaram no teste. |
| Trecho no formato original | Exporta o trecho da live em paisagem. | Download do trecho nas dimensões da fonte quando a mídia está disponível. O teste verifica dimensões, duração e acesso restrito ao dono do corte. |
| SEO e postagem | Gera texto para publicação no Pro, com opções de cópia por rede. | Copia texto por rede. A fila também agenda e envia clipes direto para YouTube, Instagram e TikTok por contas conectadas. A suíte cobre os três fluxos com respostas simuladas das plataformas. |
| Perfis de CPU e GPU | Tem perfis de desempenho e pode usar AMD AMF. | Perfis leve, equilibrado e qualidade para o FFmpeg, com CPU, Intel QSV, NVIDIA NVENC e AMD AMF. O teste cobre configuração e seleção com fallback. A velocidade do AMF não foi medida neste computador. |
| Lista, prévia e corte manual | Prévia, seleção de resolução, ajuste de foco, recorte de tempo e ordenação. | Prévia de links e arquivos, resolução máxima até 4K, enquadramento, ajuste do intervalo e ordenação por nota ou início do trecho. |
| Áudio e vídeo | A versão anuncia compensação de áudio e quadros e sincronização de live por sequência. | A captura mantém a posição das partes e mede diferença entre os relógios de áudio e vídeo. Os testes verificam cortes precisos, intervalos HLS e recuperação de gravações. |
| Webcam e layout | Estima a posição da câmera com sinais visuais. | Usa detecção local, ajuste manual e verificação por IA quando disponível. Há limpeza da imagem para gameplay e um layout de podcast que alterna entre enquadramentos. |
| Abertura sem silêncio e seleção de trechos | Anuncia corte do silêncio de abertura e exclusão de trechos rotineiros. | O motor local encurta uma abertura silenciosa quando há fala ou som dentro dos limites do corte. Filtra frases comuns de anúncio e agradecimento a Pix, inscrições e raids. A busca explícita pode encontrar esses momentos. |
| Canais, trabalhos e isolamento | O manual descreve o uso local por operador. | Áreas por criador, filas que alternam por usuário, contas e controle de acesso em instalações compartilhadas. A suíte verifica as permissões e o tratamento de uploads em partes. |
| Atualização e exclusão | Anuncia atualização pelo aplicativo e exclusão de projetos pela lista. | O TurboCut oferece atualização pelo painel, habilitação opcional de atualização automática e exclusão de vídeos, cortes e dados pela interface, com testes de atualização e permissões. |
| Reaproveitamento da transcrição | Pode reaproveitar o texto do mesmo vídeo. | O motor local reaproveita a transcrição no mesmo usuário quando coincidem o áudio, o modelo de fala e o intervalo. O teste processa uma segunda entrada sem executar o reconhecedor novamente. |
| Progresso de download | Exibe velocidade, bytes restantes e previsão. | O painel acompanha áudio, vídeo em segundo plano e trechos em paralelo. Para cada transferência, mostra tamanho e previsão quando conhecidos. Pode mostrar o avanço na linha do tempo do trecho HLS pelo FFmpeg. |
| Instalação | Instalador para Windows com fluxo para preparar os componentes. | Assistente gráfico em português e inglês com escolha da pasta. Prepara dependências e o modelo de fala, e cria atalho no menu Iniciar. Também há instalação por script, manual e Docker. |

O TurboCut amplia o fluxo de publicação com envio agendado, o uso de diferentes provedores com CLIs e a operação por criador com recuperação de gravações. Os testes abaixo demonstram esses comportamentos no TurboCut. Não houve um ensaio com a mesma seleção de transmissões nos dois produtos para comparar precisão, velocidade, qualidade visual ou consumo.

- Busca visual e arquivo exportado em test_video_search.py.
- Motor local, edição de legendas e exportação original em test_local_highlights.py.
- Recuperação da gravação, rede social, permissões e fila em tests/run.py.
- Modelos e amostras usadas na transcrição em [ASR_MODELS.md](../ASR_MODELS.md).

## Diferenças ainda abertas

O instalador gráfico baixa as dependências e o modelo na primeira instalação. A validação de IPv6 em condições de perda continua pendente. O reaproveitamento entre importações está disponível para o motor local. A escolha de chat é salva por criador e vale para as gravações seguintes. As modalidades comerciais do painel Pro, incluindo franquias mensais e a assinatura que oferece Gemini, pertencem ao serviço da referência.

## Licenças

O código da referência tem licença MIT, e seus termos de marca reservam o nome e o logotipo. As funcionalidades acima foram implementadas na estrutura do TurboCut sem incorporar arquivos, imagens, textos de interface ou marca da referência. As licenças de código, fontes e modelos do TurboCut estão no [README](../../README.pt-BR.md) e em [ASR_MODELS.md](../ASR_MODELS.md). [Licença da referência](https://github.com/gabrielworkspace/cortador-automatico/blob/v2.0.8/LICENSE) · [Política de marca da referência](https://github.com/gabrielworkspace/cortador-automatico/blob/v2.0.8/MARCA.md)
