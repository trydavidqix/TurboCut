"""Scene examples shared by the library and the AI director."""

import json
import re
from functools import lru_cache
from pathlib import Path

from . import config, ctx, i18n

CATALOG = Path(__file__).with_name("editorial_references.json")
EXAMPLES = {
    "speech": ("wiki-rascunho", "wiki-vinheta"),
    "visual": ("voxel-aldeia", "spring-transformacao", "voxel-carregamento"),
    "search-words": ("wiki-rascunho", "wiki-vinheta"),
    "search-frames": ("artemis-decolagem", "artemis-vinheta"),
}
SUBMITTED_URLS = {
    "youtube": re.compile(r"https://www\.youtube\.com/shorts/([A-Za-z0-9_-]{11})"),
    "tiktok": re.compile(r"https://www\.tiktok\.com/@[A-Za-z0-9._-]+/video/(\d{10,25})"),
}
EDITING_PATTERNS = {
    "setup-result": "In a gaming highlight, keep the short setup that explains what's at stake, the decisive play, and its confirmed result.",
    "reaction-pause": "After the result, preserve the first natural reaction or pause before moving on.",
    "visible-hud": "If the current frames show a scoreboard, timer, or objective, preserve the part of the screen that confirms the outcome.",
    "clear-overlay": "Keep opening text and captions clear of the action and indicators that verify the outcome.",
    "separate-replay": "If a segment repeats the same play, retain one complete version with the clearest setup and result.",
    "contrast": "When the short works as a visual joke or surprise, keep the image that establishes the expectation and the image that breaks it.",
    "milestones": "For a long challenge, keep the stated goal, the milestones that show progress, and the final reveal. Skip uneventful travel or repeated attempts.",
    "trim-outro": "End on the first meaningful reaction or confirmed result. Cut before the unrelated bumper, credits, or platform outro.",
}


@lru_cache(maxsize=1)
def catalog():
    return json.loads(CATALOG.read_text(encoding="utf-8"))


def _clip_path(root, scene_id):
    path = (root / f"{scene_id}.mp4").resolve()
    return path if path.parent == root and path.is_file() else None


def media_path(scene_id):
    if not any(scene["id"] == scene_id for scene in catalog()["scenes"]):
        return None
    return _clip_path((config.DATA_DIR / "editorial" / "cenas").resolve(), scene_id)


def public(language):
    data = catalog()
    root = (config.DATA_DIR / "editorial" / "cenas").resolve()
    result = []
    for scene in data["scenes"]:
        source = data["sources"][scene["source"]]
        result.append({
            "id": scene["id"], "keep": scene["keep"], "start": scene["start"], "end": scene["end"],
            "author": source["author"], "license": source["license"], "license_url": source["license_url"],
            "source_url": source["page"], "ready": _clip_path(root, scene["id"]) is not None,
            **scene[i18n.DEFAULT if language == i18n.DEFAULT else "en"],
        })
    return result


@lru_cache(maxsize=32)
def _read_submitted(path, modified):
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(rows, list):
        return []
    checked = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = row.get("url")
        for platform, regex in SUBMITTED_URLS.items():
            match = regex.fullmatch(url) if isinstance(url, str) else None
            if match and row.get("id") == f"{platform}-{match[1]}":
                checked.append(row)
                break
    return checked


def _submitted():
    uid = ctx.uid_or_none()
    if not uid:
        return None, []
    root = (config.user_dir(uid) / "referencias-enviadas").resolve()
    path = root / "catalogo.json"
    try:
        modified = path.stat().st_mtime_ns
    except OSError:
        return root, []
    return root, _read_submitted(path, modified)


def submitted_public(language):
    root, rows = _submitted()
    return [{
        "id": row["id"], "url": row["url"], "title": row.get("title"), "author": row.get("author"),
        "status": row.get("status"), "ready": _clip_path(root, row["id"]) is not None,
        "notes": row.get("notes" if language == i18n.DEFAULT else "notes_en"),
    } for row in rows]


def submitted_media_path(scene_id):
    root, rows = _submitted()
    if any(row["id"] == scene_id for row in rows):
        return _clip_path(root, scene_id)
    return None


def examples(mode):
    """Keep the editor's examples separate from evidence, with no reusable timestamps or headings."""
    data = {scene["id"]: scene for scene in catalog()["scenes"]}
    search = mode.startswith("search-")
    intro = ("For this search, match the requested action even if it is ordinary. "
             "A title card counts if the person asked for that title card. "
             "Use the supplied evidence to distinguish a mention from the requested action."
             if search else
             "Choose a short setup and a confirmed result. A loud reaction or a chat burst can point to a moment; "
             "it cannot establish a result on its own. Preserve the first meaningful reaction when available.")
    lines = ["\n<editorial_examples>",
             "These are examples from other recordings. Use only evidence and times from the current input. "
             "Do not copy their titles, words or outcomes into the answer.", intro]
    for scene_id in EXAMPLES[mode]:
        scene = data[scene_id]
        label = ("Matching evidence" if scene["keep"] else "Insufficient evidence") if search else (
            "Keep" if scene["keep"] else "Skip automatic clipping")
        lines.append(f"- {label}. {scene['en']['evidence']} {scene['en']['decision']}")
    if not search:
        root, submitted = _submitted()
        patterns = {pattern for row in submitted if isinstance(row.get("patterns"), list)
                    and _clip_path(root, row["id"]) for pattern in row["patterns"] if isinstance(pattern, str)}
        notes = [guidance for pattern, guidance in EDITING_PATTERNS.items() if pattern in patterns]
        if notes:
            lines.append("Editing patterns observed in reviewed reference videos from this user:")
            lines.extend("- " + note for note in notes)
    return "\n".join(lines + ["</editorial_examples>\n"])
