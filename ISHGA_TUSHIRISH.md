# Ishga tushirish — bosqichma-bosqich

Ikki yo'l bor:

- **A. O'z kompyuteringizda (Windows, `start.bat`)** — 5 daqiqa. Bot, kompyuter paneli va telefon ilovasi ishlaydi
  (https tunnel avtomatik). Kompyuter o'chsa bot ham to'xtaydi.
- **B. Serverda (doimiy, 24/7)** — pastdagi 0–9-qadamlar. Doimiy manzil; Stripe va Zoom webhooklari uchun shu kerak.

---

## A. Kompyuterda ishga tushirish (Windows)

1. **Python** o'rnating: https://www.python.org/downloads/ → Python 3.12 → o'rnatish oynasida
   **«Add python.exe to PATH»** belgisini albatta qo'ying.
2. **Loyihani yuklab oling:** GitHub → `egamberdievnodirjon030-ops/farzandim` → branch `ccr-59185881-gmsfl5` →
   **Code → Download ZIP** → biror papkaga oching (masalan `C:\LisanBot`).
3. **`start.bat` ni ikki marta bosing.** Birinchi marta `.env` faylini yaratib, Notepad'da ochadi. Yozing:
   ```
   BOT_TOKEN=123456789:AAH...           ← @BotFather bergan token
   OWNER_TG_IDS=111111111,222222222     ← adminlar Telegram ID lari (@userinfobot ko'rsatadi)
   DEVELOPER_TG_IDS=333333333           ← Nodir (xatolar va backup shu yerga)
   ```
   Saqlang (Ctrl+S), Notepad'ni yoping va **`start.bat` ni qayta bosing**.
   Eski `.env` faylingiz bo'lsa, shunchaki shu papkaga nusxalang — `ADMINS=`, `ADMIN_ID=`, `SUPER_ADMIN=`,
   `OWNER_ID=`, `ADMIN_TG_ID=` kabi nomlar ham tushuniladi.
4. Birinchi marta kutubxonalar o'rnatiladi (1–3 daqiqa, internet kerak). So'ng oynada:
   ```
   ✅ Bot ishlayapti: https://t.me/lisan_academy_bot
      Kompyuter paneli: http://localhost:8080/panel/
   ```
5. Telegram'da botga istalgan xabar yozing yoki «Ilova» ni oching (admin ID dagi akkauntdan) → siz **egasi** bo'lasiz.
   Keyin `/invite` bilan xodimlarni qo'shing. ID ni bilmasangiz — `OWNER_TG_IDS=` ni bo'sh qoldirib botni ishga
   tushiring va `/start` yozing: bot sizga Telegram ID ingizni ko'rsatadi (oynada ham chiqadi).
6. **Panel:** brauzerda `http://localhost:8080/panel/` → telefonda QR kodni skanerlang → botda «✅ Kirish».

| Fayl | Nima qiladi |
|---|---|
| `start.bat` | botni ishga tushiradi (kerak bo'lsa Python muhitini va kutubxonalarni o'rnatadi) |
| `tekshirish.bat` | token, admin ID, baza va Telegram ulanishini tekshiradi |
| `.env` | token va ID lar (hech kimga yubormang) |
| `lisan.db` | baza — shu fayl. Nusxasini saqlab qo'ying; bot har kuni `backups\` ga ham nusxa oladi |

**Muammolar (kompyuterda):**

| Oynada | Yechim |
|---|---|
| `Python topilmadi` | Python'ni qayta o'rnating, «Add python.exe to PATH» ni belgilang |
| `.env faylida BOT_TOKEN yo'q` | `.env` ni Notepad'da oching, `BOT_TOKEN=` dan keyin tokenni yozing |
| `Telegram tokenni qabul qilmadi` | Token xato — @BotFather → `/mybots` → bot → API Token dan qayta nusxalang |
| `Telegram'ga ulanib bo'lmadi` | Internet yo'q yoki Telegram bloklangan — VPN yoqing |
| `8080-port band` | `.env` ga `WEB_PORT=8081` yozing yoki botning ikkinchi oynasini yoping |
| Bot javob bermaydi | Bitta token bilan faqat **bitta** nusxa ishlashi kerak — eski botni (boshqa kompyuter/server) to'xtating |
| Egasi bo'lsangiz ham «menejeringiz yuborgan havola…» deydi | Bot sizni tanimadi. Botga `/start` yozing — «Sizning Telegram ID: …» chiqadi (oynada ham). Shu raqamni `.env` ga `OWNER_TG_IDS=raqam` deb yozing, `start.bat` ni yopib qayta oching. `tekshirish.bat` qaysi ID o'qilganini ko'rsatadi |

### Telefon ilovasi (Mini App) kompyuterda

Telegram ilovani faqat `https://` manzil bilan ochadi. Shuning uchun bot ishga tushganda **o'zi** Cloudflare'ning bepul
tunnelini ochadi — domen, sertifikat, akkaunt kerak emas. Oynada shunday chiqadi:

```
🔐 Telefon ilovasi uchun https tunnel ochilmoqda (Cloudflare)...
✅ Bot ishlayapti: https://t.me/lisan_academy_bot
   Telefon ilovasi (Mini App): https://xxxx-yyyy.trycloudflare.com/app/
```

Shundan so'ng telefonda bot chatining pastidagi **«Ilova»** tugmasi ishlaydi.

