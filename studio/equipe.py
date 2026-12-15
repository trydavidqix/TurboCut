"""The fixed team for Counter-Strike recordings. Who they are and what they know is in equipe_cs/*.md, read at every
use, so a changed text is already valid for the next minute. Models and reserves are in equipe_cs/equipe.json.

Finding and checking never depend on the writers: when the editor, the title writer or the proofreader fails, the
clip keeps what the scout wrote."""
import contextlib
import json
import re
import subprocess
from pathlib import Path

import numpy as np

from . import ai, brain, config, jobs, media, transcribe

PASTA = Path(__file__).with_name("equipe_cs")
ESPERA = 150
RATE = 16000
_ATRASO = {}                   # recording -> seconds its microphone file runs ahead of it
_PALAVRAO = re.compile(r"\b(porra|caralho|merda|bosta|put[ao]\w*|fod\w+|cu|buceta|viad\w*|arromb\w*|desgra[cç]\w*|fdp|krl|pqp)\b", re.I)


def _texto(nome: str) -> str:
    return (PASTA / f"{nome}.md").read_text(encoding="utf-8").strip()


def _config() -> dict:
    return json.loads((PASTA / "equipe.json").read_text(encoding="utf-8"))


def ativa(game) -> bool:
    """Only for the game the team studied, and only with the two signed-in CLIs on this computer."""
    try:
        return bool(game) and game == _config()["jogo"] and all(map(ai.cli_available, ("antigravity_cli", "codex_cli")))
    except (OSError, ValueError, KeyError):
        return False


@contextlib.contextmanager
def como(nome: str):
    """Inside the block, questions go to this agent: its models, and what it was taught, before the question."""
    a = _config()["agentes"][nome]
    partes = [_texto("sistema"), _texto("agentes/" + a["arquivo"]), *(_texto("conhecimento/" + s) for s in a["saber"])]
    with ai.using(a["modelos"], "\n\n".join(partes) + "\n\n# Tarefa de agora\n"):
        yield


