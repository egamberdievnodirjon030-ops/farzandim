# Ishga tushirish — bosqichma-bosqich

Natija: Telegram bot + bot ichidagi ilova (telefon) + kompyuter paneli (`https://<domen>/panel/`).
Hammasi bitta serverda, avtomatik HTTPS bilan. Taxminan **30 daqiqa**.

---

## 0. Nima kerak

| Narsa | Qayerdan | Narxi |
|---|---|---|
| Telegram bot token | @BotFather | bepul |
| Axmadali va Nodirning Telegram ID raqami | @userinfobot | bepul |
| Server (VPS), Ubuntu 24.04, 2 GB RAM | Hetzner (CX22), DigitalOcean, Contabo, AWS Lightsail | ~$5–7 / oy |
| Domen | ixtiyoriy — bo'lmasa `<server-ip>.sslip.io` ishlatiladi | 0 |

> Server AQSh yoki Yevropada bo'lsa yaxshi: Telegram, Stripe va Zoom bilan tezroq ishlaydi.

## 1. Bot yaratish

1. Telegram'da **@BotFather** → `/newbot` → nom: `Lisan Academy` → username: masalan `lisan_academy_bot`.
2. Berilgan **token**ni saqlang (`123456789:AA...`). Uni hech kimga ko'rsatmang.
3. Ixtiyoriy: `/setuserpic` (logo), `/setdescription` (botga kirishdagi matn).
4. Guruhlar uchun BotFather'da qo'shimcha sozlash shart emas: bot guruhda buyruqlarni va o'z xabarlariga berilgan
   javoblarni (Reply) ko'radi.

## 2. Telegram ID raqamlar

Axmadali va Nodir **@userinfobot** ga `/start` yozadi — `Id: 123456789` raqamini oladi.

## 3. Server olish

1. Hetzner Cloud (yoki boshqa) → **Create server** → **Ubuntu 24.04**, eng arzon 2 GB variant.
2. Server IP manzilini oling (masalan `65.21.10.20`).
3. Domeningiz bo'lsa: DNS'da **A-yozuv** `bot.lisan.uz → 65.21.10.20`. Bo'lmasa bu qadamni o'tkazing.
4. Kompyuterdan serverga kiring:
   ```bash
   ssh root@65.21.10.20
   ```

## 4. O'rnatish (bitta buyruq)

Serverda:

```bash
git clone -b ccr-59185881-gmsfl5 https://github.com/egamberdievnodirjon030-ops/farzandim.git /opt/lisan
cd /opt/lisan
sudo bash deploy/install.sh
```

> Repo **private** bo'lsa, `git clone` login so'raydi: Username — GitHub login, Password — GitHub
> **Personal access token** (github.com → Settings → Developer settings → Tokens, `repo` ruxsati bilan).

Skript so'raydi:
- **Bot token** (1-qadam)
- **Axmadali ID** (2-qadam)
- **Nodir ID** (2-qadam)
- **Domen** — bo'sh qoldirsangiz `65.21.10.20.sslip.io` bo'ladi

So'ng o'zi: Docker'ni o'rnatadi, PostgreSQL + bot + HTTPS'ni ishga tushiradi, tekshiruv qiladi va manzillarni chiqaradi:

```
✔ Tayyor!
  Bot:              https://t.me/lisan_academy_bot
  Kompyuter paneli: https://65.21.10.20.sslip.io/panel/
```

## 5. Birinchi kirish

1. **Axmadali** botga `/start` yozadi → avtomatik **egasi** bo'ladi.
2. Xodimlarni qo'shish: botda `/invite` → rol → FIO → smena (`16:00-23:00`, `04:00-10:00`) → chiqqan
   **shaxsiy havolani** xodimga yuboring. U bosib botga kiradi.
   Tartib: Umida (moliya) → Nozima (administrator) → Durdona, Zulfiniso (sotuv) → o'qituvchilar.
3. O'qituvchilarga Zoom: `/zoom <id> https://zoom.us/j/123... 123...` (`/staff` ID larni ko'rsatadi).
4. To'lov rekvizitlari (o'quvchiga ko'rinadi):
   ```
   /set zelle_details Zelle: +1 917 000 0000 (Lisan LLC)
   /set uzs_details Karta: 8600 0000 0000 0000 (Axmadali X.)
   ```
