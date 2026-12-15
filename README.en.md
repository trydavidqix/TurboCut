# TurboCut

[Leia em português](README.md)

TurboCut turns long videos, YouTube/Twitch/Kick live streams and local OBS recordings into vertical 9:16 clips
with animated captions, a title, a hook and hashtags. It runs on your own computer as a local web dashboard and
works without an AI key (local engine) or with the AI provider you choose (APIs or the Codex, Claude Code and
Antigravity CLIs). This fork adds a Counter-Strike 2 flow that reads the in-game kill feed from vertical recordings
and makes one clip per kill.

TurboCut is a fork of [PeakCut](https://github.com/haziqahmedqasmi/peakcut) by Haziq Qasmi (MIT licence). It is not
official or endorsed by PeakCut; see [NOTICE.md](NOTICE.md).

## Quick start

```powershell
git clone https://github.com/trydavidqix/TurboCut.git
cd TurboCut
winget install Gyan.FFmpeg
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m studio.fetch_model en
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m studio.server
```

Then open <http://127.0.0.1:8765/app>. All settings are documented in [`.env.example`](.env.example).
Never commit `.env`, `data/` or `ai.json`; they are already in `.gitignore`.

Licence: [MIT](LICENSE).
