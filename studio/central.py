"""Central: finished clips of several campaigns, one plan, one approval.

Each clip goes to one account and one campaign, once. The person picks the campaigns and the accounts, gets a plan
(clip, account, time) they can change, and approves it. From there the post queue publishes each clip at its time and,
when it is really public, its link is handed in on the campaign's page, inside the 30 minutes the site gives.

What the approval covers is kept on every post. Nothing here posts or hands in anything that was not in an approved plan.
A link whose button was pressed without a clear answer is never sent again by itself: the person checks."""
import json
import re
import threading
import time

from . import accounts, alerts, campaigns, config, creators, ctx, disk, jobs, posting, window_accounts

_FILE = config.DATA_DIR / "central.json"
_lock = threading.RLock()
WINDOW = 28 * 60          # the site takes a link up to 30 minutes after the video is out; two are kept as slack
GAPS = (10, 20, 30, 45, 60, 90, 120, 180, 240)
MAX_ROWS = 60
# "AI not allowed" in a brief: TurboCut cuts and captions with AI, so such a campaign can not be automatic
_NO_AI = re.compile(r"(no|not|without|ban(ned|s)?|prohibit\w*|forbid\w*|proibid\w*|sem|n[ãa]o)\b[^.\n]{0,40}\b(a\.?i\.?|ia|artificial intelligence)\b"
                    r"|\b(ai|ia)\b[^.\n]{0,40}\b(not allowed|banned|prohibited|forbidden|proibid\w*|= ?ban|\bban(ned)?\b)", re.I)


def _read() -> dict:
    d = disk.read(_FILE, {})          # a file that can't be read is an error, not "nothing used yet": that would free every clip
    return d if isinstance(d, dict) else {}


def _me(d: dict) -> dict:
    u = d.setdefault(ctx.uid(), {})
    u.setdefault("used", {})
    u.setdefault("camps", {})
    return u


def _write(d: dict):
    disk.write(_FILE, d, indent=1)


# ------------------------------------------------------------------ what there is to post
def _taken(me: dict) -> dict:
    """job/clip -> why it can't be used again: it went out (or is about to) on any account, or was marked by hand."""
    t = {k: "used" for k in me["used"]}
    for p in posting._mine():
        if p["status"] in posting.OPEN + ("posted",):
            t[f"{p['job']}/{p['clip']}"] = "posted" if p["status"] == "posted" else "queued"
        elif p.get("doubt"):           # it may be up already: a person looks, then frees it
            t.setdefault(f"{p['job']}/{p['clip']}", "check")
    return t


def _camp(e: dict, me: dict) -> dict:
    saved = me["camps"].get(e["key"]) or {}
    return {"key": e["key"], "id": e["id"], "name": e["name"], "thumb": e["thumb"], "rate": e["rate"], "url": e["url"], "brief": e["brief"],
            "no_ai": bool(_NO_AI.search(e["brief"] or "")), "ok": bool(saved.get("ok")), "must": str(saved.get("must") or ""),
            "platforms": [x for x in saved.get("platforms", []) if x in ("youtube", "tiktok")]}


def _clips(me: dict) -> list:
    """Every finished clip that was made for a campaign, best first."""
    taken, rows = _taken(me), []
    for j in jobs.list_jobs():
        if not j.get("campaign"):
            continue
        for c in j["clips"]:
            if c.get("status") != "done" or not c.get("file"):
                continue
            k = f"{j['id']}/{c['id']}"
            rows.append({"job": j["id"], "clip": c["id"], "campaign": j["campaign"], "title": c.get("title") or c.get("hook") or "Clip",
                         "video": j.get("title") or "", "score": c.get("score", 0), "taken": taken.get(k, ""),
                         "cover": f"/media/{j['id']}/{c['cover']}?v={c.get('version', 0)}" if c.get("cover") else ""})
    rows.sort(key=lambda r: -r["score"])
    return rows


def _accounts() -> list:
    return [{"id": a["id"], "platform": a["platform"], "name": a["name"], "detail": a.get("detail", "")}
            for a in accounts.list_accounts() if a["platform"] in ("youtube", "tiktok")]


