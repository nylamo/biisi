#!/bin/bash
# Run a biisi command natively with settings from .env (e.g. ./scripts/biisi.sh night)
cd "$(dirname "$0")/.."
set -a; [ -f .env ] && . ./.env; set +a
export ACESTEP_ROOT=${ACESTEP_ROOT:-./ACE-Step-1.5} BIISI_DATA=${BIISI_DATA:-./data} BIISI_SITE=${BIISI_SITE:-./site}
export OLLAMA_HOST=${OLLAMA_HOST_NATIVE:-${OLLAMA_HOST/host.docker.internal/127.0.0.1}}
exec ${BIISI_PYTHON:-.venv/bin/python} -m biisi "$@"
