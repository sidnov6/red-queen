#!/usr/bin/env bash
# Start the RED QUEEN engine (API) and the dashboard together.
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "▶ starting API on :8000 …"
( cd "$ROOT/backend" && "$ROOT/.venv/bin/python" scripts/run.py serve --port 8000 ) &
API_PID=$!

cleanup() { echo; echo "stopping…"; kill "$API_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

echo "▶ starting dashboard on :3000 …"
( cd "$ROOT/frontend" && npm run dev )
