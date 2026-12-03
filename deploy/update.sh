#!/usr/bin/env bash
# Yangi versiyani o'rnatish: kodni yangilaydi, backup oladi, qayta ishga tushiradi.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "▶ Backup (yangilashdan oldin)"
mkdir -p backups materials recordings archive
chown 10001:10001 materials recordings 2>/dev/null || true
# video darslar uchun TURN siri (eski o'rnatishlarda yo'q bo'lsa qo'shiladi)
grep -q '^TURN_SECRET=.' .env || echo "TURN_SECRET=$(openssl rand -hex 24)" >> .env
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 3478 >/dev/null
  ufw allow 49160:65535/udp >/dev/null
fi
docker compose exec -T db pg_dump -U lisan lisan | gzip > "backups/before_update_$(date +%Y%m%d_%H%M).sql.gz" || echo "! backup olinmadi"
echo "▶ Kod yangilanmoqda"
git pull --ff-only
echo "▶ Qayta ishga tushirish"
docker compose up -d --build
docker image prune -f >/dev/null
sleep 5
docker compose exec -T bot python -m lisanbot.doctor || true
echo "✔ Yangilandi"
