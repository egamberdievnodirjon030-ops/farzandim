# Lisan Academy bot tizimi (v1.2)

> **Kompyuterda (Windows):** `start.bat` ni ikki marta bosing → `.env` ga `BOT_TOKEN` va `OWNER_TG_IDS` ni yozing → qayta bosing.
> Telefon ilovasi uchun https tunnel (Cloudflare) bot ishga tushganda o'zi ochiladi.
> **Serverda:** `sudo bash deploy/install.sh`. Batafsil: [ISHGA_TUSHIRISH.md](ISHGA_TUSHIRISH.md).
> Natija: Telegram bot + bot ichidagi ilova (telefon) + kompyuter paneli `https://<domen>/panel/`.

O'quvchi, o'qituvchi, administrator, sotuv menejerlari, Umida va Axmadali uchun bitta Telegram bot:
lid → sinov darsi → to'lov → jadval → darslar → coin kassa → oylik → kunlik hisobot.

v1.1 hujjatdagi qarorlar asosida qurilgan. Hujjatdagi kamchiliklar va ularning yechimlari —
[REVIEW.md](REVIEW.md). Har bir biznes qoidasi `/settings` da o'zgartiriladigan siyosat
(`lisanbot/domain/policy.py`); `# SPEC` — hujjatdagi qaror, `# FIX` — tuzatilgan joy.

## Nimalar ishlaydi

| Bo'lim | Botda |
|---|---|
| Profillar, huquqlar | Rollar: owner, finance, sales, admin, teacher, student, developer, marketing (targetolog). Rahbar istalgan xodimga rolidan tashqari ruxsatlarni bittalab beradi (111 ta, `services/perms.py`). Bir martalik taklif havolalari. O'qituvchi o'quvchi telefoni/Telegramini ko'rmaydi |
| Dars jarayoni | «Dars boshlandi / Tugadi / O'quvchi kelmadi», kechikish jarimasi, o'qituvchi kelmasa — o'quvchida tugma, no-show siyosati, ko'chirish (6 soat / 3 marta, o'qituvchi 12 soat), to'qnashuv nazorati |
| To'lov | Paket modeli (to'langan darslar balansi), chegirmalar (1-to'lov 10% / sodiqlik / prepay, qo'shilmaydi), Stripe havolasi + webhook, Zelle va so'm (CBU kursi) chek orqali, bo'lib to'lash, eslatmalar 3 va 1 kun, 3 kun grace, 4-kuni to'xtatish |
| Freeze | 30 kungacha, yiliga 3 marta, to'lov sanasi avtomatik suriladi |
| Coin kassa | Har amalda «+4 coin», tasdiqlangan / kutilmoqda, oylik maqsad va progress |
| Oylik | Oy yopilishi, administrator KPI (ball), retention bonusi, Umida tasdiqlaydi va «to'landi» deb belgilaydi |
| Kunlik reja | 16:00 da bot reja tuzadi, vazifalar SLA bilan (smena vaqtida yuradi), «Bajarildi» + izoh, 09:00 da ish guruhiga hisobot, muddat o'tsa mas'ul + Umida |
| Feedback, xavf | 3-dars va har 8 darsda, qizil/sariq xabar, xavf darajasi avtomatik |
| Yozishma | O'quvchi ↔ o'qituvchi faqat bot orqali, kontakt (telefon, @username, havola) yashiriladi va qizil xabar; «pulni qaytaring» — qizil xabar |
| Yordam | Murojaat bot ichida, administrator Reply qiladi, SLA soati birinchi javobda to'xtaydi |
| Sinov AI | Zoom transkripti → gapirish ulushi + Claude tahlili (kontakt, 8 bosqich, narx/chegirma) → administratorga |
| Suhbat AI | Menejerning telefon suhbati o'z serverimizda (kalitsiz) matnga aylanadi, menejer ovozidan taniladi va 8 mezon bo'yicha baholanadi: ball, muloqot balansi, e'tirozlar, tavsiya. Rahbarning o'z baholaridan o'rganadi. Botda suhbatdan keyin va ism bilan so'ralganda, panelda «Qo'ng'iroqlar» |
| Ovozli yordamchi | Xodim ko'tarmagan qo'ng'iroqqa o'zbekcha javob beradi (ElevenLabs): kurs va narxni aytadi, lid ochadi, suhbat matnini yozadi, qayta qo'ng'iroq vazifasini qo'yadi |
| Moliya | Cho'ntaklar (marketing 20%, tizim 5%, o'qituvchi, Stripe komissiyasi), taxminiy foyda — faqat Axmadali va Umida |
| CRM | O'zimizning voronka (amoCRM'siz): kanban, lid kartasi (maydonlar, chat, vazifa, izoh, qo'ng'iroqlar), Chatlar, kontaktlar, CRM vazifalari, sotuv hisoboti, CRM sozlamalari (bosqich, maydon, manbalar). Lidlar o'zi keladi: bot va reklama havolalari, Google jadval, platforma, Telegram biznes akkaunt, Instagram/Messenger va Meta lid formalari, sayt formasi (Tilda/Make), IP telefoniya (RingCentral) qo'ng'iroqlari, ilovadagi kurs so'rovlari — hammasi avval «Saralanmagan»ga. Menyu: Ta'lim → Jamoa → CRM → Moliya → Tizim |
| Ta'lim (kurslar) | Exode o'rniga, platformaning o'zida: kurs → modul → dars (sudrab tashlash, nusxa), 13 xil blok (matn, rasm, video, audio, fayl, o'qituvchi xabari, tezkor savol, chek-list, so'rovnoma, tugma, embed…), amaliyot — 9 xil topshiriq (ovozli ham), O'rganish / Test / Imtihon rejimlari, o'tish bali, urinish, vaqt, muddat, variantlar, matndan import, savollar bazasi. **Exode'dan ko'chirish** — kurslar, darslar, bloklar, mashqlar va fayllar xuddi o'shanday (ISHGA_TUSHIRISH.md, 5n). Tekshirish markazi (24 soatdan oshgani qizil, kurator faqat o'z o'quvchilarini ko'radi), statistika (qayerda to'xtashadi, eng qiyin savollar), yulduz, streak, reyting, sertifikat, kutubxona, guruh va Telegram chat |
| Ishonchlilik | Bazaga asoslangan xabar navbati (restartda yo'qolmaydi, takrorlanmaydi), kunlik backup Nodirga, `/health` + tashqi heartbeat, audit log |

## Telegram Mini App (bot ichidagi ilova)

Bot ichida to'liq ilova: chat pastidagi «Ilova» tugmasi yoki `/app`. Har kim o'z roliga mos ekranni ko'radi.
Xodimlar **«Bosh sahifa»** dan boshlaydi: asosiy ko'rsatkichlar (o'tgan oyning shu kunlari bilan solishtirish va
12 haftalik trend), «Diqqat talab qiladi» ro'yxati, tushum / darslar / lidlar grafiklari, bugungi darslar va vazifalar.
Rahbarda esa faqat 5 ta ko'rsatkich: Sotuv, Marketing, KPI, Moliya, Ta'lim (reja, fakt, prognoz; `ISHGA_TUSHIRISH.md` 5v).
Pul ko'rsatkichlari — faqat rahbar va moliyaga, sotuvchi — faqat o'z lidlarini ko'radi.

