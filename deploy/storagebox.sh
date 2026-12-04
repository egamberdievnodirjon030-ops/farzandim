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
  echo "Storage Box sahifasida: login (u123456 yoki u123456-sub1) va parol. Storage Box sozlamasida «Samba» yoqilgan bo'lishi kerak."
  SB_USER=""
  while [[ ! "$SB_USER" =~ ^u[0-9]{3,}(-sub[0-9]+)?$ ]]; do
    read -rp "  Login: " SB_USER
    [[ "$SB_USER" =~ ^u[0-9]{3,}(-sub[0-9]+)?$ ]] || warn "Login u123456 ko'rinishida bo'ladi"
  done
  HOST="${SB_USER}.your-storagebox.de"
  SHARE="backup"; [[ "$SB_USER" == *-sub* ]] && SHARE="$SB_USER"  # sub-hisobning papkasi o'z nomi bilan

  say "2/4 Ulash"
  command -v mount.cifs >/dev/null 2>&1 || { apt-get update -qq && apt-get install -y -qq cifs-utils >/dev/null; }
  # a) manzil va port — Samba o'chiq bo'lsa shu yerda to'xtaydi
  getent hosts "$HOST" >/dev/null || die "$HOST topilmadi. Login to'g'rimi? (Hetzner Console → Storage Box → Overview → Username)"
  if ! timeout 8 bash -c "exec 3<>/dev/tcp/$HOST/445" 2>/dev/null; then
    die "Storage Box'ga ulanib bo'lmadi (Samba porti yopiq).
  Hetzner Console → Storage Box → sozlamalar (Settings / Access settings) → «Samba» ni yoqing va saqlang.
  Yoqilgan bo'lsa — 2-3 daqiqa kuting (sozlama kechroq qo'llanadi) va skriptni qayta ishga tushiring."
  fi
  ok "Storage Box topildi: $HOST"
  # b) CIFS moduli (ba'zi Ubuntu yadrolarida alohida paketda bo'ladi)
  if ! modprobe cifs 2>/dev/null; then
    apt-get install -y -qq "linux-modules-extra-$(uname -r)" >/dev/null 2>&1 || true
    modprobe cifs 2>/dev/null || die "Serverda CIFS moduli yo'q. Buyruq: apt-get install linux-modules-extra-$(uname -r) — so'ng skriptni qayta ishga tushiring."
  fi
  mkdir -p "$MNT"
  mountpoint -q "$MNT" && umount "$MNT" || true
  # c) parol va ulash: avval shifrlangan, bo'lmasa oddiy. _netdev/nofail faqat fstab uchun (pastda).
  #    Parol qabul qilinmasa — qayta so'raydi (yashirin yozuvda bitta belgi tushib qolishi oson).
  BASE_OPTS="credentials=$CRED,uid=10001,gid=10001,file_mode=0660,dir_mode=0770"
  OPTS=""
  for try in 1 2 3; do
    read -rsp "  Parol (ekranda ko'rinmaydi): " SB_PASS; echo
    [ -n "$SB_PASS" ] || { warn "Parol bo'sh"; continue; }
    ( umask 077; printf 'username=%s\npassword=%s\n' "$SB_USER" "$SB_PASS" > "$CRED" )
    chmod 600 "$CRED"
    ERRS=""
    for extra in ",vers=3.0,seal,iocharset=utf8" ",vers=3.0,iocharset=utf8" ",vers=3.0" ""; do
      if E=$(mount -t cifs "//$HOST/$SHARE" "$MNT" -o "$BASE_OPTS$extra" 2>&1); then OPTS="$BASE_OPTS$extra"; break; fi
      ERRS+="$E"$'\n'
    done
    [ -n "$OPTS" ] && break
    echo "  Xato:"
    printf '%s' "$ERRS" | grep -i "error" | sort -u | sed 's/^/    /' || true
    dmesg 2>/dev/null | grep -i cifs | tail -n 3 | sed 's/^/    /' || true
    case "$ERRS" in
      *"error(13)"*) warn "Storage Box parolni qabul qilmadi. Qayta yozing — nuqta, katta-kichik harflarga e'tibor bering ($try/3)." ;;
      *"error(2)"*) die "Storage Box'da «$SHARE» papkasi topilmadi. Asosiy login (u123456) bilan kiring, sub-hisob emas." ;;
      *"error(110)"*|*"error(112)"*|*"error(115)"*) die "Storage Box javob bermadi. «Samba» yoqilganini tekshiring va 2-3 daqiqadan keyin qayta urinib ko'ring." ;;
      *) die "Ulanmadi. Yuqoridagi «Xato» qatorlarini screenshot qilib yuboring." ;;
    esac
  done
  [ -n "$OPTS" ] || die "Parol 3 marta qabul qilinmadi.
  Hetzner Console → Storage Box → «Reset password» bilan yangi parol qo'ying (faqat harf va raqam), 1-2 daqiqa kuting
  va skriptni qayta ishga tushiring."
  # server qayta yonganda ham ulansin (eski qator o'rniga yangisi)
  sed -i "\\#[[:space:]]$MNT[[:space:]]#d" /etc/fstab
  printf '//%s/%s %s cifs %s,_netdev,nofail 0 0\n' "$HOST" "$SHARE" "$MNT" "$OPTS" >> /etc/fstab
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
  Yangi dars yozuvlari serverda turadi, 3 kundan keyin Storage Box'ga ko'chadi (RECORDINGS_LOCAL_DAYS).
  Kunlik backup nusxasi ham Storage Box'ga yoziladi (oxirgi 60 ta).
  Holatni panelda ko'ring: Sozlamalar → Tizim holati.
DONE
