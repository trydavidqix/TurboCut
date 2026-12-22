"""State files written so that they are always whole, and read so that a passing failure is never taken for "empty"."""
import json
import os
import time
from pathlib import Path


def place(tmp: Path, target: Path):
    """Move a freshly written file over the old one. Windows refuses this for a moment while a virus scanner or another
    reader has the old one open, so it is tried again. If it stays busy the old file is left whole and the error is raised."""
    for i in range(10):
        try:
            tmp.replace(target)
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(.05 * (i + 1))


def write(path: Path, data, **how):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        f.write(json.dumps(data, **how))
        f.flush()
        os.fsync(f.fileno())              # on the disk itself before it takes the old one's place: a power cut leaves one or the other
    place(tmp, path)


def read(path: Path, default):
    """`default` only when there is no such file. ValueError when it is there and can't be understood."""
    for i in range(6):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default
        except ValueError:
            raise ValueError(f"{path.name} is damaged and can't be read. It was left as it is.") from None
        except OSError:
            if i == 5:
                raise ValueError(f"{path.name} can't be read right now. Try again in a moment.") from None
            time.sleep(.1 * (i + 1))
