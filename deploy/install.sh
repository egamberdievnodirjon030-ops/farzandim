#!/usr/bin/env bash
# Lisan Academy bot — serverga bir buyruqda o'rnatish.
# Talab: toza Ubuntu 22.04/24.04 server (VPS), root huquqi, 80 va 443 portlar ochiq.
#
#   git clone <repo> /opt/lisan && cd /opt/lisan && sudo bash deploy/install.sh
#
# Skript: Docker'ni o'rnatadi, .env ni savollar bilan to'ldiradi, botni ishga tushiradi va tekshiradi.
# Qayta ishga tushirsangiz — mavjud .env saqlanadi, faqat yangilanadi.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"

say()  { printf '\n\033[1;34m▶ %s\033[0m\n' "$*"; }
ok()   { printf '\033[1;32m✔ %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m! %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m✖ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "root sifatida ishga tushiring: sudo bash deploy/install.sh"
[ -f "$ROOT/docker-compose.yml" ] || die "docker-compose.yml topilmadi — skriptni loyiha papkasidan ishga tushiring"

say "1/5 Docker"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null 2>&1 || die "docker compose plagini yo'q — https://docs.docker.com/compose/install/"
ok "Docker tayyor: $(docker --version)"

say "2/5 Sozlamalar (.env)"
if [ -f "$ROOT/.env" ]; then
  ok ".env mavjud — o'zgartirilmaydi (tahrirlash: nano $ROOT/.env)"
else
  ask() { local var="$1" prompt="$2" re="$3" val=""; while true; do read -rp "$prompt" val; [[ "$val" =~ $re ]] && break; warn "Noto'g'ri format, qayta kiriting."; done; printf -v "$var" '%s' "$val"; }
  echo "Kerakli ma'lumotlar (ISHGA_TUSHIRISH.md, 1–2-qadamlar):"
  ask BOT_TOKEN  "  Bot token (@BotFather dan, 123456:ABC...): " '^[0-9]{6,}:[A-Za-z0-9_-]{30,}$'
  ask OWNER_IDS  "  Axmadali Telegram ID (bir nechta bo'lsa vergul bilan): " '^[0-9]{5,}(,[0-9]{5,})*$'
  ask DEV_IDS    "  Nodir (dasturchi) Telegram ID: " '^[0-9]{5,}(,[0-9]{5,})*$'
  IP="$(curl -4 -fsS --max-time 5 https://api.ipify.org || hostname -I | awk '{print $1}')"
  read -rp "  Domen (masalan bot.lisan.uz; bo'sh qoldirsangiz: ${IP}.sslip.io): " DOMAIN
  DOMAIN="${DOMAIN:-${IP}.sslip.io}"
  PGPASS="$(openssl rand -hex 16)"
  TURNSECRET="$(openssl rand -hex 24)"
  umask 077
  cat > "$ROOT/.env" <<ENV
# ---- Asosiy (install.sh yaratdi $(date +%F))
BOT_TOKEN=${BOT_TOKEN}
OWNER_TG_IDS=${OWNER_IDS}
DEVELOPER_TG_IDS=${DEV_IDS}
DOMAIN=${DOMAIN}
POSTGRES_PASSWORD=${PGPASS}
COMPANY_TZ=Asia/Tashkent
# Video darslar uchun TURN (docker-compose dagi turn xizmati)
TURN_SECRET=${TURNSECRET}

# ---- Guruhlar (botni guruhga qo'shib, guruhda /id yozing)
WORK_GROUP_CHAT_ID=
ALERTS_CHAT_ID=
SUPPORT_CHAT_ID=

# ---- Ixtiyoriy integratsiyalar (bo'sh = o'chiq)
STRIPE_SECRET_KEY=
STRIPE_WEBHOOK_SECRET=
ZOOM_WEBHOOK_SECRET=
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-opus-5-5
HEALTHCHECK_URL=
ENV
  ok ".env yaratildi (faqat root o'qiy oladi)"
fi
DOMAIN="$(grep -E '^DOMAIN=' "$ROOT/.env" | cut -d= -f2-)"
[ -n "$DOMAIN" ] || die ".env da DOMAIN bo'sh"

say "3/5 Domen tekshiruvi"
IP="$(curl -4 -fsS --max-time 5 https://api.ipify.org || true)"
RESOLVED="$(getent ahostsv4 "$DOMAIN" | awk 'NR==1{print $1}' || true)"
if [ -n "$IP" ] && [ -n "$RESOLVED" ] && [ "$IP" != "$RESOLVED" ]; then
  warn "$DOMAIN → $RESOLVED, server IP esa $IP. DNS A-yozuvini $IP ga yo'naltiring, aks holda HTTPS ishlamaydi."
else
  ok "$DOMAIN → ${RESOLVED:-?}"
fi
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; ok "ufw: 80 va 443 ochildi"
  ufw allow 3478 >/dev/null; ufw allow 49160:65535/udp >/dev/null; ok "ufw: video (TURN) portlari ochildi"
fi

say "4/5 Ishga tushirish (birinchi marta 3–5 daqiqa)"
grep -q '^TURN_SECRET=.' "$ROOT/.env" || echo "TURN_SECRET=$(openssl rand -hex 24)" >> "$ROOT/.env"
mkdir -p "$ROOT/backups" "$ROOT/materials" "$ROOT/recordings" "$ROOT/archive"
chown 10001:10001 "$ROOT/backups" "$ROOT/materials" "$ROOT/recordings"
docker compose up -d --build
ok "Konteynerlar ishga tushdi"

say "5/5 Tekshiruv"
for _ in $(seq 1 40); do
  if curl -fsS --max-time 5 "https://${DOMAIN}/health" >/dev/null 2>&1; then ok "https://${DOMAIN}/health javob berdi"; break; fi
  sleep 5
done
docker compose exec -T bot python -m lisanbot.doctor || warn "Tekshiruvda ogohlantirish bor — yuqoridagi qatorlarni o'qing"

BOT_USER="$(docker compose exec -T bot python -c 'import asyncio,os;from aiogram import Bot
async def m():
    b=Bot(os.environ["BOT_TOKEN"]);u=(await b.get_me()).username;await b.session.close();print(u)
asyncio.run(m())' 2>/dev/null || true)"

cat <<DONE

$(printf '\033[1;32m')✔ Tayyor!$(printf '\033[0m')
  Bot:              https://t.me/${BOT_USER:-<bot>}  — Axmadali botga /start yozadi
  Kompyuter paneli: https://${DOMAIN}/panel/
  Telefon ilovasi:  bot ichida «Ilova» tugmasi yoki /app
  Loglar:           cd ${ROOT} && docker compose logs -f bot
  Yangilash:        sudo bash ${ROOT}/deploy/update.sh
DONE