- Birinchi marta `cloudflared` dasturi (`tools\` papkasiga, ~30 MB) yuklab olinadi.
- Manzil har ishga tushganda o'zgaradi — «Ilova» tugmasi o'zi yangilanadi. Eski xabarlardagi «📱 Ilovani ochish»
  tugmalari ishlamay qolsa, chat pastidagi «Ilova» tugmasini yoki `/app` ni bosing.
- Tunnel ulanmasa, bot sababini oynada yozadi va o'zi boshqa usulni sinaydi: Cloudflare (http2) → Cloudflare (quic) →
  localhost.run (Windows'dagi `ssh` orqali). Urinishlar orasidagi kutish asta-sekin oshadi (5 s … 5 daqiqa),
  ulangan zahoti «Ilova» tugmasi o'zi yoqiladi. Bot bu vaqtda ham ishlayveradi.
- Ko'p uchraydigan sabab: tarmoq Cloudflare'ning 7844-portini yopgan (ofis/o'quv markazi Wi-Fi, ba'zi provayderlar).
  Telefon internetiga (hotspot) ulanish yoki VPN yordam beradi. Oynadagi `⚠️ Tunnel ... ulanmadi` satrini va
  uning ostidagi `ERR ...` satrini dasturchiga yuboring.
- Oynada `lookup api.trycloudflare.com ... getaddrinfow` yoki `Could not resolve hostname` chiqsa — bu **DNS**:
  kompyuter (yoki provayder) bu nomlarni bermayapti. Bot endi buni o'zi aylanib o'tadi: nomni DNS-over-HTTPS
  (1.1.1.1 / 8.8.8.8) orqali topadi va `🧭 ... to'g'ridan-to'g'ri IP bilan ulanadi` deb yozadi. Bu ham yordam
  bermasa — DNS ni qo'lda o'zgartiring (9-bo'lim, «DNS» qatori).
- **Telefon internetida ishga tushirib, keyin kompyuterning o'z internetiga o'tish** — ishlayveradi: tunnel o'zi
  qayta ulanadi, manzil o'zgarmaydi. Oynada `⚠️ Tunnel Cloudflare bilan aloqani yo'qotdi … qayta ulanmoqda` va
  ko'p o'tmay `🔁 Tunnel qayta ulandi — manzil o'sha` chiqadi. 2,5 daqiqada tiklanmasa, bot tunnelni o'zi yangidan
  ochadi (manzil o'zgaradi, «Ilova» tugmasi o'zi yangilanadi).
- **Shu kompyuterda panelni `http://localhost:8080/panel/` dan oching** — u internetga bog'liq emas, internet
  almashsa ham uzilmaydi va bot qayta ishga tushganda ham kirgan holda qoladi (7 kun). Tunnel manzilidagi
  (`…trycloudflare.com/panel/`) paneldan o'tish: chap menyuda **«Shu kompyuterda ochish»** (QR siz). Botdagi
  `/panel` ham bu mahalliy havolani beradi. Kompyuterning o'z provayderi `trycloudflare.com` ni bloklasa, bot oynada
  `⚠️ Hozirgi internet … bloklangan` deb, nima qilishni yozadi.

- Bu tezkor tunnel sinov va kichik yuklama uchun. Doimiy manzil uchun: Cloudflare akkaunti → Zero Trust → Tunnels →
  token → `.env` ga `CLOUDFLARE_TUNNEL_TOKEN=` va `PUBLIC_BASE_URL=https://sizning-domen`, yoki B-yo'l (server).
- Stripe va Zoom webhooklari doimiy manzil talab qiladi — ular uchun server yoki doimiy tunnel kerak.

---

# B. Serverda ishga tushirish (doimiy)

Natija: Telegram bot + bot ichidagi ilova (telefon) + kompyuter paneli (`https://<domen>/panel/`).
Hammasi bitta serverda, avtomatik HTTPS bilan. Taxminan **30 daqiqa**.

---

## 0. Nima kerak

| Narsa | Qayerdan | Narxi |
|---|---|---|
| Telegram bot token | @BotFather | bepul |
| Axmadali va Nodirning Telegram ID raqami | @userinfobot | bepul |
| Server (VPS), Ubuntu 24.04 | Hetzner Cloud **CPX32**, Germaniya (pastdagi jadval) | ~€36 / oy |
| Yozuvlar va backup uchun disk | Hetzner **Storage Box BX21** (5 TB) | ~€12 / oy |
| Domen | ixtiyoriy — bo'lmasa `<server-ip>.sslip.io` ishlatiladi | 0 |

**Qaysi server** — hisob **200 foydalanuvchi** uchun (video darslar, ko'p material):

| Holat | Server | Quvvati | Narxi (2026, tekshiring) |
|---|---|---|---|
| **200 kishi (tavsiya)** | Hetzner **CPX32** | 4 vCPU, 8 GB RAM, 160 GB NVMe, 20 TB trafik | ~€36 / oy |
| Qotish sezilsa yoki 300 kishidan oshsa | Hetzner **CCX23** | 4 ajratilgan vCPU, 16 GB RAM, 160 GB, 20 TB trafik | ~€86 / oy |

- **Joylashuv: Germaniya** (Falkenstein yoki Nuremberg) — AQSh va O'zbekiston o'rtasida, trafik 20 TB gacha bepul.
- **Yuk:** 200 o'quvchi haftasiga 2–3 dars — kuniga ~70–75 dars, kechki soatlarda bir vaqtda ~15–20 dars.
  Bot, baza va video ulanishlari uchun 4 vCPU / 8 GB zaxira bilan yetadi.
- **CCX13 (€43) olmang:** disk 80 GB — materiallar va yozuvlarga kam. CPX32 da 160 GB va u arzonroq.
- **O'sish:** qotish sezilsa yoki o'quvchilar 300 dan oshsa — Hetzner'da **Rescale** → CCX23 (bir necha daqiqa
  to'xtaydi, ma'lumot o'chmaydi).
- **Dars yozuvlari:** 50 daqiqalik dars ≈ 210 MB, kuniga ≈ 16 GB, oyiga ≈ 500 GB. Serverda oxirgi 3 kuniki turadi
  (~50 GB), qolgani Storage Box'da, 90 kundan keyin o'chadi (~1,4 TB) — shuning uchun 5 TB Storage Box (4b-bo'lim).
  Serverda materiallar uchun ~80–90 GB qoladi.
- Video asosan o'qituvchi va o'quvchi o'rtasida to'g'ridan-to'g'ri yuradi; server orqali faqat TURN ulanishlar
  (taxminan 20–30%) o'tadi — oyiga ~1 TB, 20 TB chegarasidan ancha kam.

> Server AQSh yoki Yevropada bo'lsa yaxshi: Telegram, Stripe va Zoom bilan tezroq ishlaydi.

## 1. Bot yaratish

1. Telegram'da **@BotFather** → `/newbot` → nom: `Lisan Academy` → username: masalan `lisan_academy_bot`.
2. Berilgan **token**ni saqlang (`123456789:AA...`). Uni hech kimga ko'rsatmang.
3. Ixtiyoriy: `/setuserpic` (logo), `/setdescription` (botga kirishdagi matn).
4. Guruhlar uchun BotFather'da qo'shimcha sozlash shart emas: bot guruhda buyruqlarni va o'z xabarlariga berilgan
   javoblarni (Reply) ko'radi.

## 2. Telegram ID raqamlar

Axmadali va Nodir **@userinfobot** ga `/start` yozadi — `Id: 123456789` raqamini oladi.

## 3. Server olish (Hetzner, Germaniya) — qadam-ma-qadam

**3.1. Hisob ochish.** https://www.hetzner.com → **Login** → **Register**: email, parol, ism, manzil.
Karta (Visa/Mastercard) yoki PayPal qo'shing. Hetzner ba'zan **shaxsni tasdiqlash** so'raydi — pasport rasmi yoki
PayPal orqali €20 oldindan to'lov; bu bir necha soatdan bir kungacha davom etishi mumkin. Tasdiqlangach davom eting.

**3.2. SSH kalit (kompyuterda, bir marta).** Windows'da **PowerShell** ni oching:
```powershell
ssh-keygen -t ed25519
```
3 marta **Enter** bosing. Keyin kalitni ko'rsating va butun qatorni nusxalang (`ssh-ed25519 AAAA...` bilan boshlanadi):
```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub
```

**3.3. Server yaratish.** https://console.hetzner.com → **New project** (masalan `Lisan`) → loyihani oching →
**Add Server** (Create server):

| Maydon | Tanlang |
|---|---|
| Location | **Falkenstein** (yoki Nuremberg) — Germaniya |
| Image | **Ubuntu 24.04** |
| Type | **Shared vCPU** → **AMD** → **CPX32** (4 vCPU, 8 GB, 160 GB) |
| Networking | Public IPv4 ✅ va IPv6 ✅ |
| SSH keys | **Add SSH key** → 3.2 dagi qatorni joylang |
| Backups | ixtiyoriy (+20% narx) — butun serverning kunlik nusxasi, xato qilinsa bir tugma bilan qaytariladi |
| Name | `lisan` |

**Create & Buy now** → bir daqiqada tayyor. Server sahifasidagi **IPv4** manzilni yozib oling (masalan `65.21.10.20`).

**3.4. Firewall (tavsiya).** Loyiha → **Firewalls** → **Create Firewall** → Inbound qoidalari:

| Protocol | Port | Nima uchun |
|---|---|---|
| TCP | 22 | serverga kirish (SSH) |
| TCP | 80, 443 | sayt, panel, ilova (HTTPS) |
| TCP va UDP | 3478 | video darslar (TURN) |
| UDP | 49160-65535 | video darslar (TURN) |

**Apply to** → `lisan` serverini tanlang → **Create Firewall**.

**3.5. Domen (ixtiyoriy).** Domeningiz bo'lsa: DNS'da **A-yozuv** `bot.lisan.uz → 65.21.10.20`.
Bo'lmasa o'tkazib yuboring — `65.21.10.20.sslip.io` manzili o'zi ishlaydi (HTTPS bilan).

**3.6. Serverga kirish.** PowerShell'da (IP ni o'zingiznikiga almashtiring):
```powershell
ssh root@65.21.10.20
```
Birinchi marta «Are you sure you want to continue connecting?» → `yes`. `root@lisan:~#` ko'rinsa — serverdasiz.

## 4. O'rnatish (bitta buyruq)

Serverda:

```bash
git clone -b ccr-59185881-gmsfl5 https://github.com/egamberdievnodirjon030-ops/farzandim.git /opt/lisan
cd /opt/lisan
sudo bash deploy/install.sh
```

Skript so'raydi (kompyuterdagi `.env` faylidan nusxalang — **o'sha bot tokeni**, shunda bot nomi o'zgarmaydi):
- **Bot token** — `BOT_TOKEN=` dan keyingi qism
- **Axmadali ID** — `OWNER_TG_IDS=`
- **Nodir ID** — `DEVELOPER_TG_IDS=`
- **Domen** — bo'sh qoldirsangiz `65.21.10.20.sslip.io` bo'ladi

So'ng o'zi: Docker'ni o'rnatadi, PostgreSQL + bot + HTTPS'ni ishga tushiradi, tekshiruv qiladi va manzillarni chiqaradi
(birinchi marta 3–5 daqiqa):

```
✔ Tayyor!
  Bot:              https://t.me/lisan_academy_bot
  Kompyuter paneli: https://65.21.10.20.sslip.io/panel/
```

> **Muhim:** bitta token bilan faqat **bitta** bot ishlaydi. `install.sh` dan oldin kompyuterdagi botni to'xtating
> (4a-bo'lim, 1-qadam) — aks holda ikkalasi ham xato beradi.

## 4a. Kompyuterdagi ma'lumotlarni serverga ko'chirish

Bot oldin kompyuterda ishlagan bo'lsa — xodimlar, o'quvchilar, to'lovlar, darslar, materiallar va yozuvlar serverga
to'liq o'tadi. Taxminan 15 daqiqa; o'quvchilar kam paytda qiling (masalan kechqurun darslardan keyin).

1. **Kompyuterdagi botni to'xtating:** `start.bat` oynasida **Ctrl+C** («Terminate batch job?» → `Y`), oynani yoping.
2. **Zip tayyorlang:** bot papkasida (masalan `C:\LisanBot`) quyidagilarni belgilang (Ctrl bosib turib):
   `lisan.db`, bor bo'lsa `lisan.db-wal` va `lisan.db-shm`, `materials` va `recordings` papkalari →
   o'ng tugma → **Send to → Compressed (zipped) folder** → nomini `kochirish` qiling.
3. **Serverga yuboring** (PowerShell, kompyuterda):
   ```powershell
   scp C:\LisanBot\kochirish.zip root@65.21.10.20:/root/
   ```
4. **Serverda** (4-bo'limdagi `install.sh` tugagandan keyin):
   ```bash
   cd /opt/lisan && sudo bash deploy/import_pc.sh /root/kochirish.zip
   ```
   Skript nima borligini ko'rsatadi, `ha` deb tasdiqlaysiz. Oldin serverdagi bazaning backupini oladi, keyin
   kompyuterdagi bazani yozadi va har jadvalni tekshiradi — biror narsa to'liq yozilmasa, hammasi bekor qilinadi.
   Oxirida: `✔ Ko'chirildi: 35 foydalanuvchi, 12 to'lov, 40 dars...`
5. Telegram'da botga `/start` yozing — hamma avvalgidek. Kompyuterdagi botni **boshqa ishga tushirmang**.
   `lisan.db` ni kompyuterda zaxira sifatida saqlab qo'ying.

> Zip juda katta bo'lsa (ko'p video yozuv), zipsiz yuborish mumkin (PowerShell):
> ```powershell
> ssh root@65.21.10.20 "mkdir -p /root/kochirish"
> scp C:\LisanBot\lisan.db C:\LisanBot\lisan.db-wal root@65.21.10.20:/root/kochirish/
> scp -r C:\LisanBot\materials C:\LisanBot\recordings root@65.21.10.20:/root/kochirish/
> ```
> (`lisan.db-wal` bo'lmasa — faqat `lisan.db`), keyin serverda `sudo bash deploy/import_pc.sh /root/kochirish`.

## 4b. Storage Box — dars yozuvlari va backup uchun katta disk

Video dars yozuvlari ko'p joy oladi (200 foydalanuvchida oyiga ~500 GB). Bot diskni o'zi boshqaradi:

- **Yangi yozuv** serverda turadi (tez ochiladi), **3 kundan keyin** Storage Box'ga ko'chadi — panelda va ilovada
  avvalgidek o'ynaydi.
- **Saqlash muddati** — 90 kun (Sozlamalar → `video_keep_days`, `0` — muddatsiz). Eski yozuv o'chiriladi, darsda
  «🗑 Saqlash muddati tugagani uchun o'chirilgan» deb ko'rinadi. Dars, to'lov va oylik hisobiga ta'sir qilmaydi.
- **Joy tugashidan himoya:** serverda 10 GB dan kam joy qolsa, eski yozuvlar muddatidan oldin Storage Box'ga ko'chadi;
  Storage Box ulanmagan bo'lsa — eng eski yozuvlar o'chadi (oxirgi 24 soatdagilarga hech qachon tegilmaydi).
  Axmadali va Nodirga xabar keladi. Shunday qilib server diski to'lib, bot va baza to'xtab qolmaydi.
- **Backup** har kuni Storage Box'ga ham yoziladi (oxirgi 60 kun) — server buzilsa ham baza saqlanadi.

Ulash (bir marta):

1. https://console.hetzner.com → loyiha → **Storage Boxes** → **Create Storage Box** → joylashuv **Falkenstein**
   (Germaniya) → **BX21 (5 TB)** → parol o'rnating. (Menyu nomlari biroz farq qilishi mumkin; topilmasa:
   hetzner.com → Storage Box → Order.) Login `u123456` ko'rinishida bo'ladi.
2. Storage Box sozlamalarida **Samba** ni yoqing (SMB). Yoqilgach 2-3 daqiqa kuting.
3. Serverda:
   ```bash
   cd /opt/lisan && sudo bash deploy/storagebox.sh
   ```
   Skript login va parolni so'raydi, diskni ulaydi (server qayta yonganda ham ulanadi) va botni qayta ishga tushiradi.
4. Panel → **Sozlamalar** → **Tizim holati**: «Storage Box ✅ ulangan», bo'sh joy va yozuvlar soni ko'rinadi.

Storage Box ulanmasa ham hammasi ishlaydi — yozuvlar faqat serverda turadi va yuqoridagi himoya ishlaydi.
Sozlash (`.env`): `RECORDINGS_LOCAL_DAYS=3` (serverda necha kun), `DISK_MIN_FREE_GB=10` (serverda qancha joy qolsin).

## 4b-1. Bitta o'quvchini qo'lda qo'shish va ma'lumotlarni tahrirlash (administrator)

**Qo'shish.** O'qiyotgan, lekin bazaga kiritilmagan o'quvchi: **O'quvchilar → «O'quvchi qo'shish»** (telefonda — «+»).
FIO va kurs majburiy; qolgani bo'lsa yoziladi: telefon, Telegram, daraja, shtat, o'qituvchi, dars kunlari va soati, qolgan
darslar, oxirgi to'lov, keyingi to'lov sanasi, manba, izoh. Saqlangach o'quvchi darrov «faol» bo'ladi, dars jadvali ochiladi va
botga kirish havolasi chiqadi (14 kun, bir marta). Huquqi borlar: administrator, moliya, rahbar.

- Telefon raqami bazada bor bo'lsa — yangisi ochilmaydi, bor kartasi ko'rsatiladi. Faqat ismi bir xil bo'lsa — so'raladi.
- Administrator to'lov yoki qolgan darslarni yozsa — moliyaga «Qo'lda qo'shilgan o'quvchini tekshirish» vazifasi boradi.
- Shu raqamning CRM'da ochiq lidi bo'lsa — u ham shu o'quvchiga bog'lanib, «To'lov qildi»ga o'tadi.
- Hali o'qimaydigan, qiziqqan odam — bu yerga emas, **CRM → Voronka → «Yangi lid»**.

**Tahrirlash.** O'quvchi kartasi → **«Ma'lumotlarni tahrirlash»**: FIO, telefon, Telegram (botga kirmagan bo'lsa), kurs, daraja,
shtat, vaqt zonasi, til, maqsad, kasb, manba, izoh. O'qituvchi: **Xodimlar → Boshqarish → «Ma'lumotlarni tahrirlash»**
(FIO, telefon, Telegram, til) va **«Profil»** (tug'ilgan sana, malaka, ish vaqti, hujjatlar). O'zgarish jurnalga yoziladi, CRM
kontakti ham yangilanadi. Administrator boshqa xodimlarni (sotuv, moliya, rahbar) tahrirlay olmaydi.

## 4c. Eski Excel jadvaldan o'quvchi va o'qituvchilarni ko'chirish

O'qiyotgan o'quvchilar (lid emas) o'qituvchisi, dars jadvali, to'lovi va qolgan darslari bilan bir martada kiritiladi.
Panel → **Ish jarayonlari** → «O'quvchilarni jadvaldan ko'chirish».

1. Excel (.xlsx) yoki CSV, birinchi qator — sarlavhalar (keraklisi bo'lsa yetadi):

   | Sarlavha | Misol | Izoh |
   |---|---|---|
   | FIO | Sanjar To'ychiyev | majburiy |
   | Telefon, Telegram, Shtat | +1 917…, @username, NY | bo'lmasa ham bo'ladi |
   | Kurs | general / truck / citizenship / speaking / nursing | kod yoki kurs nomi |
   | Daraja | beginner / elementary / A2 | A1–C2 ga aylantiriladi |
   | O'qituvchi | Zarifa | ism bo'yicha qidiriladi («Zarifa» → bazadagi yagona «Zarifa …») |
   | Haftasiga | 3 | jadval bo'lmasa |
   | Jadval | Se 18:00, Pa 18:00, Sh 18:00 | kun va soat |
   | Jadval zonasi | Toshkent | soatlar O'zbekiston vaqtida bo'lsa; bo'lmasa — o'quvchi shtati vaqti |
   | To'lov summasi ($), To'lov sanasi, To'lov usuli | 144, 2026-11-25, zelle | to'lov Moliya'da o'sha sana bilan ko'rinadi |
   | To'langan darslar | 12 | paket |
   | Qolgan darslar | 7 | aniq bilsangiz; bo'lmasa hisoblanadi |
   | Keyingi to'lov | 2026-12-25 | to'langan darslar tugaydigan sana |
   | Izoh | ko'p dars qoldiradi | o'quvchi kartasida «Izoh» |

   Qolgan darslar: «Qolgan darslar» yozilgan bo'lsa — o'sha; bo'lmasa bugundan «Keyingi to'lov»gacha jadvaldagi
   darslar; u ham bo'lmasa «To'langan darslar» − to'lov sanasidan beri o'tgan darslar.
2. Bazada yo'q o'qituvchilar bo'lsa — **«yangi o'qituvchi qilib qo'shish»** belgisini qo'ying (bir odamning turli
   yozilishi — «Dilsòz / Dilso'z», «Islomova Nilufar / Nilufar Islomova» — bitta o'qituvchi bo'ladi).
3. Faylni tanlang → ro'yxat: yashil — tayyor, sariq — tekshiring (taxmin qilingan joylar), qizil — xato (ko'chirilmaydi).
4. «N ta o'quvchini ko'chirish» → har bir o'quvchi va yangi o'qituvchiga shaxsiy havola chiqadi («Barcha havolalarni
   nusxalash»). **O'qituvchilarga havolani darhol yuboring**: darslar platformada rejalashtiriladi, o'qituvchi
   darsni platformada boshlamasa administratorga «Dars boshlanmadi» vazifasi tushadi.
5. Jadvali (kun/soat) yo'q o'quvchilar «jadval kutilmoqda» holatida — administrator O'quvchilar → o'quvchi →
   «O'qituvchi va jadval» da jadval tuzadi. Vazifalarda «Ko'chirilgan o'quvchilarni tekshirish» — hamma izoh va
   ogohlantirishlar ro'yxati bilan.

Bir xil ism va o'qituvchili o'quvchi ikkinchi marta ko'chirilmaydi (fayl qayta yuklansa takror bo'lmaydi).
Boshqa ko'rinishdagi eski jadvalni shu formatga keltirish: `python scripts/convert_old_roster.py eski.xlsx yangi.xlsx`
(ikkinchi varaqda — nimalar taxmin qilingani, uchinchisida — o'qituvchilar ro'yxati).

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

## 5a. Bot — faqat «Start» va kontakt; hammasi ilovada

Bot endi juda oddiy: **/start → «📱 Kontaktni yuborish» → «📱 Ilovani ochish»**. Qolgan hamma ish ilovada
(telefonda — chat pastidagi «Ilova» tugmasi, kompyuterda — `/panel`). Eski menyu tugmalari o'zi olib tashlanadi.
Bildirishnomalardagi tugmalar ham ilovaning kerakli bo'limini ochadi. Botga yozilgan oddiy matn — yordam
murojaati bo'ladi (xodimlar ilovada javob beradi). *Ilova https manzilsiz ishlamaydi — u holda bot eski
menyulari bilan ishlayveradi.*

## 5b. Yangi o'quvchi: lid → botga kiradi → ilovada sinov darsi → rozi → to'liq ilova

1. **Lid botga o'zi keladi** — reklama/havola orqali botga kiradi va kontaktini yuboradi. Raqami sotuvchi
   kiritgan lidga mos kelsa — o'sha lidga bog'lanadi; bo'lmasa yangi lid ochiladi va sotuvchilarga xabar +
   vazifa boradi. Yoki sotuvchi lid yaratib, shaxsiy havolani yuboradi.
2. **Sinov darsi** — sotuvchi belgilaydi (ilova → Lidlar → «Sinov»). O'quvchi ilovada faqat sinov darsini
   ko'radi va vaqti kelganda **«🎥 Darsga kirish»** — dars ilovaning o'zida, video orqali.
3. **Qaror** — sinov tugagach o'qituvchi (yoki sotuvchi) **«✅ Rozi»** / **«❌ Rozi emas»** ni bosadi.
4. **Rozi bo'lsa** — o'quvchiga ilovaning hamma bo'limlari ochiladi (jadval, to'lov, mashqlar, materiallar),
   birinchi ochilganda qoidalarga «Roziman» so'raladi. Keyin «To'lovga o'tkazish».

## 5c. Video darslar (Zoom o'rniga)

Darsga kirish: ilovadagi **«🎥 Darsga kirish»** (o'quvchi — boshlanishidan 15 daqiqa oldin, o'qituvchi —
1 soat oldin) yoki bot eslatmasidagi tugma. Telegram ichida ham, kompyuter brauzerida ham ishlaydi; telefon
Telegram'i kamerani bermasa — «Brauzerda ochish».

| Imkoniyat | Qanday |
|---|---|
| Kirishdan oldin tekshiruv | kamera ko'rinishi, mikrofon darajasi, kamera/mikrofon/dinamik tanlash |
| Asosiy | mikrofon, kamera, oldi/orqa kamerani almashtirish, ekranni ulashish (kompyuterda) |
| Muloqot | chat (fayl yuborish bilan), qo'l ko'tarish ✋, reaksiyalar 👏, umumiy **doska** (chizish, ranglar, o'chirg'ich) |
| Ko'rinish | spiker / galereya, pin, o'zini yashirish, oynadek ko'rsatish, kichik oyna (PiP), to'liq ekran, fonni xiralashtirish |
| O'qituvchi | darsni boshlash/yakunlash (hamma uchun), hammani yoki bittasini ovozsiz qilish, chiqarib yuborish, **kutish zali** (qabul qilish/rad etish) |
| Yozuv | dars boshlanganda o'qituvchi brauzerida avtomatik yoziladi (REC hammaga ko'rinadi) va serverga yuklanadi — dars shu bilan tasdiqlanadi; administrator dars kartasida «Yozuvni ko'rish» |
| Avtomatika | o'qituvchi va o'quvchi kirganda dars o'zi «boshlandi»; kim qachon kirib-chiqqani yoziladi; kechikish hisoblanadi; internet uzilsa — o'zi qayta ulanadi; aloqa sifati ko'rsatiladi |

Sozlamalar (ilova → Sozlamalar): `video_platform` (`app` yoki eski `zoom`), `video_auto_record`,
`video_waiting_room`, `video_join_before_min`. Yozuvlar `recordings` papkasida saqlanadi (1 soatlik dars ≈ 200 MB)
— diskdagi joyni kuzating, eskilarini vaqti-vaqti bilan boshqa joyga ko'chiring.

**Video va ovoz sifati.** Video to'g'ridan-to'g'ri ishtirokchilar o'rtasida yuradi (har biri bilan alohida), shuning
uchun sifatni ilovaning o'zi taqsimlaydi:
- **O'qituvchi ↔ o'quvchi — HD**: 1280×720, 30 kadr, 2,5 Mbit/s gacha (darsdan keyin menejer ↔ o'quvchi ham).
  Kuzatuvchilarga (administrator, rahbar, menejer dars paytida) — 640×360, shunda o'qituvchi interneti o'quvchiga
  boradigan HD videoga ketadi.
- **Ovoz har doim birinchi**: internet torayganda video pasayadi, ovoz uzilmaydi. Opus 64 kbit/s, FEC (yo'qolgan
  bo'lakni tiklash) va RED (har paket oldingisining nusxasini olib yuradi) — shovqinli mobil internetda ham aniq.
  Aks-sado, shovqin va ovoz balandligi avtomatik tozalanadi.
- **Kuzatuvchi** kamera va mikrofoni o'chiq holda kiradi (kerak bo'lsa o'zi yoqadi) — darsga shovqin qo'shmaydi.
- Video plitkasining burchagida **HD** yoki `360p` belgisi va aloqa chiziqlari; ustiga olib borilsa — o'lcham,
  kadr va kechikish. O'z videongiz internet yoki qurilma sababli pasaysa — ekranda sababi yoziladi
  («Internetingiz sekin» yoki «Qurilma yuklangan — boshqa dasturlarni yoping»).
- Dars yozuvi 960×540 — o'qituvchi qurilmasini kamroq yuklaydi, jonli video sifati pasaymaydi.
- HD uchun har tomonda kamida ~3 Mbit/s **yuklash (upload)** tezligi kerak. Eng yaxshi natija: kompyuter yoki
  telefon **brauzerida** (Chrome), Wi-Fi yoki 4G/5G; Telegram ichidagi oynada ham ishlaydi, lekin «Brauzerda ochish»
  tugmasi odatda sifatliroq.

**O'qituvchi va o'quvchi bir-birini ko'rmasa.** Ilova sababini ekranda o'zi yozadi:

| Ekranda | Ma'nosi va nima qilish kerak |
|---|---|
| «O'qituvchi/O'quvchi hali kirmadi — kuting» + «Siz darsdasiz» | aloqa joyida, ikkinchi odam hali kirmagan. Pastida dars sanasi va vaqti turadi |
| «… sizni 18:00 darsda kutyapti — o'tish» (o'qituvchida) | boshqa o'quvchi boshqa darsda kutyapti — tugmani bosib o'ting |
| «✓ … — darsga kiritish» (o'qituvchida) | «Kutish zali» yoqilgan: o'quvchi ruxsat kutyapti |
| «Dars boshqa oynada ochildi» | shu hisobdan ikkinchi oyna yoki qurilma ochilgan — bittasida qoling |
| «Darsga ulanmoqda…» / «Aloqa uzildi» | internet uzilgan, ilova o'zi qayta ulanadi |
| suhbatdosh nomi bor, lekin «Video ulanmayapti» | tarmoq to'g'ridan-to'g'ri videoni to'sgan: pastdagi TURN bo'limi |

Bitta juftlikning ikki xil darsi ochiq qolsa (masalan, oldingi dars yakunlanmagan), ikkalasi ham **vaqti hozirga eng
yaqin darsga** o'zi o'tkaziladi. Dars tugagach o'qituvchi «Yakunlash» → «OK» bossin: dars yopiladi va hisobga olinadi.

**Tekshirish:** `docker compose exec -T bot python -m lisanbot.doctor` — «Video darslar» qatorlarida TURN server
ishlayotgani, oxirgi 7 kunda nechta kirishdan nechtasida video ulangani va portlar yopiq bo'lsa nima qilish kerakligi.

**Mobil internet uchun TURN.** Video to'g'ridan-to'g'ri o'qituvchi va o'quvchi o'rtasida yuradi. Ba'zi mobil
tarmoqlarda bu bloklanadi — shunda TURN server kerak:
- **Serverda (docker)** — o'zi o'rnatiladi (`turn` xizmati, `TURN_SECRET` ni install/update skripti yaratadi,
  3478 va 49160–65535/udp portlari ochiladi; Hetzner Cloud Firewall ishlatsangiz, u yerda ham shu portlarni oching).
- **Kompyuterda** — Cloudflare TURN (bepul, oyiga 1 TB): dash.cloudflare.com → Realtime → TURN → yangi kalit →
  `.env` ga `CLOUDFLARE_TURN_KEY_ID=` va `CLOUDFLARE_TURN_API_TOKEN=`.

## 5d. Mashqlar (test, yozma, ovozli, kreativ)

O'qituvchi ilovada **Mashqlar → «+»**: nomi, ko'rsatma, kimga (bitta o'quvchi yoki hammasi), qaysi materialga
tegishli, muddat va savollar:

| Savol turi | Tekshiruv |
|---|---|
| **Test** (variantlar, bittasi to'g'ri) | avtomatik |
| **Qisqa javob** (bir nechta to'g'ri javob `|` bilan; harf katta-kichikligi va oxirgi nuqta farq qilmaydi) | avtomatik |
| **Yozma** (matn) | o'qituvchi baholaydi |
| **Ovozli** (o'quvchi ilovada yozib yuboradi) | o'qituvchi tinglab baholaydi |
| **Fayl / rasm** (daftardagi ish, loyiha, video) | o'qituvchi baholaydi |

«E'lon qilish» bosilgach o'quvchiga botda xabar boradi. O'quvchi ilovada bajaradi → test qismi darhol
hisoblanadi → o'qituvchiga «tekshiring» xabari → o'qituvchi har savolga ball va izoh qo'yadi yoki «Qayta
bajarishga» qaytaradi. To'g'ri javoblar o'quvchiga faqat baholangandan keyin ko'rinadi.

## 5e. O'quvchini o'qituvchiga bog'lash

O'qituvchi avval `/invite` → **O'qituvchi** bilan qo'shilgan va havola orqali botga kirgan bo'lishi kerak.

**Eng oson yo'l (bot):** **«👥 O'quvchilar»** tugmasi → ro'yxat ostida o'qituvchisi yo'q o'quvchilar uchun
**«👩‍🏫 Ism → biriktirish»** tugmalari → o'qituvchini tanlang (yonida — hozir nechta o'quvchisi bor) →
paket hali bo'lmasa, haftasiga necha kun → **«📅 Jadval tuzish»** → `Du 19:00, Ch 19:00, Ju 19:00`
(o'quvchi vaqtida). Tayyor: darslar o'qituvchining «Bugungi darslar» va ilovasida chiqadi.
Istalgan o'quvchi kartasi: `/s Ali` yoki `/s 12` → **«O'qituvchiga biriktirish»** / **«O'qituvchini almashtirish»**.

**Ilovada / kompyuter panelida:** **O'quvchilar** → **«O'qituvchisiz»** filtri → o'quvchini bosing → o'qituvchini
tanlang → **Biriktirish** → jadval oynasi o'zi ochiladi. Lidlar kartasida ham **«O'qituvchi»** tugmasi bor.

Kim qila oladi: birinchi marta biriktirish — administrator, moliya, rahbar; **almashtirish** — faqat moliya
yoki rahbar. Almashtirilganda kelgusi darslar yangi o'qituvchiga o'tadi (u band bo'lsa — rad etiladi va sabab
ko'rsatiladi). Odatiy oqim: Lid → Sinov darsi (o'qituvchi shu yerda tanlanadi) → To'lovga o'tkazish → to'lov
tasdiqlanadi → administratorga «Jadval tuzish» vazifasi.

## 5f. Rahbar — istalgan rol sifatida kirish

Botda **«👁 Rollar bo'yicha kirish»** (yoki `/as`) → rol → odam. Shundan keyin bot, telefon ilovasi va
kompyuter paneli **o'sha odam ko'rinishida** ochiladi: uning menyulari, tugmalari va ma'lumotlari ishlaydi
(o'qituvchi sifatida darsni boshlash, administrator sifatida jadval tuzish va h.k.). Har bir amal jurnalda
rahbar nomi bilan ham yoziladi. Qaytish: pastdagi **«↩️ Rahbar rejimiga qaytish»**, ilovadagi binafsha
paneldagi **«Qaytish»** yoki `/as off`. Tezkor: `/as 12` (ID — `/staff` yoki o'quvchilar ro'yxatidan).
O'quvchi nomidan rozilik («Roziman») berilmaydi — uni faqat o'quvchining o'zi beradi.

**Umida** (moliya) ham shu tugma bilan kira oladi, lekin **faqat administrator o'rnida** — administrator
ishlamagan kunlari uning vazifalarini vaqtincha bajarish uchun (ilovada «Administrator o'rnida ishlash»).
Boshqa rollarga Umida kira olmaydi; har bir amal jurnalda uning nomi bilan ham yoziladi.

## 5g. Dars materiallari

O'qituvchi PDF, Word, rasm, audio, video (**500 MB gacha** — `.env` dagi `UPLOAD_MAX_MB` bilan o'zgartiriladi),
havola yoki matn yuklaydi — o'quvchiga botda darhol boradi va ilovadagi **Mashqlar → Materiallar** bo'limida
saqlanadi. Katta fayl bo'laklab yuklanadi (foiz ko'rinadi, internet uzilsa o'sha bo'lakdan davom etadi).
50 MB dan katta faylni bot Telegram'da yubora olmaydi — o'quvchiga «Ilovada ochish» tugmasi boradi, ilovada
video/audio darhol o'ynaydi, hujjat yuklab olinadi. Botga to'g'ridan-to'g'ri yuborilgan fayl uchun Telegram
chegarasi — 2 GB.

- **Botda:** «📚 Materiallar» → faylni yoki havolani yuboring (izoh yozsangiz — material nomi bo'ladi) →
  kimga: bitta o'quvchi yoki «Hamma o'quvchilarimga».
- **Ilovada / panelda:** Materiallar → pastdagi tugma → kimga, fayl/havola/matn → «Yuklash va yuborish».
- **O'quvchi:** botda «📚 Materiallar» yoki ilovadagi «Materiallar» bo'limi.

**Ilovada ko'rinishi va ochilishi** (o'qituvchida ham, o'quvchida ham — telefonda va panelda bir xil):

| Material | Kartada ko'rinadi | Bosilganda |
|---|---|---|
| Video | videoning o'z kadri, ustida ▶ | ilovaning o'zida o'ynaydi |
| Rasm | rasmning o'zi | katta ko'rinish (to'liq ekran) |
| Audio | to'lqin chizig'i va ▶ | ilovada tinglanadi |
| PDF | qizil «PDF» belgisi | birinchi beti va necha betligi ko'rinadi, «O'qish» — ilova ichida varaqlab o'qiladi |
| Word / Excel / PowerPoint | ko'k / yashil / to'q sariq belgi (DOCX, XLSX, PPTX) | «Telegram'da ochish» (Telegram o'zi ochadi) yoki «Yuklab olish» |
| YouTube havola | video rasmi va ▶ | ilova ichida o'ynaydi |
| Boshqa havola, matn | sayt nomi / matnning boshi | brauzerda ochiladi / to'liq matn |

Material ochilganda ostida **«Shu material bo'yicha topshiriqlar»** chiqadi: o'quvchiga — har biri «Bajarish»
tugmasi bilan (bajarilganlari — bahosi bilan), o'qituvchiga — kim topshirgani va «Shu material bo'yicha topshiriq
tuzish» tugmasi (material o'zi tanlangan holda ochiladi). Video oxirigacha ko'rilsa, ilova o'zi topshiriqlarga
tushiradi. Topshiriqni bajarayotganda material (video, rasm, PDF) savollar ustida turadi — qayta ko'rib javob
berish mumkin. Kartada «2 ta bajarilmagan» kabi belgi o'quvchi nimani hali qilmaganini ko'rsatadi. Pastda —
«Boshqa materiallar». O'qituvchi boshqa o'quvchiga yuklagan materialni topshiriqqa biriktirsa, topshiriq kimga
berilgan bo'lsa — o'sha o'quvchi materialni ham ko'radi.

PDF o'quvchi (pdf.js) serverning o'zidan beriladi — internetda CDN yopiq bo'lsa ham ishlaydi.

Panel orqali yuklangan fayllar `materials` papkasida saqlanadi (serverda — `/opt/lisan/materials`). Uni ham
`lisan.db` bilan birga zaxiralab qo'ying.

## 5h. Admin panel — botdagi hamma narsa

Kompyuter panelida (`/panel`) chap menyuda, telefonda — pastdagi **«Yana»** ichida:

| Bo'lim | Nima qilinadi (botdagi buyruq) |
|---|---|
| **Xodimlar** | qo'shish (`/invite`), yangi havola (`/reinvite`), **botdan uzish** (`/unlink`), o'chirish/qayta yoqish (`/deactivate`, `/activate`), smena (`/shift`), Zoom (`/zoom`), zona (`/tz`), sotuv maqsadi (`/target`), «uning ko'zi bilan» |
| **O'quvchilar** → o'quvchi → «Boshqa amallar» | botdan uzish, o'chirish (to'liq: botdan uziladi, hamma ro'yxat va qidiruvdan chiqadi, darslari to'xtaydi — faqat «⛔️ O'chirilganlar» da turadi, u yerdan qayta yoqiladi), yangi havola, daraja (`/level`), chegirma (`/discount`), yo'qotildi/qaytarish (`/lost`), natija bonusi (`/result`), bo'lib to'lash (`/installment`, so'rov), zona, ma'lumotlarni tahrirlash |
| **Sozlamalar** | barcha siyosatlar (`/settings`, `/set`), kurs narxlari (`/price`), **yangi kurs** (faqat Axmadali), dollar kursi (`/fx`), Excel eksport — bazani yuklab olish (`/export`, **faqat Axmadali**), tizim holati (`/health`) |
| **Hisobot** | kunlik hisobot (`📈 Hisobot`) |
| **Darslar** → dars | administrator: boshlandi/tugadi, kelmadi, bekor, yozuv tasdiqlandi (`/lesson`) |
| **Vazifalar** | freeze tasdiqlash/rad, murojaatga javob va yopish (`/close`), jadval, ko'chirish |

## 5h-1. Qo'shimcha ruxsatlar — rahbar xodimga bittalab ruxsat beradi

Har rolning odatdagi huquqlari o'zgarmagan. Rahbar istalgan xodimga (moliya, sotuv, administrator, o'qituvchi, targetolog,
kurs eksperti, dasturchi) rolida **yo'q** ishlarga ham bittalab ruxsat qo'sha oladi. Hammasi — 111 ta ruxsat.

1. **Jamoa → Xodimlar** → xodim qatoridagi **«Boshqarish»** (telefonda — xodimning o'zi) → **«Qo'shimcha ruxsatlar»**.
2. Kerakli guruhni oching va belgilang (yoki qidiring: «to'lov», «chegirma», «oylik»). «Rolida bor» — odatdagi huquqlari, ular o'zgarmaydi.
3. **«Saqlash»**. ⚠️ **«muhim»** belgili ruxsat (pul, o'chirish, telefonlar, sozlama) berilayotganda yana bir marta so'raydi.
4. Olib qo'yish: o'sha oynada **«Berilgani»** → belgini olib tashlang → «Saqlash».

- Bir ruxsat ishlashi uchun boshqasi kerak bo'lsa, u o'zi birga yoqiladi («To'lovni tasdiqlash» → «To'lovlar ro'yxati»).
- Xodimda yangi bo'lim menyuda o'zi chiqadi: ilovani qayta ochganda yoki boshqa oynadan qaytganda. Olib qo'yilgan ruxsat serverda **darhol** yopiladi.
- Ruxsatga tegishli ishlar (murojaat, freeze, to'lovni tasdiqlash, dars jadvali…) shu xodimning **Vazifalar**ida ham chiqadi. Botga keladigan
  avtomatik xabarlar esa avvalgidek rol bo'yicha ketadi.
- Xodimlar ro'yxatida **«+N ruxsat»** belgisi va «Qo'shimcha ruxsati bor» filtri — faqat rahbarga ko'rinadi. Kim, qachon, nima bergani jurnalda saqlanadi.
- Ruxsat berishning o'zi va «boshqa rol sifatida kirish» hech kimga berilmaydi. Xodimlarni boshqarish ruxsati berilgan odam rahbar, moliya va dasturchi
  akkauntiga, shuningdek o'zida yo'q ruxsati bor xodimga tega olmaydi.

| Bo'lim | Ruxsatlar |
|---|---|
| **O'quvchilar** (20) | O'quvchilar ro'yxati va kartasi, Boshqa menejerlarning lid va o'quvchilari, Telefon va Telegram raqamini ko'rish, O'quvchi qo'shish, O'quvchilarni jadvaldan ko'chirish ⚠️, O'quvchi ma'lumotini tahrirlash, Kursi va vaqt zonasini o'zgartirish, Darajasini belgilash, O'qituvchi biriktirish, O'qituvchisini almashtirish, «Rozi bo'ldi», «Yo'qotildi», qaytarish, Botga kirish havolasini berish, O'quvchini botdan uzish, Freeze so'rovini hal qilish, Murojaatlarga javob berish, O'qituvchiga natija bonusi yozish ⚠️, Bo'lib to'lashni so'rash, Bo'lib to'lashga ruxsat berish ⚠️, Shaxsiy chegirma berish ⚠️, O'quvchini o'chirish va qaytarish ⚠️ |
| **Darslar** (9) | Hamma o'qituvchining dars jadvali, Darsni boshlash, yakunlash, bekor qilish, O'tgan darslarni tekshirish, Jadval tuzish va ko'chirish so'rovlari, O'rinbosar o'qituvchi qo'yish, O'qituvchining bo'sh vaqtini tasdiqlash, Video darsga kuzatuvchi bo'lib kirish, Dars yozuvlarini ko'rish, Yozuvni o'quvchiga ochish |
| **Kurslar va materiallar** (20) | Kurslarni ko'rish, Hamma kursning darslarini tahrirlash, Kurs ochish, sozlash va o'chirish ⚠️, Kursga o'quvchi qo'shish, guruhlar, Kurs ekspertini biriktirish, Kurslarni fayldan ko'chirish (Exode), Amaliyotni tekshirish va baho qo'yish, Hamma o'quvchining amaliyoti va statistikasi, Kurs statistikasi va reyting, Kutubxonani ko'rish, Kutubxonaga fayl qo'shish, Kutubxona faylini o'zgartirish va o'chirish, O'quvchilarga berilgan materiallar, Mashqlar va topshirilgan ishlar, Material yuklash, Mashq tuzish va tekshirish, Boshqalarning materiali va mashqini o'zgartirish, Materiallarni darsdan tashqari ham ochish, Materiallar himoyasi jurnali, Materiallarni yuklab olish ⚠️ |
| **Jamoa** (21) | Vazifalar, Vazifa berish, Hamma xodimning vazifalari, Xodimlar ro'yxati, O'qituvchi ma'lumotini tahrirlash, O'qituvchiga kirish havolasini berish, O'qituvchini botdan uzish, O'qituvchining kunlik dars chegarasi, Zoom havolasi va vaqt zonasi, Ish smenasi, Sotuv maqsadini qo'yish, Xodim profilini to'ldirish, Xodim hujjatlarini ko'rish ⚠️, Boshqa xodimlar ma'lumotini tahrirlash ⚠️, Yangi xodim qo'shish ⚠️, Xodimga yangi havola berish, botdan uzish ⚠️, Xodimni o'chirish va qaytarish ⚠️, Qaytarish xabarlarini yozish, Qaytarish xabarlarini tasdiqlash, Shikoyatlar, Yozishmalarni o'qish ⚠️ |
| **CRM va qo'ng'iroqlar** (18) | Voronka va lid kartasi, Lid qo'shish, Lidni tahrirlash, Bosqichini o'zgartirish, qabul qilish, Chatlar: o'qish va javob yozish, Kontaktlar, Aloqa natijasini yozish, Sinov darsiga yozish, To'lovga o'tkazish, Lidni boshqa menejerga topshirish, O'qituvchi nomzodlari voronkasi, Lidni o'chirish ⚠️, Sotuv hisoboti, CRM sozlamalari ⚠️, Qo'ng'iroqlar va suhbat tahlili, Paneldan qo'ng'iroq qilish, Telefon raqamini xodimga biriktirish, IP telefoniya sozlamalari |
| **Marketing** (4) | Marketing statistikasi, Reklama kabineti (Meta), Lid manbalarini ulash, Reklama xarajati va ROI |
| **Moliya** (9) | To'lovlar ro'yxati, To'lovni tasdiqlash va rad etish ⚠️, Hamma to'lovlar (faqat birinchisi emas), To'lovlarni qayta tekshirish (audit) ⚠️, Moliya: tushum va xarajat ⚠️, Oyliklarni ko'rish ⚠️, Oylikni yopish, tasdiqlash, to'landi deyish ⚠️, LTV hisoboti, Dollar kursini kiritish |
| **Tizim** (11) | Bosh sahifa, Bosh sahifada o'quv bo'limi sonlari, Kunlik hisobot, Bot xabarlari matnini o'zgartirish, Matnlarni tasdiqlash ⚠️, Sozlamalarni ko'rish, Yangi kurs qo'shish, katalog matni, Kurs narxini o'zgartirish ⚠️, Umumiy qoidalarni o'zgartirish ⚠️, Server holati, Bazani Excel'ga yuklab olish ⚠️ |

## 5i. Xodimlar vazifalari — platformada qayerda

Beshta vazifa hujjati (Axmadali, Umida, Nozima, Durdona/Zulfiniso, o'qituvchi) bo'yicha qo'shilganlar.
Telefonda bo'limlar pastdagi **«Yana»** ichida, kompyuter panelida — chap menyuda.

**Axmadali (strateg)**

| Vazifa | Qayerda |
|---|---|
| Narx, chegirma, o'qituvchi stavkasi | Sozlamalar (faqat Axmadali o'zgartiradi) |
| Narx/chegirma matnlari va boshqa matnlarni tasdiqlash | **Xabar matnlari** → «Tasdiq kutmoqda» → Tasdiqlash / Rad |
| Yangi kurs (yopiq ro'yxat) | Sozlamalar → Kurslar → **«Yangi kurs»** |
| Zelle va so'm to'lovlarini yakuniy tekshirish | To'lovlar → «Tekshirilmagan» → ✅ / ⚠️. **Tekshirmaguningizcha** bu to'lov tushumga kirmaydi va sotuv menejerining $5 bonusi «kutilmoqda» turadi. «Muammo» — Umidaga qizil vazifa, to'lov tekshirilmagan bo'lib qoladi |
| Kartani o'chirish, bazani yuklab olish | Xodim/o'quvchi → «O'chirish»; Sozlamalar → Excel eksport — **boshqada bu huquq yo'q** |
| Sotuv menejeri oylik maqsadi, administrator coin vaznlari | Xodimlar → odam → «Maqsad»; Sozlamalar |
| LTV maqsadi | **LTV va reklama** → «LTV maqsadini belgilash» (bot o'lchagan kunlar soni ko'rinadi) |
| Moliya, cho'ntaklar, LTV, reklama hisoboti | Moliya; **LTV va reklama** (tushum va foyda bo'yicha; manba, kurs, sotuv menejeri, o'qituvchi kesimida; CPL, CAC, ROI) |
| Shikoyatlar | Tekshiruv → **Shikoyatlar** (faqat siz va Umida) |
| Barcha yozishmalar | Tekshiruv → **Yozishmalar** — har bir ochish jurnalga yoziladi |
| «To'xtataman / pulni qaytaring» | Qizil vazifa → «Freeze / o'qituvchi» va «Yozishmalar» tugmalari |

**Umida (asosiy menejer)**

| Vazifa | Qayerda |
|---|---|
| O'qituvchilar oyligi (10-sanagacha) | Oyliklar → Hisoblash → Tasdiqlash → To'landi |
| Qaytarish xabarlarini tasdiqlash (6 oy) | Ish jarayonlari → «Yo'qotilgan o'quvchilarga oylik xabar» |
| Kunlik hisobot, CRM, sotuv muddati buzilishlari | Hisobot; Vazifalar (qizil) |
| Shikoyatlar | Tekshiruv → **Shikoyatlar** → «Hal qilindi» (qanday hal qilinganini yozasiz) |
| O'qituvchi almashtirish, lidni boshqa menejerga berish, bosqichni orqaga qaytarish | O'quvchi kartasi; Voronka → lid kartasi → «Platforma» → «Boshqa menejerga» / «Orqaga qaytarish» (sabab majburiy) |
| Xabar matnlarini tahrirlash | **Xabar matnlari** → Tahrirlash → Axmadali tasdiqlagach kuchga kiradi (narx va chegirma matnlari — yo'q; tugma matnlari — o'zgarmaydi) |
| O'qituvchi kunlik maksimum dars soni | Xodimlar → o'qituvchi → «Kunlik maksimum» |
| Moliya, LTV, reklama hisoboti, reklama xarajatini kiritish | Moliya; **LTV va reklama** → «Xarajat qo'shish» |
| Barcha yozishmalar | Tekshiruv → **Yozishmalar** (jurnalga yoziladi) |
| Administrator ishlamasa | «Administrator o'rnida ishlash» |
| ~100 o'quvchini ko'chirishni tekshirish | Vazifalar → «Ko'chirilgan o'quvchilarni tekshirish» (4c-bo'lim) |

**Nozima (administrator)** — Ish jarayonlari: o'qituvchilar bo'sh vaqtini tasdiqlash (3 soat), jadvaldan
(Excel/CSV) o'quvchilarni ko'chirish, qaytarish xabarlarini yozish; Vazifalar: o'rinbosar topish
(«O'rinbosar tanlash»), dars yozuvini o'quvchiga ochish (24 soat), to'lovdan 7 kun oldin eslatma.

**Durdona, Zulfiniso (sotuv)** — Lidlar: lidni «Olish» (15 daqiqa), «Qo'ng'iroq natijasi» (30 daqiqa,
natija va qayta murojaat sanasi), manba va daraja, tavsiya qilgan o'quvchi; sinov darsiga qo'shilish va
o'qituvchi chiqqandan keyin o'quvchi bilan 1 soatgacha gaplashish; boshqa menejer lidlari ko'rinmaydi.

**O'qituvchi** — «Haftalik bo'sh vaqtim» (smena ichida), «Kela olmayman» (o'rinbosar so'rovi), sinov darsining
8 qadami (video dars ichida belgilanadi — sotuv menejeri ko'radi), dars chatida kontakt almashinuvi yashiriladi.

**O'quvchi** — Profil → **«Shikoyat yozish»** (faqat Axmadali va Umida ko'radi); dars yozuvini so'rash.

**Hali tashqi qaror kutayotganlar:** RingCentral ilovalarini ochish va kalitlarni `.env` ga yozish (5k-bo'lim),
Meta/WhatsApp tasdiqlari, AQSh shtatlarida qo'ng'iroq yozuviga rozilikning yuridik tekshiruvi (RingCentral'da yozuvni
yoqishdan oldin — ba'zi shtatlarda ikkala tomon roziligi kerak). Xodimlar ilovasidagi matnlar (o'zbekcha interfeys) kodda — tahrirlanadigan
matnlar o'quvchiga boradigan bot/ilova xabarlari.

## 5j. Instagram anketalari — lidlar jadvali va Marketing bo'limi

Targetolog Instagram/Facebook anketalarini Google Sheets jadvaliga yig'adi (Meta «Lead Ads» → Google Sheets,
Zapier yoki Make orqali). Jadval havolasini panelga bir marta ulaysiz — keyin hammasi o'zi:

1. Google Sheets'da: **«Ulashish» → «Umumiy kirish» → «Havolaga ega har kim» → «Ko'ruvchi»**. Havolani nusxalang.
   (Google Docs — matn hujjati bo'lmasin, aynan **Sheets** jadvali kerak. Excel/CSV havolasi ham bo'ladi.)
2. Panel → **Lid manbalari** → **«Jadval ulash»** → havolani qo'ying → **«Ochish»**. Bot ustunlarni o'zi
   taniydi (ism, telefon, sana, kampaniya, reklama...). Noto'g'ri tanisa — «Ustunlar moslashuvi» da tanlang.
3. «Jadvaldagi hozirgi qatorlarni ham lid qilish» — belgilasangiz eski anketalar ham lid bo'ladi; belgilamasangiz
   faqat bundan keyingi anketalar lid bo'ladi, eskilari faqat statistikaga yoziladi. **«Ulash»**.

**Jadvalning hamma varaqlari o'qiladi.** Bitta Google Sheets faylida bir nechta varaq bo'lsa (masalan, Meta lid
formasi, «Citizenship» formasi va saytdan keladigan **«Landing»** varag'i) — hammasidan lid olinadi. Keyinroq
jadvalga yangi varaq qo'shilsa ham o'zi topiladi: undagi oxirgi **14 kunlik** qatorlar lid bo'ladi, eskilari
faqat statistikaga yoziladi. Har varaqning ustunlari alohida taniladi (Landing'dagi «Time (CT)» — AQSh markaziy
vaqti, «Course», «Campaign», «Ad», «Page» havolasidagi `utm_*` va `course=`); kurs ham o'zi aniqlanadi (Truck,
Citizenship, Nursing, General). «Lid manbalari»dagi jadval kartasida varaqlar ro'yxati va har biridagi qatorlar
soni ko'rinadi. Muhim: havolada `#gid=…` bo'lsa — faqat o'sha bitta varaq o'qiladi; hamma varaq uchun oddiy
havolani (`…/edit?usp=sharing`) qo'ying, ulashish esa «Havolaga ega har kim — Ko'ruvchi» bo'lib qolsin.

Shundan keyin bot jadvalni **har 5 daqiqada** tekshiradi. Yangi anketa → yangi lid (manbasi «Instagram»,
kampaniyasi bilan) → sotuv menejerlariga vazifa va xabar. Raqami bazada bor bo'lsa — takror lid yaratilmaydi;
yo'qotilgan o'quvchi qaytib anketa to'ldirsa — menejerga «qaytdi» vazifasi chiqadi. Jadval ochilmay qolsa
(yopib qo'yilsa) Axmadali, Umida va targetologga bir marta xabar keladi.

**Marketing** bo'limida (Axmadali, Umida, Nodir, targetolog): 7/30/90 kun yoki oy bo'yicha — lidlar soni va o'tgan davrga
nisbatan o'zgarishi, kunlik grafik (manbalar kesimida), voronka (lid → bog'lanildi → gaplashildi → sinov → to'lov),
manba/kampaniya/reklama to'plami/reklama/forma kesimida jadval, sotuv menejerlari (birinchi javob tezligi,
me'yor ichida bog'langanlar, konversiya), qo'ng'iroqlar. Oy tanlansa — reklama xarajati bo'yicha lid narxi (CPL)
va o'quvchi narxi (CAC); xarajat «LTV va reklama» bo'limida (targetologda — «Reklama xarajati») kiritiladi.

### Targetolog roli

Targetolog (reklamachi) uchun alohida rol bor — u marketingning hamma ishini o'zi qiladi, lekin o'quvchilar
ro'yxati, telefon raqamlari, moliya, oyliklar va sozlamalarni ko'rmaydi.

**Qo'shish:** Panel → **Xodimlar** → **«+»** (Xodim qo'shish) → rol **«Targetolog»** → ism → havola chiqadi.
Havolani targetologga yuboring — u botda «Start» bosadi va kiradi. (Botda ham: `/invite` → «Targetolog».)

**Targetolog nimani ko'radi va qiladi:**

| Bo'lim | Nima bor |
|---|---|
| **Marketing hisoboti** | Rahbar bosh sahifasidagi «Marketing» ko'rsatkichining o'zi (byudjet, lid, CPL, yangi sotuv, CAC, ROI), oy yoki oxirgi 7/30/90 kun. Lidlar dinamikasi, manbalar grafigi, voronka, manba / kampaniya / reklama to'plami / reklama / forma kesimida jadval, sotuv menejerlarining javob tezligi va konversiyasi, qo'ng'iroqlar |
| **Reklama xarajati** | Oy bo'yicha xarajatni manba bilan kiritadi (yangi manba nomini o'zi yozadi — masalan «YouTube»), o'chiradi. Lid narxi (CPL), o'quvchi narxi (CAC), ROI o'zi hisoblanadi |
| **Lid manbalari** | Reklama → Telegram bot havolalari (yaratadi, nusxalaydi, o'chirib qo'yadi, 30 kunlik voronka), botdagi anketa savollarini o'zgartiradi (5l bo'lim). Google Sheets jadvalini ulaydi, ustunlarni moslaydi, «Yangilash» bilan darhol tekshiradi, uzadi |

**Bot:** har kuni soat **9:00** da targetologga qisqa hisobot keladi — kechagi lidlar (manbalar bo'yicha),
oxirgi 7 kun (lid, bog'lanildi %, sinov, to'lov, o'tgan haftaga nisbatan o'zgarish), eng yaxshi 3 kampaniya,
takror va raqamsiz anketalar, jadval xatolari. Istalgan payt: **«📈 Marketing»** tugmasi yoki `/marketing`.

Targetolog ko'rmaydi: lidlarning ism-telefon ro'yxati va lid kartasi, o'quvchilar, to'lovlar, moliya, LTV va foyda,
oyliklar, xodimlar, Quo sozlamalari. Axmadali «Rollar bo'yicha kirish» → «Targetolog» orqali uning ekranini ko'ra oladi.

## 5l. Instagram reklamasi → to'g'ridan-to'g'ri Telegram bot (anketa botda)

Bu usulda Google Sheets kerak emas. Odam Instagram'da reklamani ko'radi → tugmani bosadi → **darhol botga o'tadi** →
«START» → **«📱 Raqamni yuborish»** (bitta bosish) → anketa savollariga tugmalar bilan javob beradi → **lid tayyor**,
sotuv menejeriga darhol vazifa va xabar chiqadi.

> **Nega raqam uchun bitta bosish kerak?** Telegram qoidasi: bot odamning raqamini u o'zi «Raqamni yuborish»
> tugmasini bosmaguncha ko'ra olmaydi. Buni hech qaysi bot chetlab o'ta olmaydi. Qolganini bot o'zi oladi:
> ism, Telegram username, til va **qaysi reklamadan kelgani** (Instagram yoki Facebook, kampaniya, reklama to'plami, reklama).

### 1) Havola yaratish (panel)

Panel → **Lid manbalari** → **«+ Reklama havolasi»** → nom (masalan «Instagram — dekabr»), manba «Instagram» →
**«Havola yaratish»**. Uchta narsa chiqadi:

| Nima | Qayerga qo'yiladi |
|---|---|
| `https://<sizning-domen>/go/abc123` | Meta Ads Manager → reklama → **Website URL** |
| `utm_source={{site_source_name}}&utm_campaign={{campaign.name}}&utm_term={{adset.name}}&utm_content={{ad.name}}` | Meta Ads Manager → reklama → **URL parameters** |
| `https://t.me/<bot>?start=a_abc123` | Instagram bio, stories havolasi, DM — reklama bo'lmagan joylar uchun |

Server https bo'lmasa (`PUBLIC_BASE_URL` yo'q) — faqat t.me havolasi beriladi; unda kampaniya nomini havolaning
o'zida yozing (har reklamaga alohida havola).

### 2) Meta Ads Manager'da

1. Kampaniya maqsadi: **Traffic** (yoki Engagement). Konversiya joyi: **Website**.
2. Reklama (Ad) darajasida: **Website URL** — `/go/...` havolasi. **Call to action** — «Sign up» yoki «Learn more».
3. Shu yerda **URL parameters** maydoniga yuqoridagi `utm_source=...` qatorini qo'ying (panelda nusxa tugmasi bor).
   Meta `{{site_source_name}}` o'rniga `ig` (Instagram) yoki `fb` (Facebook) qo'yadi — bot qaysi biridan
   bosilganini shundan biladi; kampaniya, to'plam va reklama nomlari ham o'zi yoziladi.
4. Bitta havolani hamma reklamalarga qo'yish mumkin — qaysi reklamadan kelgani parametrlardan ajratiladi.

`/go/...` sahifasi bosilishni hisoblaydi va Telegram'ni darhol ochadi (ochilmasa — «Telegram'da ochish» tugmasi).
Meta'ning tekshiruv robotlari bosish hisoblanmaydi.

### 3) Tekshirish

Havolani o'zingiz oching — bot **«✅ Reklama havolasi ishlayapti»** deb javob beradi (xodimlarga anketa chiqmaydi).
Haqiqiy ko'rinishini ko'rish uchun xodim bo'lmagan boshqa Telegram akkauntdan oching.

### 4) Botdagi anketa savollari

Panel → **Lid manbalari** → **«Botdagi anketa»** → **«Savollarni o'zgartirish»**. 8 tagacha savol, har biri:
- **Tugmalar (variantlar)** — odam bitta bosish bilan javob beradi (eng tez, tavsiya qilinadi), 2–8 variant;
- **Matn bilan javob** — odam yozib yuboradi (masalan shtat: «Brooklyn, NY» → NY, vaqt zonasi ham qo'yiladi);
- **Kurs (ro'yxatdan)** — faol kurslar tugma bo'lib chiqadi.

«Lid kartasida qaysi maydonga» — javob lid kartasidagi Kurs / Shtat / Daraja / Maqsad maydoniga ham yoziladi.
Hamma javoblar lid kartasidagi **«Anketa»** blokida savol-javob ko'rinishida turadi.

Raqam bergan, lekin anketani oxirigacha to'ldirmagan odam ham **10 daqiqadan keyin lid bo'ladi** (vazifada
«anketani oxirigacha to'ldirmadi» deb yoziladi), unga 20 daqiqadan keyin bir marta «Davom etish» eslatmasi boradi.
Raqami bazada bor odam kelsa — takror lid yaratilmaydi; yo'qotilgan lid qaytsa — menejerga «qaytdi» vazifasi.

### 5) Marketing'da qayerda ko'rinadi

- **Marketing → «Reklama → Telegram bot»** kartasi: Bosdi → Botga kirdi → Raqam berdi → Anketa to'ldirdi
  (foizlari bilan), yangi lid va takrorlar, har bir havola bo'yicha jadval.
- Manba kesimida bu lidlar **Instagram** yoki **Facebook** bo'lib turadi; Kampaniya / Reklama to'plami / Reklama
  kesimida — Meta'dagi nomlar bilan; **Forma** kesimida — **«Telegram bot»**.
- Lid kartasida (sotuv menejeri): «Anketa — Instagram · sana», kampaniya, reklama, forma «Telegram bot»,
  platforma va hamma javoblar.
- Har kungi 9:00 hisobotida: «Reklama → bot: N bosish → M botga kirdi → K raqam berdi → L anketa to'ldirdi».

## 5q. Botda sinov darsiga o'zi yozilish (anketa → vaqt tanlash, menejersiz)

«Sinov darsi uchun savolnoma» bo'yicha. Yangi odam botga birinchi kirganda (oddiy `/start` yoki reklama havolasi):

| Qadam | Nima bo'ladi |
|---|---|
| 0. Til | Ikki tilda salom va **[🇺🇿 O'zbekcha] [🇷🇺 Русский]** — keyingi hamma xabarlar shu tilda (avtomatik ruscha endi yo'q) |
| 1. Raqam | «📱 Raqamni yuborish» (yoki yozib yuboradi) → lid **«Yangi lid»** bo'lib ochiladi, sotuvga hali vazifa chiqmaydi |
| 2. Kurs | General English · English for Truck Drivers · English for U.S Citizenship · English for Nursing — nomlari ilovadagi kurslar bilan **bir xil** (bitta joydan olinadi). Tanlangandan keyin ro'yxat o'chmaydi, tanlangani ✅; sinov band qilinguncha kursni almashtirsa bo'ladi |
| 3. Daraja | 4 variant (umuman bilmayman … erkin gaplashaman) |
| 4. Shtat | NY, PA, OH, FL / IL, TX, TN / CO, UT / AZ (alohida — yozgi vaqtga o'tmaydi) / CA, WA va **«Boshqa shtat»**. Boshqa shtat yozilsa — bot nomidan taniydi (vaqt zonasi o'zi qo'yiladi); tanimasa — menejerga vazifa |
| 5. Vaqt | O'quvchi **o'z shahri vaqtida** 3–6 ta bo'sh vaqtni ko'radi (kuniga 2 tagacha) va **«Boshqa vaqt kerak»** (menejerga vazifa). Tanlashi bilan vaqt **darhol band** bo'ladi; birov oldinroq olgan bo'lsa — «Bu vaqt band bo'ldi» va yangi ro'yxat |
| 6. Vaziyat | «Ingliz tili qaysi vaziyatda kerak?» — yozadi yoki «O'tkazib yuborish». Javob o'qituvchiga boradi |

Band qilinganda: lid **«Sinov darsi belgilandi»** bosqichiga o'tadi («Bog'lanildi» va «Ma'lumot berildi» o'tgan
hisoblanadi), sotuvchiga «🤖 Bot orqali sinov darsi» xabari, eski «yangi lid» vazifasi yopiladi.

**Bo'sh vaqt qanday topiladi** (hammasi Sozlamalar'da o'zgaradi):
- o'qituvchi profilida shu **yo'nalish** (General, Truck…) va **dars tili** (o'zbekcha/ruscha) belgilangan;
- o'qituvchi profili **to'liq** (`teacher_profile_required` yoqiq bo'lsa);
- vaqt o'qituvchining **ish vaqti** ichida (profil → «Ish smenasi», har kun uchun), boshqa darslar bilan orasida 10 daqiqa;
- o'quvchi vaqti bilan **07:00–22:00**; hozirdan kamida **3 soat** keyin, ko'pi bilan **3 kun** oldinga;
- o'qituvchida o'sha kuni sinovlar soni «Kuniga eng ko'p sinov darsi» (profil, odatda 3) dan kam;
- bir nechta bo'sh o'qituvchi bo'lsa — shu hafta sinovi eng kam bo'lganiga beriladi. Sinov darsi 30 daqiqa.
- 3 kunda topilmasa — 7 kungacha qaraladi. Aniq mos o'qituvchi umuman bo'lmasa — **zaxira**: profilida yo'nalish
  yoki dars tili hali **belgilanmagan** o'qituvchilar ham olinadi (profil to'liqligi talab qilinmaydi), shunda o'quvchi
  baribir vaqtni o'zi tanlaydi. Boshqa yo'nalish belgilangan o'qituvchi zaxirada ham chiqmaydi.
- Shunda ham vaqt bo'lmasa — menejer vazifasida **sababi** yoziladi (masalan «Citizenship yo'nalishi va o'zbek dars
  tili belgilangan o'qituvchi yo'q» yoki «ish vaqti kiritilmagan»).

> **Muhim:** o'qituvchilar profilida **yo'nalishlar, dars tillari va ish vaqti** to'ldirilmasa, bot bo'sh vaqt topa
> olmaydi — o'quvchiga «menejer bog'lanadi» deyiladi va menejerga vazifa chiqadi (lid «Yangi lid»da qoladi).

**O'qituvchiga** karta boradi (o'quvchi telefoni **yo'q**): kurs, daraja, shtat, Toshkent va o'quvchi vaqti,
**[Qabul qildim] [Vaqt to'g'ri kelmaydi]**. Ikkinchisi — menejerga shoshilinch vazifa. 2 soatda javob bermasa —
menejerga eslatma.

**O'quvchiga:** tasdiq xabari va **[Vaqtni o'zgartirish]**; 24 soat oldin «Ertaga darsingiz bor» —
**[Ha, kelaman] [Vaqtni o'zgartirish]** (3 soatda javob bo'lmasa — menejerga «qo'ng'iroq qiling» vazifasi);
1 soat oldin — ilovadagi darsga kirish tugmasi (yoki Zoom havolasi). Vaqt o'zgartirilsa — eski vaqt bo'shaydi,
o'qituvchiga «bekor» xabari boradi. Anketani boshlab tashlab ketgan odam 30 daqiqadan keyin menejerga vazifa bo'ladi.

**«📅 Vaqtlarni qayta ko'rish»** — bo'sh vaqt topilmasa yoki o'quvchi «Boshqa vaqt kerak»ni bosgan bo'lsa ham, botda shu
tugma turadi: o'quvchi keyinroq bosib, yangi bo'shagan vaqtlardan **o'zi** tanlaydi (menejer kutilmaydi). Ilovada
ham («Sinov vaqtini tanlang») shu ishlaydi — menejerga o'tgan bo'lsa ham.

Reklama havolasidan kelganlarda ham shu anketa ishlaydi (eski «Botdagi anketa» savollari o'rniga);
Marketing'dagi «Reklama → Telegram bot» statistikasi o'zgarmaydi.

### Ilovada yangi o'quvchi bosh sahifasi

Anketa to'ldirgan o'quvchi ilovani birinchi ochganda: sinov darsi (vaqtgacha sanoq, **«Vaqtni o'zgartirish»**),
**«Anketangiz»** (kurs, daraja, shtat va vaqt zonasi, dars tili, sinov vaqti va o'qituvchi, «qaysi vaziyatda kerak»),
kursiga mos maqsad, qadamlar (Anketa ✓ → Sinov darsi belgilandi → Qaror → To'liq ilova) va «Sinov darsida nima
bo'ladi». Vaqt hali tanlanmagan bo'lsa — **«Sinov vaqtini tanlang»** tugmasi; ro'yxatda **«Boshqa vaqt kerak»** ham bor.
Pastda — **«Kurslarimiz»** lentasi (5s bo'lim).

### Yoqish / o'chirish

Panel → **Tizim → Sozlamalar** → qoidalar ro'yxati:

| Kalit | Nima |
|---|---|
| `bot_self_booking` | Botda o'zi yozilish. **O'chirilsa** — eski tartib: til tanlash, raqam, menejer vaqt belgilaydi |
| `teacher_profile_required` | Profili to'liq bo'lmagan o'qituvchiga o'quvchi va sinov biriktirilmaydi. O'qituvchilar profilni to'ldirib bo'lguncha vaqtincha **o'chirib** turish mumkin |
| `trial_minutes`, `trial_gap_min` | Sinov davomiyligi (30) va darslar orasidagi tanaffus (10) |
| `trial_min_lead_hours`, `trial_max_days` | Eng erta (3 soat) va eng kech (3 kun) |
| `trial_local_from`, `trial_local_to` | O'quvchi vaqti bilan oraliq (7–22) |

## 5r. Xodim profili — majburiy va ixtiyoriy maydonlar («O'qituvchi profili»)

**Majburiy — faqat 6 ta** (o'qituvchida; boshqa xodimlarda sertifikat yo'q — 5 ta):

1. F.I.Sh. (pasportdagi lotin yozuvida)
2. Tug'ilgan sana
3. Telefon (+998…)
4. Telegram — xodim botga kirgan bo'lsa **o'zi yoziladi**; kirmagan bo'lsa `@username` yoki `t.me/…` havola
5. Sertifikat nusxasi (PDF yoki rasm) — faqat o'qituvchi
6. Profil rasmi (yuz aniq ko'rinsin)

**Qolgan hammasi ixtiyoriy** (til darajasi, ta'lim, tajriba, yo'nalishlar, dars tillari, ish vaqti, pasport,
JSHSHIR, oferta, to'lov rekvizitlari …) — keyinroq to'ldirsa bo'ladi.

- **Saqlash:** majburiy maydonlardan biri bo'sh bo'lsa profil **saqlanmaydi** — «Saqlanmadi. Majburiy maydonlar
  to'ldirilmagan: Telefon, Profil rasmi» kabi aniq xabar chiqadi. Avval rasm va sertifikat faylini yuklang
  (fayl yuklanganda yozilgan matnlar o'chib ketmaydi), keyin «Saqlash».
- **Biriktirish:** 6 ta majburiy maydoni to'liq bo'lmagan o'qituvchiga **o'quvchi ham, sinov darsi ham
  biriktirilmaydi** (panel «majburiy 4/6. Avval to'ldirilsin: …» deb aytadi; bot sinov vaqtini ham unga bermaydi).
  Ixtiyoriy maydonlar bo'sh bo'lsa — to'sqinlik qilmaydi. Bu talabni Sozlamalar → `teacher_profile_required`
  o'chiradi (o'tish davri uchun).
- **Qayerda:** o'zi — chapdagi ism/avatar yoki Ctrl+K → «Mening profilim»; rahbar/administrator —
  **Jamoa → Xodimlar → xodim → «Profil x/6»**. Oynada tepada **«Majburiy ma'lumotlar»** (yulduzcha `*` bilan),
  pastda yopiq **«Qo'shimcha ma'lumotlar (ixtiyoriy)»** bo'limlari: B — malaka, C — dars sozlamalari, D — hujjatlar.
  Majburiylar to'lmaguncha panel tepasida «Majburiy ma'lumotlar to'ldirilmagan (x/6) — To'ldirish» chiqib turadi.
- **D bo'limini** faqat xodimning o'zi, Rahbar, Administrator va Moliya ko'radi. Tahrirlash — o'zi, Rahbar yoki
  Administrator. Fayllar: jpg, png, webp, pdf, 10 MB gacha.
- **Ish smenasi** (ixtiyoriy) — har kun uchun Toshkent vaqtida (masalan `16:00-24:00, 04:00-10:00`). Kiritilmagan
  bo'lsa eski «smena» ishlatiladi; bot sinov vaqtini shu yerdan oladi.


## 5s. O'quvchi dars vaqtini o'zi belgilaydi va ko'chiradi; kurslar katalogi

### Haftalik jadval — o'quvchi o'zi tanlaydi

To'lov tasdiqlangach (o'qituvchi biriktirilgan bo'lsa) o'quvchiga botda **«Dars vaqtlaringizni tanlang»** xabari va
ilova tugmasi boradi. Ilovada (Asosiy'da ko'k banner yoki **Jadval → «Jadvalni o'zgartirish»**):

1. Tepada hafta kunlari (Du … Ya); bosilgan kunning o'qituvchidagi **bo'sh vaqtlari** (har 30 daqiqa, o'quvchi
   shahri vaqtida) chiqadi.
2. Haftasiga necha kun bo'lsa (paketdagi), shuncha kun uchun bittadan vaqt tanlanadi → **«Jadvalni saqlash»**.
3. Darslar shu zahoti yaratiladi, o'qituvchiga xabar boradi. Kimdir oldinroq olgan bo'lsa — «Bu vaqt band bo'ldi»
   va yangilangan ro'yxat.

Keyin jadvalni o'zgartirish ham shu yerda: yaqin **6 soat** ichidagi darslar joyida qoladi, keyingilari yangi
jadvalga o'tadi. Bo'sh vaqt: o'qituvchining **ish vaqti** ichida (profil → «Ish smenasi»), boshqa darslari bilan
ustma-ust emas, o'quvchi vaqti bilan 06:00–23:00. Ko'rsatilgan vaqt kelgusi 2 hafta davomida har hafta bo'sh bo'lishi
shart.

Agar o'quvchi **24 soat** ichida tanlamasa — administratorga eski «Jadval tuzish» vazifasi chiqadi (u panelda tuzadi).

### Bitta darsni ko'chirish — darhol

Jadval → dars → **«Ko'chirish»**: kunlar (Bugun, Ertaga, Ju, Sh …) va bo'sh vaqtlar. Vaqt bosilishi bilan dars
ko'chadi, o'qituvchiga xabar boradi, menejer tasdig'i kerak emas. Qoidalar: darsgacha kamida **6 soat**
(`student_reschedule_min_hours`), paketda ko'pi bilan **3 marta** (`student_reschedules_per_package`), yangi vaqt
**7 kun** ichida. Kech bo'lsa — «Qatnasha olmayman (dars kuyadi)».

| Kalit (Sozlamalar) | Nima |
|---|---|
| `student_self_schedule` | O'quvchi jadvalni va ko'chirishni o'zi qiladi. **O'chirilsa** — eski tartib (administrator tuzadi, ko'chirish so'rov orqali) |
| `self_move_days` | Darsni necha kun oldinga ko'chirish mumkin (7) |
| `schedule_pick_hours` | O'quvchi shu soat ichida tanlamasa — administratorga vazifa (24) |
| `lesson_local_from`, `lesson_local_to` | O'quvchi vaqti bilan dars oralig'i (6–23) |

> **Muhim:** o'qituvchilar profilida **ish vaqti** to'ldirilmasa, o'quvchiga bo'sh vaqt chiqmaydi.

### Kurslar katalogi (o'quvchi ilovasi)

- Yangi o'quvchida (lid) pastki menyuda **«Kurslar»** bo'limi; hamma o'quvchida **Asosiy** pastida «Kurslarimiz»
  lentasi (**«Hammasi»** — to'liq ro'yxat).
- Har kursning **o'z rangi va belgisi** bor (General — ko'k, Truck — to'q sariq, Nursing — firuza, Citizenship —
  ko'k-qizil, Speaking — pushti), kartochkada nomi, qisqa tavsif va 1 dars narxi; o'quvchining o'z kursi —
  «Sizning kursingiz» belgisi bilan birinchi.
- Kurs bosilsa — to'liq sahifa: **Kurs haqida**, **Kimlar uchun**, **Nimalarni o'rganasiz**, **Dastur** (kursga
  e'lon qilingan darslik ulangan bo'lsa — uning modullari va darslar soni), **Qanday o'tadi**, o'qituvchilar soni,
  narx va tugma (lidga — «Bepul sinov darsiga yozilish» yoki «Menejerdan so'rash»; o'z kursida — «Darslikni ochish»).
- Matnlar o'zbek, rus va ingliz tilida tayyor (o'quvchi tiliga qarab chiqadi).

**Matnni o'zgartirish:** Panel → **Tizim → Sozlamalar → Kurslar va narxlar → kurs yonidagi «Katalog»**. Til
(O'zbekcha / Ruscha / Inglizcha) tanlanadi, maydonlar o'zgartiriladi → «Saqlash». Bo'sh qoldirilgan maydonda standart
matn chiqadi. Shu yerda **kurs nomi** (botda, ilovada va panelda bir xil o'zgaradi), belgi, ikki rang va **«Katalogda ko'rsatilmasin»** (kurs ilovadan ham, botdagi anketadan ham olinadi). O'zgartirishni faqat
Rahbar qiladi; Administrator va Moliya ko'radi. Yangi kurs qo'shilsa («Yangi kurs») — uning matnini shu yerda yozing.

## 5k. IP telefoniya — RingCentral

RingCentral ulangach:
- panelda ham, botdagi ilovada ham pastki o'ng burchakda **«Telefon»** tugmasi chiqadi. Lid, o'quvchi yoki kontaktning raqami bosilsa, qo'ng'iroq
  shu oynadan ketadi; kiruvchi qo'ng'iroq ham shu yerda jiringlaydi va kim ekani (lid kartasiga tugma bilan) ko'rinadi;
- har bir qo'ng'iroq lid kartasi va CRM tarixiga o'zi yoziladi: kim, qachon, qancha gaplashdi, yozuvi (bo'lsa). Jurnal har
  daqiqada o'qiladi. Menejerning birinchi qo'ng'irog'i «birinchi aloqa» hisoblanadi, javobsiz kiruvchi qo'ng'iroqqa
  15 daqiqalik vazifa chiqadi, notanish raqamdan qo'ng'iroq — yangi murojaat;
- ulanishdan oldingi 30 kunlik qo'ng'iroqlar faqat tarix sifatida olinadi: ulardan vazifa ham, yangi lid ham ochilmaydi.

**Nima kerak.** RingCentral hisobi, raqam va har bir qo'ng'iroq qiladigan xodimga alohida RingCentral foydalanuvchisi
(login) va unga biriktirilgan **raqamli liniya (Digital Line)**: liniyasiz foydalanuvchi panel telefonidan chiquvchi
qo'ng'iroq qila olmaydi («Your extension is not allowed to make outbound calls with browser»). O'zbekiston raqamlariga qo'ng'iroq uchun hisobda xalqaro qo'ng'iroqlar yoqilgan bo'lsin. Yozuvlar paydo bo'lishi
uchun RingCentral boshqaruvida avtomatik yozib olish (Automatic Call Recording) yoqiladi.

### 1-ilova: qo'ng'iroqlar tarixi va yozuvlar

1. <https://developers.ringcentral.com> → **Super Admin** login bilan kiring → Console → **Register App** → **REST API App**.
2. **Auth**: «JWT auth flow». Ilova — **Private** (faqat o'z hisobingiz uchun).
3. **Security → Application scopes**: `Read Accounts`, `Read Call Log`, `Read Call Recording`.
4. Yaratilgach **Client ID** va **Client Secret** → `.env`: `RINGCENTRAL_CLIENT_ID`, `RINGCENTRAL_CLIENT_SECRET`.
5. Yuqori o'ngda ismingiz → **Credentials** → **Create JWT** (production, shu ilova uchun) → `.env`: `RINGCENTRAL_JWT`.
   JWT ni oddiy xodim yaratsa, faqat o'zining qo'ng'iroqlari ko'rinadi — shuning uchun Super Admin yaratsin.

### 2-ilova: telefon oynasi (panel va botdagi ilova)

1. Yana **Register App** → **REST API App**.
2. **Auth**: «3-legged OAuth flow authorization code» → «Client-side web app, e.g. SPA, Javascript».
3. **OAuth Redirect URI** — ikkita manzil, har biri alohida qatorga:
   - panel uchun: `https://apps.ringcentral.com/integration/ringcentral-embeddable/latest/redirect.html`
   - botdagi ilova uchun: `https://<domen>/app/rc/callback` (tayyor manzil: Panel → Sozlamalar → «IP telefoniya — RingCentral» →
     «Qanday ulanadi» → nusxalash tugmasi)
4. **Scopes**: Call Control, Edit Message, Edit Presence, Internal Messages, Read Accounts, Read Call Log, Read Call Recording,
   Read Contacts, Read Messages, Read Presence, RingOut, SMS, VoIP Calling, WebSocket Subscription.
5. **Client ID** → `.env`: `RINGCENTRAL_WIDGET_CLIENT_ID` (bu ilovada Secret kerak emas).

### Yoqish va tekshirish

1. Serverda: `cd /opt/lisan`, `nano .env` — to'rtta qiymatni yozing, so'ng `bash deploy/update.sh`.
2. Panel → **Sozlamalar** → «IP telefoniya — RingCentral» → **«Ulanishni tekshirish»**. Xato bo'lsa, nima qilish kerakligi
   shu yerda yoziladi.
3. Pastdagi ro'yxatda RingCentral foydalanuvchilarini xodimlarga bog'lang (ismi bir xil bo'lsa o'zi bog'lanadi).
4. Har bir xodim panelda **«Telefon»** ni bosib, o'z RingCentral logini bilan bir marta kiradi va mikrofonga ruxsat beradi.
   Shundan keyin panel ochiq turganda kiruvchi qo'ng'iroqlar ham jiringlaydi.

**Qo'ng'iroq → CRM lidi.** Bazada yo'q raqamdan qo'ng'iroq kelsa (javobsiz bo'lsa ham) yoki siz notanish raqamga qilib,
haqiqatan gaplashsangiz — yangi lid **«Saralanmagan»**ga tushadi. «Qabul qilish» bosilgach, u ikkala sotuv voronkasidagi alohida
**«IP telefoniya»** ustuniga o'tadi (Telegram'dan keyin turadi; nomi va o'rni CRM sozlamalarida o'zgaradi). Ko'tarilmagan chiquvchi
qo'ng'iroq, xodim va o'qituvchi raqamlari lid ochmaydi. RingCentral ulanishidan oldingi qo'ng'iroqlar tarixda ko'rinadi, lekin lid bo'lmaydi.

**Telefon oynasidagi xabarlar:**
- «Web Phone Unavailable» (qizil) — brauzer mikrofonni ko'rmayapti: mikrofon ulang, yozuvni bosib ruxsat bering, F5.
- «Your extension is not allowed to make outbound calls with browser» (sariq) — shu foydalanuvchida raqamli liniya yo'q:
  RingCentral Admin Portal'da unga liniya (Digital Line) qo'shing yoki RingCentral'dan so'rang (odatda pullik).

**Botdagi ilovada (telefonda).** O'sha telefon oynasi botdagi ilovada butun ekranga ochiladi. Birinchi marta:

1. Ilovada **«Telefon»** tugmasi (pastki o'ngda) → **Sign In**. Kirish sahifasi brauzerda ochiladi — Telegram o'z ichida yangi oyna ochmaydi.
2. RingCentral email va parolini yozing → **«Davom etish»** → **1 daqiqa ichida** Telegram'dagi ilovaga qayting: telefon o'zi ulanadi.
   Kechiksangiz, RingCentral bergan bir martalik kod eskiradi — «Sign In» ni qayta bosing.
3. Mikrofonga ruxsat bering. Keyin lid raqami bosilsa, qo'ng'iroq shu oynadan ketadi; **‹** tugmasi oynani yig'adi, suhbat davom etadi.

Parol va token bizning serverga kelmaydi: server faqat bir martalik kodni 10 daqiqagacha saqlab, shu xodimning ilovasiga uzatadi.

Cheklovlari: qo'ng'iroq faqat ilova ochiq turganda ishlaydi va jiringlaydi (Telegram yopilsa, suhbat uzilishi mumkin); RingCentral bu
oynani Chrome, Edge va Firefox uchun kafolatlaydi, telefondagi Telegram ichida ishlashi qurilmaga bog'liq. Shuning uchun zaxira yo'l ham bor:
oyna tepasidagi **«RingCentral ilovasida»** — RingCentral'ning o'z ilovasi shu raqam bilan ochiladi (kiruvchi qo'ng'iroqlar uchun ham o'sha
ishonchli). Mikrofon berilmagan telefonda bu tanlov raqam bosilganda o'zi chiqadi. SIM-kartadan qilingan qo'ng'iroq tarixga yozilmaydi.

Brauzerda «redirect_uri» haqida xato chiqsa — 2-ilovaga ikkinchi manzil qo'shilmagan (yuqoridagi 3-qadam).

**Client Secret va JWT ni chatga, Telegram'ga yoki skrinshotga chiqarmang** — faqat `.env` ga.

## 5t. Suhbat tahlili — har qo'ng'iroqqa ball va tavsiya (API kalitsiz)

Menejer mijoz bilan gaplashib bo'lgach, bir necha daqiqada unga botda tahlil keladi: umumiy ball, davomiyligi, natija,
muloqot balansi («siz 74%, mijoz 26%»), bosqichlar bahosi va bitta aniq tavsiya. Rahbar hamma menejerni bitta joyda ko'radi.

**Qayerda ko'rinadi**

| Joy | Nima bor |
|---|---|
| **CRM → Qo'ng'iroqlar** (panel va ilova) | yetib borilmagan qo'ng'iroqlar, bog'lanish darajasi, suhbat vaqti, o'rtacha ball; menejerlar jadvali; har bir qo'ng'iroq (qidiruv, filtr, saralash) |
| Qo'ng'iroq ustiga bosilsa | ball, 8 ta mezon bo'yicha baho va sababi, tavsiya, e'tirozlar, yozuv va suhbat matni (vaqtiga bosilsa, o'sha joydan eshitiladi) |
| Lid kartasi → Izohlar va tarix | qo'ng'iroq yonida ball va «AI tahlili» |
| Bot, suhbatdan keyin | tahlil menejerning o'ziga keladi |
| Bot, har kuni 09:00 | kechagi ish kuni yakuni: menejerga o'ziniki, rahbarga jamoaniki |

**Botga oddiy gap bilan yozsa ham bo'ladi:** «Rizoiddin bilan suhbatim», «Ризоиддин билан сухбатим», raqamning oxirgi 4 ta soni bilan
«4521 suhbat», «suhbatlarim», «bugungi natijam», «kechagi natija».

**Kim ko'radi.** Sotuv menejeri — faqat o'zinikini; rahbar, moliya va dasturchi — hammasini. Boshqa xodimga rahbar
«Qo'ng'iroqlar va suhbat tahlili» ruxsatini beradi.

### Qanday ishlaydi — o'z serverimizda, kalitsiz va pulsiz

Yozuv hech qayerga yuborilmaydi. Serverda `speech` degan alohida xizmat ishlaydi:

1. **Ovoz → matn.** O'zbek tili uchun tayyor ochiq model (GigaAM Uzbek, 600 mln parametr, MIT litsenziyasi).
2. **Kim gapirdi.** Ikki ovoz ajratiladi. Menejer avval gaplaridan topiladi, so'ng ovozi yodlab olinadi va keyingi suhbatlarda
   ovozidan taniladi. Har suhbatda bu aniqlashib boradi.
3. **Ball.** 8 mezon qoidalar bo'yicha hisoblanadi: qaysi savollar berildi, narx va kurs tushuntirildimi, e'tirozga javob bo'ldimi,
   keyingi qadam kelishildimi, kim qancha gapirdi, gapni bo'lish, ovoz jonliligi.
4. **Sizdan o'rganadi.** Suhbatni ochib, **«Mening bahom»** ga o'z balingizni yozing. 10 ta bahodan keyin tizim qaysi mezon siz uchun
   muhimligini hisoblab, ballni sizning didingizga moslaydi (faqat haqiqatan aniqroq bo'lsa). Qancha ko'p baho — shuncha yaxshi.

**Sinov natijasi** (internetdagi ochiq o'zbekcha yozuvlar telefon sifatiga tushirilib tekshirilgan, haqiqiy sotuv suhbatlari emas):

| Nima | Natija |
|---|---|
| So'z xatosi | aniq o'qilgan gap 9%, erkin gap 12%, Telegram ovozli xabarlari 20% |
| Ayol va erkak suhbati | ovozlar deyarli xatosiz ajraladi (adashish 0,4%) |
| Ikki ayol yoki ikki erkak suhbati | o'rtacha 13% gap adashadi, ovozi juda o'xshash bo'lsa — 30% gacha |
| Ovozi yodlangan menejerni topish | 15 suhbatdan 15 tasida |
| Tezlik | 10 daqiqalik suhbat — 3–4 daqiqa (2 yadro), xotira 1,3 GB |

### Qachon keladi

Hech narsa bosilmaydi, suhbat tugashi bilan o'zi boshlanadi:

1. **«Telefon» oynasidan gaplashilsa**, suhbat tugagan zahoti server yozuvni har 20 soniyada qidiradi. RingCentral'ning o'z ilovasi yoki stol
   telefonidan gaplashilsa — har daqiqada.
2. Yozuv RingCentral'da tayyor bo'lishi bilan tahlil darhol boshlanadi, ro'yxatda «Tahlil qilinmoqda» ko'rinadi.
3. Matnga aylantirish suhbat uzunligining uchdan biricha vaqt oladi: 3 daqiqalik suhbat — 1 daqiqa atrofida, 10 daqiqalik — 3–4 daqiqa.
   Bir vaqtda bir nechta suhbat tugasa, navbat bilan ishlanadi.
4. Tayyor bo'lgach, menejerga botda xabar keladi.

45 soniyadan qisqa, yozib olinmagan yoki javobsiz qo'ng'iroq tahlil qilinmaydi.

### Yoqish

1. **Yozib olish yoqilgan bo'lsin** — busiz tahlil ham bo'lmaydi. RingCentral Admin Portal → **Phone System** → **Company Call Handling**
   (eski ko'rinishda: Auto-Receptionist → General Settings) → **Call Recording** → **Enable Automatic Call Recording** → menejerlar raqamlarini
   tanlang. Shu yerda mijoz eshitadigan ogohlantirish (Announcement) ham sozlanadi. RingCentral yordam sahifasida avtomatik yozish
   **Advanced va Ultra** tariflarida bor deyilgan: tugma ko'rinmasa, tarifni tekshiring. Yozuvlar RingCentral'da 90 kun turadi.
2. **Xodimlar bog'langan bo'lsin.** Panel → Sozlamalar → «RingCentral foydalanuvchilari → xodimlar».
3. Serverda `bash deploy/update.sh`. Birinchi safar nutq modeli (taxminan 625 MB) o'zi yuklanadi — bir necha daqiqa. Holati:
   Panel → Sozlamalar → **AI suhbat tahlili**.

`.env` ga hech narsa yozilmaydi. Tahlil yoqilgan paytdan keyingi suhbatlardan boshlanadi. Eskisini tahlil qilish uchun qo'ng'iroqni ochib,
«AI tahlil qilish» ni bosing.

### Menejer kim?

Ba'zi suhbatda (menejer ismini aytmasa, ovozi hali yodlanmagan bo'lsa) tizim kim menejer ekanini bilmaydi va taxmin qilmaydi:
ro'yxatda va botda **«Menejer kim?»** chiqadi. Suhbatni ochib, to'g'ri ovozni tanlang: ball shu zahoti hisoblanadi, ovoz esa yodlab olinadi.
Noto'g'ri tanlangan bo'lsa — «Menejer va mijoz almashib qolgan».

Birinchi haftada menejerlardan suhbatni «Assalomu alaykum, men …, Lisan Academy'dan» deb boshlashni so'rang: ovozlar shundan tez o'rganiladi.

### Sozlamalar

| Sozlama | Odatda |
|---|---|
| Yangi suhbatlar | o'zi tahlil qilinadi (yoki faqat qo'lda bosilganda) |
| Kimning suhbatlari | faqat sotuv menejerlari |
| Eng qisqa suhbat | 45 soniya — bundan qisqasi tahlil qilinmaydi |
| Yodlangan ovozlar | xodimlar ro'yxati; keraksizini o'chirish mumkin |

### Ball qanday chiqadi

Ehtiyojni aniqlash 20, kurs va narxni tushuntirish 15, e'tirozlar bilan ishlash 15, tanishuv 10, keyingi qadam 10, muloqot ohangi 10,
nutq aniqligi 10, muloqot balansi 10. Suhbatda o'rni bo'lmagan mezon (masalan, e'tiroz bo'lmagan) hisobga kirmaydi. Bahongizdan
o'rganilgach, bu vaznlar o'zgaradi.

- Tizim **so'z va iboralarni taniydi, gapning ma'nosini odamdek tushunmaydi**. Kinoya, uzoq hikoya yoki noodatiy javobni noto'g'ri baholashi mumkin.
- Tavsiya tayyor matnlardan tanlanadi, har suhbatga maxsus yozilmaydi.
- Telefon yozuvida matn xato chiqishi mumkin. Birinchi haftada bir nechta suhbatni o'zingiz eshitib solishtiring.
- Ball — murabbiylik uchun. Faqat shunga qarab jarima yoki oylik belgilamang.

### Server yetadimi

`speech` past ustuvorlikda, ko'pi bilan 2 yadro va 3 GB xotira bilan ishlaydi, shuning uchun bot va video darslarga xalaqit bermaydi. Suhbatlar
navbat bilan ishlanadi. Kuniga 5–6 soatgacha suhbat 4 yadroli serverda bemalol tahlil bo'ladi. Butunlay o'chirish: `.env` ga `SPEECH_URL=` (bo'sh) yozing,
`docker compose stop speech` va `docker compose up -d bot`.

### Ixtiyoriy: Claude bilan tahlil (pullik, kalit kerak)

Tavsiyalar har suhbatga maxsus yozilishini xohlasangiz, `.env` ga ikkita kalit qo'yiladi:

```
ELEVENLABS_API_KEY=...
ANTHROPIC_API_KEY=...
```

- ElevenLabs (matnga aylantiradi): elevenlabs.io → **Developers → API Keys → Create Key** → ruxsat **Speech to Text**.
- Claude (baholaydi): platform.claude.com → **API Keys → Create Key**, **Billing** da mablag'.

So'ng `bash deploy/update.sh` va Panel → Sozlamalar → **AI suhbat tahlili** da usulni tanlang. Odatda oyiga 50 soat yozuvdan keyin to'xtaydi (limit
o'sha yerda). Kalit yoki hisobda muammo bo'lsa, rahbarga bir marta xabar keladi va har 30 daqiqada qayta urinib ko'riladi.

### Qonun va maxfiylik

- AQShning ba'zi shtatlarida (masalan, Kaliforniya, Florida, Pensilvaniya) suhbatni yozish uchun **ikkala tomonning roziligi** kerak.
  RingCentral'dagi yozish ogohlantirishini yoqib qo'ying yoki suhbat boshida ayting.
- **Ovoz izi** (ovozni tanish uchun raqamlar qatori) faqat xodimlarniki saqlanadi, mijozniki hech qachon. Ba'zi shtatlarda
  (masalan, Illinoys, Texas) ovoz izi uchun odamning yozma roziligi kerak: menejerlarga ayting va roziligini oling. Istalgan payt Sozlamalardan o'chiriladi.
- O'z serverimizda ishlaganda yozuv tashqariga chiqmaydi. Claude usuli tanlansa, yozuv ElevenLabs'ga, matn Anthropic'ka yuboriladi. `/privacy` sahifasida yozilgan.

## 5u. Ovozli yordamchi — telefonga o'zi javob beradi (ElevenLabs)

Xodim ko'tara olmagan qo'ng'iroqqa sof o'zbek tilida javob beradi: kurs, narx, chegirma va sinov darsini tushuntiradi, ismi, shtati,
qaysi kurs va qachon qo'ng'iroq qilishni so'raydi. Suhbat tugagach, ko'pi bilan yarim daqiqada:

- mijoz Voronkada **Saralanmagan**ga lid bo'lib tushadi (raqami tanish bo'lsa, eski lidiga yoziladi);
- lid kartasida va «Qo'ng'iroqlar» da suhbatning qisqasi, to'liq matni va yozuvi turadi;
- sotuvga **qayta qo'ng'iroq vazifasi** qo'yiladi, muddati mijozning o'z vaqti bo'yicha kunduzga to'g'rilanadi. O'qiyotgan o'quvchi bo'lsa,
  vazifa administratorga boradi.

Reklama yoki adashgan qo'ng'iroqdan lid ochilmaydi. Yordamchining suhbatlari menejerlar reytingiga qo'shilmaydi.

### Tezligi va modeli

«v3 Flash» degan model ElevenLabs'da yo'q. O'zbekchani biladigan eng tez model — **Eleven v4 Turbo**, u tanlab qo'yilgan. Flash v2.5
o'zbekchani bilmaydi. Suhbat to'liq ElevenLabs'ning o'zida ketadi, bizning server orada turmaydi, shuning uchun kechikish qo'shilmaydi.
Haqiqiy tezlikni «Gaplashib ko'rish» oynasi o'lchab ko'rsatadi.

### Nima kerak va qancha turadi

| Nima | Kimdan | To'lov |
|---|---|---|
| Suhbat daqiqasi | ElevenLabs hisobi | tarifdagi daqiqalardan keyin daqiqasi taxminan $0.08, ustiga til modeli haqi. Aniq narx: elevenlabs.io/pricing/agents |
| Yordamchining raqami | Twilio | raqam oyligi va kiruvchi daqiqa |
| Qo'ng'iroqni uzatish | RingCentral | uzatilgan daqiqa uchun haq olishi mumkin |

Xarajat chegarasi panelda: bitta suhbat necha daqiqa va kuniga nechta qo'ng'iroq.

### Yoqish

1. elevenlabs.io da hisob oching → **Developers → API Keys → Create Key**. Kalitga cheklov qo'ysangiz, agentlar va ovozlarga yozish ruxsati
   bo'lsin. Kalitni hech kimga yubormang, chatga ham yozmang.
2. Serverda:

   ```
   cd /opt/lisan
   nano .env                  # ELEVENLABS_API_KEY=kalit
   bash deploy/update.sh
   ```

3. Panel → **Sozlamalar → Ovozli yordamchi → «Yordamchini yaratish»**. ElevenLabs saytida hech narsa sozlash shart emas.
4. **«Gaplashib ko'rish»** — mikrofon orqali mijozdek gaplashasiz. Oxirida lidga nima yozilishi ko'rinadi (sinovdan lid ochilmaydi).
   Ovozi yoqmasa, **Ovozi** ni bosib boshqasini tanlang.
5. **Raqam:** Twilio'dan bitta AQSh raqami oling. ElevenLabs → **Channels → Telephony → Import number → From Twilio** (raqam, Account SID, Auth Token).
   Keyin panelda **«Raqam ulash» → «Ulash»** va shu raqamga qo'ng'iroq qilib tekshiring.
6. **RingCentral:** Admin Portal → raqam egasi (User yoki Call Queue) → **Call Handling & Forwarding** → yordamchining raqamini qo'shing,
   bir necha marta jiringlagandan keyin unga o'tadigan qiling. Mijozlar avvalgi raqamingizga qo'ng'iroq qilaveradi.

Shundan keyin tartib shunday: avval xodimlar telefoni jiringlaydi, hech kim ko'tarmasa, yordamchi javob beradi. RingCentral'dagi «javobsiz»
qator va uning vazifasi yordamchi javob bergan bo'lsa o'zi yopiladi. Vaqtincha o'chirish: RingCentral'da shu uzatishni o'chiring.

### Nimani biladi

Kurslar, narxlar, chegirmalar va darslar tartibini platformadan oladi, narx o'zgarsa, ko'pi bilan 10 daqiqada o'zi yangilanadi. Platformada
yo'q narsani (ish vaqti, to'lov usullari, ko'p beriladigan savollar) **Qo'shimcha ma'lumot** ga yozing. Bilmaganini to'qimaydi: «xodimimiz
aniq aytadi» deb, savolni vazifaga yozib qo'yadi. Suhbatni xodimga ulab bermaydi, qayta qo'ng'iroq va'da qiladi.

### Bilib qo'ying

- Birinchi gapida sun'iy intellekt ekani va suhbat yozib olinishi aytiladi. Bu ElevenLabs shartlarida va ba'zi shtatlar qonunida talab qilinadi,
  shuning uchun panelda o'chirib bo'lmaydi.
- Faqat **kiruvchi** qo'ng'iroqqa javob beradi. Sun'iy ovoz bilan odamlarga o'zi qo'ng'iroq qilish uchun AQShda (TCPA) oldindan rozilik kerak.
- O'zbekcha nutqni tanish hali mukammal emas: shovqinda yoki shevada ism va raqamni xato eshitishi mumkin. Raqam baribir telefonning o'zidan olinadi.
- Yozuv ElevenLabs'da 90 kun saqlanadi, matni bizda doim qoladi. `/privacy` sahifasida yozilgan.
- Mablag' tugasa yoki kalit ishlamay qolsa, sabab Sozlamalardagi shu bo'limda ko'rinadi, `doctor` ham aytadi.

## 5k-1. IP telefoniya — Quo (RingCentral o'rniga, ixtiyoriy)

Quo (avvalgi nomi OpenPhone) ulangach har bir qo'ng'iroq lid kartasiga o'zi yoziladi: kim, qachon, qancha
gaplashdi, yozuv, Quo'ning qisqa xulosasi va suhbat matni. Menejerning birinchi qo'ng'irog'i «birinchi aloqa»
hisoblanadi (javob tezligi shundan o'lchanadi), javobsiz kiruvchi qo'ng'iroqqa esa 15 daqiqalik vazifa chiqadi.

1. Quo → **Settings → API** → «Generate API key». Serverdagi `.env` ga: `QUO_API_KEY=...`
2. Quo → **Settings → Webhooks** → «Create webhook»: URL `https://<domen>/webhooks/quo`, hodisalar:
   `call.completed`, `call.recording.completed`, `call.summary.completed`, `call.transcript.completed`.
3. Webhook ochilgach uning **Signing secret** ini `.env` ga: `QUO_WEBHOOK_SECRET=...`, so'ng
   `docker compose up -d`.
4. Panel → **Sozlamalar** → «IP telefoniya — Quo» → **«Ulanishni tekshirish»**. Quo foydalanuvchilari
   chiqadi — har birini xodimga bog'lang (ismi bir xil bo'lsa o'zi bog'lanadi).
5. Quo'dagi webhook sahifasida «Send test event» bosing — panelda «Oxirgi hodisa» yangilanadi.

Kalitlarni chatga yoki boshqa joyga yozmang — faqat serverdagi `.env` ga.

## 5m. CRM bo'limi — o'zimizning voronka (amoCRM'siz)

CRM — platformaning alohida bo'limi, amoCRM'ga ulanmaydi va unga bog'liq emas. Hamma lid, kontakt, yozishma,
vazifa va izoh shu serverdagi bazada (kunlik backup'ga kiradi). Tuzilishi amoCRM'dagidek: **Call-Center (UZB)** va
**Call-Center (RUSS)** voronkalari, o'sha bosqichlar (Saralanmagan → Instagram → Telegram → IP telefoniya → Yangi lead → … →
To'lov qildi / Rad etildi) va o'sha maydonlar (kurs, manba, sinov darsi, o'qituvchi, to'lov, rad etish sababi…).
Bulardan tashqari ikkita maxsus voronka bor (yangi lidlar ularga tushmaydi):

**O'qiyotgan o'quvchilar** — bosqichlar: Yangi o'quvchi → O'qiyapti → Paket tugayapti → To'lov kutilmoqda →
Muzlatilgan → Kursni tugatdi / Ketib qoldi. Kartalarni hech kim qo'lda ochmaydi: o'quvchi to'lov qilib faol bo'lishi
bilan (5 daqiqa ichida) karta o'zi ochiladi — sotuv lididagi kurs, ustoz, jadval va mas'ul menejer bilan. Keyin
o'quvchi holatiga qarab karta o'zi suriladi: birinchi darsi o'tgach — «O'qiyapti», to'langan darslari 2 ta yoki
kam qolsa — «Paket tugayapti», to'lov qilsa — yana «O'qiyapti», to'xtatilsa — «To'lov kutilmoqda», muzlatilsa —
«Muzlatilgan», yo'qotilsa yoki o'chirilsa — «Ketib qoldi». Xodim kartani qo'lda boshqa bosqichga qo'ysa — keyingi
holat o'zgarishigacha shu yerda turadi. Sotuv menejerlari ham ko'radi (uzaytirish va qayta to'lov uchun).

**O'qituvchilar** — o'qituvchi qidirish va ishga olish: Yangi nomzod → Suhbat belgilandi → Namunaviy dars →
Hujjatlar va profil → Ishga olindi / Rad etildi. Faqat rahbar, Umida, administrator va dasturchi ko'radi
(sotuvchilarga ko'rinmaydi). Kartada «O'qituvchi nomzodi» bo'limi: yo'nalishlari (4 kurs), darajasi/sertifikati,
tajribasi, dars tillari, suhbat va namunaviy dars vaqti (shu bosqichlarga o'tishda majburiy), qayerdan topilgani,
rezyume havolasi, rad etish sababi (rad etishda majburiy). Nomzod **«Ishga olindi»**ga o'tkazilsa — platformada
o'qituvchi profili o'zi ochiladi (yo'nalishlari, dars tillari va tajribasi yozilgan holda) va botga kirish havolasi
chiqadi: havolani o'qituvchiga yuborasiz, u botga kirib profilining majburiy maydonlarini to'ldiradi. Shu telefon
raqamli o'qituvchi avvaldan bo'lsa — yangisi ochilmaydi, karta o'shanga bog'lanadi.

Ikkala voronka **Voronka** sahifasining tepasidagi tablarda. CRM sozlamalarida ularning bosqich nomi va rangini
o'zgartirish mumkin (bosqich kodlari o'zgarmaydi), keraksiz bo'lsa — yashirish (qayta yaratilmaydi). «Sotuv
hisoboti» faqat sotuv voronkalari bo'yicha.

Panelda **CRM** guruhi:

| Bo'lim | Nima qiladi |
|---|---|
| **Voronka** | kanban: lidni sudrab bosqichga o'tkazish, filtr (menejer, kurs, manba, «Meniki»; «Filtr» tugmasida — kanal, vazifa holati, kelgan vaqti, o'qilmagan), saralash, qidiruv; «Saralanmagan» ustunida **hamma yangi lidlar** — **Qabul qilish** / rad etish yoki kerakli ustunga sudrash |
| **Lid kartasi** | bosqichlar, maydonlar (o'zgarish tarixga yoziladi), kontakt, **chat** (mijozga javob shu yerdan), vazifalar, izohlar va qo'ng'iroqlar tarixi va **«Platforma»** bo'limi (pastda) |
| **Chatlar** | Telegram biznes akkaunt, bot (kurs so'rovlari), Instagram va Messenger yozishmalari; «O'qilmagan» filtri |
| **Kontaktlar** | telefon, Telegram, email; bir odamning hamma lidlari |
| **Sotuv hisoboti** | rahbar bosh sahifasidagi «Sotuv» ko'rsatkichining o'zi (5v-bo'lim); voronka, konversiya, menejerlar, manbalar, kurslar, rad sabablari, qarzdorlar, qotib qolgan lidlar |
| **CRM sozlamalari** | bosqichlar (nomi, rangi, tartibi), yangi voronka, karta maydonlari (variantlar, majburiylik), **Lid manbalari** |

Qoidalar amoCRM'dagidek: «Rad etildi»ga — sabab, «Guruh linki yuborildi»ga — havola so'raladi (CRM sozlamalari →
Karta maydonlari → «Majburiy»da o'zgartiriladi); «Saralanmagan»ga qo'lda o'tkazilmaydi; lid yopilsa ochiq vazifalari ham
yopiladi. Bir telefon / Telegram / Instagram'dan qayta murojaat kelsa — yangi lid ochilmaydi, ochiq lidga
«Takroriy murojaat» izohi yoziladi.

### Lidlar qayerdan keladi

**Har bir yangi lid avval «Saralanmagan»ga tushadi** — manbasidan qat'i nazar. Xodim «Qabul qilish»ni bossa, lid unga
biriktiriladi va quyidagi jadvaldagi ustunga o'tadi. Odam **botda kursni tanlab, sinov vaqtini o'zi belgilasa ham** lid qabul
qilinguncha shu yerda turadi (kartasida sinov sanasi ko'rinadi), «Qabul qilish» bosilgach — «Sinov darsi belgilandi»ga o'tadi;
to'lov qilsa yoki rad etilsa — o'zi yopiladi. Ochiq lidi bor odam qayta yozsa — lid o'z ustunida qoladi, xabar unga qo'shiladi.
Lekin u **ilovadagi kurs sahifasidan so'rov yuborsa** — ikkinchi lid ochilmaydi, o'sha lidning o'zi «Saralanmagan»ga qaytadi; qabul
qilinsa — oldingi ustuniga (menejeri o'zgarmaydi).

| Manba | Qanday ulanadi | Qabul qilingach |
|---|---|---|
| Telegram bot va reklama havolalari (/go) | o'zi ishlaydi (5l) | anketa javoblari, kampaniya, reklama bilan; manbaga qarab Instagram / Telegram bosqichi |
| **Ilovadagi kurs sahifasi → «Menejerdan so'rash»** | o'zi | Telegram bosqichi; savol lid chatida, javobingiz odamga bot orqali boradi, uning javobi ham shu chatga qaytadi (yordam murojaati ochilmaydi) |
| Google jadval (Instagram/Facebook lid formalari) | Lid manbalari → jadval (5j) | Instagram bosqichi |
| Platformada qo'lda qo'shilgan lid | o'zi | platformada sinov belgilansa / o'tsa / to'lasa — lid ham o'sha bosqichga suriladi (faqat oldinga) |
| **Telegram biznes akkaunt** (Whatcrm o'rniga) | quyida 1-qadam | Telegram bosqichi; yozishma lid kartasida, javob paneldan |
| **Instagram Direct, Messenger, Meta lid formalari** | quyida 2-qadam | Instagram bosqichi |
| **Sayt formasi, Tilda, Make / Zapier** | quyida 3-qadam | manbaga qarab (utm_source=instagram → Instagram) |
| **Qo'ng'iroqlar (IP telefoniya)** | 5k | **IP telefoniya** bosqichi; har qo'ng'iroq lid tarixida |
| Qo'lda | Voronka → «Yangi lid» | bosqich tanlanmasa — Saralanmagan |

Rus tilidagi murojaatlar (bot tili, Telegram tili yoki formadagi `lang=ru`) — **RUSS** voronkasiga tushadi.

**Menyu soddalashtirildi (bitta joyda — bitta ish):**

| Avval | Endi |
|---|---|
| «Vazifalar» + «CRM vazifalari» | bitta **Jamoa → Vazifalar**: platforma vazifalari va lid (CRM) vazifalari birga, muddati o'tganlari tepada. Filtrlar: Hammasi / Qizil / Muddati o'tgan / Lidlar; lid vazifalarida «Meniki / Hammasi» va «Bajarilganlar». Lid vazifasidagi **«Lid kartasi»** Voronkadagi kartani ochadi |
| «Platforma lidlari» | olib tashlandi — hammasi **Voronka**da. Lid kartasining **«Platforma»** bo'limida: holat, «Qo'ng'iroq natijasi», «Sinov darsi» (shtat so'raladi — vaqt mijoz zonasida), «Sinov natijasi», «Kursga yozish», «Havola», «Boshqa menejerga», «O'quvchi kartasi». Platformada hali yo'q lid uchun — «Platformaga qo'shish» |
| «Mashq va materiallar» | olib tashlandi — dars, material va mashqlar **Ta'lim → Kurslar** ichida yaratiladi. Eski shaxsiy uyga vazifalar kerak bo'lsa — Kurslar sahifasining pastidagi «eski «Mashq va materiallar»» havolasi |

Eski havolalar (masalan, botdagi «Vazifalar» tugmasi yoki saqlangan `?tab=leads`) o'zi yangi joyga ochiladi.

**«Bog'lanib bo'lmadi» — qayta qo'ng'iroq vaqti.** Avval vazifa har doim «2 soatdan keyin» qo'yilardi: Toshkentda 10:00
da lid kelsa, 12:00 — Nyu-Yorkda tungi 2:00. Endi vaqt **mijozning kunduzi (9:00–21:00)** ga suriladi:
shtat ma'lum bo'lsa — o'sha shtat vaqti; faqat AQSh raqami bo'lsa — sharqiy va g'arbiy qirg'oqning ikkalasida ham
kunduz bo'lgan vaqt (masalan, Nyu-York 12:00 = Los-Anjeles 9:00); +998 raqam — Toshkent. Menejerning smenasi
yozilgan bo'lsa, imkon qadar smena ichiga ham tushiriladi. Vazifa matnida «Mijoz vaqti bilan: …» yoziladi.
Yangi murojaat kelganda mas'ul menejerga (yo'q bo'lsa — hamma sotuvchilarga) botda xabar boradi.

### 1. Telegram biznes akkaunt (akademiyaning Telegram akkaunti chatlari)

1. Botda biznes rejimi yoqilsin (bir marta): **@BotFather** → `/mybots` → botimiz → **Bot Settings → Secretary Mode → Turn on** (eski Telegram'da bu tugma «Business Mode» deb atalardi).
   Bot bilan ishlaydigan server yangilangan bo'lsin (`sudo bash deploy/update.sh`) — u biznes xabarlarini qabul qiladi.
2. Akademiya akkauntida **Telegram Premium** bo'lsin (Telegram Business shuni talab qiladi).
3. Telegram → **Sozlamalar → Telegram Business → Chat-botlar** → botimiz manzilini yozing (CRM sozlamalari →
   Lid manbalari kartasida ko'rsatilgan) → «Hamma shaxsiy chatlar» va **«Xabarlarga javob berish»** ruxsatini yoqing.
4. Tamom: kartada «ulangan» chiqadi. Keyingi xabardan boshlab har bir yozgan odam «Saralanmagan»ga tushadi,
   telefondan berilgan javoblar ham yozishmaga qo'shiladi, menejer paneldan javob yozadi (mijozga akkaunt nomidan boradi).

**Bir nechta akkaunt** (masalan, ikkita support akkaunt): har birida 3-qadamni qiling — bitta bot hammasiga xizmat
qiladi. Kartada har bir akkaunt alohida ko'rinadi (✅ ulangan / ⛔ uzilgan), javob har doim mijoz yozgan akkaunt
nomidan ketadi (lid kartasidagi chat sarlavhasida qaysi akkaunt ekani yozilgan). Bitta akkaunt uzilsa, qolganlari
ishlayveradi.

**Qaysi chat lid bo'ladi (shaxsiy chatlar CRM'ga tushmasin):**

1. **Avtomatik chiqariladi:** platformadagi xodimlar (o'qituvchi, administrator, sotuvchi va boshqalar), hozir
   o'qiyotgan o'quvchilar va ulangan akkauntning o'zi. Ular yozsa — lid ochilmaydi. (Yo'qotilgan o'quvchi qaytib yozsa — lid.)
   Avval tushib qolgan shunday chatlar «Saralanmagan»dan o'zi olib tashlanadi.
2. **«Shaxsiy chat» tugmasi:** «Saralanmagan»dagi murojaat kartasida — bosilsa, lid o'chadi va shu odamdan keyingi
   xabarlar ham CRM'ga tushmaydi (do'st, oila, hamkor).
3. **Reklama so'zlari (ixtiyoriy):** CRM sozlamalari → Lid manbalari → Telegram kartasi → «Qaysi chatlar lid bo'ladi».
   So'zlar yozilsa (masalan, Instagram reklamasidagi tayyor xabar: «kurs haqida», «narxi»), **yangi** suhbat faqat
   shu so'zlardan biri bo'lsa lid bo'ladi. Boshlangan suhbatning keyingi xabarlari so'zsiz ham tushadi. Bo'sh — hamma yangi yozgan lid.
4. **Telegram'ning o'zida:** Sozlamalar → Telegram Business → Chat-botlar → **«Hamma shaxsiy chatlar, quyidagilardan
   tashqari» (All 1-to-1 Chats Except…)** → **Exclude: Existing Chats** (eski chatlar — o'qituvchi, o'quvchi, tanishlar — botga
   umuman ko'rinmaydi) va xohlasangiz **Contacts** (telefoningizdagi kontaktlar). Shunda faqat yangi yozgan
   notanish odamlar (Instagram reklamasidan kelganlar) CRM'ga tushadi.

Whatcrm'ni shundan keyin o'chirsa bo'ladi.

### 2. Instagram Direct — bitta token bilan

Akademiya Instagram'iga yozganlar CRM → Chatlar'ga tushadi, javob paneldan ketadi. **Facebook sahifasi, sahifa tokeni va
Graph API Explorer kerak emas.** Kompyuter brauzerida, Meta ilovasining admini qiladi (~10 daqiqa).

**A. Telefonda, akademiya Instagram'ida**
1. Akkaunt **Professional (Biznes yoki Kreator)** va **ochiq (public)** bo'lsin.
2. Sozlamalar → **Сообщения и ответы на истории** → **Инструменты для сообщений / Подключенные инструменты** →
   **«Разрешить доступ к сообщениям»** (Allow access to messages) ni yoqing. Busiz xabarlar umuman kelmaydi.

**B. Meta ilovasida token olish**
1. developers.facebook.com → **Мои приложения** (My Apps) → `Lisan Platforma`. Tepada qizil ogohlantirish bo'lsa — avval uni
   bajaring (pastdagi jadval, «API access blocked»).
2. Chap menyu → **Instagram → API setup with Instagram login**. Menyuda Instagram bo'lmasa: **Сценарии использования**
   (Use cases) → «Manage messaging & content on Instagram» ni qo'shing → **Настроить** (Customize).
3. Ruxsatlarda `instagram_business_basic` va `instagram_business_manage_messages` qo'shilgan bo'lsin.
4. **Generate access tokens** → **Add account** → akademiya Instagram'i bilan kiring → xabarlarga ruxsatni **yoqilgan** qoldiring →
   akkaunt yonidagi **Generate token** → tokenni nusxalang.
5. O'sha sahifaning tepasida **Instagram app secret → Show** → nusxalang (bu «App settings → Basic» dagi App secret'dan boshqa).

**C. Serverga yozish** (PowerShell'dan `ssh` bilan; token va secret'ni chatga yubormang)
```
nano /opt/lisan/.env
INSTAGRAM_TOKEN=IGAA...
INSTAGRAM_APP_SECRET=...
```
Ctrl+O, Enter, Ctrl+X → `cd /opt/lisan && bash deploy/update.sh`. Oxirgi tekshiruvda
**«Instagram Direct: @… ulandi, token … gacha»** chiqadi. Qolganini server o'zi qiladi: akkauntni taniydi, xabarlarga obuna
bo'ladi, tokenni har hafta uzaytiradi (qo'lda yangilash shart emas), uzilib qolsa rahbar va dasturchiga Telegram'da yozadi.

**D. Xabarlar darhol kelishi uchun (webhook)** — busiz ham ishlaydi, faqat ~1 daqiqa kechikadi
1. Panel → CRM sozlamalari → Lid manbalari → **Instagram Direct** kartasi → «Xabarlar darhol kelishi uchun» → Callback URL va
   Verify token'ni nusxalang.
2. Meta ilovasi → o'sha sahifa → **Configure webhooks** → ikkalasini qo'ying → **Verify and save** → **messages** ni yoqing.
3. Ilovani **Live** (Опубликовано) qiling. **Privacy policy URL:** `https://<server>/privacy`, **User data deletion:**
   `https://<server>/privacy#delete` (sahifa tayyor; matnini bir o'qib chiqing).

**E. Sinov:** boshqa (ilovaga aloqasi yo'q) Instagram akkauntdan akademiyaga yozing → 1–2 daqiqada CRM → Chatlar'da chiqadi →
paneldan javob yozing → javob Instagram'ga boradi. Kartadagi **«Tekshirish»** tugmasi har qadamni ✅/❌ bilan ko'rsatadi.

**Bilib qo'ying**
- Ulangan paytdan **oldingi** yozishmalar olib kelinmaydi. Ulanish uzilib qolgan paytda yozganlar esa yo'qolmaydi — tiklangach
  server ularni o'zi o'qib oladi.
- Instagram qoidasi: dasturdan javob faqat mijoz yozganidan keyin **24 soat** ichida ketadi. Keyin chat o'rnida «Instagram'da
  ochish» tugmasi chiqadi — ilovaning o'zidan yozsa bo'ladi, u yozishmaga ham qo'shiladi.
- Rasm va ovozli xabar matn bo'lib ko'rinadi («📎 Rasm»), o'zini Instagram'da oching. Uzun javob bir nechta xabar bo'lib ketadi.
- Tanish odam yozsa — kartasida «Shaxsiy chat»: keyingi xabarlari CRM'ga tushmaydi.

| Nima chiqdi | Nima qilish kerak |
|---|---|
| «API access blocked» | Meta ilovani to'xtatgan. developers.facebook.com → ilova → tepadagi ogohlantirish (Alerts / «Требуемые действия») → akkauntni tasdiqlang yoki «Запросить проверку». Blok ochilmaguncha hech qaysi token ishlamaydi |
| «Instagram tokeni eskirgan yoki bekor qilingan» | B-4 dan yangi token oling (Instagram paroli almashsa ham token bekor bo'ladi) → `.env` → `bash deploy/update.sh` |
| «Xabarlarga ruxsat yo'q» | A-2 yoqilmagan yoki token olishda xabarlarga ruxsat berilmagan — yoqib, tokenni qayta oling |
| «Webhook imzosi mos kelmadi» | `INSTAGRAM_APP_SECRET` o'rniga boshqa secret yozilgan — B-5 dagisini yozing |
| Add account'da «Insufficient developer role» | Ilova → **App roles → Roles → Add people → Instagram Tester** → akademiya username'i; keyin Instagram → Настройки → **Разрешения для сайтов → Приложения и сайты → Приглашения для тестировщиков** → qabul qiling |
| O'zingizning akkauntingizdan keladi, begonalardan kelmaydi (yoki «Ba'zi suhbatlarni Meta ko'rsatmadi») | Meta ilovani tekshiruvdan o'tkazishni so'rayapti — pastdagi App Review |

**App Review (faqat yuqoridagi oxirgi holatda).** Ilova → App Review → **Permissions and features** →
`instagram_business_basic` va `instagram_business_manage_messages` → **Request advanced access**. Tayyor matnlar:
- *instagram_business_basic:* "Our app is an internal CRM used only by the staff of Lisan Academy, an online English school. We use
  this permission to read the ID and username of our own Instagram professional account, so that staff can see which account is
  connected and incoming messages are matched to it."
- *instagram_business_manage_messages:* "People ask about our English courses in Instagram Direct. Our CRM shows these conversations to
  our staff, and staff reply from the CRM within 24 hours. Every reply is typed by a person; we do not send bulk or automated
  messages. Messages are used only to answer the person and can be deleted on request (see our privacy policy)."
- *Video (1–2 daqiqa, ekranni yozib oling, tugmalar inglizcha izoh bilan):* 1) panelga kirish; 2) CRM sozlamalari → Instagram
  kartasi: ulangan akkaunt; 3) telefonda boshqa akkauntdan akademiyaga xabar yozish; 4) xabar CRM → Chatlar'da chiqishi;
  5) paneldan javob yozish; 6) telefonda javob kelgani.
- Meta odatda **Business verification** (kompaniya hujjatlari) ham so'raydi.

### 2a. Facebook Messenger va Meta lid formalari (ixtiyoriy)

Faqat Facebook sahifasiga yozilgan xabarlar yoki Meta lid formalari to'g'ridan-to'g'ri kerak bo'lsa. Formalar Google jadvaldan
(5j) kelayotgan bo'lsa, bu bo'lim shart emas. `INSTAGRAM_TOKEN` yozilgan bo'lsa, bu yo'l Instagram'ga tegmaydi.

1. developers.facebook.com → **My Apps** → ilova → **Add product** (yoki «Use cases») → **Messenger** → Set up.
2. **App secret:** ilova → **Settings → Basic → App secret → Show** → serverdagi `.env` ga `META_APP_SECRET=`.
3. **Sahifa tokeni (muddatsiz):**
   - developers.facebook.com/tools/explorer → Meta App: ilova → **Get User Access Token** → ruxsatlar:
     `pages_show_list`, `pages_messaging`, `pages_manage_metadata`, `pages_read_engagement`, `instagram_basic`,
     `instagram_manage_messages` (lid formalari ham kerak bo'lsa `leads_retrieval`) → Generate → akademiya sahifasi va
     Instagram'ni belgilang.
   - **Access Token Debugger** → tokenni qo'yib **Debug** → pastda **Extend Access Token** → uzun tokenni nusxalang.
   - Explorer'ga qaytib, Access Token maydoniga uzun tokenni qo'ying, so'rov: `me/accounts?fields=name,access_token` →
     Submit → akademiya sahifasi yonidagi `access_token` — shu **META_PAGE_TOKEN** (Debugger'da «Expires: Never»).
   - `.env` ga `META_PAGE_TOKEN=` (PowerShell'dan `ssh` bilan kiring — Hetzner brauzer konsoli `_` belgisini buzadi) →
     `cd /opt/lisan` → `bash deploy/update.sh`. Oxirgi tekshiruvda **«Messenger va lid formalari: sahifa «…», ilova «…» —
     kalitlar to'g'ri»** chiqishi kerak; ❌ bo'lsa qaysi kalit noto'g'riligi (secret boshqa ilovaniki, token sahifaniki emas
     yoki muddatli) yoziladi. Panel → CRM sozlamalari → Lid manbalari → Messenger kartasida ikkalasi ✅ bo'ladi.
4. **Webhook — avtomatik:** panel → CRM sozlamalari → Lid manbalari → Messenger kartasi → **«Avtomatik ulash»**. Server
   kalitlar bilan Meta'ga o'zi yozadi: Messenger va Instagram webhooklari (shu server manzili + Verify token) va sahifaning
   ilovaga obunasi. Natija oynasida har qadam ✅/❌ va Meta'ning xato matni chiqadi (odatda ❌ — ilovaga Instagram yoki
   Messenger mahsuloti qo'shilmagan, yoki token olishda sahifa/Instagram belgilanmagan). Kartada «Meta'ga ulangan: sahifa
   «…», Instagram @…» yozuvi qoladi. Qo'lda qilish kerak bo'lsa (tugma ishlamasa) — quyidagicha:
   panel kartasidagi «Qo'lda ulash uchun» bo'limidan Callback URL va Verify token'ni nusxalang.
   - Messenger → **Messenger API Settings** → Webhooks → Callback URL + Verify token → **Verify and save** →
     «Add subscriptions»: akademiya sahifasi → `messages` (Meta lid formalari ham shu yo'l bilan kelsin desangiz — `leadgen`).
   - Instagram → API setup with Facebook login → **Configure webhooks** → o'sha manzil va token → `messages`.
   - Lid formalari Google jadval orqali (5j) kelayotgan bo'lsa `leadgen` shart emas: ikki yo'ldan bir lid kelsa ham
     yangi lid ochilmaydi, faqat «Takroriy murojaat» izohi yoziladi. `leadgen` uchun Meta Business Suite → Sozlamalar →
     Integratsiyalar → **Lidlarga kirish** da ilovaga ruxsat bering.
5. **Sinov:** ilovada roli bor odam (admin) o'z Facebook'idan sahifaga yozsin → CRM → Chatlar'da chiqishi kerak.
6. **App Review:** begona odamlarning xabarlari kelishi uchun ilova → **App Review → Permissions and Features** →
   `pages_messaging`, `instagram_manage_messages`, `instagram_basic`, `pages_manage_metadata` (+ `leads_retrieval`) uchun
   **Advanced access** so'rang. Kerak bo'ladi: Settings → Basic'da Privacy Policy havolasi va ilova belgisi, har ruxsat
   uchun qisqa video (CRM'da xabar kelishi va javob yozish), ba'zan **Business Verification** (kompaniya hujjatlari).
   Meta bir necha kunda javob beradi.

### 3. Sayt formasi, Tilda, Make / Zapier

CRM sozlamalari → Lid manbalari → «Sayt formasi» kartasidagi manzilni nusxalang (faqat rahbariyat ko'radi):
- **Tilda:** Sayt sozlamalari → Formalar → **Webhook** → manzilni qo'ying.
- **Make / Zapier / boshqa sayt:** shu manzilga POST (JSON yoki oddiy forma): `name`, `phone`, `email`, `telegram`,
  `course`, `comment`, `utm_*` o'zi taniladi; boshqa maydonlar lid izohiga yoziladi.
- Manzil tarqab ketsa — «Manzilni yangilash» (eskisi ishlamay qoladi, yangisini formaga qo'ying).

### Kim nimani ko'radi

| Rol | CRM'da |
|---|---|
| Sotuv menejeri | Voronka (birinchi ochiladi), Chatlar, Kontaktlar, Qo'ng'iroqlar (o'ziniki), Sotuv hisoboti; vazifalari — Vazifalar'da — faqat o'z lidlari va hali biriktirilmagan murojaatlar |
| Rahbar, moliya | hammasi + CRM sozlamalari (bosqich, maydon, manbalar) va lidni o'chirish |
| Admin | Voronka, Chatlar |
| Dasturchi | Voronka va CRM bo'limlari, Marketing, CRM sozlamalari |
| Targetolog | Marketing, Lid manbalari, Reklama xarajati, Sotuv hisoboti |

«Sotuvchi faqat o'z lidlarini ko'radi» — CRM sozlamalari → Voronka va bosqichlar → «Kim nimani ko'radi»da o'chiriladi.
O'quvchi kartasida (O'quvchilar) **«CRM kartasi»** tugmasi uning lidini ochadi; lid kartasining **«Platforma»**
bo'limida — sinov darsi, o'qituvchi, kursga yozish va «O'quvchi kartasi», yoki **«Platformaga qo'shish»**.

**Exode** amoCRM orqali ishlaydi — amoCRM'siz unga to'g'ridan-to'g'ri ulanish yo'q (to'lov va o'quvchilar
platformaning o'zida yuritiladi). Kalitlar (`INSTAGRAM_TOKEN`, `INSTAGRAM_APP_SECRET`, `META_APP_SECRET`, `META_PAGE_TOKEN` va boshqalar) — parol kabi:
chatga, Telegramga yoki git'ga yozmang, faqat serverdagi `.env` ga.

## 5n. Ta'lim — kurslar, darsliklar, materiallar va amaliyot (Exode o'rniga)

Kurslar platformaning o'zida, **Ta'lim** bo'limida — alohida sayt, alohida login va to'lov yo'q (to'lov
platformadagidek qoladi). O'quvchi kurslarni ilovada **Ta'lim → Kurslar**da ko'radi.

| Kim | Qayerda | Nima qila oladi |
|---|---|---|
| Rahbar, moliya, admin, dasturchi | Panel → Ta'lim → **Kurslar**; tepadagi varaqlar: **Kurslar**, **Amaliyot tekshiruvi**, **Kutubxona** | kurs yaratish va tahrirlash, o'quvchi qo'shish, guruh, statistika, tekshirish |
| O'qituvchi | Ilova → **Tekshirish** (pastki menyu), Ta'lim → Kurslar | faqat o'z o'quvchilari / o'z guruhi ishlarini tekshiradi, kurslarni ko'radi (tahrirlamaydi) |
| O'quvchi | Ilova → **Ta'lim** → Kurslar · Mashqlar · Materiallar | darslarni o'qiydi, amaliyot bajaradi, yulduz, reyting, sertifikat |

### Tuzilma: kurs → modul → dars

- **Kurslar → «Yangi kurs»**. Kurs ichida bo'limlar: *Tuzilma*, *Sozlamalar*, *Guruhlar*, *O'quvchilar*, *Statistika*.
- *Tuzilma*: modul va darslar. Kompyuterda darsni sichqoncha bilan sudrab boshqa joyga yoki boshqa modulga
  olib o'tiladi; telefonda ↑ ↓ tugmalari. Darsni nusxalash, nomini o'zgartirish, «E'lon» / «Qoralama».
  O'quvchiga faqat **e'lon qilingan** dars ko'rinadi.
- *Sozlamalar*: nom, tavsif, rang, daraja; **Erkin harakat** (o'chiq bo'lsa darslar ketma-ket ochiladi),
  **Nusxalashdan himoya**, Telegram guruh havolasi, yulduzlar, sertifikat (o'rtacha natija chegarasi).
  **Faol o'quvchilarga avtomatik ochilsin** — platformadagi faol o'quvchilar qo'shimcha qo'shmasdan ko'radi;
  o'chirilsa — faqat qo'lda qo'shilganlar.
- *Guruhlar*: kurator (o'qituvchi), Telegram chat havolasi, kirish muddati (kun).
- *O'quvchilar → «O'quvchi qo'shish»*: ro'yxatdan belgilash yoki **bir nechta ism/telefonni ustun qilib
  tashlash** (bittada ko'p o'quvchi). Har o'quvchida progress, hozirgi dars, o'rtacha ball, yulduz, oxirgi faollik.

### Dars = bloklar (12 tur)

Darsni bosing → muharrir. Bloklar orasidagi «+» yoki «Blok qo'shish»:

| Blok | Nima uchun |
|---|---|
| Matn | sarlavha, qalin/kursiv, ro'yxat, havola, iqtibos |
| Video | **«Videoni yuklash»** — telefon yoki kompyuterdan to'g'ridan-to'g'ri (2 GB gacha), kutubxonadagi fayl yoki YouTube, Vimeo, Kinescope, Rutube havolasi |
| Audio | dialog, talaffuz, tinglab tushunish |
| Fayllar | PDF, taqdimot, ish varag'i (kutubxonadan) |
| O'qituvchi xabari | chat ko'rinishidagi maslahat yoki ogohlantirish |
| Tezkor savol | dars ichida o'zini tekshirish (baholanmaydi) |
| Chek-list | o'quvchi belgilab boradi |
| So'rovnoma | ovoz berish va natija |
| Tugma | tashqi havola (masalan Telegram guruh) |
| Bo'lim ajratgich | darsni qismlarga bo'lish |
| Embed | Notion, Google Forms, Quizlet sahifasi |
| Kod / oddiy matn | formatlanmagan matn |

Har blokda: yuqoriga/pastga, **yashirish** (o'chirmasdan o'quvchidan berkitish), nusxa, o'chirish.
Pastda — **Darsga biriktirilgan fayllar** (dars oxirida doim ko'rinadi).

### Amaliyot (topshiriq, uyga vazifa)

Muharrirda **Amaliyot** bo'limi. Rejimlar:

| Rejim | O'quvchi nimani ko'radi |
|---|---|
| O'rganish | har javob darhol tekshiriladi, to'g'ri javob va izoh ko'rinadi |
| Test | natija va xatolar oxirida |
| Imtihon | to'g'ri javoblar ko'rsatilmaydi — faqat ball |

Sozlamalar: o'tish bali (%), urinishlar soni, vaqt (daqiqa — tugasa o'zi topshiriladi), muddat (dars
ochilgandan necha kun), hammasi bitta sahifada yoki bittadan, topshiriq va variantlar tartibini aralashtirish,
**variantlar** (1-variant, 2-variant… — o'quvchiga tasodifiy biri tushadi). Savollar bazasi — topshiriqni
saqlab, boshqa darsda «Bazadan» qo'shish.

| Topshiriq turi | Tekshiruv |
|---|---|
| Bitta javob, bir nechta javob, to'g'ri/noto'g'ri | avtomatik |
| Qisqa javob (bir nechta to'g'ri variant) | avtomatik (xohlasa noto'g'risi o'qituvchiga) |
| Bo'sh joyni to'ldirish, moslashtirish | avtomatik (qisman ball) |
| So'zlarni tartiblash | avtomatik |
| Yozma javob (matn yoki fayl) | o'qituvchi |
| Ovozli javob (ilovada yozib yuboriladi) | o'qituvchi tinglaydi |

**Matndan import** — ko'p savolni birdaniga yozish (Word'dan nusxa olib qo'yish mumkin):

```
? Men ... o'qituvchiman.
+ am
- is
- are
* "I" bilan doim "am" ishlatiladi.

? O'zbekiston poytaxti qaysi shahar?
= Toshkent | Tashkent

? Bo'sh joylarni to'ldiring
~ I [am] from Uzbekistan. You [are|'re] from Brazil.

? So'zlarni tartiblang
> I am from Uzbekistan

? Juftliklarni toping
I = am
You = are

? O'zingiz haqingizda gapirib bering
! ovozli
```

`+` to'g'ri, `-` noto'g'ri variant, `=` qisqa javob (yoki «to'g'ri/noto'g'ri»), `~` bo'sh joyli matn, `>` to'g'ri
tartib, `A = B` juftlik, `*` izoh, `# 2` ball, `! ovozli` / `! yozma`. Xato bo'lsa hech narsa qo'shilmaydi —
qaysi qatorda ekanini ko'rsatadi.

### Tekshirish markazi

**Amaliyot tekshiruvi** — eng uzoq kutayotgani birinchi; 24 soatdan oshgani qizil. O'qituvchi (kurator) faqat
o'z o'quvchilari ishlarini ko'radi. Har javobga ball va izoh → o'quvchiga botda «tekshirildi» xabari,
ilovada izoh ko'rinadi. Yangi ish kelganda kuratorga bildirishnoma boradi.

### Statistika va rag'bat

- Kurs → *Statistika*: darslar bo'yicha voronka (ochgan / tugatgan / o'rtacha ball / kutmoqda / baho),
  **eng ko'p to'xtash joyi**, **eng qiyin topshiriqlar**, haftalik reyting. Dars → *Statistika*: har
  topshiriqdagi ko'p uchraydigan xato javoblar.
- O'quvchida: yulduzlar (dars va ball uchun), ketma-ket kunlar (streak), reyting, sertifikat —
  tekshirish havolasi bilan (`https://DOMAIN/lms/cert/KOD`).
- Darsga «Foydali bo'ldimi?» bahosi va izoh.

### Kutubxona

Kurslar uchun umumiy fayllar (video, audio, PDF, taqdimot) — 2 GB gacha, papkalar bilan. Darsdagi
Video/Audio/Rasm/Fayllar bloklari shu yerdan tanlaydi; blokning o'zidan yuklangan fayl ham shu yerda (kurs
nomidagi papkada) saqlanadi. «Ochiq» belgilangan fayllarni o'quvchilar ham
Ta'lim → Kutubxona'da ko'radi.

### Eski «Mashqlar» va «Materiallar»

Xodimlar menyusidan «Mashq va materiallar» olib tashlandi: yangi dars, material va mashqlar **Kurslar** ichida
yaratiladi. Avval yaratilgan shaxsiy uyga vazifalar va materiallar (5d, 5g) yo'qolmaydi — Kurslar sahifasining
pastidagi «eski «Mashq va materiallar»» havolasi orqali ochiladi; o'quvchida ular avvalgidek ko'rinadi.

### Kurs eksperti (yangi rol)

Darslik va kurslar bo'yicha mutaxassis: **faqat biriktirilgan kurs(lar)ning** modul, dars, bloklar (matn, video,
fayl…) va mashqlarini yaratadi, tahrirlaydi, qo'shimcha kiritadi; Kutubxonaga fayl yuklaydi (darsda ishlatish uchun).
Kurs yaratish/o'chirish, kurs sozlamalari, guruhlar, o'quvchilar, statistika, tekshiruv, CRM va moliya — **yo'q**.
Boshqa kurslar unga umuman ko'rinmaydi.

1. **Jamoa → Xodimlar → «+»** → Rol: **Kurs eksperti** → FIO → havolani unga yuboring (botga kirib, panelga kiradi).
2. Shu oynadagi **«Endi kurslarni biriktiring»** (yoki keyin: Xodimlar → odam → **«Biriktirilgan kurslar»**) →
   kurslarni belgilang → Saqlash. Belgini olib tashlasangiz — o'sha kursga kirishi darhol yopiladi.
3. Ekspert panelida faqat **Kurslar** bo'ladi (tepasida **Kutubxona** varag'i).

**Darsga videoni to'g'ridan-to'g'ri yuklash** (ilovada ham, panelda ham; ekspert, administrator, rahbariyat):

1. Kurs → dars → **«Blok qo'shish» → Video** (yoki tayyor video blokni bosing).
2. **«Videoni yuklash»** → telefon galereyasidan yoki kompyuterdan faylni tanlang (MP4 yoki MOV).
3. Kutib turish shart emas: «Saqlash»ni bosib, darsni tahrirlashda davom etsa bo'ladi. Foiz blokning o'zida
   ko'rinadi, tugagach video darsga o'zi qo'yiladi. **Faqat ilovani yopmang** — yopilsa, yuklash to'xtaydi.

- Internet uzilsa, ilova o'zi qayta urinadi va uzilgan joyidan davom etadi; bo'lmasa — «Qayta urinish» tugmasi.
- Chegara `.env` dagi `COURSE_UPLOAD_MAX_MB` (2000 MB — eng ko'pi). Video serverda siqilmaydi: 1 soatlik dars
  odatda 0.5–2 GB joy oladi. Serverdagi bo'sh joy `DISK_MIN_FREE_GB` zaxirasidan kamayib ketadigan bo'lsa,
  yuklash rad etiladi (aks holda eski dars yozuvlari o'chirilib ketardi). Juda uzun videoni YouTube'ga
  («havola orqali» rejimida) qo'yib, havolasini kiritish ham mumkin.
- AVI, WMV, MKV formatlari brauzerda ochilmaydi — MP4 qilib saqlang. iPhone'ning HEVC videosi ham ayrim
  qurilmalarda ochilmasligi mumkin: ilova ogohlantiradi (iPhone: Настройки → Камера → Форматы → «Наиболее
  совместимые»).

**JSON import/eksport**: Kurslar → «JSON import» va kurs menyusidan «Eksport» — kursni boshqa serverga yoki
nusxaga ko'chirish uchun.

### Exode'dan ko'chirish (kurslar, darsliklar, mashqlar — xuddi o'shanday)

**Ta'lim → Kurslar → «Exode'dan ko'chirish»** Exode'dagi kurslarni bu yerga ko'chiradi: modullar va darslar
o'sha tartibda, dars ichidagi bloklar, amaliyot mashqlari (to'g'ri javoblari bilan) va fayllar.

| Exode'da | Bu yerda |
|---|---|
| Matn (EditorJS): sarlavha, paragraf, ro'yxat, jadval, iqtibos, ajratgich | «Matn» bloki (formatlash saqlanadi) |
| Matn ichidagi rasm | «Rasm» bloki (yangi) — rasm serverga yuklab olinadi |
| Matn ichidagi fayl (PDF, Word…) | «Fayllar» bloki — fayl Kutubxonaga yuklab olinadi |
| Video: YouTube / Vimeo / Kinescope havolasi | «Video» bloki (havola) |
| Video / Audio: Exode'ga yuklangan fayl | «Video» / «Audio» bloki — fayl serverga yuklab olinadi |
| TaskQuestion (dars ichidagi savol) | «Tezkor savol» (bitta / bir nechta javob, izohlari bilan); moslashtirish kabi dars ichida bo'lmaydigan turlari — dars amaliyotining oxiriga (har bir variantga), turi yo'q bo'sh savol tashlanadi |
| Checklist, Button, Checkpoint, Divider, ChatMessage | Chek-list, Tugma, Bo'lim ajratgich, O'qituvchi xabari |
| Image / Pdf / File bloki | «Rasm» / «Fayllar» bloki — fayl Kutubxonaga yuklab olinadi |
| Darsga biriktirilgan fayllar (medias) | Darsning «Biriktirilgan fayllar» ro'yxati |
| Iframe, Notion sahifasi | «Embed» bloki |
| Amaliyot: sozlamalar (o'tish bali, urinishlar, vaqt, muddat, rejim, variantlar) | Dars amaliyoti — o'sha sozlamalar |
| Single / Multiple | Bitta javob / Bir nechta javob |
| Boolean | To'g'ri-noto'g'ri (variantlari boshqa so'zlar bo'lsa — bitta javob) |
| Short | Qisqa javob (katta-kichik harf sozlamasi bilan; «istalgan javob» — o'qituvchi tekshiruvi) |
| FillSpaces | Bo'sh joyni to'ldirish (ochiladigan ro'yxatli bo'sh joy — so'zlar banki, variantlari o'sha) |
| Arrange | Bo'sh joyni to'ldirish, so'zlar banki bilan (chalg'ituvchi so'zlar ham) |
| Mapping | Moslashtirish (juftsiz variantlar — chalg'ituvchi) |
| Detailed | Yozma javob (Exode'da rasm/fayl ruxsat bo'lsa — fayl biriktirish ham) |
| Audio / Voice | Ovozli javob |
| Savol izohi (explanation), savol ichidagi rasm/audio | Izoh va topshiriq fayli |
| Faqat faol variantlar, savollar tartibi | O'sha variantlar va tartib |
| Modul / dars holati (Published / Draft) | E'lon / Qoralama |
| Dars uchun yulduzlar, ball uchun yulduzlar | Kurs gamifikatsiyasi — o'sha miqdorlar |

Fayllar Kutubxonadagi **«Exode / kurs nomi»** papkasiga tushadi — Exode o'chirilsa ham darslar ishlayveradi.
Fayl yuklab olinmasa (masalan, Exode himoyalangan pleyerda bo'lsa), blokda Exode havolasi qoladi va natijada
«N ta fayl yuklab olinmadi» deb ko'rsatiladi. SCORM paketlar ko'chmaydi (ogohlantirishda ko'rsatiladi).
Kurslar **qoralama** bo'lib tushadi — tekshirib, Sozlamalar'da yo'nalishga bog'lab, keyin e'lon qilasiz
(yoki «Kurslarni darhol e'lon qilish» belgisi). Bir kurs ikki marta ko'chirilmaydi; «Avval ko'chirilganlarini
qaytadan yozish» belgilansa — eski nusxa (undagi o'quvchi natijalari bilan) o'chib, yangidan yoziladi.

**1-qadam — Exode'dan eksport faylini olish.** Exode'ning oddiy API'si dars ichidagi bloklar va mashq
savollarini bermaydi, shuning uchun kontent Exode'ning rasmiy **AI ulagichi** (MCP) orqali o'qiladi:

1. Exode admin panelida: **Manage → School → Integrations → AI clients** (manzil oxiri
   `/manage/school/integrations/ai`) → **«Connect»** — havolani nusxalang (`https://mcp.exode.biz/mcp/<maktab-manzili>`).
2. [claude.ai](https://claude.ai/customize/connectors) → **Customize → Connectors → «+ Add» → «Add custom
   connector»**: nomi `Exode`, URL — 1-banddagi havola → «Add» → «Connect». Exode'ga kiring va kirish
   darajasida **«View only»** (faqat ko'rish) ni tanlang — Exode'da hech narsa o'zgartirilmaydi.
3. Claude Code'da shu loyiha bilan **yangi sessiya** oching (ulagich sessiya boshlanganda ulanadi) va yozing:
   «Exode'dagi barcha kurslarni exode-export faylga yig'». Claude har bir kurs, modul, dars, blok va mashqni
   o'qib, `exode-export` JSON fayl tayyorlaydi (format — `lisanbot/services/exode.py` boshida).

Muqobil: Exode qo'llab-quvvatlash xizmatidan kurslar eksportini (JSON: kurs → modul → dars → bloklar,
amaliyot) so'rang — importer shu tuzilmani o'qiydi.

**Exode kurs eksporti (`exode-course-export`, masalan `lisan_exode_export.json`) ham to'g'ridan-to'g'ri
o'qiladi** — unda tuzilma `items` ro'yxatida (modul → dars, `order` bo'yicha), dars kontenti `lessons`,
mashqlar `practices` ichida. Modulning o'zida matn yoki amaliyot bo'lsa — u modulning birinchi darsi bo'ladi
(Exode'dagi kabi). Shu faylni 2-qadamdagidek tanlang — boshqa skript kerak emas.
**Ikki kurs kod bilan birga keladi** (`lisanbot/data/exode/`): **ENGLISH FOR U.S CITIZENSHIP** va
**Boshlang'ich Speaking** (11–12-unitlarning bo'sh darslari keyin paketdan to'ldiriladi — pastda «Kurs
paketlari»). `bash deploy/update.sh` dan keyin bot ishga tushganda har biri **o'zi bir marta**
Ta'lim bo'limiga qo'shiladi — rasm, audio va PDF'lar Exode serveridan yuklab olinadi (bir necha daqiqa; holati
Kurslar → «Exode'dan ko'chirish»da ko'rinadi). Kurslar e'lon qilingan bo'ladi, lekin faqat o'z yo'nalishi
o'quvchilariga ko'rinadi: ENGLISH FOR U.S CITIZENSHIP — **«English for US citizenship»**, Boshlang'ich Speaking —
**«General English»**. Kursni o'chirsangiz — qaytadan qo'shilmaydi. Exode'da e'lon qilinmagan modullar (Get ready,
Colorful memories, Stop, eat, go) qoralama bo'lib tushadi; modulning ichida faqat bo'sh blok bo'lgan sahifasi
alohida dars qilinmaydi. Exode'da to'g'ri javobi belgilanmagan savollar tuzatiladi: «Who has the
power to print money» — «Only the U.S. government»; «Information question about destination» (Boshlang'ich
Speaking, «Texting on the run») — «Where are you going». Yozma topshiriqdagi o'qituvchi uchun baholash mezoni
(`reviewInstruction`) topshiriq izohiga «Baholash mezoni: …» deb yoziladi.

Exode'da modul sahifasi o'chirilgan bo'lsa (`withContent: false`), undagi yashirin kontent ham ko'chirilmaydi
(ogohlantirishda yoziladi); to'ldirilmagan bo'sh savollar va bo'sh audio bloklar tashlanadi; javob variantlari
Exode'dagi tartibda qoladi (aralashtirish o'chiq — kerak bo'lsa amaliyot sozlamasida yoqiladi).

**2-qadam — ko'chirish.** Kurslar → «Exode'dan ko'chirish» → faylni tanlang → ro'yxatda kurslar (nechta
modul, dars, blok, mashq, fayl) chiqadi → keraklilarini belgilang → «Ko'chirishni boshlash». Ish fonda ketadi
(videolar ko'p bo'lsa — bir necha soat), oynani yopsangiz ham davom etadi; qayta ochsangiz holati ko'rinadi.

Katta fayl bo'lsa, serverda buyruq bilan ham bo'ladi:

```bash
cp exode.json /opt/lisan/materials/exode.json
cd /opt/lisan
docker compose exec bot python -m lisanbot.services.exode /app/materials/exode.json --preview   # nima ko'chadi
docker compose exec bot python -m lisanbot.services.exode /app/materials/exode.json             # ko'chirish
# --publish — darhol e'lon; --replace — qaytadan yozish; --no-media — fayllarni yuklamasdan, havolalar bilan
```

### Kurs paketlari: General English 11–12-unitlar, Truck English Level 0 va Level 1

Kod bilan yana to'rtta **paket** keladi (`lisanbot/data/packs/`). `bash deploy/update.sh` dan keyin bot ishga
tushganda (Exode kurslaridan keyin, o'sha fon ishida) har biri **bir marta** qo'llanadi:

- **General English 11–12** (`general_units_11_12`) — «Boshlang'ich Speaking» kursining bo'sh darslari
  to'ldiriladi: 11.3 I have no idea, 11.4 Things we keep, 11.5 Time to speak: TV memories, 12.1–12.5. Har darsda
  matn, rasm, xabar, ajratgich bloklari va 8 ta «bo'sh joyni to'ldiring» mashqi. **Kontenti bor darsga tegilmaydi**
  (11.1 va 11.2 Exode'dan to'liq kelgan). «Get ready», «Colorful memories», «Stop, eat, go» modullari e'lon
  qilinadi (Exode'da qoralama edi) — kerak bo'lmasa, modul menyusidan yana yashiring.
- **Audio hali yo'q:** 2.46–2.63 treklari yuborilgan fayllarda ham, Exode'da ham yo'q. Ular turadigan joyda
  **o'quvchilarga yashirin bo'sh audio blok** («Audio 2.46» va h.k.) turadi — muharrirda sariq «O'quvchilarga
  ko'rinmaydi» belgisi bilan. Audio faylni blokka tanlang va «O'quvchilarga ko'rinadi»ni yoqing.
- **English for Truck Drivers · Level 0** (`truck_level0`) — yangi kurs: 12 unit = 12 modul, har birida 3 dars
  va takrorlash (48 dars). Dars: maqsad, so'zlar (talaffuz bilan), iboralar, dialog, maslahat, savol-javob, rol
  o'yini, «Yo'lda takrorlang»; amaliyot — bitta to'g'ri javobli savollar (o'zbekcha ↔ inglizcha), takrorlashda
  «nimani qila olasiz» chek-listi. Kurs e'lon qilingan va faqat **«English for Truck Drivers»** yo'nalishi
  o'quvchilariga ochiq. Audiolar keyingi paket bilan qo'shiladi (pastda).
  Rasmlarning bir qismi internetdan olingan (mini-ilova README'sida yozilgan): tijoriy kurs uchun o'z rasmlaringiz
  yoki litsenziyali rasm kerak — rasm blokini tahrirlab almashtiring.
- **Truck Level 0 — audio va mashqlar** (`truck_level0_audio`) — yangi kurs ochmaydi, yuqoridagi Level 0 kursini
  boyitadi: 156 ta audio (so'zlar, iboralar, dialog, savollar), barcha unitlarga rasm, yo'l belgilari rasmi va 319 ta
  «bo'sh joyni to'ldiring» mashqi (eski savollardan keyin qo'shiladi). **O'quvchilarning o'tgan darslari va natijasi
  saqlanadi.** Ekspert tahrirlagan darsning matniga tegilmaydi — audiolar dars oxiriga «Audio» ajratgichi bilan
  qo'shiladi; yashirilgan dars yashirin qoladi; o'chirilgan dars qaytarilmaydi.
- **English for Truck Drivers · Level 1** (`truck_level1`) — yangi kurs (A1): 12 unit, 48 dars, 192 ta audio, 384 ta
  mashq. Darsda qo'shimcha: grammatika jadvali, «Ko'p uchraydigan xato», «Complete the sentences», «Now I can»
  chek-listi. Shu yo'nalish o'quvchilariga ochiq; Level 0 dan mustaqil — A1 darajadagi o'quvchi to'g'ridan-to'g'ri
  Level 1 dan boshlay oladi.

Rasm va audiolar Ta'lim kutubxonasiga (papka — paket nomi) bir marta qo'shiladi. Paket qo'llangani `Setting["course_packs"]`
da yoziladi: kursni yoki darsni o'chirsangiz ham qaytadan qo'shilmaydi. «Boshlang'ich Speaking» hali yo'q bo'lsa
(Exode kursi ko'chmagan) — paket keyingi ishga tushishda yana tekshiriladi.

Yangi unitlar (masalan 13–14) shu ko'rinishda kelsa — paket kompyuterda yasaladi va kod bilan yuboriladi:

```bash
python -I scripts/build_course_packs.py ge unit_13 unit_14 --out lisanbot/data/packs/general_units_13_14
python -I scripts/build_course_packs.py truck lisan-miniapp --out lisanbot/data/packs/truck_level0
python -I scripts/build_course_packs.py evolve L0_1-6 L0_7-12 --base lisanbot/data/packs/truck_level0 \
    --out lisanbot/data/packs/truck_level0_audio
python -I scripts/build_course_packs.py evolve L1_1-4 L1_5-8 L1_9-12 --out lisanbot/data/packs/truck_level1
```

`evolve` — «Truck_Level_N_Evolve» papkalari (dars matni + `AUDIO*.mp3` + `IMAGE*`). ffmpeg bo'lsa audio nutq uchun
siqiladi (71 MB → 30 MB). Tushunilmagan qator yoki yo'q fayl bo'lsa skript to'xtaydi. Level 2 ham shu ko'rinishda
kelsa — xuddi shu buyruq yetadi.

`ge` — `LESSON_13_1_messages_for_Exode_AI.txt` + `images/` papkalari (Tahrirchi → matn, Xabar → xabar,
Bo'lish belgisi → ajratgich, `[IMAGE …]` → rasm, `[AUDIO …]` → yashirin audio blok, MESSAGE 2 → mashqlar);
`--skip 13.1` — darsni o'tkazib yuborish, `--module-publish "Modul"` — yana e'lon qilinadigan modul.
Pillow o'rnatilgan bo'lsa rasmlar JPEG'ga siqiladi (PNG 22 MB → 4 MB).

## 5p. Materiallar himoyasi — o'qituvchi materiallarni olib, boshqa joyda dars o'tmasligi uchun

**Muhim (halol):** oddiy brauzer yoki Telegram ilovasi ichidagi sahifa kompyuterning skrinshotini, ekran yozuvini yoki
Zoom/Google Meet'dagi ekran ulashishni **100% to'sa olmaydi** — bu imkoniyat faqat operatsion tizimda. Telefon kamerasi
bilan ekranni suratga olishni hech qanday dastur to'smaydi. Shuning uchun himoya bir necha qatlamdan iborat — maqsad:
olib bo'lmasin, olinsa ham **kim tarqatgani ko'rinib tursin**.

Kim himoyalanadi: **o'quvchi** (hamma materiallar) va **o'qituvchi** (o'zi yuklamagan materiallar: kurslar, kutubxona,
boshqa o'qituvchi fayllari). Rahbar, administrator, moliya — himoyasiz. Rahbar «Rollar bo'yicha kirish»da o'qituvchi
ko'rinishida bo'lsa ham himoyasiz (haqiqiy roli hisoblanadi).

| Nima | Qanday ishlaydi |
|---|---|
| Ekranda belgi (suv belgisi) | Material ochiq turganda butun ekranda xira yozuv: **Lisan Academy · Ism · ID · sana-soat**. Sekin siljiydi, PDF betining o'ziga ham chiziladi. Zoom/Meet'da ulashilsa, yozib olinsa yoki kamera bilan suratga olinsa ham — kimniki ekani ko'rinadi |
| Yuklab olish yo'q | «Yuklab olish» tugmasi yo'q. Fayl havolasi «faqat ko'rish»: server uni yangi oynada ochishga, `dl` bilan saqlashga, boshqa saytga qo'yishga ruxsat bermaydi. Video — yuklab olish, PiP va tizim to'liq ekrani o'chiq; to'liq ekran — o'zimizniki (belgi bilan) |
| Word / Excel / arxiv | Brauzerga berilmaydi — «Telegram'da ochish» bosilsa, bot **himoyalangan xabar** yuboradi: Telegram uni saqlash va boshqaga uzatishni (forward) bloklaydi |
| Botdagi materiallar | O'quvchiga botda yuboriladigan hamma materiallar ham himoyalangan xabar |
| Nusxalash, chop etish | Matnni belgilash, nusxalash, o'ng tugma menyusi, Ctrl+P / Ctrl+S — o'chiq. Chop etilsa ham bo'sh varaq chiqadi |
| Skrinshot tugmasi | Kompyuterda PrintScreen (Mac'da ⌘⇧3/4/5 — brauzer sezsa) bosilganda ekran qorayadi, ogohlantirish chiqadi va **urinish jurnalga yoziladi** |
| Jurnal | Panel → **Ta'lim → Materiallar himoyasi**: kim qaysi materialni qachon ochgani; **darsdan tashqari** ochilganlar (o'sha paytda platformada darsi yo'q — shubhali) sariq, skrinshot/chop etish urinishlari qizil |

**Jurnaldan qanday foydalanish:** o'qituvchi tez-tez darsdan tashqari vaqtda (masalan, kechqurun, platformada darsi
yo'q paytda) kurs materiallarini ochsa — ehtimol boshqa joyda shu materiallar bilan dars o'tyapti. Belgi tufayli Zoom
yozuvida yoki skrinshotda ismi va ID raqami ko'rinadi — dalil sifatida ishlatish mumkin.

**O'chirish:** Sozlamalar → «Boshqa» → «Materiallar himoyasi…» (`protect_materials`, faqat rahbar). O'chirilsa — hamma odatdagidek yuklab oladi.

**To'liq to'sish kerak bo'lsa:** buni faqat alohida o'rnatiladigan ilova qila oladi (Windows/Mac dasturi yoki Android
ilovasi — ular ekran yozuvi va ekran ulashishda oynani qora qilib ko'rsatadi). Kamchiligi: platformaning o'z video
darsida ham materialni ekran ulashib ko'rsatib bo'lmay qoladi, har bir o'qituvchi dasturni o'rnatishi kerak, iPhone'da
faqat qisman ishlaydi. Kerak bo'lsa — alohida bosqich sifatida qilinadi.

## 5o. Reklama kabineti — Meta Ads Manager'dan balans va xarajat (qo'lda kiritilmaydi)

Targetolog reklamani yoqadigan **Meta Ads Manager** (reklama hisobi) platformaga ulanadi. Shundan keyin
**Marketing → «Reklama kabineti»** sahifasida hammasi o'zi chiqadi va **har soatda yangilanadi**:

| Blok | Nima ko'rsatadi |
|---|---|
| Balans | **Hisobdagi qoldiq** (oldindan to'langan hisob), yoki karta bilan to'lanadigan hisobda — **to'lanadigan summa**; kuniga o'rtacha xarajat (7 kun), qoldiq **taxminan necha kunga yetadi**, faol kampaniyalar kunlik byudjeti, umumiy sarflangan. Qoldiq 3 kundan kamga yetsa — qizil ogohlantirish |
| Ko'rsatkichlar | Sarflandi, Meta lidlari, lid narxi (Meta), **bizga kelgan lidlar** (CRM va botga haqiqatan tushgan), **haqiqiy lid narxi**, to'lov qilganlar va bitta o'quvchi narxi (CAC). O'tgan davr bilan solishtirish |
| Kunlik xarajat | Grafik: Instagram / Facebook / boshqa joylar; ustun ustida — aniq summa va shu kungi lidlar |
| Pul nimaga ketdi | **Kampaniya → reklama to'plami → reklama** (bosib ochiladi): xarajat va ulushi, ko'rish, havola bosish, CTR, CPC, Meta lidi, CPL, bizga kelgan lid, haqiqiy CPL, to'lov qilgan, CAC; har bir reklama — Instagram/Facebook bo'yicha summasi. Kampaniya holati (faol / to'xtatilgan / tekshiruvda / rad etildi), maqsadi va kunlik byudjeti. Faol, lekin xarajati yo'q kampaniyalar alohida |
| Qayerda ko'rsatildi | Instagram, Facebook, Messenger... — summa, ulush, lid va lid narxi |
| Reklama ko'rsatkichlari | Ko'rishlar, CPM, CTR, CPC, yozishmalar, boshqa natijalar (video ko'rish, sahifa ochilishi va h.k.) — soni va narxi |
| Balans tarixi | Hisob qachon va qanchaga **to'ldirildi** (yoki kartadan qancha yechildi) |

Davr: 7 / 30 / 90 kun yoki oy. «Bizga kelgan» lidlar kampaniya, to'plam va reklama **nomi** bo'yicha moslanadi
(lid formasi va «Reklama → Telegram bot» havolalaridagi `utm_campaign={{campaign.name}}` — 5l-bo'lim).

Oylik xarajat **«Xarajat va ROI»** hisobotiga (CPL, CAC, ROI) o'zi yoziladi — Instagram va Facebook alohida,
«Meta · avtomatik» belgisi bilan (o'chirib bo'lmaydi). U yerga endi faqat boshqa manbalar (Google, YouTube,
Telegram...) xarajatini qo'lda yozing — Instagram/Facebook'ni qo'lda yozsangiz ikki marta sanaladi (sahifa ogohlantiradi).
**Marketing hisoboti** sahifasidagi lid narxi ham istalgan davr (7/30/90 kun) uchun Meta xarajatidan hisoblanadi.

### Ulash (bir marta, 15 daqiqa)

Kompyuter brauzerida qilinadi (telefondagi Facebook ilovasida «System users» bo'limi yo'q). Biznesda **to'liq huquq**
(«Полный доступ») kerak. Biznes 2FA talab qilsa — avval o'z akkauntingizda yoqing:
`accountscenter.facebook.com/password_and_security/two_factor` (eski «twofac/intro» sahifasidagi «Продолжить» ishlamaydi).

0. **Avval ilova** — usiz «System users → Add» tugmasi kulrang bo'ladi. developers.facebook.com/apps → «Create app» →
   nom `Lisan platforma` → «Other» → «Business» → biznes portfeli: sizning biznesingiz → «Create» → ro'yxatdagi
   **Marketing API → Set up**. Live rejimga o'tkazish shart emas. (Birinchi marta Meta dasturchi sifatida ro'yxatdan
   o'tkazadi va telefonga SMS kod yuboradi — pastdagi jadvalga qarang.)
1. **business.facebook.com/settings** → Users → **System users** → «Add» (nom: `Lisan platforma`, rol: Employee).
2. Shu foydalanuvchini tanlang → **Assign assets** → **Ad accounts** → reklama hisob(lar)ingiz →
   «View performance» ni yoqing. **Balans (qoldiq)** ham ko'rinishi uchun «Manage ad account» ni ham yoqing —
   platforma hech narsani o'zgartirmaydi, faqat o'qiydi. So'ng yana **Assign assets** → **Apps** → `Lisan platforma`
   → «Manage app».
3. **Generate token** (o'ng panelning tepasida) → ilova: `Lisan platforma` → muddati: **«Never»** → ruxsatlar:
   **`ads_read`** → «Generate» → tokenni nusxa oling. Meta biznes telefoniga SMS kod yuborishi mumkin.
4. Reklama hisobi raqami — Ads Manager havolasidagi `act=` dan keyingi raqam.
5. Serverdagi `.env` ga yozing va qayta ishga tushiring (`docker compose up -d`):

   ```
   META_ADS_TOKEN=EAAG...
   META_AD_ACCOUNT_IDS=act_1234567890
   ```

   Bir nechta hisob bo'lsa — vergul bilan. Ads Manager havolasini to'liq qo'ysangiz ham `act=` raqami o'zi olinadi.
6. Panel → Marketing → **Reklama kabineti** → **«Yangilash»**. Birinchi marta oxirgi 90 kun olinadi, keyin har
   soatda oxirgi 7 kun qayta olinadi (Meta lidlarni bir necha kun kechikib hisoblaydi).

**Token faqat serverdagi `.env` da turadi** — uni chatga, Telegram'ga yoki boshqa odamga yubormang. Token eskirsa
yoki ruxsat olib tashlansa, sahifada qizil xabar chiqadi va targetolog bilan dasturchiga bir marta Telegram xabari boradi.

| Muammo | Yechim |
|---|---|
| «Meta tokeni eskirgan» | 3-qadamdan (yoki 60 kunlik yo'l bilan) yangi token oling, `.env` dagi `META_ADS_TOKEN` ni almashtiring, `docker compose up -d` |
| Har qanday qizil xato | Reklama kabineti → **«Sababini tekshirish»**: token kimniki, unda `ads_read` bormi, token qaysi reklama hisoblarini ko'radi va har bir hisob bo'yicha xulosa hamda nima qilish kerakligi chiqadi (hech narsa o'zgartirilmaydi) |
| «…biriktirilmagan» / `Ad account owner has NOT grant ads_management or ads_read permission` | Hisob System user'ga biriktirilmagan: business.facebook.com/settings → Users → **System users** → `Lisan platforma` → **Assign assets** → Ad accounts → shu hisob → «View performance» → Save. Hisob ro'yxatda **yo'q** bo'lsa — u boshqa biznesniki (masalan, targetolog o'z biznesida yoki shaxsiy profilida ochgan): Accounts → Ad accounts → **Add → Request access to an ad account** → hisob ID'si → egasi tasdiqlaydi → so'ng biriktiring. Token qayta yaratilmaydi |
| «Meta API kirishini yopib qo'ygan» / `API access blocked` | Bu ruxsat emas, **cheklov**: business.facebook.com → **Account Quality** (Hisob sifati) — reklama hisobi, biznes yoki profil cheklanganmi (bo'lsa — «Request review»); developers.facebook.com/apps → ilova → Dashboard'dagi qizil ogohlantirishlar (Data Use Checkup va h.k.); Ads Manager'da hisobning o'zida «restricted / disabled» yozuvi. Hisob boshqa biznesniki bo'lsa — o'sha biznesga ulash kerak (yuqoridagi qator) |
| «Reklama hisobi topilmadi» | `META_AD_ACCOUNT_IDS` dagi raqamni Ads Manager havolasidagi `act=` bilan solishtiring |
| Balans ko'rinmaydi, «to'lanadigan summa» chiqadi | Hisob karta bilan to'lanadi (oldindan pul turmaydi) yoki System user'da «Manage» ruxsati yo'q |
| Summalar Ads Manager'dan farq qiladi | Ads Manager'da ham shu davr va vaqt zonasini tanlang; oxirgi 7 kun har soatda yangilanadi |
| «System users» → «Add» kulrang | Biznesda hali ilova yo'q — 0-qadam, so'ng sahifani yangilang (F5) |
| Dasturchi ro'yxatida SMS kelmaydi, «too many phone numbers» / «снизить активность» | Meta vaqtincha chekladi: **24 soat kuting**, keyin bitta raqam bilan **bir marta** urining (qayta-qayta bosish cheklovni uzaytiradi). Kutmaslik uchun — ilovani biznesdagi boshqa admin yaratsin (0-qadam), qolganini o'zingiz qilasiz |
| «Generate token» / «Assign assets» ishlamaydigan (eski) raqamga SMS so'raydi | Raqam biznesning o'ziga bog'langan — kim bossa ham shu raqamga ketadi. Doimiy yechim: SIM-kartani operator ofisida tiklash. **Vaqtincha (60 kun):** ilova admini developers.facebook.com/tools/explorer → Meta App: `Lisan platforma`, User Token, ruxsat `ads_read` → «Generate Access Token» → token'ni developers.facebook.com/tools/debug/accesstoken da **«Extend Access Token»** bilan 60 kunlikka uzaytiradi → `META_ADS_TOKEN`. 60 kundan keyin «Meta tokeni eskirgan» chiqadi — shu qadamlar qaytariladi |
| Ads Manager'da bo'sh, sozlanmagan hisob ochiladi | Bu boshqa (shaxsiy) hisob — tegmang. Kerakli hisoblar: Settings → Accounts → **Ad accounts** (biznesga tegishli, kampaniyalari bor); ID'lari `META_AD_ACCOUNT_IDS` ga vergul bilan |

## 5v. Rahbar bosh sahifasi — 5 ta ko'rsatkich

Rahbar kirganda **Bosh sahifa**da faqat beshta karta turadi: **Sotuv, Marketing, KPI, Moliya, Ta'lim**. Kartani bossangiz,
pastida o'sha ko'rsatkichning to'liq jadvallari ochiladi. Tepadagi strelka bilan oy almashadi. Boshqa xodimga ham ochish mumkin:
Xodimlar → odam → «Qo'shimcha ruxsatlar» → **«Rahbar dashboardi»** (unda oyliklar va foyda ham ko'rinadi).

| Karta | Nima hisoblanadi |
|---|---|
| **Sotuv** | Shu oyda kelgan lidlar voronkasi (har bosqich foizi lid sonidan). Reja / Fakt / Prognoz: menejerlar va kanallar (Lid, Eski baza, Tavsiya, Boshqa) bo'yicha. Yangi sotuv, o'rtacha chek |
| **Marketing** | Kunlik jadval: byudjet 4 qismda (tanilish, qiymat tanilishi, sotuv, qayta sotuv), lid, CPL, sotuv, CAC. 15 haftalik ROI rejasi. Kontentlar |
| **KPI** | Har xodimga alohida karta: KPI balli, har bir KPI (reja, fakt, indeks, koeffitsient, qiymati, jami), shaxsiy savdo foizi, oylik va umumiy ish haqi |
| **Moliya** | Foyda-zarar: tushum → yalpi foyda → sof foyda (reja, fakt, prognoz, o'tgan oy). Qarz yoshi, qarzdorlar, kurslar daromadliligi, choralar va oy yakuni uchun uchta prognoz |
| **Ta'lim** | Faol o'quvchilar, kelgan va ketgan, darslar, davomat, saqlab qolish, o'qituvchilar va kurslar |

**Asosiy formulalar**

- Prognoz = fakt ÷ o'tgan kun × oydagi kun. Holat (Yaxshi / Ehtiyot / Xavf) prognozni reja bilan solishtiradi — yarim oylik faktni
  to'liq oy rejasi bilan emas.
- CPL = byudjet ÷ lid, CAC = byudjet ÷ yangi sotuv, ROI = (yangi sotuv tushumi − byudjet) ÷ byudjet.
- KPI bonusi = mukofot × ulush × indeks (fakt ÷ reja) × koeffitsient. Koeffitsient va shaxsiy savdo foizlari «KPI → KPI sozlamalari»da;
  chegaralar «shu foizgacha» deb o'qiladi (masalan 80% → 70–80 oralig'i).
- KPI balli = indekslarning ulush bo'yicha o'rtachasi. 100 — reja to'liq bajarilgan, undan oshishi ham mumkin. Fakti yo'q ko'rsatkich
  ballga qo'shilmaydi. Ish haqi balldan emas, har bir KPI'ning o'z indeksi va koeffitsientidan hisoblanadi.
- Oy yakuni: *Pessimist* — hech narsa qilinmasa; *Baza* — choralar ehtimoliga qarab; *Optimist* — hammasi bajarilsa. Ehtimollar
  «Moliya → Qoidalar»da o'zgaradi.
- Tushumga faqat tasdiqlangan pul kiradi: Stripe darhol, Zelle va so'm — siz tekshirgach.

**Bir marta kiritib qo'yiladi** (oy boshida; har bo'limdagi «Reja kiritish» tugmasi)

1. **Sotuv → Reja kiritish** — har menejerga kanal bo'yicha summa. «O'tgan oydan ko'chirish» tugmasi bor.
2. **Moliya → Reja kiritish** — kamida «O'qituvchilar» summasi (shundan keyin foyda rejasi chiqadi) va «Oy boshidagi kassa» (kassa
   qoldig'i uchun). Bo'sh qolgani o'zi hisoblanadi.
3. **KPI** — xodimning yonidagi «KPI belgilash»: oylik, mukofot, 3 tagacha ko'rsatkich. Ulushlar jami 100% bo'lishi kerak. Keyin
   kartasidagi qalamcha bilan o'zgartiriladi. Kartadagi rasm xodim profilidagi «Profil rasmi»dan olinadi, bo'lmasa bosh harflari turadi.
4. **Marketing → Haftalik ROI rejasi** — «Excel'dagi rejani qo'yish» tugmasi tayyor rejani yozadi.
5. **Ta'lim → Reja kiritish** — faol o'quvchi, davomat va boshqalar.

Facebook va Instagram xarajati Meta'dan o'zi keladi. Boshqa reklama xarajatini «Marketing → Xarajat qo'shish»da sana bilan yozing.
Platformada yozilmaydigan pullar (ijara, soliq va hokazo) Moliya kartasida yo'q.

### O'sha hisob bo'limlarning o'zida ham

Har bir ko'rsatkich o'z menyusida ham bor va **bitta hisobdan** olinadi, shuning uchun bosh sahifa bilan bir xil son chiqadi.
Reja qaysi birida kiritilsa ham, ikkalasida o'zgaradi.

| Ko'rsatkich | Menyu | Qo'shimcha nima bor | Kim ko'radi |
|---|---|---|---|
| Sotuv | CRM → **Sotuv hisoboti** | voronkaning hozirgi holati, rad sabablari, manbalar, kurslar, yaqin sinovlar, qotib qolgan lidlar, qarzdorlar | rahbar, moliya, sotuv, administrator, dasturchi, targetolog |
| Marketing | Marketing → **Marketing hisoboti** | lidlar bilan ishlash: bog'lanildi, birinchi javob, qo'ng'iroqlar, menejerlar | rahbar, moliya, targetolog, dasturchi |
| KPI | Moliya → **Xodimlar KPI** | — | rahbar, moliya |
| Moliya | Moliya → **Moliya** | cho'ntaklar, kunlik tushum | rahbar, moliya |
| Ta'lim | Ta'lim → **Ta'lim hisoboti** | ketib qolish xavfi | rahbar, moliya, administrator, dasturchi |

- **Davr:** Sotuv va Marketing'da «Oy» yoki oxirgi 7 / 30 / 90 kun. Reja va prognoz oylik, shuning uchun faqat «Oy»da chiqadi.
- **Filtr** (menejer, manba, kurs, kampaniya) hamma sonlarni birga o'zgartiradi. Reklama xarajati menejer bo'yicha bo'linmaydi: unda
  byudjet, CPL, CAC va ROI o'rnida «—» turadi. Rejani filtrsiz holatda kiritasiz.
- **Sotuv menejeri** pulni faqat o'ziniki bo'yicha ko'radi. Lid, sotuv soni va konversiya hammaniki.
- **Oyliklar** avvalgidek coin bo'yicha to'lanadi. Yonidagi «KPI bo'yicha» ustuni «Xodimlar KPI»dagi umumiy ish haqini ko'rsatadi.
- **Lid sanasi** — odam kelgan kun. Oldin kiritilgan lidlarning sanasi yangilanishdan keyin bir marta o'zi to'g'rilanadi.

## 6. Ilova va panel

- **Telefonda:** bot chatining pastida **«Ilova»** tugmasi (yoki `/app`). Har kim o'z roliga mos ekranni ko'radi.
- **Kompyuterda:** brauzerda `https://<domen>/panel/` → telefonda QR kodni skanerlang → botda **«✅ Kirish»**.
  Telegram Desktop'dan: botga `/panel` yozing → **«💻 Panelga kirish»** tugmasi.
  Sessiya 7 kun saqlanadi; chiqish — chap pastda o'z ismingizni bosing → «Chiqish».

### Bosh sahifa va yangi interfeys

Xodim (rahbar, moliya, administrator, sotuvchi, dasturchi) ilovani ochganda birinchi **«Bosh sahifa»** chiqadi
(kurs ekspertida — «Kurslar»). **Rahbarda** u faqat 5 ta ko'rsatkichdan iborat (5v-bo'lim). Qolgan xodimlarda:

| Blok | Nima ko'rsatadi | Kim ko'radi |
|---|---|---|
| Ko'rsatkichlar (yuqorida) | Tushum, faol o'quvchilar, darslar, davomat, yangi lidlar, lid → to'lov. Yonida yashil/qizil strelka — **o'tgan oyning shu kunlari** bilan solishtirish (1–7 dekabr ↔ 1–7 noyabr), ostida 12 haftalik trend | pul — faqat rahbar va moliya |
| Diqqat talab qiladi | Muddati o'tgan vazifalar, qizil xabarlar, qarzdorlar, xavfi yuqori o'quvchilar, tekshirilmagan darslar, kutayotgan to'lovlar, amaliyot tekshiruvi, saralanmagan lidlar. Eng muhimi tepada; bosilsa — kerakli bo'lim ochiladi | hamma xodim |
| Tushum grafigi | 12 hafta bo'yicha; ustun ustiga sichqoncha olib borilsa — hafta va summa | rahbar, moliya |
| Darslar grafigi | So'nggi 14 kun: o'tildi / qoldirildi | rahbar, moliya, administrator |
| Lidlar | Haftalik yangi lidlar va shu oy kelganlar qayerda: jarayonda / to'lov qildi / rad etildi | rahbar, moliya, sotuvchi (faqat o'z lidlari) |
| Bugungi darslar, vazifalarim, o'quvchilar tarkibi, Ta'lim | Kunlik ish ro'yxati | roliga qarab |

Boshqa qulayliklar (kompyuter paneli):

- **Tezkor qidiruv — `Ctrl + K`** (Mac'da `⌘ K`) yoki `/`: bo'lim nomi yoki o'quvchi ismini yozing → `Enter`.
  O'quvchi kartasi shu yerning o'zida ochiladi.
- **Chap menyu guruhlari yig'iladi** (Ta'lim, Jamoa, CRM, Marketing, Moliya, Tizim — sarlavhasini bosing); yuqoridagi tugma
  menyuni **ixcham ikonlar qatoriga** aylantiradi. Tanlov shu kompyuterda eslab qolinadi.
- **Bitta bandda bir nechta sahifa** — tepadagi varaqlar bilan almashadi: **Kurslar** ichida Amaliyot tekshiruvi va Kutubxona,
  **Tekshiruv** ichida Darslar, Yozishmalar va Shikoyatlar. Marketing (hisobot, reklama kabineti, lid manbalari) — CRM'dan alohida guruh.
- **Shaxsiy menyu** — chap pastda o'z ismingiz (telefonda — yuqori o'ngdagi harfli belgi): mening profilim, rollar bo'yicha
  kirish (rahbarda), chiqish. **Kun / tun rejimi** tugmasi har bir bo'limda
  yuqori o'ng burchakda (panelda ham, botdagi ilovada ham). Tugma bosilmaguncha Telegram yoki kompyuter mavzusi ishlaydi.
- **Asosiy tugma doim bir joyda**: «O'quvchi qo'shish», «Yangi lid», «Yangi vazifa», «Yangi kurs», «Fayl yuklash» — kompyuterda
  sahifaning yuqori o'ng burchagida (ko'k), telefonda pastdagi ko'k tugma.
- **«Telefon»** (IP telefoniya) va **«Xodim qo'shish»** (ko'k «+») — kompyuterda ham, telefonda ham **pastki o'ng burchakda**.
- **Brauzerning «orqaga» tugmasi** oldingi bo'limga qaytaradi, sahifa yangilansa — o'sha bo'lim ochiladi. Telefonda «Yana» ichidan
  ochilgan bo'limdan Telegram'ning «Orqaga» tugmasi bilan qaytiladi.
- **Vazifalar** muddati bo'yicha guruhlangan ro'yxat: Muddati o'tgan → Bugun → Ertaga → Keyinroq → Muddatsiz. Chapdagi doira —
  «bajarildi», qatorning o'zi — kerakli joyni (lid, o'quvchi, dars) ochadi.
- **Moliya** sahifasi — rahbar bosh sahifasidagi «Moliya» ko'rsatkichining o'zi (5v-bo'lim), ostida kunlik tushum grafigi (karta / Zelle / so'm) va cho'ntaklar.

### Filtr va saralash

O'quvchilar, Xodimlar, Voronka, Chatlar, Kontaktlar, Sotuv hisoboti, Marketing, Reklama kabineti, Lid manbalari, LTV va reklama,
Vazifalar, Shikoyatlar, Yozishmalar, To'lovlar va Oyliklar bo'limlarida bir xil ishlaydi: qidiruv, filtrlar, saralash ro'yxati va
**↑/↓** (tartibni almashtirish). Kompyuterda jadval sarlavhasini bosish ham saralaydi, telefonda filtr va saralash qidiruv yonidagi **«Filtr»** tugmasi ostida.
Tanlangan saralash shu qurilmada eslab qolinadi; «tozalash» filtrni olib tashlaydi. Bitta yozuvli ro'yxatda bu qator chiqmaydi.

Marketingda kampaniya, kanal yoki menejer bo'yicha filtrlansa, «Lid narxi (CPL)» chiqmaydi: xarajat faqat manba bo'yicha ma'lum.

### Darslar — Google Kalendar ko'rinishi

**Ta'lim → Darslar** endi uzun ro'yxat emas, **kalendar**: chapda soatlar, tepada kunlar, har bir dars
o'z vaqtida turadi va balandligi davomiyligiga teng (1 soatlik dars — 1 katak).

| Nima | Qanday |
|---|---|
| Ko'rinish | **Kun / 3 kun / Hafta / Ro'yxat** tugmalari. Kompyuterda — Hafta, telefonda — Kun (tanlov eslab qolinadi). «Ro'yxat» — eski ko'rinish |
| Sanalar | **Bugun** — bugungi kunga qaytadi; **‹ ›** — oldingi/keyingi kun (hafta). Hafta **dushanbadan** boshlanadi. Kun sarlavhasi (masalan «SE 15») bosilsa — o'sha kun ochiladi, ostida shu kundagi darslar soni |
| Hozirgi vaqt | Qizil chiziq; ochilganda kalendar o'zi hozirgi soatga aylanadi |
| Ranglar | Ko'k — rejada, yashil — ketmoqda, kulrang + yashil chiziq — o'tildi, qizil — kelmadi, o'chirilgan — bekor, binafsha — sinov darsi. Izoh kalendar tepasida |
| Bir vaqtdagi darslar | Yonma-yon turadi (Google'dagidek); ustiga sichqoncha olib borilsa — to'liq ma'lumot |
| Dars bosilsa | Dars oynasi ochiladi: boshlash, tugatish, «O'quvchi kelmadi», Zoom/xona, administrator amallari |
| O'qituvchi tanlash | Rahbar va administrator: «Hamma o'qituvchilar» ro'yxatidan bittasini tanlab, faqat uning jadvalini ko'radi. O'qituvchi faqat o'z darslarini ko'radi |
| Vaqt zonasi | Hamma vaqt foydalanuvchining zonasida (odatda Toshkent) — pastda yozib qo'yilgan |

Tepada faqat ikkita ixcham blok qoladi: **sinovdan keyingi qarorlar** (bitta kartada, har o'quvchi bir qatorda:
«Rozi» / «Rozi emas») va **keyingi dars** qatori (vaqtgacha sanoq va tugmalar; vaqt o'tib ketgan bo'lsa — sarg'ish hoshiya,
«Boshlanish vaqti o'tdi»).

### Rahbarni (super admin) qo'shish yoki almashtirish

Rahbar — serverdagi `.env` faylidagi `OWNER_TG_IDS` qatori (Telegram ID, bir nechta bo'lsa vergul bilan).

1. Yangi rahbar Telegram'da **@userinfobot** ga yozadi → o'z ID raqamini oladi.
2. Serverda: `cd /opt/lisan` → `nano .env` → `OWNER_TG_IDS=` qatoriga yangi ID ni qo'shing
   (`OWNER_TG_IDS=eski_id,yangi_id`) → `Ctrl+O`, Enter, `Ctrl+X` → `bash deploy/update.sh`.
3. Yangi rahbar botga `/start` yozadi — avtomatik **Rahbar** bo'ladi (panelga ham kiradi).
4. Eskisini olib tashlash kerak bo'lsa: uning ID sini `OWNER_TG_IDS` dan o'chiring → `bash deploy/update.sh` →
   yangi rahbar panelda **Jamoa → Xodimlar → eski rahbar → «O'chirish (faolsizlantirish)»**.
   O'zini o'chirib bo'lmaydi, oxirgi rahbarni ham; ID `.env` da turgan bo'lsa, panel avval uni olib tashlashni so'raydi
   (aks holda botga yozishi bilan yana Rahbar bo'lib qoladi).

## 7. Kundalik ishlar

| Nima | Buyruq (serverda, `/opt/lisan` ichida) |
|---|---|
| Holatni tekshirish | `docker compose exec bot python -m lisanbot.doctor` |
| Loglar | `docker compose logs -f bot` |
| Yangilash | `sudo bash deploy/update.sh` (oldin backup oladi) |
| Qayta ishga tushirish | `docker compose restart bot` |
| Backup | har kuni 03:00 — `backups/` papkasida, Storage Box'da (ulangan bo'lsa) va Nodirga Telegram'da |
| Disk / Storage Box holati | Panel → Sozlamalar → Tizim holati, yoki `doctor` |
| Backupdan tiklash | `sudo bash deploy/restore.sh backups/lisan_YYYYMMDD_HHMM.sql.gz` |
| Kompyuterdagi bazani ko'chirish | `sudo bash deploy/import_pc.sh /root/kochirish.zip` (4a-bo'lim) |
| Storage Box ulash | `sudo bash deploy/storagebox.sh` (4b-bo'lim) |
| To'xtatish | `docker compose down` (ma'lumot o'chmaydi) |

## 8. Ixtiyoriy integratsiyalar

`.env` ga qo'shib, `docker compose up -d` qiling:

- **Stripe (karta):** `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`. Stripe Dashboard → Webhooks →
  `https://<domen>/webhooks/stripe`, hodisalar: `checkout.session.completed`, `checkout.session.async_payment_succeeded`,
  `checkout.session.async_payment_failed`, `checkout.session.expired`, `charge.dispute.created`.
- **Zoom:** Marketplace → Webhook ilova → Secret Token → `ZOOM_WEBHOOK_SECRET`; URL `https://<domen>/webhooks/zoom`;
  hodisalar `meeting.participant_joined`, `recording.completed`, `recording.transcript_completed`.
- **Claude (sinov darsi tahlili):** `ANTHROPIC_API_KEY`.
- **Suhbat tahlili (qo'ng'iroqlar):** kalit kerak emas, o'z serverimizda ishlaydi — 5t-bo'lim.
- **Ovozli yordamchi (telefonga o'zi javob beradi):** `ELEVENLABS_API_KEY` — 5u-bo'lim.
- **RingCentral (IP telefoniya):** `RINGCENTRAL_CLIENT_ID`, `RINGCENTRAL_CLIENT_SECRET`, `RINGCENTRAL_JWT`, `RINGCENTRAL_WIDGET_CLIENT_ID` — 5k-bo'lim.
- **Quo (IP telefoniya, ixtiyoriy):** `QUO_API_KEY`, `QUO_WEBHOOK_SECRET` — 5k-1-bo'lim.
- **Meta reklama kabineti (balans va xarajat):** `META_ADS_TOKEN`, `META_AD_ACCOUNT_IDS` — 5o-bo'lim.
- **Monitoring:** healthchecks.io'da check yarating → `HEALTHCHECK_URL`. Bot to'xtasa Nodirga SMS/email keladi.

## 9. Muammolar

| Belgi | Sabab va yechim |
|---|---|
| `doctor`: «Telegram'ga ulanib bo'lmadi» | Token xato — `.env` dagi `BOT_TOKEN` ni tekshiring |
| Panel/ilova brauzerda ochilmaydi: `ERR_ADDRESS_INVALID` (serverda `doctor` → 200) | Siz ulangan tarmoq (universitet, ofis Wi-Fi) `sslip.io` manzillarini to'sadi. Tekshirish: telefonda mobil internet bilan oching. Shu kompyuterda: brauzer sozlamalari → qidiruvga «DNS» → **«Безопасный DNS»** → Cloudflare (1.1.1.1). Doimiy yechim — o'z domeningiz (3.5-bo'lim): A-yozuv → server IP, `.env` da `DOMAIN=` ni almashtirib `docker compose up -d` |
| Marketing → Statistikada «Lidlar» Google jadvaldagi qatorlardan ko'p | «Lidlar» — bir odam bir marta sanaladi, lekin hamma kanallar birga: jadval + Telegram bot + qo'lda qo'shilganlar. Pastdagi **«Kanal»** bo'limida har biri alohida: «Jadval: …» qatori — jadvaldan kelganlar. Jadval bilan solishtirganda davr bir xil bo'lsin (jadvalda 30 kundan eski qatorlar ham bo'lishi mumkin). Bir odam anketani ikki marta to'ldirsa yoki menejer uni qo'lda ham qo'shgan bo'lsa — bitta lid, ikkinchisi «takror» ustunida |
| Boshqa kompyuterdan serverga kirib bo'lmaydi (`ssh` parol so'raydi) | Server faqat SSH kalit bilan kiradi. Hetzner Console → server → **Rescue → Reset root password** → server sahifasidagi **`>_`** (brauzer konsoli) → `root` + yangi parol. Yangi kompyuterni ulash: unda `ssh-keygen -t ed25519`, `cat ~/.ssh/id_ed25519.pub` qatorini GitHub → Settings → SSH keys ga qo'shing, konsolda `ssh-import-id-gh <github-login>`. Brauzer konsoli Shift belgilarini (`: > _ |`) buzishi mumkin — shu buyruqda ular yo'q |
| Xodim (menejer, moliya, sotuv…) havolani ochdi, lekin o'quvchi bo'lib kirdi yoki «akkaunt boshqa profilga ulangan» chiqdi | Havoladan oldin botga kontakt yuborgan — bot unga o'quvchi profili ochgan. Endi shaxsiy havolani **yana bir marta** ochsin: to'lovi/darsi yo'q o'quvchi profili (lid, yo'qotilgan — farqi yo'q) avtomatik o'chiriladi va «⛔️ O'chirilganlar» ga tushadi, xodim o'z roliga o'tadi. Akkaunt haqiqiy o'quvchiga (to'lovi/darsi bor) ulangan bo'lsa — bot buni aytadi va havolani bergan odamga xabar keladi: o'sha o'quvchini «O'chirish», keyin havolani qayta ochish |
| O'quvchini o'chirdim, lekin ro'yxatda turibdi | Tuzatildi: «O'chirish» — to'liq o'chirish. O'quvchi botdan uziladi (Telegram akkaunti bo'shaydi), hamma ro'yxat, qidiruv, «Rollar bo'yicha kirish», sotuv voronkasi va hisobotlardan chiqadi, kelgusi darslari bekor bo'ladi, vazifa va eslatmalari to'xtaydi — faqat O'quvchilar → «⛔️ O'chirilganlar» da turadi. Qaytarish: o'sha yerda → o'quvchi → «Qayta yoqish» (darslari qaytadi), keyin «Yangi havola» berib botga qayta kiritiladi. O'quvchini Axmadali va Umida o'chiradi, xodimni — faqat Axmadali |
| «Rollar bo'yicha kirish» da yo'qotilgan / botdan uzilgan o'quvchilar turibdi | Endi u ro'yxatda o'chirilgan, yo'qotilgan va tugagan o'quvchilar chiqmaydi. Ortiqcha profilni (masalan, xodimning takroriy nusxasi) butunlay olib tashlash: o'quvchi → «Boshqa amallar» → «O'chirish» — u faqat «⛔️ O'chirilganlar» da qoladi |
| Panel ochilmaydi / HTTPS xatosi | DNS A-yozuv server IP ga qaramagan yoki 80/443 yopiq. `docker compose logs caddy` |
| «Ilova» tugmasi yo'q | `DOMAIN` bo'sh yoki https ishlamayapti — `doctor` ni ishga tushiring |
| Xodim «Ro'yxatdan o'tmagansiz» deydi | Havola eskirgan (14 kun) — `/reinvite <id>` |
| Kunlik hisobot kelmayapti | `WORK_GROUP_CHAT_ID` noto'g'ri yoki bot guruhda emas |
| Bot javob bermaydi | `docker compose ps` → `docker compose logs --tail 100 bot` → xatoni Nodirga yuboring |
| Kompyuterda: `lookup api.trycloudflare.com: getaddrinfow ... no data of the requested type` | **DNS** bu nomni bermayapti (provayder yoki kompyuter sozlamasi). Bot o'zi DNS-over-HTTPS bilan aylanib o'tadi. Bo'lmasa, Windows'da: **Win+R** → `ncpa.cpl` → ishlatayotgan ulanish (Wi-Fi/Ethernet) → o'ng tugma → **Properties** → **Internet Protocol Version 4 (TCP/IPv4)** → **Properties** → «Use the following DNS server addresses»: `1.1.1.1` va `8.8.8.8` → OK. Keyin `cmd` da `ipconfig /flushdns` va botni qayta ishga tushiring |
| Video darsda tasvir xira / qotadi, ovoz bo'linadi | Yangilangandan keyin o'qituvchi ↔ o'quvchi HD (720p), ovoz ustuvor. Plitka burchagidagi belgiga qarang: `HD` bo'lmasa — ekranda sababi chiqadi. «Internetingiz sekin» — Wi-Fi ga yaqinlashing yoki 4G/5G; boshqa qurilmalarda video/yuklab olishni to'xtating. «Qurilma yuklangan» — ortiqcha dastur va brauzer oynalarini yoping, fonni xiralashtirishni o'chiring. Kuzatuvchilar kamerasini yoqmasin. Telegram ichida emas, «Brauzerda ochish» bilan kiring |
| «Diskda joy kam» xabari keldi | Serverda 10 GB dan kam joy qoldi — bot eski yozuvlarni o'zi ko'chirdi/o'chirdi. Doimiy yechim: Storage Box ulang (4b-bo'lim), Hetzner'da serverni kattaroqqa o'tkazing (Rescale) yoki Sozlamalarda `video_keep_days` ni kamaytiring |
| «Storage Box ulanmagan» xabari / `doctor` da ❌ | Disk uzilgan (parol o'zgargan yoki tarmoq). Serverda: `sudo mount -a`, bo'lmasa `sudo bash deploy/storagebox.sh` (yangi parol bilan). Uzilgan paytda Storage Box'dagi yozuvlar ochilmaydi, lekin o'chmaydi — ulangach yana ko'rinadi |
| Sinov belgilashda «O'qituvchi» ro'yxati bo'sh | Faol o'qituvchi yo'q. Endi oynada sababi yoziladi: o'qituvchi o'chirilgan bo'lsa — Xodimlar → o'qituvchi → «Qayta yoqish»; yangi o'qituvchi — rahbar Xodimlar → «+» → O'qituvchi, so'ng unga havola yuboradi. Ro'yxat har safar yangidan olinadi — qo'shilgan o'qituvchi sahifani yangilamasdan chiqadi |
| Telefon internetida ishga tushirdim, kompyuter internetiga o'tsam — panel ishlamay qoldi | Kompyuter provayderi `*.trycloudflare.com` ni DNS da bloklaydi — tunnel ishlayapti (mobil internetdagi telefonlar va AQShdagi o'quvchilar ilovani ochadi), lekin shu kompyuterdagi brauzer bu manzilni topolmaydi. Shu kompyuterda panelni **`http://localhost:8080/panel/`** dan oching (yoki paneldagi «Shu kompyuterda ochish» tugmasi) — u internetga bog'liq emas. Shu Wi-Fi dagi telefonlar uchun: routerda DNS ni `1.1.1.1` / `8.8.8.8` qiling yoki telefonda «Shaxsiy DNS» → `dns.google` |
| Tunnel ulandi, lekin telefonda ilova ochilmaydi (O'zbekistonda) | Telefon provayderi ham `trycloudflare.com` ni bloklagan. Android: Sozlamalar → Tarmoq → **Shaxsiy DNS (Private DNS)** → `dns.google`. iPhone: «1.1.1.1» ilovasi. AQShdagi o'quvchilarda bu muammo yo'q. Doimiy yechim — serverga o'rnatish (3-bo'lim) |

## Server o'rniga o'z kompyuteringizda sinab ko'rish

Docker Desktop o'rnating, keyin:

```bash
cp .env.example .env     # BOT_TOKEN, OWNER_TG_IDS, POSTGRES_PASSWORD ni to'ldiring
cloudflared tunnel --url http://localhost:8080   # vaqtinchalik https manzil beradi
# chiqqan xxxx.trycloudflare.com ni .env dagi DOMAIN ga yozing, so'ng:
docker compose -f docker-compose.yml -f deploy/docker-compose.local.yml up -d --build db bot
```

Telegram'siz faqat dizaynni ko'rish: `python scripts/webapp_preview.py` (demo ma'lumot bilan).
