"""Clips of every confirmed elimination in recordings already on this computer (OBS, F10), without a live stream.

The recording is read where it is: it is never copied, changed or deleted. Each minute goes through the same two
picture reviews as the live mode (brain.review_candidates and brain.check_buffer_clip), with the creator's rules."""
import contextvars
import hashlib
import math
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from . import ai, brain, config, creators, cs_feed, ctx, equipe, games, hashtags, jobs, media, review, usage

# Only the finished vertical screen (camera, game, cover), as <game>/Gameplay/Vertical/Tela_2026-12-12_14-10-00.mp4
ROOTS = [Path(p) for p in config.env("TURBOCUT_LOCAL_RECORDINGS", "E:/Gravacoes/").split(";") if p.strip()]
PATTERN = "*/Gameplay/Vertical/Tela_*.mp4"
# The game's band in that screen (OBS: y 515, height 675 of 1920). The AI looks at this band only, so the kill feed stays readable.
GAME_BAND = "crop=iw:ih*675/1920:0:ih*515/1920"
GAMES = {"CS": "CS2", "GTA": "GTA VI"}
BATCH, OVERLAP = 60, 12        # seconds per look; the overlap keeps the lead-up of a kill right after a batch starts
TRIES = 3
# The minute is looked at twice at the same time; what only one look saw is checked again. David asked for
# Codex alone, so Gemini only answers when it is at its limit.
# Measured on 12 Dec 2026 on David's recordings: these found every elimination and invented none. GPT-6.2 Sol hung on
# pictures, and Sonnet, Opus and Luna missed eliminations, so they are left out. The next name answers when one fails.
_G, _C = "antigravity_cli/gemini-4-", "codex_cli/"
_T, _A = _C + "gpt-6.1-terra", _C + "gpt-6.3-astra"
FINDERS = ([_T, _A], [_A, _T, _G + "carbon-low", _G + "hydrogen-low"])     # the first has no Gemini: see _find
# Checking, measured the same day (4 real, 3 false): Astra and every Gemini got 7 of 7. Terra, Sonnet, Opus and Luna
# turned down real ones, so they never check.
CHECKERS = ([_A, _G + "carbon-low"],) * 2            # for what only the first, or only the second, saw
LAST_WORD = [_A, _G + "carbon-low"]
AI_WAIT = 90
_active = set()                # jobs whose run has not ended yet: a cancelled one first finishes the AI call it is in
CHAIN = 8                      # eliminations this close are one play, so they share one clip
SETTLED = 20                   # a file changed more recently than this is still being recorded


def available() -> bool:
    return not config.ACCOUNTS and any(r.is_dir() for r in ROOTS)


def _id(path: Path) -> str:
    return hashlib.sha1(str(path).encode()).hexdigest()[:16]


def _files() -> list:
    found = []
    for root in ROOTS if not config.ACCOUNTS else []:
        try:
            found += [p for p in root.glob(PATTERN) if p.is_file()]
        except OSError:
            pass
    return sorted(found, key=lambda p: p.name, reverse=True)


def _title(path: Path) -> str:
    folder = path.parents[2].name
    when = re.search(r"(\d{4})-(\d\d)-(\d\d)_(\d\d)-(\d\d)", path.stem)
    return GAMES.get(folder, folder) + (" - {2}/{1} {3}:{4}".format(*when.groups()) if when else "")


def _job_of(path: Path):
    return next((j for j in sorted(jobs.all_jobs(), key=lambda j: -j["created"])
                 if j.get("user") == ctx.uid() and j["source"].get("path") == str(path)), None)


def listing() -> list:
    out = []
    for p in _files():
        try:
            info = p.stat()
        except OSError:
            continue
        job = _job_of(p)
        out.append({"id": _id(p), "title": _title(p), "size": info.st_size,
                    "recording": time.time() - info.st_mtime < SETTLED,
                    "status": job["status"] if job else "", "job": job["id"] if job else "",
                    "clips": sum(c.get("status") == "done" for c in job["clips"]) if job else 0})
    return out


