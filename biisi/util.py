import json, os, re, subprocess, sys, time, unicodedata
from datetime import datetime
from . import config as C

def log(msg):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    with open(C.LOGS / f"biisi-{datetime.now():%Y%m}.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")

def jdump(obj, path, private=False):
    path = str(path); tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    if private:
        os.chmod(path, 0o600)

def jload(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default

def slugify(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ä", "a").replace("ö", "o").replace("å", "a"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:48] or "biisi"

def mem_avail_gb():
    """Free + inactive + speculative memory in GB (macOS vm_stat or Linux /proc/meminfo)."""
    if sys.platform == "darwin":
        out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
        ps = int(re.search(r"page size of (\d+)", out).group(1))
        d = {k.strip(): int(v.strip().strip(".")) for k, v in (l.split(":", 1) for l in out.splitlines()[1:] if ":" in l) if v.strip().strip(".").isdigit()}
        return (d.get("Pages free", 0) + d.get("Pages inactive", 0) + d.get("Pages speculative", 0)) * ps / 1e9
    try:
        for l in open("/proc/meminfo"):
            if l.startswith("MemAvailable:"):
                return int(l.split()[1]) * 1024 / 1e9
    except OSError:
        pass
    return 999.0

def in_llm_window():
    if not C.LLM_HOURS:
        return True
    a, b = (int(x) for x in C.LLM_HOURS.split("-"))
    h = datetime.now().hour
    return (a <= h < b) if a < b else (h >= a or h < b)
