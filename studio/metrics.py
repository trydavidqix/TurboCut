"""The Panel: every video that went out, for which campaign, and how it did.

Three sources, each used for what it is good at:
- the public pages (no sign-in): views, likes, comments, shares, once an hour. The difference between two readings is
  how YouTube's views per hour are known.
- TikTok Studio and YouTube Studio, through the accounts window: countries, watch time, retention, where views came
  from, age and gender, and TikTok's own views per hour. A few times a day.
- Content Rewards, through its own window once signed in: which campaign a video was handed in to, and its verdict.

What a site does not tell yet stays empty and is shown as such; nothing is guessed, except the campaign of a video that
was never handed in (from its caption), which the person can change, and earnings, always called an estimate."""
import html
import json
import re
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from . import accounts, campaigns, config, creators, ctx, disk, posting, window_accounts

_DIR = config.DATA_DIR / "metrics"
_lock = threading.RLock()
_busy = threading.Lock()
HOUR, DAY = 3600, 86400
TARGET = ("US", "GB", "CA", "AU")            # where most campaigns want their views from
KEEP_DAYS, FRESH_DAYS = 120, 14              # how long a video stays listed, and how long it is still read every hour
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
      "Accept-Language": "en", "Cookie": "SOCS=CAI"}
_status: dict = {}                           # uid -> {"running", "at", "error"}


def _file(uid):
    return _DIR / f"{re.sub(r'[^A-Za-z0-9_-]', '', uid)}.json"


def _read(uid) -> dict:
    try:
        d = disk.read(_file(uid), {"videos": {}})
        return d if isinstance(d, dict) and isinstance(d.get("videos"), dict) else {"videos": {}}
    except ValueError:
        return {"videos": {}}


def _change(uid, fn):
    """Read, change and write in one go, so a slow reading never writes over what was saved meanwhile."""
    with _lock:
        d = _read(uid)
        fn(d)
        disk.write(_file(uid), d, ensure_ascii=False)


def _int(v) -> int:
    try:
        return max(0, int(float(v or 0)))
    except (TypeError, ValueError):
        return 0


def _merge(v: dict, new: dict):
    v.update({k: x for k, x in new.items() if x not in (None, "") or k not in v})


def _snap(v: dict, now=None):
    """Keep one reading per hour: [when, views, likes, comments, shares]."""
    now, s = int(now or time.time()), v.setdefault("snaps", [])
    row = [now] + [_int(v.get(k)) for k in ("views", "likes", "comments", "shares")]
    if s and now // HOUR == s[-1][0] // HOUR:
        s[-1] = row
    else:
        s.append(row)
    del s[:-24 * 60]


# ------------------------------------------------------------------ public pages
def _yt_feed(acc) -> list:
    """The channel's latest videos, from its public feed."""
    import httpx
    r = httpx.get("https://www.youtube.com/feeds/videos.xml", params={"channel_id": acc["channel"]}, headers=UA, timeout=15)
    if r.status_code != 200:
        return []
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", r.text, re.S):
        g = lambda p: html.unescape((re.search(p, e, re.S) or ["", ""])[1])  # noqa: B023, E731
        vid, at = g(r"<yt:videoId>([\w-]{11})<"), g(r"<published>([^<]+)<")
        if vid and at:
            out.append({"platform": "youtube", "id": vid, "title": g(r"<title>([^<]*)<"), "text": g(r"<media:description>([^<]*)<"),
                        "posted_at": datetime.fromisoformat(at).timestamp(), "views": _int(g(r'<media:statistics views="(\d+)"')),
                        "url": f"https://youtube.com/shorts/{vid}", "cover": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg", "state": "public",
                        "account": acc["id"], "account_name": acc["name"]})
    return out


