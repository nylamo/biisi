"""Listen to each candidate with Whisper and score how well the sung words match the lyrics.
Run as: python -m biisi.check <outdir>  -> <outdir>/check.json"""
import difflib, json, os, re, subprocess, sys
from . import config as C
from .util import jdump, log

def _norm(s):
    return re.findall(r"[a-zåäö0-9']+", s.lower())

def transcribe(path, lang):
    be = C.WHISPER_BACKEND
    if be == "auto":
        try:
            import mlx_whisper  # noqa
            be = "mlx"
        except ImportError:
            be = "faster"
    if be == "mlx":
        import mlx_whisper
        r = mlx_whisper.transcribe(path, path_or_hf_repo=C.WHISPER_MODEL or "mlx-community/whisper-large-v3-mlx",
                                   language=lang, condition_on_previous_text=False)
        return [(s["start"], s["end"], s["text"]) for s in r["segments"]]
    from faster_whisper import WhisperModel
    import torch
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    m = WhisperModel(C.WHISPER_MODEL or ("large-v3" if dev == "cuda" else "small"), device=dev,
                     compute_type="float16" if dev == "cuda" else "int8")
    segs, _ = m.transcribe(path, language=lang, condition_on_previous_text=False, vad_filter=True)
    return [(s.start, s.end, s.text) for s in segs]

def silences(path, min_len=6.0):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", f"silencedetect=n=-45dB:d={min_len}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", out)]

def score(lyrics, segs):
    want = _norm("\n".join(l for l in lyrics.splitlines() if not l.strip().startswith("[")))
    got = _norm(" ".join(t for _, _, t in segs))
    sm = difflib.SequenceMatcher(None, want, got, autojunk=False)
    matched = sum(b.size for b in sm.get_matching_blocks())
    recall = matched / max(1, len(want)); precision = matched / max(1, len(got))
    return round(recall, 3), round(precision, 3)

def main(outdir):
    job = json.load(open(os.path.join(outdir, "job.json")))
    music = json.load(open(os.path.join(outdir, "music.json")))
    results = []
    for c in music["candidates"]:
        segs = transcribe(c["file"], job["lang"])
        rec, prec = score(job["lyrics"], segs)
        sil = silences(c["file"])
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", c["file"]],
                                   capture_output=True, text=True).stdout.strip() or 0)
        total = rec * 0.75 + prec * 0.25 - 0.05 * sum(1 for s in sil if s > 8)
        results.append({**c, "recall": rec, "precision": prec, "long_silences": sil, "duration": round(dur, 1), "score": round(total, 3),
                        "transcript": " / ".join(t.strip() for _, _, t in segs)})
        log(f"check: {os.path.basename(c['file'])} recall={rec} precision={prec} silences={sil} score={total:.3f}")
    results.sort(key=lambda r: r["score"], reverse=True)
    jdump({"results": results, "best": results[0]["file"] if results else None}, os.path.join(outdir, "check.json"))

if __name__ == "__main__":
    main(sys.argv[1])
