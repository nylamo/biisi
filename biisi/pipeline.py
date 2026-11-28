"""Orchestrator. Commands:
  night            fetch listening -> brief -> lyrics -> music candidates -> Whisper check -> master -> stage (publish later)
  publish          rebuild the site with every song whose publish time has passed
  import WAV JSON  add an existing song (wav + metadata json with title, lyrics, lang, caption_en, description_fi)
  spotify-login    one-time Spotify authorisation
  build-site       same as publish
"""
import json, os, random, shutil, subprocess, sys, time
from datetime import datetime, timedelta, date
from . import config as C
from .util import jdump, jload, log, slugify, mem_avail_gb

SONGS = C.DATA / "songs"
ARTIST = os.environ.get("ARTIST_NAME", "biisi (AI)")
COMMENT = "AI-generated music (ACE-Step 1.5). Lyrics written by a language model."

def _py(*args, check=True):
    r = subprocess.run([sys.executable, "-m", *args], cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if check and r.returncode != 0:
        raise SystemExit(r.returncode)
    return r.returncode

def all_songs():
    out = []
    for d in sorted(SONGS.glob("*/song.json")):
        s = jload(d)
        if s:
            s["_dir"] = str(d.parent); out.append(s)
    return sorted(out, key=lambda s: (s["publish_at"], s["slug"]))

def stage_song(wav, meta, publish_at, extra=None):
    day = publish_at[:10]
    slug = f"{day}-{slugify(meta['title'])}"
    d = SONGS / slug; d.mkdir(parents=True, exist_ok=True)
    from .master import loudnorm_mp3, cover_svg
    mp3 = d / f"{slug}.mp3"
    m = loudnorm_mp3(str(wav), str(mp3), meta["title"], ARTIST, COMMENT, day[:4], meta["lang"])
    cover_svg(meta["title"], slug, str(d / "cover.svg"))
    song = {"slug": slug, "title": meta["title"], "lang": meta["lang"], "lyrics": meta["lyrics"],
            "description_fi": meta.get("description_fi", ""), "caption_en": meta.get("caption_en", ""),
            "bpm": meta.get("bpm"), "keyscale": meta.get("keyscale"), "publish_at": publish_at,
            "created": datetime.now().strftime("%Y-%m-%dT%H:%M"), "mp3": mp3.name, "cover": "cover.svg", **m, **(extra or {})}
    jdump(song, d / "song.json")
    log(f"staged {slug} (publish {publish_at}, {m})")
    return song

def night():
    from . import spotify
    from .brief import make_brief, choose_language, forbidden_names
    from .lyrics import write
    from .llm import unload
    today = date.today() if datetime.now().hour >= 12 else date.today()  # night run belongs to the coming morning
    pub_day = date.today() if datetime.now().hour < C.PUBLISH_HOUR else date.today() + timedelta(days=1)
    publish_at = f"{pub_day.isoformat()}T{C.PUBLISH_HOUR:02d}:00"
    if any(s["publish_at"][:10] == pub_day.isoformat() and not s.get("bonus") for s in all_songs()):
        log(f"night: a song for {pub_day} already exists - nothing to do"); return
    if mem_avail_gb() < C.MIN_FREE_GB:
        log(f"night: free memory {mem_avail_gb():.1f} GB < {C.MIN_FREE_GB} - skipping tonight"); sys.exit(75)
    work = C.DATA / "work" / pub_day.isoformat(); work.mkdir(parents=True, exist_ok=True)
    taste = spotify.fetch()
    if not taste["n_plays"]:
        prev = sorted((C.DATA / "private").glob("taste-*.json"))
        taste = jload(prev[-2]) if len(prev) > 1 else taste
    names = forbidden_names(taste)
    lang = choose_language(pub_day)
    recent = all_songs()[-10:]
    brief = make_brief(taste, lang, [s.get("theme", "") for s in recent if s.get("theme")])
    song = write(brief, lang, names, [s["title"] for s in recent])
    unload()  # free the LLM's memory before the music model loads
    job = {"outdir": str(work), "lang": lang, "caption": brief["caption_en"], "lyrics": song["lyrics"], "bpm": brief["bpm"],
           "keyscale": brief["keyscale"], "duration": C.DURATION, "seeds": [random.randint(1, 2**31 - 1) for _ in range(C.CANDIDATES)]}
    jdump(job, work / "job.json")
    jdump({"brief": brief, "song": song}, work / "text.json")
    rc = _py("biisi.music", str(work / "job.json"), check=False)
    if rc not in (0,) and not (work / "music.json").exists():
        log(f"night: music step failed rc={rc}"); sys.exit(rc or 1)
    _py("biisi.check", str(work))
    chk = jload(work / "check.json")
    best = chk["results"][0] if chk["results"] else None
    if not best or best["score"] < C.MIN_SCORE:
        log(f"night: best score {best and best['score']} < {C.MIN_SCORE} - not publishing today"); sys.exit(2)
    meta = {**song, "lang": lang, "caption_en": brief["caption_en"], "bpm": brief["bpm"], "keyscale": brief["keyscale"]}
    music = jload(work / "music.json")
    stage_song(best["file"], meta, publish_at, {"theme": brief["theme"], "mood": brief["mood"], "seed": best["seed"],
               "lyric_score": best["score"], "model": f"ACE-Step 1.5 {music['dit']} + {music['lm']}, {music['steps']} steps",
               "candidates": len(chk["results"])})
    for f in work.glob("*.wav"):   # keep only metadata of the night's work
        f.unlink()

def publish():
    from .site import build
    now = datetime.now().strftime("%Y-%m-%dT%H:%M")
    songs = [s for s in all_songs() if s["publish_at"] <= now]
    build(songs)

def import_song(wav, meta_json):
    meta = json.load(open(meta_json))
    stage_song(wav, meta, meta["publish_at"], {k: meta[k] for k in ("model", "lyric_score", "theme", "mood", "bonus", "note") if k in meta})

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "help"
    if cmd == "night":
        night()
    elif cmd in ("publish", "build-site"):
        publish()
    elif cmd == "import":
        import_song(sys.argv[2], sys.argv[3])
    elif cmd == "spotify-login":
        from .spotify import login
        login(open_browser="--no-browser" not in sys.argv)
    elif cmd == "spotify-fetch":
        from .spotify import fetch
        t = fetch(); print(json.dumps({"plays": t["n_plays"]}))
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