def start(file_id: str, creator: str = "") -> dict:
    """Queue one recording. One that stopped halfway carries on from the last minute reviewed."""
    path = next((p for p in _files() if _id(p) == file_id), None)
    if not path:
        raise ValueError("That recording is no longer there.")
    if time.time() - path.stat().st_mtime < SETTLED:
        raise ValueError("This recording is still being made. Stop it first.")
    if not ai.supports_images():
        raise ValueError("The AI chosen in Settings can't look at pictures, so it can't find eliminations.")
    old = _job_of(path)
    if old and old["status"] in ("queued", "running"):
        raise ValueError("This recording is already being clipped.")
    if old and old["id"] in _active:
        raise ValueError("This recording is still stopping. Try again in a few seconds.")
    # one left halfway by the version that guessed eliminations from pictures starts over
    if old and old["status"] == "error" and old.get("done_blocks") and ("feed" in old or path.parents[2].name != "CS"):
        old.pop("cancel_asked", None)
        for c in old["clips"]:
            if c.get("status") == "dropped" and not c.get("version"):      # found, but cancelled before it was made
                c["status"] = "queued"
        old.update(status="queued", stage="Waiting", error=None, resume=True)
        jobs.enqueue(old)
        return old
    if not creator:
        creator = next((c["id"] for c in creators.all_creators() if c.get("live_review_kills")), "")
    job = jobs.create({"type": "file", "path": str(path), "name": path.name}, {}, enqueue=False, creator=creator or None)
    # already the right shape and dressed: shown whole, with nothing drawn over it
    look = {**(job["options"].get("look") or {}), "layout": "fit", "cam": None}
    look["hook"] = {**(look.get("hook") or {}), "show": False}
    look["cap"] = {**(look.get("cap") or {}), "show": False}
    job["options"].update(kills=True, captions=False, layout="fit", look=look, quality=1920)
    job["title"] = _title(path)
    jobs.enqueue(job)
    return job


