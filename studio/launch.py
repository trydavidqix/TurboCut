"""Open TurboCut like an app: start it if it isn't running, then show it in its own window.

This is what the TurboCut shortcut runs (Settings, App). `python -m studio.launch` does the same by hand."""
import os
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

import httpx

# the folders the icon was made with must be set before the settings are read
for _flag, _name in (("--data", "TURBOCUT_DATA"), ("--models", "TURBOCUT_MODELS")):
    if __name__ == "__main__" and _flag in sys.argv[1:-1]:
        os.environ[_name] = sys.argv[sys.argv.index(_flag) + 1]

from . import config  # noqa: E402


def _address(port: int) -> str:
    return f"http://127.0.0.1:{port}"


def _running(port: int) -> bool:
    try:
        return httpx.get(_address(port) + "/healthz", timeout=3).status_code == 200
    except httpx.HTTPError:
        return False


def _python() -> str:
    """python.exe rather than pythonw.exe: the server writes messages, and pythonw has nowhere to put them."""
    p = Path(sys.executable)
    plain = p.with_name("python.exe")
    return str(plain if p.name.lower() == "pythonw.exe" and plain.is_file() else p)


def _start(port: int):
    env = {**os.environ, "TURBOCUT_PORT": str(port), "PYTHONIOENCODING": "utf-8"}
    log = open(config.DATA_DIR / "turbocut.log", "ab")  # noqa: SIM115 - handed to the server, which keeps it open
    how = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([_python(), "-m", "studio.server"], cwd=config.ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **how)


def _window(url: str):
    """Its own window without tabs or an address bar, when Chrome or Edge is there; otherwise the usual browser."""
    if os.name == "nt":
        roots = [os.environ.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
        found = [Path(r) / p for p in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe") for r in roots if r]
    elif sys.platform == "darwin":
        found = [Path(f"/Applications/{n}.app/Contents/MacOS/{n}") for n in ("Google Chrome", "Microsoft Edge")]
    else:
        found = [Path(p) for p in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "microsoft-edge")) if p]
    program = next((p for p in found if p.is_file()), None)
    if program:
        # Its own profile, so the extensions and tabs of the person's browser never open with it: Social Stream Ninja
        # reopened its "Keep Open" tab every time it was closed.
        subprocess.Popen([str(program), f"--app={url}", f"--user-data-dir={Path(config.DATA_DIR).resolve() / 'window'}", "--no-first-run",
                          "--no-default-browser-check", "--disable-extensions", "--disable-sync", "--disable-background-mode",
                          # Keeps working behind other windows: Chrome otherwise slows a hidden or covered window's page,
                          # and a file being sent from it stalls until it is in front again.
                          "--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
                          "--disable-renderer-backgrounding", "--disable-features=CalculateNativeWinOcclusion,IntensiveWakeUpThrottling"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(url)


def _open_windows() -> list:
    """TurboCut's own windows that are open now, the one in front first. A browser tab showing TurboCut is not one."""
    import ctypes
    from ctypes import wintypes
    user, kernel, found = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), []
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]

    def program(hwnd):
        pid, name, size = wintypes.DWORD(), ctypes.create_unicode_buffer(500), wintypes.DWORD(500)
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        h = kernel.OpenProcess(0x1000, False, pid.value)
        if h:
            kernel.QueryFullProcessImageNameW(h, 0, name, ctypes.byref(size))
            kernel.CloseHandle(h)
        return Path(name.value).name.lower()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        title = ctypes.create_unicode_buffer(300)
        user.GetWindowTextW(wintypes.HWND(hwnd), title, 300)
        if ("TurboCut" in title.value and user.IsWindowVisible(wintypes.HWND(hwnd))
                and not title.value.endswith(("Google Chrome", "Microsoft Edge", "Microsoft\u200b Edge"))
                and program(hwnd) in ("chrome.exe", "msedge.exe")):
            found.append(hwnd)
        return True
    user.EnumWindows(each, 0)
    return found


def _one_window(url: str):
    """Only one window at a time: the one already open comes to the front instead of a second one opening."""
    if os.name != "nt":
        return _window(url)
    import ctypes
    from ctypes import wintypes
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    # Quick clicks on the icon wait here for each other; Windows lets go of it when this program ends.
    kernel.WaitForSingleObject(kernel.CreateMutexW(None, False, "Local\\TurboCutWindow"), 30000)
    there = _open_windows()
    if there:
        hwnd = wintypes.HWND(there[0])
        if user.IsIconic(hwnd):
            user.ShowWindow(hwnd, 9)
        user.SetForegroundWindow(hwnd)
        return
    _window(url)
    until = time.time() + 15
    while not _open_windows() and time.time() < until:
        time.sleep(0.3)


def _say(text: str):
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, "TurboCut", 0x10)
    else:
        print(text)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else config.PORT
    if not _running(port):
        _start(port)
        until = time.time() + 120
        while not _running(port):
            if time.time() > until:
                return _say(f"TurboCut didn't start. What went wrong is written in:\n{config.DATA_DIR / 'turbocut.log'}")
            time.sleep(1)
    if "--no-window" not in argv:          # the F10 recorder only needs the server
        _one_window(_address(port) + "/app")


if __name__ == "__main__":
    main()
