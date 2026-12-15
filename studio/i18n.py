"""Locale negotiation and translations for browser pages, API messages and email."""
from functools import lru_cache
from contextvars import ContextVar
from html import escape, unescape
from html.parser import HTMLParser
import re
from pathlib import Path

DEFAULT = "pt-BR"
ENGLISH = "en"
COOKIE = "turbocut_locale"
request_language = ContextVar("turbocut_request_language", default=None)
_CATALOG = Path(__file__).with_name("pt_BR.tsv")
_PAGES = Path(__file__).with_name("pt_BR_pages.tsv")


def locale(request, *, page=False) -> str:
    """Prefer the saved locale. Clients without a browser locale retain the English API contract."""
    picked = request.headers.get("x-turbocut-locale") or request.cookies.get(COOKIE, "")
    if str(picked).lower() in ("pt", "pt-br"):
        return DEFAULT
    if str(picked).lower() in ("en", "en-us", "en-gb"):
        return ENGLISH
    return DEFAULT if page else ENGLISH


@lru_cache(maxsize=2)
def _read(path):
    rows = (line.split("\t", 1) for line in path.read_text(encoding="utf-8").splitlines() if "\t" in line)
    return {key: value for key, value in rows}


def text(value, language=DEFAULT):
    """Translate a known message, leaving arbitrary user/provider data intact."""
    if language != DEFAULT or not isinstance(value, str) or not value:
        return value
    catalog = _read(_CATALOG)
    if value in catalog:
        return catalog[value]
    return _dynamic(value)


_PATTERNS = [
    (r"That file is too big\. The limit is (\d+) MB\.", "O arquivo é grande demais. O limite é {0} MB."),
    (r"That video is longer than ([\d.]+) hours, which is the limit\.", "O vídeo ultrapassa o limite de {0} horas."),
    (r"Piece (\d+) of (\d+) has not arrived yet\.", "A parte {0} de {1} ainda não chegou."),
    (r"Piece (\d+) of (\d+) is the wrong size\.", "A parte {0} de {1} tem tamanho incorreto."),
    (r"You already have (\d+) uploads in progress\. Let one finish first\.", "Há {0} envios em andamento. Aguarde um deles terminar."),
    (r"This server allows (\d+) creators per account\.", "Este servidor permite {0} criadores por conta."),
    (r"(.+) \(minute (\d+) of (\d+)\)", "{translated} (minuto {1} de {2})"),
    (r"The AI stopped answering at minute (\d+)\. Start this recording again later to carry on\. \((.*)\)",
     "A IA parou de responder no minuto {0}. Abra Gravações do PC e clique em Continuar mais tarde. ({1})"),
    (r"Minutes the AI could not review: (.+)\.", "Minutos que a IA não conseguiu revisar: {0}."),
    (r"Waiting for the (.+) speech model to finish downloading", "Aguardando o modelo de fala ({0}) terminar de baixar"),
    (r"Sign in to (.+) in a terminal as the same computer user that runs TurboCut\.", "Entre em {0} no terminal com o mesmo usuário do computador que executa o TurboCut."),
]


def _dynamic(value):
    for pattern, result in _PATTERNS:
        if match := re.fullmatch(pattern, value):
            return result.format(*match.groups(), translated=_read(_CATALOG).get(match[1], match[1]))
    return value


def status_labels(job, language):
    """Keep internal values usable by existing clients and add labels intended for display."""
    if language != DEFAULT:
        return job
    for field in ("stage", "error"):
        if job.get(field):
            job[field + "_label"] = text(job[field], language)
    if job.get("ai", {}).get("note"):
        job["ai"]["note_label"] = text(job["ai"]["note"], language)
    for clip in job.get("clips", []):
        if clip.get("error"):
            clip["error_label"] = text(clip["error"], language)
    return job


def _copy(value):
    """Look up template copy without depending on indentation or entity spelling."""
    key = " ".join(unescape(value).split())
    return _read(_PAGES).get(key, _read(_CATALOG).get(key))


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.block = ""
        self.pending = []

    def _flush(self):
        if self.pending:
            data = "".join(self.pending)
            self.pending.clear()
            translated = _copy(data)
            if translated is not None:
                # Whitespace at the boundary can separate text from an adjacent inline element.
                data = data[:len(data) - len(data.lstrip())] + escape(translated, quote=False) + data[len(data.rstrip()):]
            self.out.append(data)

    def _tag(self, tag, attrs, close=""):
        self._flush()
        if tag in ("script", "style"):
            self.block = tag
        allowed = {"title", "aria-label", "placeholder", "alt", "lang"}
        description = tag == "meta" and any(v and ("description" in v or v.endswith(":title")) for _, v in attrs)
        translated = []
        for key, value in attrs:
            if tag == "html" and key == "lang":
                value = DEFAULT
            elif value is not None and (key in allowed or (key == "content" and description)):
                value = _copy(value) or value
            translated.append((key, value))
        if attrs == translated:
            self.out.append(self.get_starttag_text())
        else:
            fields = "".join(" " + k + (f'="{escape(v, quote=True)}"' if v is not None else "") for k, v in translated)
            self.out.append(f"<{tag}{fields}{close}>")

    def handle_starttag(self, tag, attrs):
        self._tag(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        self._tag(tag, attrs, " /")

    def handle_endtag(self, tag):
        self._flush()
        if tag == self.block:
            self.block = ""
        self.out.append(f"</{tag}>")

    def handle_data(self, data):
        if self.block:
            self.out.append(data)
        else:
            self.pending.append(data)

    def handle_entityref(self, name):
        self.pending.append(f"&{name};")

    def handle_charref(self, name):
        self.pending.append(f"&#{name};")

    def handle_comment(self, data):
        self._flush()
        self.out.append(f"<!--{data}-->")

    def handle_decl(self, decl):
        self._flush()
        self.out.append(f"<!{decl}>")


@lru_cache(maxsize=18)
def read_page(path, mtime, language):
    """Serve the initial HTML already translated. Scripts keep their original identifiers and behavior."""
    raw = path.read_text(encoding="utf-8")
    if language != DEFAULT:
        return re.sub(r'(<html\b[^>]*\blang=")[^"]*(")', r"\g<1>en\2", raw, count=1)
    parser = _Page()
    parser.feed(raw)
    parser.close()
    parser._flush()
    return "".join(parser.out)


def browser_catalog():
    return {**_read(_CATALOG), **_read(_PAGES)}


def browser_catalog_version():
    return max(_CATALOG.stat().st_mtime_ns, _PAGES.stat().st_mtime_ns)
