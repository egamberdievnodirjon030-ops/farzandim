#!/usr/bin/env bash
# Lisan Academy bot — kompyuterda ishga tushirish (macOS / Linux). Windows uchun: start.bat
set -euo pipefail
cd "$(dirname "$0")"
PY="$(command -v python3 || command -v python)"
if [ ! -f .env ]; then
  cp .env.example .env
  echo ".env yaratildi: BOT_TOKEN va OWNER_TG_IDS ni yozing, so'ng ./start.sh ni qayta ishga tushiring."
  exit 1
fi
[ -x .venv/bin/python ] || "$PY" -m venv .venv
if ! cmp -s requirements.txt .venv/requirements.installed; then
  .venv/bin/python -m pip install -q --upgrade pip
  .venv/bin/python -m pip install -q -r requirements.txt
  cp requirements.txt .venv/requirements.installed
fi
exec .venv/bin/python -m lisanbot
