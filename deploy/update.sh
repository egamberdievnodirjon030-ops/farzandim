#!/usr/bin/env bash
# Yangi versiyani o'rnatish: kodni yangilaydi, backup oladi, qayta ishga tushiradi.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "▶ Backup (yangilashdan oldin)"
mkdir -p backups materials && chown 10001:10001 materials 2>/dev/null || true
docker compose exec -T db pg_dump -U lisan lisan | gzip > "backups/before_update_$(date +%Y%m%d_%H%M).sql.gz" || echo "! backup olinmadi"
echo "▶ Kod yangilanmoqda"
git pull --ff-only
echo "▶ Qayta ishga tushirish"
docker compose up -d --build
docker image prune -f >/dev/null
sleep 5
docker compose exec -T bot python -m lisanbot.doctor || true
echo "✔ Yangilandi"
