# Test report · 9 December 2026

> Historical document, from before this repository. The test suite it cites is not part of it; the current tests are in [`tests/`](../../tests).

## Baseline

`python tests/run.py` reproduced two failing groups. The no-limits test reached the missing model check before exercising concurrency. The facecam test measured the wrong height for the upright phone. This matched the prior completed suite.

## Final suite

`python tests/run.py` exited with code 0 on Windows. All 76 groups passed, including the two groups that failed at baseline. `pip check`, Python compilation, JavaScript parsing of the main page and `git diff --check` passed. The Python run reported an existing TestClient deprecation warning and compilation reported two existing string escape warnings in the caption language test.

## Focused regression results

| Area | Evidence |
|---|---|
| Speech prerequisite and concurrent recordings | 11 checks passed. Verified missing model and no session created, then four sessions with a substituted readiness check and no real capture. |
| Facecam | 73 positioning checks, 33 facecam checks and 8 AI frame checks passed. The upright fixture was corrected from 160×276 to 160×284. |
| CLI runtime | 33 new CLI checks and 50 existing AI checks passed. Codex 0.174.0 and Claude Code 2.1.341 each made a loopback request against controlled response fixtures with no paid generation. Codex also transmitted a JPEG. Antigravity binary absent, fixture only. |
| Upload and storage | 15 new upload admission and retry checks and 21 storage checks passed. Simulated disk and move failures used temporary folders. |
| Cancellation | 7 checks passed, including a late render after cancellation unable to publish a file or trigger the posting callback. |
| Silent visual search and export | Generated real test media, uploaded it, captured real frames, accepted an anchored model fixture response, exported 1080×1920 and compared decoded frames after the hook cutoff. |

## Browser and media

- In an isolated local instance, uploaded 24.1 s of synthetic audiovisual input through the browser. Ran the installed English speech model and visible frame sampling. The model transcribed “red square” as “head square,” so this fixture also exposes a real transcript limitation.
- A loopback AI fixture supplied a match supported by a red square at 6 s. The result rendered and played in the editor and downloaded from the clip card. FFprobe measured H.264 1080×1920 at 30 fps and AAC 48 kHz, both starting at 0 and ending at 16.000 s. Audio cross-correlation with the input detected zero sample offset at 2, 6, 9 and 13 s in 16 kHz PCM. The caption group containing “appear” ran from 5.76 to 6.24 s, and the preview showed it over the event.
- Checked the search with keyboard focus, a 390 px viewport, the settings navigation and the clip editor. Visual inspection was spot checking. There was no frame-by-frame audio/caption correlation or assistive technology certification.
- Live cloud accounts and public posts were outside the validation environment. Connector tests used fixture responses. Neither paid AI accuracy nor `agy` interoperability with the real executable was measured.
