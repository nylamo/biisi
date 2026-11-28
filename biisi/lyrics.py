"""Lyrics, title and a public Finnish style description with automatic checks (structure, length, foreign
characters, leaked names, Voikko spell check for Finnish) and an LLM proofreading pass."""
import difflib, os, re
from . import config as C
from .brief import leaks
from .llm import chat_json
from .util import log

TAGS = ["[Verse 1]", "[Pre-Chorus]", "[Chorus]", "[Verse 2]", "[Chorus]", "[Bridge]", "[Chorus]", "[Outro]"]
SCHEMA = {"type": "object", "properties": {"title": {"type": "string"}, "lyrics": {"type": "string"}, "description_fi": {"type": "string"}},
          "required": ["title", "lyrics", "description_fi"]}
PROOF = {"type": "object", "properties": {"lyrics": {"type": "string"}, "changes": {"type": "array", "items": {"type": "string"}}},
         "required": ["lyrics", "changes"]}

_voikko = None
def voikko():
    global _voikko
    if _voikko is None:
        try:
            import libvoikko
            for p in filter(None, [os.environ.get("VOIKKO_LIB_PATH"), "/opt/homebrew/lib", "/usr/local/lib"]):
                if os.path.isdir(p):
                    libvoikko.Voikko.setLibrarySearchPath(p)
            _voikko = libvoikko.Voikko("fi")
        except Exception as e:
            log(f"voikko not available ({str(e)[:80]}); Finnish spell check skipped")
            _voikko = False
    return _voikko

def lyric_lines(text):
    return [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("[")]

def problems(title, text, lang, names):
    p = []
    if any(t not in text for t in ("[Verse 1]", "[Chorus]", "[Verse 2]")):
        p.append("missing section tags")
    lines = lyric_lines(text)
    if not 18 <= len(lines) <= 44:
        p.append(f"{len(lines)} lines (want 18-44)")
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\u0400-\u04ff]", title + text):
        p.append("foreign characters")
    if leaks(title + "\n" + text, names):
        p.append("artist/track name")
    if any(len(l) > 60 for l in lines):
        p.append("too long line")
    if lang == "fi" and voikko():
        words = set(re.findall(r"[A-Za-zÅÄÖåäö-]+", " ".join(lines + [title])))
        bad = sorted(w for w in words if len(w) > 2 and not voikko().spell(w))
        if len(bad) > 2:
            p.append("unknown words: " + ", ".join(bad[:8]))
    return p

def write(brief, lang, names, avoid_titles=()):
    langname = "suomeksi" if lang == "fi" else "englanniksi"
    prompt = f"""Kirjoita uuden laulun sanat {langname}.
Tyyli (englanniksi, musiikkimallille): {brief['caption_en']}
Tunnelma: {brief['mood']}. Laulaja: {brief['vocal']}. Aihe: {brief['theme']}

Vaatimukset:
- Rakenne täsmälleen näillä tageilla omilla riveillään: {' '.join(TAGS)}
- Säkeistöissä 4–6 riviä, kertosäkeessä 4 riviä ja sama sanoitus joka kerta; yhteensä 24–36 laulettavaa riviä
- Rivit lyhyitä ja laulettavia (suomeksi 5–10 tavua), luonteva rytmi; riimit vain jos luontevia
- {'Aitoa, kieliopillisesti oikeaa ja runollista nykysuomea: oikeat taivutukset ja kongruenssi (esim. "valot syttyvät"), ei käännösmäisiä fraaseja eikä kliseitä' if lang == 'fi' else 'Natural, idiomatic English, concrete images, no clichés'}
- Ei artistien, yhtyeiden eikä kappaleiden nimiä, ei mainintoja tekoälystä
- Otsikko: lyhyt (1–4 sanaa), sanoituksen kielellä, ei sama kuin: {', '.join(avoid_titles) or '-'}
- description_fi: 1–2 virkettä hyvää suomea, joka kuvaa kappaleen tyylin ja tunnelman kuulijalle (ei nimiä, ei sanaa "tekoäly")

Palauta JSON: title, lyrics, description_fi"""
    best = None
    for attempt in range(4):
        out = chat_json(prompt, f"lyrics-{lang}", schema=SCHEMA, temperature=0.85)
        out["lyrics"] = out["lyrics"].replace("\r", "").strip()
        p = problems(out["title"], out["lyrics"], lang, names) + (["name in description"] if leaks(out["description_fi"], names) else [])
        log(f"lyrics attempt {attempt + 1}: {'; '.join(p) or 'ok'}")
        if not p:
            best = out; break
        if best is None or len(p) < best[1]:
            best = (out, len(p))
    if isinstance(best, tuple):
        if any("name" in x for x in problems(best[0]["title"], best[0]["lyrics"], lang, names)):
            raise RuntimeError("lyrics kept leaking names")
        best = best[0]
    if lang == "fi":
        best = proofread(best, names)
    return best

def proofread(song, names):
    prompt = f"""Olet suomen kielen oikolukija. Korjaa alla olevasta laulun sanoituksesta VAIN selvät kielioppi-, taivutus- ja
kirjoitusvirheet. Älä muuta tyyliä, rytmiä, tageja ([Verse 1] jne.) tai merkitystä. Puhekieliset muodot saa jättää, jos ne ovat
laulussa luontevia. Jos virheitä ei ole, palauta teksti sellaisenaan.

{song['lyrics']}

Palauta JSON: lyrics (koko korjattu sanoitus), changes (lista tehdyistä muutoksista muodossa "vanha -> uusi")"""
    try:
        r = chat_json(prompt, "proofread-fi", schema=PROOF, temperature=0.1)
    except Exception as e:
        log(f"proofread failed: {e}"); return song
    new = r["lyrics"].replace("\r", "").strip()
    a, b = song["lyrics"].split(), new.split()
    change = 1 - difflib.SequenceMatcher(None, a, b).ratio()
    if new and change < 0.15 and not problems(song["title"], new, "fi", names):
        if change > 0:
            log(f"proofread accepted ({change:.0%} changed): {r.get('changes')}")
        song["lyrics"] = new
    else:
        log(f"proofread rejected ({change:.0%} changed)")
    return song