def _pictures(path: Path, start: float, end: float, step: int = 1, need: float = 0.9) -> list:
    """Contact sheets of one stretch, read in a single pass. Labels are seconds from the start of the recording."""
    size = review.W * review.H * 3
    out = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{end - start:.2f}", "-i", str(path), "-an",
         "-vf", f"fps=1/{step}:start_time=0:round=up,{GAME_BAND},scale={review.W}:{review.H}:flags=lanczos",
         "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
        capture_output=True, timeout=180, creationflags=media.NO_WINDOW).stdout
    frames = [(start + i * step, Image.frombytes("RGB", (review.W, review.H), out[i * size:(i + 1) * size]))
              for i in range(len(out) // size)]
    if len(frames) < need * math.floor((end - start) / step):
        raise RuntimeError("Part of the recording could not be read.")
    return review._contact_sheets(frames)


def _kills(clip) -> list:
    return clip.get("eliminations") or [clip["elimination_second"]]


def _same(at, seen, found) -> bool:
    """Already there: the same elimination, or one that a finished clip shows from before it until after it."""
    return (any(abs(at - t) < 2 for k in (*seen, *found) for t in _kills(k))
            or any(k["start"] + 1 <= at <= k["end"] - 0.5 for k in seen))


def _join(clips, longest) -> list:
    """One clip per play: eliminations in quick succession become one clip that shows them all."""
    out = []
    for c in sorted(clips, key=lambda c: c["elimination_second"]):
        last, at = out[-1] if out else None, c["elimination_second"]
        if last and at - _kills(last)[-1] <= CHAIN and at + 1.5 - (_kills(last)[0] - 2) <= longest:
            kills = [*_kills(last), at]
            start = min(last["start"], c["start"], kills[0] - 2)
            end = max(last["end"], c["end"], at + 1.5)
            if end - start > longest:
                end = max(at + 1.5, start + longest)
                start = max(start, end - longest)
            last.update(start=max(0, start), end=end, score=max(last["score"], c["score"]), eliminations=kills,
                        reason=f"{last['reason']} {c['reason']}")
        else:
            out.append(c)
    return out


def _apart(clips, seen, shortest):
    """No two clips show the same stretch, whatever edges the editor chose."""
    before = max((k["end"] for k in seen if k["elimination_second"] <= clips[0]["elimination_second"]), default=0) if clips else 0
    for n, c in enumerate(clips):
        first = _kills(c)[0]
        if n and before > c["start"]:                      # the earlier one gives way first, down to a moment after its elimination
            prev = clips[n - 1]
            prev["end"] = round(max(_kills(prev)[-1] + 1.5, prev["start"] + shortest, min(prev["end"], c["start"])), 2)
            before = prev["end"]
        c["start"] = round(max(c["start"], min(before, first - 2)), 2)
        c["end"] = round(max(c["end"], c["start"] + shortest), 2)
        before = c["end"]


def _watching(path: Path, start: float, end: float) -> list:
    """Counter-Strike, 5 looks a second: True while the screen is another player's. Then the radar is the whole map, a
    square in the corner; while David is alive it is round. Measured on 2034 frames of a match: round ones reach 0.82
    and square ones start at 0.96. The size is searched because it changes with the game's HUD settings."""
    n = 270
    out = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0, start):.2f}", "-t", f"{end - max(0, start):.2f}", "-i", str(path), "-an",
         "-vf", f"fps=5,scale=1080:1920,crop={n}:{n}:0:515,format=gray", "-f", "rawvideo", "-"],
        capture_output=True, timeout=120, creationflags=media.NO_WINDOW).stdout
    g = np.frombuffer(out[:len(out) // (n * n) * n * n], np.uint8).reshape(-1, n, n).astype(np.int16)
    side, under = np.abs(g[:, :, 2:] - g[:, :, :-2]) > 5, np.abs(g[:, 2:] - g[:, :-2]) > 5
    best = np.zeros(len(g))
    for i in range(100, 240):
        best = np.maximum(best, np.minimum(side[:, 8:i - 8, i - 1].mean(1), under[:, i - 1, 8:i - 8].mean(1)))
    return [bool(b > 0.9) for b in best]


def _not_his(path: Path, at: float) -> bool:
    """The seconds before this elimination were played by someone else. Holding the scoreboard also makes the radar
    square, so it has to last the whole stretch."""
    seen = _watching(path, at - 3, at - 1) if path.parents[2].name == "CS" and at >= 3 else []
    return len(seen) >= 5 and sum(seen) >= 0.8 * len(seen)


def _own_screen(path: Path, clip, shortest):
    """End the clip before it goes on to another player's screen."""
    if path.parents[2].name != "CS":
        return
    last = _kills(clip)[-1] + 1.5
    seen = _watching(path, last, clip["end"]) if clip["end"] - last > 1 else []
    for n in range(len(seen) - 4):
        if all(seen[n:n + 5]):
            end = last + n / 5
            clip["start"] = round(max(0, min(clip["start"], end - shortest)), 2)
            clip["end"] = round(end, 2)
            return


def _find(job, path, start, end, rules, seen):
    """The confirmed eliminations of one batch that are not in `seen` yet, and the tokens used."""
    title, game = job["title"], job.get("game") or None
    limits = (rules["min_len"], rules["max_len"], rules["min_score"])
    focus = (rules["focus"],)
    pics = _pictures(path, start, end)
    double = ai.provider() in ("antigravity_cli", "codex_cli") and all(map(ai.cli_available, ("antigravity_cli", "codex_cli")))
    team = double and equipe.ativa(game)
    wait = AI_WAIT if double else config.LIVE_AI_TIMEOUT * 2

    def look(names):
        with equipe.como(names) if team else ai.using(names):
            return brain.review_candidates([], start, end, pics, title, job["uploader"], *limits, game, focus, wait,
                                           taken=[{"elimination_second": t} for k in seen for t in _kills(k)], kills_only=True)

    def check(clip, names):
        with equipe.como(names) if team else ai.using(names):
            return brain.check_buffer_clip([], clip, _pictures(path, clip["start"], clip["end"]), title, job["uploader"],
                                           rules["min_score"], game, focus, wait, kills_only=True)

    tokens, answers, problem = 0, [], None
    with ThreadPoolExecutor(2) as pool:
        asked = [pool.submit(contextvars.copy_context().run, look, names) for names in (("olheiro_1", "olheiro_2") if team else FINDERS if double else (ai.models(),))]
        for a in asked:
            try:
                found, spent = a.result()
                answers.append(found)
                tokens += spent
            except Exception as e:  # noqa: BLE001 - the other one may have answered
                answers.append(None)
                problem = e
    if all(a is None for a in answers):
        raise problem
    strangers = {}

    def his(clip):
        at = clip["elimination_second"]
        if at not in strangers:
            strangers[at] = _not_his(path, at)
        return not strangers[at]

    first, second = ([c for c in a or [] if his(c)] for a in (answers[0], answers[1] if double else []))
    good = []

    def add(clip, at, score, why):
        if not _same(at, seen, good) and his(dict(clip, elimination_second=at)):
            good.append(dict(clip, score=min(clip["score"], score), elimination_second=at, reviewed=True,
                             reason=f"{clip['reason']} ({why})"))

    alone = []
    for clip in first:
        twin = next((c for c in second if abs(c["elimination_second"] - clip["elimination_second"]) <= 2), None)
        if twin:
            add(clip, clip["elimination_second"], max(clip["score"], twin["score"]), "Two AIs saw it on their own.")
        else:
            alone.append((clip, 0))
    alone += [(c, 1) for c in second if not any(abs(c["elimination_second"] - k["elimination_second"]) <= 2 for k in first)]
    for clip, who in alone:
        jobs._set(job)                                     # stops here when the video was cancelled
        if _same(clip["elimination_second"], seen, good):
            continue
        for names in (("conferente", "juiz") if team else (CHECKERS[who], LAST_WORD) if double else (ai.models(),)):
            said, spent = check(clip, names)
            tokens += spent
            if said["approved"]:
                add(clip, said["elimination_second"], said["score"], "Passed both picture reviews.")
                break
    good = _join(good, limits[1])
    if team and good:
        tokens += equipe.finalizar(job, path, start, end, good, pics, limits[:2], job.get("duration") or end)
    _apart(good, seen, limits[0])
    for c in good:
        _own_screen(path, c, limits[0])
        c["end"] = min(c["end"], job.get("duration") or c["end"])
    return good, tokens


def _from_list(job, path, plays, rules, seen):
    """Clips of plays read from the game's own kill list: the AI only chooses the edges and writes. Returns them and the tokens."""
    good, tokens, longest = [], 0, job.get("duration") or plays[-1][-1] + 10
    for kills in plays:
        clip = brain._tidy({"title": "Eliminação no CS2", "hook": "Olha essa", "score": 70, "reason": "Lida na lista de eliminações do jogo.",
                            "description": "", "hashtags": ["cs2"], "highlight_words": [], "category": "other"},
                           max(0, kills[0] - 4.5), min(longest, kills[-1] + 3), job.get("game"))
        clip.update(elimination_second=kills[0], eliminations=kills, reviewed=True)
        if clip["end"] - clip["start"] < rules["min_len"]:
            clip["start"] = max(0, clip["end"] - rules["min_len"])
        good.append(clip)
    start, end = max(0, plays[0][0] - 10), min(longest, plays[-1][-1] + 7)
    tokens = equipe.finalizar(job, path, start, end, good, _pictures(path, start, end), (rules["min_len"], rules["max_len"]), longest)
    if all(str((job.get("equipe") or {}).get(who, "")).startswith("falhou") for who in ("editor", "titulista")):
        raise RuntimeError("The AI did not answer: " + job["equipe"]["titulista"])
    _apart(good, seen, rules["min_len"])
    for clip in good:
        _own_screen(path, clip, rules["min_len"])
        clip["end"] = min(clip["end"], longest)
    return good, tokens


def _plays(kills, longest) -> list:
    """Eliminations in quick succession are one play, and one clip."""
    out = []
    for at in kills:
        if out and at - out[-1][-1] <= CHAIN and at + 1.5 - (out[-1][0] - 2) <= longest:
            out[-1].append(at)
        else:
            out.append([at])
    return out


def run(job):
    _active.add(job["id"])
    try:
        _run(job)
    finally:
        _active.discard(job["id"])


def _run(job):
    t0, folder, o = time.time(), Path(job["dir"]), job["options"]
    path = Path(job["source"]["path"])
    if not path.is_file():
        raise RuntimeError("The recording is not there. Is the external drive connected?")
    resuming = bool(job.pop("resume", False))
    jobs._set(job, status="running", stage="Opening the recording", error=None, progress=max(0.02, job["progress"] if resuming else 0))
    info = media.probe(path, require_audio=False)
    job.update(source_path=str(path), width=info["width"], height=info["height"], duration=info["duration"])
    job["game"] = job.get("game") or games.detect(job["title"])[0] or ""
    if not resuming:
        job.update(clips=[], done_blocks=0, ai={})
    (folder / "words.json").write_text("[]", encoding="utf-8")          # no speech is needed to find an elimination
    if not job.get("thumb"):
        job["thumb"] = media.save_thumb(folder, video=path)
    who = (creators.get(job["creator"]) if job.get("creator") else None) or {}
    rules = {"min_len": int(o["min_len"]), "max_len": int(o["max_len"]),
             "min_score": int(who.get("min_score", 76)), "focus": who.get("live_review_focus") or ""}
    usage.set_context(job["creator"], job["title"])
    total = max(1, math.ceil(info["duration"] / BATCH))
    if path.parents[2].name == "CS" and equipe.ativa(job["game"]) and "feed" not in job:
        jobs._set(job, stage="Reading the kill list", progress=0.02)
        job["feed"] = cs_feed.eliminations(path, lambda t: jobs._set(job, progress=0.02 + 0.01 * min(1, t / info["duration"])))
    feed = job.get("feed")
    plays = _plays(feed, rules["max_len"]) if feed is not None else None             # None: the AI looks for them, as in the other games
    tokens, missed, streak = (job.get("ai") or {}).get("tokens", 0), [], 0
    renders = ThreadPoolExecutor(1)
    waiting = []
    for c in job["clips"]:
        if c.get("status") in ("queued", "rendering"):             # left over from a restart
            c["status"] = "queued"
            waiting.append(renders.submit(ctx.bind(jobs.render_one), job, c, []))
    try:
        for n in range(job.get("done_blocks", 0), total):
            start, end = max(0, n * BATCH - OVERLAP), min(info["duration"], (n + 1) * BATCH)
            jobs._set(job, stage=f"Looking for eliminations (minute {n + 1} of {total})", progress=0.03 + 0.9 * n / total)
            found, error = [], None
            now = [p for p in plays or [] if n * BATCH <= p[0] < (n + 1) * BATCH]
            for again in range(TRIES if (now if plays is not None else end - start >= rules["min_len"]) else 0):
                try:
                    found, spent = (_from_list(job, path, now, rules, job["clips"]) if plays is not None
                                    else _find(job, path, start, end, rules, job["clips"]))
                    tokens, error = tokens + spent, None
                    break
                except jobs.Cancelled:
                    raise
                except Exception as e:  # noqa: BLE001 - a slow or busy AI: the same minute is tried again
                    error = e
                    for _ in range(10 * (again + 1)):
                        jobs._set(job)
                        time.sleep(1)
            if error:
                missed.append(n + 1)
                streak += 1
                if streak >= 3:                                     # out of quota or offline: keep the place and say so
                    job["done_blocks"] = n - 2
                    raise RuntimeError(f"The AI stopped answering at minute {n - 1}. Start this recording again later to carry on. ({str(error)[:120]})")
                continue
            streak = 0
            for c in found:
                c.update(id=f"clip{len(job['clips']) + 1:03d}", style=o["style"], layout=o["layout"], captions=False,
                         status="queued", version=0)
                if o.get("look"):
                    c.update(look=o["look"], template=o.get("template", ""))
                if o.get("description_text"):
                    c["description"], c["fixed_description"] = o["description_text"], True
                else:
                    hashtags.apply(c, [], job["title"], job["uploader"], job["game"])
                job["clips"].append(c)
                waiting.append(renders.submit(ctx.bind(jobs.render_one), job, c, []))
            job["ai"] = {"model": ai.label(), "tokens": tokens, "note": ""}
            job["done_blocks"] = n + 1
        jobs._set(job, stage="Finishing the clips", progress=0.94)
    finally:
        for w in waiting:                    # after a cancel render_one returns at once; after an error, good clips are still made
            w.result()
        renders.shutdown(wait=True)
    done = sum(c.get("status") == "done" for c in job["clips"])
    note = f"Minutes the AI could not review: {', '.join(map(str, missed))}." if missed else ""
    job["ai"] = {"model": ai.label(), "tokens": tokens, "note": note}
    jobs._set(job, status="done", progress=1.0, took=round(time.time() - t0),
              stage="Done" if done else "Done, but no confirmed elimination was found")
    creators.log(job["creator"], f"Recording finished with {done} clips in {round(time.time() - t0)}s: {job['title']}")