def _post_row(p: dict, names: dict) -> dict:
    l = p["link"]
    return {"id": p["id"], "title": p["title"], "account_name": p["account_name"], "platform": p["platform"], "status": p["status"], "url": p["url"],
            "error": p["error"], "at": p.get("posted_at") or p["due_at"], "campaign": names.get(l["campaign"], l.get("name", "")),
            "link": l["state"], "link_error": l.get("error", ""), "views": p.get("views")}


def state() -> dict:
    me = _me(_read())
    camps = [_camp(e, me) for e in creators.lib_all() if e.get("ready", True)]
    names = {c["key"]: c["name"] for c in camps}
    posts = sorted((p for p in posting._mine() if p.get("link") and p["status"] not in ("cancelled", "deleted")),
                   key=lambda p: p.get("posted_at") or p["due_at"])
    return {"campaigns": camps, "clips": _clips(me), "accounts": _accounts(), "posts": [_post_row(p, names) for p in posts[-80:]],
            "signed_in": bool(me.get("content")), "paused": accounts.settings()["paused"], "gaps": GAPS}


def set_campaign(key: str, ok=None, platforms=None, must=None) -> dict:
    """The person's word that they joined this campaign and read its rules, and where it takes clips."""
    e = creators.campaign(None, key)
    if not e:
        raise ValueError("That campaign is no longer in My campaigns.")
    with _lock:
        d = _read()
        c = _me(d)["camps"].setdefault(key, {"ok": False, "platforms": []})
        if platforms is not None:
            c["platforms"] = [x for x in ("youtube", "tiktok") if x in platforms]
        if must is not None:              # what the rules want at the start of every caption, such as an @name
            c["must"] = re.sub(r"[\x00-\x1f<>]+", " ", str(must)).strip()[:100]
        if ok is not None:
            if ok and not e["id"]:
                raise ValueError("This campaign has no page on Content Rewards, so its links can't be sent.")
            if ok and _NO_AI.search(e["brief"] or ""):
                raise ValueError("This campaign does not allow AI. TurboCut can't post for it.")
            c["ok"], c["ok_at"] = bool(ok), time.time()
        _write(d)
        return _camp(e, _me(d))


def mark(keys: list, used: bool):
    """Clips the person already posted somewhere else (or wants back)."""
    with _lock:
        d = _read()
        me = _me(d)
        for k in keys[:500]:
            if not re.fullmatch(r"[\w\-]{1,60}/[\w\-]{1,40}", str(k)):
                continue
            if used:
                me["used"][k] = time.time()
            else:
                me["used"].pop(k, None)
        _write(d)
    if not used:
        with posting._lock:
            unsure = [p for p in posting._mine() if p.get("doubt") and f"{p['job']}/{p['clip']}" in keys]
            for p in unsure:
                p.pop("doubt")
            if unsure:
                posting._save()


