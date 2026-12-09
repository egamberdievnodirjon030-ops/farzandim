# 🦉 Farzandim

2–6-sinf o'quvchilarini **Prezident maktablari** va boshqa ixtisoslashtirilgan maktablarning kirish
imtihonlariga tayyorlaydigan onlayn platforma. Darslar video orqali o'tiladi, mashqlar esa **o'yin kabi**
ishlanadi: yuraklar, ketma-ket to'g'ri javoblar (combo), XP ballari, yulduzlar, nishonlar va reyting.

Loyiha Lisan Academy platformasining (`ccr-59185881-gmsfl5` tarmog'i) kerakli qismlari asosida qurilgan:
baza ulanishi, sessiyalar va xavfsizlik, kurs → bo'lim → dars tuzilmasi, video yuklash, topshiriqlarni
tekshirish, to'lov cheklarini tasdiqlash va jonli darslar. Bolalar uchun yangi qismlar: o'yin rejimi,
ota-ona kabineti va sinov imtihonlari.

## Imkoniyatlar

**O'quvchi (bola)**
- Kurs xaritasi: darslar yo'lak bo'ylab ketma-ket ochiladi, har birida 1–3 yulduz
- Video dars, matn, rasm, audio, PDF ish varag'i, «ustoz maslahati»
- **O'yin-mashq:** 7 xil topshiriq turi (bitta javob, bir nechta javob, to'g'ri/noto'g'ri, javob yozish
  (raqamli klaviatura bilan), bo'sh joyni to'ldirish, juftini topish, so'zlarni tartiblash)
  - Har javob darhol tekshiriladi, ovoz va animatsiya bilan
  - ❤️ Yuraklar: xato qilsa kamayadi, tugasa — qaytadan
  - 🔥 Combo: 3 tadan ortiq ketma-ket to'g'ri javob uchun qo'shimcha XP
  - Natija: yulduzlar, XP, yangi daraja, nishonlar, konfetti
- **Sinov imtihoni:** taymer, savollar paneli, javoblar oxirida tekshiriladi, urinishlar soni cheklangan,
  batafsil tahlil
- Reyting (sinf bo'yicha / umumiy, haftalik / umumiy), nishonlar, sertifikatlar
- Kunlik maqsad va ketma-ket kunlar (streak)
- Jonli darslar jadvali (Zoom / Meet havolasi dars boshlanishidan 15 daqiqa oldin ochiladi)

**Ota-ona**
- Bitta akkauntda bir nechta farzand; «Kim o'qiydi?» tanlash oynasi
- Har bir farzand bo'yicha hisobot: haftalik faollik, kurslar bo'yicha o'zlashtirish,
  **e'tibor berish kerak bo'lgan mavzular**, so'nggi o'yinlar va imtihonlar natijasi
- Obuna: tarif tanlash, kartaga o'tkazib chek rasmini yuklash, to'lovlar tarixi
- Yangi farzand qo'shilganda bepul sinov muddati

**Administrator / o'qituvchi**
- Statistika: faol o'quvchilar, to'lovlar, eng qiyin topshiriqlar
- Kurs muharriri: bo'limlar va darslarni qo'shish, tartiblash, ko'chirish, nusxalash
- Dars muharriri: video yuklash (bo'laklab, 2 GB gacha) yoki YouTube havolasi, matn muharriri,
  fayllar; mashq sozlamalari (o'yin/imtihon, yuraklar, o'tish bali, vaqt, urinishlar)
- Topshiriqlarni formadan yoki **matndan import** qilish (pastda namuna)
- To'lovlarni tasdiqlash / rad etish, o'quvchiga obuna kunlarini qo'shish, ota-ona parolini tiklash
- Jonli darslar, xodimlar (o'qituvchilar), sozlamalar (tariflar, karta raqami, sinov muddati)
- O'qituvchi kontent bilan ishlaydi; to'lovlar, xodimlar va sozlamalar faqat administratorda

## Tez boshlash (kompyuterda)

Kerak: **Python 3.11+**.

```bash
./start.sh          # Linux / macOS
start.bat           # Windows (ikki marta bosing)
```

Skript virtual muhit yaratadi, kutubxonalarni o'rnatadi, `.env` faylini namunadan nusxalaydi va
serverni ishga tushiradi: <http://localhost:8080/>

`SEED_DEMO=1` bo'lsa, bo'sh bazaga 2–6-sinflar uchun **12 ta namuna kurs, 25 ta dars, 160 ta mashq** va demo
akkauntlar qo'shiladi:

| Kim | Telefon | Parol |
|---|---|---|
| Ota-ona (2 farzand: Aziza 4-sinf, Bobur 2-sinf) | 900000002 | demo123 |
| Administrator | 900000001 | admin123 |
| O'qituvchi | 900000003 | teacher123 |

Kirish sahifasida bu akkauntlar tugmalari ham ko'rinadi. Kompyuterda `ffmpeg` o'rnatilgan bo'lsa,
darslarga 12 soniyalik namuna video ham qo'yiladi.

Qo'lda ishga tushirish:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m farzandim                         # server
python -m farzandim admin 901234567 parol   # administrator yaratish / parolini tiklash
python -m farzandim demo                    # namuna kurslarni qo'shish
```

## Serverga o'rnatish (Docker)

Kerak: Docker o'rnatilgan server va unga yo'naltirilgan domen (masalan, `farzandim.uz`).

```bash
git clone <repo> farzandim && cd farzandim
cp .env.example .env
nano .env     # SECRET_KEY, ADMIN_PHONE, ADMIN_PASSWORD, DOMAIN, POSTGRES_PASSWORD; SEED_DEMO=0
docker compose up -d --build
```

- `db` — PostgreSQL 16 (ma'lumotlar `pgdata` volume'da)
- `app` — Farzandim (videolar va cheklar `media` volume'da)
- `caddy` — HTTPS sertifikatini avtomatik oladi va so'rovlarni ilovaga uzatadi

Yangilash: `git pull && docker compose up -d --build`. Jadvallar va yangi ustunlar ishga tushganda
avtomatik yaratiladi.

Zaxira nusxa:

```bash
docker compose exec db pg_dump -U farzandim farzandim | gzip > backup-$(date +%F).sql.gz
docker run --rm -v farzandim_media:/m -v "$PWD":/b alpine tar czf /b/media-$(date +%F).tgz -C /m .
```

> ⚠️ Haqiqiy o'quvchilar uchun `SEED_DEMO=0` qiling. Demo akkauntlar ochiq parollar bilan yaratiladi.
> Agar ular qo'shilgan bo'lsa: o'qituvchini admin panel → **Xodimlar** bo'limida o'chiring, demo administrator
> parolini almashtiring (`docker compose exec app python -m farzandim admin 900000001 <yangi-parol>`).

Birinchi kirishdan keyin admin panel → **Sozlamalar**: karta raqami va egasi, tariflar narxi, sinov muddati,
aloqa telefoni va Telegram.

## Mashqlarni matndan import qilish

Admin panel → dars → **Matndan import**. Har bir topshiriq `?` bilan boshlanadi:

```text
? 48 : 6 = ?
+ 8
- 6
- 9
- 7
* 6 × 8 = 48, demak 48 : 6 = 8.

? Kvadratning hamma tomonlari teng.
= to'g'ri

? 125 + 375 = ?
= 500

? Bo'sh joylarni to'ldiring
~ 9 × 7 = [63], 63 : 9 = [7]
! 56, 8
@ ko'paytirish jadvali

? So'zlarni tartiblang
> Bugun havo juda issiq

? Juftini toping
1 soat = 60 daqiqa
1 daqiqa = 60 soniya
1 sutka = 24 soat
# 2
```

| Belgi | Ma'nosi |
|---|---|
| `?` | savol matni |
| `+` / `-` | to'g'ri / noto'g'ri variant (bir nechta `+` — bir nechta javobli savol) |
| `=` | yozma javob (bir nechta variant `\|` bilan: `= 0,5 \| 1/2`); `= to'g'ri` yoki `= noto'g'ri` — to'g'ri/noto'g'ri savoli |
| `~` | bo'sh joyli matn, javoblar `[kvadrat qavsda]` |
| `>` | so'zlarni tartiblash: to'g'ri gap (bola aralashtirilgan so'zlardan yig'adi) |
| `chap = o'ng` | juftini topish (kamida 2 qator) |
| `!` | chalg'ituvchi qo'shimcha so'zlar / javoblar, vergul bilan |
| `*` | izoh (xato qilganda ko'rsatiladi) |
| `@` | mavzu — ota-ona hisobotidagi «e'tibor berish kerak bo'lgan mavzular» shundan |
| `#` | ball (standart 1) |

Avval **«Tekshirish»** tugmasi bilan xatolarni ko'rib, keyin saqlang.

## Tuzilma

```
farzandim/
  config.py        .env sozlamalari
  db.py, models.py baza (SQLite yoki PostgreSQL)
  security.py      parollar, imzolangan media havolalari
  services/
    lms.py         kurslar, bo'limlar, darslar, bloklar, ochilish tartibi, sertifikatlar
    game.py        o'yin va imtihon: yuraklar, combo, XP, yulduzlar
    grading.py     7 turdagi topshiriqni tekshirish va matndan import
    gamify.py      XP, darajalar, streak, nishonlar, reyting
    accounts.py    ota-ona, farzandlar, xodimlar, sessiyalar
    billing.py     tariflar, cheklar, to'lovlarni tasdiqlash
    stats.py       ota-ona hisobotlari va admin statistikasi
    live.py, media.py, settings.py
    seed.py, seed_content.py   namuna kurslar va demo akkauntlar
  web/
    app.py         aiohttp server, kirish/ro'yxatdan o'tish, media, sertifikat sahifasi
    api.py         o'quvchi va ota-ona API
    admin_api.py   admin va o'qituvchi API
    static/        veb-ilova (JS modullar, CSS): main, core, student, game, parent, admin
tests/             grading va API testlari
deploy/Caddyfile   HTTPS proksi
```

## Testlar

```bash
pip install -r requirements-dev.txt
pytest
# PostgreSQL'da (alohida bo'sh baza bilan):
TEST_DATABASE_URL=postgresql+asyncpg://user:parol@localhost/farzandim_test pytest
```

## Keyingi qadamlar (taklif)

- Payme / Click orqali avtomatik to'lov (hozir: chek yuklash + admin tasdiqlashi)
- Ota-onaga Telegram bot orqali haftalik hisobot va eslatmalar
- O'qituvchilarning haqiqiy video darslarini yuklash va har bir sinf uchun kontentni ko'paytirish
- O'tgan yillardagi kirish imtihonlari asosida to'liq sinov imtihonlari