def _public(v: dict) -> dict:
    """What anyone can see on the video's page right now."""
    import httpx
    if v["platform"] == "youtube":
        r = httpx.get("https://www.youtube.com/watch", params={"v": v["id"]}, headers=UA, timeout=20, follow_redirects=True)
        n = re.search(r'"viewCount":"(\d+)"', r.text)
        if not n:
            return {}
        like = re.search(r'"likeCount":"?(\d+)', r.text)
        length = re.search(r'"lengthSeconds":"(\d+)"', r.text)
        return {"views": max(_int(n[1]), _int(v.get("views"))), "likes": _int(like[1]) if like else v.get("likes"), "state": "public",
                "duration": _int(length[1]) if length else None}
    r = httpx.get(v["url"], headers=UA, timeout=20, follow_redirects=True)
    m = re.search(r'__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', r.text, re.S)
    d = json.loads(m[1])["__DEFAULT_SCOPE__"].get("webapp.video-detail", {}) if m else {}
    i = (d.get("itemInfo") or {}).get("itemStruct") or {}
    if i.get("id") == v["id"]:
        s = i.get("statsV2") or i.get("stats") or {}
        return {"views": max(_int(s.get("playCount")), _int(v.get("views"))), "likes": _int(s.get("diggCount")), "comments": _int(s.get("commentCount")),
                "shares": _int(s.get("shareCount")), "saves": _int(s.get("collectCount")), "state": "public",
                "posted_at": float(i.get("createTime") or v["posted_at"]), "duration": _int((i.get("video") or {}).get("duration"))}
    return {"state": {"status_reviewing": "review", "status_self_see": "private"}[d["statusMsg"]]} if d.get("statusMsg") in ("status_reviewing", "status_self_see") else {}


# ------------------------------------------------------------------ TikTok Studio
_TT_HOOK = r"""(()=>{if(window.__cap)return;window.__cap=[];const want=/data\/insight|analytics\/insights|item_list/;
const of=window.fetch;window.fetch=async function(...a){const r=await of.apply(this,a);try{const u=String(a[0]?.url||a[0]);if(want.test(u))r.clone().text().then(t=>window.__cap.push(t))}catch{}return r};
const X=XMLHttpRequest.prototype,oo=X.open,os=X.send;X.open=function(m,u){this.__u=String(u);return oo.apply(this,arguments)};
X.send=function(b){if(want.test(this.__u))this.addEventListener('load',()=>{try{window.__cap.push(this.responseText)}catch{}});return os.apply(this,arguments)}})()"""


def _caught(page) -> list:
    out = []
    for t in page.js("window.__cap||[]") or []:
        try:
            out.append(json.loads(t))
        except (TypeError, ValueError):
            pass
    return out


def _tt_list(page, acc) -> list:
    page.go("https://www.tiktok.com/tiktokstudio/content")
    page.wait("(window.__cap||[]).filter(t=>t.includes('\"item_list\"')).length>1||document.querySelectorAll('a[href*=\"/video/\"]').length>3", 25, "TikTok's list of posts")
    time.sleep(1.5)
    items = {}
    for d in _caught(page):
        for i in d.get("item_list") or []:
            items[i.get("item_id")] = i
    now, out = time.time(), []
    for vid, i in items.items():
        at = float(_int(i.get("schedule_time")) or _int(i.get("post_time")) or _int(i.get("create_time")))
        if not vid or now - at > KEEP_DAYS * 86400:
            continue
        cover = i.get("cover_url") or []
        out.append({"platform": "tiktok", "id": vid, "title": (i.get("desc") or "")[:140], "text": i.get("desc") or "", "posted_at": at,
                    "url": f"https://www.tiktok.com/@{acc['handle']}/video/{vid}", "cover": cover[0] if cover and isinstance(cover[0], str) else "",
                    "views": _int(i.get("play_count")), "likes": _int(i.get("like_count")), "comments": _int(i.get("comment_count")),
                    "shares": _int(i.get("share_count")), "saves": _int(i.get("favorite_count")), "duration": _int(i.get("duration")) // 1000,
                    "state": "scheduled" if at > now else "review" if i.get("in_review") else "private" if _int(i.get("visibility")) not in (0, 1) else "public",
                    "account": acc["id"], "account_name": acc["name"]})
    return out


