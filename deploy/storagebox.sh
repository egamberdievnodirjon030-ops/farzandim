#!/usr/bin/env bash
# Hetzner Storage Box'ni serverga ulash — eski dars yozuvlari va kunlik backup nusxalari shu diskka ko'chadi.
#
#   sudo bash deploy/storagebox.sh
#
# Oldin: Hetzner'da Storage Box sotib oling (masalan BX21, 5 TB) va uning sozlamalarida «SMB» (Samba) ni yoqing.
# Skript login va parolni so'raydi, diskni /srv/lisan-archive/box ga ulaydi (server qayta yonganda ham ulanadi),
# .env ga ARCHIVE_PATH / ARCHIVE_DIR yozadi va botni qayta ishga tushiradi. Qayta ishga tushirish xavfsiz.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"
BASE=/srv/lisan-archive
MNT="$BASE/box"
CRED=/etc/lisan-storagebox.cred
MARKER=.lisan-archive

say()  { printf '\n\033[1;34m▶ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✔ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✖ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "root sifatida ishga tushiring: sudo bash deploy/storagebox.sh"
[ -f "$ROOT/.env" ] || die ".env topilmadi — avval deploy/install.sh ni ishga tushiring"

setenv() {  # .env dagi qiymatni yangilaydi yoki qo'shadi
  local key="$1" val="$2"
  if grep -q "^${key}=" "$ROOT/.env"; then sed -i "s|^${key}=.*|${key}=${val}|" "$ROOT/.env"
  else printf '%s=%s\n' "$key" "$val" >> "$ROOT/.env"; fi
}

say "1/4 Storage Box ma'lumotlari"
if mountpoint -q "$MNT" && [ -f "$MNT/$MARKER" ]; then
  ok "Storage Box allaqachon ulangan: $MNT"
else
  echo "Storage Box sahifasida: login (u123456 yoki u123456-sub1) va parol. «SMB» yoqilgan bo'lishi kerak."
  SB_USER=""
  while [[ ! "$SB_USER" =~ ^u[0-9]{3,}(-sub[0-9]+)?$ ]]; do
    read -rp "  Login: " SB_USER
    [[ "$SB_USER" =~ ^u[0-9]{3,}(-sub[0-9]+)?$ ]] || warn "Login u123456 ko'rinishida bo'ladi"
  done
  read -rsp "  Parol: " SB_PASS; echo
  [ -n "$SB_PASS" ] || die "Parol bo'sh"
  HOST="${SB_USER}.your-storagebox.de"
  SHARE="backup"; [[ "$SB_USER" == *-sub* ]] && SHARE="$SB_USER"  # sub-hisobning papkasi o'z nomi bilan

  say "2/4 Ulash"
  command -v mount.cifs >/dev/null 2>&1 || { apt-get update -qq && apt-get install -y -qq cifs-utils >/dev/null; }
  mkdir -p "$MNT"
  ( umask 077; printf 'username=%s\npassword=%s\n' "$SB_USER" "$SB_PASS" > "$CRED" )
  chmod 600 "$CRED"
  mountpoint -q "$MNT" && umount "$MNT" || true
  BASE_OPTS="credentials=$CRED,uid=10001,gid=10001,file_mode=0660,dir_mode=0770,iocharset=utf8,_netdev,nofail"
  OPTS=""
  for extra in ",vers=3.0,seal" ",vers=3.0" ""; do  # avval shifrlangan ulanish, bo'lmasa oddiy
    if mount -t cifs "//$HOST/$SHARE" "$MNT" -o "$BASE_OPTS$extra" 2>/dev/null; then OPTS="$BASE_OPTS$extra"; break; fi
  done
  [ -n "$OPTS" ] || die "Ulanmadi. Tekshiring: login/parol to'g'rimi, Storage Box sozlamasida SMB yoqilganmi, server va Storage Box bir hisobdami."
  # server qayta yonganda ham ulansin (eski qator o'rniga yangisi)
  sed -i "\\#[[:space:]]$MNT[[:space:]]#d" /etc/fstab
  printf '//%s/%s %s cifs %s 0 0\n' "$HOST" "$SHARE" "$MNT" "$OPTS" >> /etc/fstab
  ok "Ulandi: //$HOST/$SHARE → $MNT"
fi

say "3/4 Papkalar"
mkdir -p "$MNT/recordings" "$MNT/backups"
touch "$MNT/$MARKER"
[ -f "$MNT/$MARKER" ] || die "Storage Box'ga yozib bo'lmadi"
df -h "$MNT" | tail -1 | awk '{print "  Hajmi: "$2", bo'"'"'sh: "$4}'
setenv ARCHIVE_PATH "$BASE"
setenv ARCHIVE_DIR /app/archive/box
ok ".env: ARCHIVE_PATH=$BASE, ARCHIVE_DIR=/app/archive/box"

say "4/4 Botni qayta ishga tushirish"
docker compose up -d
sleep 5
docker compose exec -T bot python -m lisanbot.doctor | grep -E "Storage Box|Diskda" || warn "Tekshiruvni o'qing: docker compose exec bot python -m lisanbot.doctor"

cat <<DONE

$(printf '\033[1;32m')✔ Tayyor!$(printf '\033[0m')
  Yangi dars yozuvlari serverda turadi, 7 kundan keyin Storage Box'ga ko'chadi (RECORDINGS_LOCAL_DAYS).
  Kunlik backup nusxasi ham Storage Box'ga yoziladi (oxirgi 60 ta).
  Holatni panelda ko'ring: Sozlamalar → Tizim holati.
DONE
