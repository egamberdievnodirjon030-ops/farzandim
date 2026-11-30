// Lisan Academy — Telegram Mini App
// Bitta fayl, kutubxonasiz. Ma'lumot /app/api/* dan, imzo: Authorization: tma <initData>.

const rawTg = window.Telegram?.WebApp ?? null;
const hashParams = new URLSearchParams(location.hash.slice(1));
const INIT_DATA = rawTg?.initData || hashParams.get("tgWebAppData") || "";
// Telegram ichida — Mini App; aks holda — kompyuter paneli (QR orqali kirish, cookie sessiya)
const tg = INIT_DATA ? rawTg : null;
const PANEL = !INIT_DATA;
const wideMq = window.matchMedia("(min-width: 960px)");

// ------------------------------------------------------------------ yordamchilar
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = (sel, root = document) => root.querySelector(sel);
const money = (c) => (c < 0 ? "-" : "") + "$" + (Math.abs(c || 0) / 100).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const coins = (c) => ((c || 0) / 100).toLocaleString("en-US", { maximumFractionDigits: 2 });
const uzs = (n) => (n || 0).toLocaleString("ru-RU").replace(/,/g, " ") + " so'm";
const initials = (name) => (name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
const pad = (n) => String(n).padStart(2, "0");

function haptic(kind = "light") {
  try {
    const h = tg?.HapticFeedback;
    if (!h) return;
    if (kind === "success" || kind === "error" || kind === "warning") h.notificationOccurred(kind);
    else if (kind === "select") h.selectionChanged();
    else h.impactOccurred(kind);
  } catch (_) { /* eski klient */ }
}

let toastTimer = null;
function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 2600);
}

