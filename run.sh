#!/usr/bin/env bash
# One command to run Keli.
#   ./run.sh          live, needs SARVAM_API_KEY in .env
#   ./run.sh demo     offline demo, sample lesson and placeholder audio, no key needed
set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:-live}"
PY=python3
if [ ! -d .venv ]; then
  echo "creating .venv"
  $PY -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

if [ -f .env ]; then
  set -a; . ./.env; set +a
fi

if [ "$MODE" = "demo" ]; then
  export KELI_MOCK=1
  echo "Keli demo mode (no key, sample lesson, silent placeholder audio) -> http://127.0.0.1:8000"
elif [ -z "${SARVAM_API_KEY:-}" ]; then
  echo "No SARVAM_API_KEY. Put your Indus key in .env, or run: ./run.sh demo"
  exit 1
else
  echo "Keli live -> http://127.0.0.1:8000"
fi

exec python -m uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}"
