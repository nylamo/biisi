#!/bin/sh
# Container entrypoint: download model weights into the /models volume on first run,
# then run a biisi command or the built-in scheduler.
set -e
cd /app
CK="$ACESTEP_ROOT/checkpoints"
mkdir -p "$CK"
[ -d "$CK/vae" ] || acestep-download --dir "$CK"
for m in ${ACESTEP_DIT:-} ${ACESTEP_LM:-}; do
  [ -d "$CK/$m" ] || acestep-download --skip-main --model "$m" --dir "$CK"
done
case "${1:-scheduler}" in
  scheduler) exec python -m biisi.scheduler ;;
  *) exec python -m biisi "$@" ;;
esac
