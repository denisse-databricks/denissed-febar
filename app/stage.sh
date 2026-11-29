#!/bin/bash
# Stage the app directory with the shared agent module, ready for `databricks apps deploy`
set -e
OUT=${1:-/tmp/febar_app_stage}
rm -rf "$OUT"; mkdir -p "$OUT"
cp "$(dirname "$0")"/{app.py,app.yaml,requirements.txt} "$OUT"/
cp "$(dirname "$0")"/../agent/review_agent.py "$OUT"/
echo "$OUT"
