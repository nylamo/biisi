#!/bin/bash
# Create downloadable archives of the committed code: dist/biisi-<version>.tar.gz and .zip
set -euo pipefail
cd "$(dirname "$0")/.."
V=$(python3 -c "import re;print(re.search(r'__version__ = \"(.+?)\"', open('biisi/__init__.py').read()).group(1))")
OUT=${1:-dist}; mkdir -p "$OUT"
git archive --format=tar.gz --prefix="biisi-$V/" -o "$OUT/biisi-$V.tar.gz" HEAD
git archive --format=zip --prefix="biisi-$V/" -o "$OUT/biisi-$V.zip" HEAD
ls -l "$OUT"
