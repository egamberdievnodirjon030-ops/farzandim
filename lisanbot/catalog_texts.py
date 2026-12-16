"""Kurslar katalogi: standart matnlar (o'zbek, rus, ingliz). Panelda (Sozlamalar → Kurslar → «Katalog») har bir
maydonni o'zgartirish mumkin — o'zgartirilgani ``Course.info`` da saqlanadi va shu matn o'rniga chiqadi.

Har bir kurs: ``tagline`` (bir qator), ``about`` (abzats), ``for_whom``, ``outcomes``, ``program`` (ro'yxatlar).
"""
from __future__ import annotations

# Rang va belgi: kartochka muqovasi (gradient) va katta belgi
THEMES: dict[str, dict] = {
    "general": {"c1": "#2b55d6", "c2": "#6a8cff", "icon": "chat"},
    "truck": {"c1": "#c2410c", "c2": "#f59e0b", "icon": "truck"},
    "nursing": {"c1": "#0f766e", "c2": "#2dd4bf", "icon": "med"},
    "citizenship": {"c1": "#1e3a8a", "c2": "#dc2626", "icon": "flag"},
    "speaking": {"c1": "#be185d", "c2": "#fb7185", "icon": "mic"},
}
DEFAULT_THEME = {"c1": "#334155", "c2": "#64748b", "icon": "book"}
ICONS = ("chat", "truck", "med", "flag", "grad", "mic", "book", "star", "brief")

