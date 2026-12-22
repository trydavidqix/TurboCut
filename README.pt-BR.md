<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="web/brand/logo-light.svg"><img src="web/brand/logo.svg" alt="TurboCut" width="420"></picture></p>

<p align="center"><b>Cortes verticais automáticos das suas lives e gravações, com legenda e título prontos.</b></p>

<p align="center">
  <a href="docs/apresentacao.md">Apresentação</a> ·
  <a href="docs/index.html">Página do projeto</a> ·
  <a href="README.md">English</a>
</p>

---

## O que é

O **TurboCut** pega vídeos longos, transmissões ao vivo (YouTube, Twitch e Kick) e gravações locais do OBS e
transforma em **cortes verticais 9:16** com legendas animadas, título, gancho e hashtags. Roda no seu PC, num
painel local no navegador. Funciona sem chave de IA (motor local) ou com o provedor de IA que você preferir.

Este fork foi ajustado para criador de gameplay: tem um fluxo de **Counter-Strike 2** que lê o registro de
eliminações do próprio jogo nas gravações verticais (`Tela_*.mp4`) e monta um corte por kill, com uma "equipe" de
agentes de IA que confere, edita e escreve o título de cada corte.

> Baseado no [PeakCut](https://github.com/haziqahmedqasmi/peakcut) (MIT). Veja [NOTICE.md](NOTICE.md).

## Capturas

![Início](docs/img/home.png)

| Painel | Em alta |
|---|---|
| ![Painel](docs/img/panel.png) | ![Em alta](docs/img/trends.png) |

<p align="center"><img src="docs/img/clip.gif" alt="Exemplo das legendas animadas num corte vertical" width="220"></p>

<sub>As contas, campanhas e números das imagens são inventados.</sub>

## Recursos

- **Cortes automáticos** de vídeos enviados, links e lives em andamento.
- **Legendas animadas** com várias fontes e modelos, edição palavra por palavra.
- **Motor local sem IA**: transcrição e busca de momentos na própria máquina (sherpa-onnx).
- **Diretor de IA** opcional: Gemini, OpenAI, Grok, Groq, OpenRouter, Claude, DeepSeek, Mistral, Ollama,
  LM Studio, qualquer API compatível com OpenAI, ou CLIs (Codex CLI, Claude Code, Antigravity `agy`).
- **CS2 – kills das gravações do PC**: procura as gravações verticais do OBS e corta cada eliminação, com
  olheiros, conferente, juiz, editor, titulista e revisor (`studio/equipe_cs/`).
- **Enquadramento automático da facecam** (YuNet) para o layout vertical.
- **Lives**: marca cortes manuais com a tecla **C**, lê o chat e revisa por IA antes de gerar.
- **Central**: várias campanhas de uma vez, um corte por conta e uma aprovação só. Nada é postado antes dela.
- **Painel**: views por hora, países, retenção e resultado de cada corte.
- **Em alta**: Shorts fora da curva, nota de frases, tags e teste de título. A nota é uma estimativa feita com páginas públicas.
- **Publicação**: texto pronto para YouTube Shorts, TikTok e Instagram; fila e agendamento opcionais.
- **Aceleração por hardware** no FFmpeg (NVIDIA NVENC, Intel QSV, AMD AMF), com volta automática para a CPU.
- Interface em **português do Brasil** e inglês.

## Requisitos

- Windows 10/11, macOS ou Linux
- **Python 3.11+** (testado com 3.13)
- **FFmpeg** no `PATH`
- Opcional: GPU NVIDIA para NVENC; chave de API ou CLI de IA para os recursos de IA

## Instalação

```powershell
git clone https://github.com/trydavidqix/TurboCut.git
cd TurboCut
winget install Gyan.FFmpeg
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m studio.fetch_model pt
```

No Windows, `.\tools\setup-windows.ps1` também prepara Python, FFmpeg e o modelo de fala.
No macOS/Linux, use `python3 -m venv .venv` e `.venv/bin/python` nos comandos.

> No Windows, use uma pasta curta e permanente em disco NTFS, como `C:\TurboCut`.

## Configuração

1. Copie o arquivo de exemplo e edite:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Principais variáveis (todas comentadas em [`.env.example`](.env.example)):

   | Variável | Para que serve |
   |---|---|
   | `TURBOCUT_PORT` | Porta do painel (padrão `8765`) |
   | `TURBOCUT_DATA` | Pasta dos dados (padrão `./data`) |
   | `TURBOCUT_AI_PROVIDER` | Provedor de IA, ex.: `gemini`, `openai`, `anthropic`, `groq`, `ollama`, `codex_cli`, `claude_code`, `antigravity_cli` |
   | `TURBOCUT_AI_MODELS` | Modelo(s) separados por vírgula; o segundo é reserva |
   | `TURBOCUT_AI_KEY` / `TURBOCUT_AI_KEY_FILE` | Chave da API (ou arquivo com a chave) |
   | `TURBOCUT_LOCAL_RECORDINGS` | Pastas das gravações do OBS para o fluxo de CS2 (separe com `;`) |
   | `TURBOCUT_ACCOUNTS` | `1` para servidor compartilhado com contas |

3. **Provedores de IA**: dá para configurar também pelo painel em **Configurações → IA**. O app salva em
   `data/ai.json` (formato em [`examples/ai.example.json`](examples/ai.example.json)). Para as CLIs (Codex,
   Claude Code, `agy`), instale a ferramenta e faça login com o mesmo usuário que roda o TurboCut.

4. **CS2**: os agentes em `studio/equipe_cs/` foram escritos para o nick do autor. Troque o nick nos arquivos
   `.md` dessa pasta pelo seu. Modelo e reservas de cada agente ficam em `studio/equipe_cs/equipe.json`.

> **Segurança:** `.env`, `data/` (gravações, cortes, perfis de navegador, tokens e banco) e `ai.json` estão no
> `.gitignore` e nunca devem ir para o repositório.

## Como rodar

```powershell
.\.venv\Scripts\python.exe -m studio.server
```

Abra <http://127.0.0.1:8765/app>. No Windows, `.\tools\launch.ps1` inicia o servidor em segundo plano e abre o
painel.

1. Envie um vídeo, cole um link ou abra **Gravações do PC**.
2. Escolha **Motor local** ou **Diretor de IA** e confira o idioma.
3. Revise os cortes, ajuste legenda e enquadramento e baixe ou publique.

## Estrutura do projeto

```
TurboCut/
├── studio/              # servidor (FastAPI) e motor de cortes
│   ├── server.py        # API e painel local
│   ├── config.py        # leitura do .env
│   ├── ai.py            # provedores de IA e CLIs
│   ├── local_kills.py   # cortes de CS2 a partir das gravações do PC
│   ├── cs_feed.py       # leitura do registro de eliminações do CS2
│   ├── equipe.py        # orquestra a equipe de agentes
│   ├── equipe_cs/       # instruções e conhecimento dos agentes de CS2
│   ├── render.py        # renderização com FFmpeg
│   ├── transcribe.py    # transcrição local
│   └── fonts/ emoji/ models/
├── web/                 # interface (HTML/JS) e marca
├── tools/               # instalação e launcher do Windows
├── tests/               # testes sem internet, com dados inventados
├── docs/                # apresentação, página e guias
├── examples/            # configurações de exemplo
├── .env.example
└── requirements.txt
```

## Documentação

- [Apresentação](docs/apresentacao.md)
- [Implantação, contas e publicação](docs/pt-BR/IMPLANTACAO.md)
- [Funcionamento e configuração para jogos](docs/pt-BR/ENGENHARIA.md)
- [Guia de cortes](docs/pt-BR/GUIA_DE_CORTES.md)
- [Modelos de fala e licenças](docs/ASR_MODELS.md)
- [Arquitetura](docs/ARCHITECTURE.md)

## Licença

Código sob licença [MIT](LICENSE), mantendo o aviso do projeto original. Fontes, emojis e modelos têm licenças
próprias. Use apenas vídeos e lives que você produziu ou tem autorização para cortar e publicar.
Créditos completos em [NOTICE.md](NOTICE.md).

## Contribuir

Problemas e melhorias são bem-vindos, em português ou inglês. Veja [CONTRIBUTING.md](CONTRIBUTING.md) e [SECURITY.md](SECURITY.md).