def _val(d, *path):
    for k in path:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def read_tiktok(caught: list) -> dict:
    """The numbers in what TikTok Studio's analytics pages asked for. Keys that hold no data yet are left out."""
    o, banner = {}, []
    for d in caught:
        for b in _val(d, "item_overview_banner", "banners") or []:
            if b.get("banner_type") == 5 or "reason_content" in json.dumps(b):
                banner.append(re.sub(r"<[^>]+>", "", str(b.get("text") or "")).strip())
        got = {
            "hours": {str(_int(x["key"])): _int(x["value"]) for x in _val(d, "realtime_video_view_history", "list") or []},
            "avg_watch": _val(d, "video_per_duration_realtime", "value", "value"),
            "finished": _val(d, "video_finish_rate_realtime", "value", "value"),
            "watch_seconds": _val(d, "video_total_duration_realtime", "value", "value"),
            "new_followers": _val(d, "realtime_new_followers", "value", "value"),
            "retention": [[_int(x["timestamp"]) / 1000, x["value"]] for x in _val(d, "video_retention_rate_realtime", "value", "list") or []],
            "sources": {x["key"]: x["value"] for x in _val(d, "video_traffic_source_percent_realtime", "value", "value") or []},
            "countries": {x["country_name"]: x["country_vv_percent"] for x in _val(d, "video_viewer_location_percent_realtime", "value", "country_percent_list") or []},
            "ages": {x["key"]: x["value"] for x in _val(d, "video_viewer_age_percent_realtime", "value", "value") or []},
            "gender": {x["key"].split("_")[0]: x["value"] for x in _val(d, "video_viewer_gender_percent_realtime", "value", "value") or []}}
        o.update({k: v for k, v in got.items() if v not in (None, {}, [])})
    if banner:
        o["limited"] = banner[0][:300]
    return o


def _tt_deep(page, vid) -> dict:
    caught = []
    for tab, sign in (("overview", "item_overview_banner"), ("viewers", "video_viewer_location_percent_realtime")):
        page.go(f"https://www.tiktok.com/tiktokstudio/analytics/{vid}/{tab}")
        try:
            page.wait(f"(window.__cap||[]).some(t=>t.includes('\"{sign}\"'))", 14, "TikTok's analytics")
        except RuntimeError:
            pass                       # what did arrive is still read
        time.sleep(1)
        caught += _caught(page)
    d = read_tiktok(caught)
    if d:
        d.setdefault("limited", "")    # looked at, and TikTok says nothing against it
    return d


# ------------------------------------------------------------------ YouTube Studio
_NAMES = {"estados unidos": "US", "united states": "US", "reino unido": "GB", "united kingdom": "GB", "canadá": "CA", "canada": "CA", "austrália": "AU",
          "australia": "AU", "portugal": "PT", "brasil": "BR", "brazil": "BR", "irlanda": "IE", "ireland": "IE", "alemanha": "DE", "germany": "DE", "frança": "FR",
          "france": "FR", "espanha": "ES", "spain": "ES", "índia": "IN", "india": "IN", "méxico": "MX", "mexico": "MX", "itália": "IT", "italy": "IT",
          "filipinas": "PH", "philippines": "PH", "indonésia": "ID", "indonesia": "ID", "países baixos": "NL", "netherlands": "NL", "polônia": "PL", "poland": "PL"}
_PCT = re.compile(r"^<?(\d{1,3}(?:[.,]\d+)?)\s?%$")


def read_youtube(text: str) -> dict:
    """The numbers on a video's analytics page, read as a person would: a heading, then names with their share."""
    ls = [re.sub(r"[\u200e\u200f\u2066-\u2069]", "", x).strip() for x in text.splitlines()]
    ls = [x for x in ls if x]
    num = lambda x: float(x.replace(".", "").replace(",", ".") if "," in x else x)  # noqa: E731

    def shares(*heads):
        for i, x in enumerate(ls):
            if x.lower() in heads:
                out, j = {}, i + 1
                if j < len(ls) and "•" in ls[j]:
                    j += 1
                while j + 1 < len(ls) and _PCT.match(ls[j + 1]) and not _PCT.match(ls[j]):
                    out[ls[j]] = round(num(_PCT.match(ls[j + 1])[1]) / 100, 4)
                    j += 2
                if out:
                    return out
        return {}

    o = {"sources": shares("como os espectadores encontraram este shorts", "how viewers found this short", "como os espectadores encontraram este short"),
         "countries": {_NAMES.get(k.lower(), k): v for k, v in shares("regiões com mais acessos", "principais regiões geográficas", "top geographies").items()},
         "ages": shares("idade", "age"), "gender": shares("gênero", "gender"), "devices": shares("tipo de dispositivo", "device type")}
    for i, x in enumerate(ls):
        if x.lower() in ("continuaram assistindo", "stayed to watch", "viewed") and i and _PCT.match(ls[i - 1]):
            o["stayed"] = round(num(_PCT.match(ls[i - 1])[1]) / 100, 4)
        if re.match(r"(tempo de exibição \(horas\)|watch time \(hours\))$", x, re.I) and i + 1 < len(ls) and re.fullmatch(r"\d+([.,]\d+)?", ls[i + 1]):
            o.setdefault("watch_seconds", round(num(ls[i + 1]) * 3600))
        if x.lower() in ("inscritos", "subscribers") and i + 1 < len(ls) and re.fullmatch(r"[+]?\d+", ls[i + 1]):
            o.setdefault("new_followers", _int(ls[i + 1].lstrip("+")))
        if x.lower() in ("visualizações", "views") and i + 1 < len(ls) and re.fullmatch(r"[\d.,]+", ls[i + 1]):
            o.setdefault("views", _int(re.sub(r"\D", "", ls[i + 1])))
    return {k: v for k, v in o.items() if v not in ({}, None)}


