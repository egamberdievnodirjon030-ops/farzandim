"""O'quvchi uchun matnlar: o'zbek, rus, ingliz (AQSh). Xodimlar interfeysi o'zbekcha.

Kalit topilmasa — o'zbekcha matn qaytadi. ``{nom}`` lar ``str.format`` bilan to'ldiriladi.
"""
from __future__ import annotations

LANGS = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский", "en": "🇺🇸 English"}

T: dict[str, dict[str, str]] = {
    "choose_lang": {
        "uz": "Tilni tanlang:", "ru": "Выберите язык:", "en": "Choose your language:",
    },
    "not_registered": {
        "uz": "Assalomu alaykum! Bu Lisan Academy boti. Kirish uchun menejeringiz yuborgan maxsus havoladan foydalaning.",
        "ru": "Здравствуйте! Это бот Lisan Academy. Чтобы войти, откройте персональную ссылку от менеджера.",
        "en": "Hello! This is the Lisan Academy bot. Please open the personal link your manager sent you.",
    },
    "invite_invalid": {
        "uz": "Havola eskirgan yoki ishlatilgan. Menejeringizdan yangisini so'rang.",
        "ru": "Ссылка устарела или уже использована. Попросите новую у менеджера.",
        "en": "This link has expired or was already used. Please ask your manager for a new one.",
    },
    "invite_taken": {
        "uz": "⚠️ Shaxsiy havola ishlamadi: bu Telegram akkaunt allaqachon boshqa profilga ulangan — <b>{name}</b> ({role}).\nRahbar o'sha profilni «Botdan uzish» qilsin, keyin shu havolani qayta oching.",
        "ru": "⚠️ Личная ссылка не сработала: этот Telegram-аккаунт уже привязан к другому профилю — <b>{name}</b> ({role}).\nПопросите руководителя отвязать тот профиль («Botdan uzish») и откройте ссылку снова.",
        "en": "⚠️ The personal link didn't work: this Telegram account is already linked to another profile — <b>{name}</b> ({role}).\nAsk your manager to unlink that profile («Botdan uzish»), then open the link again.",
    },
    "invite_blocked": {
        "uz": "Bu profil o'chirilgan. Rahbarga murojaat qiling.",
        "ru": "Этот профиль отключён. Обратитесь к руководителю.",
        "en": "This profile is deactivated. Please contact your manager.",
    },
    "ask_contact": {
        "uz": "Assalomu alaykum! 👋 Lisan Academy ga xush kelibsiz.\nDavom etish uchun pastdagi tugma orqali telefon raqamingizni yuboring.",
        "ru": "Здравствуйте! 👋 Добро пожаловать в Lisan Academy.\nЧтобы продолжить, отправьте номер телефона кнопкой ниже.",
        "en": "Hello! 👋 Welcome to Lisan Academy.\nTo continue, please share your phone number with the button below.",
    },
    "contact_btn": {"uz": "📱 Kontaktni yuborish", "ru": "📱 Отправить контакт", "en": "📱 Share contact"},
    # reklama → bot (Instagram/Facebook reklamasidan to'g'ridan-to'g'ri botga)
    "adbot_hello": {
        "uz": "Assalomu alaykum, {name}! 👋\nLisan Academy'ga xush kelibsiz. Ro'yxatdan o'tish 1 daqiqa.\n\n"
              "1-qadam: pastdagi <b>«📱 Raqamni yuborish»</b> tugmasini bosing — menejerimiz shu raqamga bog'lanadi.",
        "ru": "Здравствуйте, {name}! 👋\nДобро пожаловать в Lisan Academy. Регистрация займёт 1 минуту.\n\n"
              "Шаг 1: нажмите кнопку <b>«📱 Отправить номер»</b> ниже — менеджер свяжется с вами по этому номеру.",
        "en": "Hello, {name}! 👋\nWelcome to Lisan Academy. Sign-up takes 1 minute.\n\n"
              "Step 1: tap <b>«📱 Send my number»</b> below — our manager will call you on this number.",
    },
    "adbot_phone_btn": {"uz": "📱 Raqamni yuborish", "ru": "📱 Отправить номер", "en": "📱 Send my number"},
    "adbot_phone_bad": {
        "uz": "Raqamni pastdagi tugma bilan yuboring yoki to'liq yozing (masalan +1 917 555 0101).",
        "ru": "Отправьте номер кнопкой ниже или напишите полностью (например +1 917 555 0101).",
        "en": "Send your number with the button below or type it in full (e.g. +1 917 555 0101).",
    },
    "adbot_got_phone": {
        "uz": "✅ Raqam qabul qilindi. Endi {n} ta qisqa savol — javobni tugmadan tanlang yoki yozing.",
        "ru": "✅ Номер получен. Ещё {n} коротких вопроса — выберите ответ кнопкой или напишите.",
        "en": "✅ Number received. Now {n} short questions — tap an answer or type it.",
    },
    "adbot_done": {
        "uz": "✅ Anketa qabul qilindi! Menejerimiz tez orada siz bilan bog'lanadi va bepul sinov darsiga yozadi.",
        "ru": "✅ Анкета принята! Менеджер скоро свяжется с вами и запишет на бесплатный пробный урок.",
        "en": "✅ Thank you! Our manager will contact you shortly and book your free trial lesson.",
    },
    "adbot_known": {
        "uz": "Siz bizda ro'yxatdan o'tgansiz ✅ Menejerimizga xabar berdik — tez orada bog'lanadi.",
        "ru": "Вы уже зарегистрированы у нас ✅ Мы сообщили менеджеру — он скоро свяжется с вами.",
        "en": "You are already registered with us ✅ We've let your manager know — they'll be in touch soon.",
    },
    "adbot_remind": {
        "uz": "Ro'yxatdan o'tish tugamadi 🙂 Bepul sinov darsiga yozilish uchun raqamingizni yuboring — 1 daqiqa.",
        "ru": "Регистрация не завершена 🙂 Чтобы записаться на бесплатный пробный урок, отправьте номер — 1 минута.",
        "en": "Your sign-up isn't finished 🙂 Send your number to book a free trial lesson — it takes a minute.",
    },
    "adbot_continue": {"uz": "▶️ Davom etish", "ru": "▶️ Продолжить", "en": "▶️ Continue"},
    "contact_not_own": {
        "uz": "Iltimos, o'zingizning raqamingizni pastdagi tugma orqali yuboring.",
        "ru": "Пожалуйста, отправьте свой номер кнопкой ниже.",
        "en": "Please share your own number using the button below.",
    },
    "inactive_profile": {
        "uz": "Bu Telegram akkauntdagi profil o'chirilgan. Qayta kirish uchun rahbardan yangi shaxsiy havola so'rang.",
        "ru": "Профиль этого Telegram-аккаунта отключён. Попросите у руководителя новую личную ссылку.",
        "en": "The profile of this Telegram account is deactivated. Ask your manager for a new personal link.",
    },
    "staff_use_link": {
        "uz": "Bu raqam xodimga tegishli. Kirish uchun rahbar yuborgan shaxsiy havolani bosing.",
        "ru": "Этот номер принадлежит сотруднику. Войдите по личной ссылке от руководителя.",
        "en": "This number belongs to a staff member. Please use the personal link from your manager.",
    },
    "lead_welcome": {
        "uz": "Rahmat, {name}! ✅\nSinov darsingiz ilova ichida, video orqali bo'ladi. Menejer vaqtini belgilaydi — bot sizga xabar beradi.",
        "ru": "Спасибо, {name}! ✅\nПробный урок пройдёт по видео прямо в приложении. Менеджер назначит время — бот сообщит.",
        "en": "Thank you, {name}! ✅\nYour trial lesson takes place by video right in the app. Your manager will set the time — the bot will let you know.",
    },
    "app_welcome": {
        "uz": "Xush kelibsiz, {name}! Darslar (video), jadval, to'lov, materiallar va mashqlar — hammasi ilovada 👇",
        "ru": "Добро пожаловать, {name}! Уроки (видео), расписание, оплата, материалы и задания — всё в приложении 👇",
        "en": "Welcome, {name}! Video lessons, schedule, payments, materials and exercises — all in the app 👇",
    },
    "app_btn": {"uz": "📱 Ilovani ochish", "ru": "📱 Открыть приложение", "en": "📱 Open the app"},
    "call_review_open": {"uz": "📱 Batafsil va yozuvi", "ru": "📱 Подробнее и запись", "en": "📱 Details and recording"},
    "open_in_app": {"uz": "📱 Ilovada ochish", "ru": "📱 Открыть в приложении", "en": "📱 Open in the app"},
    "join_lesson_btn": {"uz": "🎥 Darsga kirish", "ru": "🎥 Войти на урок", "en": "🎥 Join the lesson"},
    "rem_60_app": {
        "uz": "⏰ Darsingiz 1 soatdan keyin: {when}\nDars ilovada — vaqti kelganda «🎥 Darsga kirish» ni bosing.",
        "ru": "⏰ Ваш урок через 1 час: {when}\nУрок в приложении — в назначенное время нажмите «🎥 Войти на урок».",
        "en": "⏰ Your lesson starts in 1 hour: {when}\nIt's in the app — tap «🎥 Join the lesson» when it's time.",
    },
    "rem_15_app": {
        "uz": "🔔 Dars 15 daqiqadan keyin boshlanadi! Kamera va mikrofonni tekshirib oling.",
        "ru": "🔔 Урок начнётся через 15 минут! Проверьте камеру и микрофон.",
        "en": "🔔 Your lesson starts in 15 minutes! Check your camera and microphone.",
    },
    "trial_booked_app": {
        "uz": "✅ Sinov darsingiz belgilandi: {when}\nO'qituvchi: {teacher}\nDars ilovada video orqali bo'ladi — vaqti kelganda «🎥 Darsga kirish».",
        "ru": "✅ Пробный урок назначен: {when}\nПреподаватель: {teacher}\nУрок по видео в приложении — в назначенное время нажмите «🎥 Войти на урок».",
        "en": "✅ Your trial lesson is booked: {when}\nTeacher: {teacher}\nIt's a video lesson in the app — tap «🎥 Join the lesson» when it's time.",
    },
    "agreed_welcome": {
        "uz": "🎉 Tabriklaymiz! Endi ilovada hamma imkoniyatlar ochildi: jadval, to'lov, materiallar va mashqlar.",
        "ru": "🎉 Поздравляем! Теперь в приложении открыты все разделы: расписание, оплата, материалы и задания.",
        "en": "🎉 Congratulations! All sections of the app are now open: schedule, payments, materials and exercises.",
    },
    "invite_not_yet": {
        "uz": "Havolangiz sinov darsidan keyin faollashadi. Darslarga rozi bo'lganingizdan so'ng menejeringiz xabar beradi.",
        "ru": "Ссылка заработает после пробного урока — когда вы решите продолжить занятия, менеджер сообщит.",
        "en": "Your link activates after the trial lesson, once you decide to continue. Your manager will let you know.",
    },
    "consent": {
        "uz": ("📋 <b>Qoidalar va rozilik</b>\n\n"
               "• Darslar sifat nazorati uchun Zoom'da yozib olinadi va saqlanadi.\n"
               "• Darsni kamida {resched_h} soat oldin ko'chirish mumkin (paketda {resched_n} martagacha). Kechroq — dars kuyadi.\n"
               "• Sababsiz kelmaslik: {noshow_rule}\n"
               "• To'lov qaytarilmaydi; o'rniga freeze (30 kungacha, yiliga 3 marta) yoki o'qituvchini almashtirish taklif qilinadi.\n"
               "• O'qituvchi bilan aloqa faqat shu bot orqali.\n\n"
               "Davom etish uchun «Roziman» tugmasini bosing."),
        "ru": ("📋 <b>Правила и согласие</b>\n\n"
               "• Уроки записываются в Zoom для контроля качества и хранятся.\n"
               "• Перенос — минимум за {resched_h} ч (до {resched_n} раз за пакет). Позже — урок сгорает.\n"
               "• Неявка без предупреждения: {noshow_rule}\n"
               "• Оплата не возвращается; вместо этого — заморозка (до 30 дней, 3 раза в год) или смена преподавателя.\n"
               "• Связь с преподавателем — только через этого бота.\n\n"
               "Нажмите «Согласен», чтобы продолжить."),
        "en": ("📋 <b>Rules and consent</b>\n\n"
               "• Lessons are recorded in Zoom for quality control and stored.\n"
               "• You can reschedule at least {resched_h} h in advance (up to {resched_n} times per package). Later — the lesson is used.\n"
               "• No-show without notice: {noshow_rule}\n"
               "• Payments are non-refundable; instead we offer a freeze (up to 30 days, 3 times a year) or a teacher change.\n"
               "• Contact with your teacher is only through this bot.\n\n"
               "Press “I agree” to continue."),
    },
    "noshow_first_free": {
        "uz": "paketda birinchi marta qayta dars beriladi, keyingilari kuyadi.",
        "ru": "первый раз за пакет — бесплатный перенос, далее урок сгорает.",
        "en": "the first time per package you get a make-up lesson, after that the lesson is used.",
    },
    "noshow_makeup": {
        "uz": "dars 24 soat ichida qayta belgilanadi.",
        "ru": "урок переносится в течение 24 часов.",
        "en": "the lesson is rescheduled within 24 hours.",
    },
    "noshow_burn": {
        "uz": "dars kuyadi.", "ru": "урок сгорает.", "en": "the lesson is used.",
    },
    "btn_agree": {"uz": "✅ Roziman", "ru": "✅ Согласен", "en": "✅ I agree"},
    "welcome": {
        "uz": "Xush kelibsiz, {name}! Quyidagi menyudan foydalaning.",
        "ru": "Добро пожаловать, {name}! Используйте меню ниже.",
        "en": "Welcome, {name}! Use the menu below.",
    },
    "m_schedule": {"uz": "📅 Jadval", "ru": "📅 Расписание", "en": "📅 Schedule"},
    "m_payment": {"uz": "💳 To'lov", "ru": "💳 Оплата", "en": "💳 Payment"},
    "m_reschedule": {"uz": "🔁 Ko'chirish", "ru": "🔁 Перенос", "en": "🔁 Reschedule"},
    "m_results": {"uz": "📈 Natijam", "ru": "📈 Мои результаты", "en": "📈 My progress"},
    "m_teacher": {"uz": "✉️ O'qituvchiga yozish", "ru": "✉️ Написать преподавателю", "en": "✉️ Message teacher"},
    "m_help": {"uz": "🆘 Yordam", "ru": "🆘 Помощь", "en": "🆘 Help"},
    "m_freeze": {"uz": "❄️ Freeze", "ru": "❄️ Заморозка", "en": "❄️ Freeze"},
    "m_lang": {"uz": "🌐 Til", "ru": "🌐 Язык", "en": "🌐 Language"},
    "m_materials": {"uz": "📚 Materiallar", "ru": "📚 Материалы", "en": "📚 Materials"},
    "materials_none": {"uz": "Hozircha material yo'q. O'qituvchingiz yuklaganda shu yerda chiqadi.",
                       "ru": "Пока материалов нет. Они появятся здесь, когда преподаватель их загрузит.",
                       "en": "No materials yet. They will appear here when your teacher uploads them."},
    "materials_list": {"uz": "📚 <b>Dars materiallari</b> — kerakligini bosing:",
                       "ru": "📚 <b>Материалы к урокам</b> — нажмите нужный:",
                       "en": "📚 <b>Lesson materials</b> — tap to open:"},
    "material_new": {"uz": "📚 Yangi material: <b>{title}</b>\nO'qituvchi: {teacher}",
                     "ru": "📚 Новый материал: <b>{title}</b>\nПреподаватель: {teacher}",
                     "en": "📚 New material: <b>{title}</b>\nTeacher: {teacher}"},
    "exercise_new": {"uz": "📝 Yangi mashq: <b>{title}</b>\nO'qituvchi: {teacher}{due}",
                     "ru": "📝 Новое задание: <b>{title}</b>\nПреподаватель: {teacher}{due}",
                     "en": "📝 New exercise: <b>{title}</b>\nTeacher: {teacher}{due}"},
    "exercise_due": {"uz": "\nMuddat: {when}", "ru": "\nСрок: {when}", "en": "\nDue: {when}"},
    "exercise_graded": {"uz": "✅ «{title}» baholandi: <b>{score}/{max}</b>{comment}",
                        "ru": "✅ «{title}» проверено: <b>{score}/{max}</b>{comment}",
                        "en": "✅ «{title}» graded: <b>{score}/{max}</b>{comment}"},
    "exercise_returned": {"uz": "🔁 «{title}» — o'qituvchi qayta bajarishni so'radi.{comment}",
                          "ru": "🔁 «{title}» — преподаватель просит переделать.{comment}",
                          "en": "🔁 «{title}» — your teacher asked you to redo it.{comment}"},
    "tab_materials": {"uz": "Materiallar", "ru": "Материалы", "en": "Materials"},
    "no_lessons": {
        "uz": "Rejalashtirilgan dars yo'q.", "ru": "Нет запланированных уроков.", "en": "No upcoming lessons.",
    },
    "upcoming": {"uz": "📅 <b>Keyingi darslar</b>", "ru": "📅 <b>Ближайшие уроки</b>", "en": "📅 <b>Upcoming lessons</b>"},
    "trial_label": {"uz": "sinov darsi", "ru": "пробный урок", "en": "trial lesson"},
    "join": {"uz": "Kirish", "ru": "Войти", "en": "Join"},
    "rem_60": {
        "uz": "⏰ Darsingiz 1 soatdan keyin: {when}\nHavola: {link}",
        "ru": "⏰ Ваш урок через 1 час: {when}\nСсылка: {link}",
        "en": "⏰ Your lesson starts in 1 hour: {when}\nLink: {link}",
    },
    "rem_15": {
        "uz": "🔔 Dars 15 daqiqadan keyin boshlanadi! {link}",
        "ru": "🔔 Урок начнётся через 15 минут! {link}",
        "en": "🔔 Your lesson starts in 15 minutes! {link}",
    },
    "trial_booked": {
        "uz": "✅ Sinov darsingiz belgilandi: {when}\nO'qituvchi: {teacher}\nHavola dars oldidan yuboriladi.",
        "ru": "✅ Пробный урок назначен: {when}\nПреподаватель: {teacher}\nСсылку пришлём перед уроком.",
        "en": "✅ Your trial lesson is booked: {when}\nTeacher: {teacher}\nWe'll send the link before the lesson.",
    },
    "lesson_moved": {
        "uz": "🔁 Dars yangi vaqtga ko'chirildi: {when}",
        "ru": "🔁 Урок перенесён на: {when}",
        "en": "🔁 Your lesson was moved to: {when}",
    },
    "lesson_cancelled": {
        "uz": "❌ {when} dagi dars bekor qilindi. Sabab: {reason}",
        "ru": "❌ Урок {when} отменён. Причина: {reason}",
        "en": "❌ The lesson on {when} was cancelled. Reason: {reason}",
    },
    # ---- to'lov
    "pay_info": {
        "uz": ("💳 <b>To'lov</b>\nKurs: {course}, haftasiga {days} kun\n"
               "Qolgan darslar: <b>{balance}</b>\nKeyingi to'lov: <b>{due}</b>\n\nTo'lov turini tanlang:"),
        "ru": ("💳 <b>Оплата</b>\nКурс: {course}, {days} дн./нед.\n"
               "Осталось уроков: <b>{balance}</b>\nСледующая оплата: <b>{due}</b>\n\nВыберите способ оплаты:"),
        "en": ("💳 <b>Payment</b>\nCourse: {course}, {days} days/week\n"
               "Lessons left: <b>{balance}</b>\nNext payment: <b>{due}</b>\n\nChoose how to pay:"),
    },
    "pay_months": {
        "uz": "Necha oyga to'laysiz?", "ru": "За сколько месяцев оплачиваете?", "en": "How many months are you paying for?",
    },
    "pay_quote": {
        "uz": "📄 {months} oy = {lessons} dars\nNarx: {list}\nChegirma: {pct}% ({kind})\n<b>To'lanadi: {total}</b>",
        "ru": "📄 {months} мес. = {lessons} уроков\nЦена: {list}\nСкидка: {pct}% ({kind})\n<b>К оплате: {total}</b>",
        "en": "📄 {months} month(s) = {lessons} lessons\nPrice: {list}\nDiscount: {pct}% ({kind})\n<b>Total: {total}</b>",
    },
    "pay_card": {"uz": "💳 Karta (Stripe)", "ru": "💳 Карта (Stripe)", "en": "💳 Card (Stripe)"},
    "pay_zelle": {"uz": "🏦 Zelle", "ru": "🏦 Zelle", "en": "🏦 Zelle"},
    "pay_uzs": {"uz": "🇺🇿 So'm o'tkazma", "ru": "🇺🇿 Перевод в сумах", "en": "🇺🇿 UZS transfer"},
    "pay_link": {
        "uz": "To'lov havolasi (amal qiladi: {until}):\n{url}",
        "ru": "Ссылка на оплату (действует до {until}):\n{url}",
        "en": "Payment link (valid until {until}):\n{url}",
    },
    "pay_manual": {
        "uz": "{details}\n\nSumma: <b>{amount}</b>\n\nTo'lagach, chek (skrinshot) ni shu yerga rasm qilib yuboring.",
        "ru": "{details}\n\nСумма: <b>{amount}</b>\n\nПосле оплаты отправьте сюда скриншот чека.",
        "en": "{details}\n\nAmount: <b>{amount}</b>\n\nAfter paying, send the receipt screenshot here as a photo.",
    },
    "pay_proof_ok": {
        "uz": "✅ Chek qabul qilindi. Tasdiqlangach xabar beramiz. Chegirma shu vaqt bo'yicha saqlandi.",
        "ru": "✅ Чек получен. Сообщим после подтверждения. Скидка зафиксирована на это время.",
        "en": "✅ Receipt received. We'll notify you once confirmed. Your discount is locked in.",
    },
    "pay_confirmed": {
        "uz": "✅ <b>To'lov tasdiqlandi</b>\nSumma: {amount}\nQo'shilgan darslar: {lessons}\nJami qolgan darslar: {balance}\nKeyingi to'lov: {due}\nChek №{id}",
        "ru": "✅ <b>Оплата подтверждена</b>\nСумма: {amount}\nДобавлено уроков: {lessons}\nВсего осталось: {balance}\nСледующая оплата: {due}\nЧек №{id}",
        "en": "✅ <b>Payment confirmed</b>\nAmount: {amount}\nLessons added: {lessons}\nLessons left: {balance}\nNext payment: {due}\nReceipt #{id}",
    },
    "pay_expired": {
        "uz": "⌛️ Bu to'lov so'rovi muddati o'tgan. «💳 To'lov» dan qaytadan boshlang (narx qayta hisoblanadi).",
        "ru": "⌛️ Срок этого счёта истёк. Начните заново через «💳 Оплата» (цена будет пересчитана).",
        "en": "⌛️ This payment request has expired. Start again via “💳 Payment” (the price will be recalculated).",
    },
    "pay_rejected": {
        "uz": "❗️ To'lov tasdiqlanmadi: {reason}. Savol bo'lsa «Yordam» ni bosing.",
        "ru": "❗️ Оплата не подтверждена: {reason}. Вопросы — кнопка «Помощь».",
        "en": "❗️ Payment was not confirmed: {reason}. Questions? Press “Help”.",
    },
    "pay_failed": {
        "uz": "❗️ To'lov o'tmadi. Yangi havola: {url}",
        "ru": "❗️ Оплата не прошла. Новая ссылка: {url}",
        "en": "❗️ Payment failed. New link: {url}",
    },
    "pay_reminder": {
        "uz": "🔔 To'lovga {days} kun qoldi ({due}). Qolgan darslar: {balance}. «💳 To'lov» tugmasi orqali to'lang.",
        "ru": "🔔 До оплаты {days} дн. ({due}). Осталось уроков: {balance}. Оплатить — кнопка «💳 Оплата».",
        "en": "🔔 Payment due in {days} day(s) ({due}). Lessons left: {balance}. Pay via “💳 Payment”.",
    },
    "pay_overdue": {
        "uz": "⚠️ To'lov muddati o'tdi. {grace} kun ichida to'lanmasa darslar to'xtatiladi.",
        "ru": "⚠️ Срок оплаты прошёл. Если не оплатить в течение {grace} дн., уроки будут приостановлены.",
        "en": "⚠️ Your payment is overdue. Lessons will be paused if not paid within {grace} day(s).",
    },
    "suspended": {
        "uz": "⛔️ To'lov bo'lmagani sababli darslar to'xtatildi. To'lagach darhol tiklanadi.",
        "ru": "⛔️ Уроки приостановлены из-за отсутствия оплаты. Возобновим сразу после оплаты.",
        "en": "⛔️ Lessons are paused due to non-payment. They resume right after you pay.",
    },
    "no_enrollment": {
        "uz": "Hali faol kursingiz yo'q. Menejeringiz bilan bog'laning.",
        "ru": "У вас пока нет активного курса. Свяжитесь с менеджером.",
        "en": "You don't have an active course yet. Please contact your manager.",
    },
    "disc_none": {"uz": "yo'q", "ru": "нет", "en": "none"},
    "disc_first": {"uz": "birinchi to'lov", "ru": "первая оплата", "en": "first payment"},
    "disc_loyalty": {"uz": "sodiqlik", "ru": "лояльность", "en": "loyalty"},
    "disc_prepay": {"uz": "oldindan to'lov", "ru": "предоплата", "en": "prepayment"},
    "disc_personal": {"uz": "shaxsiy", "ru": "персональная", "en": "personal"},
    # ---- ko'chirish
    "resched_pick": {
        "uz": "Qaysi darsni ko'chirmoqchisiz?", "ru": "Какой урок перенести?", "en": "Which lesson do you want to move?",
    },
    "resched_wish": {
        "uz": "Qaysi kun va soat qulay? (masalan: «Payshanba 19:00 yoki Juma 18:00»)",
        "ru": "Когда удобно? (например: «четверг 19:00 или пятница 18:00»)",
        "en": "When works for you? (e.g. “Thursday 7pm or Friday 6pm”)",
    },
    "resched_ok": {
        "uz": "✅ So'rov yuborildi. Administrator yangi vaqtni tasdiqlab xabar beradi.",
        "ru": "✅ Запрос отправлен. Администратор подтвердит новое время.",
        "en": "✅ Request sent. The administrator will confirm a new time.",
    },
    "resched_too_late": {
        "uz": "⛔️ Darsgacha {hours} soatdan kam qoldi — ko'chirib bo'lmaydi. Qatnasha olmasangiz, dars kuyadi.",
        "ru": "⛔️ До урока меньше {hours} ч — перенос невозможен. Если не сможете прийти, урок сгорит.",
        "en": "⛔️ Less than {hours} h before the lesson — it can't be moved. If you can't attend, the lesson is used.",
    },
    "resched_limit": {
        "uz": "⛔️ Bu paketda ko'chirish limiti ({n}) tugagan.",
        "ru": "⛔️ Лимит переносов в этом пакете ({n}) исчерпан.",
        "en": "⛔️ You've used all {n} reschedules for this package.",
    },
    "skip_anyway": {
        "uz": "Baribir qatnasha olmayman (dars kuyadi)", "ru": "Всё равно не смогу (урок сгорит)",
        "en": "I can't attend anyway (lesson is used)",
    },
    "skip_done": {
        "uz": "Qabul qilindi. Dars kuydi deb belgilandi.", "ru": "Принято. Урок отмечен как сгоревший.",
        "en": "Noted. The lesson is marked as used.",
    },
    # ---- dars holatlari
    "noshow_student": {
        "uz": "😔 Bugungi darsga kelmadingiz. {rule}",
        "ru": "😔 Вы пропустили сегодняшний урок. {rule}",
        "en": "😔 You missed today's lesson. {rule}",
    },
    "noshow_makeup_note": {
        "uz": "Administrator 24 soat ichida yangi vaqt belgilaydi.",
        "ru": "Администратор назначит новое время в течение 24 часов.",
        "en": "The administrator will set a new time within 24 hours.",
    },
    "noshow_burn_note": {
        "uz": "Dars kuydi (paketdagi bepul qayta dars ishlatilgan).",
        "ru": "Урок сгорел (бесплатный перенос в пакете уже использован).",
        "en": "The lesson is used (the free make-up for this package was already used).",
    },
    "btn_teacher_absent": {"uz": "🙋 O'qituvchi kelmadi", "ru": "🙋 Преподаватель не пришёл", "en": "🙋 Teacher didn't show up"},
    "teacher_absent_sent": {
        "uz": "Xabar administratorga yuborildi. Dars balansingizdan yechilmaydi.",
        "ru": "Сообщили администратору. Урок не будет списан.",
        "en": "The administrator has been notified. This lesson won't be charged.",
    },
    "too_early": {
        "uz": "Hali erta — dars boshlanganidan {min} daqiqa o'tgach bosing.",
        "ru": "Рано — нажмите через {min} мин после начала урока.",
        "en": "Too early — press it {min} minutes after the lesson start.",
    },
    # ---- feedback
    "fb_ask": {
        "uz": "⭐️ Darslar sizga qanchalik yoqyapti? 1 dan 5 gacha baholang:",
        "ru": "⭐️ Насколько вам нравятся уроки? Оцените от 1 до 5:",
        "en": "⭐️ How do you like your lessons? Rate from 1 to 5:",
    },
    "fb_comment": {
        "uz": "Rahmat! Nimani yaxshilashimiz kerak? (qisqa yozing yoki /skip)",
        "ru": "Спасибо! Что нам улучшить? (коротко или /skip)",
        "en": "Thanks! What should we improve? (short answer or /skip)",
    },
    "fb_thanks": {"uz": "Rahmat! 🙏", "ru": "Спасибо! 🙏", "en": "Thank you! 🙏"},
    # ---- natija
    "results": {
        "uz": "📈 <b>Natijam</b>\nDaraja: {level}\nO'tilgan darslar: {done}\nQolgan (to'langan) darslar: {balance}\n{before_after}",
        "ru": "📈 <b>Мои результаты</b>\nУровень: {level}\nПройдено уроков: {done}\nОсталось (оплачено): {balance}\n{before_after}",
        "en": "📈 <b>My progress</b>\nLevel: {level}\nLessons done: {done}\nLessons left (paid): {balance}\n{before_after}",
    },
    "before_after_soon": {
        "uz": "🎬 Before/After: {n} darsdan keyin sinov darsingiz bilan solishtiramiz.",
        "ru": "🎬 Before/After: через {n} уроков сравним с пробным уроком.",
        "en": "🎬 Before/After: in {n} lessons we'll compare with your trial lesson.",
    },
    "before_after_ready": {
        "uz": "🎬 Before/After solishtirish tayyorlanmoqda — administrator yuboradi.",
        "ru": "🎬 Сравнение Before/After готовится — администратор пришлёт.",
        "en": "🎬 Your Before/After comparison is being prepared — the administrator will send it.",
    },
    # ---- yozishma
    "relay_prompt": {
        "uz": "Xabaringizni yozing (faqat matn). Bekor qilish: /cancel",
        "ru": "Напишите сообщение (только текст). Отмена: /cancel",
        "en": "Type your message (text only). Cancel: /cancel",
    },
    "relay_sent": {"uz": "✅ Yuborildi.", "ru": "✅ Отправлено.", "en": "✅ Sent."},
    "relay_masked": {
        "uz": "⚠️ Xabardagi kontakt ma'lumoti yashirildi. Aloqa faqat bot orqali.",
        "ru": "⚠️ Контактные данные в сообщении скрыты. Связь только через бота.",
        "en": "⚠️ Contact details in your message were hidden. Communication is only via this bot.",
    },
    "relay_from_teacher": {"uz": "👩‍🏫 O'qituvchingiz:", "ru": "👩‍🏫 Ваш преподаватель:", "en": "👩‍🏫 Your teacher:"},
    "relay_reply_hint": {
        "uz": "Javob berish uchun shu xabarga «Reply» qiling.",
        "ru": "Чтобы ответить, используйте «Ответить» на это сообщение.",
        "en": "To answer, reply to this message.",
    },
    "text_only": {"uz": "Faqat matn yuborish mumkin.", "ru": "Можно отправлять только текст.", "en": "Text messages only."},
    "help_prompt": {
        "uz": "🆘 Savolingizni yozing — administrator shu yerda javob beradi.",
        "ru": "🆘 Напишите вопрос — администратор ответит здесь.",
        "en": "🆘 Type your question — the administrator will answer here.",
    },
    "help_opened": {
        "uz": "✅ Murojaat №{id} qabul qilindi. Odatda {sla} daqiqa ichida javob beramiz.",
        "ru": "✅ Обращение №{id} принято. Обычно отвечаем в течение {sla} минут.",
        "en": "✅ Request #{id} received. We usually reply within {sla} minutes.",
    },
    "crm_reply": {"uz": "💬 Menejer (javobingizni shu yerga yozing):", "ru": "💬 Менеджер (ответ напишите здесь):",
                  "en": "💬 Manager (just reply here):"},
    "help_reply": {"uz": "💬 Administrator:", "ru": "💬 Администратор:", "en": "💬 Administrator:"},
    # ---- freeze
    "freeze_days": {
        "uz": "Necha kunga freeze qilasiz? (1–{max})", "ru": "На сколько дней заморозка? (1–{max})",
        "en": "How many days do you want to freeze? (1–{max})",
    },
    "freeze_reason": {"uz": "Sababini qisqa yozing:", "ru": "Коротко укажите причину:", "en": "Briefly, the reason:"},
    "freeze_requested": {
        "uz": "✅ Freeze so'rovi yuborildi. Tasdiqlangach xabar beramiz.",
        "ru": "✅ Запрос на заморозку отправлен. Сообщим после подтверждения.",
        "en": "✅ Freeze request sent. We'll let you know once it's approved.",
    },
    "freeze_denied": {"uz": "⛔️ Freeze mumkin emas: {reason}", "ru": "⛔️ Заморозка невозможна: {reason}", "en": "⛔️ Freeze not possible: {reason}"},
    "freeze_active": {
        "uz": "❄️ Freeze faollashdi: {start} — {end}. Bu vaqtda to'lov olinmaydi, qolgan darslaringiz saqlanadi.",
        "ru": "❄️ Заморозка активна: {start} — {end}. Оплата не начисляется, оставшиеся уроки сохраняются.",
        "en": "❄️ Freeze active: {start} — {end}. No charges; your remaining lessons are kept.",
    },
    "freeze_ended": {
        "uz": "☀️ Freeze tugadi, darslar davom etadi!", "ru": "☀️ Заморозка закончилась, уроки продолжаются!",
        "en": "☀️ Your freeze has ended — lessons resume!",
    },
    "cancelled": {"uz": "Bekor qilindi.", "ru": "Отменено.", "en": "Cancelled."},
    "invalid_number": {"uz": "Raqam kiriting.", "ru": "Введите число.", "en": "Please enter a number."},
    "unknown": {
        "uz": "Menyudan tanlang yoki «🆘 Yordam» ni bosing.",
        "ru": "Выберите пункт меню или нажмите «🆘 Помощь».",
        "en": "Choose from the menu or press “🆘 Help”.",
    },
}


