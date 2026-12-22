"""Posting through a browser window on this computer, for accounts signed in there by hand.

No developer app is needed: the person signs in once, in an ordinary Chrome window with a profile of its own, and
TurboCut later opens that same profile and fills in YouTube Studio or TikTok Studio like a person would. TurboCut never
sees a password; the sign-in stays in the Chrome profile.

One Google sign-in holds every channel of that account, so they share a profile. TikTok shows one account at a time, so
each TikTok account gets a profile. Before anything is uploaded the account on the page must be the one that was picked."""
import itertools
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import urlopen

from . import accounts, config

MAIN = "contas"
CONTENT = "envios"             # the sign-in on Content Rewards has a window of its own, so a long upload never holds up a link
PROFILE = re.compile(r"contas(-[0-9a-f]{8})?|envios")
LOGIN = {"youtube": "https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fstudio.youtube.com%2F",
         "tiktok": "https://www.tiktok.com/login/phone-or-email/email"}
CHECKS_MAX = 40 * 60           # how long YouTube's copyright check may take before the video is left as a private draft
_turns: dict = {}              # one window at a time per sign-in: two posts never type over each other
_turns_lock = threading.Lock()
_signin: dict = {}             # profile -> the sign-in window open now


class Uploaded(accounts.Uncertain):
    """The file may already be on the platform: trying again by itself could post it twice."""


class Refused(Uploaded):
    """Nothing was uploaded, and trying again would not help until the person does something."""


class WindowBusy(RuntimeError):
    """The person has this sign-in window open. Nothing was tried: later it works."""


