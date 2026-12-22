# Engineering audit · 9 December 2026

> Historical document, from before this repository. The test suite it cites is not part of it; the current tests are in [`tests/`](../../tests).

Reviewed the working tree at `79221a9` plus the uncommitted CLI, video search and render work from the earlier session. The audit covered the HTTP and file boundaries, workflows, tests and selected runtime paths. [Architecture](../ARCHITECTURE.md), [test evidence](TEST_REPORT.md), [measurements](../PERFORMANCE.md) and [remaining work](IMPROVEMENT_PLAN.md) record the scope and limits.

## Findings

| Priority · effort | Finding and evidence | Resolution |
|---|---|---|
| High · medium | The first CLI integration sent a JSON schema the real Codex strict output path could reject, even though its simple setup test worked. The parser could mistake CLI event metadata for an answer. CLI profiles and raw diagnostics also carried unnecessary authority or private detail. [AI adapter](../../studio/ai.py) | Closed nested schema objects for Codex and made optional fields nullable, parsed final answers, restricted tools, filtered inherited variables and normalized errors. Real Codex and Claude invocations passed against loopback fixtures. `agy` remains simulated. |
| High · small | Pillow 11.3.0 had nonwithdrawn PyPI advisories. TurboCut uses Pillow for image processing, including user supplied logos. [Pinned dependency](../../requirements.txt) | Updated to Pillow 13.0.0, which returned zero advisories from the same feed. Minimum Python is now 3.11. The Docker base already uses 3.11. Package advisories describe Pillow as a whole; this audit did not establish reachability of each issue in TurboCut. |
| High · medium | A timed-out or cancelled render could finish later, overwrite clip state and run the posting callback. [Job lifecycle](../../studio/jobs.py) | Each attempt stages files and checks its identity and active status before publishing. The cancellation regression releases a late renderer and checks the file and callback. An already running external process can still run to its own timeout. |
| High · medium | The multipart request could pass the initial account check even when its incoming size would exceed the remaining quota. Piece writes and cancellation could race final assembly. A failed final move could leave a registered job with an empty source path. [Upload handlers](../../studio/server.py) | Checked remaining quota and free space, reserved pending piece sizes, serialized the commit and protected assembly from replacement or cancellation. A failed move rolls back the incomplete job. |
| Medium · medium | The per-video search added instructions to the transcript prompt. A visually obvious but unspoken event was invisible to that path, and the model could return a generic clip. [Selection](../../studio/brain.py), [frame sampling](../../studio/review.py) | Added a dedicated search using transcript and optional timestamped frames, with evidence that must fall within the candidate span. Silent local files work when the chosen AI accepts images. |
| Medium · small | The hook text and background ended at 4 s, but the separate emoji layer continued. [ASS and overlays](../../studio/render.py) | Shared the end time with the emoji overlay. Compared decoded frames with a plain export before and after the cutoff. |
| Medium · medium | In the upright facecam fixture, a gameplay boundary affected the full resolution edge search. The returned height was 276 px for a 284 px camera. [Facecam](../../studio/facecam.py) | Localized edge measurement to the camera footprint and corrected pixel boundary conversion. The same fixture now returns 160×284 at the expected origin. |
| Medium · small | The limits test disabled model downloads and attempted to start four simulated captures while the production model prerequisite still applied. Limits test | Kept the production check. Tested both absence with no session created and model readiness while isolating the recorder. |
| Medium · small | An invalid video range could reach block construction with an empty span. Storage's fixed test filename could overwrite an existing file with the same name. [Video pipeline](../../studio/jobs.py), [storage](../../studio/storage.py) | Added a range check and used a uniquely named temporary file for the storage probe. |
| Low · small | A GPU-capable FFmpeg build on this PC could only try Quick Sync or CPU. A failed hardware render could also poison the process-wide selector. [Encoder selection](../../studio/render.py) | Added opt-in NVENC and a small hardware probe. Kept the default because the measured speed gain came with a substantially larger file. |

## Feature state

