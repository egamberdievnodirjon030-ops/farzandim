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
  - 🟢 Oson (+10 XP) · 🟡 O'rtacha (+15 XP) · 🔴 Qiyin (+20 XP) — savol qiyinligi va mukofoti ko'rinib turadi
  - 💡 Yordam: qiyin savolda ishora olish mumkin, lekin shu savol uchun XP yarmiga tushadi
  - Natija: yulduzlar, XP, yangi daraja, nishonlar, konfetti
- **Sinov imtihoni:** taymer, savollar paneli, javoblar oxirida tekshiriladi, urinishlar soni cheklangan,
  batafsil tahlil
- Reyting (sinf bo'yicha / umumiy, haftalik / umumiy), nishonlar, sertifikatlar
- Kunlik maqsad va ketma-ket kunlar (streak)
- **Video dars (ilova ichida, Zoom kerak emas)** — pastdagi bo'limga qarang
- **Olimpiada masalalari** (2–6-sinflar, 90 ta rasmli savol, oson / o'rtacha / qiyin) — pastda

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
- Topshiriqqa qiyinlik darajasi, yordam (ishora) matni va rasm (chizma, jadval) qo'shish
- Jonli darslar (ilova ichidagi video xona yoki tashqi Zoom/Meet havolasi), xodimlar (o'qituvchilar),
  sozlamalar (tariflar, karta raqami, sinov muddati)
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
python -m farzandim olimpiada               # olimpiada kurslarini mavjud bazaga qo'shish (bir marta)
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

Olimpiada kurslarini ishlayotgan serverga qo'shish (bir marta, takror ishga tushirsa ham ikki marta qo'shilmaydi):
`docker compose exec app python -m farzandim olimpiada`. `SEED_DEMO=1` bo'lsa, ular ishga tushganda o'zi qo'shiladi.

Birinchi kirishdan keyin admin panel → **Sozlamalar**: karta raqami va egasi, tariflar narxi, sinov muddati,
aloqa telefoni va Telegram.

## Video darslar (ilova ichida)

Lisan Academy'dagi video xona asosida, guruh darsiga moslangan. Admin panel → **Jonli darslar** → yangi dars
(havola maydonini **bo'sh** qoldiring — shunda dars ilova ichida o'tadi; havola yozilsa, Zoom/Meet ochiladi).

- O'qituvchi xonani dars boshlanishidan 60 daqiqa oldin ochib tayyorlanadi, o'quvchilar 15 daqiqa oldin kiradi;
  dars faqat o'z sinfi va obunasi bor (yoki bepul dars bo'lsa) farzandlarga ochiladi
- O'qituvchi hammani ko'radi, o'quvchilar o'qituvchini ko'radi; sinfdoshlar bir-birini faqat eshitadi
  (internet tejaladi)
- Ekranni ko'rsatish, **doska** (o'qituvchi chizadi, hamma ko'radi), qo'l ko'tarish, reaksiyalar, chat (fayl bilan)
- **Darsdagi viktorina:** o'qituvchi kurs mashqlaridan savolni bir bosishda yuboradi, bolalar javob beradi,
  natija va eng tezlar ko'rinadi, to'g'ri javob uchun XP beriladi
- O'qituvchi boshqaruvi: kutish zali, mikrofonlarni o'chirish, chatni yopish, darsdan chiqarish, darsni yakunlash
- Darsni yozib olish — yozuv dars sahifasida saqlanadi
- Bolalar xavfsizligi: o'quvchilar sinfdoshining faqat ismi va familiyasining bosh harfini ko'radi, shaxsiy xabar yo'q,
  chat saqlanadi

Kamera va mikrofon faqat **HTTPS** da (yoki `localhost` da) ishlaydi — Docker bilan o'rnatilganda Caddy buni o'zi qiladi.

**Mobil internet uchun TURN.** Ba'zi o'quvchilar (ayniqsa mobil internetda) o'qituvchiga to'g'ridan-to'g'ri ulana olmaydi.
Shunda video TURN server orqali o'tadi:

```bash
# .env:  TURN_SECRET=<uzun tasodifiy satr>
docker compose --profile turn up -d
# serverda 3478 (udp/tcp) va 49160-49800/udp portlarini oching
```

Boshqa TURN xizmatidan foydalanish mumkin: `TURN_URLS`, `TURN_USERNAME`, `TURN_PASSWORD` (`.env.example` ga qarang).
Bitta darsdagi o'quvchilar soni `ROOM_MAX` (standart 25): ulanish peer-to-peer, o'qituvchining interneti hammaga
bo'linadi, shuning uchun o'qituvchining internet tezligi (ayniqsa yuborish/upload) yaxshi bo'lishi kerak.

## Olimpiada masalalari

Kenguru uslubidagi rasmli mantiqiy masalalar asosida (oson / o'rtacha / qiyin), har bir sinf uchun alohida kurs
«Olimpiada masalalari · N-sinf» (fan: mantiq):

| Sinf | Savollar | Darslar |
|---|---|---|
| 2 | 12 | 2 ta o'yin-mashq |
| 3 | 22 | 2 ta o'yin-mashq + 10 savollik «Fikrlash testi» (imtihon, 20 daqiqa) |
| 4 | 32 | 2 ta o'yin-mashq + 20 savollik «Fikrlash testi» (imtihon, 40 daqiqa) |
| 5 | 12 | 2 ta o'yin-mashq |
| 6 | 12 | 2 ta o'yin-mashq |

Mavzular: tarozilar, ko'priklar va qayiqda o'tish, gugurt cho'plari, kub yoyilmasi, kalendar, soat, tishli g'ildiraklar,
sudoku, qonuniyatlar, kesilgan burchaklar, turnir jadvali, pul va chegirma va boshqalar. Har bir savolda chizma
(SVG rasm), qiyinlik belgisi, yordam (ishora) va yechim izohi bor.

Har bir javob rasm chizilgan raqamlarning o'zidan hisoblanadi va testlarda ikki xil yo'l bilan qayta tekshiriladi
(`tests/test_olympiad.py`): qo'lda yechilgan javoblar jadvali va to'liq tanlab chiqish (brute force) — shuning uchun
rasm va javob bir-biriga mos kelmay qolmaydi. Kod: `farzandim/services/olympiad.py` (savollar),
`olympiad_art.py` (chizmalar).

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

? Qurbaqa 3 metr, chigirtka 5 metr sakraydi. Ikkalasi bir joyga eng kamida necha metrda tushadi?
= 15
^ o'rtacha
% 3 ga ham, 5 ga ham bo'linadigan eng kichik sonni toping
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
| `^` | qiyinlik: `oson`, `o'rtacha` yoki `qiyin` (XP: 10 / 15 / 20) |
| `%` | yordam (ishora) — bola «💡 Yordam» tugmasini bossa ko'rinadi, XP yarmiga tushadi |

Avval **«Tekshirish»** tugmasi bilan xatolarni ko'rib, keyin saqlang. Rasm (chizma, jadval) topshiriq formasida
qo'shiladi.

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
    olympiad.py, olympiad_art.py   olimpiada masalalari va ularning SVG chizmalari
  web/
    app.py         aiohttp server, kirish/ro'yxatdan o'tish, media, sertifikat sahifasi
    api.py         o'quvchi va ota-ona API
    admin_api.py   admin va o'qituvchi API
    room.py        ilova ichidagi video dars (WebRTC signalizatsiya, chat, doska, viktorina, yozuv)
    static/        veb-ilova (JS modullar, CSS): main, core, student, game, parent, admin, room
tests/             grading, API, video xona va olimpiada javoblari testlari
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
- 25 tadan ko'p o'quvchili video darslar uchun media server (SFU, masalan LiveKit)
- O'tgan yillardagi kirish imtihonlari asosida to'liq sinov imtihonlari
