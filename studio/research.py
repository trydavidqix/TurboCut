"""TurboCut's own YouTube research, from public pages only: no key, no sign-in, no other company's service.

- breakout: how many times a Short beat what its channel usually gets, so luck of a big channel is not mistaken for a topic
- tags: what the Shorts that are taking off are tagged with
- phrase score: demand (views per hour this week's Shorts on it get) against competition (how many already use it in
  the title). YouTube does not publish how many people search a phrase, so this is an estimate and is called one."""
import json
import math
import re
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

HEAD = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
        "Accept-Language": "en-US", "Cookie": "SOCS=CAI"}
_UNIT = {"": 1, "K": 1e3, "M": 1e6, "B": 1e9, "thousand": 1e3, "million": 1e6, "billion": 1e9}
_SHOWN = re.compile(r'"accessibilityText":"(?:[^"\\]|\\.)*?, ([\d.,]+)(?: (thousand|million|billion))? views? - play Short"')
_SMALL = {"the", "and", "for", "you", "with", "this", "that", "are", "was", "his", "her", "how", "why", "what", "when", "from", "into", "shorts", "short"}


def _get(url, **params):
    import httpx
    r = httpx.get(url, params={**params, "hl": "en", "gl": "US"}, headers=HEAD, timeout=20, follow_redirects=True)
    return r.text if r.status_code == 200 else ""


def words(text) -> list:
    return [w for w in re.findall(r"\w+", str(text).lower()) if w not in _SMALL and (len(w) > 1 or w.isdigit())]


def read_watch(page: str, now=None) -> dict:
    """A video's own page: exact views and time, channel, subscribers, tags."""
    def g(p):
        return (re.search(p, page) or ["", ""])[1]

    def said(s):
        try:
            return json.loads(f'"{s}"')
        except ValueError:
            return s
    if not g(r'"viewCount":"(\d+)"'):
        return {}
    o = {"views": int(g(r'"viewCount":"(\d+)"')), "channel": g(r'"channelId":"(UC[\w-]{22})"'), "by": said(g(r'"ownerChannelName":"((?:[^"\\]|\\.)*)"'))[:60]}
    try:
        o["hours"] = max(1, round(((now or time.time()) - datetime.fromisoformat(g(r'"publishDate":"([^"]+)"')).timestamp()) / 3600, 1))
        o["rate"] = round(o["views"] / max(o["hours"], 6))
    except ValueError:
        pass
    subs = re.search(r"([\d.]+)([KMB]?) subscribers", page)
    if subs:
        o["subs"] = int(float(subs[1]) * _UNIT[subs[2]])
    try:
        o["tags"] = [str(x)[:50] for x in json.loads(g(r'"keywords":(\[(?:"(?:[^"\\]|\\.)*",?)*\])') or "[]")][:30]
    except ValueError:
        o["tags"] = []
    return o


def usual(page: str):
    """What a channel's Shorts usually get: the middle one of those on its page. None with too few to tell."""
    v = [float(n.replace(",", "")) * _UNIT[u or ""] for n, u in _SHOWN.findall(page)]
    return statistics.median(v) if len(v) >= 6 else None


def study(shorts: list) -> list:
    """The same Shorts with exact numbers, tags and how far each beat its channel's usual. Strongest first."""
    def one(v):
        try:
            v = {**v, **read_watch(_get("https://www.youtube.com/watch", v=v["id"]))}
            mid = usual(_get(f"https://www.youtube.com/channel/{v['channel']}/shorts")) if v.get("channel") else None
            if mid:
                v["times"] = round(v["views"] / max(mid, 1), 1)
        except Exception:  # noqa: BLE001 - one page that does not answer keeps the numbers it had
            pass
        return v
    with ThreadPoolExecutor(4) as pool:
        return sorted(pool.map(one, shorts), key=lambda v: -v["rate"])


def tags(shorts: list, topic: str) -> list:
    """Tags at least two of these Shorts share, most shared first: [tag, in how many]."""
    c = Counter(t for v in shorts for t in {re.sub(r"\s+", " ", x.lower().lstrip("#")).strip() for x in v.get("tags") or []})
    return [[t, n] for t, n in c.most_common(60) if n > 1 and len(t) > 2 and t != topic][:14]


def score(phrase: str, found: list, topic: str = "") -> dict:
    """found: this week's Shorts for the phrase, in YouTube's order. Everything 0 to 100.
    YouTube fills a thin search with loosely related videos, so only those whose title has a word of the phrase beyond the
    topic count. With fewer than two, score is None: people search for it and hardly anyone made it this week."""
    top, need = found[:20], set(words(phrase))
    own = need - set(words(topic))
    about = [v for v in top if own & set(words(v["title"]))] if own else top
    o = {"phrase": phrase, "score": None, "demand": None, "competition": None, "found": len(about)}
    if len(about) < 2:
        return o
    demand = min(100, 100 * math.log10(1 + statistics.median(v["rate"] for v in about)) / 4)          # 10,000 views an hour is full marks
    competition = 100 * min(1, sum(need <= set(words(v["title"])) for v in top) / 15)
    return {**o, "score": round(demand * (1 - .5 * competition / 100)), "demand": round(demand), "competition": round(competition)}


_WORTH = {"searched": 35, "front": 25, "tag": 15, "short": 15, "caps": 10}


def check_title(title: str, phrases: list, tags_: list) -> dict:
    """A title out of 100, by five plain checks. [ok, code]; the page words them."""
    low, w, front = title.lower(), set(words(title)), set(words(title[:40]))
    has = [p for p in phrases if words(p)]
    checks = [[any(set(words(p)) <= w for p in has), "searched"], [any(set(words(p)) <= front for p in has), "front"],
              [any(t in low for t, _ in tags_), "tag"], [len(title) <= 70, "short"], [not (title.isupper() and len(title) > 8), "caps"]]
    return {"checks": checks, "points": sum(_WORTH[c] for ok, c in checks if ok)}
