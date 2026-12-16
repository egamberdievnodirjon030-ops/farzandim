"""Botdagi sinov darsiga yozilish matnlari («Sinov darsi uchun savolnoma»): o'zbekcha, ruscha, inglizcha.

i18n.T ga qo'shiladi — rahbar matnlarni panelda o'zgartira oladi (``*_btn`` tugmalar qulflangan).
"""
from __future__ import annotations

_HELLO = ("Assalomu alaykum! Lisan Academy'ga xush kelibsiz 👋\n"
          "Здравствуйте! Добро пожаловать в Lisan Academy 👋\n\n"
          "Tilni tanlang / Выберите язык:")

BK: dict[str, dict[str, str]] = {
    "bk_hello": {"uz": _HELLO, "ru": _HELLO, "en": _HELLO},
    "bk_lang_uz_btn": {"uz": "🇺🇿 O'zbekcha", "ru": "🇺🇿 O'zbekcha", "en": "🇺🇿 O'zbekcha"},
    "bk_lang_ru_btn": {"uz": "🇷🇺 Русский", "ru": "🇷🇺 Русский", "en": "🇷🇺 Русский"},
    "bk_contact": {
        "uz": "Bepul sinov darsiga yozilish uchun telefon raqamingizni ulashing. Pastdagi tugmani bosing 👇",
        "ru": "Чтобы записаться на бесплатный пробный урок, поделитесь номером телефона. Нажмите кнопку ниже 👇",
        "en": "To book a free trial lesson, share your phone number. Tap the button below 👇",
    },
    "bk_contact_btn": {"uz": "📱 Raqamni ulashish", "ru": "📱 Поделиться номером", "en": "📱 Share my number"},
    "bk_course": {
        "uz": "Qaysi kursimizda o'qimoqchisiz?",
        "ru": "На каком курсе хотите учиться?",
        "en": "Which course would you like to take?",
    },
    "bk_course_general_btn": {"uz": "🗣 General English — ish va kundalik hayot",
                              "ru": "🗣 General English — работа и повседневная жизнь",
                              "en": "🗣 General English — work and daily life"},
    "bk_course_truck_btn": {"uz": "🚛 Truck English — DOT / CDL", "ru": "🚛 Truck English — DOT / CDL",
                            "en": "🚛 Truck English — DOT / CDL"},
    "bk_course_nursing_btn": {"uz": "🏥 Medical English — NCLEX", "ru": "🏥 Medical English — NCLEX",
                              "en": "🏥 Medical English — NCLEX"},
    "bk_course_citizenship_btn": {"uz": "🇺🇸 Citizenship — fuqarolik intervyusi",
                                  "ru": "🇺🇸 Citizenship — интервью на гражданство",
                                  "en": "🇺🇸 Citizenship — citizenship interview"},
    "bk_level": {
        "uz": "Ingliz tilini bilish darajangiz qanday?",
        "ru": "Какой у вас уровень английского?",
        "en": "What is your English level?",
    },
    "bk_level_none_btn": {"uz": "Umuman bilmayman", "ru": "Совсем не знаю", "en": "None at all"},
    "bk_level_beginner_btn": {"uz": "Boshlang'ich", "ru": "Начальный", "en": "Beginner"},
    "bk_level_intermediate_btn": {"uz": "O'rta", "ru": "Средний", "en": "Intermediate"},
    "bk_level_good_btn": {"uz": "Yaxshi, erkin gaplashaman", "ru": "Хороший, говорю свободно",
                          "en": "Good, I speak fluently"},
    "bk_state": {
        "uz": "Qaysi shtatda yashaysiz? Dars vaqtini shahringiz vaqti bilan ko'rsatamiz.",
        "ru": "В каком штате вы живёте? Покажем время урока по времени вашего города.",
        "en": "Which state do you live in? We'll show lesson times in your local time.",
    },
    "bk_state_other_btn": {"uz": "Boshqa shtat", "ru": "Другой штат", "en": "Other state"},
    "bk_state_ask": {
        "uz": "Shtatingiz nomini yozing ✍️",
        "ru": "Напишите название вашего штата ✍️",
        "en": "Type the name of your state ✍️",
    },
    "bk_slots": {
        "uz": "Bepul sinov darsi uchun qulay vaqtni tanlang (shahringiz vaqti bilan) 👇",
        "ru": "Выберите удобное время для бесплатного пробного урока (по времени вашего города) 👇",
        "en": "Pick a convenient time for your free trial lesson (your local time) 👇",
    },
    "bk_other_time_btn": {"uz": "Boshqa vaqt kerak", "ru": "Нужно другое время", "en": "I need another time"},
    "bk_other_time": {
        "uz": "Yaxshi, menejerimiz siz bilan bog'lanib, qulay vaqtni kelishib oladi.",
        "ru": "Хорошо, наш менеджер свяжется с вами и согласует удобное время.",
        "en": "Okay, our manager will contact you to agree on a convenient time.",
    },
    "bk_no_slot": {
        "uz": "Hozircha bo'sh vaqt yo'q 🙏 Birozdan keyin «📅 Vaqtlarni qayta ko'rish» tugmasini bosing — yangi vaqtlar "
              "chiqadi va o'zingiz tanlaysiz. Kerak bo'lsa menejerimiz ham yordam beradi.",
        "ru": "Пока нет свободного времени 🙏 Чуть позже нажмите «📅 Посмотреть время снова» — появятся новые варианты, "
              "и вы выберете сами. Если нужно, менеджер тоже поможет.",
        "en": "No free times right now 🙏 Tap «📅 See the times again» a bit later — new times will appear and you can pick "
              "one yourself. Our manager can help too if needed.",
    },
    "bk_state_unknown": {
        "uz": "Shtatingizni aniqlay olmadik. Menejerimiz siz bilan bog'lanib, qulay vaqtni kelishib oladi.",
        "ru": "Не удалось определить ваш штат. Наш менеджер свяжется с вами и согласует удобное время.",
        "en": "We couldn't recognise your state. Our manager will contact you to agree on a time.",
    },
    "bk_taken": {
        "uz": "Bu vaqt band bo'ldi. Boshqa vaqtni tanlang 👇",
        "ru": "Это время уже заняли. Выберите другое 👇",
        "en": "That time was just taken. Please pick another 👇",
    },
    "bk_today": {"uz": "Bugun", "ru": "Сегодня", "en": "Today"},
    "bk_tomorrow": {"uz": "Ertaga", "ru": "Завтра", "en": "Tomorrow"},
    "bk_confirm": {
        "uz": "✅ {name}, siz sinov darsiga yozildingiz!\n🕒 {day}, soat {time} (sizning vaqtingiz)\n"
              "👩‍🏫 O'qituvchi: {teacher}\n⏱ {minutes} daqiqa, {via}\n\n"
              "Darsda o'qituvchi darajangizni aniqlaydi va maqsadingizga qanday yetishingizni ko'rsatadi. {note}",
        "ru": "✅ {name}, вы записаны на пробный урок!\n🕒 {day}, в {time} (по вашему времени)\n"
              "👩‍🏫 Преподаватель: {teacher}\n⏱ {minutes} минут, {via}\n\n"
              "На уроке преподаватель определит ваш уровень и покажет, как дойти до вашей цели. {note}",
        "en": "✅ {name}, you're booked for a trial lesson!\n🕒 {day} at {time} (your local time)\n"
              "👩‍🏫 Teacher: {teacher}\n⏱ {minutes} minutes, {via}\n\n"
              "In the lesson the teacher will assess your level and show how to reach your goal. {note}",
    },
    "bk_via_zoom": {"uz": "Zoom orqali", "ru": "в Zoom", "en": "on Zoom"},
    "bk_via_app": {"uz": "ilovada video orqali", "ru": "по видео в приложении", "en": "by video in the app"},
    "bk_note_zoom": {
        "uz": "Zoom havolasini darsdan 1 soat oldin yuboramiz.",
        "ru": "Ссылку на Zoom пришлём за 1 час до урока.",
        "en": "We'll send the Zoom link 1 hour before the lesson.",
    },
    "bk_note_app": {
        "uz": "Darsdan 1 soat oldin eslatma va «🎥 Darsga kirish» tugmasini yuboramiz.",
        "ru": "За 1 час до урока пришлём напоминание и кнопку «🎥 Войти на урок».",
        "en": "We'll send a reminder with the «🎥 Join the lesson» button 1 hour before.",
    },
    "bk_change_btn": {"uz": "🔄 Vaqtni o'zgartirish", "ru": "🔄 Перенести время", "en": "🔄 Change the time"},
    "bk_situation": {
        "uz": "Darsni sizga moslashimiz uchun: ingliz tili qaysi vaziyatda eng ko'p kerak bo'lyapti? 1–2 gap bilan yozing ✍️",
        "ru": "Чтобы подстроить урок под вас: в какой ситуации вам больше всего нужен английский? Напишите 1–2 предложения ✍️",
        "en": "To tailor the lesson to you: in which situation do you need English most? Write 1–2 sentences ✍️",
    },
    "bk_skip_btn": {"uz": "O'tkazib yuborish", "ru": "Пропустить", "en": "Skip"},
    "bk_thanks": {
        "uz": "Rahmat! O'qituvchiga yetkazdik 🙌 Darsingiz va anketangiz ilovada ham turibdi.",
        "ru": "Спасибо! Передали преподавателю 🙌 Ваш урок и анкета есть и в приложении.",
        "en": "Thank you! We've passed it to the teacher 🙌 Your lesson and form are in the app too.",
    },
    "bk_booked_already": {
        "uz": "Sizda sinov darsi bor: 🕒 {day}, soat {time} (sizning vaqtingiz).",
        "ru": "У вас есть пробный урок: 🕒 {day}, в {time} (по вашему времени).",
        "en": "You have a trial lesson: 🕒 {day} at {time} (your local time).",
    },
    "bk_wait_self": {
        "uz": "Sinov darsi vaqtini o'zingiz tanlashingiz mumkin — «📅 Vaqtlarni qayta ko'rish» tugmasini bosing 👇",
        "ru": "Время пробного урока можно выбрать самому — нажмите «📅 Посмотреть время снова» 👇",
        "en": "You can pick the trial lesson time yourself — tap «📅 See the times again» 👇",
    },
    "bk_wait_manager": {
        "uz": "Menejerimiz siz bilan tez orada bog'lanib, sinov darsi vaqtini kelishib oladi 🙌",
        "ru": "Наш менеджер скоро свяжется с вами и согласует время пробного урока 🙌",
        "en": "Our manager will contact you shortly to agree on the trial lesson time 🙌",
    },
    "bk_use_buttons": {
        "uz": "Iltimos, pastdagi tugmalardan birini tanlang 👇",
        "ru": "Пожалуйста, выберите одну из кнопок ниже 👇",
        "en": "Please choose one of the buttons below 👇",
    },
    "bk_rem24": {
        "uz": "👋 {name}, ertaga soat {time} da sinov darsingiz bor. Kelasizmi?",
        "ru": "👋 {name}, завтра в {time} ваш пробный урок. Придёте?",
        "en": "👋 {name}, your trial lesson is tomorrow at {time}. Will you come?",
    },
    "bk_yes_btn": {"uz": "✅ Ha, kelaman", "ru": "✅ Да, приду", "en": "✅ Yes, I'll come"},
    "bk_yes_ok": {"uz": "Ajoyib, kutamiz! 🙌", "ru": "Отлично, ждём вас! 🙌", "en": "Great, see you there! 🙌"},
    "bk_rem1_zoom": {
        "uz": "⏰ Sinov darsingiz 1 soatdan keyin, soat {time} da.\n🔗 Zoom: {link}\n"
              "Telefon yoki kompyuterda Zoom o'rnatilganini va mikrofon ishlashini tekshirib qo'ying.",
        "ru": "⏰ Ваш пробный урок через 1 час, в {time}.\n🔗 Zoom: {link}\n"
              "Проверьте, что Zoom установлен на телефоне или компьютере и микрофон работает.",
        "en": "⏰ Your trial lesson starts in 1 hour, at {time}.\n🔗 Zoom: {link}\n"
              "Please make sure Zoom is installed on your phone or computer and your microphone works.",
    },
    "bk_rem1_app": {
        "uz": "⏰ Sinov darsingiz 1 soatdan keyin, soat {time} da.\n"
              "Dars ilovada: vaqti kelganda «🎥 Darsga kirish» ni bosing. Mikrofon va kamera ishlashini tekshirib qo'ying.",
        "ru": "⏰ Ваш пробный урок через 1 час, в {time}.\n"
              "Урок в приложении: в назначенное время нажмите «🎥 Войти на урок». Проверьте микрофон и камеру.",
        "en": "⏰ Your trial lesson starts in 1 hour, at {time}.\n"
              "It's in the app: tap «🎥 Join the lesson» when it's time. Please check your microphone and camera.",
    },
    "bk_again_btn": {
        "uz": "📅 Vaqtlarni qayta ko'rish",
        "ru": "📅 Посмотреть время снова",
        "en": "📅 See the times again",
    },
    "pick_schedule": {
        "uz": "✅ To'lov qabul qilindi! Endi dars vaqtlaringizni ilovada o'zingiz tanlang — haftasiga {n} kun, "
              "o'qituvchingizning bo'sh vaqtlaridan. Tanlashingiz bilan jadval tayyor bo'ladi.",
        "ru": "✅ Оплата принята! Теперь выберите время занятий в приложении сами — {n} раза в неделю, "
              "из свободного времени преподавателя. Расписание будет готово сразу после выбора.",
        "en": "✅ Payment received! Now pick your lesson times in the app yourself — {n} days a week, "
              "from your teacher's free time. Your schedule is ready as soon as you choose.",
    },
}
