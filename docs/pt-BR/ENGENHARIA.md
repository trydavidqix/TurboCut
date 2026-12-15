# Funcionamento, jogos e testes

[Início](../../README.md) · [Arquitetura em inglês](../../ARCHITECTURE.md)

## Do vídeo ao corte

1. O servidor valida o link ou arquivo, verifica o usuário e insere o trabalho na fila. Arquivos grandes podem ser enviados em partes.
2. O FFmpeg extrai o áudio em PCM mono a 16 kHz. O TurboCut obtém a transcrição pelo modelo de fala escolhido ou pela trilha de palavras do YouTube quando ela cobre o intervalo pedido. O reconhecimento pode usar um serviço de transcrição separado, exceto no motor local.
3. O motor local procura mudanças de energia do áudio, termos de reação e atividade do chat quando existe. No diretor de IA, o provedor recebe uma transcrição com horários. A busca visual pode enviar até 24 quadros por janela e precisa de uma evidência dentro do corte.
4. FFmpeg, Pillow e as legendas ASS produzem o corte. Os arquivos são preparados antes de aparecerem na biblioteca. A edição das legendas volta a renderizar o trecho com os horários originais.
5. O navegador acompanha o processamento por `/api/sync`. Cada corte pronto pode ser baixado, corrigido ou enviado para a fila de publicação.

Em lives, o gravador mantém um buffer com vídeo e áudio por horário. Marque um corte com **C** ou pelo painel. A revisão em lotes aceita um modelo visual para escolher momentos com base em quadros e transcrição. O gravador opcional pode manter a captura enquanto o aplicativo é reiniciado.

## Jogos

Defina o jogo em **Configurações do streamer**. O catálogo de jogos em `studio/games.py` ajuda a identificar títulos, sugerir marcações e definir instruções de IA. A análise de chat conta mensagens e usuários quando a plataforma fornece esses dados. O layout **Gameplay** enquadra a webcam com base em detecção e ajustes manuais.

Para uma live de lançamento, experimente cortes de 15 a 60 segundos, buffer de 10 minutos e limite de quatro cortes por hora. Use uma nota mínima mais baixa se quiser revisar mais opções. `TURBOCUT_LIVE_AI_TIMEOUT` limita o tempo de espera por resposta de IA. Veja nomes de campos e exemplos em [Gaming mode](../../GAMING.md).

## Estado e testes

Contas, sessões e uso de IA ficam em SQLite ou PostgreSQL. Os arquivos de cada usuário ficam em sua própria pasta. Em modo compartilhado, a sessão identifica o dono das tarefas. O servidor usa contadores em memória para sincronizar o painel, então um diretório de dados deve ter um processo de aplicativo responsável por ele.

Execute `python tests/run.py` para iniciar um servidor com data e porta isoladas. A suíte cobre permissões, limites, filas, renderização, recuperação da live, rotas de publicação, busca visual, motor local e troca de idioma. Os testes com serviços externos usam respostas simuladas.

Na auditoria anterior, a detecção de webcam em entradas sintéticas teve mediana 8,9% menor. Na amostra de renderização de dez segundos, NVENC teve mediana 5,4% menor que a CPU e produziu um arquivo de cerca de três vezes o tamanho. Os números valem para as amostras e a máquina descritas no relatório.

- [Auditoria de engenharia, testes e desempenho](AUDITORIA.md)
- [Plano de melhorias](../../IMPROVEMENT_PLAN.md)
- [Medições de desempenho](../../PERFORMANCE.md)
- [Relatório de testes da auditoria anterior](../../TEST_REPORT.md)
- [Guia para contribuir](../../AGENTS.md)
