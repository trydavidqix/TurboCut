<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="web/brand/logo-light.svg"><img src="web/brand/logo.svg" alt="TurboCut" width="400"></picture></p>

<p align="center"><b>Turn long videos, live streams and gameplay recordings into captioned vertical clips, on your own computer.</b></p>

<p align="center">
  <a href="https://github.com/trydavidqix/TurboCut/actions/workflows/tests.yml"><img src="https://github.com/trydavidqix/TurboCut/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-ff7a1a" alt="MIT licence"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-3776ab" alt="Python 3.11 or newer">
</p>

<p align="center"><a href="README.pt-BR.md">Português</a> · <a href="#quick-start">Quick start</a> · <a href="docs/ARCHITECTURE.md">Architecture</a> · <a href="CONTRIBUTING.md">Contributing</a></p>

![TurboCut home: paste a link, pick a style, make clips](docs/img/home.png)

A four-hour stream holds a few minutes worth posting. TurboCut finds them, cuts them to 9:16, adds animated captions, a title and
hashtags, and then shows how each clip did. It runs as a local web app. It works without an AI key, using a local engine, or with
the AI provider you choose.

<p align="center"><img src="docs/img/clip.gif" alt="Demo of the animated captions on a vertical clip" width="220"></p>

## What it does

**Make clips**
- From uploaded videos, YouTube, Twitch and Kick links, streams that are live now, and local OBS recordings.
- Animated captions with word-by-word editing, facecam framing, and FFmpeg with NVENC, Quick Sync or AMF, falling back to the CPU.
- Local speech recognition and moment search, or an AI director: Gemini, OpenAI, Claude, Groq, Ollama, any OpenAI-compatible API, or the Codex, Claude Code and Antigravity command lines.
- Counter-Strike 2: reads the game's own kill feed from a recording and makes one clip per kill.

**Decide what to make: Trending**

![Trending: phrases with a score, breakout Shorts and shared tags](docs/img/trends.png)

- Shorts taking off this week, compared with what each channel usually gets, so a small channel's breakout stands out.
- A 0 to 100 score for phrases, the tags strong Shorts share, and a title check. The score is an estimate from public pages. YouTube does not publish search volume.

**See how it did: Panel**

![Panel: views per hour, best time of day and countries](docs/img/panel.png)

- Views per hour, countries, retention and a plain verdict for every clip, by campaign and account.

**Plan several campaigns: Central**

![Central: choose campaigns and accounts, then approve one plan](docs/img/central.png)

- Spreads clips over your accounts, uses each clip once, and spaces the posts. Nothing is posted before you approve the plan.

<sub>The accounts, campaigns and numbers in these pictures are made up.</sub>

## Quick start

You need Python 3.11 or newer and [FFmpeg](https://ffmpeg.org) on your `PATH`.

**Windows**

```powershell
git clone https://github.com/trydavidqix/TurboCut.git
cd TurboCut
winget install Gyan.FFmpeg
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m studio.fetch_model en
.\.venv\Scripts\python.exe -m studio.server
```

**macOS and Linux**

```bash
git clone https://github.com/trydavidqix/TurboCut.git
cd TurboCut
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio.fetch_model en
.venv/bin/python -m studio.server
```

Open <http://127.0.0.1:8765/app>, paste a link or drop in a video, and choose **Make clips**.

Settings are optional: copy `.env.example` to `.env` to change them. AI providers can also be set up inside the app. Central, Panel
and the window sign-in are built for Windows with Chrome or Edge.

## Privacy

Recordings, clips, sign-ins and keys stay in `data/` on your computer, which Git ignores. If you choose a cloud AI provider,
TurboCut sends it what it needs to pick and describe clips, such as the transcript and some frames. See [SECURITY.md](SECURITY.md).

## How it is built

A FastAPI server, FFmpeg, local speech recognition with sherpa-onnx, and a web page with no build step.

| Path | What is there |
|---|---|
| `studio/` | Server, clip engine, AI providers, posting, research and metrics |
| `web/` | The interface and the brand |
| `tests/` | Offline tests on made-up data |
| `docs/` | [Architecture](docs/ARCHITECTURE.md), [deployment](docs/DEPLOY.md), [gaming](docs/GAMING.md), [performance](docs/PERFORMANCE.md), [speech models](docs/ASR_MODELS.md) |

Run the tests with `python -m unittest discover -s tests -t .`

## Where it comes from

TurboCut is a fork of [PeakCut](https://github.com/haziqahmedqasmi/peakcut) by Haziq Qasmi, which provides the core clip engine
and dashboard. This fork adds the Counter-Strike 2 flow, Central, Panel, Trending, sign-in through the app's own browser window,
and more of the interface in Brazilian Portuguese. It is not official or endorsed by PeakCut. Credits are in [NOTICE.md](NOTICE.md).

## Contributing and licence

Bug reports and pull requests are welcome, in English or Portuguese: start with [CONTRIBUTING.md](CONTRIBUTING.md).

The code is under the [MIT licence](LICENSE). Fonts, emoji and models keep their own licences. Only clip and post videos you made
or have permission to use, and follow each platform's rules.
