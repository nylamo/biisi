#!/bin/sh
# Container entrypoint. Model weights are downloaded into the /models volume the first time
# a command that needs them runs (night / scheduler); help, publish and spotify-* start instantly.
set -e
cd /app
download_models() {
  CK="$ACESTEP_ROOT/checkpoints"
  mkdir -p "$CK"
  [ -d "$CK/vae" ] || acestep-download --dir "$CK"
  for m in ${ACESTEP_DIT:-} ${ACESTEP_LM:-}; do
    [ -d "$CK/$m" ] || acestep-download --skip-main --model "$m" --dir "$CK"
  done
}
case "${1:-scheduler}" in
  scheduler) download_models; exec python -m biisi.scheduler ;;
  night) download_models; exec python -m biisi "$@" ;;
  *) exec python -m biisi "$@" ;;
esac
