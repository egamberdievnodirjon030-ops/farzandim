#!/usr/bin/env bash
# Kompyuterda bir buyruq bilan ishga tushirish (Linux / macOS):  ./start.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -d .venv ]; then
  echo "→ Virtual muhit yaratilmoqda..."
  "$PY" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -q -r requirements.txt
if [ ! -f .env ]; then
  cp .env.example .env
  echo "→ .env yaratildi (namuna kurslar yoqilgan: SEED_DEMO=1)"
fi
exec python -m farzandim "$@"