# ------------------------------------------------------------------ the plan
def plan(keys: list, account_ids: list, start=None, gap=20, each=1) -> dict:
    """Which clip goes where and when. Nothing is saved or queued. Accounts take turns, and so do campaigns."""
    me = _me(_read())
    camps = {c["key"]: c for c in (_camp(e, me) for e in creators.lib_all()) if c["key"] in keys}
    if not camps:
        raise ValueError("Pick at least one campaign.")
    for c in camps.values():
        if not c["ok"] or not c["platforms"]:
            raise ValueError(f"Check the rules of {c['name']} first.")
    accs = [a for a in _accounts() if a["id"] in account_ids]
    if not accs:
        raise ValueError("Pick at least one account.")
    gap = max(GAPS[0], min(GAPS[-1], int(gap)))
    each = max(1, min(5, int(each)))
    t = max(time.time() + 120, float(start or 0))
    if t > time.time() + posting.MAX_AHEAD:
        raise ValueError("Posts can be planned up to a year ahead.")
    left = {k: [c for c in _clips(me) if c["campaign"] == k and not c["taken"]] for k in camps}
    count = dict.fromkeys(camps, 0)
    busy = [p["due_at"] for p in posting._mine() if p["status"] == "scheduled"]
    rows, empty = [], []
    for _ in range(each):
        for a in accs:
            can = [k for k in camps if a["platform"] in camps[k]["platforms"] and left[k]]
            if not can:
                if a["name"] not in empty:
                    empty.append(a["name"])
                continue
            k = min(can, key=lambda x: (count[x], -left[x][0]["score"]))
            c = left[k].pop(0)
            count[k] += 1
            while any(abs(b - t) < gap * 60 for b in busy):        # what is in the queue already keeps its distance too
                t = min(b for b in busy if abs(b - t) < gap * 60) + gap * 60
            rows.append({**{x: c[x] for x in ("job", "clip", "campaign", "title", "cover", "score")}, "campaign_name": camps[k]["name"],
                         "account": a["id"], "account_name": a["name"], "platform": a["platform"], "at": t})
            t += gap * 60
            if len(rows) >= MAX_ROWS:
                break
        if len(rows) >= MAX_ROWS:
            break
    return {"rows": rows, "empty": empty, "left": {k: len(v) for k, v in left.items()}}


def approve(rows: list) -> int:
    """Queue an approved plan, all of it or nothing. Every rule is checked again: the page may be out of date."""
    if not rows or len(rows) > MAX_ROWS:
        raise ValueError("There is nothing in this plan.")
    try:                               # a plan that starts "now" and was read for a while: every post moves by the same minutes
        behind = time.time() - min(float(r.get("at")) for r in rows)
    except (TypeError, ValueError):
        behind = 0
    if 0 < behind < 1800:
        rows = [{**r, "at": float(r["at"]) + behind + 30} for r in rows]
    with _lock, posting._lock:
        me = _me(_read())
        if not me.get("content"):
            raise ValueError("Sign in to Content Rewards first, so the links can be sent.")
        camps = {c["key"]: c for c in (_camp(e, me) for e in creators.lib_all())}
        accs, taken, seen, ready = {a["id"]: a for a in _accounts()}, _taken(me), set(), []
        for r in rows:
            job = jobs.get(str(r.get("job")))
            clip = next((c for c in job["clips"] if c["id"] == r.get("clip")), None) if job else None
            if not clip or clip.get("status") != "done":
                raise ValueError("A clip in this plan is no longer there. Make the plan again.")
            k, a, camp = f"{job['id']}/{clip['id']}", accs.get(r.get("account")), camps.get(job.get("campaign"))
            if k in taken or k in seen:
                raise ValueError(f"This clip was already used: {clip.get('title') or clip.get('hook')}")
            if not a:
                raise ValueError("An account in this plan was disconnected. Make the plan again.")
            if not camp or not camp["ok"] or camp["no_ai"] or a["platform"] not in camp["platforms"]:
                raise ValueError(f"{(camp or {}).get('name', 'That campaign')} does not take clips on {a['name']}.")
            seen.add(k)
            ready.append((job, clip, a["id"], posting._when(r.get("at")), camp))
        made = 0
        for job, clip, aid, at, camp in ready:
            made += len(posting.enqueue(job, clip, [aid], at=at, paid=True, link={
                "campaign": camp["key"], "id": camp["id"], "name": camp["name"], "must": camp["must"], "state": "wait", "approved": time.time()}))
        return made


# ------------------------------------------------------------------ handing in the link
def _public(p: dict):
    """(is it out, when it came out, why not). TikTok's own page tells a video under review from one that is out."""
    import httpx
    ua = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36", "Accept-Language": "en"}
    if p["platform"] == "youtube":
        r = httpx.get("https://www.youtube.com/oembed", params={"format": "json", "url": f"https://www.youtube.com/watch?v={p['remote_id']}"}, timeout=15)
        return r.status_code == 200, p["posted_at"], ""
    r = httpx.get(p["url"], headers=ua, timeout=20, follow_redirects=True)
    m = re.search(r'__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', r.text, re.S)
    d = json.loads(m[1])["__DEFAULT_SCOPE__"].get("webapp.video-detail", {}) if m else {}
    i = (d.get("itemInfo") or {}).get("itemStruct") or {}
    if d.get("statusCode") == 0 and i.get("id") == p["remote_id"] and not i.get("privateItem"):
        return True, float(i.get("createTime") or p["posted_at"]), ""
    return False, p["posted_at"], str(d.get("statusMsg") or "")


