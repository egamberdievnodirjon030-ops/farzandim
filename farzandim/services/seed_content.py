"""Namuna kurslar: 2–6-sinflar uchun matematika, mantiq, ingliz tili, ona tili va sinov imtihoni.

Topshiriqlar «matndan import» formatida yozilgan (``grading.IMPORT_HELP``): o'qituvchi ham xuddi shunday yozib
yuklay oladi. Har bir dars: video (namuna), qisqa tushuntirish, maslahat va o'yin-mashq.
"""

COURSES: list[dict] = [
    # ================================================================== 2-sinf
    {
        "title": "Matematika · 2-sinf", "subject": "math", "grade": 2,
        "short": "Ikki xonali sonlar, qo'shish-ayirish va ko'paytirishning boshlanishi",
        "modules": [{"title": "Sonlar va amallar", "lessons": [
            {
                "title": "Ikki xonali sonlar",
                "video": "O'nliklar va birliklar: sonni qanday o'qiymiz va taqqoslaymiz",
                "text": """Ikki xonali son o'nliklar va birliklardan iborat. Masalan, 47 sonida 4 ta o'nlik va 7 ta birlik bor: 47 = 40 + 7.

- Eng kichik ikki xonali son — 10
- Eng katta ikki xonali son — 99
- Sonlarni taqqoslaganda avval o'nliklarga qaraymiz""",
                "tip": "Sonni o'qishdan oldin o'zingizdan so'rang: «Bu yerda nechta o'nlik bor?»",
                "tasks": """? 47 sonida nechta o'nlik bor?
= 4
* 47 = 40 + 7, ya'ni 4 ta o'nlik va 7 ta birlik.
@ xona birliklari

? Eng kichik ikki xonali sonni yozing
= 10
@ xona birliklari

? Qaysi son eng katta?
+ 72
- 27
- 70
- 69
* Avval o'nliklarni taqqoslaymiz: 7 > 6 va 7 > 2. Keyin 72 va 70 dan birliklar: 2 > 0.
@ taqqoslash

? Sonni o'nliklar va birliklarga ajrating
~ 58 = [50] + [8]
! 5, 80
@ xona birliklari

? Eng katta ikki xonali son — 100.
= noto'g'ri
* Eng katta ikki xonali son — 99. 100 esa uch xonali son.
@ xona birliklari

? Sonlarni kichigidan kattasiga tartiblang
> 19 36 63 91
@ taqqoslash

? Juftini toping
3 o'nlik 5 birlik = 35
5 o'nlik 3 birlik = 53
9 o'nlik = 90
! 9, 305
@ xona birliklari""",
            },
            {
                "title": "100 ichida qo'shish va ayirish",
                "video": "O'nlikdan o'tib qo'shish va ayirish",
                "text": """O'nlikdan o'tib qo'shishda sonni qulay qismlarga bo'lamiz: 38 + 5 = 38 + 2 + 3 = 43.

Ayirishni qo'shish bilan tekshirish mumkin: 52 − 17 = 35, chunki 35 + 17 = 52.""",
                "tasks": """? 38 + 5 = ?
= 43
* 38 + 2 = 40, yana 3 qo'shsak — 43.
@ qo'shish

? 52 − 17 = ?
= 35
* Tekshiramiz: 35 + 17 = 52.
@ ayirish

? 46 + 27 = ?
+ 73
- 63
- 713
- 74
@ qo'shish

? 90 − 45 = ?
= 45
@ ayirish

? Bo'sh joylarni to'ldiring
~ 25 + [15] = 40, 60 − [24] = 36
! 25, 35
@ qo'shish

? Savatda 34 ta olma bor edi. Yana 18 ta olma solishdi. Savatda nechta olma bo'ldi?
= 52
* 34 + 18 = 52.
@ masalalar

? Juftini toping
20 + 30 = 50
70 − 40 = 30
33 + 7 = 40
61 − 1 = 60
@ qo'shish""",
            },
            {
                "title": "Ko'paytirish: 2 va 3 ga",
                "video": "Ko'paytirish — bir xil sonlarni tez qo'shish",
                "text": """Ko'paytirish — bir xil sonlarni qo'shishning qisqa yo'li: 3 + 3 + 3 + 3 = 3 × 4 = 12.

- 2 × 5 = 10
- 3 × 5 = 15
- Ko'paytuvchilarning o'rni almashsa, natija o'zgarmaydi: 2 × 7 = 7 × 2""",
                "tasks": """? 2 × 6 = ?
= 12
@ ko'paytirish jadvali

? 3 × 7 = ?
= 21
@ ko'paytirish jadvali

? 4 + 4 + 4 yig'indisini ko'paytirish bilan qanday yozish mumkin?
+ 4 × 3
- 4 + 3
- 3 + 4
- 4 × 4
@ ko'paytirish ma'nosi

? 3 × 8 = 8 × 3
= to'g'ri
* Ko'paytuvchilarning o'rni almashsa, natija o'zgarmaydi: ikkalasi ham 24.
@ ko'paytirish ma'nosi

? Juftini toping
2 × 9 = 18
3 × 9 = 27
2 × 8 = 16
3 × 4 = 12
! 24
@ ko'paytirish jadvali

? Bitta velosipedda 2 ta g'ildirak bor. 7 ta velosipedda nechta g'ildirak bor?
= 14
* 2 × 7 = 14.
@ masalalar

? Bo'sh joylarni to'ldiring
~ 3 × [5] = 15, 2 × [10] = 20
! 6, 7
@ ko'paytirish jadvali""",
            },
        ]}],
    },
    {
        "title": "Mantiqiy fikrlash · 2-sinf", "subject": "logic", "grade": 2,
        "short": "Qonuniyatlarni topish, ortiqchasini aniqlash, diqqat",
        "modules": [{"title": "Fikrlashni o'rganamiz", "lessons": [
            {
                "title": "Sonlar qatorini davom ettir",
                "video": "Qatordagi qoidani qanday topamiz?",
                "text": """Qatordagi sonlar qanday qoida bilan o'zgarayotganini toping: har safar nechtaga ortyapti yoki kamayapti?

2, 4, 6, 8 ... — har safar 2 taga ortadi, keyingisi 10.""",
                "tip": "Qo'shni sonlar orasidagi farqni yozib chiqing — qoida darhol ko'rinadi.",
                "tasks": """? 5, 10, 15, 20, ... Keyingi son qaysi?
= 25
* Har safar 5 taga ortadi.
@ sonlar qatori

? 30, 27, 24, 21, ... Keyingi son qaysi?
= 18
* Har safar 3 taga kamayadi.
@ sonlar qatori

? 1, 2, 4, 8, ... Keyingi son qaysi?
+ 16
- 10
- 12
- 9
* Har bir son oldingisidan 2 marta katta.
@ sonlar qatori

? 3, 7, 11, 15, ... Qoidani toping
+ Har safar 4 taga ortadi
- Har safar 3 taga ortadi
- Har safar 2 marta ortadi
@ sonlar qatori

? Bo'sh joylarni to'ldiring
~ 10, 20, [30], 40, [50]
! 35, 60
@ sonlar qatori

? 1, 4, 9, 16, ... Keyingi son qaysi?
= 25
* Bu sonlar: 1×1, 2×2, 3×3, 4×4. Keyingisi 5×5 = 25.
@ sonlar qatori""",
            },
            {
                "title": "Ortiqchasini top",
                "video": "Guruhdagi umumiy belgini topamiz",
                "text": """Guruhdagi narsalarning umumiy belgisini toping. Shu belgiga to'g'ri kelmaydigani — ortiqcha.

Masalan: olma, nok, sabzi, olcha. Sabzi — sabzavot, qolganlari meva.""",
                "tasks": """? Qaysi biri ortiqcha?
+ sabzi
- olma
- nok
- o'rik
* Sabzi — sabzavot, qolganlari meva.
@ ortiqchasini top

? Qaysi son ortiqcha: 12, 24, 17, 36?
+ 17
- 12
- 24
- 36
* 17 — toq son, qolganlari juft.
@ ortiqchasini top

? Qaysi biri ortiqcha?
+ mushuk
- qarg'a
- chumchuq
- laylak
* Mushuk — qush emas.
@ ortiqchasini top

? Qaysi shakl ortiqcha?
+ doira
- uchburchak
- kvadrat
- to'g'ri to'rtburchak
* Doiraning burchaklari yo'q.
@ shakllar

? Qaysi so'z ortiqcha?
+ yugurmoq
- qizil
- sariq
- yashil
* Qolganlari — ranglar.
@ ortiqchasini top

? Har birini o'z guruhiga joylang
Olma = meva
Bodring = sabzavot
Bo'ri = hayvon
Lola = gul
! qush
@ guruhlash""",
            },
        ]}],
    },
    # ================================================================== 3-sinf
    {
        "title": "Matematika · 3-sinf", "subject": "math", "grade": 3,
        "short": "Ko'paytirish jadvali, bo'lish, 1000 ichida hisoblash",
        "modules": [{"title": "Ko'paytirish va bo'lish", "lessons": [
            {
                "title": "Ko'paytirish jadvali: 6–9",
                "video": "Jadvalni oson eslab qolish usullari",
                "text": """6, 7, 8 va 9 ga ko'paytirish jadvalini mustahkamlaymiz.

- 9 ga ko'paytirishda javob raqamlarining yig'indisi 9 ga teng: 9 × 7 = 63 (6 + 3 = 9)
- 6 × 8 = 48, 7 × 8 = 56, 8 × 8 = 64
- Ko'paytuvchilar o'rnini almashtirsa bo'ladi: 7 × 6 = 6 × 7 = 42""",
                "tip": "Har kuni 5 daqiqa jadvalni takrorlash — imtihonda eng ko'p vaqtni tejaydi.",
                "tasks": """? 7 × 8 = ?
= 56
@ ko'paytirish jadvali

? 6 × 9 = ?
= 54
@ ko'paytirish jadvali

? 9 × 9 = ?
+ 81
- 72
- 99
- 18
@ ko'paytirish jadvali

? Juftini toping
6 × 7 = 42
8 × 9 = 72
7 × 7 = 49
6 × 8 = 48
! 54, 63
@ ko'paytirish jadvali

? Bo'sh joylarni to'ldiring
~ 8 × [6] = 48, [9] × 7 = 63
! 7, 8
@ ko'paytirish jadvali

? 8 × 7 = 54
= noto'g'ri
* 8 × 7 = 56.
@ ko'paytirish jadvali

? Bir qutida 8 ta qalam bor. 6 ta qutida nechta qalam bor?
= 48
* 8 × 6 = 48.
@ masalalar""",
            },
            {
                "title": "Bo'lish",
                "video": "Bo'lish — ko'paytirishga teskari amal",
                "text": """Bo'lish — ko'paytirishga teskari amal. 6 × 7 = 42 bo'lsa, 42 : 7 = 6 va 42 : 6 = 7.

- Har qanday sonni 1 ga bo'lsak, o'zi chiqadi
- 0 ni har qanday songa bo'lsak, 0 chiqadi
- 0 ga bo'lish mumkin emas""",
                "tasks": """? 56 : 8 = ?
= 7
@ bo'lish

? 81 : 9 = ?
= 9
@ bo'lish

? 36 : 4 = ?
+ 9
- 8
- 6
- 32
@ bo'lish

? Qoldiqli bo'lish
~ 25 : 4 = [6] (qoldiq [1])
! 5, 2
* 4 × 6 = 24, 25 − 24 = 1.
@ qoldiqli bo'lish

? 24 ta konfetni 6 ta bolaga teng bo'lishdi. Har biriga nechta tegdi?
= 4
@ masalalar

? 0 ni 5 ga bo'lsak, 0 chiqadi.
= to'g'ri
@ bo'lish

? Juftini toping
63 : 7 = 9
48 : 6 = 8
35 : 5 = 7
42 : 7 = 6
@ bo'lish""",
            },
            {
                "title": "1000 ichida qo'shish va ayirish",
                "video": "Uch xonali sonlarni ustun shaklida qo'shamiz",
                "text": """Uch xonali sonlarni ustun shaklida qo'shamiz va ayiramiz: birlar birlar ostiga, o'nlar o'nlar ostiga, yuzlar yuzlar ostiga yoziladi.

345 + 278: birlar 5 + 8 = 13 (3 yoziladi, 1 eslab qolinadi), o'nlar 4 + 7 + 1 = 12, yuzlar 3 + 2 + 1 = 6. Javob: 623.""",
                "tasks": """? 345 + 278 = ?
= 623
@ ustun shaklida hisoblash

? 700 − 256 = ?
= 444
@ ustun shaklida hisoblash

? 999 + 1 = ?
+ 1000
- 9910
- 990
- 1001
@ ustun shaklida hisoblash

? 508 − 49 = ?
= 459
@ ustun shaklida hisoblash

? Bo'sh joylarni to'ldiring
~ 400 + [250] = 650, 900 − [350] = 550
! 150, 450
@ ustun shaklida hisoblash

? Kutubxonada 425 ta kitob bor edi. 138 tasini o'quvchilar olib ketishdi. Nechta kitob qoldi?
= 287
* 425 − 138 = 287.
@ masalalar

? Sonlarni kichigidan kattasiga tartiblang
> 109 190 901 910
@ taqqoslash""",
            },
        ]}],
    },
    {
        "title": "Ingliz tili · 3-sinf", "subject": "english", "grade": 3,
        "short": "Ranglar, sonlar, hayvonlar — birinchi so'zlar va gaplar",
        "modules": [{"title": "First words", "lessons": [
            {
                "title": "Colors and numbers",
                "video": "Ranglar va 1 dan 10 gacha sonlar",
                "text": """Ranglar: red — qizil, blue — ko'k, green — yashil, yellow — sariq, white — oq, black — qora.

Sonlar: one (1), two (2), three (3), four (4), five (5), six (6), seven (7), eight (8), nine (9), ten (10).""",
                "tasks": """? Juftini toping
red = qizil
blue = ko'k
green = yashil
yellow = sariq
! qora
@ colors

? "Seven" qaysi son?
+ 7
- 6
- 9
- 11
@ numbers

? 3 + 2 = ? Javobni inglizcha so'z bilan yozing
= five
@ numbers

? Qaysi so'z rang emas?
+ table
- white
- black
- green
@ colors

? Gapni tuzing
> I have two red pens
! blue
@ sentences

? "Ten" — o'n degani.
= to'g'ri
@ numbers""",
            },
            {
                "title": "Animals",
                "video": "Hayvonlar nomlari va oddiy gaplar",
                "text": """Hayvonlar: cat — mushuk, dog — it, cow — sigir, horse — ot, bird — qush, fish — baliq, lion — sher.

This is a cat. — Bu mushuk.
I like dogs. — Men itlarni yaxshi ko'raman.""",
                "tasks": """? Juftini toping
cat = mushuk
dog = it
horse = ot
bird = qush
! sigir
@ animals

? "Lion" so'zining tarjimasi
+ sher
- bo'ri
- ayiq
- tulki
@ animals

? Bo'sh joyni to'ldiring
~ This is a [fish]. It can swim.
! cat, bird
@ animals

? Qaysi hayvon ucha oladi?
+ bird
- cow
- fish
- dog
@ animals

? Gapni tuzing
> I like dogs
! cats
@ sentences

? "Cow" — sigir.
= to'g'ri
@ animals""",
            },
        ]}],
    },
    # ================================================================== 4-sinf
    {
        "title": "Matematika · 4-sinf", "subject": "math", "grade": 4,
        "short": "Ko'p xonali sonlar, perimetr va yuza, matnli masalalar — Prezident maktabi dasturi asosida",
        "modules": [
            {"title": "Sonlar va geometriya", "lessons": [
                {
                    "title": "Ko'p xonali sonlar",
                    "video": "Ko'p xonali sonlarni o'qish va yozish",
                    "text": """Ko'p xonali sonlarni o'qishda raqamlarni o'ngdan uchtadan sinflarga ajratamiz: 45 302 — qirq besh ming uch yuz ikki.

- Birlar sinfi: birlar, o'nlar, yuzlar
- Minglar sinfi: minglar, o'n minglar, yuz minglar""",
                    "tip": "Sonni o'ngdan uchtadan ajratib yozing — o'qish ancha osonlashadi.",
                    "tasks": """? 45 302 sonidagi 3 raqami qaysi xonada turibdi?
+ yuzlar
- o'nlar
- minglar
- birlar
@ xona birliklari

? «Yigirma ming besh yuz» sonini raqamlar bilan yozing
= 20500
@ xona birliklari

? 99 999 dan keyin keladigan son
= 100000
@ xona birliklari

? Qaysi son eng katta?
+ 70 100
- 9 999
- 70 010
- 7 100
@ taqqoslash

? Sonni xona qo'shiluvchilariga ajrating
~ 6405 = 6000 + [400] + [5]
! 40, 50
@ xona birliklari

? Sonlarni kichigidan kattasiga tartiblang
> 1099 1909 9011 9101
@ taqqoslash

? 1 km 1000 metrga teng.
= to'g'ri
@ o'lchov birliklari""",
                },
                {
                    "title": "Perimetr va yuza",
                    "video": "To'g'ri to'rtburchak va kvadratning perimetri va yuzasi",
                    "text": """Perimetr — shakl tomonlari uzunliklarining yig'indisi. To'g'ri to'rtburchak uchun: P = (a + b) × 2.

Yuza — shakl egallagan joy. To'g'ri to'rtburchak uchun: S = a × b. Kvadrat uchun: S = a × a.

- Perimetr sm, m larda o'lchanadi
- Yuza kv. sm, kv. m larda o'lchanadi""",
                    "tasks": """? Tomonlari 5 sm va 3 sm bo'lgan to'g'ri to'rtburchakning perimetri necha sm?
= 16
* P = (5 + 3) × 2 = 16 sm.
@ perimetr

? Tomonlari 5 sm va 3 sm bo'lgan to'g'ri to'rtburchakning yuzasi qancha?
+ 15 kv. sm
- 16 kv. sm
- 8 kv. sm
- 30 kv. sm
* S = 5 × 3 = 15 kv. sm.
@ yuza

? Kvadratning tomoni 7 sm. Yuzasi necha kv. sm?
= 49
@ yuza

? Kvadratning perimetri 24 sm. Tomoni necha sm?
= 6
* Kvadratning 4 ta tomoni teng: 24 : 4 = 6.
@ perimetr

? Juftini toping: tomonlar → yuza
2 sm va 9 sm = 18 kv. sm
4 sm va 5 sm = 20 kv. sm
3 sm va 8 sm = 24 kv. sm
6 sm va 6 sm = 36 kv. sm
@ yuza

? Yuzasi 40 kv. sm, eni 5 sm. Bo'yi necha sm?
= 8
* 40 : 5 = 8.
@ yuza

? Perimetr — shaklning ichidagi joy.
= noto'g'ri
* Ichidagi joy — bu yuza. Perimetr — chegarasining uzunligi.
@ perimetr""",
                },
            ]},
            {"title": "Masalalar", "lessons": [
                {
                    "title": "Matnli masalalar",
                    "video": "Masalani 4 qadamda yechamiz",
                    "text": """Masalani yechish rejasi:

- Shartni diqqat bilan o'qing
- Nima ma'lum va nima topilishi kerakligini ajrating
- Amalni tanlang va hisoblang
- Javobni tekshiring

Masalan: 3 ta daftar 2400 so'm turadi. 1 ta daftar: 2400 : 3 = 800 so'm. 5 ta daftar: 800 × 5 = 4000 so'm.""",
                    "tasks": """? 4 ta ruchka 6000 so'm turadi. 1 ta ruchka necha so'm?
= 1500
* 6000 : 4 = 1500.
@ masalalar

? Poyezd soatiga 80 km tezlik bilan 3 soat yurdi. U necha km yo'l bosdi?
= 240
* 80 × 3 = 240.
@ harakat masalalari

? Akam 12 yoshda, men undan 5 yosh kichikman. Men necha yoshdaman?
= 7
@ masalalar

? Bog'da 48 ta daraxt bor. Ularning 1/4 qismi olma. Nechta olma daraxti bor?
+ 12
- 16
- 4
- 24
* 48 : 4 = 12.
@ masalalar

? Sinfda 28 o'quvchi bor. Qizlar o'g'il bolalardan 4 ta ko'p. Nechta qiz bor?
= 16
* O'g'il bolalar: (28 − 4) : 2 = 12, qizlar: 12 + 4 = 16.
@ masalalar

? 6 ta olmani 3 ta bolaga teng bo'lishsa, har biriga 3 tadan tegadi.
= noto'g'ri
* 6 : 3 = 2, har biriga 2 tadan.
@ masalalar

? Bo'sh joylarni to'ldiring
~ 1 soat = [60] minut, 2 soat = [120] minut
! 100, 200
@ o'lchov birliklari""",
                },
            ]},
        ],
    },
    {
        "title": "Mantiqiy fikrlash · 4-sinf", "subject": "logic", "grade": 4,
        "short": "Imtihonda uchraydigan mantiqiy masalalar va vaqt hisoblash",
        "modules": [{"title": "Mantiq", "lessons": [
            {
                "title": "Mantiqiy masalalar",
                "video": "Hisoblashdan ko'ra fikrlash muhim bo'lgan masalalar",
                "text": """Mantiqiy masalalarda hisoblashdan ko'ra fikrlash muhim. Shartni rasm yoki jadval qilib chizib olsangiz, javob oson topiladi.""",
                "tip": "Shoshilmang: birinchi xayolga kelgan javob ko'pincha tuzoq bo'ladi.",
                "tasks": """? Ali Validan baland, Vali Hasandan baland. Eng past kim?
+ Hasan
- Ali
- Vali
@ taqqoslash

? 3 ta mushuk 3 ta sichqonni 3 minutda tutadi. 100 ta mushuk 100 ta sichqonni necha minutda tutadi?
= 3
* Har bir mushuk bitta sichqonni 3 minutda tutadi — mushuklar ko'paysa ham vaqt o'zgarmaydi.
@ mantiqiy masalalar

? Tayoqni 4 bo'lakka bo'lish uchun uni necha marta kesish kerak?
= 3
@ mantiqiy masalalar

? Qaysi son ortiqcha: 3, 9, 15, 20, 27?
+ 20
- 9
- 15
- 27
* Qolganlari 3 ga bo'linadi, 20 esa bo'linmaydi.
@ ortiqchasini top

? 2, 6, 18, 54, ... Keyingi son qaysi?
= 162
* Har bir son oldingisidan 3 marta katta: 54 × 3 = 162.
@ sonlar qatori

? Oilada 3 aka-uka bor, har birining bitta singlisi bor. Oilada nechta bola bor?
= 4
* Singil hammasi uchun bitta: 3 aka-uka + 1 singil.
@ mantiqiy masalalar""",
            },
            {
                "title": "Soat va vaqt",
                "video": "Vaqtni hisoblash: soat, minut, kun",
                "text": """1 soat = 60 minut, 1 minut = 60 sekund, 1 sutka = 24 soat, 1 hafta = 7 kun.

Vaqtni hisoblash: 08:45 dan 25 minut o'tsa — 09:10 bo'ladi.""",
                "tasks": """? Dars 08:30 da boshlanib 45 minut davom etadi. Dars soat nechada tugaydi?
+ 09:15
- 09:00
- 08:75
- 09:30
@ vaqt

? 3 soat necha minut?
= 180
@ vaqt

? Bugun dushanba. 10 kundan keyin haftaning qaysi kuni bo'ladi?
+ payshanba
- chorshanba
- juma
- seshanba
* 7 kundan keyin yana dushanba, yana 3 kun — payshanba.
@ vaqt

? 2 sutka necha soat?
= 48
@ vaqt

? Juftini toping
1 soat = 60 minut
1 sutka = 24 soat
1 hafta = 7 kun
1 yil = 12 oy
! 30 kun
@ vaqt

? Kino 18:20 da boshlanib 20:05 da tugadi. Kino necha minut davom etdi?
= 105
* 18:20 dan 20:20 gacha 120 minut, 20:05 esa 15 minut oldin: 120 − 15 = 105.
@ vaqt""",
            },
        ]}],
    },
    {
        "title": "Ona tili · 4-sinf", "subject": "ona_tili", "grade": 4,
        "short": "So'z turkumlari, tovushlar va bo'g'inlar",
        "modules": [{"title": "Til bilimi", "lessons": [
            {
                "title": "So'z turkumlari",
                "video": "Ot, sifat, son va fe'l",
                "text": """- Ot — kim? nima? qayer? savollariga javob bo'ladi: kitob, Toshkent, o'quvchi
- Sifat — qanday? qanaqa? savollariga javob bo'ladi: chiroyli, katta, qizil
- Son — nechta? qancha? nechanchi? savollariga javob bo'ladi: besh, o'ninchi
- Fe'l — nima qildi? nima qilyapti? savollariga javob bo'ladi: yozdi, o'qiyapti""",
                "tasks": """? Juftini toping
kitob = ot
chiroyli = sifat
yugurdi = fe'l
yettinchi = son
! olmosh
@ so'z turkumlari

? Qaysi so'z fe'l?
+ o'qidi
- kitob
- yashil
- uchta
@ so'z turkumlari

? Qaysi so'zlar sifat? (bir nechtasini tanlang)
+ baland
+ shirin
- daraxt
- yozmoq
@ so'z turkumlari

? «Toshkent» so'zi qaysi so'z turkumiga kiradi?
= ot
@ so'z turkumlari

? Gapdagi bo'sh joyga sifat qo'ying
~ Bog'da [qizil] olmalar pishdi.
! yugurdi, kecha
@ so'z turkumlari

? «Besh» so'zi — fe'l.
= noto'g'ri
* «Besh» — son, u «nechta?» savoliga javob bo'ladi.
@ so'z turkumlari""",
            },
            {
                "title": "Unli va undosh tovushlar",
                "video": "Tovushlar va bo'g'inlar",
                "text": """O'zbek tilida 6 ta unli tovush bor: a, o, u, e, i, o'.

Qolgan tovushlar undosh. Bo'g'inlar soni so'zdagi unlilar soniga teng: ki-tob (2 bo'g'in), mak-tab (2), o'-quv-chi (3).""",
                "tasks": """? O'zbek tilida nechta unli tovush bor?
= 6
@ tovushlar

? «Kitob» so'zida nechta bo'g'in bor?
= 2
@ bo'g'in

? Qaysi harf unli tovushni bildiradi?
+ o'
- b
- sh
- q
@ tovushlar

? «O'quvchi» so'zida nechta bo'g'in bor?
+ 3
- 2
- 4
- 5
@ bo'g'in

? So'zlardan gap tuzing
> Biz maktabda yaxshi o'qiymiz
@ gap tuzish

? «Sh» harf birikmasi bitta tovushni bildiradi.
= to'g'ri
@ tovushlar""",
            },
        ]}],
    },
    {
        "title": "Prezident maktabiga tayyorgarlik · 4-sinf", "subject": "exam", "grade": 4,
        "short": "Haqiqiy imtihon kabi: vaqt cheklangan, natija oxirida",
        "free_lessons": 2,
        "modules": [{"title": "Sinov imtihonlari", "lessons": [
            {
                "title": "Imtihonga qanday tayyorlanamiz",
                "video": "Imtihon tuzilishi va vaqtni to'g'ri taqsimlash",
                "text": """Prezident maktablariga kirish imtihoni mantiqiy fikrlash, matematika va ingliz tilidan iborat.

- Avval oson savollarni yeching, qiyinlariga keyin qayting
- Har bir savolga taxminan 1–2 minut ajrating
- Javobni belgilashdan oldin shartni yana bir bor o'qing""",
                "tip": "Sinov imtihonini haftada bir marta topshiring va natijani avvalgisi bilan solishtiring.",
            },
            {
                "title": "1-sinov imtihoni",
                "video": "Imtihon oldidan qisqa yo'riqnoma",
                "text": "10 ta savol, 20 minut. Javoblar oxirida tekshiriladi. O'tish bali — 60%.",
                "mode": "exam", "time": 20, "attempts": 3, "pass": 60,
                "description": "Haqiqiy imtihon kabi: savollar orasida erkin yurish mumkin, natija oxirida chiqadi.",
                "tasks": """? 125 × 4 = ?
= 500
@ hisoblash

? 1000 − 368 = ?
= 632
@ hisoblash

? 9 × 9 = ?
+ 81
- 18
- 72
- 99
@ ko'paytirish jadvali

? 2, 6, 18, 54, ... Keyingi son qaysi?
= 162
@ sonlar qatori

? Mashina soatiga 60 km tezlik bilan 2 soat 30 minut yurdi. U necha km yo'l bosdi?
= 150
* 2 soatda 120 km, yarim soatda 30 km: jami 150 km.
@ harakat masalalari

? 81 soni 9 ga qoldiqsiz bo'linadi.
= to'g'ri
@ bo'linish

? Ukam 6 yoshda, akam undan 2 marta katta. Ikkalasining yoshlari yig'indisi nechaga teng?
= 18
* Akam 6 × 2 = 12 yoshda, 6 + 12 = 18.
@ masalalar

? 7500 : 5 = ?
= 1500
@ hisoblash

? Bugun dushanba. 10 kundan keyin haftaning qaysi kuni bo'ladi?
+ payshanba
- chorshanba
- juma
- yakshanba
@ vaqt

? 36 : 4 + 5 × 3 = ?
= 24
* Avval bo'lish va ko'paytirish: 9 + 15 = 24.
@ amallar tartibi""",
            },
        ]}],
    },
    # ================================================================== 5-sinf
    {
        "title": "Matematika · 5-sinf", "subject": "math", "grade": 5,
        "short": "Oddiy va o'nli kasrlar",
        "modules": [{"title": "Kasrlar", "lessons": [
            {
                "title": "Oddiy kasrlar",
                "video": "Kasr nima: surat va maxraj",
                "text": """Kasr butunning bir necha teng qismini bildiradi. 3/4 — butun 4 ta teng qismga bo'lingan va shundan 3 tasi olingan.

- Surat — chiziq ustidagi son (3)
- Maxraj — chiziq ostidagi son (4)
- Maxrajlari bir xil kasrlarni qo'shishda suratlar qo'shiladi: 1/5 + 2/5 = 3/5""",
                "tasks": """? 3/4 kasrning maxraji nechaga teng?
= 4
@ kasr tushunchasi

? 2/7 + 3/7 = ?
+ 5/7
- 5/14
- 6/7
- 1/7
@ kasrlarni qo'shish

? Qaysi kasr eng katta?
+ 5/8
- 3/8
- 1/8
- 2/8
* Maxrajlar bir xil bo'lsa, surati katta kasr katta.
@ kasrlarni taqqoslash

? 24 ning 1/3 qismi nechaga teng?
= 8
* 24 : 3 = 8.
@ kasr tushunchasi

? 1/2 = 2/4
= to'g'ri
@ kasr tushunchasi

? Juftini toping
1/2 = yarim
1/4 = chorak
3/4 = to'rtdan uch
1/3 = uchdan bir
! ikkidan uch
@ kasr tushunchasi

? Bo'sh joyni to'ldiring
~ 9/10 − 4/10 = [5]/10
! 13, 4
@ kasrlarni qo'shish""",
            },
            {
                "title": "O'nli kasrlar",
                "video": "O'nli kasrlarni qo'shish va ayirish",
                "text": """O'nli kasr: 0,5 — nol butun o'ndan besh; 2,35 — ikki butun yuzdan o'ttiz besh.

- Vergul butun qismni kasr qismdan ajratadi
- Qo'shish va ayirishda vergul vergul ostiga yoziladi: 2,35 + 1,4 = 3,75""",
                "tasks": """? 2,35 + 1,4 = ?
= 3,75
@ o'nli kasrlar

? 5 − 0,8 = ?
= 4,2
@ o'nli kasrlar

? Qaysi son eng katta?
+ 0,7
- 0,65
- 0,09
- 0,599
* Kasrlarni bir xil xonagacha yozamiz: 0,700 > 0,650 > 0,599 > 0,090.
@ taqqoslash

? 0,5 = 1/2
= to'g'ri
@ o'nli kasrlar

? 3,6 × 10 = ?
= 36
* 10 ga ko'paytirganda vergul bir xona o'ngga suriladi.
@ o'nli kasrlar

? Sonlarni kichigidan kattasiga tartiblang
> 0,05 0,5 0,55 5,5
@ taqqoslash

? 1,2 + 2,3 + 3,4 = ?
= 6,9
@ o'nli kasrlar""",
            },
        ]}],
    },
    {
        "title": "Ingliz tili · 5-sinf", "subject": "english", "grade": 5,
        "short": "Grammatika: Present Simple",
        "modules": [{"title": "Grammar", "lessons": [
            {
                "title": "Present Simple",
                "video": "Odatdagi ish-harakatlar haqida gapiramiz",
                "text": """Present Simple — doimiy, odatdagi ish-harakat: I go to school every day.

- He / She / It bilan fe'lga -s qo'shiladi: She reads books.
- Inkor: I don't like milk. He doesn't play chess.
- So'roq: Do you speak English? Does she live here?""",
                "tasks": """? She ___ to school every day.
+ goes
- go
- going
- gone
@ present simple

? Bo'sh joyni to'ldiring
~ My brother [plays] football on Sundays.
! play, playing
@ present simple

? Gapni tuzing
> Do you like apples
! does
@ questions

? To'g'ri gapni tanlang
+ He doesn't like milk.
- He don't like milk.
- He not like milk.
- He doesn't likes milk.
@ negatives

? «They plays tennis» — bu gap to'g'ri.
= noto'g'ri
* They bilan -s qo'shilmaydi: They play tennis.
@ present simple

? Juftini toping
I = am
He = is
They = are
! be
@ to be""",
            },
        ]}],
    },
    # ================================================================== 6-sinf
    {
        "title": "Matematika · 6-sinf", "subject": "math", "grade": 6,
        "short": "Bo'linish belgilari va foizlar",
        "modules": [{"title": "Sonlar nazariyasi", "lessons": [
            {
                "title": "Bo'linish belgilari",
                "video": "Sonni bo'lmasdan turib bo'linishini bilish",
                "text": """- 2 ga: oxirgi raqami juft (0, 2, 4, 6, 8)
- 3 ga: raqamlari yig'indisi 3 ga bo'linsa
- 5 ga: oxirgi raqami 0 yoki 5
- 9 ga: raqamlari yig'indisi 9 ga bo'linsa
- 10 ga: oxirgi raqami 0""",
                "tasks": """? Qaysi son 9 ga bo'linadi?
+ 738
- 728
- 517
- 805
* 7 + 3 + 8 = 18, 18 esa 9 ga bo'linadi.
@ bo'linish belgilari

? Qaysi sonlar 5 ga bo'linadi? (bir nechtasini tanlang)
+ 145
+ 300
- 154
- 502
@ bo'linish belgilari

? 4152 soni 3 ga bo'linadi.
= to'g'ri
* 4 + 1 + 5 + 2 = 12, 12 esa 3 ga bo'linadi.
@ bo'linish belgilari

? Ham 2 ga, ham 5 ga bo'linadigan sonning oxirgi raqami qanday bo'ladi?
= 0
@ bo'linish belgilari

? 37□ sonidagi □ o'rniga qaysi raqam qo'yilsa, son 9 ga bo'linadi?
= 8
* 3 + 7 + 8 = 18 — 9 ga bo'linadi.
@ bo'linish belgilari

? 1 dan 30 gacha bo'lgan sonlardan nechtasi 3 ga bo'linadi?
= 10
@ bo'linish belgilari""",
            },
            {
                "title": "Foizlar",
                "video": "Foiz — yuzdan bir qism",
                "text": """Foiz — sonning yuzdan bir qismi: 1% = 1/100.

- 50% — yarmi
- 25% — choragi
- 10% — o'ndan biri

Sonning foizini topish: 200 ning 15% i = 200 : 100 × 15 = 30.""",
                "tasks": """? 200 ning 15% i nechaga teng?
= 30
@ foizlar

? 80 ning 25% i nechaga teng?
+ 20
- 25
- 40
- 32
@ foizlar

? Juftini toping
50% = 1/2
25% = 1/4
10% = 1/10
20% = 1/5
! 1/3
@ foizlar

? Kitob 40 000 so'm edi. Narxi 10% ga arzonlashdi. Endi necha so'm?
= 36000
* 40 000 ning 10% i — 4 000. 40 000 − 4 000 = 36 000.
@ foizlar

? Sinfda 30 o'quvchi bor, ularning 60% i qizlar. Nechta qiz bor?
= 18
@ foizlar

? 100% — butunning hammasi.
= to'g'ri
@ foizlar""",
            },
        ]}],
    },
    {
        "title": "Mantiqiy fikrlash · 6-sinf", "subject": "logic", "grade": 6,
        "short": "Olimpiada va imtihon uslubidagi masalalar",
        "modules": [{"title": "Mantiq", "lessons": [
            {
                "title": "Mantiqiy masalalar",
                "video": "Qiziqarli masalalarni yechish usullari",
                "text": """Mantiqiy masalalarni yechishda: shartdan jadval tuzing, eng yomon holatni o'ylang, kichik misollarda sinab ko'ring.""",
                "tasks": """? 1, 1, 2, 3, 5, 8, ... Keyingi son qaysi?
= 13
* Har bir son oldingi ikkitasining yig'indisi: 5 + 8 = 13.
@ sonlar qatori

? Qutida 5 ta qizil va 5 ta ko'k shar bor. Qorong'ida bir xil rangli 2 ta shar olish uchun kamida nechta shar olish kerak?
= 3
* Eng yomon holat: birinchi ikkitasi har xil rangda. Uchinchisi albatta ulardan biriga mos keladi.
@ eng yomon holat

? Ketma-ket kelgan uchta natural sonning yig'indisi 48 ga teng. Ularning eng kattasi qaysi?
= 17
* 15 + 16 + 17 = 48.
@ masalalar

? Barcha mushuklar — hayvon. Mosh — mushuk. Demak...
+ Mosh — hayvon
- Barcha hayvonlar mushuk
- Mosh mushuk emas
@ mantiqiy xulosa

? 12 kishi bir-biri bilan bir martadan qo'l berib ko'rishdi. Jami necha marta qo'l berib ko'rishildi?
= 66
* Har biri 11 kishi bilan ko'rishadi: 12 × 11 : 2 = 66.
@ kombinatorika

? Soat 3:00 da soat millari orasidagi burchak necha gradus?
= 90
@ vaqt

? Raqamlari yig'indisi 5 ga teng bo'lgan nechta ikki xonali son bor?
= 5
* 14, 23, 32, 41, 50.
@ kombinatorika""",
            },
        ]}],
    },
]


