#!/usr/bin/env bash
# Starts APEX AI with an empty data folder, collects public market data for the iPhone app, and stops it again.
#   scripts/collect.sh <folder with the last collection> <output folder>
set -euo pipefail
cd "$(dirname "$0")/.."
previous=$(realpath -m "$1") out=$(realpath -m "$2")
python=${PYTHON:-python3}
port=${PORT:-8795}
work=$(mktemp -d)
APEX_DATA_DIR="$work/app" APEX_PORT="$port" "$python" -c 'import os, runpy, sys; sys.path.insert(0, "backend"); runpy.run_module("apex", run_name="__main__")' >"$work/app.log" 2>&1 &
app=$!
trap 'kill "$app" 2>/dev/null || true; wait "$app" 2>/dev/null || true; rm -rf "$work"' EXIT
for _ in $(seq 60); do
  curl -fsS -o /dev/null "http://127.0.0.1:$port/api/status" 2>/dev/null && ready=1 && break
  sleep 1
done
if [ -z "${ready:-}" ]; then
  tail -40 "$work/app.log"
  exit 1
fi
sleep 20 # the app reads its first news feeds and tables
mkdir -p "$out"
# The report is part of the site, so it is visible which source did not answer. It holds nothing but that.
"$python" scripts/phone_data.py --url "http://127.0.0.1:$port" --previous "$previous" --out "$out" --work "$work/histories" \
  --history-hours "${HISTORY_HOURS:-20}" --minutes "${MINUTES:-20}" 2>&1 | tee "$work/report.txt"
{ date -u '+%Y-%m-%d %H:%M UTC'; cut -c1-400 "$work/report.txt"; } >"$out/report.txt"