| Area | State and evidence |
|---|---|
| Local files, batch dispatch, export | Implemented. Exercised upload, speech, rendering and download in the browser. Chunk handling and concurrency exercised with temporary data. |
| YouTube/Twitch/Kick input and live | Implemented. Suite covers simulated provider failures, HLS ranges, ads, capture restart, chat scoring and buffered review. No external channels were recorded during this audit. |
| Funny moments, reactions, gameplay | The AI scores the transcript with loudness and known game hints. Live adds chat and optional pictures. Accuracy against a representative human-labelled corpus is unmeasured. |
| Visual event search | Implemented for readable local video and downloaded short links with a model that accepts images. Long, high resolution and unknown-duration links can use speech only. Short events can fall between frames, and validation checks evidence timing rather than semantic proof. |
| Layouts and captions | Tested vertical MP4, word timing, translated captions, facecam boxes and the switching podcast layout. Continuous face tracking and general auto-reframing across shots are absent. |
| Post copy and SEO | Titles, descriptions and hashtags are generated or edited and passed to the posting adapter. There is no independent ranking or SEO performance check. |
| External publishing and paid model responses | API adapters and controlled fixtures exercised. Live account authorization, external publication and model accuracy were not exercised in this audit. |

## Defensive follow-up

The auth and origin gates, upload ownership, bounded requests and untrusted transcript handling have regression coverage. CLI settings are server-wide, so shared installations should treat the CLI account and quota as the server operator's resources. Install and launch from a trusted PATH. CLI process time and response size are bounded in memory, but temporary output can write to disk until the process exits.

The dependency check used PyPI JSON for all 41 installed Python distributions. It covers known published advisories for reported versions, excluding OS packages, FFmpeg and CLI binaries. See the [Pillow project](https://pypi.org/project/pillow/13.0.0/) and [PyPI JSON API](https://docs.pypi.org/api/json/).

## Engineering assessment

Scores are qualitative judgments on a 0 to 10 scale. The table gives the evidence for each change. These scores do not estimate retrieval accuracy, visual quality or security risk numerically.

| Area | Initial → current | Evidence behind the score |
|---|---:|---|
| Architecture | 7 → 7 | Clear domain modules and an optional recorder/ASR worker. Job ownership and scheduling still assume one app process. |
| Code quality | 6 → 7 | Explicit upload and render lifecycles, bounded response parsing and a shared frame-sheet renderer. Large modules still complicate review. |
| Performance | 6 → 7 | One fewer probe path per facecam lookup sequence, measured lower median, and optional NVENC. Long-source memory and startup remain unmeasured. |
| Security | 6 → 7 | Pillow advisories addressed, tighter CLI subprocess defaults and stronger upload admission. Shared CLI identity and deployment hardening remain. |
| Reliability | 6 → 8 | Fixed both original test failures and covered failed moves, concurrent assembly and late render publication. External process cancellation needs more work. |
| AI | 5 → 7 | Clip requests can cite frames or speech, silent visual input works, and real CLI protocols were exercised against local fixtures. There is no model quality benchmark. |
| Interface | 7 → 8 | Search now has a visible action with a labelled field. Checked keyboard focus and the narrow layout. Broader accessibility testing remains. |
| User experience | 6 → 8 | The browser workflow now takes a description and exports a clip through normal controls. Frame coverage varies by source and model. |
| Tests | 7 → 8 | Added CLI, upload, storage, image timing and cancellation regressions. Real ASR and output playback checked separately. No CI matrix or live provider account fixtures validated. |
| Maintainability | 6 → 7 | Documented state, execution boundaries, tests and measured tradeoffs. The single HTML file and largest Python modules remain maintenance costs. |

## Changed files

- AI and search: `studio/ai.py`, `studio/brain.py`, `studio/review.py`, `studio/creators.py`, `web/index.html`.
- Pipeline and rendering: `studio/jobs.py`, `studio/media.py`, `studio/render.py`, `studio/facecam.py`.
- Admission and storage: `studio/server.py`, `studio/storage.py`.
- Setup: `.env.example`, `studio/config.py`, `requirements.txt`, `README.md`, `AGENTS.md`.
- Verification: `tests/run.py`, `tests/test_ai_cli.py`, `tests/test_cancel.py`, `tests/test_facecam_positions.py`, `tests/test_limits.py`, `tests/test_storage.py`, `tests/test_upload_admission.py`, `tests/test_video_search.py`.
- Audit notes: `ARCHITECTURE.md`, `AUDIT.md`, `IMPROVEMENT_PLAN.md`, `PERFORMANCE.md`, `TEST_REPORT.md`.
