# Auditoria de engenharia

> Documento histórico, de antes deste repositório. A suíte de testes citada não faz parte dele; os testes atuais estão em [`tests/`](../../tests).

[Início](../../README.pt-BR.md) · [Registro original em inglês](AUDIT.md) · [Medições](../PERFORMANCE.md)

## Resultados de 9 de dezembro de 2026

| Área | Alteração verificada |
|---|---|
| Codex, Claude Code e Antigravity | O adaptador fecha os objetos do esquema JSON para o Codex, lê a resposta final e filtra configurações e erros herdados. Codex e Claude Code executaram contra respostas controladas em loopback. O caso de Antigravity usou uma CLI simulada. |
| Dependências | Pillow foi atualizado após a consulta a avisos publicados para a versão instalada. A versão mínima do Python é 3.11. A consulta cobriu pacotes Python; a alcançabilidade de cada aviso no TurboCut, binários de CLI e pacotes do sistema ficaram fora da medição. |
| Cancelamento de renderização | Uma tentativa atrasada só publica arquivos e aciona a postagem se a identidade e o estado dela ainda forem válidos. O teste solta um render atrasado após o cancelamento e verifica ambos os efeitos. |
| Upload | O servidor limita o tamanho restante por conta, reserva espaço para partes, serializa o envio final e retira da fila um trabalho cuja movimentação do arquivo falhe. |
| Busca de um momento | A busca considera o áudio transcrito e, com modelo de IA compatível, quadros com horário. O intervalo precisa incluir o horário da evidência apresentada. |
| Abertura do corte | A animação, o texto e o emoji passaram a usar o mesmo instante de encerramento. |
| Câmera do streamer | O cálculo encontrou a caixa esperada de 160×284 na amostra vertical, saindo de 160×276. |
| Limites e armazenamento | Há verificações de modelo de fala ausente e de concorrência. A verificação de gravação em disco usa um arquivo temporário com nome único. Intervalos vazios são rejeitados. |
| Encoder | Foi adicionado suporte explícito a NVENC, com sondagem e fallback para CPU. |

A rodada final da auditoria anterior passou em 76 grupos. O teste no navegador usou um vídeo sintético de 24,1 segundos, reconhecimento local em inglês e uma resposta visual simulada para uma figura vermelha no segundo 6. O corte exportado tinha H.264 em 1080×1920, áudio AAC e duração de 16 segundos. Na transcrição, o modelo confundiu “red square” com “head square”. O teste cobriu foco pelo teclado e uma janela de 390 pixels. [Relatório de testes](TEST_REPORT.md)

No computador testado, a detecção de câmera teve mediana de 0,7112 s antes e 0,6480 s depois. No mesmo corte de 10 s, o tempo mediano de renderização foi de 1,767 s por CPU e 1,671 s por NVENC. Os arquivos tiveram aproximadamente 3,1 MB e 9,3 MB. O uso de memória de vídeos longos, a capacidade em produção e a qualidade visual equivalente ficaram fora dessas medições. [Detalhes do ambiente e dos ensaios](../PERFORMANCE.md)

## Evolução de 10 de dezembro de 2026

O português do Brasil é o idioma inicial do navegador. A escolha de inglês fica no cookie de preferência. As páginas respondem com o cabeçalho de idioma, e o identificador de cache distingue as duas versões. O painel oferece transcrição em português, edição por palavra e exportação original. [Modelo de fala e licença](../ASR_MODELS.md)

Um teste no navegador enviou um vídeo sintético de 32,44 s com fala em português e buscou “legendas em português do Brasil” usando o motor local. O painel retornou um corte de 25,44 s em 1080×1920 com áudio. A alteração de uma palavra apareceu no editor após a nova renderização. A opção de exportar o original baixou um MP4 com dimensões de 640×360, áudio e duração de 25,43 s. A cópia para YouTube e Instagram devolveu textos diferentes.

A rodada de localização de `python tests/run.py` no Windows passou em 78 grupos, com 1.739 verificações contabilizadas. Os testes cobrem isolamento do áudio reutilizado, recorte, temporização das legendas, cache por idioma, configuração do renderizador e estado após o cancelamento. O script de preparação Windows foi executado com Python, FFmpeg e modelo de fala já instalados. [Comparativo e verificação por recurso](COMPARATIVO.md)

### Instalador, transferências e Antigravity

O instalador NSIS concluiu uma instalação limpa numa pasta temporária, criou um ambiente Python e baixou o modelo de fala em português. O assistente gráfico foi aberto em português. Em outra instalação, o painel abriu com HTTP 200 e o modelo em português pronto. Duas execuções do lançador usaram o mesmo servidor. O teste foi feito em Windows x64, com Python e FFmpeg já disponíveis. [Instalador do Windows](../pt-BR/INSTALADOR_WINDOWS.md)

Os testes de downloads verificam o recebimento de passos por faixa, a leitura do avanço do FFmpeg, o acompanhamento por tamanho de arquivo, os downloads paralelos no painel e a remoção dos indicadores no fim. No navegador, um cenário controlado mostrou vídeo a 32% com velocidade e previsão, e trecho a 41% com a velocidade medida.

A suíte completa desta rodada passou em **79 grupos**, com **1.745 verificações contabilizadas**.

O Antigravity CLI **1.5.27** foi instalado pelo WinGet e executado pelo adaptador do TurboCut em modo não interativo. O prompt sintético retornou o objeto estruturado `{"ok": true}` e contagens de tokens.

## Trabalho de engenharia pendente

- Ler PCM e escrever checkpoints de trabalhos longos em blocos com memória limitada.
- Propagar o cancelamento para downloads e encodes em execução e medir o prazo de encerramento.
- Montar uma amostra anotada de fala, jogos, áudio, chat e eventos visuais para comparar taxa de acerto, falsos positivos e precisão do intervalo.
- Estender a busca por quadros a links compridos e verificar candidatos próximos dos limites entre blocos.
- Automatizar a suíte nos sistemas suportados, com SQLite e PostgreSQL.
- Evoluir os módulos mais extensos e verificar concorrência, reinício e acessibilidade em mais dispositivos. [Plano original](IMPROVEMENT_PLAN.md)
