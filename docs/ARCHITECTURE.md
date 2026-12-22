# Architecture

TurboCut takes a local video or a YouTube, Twitch or Kick link and makes vertical clips. It can also record a live channel, store a rolling buffer and schedule completed clips to connected accounts. The default installation is a single local process. Docker can run the web app, PostgreSQL, a reverse proxy and an optional recorder separately.

```mermaid
flowchart LR
    Browser["Browser · web/index.html"] --> API["FastAPI · studio/server.py"]
    API --> Queue["Video queue · jobs.py"]
    API --> Live["Live session · live.py"]
    Queue --> Media["yt-dlp and FFmpeg · media.py"]
    Live --> Capture["FFmpeg rolling buffer · capture.py / recorder.py"]
    Media --> Speech["Speech · transcribe.py / optional asr_worker.py"]
    Capture --> Speech
    Speech --> Judge["Clip selection and captions · brain.py"]
    Capture --> Judge
    Queue --> Frames["Timestamped frames · review.py"]
    Frames --> Judge
    Judge --> Providers["AI APIs and signed-in CLIs · ai.py"]
    Judge --> Render["FFmpeg / ASS / Pillow · render.py"]
    Render --> Clips["MP4s, covers, captions and post copy"]
    Clips --> Posts["Posting queue · posting.py / accounts.py"]
    API --> DB["SQLite or PostgreSQL · db.py"]
    Queue --> Files["User directories · source, job and transcript files"]
    Live --> Files
```

## What happens to a video

1. The endpoint checks the session and options. A small upload goes through multipart. A large upload reserves space and sends fixed size pieces. The video enters the queue after its source is in place.
2. The queue distributes work across users and waits when the host is busy. FFmpeg extracts 16 kHz PCM. TurboCut borrows YouTube's timed transcript if it covers the selected span, or uses the local speech model. A separate speech worker can handle batches on another machine.
3. Default selection reads the timestamped transcript and loudness. **Find a moment** can also send up to 24 timestamped frames per ten-minute window when the video is on disk and the service accepts images. A candidate must include a timestamp from the supplied evidence inside its cut. The model still decides whether the evidence matches the description.
4. The renderer uses the selected layout and caption template. The renderer stages the MP4, thumbnail and text before publishing them. An attempt that is cancelled or times out cannot publish its staged files or trigger the posting callback.
5. The dashboard reads job state through `/api/sync`. A completed clip can be downloaded, edited, scheduled or posted. YouTube Shorts, Instagram Reels and TikTok each have separate account and posting flows.

## Live streams

Live sessions keep timestamped audio and recent video pieces. Loudness jumps, chat activity where available, trigger phrases and transcript checks can nominate moments. The optional buffered review sends contact sheets and can request a closer look. Capture and clipping have different clocks, so the session tracks drift and can transcribe a clip's own audio to realign captions. The optional recorder preserves video capture during an app restart.

## State and boundaries

| Area | Source of truth |
|---|---|
| Users, sessions and usage | SQLAlchemy tables in SQLite or PostgreSQL |
| Jobs, source media, transcripts, clips and creator configuration | Files under the user's data directory, with in-process indexes |
| AI setup | Server environment or admin settings in the data directory. Each local CLI uses the identity of the OS account running TurboCut |
| Posting queue and connected accounts | Per-user files and the platform's own authorization state |
| Speech models | Local model directory, with an optional remote speech worker |

With accounts on, routes derive the owner from the session. Background work enters that user's context. With accounts off, there is one local owner. See [DEPLOY.md](DEPLOY.md) for reverse proxy and posting setup.

The in-process indexes and locks suit one app process. Multiple app workers would need a shared job store, durable leases and an event mechanism in place of process-local polling tokens. Keeping the current module boundaries allows the queue and recorder to evolve without a frontend rewrite.
