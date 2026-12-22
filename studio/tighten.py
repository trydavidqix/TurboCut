"""Takes the silences out of a clip: the stretches where nobody talks and nothing else is heard either."""
import subprocess
from pathlib import Path

import numpy as np

from .media import NO_WINDOW, run

RATE, STEP = 16000, 0.05     # sound is measured every 50 ms
SHORTEST = 0.6               # a pause shorter than this is just how people talk
BREATH = 0.15                # left on each side of a cut, so no word is clipped
UNDER = 24                   # dB below the clip's loud parts that counts as silence
CEILING = -38                # and never anything louder than this: game sound and music are not silence


def _levels(src: Path, start: float, end: float) -> np.ndarray:
    """How loud each 50 ms of the stretch is, in dB. Empty when the video has no sound."""
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(src), "-map", "0:a:0?",
                        "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], capture_output=True, creationflags=NO_WINDOW, timeout=300)
    n = int(RATE * STEP)
    pcm = np.frombuffer(p.stdout[:len(p.stdout) // (2 * n) * 2 * n], np.int16).astype(np.float32).reshape(-1, n) / 32768
    return 20 * np.log10(np.sqrt((pcm ** 2).mean(axis=1)) + 1e-6)


def silences(levels, words=()) -> list:
    """[(from, to)] in seconds from the start of `levels`: quiet, with no word being said, long enough to notice."""
    if not len(levels):
        return []
    quiet = levels < min(CEILING, float(np.percentile(levels, 90)) - UNDER)
    for w in words:
        quiet[max(0, int(w["s"] / STEP)):max(0, int(np.ceil(w["e"] / STEP)))] = False
    edges = np.flatnonzero(np.diff(np.concatenate(([0], quiet.astype(np.int8), [0]))))
    return [(a * STEP + BREATH, b * STEP - BREATH) for a, b in edges.reshape(-1, 2).tolist() if (b - a) * STEP >= SHORTEST]


def kept(gaps, length: float, least: float = 0) -> list:
    """What stays of a clip of `length` seconds, never less than `least` in all: the longest silences go first."""
    room, out = length - least, []
    for a, b in sorted(gaps, key=lambda g: g[0] - g[1]):
        cut = min(b - a, room)
        if cut < SHORTEST - 2 * BREATH:
            break
        out.append((a, a + cut))
        room -= cut
    parts, at = [], 0.0
    for a, b in [*sorted(out), (length, length)]:
        if a - at > 0.01:
            parts.append((at, a))
        at = b
    return parts


def moved(words, parts) -> list:
    """The words on the clock of the shortened clip."""
    out, before = [], 0.0
    for a, b in parts:
        out += [dict(w, s=max(w["s"], a) - a + before, e=min(w["e"], b) - a + before) for w in words if w["s"] < b and w["e"] > a]
        before += b - a
    return out


def apply(src: Path, dest: Path, start: float, end: float, words: list, least: float = 0):
    """Writes the stretch without its silences to `dest`. Returns (its length, its words), or None when there is nothing to take out."""
    near = [dict(w, s=w["s"] - start, e=w["e"] - start) for w in words]
    parts = kept(silences(_levels(src, start, end), near), end - start, least)
    if len(parts) < 2 and sum(b - a for a, b in parts) > end - start - 0.01:
        return None
    graph = "".join(f"[0:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS[v{i}];"
                    f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=in:d=0.01,afade=out:st={max(0, b - a - 0.01):.3f}:d=0.01[a{i}];"
                    for i, (a, b) in enumerate(parts))
    graph += "".join(f"[v{i}][a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=1[v][a]"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(src), "-filter_complex", graph,
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-c:a", "pcm_s16le", str(dest)], timeout=900)
    return sum(b - a for a, b in parts), moved(near, parts)