async function api(path, { method = "GET", body } = {}) {
  const auth = PANEL ? { "X-Lisan-Panel": "1" } : { Authorization: "tma " + INIT_DATA };
  const res = await fetch("/app/api/" + path, {
    method,
    credentials: "same-origin",
    headers: { ...auth, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = {};
  try { data = await res.json(); } catch (_) { /* bo'sh javob */ }
  if (!res.ok) {
    const err = new Error(data.error || "Xatolik");
    err.code = data.code;
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

function confirmDialog(text) {
  return new Promise((resolve) => {
    if (tg?.showConfirm && tg.isVersionAtLeast?.("6.2")) tg.showConfirm(text, (ok) => resolve(!!ok));
    else resolve(window.confirm(text));
  });
}

function openLink(url) {
  if (!url) return;
  if (tg?.openLink) tg.openLink(url);
  else window.open(url, "_blank", "noopener");
}

async function copyText(text) {
  try { await navigator.clipboard.writeText(text); toast(t("copied")); haptic("success"); }
  catch (_) { toast(text); }
}

// ------------------------------------------------------------------ ikonlar
const ICONS = {
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M10 20v-5h4v5"/>',
  calendar: '<rect x="3" y="4.5" width="18" height="16.5" rx="3"/><path d="M3 9.5h18M8 3v3M16 3v3"/>',
  card: '<rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="M2.5 10h19M6.5 15h4"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  wallet: '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H18v3"/><rect x="3" y="7.5" width="18" height="12.5" rx="2.5"/><circle cx="16.5" cy="13.75" r="1.3" fill="currentColor"/>',
  tasks: '<path d="M10 6h10M10 12h10M10 18h10"/><path d="m3.5 6 1.3 1.3L7.2 5M3.5 12l1.3 1.3 2.4-2.3M3.5 18l1.3 1.3 2.4-2.3"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  chart: '<path d="M4 20V11M10 20V5M16 20v-7M2 20h20"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c1-3.5 3.5-5.5 6.5-5.5s5.5 2 6.5 5.5"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.5c2 .6 3.3 2.3 3.8 5.5"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  chevR: '<path d="m9 5 7 7-7 7"/>',
  chevL: '<path d="m15 5-7 7 7 7"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7M12 17h.01"/>',
  snow: '<path d="M12 2v20M4 7l16 10M20 7 4 17M9 4l3 2 3-2M9 20l3-2 3 2"/>',
  swap: '<path d="M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/>',
  msg: '<path d="M21 12a8 8 0 0 1-11.8 7L4 20l1.1-4.6A8 8 0 1 1 21 12Z"/>',
  video: '<rect x="2.5" y="6" width="13" height="12" rx="3"/><path d="m15.5 10 6-3v10l-6-3"/>',
  star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9Z"/>',
  alert: '<path d="M12 3.5 2.5 20h19L12 3.5Z"/><path d="M12 10v4M12 17h.01"/>',
  refresh: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/>',
  coin: '<circle cx="12" cy="12" r="9"/><path d="M12 6.5v11M14.6 9.3c-.3-.9-1.3-1.5-2.6-1.5-1.5 0-2.6.8-2.6 1.9 0 2.6 5.3 1.3 5.3 4 0 1.1-1.2 1.9-2.7 1.9-1.3 0-2.4-.6-2.7-1.6"/>',
  shield: '<path d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6l-8-3Z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
  bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7l1-8Z"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
  share: '<path d="M12 3v12M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  phone: '<path d="M6.5 3h3l1.5 4.5-2 1.5a11 11 0 0 0 6 6l1.5-2 4.5 1.5v3a2 2 0 0 1-2 2C10 19.5 4.5 14 4.5 5a2 2 0 0 1 2-2Z"/>',
  inbox: '<path d="M3 13h5l1.5 2.5h5L16 13h5"/><path d="M5 5h14l2 8v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-6l2-8Z"/>',
  grad: '<path d="m2 9 10-5 10 5-10 5L2 9Z"/><path d="M6 11v5c3 2.5 9 2.5 12 0v-5"/>',
  play: '<path d="M7 4.5v15l12-7.5-12-7.5Z"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="2.5"/>',
  logout: '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3"/><path d="M10 17l-5-5 5-5M5 12h11"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="3"/>',
  userx: '<circle cx="10" cy="8" r="4"/><path d="M3 21c1.4-3.8 4-6 7-6 1.6 0 3 .5 4.2 1.4M16 16l5 5M21 16l-5 5"/>',
};
const icon = (name, size = 22) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;

// ------------------------------------------------------------------ tillar (o'quvchi)
const T = {
  uz: {
    hello: "Salom", next_lesson: "Keyingi dars", lesson_live: "Dars boshlandi", no_lessons: "Rejada dars yo'q",
    no_lessons_hint: "Jadval tuzilgach shu yerda ko'rinadi", join: "Darsga kirish", join_soon: "Havola dars oldidan ochiladi",
    teacher_absent: "O'qituvchi kelmadi", trial: "Sinov darsi", min: "daq", d: "kun", h: "soat", m: "daq", s: "son",
    left_lessons: "Qolgan darslar", next_payment: "Keyingi to'lov", overdue: "Muddati o'tdi", in_days: "{n} kundan keyin",
    today: "Bugun", tomorrow: "Ertaga", done_lessons: "O'tilgan darslar", before_after: "Before/After gacha {n} dars",
    before_after_ready: "Before/After tayyorlanmoqda", level: "Daraja", not_set: "—", reschedule: "Ko'chirish", freeze: "Freeze",
    help: "Yordam", write_teacher: "O'qituvchiga", recent: "Oxirgi darslar", tab_home: "Asosiy", tab_schedule: "Jadval",
    tab_pay: "To'lov", tab_profile: "Profil", upcoming: "Kelgusi darslar", history: "Tarix",
    st_done: "O'tildi", st_no_show_student: "Kelmadingiz", st_no_show_teacher: "O'qituvchi kelmadi", st_cancelled: "Bekor",
    st_scheduled: "Rejada", st_in_progress: "Jonli", first_discount: "Birinchi to'lov chegirmasi tugashiga",
    choose_plan: "Paketni tanlang", months: "{n} oy", lessons: "{n} dars", per_lesson: "{p} / dars", method: "To'lov usuli",
    card: "Karta (Stripe)", card_s: "Visa, Mastercard, Apple Pay", zelle: "Zelle", zelle_s: "AQSh bank o'tkazmasi",
    uzs: "So'm o'tkazma", uzs_s: "Markaziy bank kursi: {r}", total: "Jami", pay_btn: "{a} to'lash",
    pay_pending: "To'lov tekshirilmoqda", pay_pending_s: "Tasdiqlangach chek botga keladi", paid: "To'lovlar tarixi",
    pay_overdue: "To'lov muddati o'tdi", pay_overdue_s: "Darslar to'xtab qolmasligi uchun to'lang",
    rate: "Darsni baholang", rate_s: "Fikringiz o'qituvchini yaxshilashga yordam beradi", comment_ph: "Nimani yaxshilash kerak? (ixtiyoriy)",
    send: "Yuborish", cancel: "Bekor qilish", wish_ph: "Qaysi kun va soat qulay? Masalan: payshanba 19:00",
    resched_sent: "So'rov yuborildi. Administrator yangi vaqtni tasdiqlaydi",
    too_late: "Darsgacha {h} soatdan kam qoldi — ko'chirib bo'lmaydi.", skip: "Qatnasha olmayman (dars kuyadi)",
    limit: "Bu paketda ko'chirish limiti tugagan", skip_confirm: "Dars kuyadi va balansdan yechiladi. Davom etasizmi?",
    skip_done: "Qabul qilindi", absent_sent: "Administratorga xabar berildi. Dars yechilmaydi",
    too_early: "Dars boshlanganidan {n} daqiqa o'tgach bosing", freeze_days: "Necha kun? (1–{n})",
    freeze_reason: "Sabab", freeze_sent: "Freeze so'rovi yuborildi", help_ph: "Savolingizni yozing…",
    help_sent: "Murojaat №{n} qabul qilindi", msg_ph: "O'qituvchiga xabar…", msg_sent: "Yuborildi",
    msg_masked: "Kontakt ma'lumoti yashirildi — aloqa faqat bot orqali", language: "Til", rules: "Qoidalar",
    rule_resched: "Darsni kamida {h} soat oldin ko'chirish mumkin, paketda {n} martagacha",
    rule_refund: "To'lov qaytarilmaydi — o'rniga freeze yoki o'qituvchini almashtirish",
    rule_contact: "O'qituvchi bilan aloqa faqat bot orqali", rule_record: "Darslar sifat uchun yozib olinadi",
    timezone: "Vaqt zonasi", course: "Kurs", goal: "Maqsad", copied: "Nusxa olindi", copy: "Nusxa",
    send_receipt: "Chekni botga yuborish", receipt_s: "To'lagach skrinshotni bot chatiga rasm qilib yuboring",
    amount: "Summa", no_course: "Faol kurs yo'q", no_course_s: "Menejeringiz to'lov paketini ochgach shu yerda ko'rinadi",
    retry: "Qayta urinish", saved: "Saqlandi", link_until: "Havola {t} gacha amal qiladi", installment: "Qolgan qism",
    k_first: "1-to'lov", k_loyalty: "sodiqlik", k_prepay: "oldindan", k_personal: "shaxsiy", k_none: "",
    lesson: "Dars", duration: "{n} daqiqa", with_teacher: "O'qituvchi", ok: "Tushunarli", balance_low: "Darslar tugayapti",
    days_week: "Haftasiga {n} kun",
  },
  ru: {
    hello: "Привет", next_lesson: "Следующий урок", lesson_live: "Урок идёт", no_lessons: "Уроков нет",
    no_lessons_hint: "Расписание появится здесь", join: "Войти на урок", join_soon: "Ссылка откроется перед уроком",
    teacher_absent: "Преподаватель не пришёл", trial: "Пробный урок", min: "мин", d: "дн", h: "ч", m: "мин", s: "сек",
    left_lessons: "Осталось уроков", next_payment: "Следующая оплата", overdue: "Просрочено", in_days: "через {n} дн.",
    today: "Сегодня", tomorrow: "Завтра", done_lessons: "Пройдено уроков", before_after: "До Before/After {n} ур.",
    before_after_ready: "Before/After готовится", level: "Уровень", not_set: "—", reschedule: "Перенос", freeze: "Заморозка",
    help: "Помощь", write_teacher: "Преподавателю", recent: "Последние уроки", tab_home: "Главная", tab_schedule: "Расписание",
    tab_pay: "Оплата", tab_profile: "Профиль", upcoming: "Ближайшие уроки", history: "История",
    st_done: "Пройден", st_no_show_student: "Пропуск", st_no_show_teacher: "Не пришёл преподаватель", st_cancelled: "Отменён",
    st_scheduled: "Запланирован", st_in_progress: "Идёт", first_discount: "Скидка на первую оплату истекает через",
    choose_plan: "Выберите пакет", months: "{n} мес.", lessons: "{n} уроков", per_lesson: "{p} / урок", method: "Способ оплаты",
    card: "Карта (Stripe)", card_s: "Visa, Mastercard, Apple Pay", zelle: "Zelle", zelle_s: "Банковский перевод в США",
    uzs: "Перевод в сумах", uzs_s: "Курс ЦБ: {r}", total: "Итого", pay_btn: "Оплатить {a}",
    pay_pending: "Оплата проверяется", pay_pending_s: "Чек придёт в бот после подтверждения", paid: "История оплат",
    pay_overdue: "Срок оплаты прошёл", pay_overdue_s: "Оплатите, чтобы уроки не остановились",
    rate: "Оцените урок", rate_s: "Ваш отзыв помогает преподавателю", comment_ph: "Что улучшить? (необязательно)",
    send: "Отправить", cancel: "Отмена", wish_ph: "Когда удобно? Например: четверг 19:00",
    resched_sent: "Запрос отправлен. Администратор подтвердит время",
    too_late: "До урока меньше {h} ч — перенос невозможен.", skip: "Не смогу (урок сгорит)",
    limit: "Лимит переносов в пакете исчерпан", skip_confirm: "Урок сгорит и спишется с баланса. Продолжить?",
    skip_done: "Принято", absent_sent: "Администратор уведомлён. Урок не спишется",
    too_early: "Нажмите через {n} мин после начала", freeze_days: "Сколько дней? (1–{n})",
    freeze_reason: "Причина", freeze_sent: "Запрос на заморозку отправлен", help_ph: "Напишите вопрос…",
    help_sent: "Обращение №{n} принято", msg_ph: "Сообщение преподавателю…", msg_sent: "Отправлено",
    msg_masked: "Контакты скрыты — связь только через бота", language: "Язык", rules: "Правила",
    rule_resched: "Перенос минимум за {h} ч, до {n} раз за пакет",
    rule_refund: "Оплата не возвращается — заморозка или смена преподавателя",
    rule_contact: "Связь с преподавателем только через бота", rule_record: "Уроки записываются для контроля качества",
    timezone: "Часовой пояс", course: "Курс", goal: "Цель", copied: "Скопировано", copy: "Копировать",
    send_receipt: "Отправить чек в бот", receipt_s: "После оплаты отправьте скриншот в чат бота как фото",
    amount: "Сумма", no_course: "Нет активного курса", no_course_s: "Появится после того, как менеджер откроет пакет",
    retry: "Повторить", saved: "Сохранено", link_until: "Ссылка действует до {t}", installment: "Остаток",
    k_first: "1-я оплата", k_loyalty: "лояльность", k_prepay: "предоплата", k_personal: "персональная", k_none: "",
    lesson: "Урок", duration: "{n} минут", with_teacher: "Преподаватель", ok: "Понятно", balance_low: "Уроки заканчиваются",
    days_week: "{n} дн. в неделю",
  },
  en: {
    hello: "Hi", next_lesson: "Next lesson", lesson_live: "Lesson in progress", no_lessons: "No lessons scheduled",
    no_lessons_hint: "Your schedule will appear here", join: "Join lesson", join_soon: "The link opens before the lesson",
    teacher_absent: "Teacher didn't show", trial: "Trial lesson", min: "min", d: "d", h: "h", m: "min", s: "sec",
    left_lessons: "Lessons left", next_payment: "Next payment", overdue: "Overdue", in_days: "in {n} days",
    today: "Today", tomorrow: "Tomorrow", done_lessons: "Lessons done", before_after: "{n} lessons to Before/After",
    before_after_ready: "Before/After is being prepared", level: "Level", not_set: "—", reschedule: "Reschedule", freeze: "Freeze",
    help: "Help", write_teacher: "Message", recent: "Recent lessons", tab_home: "Home", tab_schedule: "Schedule",
    tab_pay: "Payment", tab_profile: "Profile", upcoming: "Upcoming", history: "History",
    st_done: "Done", st_no_show_student: "Missed", st_no_show_teacher: "Teacher absent", st_cancelled: "Cancelled",
    st_scheduled: "Scheduled", st_in_progress: "Live", first_discount: "First-payment discount ends in",
    choose_plan: "Choose a package", months: "{n} mo", lessons: "{n} lessons", per_lesson: "{p} / lesson", method: "Payment method",
    card: "Card (Stripe)", card_s: "Visa, Mastercard, Apple Pay", zelle: "Zelle", zelle_s: "US bank transfer",
    uzs: "UZS transfer", uzs_s: "Central Bank rate: {r}", total: "Total", pay_btn: "Pay {a}",
    pay_pending: "Payment is being verified", pay_pending_s: "You'll get the receipt in the bot", paid: "Payment history",
    pay_overdue: "Payment is overdue", pay_overdue_s: "Pay now so your lessons don't pause",
    rate: "Rate your lessons", rate_s: "Your feedback helps your teacher", comment_ph: "What should we improve? (optional)",
    send: "Send", cancel: "Cancel", wish_ph: "When works for you? e.g. Thursday 7pm",
    resched_sent: "Request sent. The administrator will confirm a new time",
    too_late: "Less than {h} h before the lesson — it can't be moved.", skip: "I can't attend (lesson is used)",
    limit: "You've used all reschedules for this package", skip_confirm: "The lesson will be used. Continue?",
    skip_done: "Noted", absent_sent: "The administrator was notified. This lesson won't be charged",
    too_early: "Press {n} minutes after the lesson start", freeze_days: "How many days? (1–{n})",
    freeze_reason: "Reason", freeze_sent: "Freeze request sent", help_ph: "Type your question…",
    help_sent: "Request #{n} received", msg_ph: "Message to your teacher…", msg_sent: "Sent",
    msg_masked: "Contact details were hidden — communication is only via the bot", language: "Language", rules: "Rules",
    rule_resched: "Reschedule at least {h} h ahead, up to {n} times per package",
    rule_refund: "Payments are non-refundable — freeze or a teacher change instead",
    rule_contact: "Contact your teacher only through the bot", rule_record: "Lessons are recorded for quality control",
    timezone: "Time zone", course: "Course", goal: "Goal", copied: "Copied", copy: "Copy",
    send_receipt: "Send receipt to the bot", receipt_s: "After paying, send the screenshot to the bot chat as a photo",
    amount: "Amount", no_course: "No active course", no_course_s: "It appears once your manager opens a package",
    retry: "Try again", saved: "Saved", link_until: "Link valid until {t}", installment: "Remaining part",
    k_first: "first payment", k_loyalty: "loyalty", k_prepay: "prepay", k_personal: "personal", k_none: "",
    lesson: "Lesson", duration: "{n} minutes", with_teacher: "Teacher", ok: "Got it", balance_low: "Lessons running low",
    days_week: "{n} days a week",
  },
};
const LOC = {
  uz: { months: ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
        wd: ["Yakshanba", "Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"] },
  ru: { months: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
        wd: ["Воскресенье", "Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота"] },
  en: { months: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
        wd: ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"] },
};

const S = { me: null, lang: "uz", tz: "Asia/Tashkent", tab: null, data: {}, filter: {}, sel: {}, sheet: null, period: null };

function t(key, vars = {}) {
  const lang = S.me?.user.role === "student" ? S.lang : "uz";
  let s = (T[lang] && T[lang][key]) ?? T.uz[key] ?? key;
  for (const [k, v] of Object.entries(vars)) s = s.replaceAll("{" + k + "}", v);
  return s;
}

// ------------------------------------------------------------------ sana va vaqt (foydalanuvchi zonasida)
const WD_EN = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
function dparts(iso, tz = S.tz) {
  const f = new Intl.DateTimeFormat("en-US", { timeZone: tz, year: "numeric", month: "numeric", day: "numeric",
    weekday: "short", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
  const o = {};
  for (const p of f.formatToParts(new Date(iso))) o[p.type] = p.value;
  return { y: +o.year, mo: +o.month, d: +o.day, wd: WD_EN.indexOf(o.weekday), hh: o.hour === "24" ? "00" : o.hour, mm: o.minute };
}
const lang = () => (S.me?.user.role === "student" ? S.lang : "uz");
const dayKey = (iso) => { const p = dparts(iso); return `${p.y}-${pad(p.mo)}-${pad(p.d)}`; };
const fmtTime = (iso) => { const p = dparts(iso); return `${p.hh}:${p.mm}`; };
function fmtDate(iso, withWd = true) {
  const p = dparts(iso), L = LOC[lang()];
  if (lang() === "en") return `${withWd ? L.wd[p.wd] + ", " : ""}${L.months[p.mo - 1]} ${p.d}`;
  if (lang() === "ru") return `${p.d} ${L.months[p.mo - 1]}${withWd ? ", " + L.wd[p.wd].toLowerCase() : ""}`;
  return `${p.d}-${L.months[p.mo - 1]}${withWd ? ", " + L.wd[p.wd] : ""}`;
}
function relDay(iso) {
  const k = dayKey(iso), now = new Date();
  if (k === dayKey(now.toISOString())) return t("today");
  if (k === dayKey(new Date(now.getTime() + 864e5).toISOString())) return t("tomorrow");
  return fmtDate(iso);
}
function tzAbbr(iso) {
  try {
    const p = new Intl.DateTimeFormat("en-US", { timeZone: S.tz, timeZoneName: "short" }).formatToParts(new Date(iso));
    return p.find((x) => x.type === "timeZoneName")?.value || "";
  } catch (_) { return ""; }
}
const minsUntil = (iso) => (new Date(iso).getTime() - Date.now()) / 60000;
function leftText(ms) {
  if (ms <= 0) return "00:00";
  const s = Math.floor(ms / 1000), d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60);
  if (d >= 3) return `${d} ${t("d")}`;
  if (d > 0) return `${d} ${t("d")} ${h} ${t("h")}`;
  if (h > 0) return `${h}:${pad(m)}:${pad(s % 60)}`;
  return `${pad(m)}:${pad(s % 60)}`;
}

// ------------------------------------------------------------------ rollar va menyular
const STATUS_UZ = { active: "faol", frozen: "freeze", suspended: "to'xtatilgan", lead: "lid", trial_scheduled: "sinov", trial_done: "sinov o'tdi", lost: "yo'qotilgan", ended: "tugagan" };
const ROLE_NAMES = { owner: "Rahbar", finance: "Moliya", sales: "Sotuv", admin: "Administrator", teacher: "O'qituvchi", student: "O'quvchi", developer: "Dasturchi" };
function tabsFor(role) {
  const tb = (id, ic, label) => ({ id, ic, label });
  switch (role) {
    case "student": return [tb("home", "home", t("tab_home")), tb("schedule", "calendar", t("tab_schedule")), tb("pay", "card", t("tab_pay")), tb("profile", "user", t("tab_profile"))];
    case "teacher": return [tb("today", "calendar", "Darslar"), tb("students", "users", "O'quvchilar"), tb("wallet", "wallet", "Kassa"), tb("tasks", "tasks", "Vazifalar")];
    case "admin": return [tb("overview", "home", "Asosiy"), tb("tasks", "tasks", "Vazifalar"), tb("verify", "shield", "Tekshiruv"), tb("students", "users", "O'quvchilar"), tb("wallet", "wallet", "Kassa")];
    case "sales": return [tb("leads", "bolt", "Lidlar"), tb("payments", "inbox", "To'lovlar"), tb("tasks", "tasks", "Vazifalar"), tb("wallet", "wallet", "Kassa")];
    case "finance": return [tb("dash", "chart", "Moliya"), tb("payroll", "coin", "Oyliklar"), tb("payments", "inbox", "To'lovlar"), tb("tasks", "tasks", "Vazifalar")];
    case "owner": return [tb("dash", "chart", "Moliya"), tb("payments", "inbox", "To'lovlar"), tb("overview", "home", "Nazorat"), tb("students", "users", "O'quvchilar"), tb("leads", "bolt", "Lidlar")];
    default: return [tb("overview", "home", "Asosiy"), tb("tasks", "tasks", "Vazifalar"), tb("students", "users", "O'quvchilar")];
  }
}

// Kompyuterda chap menyu kengroq: ko'proq bo'lim sig'adi
function navFor(role) {
  const tb = (id, ic, label) => ({ id, ic, label });
  switch (role) {
    case "owner": return [tb("dash", "chart", "Moliya"), tb("overview", "home", "Nazorat"), tb("payments", "inbox", "To'lovlar"), tb("payroll", "coin", "Oyliklar"),
      tb("students", "users", "O'quvchilar"), tb("leads", "bolt", "Lidlar"), tb("today", "calendar", "Darslar"), tb("tasks", "tasks", "Vazifalar")];
    case "finance": return [tb("dash", "chart", "Moliya"), tb("payroll", "coin", "Oyliklar"), tb("payments", "inbox", "To'lovlar"), tb("overview", "home", "Nazorat"),
      tb("students", "users", "O'quvchilar"), tb("tasks", "tasks", "Vazifalar")];
    case "admin": return [tb("overview", "home", "Asosiy"), tb("tasks", "tasks", "Vazifalar"), tb("today", "calendar", "Darslar"), tb("verify", "shield", "Tekshiruv"),
      tb("students", "users", "O'quvchilar"), tb("payments", "inbox", "To'lovlar"), tb("wallet", "wallet", "Kassa")];
    case "sales": return [tb("leads", "bolt", "Lidlar"), tb("payments", "inbox", "To'lovlar"), tb("students", "users", "O'quvchilar"), tb("tasks", "tasks", "Vazifalar"), tb("wallet", "wallet", "Kassa")];
    default: return tabsFor(role);
  }
}
const navNow = () => (S.wide ? navFor(S.me.user.role) : tabsFor(S.me.user.role));

// ------------------------------------------------------------------ umumiy bo'laklar
const pill = (cls, text) => `<span class="pill ${cls}">${esc(text)}</span>`;
const empty = (ic, title, sub = "") => `<div class="empty"><div class="ic">${icon(ic, 26)}</div><b>${esc(title)}</b>${sub ? `<span class="tiny">${esc(sub)}</span>` : ""}</div>`;
const skeleton = () => `<div class="skeleton skel-card"></div><div class="skeleton skel-card"></div><div class="skeleton w60"></div>`;
function ring(value, total, color = "var(--brand)") {
  const pct = total > 0 ? Math.max(0, Math.min(1, value / total)) : 0, r = 27, c = 2 * Math.PI * r;
  return `<div class="ring"><svg width="64" height="64" viewBox="0 0 64 64"><circle cx="32" cy="32" r="${r}" fill="none" stroke="var(--surface-2)" stroke-width="7"/>
    <circle cx="32" cy="32" r="${r}" fill="none" stroke="${color}" stroke-width="7" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - pct)}"/></svg>
    <div class="c">${value}</div></div>`;
}
function table(cols, rows) {
  const head = cols.map((c) => (Array.isArray(c) ? `<th class="${c[1]}">${esc(c[0])}</th>` : `<th>${esc(c)}</th>`)).join("");
  return `<div class="table-wrap card"><table class="tbl"><thead><tr>${head}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
}
const LESSON_PILL = { done: "ok", no_show_student: "bad", no_show_teacher: "warn", cancelled: "grey", scheduled: "brand", in_progress: "gold" };
const lessonPill = (st) => pill(LESSON_PILL[st] || "grey", t("st_" + st));
const SLOT_CLS = { done: "done", no_show_student: "miss", no_show_teacher: "miss", cancelled: "cancel", in_progress: "live" };

function topbar(subtitle) {
  const u = S.me.user;
  if (S.wide) {
    const cur = navNow().find((x) => x.id === S.tab);
    return `<header class="topbar desk"><div class="grow"><div class="hello">${esc(subtitle || fmtDate(new Date().toISOString()))}</div>
      <h1 class="page-title">${esc(cur?.label || "")}</h1></div>
      <button class="icon-btn" data-act="refresh" aria-label="Yangilash" title="Yangilash">${icon("refresh", 20)}</button></header>`;
  }
  return `<header class="topbar">
    <div class="avatar">${esc(initials(u.name))}</div>
    <div class="who"><div class="hello">${esc(subtitle || t("hello") + " 👋")}</div><div class="name">${esc(u.name)}</div></div>
    ${u.role !== "student" ? `<span class="role-chip">${esc(ROLE_NAMES[u.role] || u.role)}</span>` : ""}
    ${S.me.can_switch ? `<button class="icon-btn" data-act="act-open" aria-label="Rollar bo'yicha kirish" title="Rollar bo'yicha kirish">${icon("eye", 20)}</button>` : ""}
    <button class="icon-btn" data-act="refresh" aria-label="Yangilash">${icon("refresh", 20)}</button>
  </header>`;
}

function sidebar() {
  const u = S.me.user, badges = S.badges || {};
  return `<aside class="sidebar">
    <div class="side-brand"><div class="boot-mark sm">L</div><div><b>Lisan Academy</b><div class="tiny">Boshqaruv paneli</div></div></div>
    <nav class="side-nav" aria-label="Menyu">${navNow().map((x) => `<button data-act="tab" data-tab="${x.id}" ${S.tab === x.id ? 'aria-current="page"' : ""}>
      ${icon(x.ic, 20)}<span>${esc(x.label)}</span>${badges[x.id] ? `<i class="badge">${badges[x.id]}</i>` : ""}</button>`).join("")}</nav>
    ${S.me.can_switch ? `<button class="side-act" data-act="act-open">${icon("eye", 20)}<span>Rollar bo'yicha kirish</span></button>` : ""}
    <div class="side-user"><div class="avatar">${esc(initials(u.name))}</div><div class="grow"><b>${esc(u.name)}</b><div class="tiny">${esc(ROLE_NAMES[u.role] || u.role)}</div></div>
      ${PANEL ? `<button class="icon-btn" data-act="logout" title="Chiqish" aria-label="Chiqish">${icon("logout", 18)}</button>` : ""}</div>
  </aside>`;
}

function tabbar() {
  const tabs = tabsFor(S.me.user.role);
  const badges = S.badges || {};
  return `<nav class="tabbar" aria-label="Menyu">${tabs.map((x) => `
    <button data-act="tab" data-tab="${x.id}" ${S.tab === x.id ? 'aria-current="page"' : ""}>
      ${icon(x.ic, 22)}<span>${esc(x.label)}</span>${badges[x.id] ? `<i class="badge">${badges[x.id] > 99 ? "99+" : badges[x.id]}</i>` : ""}
    </button>`).join("")}</nav>`;
}

// ------------------------------------------------------------------ ekranlar ro'yxati
const SCREENS = {};

function render() {
  S.wide = wideMq.matches;
  const scr = SCREENS[S.tab];
  const data = S.data[S.tab];
  const body = data === undefined ? skeleton() : data instanceof Error ? errorView(data) : scr.view(data);
  const head = scr.top && !S.wide ? scr.top(data) : topbar();
  const fab = scr.fab && data && !(data instanceof Error) ? scr.fab(data) : "";
  document.documentElement.classList.toggle("wide", S.wide);
  const bar = actingBar();
  $("#app").innerHTML = S.wide
    ? `${sidebar()}<main class="page fade-in">${bar}${head}${body}</main>${fab}`
    : `<main class="page fade-in">${bar}${head}${body}</main>${fab}${tabbar()}`;
  tick();
}

// Rahbar boshqa odam sifatida ishlayotganini doim ko'rsatib turadi
function actingBar() {
  const a = S.me.acting;
  if (!a) return "";
  return `<div class="acting-bar" role="status">${icon("eye", 18)}<div class="grow"><div class="ab-t"><b>${esc(a.name)}</b> · ${esc(ROLE_NAMES[a.role] || a.role)}</div>
    <div class="tiny">Siz (${esc(a.real_name)}) uning ko'rinishida ishlayapsiz</div></div>
    <button class="btn sm" data-act="act-switch" title="Boshqa odamni tanlash" aria-label="Boshqa odamni tanlash">${icon("swap", 16)}<span class="ab-l">Boshqasi</span></button>
    <button class="btn sm white" data-act="act-exit">${icon("logout", 16)} Qaytish</button></div>`;
}

function errorView(err) {
  return `<div class="card">${empty("alert", err.message || "Xatolik")}<button class="btn soft block" data-act="refresh">${icon("refresh", 18)} ${esc(t("retry"))}</button></div>`;
}

async function load(tab = S.tab, silent = false) {
  const scr = SCREENS[tab];
  if (!silent) { S.data[tab] = undefined; if (tab === S.tab) render(); }
  try {
    S.data[tab] = await scr.load();
  } catch (e) {
    S.data[tab] = e;
  }
  if (tab === S.tab) render();
}

function go(tab) {
  if (!SCREENS[tab]) return;
  S.tab = tab;
  haptic("select");
  window.scrollTo({ top: 0 });
  if (S.data[tab] === undefined || S.data[tab] instanceof Error) load(tab);
  else { render(); load(tab, true); }
}

// ------------------------------------------------------------------ bottom sheet
function openSheet(html, onMount) {
  closeSheet(true);
  const root = $("#sheet-root");
  root.innerHTML = `<div class="backdrop" data-act="close-sheet"></div><section class="sheet" role="dialog" aria-modal="true"><div class="grab"></div><div class="inner">${html}</div></section>`;
  S.sheet = true;
  try { tg?.BackButton?.show(); } catch (_) { /* */ }
  onMount?.(root);
  const first = root.querySelector("textarea, input");
  if (first && !matchMedia("(pointer:coarse)").matches) first.focus();
}
function closeSheet(silent) {
  $("#sheet-root").innerHTML = "";
  S.sheet = null;
  try { tg?.BackButton?.hide(); } catch (_) { /* */ }
  if (!silent) haptic("light");
}

// ------------------------------------------------------------------ taymerlar
function tick() {
  const now = Date.now();
  document.querySelectorAll("[data-until]").forEach((el) => {
    const ms = new Date(el.dataset.until).getTime() - now;
    el.textContent = leftText(ms);
    if (el.classList.contains("sla")) {
      el.classList.toggle("late", ms <= 0);
      el.classList.toggle("soon", ms > 0 && ms < 30 * 60000);
      if (ms <= 0) el.textContent = "−" + leftText(-ms);
    }
  });
  document.querySelectorAll("[data-since]").forEach((el) => {
    const s = Math.max(0, Math.floor((now - new Date(el.dataset.since).getTime()) / 1000));
    el.textContent = `${pad(Math.floor(s / 3600))}:${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
  });
  document.querySelectorAll("[data-cd]").forEach((el) => {
    let s = Math.max(0, Math.floor((new Date(el.dataset.cd).getTime() - now) / 1000));
    const vals = [Math.floor(s / 86400), Math.floor((s % 86400) / 3600), Math.floor((s % 3600) / 60), s % 60];
    el.querySelectorAll("b").forEach((b, i) => { b.textContent = pad(vals[i]); });
  });
}
setInterval(tick, 1000);

// ================================================================== O'QUVCHI
function heroLesson(home) {
  const les = home.upcoming[0];
  if (!les) {
    return `<section class="hero"><div class="label">${icon("calendar", 16)} ${esc(t("next_lesson"))}</div>
      <div class="when">${esc(t("no_lessons"))}</div><div class="meta"><span class="glass">${esc(t("no_lessons_hint"))}</span></div></section>`;
  }
  const mins = minsUntil(les.starts_at);
  const live = les.status === "in_progress" || (mins <= 0 && mins > -les.duration);
  const canAbsent = les.status === "scheduled" && mins <= -(S.me.policy.teacher_absent_after) && les.kind !== "trial";
  return `<section class="hero">
    <div class="label">${live ? '<i class="live"></i>' + esc(t("lesson_live")) : icon("clock", 16) + " " + esc(t("next_lesson"))}</div>
    <div class="when">${esc(relDay(les.starts_at))}, ${fmtTime(les.starts_at)} <span style="opacity:.65;font-size:.9rem">${esc(tzAbbr(les.starts_at))}</span></div>
    <div class="meta">
      <span class="glass">${icon("user", 14)} ${esc(les.teacher)}</span>
      ${les.kind === "trial" ? `<span class="glass">${esc(t("trial"))}</span>` : ""}
      <span class="glass">${esc(t("duration", { n: les.duration }))}</span>
    </div>
    ${!live && mins > 0 ? `<div class="countdown" data-cd="${les.starts_at}">
      <div><b>00</b><span>${esc(t("d"))}</span></div><div><b>00</b><span>${esc(t("h"))}</span></div>
      <div><b>00</b><span>${esc(t("m"))}</span></div><div><b>00</b><span>${esc(t("s"))}</span></div></div>` : ""}
    ${les.join_url ? `<button class="btn btn-white block" data-act="open-url" data-url="${esc(les.join_url)}">${icon("video", 20)} ${esc(t("join"))}</button>`
      : `<button class="btn btn-ghost-w block" disabled>${icon("video", 20)} ${esc(t("join_soon"))}</button>`}
    ${canAbsent ? `<button class="btn btn-ghost-w block" data-act="st-absent" data-id="${les.id}">${icon("userx", 18)} ${esc(t("teacher_absent"))}</button>` : ""}
  </section>`;
}

function studentBanners(h) {
  const out = [];
  const e = h.enrollment;
  if (e && e.overdue_days >= 0) out.push(`<div class="banner bad tappable" data-act="tab" data-tab="pay"><span class="ic bad action-ic">${icon("alert", 20)}</span><div class="grow"><b>${esc(t("pay_overdue"))}</b><div class="tiny">${esc(t("pay_overdue_s"))}</div></div>${icon("chevR", 18)}</div>`);
  else if (e && h.balance <= 2 && h.balance >= 0 && !h.awaiting_payment) out.push(`<div class="banner tappable" data-act="tab" data-tab="pay"><span>${icon("card", 20)}</span><div class="grow"><b>${esc(t("balance_low"))}</b><div class="tiny">${esc(t("next_payment"))}: ${e.next_due ? esc(fmtDate(e.next_due)) : "—"}</div></div>${icon("chevR", 18)}</div>`);
  if (h.awaiting_payment) out.push(`<div class="banner brand"><span>${icon("clock", 20)}</span><div class="grow"><b>${esc(t("pay_pending"))}</b><div class="tiny">${esc(t("pay_pending_s"))}</div></div></div>`);
  if (h.feedback_lesson_id) out.push(`<div class="banner tappable" data-act="st-rate" data-id="${h.feedback_lesson_id}"><span style="color:var(--gold)">${icon("star", 20)}</span><div class="grow"><b>${esc(t("rate"))}</b><div class="tiny">${esc(t("rate_s"))}</div></div>${icon("chevR", 18)}</div>`);
  return out.join("");
}

SCREENS.home = {
  load: () => api("student/home"),
  view(h) {
    const e = h.enrollment;
    const pkg = Math.max(h.package_lessons || 0, h.balance);
    const dueDays = e?.next_due ? Math.ceil(minsUntil(e.next_due) / 1440) : null;
    const duePill = !e?.next_due ? "" : e.overdue_days >= 0 ? pill("bad", t("overdue")) : dueDays <= 3 ? pill("warn", t("in_days", { n: Math.max(dueDays, 0) })) : pill("ok", t("in_days", { n: dueDays }));
    const ba = h.before_after_in > 0 ? t("before_after", { n: h.before_after_in }) : t("before_after_ready");
    return `<div class="cols"><div class="col">${studentBanners(h)}${heroLesson(h)}
    <div class="grid2">
      <div class="card"><div class="row">${ring(h.balance, pkg || 1)}<div class="stat grow"><span class="k">${esc(t("left_lessons"))}</span><span class="v">${h.balance}<small> / ${pkg}</small></span></div></div></div>
      <div class="card stat"><span class="k">${esc(t("next_payment"))}</span><span class="v" style="font-size:1.1rem">${e?.next_due ? esc(fmtDate(e.next_due, false)) : "—"}</span>${duePill}</div>
      <div class="card stat"><span class="k">${esc(t("done_lessons"))}</span><span class="v">${h.done}</span><div class="bar"><i style="width:${Math.min(100, (h.done / 12) * 100)}%"></i></div><span class="tiny">${esc(ba)}</span></div>
      <div class="card stat"><span class="k">${esc(t("level"))}</span><span class="v">${esc(h.student.level || t("not_set"))}</span><span class="tiny">${esc(h.student.course || "")}</span></div>
    </div></div><div class="col">
    <div class="grid4">
      <button class="action" data-act="st-resched-list"><span class="ic brand">${icon("swap")}</span>${esc(t("reschedule"))}</button>
      <button class="action" data-act="st-freeze"><span class="ic violet">${icon("snow")}</span>${esc(t("freeze"))}</button>
      <button class="action" data-act="st-help"><span class="ic gold">${icon("help")}</span>${esc(t("help"))}</button>
      <button class="action" data-act="st-msg"><span class="ic ok">${icon("msg")}</span>${esc(t("write_teacher"))}</button>
    </div>
    ${h.recent.length ? `<h2 class="sec">${esc(t("recent"))}</h2><div class="card"><div class="list">${h.recent.slice(0, 5).map((l) => `
      <div class="item"><div class="ic ${l.status === "done" ? "ok" : l.status === "cancelled" ? "" : "bad"}" style="background:var(--surface-2)">${icon(l.status === "done" ? "check" : l.status === "cancelled" ? "x" : "alert", 18)}</div>
      <div class="grow"><div class="t">${esc(fmtDate(l.starts_at))}</div><div class="s">${fmtTime(l.starts_at)} · ${esc(l.teacher)}</div></div>${lessonPill(l.status)}</div>`).join("")}</div></div>` : ""}</div></div>`;
  },
};

function lessonSlot(l, { teacher = false } = {}) {
  const cls = [SLOT_CLS[l.status] || "", l.kind === "trial" ? "trial" : ""].join(" ");
  return `<div class="slot ${cls}">
    <div class="time">${fmtTime(l.starts_at)}${teacher ? "" : `<small>${esc(tzAbbr(l.starts_at))}</small>`}</div>
    <div class="card tappable" data-act="${teacher ? "tc-lesson" : "st-lesson"}" data-id="${l.id}">
      <div class="between"><b>${esc(teacher ? l.student : t("lesson"))}</b>${lessonPill(l.status)}</div>
      <div class="tiny">${esc(teacher ? [S.me.user.role !== "teacher" ? "👩‍🏫 " + l.teacher : "", l.level, l.goal].filter(Boolean).join(" · ") || "—" : t("with_teacher") + ": " + l.teacher)}${l.kind === "trial" ? " · " + esc(t("trial")) : l.kind === "makeup" ? " · qayta dars" : ""}</div>
    </div></div>`;
}

function groupByDay(list) {
  const groups = [];
  for (const l of list) {
    const k = dayKey(l.starts_at);
    if (!groups.length || groups[groups.length - 1].k !== k) groups.push({ k, iso: l.starts_at, items: [] });
    groups[groups.length - 1].items.push(l);
  }
  return groups;
}

SCREENS.schedule = {
  load: () => api("student/home"),
  view(h) {
    const up = groupByDay(h.upcoming);
    return `<h2 class="sec">${esc(t("upcoming"))}<small>${esc(h.enrollment?.schedule || "")}</small></h2>
    ${up.length ? up.map((g) => `<div class="day"><div class="day-h">${esc(relDay(g.iso))}</div>${g.items.map((l) => lessonSlot(l)).join("")}</div>`).join("")
      : `<div class="card">${empty("calendar", t("no_lessons"), t("no_lessons_hint"))}</div>`}
    ${h.recent.length ? `<h2 class="sec">${esc(t("history"))}</h2>${h.recent.map((l) => lessonSlot(l)).join("")}` : ""}`;
  },
};

SCREENS.pay = {
  async load() {
    const [plans, hist] = await Promise.all([api("student/plans").catch((e) => (e.code === "no_enrollment" ? null : Promise.reject(e))), api("student/payments")]);
    if (plans && S.sel.months === undefined) S.sel.months = 1;
    if (plans && !S.sel.method) S.sel.method = plans.methods[0];
    return { plans, hist: hist.payments };
  },
  view({ plans, hist }) {
    if (!plans) return `<div class="card">${empty("card", t("no_course"), t("no_course_s"))}</div>${historyBlock(hist)}`;
    const plan = plans.plans.find((p) => p.months === S.sel.months) || plans.plans[0];
    const inst = plans.installment;
    const total = inst ? inst.amount : plan.total;
    const methodBtn = (m, ic, title, sub) => `<button class="method" data-act="sel" data-k="method" data-v="${m}" aria-pressed="${S.sel.method === m}">
      <span class="ic brand" style="width:40px;height:40px;border-radius:12px;display:grid;place-items:center">${icon(ic)}</span>
      <span class="grow"><b>${esc(title)}</b><div class="tiny">${esc(sub)}</div></span></button>`;
    return `
    ${plans.first_deadline ? `<div class="banner"><span style="color:var(--gold)">${icon("bolt", 22)}</span><div class="grow">${esc(t("first_discount"))} <b class="num" data-until="${plans.first_deadline}">--:--</b></div></div>` : ""}
    <div class="card flat" style="flex-direction:row;align-items:center"><div class="grow"><div class="tiny">${esc(t("course"))}</div><b>${esc(plans.course)}</b></div>${pill("brand", t("days_week", { n: plans.days }))}</div>
    ${inst ? `<div class="banner brand"><span>${icon("card", 20)}</span><div class="grow"><b>${esc(t("installment"))}: ${money(inst.amount)}</b><div class="tiny">${inst.due ? esc(fmtDate(inst.due)) : ""}</div></div></div>` : `
    <h2 class="sec">${esc(t("choose_plan"))}</h2>
    ${plans.plans.map((p) => `<button class="plan" data-act="sel" data-k="months" data-v="${p.months}" aria-pressed="${S.sel.months === p.months}">
      <span class="radio"></span>
      <span><span class="t">${esc(t("months", { n: p.months }))} · ${esc(t("lessons", { n: p.lessons }))}</span>
        <span class="s">${esc(t("per_lesson", { p: money(p.per_lesson) }))}</span>
        ${p.pct ? `<div style="margin-top:6px">${pill("gold", "−" + p.pct + "% " + t("k_" + p.kind))}</div>` : ""}</span>
      <span class="price">${money(p.total)}${p.pct ? `<s>${money(p.list)}</s>` : ""}</span></button>`).join("")}`}
    <h2 class="sec">${esc(t("method"))}</h2>
    ${plans.methods.includes("stripe") ? methodBtn("stripe", "card", t("card"), t("card_s")) : ""}
    ${methodBtn("zelle", "inbox", t("zelle"), t("zelle_s"))}
    ${methodBtn("uzs", "coin", t("uzs"), plans.uzs_rate ? t("uzs_s", { r: plans.uzs_rate.toLocaleString("ru-RU") }) : "—")}
    <div class="card"><div class="between"><span class="muted">${esc(t("total"))}</span><b class="num" style="font-size:1.4rem">${money(total)}</b></div>
      <button class="btn primary block" data-act="st-pay">${esc(t("pay_btn", { a: money(total) }))}</button></div>
    ${historyBlock(hist)}`;
  },
};

function historyBlock(hist) {
  if (!hist?.length) return "";
  const st = { confirmed: "ok", awaiting: "warn", rejected: "bad" };
  return `<h2 class="sec">${esc(t("paid"))}</h2><div class="card"><div class="list">${hist.map((p) => `
    <div class="item"><div class="ic" style="background:var(--surface-2)">${icon(p.method === "stripe" ? "card" : "inbox", 18)}</div>
    <div class="grow"><div class="t">№${p.id} · ${esc(t("lessons", { n: p.lessons }))}</div><div class="s">${p.at ? esc(fmtDate(p.at, false)) : ""} · ${esc(p.method)}</div></div>
    <div style="text-align:right"><div class="amt">${money(p.amount)}</div>${pill(st[p.status] || "grey", p.status === "confirmed" ? "✓" : p.status)}</div></div>`).join("")}</div></div>`;
}

SCREENS.profile = {
  load: () => api("student/home"),
  view(h) {
    const p = S.me.policy;
    return `<div class="card"><div class="list">
      <div class="item"><div class="ic brand" style="background:var(--brand-soft);color:var(--brand)">${icon("grad", 18)}</div><div class="grow"><div class="s">${esc(t("course"))}</div><div class="t">${esc(h.student.course || "—")}</div></div></div>
      <div class="item"><div class="ic" style="background:var(--violet-soft);color:var(--violet)">${icon("star", 18)}</div><div class="grow"><div class="s">${esc(t("level"))}</div><div class="t">${esc(h.student.level || "—")}</div></div></div>
      <div class="item"><div class="ic" style="background:var(--ok-soft);color:var(--ok)">${icon("bolt", 18)}</div><div class="grow"><div class="s">${esc(t("goal"))}</div><div class="t">${esc(h.student.goal || "—")}</div></div></div>
      <div class="item"><div class="ic" style="background:var(--gold-soft);color:var(--gold)">${icon("clock", 18)}</div><div class="grow"><div class="s">${esc(t("timezone"))}</div><div class="t">${esc(S.tz)}</div></div></div>
    </div></div>
    <h2 class="sec">${esc(t("language"))}</h2>
    <div class="seg">${[["uz", "O'zbekcha"], ["ru", "Русский"], ["en", "English"]].map(([c, n]) => `<button data-act="lang" data-v="${c}" aria-pressed="${S.lang === c}">${n}</button>`).join("")}</div>
    <h2 class="sec">${esc(t("rules"))}</h2>
    <div class="card"><div class="list">
      ${[["swap", t("rule_resched", { h: p.resched_hours, n: p.resched_per_package })], ["video", t("rule_record")], ["msg", t("rule_contact")], ["shield", t("rule_refund")]]
        .map(([ic, txt]) => `<div class="item"><div class="ic" style="background:var(--surface-2)">${icon(ic, 18)}</div><div class="grow s" style="font-size:.88rem;color:var(--ink)">${esc(txt)}</div></div>`).join("")}
    </div></div>
    <button class="btn soft block" data-act="st-help">${icon("help", 18)} ${esc(t("help"))}</button>`;
  },
};

// ================================================================== O'QITUVCHI
SCREENS.today = {
  load: () => api("teacher/lessons"),
  top: () => topbar(fmtDate(new Date().toISOString())),
  view(d) {
    const now = Date.now();
    const todayKey = dayKey(new Date().toISOString());
    const today = d.lessons.filter((l) => dayKey(l.starts_at) === todayKey);
    const doneN = today.filter((l) => l.status === "done").length;
    const live = d.lessons.find((l) => l.status === "in_progress");
    const next = d.lessons.find((l) => l.status === "scheduled" && new Date(l.starts_at).getTime() > now - 60 * 60000);
    const focus = live || next;
    const hero = focus ? `<section class="hero">
      <div class="label">${live ? '<i class="live"></i> Dars ketmoqda' : icon("clock", 16) + " Keyingi dars"}</div>
      <div class="when">${esc(focus.student)}</div>
      <div class="meta"><span class="glass">${esc(relDay(focus.starts_at))}, ${fmtTime(focus.starts_at)}</span>${focus.kind === "trial" ? '<span class="glass">Sinov darsi</span>' : ""}${focus.level ? `<span class="glass">${esc(focus.level)}</span>` : ""}</div>
      ${live ? `<div class="countdown"><div style="min-width:140px"><b class="num" data-since="${live.starts_at}">00:00:00</b><span>o'tdi</span></div></div>` : `<div class="countdown" data-cd="${focus.starts_at}"><div><b>00</b><span>kun</span></div><div><b>00</b><span>soat</span></div><div><b>00</b><span>daq</span></div><div><b>00</b><span>son</span></div></div>`}
      ${teacherActions(focus, true)}</section>` : `<section class="hero"><div class="label">${icon("calendar", 16)} Darslar</div><div class="when">Bugun dars yo'q</div></section>`;
    const groups = groupByDay(d.lessons);
    return `<div class="cols"><div class="col">${hero}
      <div class="grid2"><div class="card stat"><span class="k">Bugun</span><span class="v">${today.length}<small> dars</small></span></div>
      <div class="card stat"><span class="k">O'tildi</span><span class="v">${doneN}<small> / ${today.length}</small></span></div></div></div><div class="col">
      ${groups.map((g) => `<div class="day"><div class="day-h">${esc(relDay(g.iso))}</div>${g.items.map((l) => lessonSlot(l, { teacher: true })).join("")}</div>`).join("") || `<div class="card">${empty("calendar", "7 kun ichida dars yo'q")}</div>`}</div></div>`;
  },
};

function teacherActions(l, onHero = false) {
  const mins = minsUntil(l.starts_at);
  const btnCls = onHero ? "btn btn-white" : "btn primary";
  const ghost = onHero ? "btn btn-ghost-w" : "btn plain";
  const out = [];
  if (l.join_url) out.push(`<button class="${ghost}" data-act="open-url" data-url="${esc(l.join_url)}">${icon("video", 18)} Zoom</button>`);
  if (l.status === "scheduled") {
    if (mins <= 15) out.push(`<button class="${btnCls}" data-act="tc-do" data-a="start" data-id="${l.id}">${icon("play", 18)} Dars boshlandi</button>`);
    const wait = S.data.today?.no_show_wait ?? 15;
    if (mins <= -wait) out.push(`<button class="${ghost}" data-act="tc-do" data-a="noshow" data-id="${l.id}">${icon("userx", 18)} O'quvchi kelmadi</button>`);
  }
  if (l.status === "in_progress") out.push(`<button class="${onHero ? "btn btn-white" : "btn ok"}" data-act="tc-do" data-a="finish" data-id="${l.id}">${icon("stop", 18)} Tugadi</button>`);
  return out.length ? `<div class="btns" style="position:relative;z-index:1">${out.join("")}</div>` : "";
}

SCREENS.students = {
  load: () => (S.me.user.role === "teacher" ? api("teacher/students") : api("students" + (S.filter.q ? "?q=" + encodeURIComponent(S.filter.q) : ""))),
  view(d) {
    if (S.me.user.role === "teacher") {
      return d.students.length ? `<div class="card"><div class="list">${d.students.map((s) => `
        <div class="item"><div class="avatar" style="width:40px;height:40px;border-radius:12px;font-size:.85rem">${esc(initials(s.name))}</div>
        <div class="grow"><div class="t">${esc(s.name)}</div><div class="s">${esc([s.level, s.schedule].filter(Boolean).join(" · ") || s.course)}</div>
        <div class="s">${s.done} dars${s.feedback ? " · " + "★".repeat(s.feedback) : ""}</div></div>
        <button class="btn soft sm" data-act="tc-msg" data-id="${s.student_id}" data-name="${esc(s.name)}">${icon("msg", 16)}</button></div>`).join("")}</div></div>`
        : `<div class="card">${empty("users", "O'quvchi biriktirilmagan")}</div>`;
    }
    const f = S.filter.st || "all";
    const list = d.students.filter((s) => f === "all" || (f === "risk" && s.risk === "high") || (f === "debt" && s.overdue) || (f === "free" && !s.teacher));
    const cnt = { all: d.students.length, risk: d.students.filter((s) => s.risk === "high").length, debt: d.students.filter((s) => s.overdue).length, free: d.students.filter((s) => !s.teacher).length };
    const chipList = [["all", "Hammasi"], ["free", "O'qituvchisiz"], ["risk", "Xavf yuqori"], ["debt", "Qarzdor"]];
    const teacherLine = (s) => (s.teacher ? `👩‍🏫 ${esc(s.teacher)}` : `<span style="color:var(--bad)">⚠️ o'qituvchi biriktirilmagan</span>`);
    const riskDot = { high: "var(--bad)", medium: "var(--gold)", low: "var(--ok)" };
    const stPill = (s) => pill(s.status === "active" ? "ok" : s.status === "suspended" ? "bad" : s.status === "frozen" ? "violet" : "grey", STATUS_UZ[s.status] || s.status);
    if (S.wide) {
      const riskPill = { high: pill("bad", "yuqori"), medium: pill("gold", "o'rta"), low: pill("ok", "past") };
      return `<div class="toolbar"><input class="input" id="q" type="search" placeholder="Ism, telefon yoki ID…" value="${esc(S.filter.q || "")}" data-input="search">
        <div class="chips">${chipList.map(([k, n]) => `<button class="chip" data-act="filter" data-k="st" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt[k]}</span></button>`).join("")}</div></div>
        ${list.length ? table(["O'quvchi", "O'qituvchi", "Kurs / daraja", "Holat", "Xavf", ["Qolgan dars", "r"], "Keyingi to'lov", "Aloqa"], list.map((s) => `<tr class="click" data-act="st-open" data-id="${s.id}">
          <td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(s.name))}</div><div><b>${esc(s.name)}</b> <span class="tiny">#${s.id}</span>${s.reasons.length ? `<div class="tiny" style="color:var(--bad)">${esc(s.reasons.join("; "))}</div>` : ""}</div></div></td>
          <td>${s.teacher ? esc(s.teacher) : pill("bad", "biriktirilmagan")}</td>
          <td>${esc(s.course || "—")}<div class="tiny">${esc(s.level || "")}</div></td><td>${stPill(s)}</td><td>${riskPill[s.risk] || "—"}</td>
          <td class="r num">${s.balance ?? "—"}</td><td>${s.next_due ? esc(fmtDate(s.next_due, false)) : "—"}${s.overdue ? " " + pill("bad", "kechikkan") : ""}</td>
          <td>${s.phone ? `<a href="tel:${esc(s.phone)}">${esc(s.phone)}</a>` : "—"}${s.tg ? `<div class="tiny">@${esc(s.tg)}</div>` : ""}</td></tr>`))
          : `<div class="card">${empty("users", "Topilmadi")}</div>`}`;
    }
    return `<input class="input" id="q" type="search" placeholder="Ism, telefon yoki ID…" value="${esc(S.filter.q || "")}" data-input="search">
      <div class="chips">${chipList.map(([k, n]) => `<button class="chip" data-act="filter" data-k="st" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt[k]}</span></button>`).join("")}</div>
      ${list.length ? `<div class="card"><div class="list">${list.map((s) => `
        <div class="item click" style="align-items:flex-start" data-act="st-open" data-id="${s.id}"><div class="avatar" style="width:40px;height:40px;border-radius:12px;font-size:.85rem;position:relative">${esc(initials(s.name))}<i style="position:absolute;right:-3px;top:-3px;width:12px;height:12px;border-radius:50%;border:2px solid var(--surface);background:${riskDot[s.risk] || "var(--ink-3)"}"></i></div>
        <div class="grow"><div class="between"><div class="t">${esc(s.name)} <span class="tiny">#${s.id}</span></div>${stPill(s)}</div>
          <div class="s">${teacherLine(s)}</div>
          <div class="s">${esc(s.course || "")}${s.level ? " · " + esc(s.level) : ""}${s.balance !== null ? ` · ${s.balance} dars qoldi` : ""}${s.next_due ? " · to'lov " + esc(fmtDate(s.next_due, false)) : ""}</div>
          ${s.reasons.length ? `<div class="s" style="color:var(--bad)">${esc(s.reasons.join("; "))}</div>` : ""}
          ${s.phone ? `<div class="s"><a href="tel:${esc(s.phone)}">${esc(s.phone)}</a>${s.tg ? ` · @${esc(s.tg)}` : ""}</div>` : ""}</div></div>`).join("")}</div></div>`
        : `<div class="card">${empty("users", "Topilmadi")}</div>`}`;
  },
};

SCREENS.wallet = {
  load: () => api("coins"),
  view(d) {
    const total = d.confirmed + d.pending;
    const pct = d.target ? Math.min(100, Math.round((100 * total) / d.target)) : null;
    return `<section class="hero" style="background:radial-gradient(120% 90% at 100% 0%,rgba(255,255,255,.22) 0,rgba(255,255,255,0) 55%),linear-gradient(150deg,#f2a516 0%,#d97706 60%,#92400e 100%);box-shadow:0 14px 34px rgba(217,119,6,.28)">
      <div class="label">${icon("coin", 16)} Kassa · ${esc(d.period)}</div>
      <div class="when num" style="font-size:2.2rem">${coins(d.confirmed)} <span style="font-size:1rem;opacity:.8">coin</span></div>
      <div class="meta"><span class="glass">⏳ kutilmoqda ${coins(d.pending)}</span><span class="glass">1 coin = $1</span></div>
      ${pct !== null ? `<div style="position:relative;z-index:1"><div class="between tiny" style="color:#fff;opacity:.9"><span>Oylik maqsad ${coins(d.target)}</span><b>${pct}%</b></div><div class="bar" style="background:rgba(255,255,255,.25);margin-top:6px"><i style="width:${pct}%;background:#fff"></i></div></div>` : ""}
    </section>
    ${d.kpi ? `<div class="card"><div class="between"><b>Administrator KPI</b>${pill("brand", "≈ " + coins(d.kpi.estimate) + " coin")}</div>
      <div class="bar"><i style="width:${d.kpi.possible ? Math.round((100 * d.kpi.earned) / d.kpi.possible) : 100}%"></i></div>
      <div class="grid4" style="grid-template-columns:repeat(3,1fr)"><div class="stat"><span class="k">Muddatida</span><span class="v">${d.kpi.done - d.kpi.late}</span></div><div class="stat"><span class="k">Kech</span><span class="v" style="color:var(--warn)">${d.kpi.late}</span></div><div class="stat"><span class="k">Bajarilmagan</span><span class="v" style="color:var(--bad)">${d.kpi.missed}</span></div></div></div>` : ""}
    <h2 class="sec">Amallar<small>${d.entries.length}</small></h2>
    ${d.entries.length ? `<div class="card"><div class="list">${d.entries.map((e) => `
      <div class="item"><div class="ic" style="background:${e.amount >= 0 ? "var(--ok-soft)" : "var(--bad-soft)"};color:${e.amount >= 0 ? "var(--ok)" : "var(--bad)"}">${icon(e.amount >= 0 ? "plus" : "alert", 18)}</div>
      <div class="grow"><div class="t">${esc(e.label)}</div><div class="s">${esc(fmtDate(e.at, false))} ${fmtTime(e.at)}${e.status === "pending" ? " · ⏳ kutilmoqda" : ""}</div></div>
      <div class="amt ${e.amount >= 0 ? "plus" : "minus"}">${e.amount >= 0 ? "+" : ""}${coins(e.amount)}</div></div>`).join("")}</div></div>` : `<div class="card">${empty("coin", "Bu oy hali amal yo'q")}</div>`}`;
  },
};

// ================================================================== VAZIFALAR (hamma xodimlar)
SCREENS.tasks = {
  load: () => api("tasks"),
  fab: () => (["owner", "finance", "sales", "admin"].includes(S.me.user.role) ? `<button class="fab" data-act="task-new" aria-label="Vazifa qo'shish">${icon("plus", 26)}</button>` : ""),
  view(d) {
    const f = S.filter.task || "all";
    const now = Date.now();
    const list = d.tasks.filter((x) => f === "all" || (f === "red" && x.severity === "red") || (f === "late" && x.overdue));
    const cnt = { all: d.tasks.length, red: d.tasks.filter((x) => x.severity === "red").length, late: d.tasks.filter((x) => x.due_at && new Date(x.due_at).getTime() < now).length };
    return `<div class="chips">${[["all", "Hammasi"], ["red", "🔴 Qizil"], ["late", "⏰ Muddati o'tgan"]].map(([k, n]) => `<button class="chip" data-act="filter" data-k="task" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt[k]}</span></button>`).join("")}</div>
    ${list.length ? `<div class="cards">` + list.map((x) => {
      const ref = (x.ref || "").split(":");
      const ctxBtn = x.kind === "schedule" && ref[0] === "enr" && canAdmin() ? `<button class="btn soft sm" data-act="enr-schedule" data-id="${ref[1]}">${icon("calendar", 16)} Jadval tuzish</button>`
        : x.kind === "reschedule" && ref[0] === "resched" && canAdmin() ? `<button class="btn soft sm" data-act="resched-open" data-id="${ref[1]}">${icon("swap", 16)} Yangi vaqt</button>`
        : x.kind === "ticket" && ref[0] === "ticket" ? `<button class="btn soft sm" data-act="ticket-answer" data-id="${ref[1]}">${icon("msg", 16)} Javob berish</button>` : "";
      return `<article class="card task ${x.severity}">
      <div class="head"><span class="dot"></span><div class="title">${esc(x.title)}</div>${x.due_at ? `<span class="sla" data-until="${x.due_at}">--:--</span>` : ""}</div>
      ${x.body && cleanBody(x.body) ? `<div class="body">${esc(cleanBody(x.body))}</div>` : ""}
      <div class="tiny">[${esc(x.group)}] #${x.id}</div>
      <div class="btns">${ctxBtn}
        ${(x.severity === "red" || x.severity === "yellow") && !x.ack ? `<button class="btn plain sm" data-act="task-ack" data-id="${x.id}">👀 Qabul qildim</button>` : ""}
        <button class="btn ok sm" data-act="task-done" data-id="${x.id}">${icon("check", 16)} Bajarildi</button></div>
    </article>`;
    }).join("") + `</div>` : `<div class="card">${empty("check", "Ochiq vazifa yo'q", "Hammasi bajarilgan 🎉")}</div>`}`;
  },
};

const canAdmin = () => ["admin", "owner"].includes(S.me.user.role);
// Bot buyruqlari (/move 3) Mini App'da tugma bilan almashtirilgan — matndan olib tashlaymiz
const cleanBody = (b) => b.split("\n")
  .map((l) => l.replace(/[^\n·.]*\/[a-z_]+ \d+[^\n·]*/gi, "").replace(/(\s*·\s*)+$/, "").replace(/^\s*·\s*/, "").trim())
  .filter((l) => /[\p{L}\d]/u.test(l)).join("\n");

// ================================================================== ADMINISTRATOR
SCREENS.overview = {
  load: () => api("admin/overview"),
  view(d) {
    const tile = (ic, cls, label, value, tab, sub = "") => `<button class="card tappable" style="text-align:left;border:0" data-act="tab" data-tab="${tab}">
      <div class="between"><span class="ic ${cls}" style="width:38px;height:38px;border-radius:12px;display:grid;place-items:center">${icon(ic, 20)}</span>${icon("chevR", 16)}</div>
      <div class="stat"><span class="v">${value}</span><span class="k">${esc(label)}${sub ? ` · <b style="color:var(--bad)">${esc(sub)}</b>` : ""}</span></div></button>`;
    const L = d.lessons || {};
    const total = Object.values(L).reduce((a, b) => a + b, 0);
    const seg = [["done", "var(--ok)", "o'tildi"], ["in_progress", "var(--gold)", "jonli"], ["scheduled", "var(--brand)", "rejada"], ["no_show_student", "var(--bad)", "kelmadi"], ["no_show_teacher", "var(--warn)", "o'qituvchi yo'q"], ["cancelled", "var(--ink-3)", "bekor"]];
    const isAdmin = ["admin", "owner"].includes(S.me.user.role);
    return `<div class="grid2 tiles">
      ${tile("tasks", "brand", "Ochiq vazifa", d.tasks, "tasks", d.overdue ? d.overdue + " kechikkan" : "")}
      ${tile("alert", "bad", "Qizil xabar", d.red, "tasks")}
      ${isAdmin ? tile("shield", "violet", "Tekshirilmagan dars", d.unverified, "verify") : ""}
      ${tile("card", "warn", "Qarzdor", d.debtors, "students")}
      ${tile("users", "bad", "Xavf yuqori", d.high_risk, "students")}
      ${tile("help", "gold", "Ochiq murojaat", d.tickets, "tasks")}
    </div>
    <div class="card"><div class="between"><b>Darslar ±12 soat</b><span class="tiny">${total} ta</span></div>
      <div class="stack">${seg.filter(([k]) => L[k]).map(([k, c]) => `<i style="flex:${L[k]};background:${c}"></i>`).join("") || '<i style="flex:1;background:var(--surface-2)"></i>'}</div>
      <div class="legend">${seg.map(([k, c, n]) => `<span><em style="background:${c}"></em>${n}<b>${L[k] || 0}</b></span>`).join("")}</div></div>`;
  },
};

SCREENS.verify = {
  load: () => api("admin/verify"),
  view(d) {
    if (!d.lessons.length) return `<div class="card">${empty("shield", "Hamma darslar tasdiqlangan", "Zoom yozuvi kelmagan darslar shu yerda chiqadi")}</div>`;
    return `<div class="banner brand"><span>${icon("shield", 20)}</span><div class="grow"><b>${d.lessons.length} ta dars yozuvsiz</b><div class="tiny">Tasdiqlansa o'qituvchi coini «kutilmoqda» dan chiqadi</div></div></div>
      <button class="btn primary block" data-act="verify-all">${icon("check", 18)} Hammasini tasdiqlash</button>
      <div class="card"><div class="list">${d.lessons.map((l) => `<div class="item">
        <div class="grow"><div class="t">${esc(l.teacher)} ↔ ${esc(l.student)}</div><div class="s">${esc(fmtDate(l.starts_at, false))} ${fmtTime(l.starts_at)} · ${esc(l.status)}</div></div>
        <button class="btn soft sm" data-act="verify-one" data-id="${l.id}">${icon("check", 16)}</button></div>`).join("")}</div></div>`;
  },
};

// ================================================================== SOTUV
const LEAD_ST = { lead: ["Lid", "grey"], trial_scheduled: ["Sinov", "brand"], trial_done: ["Sinov o'tdi", "gold"] };
SCREENS.leads = {
  load: async () => ({ ...(await api("sales/leads")), meta: S.meta || (S.meta = await api("meta")) }),
  fab: () => `<button class="fab" data-act="lead-new" aria-label="Yangi lid">${icon("plus", 26)}</button>`,
  view(d) {
    const f = S.filter.lead || "all";
    const cnt = (k) => d.leads.filter((x) => k === "all" || x.status === k).length;
    const list = d.leads.filter((x) => f === "all" || x.status === f);
    const chips = `<div class="chips">${[["all", "Hammasi"], ["lead", "Lid"], ["trial_scheduled", "Sinov"], ["trial_done", "Sinov o'tdi"]].map(([k, n]) =>
      `<button class="chip" data-act="filter" data-k="lead" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt(k)}</span></button>`).join("")}</div>`;
    return `${S.wide ? "" : chips}
      ${S.wide ? `<div class="kanban">${[["lead", "Lid"], ["trial_scheduled", "Sinov belgilangan"], ["trial_done", "Sinov o'tdi · to'lov kutilmoqda"]].map(([k, n]) => `
        <section class="lane"><div class="lane-h"><b>${n}</b><span class="n">${cnt(k)}</span></div>
        ${d.leads.filter((x) => x.status === k).map(leadCard).join("") || `<div class="tiny" style="padding:12px">Bo'sh</div>`}</section>`).join("")}</div>`
      : list.length ? list.map(leadCard).join("") : `<div class="card">${empty("bolt", "Lid yo'q", "Pastdagi + tugmasi bilan qo'shing")}</div>`}`;
  },
};

function leadCard(x) {
  const hot = x.status === "trial_done" && x.discount_deadline && new Date(x.discount_deadline).getTime() > Date.now();
  return `<article class="card">
    <div class="between"><div class="row" style="gap:10px"><div class="avatar" style="width:40px;height:40px;border-radius:12px;font-size:.85rem">${esc(initials(x.name))}</div>
      <div><b>${esc(x.name)}</b> <span class="tiny">#${x.id}</span><div class="tiny">${esc([x.course, x.state].filter(Boolean).join(" · "))}</div></div></div>
      ${pill(LEAD_ST[x.status]?.[1] || "grey", LEAD_ST[x.status]?.[0] || x.status)}</div>
    ${hot ? `<div class="banner"><span style="color:var(--gold)">${icon("bolt", 20)}</span><div class="grow">10% chegirma tugashiga <b class="num" data-until="${x.discount_deadline}">--:--</b></div></div>` : ""}
    <div class="tiny">${x.trial_at ? `Sinov: ${esc(fmtDate(x.trial_at, false))} ${fmtTime(x.trial_at)} · ${esc(x.trial_teacher || "")}` : "Sinov belgilanmagan"} · ${x.in_bot ? (x.consent ? "✅ botda" : "⚠️ rozilik yo'q") : "⏳ botga kirmagan"}</div>
    ${x.phone ? `<div class="tiny"><a href="tel:${esc(x.phone)}">${esc(x.phone)}</a></div>` : ""}
    <div class="btns">
      ${!x.in_bot ? `<button class="btn plain sm" data-act="lead-invite" data-id="${x.id}">${icon("share", 16)} Havola</button>` : ""}
      ${x.status !== "trial_done" ? `<button class="btn soft sm" data-act="lead-trial" data-id="${x.id}">${icon("calendar", 16)} Sinov</button>` : ""}
      <button class="btn ${x.status === "trial_done" ? "primary" : "plain"} sm" data-act="lead-enroll" data-id="${x.id}">${icon("card", 16)} To'lovga</button>
      <button class="btn plain sm" data-act="st-open" data-id="${x.id}">${icon("users", 16)} O'qituvchi</button>
    </div>
  </article>`;
}

// ================================================================== TO'LOVLAR (xodimlar)
SCREENS.payments = {
  load: () => api("payments"),
  view(d) {
    const row = (p, actions) => `<article class="card">
      <div class="between"><div><b>${esc(p.student)}</b> <span class="tiny">#${p.id}</span><div class="tiny">${esc(p.method)} · ${p.lessons} dars${p.pct ? ` · −${p.pct}% ${esc(p.kind)}` : ""}${p.first ? " · yangi o'quvchi" : ""}</div></div>
        <div style="text-align:right"><b class="num" style="font-size:1.15rem">${money(p.amount)}</b>${p.amount_uzs ? `<div class="tiny">${esc(uzs(p.amount_uzs))}</div>` : ""}</div></div>
      <div class="btns">${actions}</div></article>`;
    if (S.wide) {
      const cols = ["#", "O'quvchi", "Usul", ["Darslar", "r"], "Chegirma", ["Summa", "r"], "Sana", ""];
      const tr = (p, actions) => `<tr><td class="tiny">${p.id}</td><td><b>${esc(p.student)}</b>${p.first ? `<div class="tiny">yangi o'quvchi</div>` : ""}</td>
        <td>${esc(p.method)}</td><td class="r num">${p.lessons}</td><td>${p.pct ? pill("gold", "−" + p.pct + "% " + p.kind) : "—"}</td>
        <td class="r num"><b>${money(p.amount)}</b>${p.amount_uzs ? `<div class="tiny">${esc(uzs(p.amount_uzs))}</div>` : ""}</td>
        <td>${p.at ? esc(fmtDate(p.at, false)) + " " + fmtTime(p.at) : ""}</td><td class="r"><div class="btns nowrap">${actions}</div></td></tr>`;
      return `<h2 class="sec">Tasdiq kutayotganlar<small>${d.awaiting.length}</small></h2>
        ${d.awaiting.length ? table(cols, d.awaiting.map((p) => tr(p, `${p.has_proof ? `<button class="btn plain sm" data-act="pay-proof" data-id="${p.id}" title="Chekni botga yuborish">🧾</button>` : ""}
          <button class="btn bad sm" data-act="pay-reject" data-id="${p.id}">Rad</button><button class="btn ok sm" data-act="pay-confirm" data-id="${p.id}">${icon("check", 16)} Tasdiqlash</button>`)))
          : `<div class="card">${empty("inbox", "Tasdiq kutayotgan to'lov yo'q")}</div>`}
        ${d.can_audit ? `<h2 class="sec">Tekshirilmagan to'lovlar<small>${d.unaudited.length}</small></h2>
        ${d.unaudited.length ? table(cols, d.unaudited.map((p) => tr(p, `<button class="btn bad sm" data-act="pay-audit-bad" data-id="${p.id}">⚠️ Muammo</button>
          <button class="btn soft sm" data-act="pay-audit-ok" data-id="${p.id}">${icon("check", 16)} Tekshirildi</button>`))) : `<div class="card">${empty("shield", "Hammasi tekshirilgan")}</div>`}` : ""}`;
    }
    return `<h2 class="sec">Tasdiq kutayotganlar<small>${d.awaiting.length}</small></h2>
      ${d.awaiting.length ? d.awaiting.map((p) => row(p, `${p.has_proof ? `<button class="btn plain sm" data-act="pay-proof" data-id="${p.id}">🧾 Chek</button>` : ""}
        <button class="btn bad sm" data-act="pay-reject" data-id="${p.id}">Rad etish</button>
        <button class="btn ok sm" data-act="pay-confirm" data-id="${p.id}">${icon("check", 16)} Tasdiqlash</button>`)).join("") : `<div class="card">${empty("inbox", "Tasdiq kutayotgan to'lov yo'q")}</div>`}
      ${d.can_audit ? `<h2 class="sec">Tekshirilmagan to'lovlar<small>${d.unaudited.length}</small></h2>
      ${d.unaudited.length ? d.unaudited.map((p) => row(p, `<button class="btn bad sm" data-act="pay-audit-bad" data-id="${p.id}">⚠️ Muammo</button>
        <button class="btn soft sm" data-act="pay-audit-ok" data-id="${p.id}">${icon("check", 16)} Tekshirildi</button>`)).join("") : `<div class="card">${empty("shield", "Hammasi tekshirilgan")}</div>`}` : ""}`;
  },
};

// ================================================================== MOLIYA
function periodNav() {
  const p = S.period;
  const [y, m] = p.split("-").map(Number);
  const name = LOC.uz.months[m - 1];
  return `<div class="between card flat" style="flex-direction:row;padding:8px">
    <button class="icon-btn" data-act="period" data-d="-1" aria-label="Oldingi oy">${icon("chevL", 18)}</button>
    <b style="text-transform:capitalize">${esc(name)} ${y}</b>
    <button class="icon-btn" data-act="period" data-d="1" aria-label="Keyingi oy">${icon("chevR", 18)}</button></div>`;
}
SCREENS.dash = {
  load: () => api("finance?period=" + S.period),
  view(d) {
    const parts = [["Marketing " + d.marketing_pct + "%", d.marketing, "var(--violet)"], ["Tizim " + d.system_pct + "%", d.system, "var(--brand)"],
      ["O'qituvchilar", d.teacher, "var(--ok)"], ["Bonuslar", d.bonuses, "var(--gold)"], ["Administrator", d.admin, "var(--warn)"],
      ["Komissiya", d.fees, "var(--ink-3)"], ["Foyda", Math.max(d.profit, 0), "var(--teal)"]];
    const margin = d.gross ? Math.round((100 * d.profit) / d.gross) : 0;
    const R = d.risk, rt = R.high + R.medium + R.low || 1;
    const ret = d.retention;
    return `${periodNav()}
    <div class="split"><section class="hero">
      <div class="label">${icon("chart", 16)} Tushum · ${d.payments} to'lov</div>
      <div class="when num" style="font-size:2.1rem">${money(d.gross)}</div>
      <div class="meta"><span class="glass">Foyda ${money(d.profit)}</span><span class="glass">Marja ${margin}%</span>${d.unaudited ? `<span class="glass">⚠️ ${d.unaudited} tekshirilmagan</span>` : ""}</div>
      <div class="meta">${Object.entries(d.by_method).map(([k, v]) => `<span class="glass">${esc(k)}: ${money(v)}</span>`).join("")}</div>
    </section>
    <div class="card"><b>Cho'ntaklar</b>
      <div class="stack">${d.gross ? parts.filter(([, v]) => v > 0).map(([, v, c]) => `<i style="flex:${v};background:${c}"></i>`).join("") : '<i style="flex:1;background:var(--surface-2)"></i>'}</div>
      <div class="legend">${parts.map(([n, v, c]) => `<span><em style="background:${c}"></em>${esc(n)}<b>${money(v)}</b></span>`).join("")}</div></div></div>
    <div class="grid2 tiles">
      <div class="card stat"><span class="k">Faol o'quvchi</span><span class="v">${d.students.active}</span><span class="tiny">freeze ${d.students.frozen} · to'xtatilgan ${d.students.suspended}</span></div>
      <div class="card stat"><span class="k">Lidlar</span><span class="v">${d.students.leads}</span><span class="tiny">sinov va kutilayotgan</span></div>
      <div class="card stat"><span class="k">Retention</span><span class="v" style="color:${ret === null ? "var(--ink)" : ret >= d.retention_threshold ? "var(--ok)" : "var(--bad)"}">${ret === null ? "—" : ret + "%"}</span>
        <div class="bar"><i style="width:${ret || 0}%"></i></div><span class="tiny">chegara ${d.retention_threshold}%</span></div>
      <div class="card stat"><span class="k">Xavf</span><div class="stack" style="height:10px;margin:6px 0"><i style="flex:${R.high};background:var(--bad)"></i><i style="flex:${R.medium};background:var(--gold)"></i><i style="flex:${R.low || (rt === 1 ? 1 : 0)};background:var(--ok)"></i></div>
        <span class="tiny">🔴 ${R.high} · 🟡 ${R.medium} · 🟢 ${R.low}</span></div>
    </div>`;
  },
};

SCREENS.payroll = {
  load: () => api("payroll?period=" + S.period),
  view(d) {
    const total = d.rows.reduce((a, r) => a + r.amount, 0);
    const st = { draft: ["Qoralama", "grey"], approved: ["Tasdiqlangan", "brand"], paid: ["To'landi", "ok"] };
    return `${periodNav()}
    <div class="card"><div class="between"><div class="stat"><span class="k">Jami oylik · ${esc(d.period)}</span><span class="v">${money(total)}</span></div>${pill("gold", d.rows.length + " xodim")}</div>
      ${d.can_manage ? `<div class="btns"><button class="btn plain sm" data-act="payroll" data-a="close">${icon("refresh", 16)} Hisoblash</button>
        <button class="btn soft sm" data-act="payroll" data-a="approve">${icon("check", 16)} Tasdiqlash</button>
        <button class="btn ok sm" data-act="payroll" data-a="paid">💸 To'landi</button></div>` : ""}</div>
    ${d.rows.length && S.wide ? table(["Xodim", "Rol", ["Kutilmoqda", "r"], ["To'lanadi", "r"], "Holat"], d.rows.map((r) => `<tr>
      <td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(r.name))}</div><b>${esc(r.name)}</b></div></td><td>${esc(ROLE_NAMES[r.role] || r.role)}</td>
      <td class="r num">${r.pending ? `<span style="color:var(--warn)">${coins(r.pending)}</span>` : "—"}</td><td class="r num"><b>${money(r.amount)}</b></td>
      <td>${pill(st[r.status]?.[1] || "grey", st[r.status]?.[0] || r.status)}</td></tr>`))
    : d.rows.length ? `<div class="card"><div class="list">${d.rows.map((r) => `<div class="item">
      <div class="avatar" style="width:40px;height:40px;border-radius:12px;font-size:.85rem">${esc(initials(r.name))}</div>
      <div class="grow"><div class="t">${esc(r.name)}</div><div class="s">${esc(ROLE_NAMES[r.role] || r.role)}${r.pending ? ` · ⚠️ kutilmoqda ${coins(r.pending)}` : ""}</div></div>
      <div style="text-align:right"><div class="amt">${money(r.amount)}</div>${pill(st[r.status]?.[1] || "grey", st[r.status]?.[0] || r.status)}</div></div>`).join("")}</div></div>`
      : `<div class="card">${empty("coin", "Qoralama yo'q", d.can_manage ? "«Hisoblash» tugmasini bosing" : "")}</div>`}`;
  },
};

// ================================================================== AMALLAR
async function run(fn, okMsg) {
  try {
    const r = await fn();
    haptic("success");
    if (okMsg) toast(typeof okMsg === "function" ? okMsg(r) : okMsg);
    return r;
  } catch (e) {
    haptic("error");
    toast(e.message || "Xatolik");
    return null;
  }
}

const clashBox = (list) => `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow"><b>To'qnashuv</b>${(list || []).map((x) => `<div class="tiny" style="color:var(--ink)">${esc(x)}</div>`).join("")}</div></div>`;

function textSheet({ title, sub = "", placeholder = "", button, extra = "", onSubmit, input = "textarea" }) {
  openSheet(`<h3>${esc(title)}</h3>${sub ? `<div class="muted">${sub}</div>` : ""}
    ${input === "textarea" ? `<textarea class="input" id="sheet-text" placeholder="${esc(placeholder)}" maxlength="1000"></textarea>` : input}
    ${extra}<button class="btn primary block" data-act="sheet-submit">${esc(button)}</button>`);
  S.sheetSubmit = onSubmit;
}

// ------------------------------------------------------------------ rahbar: rollar bo'yicha kirish
const ACT_ROLES = [["teacher", "O'qituvchi"], ["student", "O'quvchi"], ["admin", "Admin"], ["sales", "Sotuv"], ["finance", "Moliya"], ["developer", "Dasturchi"]];
async function actSheet() {
  S.sel.actRole = S.sel.actRole || "teacher";
  const roles = await run(() => api("as/roles"));
  if (!roles) return;
  const count = Object.fromEntries(roles.roles.map((r) => [r.role, r.count]));
  openSheet(`<h3>${icon("eye", 20)} Rollar bo'yicha kirish</h3>
    <div class="muted">Tanlangan odam ko'rinishida ishlaysiz: uning menyulari, tugmalari va ma'lumotlari. Bot, ilova va panel — hammasida. Har bir amal jurnalda siz nomingizdan ham yoziladi.</div>
    <div class="chips" id="act-roles">${ACT_ROLES.map(([k, n]) => `<button class="chip" data-act="act-role" data-v="${k}" aria-pressed="${S.sel.actRole === k}">${n}<span class="n">${count[k] ?? 0}</span></button>`).join("")}</div>
    <input class="input" id="act-q" type="search" placeholder="Ism yoki ID…" data-input="act-search">
    <div id="act-list" class="list" style="max-height:46vh;overflow:auto">${skeleton()}</div>
    ${S.me.acting ? `<button class="btn soft block" data-act="act-exit">${icon("logout", 18)} O'z rejimimga qaytish</button>` : ""}`);
  actList();
}
async function actList() {
  const q = $("#act-q")?.value || "";
  let d;
  try { d = await api(`as/people?role=${S.sel.actRole}&q=${encodeURIComponent(q)}`); } catch (e) { return toast(e.message); }
  const box = $("#act-list");
  if (!box) return;
  box.innerHTML = d.people.length ? d.people.map((p) => `<button class="method" data-act="act-pick" data-id="${p.id}" style="margin-bottom:8px">
      <div class="avatar xs">${esc(initials(p.name))}</div><div class="grow"><b>${esc(p.name)}</b> <span class="tiny">#${p.id}</span>
      <div class="tiny">${esc([p.extra, p.status ? STATUS_UZ[p.status] || p.status : "", p.in_bot ? "" : "botga kirmagan"].filter(Boolean).join(" · ") || "—")}</div></div>${icon("eye", 18)}</button>`).join("")
    : empty("users", "Bu rolda hali hech kim yo'q", "Xodimni botda /invite bilan qo'shing");
}
async function restart(tab) {
  S.me = await api("me");
  S.data = {}; S.badges = {}; S.filter = {}; S.lang = S.me.user.lang || "uz"; S.tz = S.me.user.tz || "Asia/Tashkent";
  closeSheet(true);
  const tabs = navNow().map((x) => x.id);
  go(tab && tabs.includes(tab) ? tab : tabs[0]);
}

// ------------------------------------------------------------------ o'quvchi kartasi: o'qituvchi biriktirish
async function studentSheet(id) {
  const d = await run(() => api(`students/${id}`));
  if (!d) return;
  const e = d.enrollment;
  S.sel.asg = { id: d.id, teacher: e?.teacher_id || null, days: e ? e.days : 3, needDays: !e };
  const teachers = d.teachers.map((x) => `<button class="method" data-act="asg-teacher" data-id="${x.id}" aria-pressed="${x.id === S.sel.asg.teacher}" style="margin-bottom:8px">
      <div class="avatar xs">${esc(initials(x.name))}</div><div class="grow"><b>${esc(x.name)}</b><div class="tiny">${x.load} o'quvchi${x.shift ? " · " + esc(x.shift) : ""}</div></div>
      ${x.id === e?.teacher_id ? pill("ok", "hozirgi") : ""}</button>`).join("");
  openSheet(`<h3>${esc(d.name)} <span class="tiny">#${d.id}</span></h3>
    <div class="muted">${esc([d.course || "kurs ko'rsatilmagan", d.level, STATUS_UZ[d.status] || d.status].filter(Boolean).join(" · "))}${d.phone ? ` · <a href="tel:${esc(d.phone)}">${esc(d.phone)}</a>` : ""}</div>
    <div class="card" style="margin:12px 0">
      <div class="between"><span class="tiny">O'qituvchi</span>${e?.teacher ? `<b>${esc(e.teacher)}</b>` : pill("bad", "biriktirilmagan")}</div>
      <div class="between"><span class="tiny">Jadval</span><b>${esc(e?.schedule || "—")}</b></div>
      ${e ? `<div class="between"><span class="tiny">Haftasiga</span><b>${e.days} kun</b></div><div class="between"><span class="tiny">Qolgan darslar</span><b>${e.balance}</b></div>` : `<div class="tiny">Paket hali yo'q — biriktirsangiz yozilish ochiladi, to'lov keyin.</div>`}
    </div>
    ${d.can_assign ? `${d.teachers.length ? `<div class="field"><label>${e?.teacher_id ? "O'qituvchini almashtirish" : "O'qituvchini tanlang"}</label>${teachers}</div>` : `<div class="banner">${icon("alert", 18)}<div class="grow">O'qituvchi yo'q — botda /invite → O'qituvchi bilan qo'shing</div></div>`}
      ${!e ? `<div class="field"><label>Haftasiga necha kun</label><div class="seg" id="asg-days">${[1, 2, 3, 4, 5, 6].map((n) => `<button data-act="asg-days" data-v="${n}" aria-pressed="${n === S.sel.asg.days}">${n}</button>`).join("")}</div></div>` : ""}
      ${!d.has_course && !e ? `<div class="banner bad">${icon("alert", 18)}<div class="grow">Kursi ko'rsatilmagan — lid yaratishda kursni tanlang</div></div>` : ""}
      <div id="asg-err"></div>
      ${d.teachers.length ? `<button class="btn primary block" data-act="asg-save">${icon("check", 18)} ${e?.teacher_id ? "Almashtirish" : "Biriktirish"}</button>` : ""}`
      : e?.teacher_id ? "" : `<div class="tiny">O'qituvchini administrator, moliya yoki rahbar biriktiradi.</div>`}
    <div class="btns" style="margin-top:10px">
      ${e?.teacher_id && d.can_schedule ? `<button class="btn soft" data-act="enr-schedule" data-id="${e.id}">${icon("calendar", 18)} ${e.schedule ? "Jadvalni o'zgartirish" : "Jadval tuzish"}</button>` : ""}
      ${d.can_act ? `<button class="btn plain" data-act="act-pick" data-id="${d.id}">${icon("eye", 18)} Uning ko'zi bilan</button>` : ""}
    </div>`);
}

const A = {
  tab: (el) => { if (S.sheet) closeSheet(true); go(el.dataset.tab); },
  "act-open": () => actSheet(),
  "act-switch": () => actSheet(),
  "act-role": (el) => {
    S.sel.actRole = el.dataset.v;
    document.querySelectorAll("#act-roles .chip").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.sel.actRole)));
    haptic("select");
    actList();
  },
  "act-pick": async (el) => {
    if (!(await run(() => api("as", { method: "POST", body: { id: +el.dataset.id } })))) return;
    await restart();
    toast(`👁 ${S.me.acting?.name || ""} ko'rinishi`);
  },
  "act-exit": async () => {
    if (!(await run(() => api("as", { method: "POST", body: { id: null } })))) return;
    await restart();
    toast("↩️ O'z rejimingizga qaytdingiz");
  },
  "st-open": (el) => studentSheet(+el.dataset.id),
  "asg-teacher": (el) => {
    S.sel.asg.teacher = +el.dataset.id;
    el.parentElement.querySelectorAll('[data-act="asg-teacher"]').forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.id === S.sel.asg.teacher)));
    haptic("select");
  },
  "asg-days": (el) => {
    S.sel.asg.days = +el.dataset.v;
    document.querySelectorAll("#asg-days button").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.v === S.sel.asg.days)));
    haptic("select");
  },
  "asg-save": async () => {
    const a = S.sel.asg;
    if (!a.teacher) { $("#asg-err").innerHTML = `<div class="banner bad">${icon("alert", 18)}<div class="grow">O'qituvchini tanlang</div></div>`; return haptic("error"); }
    const r = await run(() => api(`students/${a.id}/teacher`, { method: "POST", body: { teacher_id: a.teacher, days: a.needDays ? a.days : null } }),
      (x) => `✅ ${x.teacher} biriktirildi${x.moved ? ` · ${x.moved} dars o'tkazildi` : ""}`);
    if (!r) return;
    if (S.tab === "students" || S.tab === "leads") load(S.tab, true);
    if (r.needs_schedule && ["admin", "owner"].includes(S.me.user.role)) return A["enr-schedule"]({ dataset: { id: r.enrollment_id } });
    studentSheet(a.id);
  },
  refresh: () => { haptic("light"); load(S.tab); },
  "close-sheet": () => closeSheet(),
  "open-url": (el) => openLink(el.dataset.url),
  filter: (el) => { S.filter[el.dataset.k] = el.dataset.v; haptic("select"); render(); },
  sel: (el) => { const v = el.dataset.v; S.sel[el.dataset.k] = /^\d+$/.test(v) ? +v : v; haptic("select"); render(); },
  period: (el) => {
    const [y, m] = S.period.split("-").map(Number);
    const d = new Date(Date.UTC(y, m - 1 + Number(el.dataset.d), 1));
    S.period = `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}`;
    haptic("select");
    load(S.tab);
  },
  lang: async (el) => {
    S.lang = el.dataset.v;
    S.me.user.lang = S.lang;
    render();
    await run(() => api("me/lang", { method: "POST", body: { lang: S.lang } }), t("saved"));
  },
  "sheet-submit": async () => { if (S.sheetSubmit) await S.sheetSubmit(); },

  // ---- o'quvchi
  "st-lesson": (el) => {
    const h = S.data.schedule || S.data.home;
    const l = [...(h?.upcoming || []), ...(h?.recent || [])].find((x) => x.id === +el.dataset.id);
    if (!l) return;
    const future = l.status === "scheduled" && minsUntil(l.starts_at) > 0;
    openSheet(`<h3>${esc(fmtDate(l.starts_at))}</h3>
      <div class="card flat"><div class="between"><span class="muted">${esc(t("lesson"))}</span><b>${fmtTime(l.starts_at)} ${esc(tzAbbr(l.starts_at))}</b></div>
      <div class="between"><span class="muted">${esc(t("with_teacher"))}</span><b>${esc(l.teacher)}</b></div>
      <div class="between"><span class="muted">Status</span>${lessonPill(l.status)}</div></div>
      ${l.join_url ? `<button class="btn primary block" data-act="open-url" data-url="${esc(l.join_url)}">${icon("video", 18)} ${esc(t("join"))}</button>` : ""}
      ${future && l.kind !== "trial" ? `<button class="btn soft block" data-act="st-resched" data-id="${l.id}">${icon("swap", 18)} ${esc(t("reschedule"))}</button>` : ""}`);
  },
  "st-resched-list": () => {
    const h = S.data.home || S.data.schedule;
    const list = (h?.upcoming || []).filter((l) => l.status === "scheduled" && l.kind !== "trial" && minsUntil(l.starts_at) > 0).slice(0, 6);
    if (!list.length) return toast(t("no_lessons"));
    openSheet(`<h3>${esc(t("reschedule"))}</h3><div class="list">${list.map((l) => `<button class="method" data-act="st-resched" data-id="${l.id}" style="margin-bottom:8px">
      <span class="ic brand" style="width:40px;height:40px;border-radius:12px;display:grid;place-items:center">${icon("calendar")}</span>
      <span class="grow"><b>${esc(relDay(l.starts_at))}</b><div class="tiny">${fmtTime(l.starts_at)} · ${esc(l.teacher)}</div></span>${icon("chevR", 18)}</button>`).join("")}</div>`);
  },
  "st-resched": (el) => {
    const id = +el.dataset.id;
    textSheet({ title: t("reschedule"), placeholder: t("wish_ph"), button: t("send"), async onSubmit() {
      const wish = $("#sheet-text").value.trim();
      if (!wish) return toast(t("wish_ph"));
      const r = await run(() => api("student/reschedule", { method: "POST", body: { lesson_id: id, wish } }));
      if (!r) return;
      if (r.ok) { closeSheet(true); toast(t("resched_sent")); haptic("success"); return; }
      if (r.reason === "limit") { closeSheet(true); return toast(t("limit")); }
      if (r.reason === "too_late") {
        openSheet(`<h3>${esc(t("reschedule"))}</h3><div class="banner bad"><span>${icon("alert", 20)}</span><div class="grow">${esc(t("too_late", { h: S.me.policy.resched_hours }))}</div></div>
          <button class="btn bad block" data-act="st-skip" data-id="${id}">${esc(t("skip"))}</button>
          <button class="btn plain block" data-act="close-sheet">${esc(t("cancel"))}</button>`);
      }
    } });
  },
  "st-skip": async (el) => {
    if (!(await confirmDialog(t("skip_confirm")))) return;
    const r = await run(() => api("student/skip", { method: "POST", body: { lesson_id: +el.dataset.id } }), t("skip_done"));
    if (r) { closeSheet(true); load(S.tab, true); }
  },
  "st-absent": async (el) => {
    const r = await run(() => api("student/absent", { method: "POST", body: { lesson_id: +el.dataset.id } }));
    if (!r) return;
    toast(r.result === "too_early" ? t("too_early", { n: S.me.policy.teacher_absent_after }) : t("absent_sent"));
    load(S.tab, true);
  },
  "st-freeze": () => {
    textSheet({ title: t("freeze"), sub: esc(t("freeze_days", { n: S.me.policy.freeze_max_days })), button: t("send"),
      input: `<input class="input" id="sheet-days" type="number" inputmode="numeric" min="1" max="${S.me.policy.freeze_max_days}" value="7">
        <textarea class="input" id="sheet-text" placeholder="${esc(t("freeze_reason"))}" maxlength="300"></textarea>`,
      async onSubmit() {
        const days = +$("#sheet-days").value, reason = $("#sheet-text").value.trim();
        if (!days || !reason) return toast(t("freeze_reason"));
        const r = await run(() => api("student/freeze", { method: "POST", body: { days, reason } }));
        if (!r) return;
        closeSheet(true);
        toast(r.ok ? t("freeze_sent") : "⛔️ " + r.reason);
      } });
  },
  "st-help": () => textSheet({ title: t("help"), placeholder: t("help_ph"), button: t("send"), async onSubmit() {
    const text = $("#sheet-text").value.trim();
    if (!text) return;
    const r = await run(() => api("student/help", { method: "POST", body: { text } }));
    if (r) { closeSheet(true); toast(t("help_sent", { n: r.ticket_id })); }
  } }),
  "st-msg": () => textSheet({ title: t("write_teacher"), placeholder: t("msg_ph"), button: t("send"), async onSubmit() {
    const text = $("#sheet-text").value.trim();
    if (!text) return;
    const r = await run(() => api("student/message", { method: "POST", body: { text } }));
    if (r) { closeSheet(true); toast(r.masked ? t("msg_masked") : t("msg_sent")); }
  } }),
  "st-rate": (el) => {
    S.sel.rate = 0;
    const lessonId = +el.dataset.id;
    openSheet(`<h3>${esc(t("rate"))}</h3><div class="muted">${esc(t("rate_s"))}</div>
      <div class="stars">${[1, 2, 3, 4, 5].map((n) => `<button data-act="rate-pick" data-v="${n}" aria-pressed="false" aria-label="${n}">★</button>`).join("")}</div>
      <textarea class="input" id="sheet-text" placeholder="${esc(t("comment_ph"))}" maxlength="1000"></textarea>
      <button class="btn primary block" data-act="sheet-submit">${esc(t("send"))}</button>`);
    S.sheetSubmit = async () => {
      if (!S.sel.rate) return haptic("warning");
      const r = await run(() => api("student/feedback", { method: "POST", body: { lesson_id: lessonId, score: S.sel.rate, comment: $("#sheet-text").value.trim() } }), "🙏");
      if (r) { closeSheet(true); load("home", true); }
    };
  },
  "rate-pick": (el) => {
    S.sel.rate = +el.dataset.v;
    document.querySelectorAll(".stars button").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.v <= S.sel.rate)));
    haptic("select");
  },
  "st-pay": async () => {
    const d = S.data.pay;
    if (!d?.plans) return;
    const body = d.plans.installment ? { installment_id: d.plans.installment.id, method: S.sel.method } : { months: S.sel.months, method: S.sel.method };
    const r = await run(() => api("student/pay", { method: "POST", body }));
    if (!r) return;
    if (r.method === "stripe" && r.url) { openLink(r.url); load("pay", true); return; }
    const amount = r.method === "uzs" ? `${uzs(r.amount_uzs)} (${money(r.amount)})` : money(r.amount);
    openSheet(`<h3>${esc(r.method === "zelle" ? t("zelle") : t("uzs"))}</h3>
      <div class="card flat"><div class="between"><span class="muted">${esc(t("amount"))}</span><b class="num" style="font-size:1.2rem">${esc(amount)}</b></div>
      ${r.pct ? `<div class="between"><span class="muted">−${r.pct}%</span>${pill("gold", t("k_" + r.kind))}</div>` : ""}</div>
      <div class="copy"><code>${esc(r.details || "")}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.details || "")}">${icon("copy", 16)}</button></div>
      <div class="banner brand"><span>${icon("inbox", 20)}</span><div class="grow tiny" style="color:var(--ink)">${esc(t("receipt_s"))}${r.expires_at ? "<br>" + esc(t("link_until", { t: fmtDate(r.expires_at, false) + " " + fmtTime(r.expires_at) })) : ""}</div></div>
      <button class="btn primary block" data-act="close-app">${icon("share", 18)} ${esc(t("send_receipt"))}</button>`);
  },
  copy: (el) => copyText(el.dataset.v),
  "close-app": () => { try { tg?.close(); } catch (_) { closeSheet(); } },

  // ---- o'qituvchi
  "tc-lesson": (el) => {
    const l = (S.data.today?.lessons || []).find((x) => x.id === +el.dataset.id);
    if (!l) return;
    openSheet(`<h3>${esc(l.student)}</h3>
      <div class="card flat"><div class="between"><span class="muted">Vaqt</span><b>${esc(relDay(l.starts_at))}, ${fmtTime(l.starts_at)}</b></div>
      <div class="between"><span class="muted">Turi</span><b>${esc(l.kind === "trial" ? "Sinov darsi" : l.kind === "makeup" ? "Qayta dars" : "Dars")}</b></div>
      <div class="between"><span class="muted">Holat</span>${lessonPill(l.status)}</div>
      ${l.level ? `<div class="between"><span class="muted">Daraja</span><b>${esc(l.level)}</b></div>` : ""}
      ${l.goal ? `<div class="between"><span class="muted">Maqsad</span><b>${esc(l.goal)}</b></div>` : ""}
      ${l.late_min ? `<div class="between"><span class="muted">Kechikish</span><b style="color:var(--bad)">${l.late_min} daq</b></div>` : ""}</div>
      ${teacherActions(l)}
      <div class="btns">${S.me.user.role === "teacher" ? `<button class="btn plain" data-act="tc-msg" data-id="${l.student_id}" data-name="${esc(l.student)}">${icon("msg", 18)} Yozish</button>` : ""}
      ${l.status === "scheduled" && minsUntil(l.starts_at) > 0 && S.me.user.role === "teacher" ? `<button class="btn plain" data-act="tc-resched" data-id="${l.id}">${icon("swap", 18)} Ko'chirish</button>` : ""}</div>`);
  },
  "tc-do": async (el) => {
    const a = el.dataset.a;
    if (a === "noshow" && !(await confirmDialog("O'quvchi darsga kelmadi deb belgilaysizmi? Administratorga xabar boradi."))) return;
    const r = await run(() => api(`teacher/lessons/${el.dataset.id}/${a}`, { method: "POST" }));
    if (!r) return;
    const msg = { ok: { start: "▶️ Dars boshlandi", finish: "✅ Dars yozildi", noshow: "Administratorga xabar berildi" }[a], too_early: a === "noshow" ? "O'quvchini 15 daqiqa kuting" : "Hali erta", bad_status: "Holat mos emas" }[r.result];
    toast(r.result === "ok" && a === "start" && r.lesson.late_min > (S.data.today?.late_grace ?? 3) ? `▶️ Boshlandi · kechikish ${r.lesson.late_min} daq` : msg);
    closeSheet(true);
    load("today", true);
  },
  "tc-resched": (el) => {
    const id = +el.dataset.id;
    textSheet({ title: "Ko'chirish so'rovi", sub: "Sabab va taklif qilinadigan vaqtni yozing. 12 soatdan kam qolgan bo'lsa jarima bo'ladi.", placeholder: "Masalan: kasalman, ertaga 19:00 qulay", button: "Yuborish", async onSubmit() {
      const wish = $("#sheet-text").value.trim();
      if (!wish) return;
      const r = await run(() => api(`teacher/lessons/${id}/reschedule`, { method: "POST", body: { wish } }));
      if (r) { closeSheet(true); toast(r.fine ? `So'rov №${r.id} yuborildi · jarima $${(r.fine / 100).toFixed(2)}` : `So'rov №${r.id} yuborildi`); }
    } });
  },
  "tc-msg": (el) => {
    const sid = +el.dataset.id;
    textSheet({ title: el.dataset.name, sub: "Xabar bot orqali yetkaziladi. Kontakt ma'lumotlari yashiriladi.", placeholder: "Xabar…", button: "Yuborish", async onSubmit() {
      const text = $("#sheet-text").value.trim();
      if (!text) return;
      const r = await run(() => api("teacher/message", { method: "POST", body: { student_id: sid, text } }));
      if (r) { closeSheet(true); toast(!r.ok ? "O'quvchi botga kirmagan" : r.masked ? "Yuborildi · kontakt yashirildi ⚠️" : "Yuborildi"); }
    } });
  },

  // ---- vazifalar
  "task-ack": async (el) => { if (await run(() => api(`tasks/${el.dataset.id}/ack`, { method: "POST" }), "👀 Qabul qilindi")) load("tasks", true); },
  "task-done": (el) => {
    const id = el.dataset.id;
    const task = (S.data.tasks?.tasks || []).find((x) => String(x.id) === id);
    textSheet({ title: "Bajarildi", sub: esc(task?.title || ""), placeholder: "Qisqa izoh: nima qilindi?", button: "Yakunlash", async onSubmit() {
      const r = await run(() => api(`tasks/${id}/done`, { method: "POST", body: { comment: $("#sheet-text").value.trim() } }));
      if (r) { closeSheet(true); toast(r.late ? "✅ Bajarildi (muddatdan kech)" : "✅ Bajarildi"); load("tasks", true); }
    } });
  },
  "task-new": () => {
    S.sel.taskRole = "admin";
    const roles = [["admin", "Administrator"], ["sales", "Sotuv"], ["finance", "Moliya"], ["teacher", "O'qituvchi"]];
    textSheet({ title: "Yangi vazifa", placeholder: "Nima qilish kerak?", button: "Qo'shish",
      extra: `<div class="seg" id="role-seg">${roles.map(([k, n]) => `<button data-act="task-role" data-v="${k}" aria-pressed="${k === "admin"}">${n}</button>`).join("")}</div><div class="tiny">Muddat: 3 soat</div>`,
      async onSubmit() {
        const title = $("#sheet-text").value.trim();
        if (!title) return;
        const r = await run(() => api("tasks", { method: "POST", body: { title, role: S.sel.taskRole } }), (x) => `✅ Vazifa #${x.id} qo'shildi`);
        if (r) { closeSheet(true); load("tasks", true); }
      } });
  },
  "task-role": (el) => {
    S.sel.taskRole = el.dataset.v;
    document.querySelectorAll("#role-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.sel.taskRole)));
    haptic("select");
  },

  // ---- administrator
  "verify-all": async () => {
    if (!(await confirmDialog("Barcha yozuvsiz darslar o'tilgan deb tasdiqlansinmi?"))) return;
    if (await run(() => api("admin/verify", { method: "POST", body: { all: true } }), (r) => `✅ ${r.verified} ta tasdiqlandi`)) load("verify", true);
  },
  "verify-one": async (el) => { if (await run(() => api("admin/verify", { method: "POST", body: { ids: [+el.dataset.id] } }), "✅")) load("verify", true); },

  // ---- sotuv
  "lead-new": () => {
    const m = S.meta || { courses: [], states: [] };
    S.sel.leadLang = "uz";
    openSheet(`<h3>Yangi lid</h3>
      <div class="field"><label for="ld-name">FIO</label><input class="input" id="ld-name" autocomplete="off" placeholder="Ali Valiyev"></div>
      <div class="grid2"><div class="field"><label for="ld-state">Shtat</label><select class="input" id="ld-state">${m.states.map((s) => `<option ${s === "NY" ? "selected" : ""}>${s}</option>`).join("")}</select></div>
        <div class="field"><label for="ld-course">Kurs</label><select class="input" id="ld-course">${m.courses.map((c) => `<option value="${c.id}">${esc(c.name)} · ${money(c.price)}</option>`).join("")}</select></div></div>
      <div class="field"><label for="ld-prof">Kasbi</label><input class="input" id="ld-prof" placeholder="truck driver"></div>
      <div class="field"><label for="ld-goal">Maqsadi</label><input class="input" id="ld-goal" placeholder="CDL imtihoni"></div>
      <div class="grid2"><div class="field"><label for="ld-phone">Telefon</label><input class="input" id="ld-phone" type="tel" placeholder="+1 917 …"></div>
        <div class="field"><label for="ld-tg">Telegram</label><input class="input" id="ld-tg" placeholder="@username"></div></div>
      <div class="field"><label>O'quvchi tili</label><div class="seg" id="lang-seg">${[["uz", "O'zbekcha"], ["ru", "Русский"], ["en", "English"]].map(([k, n]) => `<button data-act="lead-lang" data-v="${k}" aria-pressed="${k === "uz"}">${n}</button>`).join("")}</div></div>
      <button class="btn primary block" data-act="sheet-submit">Lid yaratish</button>`);
    S.sheetSubmit = async () => {
      const v = (id) => $("#" + id).value.trim();
      if (!v("ld-name")) return toast("FIO kiriting");
      const r = await run(() => api("sales/leads", { method: "POST", body: { name: v("ld-name"), state: v("ld-state"), course_id: +v("ld-course"),
        profession: v("ld-prof"), goal: v("ld-goal"), phone: v("ld-phone"), tg: v("ld-tg"), lang: S.sel.leadLang } }));
      if (!r) return;
      openSheet(`<div class="empty" style="padding:8px"><div class="ic" style="background:var(--ok-soft);color:var(--ok)">${icon("check", 28)}</div><b>Lid #${r.id} yaratildi</b><span class="tiny">Vaqt zonasi: ${esc(r.tz)}</span></div>
        <div class="field"><label>Shaxsiy havola (14 kun, bir marta)</label><div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}">${icon("copy", 16)}</button></div></div>
        <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Havolani yuborish</button>
        <div class="tiny">Keyingi qadam: botda <code>/trial ${r.id}</code></div>`);
      load("leads", true);
    };
  },
  "lead-lang": (el) => {
    S.sel.leadLang = el.dataset.v;
    document.querySelectorAll("#lang-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.sel.leadLang)));
  },
  share: (el) => {
    const url = "https://t.me/share/url?url=" + encodeURIComponent(el.dataset.v) + "&text=" + encodeURIComponent("Lisan Academy botiga kirish uchun shaxsiy havola");
    if (tg?.openTelegramLink) tg.openTelegramLink(url); else openLink(url);
  },


  // ---- sotuv: sinov, to'lovga o'tkazish, havola
  "lead-invite": async (el) => {
    const r = await run(() => api(`sales/leads/${el.dataset.id}/invite`, { method: "POST" }));
    if (!r) return;
    openSheet(`<h3>Shaxsiy havola</h3><div class="tiny">14 kun amal qiladi, bir marta ishlaydi</div>
      <div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}">${icon("copy", 16)}</button></div>
      <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Yuborish</button>`);
  },
  "lead-trial": async (el) => {
    const lead = (S.data.leads?.leads || []).find((x) => x.id === +el.dataset.id);
    const m = S.meta || (S.meta = await api("meta"));
    if (!lead) return;
    const tomorrow = new Date(Date.now() + 864e5);
    const def = `${tomorrow.getFullYear()}-${pad(tomorrow.getMonth() + 1)}-${pad(tomorrow.getDate())}T19:00`;
    openSheet(`<h3>Sinov darsi · ${esc(lead.name)}</h3>
      <div class="field"><label for="tr-teacher">O'qituvchi</label><select class="input" id="tr-teacher">${m.teachers.map((x) => `<option value="${x.id}">${esc(x.name)}${x.shift ? " · " + esc(x.shift) : ""}</option>`).join("")}</select></div>
      <div class="field"><label for="tr-at">Vaqt — o'quvchi zonasida (${esc(lead.state || "")})</label><input class="input" id="tr-at" type="datetime-local" value="${def}"></div>
      <div class="tiny">O'quvchi «Roziman» ni bosmaguncha dars havolasi yuborilmaydi.</div>
      <div id="tr-err"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("calendar", 18)} Belgilash</button>`);
    S.sheetSubmit = async () => {
      const r = await run(() => api(`sales/leads/${lead.id}/trial`, { method: "POST", body: { teacher_id: +$("#tr-teacher").value, at: $("#tr-at").value } }));
      if (!r) return;
      if (!r.ok) { $("#tr-err").innerHTML = clashBox(r.clash); haptic("error"); return; }
      closeSheet(true); toast("✅ Sinov belgilandi"); load("leads", true);
    };
  },
  "lead-enroll": (el) => {
    const lead = (S.data.leads?.leads || []).find((x) => x.id === +el.dataset.id);
    if (!lead) return;
    S.sel.days = 3;
    openSheet(`<h3>To'lovga o'tkazish · ${esc(lead.name)}</h3>
      <div class="field"><label>Haftasiga necha kun?</label><div class="seg" id="days-seg">${[2, 3, 4, 5].map((n) => `<button data-act="days-pick" data-v="${n}" aria-pressed="${n === 3}">${n} kun</button>`).join("")}</div></div>
      <div class="tiny">O'quvchiga botda to'lov taklifi boradi, u o'zi paketni tanlab to'laydi. Chegirma to'lov boshlangan vaqtga qotadi.</div>
      <div id="en-res"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("card", 18)} Taklif yuborish</button>`);
    S.sheetSubmit = async () => {
      const r = await run(() => api(`sales/leads/${lead.id}/enroll`, { method: "POST", body: { days: S.sel.days } }), "✅ O'quvchiga yuborildi");
      if (!r) return;
      $("#en-res").innerHTML = `<div class="card flat"><b>${esc(r.teacher || "O'qituvchi keyin biriktiriladi")}</b>${r.quotes.map((q) => `<div class="between"><span>${q.months} oy · ${q.lessons} dars</span><span><b class="num">${money(q.total)}</b>${q.pct ? " " + pill("gold", "−" + q.pct + "%") : ""}</span></div>`).join("")}</div>`;
      load("leads", true);
    };
  },
  "days-pick": (el) => {
    S.sel.days = +el.dataset.v;
    document.querySelectorAll("#days-seg button").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.v === S.sel.days)));
    haptic("select");
  },

  // ---- administrator: jadval va ko'chirish
  "enr-schedule": async (el) => {
    const e = await run(() => api(`admin/enrollments/${el.dataset.id}`));
    if (!e) return;
    const WD = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];
    const cur = {};
    (e.schedule || "").split(",").map((x) => x.trim().split(" ")).forEach(([d, tm]) => { if (WD.includes(d)) cur[d] = tm; });
    S.sel.wd = Object.keys(cur).length ? cur : {};
    const rows = () => WD.filter((d) => S.sel.wd[d] !== undefined).map((d) => `<div class="time-row"><b>${d}</b><input class="input" type="time" data-wd="${d}" value="${S.sel.wd[d] || "19:00"}"></div>`).join("");
    openSheet(`<h3>Jadval · ${esc(e.student)}</h3>
      <div class="tiny">${esc(e.course)} · haftasiga ${e.days} kun · vaqt <b>o'quvchi zonasida (${esc(e.tz)})</b></div>
      <div class="field"><label for="sc-teacher">O'qituvchi</label><select class="input" id="sc-teacher">${e.teachers.map((x) => `<option value="${x.id}" ${x.id === e.teacher_id ? "selected" : ""}>${esc(x.name)}${x.shift ? " · " + esc(x.shift) : ""}</option>`).join("")}</select></div>
      <div class="field"><label>Kunlar</label><div class="wd-pick">${WD.map((d) => `<button data-act="wd-pick" data-v="${d}" aria-pressed="${S.sel.wd[d] !== undefined}">${d}</button>`).join("")}</div></div>
      <div id="wd-rows" class="field">${rows()}</div>
      <div id="sc-err"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`);
    S.renderWd = () => { $("#wd-rows").innerHTML = rows(); };
    S.sheetSubmit = async () => {
      document.querySelectorAll("#wd-rows input[data-wd]").forEach((i) => { S.sel.wd[i.dataset.wd] = i.value; });
      const days = WD.filter((d) => S.sel.wd[d] !== undefined);
      if (days.length !== e.days) { $("#sc-err").innerHTML = `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow">${e.days} kun tanlang (hozir ${days.length})</div></div>`; return haptic("error"); }
      const schedule = days.map((d) => `${d} ${S.sel.wd[d] || "19:00"}`).join(", ");
      const r = await run(() => api(`admin/enrollments/${e.id}/schedule`, { method: "POST", body: { schedule, teacher_id: +$("#sc-teacher").value } }));
      if (!r) return;
      if (!r.ok) { $("#sc-err").innerHTML = clashBox(r.clash); return haptic("error"); }
      closeSheet(true); toast(`✅ Jadval: ${r.schedule}`); load("tasks", true);
    };
  },
  "wd-pick": (el) => {
    document.querySelectorAll("#wd-rows input[data-wd]").forEach((i) => { S.sel.wd[i.dataset.wd] = i.value; });
    const d = el.dataset.v;
    if (S.sel.wd[d] !== undefined) delete S.sel.wd[d]; else S.sel.wd[d] = "19:00";
    el.setAttribute("aria-pressed", String(S.sel.wd[d] !== undefined));
    S.renderWd?.();
    haptic("select");
  },
  "resched-open": async (el) => {
    const r = await run(() => api(`admin/reschedules/${el.dataset.id}`));
    if (!r) return;
    S.sel.zone = "student";
    const stTime = new Intl.DateTimeFormat("ru-RU", { timeZone: r.student_tz, day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(r.starts_at));
    const tkTime = new Intl.DateTimeFormat("ru-RU", { timeZone: "Asia/Tashkent", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(r.starts_at));
    openSheet(`<h3>Yangi vaqt · ${esc(r.student)}</h3>
      <div class="card flat"><div class="between"><span class="muted">Hozirgi dars</span><b>${esc(stTime)} <span class="tiny">o'quvchi</span></b></div>
        <div class="between"><span class="muted"></span><b>${esc(tkTime)} <span class="tiny">Toshkent</span></b></div>
        <div class="between"><span class="muted">O'qituvchi</span><b>${esc(r.teacher)}</b></div>
        ${r.wish ? `<div><span class="muted">Istak:</span> ${esc(r.wish)}</div>` : ""}
        ${r.fine ? `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow">Tasdiqlansa o'qituvchiga $${(r.fine / 100).toFixed(2)} jarima</div></div>` : ""}</div>
      ${r.status !== "open" ? `<div class="banner brand"><div class="grow">So'rov allaqachon hal qilingan</div></div>` : `
      <div class="field"><label>Qaysi zonada kiritasiz?</label><div class="seg" id="zone-seg"><button data-act="zone-pick" data-v="student" aria-pressed="true">O'quvchi (${esc(r.student_tz.split("/")[1] || r.student_tz)})</button><button data-act="zone-pick" data-v="tashkent" aria-pressed="false">Toshkent</button></div></div>
      <div class="field"><label for="mv-at">Yangi vaqt</label><input class="input" id="mv-at" type="datetime-local"></div>
      <div id="mv-err"></div>
      <div class="btns"><button class="btn bad" data-act="resched-reject" data-id="${r.id}">Rad etish</button><button class="btn primary" data-act="sheet-submit">${icon("check", 18)} Ko'chirish</button></div>`}`);
    S.sheetSubmit = async () => {
      if (!$("#mv-at").value) return haptic("warning");
      const x = await run(() => api(`admin/reschedules/${r.id}/move`, { method: "POST", body: { at: $("#mv-at").value, zone: S.sel.zone } }));
      if (!x) return;
      if (!x.ok) { $("#mv-err").innerHTML = clashBox(x.clash); return haptic("error"); }
      closeSheet(true); toast("✅ Dars ko'chirildi, ikkalasiga xabar ketdi"); load("tasks", true);
    };
  },
  "ticket-answer": (el) => {
    const id = el.dataset.id;
    textSheet({ title: `Murojaat №${id}`, sub: "Javob o'quvchiga bot orqali boradi, SLA soati to'xtaydi.", placeholder: "Javobingiz…", button: "Yuborish", async onSubmit() {
      const text = $("#sheet-text").value.trim();
      if (!text) return;
      if (await run(() => api(`tickets/${id}/answer`, { method: "POST", body: { text } }), "✅ Javob yuborildi")) { closeSheet(true); load("tasks", true); }
    } });
  },
  "zone-pick": (el) => {
    S.sel.zone = el.dataset.v;
    document.querySelectorAll("#zone-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.sel.zone)));
  },
  "resched-reject": async (el) => {
    if (!(await confirmDialog("So'rov rad etilsinmi? So'ragan odamga xabar boradi."))) return;
    if (await run(() => api(`admin/reschedules/${el.dataset.id}/reject`, { method: "POST" }), "Rad etildi")) { closeSheet(true); load("tasks", true); }
  },

  // ---- to'lovlar
  "pay-confirm": async (el) => {
    if (!(await confirmDialog(`#${el.dataset.id} to'lovni tasdiqlaysizmi? Darslar darhol qo'shiladi.`))) return;
    if (await run(() => api(`payments/${el.dataset.id}/confirm`, { method: "POST" }), "✅ Tasdiqlandi")) load("payments", true);
  },
  "pay-reject": (el) => textSheet({ title: `#${el.dataset.id} rad etish`, placeholder: "Sabab (o'quvchiga yuboriladi)", button: "Rad etish", async onSubmit() {
    const reason = $("#sheet-text").value.trim();
    if (!reason) return;
    if (await run(() => api(`payments/${el.dataset.id}/reject`, { method: "POST", body: { reason } }), "Rad etildi")) { closeSheet(true); load("payments", true); }
  } }),
  "pay-proof": async (el) => { await run(() => api(`payments/${el.dataset.id}/proof`, { method: "POST" }), "🧾 Chek bot chatiga yuborildi"); },
  "pay-audit-ok": async (el) => { if (await run(() => api(`payments/${el.dataset.id}/audit_ok`, { method: "POST" }), "✅ Tekshirildi")) load("payments", true); },
  "pay-audit-bad": (el) => textSheet({ title: `#${el.dataset.id}: muammo`, sub: "Umida ga qizil vazifa boradi", placeholder: "Nima noto'g'ri?", button: "Yuborish", async onSubmit() {
    const note = $("#sheet-text").value.trim();
    if (!note) return;
    if (await run(() => api(`payments/${el.dataset.id}/audit_bad`, { method: "POST", body: { note } }), "⚠️ Yuborildi")) { closeSheet(true); load("payments", true); }
  } }),
  payroll: async (el) => {
    const a = el.dataset.a;
    const q = { close: "Oylik qayta hisoblansinmi?", approve: "Barcha qoralamalar tasdiqlansinmi?", paid: "Tasdiqlanganlar to'landi deb belgilansinmi? Xodimlarga xabar boradi." }[a];
    if (!(await confirmDialog(q))) return;
    if (await run(() => api(`payroll/${S.period}/${a}`, { method: "POST" }), (r) => `✅ ${r.changed} ta`)) load("payroll", true);
  },
};

// ------------------------------------------------------------------ hodisalar
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-act]");
  if (!el || el.disabled) return;
  const link = e.target.closest("a[href]");
  if (link && el !== link && el.contains(link)) return; // kartadagi telefon havolasi o'zi ishlasin
  const fn = A[el.dataset.act];
  if (fn) { e.preventDefault(); fn(el); }
});
let searchTimer = null;
let actTimer = null;
document.addEventListener("input", (e) => {
  if (e.target.dataset.input === "act-search") {
    clearTimeout(actTimer);
    actTimer = setTimeout(actList, 300);
    return;
  }
  if (e.target.dataset.input === "search") {
    S.filter.q = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(async () => {
      try { S.data.students = await SCREENS.students.load(); } catch (err) { return toast(err.message); }
      const pos = e.target.selectionStart;
      render();
      const q = $("#q");
      if (q) { q.focus(); q.setSelectionRange(pos, pos); }
    }, 350);
  }
});