def _chrome() -> Path:
    roots = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    found = [Path(r) / p for p in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe") for r in roots if r]
    found += [Path(p) for p in map(shutil.which, ("google-chrome", "chromium", "microsoft-edge")) if p]
    exe = next((p for p in found if p.is_file()), None)
    if not exe:
        raise RuntimeError("Google Chrome was not found on this computer.")
    return exe


def _folder(profile: str) -> Path:
    if not PROFILE.fullmatch(profile or ""):
        raise ValueError("Unknown sign-in window.")
    return Path(config.DATA_DIR).resolve() / profile


def _open(profile: str, *more):
    how = {}
    if os.name == "nt":
        how["startupinfo"] = subprocess.STARTUPINFO(dwFlags=subprocess.STARTF_USESHOWWINDOW, wShowWindow=4 if len(more) > 1 else 1)
    return subprocess.Popen([str(_chrome()), f"--user-data-dir={_folder(profile)}", "--no-first-run", "--no-default-browser-check",
                             "--disable-background-mode", "--disable-extensions", "--window-size=1300,900", "--window-position=60,40", *more],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **how)


# ------------------------------------------------------------------ the page
class Page:
    def __init__(self, ws):
        self.ws, self.ids = ws, itertools.count(1)

    def call(self, method, **params):
        n = next(self.ids)
        self.ws.send(json.dumps({"id": n, "method": method, "params": params}))
        until = time.time() + 60
        while time.time() < until:
            r = json.loads(self.ws.recv(timeout=60))
            if r.get("method") == "Page.javascriptDialogOpening":      # "Leave site?"
                self.ws.send(json.dumps({"id": next(self.ids), "method": "Page.handleJavaScriptDialog", "params": {"accept": True}}))
            if r.get("id") == n:
                if "error" in r:
                    raise RuntimeError(r["error"].get("message", "The page did not answer."))
                return r.get("result", {})
        raise RuntimeError("The page did not answer.")

    def js(self, code):
        r = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError("The page changed and TurboCut could not read it.")
        return r.get("result", {}).get("value")

    def go(self, url):
        self.call("Page.navigate", url=url)
        time.sleep(1.5)

    def wait(self, code, seconds, what):
        until = time.time() + seconds
        while time.time() < until:
            try:
                got = self.js(code)
            except RuntimeError:
                got = None              # between two pages
            if got:
                return got
            time.sleep(1)
        raise RuntimeError(f"{what} did not appear.")

    def file(self, selector, path):
        r = self.call("Runtime.evaluate", expression=f"document.querySelector({json.dumps(selector)})")
        oid = r.get("result", {}).get("objectId")
        if not oid:
            raise RuntimeError("The upload button was not found.")
        self.call("DOM.setFileInputFiles", files=[str(path)], objectId=oid)

    def write(self, find, text):
        """Replace the text of an editable box, a word at a time so the page keeps up, and check what is there."""
        ok = self.js(f"(()=>{{const e={find};if(!e)return false;e.focus();return true}})()")
        if not ok:
            raise RuntimeError("A text box was not found.")
        time.sleep(.3)
        self.call("Input.dispatchKeyEvent", type="rawKeyDown", key="a", code="KeyA", windowsVirtualKeyCode=65, modifiers=2, commands=["selectAll"])
        self.call("Input.dispatchKeyEvent", type="keyUp", key="a", code="KeyA", windowsVirtualKeyCode=65, modifiers=2)
        time.sleep(.2)
        for kind in ("rawKeyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", type=kind, key="Backspace", code="Backspace", windowsVirtualKeyCode=8)
        time.sleep(.3)
        for bit in re.findall(r"\s+|\S+", text):
            if "\n" in bit:
                for _ in range(bit.count("\n")):
                    for kind in ("keyDown", "keyUp"):
                        self.call("Input.dispatchKeyEvent", type=kind, key="Enter", code="Enter", windowsVirtualKeyCode=13, **({"text": "\r"} if kind == "keyDown" else {}))
            else:
                self.call("Input.insertText", text=bit)
            time.sleep(.04)
        time.sleep(.8)
        flat = lambda s: re.sub(r"\s+", "", s or "")  # noqa: E731
        if flat(self.js(f"({find}).innerText")) != flat(text):
            raise RuntimeError("The text did not go in correctly. Nothing was posted.")


def _close_left(profile):
    """A window TurboCut itself was working in and never closed (it was stopped half way) would block every later post.
    Only a controlled window of this profile is ended; one the person opened to sign in stays."""
    if os.name != "nt":
        return
    folder = str(_folder(profile)).replace("'", "''")
    look = (f"Get-CimInstance Win32_Process -Filter \"Name='chrome.exe' or Name='msedge.exe'\" | Where-Object {{ $_.CommandLine -and "
            f"$_.CommandLine.Contains('--user-data-dir={folder} ') -and $_.CommandLine.Contains('--remote-debugging-port=0') -and "
            "-not $_.CommandLine.Contains('--type=') } | ForEach-Object { $_.ProcessId }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", look], capture_output=True, text=True, timeout=20,
                             creationflags=subprocess.CREATE_NO_WINDOW).stdout
    except (OSError, subprocess.TimeoutExpired):
        return
    pids = [x for x in out.split() if x.isdigit()]
    for pid in pids:
        subprocess.run(["taskkill", "/PID", pid, "/T", "/F"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if pids:
        time.sleep(2)


@contextmanager
def _page(profile: str, url: str, hidden: bool = False):
    from websockets.sync.client import connect
    note = _folder(profile) / "DevToolsActivePort"
    with _turns_lock:
        turn = _turns.setdefault(profile, threading.Lock())
    with turn:
        signing = _signin.get(profile)
        if signing and signing.poll() is None:
            raise WindowBusy("The sign-in window is still open. Finish signing in or close it.")
        _close_left(profile)
        note.unlink(missing_ok=True)
        _open(profile, "--remote-debugging-port=0", "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
              "--disable-renderer-backgrounding", *(["--window-position=-32000,-32000"] if hidden else []), "about:blank")
        until = time.time() + 25
        while not note.is_file() or not note.read_text().strip():
            if time.time() > until:
                raise RuntimeError("The accounts window is open. Close it and try again.")
            time.sleep(.3)
        port, path = note.read_text().split()[:2]
        try:
            tabs = json.loads(urlopen(f"http://127.0.0.1:{int(port)}/json", timeout=10).read())
            tab = next(t for t in tabs if t["type"] == "page")
            with connect(tab["webSocketDebuggerUrl"], max_size=None) as ws:
                page = Page(ws)
                page.call("Page.enable")
                page.go(url)
                yield page
        finally:
            try:
                with connect(f"ws://127.0.0.1:{int(port)}{path}") as ws:
                    ws.send('{"id":1,"method":"Browser.close"}')
                    time.sleep(2)
            except Exception:  # noqa: BLE001 - it is closed already
                pass


# ------------------------------------------------------------------ signing in
def _idle(profile):
    """A sign-in opened while TurboCut works in that window would be closed with it."""
    turn = _turns.get(profile)
    if turn and turn.locked():
        raise ValueError("TurboCut is using this window right now. Try again in a few minutes.")


def begin(platform: str) -> dict:
    """Open an ordinary Chrome window (Google refuses a controlled one) on the platform's own sign-in page."""
    if platform not in LOGIN:
        raise ValueError("Only YouTube and TikTok connect this way.")
    used = {a.get("profile") for a in accounts.window_accounts() if a["platform"] == platform}
    profile = MAIN if platform == "youtube" or MAIN not in used else f"{MAIN}-{secrets.token_hex(4)}"
    _idle(profile)
    _signin[profile] = _open(profile, LOGIN[platform])
    return {"profile": profile}


def _close_signin(profile):
    p = _signin.pop(profile, None)
    if p and p.poll() is None:
        time.sleep(2)                       # Chrome writes the sign-in to disk a moment after it happens
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(p.pid)], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.terminate()
            time.sleep(1)


def finish(platform: str, profile: str) -> list:
    """The person says they are signed in: close that window, look which accounts are there, and keep them."""
    if platform not in LOGIN:
        raise ValueError("Only YouTube and TikTok connect this way.")
    _folder(profile)
    _close_signin(profile)
    found = _channels(profile) if platform == "youtube" else [_tiktok_user(profile)]
    return [accounts.window_save({**a, "platform": platform, "profile": profile}) for a in found]


def _channels(profile) -> list:
    with _page(profile, "https://www.youtube.com/channel_switcher") as page:
        rows = page.wait("""(()=>{if(/accounts\\.google/.test(location.host))return 'out';
          const r=[...document.querySelectorAll('ytd-account-item-renderer')].map(e=>{const d=e.data||{};
            const t=d.serviceEndpoint?.selectActiveIdentityEndpoint?.supportedTokens||[];
            const k=t.map(x=>x.offlineCacheKeyToken?.clientCacheKey).find(Boolean);
            return {channel:k?'UC'+k:'',name:d.accountName?.simpleText||'',handle:d.channelHandle?.simpleText||''}}).filter(x=>x.channel&&x.handle);
          return r.length?r:null})()""", 30, "The list of channels")
    if rows == "out":
        raise ValueError("Nobody is signed in to YouTube in that window yet.")
    return [{"id": f"yw_{r['channel']}", "name": r["name"], "detail": r["handle"], "channel": r["channel"]} for r in rows]


_TT_USER = """(async()=>{const t=await(await fetch('https://www.tiktok.com/',{credentials:'include'})).text();
  const m=t.match(/__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)<\\/script>/s);
  const u=m&&JSON.parse(m[1]).__DEFAULT_SCOPE__?.['webapp.app-context']?.user;return u?.uniqueId?{id:u.uniqueId,name:u.nickName||u.uniqueId}:'out'})()"""


def _tiktok_user(profile) -> dict:
    with _page(profile, "https://www.tiktok.com/") as page:
        u = page.wait(_TT_USER, 30, "The TikTok account")
    if u == "out":
        raise ValueError("Nobody is signed in to TikTok in that window yet.")
    return {"id": "tw_" + re.sub(r"[^\w.\-]", "", u["id"]), "name": u["name"], "detail": "@" + u["id"], "handle": u["id"]}


# ------------------------------------------------------------------ YouTube
_DLG = "document.querySelector('ytcp-uploads-dialog')"
_LIMIT = r"/limite di[áa]rio de envios|daily upload limit/i"
_CLEAN = r"/nenhum problema|no issues found/i"
_ISSUE = r"/direitos autorais encontrad|reivindica[çc]|copyright claim|restri[çc][õo]es encontrad|restrictions found/i"


def _click(page, selector):
    if not page.js(f"(()=>{{const e={_DLG}?.querySelector({json.dumps(selector)});if(!e)return false;e.click();return true}})()"):
        raise RuntimeError("YouTube changed its upload page: a button was not found.")
    time.sleep(1)


def youtube_upload(acc, path: Path, title: str, description: str, privacy: str = "public", paid: bool = False, go: bool = True):
    title = re.sub(r"[<>]", "", title).strip()[:100]
    description = re.sub(r"[<>]", "", description).strip()[:4900]
    with _page(acc["profile"], f"https://studio.youtube.com/channel/{acc['channel']}/videos/upload?d=ud") as page:
        page.wait("/accounts\\.google/.test(location.host)||!!document.querySelector('input[type=file]')", 40, "YouTube's upload page")
        if page.js("/accounts\\.google/.test(location.host)"):
            raise Refused("This YouTube sign-in has ended. Connect it again in Settings, Connected apps.")
        if page.js("window.ytcfg?.get?.('CHANNEL_ID')") != acc["channel"]:
            raise Refused(f"The window opened another channel, not {acc['name']}. Nothing was posted.")
        page.file("input[type=file]", path)
        page.wait(f"{_DLG}?.querySelectorAll('#textbox').length>1", 60, "YouTube's title box")
        time.sleep(3)
        try:
            page.write(f"{_DLG}.querySelectorAll('#textbox')[0]", title)
            page.write(f"{_DLG}.querySelectorAll('#textbox')[1]", description)
            _click(page, "[name=VIDEO_MADE_FOR_KIDS_NOT_MFK]")
            if paid:
                _paid(page)
            link = ""
            until = time.time() + 180
            while not link:
                if page.js(f"{_LIMIT}.test({_DLG}?.innerText||'')"):
                    raise LimitReached("uploadLimitExceeded")
                link = page.js(f"([...{_DLG}.querySelectorAll('a')].map(a=>a.href).find(h=>/youtu\\.be\\/|youtube\\.com\\/(shorts|watch)/.test(h)))||''")
                if not link and time.time() > until:
                    raise Uploaded("YouTube did not give the video a link. Check YouTube Studio before trying again.")
                time.sleep(1)
            vid = re.search(r"(?:youtu\.be/|shorts/|v=)([\w-]{11})", link)
            if not vid:
                raise Uploaded("YouTube did not give the video a link. Check YouTube Studio before trying again.")
            for _ in range(3):
                _click(page, "#next-button")
            until = time.time() + CHECKS_MAX
            while True:
                text = page.js(f"{_DLG}.innerText") or ""
                if re.search(_ISSUE[1:-2], text, re.I):
                    raise Uploaded("YouTube found a copyright problem. The video was left as a private draft.")
                if re.search(_CLEAN[1:-2], text, re.I):
                    break
                if time.time() > until:
                    raise Uploaded("YouTube is still checking the video. It was left as a private draft: finish it in YouTube Studio.")
                time.sleep(3)
            _click(page, f"[name={ {'unlisted': 'UNLISTED', 'private': 'PRIVATE'}.get(privacy, 'PUBLIC') }]")
            if not go:
                return vid.group(1), f"https://youtube.com/shorts/{vid.group(1)}"
            _click(page, "#done-button")
            page.wait(f"!{_DLG}||!{_DLG}.querySelector('#done-button')?.offsetParent", 60, "YouTube's confirmation")
            time.sleep(2)
        except (LimitReached, Uploaded):
            raise
        except Exception as e:  # noqa: BLE001
            raise Uploaded(f"{e} The video may be a private draft in YouTube Studio.") from None
    return vid.group(1), f"https://youtube.com/shorts/{vid.group(1)}"


class LimitReached(RuntimeError):
    """The channel's own daily limit: nothing was uploaded, and tomorrow it works again."""


def _paid(page):
    if not page.js(f"!!{_DLG}.querySelector('ytcp-video-metadata-editor-advanced')?.offsetParent"):
        _click(page, "#toggle-button")
    done = page.js(f"""(()=>{{const d={_DLG};const b=[...d.querySelectorAll('ytcp-checkbox-lit,#has-ppp')].find(e=>/promo[çc][ãa]o paga|paid promotion/i.test(e.innerText+e.getAttribute('aria-label')));
      if(b){{if(b.getAttribute('aria-checked')!=='true'&&!b.checked)b.click();return true}}
      const s=[...d.querySelectorAll('*')].filter(e=>/promo[çc][ãa]o paga|paid promotion/i.test(e.innerText||'')&&e.querySelectorAll('tp-yt-paper-radio-button').length===2).pop();
      if(!s)return false;const y=[...s.querySelectorAll('tp-yt-paper-radio-button')].find(r=>/^\\s*(sim|yes)/i.test(r.innerText));y?.click();return !!y}})()""")
    if not done:
        raise RuntimeError("The paid promotion option was not found.")


# ------------------------------------------------------------------ TikTok
def tiktok_upload(acc, path: Path, caption: str, privacy: str = "public", go: bool = True):
    if privacy != "public":
        raise Refused("TikTok posts through the window are always public. Change the privacy or connect TikTok another way.")
    caption = caption.strip()[:2200]
    box = "document.querySelector('[contenteditable=true]')"
    with _page(acc["profile"], "https://www.tiktok.com/tiktokstudio/upload?from=webapp") as page:
        page.wait("/\\/login/.test(location.pathname)||!!document.querySelector('input[type=file]')", 40, "TikTok's upload page")
        if page.js("/\\/login/.test(location.pathname)"):
            raise Refused("This TikTok sign-in has ended. Connect it again in Settings, Connected apps.")
        u = page.js(_TT_USER)
        if not isinstance(u, dict) or u["id"] != acc["handle"]:
            raise Refused(f"The window has another TikTok account, not @{acc['handle']}. Nothing was posted.")
        page.file("input[type=file]", path)
        page.wait("!!" + box, 60, "TikTok's caption box")
        button = "document.querySelector('[data-e2e=post_video_button]')"
        page.wait(f"!!{button}&&{button}.getAttribute('aria-disabled')!=='true'&&!{button}.disabled", 300, "TikTok's Post button")
        time.sleep(2)
        page.write(box, caption + " ")
        page.js("document.activeElement?.blur()")
        if not go:
            return "", ""
        since = int(time.time()) - 300
        try:
            page.js(f"{button}.click()")
            page.wait("""(()=>{if(/tiktokstudio\\/content/.test(location.pathname))return true;
              const b=[...document.querySelectorAll('[role=dialog] button,.TUXModal button')].find(b=>/^(publicar agora|post now|publicar|post)$/i.test(b.innerText.trim()));
              if(b)b.click();return false})()""", 120, "TikTok's confirmation")
            start = json.dumps(re.sub(r"\s+", "", caption)[:25])
            # an older post can begin with the same words; the first half of TikTok's own number is when a video was made
            vid = page.wait(f"""(()=>{{const id=a=>a.pathname.split('/').pop(),a=[...document.querySelectorAll('a[href*="/video/"]')].find(a=>/^\\d{{15,}}$/.test(id(a))&&
              Number(BigInt(id(a))>>32n)>={since}&&(a.innerText||'').replace(/\\s+/g,'').startsWith({start}));return a?id(a):''}})()""", 60, "The new post in TikTok's list")
        except Exception as e:  # noqa: BLE001
            raise Uploaded(f"{e} It may have been posted: check TikTok before trying again.") from None
    return vid, f"https://www.tiktok.com/@{acc['handle']}/video/{vid}"


# ------------------------------------------------------------------ Content Rewards
class NotSent(RuntimeError):
    """The send button was not pressed. `final`: trying again would not help."""

    def __init__(self, text, final=False):
        super().__init__(text)
        self.final = final


class SignedOut(NotSent):
    """Content Rewards asks for the sign-in again."""


_SITE = "https://contentrewards.com/c/"
_SEND = "[...document.querySelectorAll('button')].find(b=>/^(enviar clipe|submit clip|submit a clip)$/i.test(b.innerText.trim())&&b.offsetParent&&!b.closest('[role=dialog]'))"
_BOX = "[...document.querySelectorAll('[role=dialog]')].filter(e=>e.getBoundingClientRect().width&&e.querySelector('input[type=url]')).pop()"
_OK = r"/clipe enviado|clip submitted|submission received/i"
_ALREADY = r"/já foi enviad|already (been )?submitted/i"
# recent posts are shown as buttons above the link box, and the site ticks one by itself
_TICKED = f"[...({_BOX}).querySelectorAll('[aria-pressed=true],[role=radio][aria-checked=true],[role=option][aria-selected=true],button[aria-checked=true]')]"


def content_begin():
    _idle(CONTENT)
    _signin[CONTENT] = _open(CONTENT, _SITE + "submissions")


def content_finish():
    _close_signin(CONTENT)
    with _page(CONTENT, _SITE + "submissions") as page:
        time.sleep(6)
        if not _content_in(page):
            raise ValueError("Nobody is signed in to Content Rewards in that window yet.")


def _content_in(page) -> bool:
    return bool(page.js("""/\\/submissions/.test(location.pathname)&&!/sign-?in|login/.test(location.pathname)&&
      ![...document.querySelectorAll('a,button')].some(e=>e.offsetParent&&/^(entrar|log ?in|sign ?in|sign ?up|criar conta|cadastrar(-se)?)$/i.test(e.innerText.trim()))"""))


def submit_link(campaign: str, url: str, go: bool = True) -> str:
    """Hand in one public video on a campaign's page. NotSent until the button is pressed; any later doubt is a plain error."""
    if not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", campaign or ""):
        raise NotSent("This campaign has no page on Content Rewards, so its links can't be sent.", True)
    try:
        with _page(CONTENT, _SITE + "campaigns/" + campaign) as page:
            return _submit(page, url, go)
    except NotSent:
        raise
    except _Pressed as e:
        raise RuntimeError(str(e)) from None
    except Exception as e:  # noqa: BLE001 - everything before the button
        raise NotSent(str(e)[:200]) from None


class _Pressed(RuntimeError):
    pass


def _listed(page, url, seconds) -> bool:
    """Is this very video in My submissions?"""
    vid = json.dumps(re.findall(r"[\w-]{11,}", url)[-1])
    page.go(_SITE + "submissions")
    page.wait("/submissions/.test(location.pathname)&&!!document.querySelector('main a[href*=\"/video/\"],main a[href*=\"watch?v=\"],main a[href*=\"/shorts/\"]')", seconds, "My submissions")
    time.sleep(2)
    return bool(page.js(f"[...document.querySelectorAll('main a[href]')].some(a=>a.href.includes({vid}))"))


def _submit(page, url, go):
    campaign = page.js("location.href")
    try:
        if _listed(page, url, 20):
            return "sent"          # by hand, or by a try whose answer never came
    except RuntimeError:           # nothing handed in yet: the list is empty. Or nobody is signed in
        if not _content_in(page):
            raise SignedOut("Content Rewards signed out. Sign in again on the Central page.") from None
    page.go(campaign)
    page.wait(f"!!({_SEND})", 40, "The button to send a clip")
    time.sleep(2)
    for _ in range(3):
        page.js(f"({_SEND})?.click()")
        time.sleep(4)
        if page.js(f"!!({_BOX})"):
            break
    else:
        raise NotSent("The window to send a clip did not open. Is this campaign joined and still open?")
    # only this link goes: a recent post the site ticked by itself is not this approval's business
    untick = f"{_TICKED}.forEach(e=>e.click())"
    page.js(untick)
    time.sleep(1)
    page.js(f"({_BOX}).querySelector('input[type=url]').focus()")
    page.call("Input.insertText", text=url)
    time.sleep(7)
    page.js(untick)                # it may tick one again once the link is in
    time.sleep(1)
    tick = f"({_BOX}).querySelector('input[type=checkbox]')"
    if not page.js(f"{tick}.checked"):
        page.js(f"{tick}.click()")
        time.sleep(1)
    if page.js(f"({_BOX}).querySelector('input[type=url]').value") != url:
        raise NotSent("The link did not go in correctly.")
    if page.js(f"{_TICKED}.length"):
        raise NotSent("Content Rewards kept another recent post selected, so nothing was sent.")
    last = f"[...({_BOX}).querySelectorAll('button')].filter(b=>/^(enviar clipe|submit clip|submit)$/i.test(b.innerText.trim())).pop()"
    if not page.js(f"{tick}.checked&&!!{last}&&!{last}.disabled&&{last}.getAttribute('aria-disabled')!=='true'"):
        raise NotSent("Content Rewards did not accept this link: " + (page.js(f"({_BOX}).innerText.slice(0,160)") or ""))
    if not go:
        return "ready"
    # looked at again in the same breath as the click, so nothing can change in between
    if not page.js(f"(()=>{{if({_TICKED}.length||({_BOX}).querySelector('input[type=url]').value!=={json.dumps(url)})return false;{last}.click();return true}})()"):
        raise NotSent("The page changed just before sending, so nothing was sent.")
    try:
        page.wait(f"{_OK}.test(document.body.innerText)||{_ALREADY}.test(document.body.innerText)", 60, "Content Rewards' confirmation")
        if page.js(f"{_OK}.test(document.body.innerText)"):
            return "sent"
        why = "Content Rewards says this post was already sent."
    except Exception as e:  # noqa: BLE001 - it can take the link without saying so
        why = str(e)
    try:
        if _listed(page, url, 25):     # its own list settles it
            return "sent"
    except Exception:  # noqa: BLE001
        pass
    raise _Pressed(why)
