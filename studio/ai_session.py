"""The AI account in use: which signed-in CLI answers, the models that account offers, and how to sign in to another.

TurboCut never sees a password or a token: signing in is done by the CLI itself, in its own window and in the browser.
Account names and emails are not read out either, only whether somebody is signed in."""
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import ai

STATUS = {"codex_cli": ["login", "status"], "claude_code": ["auth", "status"], "antigravity_cli": ["models"]}
LOGIN = {"codex_cli": ["login"], "claude_code": ["auth", "login"], "antigravity_cli": ["login"]}
CLAUDE_MODELS = [("fable", "Fable"), ("opus", "Opus"), ("sonnet", "Sonnet"), ("haiku", "Haiku")]      # the CLI's own names for the latest of each
KEEP = 120                     # seconds an answer about an account is reused
_seen: dict = {}               # service -> (when, {"signed_in", "models"})
_lock = threading.Lock()


def _ask(p: str) -> tuple[int, str]:
    exe = ai._cli_executable(p)
    if not exe:
        return -1, ""
    env = {k: v for k, v in os.environ.items() if k.upper() in ai._CLI_ENV}
    try:
        with tempfile.TemporaryDirectory(prefix="turbocut-ai-") as work:
            r = subprocess.run([exe, *STATUS[p]], cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=25, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    except (OSError, subprocess.TimeoutExpired):
        return -1, ""
    return r.returncode, r.stdout.decode("utf-8", errors="replace")


def _codex_models() -> list:
    """The list Codex keeps for the signed-in account, best first. Hidden and internal models stay out."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        found = json.loads((home / "models_cache.json").read_text(encoding="utf-8")).get("models") or []
        found = [m for m in found if isinstance(m, dict) and m.get("visibility") == "list" and ai.CLI_MODEL.fullmatch(str(m.get("slug") or ""))]
        found.sort(key=lambda m: m.get("priority") if isinstance(m.get("priority"), (int, float)) else 999)
        return [[m["slug"], str(m.get("display_name") or m["slug"])[:80]] for m in found]
    except (OSError, ValueError, AttributeError):
        return []


def read_answer(p: str, code: int, text: str) -> dict:
    """What a CLI's own answer says: signed in (True, False, or None when it can't be told) and the models."""
    low = text.lower()
    if p == "codex_cli":
        signed = False if "not logged in" in low else True if code == 0 and "logged in" in low else None
        return {"signed_in": signed, "models": _codex_models() if signed else []}
    if p == "claude_code":
        m = re.search(r'"loggedin"\s*:\s*(true|false)', low)
        signed = m.group(1) == "true" if m else None
        return {"signed_in": signed, "models": [list(x) for x in CLAUDE_MODELS] if signed else []}
    rows = [line.split("\t", 1) for line in text.splitlines() if "\t" in line]
    models = [[a.strip(), b.strip()[:80]] for a, b in rows if ai.CLI_MODEL.fullmatch(a.strip())]
    return {"signed_in": True if code == 0 and models else False if re.search(r"sign in|log ?in|authenticat", low) else None, "models": models}


def _look(p: str, fresh: bool) -> dict:
    got = _seen.get(p)
    if got and not fresh and time.monotonic() - got[0] < KEEP:
        return got[1]
    out = read_answer(p, *_ask(p))
    with _lock:
        _seen[p] = (time.monotonic(), out)
    return out


def overview(fresh: bool = False) -> dict:
    """What the picker shows: the model in use, and every CLI on this computer with its account and models."""
    c = ai.current()
    there = [p for p in ai.CLI_COMMANDS if ai.cli_available(p)]
    with ThreadPoolExecutor(3) as pool:
        states = dict(zip(there, pool.map(lambda p: _look(p, fresh), there)))
    return {"provider": c["provider"], "label": ai.label(), "model": (c["models"] or [""])[0], "ready": ai.ready(),
            "uses_key": bool(c["provider"]) and c["provider"] not in ai.CLI_COMMANDS,
            "services": [{"id": p, "label": ai.PROVIDERS[p][0].split(" (")[0], "installed": p in states, "install_url": ai.PROVIDERS[p][3],
                          **states.get(p, {"signed_in": None, "models": []})} for p in ai.CLI_COMMANDS]}


def switch(p: str, model: str) -> dict:
    """Use another model. It has to answer once: when it doesn't, the one before it comes back."""
    if p not in ai.CLI_COMMANDS:
        raise ValueError("Choose one of the AI services in the list.")
    before = ai.current()
    if before["provider"] not in ("", *ai.CLI_COMMANDS):
        raise ValueError("This TurboCut uses an AI key. Change the service on the AI page, so the key isn't lost.")
    if not ai.cli_available(p):
        raise ValueError(ai.setup_hint(p))
    ai.save(p, [model or "default"])
    try:
        return ai.test()
    except Exception as e:
        why = ai.explain(e) or "The AI did not answer."
        if before["provider"]:
            ai.save(before["provider"], before["models"])
        ai.clear_problem()
        raise ai.AIError(why) from None


def login(p: str):
    """Open the CLI's own sign-in, in a window of its own on this computer. The person finishes it in the browser."""
    if p not in LOGIN:
        raise ValueError("Choose one of the AI services in the list.")
    exe = ai._cli_executable(p)
    if not exe:
        raise ValueError(ai.setup_hint(p))
    if os.name != "nt":
        raise ValueError(f"Open a terminal and run: {ai.CLI_COMMANDS[p]} {' '.join(LOGIN[p])}")
    try:
        subprocess.Popen([exe, *LOGIN[p]], cwd=Path.home(), creationflags=subprocess.CREATE_NEW_CONSOLE)
    except OSError:
        raise ValueError("The sign-in window didn't open. Try again.") from None
    _seen.pop(p, None)
