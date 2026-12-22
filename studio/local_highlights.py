"""Select clips on the machine using changes in audio level, chat and actual words."""

import math
import re
import unicodedata
from bisect import bisect_left, bisect_right
from collections import Counter

import numpy as np

from . import brain


ENGINES = ("ai", "local")
REACTIONS = {
    "funny": ("funny", "laughing", "hilarious", "hilario", "engracado", "engracada", "risada", "gargalhada"),
    "clutch": ("clutch", "comeback", "headshot", "ace", "virada", "virou", "ganhamos", "carregou"),
    "fail": ("failed", "crashed", "bug", "glitch", "dropped", "travou", "caiu", "falhou", "perdemos"),
    "shock": ("surprise", "insane", "unbelievable", "inacreditavel", "surpresa", "absurdo", "caramba", "chocado"),
}
GAME_WORDS = {
    "grand theft auto": ("chase", "heist", "perseguicao", "assalto", "explosao"),
    "fortnite": ("victory", "royale", "vitoria"),
    "valorant": ("defuse", "defused", "desarmou", "spike"),
    "minecraft": ("creeper", "nether", "diamante", "diamond"),
}
STOP = set("""
    a agora ai as at achar ao buscar como com da das de depois diz disse do dos e ela ele em encontrar entao
    essa esse esta este foi isso isto ja la mas me meu minha momento na nas nao no nos o os onde ou para parte
    pela pelo por porque procura procurar procure quando que quem se sem seu sua tem tenha teve toda todo trecho trechos um uma umas uns
    vai voce voces the find moment where when says said they you your are with that there
""".split())
TERM = re.compile(r"[^\W_]+", re.UNICODE)
ROUTINE = re.compile(
    r"\b(?:(?:valeu|obrigad[oa]) (?:muito )?(?:pelo|pela) (?:pix|raid|sub|doacao|inscricao)"
    r"|thanks for (?:the )?(?:donation|raid|sub|subscription)"
    r"|(?:esse|este) video e patrocinado|this video is sponsored)\b"
)


def engine(value) -> str:
    if value not in ENGINES:
        raise ValueError("Choose AI or the local engine.")
    return value


def _words(text):
    plain = unicodedata.normalize("NFKD", str(text or "").casefold())
    return TERM.findall("".join(c for c in plain if not unicodedata.combining(c)))


def _terms(text):
    return {word for word in _words(text) if word not in STOP and (len(word) >= 3 or word.isdecimal())}


def _changes(values, *, audio):
    """Only take rises against their surroundings. A whole track at one volume is not a peak."""
    data = np.asarray(values, dtype=float)
    if data.size < 3:
        return np.zeros(data.size)
    fallback = -75.0 if audio else 0.0
    data = np.nan_to_num(data, nan=fallback, posinf=fallback, neginf=fallback)
    pad = 12 if audio else 18
    adjacent = np.lib.stride_tricks.sliding_window_view(np.pad(data, pad, mode="edge"), pad * 2 + 1)
    typical = np.median(adjacent, axis=1)
    if audio:
        strength = np.clip((data - typical - 7) / 17, 0, 1)
        return np.where(data >= -43, strength, 0)
    strength = np.clip((data - np.maximum(2, 1.8 * typical)) / 9, 0, 1)
    return np.where(data >= 3, strength, 0)


def _portuguese(lang):
    return str(lang or "").lower().replace("_", "-").split("-")[0] == "pt"


def _copy(words, title, lang, start, end, reason, score=0, category="other"):
    """Use speech from the clip itself, so the hook does not invent an event."""
    snippet = brain._text(" ".join(w["w"] for w in words[:24]), 170)
    if snippet:
        # A first sentence or a short phrase; retain the spoken spelling and accents.
        first = re.split(r"(?<=[.!?])\s+", snippet, maxsplit=1)[0].split()
        heading = brain.hook_text(" ".join(first[:8])) or brain.hook_text(title)
        title = heading or title
    else:
        heading = ""
    return {**brain._tidy({
        "hook": heading or title, "title": title or ("Momento da live" if _portuguese(lang) else "Stream highlight"),
        "description": snippet, "reason": reason, "score": score, "category": category,
    }, round(start, 2), round(end, 2)), "highlight_engine": "local"}


def describe(words, title, lang, start, end):
    """Local title and hook for a clip explicitly requested while watching."""
    return _copy(words, title, lang, start, end, "")