def _set(p, state, error="", tell=True):
    p["link"].update(state=state, error=error, at=time.time())
    posting._save()
    if error and tell:
        alerts.notify(f"link not sent ({p['link']['name']}, {p['title']}): {error}", kind="post")


def _hand_in(p: dict):
    l = p["link"]
    if time.time() < l.get("next", 0) and time.time() - p["posted_at"] < WINDOW:
        return None
    try:
        out, since, why = _public(p)
    except Exception:  # noqa: BLE001 - no answer now: asked again on the next round
        out, since, why = False, p["posted_at"], ""
    if time.time() - since > WINDOW:
        return _set(p, "late", ("The 30 minutes to send the link have passed. " + l.get("error", "")).strip() if out or why != "status_reviewing"
                    else "TikTok kept the video under review for more than 30 minutes.")
    if not out:
        return None
    _set(p, "sending")
    try:
        window_accounts.submit_link(l["id"], p["url"])
        _set(p, "sent")
        creators.log(p["creator"], f"Link sent to {l['name']}: {p['title']}") if p.get("creator") else None
    except window_accounts.NotSent as e:          # the button was not pressed: safe to try again
        l["tries"] = l.get("tries", 0) + 1
        if isinstance(e, window_accounts.SignedOut):
            signed_out()
        if e.final:
            _set(p, "failed", str(e))
        else:                                    # until the 30 minutes are over; the third time the person hears of it
            l["next"] = time.time() + min(300, 60 * l["tries"])
            _set(p, "wait", str(e), tell=l["tries"] == 3)
    except Exception as e:  # noqa: BLE001
        _set(p, "check", f"{str(e)[:200]} Check My submissions on Content Rewards before sending it by hand.")
    return None


def _round():
    for p in [p for p in list(posting._posts) if p["status"] == "posted" and (p.get("link") or {}).get("state") == "wait" and p.get("user")]:
        try:
            with ctx.as_user(p["user"]):
                _hand_in(p)
        except Exception:  # noqa: BLE001
            pass


def _loop():
    while True:
        time.sleep(20)
        _round()


def resend(pid: str):
    """Pressed by the person, after looking: try this link again."""
    with posting._lock:
        p = next((p for p in posting._mine() if p["id"] == pid and p.get("link")), None)
        if not p or p["status"] != "posted" or p["link"]["state"] not in ("failed", "check"):
            raise ValueError("This link can't be sent again.")
        p["link"].update(state="wait", tries=0, next=0, error="")
        posting._save()


# ------------------------------------------------------------------ the sign-in on Content Rewards
def sign_in(done: bool) -> dict:
    if not done:
        window_accounts.content_begin()
        return {"open": True}
    window_accounts.content_finish()
    with _lock:
        d = _read()
        _me(d)["content"] = time.time()
        _write(d)
    return {"signed_in": True}


def signed_out():
    """The site asked for the sign-in again: the page says so, instead of links failing in silence."""
    with _lock:
        d = _read()
        if not _me(d).pop("content", None):
            return
        _write(d)
    alerts.notify("Content Rewards signed out. Sign in again on the Central page, or links will not be sent.", kind="post")


def start():
    if posting._broken:
        return
    with posting._lock:
        late = []
        for p in posting._posts:
            if not p.get("link"):
                continue
            if p["link"]["state"] == "sending":       # closed while the button was being pressed
                p["link"].update(state="check", error="TurboCut closed while sending this link. Check My submissions on Content Rewards.")
            if p["status"] == "scheduled" and p["due_at"] < time.time() - 300:
                late.append(p)
        posting.spread(late)
        posting._save()
    threading.Thread(target=_loop, daemon=True).start()
