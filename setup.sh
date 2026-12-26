#!/usr/bin/env bash
# Prepares APEX AI on macOS or Linux. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"
ok='import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))'
venv=backend/.venv/bin/python
if ! "$venv" -c "$ok" 2>/dev/null; then
  for p in python3.14 python3.13 python3.12 python3; do
    if command -v "$p" >/dev/null && "$p" -c "$ok"; then python=$p; break; fi
  done
  [ -n "${python:-}" ] || { echo "APEX AI needs Python 3.12, 3.13 or 3.14: https://www.python.org/downloads/"; exit 1; }
  echo "Creating the Python environment..."
  "$python" -m venv --clear backend/.venv
fi
echo "Installing the free Python packages..."
"$venv" -m pip install --disable-pip-version-check --quiet -r backend/requirements.txt
if [ ! -f frontend/dist/index.html ]; then
  command -v npm >/dev/null || { echo "The interface is not built yet. Install Node.js 22 or newer: https://nodejs.org/"; exit 1; }
  (cd frontend && npm ci --no-audit --no-fund && npm run build)
fi
[ -f .env ] || cp .env.example .env
echo "APEX AI is ready. Start it with ./start.sh"
