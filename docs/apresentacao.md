# TurboCut — apresentação

<p align="center"><img src="../web/brand/logo.svg" alt="TurboCut" width="360"></p>

## Em uma frase

**Você joga e faz live; o TurboCut entrega os cortes verticais prontos para postar.**

## O problema

Uma live de 4 horas tem uns poucos minutos que valem um Short ou um TikTok. Achar esses minutos, cortar em 9:16,
legendar e escrever título leva mais tempo do que a própria live.

## A solução

1. **Entrada** — vídeo enviado, link do YouTube/Twitch/Kick, live em andamento ou as gravações verticais do OBS.
2. **Encontrar** — o motor local transcreve e procura os momentos; o diretor de IA (opcional) olha quadros e fala.
   No CS2, o TurboCut lê o registro de eliminações do jogo e acha cada kill.
3. **Conferir** — uma equipe de agentes confere se a kill é mesmo sua, define começo e fim, escreve título,
   gancho e hashtags e revisa tudo contra os fatos.
4. **Entregar** — corte 9:16 com legenda animada, facecam enquadrada e texto de publicação pronto.

## Destaques

| | |
|---|---|
| Sem IA, sem custo | Motor local roda tudo na máquina |
| Qualquer IA | APIs (Gemini, OpenAI, Claude, Groq…) ou CLIs (Codex, Claude Code, `agy`) |
| Feito para gameplay | Fluxo de CS2 com uma kill por corte |
| Rápido | FFmpeg com NVENC/QSV/AMF |
| Privado | Gravações e chaves ficam no seu PC |

## Demonstração

![Painel do TurboCut](img/panel.png)

| Hype | Limpo | Bounce |
|---|---|---|
| ![Hype](../web/brand/demo-hype.jpg) | ![Limpo](../web/brand/demo-clean.jpg) | ![Bounce](../web/brand/demo-bounce.jpg) |

Vídeos: [hype](../web/brand/demo-hype.mp4) · [limpo](../web/brand/demo-clean.mp4) · [bounce](../web/brand/demo-bounce.mp4)

## Começar

Veja [instalação e configuração no README](../README.pt-BR.md#instalação).