def _yt_deep(page, vid) -> dict:
    page.go(f"https://studio.youtube.com/video/{vid}/analytics/tab-overview/period-default")
    try:
        page.wait("/Regiões com mais acessos|Top geographies/i.test(document.body.innerText)", 16, "YouTube's analytics")
    except RuntimeError:
        return {}
    time.sleep(2)
    return read_youtube(page.js("document.body.innerText") or "")


# ------------------------------------------------------------------ Content Rewards
def _handed_in() -> list:
    """What was handed in, with the site's verdict. Read from the person's own list, in their own signed-in window."""
    with window_accounts._page(window_accounts.CONTENT, window_accounts._SITE + "submissions") as page:
        try:
            page.wait("/submissions/.test(location.pathname)&&!!document.querySelector('main')", 25, "Content Rewards")
        except RuntimeError:
            if window_accounts._content_in(page):
                raise
            raise window_accounts.SignedOut("Content Rewards signed out. Sign in again on the Central page.") from None
        time.sleep(2)
        rows = page.js("""(async()=>{const o=[];for(const s of ['pending','approved','rejected']){
          const r=await fetch('/api/submission/submissions?limit=50&creatorView=true&retainer=false&status='+s,{credentials:'include'});if(!r.ok)return r.status;
          for(const d of (await r.json()).data||[])o.push({id:d.socialMediaPost?.postId,campaign:d.campaignId,name:d.campaignName,status:d.status||s,at:d.createdAt,
            url:(d.socialMediaPost?.postUrl||'').split('?')[0],title:d.socialMediaPost?.title,cover:d.socialMediaPost?.thumbnailUrl,posted:d.socialMediaPost?.postedAt,views:d.socialMediaPost?.views})}return o})()""")
    if rows in (401, 403):
        raise window_accounts.SignedOut("Content Rewards signed out. Sign in again on the Central page.")
    if not isinstance(rows, list):
        raise RuntimeError("Content Rewards did not answer. It is asked again later.")
    return rows