LIVE: list[dict] = [
    # «in_min» — demo baza yaratilgandan shuncha daqiqa keyin (video xonani darhol sinab ko'rish uchun)
    {"title": "Fikrlash testi: rasmli masalalarni birga yechamiz", "grade": 4, "subject": "logic",
     "teacher": "Dilshod Karimov", "in_min": 10, "duration": 60, "free": True,
     "description": "Video dars: doskada yechamiz, tezkor savollarga javob berib XP yig'amiz. Kamera va mikrofonni tayyorlab qo'ying!"},
    {"title": "Prezident maktabi: mantiqiy masalalar tahlili", "grade": 4, "subject": "logic",
     "teacher": "Dilshod Karimov", "days": 1, "hour": 18, "minute": 0, "duration": 60, "free": True,
     "description": "Imtihonda eng ko'p uchraydigan mantiqiy masalalarni birga yechamiz. Savollaringizni tayyorlab keling!"},
    {"title": "Matnli masalalar: harakat va narx", "grade": 4, "subject": "math",
     "teacher": "Dilshod Karimov", "days": 3, "hour": 17, "minute": 30, "duration": 45, "free": False,
     "description": "Tezlik, vaqt, masofa va narx-miqdor masalalari."},
    {"title": "English: Animals and colors — o'yin darsi", "grade": 3, "subject": "english",
     "teacher": "Malika Yusupova", "days": 2, "hour": 16, "minute": 0, "duration": 40, "free": True,
     "description": "Qo'shiq va o'yinlar bilan yangi so'zlarni takrorlaymiz."},
]