TEXTS: dict[str, dict[str, dict]] = {
    "general": {
        "uz": {
            "tagline": "Amerikadagi kundalik hayot uchun ingliz tili",
            "about": "Noldan yoki boshlang'ich darajadan boshlab, Amerikada har kuni kerak bo'ladigan ingliz tilini "
                     "o'rganasiz: ishda, do'konda, shifokorda, bankda va hujjat ishlarida erkin gaplashish. Darslar "
                     "yakkama-yakka — o'qituvchi darajangiz va maqsadingizga moslab olib boradi.",
            "for_whom": ["Ingliz tilini noldan boshlayotganlar", "Tushunadi-yu, gapira olmaydiganlar",
                         "Amerikaga yaqinda kelganlar", "Ishda va kundalik hayotda ishonch bilan gaplashmoqchilar"],
            "outcomes": ["O'zingiz haqingizda gapirish va suhbatni davom ettirish",
                         "Do'kon, restoran, bank va shifokorda kerakli iboralar", "Telefonda va ishda muloqot",
                         "Talaffuz va tinglab tushunish", "Grammatikani gapda to'g'ri ishlatish"],
            "program": ["Tanishuv va o'zingiz haqingizda", "Kundalik vaziyatlar: do'kon, transport, restoran",
                        "Shifokor, dorixona va sug'urta", "Bank, ijara va hujjatlar",
                        "Ish: intervyu, hamkasblar va rahbar bilan muloqot", "Telefon va yozishmalar"],
        },
        "ru": {
            "tagline": "Английский для повседневной жизни в Америке",
            "about": "С нуля или с начального уровня вы учите английский, который нужен в Америке каждый день: "
                     "свободно говорить на работе, в магазине, у врача, в банке и с документами. Занятия "
                     "индивидуальные — преподаватель подстраивает их под ваш уровень и цель.",
            "for_whom": ["Начинающие с нуля", "Понимают, но не могут говорить", "Недавно приехавшие в Америку",
                         "Хотят уверенно говорить на работе и в жизни"],
            "outcomes": ["Рассказывать о себе и поддерживать разговор",
                         "Нужные фразы в магазине, ресторане, банке и у врача", "Общение по телефону и на работе",
                         "Произношение и понимание на слух", "Правильно использовать грамматику в речи"],
            "program": ["Знакомство и рассказ о себе", "Повседневные ситуации: магазин, транспорт, ресторан",
                        "Врач, аптека и страховка", "Банк, аренда и документы",
                        "Работа: собеседование, коллеги, руководитель", "Телефон и переписка"],
        },
        "en": {
            "tagline": "English for everyday life in the US",
            "about": "Starting from zero or a beginner level, you learn the English you need every day in the US: "
                     "speaking freely at work, in shops, at the doctor's, at the bank and with paperwork. Lessons are "
                     "one-to-one — your teacher adapts them to your level and goal.",
            "for_whom": ["Complete beginners", "People who understand but can't speak yet", "Recent arrivals in the US",
                         "Anyone who wants to speak confidently at work and in daily life"],
            "outcomes": ["Talk about yourself and keep a conversation going",
                         "Key phrases for shops, restaurants, banks and doctors", "Phone and workplace conversations",
                         "Pronunciation and listening", "Using grammar correctly when you speak"],
            "program": ["Introductions and talking about yourself", "Daily life: shops, transport, restaurants",
                        "Doctors, pharmacies and insurance", "Banks, renting and paperwork",
                        "Work: interviews, colleagues and managers", "Phone calls and messages"],
        },
    },
    "truck": {
        "uz": {
            "tagline": "Haydovchilar uchun ingliz tili: DOT, CDL va yo'ldagi muloqot",
            "about": "Yuk mashinasi haydovchilari uchun maxsus kurs. DOT inspeksiyasi, politsiya to'xtatganda, "
                     "tarozi punkti (weigh station), dispetcher, broker va mijozlar bilan gaplashishni o'rganasiz. "
                     "Har bir dars real yo'l vaziyatlari asosida.",
            "for_whom": ["CDL olmoqchi yoki olgan haydovchilar", "DOT tekshiruvidan xavotir oladiganlar",
                         "Dispetcher va broker bilan gaplashishga qiynaladiganlar",
                         "Owner-operator bo'lishni rejalashtirganlar"],
            "outcomes": ["DOT inspektori va politsiya savollariga aniq javob berish",
                         "Haydovchilarga qo'yiladigan ingliz tili talabiga (English proficiency) tayyorgarlik",
                         "Dispetcher, broker, shipper va receiver bilan muloqot",
                         "Yo'l belgilari, hujjatlar va logbook atamalari", "Yo'lda muammo bo'lsa yordam so'rash"],
            "program": ["Truck va asosiy atamalar", "Pre-trip inspection va mashina qismlari",
                        "DOT inspection va politsiya bilan suhbat", "Weigh station, yo'l belgilari va ko'rsatmalar",
                        "Dispetcher va broker bilan muloqot", "Yuk olish va topshirish (pick-up / delivery)",
                        "Favqulodda vaziyatlar va yo'lda yordam"],
        },
        "ru": {
            "tagline": "Английский для водителей: DOT, CDL и общение в дороге",
            "about": "Специальный курс для водителей грузовиков. Вы научитесь говорить на DOT-инспекции, при "
                     "остановке полицией, на весовой (weigh station), с диспетчером, брокером и клиентами. Каждый "
                     "урок построен на реальных ситуациях в дороге.",
            "for_whom": ["Водители, которые получают или уже получили CDL", "Те, кто волнуется перед проверкой DOT",
                         "Кому трудно говорить с диспетчером и брокером", "Планирующие стать owner-operator"],
            "outcomes": ["Чётко отвечать на вопросы DOT-инспектора и полиции",
                         "Подготовка к требованию по английскому для водителей (English proficiency)",
                         "Общение с диспетчером, брокером, shipper и receiver",
                         "Дорожные знаки, документы и термины logbook", "Попросить помощь при проблеме в дороге"],
            "program": ["Грузовик и основные термины", "Pre-trip inspection и части машины",
                        "DOT inspection и разговор с полицией", "Весовая, дорожные знаки и указания",
                        "Общение с диспетчером и брокером", "Погрузка и доставка (pick-up / delivery)",
                        "Экстренные ситуации и помощь в дороге"],
        },
        "en": {
            "tagline": "English for truck drivers: DOT, CDL and on-the-road talk",
            "about": "A course made for truck drivers. You learn to handle DOT inspections, police stops, weigh "
                     "stations and conversations with dispatchers, brokers and customers. Every lesson is built on "
                     "real situations from the road.",
            "for_whom": ["Drivers getting or holding a CDL", "Drivers who worry about DOT inspections",
                         "Anyone who struggles talking to dispatchers and brokers",
                         "Drivers planning to become owner-operators"],
            "outcomes": ["Answer DOT inspector and police questions clearly",
                         "Prepare for the English proficiency requirement for drivers",
                         "Talk with dispatchers, brokers, shippers and receivers",
                         "Road signs, documents and logbook terms", "Ask for help when something goes wrong"],
            "program": ["Trucks and key vocabulary", "Pre-trip inspection and truck parts",
                        "DOT inspections and police stops", "Weigh stations, road signs and directions",
                        "Talking with dispatchers and brokers", "Pick-up and delivery",
                        "Emergencies and roadside help"],
        },
    },
    "nursing": {
        "uz": {
            "tagline": "Hamshiralar uchun kasbiy ingliz tili va NCLEX tayyorgarligi",
            "about": "Tibbiyot sohasida ishlamoqchi bo'lganlar uchun: bemor bilan muloqot, tibbiy atamalar, "
                     "hamkasblarga hisobot berish va NCLEX imtihonidagi savol turlari bilan ishlash.",
            "for_whom": ["Hamshira yoki tibbiyot xodimi bo'lib ishlamoqchilar", "NCLEX imtihoniga tayyorlanayotganlar",
                         "CNA, HHA yoki shifoxonada ishlayotganlar", "Tibbiy atamalarni ingliz tilida bilmoqchilar"],
            "outcomes": ["Bemordan shikoyat, og'riq va simptomlarni so'rash",
                         "Tibbiy atamalar: tana a'zolari, kasalliklar, dorilar",
                         "Smena almashganda hisobot (handoff) berish", "NCLEX savollarini o'qish va tahlil qilish",
                         "Shifokor va hamkasblar bilan aniq muloqot"],
            "program": ["Tana a'zolari va tibbiy atamalar", "Bemorni qabul qilish va so'rov",
                        "Vital signs, og'riq va simptomlar", "Dorilar va dozalar",
                        "Hamkasblar bilan muloqot va handoff", "NCLEX savol turlari va strategiya"],
        },
        "ru": {
            "tagline": "Профессиональный английский для медсестёр и подготовка к NCLEX",
            "about": "Для тех, кто хочет работать в медицине: общение с пациентом, медицинские термины, передача "
                     "смены коллегам и работа с типами вопросов экзамена NCLEX.",
            "for_whom": ["Хотят работать медсестрой или медработником", "Готовятся к экзамену NCLEX",
                         "Работают CNA, HHA или в больнице", "Хотят знать медицинские термины на английском"],
            "outcomes": ["Расспросить пациента о жалобах, боли и симптомах",
                         "Медицинские термины: органы, болезни, лекарства", "Передача смены (handoff)",
                         "Читать и разбирать вопросы NCLEX", "Чёткое общение с врачом и коллегами"],
            "program": ["Органы и медицинские термины", "Приём и опрос пациента", "Vital signs, боль и симптомы",
                        "Лекарства и дозировки", "Общение с коллегами и handoff",
                        "Типы вопросов NCLEX и стратегия"],
        },
        "en": {
            "tagline": "Professional English for nurses and NCLEX preparation",
            "about": "For anyone who wants to work in healthcare: talking with patients, medical vocabulary, shift "
                     "handoffs with colleagues and practice with NCLEX question types.",
            "for_whom": ["Future nurses and healthcare workers", "People preparing for the NCLEX",
                         "CNAs, HHAs and hospital staff", "Anyone who needs medical vocabulary in English"],
            "outcomes": ["Ask patients about complaints, pain and symptoms",
                         "Medical vocabulary: body systems, conditions, medications", "Give a clear shift handoff",
                         "Read and break down NCLEX questions", "Communicate clearly with doctors and colleagues"],
            "program": ["Body systems and medical terms", "Patient intake and assessment",
                        "Vital signs, pain and symptoms", "Medications and dosages",
                        "Working with colleagues and handoffs", "NCLEX question types and strategy"],
        },
    },
    "citizenship": {
        "uz": {
            "tagline": "AQSh fuqaroligi intervyusiga tayyorgarlik",
            "about": "USCIS fuqarolik (naturalization) intervyusiga tayyorlanasiz: civics savollari, o'qish va "
                     "yozish testi hamda N-400 arizasi bo'yicha suhbat. O'qituvchi intervyuni real ko'rinishda "
                     "mashq qildiradi.",
            "for_whom": ["Green card bilan fuqarolikka ariza bermoqchilar",
                         "Intervyuda ingliz tilida gapirishdan xavotir oladiganlar",
                         "Civics savollarini yodlamay, tushunib o'rganmoqchilar"],
            "outcomes": ["Civics savollariga ishonch bilan javob berish", "O'qish va yozish testiga tayyor bo'lish",
                         "N-400 dagi savollarni tushunish va javob berish", "Ofitser bilan suhbatda erkin bo'lish"],
            "program": ["Intervyu jarayoni va tayyorgarlik", "AQSh tarixi va hukumati (civics)",
                        "N-400: shaxsiy ma'lumotlar va savollar", "Reading va writing testi",
                        "Intervyu mashqi (mock interview)"],
        },
        "ru": {
            "tagline": "Подготовка к интервью на гражданство США",
            "about": "Вы готовитесь к интервью USCIS на гражданство (naturalization): вопросы civics, тест на "
                     "чтение и письмо и разговор по анкете N-400. Преподаватель проводит интервью как настоящее.",
            "for_whom": ["Хотят подать на гражданство с грин-картой",
                         "Волнуются говорить по-английски на интервью",
                         "Хотят понимать вопросы civics, а не заучивать"],
            "outcomes": ["Уверенно отвечать на вопросы civics", "Подготовиться к тесту на чтение и письмо",
                         "Понимать вопросы N-400 и отвечать на них", "Свободно держаться в разговоре с офицером"],
            "program": ["Как проходит интервью", "История и устройство власти США (civics)",
                        "N-400: личные данные и вопросы", "Тест reading и writing", "Пробное интервью (mock interview)"],
        },
        "en": {
            "tagline": "Prepare for your US citizenship interview",
            "about": "You prepare for the USCIS naturalization interview: civics questions, the reading and writing "
                     "test and the N-400 conversation. Your teacher runs the interview just like the real one.",
            "for_whom": ["Green card holders applying for citizenship",
                         "Anyone nervous about speaking English at the interview",
                         "People who want to understand civics, not just memorise"],
            "outcomes": ["Answer civics questions with confidence", "Be ready for the reading and writing test",
                         "Understand and answer the N-400 questions", "Stay relaxed talking with the officer"],
            "program": ["How the interview works", "US history and government (civics)",
                        "N-400: personal details and questions", "Reading and writing test", "Mock interview"],
        },
    },
    "speaking": {
        "uz": {
            "tagline": "Gapirish to'sig'ini yengish uchun intensiv speaking",
            "about": "Grammatikani biladi-yu, gapirishga qiynaladiganlar uchun. Darsning asosiy qismi — gapirish: "
                     "real mavzular, rol o'yinlari va o'qituvchining darhol tuzatishlari.",
            "for_whom": ["Tushunadi, lekin javob berishga qiynaladiganlar", "Xato qilishdan qo'rqib gapirmaydiganlar",
                         "Ishda yoki intervyuda erkin gaplashmoqchilar"],
            "outcomes": ["Gapirish to'sig'ini yengish", "Fikrni tez va tushunarli ifodalash",
                         "Talaffuz va intonatsiya", "Kundalik va ish mavzularida erkin suhbat"],
            "program": ["O'zingiz va hayotingiz haqida", "Fikr bildirish va bahslashish",
                        "Rol o'yinlari: ish, do'kon, telefon", "Hikoya qilish", "Intervyu mashqi"],
        },
        "ru": {
            "tagline": "Интенсивный speaking, чтобы снять языковой барьер",
            "about": "Для тех, кто знает грамматику, но с трудом говорит. Основная часть урока — разговор: реальные "
                     "темы, ролевые игры и мгновенные исправления преподавателя.",
            "for_whom": ["Понимают, но с трудом отвечают", "Боятся ошибиться и молчат",
                         "Хотят свободно говорить на работе или собеседовании"],
            "outcomes": ["Снять языковой барьер", "Быстро и понятно выражать мысли", "Произношение и интонация",
                         "Свободный разговор на бытовые и рабочие темы"],
            "program": ["О себе и своей жизни", "Выражать мнение и спорить", "Ролевые игры: работа, магазин, телефон",
                        "Рассказывать истории", "Тренировка собеседования"],
        },
        "en": {
            "tagline": "Intensive speaking to break the speaking barrier",
            "about": "For people who know the grammar but struggle to speak. Most of each lesson is speaking: real "
                     "topics, role-plays and instant corrections from your teacher.",
            "for_whom": ["People who understand but struggle to answer", "Anyone too afraid of mistakes to speak",
                         "People who want to speak freely at work or in interviews"],
            "outcomes": ["Break the speaking barrier", "Express ideas quickly and clearly",
                         "Pronunciation and intonation", "Free conversation on daily and work topics"],
            "program": ["You and your life", "Giving opinions and debating", "Role-plays: work, shops, phone calls",
                        "Storytelling", "Interview practice"],
        },
    },
}

