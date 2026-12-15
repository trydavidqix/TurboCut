"""David's eliminations in Counter-Strike, read from the game's own kill list instead of guessed by an AI.

The game draws a red outline around the lines he took part in, and around nobody else's, not even while he watches a
teammate after dying. Inside: his name first = he killed; his name after a "+" = an assist; filled in red = he died.
Measured on 12 Dec 2026 on a 34 minute match."""
import subprocess
from pathlib import Path

import numpy as np

from . import config, media

FPS = 4
X, Y, W, H = 660, 535, 420, 160        # the kill list on the finished 1080x1920 screen
LASTS = 9                              # seconds a line can stay on the screen


def _boxes(f) -> list:
    """(top, bottom, left, right) of every red outline of one picture that is not filled in."""
    r, g, b = (f[:, :, i].astype(np.int16) for i in range(3))
    red = r - np.maximum(g, b)
    mark = (r > 80) & (r > 1.7 * g + 10) & (r > 1.7 * b + 10)
    lines = []
    for y in np.flatnonzero(mark.sum(1) >= 80):
        x = np.flatnonzero(mark[y])
        x = max(np.split(x, np.flatnonzero(np.diff(x) > 4) + 1), key=len)
        if x[-1] - x[0] >= 90 and x[-1] >= W - 25:
            lines.append((int(y), int(x[0]), int(x[-1])))
    out = []
    for n, (y, a, z) in enumerate(lines):
        for y2, a2, z2 in lines[n + 1:]:
            if 12 <= y2 - y <= 24 and abs(a - a2) <= 4 and abs(z - z2) <= 4:
                inside = np.median(red[y + 4:y2 - 3, a + 4:z - 4])
                edge = min(np.median(red[y, a:z]), np.median(red[y2, a:z]))
                if edge - inside >= 35 and not any(abs(y - o[0]) < 8 for o in out):
                    out.append((y, y2, a, z))
                break
    return out


def _ink(patch):
    """The letters of a piece of a line, whatever is behind it."""
    return np.clip((patch.max(2).astype(np.float32) - 110) / 90, 0, 1)


def _name(box):
    """The first letters of a line, starting at the first one."""
    ink = _ink(box[:, :90])
    solid = np.flatnonzero((ink > 0.5).sum(0) >= 4)
    a = min(int(solid[0]), 24) if len(solid) else 0
    return ink[:, a:a + 52]


def _alike(a, b) -> float:
    """How much two pieces show the same letters, from 0 to 1, allowing for a small shift."""
    h, w, best = min(a.shape[0], b.shape[0]), min(a.shape[1], b.shape[1]), 0.0
    a, b = a[:h, :w], b[:h, :w]
    for dy in (-1, 0, 1):
        for dx in (-2, -1, 0, 1, 2):
            p = a[max(0, dy):h + min(0, dy), max(0, dx):w + min(0, dx)]
            q = b[max(0, -dy):h + min(0, -dy), max(0, -dx):w + min(0, -dx)]
            p, q = p - p.mean(), q - q.mean()
            best = max(best, float((p * q).sum() / (np.sqrt((p ** 2).sum() * (q ** 2).sum()) + 1e-6)))
    return best


def _side(patch) -> float:
    """Yellow names are above zero and blue names below."""
    p = patch.reshape(-1, 3).astype(np.int16)
    strong = p[(p.max(1) > 130) & (p.max(1) - p.min(1) > 50)]
    return float(np.median(strong[:, 0] - strong[:, 2])) if len(strong) > 8 else 0.0


def lines(path: Path, tick=None) -> list:
    """Every outlined line of the recording: {"at", "seen", "name", "left", "right"}."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-hwaccel", "auto", "-i", str(path), "-an", "-vf",
           f"fps={FPS}:round=up,scale=1080:1920,crop={W}:{H}:{X}:{Y}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    found, n, size = [], 0, W * H * 3
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, creationflags=media.NO_WINDOW) as p:
        try:
            while len(raw := p.stdout.read(size)) == size:
                f, t = np.frombuffer(raw, np.uint8).reshape(H, W, 3), n / FPS
                n += 1
                if tick and n % (FPS * 30) == 0:
                    tick(t)
                taken = set()
                for y, y2, a, z in _boxes(f):
                    box = f[y + 3:y2 - 2, a + 4:z - 3]
                    victim, name = _ink(box[:, -52:]), _name(box)
                    near = [(_alike(k["victim"], victim), i) for i, k in enumerate(found)
                            if t - k["at"] < LASTS and abs(k["wide"] - (z - a)) <= 5 and i not in taken]
                    like, i = max(near, default=(0, -1))
                    same = found[i] if like > 0.65 else None
                    taken.add(i if same else len(found))
                    if same:
                        same["seen"] += 1
                        if name.std() > same["name"].std():            # the clearest picture of it stands for the line
                            same.update(name=name, victim=victim, left=_side(box[:, :64]), right=_side(box[:, -45:]))
                    else:
                        found.append({"at": t, "seen": 1, "wide": z - a, "victim": victim, "name": name,
                                      "left": _side(box[:, :64]), "right": _side(box[:, -45:]), "with": set()})
                for i in taken:
                    found[i]["with"] |= {id(found[j]) for j in taken if j != i}
        finally:
            p.kill()
    if not n:
        raise RuntimeError("The recording could not be read.")
    return [k for k in found if k["seen"] >= 2]


def eliminations(path: Path, tick=None):
    """The seconds at which he eliminated an opponent. None when the list can't be read with confidence.
    His name is the one most lines start with. It is kept, so a recording with one elimination works too."""
    found, known = lines(path, tick), config.DATA_DIR / "cs_name.npy"
    his = []
    if known.is_file():
        mine = np.load(known)
        his = [_alike(mine, k["name"]) > 0.6 for k in found]
    if not any(his) and len(found) >= 4:                 # the first time, or he changed his name
        like = np.array([[_alike(a["name"], b["name"]) for b in found] for a in found]) > 0.6
        best = int(np.argmax(like.sum(1)))
        if like[best].sum() >= max(4, len(found) / 2):
            his = list(like[best])
            np.save(known, found[best]["name"])
    if not any(his) and (not known.is_file() or not found):
        return None
    kills = []
    for k, ok in zip(found, his):
        own_side = k["left"] * k["right"] > 0 and min(abs(k["left"]), abs(k["right"])) > 25
        blink = any(k["at"] - o["at"] < LASTS and abs(k["wide"] - o["wide"]) <= 7 and id(k) not in o["with"] for o in kills)
        if ok and not own_side and not blink:              # a line that fades and comes back is still one elimination
            kills.append(k)
    return [k["at"] for k in kills]
