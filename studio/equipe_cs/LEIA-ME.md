# Equipe de CS2 do TurboCut
Os agentes leem estes arquivos **a cada uso**: mudou o texto, já vale no próximo minuto analisado, sem reiniciar.

```
Todos usam o Codex (GPT-6.3 Astra; Olheiro 1 com GPT-6.1 Terra); o Gemini é reserva.

gravação Tela_*.mp4 ─ 1 minuto por vez
  ├─ Olheiro 1 ─┐
  └─ Olheiro 2 ───┴─ os dois viram → segue
                                     só um viu → Conferente → dúvida → Juiz
  Ouvinte (no PC, sem IA): transcreve o microfone do David e marca as reações
  Editor: começo, fim, fatos e nota
  Titulista: título, gancho, descrição, hashtags
  Revisor: confere com os fatos e corrige
  → corte pronto
```
- `sistema.md`: regras de todos. `agentes/`: a missão de cada um. `conhecimento/`: o que eles estudam. `equipe.json`: modelo e reservas de cada agente.
- Se Editor, Titulista ou Revisor falharem, o corte sai do mesmo jeito, com o texto do Olheiro. Nenhuma eliminação se perde por causa de texto.
- Só entra em ação em CS. Os outros jogos seguem no fluxo comum.
