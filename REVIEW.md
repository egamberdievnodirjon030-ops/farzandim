# v1.1 hujjatning tanqidiy tahlili va yechimlar

Hujjat yaxshi asos: rollar, pul oqimi va SLA aniq yozilgan, 12-bo'limdagi hisob-kitoblar to'g'ri
(tekshirildi: $12 − $4 − $2.40 − $0.60 = $5.00; $9.60 → $3.20; $16 → $8.00; oylik jadval ham to'g'ri).
Lekin bir nechta qoida bir-biriga zid, ba'zi holatlar umuman yozilmagan, ba'zilari esa texnik jihatdan
bajarib bo'lmaydi. Quyida — muammo, nega xavfli, yechim va botdagi holati.

**Belgilar:** ✅ botda amalga oshirildi · ⚙️ amalga oshirildi va `/set` bilan spec variantiga qaytarsa bo'ladi ·
🧭 qaror yoki xarajat kerak (kod emas).

## 🔴 Kritik — tuzatilmasa tizim buziladi yoki pul yo'qotiladi

| № | Muammo | Nega xavfli | Yechim | Holat |
|---|---|---|---|---|
| 1 | **To'lov modeli ikki xil.** 4-bo'lim: «darslar to'lov davridan oshmaydi» (28 kunlik davr). 6-bo'lim freeze misoli: «12 ta darsga to'lagan, 6 tadan keyin freeze… qolgan 6 ta o'tilmaguncha pul olinmaydi» (darslar soni). | Davr modelida freeze, ko'chirish, qayta dars, bayramlar har safar «administrator hal qiladi» bo'ladi — qo'lda ish va nizo. | **Paket modeli:** o'quvchi N ta dars sotib oladi (kun × 4 × oy). Balans = to'langan − yechilgan darslar. Keyingi to'lov sanasi = qoplanmagan birinchi dars vaqti. Freeze, ko'chirish, qayta dars avtomatik to'g'ri hisoblanadi. | ✅ |
| 2 | **Vaqt zonalari yo'q.** O'quvchilar AQShning turli zonalarida, xodimlar Toshkentda; AQShda yozgi vaqt (DST) bor, O'zbekistonda yo'q. | «19:00» kimning vaqti? Yiliga 2 marta barcha darslar Toshkent vaqtida 1 soatga suriladi — eslatmalar va smenalar adashadi. | Jadval o'quvchi zonasida saqlanadi, bazada UTC. Har kimga o'z vaqti ko'rsatiladi. Shtat → zona avtomatik (ko'p zonali shtatlar uchun `/tz` bilan qo'lda). | ✅ |
| 3 | **No-show teskari rag'bat.** Kech ko'chirish so'rasa — dars kuyadi; umuman kelmasa — 24 soatda bepul qayta dars. O'qituvchi esa 15 daqiqa kutib $0 oladi. | O'quvchi uchun ogohlantirmasdan kelmaslik foydaliroq. O'qituvchi vaqti bepul yo'qotiladi. | `first_free`: paketda 1-marta bepul qayta dars, keyingilari kuyadi; dars kuysa o'qituvchiga stavkaning 50%. | ⚙️ `student_no_show_policy` = `first_free` / `makeup` (spec) / `burn` |
| 4 | **Chegirmalar qo'shiladimi — yozilmagan.** 1-to'lov 10% + sodiqlik «1–3 oy 5%» = 15%? Shaxsiy chegirma bilan-chi? | Har menejer har xil hisoblaydi, marja nazoratsiz tushadi (20% dan pastda Truck darsidan $3 dan kam qoladi). | Chegirmalar **qo'shilmaydi** — eng kattasi olinadi, umumiy chegara 20%. Prepay qo'llansa sodiqlik o'chadi (spec). | ⚙️ `max_discount_pct` |
| 5 | **Smena xatosi va SLA tunda.** «morning 04:00–01:00» — 21 soat (ehtimol 04:00–10:00). AQSh kechki darslari = Toshkent 04:00–10:00. A guruh SLA 5 daqiqa, lekin administrator bitta. | 16:00–23:00 smenadagi bitta administrator tungi darslardagi muammoga 5 daqiqada javob bera olmaydi → KPI har oy «bajarilmagan». | SLA soati faqat mas'ulning smenasi ichida yuradi; vazifa smenadagi administratorga boradi; hech kim smenada bo'lmasa — hammasiga. **Tungi smenaga ikkinchi administrator yoki navbatchi kerak.** | ✅ + 🧭 |
| 6 | **«Bot to'xtasa Nodirga darhol xabar boradi».** | To'xtagan bot o'zi xabar yubora olmaydi. | Tashqi «dead man's switch» (healthchecks.io): bot har 10 daqiqada ping yuboradi, kelmasa servis Nodirga SMS/email yuboradi. `/health` endpoint, kunlik backup Nodirga Telegram orqali. | ✅ |
| 7 | **AI tahlili o'zbekcha darsda ishlamaydi.** Zoom avtomatik transkripti o'zbek tilini qo'llab-quvvatlamaydi; sinov darslari aralash tilda. | Kontakt, 8 bosqich, gapirish ulushi tekshiruvi asosiy holatda bo'sh qaytadi. | Transkript bo'lsa — gapirish ulushi + Claude tahlili; 6 soatda transkript kelmasa — administratorga qo'lda tekshiruv vazifasi. Keyingi qadam: o'zbekchani taniydigan STT (masalan Google Speech-to-Text uz-UZ) va Zoom'da «har ishtirokchi uchun alohida audio» ni yoqish. | ✅ + 🧭 |
| 8 | **Zoom litsenziyasi.** Bulut yozuvi pullik rejada; bitta litsenziya bir vaqtda faqat bitta uchrashuv o'tkaza oladi. | Parallel dars o'tadigan har bir o'qituvchiga alohida litsenziya kerak — byudjetda yo'q. | Har faol o'qituvchiga litsenziya (Zoom Pro/Business) yoki «tizim 5%» ichidan rejalashtirish. | 🧭 |
| 9 | **«Har bir to'lovni Axmadali alohida tekshiradi».** | Axmadali band bo'lsa o'quvchi darslari to'xtab turadi — 1 soatlik chegirma ham, ishonch ham yo'qoladi. | Qabul qiluvchi (yangi o'quvchi — sotuvchi, keyingi oylar — administrator) tasdiqlaydi, darslar darhol qo'shiladi. Axmadali har to'lov haqida xabar oladi va keyin «✅ Tekshirildi / ⚠️ Muammo» bosadi; muammo — Umida ga qizil vazifa. | ✅ |
| 10 | **«Pul umuman qaytarilmaydi».** | AQShda karta egasi bank orqali chargeback ochadi; Stripe har nizo uchun komissiya oladi, qoidalar to'lovdan oldin ko'rsatilmagan bo'lsa nizo yutqaziladi. | Botga kirishda qoidalar (yozuv, ko'chirish, no-show, qaytarilmaslik, freeze) ko'rsatiladi va «Roziman» bosiladi; Stripe nizosi — darhol qizil xabar. Ommaviy oferta matnini yurist bilan tasdiqlash tavsiya etiladi. | ✅ + 🧭 |
| 11 | **Retention formulasi yo'q**, lekin $50 bonus unga bog'liq. | Har oy «85% bo'ldimi?» bahsi. | Retention = oy boshida faol (yoki freeze) bo'lgan o'quvchilar ichidan oy oxirida ham faol/freeze qolganlar ulushi. | ✅ (formula tasdiqlansin) |
| 12 | **Administrator «fiks $100» vazifalar bo'yicha taqsimlanadi** — demak fiks emas; har amalda «+X coin» ko'rsatish va oy oxirida 100 ga bo'lish bir-biriga zid (vazifalar soni oy oxirida ma'lum bo'ladi). | Administrator nechta coin ishlaganini oy davomida bila olmaydi. | Ball tizimi: muddatida — og'irlik to'liq, kech — yarmi, bajarilmasa — 0. To'lov = 100 × (yig'ilgan / mumkin bo'lgan ball). Kassada jonli taxmin ko'rinadi. | ✅ |