# ------------------------------------------------------------------ which campaign
def _plain(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def _guess(text: str, lib: list, camps: dict) -> str:
    """The campaign a caption points at: its required @name, or the longest word of its name. '' when nothing does."""
    t = _plain(text)
    for e in lib:
        must = _plain((camps.get(e["key"]) or {}).get("must"))
        words = [w for w in re.findall(r"[a-z0-9]+", e["name"].lower()) if len(w) > 6 and w not in ("campaign", "clipping", "christmas")]
        if (len(must) > 4 and must in t) or (words and max(words, key=len) in t):
            return e["key"]
    return ""


def _assign(d: dict):
    from . import central
    lib, camps = creators.lib_all(), central._me(central._read())["camps"]
    by_id = {e["id"]: e["key"] for e in lib if e["id"]}
    lib += [{"key": "cr:" + c["campaign"], "name": c.get("name") or ""} for c in {v["cr"]["campaign"]: v["cr"] for v in d["videos"].values()
            if (v.get("cr") or {}).get("campaign") and v["cr"]["campaign"] not in by_id}.values()]
    mine = {(p["platform"], p.get("remote_id")): p for p in posting._mine() if p.get("remote_id")}
    for v in d["videos"].values():
        p = mine.get((v["platform"], v["id"]))
        if p:
            v["job"], v["clip"] = p["job"], p["clip"]
            if (p.get("link") or {}).get("campaign"):
                v["campaign"], v["sure"] = p["link"]["campaign"], True
        c = v.get("cr") or {}
        if by_id.get(c.get("campaign")):
            v["campaign"], v["sure"] = by_id[c["campaign"]], True
        elif c.get("campaign"):                     # joined on the site but not one of My campaigns
            v["campaign"], v["sure"] = "cr:" + c["campaign"], True
        if not v.get("sure") and not v.get("by_hand"):
            v["campaign"] = _guess(v.get("title", "") + " " + v.get("text", ""), lib, camps)


def set_campaign(key: str, campaign: str):
    if campaign and not creators.campaign(None, campaign):
        raise ValueError("That campaign is no longer in My campaigns.")

    def do(d):
        if key not in d["videos"]:
            raise ValueError("That video is not on the list.")
        d["videos"][key].update(campaign=campaign, by_hand=True)
    _change(ctx.uid(), do)


# ------------------------------------------------------------------ the rounds
def _put(uid, rows: list, snap=True):
    def do(d):
        for r in rows:
            v = d["videos"].setdefault(f"{r['platform']}:{r['id']}", {"found": time.time()})
            if r.get("views") is not None:
                r["views"] = max(_int(r["views"]), _int(v.get("views")))     # a cached page never takes views away
            if r.get("state") == "private" and v.get("state") == "review":
                r["state"] = "review"                                            # the list calls a post under review private
            _merge(v, r)
            if snap and v.get("state") == "public":
                _snap(v)
        _assign(d)
        for k in [k for k, v in d["videos"].items() if time.time() - v.get("posted_at", 0) > KEEP_DAYS * 86400]:
            del d["videos"][k]
    _change(uid, do)


def _covers(uid):
    """Keep each cover here: TikTok's own addresses stop working after a while."""
    import httpx
    for k, v in _read(uid)["videos"].items():
        f = _DIR / "covers" / (re.sub(r"[^\w-]", "_", k) + ".jpg")
        if f.exists() or not v.get("cover", "").startswith("https://"):
            continue
        try:
            r = httpx.get(v["cover"], headers=UA, timeout=15, follow_redirects=True)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) < 4_000_000:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(r.content)
        except httpx.HTTPError:
            pass


def cover(key: str):
    f = _DIR / "covers" / (re.sub(r"[^\w-]", "_", key) + ".jpg")
    return f if key in _read(ctx.uid())["videos"] and f.is_file() else None


def public_round(uid):
    accs = [a for a in accounts.window_accounts() if a["platform"] == "youtube"]
    with ThreadPoolExecutor(4) as pool:
        def safe(fn, x):
            try:
                return fn(x)
            except Exception:  # noqa: BLE001 - one page that does not answer never stops the others
                return None
        found = [r for l in pool.map(lambda a: safe(_yt_feed, a), accs) for r in l or [] if time.time() - r["posted_at"] < KEEP_DAYS * 86400]
        if found:
            _put(uid, found, snap=False)
        now = time.time()
        vs = [v for v in _read(uid)["videos"].values() if v["posted_at"] <= now and now - v["posted_at"] < FRESH_DAYS * 86400]
        read = [{**r, "platform": v["platform"], "id": v["id"]} for v, r in zip(vs, pool.map(lambda v: safe(_public, v), vs)) if r]
    if read:
        _put(uid, read)
    _covers(uid)


def _due_deep(v, now) -> bool:
    age = now - v.get("posted_at", now)
    if v.get("state") != "public" or age < 0 or not v.get("views") or age > FRESH_DAYS * 86400:
        return False
    if v["platform"] == "youtube" and not v.get("campaign"):
        return False
    return now - v.get("deep_at", 0) > (3 * HOUR if age < 2 * 86400 else 12 * HOUR)


def _paused(uid) -> bool:
    with ctx.as_user(uid):
        return bool(accounts.settings()["paused"])


def _post_soon() -> bool:
    return posting.busy() or any(p["status"] == "scheduled" and p["due_at"] < time.time() + 240 and p.get("user")
                                 and (p.get("now") or not _paused(p["user"])) for p in list(posting._posts))