| Rol | Ekranlar |
|---|---|
| O'quvchi | Keyingi dars (sanoq, «Darsga kirish»), qolgan darslar, keyingi to'lov, Before/After progress · Jadval · Ta'lim (kurslar, mashqlar, materiallar) · To'lov (paket tanlash, chegirma sanog'i, Stripe/Zelle/so'm) · Profil (til, qoidalar) · ko'chirish, freeze, yordam, o'qituvchiga yozish, darsni baholash |
| O'qituvchi | Bugungi darslar (Boshlandi / Tugadi / Kelmadi, jonli taymer) · O'quvchilar · Amaliyot tekshiruvi (kurs topshiriqlari) · Kassa (coin, oylik maqsad) · Vazifalar |
| Administrator | Bosh sahifa (bugungi darslar, davomat, tekshiruv) · Vazifalar (SLA taymeri, jadval tuzish, yangi vaqt belgilash) · Yozuvsiz darslarni tekshirish · O'quvchilar (xavf, qarz, qidiruv) |
| Sotuv | Lidlar (yangi lid, sinov belgilash, to'lovga o'tkazish, havola ulashish, chegirma sanog'i) · To'lovlarni tasdiqlash · Kassa |
| Umida / Axmadali | Moliya (tushum, cho'ntaklar, retention, xavf) · Oyliklar (hisoblash, tasdiqlash, to'landi) · To'lovlar va Axmadali tekshiruvi |
| Targetolog | Marketing statistikasi (lidlar dinamikasi, manba/kampaniya kesimi, voronka, menejerlar) · Reklama kabineti (Meta Ads Manager'dan balans, kunlik xarajat, kampaniya → to'plam → reklama, Meta lidlari va bizga kelgan lidlar, CPL, CAC) · Xarajat va ROI · Lid manbalari (reklama → bot havolalari, botdagi anketa, Google Sheets jadvallari). O'quvchi kontaktlari va moliyasiz |

- Har so'rov Telegram `initData` imzosi bilan tekshiriladi (bot tokeni bilan HMAC, 24 soat). Huquqlar bot bilan bir xil.
- Kun/tun rejimi yuqori o'ng burchakdagi tugmada, bosilmaguncha Telegram mavzusidan olinadi; haptic, BackButton, tasdiqlash oynalari — Telegram'ning o'zidan.
- Telegram Mini App'ni faqat **https** bilan ochadi. Serverda — Caddy; kompyuterda — bot o'zi Cloudflare tunnelini ochadi
  (`TUNNEL=auto`, `lisanbot/tunnel.py`). Menyu tugmasi o'zi o'rnatiladi; BotFather'da qo'shimcha sozlash shart emas.
- Telegram'siz ko'rish (demo ma'lumot bilan): `python scripts/webapp_preview.py` → har bir rol uchun havola chiqadi.

## O'rnatish

Batafsil: [ISHGA_TUSHIRISH.md](ISHGA_TUSHIRISH.md). Qisqasi:

```bash
git clone -b ccr-59185881-gmsfl5 <repo> /opt/lisan && cd /opt/lisan
sudo bash deploy/install.sh          # Docker + PostgreSQL + bot + avtomatik HTTPS (Caddy)
docker compose exec bot python -m lisanbot.doctor   # tekshiruv
```

Stack: `docker-compose.yml` (PostgreSQL 16, bot, Caddy). Yangilash — `deploy/update.sh`, tiklash — `deploy/restore.sh`.

## Kompyuter paneli

`https://<domen>/panel/` — xuddi shu ilova, keng ekran uchun: chap menyu (guruhlari yig'iladi, ixcham ikonlar rejimi),
tezkor qidiruv `Ctrl + K` (bo'lim yoki o'quvchi), qorong'i/yorug' mavzu, jadvallar (o'quvchilar, to'lovlar, oyliklar),
lidlar ustunlarda (Lid → Sinov → Sinov o'tdi), formalar oyna ko'rinishida. Kirish parolsiz:
QR kodni telefonda skanerlab botda «✅ Kirish» bosiladi, yoki botda `/panel` — bir martalik havola.
Sessiya 7 kun, cookie HttpOnly; chiqishda serverda bekor qilinadi; Telegram akkaunt almashsa (`/reinvite`) eski sessiya ishlamaydi.

## Rollar bo'yicha qisqa qo'llanma

- **Sotuv:** «➕ Yangi lid» → havolani o'quvchiga yuboring → `/trial ID` → sinovdan keyin bot darhol xabar
  beradi → `/pay ID` (haftasiga necha kun) → o'quvchi botda to'laydi → chekni tasdiqlaysiz → +5 coin.
- **O'quvchi:** Jadval, To'lov, Ko'chirish, Natijam, O'qituvchiga yozish, Yordam, Freeze, Til.
- **O'qituvchi:** «📅 Bugungi darslar» → Boshlandi / Tugadi / O'quvchi kelmadi / Ko'chirish / ✉️. «💰 Kassam».
- **Administrator:** «📋 Vazifalar», `/schedule`, `/move`, `/verify`, `/debtors`, `/risk`, `/lesson`, `/close`, `/fx`.
- **Targetolog:** «📈 Marketing» yoki `/marketing` — kecha va 7 kun qisqacha (har kuni 9:00 da o'zi keladi).
  To'liq statistika, xarajat va lid jadvallari — ilovada.
- **Umida:** `/finance`, `/payroll`, `/payroll_close`, `/assign` (o'qituvchini almashtirish), `/result`.
- **Axmadali:** `/settings`, `/set`, `/price`, `/discount`, `/installment`, `/target`, `/invite`, `/staff`,
  har bir to'lov xabarida «✅ Tekshirildi / ⚠️ Muammo».

## Integratsiyalar

**CRM lid manbalari.** Telegram biznes akkaunt — Telegram → Business → Chat-botlar (Premium kerak).
Instagram Direct (`services/instagram.py`, Facebook sahifasisiz): `INSTAGRAM_TOKEN`, `INSTAGRAM_APP_SECRET` — obuna, token
uzaytirish va webhook yetkazmagan xabarlar avtomatik; `/privacy` — Meta ilovasi uchun ochiq sahifa.
Messenger va lid formalari: `META_APP_SECRET`, `META_PAGE_TOKEN`, webhook
`https://<PUBLIC_BASE_URL>/webhooks/meta`. Sayt formasi / Tilda / Make: `https://<PUBLIC_BASE_URL>/webhooks/crm/form/<kalit>`
(kalit — CRM sozlamalari → Lid manbalari). Qadamlar: ISHGA_TUSHIRISH.md → 5m.

**Stripe.** `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`. Webhook: `https://<PUBLIC_BASE_URL>/webhooks/stripe`,
hodisalar: `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
`checkout.session.async_payment_failed`, `checkout.session.expired`, `charge.dispute.created`.

**Zoom.** Marketplace'da Webhook (yoki Server-to-Server OAuth) ilova, Secret Token → `ZOOM_WEBHOOK_SECRET`.
URL: `https://<PUBLIC_BASE_URL>/webhooks/zoom`. Hodisalar: `meeting.participant_joined`,
`recording.completed`, `recording.transcript_completed`. Hisob sozlamalari: Cloud recording, Audio transcript,
«Include download token in webhook». Yozuv kelsa dars avtomatik tasdiqlanadi va o'qituvchi coini
«kutilmoqda» dan «tasdiqlangan» ga o'tadi; kelmasa — `/verify` da administrator tasdiqlaydi.

**Claude (sinov tahlili).** `ANTHROPIC_API_KEY`. Model: `claude-opus-5-5` (`ANTHROPIC_MODEL` bilan o'zgartiriladi).

**Suhbat tahlili (qo'ng'iroqlar).** Kalit kerak emas: `speech/` xizmati (docker compose ichida, `SPEECH_URL`) ochiq o'zbekcha nutq modeli bilan ishlaydi. Ixtiyoriy ikkinchi usul — `ELEVENLABS_API_KEY` va `ANTHROPIC_API_KEY` (pullik) — ISHGA_TUSHIRISH.md 5t.

**Ovozli yordamchi (telefon).** `ELEVENLABS_API_KEY`. Panel → Sozlamalar → «Yordamchini yaratish»; suhbatlar har 30 soniyada o'zi olinadi, webhook kerak emas — ISHGA_TUSHIRISH.md 5u.

**RingCentral (IP telefoniya).** `RINGCENTRAL_CLIENT_ID`, `RINGCENTRAL_CLIENT_SECRET`, `RINGCENTRAL_JWT` (qo'ng'iroqlar jurnali va yozuvlar, har daqiqada), `RINGCENTRAL_WIDGET_CLIENT_ID` (panel va botdagi ilovadagi telefon oynasi) — ISHGA_TUSHIRISH.md 5k.

**Quo (IP telefoniya).** `QUO_API_KEY`, `QUO_WEBHOOK_SECRET`. Webhook: `https://<PUBLIC_BASE_URL>/webhooks/quo`,
hodisalar: `call.completed`, `call.recording.completed`, `call.summary.completed`, `call.transcript.completed`.
Qo'ng'iroq raqam bo'yicha lidga bog'lanadi, birinchi chiquvchi qo'ng'iroq «birinchi aloqa» hisoblanadi, javobsiz
kiruvchiga menejerga vazifa chiqadi. Imzo ikkala formatda tekshiriladi (`openphone-signature` va standard-webhooks).

**Instagram reklamasi → Telegram bot.** Panel → Lid manbalari → «Reklama havolasi»: `/go/<kod>` havolasi Meta
reklamasining Website URL'iga, `utm_source={{site_source_name}}&utm_campaign={{campaign.name}}&utm_term={{adset.name}}&utm_content={{ad.name}}`
— URL parameters'ga qo'yiladi. Bosish (`bot_visits`) → `t.me/<bot>?start=g_<token>` → «Raqamni yuborish» → botdagi
anketa (savollar panelda tahrirlanadi) → lid: manba Instagram/Facebook, kampaniya, to'plam, reklama, forma «Telegram bot».
Marketing'da «Reklama → Telegram bot» voronkasi. Batafsil: ISHGA_TUSHIRISH.md, 5l.

**Lidlar jadvali (Instagram anketalari).** Panel → Lid manbalari → «Jadval ulash»: Google Sheets havolasi (ochiq,
«ko'ruvchi»). Har 5 daqiqada o'qiladi (`lead_feeds`, `lead_rows`), ustunlar avtomatik taniladi, takrorlar raqam
bo'yicha chiqariladi. Marketing bo'limi: lidlar dinamikasi, manba/kampaniya kesimi, voronka, menejerlar tezligi.

**Reklama kabineti (Meta Ads).** `META_ADS_TOKEN` (System user tokeni, `ads_read`) va `META_AD_ACCOUNT_IDS`
(`act_...`, vergul bilan). Har soatda Marketing API'dan: hisob (`amount_spent`, `balance`, `spend_cap`,
`funding_source_details` — oldindan to'langan qoldiq), kampaniya/to'plam byudjetlari va `insights`
(`level=ad`, `time_increment=1`, `breakdowns=publisher_platform`; birinchi marta 90 kun, keyin oxirgi 7 kun) →
`meta_ad_accounts`, `meta_ad_days`, `meta_balance_log`. Lid = `lead` harakati (forma + sayt, ikki marta sanalmaydi),
yozishma = `onsite_conversion.messaging_conversation_started_7d`. Oylik xarajat `ad_spend` ga avtomatik
(`auto_key`, Instagram / Facebook) — «Xarajat va ROI» va Marketing hisobotidagi CPL shundan. Batafsil: ISHGA_TUSHIRISH.md, 5o.

**Monitoring.** healthchecks.io da check yarating → `HEALTHCHECK_URL`. Bot har 10 daqiqada ping yuboradi;
ping kelmay qolsa (bot to'xtagan) servis Nodirga SMS/email yuboradi. `GET /health` — Docker healthcheck.

**Backup.** Har kuni 03:00 (Toshkent) — `BACKUP_DIR` ga va Nodirga Telegram orqali (45 MB gacha).

## Testlar

```bash
pip install -r requirements-dev.txt
pytest -q
```
`tests/test_domain.py` — biznes qoidalari, `tests/test_flows.py` — servislar oqimi,
`tests/test_bot_e2e.py` — soxta Telegram API orqali to'liq oqim (lid → sinov → to'lov → jadval → yordam → kontakt),
`tests/test_webapp.py` — Mini App: initData imzosi, har bir rol API'si va ruxsatlar.
PostgreSQL'da: `TEST_DATABASE_URL=postgresql+asyncpg://user@host/db pytest -q`.

## Tuzilma

```
lisanbot/
  domain/      sof biznes qoidalari (narx, chegirma, no-show, freeze, xavf, KPI, vaqt zonalari)
  services/    bazaga yozadigan logika (darslar, to'lovlar, coinlar, vazifalar, hisobotlar, integratsiyalar;
               crm.py — voronka, crm_inbox.py — CRM lid manbalari;
               lms.py, lms_grading.py, lms_stats.py — Ta'lim: kurslar, amaliyot, tekshiruv, statistika;
               dashboard.py — «Bosh sahifa»: rollar bo'yicha ko'rsatkichlar, trendlar, diqqat talab qiladigan ishlar;
               exec_dash.py, exec_finance.py — rahbarning 5 ta ko'rsatkichi; formulalar domain/kpi.py va domain/finance.py da)
  bot/         Telegram handlerlar (rollar bo'yicha), klaviaturalar, middleware
  scheduler.py fon ishlari (eslatmalar, nazorat, kunlik reja/hisobot, backup)
  web.py       Stripe/Zoom/Quo/Meta/sayt formasi webhooklari, /health
  webapp/      Mini App va kompyuter paneli: api.py (REST), lms_api.py (Ta'lim), auth.py (initData), panel_auth.py (QR / sessiya),
               static/ (index.html, app.css, app.js)
  doctor.py    ishga tushirishdan keyingi tekshiruv: python -m lisanbot.doctor
deploy/        install.sh, update.sh, restore.sh, Caddyfile
scripts/webapp_preview.py  Mini App'ni demo ma'lumot bilan brauzerda ko'rish
```

## Keyingi bosqich

Levelix CRM integratsiyasi, Google Sheets'ga to'g'ridan sinxron (hozircha `/export` XLSX),
o'zbek tilini taniydigan STT (REVIEW.md, 7-band), har dars uchun alohida Zoom uchrashuvi (Zoom API).