## 🟡 Muhim — noaniqlik, keyin nizoga aylanadi

| № | Muammo | Yechim | Holat |
|---|---|---|---|
| 13 | «Kechikish» ta'rifi yo'q — 1 daqiqa ham $1 mi? | 3 daqiqadan ortig'i kechikish. Zoom'dan o'qituvchi kirgan vaqt kelsa — o'sha olinadi (tugma emas). | ⚙️ `late_grace_min` |
| 14 | O'qituvchi umuman kelmasa — holat yozilmagan. | 10 daqiqadan keyin o'quvchida «O'qituvchi kelmadi» tugmasi → qizil xabar → administrator tasdiqlaydi → $4 jarima, dars yechilmaydi, 24 soatda qayta dars. | ⚙️ |
| 15 | O'qituvchi 12 soatdan kech ko'chirsa — yozilmagan. | $2 jarima (sozlanadi). | ⚙️ |
| 16 | «Tugadi» ni erta bosish (10 daqiqalik «dars») nazorati yo'q. | 50 daqiqadan qisqa bo'lsa tekshiruv; «Tugadi» bosilmasa eslatma, 3 soatdan keyin avto-yopish + tekshiruv. | ✅ |
| 17 | 1-to'lov 10% «1 soat ichida» — Zelle/so'm tasdig'i 1 soatdan oshadi. | Chegirma to'lov boshlangan vaqtga qotadi: Stripe havolasi chegirma muddatigacha amal qiladi; Zelle/so'm — chek 2 soat ichida. | ✅ |
| 18 | 3 kunlik grace paytida darslar qarzga o'tadi. | Qarzga ko'pi bilan 1 dars, 4-kuni to'xtatish; to'lovdan keyin avtomatik tiklanadi. | ⚙️ `max_credit_lessons` |
| 19 | Stavka: «birinchi o'quvchining har bir darsi $3» — abadiy. 2 yil o'qisa ham $3. | Variant: o'qituvchining dastlabki 24 darsi $3 (sinov muddati), keyin hammasi $4. | ⚙️ `teacher_rate_mode` (default = spec) |
| 20 | «$2.5 keyingi oyga to'lasa» — har oymi? 3 oylik prepay uchun-chi? | Har yangilanish to'lovi uchun bir marta (prepay ham bitta). | ✅ (tasdiqlansin) |
| 21 | Feedback faqat 3-darsda — bitta ma'lumot nuqtasi. | 3-dars va keyin har 8 darsda; 4 va past bahoda «nimani yaxshilash kerak?» so'raladi. | ⚙️ `feedback_every_lessons` |
| 22 | Kontakt topilsa «xabar o'tadi» — o'tib bo'lgach qizil xabar kech. | Kontakt yashiriladi + qizil xabar. Sana, vaqt, narx yolg'on signal bermaydi; so'z bilan yozilgan raqamlarni AI tekshiradi. | ⚙️ `contact_policy` = `mask` / `pass` (spec) |
| 23 | «Yordam» administratorning shaxsiy Telegramiga yo'naltiradi. | Bot yozishmani ko'rmaydi; «Javob berildi» ni javobsiz bosish mumkin (KPI aldanadi); bir nechta administrator bilan ishlamaydi. **Yechim:** murojaat bot ichida qoladi, administrator Reply qiladi, soat birinchi haqiqiy javobda o'zi to'xtaydi. | ✅ |
| 24 | SLA C: «to'lov eslatmasi, feedback so'rash» — bularni bot o'zi qiladi. | Administratorga faqat bot eslatgandan keyingi shaxsiy aloqa vazifasi (bot ishi uchun coin berilmaydi). | ✅ |
| 25 | «Kun tugashi» aniqlanmagan (E guruh). | Ish kuni 16:00 → ertasi 09:00 (hisobot). E vazifalar 08:40 gacha. | ✅ |
| 26 | Ko'chirish «oyiga 3» — kalendar oyimi? | To'lov paketi bo'yicha. | ✅ |
| 27 | O'qituvchi bandligi va ikki darsning ustma-ust tushishi nazorati yo'q. | Jadval va ko'chirishda to'qnashuv tekshiriladi. | ✅ |
| 28 | Botda kim kimligi qanday aniqlanadi — yozilmagan. | Shaxsiy bir martalik havolalar (14 kun); telefon yo'qolsa `/reinvite`. | ✅ |
| 29 | Qaysi sotuvchiga $5 yoziladi — yozilmagan. | Lidni yaratgan menejer. Bo'lib to'lansa — qoldiq yopilgach. | ✅ |
| 30 | Moliyada Stripe komissiyasi (2.9% + 30¢, xalqaro karta +1.5%) va soliq yo'q. | Hisobotda komissiya alohida ko'rsatiladi (pastdagi jadval). Soliq rejimini buxgalter bilan aniqlash. | ✅ + 🧭 |
| 31 | O'qituvchining doimiy Zoom havolasi hammaga berilsa, o'quvchi boshqa darsga kirib qoladi. | Havola faqat dars oldidan yuboriladi; Zoom'da kutish xonasi majburiy. Keyingi qadam — har dars uchun alohida uchrashuv. | ✅ + 🧭 |
| 32 | O'quvchi botga kirmasa, sinov darsiga rozilik va havola yo'q. | Rozilik bo'lmasa havola yuborilmaydi, administratorga A vazifa. | ✅ |
| 33 | Pul va siyosat o'zgarishlari izi yo'q. | Audit log: kim, qachon, nimani o'zgartirdi. | ✅ |