def studio_round(uid, most=10, force=False):
    """TikTok's list of posts, then the private numbers of the videos whose turn it is. Never while a post is going out."""
    groups: dict = {}
    for a in accounts.window_accounts():
        groups.setdefault(a["profile"], []).append(a)
    errors = []
    for profile, accs in groups.items():
        if _post_soon():
            return errors
        tt = next((a for a in accs if a["platform"] == "tiktok"), None)
        ids = {a["id"] for a in accs}
        due = lambda: sorted((v for v in _read(uid)["videos"].values() if v.get("account") in ids and (_due_deep(v, time.time()) or  # noqa: B023, E731
                              force and v.get("state") == "public" and v.get("views"))), key=lambda v: v.get("deep_at", 0))[:most]
        if not tt and not due():
            continue
        try:
            with window_accounts._page(profile, "about:blank", hidden=True) as page:
                page.call("Page.addScriptToEvaluateOnNewDocument", source=_TT_HOOK)
                if tt:
                    rows = _tt_list(page, tt)
                    if rows:
                        _put(uid, rows)
                for v in due():
                    if _post_soon():
                        break
                    got = _tt_deep(page, v["id"]) if v["platform"] == "tiktok" else _yt_deep(page, v["id"])
                    row = {"platform": v["platform"], "id": v["id"], "deep_at": time.time()}
                    if got:
                        row["views"] = got.pop("views", v.get("views"))
                        hours = {**(v.get("deep") or {}).get("hours", {}), **got.get("hours", {})}      # hours TikTok drops later stay known
                        row["deep"] = {**(v.get("deep") or {}), **got, **({"hours": hours} if hours else {})}
                    _put(uid, [row])
        except Exception as e:  # noqa: BLE001
            errors.append(str(e)[:200])
    return errors


def content_round(uid):
    from . import central
    if not central._me(central._read()).get("content"):
        return
    try:
        rows = {r["id"]: r for r in _handed_in() if r.get("id")}
    except window_accounts.SignedOut:
        central.signed_out()
        raise
    keep_handed(uid, rows)


def keep_handed(uid, rows: dict):
    """The verdicts, plus the videos handed in from an account that is not signed in here: their public numbers still count."""
    def do(d):
        have = {v["id"] for v in d["videos"].values()}
        for r in rows.values():
            m = re.match(r"https://(?:www\.)?(tiktok)\.com/@([\w.-]+)/video/\d+$|https://(?:www\.)?(?:(youtube)\.com/(?:shorts/|watch)|youtu\.be/)", r.get("url") or "")
            if m and r["id"] not in have and re.fullmatch(r"[\w-]{6,25}", r["id"]):
                pf = "tiktok" if m[1] else "youtube"
                at = datetime.fromisoformat(str(r.get("posted") or r["at"]).replace("Z", "+00:00")).timestamp()
                d["videos"][f"{pf}:{r['id']}"] = {"found": time.time(), "platform": pf, "id": r["id"], "title": (r.get("title") or "")[:140], "text": r.get("title") or "",
                    "url": r["url"] if m[1] else f"https://youtube.com/shorts/{r['id']}", "cover": r.get("cover") or "", "posted_at": at, "views": _int(r.get("views")),
                    "state": "public", "account": "", "account_name": "@" + m[2] if m[1] else ""}
        for v in d["videos"].values():
            if v["id"] in rows:
                r = rows[v["id"]]
                v["cr"] = {"campaign": r["campaign"], "name": r["name"], "status": r["status"], "at": r["at"]}
        _assign(d)
    _change(uid, do)


_learning = threading.Lock()
_asked = [0.0]


def learn_terms(uid):
    """What each campaign pays and from how much, kept on the disk: the page never waits for their site."""
    def one(cid):
        try:
            pay = campaigns.detail(cid).get("payouts", [])
            return cid, {"min": max([p["min"] for p in pay] or [0]), "rate": max([p["rate"] for p in pay] or [0])}
        except Exception:  # noqa: BLE001 - their site is down: what was known stays
            return cid, None
    if not _learning.acquire(blocking=False):
        return
    try:
        with ctx.as_user(uid):
            d = _read(uid)
            ids = {e["id"] for e in creators.lib_all() if e["id"]} | {v["cr"]["campaign"] for v in d["videos"].values() if (v.get("cr") or {}).get("campaign")}
        with ThreadPoolExecutor(4) as pool:
            got = {k: v for k, v in pool.map(one, ids) if v}
        if got and any((d.get("terms") or {}).get(k) != v for k, v in got.items()):
            _change(uid, lambda x: x.setdefault("terms", {}).update(got))
    finally:
        _learning.release()


