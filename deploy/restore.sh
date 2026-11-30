#!/usr/bin/env bash
# Backupdan tiklash:  sudo bash deploy/restore.sh backups/lisan_20261201_0300.sql.gz
# DIQQAT: hozirgi baza o'chiriladi va backupdagi holat yoziladi.
set -euo pipefail
cd "$(dirname "$0")/.."
FILE="${1:?backup fayl manzilini kiriting}"
[ -f "$FILE" ] || { echo "Fayl topilmadi: $FILE"; exit 1; }
read -rp "Hozirgi baza o'chirilib, $FILE dan tiklanadi. Davom etasizmi? (ha/yo'q): " yes
[ "$yes" = "ha" ] || exit 1
docker compose stop bot
docker compose exec -T db psql -U lisan -d postgres -c "DROP DATABASE IF EXISTS lisan;" -c "CREATE DATABASE lisan OWNER lisan;"
gunzip -c "$FILE" | docker compose exec -T db psql -U lisan -d lisan -q
docker compose start bot
echo "✔ Tiklandi"
