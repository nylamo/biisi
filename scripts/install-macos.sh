#!/bin/bash
# Native install for Apple Silicon Macs (MLX acceleration). Run from the project folder.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PYTHON:-python3.12}
command -v "$PY" >/dev/null || { echo "Python 3.12 needed (brew install python@3.12)"; exit 1; }
command -v ffmpeg >/dev/null || { echo "ffmpeg needed (brew install ffmpeg)"; exit 1; }
[ -d ACE-Step-1.5 ] || git clone https://github.com/ace-step/ACE-Step-1.5.git
(cd ACE-Step-1.5 && git checkout -q ca1e85f)
"$PY" -m venv .venv
.venv/bin/pip install -q uv
(cd ACE-Step-1.5 && UV_PROJECT_ENVIRONMENT=../.venv ../.venv/bin/uv sync --python "$PY")
.venv/bin/uv pip install --python .venv/bin/python -r requirements-macos.txt
set -a; [ -f .env ] && . ./.env; set +a
CK=ACE-Step-1.5/checkpoints
(cd ACE-Step-1.5 && ../.venv/bin/acestep-download)
for m in ${ACESTEP_DIT:-acestep-v15-xl-sft} ${ACESTEP_LM:-acestep-5Hz-lm-4B}; do
  [ -d "$CK/$m" ] || (cd ACE-Step-1.5 && ../.venv/bin/acestep-download --skip-main --model "$m")
done
echo "Done. Next: cp .env.example .env, edit it, then ./scripts/biisi.sh spotify-login"
