"""Static site generator: home (latest song), one page per song, archive, RSS feed, how-to page with code download.
Builds into SITE/r-<timestamp>/ and switches the SITE/current symlink atomically."""
import html, json, os, shutil, time
from datetime import datetime
from email.utils import format_datetime
from pathlib import Path
from . import config as C, __version__

HERE = Path(__file__).resolve().parent
COPY = json.loads((HERE / "copy_fi.json").read_text(encoding="utf-8"))
REPO_URL = os.environ.get("CODE_REPO_URL", "")
BUNDLE_DIR = os.environ.get("CODE_BUNDLE_DIR", "")
MONTHS = ["tammikuu", "helmikuu", "maaliskuu", "huhtikuu", "toukokuu", "kesäkuu", "heinäkuu", "elokuu", "syyskuu", "lokakuu", "marraskuu", "joulukuu"]
LANGS = {"fi": "suomi", "en": "englanti"}
e = html.escape

def fi_date(iso):
    d = datetime.fromisoformat(iso[:16]); return f"{d.day}.{d.month}.{d.year}"

def page(title, body, rel, desc="", og_image="", canonical="", extra_head=""):
    h = rel  # relative prefix to site root
    return f"""<!doctype html>
<html lang="fi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc or COPY['tagline'])}">
<link rel="stylesheet" href="{h}static/style.css?v={__version__}"><link rel="icon" href="{h}static/favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{e(C.SITE_TITLE)}" href="{h}feed.xml">
{f'<link rel="canonical" href="{e(canonical)}">' if canonical else ''}
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc or COPY['tagline'])}">
<meta property="og:type" content="music.song">{f'<meta property="og:url" content="{e(canonical)}">' if canonical else ''}
{extra_head}</head><body>
<header class="top"><a class="brand" href="{h}">{e(C.SITE_TITLE)}</a>
<nav><a href="{h}arkisto/">{e(COPY['nav_archive'])}</a><a href="{h}tee-oma/">{e(COPY['nav_howto'])}</a><a href="{h}feed.xml">RSS</a></nav></header>
<main>{body}</main>
<footer><p class="ai">{e(COPY['ai_label_long'])}</p><p>{e(COPY['footer'])}</p>{f'<p>{e(C.SITE_CREDIT)}</p>' if C.SITE_CREDIT else ''}</footer>
<script src="{h}static/app.js?v={__version__}" defer></script></body></html>"""

def lyrics_html(text):
    out = []; open_ = False
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            if open_: out.append("</p>")
            label = s[1:-1]
            fi = {"Verse 1": "Säkeistö 1", "Verse 2": "Säkeistö 2", "Verse 3": "Säkeistö 3", "Chorus": "Kertosäe", "Pre-Chorus": "Esikertosäe",
                  "Bridge": "Välike", "Outro": "Loppu", "Intro": "Alku"}.get(label, label)
            out.append(f'<p class="part"><span class="tag">{e(fi)}</span><br>'); open_ = True
        elif s:
            if not open_:
                out.append('<p class="part">'); open_ = True
            out.append(e(s) + "<br>")
    if open_: out.append("</p>")
    return "".join(out)

def song_block(s, rel_song, rel, heading="h1", full=True):
    meta = [fi_date(s["publish_at"]), LANGS.get(s["lang"], s["lang"]), f"{int(s['duration']) // 60}:{int(s['duration']) % 60:02d}"]
    if s.get("bpm"): meta.append(f"{s['bpm']} bpm")
    if s.get("keyscale"): meta.append(s["keyscale"])
    return f"""<article class="song">
<img class="cover" src="{rel_song}{e(s['cover'])}" alt="" width="300" height="300">
<div class="info"><p class="badge">{e(COPY['ai_label'])}</p>
<{heading}>{f'<a href="{rel_song}">' if not full else ''}{e(s['title'])}{'</a>' if not full else ''}</{heading}>
<p class="meta">{' · '.join(e(m) for m in meta)}</p>
<p class="desc">{e(s.get('description_fi', ''))}</p>
<audio controls preload="none" src="{rel_song}{e(s['mp3'])}"></audio>
<p class="dl"><a href="{rel_song}{e(s['mp3'])}" download>{e(COPY['download_mp3'])}</a></p></div>
{f'<section class="lyrics"><h2>{e(COPY["lyrics"])}</h2>{lyrics_html(s["lyrics"])}</section>' if full else ''}
</article>"""

def link(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)