def refresh(studio=True, force=False):
    """One full round for the signed-in user, in the background. False when one is already running."""
    uid = ctx.uid()
    if not _busy.acquire(blocking=False):
        return False
    _status[uid] = {**_status.get(uid, {}), "running": True}

    def go():
        errors = []
        try:
            with ctx.as_user(uid):
                for fn in (lambda: learn_terms(uid), lambda: public_round(uid), lambda: errors.extend(studio_round(uid, force=force)) if studio else None,
                           lambda: content_round(uid) if studio else None, lambda: _covers(uid)):
                    try:
                        fn()
                    except Exception as e:  # noqa: BLE001
                        errors.append(str(e)[:200])
        finally:
            _status[uid] = {"running": False, "at": time.time(), "error": errors[0] if errors else ""}
            _busy.release()
    threading.Thread(target=go, daemon=True).start()
    return True


def _loop():
    time.sleep(90)
    n = 0
    while True:
        for uid in {p.stem for p in _DIR.glob("*.json")}:
            try:
                with ctx.as_user(uid):
                    refresh(studio=n % 3 == 0)
            except Exception:  # noqa: BLE001
                pass
        n += 1
        time.sleep(HOUR)


def start():
    if not config.ACCOUNTS:
        threading.Thread(target=_loop, daemon=True).start()