5. Sinov darsi shabloni: `/set trial_template_steps ["1. Salomlashish", "2. Maqsad", ...]`
6. Guruhlar (ixtiyoriy): botni ish guruhiga qo'shing → guruhda `/id` → raqamni serverda `.env` ga yozing:
   ```bash
   nano /opt/lisan/.env          # WORK_GROUP_CHAT_ID=-100...
   cd /opt/lisan && docker compose up -d
   ```

## 6. Ilova va panel

- **Telefonda:** bot chatining pastida **«Ilova»** tugmasi (yoki `/app`). Har kim o'z roliga mos ekranni ko'radi.
- **Kompyuterda:** brauzerda `https://<domen>/panel/` → telefonda QR kodni skanerlang → botda **«✅ Kirish»**.
  Telegram Desktop'dan: botga `/panel` yozing → **«💻 Panelga kirish»** tugmasi.
  Sessiya 7 kun saqlanadi; chiqish — panel chap pastidagi tugma.

## 7. Kundalik ishlar

| Nima | Buyruq (serverda, `/opt/lisan` ichida) |
|---|---|
| Holatni tekshirish | `docker compose exec bot python -m lisanbot.doctor` |
| Loglar | `docker compose logs -f bot` |
| Yangilash | `sudo bash deploy/update.sh` (oldin backup oladi) |
| Qayta ishga tushirish | `docker compose restart bot` |
| Backup | har kuni 03:00 — `backups/` papkasida va Nodirga Telegram'da |
| Backupdan tiklash | `sudo bash deploy/restore.sh backups/lisan_YYYYMMDD_HHMM.sql.gz` |
| To'xtatish | `docker compose down` (ma'lumot o'chmaydi) |

## 8. Ixtiyoriy integratsiyalar

`.env` ga qo'shib, `docker compose up -d` qiling:

- **Stripe (karta):** `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`. Stripe Dashboard → Webhooks →
  `https://<domen>/webhooks/stripe`, hodisalar: `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
  `checkout.session.async_payment_failed`, `checkout.session.expired`, `charge.dispute.created`.
- **Zoom:** Marketplace → Webhook ilova → Secret Token → `ZOOM_WEBHOOK_SECRET`; URL `https://<domen>/webhooks/zoom`;
  hodisalar `meeting.participant_joined`, `recording.completed`, `recording.transcript_completed`.
- **Claude (sinov darsi tahlili):** `ANTHROPIC_API_KEY`.
- **Monitoring:** healthchecks.io'da check yarating → `HEALTHCHECK_URL`. Bot to'xtasa Nodirga SMS/email keladi.

## 9. Muammolar

| Belgi | Sabab va yechim |
|---|---|
| `doctor`: «Telegram'ga ulanib bo'lmadi» | Token xato — `.env` dagi `BOT_TOKEN` ni tekshiring |
| Panel ochilmaydi / HTTPS xatosi | DNS A-yozuv server IP ga qaramagan yoki 80/443 yopiq. `docker compose logs caddy` |
| «Ilova» tugmasi yo'q | `DOMAIN` bo'sh yoki https ishlamayapti — `doctor` ni ishga tushiring |
| Xodim «Ro'yxatdan o'tmagansiz» deydi | Havola eskirgan (14 kun) — `/reinvite <id>` |
| Kunlik hisobot kelmayapti | `WORK_GROUP_CHAT_ID` noto'g'ri yoki bot guruhda emas |
| Bot javob bermaydi | `docker compose ps` → `docker compose logs --tail 100 bot` → xatoni Nodirga yuboring |

## Server o'rniga o'z kompyuteringizda sinab ko'rish

Docker Desktop o'rnating, keyin:

```bash
cp .env.example .env     # BOT_TOKEN, OWNER_TG_IDS, POSTGRES_PASSWORD ni to'ldiring
cloudflared tunnel --url http://localhost:8080   # vaqtinchalik https manzil beradi
# chiqqan xxxx.trycloudflare.com ni .env dagi DOMAIN ga yozing, so'ng:
docker compose -f docker-compose.yml -f deploy/docker-compose.local.yml up -d --build db bot
```

Telegram'siz faqat dizaynni ko'rish: `python scripts/webapp_preview.py` (demo ma'lumot bilan).