# ---------------------------------------------------------------- listening (on this computer, no AI service)
def _som(path: Path, a: float, b: float) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0, a):.2f}", "-t", f"{b - max(0, a):.2f}", "-i", str(path),
                          "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"],
                         capture_output=True, timeout=120, creationflags=media.NO_WINDOW).stdout
    return np.frombuffer(raw[:len(raw) // 2 * 2], np.int16)


def _microfone(path: Path):
    """The camera recording made by the same F10: its sound is the microphone alone."""
    def quando(p):
        m = re.search(r"(\d{4})-(\d\d)-(\d\d)_(\d\d)-(\d\d)-(\d\d)", p.stem)
        return int(np.datetime64("{}-{}-{}T{}:{}:{}".format(*m.groups())).astype("datetime64[s]").astype(int)) if m else None
    t = quando(path)
    perto = [(abs(quando(p) - t), p) for p in (path.parents[2] / "Camera").glob("Camera_*.mkv") if t and quando(p)]
    return next((p for d, p in sorted(perto, key=lambda x: x[0]) if d <= 5), None)


def _atraso(path: Path, mic: np.ndarray, a: float, b: float) -> float:
    """The two files start a moment apart. The voice is in both, so the sound itself says by how much."""
    cheio = _som(path, a, b).astype(np.float32)
    m, n = mic.astype(np.float32), min(len(mic), len(cheio))
    if n < 5 * RATE or float(np.sqrt((m ** 2).mean())) < 100:
        return _ATRASO.get(str(path), 0.0)
    size = 1 << (2 * n).bit_length()
    c = np.fft.irfft(np.fft.rfft(cheio[:n], size) * np.conj(np.fft.rfft(m[:n], size)), size)
    lag = 2 * RATE
    c = np.concatenate([c[-lag:], c[:lag]])
    i = int(np.argmax(c))
    if c[i] > 0.15 * float(np.sqrt((cheio[:n] ** 2).sum() * (m[:n] ** 2).sum())):
        _ATRASO[str(path)] = (i - lag) / RATE
    return _ATRASO.get(str(path), 0.0)


def ouvir(path: Path, a: float, b: float) -> list:
    """What David said between a and b: [{'s', 'e', 'text', 'alto'}], in seconds of the recording."""
    a, mic = max(0.0, a), _microfone(path)
    som = _som(mic or path, a, b)
    if len(som) < RATE:
        return []
    desvio = _atraso(path, som, a, b) if mic else 0.0
    linhas = []
    for l in brain.make_lines(transcribe.transcribe(som, lang="pt", local_only=True)):
        trecho = som[int(l["s"] * RATE):int(l["e"] * RATE)].astype(np.float32)
        linhas.append({"s": l["s"] + a + desvio, "e": l["e"] + a + desvio, "text": l["text"],
                       "forca": float(np.sqrt((trecho ** 2).mean())) if len(trecho) else 0.0})
    meio = float(np.median([l["forca"] for l in linhas])) if linhas else 0.0
    for l in linhas:
        l["alto"] = len(linhas) > 2 and l.pop("forca") > 1.5 * meio
    return linhas


def _falas(linhas, a, b) -> str:
    return "\n".join(f"[{l['s']:.1f}-{l['e']:.1f}] {'[ALTO] ' if l.get('alto') else ''}{brain._safe(l['text'], 300)}"
                     for l in linhas if l["e"] > a and l["s"] < b) or "(sem fala)"


# ---------------------------------------------------------------- writing
def _lista(campos: dict) -> dict:
    return {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {k: {"type": v} if isinstance(v, str) else v for k, v in campos.items()},
                                       "required": list(campos)}}


EDITOR = _lista({"n": "INTEGER", "start": "NUMBER", "end": "NUMBER", "nota": "INTEGER", "arma": "STRING", "lugar": "STRING",
                 "vida": "STRING", "placar": "STRING", "eliminacoes": "INTEGER", "situacao": "STRING", "depois": "STRING", "fato": "STRING"})
TITULOS = _lista({"n": "INTEGER", "title": "STRING", "hook": "STRING", "description": "STRING",
                  "hashtags": {"type": "ARRAY", "items": {"type": "STRING"}}})
REVISAO = _lista({"n": "INTEGER", "ok": "BOOLEAN", "motivo": "STRING", "title": "STRING", "hook": "STRING", "description": "STRING"})


def _por_numero(out, total) -> dict:
    return {int(i["n"]): i for i in brain._items(out) if isinstance(i, dict) and str(i.get("n", "")).isdigit() and 1 <= int(i["n"]) <= total}


def _nome(t: str) -> str:
    return re.sub(r"\bDavid\s+Wil\w*", "David William", t)


def _aplicar(clip, item):
    """Only text that is fit to be shown replaces what the clip already has."""
    titulo = _nome(brain._text(item.get("title"), 100))
    if 4 <= len(titulo) <= 70 and not _PALAVRAO.search(titulo):
        clip["title"] = titulo
    gancho = _nome(brain.hook_text(item.get("hook")))
    if gancho and not _PALAVRAO.search(gancho):
        clip["hook"] = gancho
    texto = _nome(brain._text(item.get("description"), 300))
    if texto and not _PALAVRAO.search(texto):
        clip["description"] = texto


def _sem_cortar_fala(a, b, at, ultima, linhas, limites, duracao):
    """Move the edges off a sentence being said, never past the first or the last elimination or the allowed length."""
    menor, maior = limites
    for l in linhas:
        if l["s"] < a < l["e"] and a - l["s"] <= 2.5:
            a = l["s"] - 0.25
        if l["s"] < b < l["e"] and l["e"] - b <= 3.5:
            b = l["e"] + 0.3
    a, b = max(0.0, min(a, at - 2)), min(duracao, max(b, ultima + 1.5))
    if b - a > maior:
        a = max(a, min(at - 2, b - maior))
        b = max(min(b, a + maior), min(duracao, ultima + 1.5))
    if b - a < menor:
        a = max(0.0, b - menor)
        b = min(duracao, max(b, a + menor))
    return round(a, 2), round(b, 2)


def _quais(c) -> str:
    vezes = c.get("eliminations") or [c["elimination_second"]]
    return (f"{len(vezes)} eliminações seguidas, aos " + ", ".join(f"{t:.1f}s" for t in vezes) + " (mostre todas)" if len(vezes) > 1
            else f"eliminação confirmada aos {vezes[0]:.1f}s")


def finalizar(job, path: Path, start, end, clips, pics, limites, duracao) -> int:
    """Editor, title writer and proofreader over the clips of one minute, changed in place. Returns the tokens used."""
    gastos, total = 0, len(clips)
    try:
        linhas = ouvir(path, start - 2, min(duracao, end + 8))
    except Exception:  # noqa: BLE001 - without the voice the pictures are still enough
        linhas = []

    def pedir(agente, texto, schema, imagens=None):
        nonlocal gastos
        jobs._set(job)
        try:
            with como(agente):
                out, _m, usados = brain.ask_ai(texto, schema, purpose="Equipe CS: " + agente, timeout=ESPERA, images=imagens)
            gastos += usados
            job.setdefault("equipe", {})[agente] = _m
            return _por_numero(out, total)
        except jobs.Cancelled:
            raise
        except Exception as e:  # noqa: BLE001 - the clip goes on with what it has
            job.setdefault("equipe", {})[agente] = f"falhou: {str(e)[:80]}"
            return {}

    propostas = "\n".join(f"{n}. {_quais(c)}; proposta de {c['start']:.1f} a {c['end']:.1f}. "
                          f"Visto: {brain._safe(c.get('reason', ''), 200)}" for n, c in enumerate(clips, 1))
    feito = pedir("editor", f"Os quadros vão de {start:.0f}s a {end:.0f}s. Cada corte deve ter de {limites[0]} a {limites[1]} segundos, "
                  f"dentro de {max(0, start):.0f} a {min(duracao, end + 6):.0f}.\n\nCortes:\n{propostas}\n\nFalas do David:\n"
                  f"{_falas(linhas, start - 2, end + 8)}\n\nDevolva um item por corte, com o mesmo `n`.", EDITOR, brain._pictures(pics))
    fichas = []
    for n, c in enumerate(clips, 1):
        e, at = feito.get(n, {}), c["elimination_second"]
        ultima = (c.get("eliminations") or [at])[-1]
        a, b = brain._num(e.get("start"), -1), brain._num(e.get("end"), -1)
        if not (max(0, start - 1) <= a <= at - 1.5 and ultima + 1 <= b <= min(duracao, end + 8) and b - a <= limites[1] + 1):
            a, b = c["start"], c["end"]
        c["start"], c["end"] = _sem_cortar_fala(a, b, at, ultima, linhas, limites, duracao)
        if e:
            c["score"] = max(0, min(100, int(brain._num(e.get("nota"), c["score"]))))
            c["cs"] = {k: brain._text(str(e.get(k) or ""), 400) for k in ("arma", "lugar", "vida", "placar", "eliminacoes", "situacao", "depois", "fato")}
        fatos = "; ".join(f"{k}: {v}" for k, v in c.get("cs", {}).items() if v) or brain._safe(c.get("reason", ""), 200)
        fichas.append(f"{n}. {fatos}\n   Falas no corte:\n{_falas(linhas, c['start'] - 1, c['end'] + 1)}")
    fichas = "\n".join(fichas)
    usados = [c["title"] for c in job["clips"]][-40:]
    antigos = "Títulos já usados nesta partida:\n" + ("\n".join("- " + brain._safe(t, 100) for t in usados) or "(nenhum)")
    textos = pedir("titulista", f"Cortes:\n{fichas}\n\n{antigos}\n\nDevolva um item por corte, com o mesmo `n`.", TITULOS)
    if textos:
        escritos = "\n".join(f"{n}. title: {brain._safe(str(t.get('title')), 120)} | hook: {brain._safe(str(t.get('hook')), 90)} | "
                             f"description: {brain._safe(str(t.get('description')), 300)}" for n, t in sorted(textos.items()))
        lidos = pedir("revisor", f"Fatos e falas:\n{fichas}\n\nTextos do Titulista:\n{escritos}\n\n{antigos}\n\n"
                      "Devolva um item por corte, com o mesmo `n`. Com `ok` verdadeiro, repita o texto igual.", REVISAO)
        for n, t in textos.items():
            c, r = clips[n - 1], lidos.get(n)
            _aplicar(c, t)
            if r and r.get("ok") is False:
                _aplicar(c, r)
                c["revisao"] = brain._text(r.get("motivo"), 160)
            tags = [re.sub(r"\W", "", str(h))[:30] for h in t.get("hashtags") or []]
            c["hashtags"] = list(dict.fromkeys(h for h in ["CS2", *tags] if h and h.lower() != "cs2" or h == "CS2"))[:5]
    return gastos
