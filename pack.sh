#!/usr/bin/env bash
# pack.sh: zips the project this script sits in (macOS/Linux equivalent of pack.ps1).
# Left out: data folders, any folder with "3mf" in its name, backups, zips and __pycache__.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
NAME="$(basename "$ROOT")"
STAMP="$(date +%Y-%m-%d_%H%M%S)"
TARGET="$ROOT/${NAME}_${STAMP}.zip"

cd "$ROOT"
# -x patterns are matched against paths in the zip.
zip -r "$TARGET" . \
  -x '*/data/*' 'data/*' \
  -x '*3mf*/*' '*/3mf*/*' \
  -x '*backup*/*' '*/backup*/*' '*backup*' \
  -x '*/__pycache__/*' '__pycache__/*' \
  -x '*/.git/*' '.git/*' \
  -x '*/.venv/*' '.venv/*' '*/venv/*' 'venv/*' \
  -x '*/logs/*' 'logs/*' \
  -x 'scenes/*' \
  -x '*.zip' '*.bak' '*.old' '*.orig' '*.before-*' '*.pyc' '*.DS_Store' \
  >/dev/null

COUNT=$(zipinfo -1 "$TARGET" | wc -l | tr -d ' ')
echo "Zipped ${COUNT} files into ${TARGET}"
