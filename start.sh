#!/usr/bin/env bash
# Starts APEX AI and opens it in the browser. ./start.sh --lan also lets paired devices in the home network connect.
set -euo pipefail
cd "$(dirname "$0")"
[ -x backend/.venv/bin/python ] || ./setup.sh
cd backend
exec .venv/bin/python -m apex --open "$@"
