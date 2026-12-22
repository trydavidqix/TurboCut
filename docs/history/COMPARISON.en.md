# TurboCut and Cortador Automático v2.0.8

> Historical document, from before this repository. The test suite it cites is not part of it; the current tests are in [`tests/`](../../tests).

[Comparação em português do Brasil](COMPARATIVO.md)

The reference was the Windows installation of **Cortador Automático by Gabriel Workspace**, version **2.0.8**, showing build `85d15ef`. GitHub shows commit `b064f4e` for the public tag. The comparison draws on the installed app, its Pro panel and the public release documentation. [Release](https://github.com/gabrielworkspace/cortador-automatico/releases/tag/v2.0.8) · [Manual](https://github.com/gabrielworkspace/cortador-automatico/blob/v2.0.8/LEIA-ME.txt)

| Area | Cortador Automático | TurboCut |
|---|---|---|
| Video and live selection | Local audio, speech and chat signals. The Pro director adds cloud AI. | Local selection uses audio, transcript evidence and compatible public chat. It trims quiet openings and skips common sponsorship and donation phrases. Choose the engine and chat setting per streamer. |
| Find a moment | Pro search by a description of the moment. | Local transcript search and optional timestamped frame search with an image-capable AI. A test verifies that the exported video contains the selected frame. |
| AI options | Bundled Gemini in Pro and optional user-supplied OpenAI or Anthropic keys. | Multiple APIs, local model servers and signed-in Codex CLI, Claude Code and Antigravity CLI. The real Antigravity CLI 1.5.27 returned structured JSON through the TurboCut adapter on Windows. |
| Preview, trimming and exports | Preview, resolution, crop controls, subtitle editing and original aspect ratio download. | Preview up to a 4K source, crop and trim controls, score or source-time sorting, word-by-word caption editing and download of the original excerpt. |
| Titles, templates and caption styles | Opening headline, caption fonts and style controls. | Adjustable headline duration, color, placement and line breaks. Templates cover vertical layouts, facecam and switching podcast views. |
| Publishing | Platform-specific publication text to copy. | Platform-specific text plus a direct posting queue and scheduling for YouTube, Instagram and TikTok. The suite uses simulated platform responses. |
| Performance and downloads | CPU profiles, AMD AMF and detailed download progress. | FFmpeg CPU profiles and software, Intel, NVIDIA and AMD encoders. Audio, video and excerpts have separate download rows, with sizes, speed and ETA when available. Identical audio can reuse a previous transcript under the same account. |
| Recordings and accounts | Desktop operation, keyboard clip marking and recovery work described in the release. | Manual clip marking with **C**, recording recovery, workspaces by streamer, a fair queue and per-user access in shared installations. |
| Installation and updates | Graphical Windows installer and in-app updates. | A graphical Windows installer in Brazilian Portuguese and English, a PowerShell setup script and Docker. The dashboard can update the app, and automatic updates are optional. |

These are tested differences in functionality. There is no matched benchmark comparing overall recall, speed or output quality between the two applications. IPv6 tests under packet loss remain open. The bundled Gemini subscription and its allowances are part of the reference service.

The reference code is MIT. Its name and logo have separate brand restrictions. The TurboCut implementation uses its own code and interface. [Reference license](https://github.com/gabrielworkspace/cortador-automatico/blob/v2.0.8/LICENSE) · [Brand policy](https://github.com/gabrielworkspace/cortador-automatico/blob/v2.0.8/MARCA.md)

Evidence and test scope are in the local clipping tests, the visual search test and the test runner.
