"""Turn the private listening summary into a song brief. Names never leave this step."""
import random, re
from datetime import date
from . import config as C
from .llm import chat_json
from .util import log

SCHEMA = {"type": "object", "properties": {
    "caption_en": {"type": "string"}, "bpm": {"type": "integer"}, "keyscale": {"type": "string"},
    "vocal": {"type": "string"}, "theme": {"type": "string"}, "mood": {"type": "string"}},
    "required": ["caption_en", "bpm", "keyscale", "vocal", "theme", "mood"]}

def choose_language(day=None):
    if C.LANG_MODE in ("fi", "en"):
        return C.LANG_MODE
    d = day or date.today()
    return "en" if d.toordinal() % 4 == 0 else "fi"

def forbidden_names(taste):
    names = {a for a, _ in taste.get("top_artists", [])}
    for t in taste.get("tracks", []):
        names.add(t["track"]); names.update(t["artists"])
    # only distinctive names (avoid blocking common words like "Love")
    return sorted({n for n in names if len(n) >= 4}, key=len, reverse=True)

def leaks(text, names):
    low = text.lower()
    return [n for n in names if re.search(r"(?<!\w)" + re.escape(n.lower()) + r"(?!\w)", low)]

def make_brief(taste, lang, recent_themes=()):
    names = forbidden_names(taste)
    listening = "\n".join(f"- {a} ({n} plays)" for a, n in taste.get("top_artists", [])[:15])
    genres = ", ".join(g for g, _ in taste.get("genres", [])[:12]) or "(not available)"
    yrs = taste.get("release_years") or {}
    season = ["winter", "winter", "early spring", "spring", "late spring", "early summer", "midsummer", "late summer",
              "early autumn", "autumn", "late autumn", "early winter"][date.today().month - 1]
    prompt = f"""You are a music producer. Below is a PRIVATE summary of what one listener played recently.
Describe a NEW, ORIGINAL song that would fit this listener's taste. Do NOT imitate any single artist and NEVER write
any artist name, band name, song title or album title in your answer – only musical properties.

Recently played artists (private, do not mention):
{listening}
Genres: {genres}
Release years: {yrs.get('min')}–{yrs.get('max')} (median {yrs.get('median')})
Season now: {season}. Vocal language of the new song: {'Finnish' if lang == 'fi' else 'English'}.
Avoid these recent themes: {', '.join(recent_themes) or '-'}

Return JSON:
- caption_en: one English paragraph (max 400 characters) for a music model: genre, era feel, instruments, vocal type, production, mood, energy
- bpm: integer tempo
- keyscale: e.g. "D minor"
- vocal: short description of the voice
- theme: the lyrical theme in one English sentence (everyday, concrete, fits the season, no clichés)
- mood: 2–4 English words"""
    for attempt in range(4):
        b = chat_json(prompt, "brief", schema=SCHEMA, temperature=0.9)
        bad = leaks(" ".join(str(v) for v in b.values()), names)
        if not bad and 40 <= int(b.get("bpm", 0)) <= 220:
            b["caption_en"] = b["caption_en"][:500]
            return b
        log(f"brief rejected (attempt {attempt + 1}): {'name leak' if bad else 'bad bpm'}")
    raise RuntimeError("could not make a clean brief")
