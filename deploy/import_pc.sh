#!/usr/bin/env bash
# Kompyuterda ishlagan botning ma'lumotlarini serverga ko'chirish (xodimlar, o'quvchilar, to'lovlar, materiallar...).
#
#   sudo bash deploy/import_pc.sh /root/kochirish.zip      (yoki zip ochilgan papka)
#
# Zip ichida: lisan.db (yonida bo'lsa lisan.db-wal va lisan.db-shm ham), materials va recordings papkalari.
# DIQQAT: serverdagi hozirgi ma'lumotlar o'rniga kompyuterdagisi yoziladi (oldin backup olinadi).
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"
say()  { printf '\n\033[1;34m▶ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✔ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✖ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "root sifatida ishga tushiring: sudo bash deploy/import_pc.sh <zip>"
SRC="${1:-}"
[ -n "$SRC" ] && [ -e "$SRC" ] || die "Zip fayl yoki papka topilmadi: ${SRC:-(berilmagan)}"
docker compose ps --status running --services 2>/dev/null | grep -qx db || die "Baza ishlamayapti — avval: sudo bash deploy/install.sh"

say "1/5 Fayllarni ochish"
WORK="$ROOT/import"
rm -rf "$WORK"; mkdir -p "$WORK"
if [ -f "$SRC" ]; then
  python3 -m zipfile -e "$SRC" "$WORK" || die "Zip ochilmadi: $SRC"
else
  cp -a "$SRC/." "$WORK/"
fi
DB="$(find "$WORK" -type f -name lisan.db | head -1)"
[ -n "$DB" ] || die "Ichida lisan.db yo'q. Kompyuterdagi bot papkasidan lisan.db ni ham qo'shing."
DIR="$(dirname "$DB")"
[ -f "$DB-wal" ] && ok "lisan.db-wal ham bor — oxirgi yozuvlar qo'shiladi"
for d in materials recordings; do
  if [ -d "$DIR/$d" ]; then ok "$d: $(find "$DIR/$d" -type f | wc -l) ta fayl"; else warn "$d papkasi yo'q — o'tkazib yuboriladi"; fi
done
chown -R 10001:10001 "$WORK"

read -rp "Serverdagi hozirgi ma'lumotlar o'rniga kompyuterdagisi yoziladi. Davom etasizmi? (ha/yo'q): " yes
[ "$yes" = "ha" ] || die "Bekor qilindi"

say "2/5 Serverdagi bazaning backupi"
mkdir -p backups
docker compose exec -T db pg_dump -U lisan lisan | gzip > "backups/before_import_$(date +%Y%m%d_%H%M).sql.gz" \
  && ok "backups/ papkasiga saqlandi" || warn "backup olinmadi"

say "3/5 Bazani ko'chirish"
docker compose stop bot >/dev/null
REL="${DB#"$WORK"/}"
if ! docker compose run --rm -T -v "$WORK:/app/import" bot python -m lisanbot.transfer "/app/import/$REL" --yes; then
  docker compose start bot >/dev/null
  die "Ko'chirilmadi — serverdagi baza o'zgarmadi. Yuqoridagi xatoni Nodirga yuboring."
fi

say "4/5 Materiallar va video yozuvlar"
for d in materials recordings; do
  [ -d "$DIR/$d" ] && cp -a "$DIR/$d/." "$ROOT/$d/"
done
mkdir -p materials recordings
chown -R 10001:10001 materials recordings
ok "Fayllar joyiga qo'yildi"

say "5/5 Botni ishga tushirish"
docker compose start bot >/dev/null
rm -rf "$WORK"
sleep 5
docker compose exec -T bot python -m lisanbot.doctor | grep -E "Baza|Telegram:" || true

cat <<DONE

$(printf '\033[1;32m')✔ Ko'chirish tugadi!$(printf '\033[0m')
  Telegram'da botga /start yozing — xodimlar va o'quvchilar avvalgidek ishlaydi.
  Kompyuterdagi botni boshqa ishga tushirmang (bitta token — bitta bot).
DONE