# Umida/Axmadali tahrirlagan matnlar: (kalit, til) -> matn. Ishga tushganda va har tasdiqdan keyin bazadan yuklanadi.
# Botda sinov darsiga o'zi yozilish («Sinov darsi uchun savolnoma») — alohida faylda
from .i18n_booking import BK as _BK

T.update(_BK)

OVERRIDES: dict[tuple[str, str], str] = {}


def is_locked(key: str) -> bool:
    """Tugma matnlari — bot ularni matn bo'yicha taniydi, shuning uchun tahrirlanmaydi."""
    return key.startswith(("m_", "btn_")) or key.endswith("_btn") or key == "choose_lang"


def t(key: str, lang: str | None = "uz", **kw: object) -> str:
    row = T.get(key)
    if row is None:
        return key
    lang = lang if lang in row else "uz"
    base = row[lang]
    s = OVERRIDES.get((key, lang), base) if OVERRIDES and not is_locked(key) else base
    if not kw:
        return s
    try:
        return s.format(**kw)
    except (KeyError, IndexError, ValueError):  # tahrirlangan matnda xato bo'lsa — asl matn
        return base.format(**kw)


def all_variants(key: str) -> set[str]:
    """Reply-klaviatura tugmasini har qanday tilda tanish uchun."""
    return set(T.get(key, {}).values())