# Kurs kodi aniq bo'lmasa (yangi kurs) — umumiy matn; panelda to'ldiriladi
GENERIC = {
    "uz": {"tagline": "", "about": "", "for_whom": [], "outcomes": [], "program": []},
    "ru": {"tagline": "", "about": "", "for_whom": [], "outcomes": [], "program": []},
    "en": {"tagline": "", "about": "", "for_whom": [], "outcomes": [], "program": []},
}

# «Qanday o'tadi» — hamma kurslar uchun (raqamlar sozlamalardan qo'yiladi)
FORMAT = {
    "uz": {"one2one": "Yakkama-yakka — faqat siz va o'qituvchi", "minutes": "Bir dars — {n} daqiqa",
           "video_app": "Darslar ilovada, video orqali", "video_zoom": "Darslar Zoom orqali",
           "langs": "O'qituvchi o'zbek yoki rus tilida tushuntiradi", "self": "Dars vaqtini o'zingiz tanlaysiz va ko'chirasiz",
           "lms": "Darslik: {m} modul, {l} dars va mashqlar"},
    "ru": {"one2one": "Индивидуально — только вы и преподаватель", "minutes": "Один урок — {n} минут",
           "video_app": "Уроки в приложении, по видео", "video_zoom": "Уроки через Zoom",
           "langs": "Преподаватель объясняет на узбекском или русском", "self": "Время уроков выбираете и переносите сами",
           "lms": "Учебник: {m} модулей, {l} уроков и упражнения"},
    "en": {"one2one": "One-to-one — just you and your teacher", "minutes": "Each lesson is {n} minutes",
           "video_app": "Lessons by video in the app", "video_zoom": "Lessons on Zoom",
           "langs": "Your teacher explains in Uzbek or Russian", "self": "You choose and move your lesson times yourself",
           "lms": "Course book: {m} modules, {l} lessons and exercises"},
}