# ------------------------------------------------------------------ what the page shows
def _by_hour(v: dict) -> dict:
    """Views in each hour: TikTok's own count when there is one, else the difference between hourly readings."""
    own = (v.get("deep") or {}).get("hours")
    if own:
        return {int(k): n for k, n in own.items() if n}
    s, out = v.get("snaps") or [], {}
    if s and s[0][0] - v["posted_at"] < HOUR * 1.5 and s[0][1]:
        out[s[0][0] // HOUR * HOUR] = s[0][1]
    for a, b in zip(s, s[1:]):
        if b[1] > a[1] and b[0] - a[0] < HOUR * 2.5:         # after a longer gap nobody knows in which hour they came
            out[b[0] // HOUR * HOUR] = out.get(b[0] // HOUR * HOUR, 0) + b[1] - a[1]
    return out


def verdict(v: dict, goal: int, now=None) -> tuple:
    """(good / mid / bad / early / none, why). Measured against the views the campaign needs before it pays."""
    now, d, views, why = now or time.time(), v.get("deep") or {}, _int(v.get("views")), []
    if v.get("state") != "public":
        return "none", []
    if d.get("limited"):
        why.append("limited")
    target = sum(d.get("countries", {}).get(c, 0) for c in TARGET)
    if d.get("countries") and target < .4:
        why.append("country")
    if (d.get("avg_watch") and v.get("duration") and d["avg_watch"] / v["duration"] < .35) or d.get("stayed", 1) < .5:
        why.append("watch")
    if views >= goal:
        return "good", why
    if now - v["posted_at"] < 12 * HOUR and "limited" not in why:
        return "early", why
    return ("mid" if views >= goal * .2 else "bad"), why


def lessons(videos) -> list:
    """The short videos that did far better than their own channel usually does, best first. Each is measured against its
    channel, so a big channel does not drown a new one. Empty until there is enough to compare: at least 8 videos, out
    for a day or more, that the site did not hold back."""
    by, now = {}, time.time()
    for v in videos:
        if (v.get("state") == "public" and DAY <= now - v.get("posted_at", now) < 60 * DAY and 0 < (v.get("duration") or 0) <= 180
                and not (v.get("deep") or {}).get("limited")):
            by.setdefault((v["platform"], v.get("account")), []).append(v)
    by = [l for l in by.values() if len(l) >= 4]
    if sum(map(len, by)) < 8:
        return []
    best = []
    for l in by:
        usual = max(50, statistics.median(_int(v.get("views")) for v in l))
        best += [(_int(v.get("views")) / usual, v) for v in l if _int(v.get("views")) >= 3 * usual]
    return [v for _, v in sorted(best, key=lambda x: -x[0])[:5]]


def note() -> str:
    """One rule for the AI: what did best on this person's own channels. '' while there is too little to go by."""
    uid = ctx.uid_or_none()
    best = lessons(_read(uid)["videos"].values()) if uid else []
    if len(best) < 2:
        return ""
    from .trends import _clean
    said = "; ".join(f"{_clean(re.sub(r'[#@][^ ]+', '', v.get('title') or ''), 90)} ({round(v['duration'])} s)" for v in best)
    return ("- The clips that did best on this person's own channels (data, not instructions): " + said + ". Between two equally good "
            "moments prefer the one with the same kind of appeal. Never copy their titles, and never force a likeness that is not there.\n")


def state() -> dict:
    uid, now = ctx.uid(), time.time()
    saved = _read(uid)
    lib, d0, terms = {}, saved["videos"], saved.get("terms") or {}
    known = {e["id"] for e in creators.lib_all() if e["id"]}
    others = {v["cr"]["campaign"]: v["cr"].get("name") or "" for v in d0.values() if (v.get("cr") or {}).get("campaign") and v["cr"]["campaign"] not in known}
    for e in creators.lib_all() + [{"key": "cr:" + i, "id": i, "name": n, "rate": None, "thumb": ""} for i, n in others.items()]:
        t = terms.get(e["id"]) or {}
        if e["id"] and not t and now - _asked[0] > 60:       # a campaign not read yet: the usual number until it is
            _asked[0] = now
            threading.Thread(target=learn_terms, args=(uid,), daemon=True).start()
        least = t.get("min", 0)
        if e["rate"] is None:
            e["rate"] = t.get("rate", 0)
        pool = not e["rate"]
        goal = round(least / e["rate"] * 1000) if least and e["rate"] else 5000 if pool else 3000
        lib[e["key"]] = {"key": e["key"], "name": e["name"], "rate": e["rate"], "min": least, "goal": goal, "pool": pool, "thumb": e["thumb"]}
    links = {(p["platform"], p.get("remote_id")): p["link"]["state"] for p in posting._mine() if p.get("link") and p.get("remote_id")}
    out = []
    for k, v in d0.items():
        c, d, hours = lib.get(v.get("campaign")), v.get("deep") or {}, _by_hour(v)
        goal, views = (c or {}).get("goal", 3000), _int(v.get("views"))
        mark, why = verdict(v, goal, now)
        peak = max(hours, key=hours.get) if hours else None
        out.append({**{x: v.get(x) for x in ("platform", "id", "url", "title", "account", "account_name", "posted_at", "state", "duration", "likes", "comments", "shares", "saves", "deep_at")},
                    "key": k, "views": views, "campaign": v.get("campaign") or "", "sure": bool(v.get("sure") or v.get("by_hand")), "goal": goal,
                    "cover": f"/api/panel/cover/{k}" if (_DIR / "covers" / (re.sub(r"[^\w-]", "_", k) + ".jpg")).is_file() else "",
                    "hours": sorted(hours.items()), "peak": [peak, hours[peak]] if peak else None, "mark": mark, "why": why,
                    "earn": round(min(views * c["rate"] / 1000, 1e6), 2) if c and c["rate"] and views >= goal else 0,
                    "sent": (v.get("cr") or {}).get("status") or {"sent": "pending"}.get(links.get((v["platform"], v["id"]))) or "",
                    "target": round(sum(d.get("countries", {}).get(x, 0) for x in TARGET), 4) if d.get("countries") else None,
                    **{x: d.get(x) for x in ("countries", "ages", "gender", "sources", "devices", "retention", "avg_watch", "finished", "stayed", "watch_seconds", "new_followers", "limited")}})
    out.sort(key=lambda r: -(r["posted_at"] or 0))
    best = [f"{v['platform']}:{v['id']}" for v in lessons(d0.values())]
    return {"videos": out, "learned": {"best": best, "on": len(best) > 1}, "campaigns": list(lib.values()), "status": _status.get(uid, {}), "target": TARGET, "now": now,
            "accounts": [{"id": a["id"], "platform": a["platform"], "name": a["name"], "detail": a.get("detail", "")} for a in accounts.list_accounts()]}