// ------------------------------------------------------------------ ishga tushirish
function applyTheme() {
  const scheme = tg?.colorScheme;
  if (scheme) document.documentElement.dataset.theme = scheme;
  const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  try {
    tg?.setHeaderColor?.(bg);
    tg?.setBackgroundColor?.(bg);
    if (tg?.isVersionAtLeast?.("7.10")) tg.setBottomBarColor(bg);
  } catch (_) { /* eski klient */ }
}

function gate(title, text) {
  $("#app").innerHTML = `<div class="gate"><div class="boot-mark">L</div><h1>${esc(title)}</h1><p>${esc(text)}</p></div>`;
}

// ------------------------------------------------------------------ kompyuter paneliga kirish (QR)
let loginTimer = null;
async function showLogin() {
  clearInterval(loginTimer);
  let st;
  try {
    const r = await fetch("/app/auth/start", { method: "POST", credentials: "same-origin" });
    st = await r.json();
  } catch (_) {
    return gate("Ulanib bo'lmadi", "Internetni tekshirib, sahifani yangilang.");
  }
  $("#app").innerHTML = `<div class="login">
    <section class="login-art">
      <div class="side-brand"><div class="boot-mark sm">L</div><div><b>Lisan Academy</b><div class="tiny">Boshqaruv paneli</div></div></div>
      <h1>Hamma ish — bitta oynada</h1>
      <ul>
        <li>${icon("tasks", 20)}<span>Vazifalar va SLA taymerlari</span></li>
        <li>${icon("users", 20)}<span>O'quvchilar, xavf va qarzdorlar</span></li>
        <li>${icon("inbox", 20)}<span>To'lovlarni tasdiqlash va tekshirish</span></li>
        <li>${icon("chart", 20)}<span>Moliya, oyliklar va hisobotlar</span></li>
      </ul>
      <div class="tiny">Telefonda ham xuddi shu ma'lumotlar — bot ichidagi «Ilova» tugmasi orqali.</div>
    </section>
    <section class="login-card">
      <h2>Panelga kirish</h2>
      <p class="muted">Telefoningizda kamera bilan QR kodni skanerlang — Telegram ochiladi. Botda <b>«✅ Kirish»</b> ni bosing.</p>
      <div class="qr">${st.qr}</div>
      <div class="tiny">Kod <b class="num" data-until="${st.expires_at}">--:--</b> dan keyin yangilanadi</div>
      <a class="btn soft block" href="${esc(st.link)}" target="_blank" rel="noopener">${icon("share", 18)} Telegram Desktop'da ochish</a>
      <div class="tiny">Yoki botga <code>/panel</code> yozing va kelgan havolani bosing.</div>
      <div id="login-status" class="tiny" aria-live="polite"></div>
    </section></div>`;
  tick();
  const expires = new Date(st.expires_at).getTime();
  loginTimer = setInterval(async () => {
    if (Date.now() > expires) return showLogin();
    try {
      const r = await fetch("/app/auth/poll", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code: st.code, secret: st.secret }) });
      const d = await r.json();
      if (d.status === "ok") { clearInterval(loginTimer); $("#login-status").textContent = "✅ Kirildi"; boot(); }
      else if (d.status === "expired" || d.status === "used" || d.status === "invalid") showLogin();
    } catch (_) { /* tarmoq uzilsa keyingi urinishda */ }
  }, 2000);
}

