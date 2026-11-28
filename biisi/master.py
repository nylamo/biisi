"""Loudness-normalise (EBU R128, -14 LUFS, -1 dBTP, two-pass), encode MP3 with tags, draw a cover."""
import hashlib, json, re, subprocess
from xml.sax.saxutils import escape

def loudnorm_mp3(wav, mp3, title, artist, comment, year, lang):
    first = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", first, re.S).group(0))
    af = ("loudnorm=I=-14:TP=-1:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}:linear=true").format(**m)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", af, "-ar", "48000", "-codec:a", "libmp3lame", "-b:a", "192k",
                    "-id3v2_version", "3", "-metadata", f"title={title}", "-metadata", f"artist={artist}",
                    "-metadata", f"comment={comment}", "-metadata", f"date={year}", "-metadata", f"language={lang}", mp3], check=True)
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", mp3, "-af", "ebur128=peak=true", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", out); peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", out)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3],
                               capture_output=True, text=True).stdout.strip())
    return {"lufs": float(lufs[-1]) if lufs else None, "true_peak": float(peak[-1]) if peak else None, "duration": round(dur, 1)}

def cover_svg(title, seed_text, path):
    h = hashlib.sha256(seed_text.encode()).digest()
    hue1 = h[0] * 360 // 256; hue2 = (hue1 + 40 + h[1] % 140) % 360
    circles = "".join(
        f'<circle cx="{40 + h[3 + i] * 520 // 256}" cy="{40 + h[10 + i] * 520 // 256}" r="{30 + h[17 + i] % 160}" '
        f'fill="hsla({(hue1 + h[24 + i]) % 360},70%,{55 + h[i] % 25}%,0.35)"/>' for i in range(6))
    words = title.split(); lines = []; cur = ""
    for w in words:
        if len(cur) + len(w) > 14 and cur:
            lines.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    text = "".join(f'<text x="48" y="{520 - (len(lines) - 1 - i) * 62}" font-size="56" font-weight="700" fill="#fff" '
                   f'font-family="system-ui,-apple-system,Segoe UI,sans-serif">{escape(l)}</text>' for i, l in enumerate(lines))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 600" role="img" aria-label="{escape(title)}">'
           f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="hsl({hue1},55%,22%)"/>'
           f'<stop offset="1" stop-color="hsl({hue2},60%,38%)"/></linearGradient></defs>'
           f'<rect width="600" height="600" fill="url(#g)"/>{circles}<rect width="600" height="600" fill="rgba(0,0,0,0.18)"/>{text}</svg>')
    open(path, "w", encoding="utf-8").write(svg)