def _bounds(center, span, min_len, max_len, duration, starts, ends):
    start = min(max(0.0, center - span * 0.6), duration - span)
    end = start + span
    lo, hi = bisect_left(starts, start - 2), bisect_right(starts, min(center, start + 2))
    for candidate in sorted(starts[lo:hi], key=lambda sec: abs(sec - start)):
        if end - candidate <= max_len and duration - candidate >= min_len:
            start = candidate
            break
    end = max(start + min_len, min(end, start + max_len))
    lo = bisect_left(ends, max(center, start + min_len, end - 3))
    hi = bisect_right(ends, min(duration, start + max_len, end + 3))
    return start, min(ends[lo:hi], key=lambda sec: abs(sec - end), default=end)


def _trim_quiet_start(start, latest, levels, words, starts):
    """Skip a quiet lead-in when speech or an audible event begins inside the allowed trim."""
    at = int(start)
    if latest <= start or at >= len(levels) or not levels[at] < -54:
        return start
    i = bisect_left(starts, start)
    if i and words[i - 1]["e"] > start:
        return start
    next_word = starts[i] - 0.1 if i < len(starts) else math.inf
    active = np.flatnonzero(levels[at:int(latest) + 1] >= -54)
    first_audible = at + active[0] if active.size else math.inf
    first = min(next_word, first_audible)
    return max(start, first) if first <= latest else start


def find_clips(words, levels, duration, title, limit, min_len, max_len, *, lang="en", game=None, chat=(),
               query="", focus="", force=False, taken=(), replayed=()):
    """Choose distinct clips from the current window. All timestamps start at the window's zero."""
    if duration < min_len or limit < 1:
        return []
    levels = np.asarray(levels, dtype=float)
    audio, public_chat = _changes(levels, audio=True), _changes(chat, audio=False)
    targets, preference = _terms(query), _terms(focus)
    if query and not targets:
        return []
    words = sorted(words, key=lambda w: w["s"])
    starts = [w["s"] for w in words]
    lines = brain.make_lines(words)
    sentence_starts = [line["s"] for line in lines]
    sentence_ends = sorted(brain.sentence_ends(words))
    reactions = {term: category for category, terms in REACTIONS.items() for term in terms}
    for name, terms in GAME_WORDS.items():
        if name in str(game or "").lower():
            reactions.update(dict.fromkeys(terms, "clutch"))
    span = min(max_len, duration, max(min_len, 25))
    options = []
    for sec in range(0, math.ceil(duration), 2):
        start, end = _bounds(sec, span, min_len, max_len, duration, sentence_starts, sentence_ends)
        near = words[bisect_left(starts, max(start, sec - 4)):bisect_right(starts, min(end, sec + 5))]
        spoken = " ".join(w["w"] for w in near)
        terms = _terms(spoken)
        matches = terms & targets
        # A search must have evidence for each requested term, with accents ignored.
        if targets and matches != targets:
            continue
        if not (query or force) and ROUTINE.search(" ".join(_words(spoken))):
            continue
        audio_hit = float(np.max(audio[max(0, sec - 2):sec + 3], initial=0))
        chat_hit = float(np.max(public_chat[max(0, sec - 2):sec + 3], initial=0))
        categories = Counter(reactions[w] for w in terms if w in reactions)
        if not (matches or audio_hit or chat_hit or categories or terms & preference) and not (force and len(near) >= 2):
            continue
        again = float(max(replayed[max(0, sec - 2):sec + 3], default=0))      # backs up another sign, never enough by itself
        strength = min(1.0, 0.75 * audio_hit + 0.80 * chat_hit + 0.40 * again + 0.32 * sum(categories.values())
                       + 0.55 * bool(matches) + 0.17 * bool(terms & preference) + min(0.08, len(near) * 0.015))
        options.append((strength, sec, start, end, bool(matches), audio_hit, chat_hit, again, categories.most_common(1)))
    clips = []
    for strength, sec, start, end, matched, sound, chat_burst, again, categories in sorted(options, reverse=True):
        start = _trim_quiet_start(start, min(sec, end - min_len), levels, words, starts)
        if brain._overlaps(start, end, [*taken, *clips]):
            continue
        reason = []
        if matched or categories:
            reason.append("Palavras do trecho" if _portuguese(lang) else "Transcript words")
        if sound:
            reason.append("Pico de áudio" if _portuguese(lang) else "Audio peak")
        if chat_burst:
            reason.append("Atividade no chat" if _portuguese(lang) else "Chat activity")
        if again:
            reason.append("Trecho mais repetido" if _portuguese(lang) else "Most replayed")
        if not reason:
            reason.append("Trecho com fala" if _portuguese(lang) else "Spoken segment")
        w = words[bisect_left(starts, start):bisect_right(starts, end)]
        score = round(50 + 50 * strength)
        clips.append(_copy(w, title, lang, start, end, ", ".join(reason), score, categories[0][0] if categories else "other"))
        if len(clips) >= limit:
            break
    return sorted(clips, key=lambda c: c["start"])