def build(songs):
    C.SITE.mkdir(parents=True, exist_ok=True)
    rel_dir = C.SITE / f"r-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copytree(HERE / "static", rel_dir / "static")
    songs = sorted(songs, key=lambda s: (s["publish_at"], s["slug"]), reverse=True)
    # per-song pages
    for i, s in enumerate(songs):
        d = rel_dir / "biisit" / s["slug"]; d.mkdir(parents=True)
        link(Path(s["_dir"]) / s["mp3"], d / s["mp3"]); link(Path(s["_dir"]) / s["cover"], d / s["cover"])
        nav = []
        if i + 1 < len(songs): nav.append(f'<a href="../{songs[i + 1]["slug"]}/">← {e(songs[i + 1]["title"])}</a>')
        if i > 0: nav.append(f'<a href="../{songs[i - 1]["slug"]}/">{e(songs[i - 1]["title"])} →</a>')
        style = f'<details class="tech"><summary>{e(COPY["tech_details"])}</summary><p>{e(COPY["style_prompt"])}: {e(s.get("caption_en", ""))}</p>' \
                f'<p>{e(COPY["model"])}: {e(s.get("model", "ACE-Step 1.5"))}</p></details>'
        body = song_block(s, "", "../../") + style + f'<nav class="prevnext">{"".join(nav)}</nav>'
        (d / "index.html").write_text(page(f"{s['title']} – {C.SITE_TITLE}", body, "../../", s.get("description_fi", ""),
                                           canonical=f"{C.SITE_URL}/biisit/{s['slug']}/"), encoding="utf-8")
    # home
    if songs:
        latest = songs[0]
        more = "".join(f'<li><a href="biisit/{e(s["slug"])}/"><img src="biisit/{e(s["slug"])}/{e(s["cover"])}" alt="" width="64" height="64">'
                       f'<span>{e(s["title"])}</span><small>{fi_date(s["publish_at"])}</small></a></li>' for s in songs[1:7])
        body = (f'<p class="lead">{e(COPY["tagline"])}</p><h2 class="today">{e(COPY["today"] if latest["publish_at"][:10] == datetime.now().strftime("%Y-%m-%d") else COPY.get("latest", COPY["today"]))}</h2>' + song_block(latest, f"biisit/{latest['slug']}/", "", "h1")
                + (f'<section><h2>{e(COPY["earlier"])}</h2><ul class="mini">{more}</ul><p><a href="arkisto/">{e(COPY["all_songs"])} ({len(songs)}) →</a></p></section>' if more else "")
                + f'<section class="about"><h2>{e(COPY["about_title"])}</h2>' + "".join(f"<p>{e(p)}</p>" for p in COPY["about"]) + "</section>")
    else:
        body = f'<p class="lead">{e(COPY["tagline"])}</p><p>{e(COPY["first_soon"])}</p>'
    (rel_dir / "index.html").write_text(page(C.SITE_TITLE, body, "", canonical=C.SITE_URL + "/"), encoding="utf-8")
    # archive
    groups = {}
    for s in songs:
        d = datetime.fromisoformat(s["publish_at"][:16]); groups.setdefault((d.year, d.month), []).append(s)
    arch = "".join(f'<h2>{MONTHS[m - 1].capitalize()} {y}</h2><ul class="archive">' + "".join(
        f'<li data-q="{e((s["title"] + " " + s.get("description_fi", "") + " " + LANGS.get(s["lang"], "")).lower())}">'
        f'<a href="../biisit/{e(s["slug"])}/"><img src="../biisit/{e(s["slug"])}/{e(s["cover"])}" alt="" width="56" height="56">'
        f'<span class="t">{e(s["title"])}</span><span class="d">{fi_date(s["publish_at"])} · {LANGS.get(s["lang"], s["lang"])}</span></a></li>' for s in lst)
        + "</ul>" for (y, m), lst in groups.items())
    body = (f'<h1>{e(COPY["archive_title"])}</h1><p>{e(COPY["archive_intro"])}</p>'
            f'<input id="filter" type="search" placeholder="{e(COPY["filter_placeholder"])}" aria-label="{e(COPY["filter_placeholder"])}">'
            f'<p id="count" class="meta">{len(songs)} {e(COPY["songs_word"])}</p>{arch}')
    (rel_dir / "arkisto").mkdir(); (rel_dir / "arkisto" / "index.html").write_text(page(f"{COPY['archive_title']} – {C.SITE_TITLE}", body, "../"), encoding="utf-8")
    # how-to
    build_howto(rel_dir)
    # rss
    items = "".join(f"""<item><title>{e(s['title'])}</title><link>{C.SITE_URL}/biisit/{s['slug']}/</link><guid>{C.SITE_URL}/biisit/{s['slug']}/</guid>
<pubDate>{format_datetime(datetime.fromisoformat(s['publish_at'][:16]).astimezone())}</pubDate><description>{e(s.get('description_fi', ''))}</description>
<enclosure url="{C.SITE_URL}/biisit/{s['slug']}/{s['mp3']}" length="{(Path(s['_dir']) / s['mp3']).stat().st_size}" type="audio/mpeg"/></item>""" for s in songs[:60])
    (rel_dir / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>{e(C.SITE_TITLE)}</title><link>{C.SITE_URL}/</link><description>{e(COPY['tagline'])}</description>
<language>fi</language>{items}</channel></rss>""", encoding="utf-8")
    (rel_dir / "404.html").write_text(page(COPY["notfound"], f"<h1>{e(COPY['notfound'])}</h1><p><a href='/'>{e(COPY['home'])}</a></p>", "/"), encoding="utf-8")
    (rel_dir / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {C.SITE_URL}/sitemap.xml\n")
    latest_day = max((s["publish_at"][:10] for s in songs), default=datetime.now().date().isoformat())
    url_days = [
        (C.SITE_URL + "/", latest_day),
        (C.SITE_URL + "/arkisto/", latest_day),
        (C.SITE_URL + "/tee-oma/", latest_day),
    ] + [(f"{C.SITE_URL}/biisit/{s['slug']}/", s["publish_at"][:10]) for s in songs]
    (rel_dir / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <url><loc>{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in url_days)
        + "</urlset>\n"
    )
    (rel_dir / "build.json").write_text(json.dumps({"built": datetime.now().isoformat(timespec="seconds"), "songs": len(songs)}))
    cur = C.SITE / "current"; tmp = C.SITE / "current.new"
    if tmp.is_symlink(): tmp.unlink()
    tmp.symlink_to(rel_dir.name); os.replace(tmp, cur)
    for old in sorted(p for p in C.SITE.glob("r-*") if p.name != rel_dir.name)[:-2]:
        shutil.rmtree(old, ignore_errors=True)
    print(f"site built: {len(songs)} songs -> {rel_dir}")

def build_howto(rel_dir):
    d = rel_dir / "tee-oma"; d.mkdir()
    files = []
    if BUNDLE_DIR and Path(BUNDLE_DIR).is_dir():
        (d / "lataa").mkdir()
        for f in sorted(Path(BUNDLE_DIR).glob("biisi-*.*")):
            if f.suffix in (".gz", ".zip"):
                shutil.copy2(f, d / "lataa" / f.name); files.append(f.name)
    md = (HERE.parent / "LUEMINUT.md")
    try:
        import markdown
        doc = markdown.markdown(md.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"]) if md.exists() else ""
    except ImportError:
        doc = f"<pre>{e(md.read_text(encoding='utf-8'))}</pre>" if md.exists() else ""
    doc = doc.replace('<a href="README.md">', f'<a href="{e(REPO_URL)}/blob/main/README.md">' if REPO_URL else '<a href="#">')
    doc = doc.replace('<a href="LUEMINUT.md">', '<a href="#">').replace('<a href="LICENSE">', f'<a href="{e(REPO_URL)}/blob/main/LICENSE">' if REPO_URL else '<a href="#">')
    dl = "".join(f'<li><a href="lataa/{e(f)}" download>{e(f)}</a> ({(d / "lataa" / f).stat().st_size // 1024} kt)</li>' for f in files)
    repo = f'<li>GitHub: <a href="{e(REPO_URL)}">{e(REPO_URL)}</a></li>' if REPO_URL else ""
    src_root = HERE.parent
    shown = []
    for rel in [".env.example", "docker-compose.yml", "biisi/brief.py", "biisi/lyrics.py", "biisi/check.py", "biisi/pipeline.py"]:
        p = src_root / rel
        if p.exists():
            shown.append(f'<details><summary><code>{e(rel)}</code></summary><pre><code>{e(p.read_text(encoding="utf-8"))}</code></pre></details>')
    content = (f'<h1>{e(COPY["howto_title"])}</h1><p class="lead">{e(COPY["howto_desc"])}</p>'
               f'<section class="code"><h2>{e(COPY.get("code_title", "Koodi"))}</h2><ul>{repo}{dl}</ul>'
               f'<p>{e(COPY.get("code_files", ""))}</p>{"".join(shown)}</section><section class="readme">{doc}</section>')
    (d / "index.html").write_text(page(f"{COPY['howto_title']} – {C.SITE_TITLE}", content, "../", COPY["howto_desc"]), encoding="utf-8")