## 🔵 Kichik

- 8 bosqichli shablon matni hujjatda yo'q → `/set trial_template_steps [...]` bilan kiritiladi.
- Google Sheets sinxroni aniqlanmagan → `/export` XLSX (Sheets'ga import); to'g'ridan sinxron keyingi bosqich.
- «Oy = 28 kun» → yiliga 13 to'lov. To'g'ri, lekin o'quvchiga aniq aytish kerak («oy» emas, «12 dars»).
- Before/After kim solishtiradi — yozilmagan → 12-darsdan keyin administratorga vazifa.

## Bitta darsdan qoladigan summa (Stripe komissiyasi bilan)

| Dars | Narx | O'qituvchi | Marketing 20% | Tizim 5% | Stripe (xalqaro karta) | Qoladi |
|---|---|---|---|---|---|---|
| Truck/Speaking/General | $12.00 | $4 | $2.40 | $0.60 | ≈$0.55 | ≈$4.45 (37%) |
| Truck, 20% chegirma | $9.60 | $4 | $1.92 | $0.48 | ≈$0.45 | ≈$2.75 (29%) |
| Nursing | $16.00 | $4 | $3.20 | $0.80 | ≈$0.73 | ≈$7.27 (45%) |
| Citizenship | $18.00 | $4 | $3.60 | $0.90 | ≈$0.82 | ≈$8.68 (48%) |

Bonuslar (keyingi oyga $2.5 ≈ $0.21/dars, sotuv $5) va administrator ($100–150 / oy) shu qoldiqdan.
20% chegirmali Truck darsida sof foyda ≈ $2 atrofida — shuning uchun chegirmalar qo'shilmasligi muhim.

## Axmadali tasdiqlashi kerak bo'lgan qarorlar

1. No-show: `first_free` (tavsiya) yoki hujjatdagi «har doim qayta dars».
2. Chegirmalar qo'shilmasligi va 20% chegara; «1–3 oy 5%» birinchi oydan boshlanadimi (hozir — ha, hujjat bo'yicha).
3. Tungi smena (Toshkent 04:00–10:00) uchun ikkinchi administrator / navbatchi.
4. Retention formulasi (11-band) va «$2.5 har yangilanishda» (20-band).
5. O'qituvchi kelmasa $4, 12 soatdan kech ko'chirsa $2 jarima.
6. Zoom litsenziyalari va o'zbekcha STT xarajati.
7. Ommaviy oferta (qaytarilmaslik) matnini yurist bilan tekshirish.

Har bir qaror `/set` bilan bir buyruqda o'zgartiriladi — kodni qayta yozish shart emas.
