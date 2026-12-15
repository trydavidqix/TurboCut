# Performance

Measured on Windows with a Ryzen 7 260 (8 cores, 16 logical processors), 15.3 GiB usable RAM, RTX 5050 Laptop GPU (8,151 MiB VRAM, driver 621.47), AMD Radeon 780M and FFmpeg 9.1. The C: drive had about 153 GiB free when first inspected. Python was 3.13.17.

| Experiment | Before or control | After or alternative | Interpretation |
|---|---|---|---|
| Facecam detection, same 14 synthetic four-second inputs, twice per version, warmed and alternated | Median 0.7112 s, total 19.2941 s | Median 0.6480 s, total 18.0310 s | 8.9% lower median on these fixtures. FFprobe calls dropped from four to one on the vertical case. FFmpeg frame sampling is still the main work. |
| Complete render of the same 10-second cut in 1080×1920, one warm-up and three alternating trials per encoder | CPU: 1.816, 1.767, 1.720 s. Median 1.767 s. MP4 3,106,750 bytes. | NVENC: 1.660, 1.761, 1.671 s. Median 1.671 s. MP4 9,284,866 bytes. | NVENC was 5.4% faster at the median and produced a file about 3× larger. Workload included blur, captions, emoji and AAC. Other processes were active. The outputs were checked with FFprobe. Visual quality equivalence was not measured. |

The default attempts Intel Quick Sync, then CPU. Quick Sync could not initialize on this host. Set `TURBOCUT_VIDEO_ENCODER=nvenc` to try NVIDIA H.264 and fall back to CPU. The selector probes the encoder using a small synthetic video before starting a real clip. Decode, layout and subtitles still use the CPU. See the [NVIDIA FFmpeg guide](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.1/ffmpeg-with-nvidia-gpu/).

## Resource bounds and gaps

- One visual search window samples up to 24 frames at 320×180, sent as up to two contact sheets. Frame extraction stops starting new seeks after 18 s, with an individual seek timeout of 8 s. The search does not run extra per-frame model requests. Visual sampling may affect wall time and provider usage.
- The loudness calculation already uses ten-minute working blocks. The VOD pipeline still loads the entire PCM array and rewrites its growing transcript on each checkpoint. Mono 16-bit PCM at 16 kHz is about 2.57 GiB per 24 hours, before decoding and rendering overhead. That is a format calculation. Peak RSS and concurrent production capacity were not measured.
- The browser smoke reported 9 seconds for one short synthetic job with local speech recognition and a loopback AI response. Host-wide startup, live endurance, ASR accuracy, energy and VRAM use under concurrency remain unmeasured.