A.logout = async () => {
  if (!(await confirmDialog("Paneldan chiqasizmi?"))) return;
  try { await fetch("/app/auth/logout", { method: "POST", credentials: "same-origin", headers: { "X-Lisan-Panel": "1" } }); } catch (_) { /* */ }
  location.href = "/panel/";
};

wideMq.addEventListener?.("change", () => { if (S.me) render(); });

async function boot() {
  try { tg?.ready(); tg?.expand(); if (tg?.isVersionAtLeast?.("7.7")) tg.disableVerticalSwipes(); } catch (_) { /* */ }
  applyTheme();
  tg?.onEvent?.("themeChanged", () => { applyTheme(); });
  tg?.BackButton?.onClick(() => closeSheet());
  document.documentElement.classList.toggle("panel", PANEL);
  try {
    S.me = await api("me");
  } catch (e) {
    if (PANEL && e.status === 401) return showLogin();
    if (e.code === "unregistered" && e.data?.setup) {
      return gate("Bot hali sozlanmagan", `Egasi (super admin) hali yo'q. Sizning Telegram ID: ${e.data.tg_id}. `
        + `Admin siz bo'lsangiz, bot papkasidagi .env faylida OWNER_TG_IDS=${e.data.tg_id} deb yozing va botni qayta ishga tushiring.`);
    }
    if (e.code === "unregistered") return gate("Ro'yxatdan o'tmagansiz", "Menejeringiz yuborgan shaxsiy havola orqali botga kiring, so'ng ilovani qayta oching.");
    return gate("Ulanib bo'lmadi", e.message || "Internetni tekshirib, qayta urinib ko'ring.");
  }
  S.lang = S.me.user.lang || "uz";
  S.tz = S.me.user.tz || "Asia/Tashkent";
  document.documentElement.lang = S.lang;
  const now = new Date();
  S.period = `${now.getFullYear()}-${pad(now.getMonth() + 1)}`;
  S.wide = wideMq.matches;
  const start = new URLSearchParams(location.search).get("tab") || hashParams.get("tab");
  const tabs = [...new Set([...navFor(S.me.user.role), ...tabsFor(S.me.user.role)].map((x) => x.id))];
  go(start && tabs.includes(start) ? start : navNow()[0].id);
  // menyudagi qizil raqamlar
  if (tabs.includes("tasks")) api("tasks").then((d) => { S.badges = { tasks: d.tasks.filter((x) => x.severity === "red" || x.overdue).length }; if (!S.sheet) render(); }).catch(() => {});
}

boot();
