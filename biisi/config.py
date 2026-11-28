"""All settings come from environment variables (see .env.example)."""
import os
from pathlib import Path

def _e(name, default=None):
    v = os.environ.get(name)
    return v if v not in (None, "") else default

DATA = Path(_e("BIISI_DATA", "./data")).expanduser().resolve()
SITE = Path(_e("BIISI_SITE", "./site")).expanduser().resolve()
SECRETS = Path(_e("BIISI_SECRETS", str(DATA / "secrets"))).expanduser().resolve()
LOGS = Path(_e("BIISI_LOGS", str(DATA / "logs"))).expanduser().resolve()

SPOTIFY_CLIENT_ID = _e("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = _e("SPOTIFY_CLIENT_SECRET")
SPOTIFY_REDIRECT_URI = _e("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8765/callback")

OLLAMA_HOST = _e("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
if not OLLAMA_HOST.startswith("http"):
    OLLAMA_HOST = "http://" + OLLAMA_HOST
LLM_MODEL = _e("LLM_MODEL", "gemma4:31b")
LLM_HOURS = _e("LLM_HOURS", "")            # e.g. "23-04": only call the LLM inside this local-time window (empty = always)
LLM_TIMEOUT = int(_e("LLM_TIMEOUT", "900"))

ACESTEP_ROOT = Path(_e("ACESTEP_ROOT", "./ACE-Step-1.5")).expanduser().resolve()
ACESTEP_DIT = _e("ACESTEP_DIT", "acestep-v15-xl-sft")
ACESTEP_LM = _e("ACESTEP_LM", "acestep-5Hz-lm-4B")
ACESTEP_LM_BACKEND = _e("ACESTEP_LM_BACKEND", "auto")   # auto | mlx | pt | vllm
ACESTEP_DEVICE = _e("ACESTEP_DEVICE", "auto")
ACESTEP_STEPS = int(_e("ACESTEP_STEPS", "50"))
ACESTEP_CFG = float(_e("ACESTEP_CFG", "7.0"))
ACESTEP_OFFLOAD = _e("ACESTEP_OFFLOAD", "0") == "1"
CANDIDATES = int(_e("CANDIDATES", "3"))
DURATION = int(_e("SONG_SECONDS", "160"))

WHISPER_BACKEND = _e("WHISPER_BACKEND", "auto")         # auto | mlx | faster
WHISPER_MODEL = _e("WHISPER_MODEL", "")                  # default per backend
MIN_SCORE = float(_e("MIN_LYRIC_SCORE", "0.55"))

LANG_MODE = _e("LANG_MODE", "mix")                       # fi | en | mix (mostly Finnish, every 4th day English)
MIN_FREE_GB = float(_e("MIN_FREE_GB", "12"))
ABORT_FREE_GB = float(_e("ABORT_FREE_GB", "3"))
PUBLISH_HOUR = int(_e("PUBLISH_HOUR", "7"))
TZ = _e("TZ", "Europe/Helsinki")

SITE_TITLE = _e("SITE_TITLE", "Päivän biisi")
SITE_URL = _e("SITE_URL", "http://localhost:8080").rstrip("/")
SITE_LANG = _e("SITE_LANG", "fi")
SITE_CREDIT = _e("SITE_CREDIT", "")                      # optional footer line
CODE_DOWNLOAD = _e("CODE_DOWNLOAD", "1") == "1"          # publish the code bundle + how-to page

for p in (DATA, LOGS):
    p.mkdir(parents=True, exist_ok=True)
