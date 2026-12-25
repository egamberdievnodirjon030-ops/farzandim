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
// Bildirishnoma: matn boshidagi belgi (✅/⚠️/🗑...) ikonkaga aylanadi — interfeysda emoji yo'q.
// kind: "ok" | "bad" — aniq; berilmasa belgidan aniqlanadi, belgisiz matn — oddiy eslatma
const LEAD_EMOJI = /^[\s\u2600-\u27BF\u2B00-\u2BFF\u2190-\u21FF\u23E9-\u23FA\u{1F000}-\u{1FAFF}\uFE0F\u200D]+/u;
function toast(msg, kind) {
  const el = $("#toast");
  const raw = String(msg ?? "");
  const lead = (raw.match(LEAD_EMOJI) || [""])[0];
  const text = raw.slice(lead.length).trim() || "Bajarildi";
  kind = kind || (/[⚠⛔❌]/.test(lead) || /^(Xato|Rad)/.test(text) ? "bad" : lead ? "ok" : "info");
  el.className = kind;
  el.innerHTML = `${kind === "info" ? "" : icon(kind === "bad" ? "alert" : "check", 16)}<span></span>`;
  el.querySelector("span").textContent = text;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 2600);
}

// Panel tunnel manzilida (trycloudflare) ochilgan, bot esa shu kompyuterda — localhost internetga bog'liq emas
const IS_LOCAL = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
const localPanel = () => (PANEL && !IS_LOCAL && S.me?.local_panel) || "";

async function api(path, { method = "GET", body } = {}) {
  const auth = PANEL ? { "X-Lisan-Panel": "1" } : { Authorization: "tma " + INIT_DATA };
  let res;
  try {
    res = await fetch("/app/api/" + path, {
      method,
      credentials: "same-origin",
      headers: { ...auth, ...(body ? { "Content-Type": "application/json" } : {}) },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch (e) {
    // internet almashdi va bu tarmoq tunnel manzilini bloklaydi — mahalliy manzil ishlayveradi
    if (localPanel()) throw new Error(`Aloqa yo'q. Bot shu kompyuterda bo'lsa — ${localPanel()}/panel/ ni oching`);
    throw e;
  }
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

// Fayl yuklash (multipart) — api() bilan bir xil kirish sarlavhalari
async function upload(path, formData) {
  const auth = PANEL ? { "X-Lisan-Panel": "1" } : { Authorization: "tma " + INIT_DATA };
  const res = await fetch("/app/api/" + path, { method: "POST", credentials: "same-origin", headers: auth, body: formData });
  let data = {};
  try { data = await res.json(); } catch (_) { /* */ }
  if (!res.ok) { const err = new Error(data.error || "Xatolik"); err.code = data.code; err.status = res.status; throw err; }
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
  chat: '<path d="M14 9a6 6 0 0 1-8.8 5.3L2 15l.8-3.2A6 6 0 1 1 14 9Z"/><path d="M10.2 17.4a6 6 0 0 0 8.6 1.6L22 20l-.8-3.2a6 6 0 0 0-4.6-9.3"/>',
  truck: '<path d="M2 5h12v10H2z"/><path d="M14 8h4.5L21 11.5V15h-7"/><circle cx="6.5" cy="17.5" r="2"/><circle cx="17" cy="17.5" r="2"/>',
  med: '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M12 7.5v9M7.5 12h9"/>',
  flag: '<path d="M5 21V4"/><path d="M5 4h13l-2.5 4.5L18 13H5"/>',
  brief: '<rect x="3" y="7" width="18" height="13" rx="2.5"/><path d="M8.5 7V5.5a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2V7M3 12.5h18"/>',
  kanban: '<rect x="3" y="4" width="5" height="16" rx="1.5"/><rect x="10" y="4" width="5" height="11" rx="1.5"/><rect x="17" y="4" width="4" height="7" rx="1.5"/>',
  contacts: '<rect x="4" y="3" width="16" height="18" rx="2.5"/><circle cx="12" cy="10" r="2.6"/><path d="M8 17c.8-1.9 2.2-2.8 4-2.8s3.2.9 4 2.8"/>',
  image: '<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="1.8"/><path d="m21 16-5-5-9 9"/>',
  music: '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="5" height="7" rx="2"/><rect x="16" y="14" width="5" height="7" rx="2"/>',
  link: '<path d="M10 14a4.5 4.5 0 0 0 6.4 0l3-3a4.5 4.5 0 0 0-6.4-6.4l-1 1"/><path d="M14 10a4.5 4.5 0 0 0-6.4 0l-3 3a4.5 4.5 0 0 0 6.4 6.4l1-1"/>',
  download: '<path d="M12 4v11M7 10.5l5 5 5-5"/><path d="M4 20h16"/>',
  expand: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  home: '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/><path d="M10 20v-5h4v5"/>',
  calendar: '<rect x="3" y="4.5" width="18" height="16.5" rx="3"/><path d="M3 9.5h18M8 3v3M16 3v3"/>',
  card: '<rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="M2.5 10h19M6.5 15h4"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/>',
  wallet: '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H18v3"/><rect x="3" y="7.5" width="18" height="12.5" rx="2.5"/><circle cx="16.5" cy="13.75" r="1.3" fill="currentColor"/>',
  tasks: '<path d="M10 6h10M10 12h10M10 18h10"/><path d="m3.5 6 1.3 1.3L7.2 5M3.5 12l1.3 1.3 2.4-2.3M3.5 18l1.3 1.3 2.4-2.3"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  trend: '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
  callIn: '<path d="M17 7 7 17M7 9v8h8"/>',
  callOut: '<path d="M7 17 17 7M9 7h8v8"/>',
  table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16"/>',
  ext: '<path d="M14 4h6v6M20 4l-9 9"/><path d="M19 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h4"/>',
  dots: '<circle cx="5" cy="12" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="19" cy="12" r="1.3"/>',
  sync: '<path d="M20 11a8 8 0 0 0-14.3-4.9L4 8M4 4v4h4M4 13a8 8 0 0 0 14.3 4.9L20 16M20 20v-4h-4"/>',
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
  cog: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>',
  grid: '<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>',
  file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',
  pen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5Z"/>',
  book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5v-15Z"/><path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H20v3H6.5A2.5 2.5 0 0 1 4 20.5ZM8 7h8M8 10.5h5"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5"/><path d="M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  send: '<path d="M21 3 10 14"/><path d="M21 3 14.5 21l-4.5-7-7-4.5L21 3Z"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="3"/>',
  arrowUp: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  arrowDown: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/>',
  rail: '<rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M9 4v16"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  moon: '<path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11Z"/>',
  chevD: '<path d="m6 9 6 6 6-6"/>',
  chevU: '<path d="m6 15 6-6 6 6"/>',
  sort: '<path d="m8 9 4-4 4 4"/><path d="m8 15 4 4 4-4"/>',
  filter: '<path d="M4 6h16M7 12h10M10 18h4"/>',
  dash: '<rect x="3" y="3" width="8" height="10" rx="2"/><rect x="13" y="3" width="8" height="6" rx="2"/><rect x="13" y="11" width="8" height="10" rx="2"/><rect x="3" y="15" width="8" height="6" rx="2"/>',
  userx: '<circle cx="10" cy="8" r="4"/><path d="M3 21c1.4-3.8 4-6 7-6 1.6 0 3 .5 4.2 1.4M16 16l5 5M21 16l-5 5"/>',
};
const icon = (name, size = 22) => `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;

// ------------------------------------------------------------------ tillar (o'quvchi)
const T = {
  uz: {
    theme_day: "Kun rejimiga o'tish", theme_night: "Tun rejimiga o'tish",
    hello: "Salom", next_lesson: "Keyingi dars", lesson_live: "Dars boshlandi", no_lessons: "Rejada dars yo'q",
    no_lessons_hint: "Jadval tuzilgach shu yerda ko'rinadi", join: "Darsga kirish", join_soon: "Havola dars oldidan ochiladi",
    teacher_absent: "O'qituvchi kelmadi", trial: "Sinov darsi", min: "daq", d: "kun", h: "soat", m: "daq", s: "son",
    left_lessons: "Qolgan darslar", next_payment: "Keyingi to'lov", overdue: "Muddati o'tdi", in_days: "{n} kundan keyin",
    today: "Bugun", tomorrow: "Ertaga", done_lessons: "O'tilgan darslar", before_after: "Before/After gacha {n} dars",
    before_after_ready: "Before/After tayyorlanmoqda", level: "Daraja", not_set: "—", reschedule: "Ko'chirish", freeze: "Freeze",
    help: "Yordam", write_teacher: "O'qituvchiga", recent: "Oxirgi darslar", tab_home: "Asosiy", lead_trial: "Sinov darsi", lead_wait: "Menejer tez orada sinov darsi vaqtini belgilaydi", lead_after: "Sinov o'tdi — menejer siz bilan bog'lanadi", lead_s1: "Sinov darsi — ilovada video orqali", lead_s1d: "Vaqti kelganda «Darsga kirish» tugmasi chiqadi", lead_s2: "Qaror", lead_s2d: "Darslarda davom etasizmi — o'qituvchi va menejer bilan kelishasiz", lead_s3: "To'liq ilova", lead_s3d: "Jadval, to'lov, materiallar va mashqlar ochiladi", rules: "Qoidalar", agree: "Roziman", tab_exercises: "Mashqlar", tab_materials: "Materiallar", tab_schedule: "Jadval",
    an_title: "Anketangiz", an_course: "Kurs", an_level: "Daraja", an_state: "Shtat", an_lang: "Dars tili", an_trial: "Sinov darsi", an_need: "Qaysi vaziyatda kerak", an_need_none: "Ko'rsatilmagan", an_goal: "Maqsad", an_s0: "Anketa to'ldirildi", an_s0d: "Javoblaringiz o'qituvchiga yuborildi", an_s1: "Sinov darsi belgilandi", an_s1_wait: "Sinov darsi vaqti", an_s1d_wait: "Bo'sh vaqtlardan o'zingizga qulayini tanlang", an_change: "Vaqtni o'zgartirish", an_pick: "Sinov vaqtini tanlang", an_pick_s: "Vaqtlar sizning shahringiz vaqtida: {zone}", an_again: "Qayta tekshirish", an_none_slots: "Hozircha bo'sh vaqt yo'q. Birozdan keyin qayta ko'ring — yangi vaqtlar chiqadi", an_other: "Boshqa vaqt kerak", an_other_ok: "Menejer siz bilan bog'lanib, qulay vaqtni kelishadi", an_booked: "Sinov darsi belgilandi ✅", an_taken: "Bu vaqt band bo'ldi — boshqasini tanlang", an_manager: "Menejer siz bilan bog'lanib, qulay vaqtni belgilaydi", an_confirmed: "Kelishingizni tasdiqladingiz", an_expect: "Sinov darsida nima bo'ladi", an_expect1: "O'qituvchi darajangizni aniqlaydi", an_expect2: "Maqsadingizga mos o'quv reja tavsiya qilinadi", an_expect3: "Savollaringizga javob beriladi", an_min: "{n} daqiqa", an_goal_general: "Amerikada erkin muloqot: ish, do'kon, shifokor, hujjatlar", an_goal_truck: "DOT/CDL tekshiruvlari va yo'ldagi muloqot", an_goal_nursing: "NCLEX va shifoxonadagi kasbiy ingliz tili", an_goal_citizenship: "Fuqarolik intervyusi: civics savollari va suhbat",
    tab_courses: "Kurslar", cat_title: "Kurslarimiz", cat_sub: "Hamma darslar yakkama-yakka — o'zingizga mos kursni tanlang", cat_mine: "Sizning kursingiz",
    cat_price: "1 dars — {p}", cat_more: "Batafsil", cat_all: "Hammasi", cat_about: "Kurs haqida", cat_for: "Kimlar uchun", cat_learn: "Nimalarni o'rganasiz",
    cat_program: "Dastur", cat_how: "Qanday o'tadi", cat_lessons: "{n} dars", cat_teachers: "{n} ta o'qituvchi", cat_per: "1 dars uchun",
    cat_trial: "Bepul sinov darsiga yozilish", cat_ask: "Menejerdan so'rash", cat_ask_text: "«{c}» kursi haqida batafsil bilmoqchiman", cat_asked: "✅ Yuborildi — menejer tez orada bog'lanadi", cat_study: "Darslikni ochish",
    cat_empty: "Hozircha kurslar yo'q", cat_modules: "{n} modul", wk_full: "{n} kun tanlandi — boshqa kunni olish uchun avval birini bo'shating",
    wk_title: "Dars vaqtlarim", wk_pick: "Dars vaqtlaringizni tanlang", wk_pick_s: "Haftasiga {n} kun · o'qituvchi: {t}", wk_hint: "Har kun uchun bitta vaqt. Vaqtlar sizning shahringiz vaqtida ({z}).", wk_count: "{a} / {n} tanlandi", wk_save: "Jadvalni saqlash", wk_saved: "Jadval tayyor ✅ O'qituvchiga xabar berildi", wk_change: "Jadvalni o'zgartirish", wk_none: "Hozircha bo'sh vaqt yo'q — «Yordam» orqali yozing", wk_banner_s: "O'qituvchingizning bo'sh vaqtidan o'zingiz tanlaysiz", wk_keep: "Yaqin {h} soatdagi darslar o'z joyida qoladi", wk_day_none: "Bu kunda bo'sh vaqt yo'q", mv_s: "Yangi vaqtni tanlang — dars darhol ko'chadi, o'qituvchiga xabar boradi", mv_done: "Dars ko'chirildi ✅", mv_none: "Yaqin kunlarda bo'sh vaqt yo'q — «Yordam» orqali yozing", wds: ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"],
    tab_pay: "To'lov", tab_profile: "Profil", upcoming: "Kelgusi darslar", history: "Tarix",
    st_done: "O'tildi", st_no_show_student: "Kelmadingiz", st_no_show_teacher: "O'qituvchi kelmadi", st_cancelled: "Bekor",
    st_scheduled: "Rejada", st_in_progress: "Jonli", first_discount: "Birinchi to'lov chegirmasi tugashiga",
    choose_plan: "Paketni tanlang", months: "{n} oy", lessons: "{n} dars", per_lesson: "{p} / dars", method: "To'lov usuli",
    card: "Karta (Stripe)", card_s: "Visa, Mastercard, Apple Pay", zelle: "Zelle", zelle_s: "AQSh bank o'tkazmasi",
    uzs: "So'm o'tkazma", uzs_s: "Markaziy bank kursi: {r}", total: "Jami", pay_btn: "{a} to'lash",
    pay_pending: "To'lov tekshirilmoqda", pay_pending_s: "Tasdiqlangach chek botga keladi", paid: "To'lovlar tarixi", ph_confirmed: "Qabul qilindi", ph_awaiting: "Tekshirilmoqda", ph_rejected: "Rad etildi", ph_cancelled: "Bekor",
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
    complain: "Shikoyat yozish", complain_sub: "Shikoyatingizni faqat rahbariyat o'qiydi va ko'rib chiqadi.", complain_ph: "Nima bo'ldi? Batafsil yozing…", complain_ok: "✅ Shikoyatingiz rahbariyatga yuborildi", send: "Yuborish",
    mt_video: "Video", mt_image: "Rasm", mt_audio: "Audio", mt_pdf: "PDF", mt_doc: "Word", mt_sheet: "Excel", mt_slides: "Slayd", mt_archive: "Arxiv", mt_link: "Havola", mt_text: "Matn", mt_file: "Fayl",
    mo_watch: "Ko'rish", mo_view: "Ko'rish", mo_listen: "Tinglash", mo_read: "O'qish", mo_open: "Ochish", mo_tg: "Telegram'da ochish", mo_dl: "Yuklab olish", mo_browser: "Brauzerda ochish",
    mat_all: "Hammasi", mat_docs: "Hujjatlar", mat_ex: "Shu material bo'yicha topshiriqlar", mat_ex_none: "Bu material bo'yicha topshiriq hali yo'q", mat_more: "Boshqa materiallar",
    mat_done_video: "Video tugadi — endi quyidagi topshiriqlarni bajaring", mat_nofile: "Fayl Telegram'da saqlangan — botda oching", mat_material: "Material", mat_pages: "{n} bet",
    ex_do: "Bajarish", ex_redo: "Qayta bajarish", ex_result: "Natija", ex_checking: "Tekshirilmoqda", ex_see: "Ko'rish", ex_n: "{n} ta topshiriq", ex_todo: "{n} ta bajarilmagan", ex_q: "{n} savol",
    pdf_loading: "PDF ochilmoqda…", pdf_fail: "PDF'ni shu yerda ochib bo'lmadi",
    rule_contact: "O'qituvchi bilan aloqa faqat bot orqali", rule_record: "Darslar sifat uchun yozib olinadi",
    timezone: "Vaqt zonasi", course: "Kurs", goal: "Maqsad", copied: "Nusxa olindi", copy: "Nusxa",
    send_receipt: "Chekni botga yuborish", receipt_s: "To'lagach skrinshotni bot chatiga rasm qilib yuboring",
    amount: "Summa", no_course: "Faol kurs yo'q", no_course_s: "Menejeringiz to'lov paketini ochgach shu yerda ko'rinadi",
    retry: "Qayta urinish", saved: "Saqlandi", link_until: "Havola {t} gacha amal qiladi", installment: "Qolgan qism",
    k_first: "1-to'lov", k_loyalty: "sodiqlik", k_prepay: "oldindan", k_personal: "shaxsiy", k_none: "",
    lesson: "Dars", duration: "{n} daqiqa", with_teacher: "O'qituvchi", rec_watch: "Dars yozuvini ko'rish", rec_ask: "Dars yozuvini so'rash", ok: "Tushunarli", balance_low: "Darslar tugayapti",
    days_week: "Haftasiga {n} kun",
  },
  ru: {
    theme_day: "Включить дневной режим", theme_night: "Включить ночной режим",
    hello: "Привет", next_lesson: "Следующий урок", lesson_live: "Урок идёт", no_lessons: "Уроков нет",
    no_lessons_hint: "Расписание появится здесь", join: "Войти на урок", join_soon: "Ссылка откроется перед уроком",
    teacher_absent: "Преподаватель не пришёл", trial: "Пробный урок", min: "мин", d: "дн", h: "ч", m: "мин", s: "сек",
    left_lessons: "Осталось уроков", next_payment: "Следующая оплата", overdue: "Просрочено", in_days: "через {n} дн.",
    today: "Сегодня", tomorrow: "Завтра", done_lessons: "Пройдено уроков", before_after: "До Before/After {n} ур.",
    before_after_ready: "Before/After готовится", level: "Уровень", not_set: "—", reschedule: "Перенос", freeze: "Заморозка",
    help: "Помощь", write_teacher: "Преподавателю", recent: "Последние уроки", tab_home: "Главная", lead_trial: "Пробный урок", lead_wait: "Менеджер скоро назначит время пробного урока", lead_after: "Пробный урок прошёл — менеджер свяжется с вами", lead_s1: "Пробный урок — по видео в приложении", lead_s1d: "В назначенное время появится кнопка «Войти на урок»", lead_s2: "Решение", lead_s2d: "Продолжите ли занятия — договоритесь с преподавателем и менеджером", lead_s3: "Полный доступ", lead_s3d: "Откроются расписание, оплата, материалы и задания", rules: "Правила", agree: "Согласен(на)", tab_exercises: "Задания", tab_materials: "Материалы", tab_schedule: "Расписание",
    an_title: "Ваша анкета", an_course: "Курс", an_level: "Уровень", an_state: "Штат", an_lang: "Язык урока", an_trial: "Пробный урок", an_need: "Для чего нужно", an_need_none: "Не указано", an_goal: "Цель", an_s0: "Анкета заполнена", an_s0d: "Ваши ответы переданы преподавателю", an_s1: "Пробный урок назначен", an_s1_wait: "Время пробного урока", an_s1d_wait: "Выберите удобное время из свободных", an_change: "Изменить время", an_pick: "Выберите время пробного урока", an_pick_s: "Время указано по вашему городу: {zone}", an_again: "Проверить снова", an_none_slots: "Пока нет свободного времени. Загляните чуть позже — появятся новые варианты", an_other: "Нужно другое время", an_other_ok: "Менеджер свяжется с вами и согласует удобное время", an_booked: "Пробный урок назначен ✅", an_taken: "Это время уже заняли — выберите другое", an_manager: "Менеджер свяжется с вами и назначит удобное время", an_confirmed: "Вы подтвердили участие", an_expect: "Что будет на пробном уроке", an_expect1: "Преподаватель определит ваш уровень", an_expect2: "Вам порекомендуют план под вашу цель", an_expect3: "Ответят на ваши вопросы", an_min: "{n} минут", an_goal_general: "Свободное общение в Америке: работа, магазин, врач, документы", an_goal_truck: "Проверки DOT/CDL и общение в дороге", an_goal_nursing: "NCLEX и профессиональный английский в больнице", an_goal_citizenship: "Интервью на гражданство: вопросы civics и беседа",
    tab_courses: "Курсы", cat_title: "Наши курсы", cat_sub: "Все уроки индивидуальные — выберите курс под себя", cat_mine: "Ваш курс",
    cat_price: "1 урок — {p}", cat_more: "Подробнее", cat_all: "Все", cat_about: "О курсе", cat_for: "Для кого", cat_learn: "Чему научитесь",
    cat_program: "Программа", cat_how: "Как проходят занятия", cat_lessons: "{n} уроков", cat_teachers: "Преподавателей: {n}", cat_per: "за 1 урок",
    cat_trial: "Записаться на бесплатный пробный урок", cat_ask: "Спросить менеджера", cat_ask_text: "Хочу узнать подробнее о курсе «{c}»", cat_asked: "✅ Отправлено — менеджер скоро свяжется с вами", cat_study: "Открыть учебник",
    cat_empty: "Пока нет курсов", cat_modules: "{n} модулей", wk_full: "Уже выбрано {n} дн. — чтобы взять другой день, сначала освободите один",
    wk_title: "Время занятий", wk_pick: "Выберите время занятий", wk_pick_s: "{n} раза в неделю · преподаватель: {t}", wk_hint: "Одно время на день. Время — по вашему городу ({z}).", wk_count: "Выбрано {a} из {n}", wk_save: "Сохранить расписание", wk_saved: "Расписание готово ✅ Преподаватель получил уведомление", wk_change: "Изменить расписание", wk_none: "Пока нет свободного времени — напишите через «Помощь»", wk_banner_s: "Сами выбираете из свободного времени преподавателя", wk_keep: "Уроки в ближайшие {h} ч остаются на месте", wk_day_none: "В этот день нет свободного времени", mv_s: "Выберите новое время — урок перенесётся сразу, преподаватель получит уведомление", mv_done: "Урок перенесён ✅", mv_none: "В ближайшие дни нет свободного времени — напишите через «Помощь»", wds: ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"],
    tab_pay: "Оплата", tab_profile: "Профиль", upcoming: "Ближайшие уроки", history: "История",
    st_done: "Пройден", st_no_show_student: "Пропуск", st_no_show_teacher: "Не пришёл преподаватель", st_cancelled: "Отменён",
    st_scheduled: "Запланирован", st_in_progress: "Идёт", first_discount: "Скидка на первую оплату истекает через",
    choose_plan: "Выберите пакет", months: "{n} мес.", lessons: "{n} уроков", per_lesson: "{p} / урок", method: "Способ оплаты",
    card: "Карта (Stripe)", card_s: "Visa, Mastercard, Apple Pay", zelle: "Zelle", zelle_s: "Банковский перевод в США",
    uzs: "Перевод в сумах", uzs_s: "Курс ЦБ: {r}", total: "Итого", pay_btn: "Оплатить {a}",
    pay_pending: "Оплата проверяется", pay_pending_s: "Чек придёт в бот после подтверждения", paid: "История оплат", ph_confirmed: "Принята", ph_awaiting: "Проверяется", ph_rejected: "Отклонена", ph_cancelled: "Отменена",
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
    complain: "Оставить жалобу", complain_sub: "Жалобу читает и рассматривает только руководство.", complain_ph: "Что случилось? Опишите подробно…", complain_ok: "✅ Жалоба отправлена руководству", send: "Отправить",
    mt_video: "Видео", mt_image: "Фото", mt_audio: "Аудио", mt_pdf: "PDF", mt_doc: "Word", mt_sheet: "Excel", mt_slides: "Слайды", mt_archive: "Архив", mt_link: "Ссылка", mt_text: "Текст", mt_file: "Файл",
    mo_watch: "Смотреть", mo_view: "Открыть", mo_listen: "Слушать", mo_read: "Читать", mo_open: "Открыть", mo_tg: "Открыть в Telegram", mo_dl: "Скачать", mo_browser: "Открыть в браузере",
    mat_all: "Все", mat_docs: "Документы", mat_ex: "Задания по этому материалу", mat_ex_none: "Заданий по этому материалу пока нет", mat_more: "Другие материалы",
    mat_done_video: "Видео закончилось — теперь выполните задания ниже", mat_nofile: "Файл хранится в Telegram — откройте в боте", mat_material: "Материал", mat_pages: "{n} стр.",
    ex_do: "Выполнить", ex_redo: "Переделать", ex_result: "Результат", ex_checking: "Проверяется", ex_see: "Открыть", ex_n: "Заданий: {n}", ex_todo: "Не выполнено: {n}", ex_q: "Вопросов: {n}",
    pdf_loading: "Открываю PDF…", pdf_fail: "Не удалось открыть PDF здесь",
    rule_contact: "Связь с преподавателем только через бота", rule_record: "Уроки записываются для контроля качества",
    timezone: "Часовой пояс", course: "Курс", goal: "Цель", copied: "Скопировано", copy: "Копировать",
    send_receipt: "Отправить чек в бот", receipt_s: "После оплаты отправьте скриншот в чат бота как фото",
    amount: "Сумма", no_course: "Нет активного курса", no_course_s: "Появится после того, как менеджер откроет пакет",
    retry: "Повторить", saved: "Сохранено", link_until: "Ссылка действует до {t}", installment: "Остаток",
    k_first: "1-я оплата", k_loyalty: "лояльность", k_prepay: "предоплата", k_personal: "персональная", k_none: "",
    lesson: "Урок", duration: "{n} минут", with_teacher: "Преподаватель", rec_watch: "Смотреть запись урока", rec_ask: "Запросить запись урока", ok: "Понятно", balance_low: "Уроки заканчиваются",
    days_week: "{n} дн. в неделю",
  },
  en: {
    theme_day: "Switch to light mode", theme_night: "Switch to dark mode",
    hello: "Hi", next_lesson: "Next lesson", lesson_live: "Lesson in progress", no_lessons: "No lessons scheduled",
    no_lessons_hint: "Your schedule will appear here", join: "Join lesson", join_soon: "The link opens before the lesson",
    teacher_absent: "Teacher didn't show", trial: "Trial lesson", min: "min", d: "d", h: "h", m: "min", s: "sec",
    left_lessons: "Lessons left", next_payment: "Next payment", overdue: "Overdue", in_days: "in {n} days",
    today: "Today", tomorrow: "Tomorrow", done_lessons: "Lessons done", before_after: "{n} lessons to Before/After",
    before_after_ready: "Before/After is being prepared", level: "Level", not_set: "—", reschedule: "Reschedule", freeze: "Freeze",
    help: "Help", write_teacher: "Message", recent: "Recent lessons", tab_home: "Home", lead_trial: "Trial lesson", lead_wait: "Your manager will set the trial lesson time soon", lead_after: "Trial done — your manager will contact you", lead_s1: "Trial lesson — by video in the app", lead_s1d: "A «Join» button appears when it's time", lead_s2: "Decision", lead_s2d: "Decide with your teacher and manager whether to continue", lead_s3: "Full access", lead_s3d: "Schedule, payments, materials and exercises open up", rules: "Rules", agree: "I agree", tab_exercises: "Exercises", tab_materials: "Materials", tab_schedule: "Schedule",
    an_title: "Your questionnaire", an_course: "Course", an_level: "Level", an_state: "State", an_lang: "Lesson language", an_trial: "Trial lesson", an_need: "What you need it for", an_need_none: "Not specified", an_goal: "Goal", an_s0: "Questionnaire filled", an_s0d: "Your answers were sent to the teacher", an_s1: "Trial lesson booked", an_s1_wait: "Trial lesson time", an_s1d_wait: "Pick a time that suits you from the free slots", an_change: "Change time", an_pick: "Pick a trial time", an_pick_s: "Times are in your city's time: {zone}", an_again: "Check again", an_none_slots: "No free times right now. Check again a bit later — new times will appear", an_other: "I need another time", an_other_ok: "Your manager will contact you to agree on a time", an_booked: "Trial lesson booked ✅", an_taken: "That time was just taken — pick another", an_manager: "Your manager will contact you and set a convenient time", an_confirmed: "You confirmed you'll attend", an_expect: "What happens in the trial", an_expect1: "The teacher checks your level", an_expect2: "You get a study plan for your goal", an_expect3: "Your questions get answered", an_min: "{n} min", an_goal_general: "Everyday English in the US: work, shops, doctors, paperwork", an_goal_truck: "DOT/CDL inspections and on-the-road English", an_goal_nursing: "NCLEX and professional English for hospital work", an_goal_citizenship: "Citizenship interview: civics questions and conversation",
    tab_courses: "Courses", cat_title: "Our courses", cat_sub: "Every lesson is one-to-one — pick the course that fits you", cat_mine: "Your course",
    cat_price: "1 lesson — {p}", cat_more: "Details", cat_all: "All", cat_about: "About the course", cat_for: "Who it's for", cat_learn: "What you'll learn",
    cat_program: "Programme", cat_how: "How lessons work", cat_lessons: "{n} lessons", cat_teachers: "{n} teachers", cat_per: "per lesson",
    cat_trial: "Book a free trial lesson", cat_ask: "Ask a manager", cat_ask_text: "I'd like to know more about the “{c}” course", cat_asked: "✅ Sent — a manager will contact you soon", cat_study: "Open the course book",
    cat_empty: "No courses yet", cat_modules: "{n} modules", wk_full: "{n} days chosen — free one up first to take another day",
    wk_title: "My lesson times", wk_pick: "Pick your lesson times", wk_pick_s: "{n} days a week · teacher: {t}", wk_hint: "One time per day. Times are in your city's time ({z}).", wk_count: "{a} of {n} chosen", wk_save: "Save schedule", wk_saved: "Schedule saved ✅ Your teacher has been notified", wk_change: "Change schedule", wk_none: "No free times right now — write to us via «Help»", wk_banner_s: "Choose from your teacher's free time", wk_keep: "Lessons in the next {h} hours stay as they are", wk_day_none: "No free time on this day", mv_s: "Pick a new time — the lesson moves right away and your teacher is notified", mv_done: "Lesson moved ✅", mv_none: "No free time in the coming days — write to us via «Help»", wds: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    tab_pay: "Payment", tab_profile: "Profile", upcoming: "Upcoming", history: "History",
    st_done: "Done", st_no_show_student: "Missed", st_no_show_teacher: "Teacher absent", st_cancelled: "Cancelled",
    st_scheduled: "Scheduled", st_in_progress: "Live", first_discount: "First-payment discount ends in",
    choose_plan: "Choose a package", months: "{n} mo", lessons: "{n} lessons", per_lesson: "{p} / lesson", method: "Payment method",
    card: "Card (Stripe)", card_s: "Visa, Mastercard, Apple Pay", zelle: "Zelle", zelle_s: "US bank transfer",
    uzs: "UZS transfer", uzs_s: "Central Bank rate: {r}", total: "Total", pay_btn: "Pay {a}",
    pay_pending: "Payment is being verified", pay_pending_s: "You'll get the receipt in the bot", paid: "Payment history", ph_confirmed: "Confirmed", ph_awaiting: "Checking", ph_rejected: "Rejected", ph_cancelled: "Cancelled",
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
    complain: "File a complaint", complain_sub: "Only management reads and reviews your complaint.", complain_ph: "What happened? Please describe…", complain_ok: "✅ Your complaint was sent to management", send: "Send",
    mt_video: "Video", mt_image: "Image", mt_audio: "Audio", mt_pdf: "PDF", mt_doc: "Word", mt_sheet: "Excel", mt_slides: "Slides", mt_archive: "Archive", mt_link: "Link", mt_text: "Text", mt_file: "File",
    mo_watch: "Watch", mo_view: "View", mo_listen: "Listen", mo_read: "Read", mo_open: "Open", mo_tg: "Open in Telegram", mo_dl: "Download", mo_browser: "Open in browser",
    mat_all: "All", mat_docs: "Documents", mat_ex: "Exercises for this material", mat_ex_none: "No exercises for this material yet", mat_more: "More materials",
    mat_done_video: "Video finished — now do the exercises below", mat_nofile: "The file is stored in Telegram — open it in the bot", mat_material: "Material", mat_pages: "{n} pages",
    ex_do: "Start", ex_redo: "Redo", ex_result: "Result", ex_checking: "Being checked", ex_see: "Open", ex_n: "{n} exercises", ex_todo: "{n} to do", ex_q: "{n} questions",
    pdf_loading: "Opening PDF…", pdf_fail: "Couldn't open the PDF here",
    rule_contact: "Contact your teacher only through the bot", rule_record: "Lessons are recorded for quality control",
    timezone: "Time zone", course: "Course", goal: "Goal", copied: "Copied", copy: "Copy",
    send_receipt: "Send receipt to the bot", receipt_s: "After paying, send the screenshot to the bot chat as a photo",
    amount: "Amount", no_course: "No active course", no_course_s: "It appears once your manager opens a package",
    retry: "Try again", saved: "Saved", link_until: "Link valid until {t}", installment: "Remaining part",
    k_first: "first payment", k_loyalty: "loyalty", k_prepay: "prepay", k_personal: "personal", k_none: "",
    lesson: "Lesson", duration: "{n} minutes", with_teacher: "Teacher", rec_watch: "Watch the lesson recording", rec_ask: "Request the lesson recording", ok: "Got it", balance_low: "Lessons running low",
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
// Shu brauzerdagi qulayliklar (menyu holati, mavzu). Saqlab bo'lmasa — jim, standart holatda ishlaydi
const LS = {
  get(k, d) { try { const v = localStorage.getItem("lisan." + k); return v === null ? d : JSON.parse(v); } catch (_) { return d; } },
  set(k, v) { try { if (v === null) localStorage.removeItem("lisan." + k); else localStorage.setItem("lisan." + k, JSON.stringify(v)); } catch (_) { /* */ } },
};
S.rail = LS.get("rail", false);
S.folded = LS.get("folded", {});
const MOD = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent) ? "⌘" : "Ctrl";

const tArr = (key) => { const l = S.me?.user.role === "student" ? S.lang : "uz"; return (T[l] && T[l][key]) || T.uz[key]; };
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
const STATUS_UZ = { agreed: "rozi bo'ldi", active: "faol", frozen: "freeze", suspended: "to'xtatilgan", lead: "lid", trial_scheduled: "sinov", trial_done: "sinov o'tdi", lost: "yo'qotilgan", ended: "tugagan" };
const ROLE_NAMES = { owner: "Rahbar", finance: "Moliya", sales: "Sotuv", admin: "Administrator", teacher: "O'qituvchi", student: "O'quvchi", developer: "Dasturchi", marketing: "Targetolog", expert: "Kurs eksperti" };
function tabsBase(role) {
  const tb = (id, ic, label) => ({ id, ic, label });
  const more = tb("more", "grid", "Yana");
  switch (role) {
    case "student": return S.me.full === false ? [tb("home", "home", t("tab_home")), tb("courses", "grad", t("tab_courses")), tb("profile", "user", t("tab_profile"))]
      : [tb("home", "home", t("tab_home")), tb("schedule", "calendar", t("tab_schedule")), tb("study", "grad", t("tab_learn")), tb("pay", "card", t("tab_pay")), tb("profile", "user", t("tab_profile"))];
    case "teacher": return [tb("today", "calendar", "Darslar"), tb("students", "users", "O'quvchilar"), tb("lms", "grad", "Kurslar"), tb("tasks", "tasks", "Vazifalar"), more];
    // tartib hamma joyda bir xil: Ta'lim → Jamoa → CRM → Moliya
    case "admin": return [tb("board", "dash", "Asosiy"), tb("today", "calendar", "Darslar"), tb("students", "users", "O'quvchilar"), tb("tasks", "tasks", "Vazifalar"), more];
    case "sales": return [tb("board", "dash", "Asosiy"), tb("crm", "kanban", "Voronka"), tb("students", "users", "O'quvchilar"), tb("tasks", "tasks", "Vazifalar"), more];
    case "finance": return [tb("board", "dash", "Asosiy"), tb("students", "users", "O'quvchilar"), tb("tasks", "tasks", "Vazifalar"), tb("dash", "chart", "Moliya"), more];
    case "owner": return [tb("board", "dash", "Asosiy"), tb("students", "users", "O'quvchilar"), tb("crm", "kanban", "Voronka"), tb("tasks", "tasks", "Vazifalar"), more];
    case "marketing": return [tb("marketing", "trend", "Marketing"), tb("adcab", "wallet", "Kabinet"), tb("feeds", "send", "Manbalar"), tb("ads", "coin", "ROI"), tb("crm_report", "chart", "Sotuv")];
    case "expert": return [tb("lms", "grad", "Kurslar")];
    default: return [tb("board", "dash", "Asosiy"), tb("tasks", "tasks", "Vazifalar"), tb("people", "user", "Xodimlar"), more];
  }
}

// Kompyuterda chap menyu — rolning hamma bo'limlari (telefonda ular «Yana» ichida)
// Bo'limlar tartibi: Ta'lim → Jamoa → CRM → Marketing → Moliya → Tizim (g — guruh nomi). Bu yerda hamma sahifalar yoziladi;
// Kurslar va Tekshiruv ichidagilar (HUBS) menyuda bitta band bo'lib turadi, sahifada esa tepadagi varaqlardan o'tiladi.
function navBase(role) {
  let g = "";
  const grp = (name) => { g = name; return null; };
  const tb = (id, ic, label) => ({ id, ic, label, g });
  const list = (...xs) => xs.filter(Boolean);
  // CRM — o'zimizning voronka: Voronka (platforma lidlari ham shu yerda), Chatlar, kontaktlar, hisobot; sozlamalar — rahbariyat.
  // Vazifalar bitta: platforma va lidlar (CRM) vazifalari «Jamoa → Vazifalar»da birga. Mashq va materiallar — «Kurslar» ichida.
  const board = () => tb("board", "dash", "Bosh sahifa");  // guruhsiz — menyuning eng tepasida
  const crmBase = () => [tb("crm", "kanban", "Voronka"), tb("crm_chats", "msg", "Chatlar"), tb("crm_contacts", "contacts", "Kontaktlar"), tb("calls", "phone", "Qo'ng'iroqlar")];
  const checks = () => [tb("verify", "shield", "Darslar tekshiruvi"), tb("convos", "msg", "Yozishmalar"), tb("complaints", "alert", "Shikoyatlar")];
  const ads = () => [tb("marketing", "trend", "Marketing hisoboti"), tb("adcab", "wallet", "Reklama kabineti"), tb("feeds", "send", "Lid manbalari")];
  switch (role) {
    case "owner": return list(board(), grp("Ta'lim"), tb("study", "chart", "Ta'lim hisoboti"), tb("students", "users", "O'quvchilar"), tb("today", "calendar", "Darslar"), tb("lms", "grad", "Kurslar"), tb("lms_review", "inbox", "Amaliyot tekshiruvi"), tb("lms_library", "book", "Kutubxona"), ...checks(), tb("protect", "lock", "Materiallar himoyasi"),
      grp("Jamoa"), tb("tasks", "tasks", "Vazifalar"), tb("people", "user", "Xodimlar"), tb("ops", "grid", "Ish jarayonlari"),
      grp("CRM"), ...crmBase(), tb("crm_report", "chart", "Sotuv hisoboti"), tb("crm_settings", "cog", "CRM sozlamalari"),
      grp("Marketing"), ...ads(),
      grp("Moliya"), tb("dash", "chart", "Moliya"), tb("payments", "inbox", "To'lovlar"), tb("kpi", "trend", "Xodimlar KPI"), tb("payroll", "coin", "Oyliklar"), tb("analytics", "trend", "LTV va reklama"),
      grp("Tizim"), tb("texts", "file", "Xabar matnlari"), tb("report", "file", "Hisobot"), tb("settings", "cog", "Sozlamalar"));
    case "finance": return list(board(), grp("Ta'lim"), tb("study", "chart", "Ta'lim hisoboti"), tb("students", "users", "O'quvchilar"), tb("lms", "grad", "Kurslar"), tb("lms_review", "inbox", "Amaliyot tekshiruvi"), tb("lms_library", "book", "Kutubxona"), ...checks().slice(1),
      grp("Jamoa"), tb("tasks", "tasks", "Vazifalar"), tb("people", "user", "Xodimlar"), tb("ops", "grid", "Ish jarayonlari"),
      grp("CRM"), ...crmBase(), tb("crm_report", "chart", "Sotuv hisoboti"), tb("crm_settings", "cog", "CRM sozlamalari"),
      grp("Marketing"), ...ads(),
      grp("Moliya"), tb("dash", "chart", "Moliya"), tb("payments", "inbox", "To'lovlar"), tb("kpi", "trend", "Xodimlar KPI"), tb("payroll", "coin", "Oyliklar"), tb("analytics", "trend", "LTV va reklama"),
      grp("Tizim"), tb("texts", "file", "Xabar matnlari"), tb("report", "file", "Hisobot"), tb("settings", "cog", "Sozlamalar"));
    case "admin": return list(board(), grp("Ta'lim"), tb("study", "chart", "Ta'lim hisoboti"), tb("today", "calendar", "Darslar"), tb("verify", "shield", "Darslar tekshiruvi"), tb("students", "users", "O'quvchilar"), tb("lms", "grad", "Kurslar"), tb("lms_review", "inbox", "Amaliyot tekshiruvi"), tb("lms_library", "book", "Kutubxona"), tb("protect", "lock", "Materiallar himoyasi"),
      grp("Jamoa"), tb("tasks", "tasks", "Vazifalar"), tb("ops", "grid", "Ish jarayonlari"), tb("people", "user", "Xodimlar"),
      grp("CRM"), tb("crm", "kanban", "Voronka"), tb("crm_chats", "msg", "Chatlar"),
      grp("Moliya"), tb("payments", "inbox", "To'lovlar"), tb("wallet", "wallet", "Kassa"),
      grp("Tizim"), tb("settings", "cog", "Sozlamalar"));
    case "sales": return list(board(), grp("Ta'lim"), tb("students", "users", "O'quvchilar"),
      grp("Jamoa"), tb("tasks", "tasks", "Vazifalar"),
      grp("CRM"), ...crmBase(), tb("crm_report", "chart", "Sotuv hisoboti"),
      grp("Moliya"), tb("payments", "inbox", "To'lovlar"), tb("wallet", "wallet", "Kassa"));
    case "developer": return list(board(), grp("Ta'lim"), tb("study", "chart", "Ta'lim hisoboti"), tb("students", "users", "O'quvchilar"), tb("lms", "grad", "Kurslar"), tb("lms_review", "inbox", "Amaliyot tekshiruvi"), tb("lms_library", "book", "Kutubxona"),
      grp("Jamoa"), tb("tasks", "tasks", "Vazifalar"), tb("people", "user", "Xodimlar"),
      grp("CRM"), ...crmBase(), tb("crm_settings", "cog", "CRM sozlamalari"),
      grp("Marketing"), ...ads().slice(0, 2),
      grp("Tizim"), tb("report", "file", "Hisobot"), tb("settings", "cog", "Sozlamalar"));
    case "teacher": return list(grp("Ta'lim"), tb("today", "calendar", "Darslar"), tb("students", "users", "O'quvchilar"), tb("lms_review", "inbox", "Amaliyot tekshiruvi"), tb("lms", "grad", "Kurslar"),
      grp("Jamoa"), tb("tasks", "tasks", "Vazifalar"),
      grp("Moliya"), tb("wallet", "wallet", "Kassa"));
    // Kurs eksperti: faqat o'ziga biriktirilgan kurslar (darslar, bloklar, amaliyot) va fayllar kutubxonasi
    case "expert": return list(grp("Ta'lim"), tb("lms", "grad", "Kurslar"), tb("lms_library", "book", "Kutubxona"));
    case "marketing": return list(grp("Marketing"), ...ads(), tb("ads", "coin", "Xarajat va ROI"), tb("crm_report", "chart", "Sotuv hisoboti"));
    default: return tabsBase(role);
  }
}
// Ruxsatlar: roli bo'yicha bori (perms) va rahbar qo'shib bergani (extra) — serverdagi services/perms.py bilan bir xil kalitlar
const can = (...keys) => keys.some((k) => S.me?.perms?.includes(k));
const added = (...keys) => keys.some((k) => S.me?.extra?.includes(k));
// Qo'shimcha ruxsat ochadigan bo'limlar: rolining menyusida yo'q bo'lsa, o'z guruhiga qo'shiladi
const X_TABS = [
  ["", "board", "dash", "Bosh sahifa", "dashboard.view"],
  ["Ta'lim", "study", "chart", "Ta'lim hisoboti", "dashboard.school"], ["Ta'lim", "students", "users", "O'quvchilar", "students.view"], ["Ta'lim", "today", "calendar", "Darslar", "lessons.all"], ["Ta'lim", "lms", "grad", "Kurslar", "courses.view"],
  ["Ta'lim", "lms_review", "inbox", "Amaliyot tekshiruvi", "courses.review"], ["Ta'lim", "lms_library", "book", "Kutubxona", "library.view"],
  ["Ta'lim", "verify", "shield", "Darslar tekshiruvi", "lessons.verify"], ["Ta'lim", "convos", "msg", "Yozishmalar", "convos"], ["Ta'lim", "complaints", "alert", "Shikoyatlar", "complaints"],
  ["Ta'lim", "protect", "lock", "Materiallar himoyasi", "protect.journal"],
  ["Jamoa", "tasks", "tasks", "Vazifalar", "tasks.view"], ["Jamoa", "people", "user", "Xodimlar", "staff.view"],
  ["Jamoa", "ops", "grid", "Ish jarayonlari", "lessons.availability", "students.import", "winback.edit"],
  ["CRM", "crm", "kanban", "Voronka", "crm.view"], ["CRM", "crm_chats", "msg", "Chatlar", "crm.chats"], ["CRM", "crm_contacts", "contacts", "Kontaktlar", "crm.contacts"], ["CRM", "calls", "phone", "Qo'ng'iroqlar", "calls.view"],
  ["CRM", "crm_report", "chart", "Sotuv hisoboti", "crm.report"], ["Marketing", "marketing", "trend", "Marketing hisoboti", "marketing.view"], ["Marketing", "adcab", "wallet", "Reklama kabineti", "marketing.ads"],
  ["Marketing", "feeds", "send", "Lid manbalari", "marketing.feeds"], ["Marketing", "ads", "coin", "Xarajat va ROI", "marketing.spend"], ["CRM", "crm_settings", "cog", "CRM sozlamalari", "crm.settings"],
  ["Moliya", "exec", "trend", "Rahbar dashboardi", "exec.view"], ["Moliya", "dash", "chart", "Moliya", "finance.view"], ["Moliya", "payments", "inbox", "To'lovlar", "payments.view"],
  ["Moliya", "kpi", "trend", "Xodimlar KPI", "payroll.view"], ["Moliya", "payroll", "coin", "Oyliklar", "payroll.view"], ["Moliya", "analytics", "trend", "LTV", "analytics.ltv"],
  ["Tizim", "texts", "file", "Xabar matnlari", "texts.edit"], ["Tizim", "report", "file", "Hisobot", "report.view"], ["Tizim", "settings", "cog", "Sozlamalar", "settings.view"],
];
const G_ORDER = ["", "Ta'lim", "Jamoa", "CRM", "Marketing", "Moliya", "Tizim"];
// Bitta menyu bandi ichidagi sahifalar: Kurslar (amaliyot tekshiruvi, kutubxona) va Tekshiruv (yozishmalar, shikoyatlar)
const HUBS = [
  { label: "Kurslar", ic: "grad", tabs: [["lms", "Kurslar"], ["lms_review", "Amaliyot tekshiruvi"], ["lms_library", "Kutubxona"]] },
  { label: "Tekshiruv", ic: "shield", tabs: [["verify", "Darslar"], ["convos", "Yozishmalar"], ["complaints", "Shikoyatlar"]] },
];
const hubOf = (id) => HUBS.find((h) => h.tabs.some(([x]) => x === id));
// Shu rolga ochiq sahifalar: menyuda bitta band bo'lsa ham har biri alohida (havolalar, qidiruv, ruxsat tekshiruvi uchun)
const hubTabs = (id) => { const h = hubOf(id), all = h ? secsFor(S.me.user.role).map((x) => x.id) : []; return h ? h.tabs.filter(([x]) => all.includes(x)) : []; };
const inNav = (x, id) => x.id === id || !!x.sub?.includes(id);
function hubFold(items) {
  const seen = new Set();
  return items.map((x) => {
    const h = hubOf(x.id);
    if (!h) return x;
    if (seen.has(h)) return null;
    seen.add(h);
    const sub = hubTabs(x.id).map(([id]) => id);
    return sub.length ? { ...x, id: sub[0], ic: h.ic, label: h.label, sub } : x;
  }).filter(Boolean);
}
const navFor = (role) => hubFold(secsFor(role));
const hubBar = () => {
  const xs = hubTabs(S.tab);
  return xs.length < 2 ? "" : `<nav class="hub" aria-label="${esc(hubOf(S.tab).label)}">${xs.map(([id, n]) => `<button data-act="tab" data-tab="${id}" ${id === S.tab ? 'aria-current="page"' : ""}>${esc(n)}${S.badges?.[id] ? `<i class="badge">${S.badges[id]}</i>` : ""}</button>`).join("")}</nav>`;
};
function secsFor(role) {
  const base = navBase(role), order = role === "marketing" ? ["", "Marketing", ...G_ORDER.slice(1)] : G_ORDER;
  if (!S.me.extra?.length) return base;
  const more = X_TABS.filter(([, id, , , ...keys]) => added(...keys) && !base.some((x) => x.id === id)).map(([g, id, ic, label]) => ({ g, id, ic, label }));
  return [...base, ...more].map((x, i) => [x, i]).sort((a, b) => order.indexOf(a[0].g) - order.indexOf(b[0].g) || a[1] - b[1]).map(([x]) => x);
}
function tabsFor(role) {
  const tabs = hubFold(tabsBase(role));
  if (!S.me.extra?.length || tabs.some((x) => x.id === "more") || navFor(role).every((x) => tabs.some((y) => y.id === x.id))) return tabs;
  return [...tabs.slice(0, 4), { id: "more", ic: "grid", label: "Yana" }];
}
const navNow = () => (S.wide ? navFor(S.me.user.role) : tabsFor(S.me.user.role));
// «Yana» — telefonda pastki menyuga sig'magan bo'limlar
const moreItems = () => { const tabs = new Set(tabsFor(S.me.user.role).map((x) => x.id)); return navFor(S.me.user.role).filter((x) => !tabs.has(x.id)); };

// ------------------------------------------------------------------ umumiy bo'laklar
const pill = (cls, text) => `<span class="pill ${cls}">${esc(text)}</span>`;
const empty = (ic, title, sub = "") => `<div class="empty"><div class="ic">${icon(ic, 26)}</div><b>${esc(title)}</b>${sub ? `<span class="tiny">${esc(sub)}</span>` : ""}</div>`;
const skelRows = (n) => Array.from({ length: n }, (_, i) => `<div class="skel-r"><div class="skeleton"></div><div class="grow" style="flex:1"><div class="skeleton" style="width:${[46, 34, 52, 40, 30, 44][i % 6]}%"></div><div class="skeleton" style="width:${[70, 58, 64, 76, 50, 62][i % 6]}%;margin-top:8px;height:10px"></div></div></div>`).join("");
const skeleton = () => `<div class="skel" aria-busy="true" aria-label="Yuklanmoqda">${["board", "exec", "dash", "kpi", "study", "crm_report", "lms", "marketing", "analytics", "calls"].includes(S.tab) ? `<div class="skel-k">${"<div class=\"skeleton\"></div>".repeat(S.wide ? 5 : 4)}</div>` : ""}<div class="card skel-l">${skelRows(S.wide ? 8 : 6)}</div></div>`;
function ring(value, total, color = "var(--brand)") {
  const pct = total > 0 ? Math.max(0, Math.min(1, value / total)) : 0, r = 27, c = 2 * Math.PI * r;
  return `<div class="ring"><svg width="64" height="64" viewBox="0 0 64 64"><circle cx="32" cy="32" r="${r}" fill="none" stroke="var(--surface-2)" stroke-width="7"/>
    <circle cx="32" cy="32" r="${r}" fill="none" stroke="${color}" stroke-width="7" stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - pct)}"/></svg>
    <div class="c">${value}</div></div>`;
}
// ustun: "Nomi" | ["Nomi", "r"] | ["Nomi", "r", "saralash kaliti"] — L (ltList natijasi) berilsa, sarlavha bosilganda saralanadi
function thead(cols, L) {
  return `<thead><tr>${cols.map((c) => {
    const [n, cls = "", k] = Array.isArray(c) ? c : [c];
    if (!L || !k || !L.can(k)) return `<th class="${cls}">${esc(n)}</th>`;
    const on = L.s === k;
    return `<th class="${cls}" aria-sort="${on ? (L.d > 0 ? "ascending" : "descending") : "none"}"><button class="th-s${on ? " on" : ""}" data-act="lt-h" data-l="${L.key}" data-k="${k}" title="Saralash">${esc(n)}${icon(on ? (L.d > 0 ? "chevU" : "chevD") : "sort", 12)}</button></th>`;
  }).join("")}</tr></thead>`;
}
function table(cols, rows, L) {
  return `<div class="table-wrap card"><table class="tbl">${thead(cols, L)}<tbody>${rows.join("")}</tbody></table></div>`;
}

// ================================================================== RO'YXATLAR: umumiy qidiruv, filtr va saralash
// Har bir bo'limda bir xil ishlaydi. ltList(kalit, qatorlar, cfg) → { rows — saralangan va filtrlangan, bar — boshqaruv qatori }
//   cfg.search: (qator) => qidiriladigan matn;  cfg.filters: [{ k, label, get(qator) → qiymat | [qiymatlar], opts?: [[qiymat, nomi]], test?(qator, qiymat), name?(qiymat) }]
//   cfg.sorts: [[kalit, nomi, get(qator), 1 | -1]] — birinchisi odatiy; bo'sh qiymatlar doim oxirida.
// Saralash shu qurilmada eslab qolinadi, filtr va qidiruv — bo'limdan chiqib kirguncha.
S.lt = {};
S.ltSort = LS.get("ltSort", {});
const ltState = (key) => (S.lt[key] ||= { f: {}, q: "" });
const ltText = (x) => String(x ?? "").toLowerCase().replace(/[ʻʼ‘’`]/g, "'");
function ltCmp(a, b) {
  const na = a === null || a === undefined || a === "", nb = b === null || b === undefined || b === "";
  if (na || nb) return na && nb ? 0 : na ? 2 : -2;  // ±2 — yo'nalishdan qat'i nazar oxirida
  if (typeof a === "string" || typeof b === "string") return Math.sign(String(a).localeCompare(String(b), "uz", { numeric: true, sensitivity: "base" }));
  return Math.sign(Number(a) - Number(b));
}
function ltSelect(attrs, label, items, cur) {
  const on = cur !== undefined && cur !== null && cur !== "";
  return `<select class="input${on ? " on" : ""}" ${attrs} aria-label="${esc(label)}"><option value="">${on ? `${esc(label)}: hammasi` : esc(label)}</option>${items.map(([v, n]) => `<option value="${esc(v)}" ${String(v) === String(cur ?? "") ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`;
}
// Telefonda (va juda ko'p filtr bo'lsa kompyuterda ham) filtrlar «Filtr» tugmasi ostida turadi
function ltMore(key, n, inner, always = S.wide) {
  if (!inner) return "";
  if (always) return inner;
  const open = !!S.lt[key]?.open;
  return `<button class="btn soft sm lt-tog" data-act="lt-open" data-l="${key}" aria-expanded="${open}">${icon("filter", 15)} Filtr${n ? ` <span class="n">${n}</span>` : ""}</button>${open ? `<div class="lt-more">${inner}</div>` : ""}`;
}
function ltList(key, rows, cfg) {
  const st = ltState(key), sorts = cfg.sorts || [];
  const filters = (cfg.filters || []).map((x) => {
    const opts = x.opts || [...new Set(rows.flatMap((r) => x.get(r) ?? []).filter((v) => v !== "").map(String))].sort(ltCmp).map((v) => [v, x.name ? x.name(v) : v]);
    if (st.f[x.k] && !opts.some(([v]) => String(v) === st.f[x.k])) delete st.f[x.k];  // ro'yxat yangilandi — bunday qiymat qolmagan
    return { ...x, opts };
  }).filter((x) => x.opts.length > 1 || st.f[x.k]);
  let out = rows;
  for (const x of filters) {
    const want = st.f[x.k];
    if (want) out = out.filter((r) => (x.test ? x.test(r, want) : [].concat(x.get(r) ?? []).map(String).includes(want)));
  }
  if (cfg.search && st.q) {
    const words = ltText(st.q).split(/\s+/).filter(Boolean), dig = st.q.replace(/\D/g, "");
    out = out.filter((r) => {
      const hay = ltText(cfg.search(r));
      return words.every((w) => hay.includes(w)) || (dig.length >= 4 && hay.replace(/\D/g, "").includes(dig));
    });
  }
  const saved = S.ltSort[key], cur = sorts.find((x) => x[0] === saved?.[0]) || sorts[0];
  const s = cur?.[0], d = cur ? (saved && saved[0] === s ? saved[1] : cur[3] || 1) : 1;
  const sort = (xs) => (!cur ? xs : xs.map((x, i) => [x, i]).sort((a, b) => {
    const c = ltCmp(cur[2](a[0]), cur[2](b[0]));
    return (Math.abs(c) === 2 ? c : c * d) || a[1] - b[1];
  }).map((x) => x[0]));
  const nf = Object.values(st.f).filter(Boolean).length, active = nf > 0 || !!st.q;
  const q = cfg.qHtml || !cfg.search ? cfg.qHtml || "" : `<input class="input q" type="search" id="lt-q-${key}" placeholder="${esc(cfg.ph || "Qidirish…")}" value="${esc(st.q)}" data-input="lt-q" data-l="${key}">`;
  const sel = filters.map((x) => ltSelect(`id="lt-f-${key}-${x.k}" data-change="lt-f" data-l="${key}" data-k="${x.k}"`, x.label, x.opts, st.f[x.k])).join("");
  const srt = sorts.length > 1 ? `<span class="lt-sort"><select class="input" id="lt-s-${key}" data-change="lt-s" data-l="${key}" aria-label="Saralash">${sorts.map(([k, n]) => `<option value="${k}" ${k === s ? "selected" : ""}>${esc(n)}</option>`).join("")}</select><button class="btn soft sm" data-act="lt-d" data-l="${key}" title="${d > 0 ? "O'sish tartibida" : "Kamayish tartibida"} — almashtirish" aria-label="Tartibni almashtirish">${icon(d > 0 ? "chevU" : "chevD", 15)}</button></span>` : "";
  const cnt = active ? `<span class="tiny">${out.length} / ${rows.length} · <button class="lnk" data-act="lt-clear" data-l="${key}">tozalash</button></span>` : "";
  // telefonda bitta qator: qidiruv + «Filtr» (saralash ham o'sha oynada); kompyuterda hammasi ochiq
  const tools = S.wide ? ltMore(key, nf, sel) + (cfg.extra || "") + srt : (cfg.extra || "") + ltMore(key, nf, sel + srt);
  const bar = rows.length > 1 || active || cfg.qHtml ? `<div class="filters lt">${q}${rows.length > 1 || active ? tools : cfg.extra || ""}${cnt}</div>` : cfg.extra ? `<div class="filters lt">${cfg.extra}</div>` : "";
  S.lt[key].cfg = { sorts: sorts.map((x) => [x[0], x[3] || 1]), s, d };
  return { key, rows: sort(out), sort, bar, s, d, active, can: (k) => sorts.some((x) => x[0] === k), total: rows.length };
}
const ltNone = (L, none) => (L.active ? `<div class="card">${empty("search", "Filtrga mos yozuv yo'q")}<div style="text-align:center"><button class="btn soft sm" data-act="lt-clear" data-l="${L.key}">Filtrni tozalash</button></div></div>` : none);
const L0 = (L, html) => L.bar + (L.rows.length ? html : ltNone(L, ""));
const ltSetSort = (key, s, d) => { S.ltSort[key] = [s, d]; LS.set("ltSort", S.ltSort); render(); };
function ltRefocus(id, pos) {
  const x = document.getElementById(id);
  if (!x) return;
  x.focus({ preventScroll: true });
  if (pos !== undefined) try { x.setSelectionRange(pos, pos); } catch (_) { /* search */ }
}
const LESSON_PILL = { done: "ok", no_show_student: "bad", no_show_teacher: "warn", cancelled: "grey", scheduled: "brand", in_progress: "gold" };
const lessonPill = (st) => pill(LESSON_PILL[st] || "grey", t("st_" + st));
const SLOT_CLS = { done: "done", no_show_student: "miss", no_show_teacher: "miss", cancelled: "cancel", in_progress: "live" };

// Sarlavha — hamma bo'limda bir xil: chapda bo'lim nomi, o'ngda amallar (qidiruv, yangilash, asosiy tugma).
// Bo'limning asosiy amali SCREENS.x.prime(d) → { act, label, ic, float }: kompyuterda sarlavhada, telefonda pastdagi «+» tugmasi.
// float — kompyuterda ham pastki burchakdagi «+» (Xodim qo'shish). Telefon (IP) tugmasi ham doim pastki o'ng burchakda (#ph).
function pageTitle() {
  const cur = curTab(), x = (S.wide ? null : tabsFor(S.me.user.role).find((n) => inNav(n, cur) && n.id !== "board")) || navFor(S.me.user.role).find((n) => inNav(n, cur)) || navNow().find((n) => inNav(n, cur));
  return x?.label || SCREENS[S.tab]?.title || "";
}
// Kun/tun — har bir bo'limda yuqori o'ng burchakdagi oxirgi tugma. Bosilganda ekran qayta chizilmaydi: yozilayotgan matn yo'qolmaydi.
const themeLabel = () => t(isDark() ? "theme_day" : "theme_night");
const themeIcon = () => icon(isDark() ? "sun" : "moon", 18);
const themeBtn = () => `<button class="icon-btn" data-act="theme" aria-label="${esc(themeLabel())}" title="${esc(themeLabel())}">${themeIcon()}</button>`;
function themeSync() {
  document.querySelectorAll('[data-act="theme"]').forEach((b) => { b.innerHTML = themeIcon(); b.title = themeLabel(); b.setAttribute("aria-label", themeLabel()); });
}
function topActs(prime) {
  const u = S.me.user, staff = u.role !== "student", p = S.me.profile;
  const refresh = `<button class="icon-btn" data-act="refresh" aria-label="Yangilash" title="Yangilash">${icon("refresh", 18)}</button>`;
  if (S.wide) return `<div class="top-acts">${staff ? `<button class="find" data-act="cmdk" title="Bo'lim yoki o'quvchini topish">${icon("search", 16)}<span>Qidirish</span><kbd>${MOD} K</kbd></button>` : ""}${refresh}
    ${prime && !prime.float ? `<button class="btn primary" data-act="${prime.act}">${icon(prime.ic || "plus", 17)} ${esc(prime.label)}</button>` : ""}${themeBtn()}</div>`;
  return `<div class="top-acts">${refresh}${staff ? `<button class="avatar" data-act="user-menu" aria-haspopup="menu" aria-label="Profil va sozlamalar">${esc(initials(u.name))}${p && !p.complete && !S.me.acting ? `<i class="todo"></i>` : ""}</button>` : ""}${themeBtn()}</div>`;
}
function topbar(subtitle, title) {
  const d = S.data[S.tab], scr = SCREENS[S.tab], prime = d && !(d instanceof Error) ? scr.prime?.(d) : null;
  const hi = S.me.user.role === "student" && S.tab === "home" && !title;
  const sub = subtitle || (hi ? t("hello") : "");
  return `<header class="top"><div class="grow">${sub ? `<div class="hello">${esc(sub)}</div>` : ""}<h1 class="page-title${(title || (hi ? S.me.user.name : pageTitle()) || "").length > 15 ? " long" : ""}">${esc(title || (hi ? S.me.user.name : pageTitle()))}</h1></div>${topActs(prime)}</header>`;
}

// O'qituvchi tanlanadigan joyda ro'yxat bo'sh bo'lsa — bo'sh tanlov o'rniga nima qilish kerakligi
function noTeachers(d) {
  const off = d.teachers_off || 0;
  return `<div class="banner"><span>${icon("alert", 18)}</span><div class="grow"><b>Faol o'qituvchi yo'q</b>
    <div class="tiny">${off ? `${off} ta o'qituvchi o'chirilgan — rahbar: Xodimlar → o'qituvchi → «Qayta yoqish». ` : ""}`
    + `Yangi o'qituvchi: rahbar «Xodimlar» → «+» → O'qituvchi, so'ng unga chiqqan havolani yuboradi. Qo'shilgach shu yerda darhol chiqadi.</div></div></div>`;
}

// Chap menyu: guruhlar yig'iladi (eslab qolinadi), butun menyu ixcham «ikonlar qatori»ga aylanadi
function sidebar() {
  const u = S.me.user, badges = S.badges || {}, cur = curTab(), groups = [];
  navNow().forEach((x) => { const g = groups[groups.length - 1]; if (g && g.name === x.g) g.items.push(x); else groups.push({ name: x.g, items: [x] }); });
  const cnt = (x) => (x.sub || [x.id]).reduce((a, id) => a + (badges[id] || 0), 0);
  const btn = (x) => `<button data-act="tab" data-tab="${x.id}" ${inNav(x, cur) ? 'aria-current="page"' : ""} ${S.rail ? `title="${esc(x.label)}"` : ""}>
      ${icon(x.ic, 18)}<span>${esc(x.label)}</span>${cnt(x) ? `<i class="badge">${cnt(x)}</i>` : ""}</button>`;
  const nav = groups.map((g) => {
    if (!g.name) return g.items.map(btn).join("");
    const open = S.rail || !S.folded[g.name] || g.items.some((x) => inNav(x, cur));
    const n = g.items.reduce((a, x) => a + cnt(x), 0);
    return `<div class="side-sec${open ? "" : " shut"}"><button class="side-group" data-act="side-fold" data-g="${esc(g.name)}" aria-expanded="${open}">
      <span>${esc(g.name)}</span>${!open && n ? `<i class="badge">${n}</i>` : ""}${icon("chevD", 14)}</button>
      <div class="side-items">${g.items.map(btn).join("")}</div></div>`;
  }).join("");
  const pr = S.me.profile, todo = pr && !pr.complete && !S.me.acting;
  return `<aside class="sidebar">
    <div class="side-brand"><div class="boot-mark sm">L</div><div class="sb-t"><b>Lisan Academy</b></div>
      <button class="icon-btn sb-rail" data-act="rail" title="${S.rail ? "Menyuni yoyish" : "Menyuni yig'ish"}" aria-label="${S.rail ? "Menyuni yoyish" : "Menyuni yig'ish"}">${icon("rail", 17)}</button></div>
    <nav class="side-nav" aria-label="Menyu">${nav}</nav>
    <div class="side-foot"><button class="side-user" data-act="user-menu" aria-haspopup="menu" title="Profil va chiqish"><span class="avatar">${esc(initials(u.name))}${todo ? `<i class="todo"></i>` : ""}</span>
      <span class="grow su-t"><b>${esc(u.name)}</b><span class="tiny">${esc(ROLE_NAMES[u.role] || u.role)}${todo ? ` · <span class="c-bad">profil ${pr.filled}/${pr.total}</span>` : ""}</span></span>${icon("sort", 15)}</button></div>
  </aside>`;
}

// Foydalanuvchi menyusi: profil, boshqa odam ko'rinishi, chiqish. Kompyuterda — kichik oyna, telefonda — pastki oyna
function userMenuHtml() {
  const u = S.me.user, p = S.me.profile;
  const b = (act, ic, label, extra = "", cls = "") => `<button class="${cls}" data-act="${act}" ${extra}>${icon(ic, 18)}<span class="grow">${esc(label)}</span></button>`;
  return `<div class="menu-u"><div class="avatar">${esc(initials(u.name))}</div><div class="grow"><b>${esc(u.name)}</b><div class="tiny">${esc(ROLE_NAMES[u.role] || u.role)}</div></div></div>
    <div class="menu-l"><hr>
    ${p ? `<button data-act="prof-open" data-id="me">${icon("user", 18)}<span class="grow">Mening profilim</span>${p.complete ? "" : pill("bad", `${p.filled}/${p.total}`)}</button>` : ""}
    ${S.me.can_switch ? b("act-open", "eye", actLabel()) : ""}
    ${localPanel() ? b("local-open", "home", "Shu kompyuterda ochish", 'title="Bot ishlayotgan kompyuterda: internet almashsa ham panel uzilmaydi"') : ""}
    ${PANEL ? `<hr>${b("logout", "logout", "Chiqish", "", "danger")}` : ""}</div>`;
}
function menuClose() { const m = $("#menu-pop"); if (!m) return false; m.remove(); document.querySelector('[data-act="user-menu"][aria-expanded="true"]')?.removeAttribute("aria-expanded"); return true; }
function userMenu(el) {
  if (menuClose()) return;
  if (!S.wide) return openSheet(userMenuHtml());
  const m = document.createElement("div"), r = el.getBoundingClientRect();
  m.id = "menu-pop";
  m.className = "menu-pop";
  m.setAttribute("role", "menu");
  m.innerHTML = userMenuHtml();
  m.style.left = `${Math.max(10, r.left)}px`;
  m.style.bottom = `${innerHeight - r.top + 6}px`;
  document.body.append(m);
  hydrate(m);
  el.setAttribute("aria-expanded", "true");
  m.querySelector(".menu-l button")?.focus({ preventScroll: true });
}
document.addEventListener("click", (e) => { if ($("#menu-pop") && !e.target.closest('[data-act="user-menu"]')) setTimeout(menuClose, 0); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && menuClose()) e.stopImmediatePropagation(); }, true);

function tabbar() {
  const tabs = tabsFor(S.me.user.role);
  const badges = S.badges || {};
  const cur = curTab();
  const inMore = !tabs.some((x) => inNav(x, cur));
  if (tabs.length < 2) return "";
  return `<nav class="tabbar" aria-label="Menyu">${tabs.map((x) => `
    <button data-act="tab" data-tab="${x.id}" ${inNav(x, cur) || (x.id === "more" && inMore) ? 'aria-current="page"' : ""}>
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
  const head = scr.head ? scr.head(data) : scr.top && !S.wide ? scr.top(data) : topbar();
  const prime = scr.prime && data && !(data instanceof Error) ? scr.prime(data) : null;
  const fab = prime && (!S.wide || prime.float) ? `<button class="fab" data-act="${prime.act}" aria-label="${esc(prime.label)}" title="${esc(prime.label)}">${icon(prime.ic || "plus", 24)}</button>` : "";
  const root = document.documentElement.classList;
  root.toggle("wide", S.wide);
  root.toggle("rail", S.wide && S.rail);
  root.toggle("has-fab", !!fab);
  root.toggle("acting", !!S.me.acting);
  const bar = profileBar();
  const key = S.tab + (data === undefined ? ":load" : ":data");
  const fade = key !== S.fadeKey ? " fade-in" : "";
  S.fadeKey = key;
  const calPrev = document.querySelector(".cal"), calTop = calPrev?.querySelector(".cal-body")?.scrollTop, calKey = calPrev?.dataset.cal;
  const navTop = document.querySelector(".side-nav")?.scrollTop;  // menyu joyi saqlanadi, tanlangan bo'lim doim ko'rinadi
  menuClose();
  $("#app").innerHTML = S.wide
    ? `${sidebar()}<main class="page${fade}${scr.full ? " full" : ""}">${actingBar()}${head}${bar}${hubBar()}${body}</main>${fab}`
    : `<main class="page${fade}">${actingBar()}${head}${profileBar()}${hubBar()}${body}</main>${fab}${tabbar()}`;
  if (S.wide) {
    const nav = document.querySelector(".side-nav"), on = nav?.querySelector('[aria-current="page"]');
    if (navTop) nav.scrollTop = navTop;
    if (on && (on.offsetTop < nav.scrollTop + 10 || on.offsetTop + on.offsetHeight > nav.scrollTop + nav.clientHeight - 10)) nav.scrollTop = on.offsetTop - nav.clientHeight / 2;
  }
  hydrate($("#app"));
  tick();
  if (!S.sheet) backSync();
  lmsRenderHook();
  calRenderHook(calTop, calKey);
  xPhotoHook();
}

// Telegram'ning «Orqaga» tugmasi: ichki sahifalarda va telefonda «Yana» ichidan ochilgan bo'limlarda
const underMore = () => !S.wide && S.tab !== "more" && !LMS_SUB.has(S.tab) && !!SCREENS.more && tabsFor(S.me.user.role).some((x) => x.id === "more") && !tabsFor(S.me.user.role).some((x) => inNav(x, S.tab));
function backSync() { try { LMS_SUB.has(S.tab) || underMore() ? tg?.BackButton?.show() : tg?.BackButton?.hide(); } catch (_) { /* */ } }

// Rahbar boshqa odam sifatida ishlayotganini doim ko'rsatib turadi
function actingBar() {
  const a = S.me.acting;
  if (!a) return "";
  return `<div class="acting-bar" role="status">${icon("eye", 18)}<div class="grow"><div class="ab-t"><b>${esc(a.name)}</b> · ${esc(ROLE_NAMES[a.role] || a.role)}</div>
    <div class="tiny">Siz (${esc(a.real_name)}) uning ko'rinishida ishlayapsiz</div></div>
    <button class="btn sm" data-act="act-switch" title="Boshqa odamni tanlash" aria-label="Boshqa odamni tanlash">${icon("swap", 16)}<span class="ab-l">Boshqasi</span></button>
    <button class="btn sm white" data-act="act-exit">${icon("logout", 16)} Qaytish</button></div>`;
}

// Xodim profili to'liq emas — har ekranda qisqa eslatma (o'qituvchiga: to'ldirmaguncha o'quvchi biriktirilmaydi)
function profileBar() {
  const p = S.me.profile;
  if (!p || p.complete || S.profHide || S.me.acting || (S.tab === "board" && S.me.user.role === "owner")) return "";  // rahbar bosh sahifasida faqat 5 ta ko'rsatkich
  return `<div class="prof-bar${p.required ? " bad" : ""}" title="${p.required ? "To'ldirmaguningizcha sizga yangi o'quvchi va sinov darsi biriktirilmaydi" : "F.I.Sh, tug'ilgan sana, telefon, Telegram, rasm va boshqalar"}">
    <span class="grow"><b>Profil to'liq emas: ${p.filled}/${p.total}</b><span class="pb-t"> — ${p.required ? "to'ldirmaguningizcha yangi o'quvchi biriktirilmaydi" : "majburiy ma'lumotlarni to'ldiring"}</span></span>
    <button class="btn xs" data-act="prof-open" data-id="me">To'ldirish</button>
    <button class="btn ghost xs icon-only" data-act="prof-hide" aria-label="Yopish">${icon("x", 15)}</button></div>`;
}

// ---- Profil (majburiy ma'lumotlar): A shaxsiy, B malaka, C dars sozlamalari, D hujjatlar
const PROF_WD = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];
function profField(f, d) {
  const id = "pr-" + f.key, dis = d.can_edit ? "" : " disabled";
  const draft = S.sel.profDraft || {};
  const v = f.key in draft && !["file", "auto"].includes(f.type) ? draft[f.key] : f.value;
  // majburiy — qizil yulduzcha; bo'sh bo'lsa «majburiy» belgisi. Ixtiyoriy maydonda belgi yo'q
  const miss = (f.req ? ` <span class="req" aria-hidden="true">*</span>` : "") + (f.req && !f.filled ? ` <span class="pill bad tiny-pill">majburiy</span>` : "");
  const label = `<label for="${id}">${esc(f.label)}${miss}</label>`;
  const hint = f.hint ? `<div class="tiny">${esc(f.hint)}</div>` : "";
  if (f.type === "auto") return `<div class="field"><label>${esc(f.label)}${miss}</label><div class="input ro">${esc(v || "bot orqali kirganda o'zi yoziladi")}</div></div>`;
  if (f.type === "telegram") {
    if (f.linked) return `<div class="field"><label>${esc(f.label)}${miss}</label><div class="input ro">${icon("check", 14)} ${esc(f.value || "ulangan")}</div><div class="tiny">Botga ulangan — o'zi yozildi</div></div>`;
    return `<div class="field">${label}<input class="input" id="${id}" placeholder="@username" value="${esc(v || "")}"${dis}>${hint}</div>`;
  }
  if (f.type === "textarea") return `<div class="field">${label}<textarea class="input" id="${id}" rows="3"${dis}>${esc(v || "")}</textarea>${hint}</div>`;
  if (f.type === "select") return `<div class="field">${label}<div class="seg" id="${id}" data-v="${esc(v || "")}">${f.options.map((o) => `<button type="button" data-act="prof-seg" data-v="${esc(o)}" aria-pressed="${o === v}"${dis}>${esc(o)}</button>`).join("")}</div>${hint}</div>`;
  if (f.type === "multi") {
    const on = new Set(v || []);
    return `<div class="field"><label>${esc(f.label)}${miss}</label><div class="prof-multi" id="${id}">${f.codes.map((c, i) => `<label class="chk"><input type="checkbox" value="${esc(c)}" ${on.has(c) ? "checked" : ""}${dis}><span>${esc(f.options[i])}</span></label>`).join("")}</div></div>`;
  }
  if (f.type === "hours") {
    const h = v || {};
    const hv = (x) => (Array.isArray(x) ? x.join(", ") : x || "");  // saqlangan (ro'yxat) yoki yozilgan (matn)
    return `<div class="field"><label>${esc(f.label)}${miss}</label><div class="tiny">Masalan: 16:00-24:00, 04:00-10:00 · bo'sh — dam olish kuni</div>
      <div class="prof-hours" id="${id}">${PROF_WD.map((w, i) => `<div class="ph-row"><span>${w}</span><input class="input" data-d="${i}" value="${esc(hv(h[String(i)]))}" placeholder="dam"${dis}></div>`).join("")}</div>
      ${d.can_edit ? `<button type="button" class="btn plain sm" data-act="prof-copy">${icon("copy", 16)} Dushanbadagini hamma ish kunlariga (Du–Sha)</button>` : ""}
      ${d.free_hours !== undefined ? `<div class="tiny">Kelgusi 7 kunda bo'sh: <b>${d.free_hours} soat</b> (darslardan tashqari, avtomatik)</div>` : ""}</div>`;
  }
  if (f.type === "file") {
    return `<div class="field"><label>${esc(f.label)}${miss}</label><div class="row" style="gap:8px;flex-wrap:wrap">
      ${v ? `<button type="button" class="btn soft sm" data-act="prof-file-view" data-k="${f.key}">${icon("eye", 16)} ${esc(v.name || "fayl")}</button>` : `<span class="tiny">Fayl yuklanmagan</span>`}
      ${d.can_edit ? `<label class="btn plain sm">${icon("upload", 16)} ${v ? "Almashtirish" : "Yuklash"}<input type="file" hidden data-prof-file="${f.key}" accept="${f.accept === "image" ? "image/jpeg,image/png,image/webp" : "image/jpeg,image/png,image/webp,application/pdf"}"></label>` : ""}</div></div>`;
  }
  const type = f.type === "date" ? "date" : f.type === "int" ? "number" : f.type === "phone" ? "tel" : "text";
  return `<div class="field">${label}<input class="input" id="${id}" type="${type}" ${type === "number" ? 'inputmode="numeric" min="0" max="60"' : ""} value="${esc(v ?? "")}"${dis}>${hint}</div>`;
}

async function profileSheet(id, draft = null) {
  const d = await run(() => api(`staff/${id}/profile`));
  if (!d) return;
  S.sel.prof = { id, d };
  S.sel.profDraft = draft;  // fayl yuklanganda yozilgan (hali saqlanmagan) matnlar yo'qolmasin
  const pct = Math.round((d.filled / Math.max(1, d.total)) * 100);
  const byKey = Object.fromEntries(d.fields.map((f) => [f.key, f]));
  const req = (d.required_keys || []).map((k) => byKey[k]).filter(Boolean);
  const reqHtml = `<section class="card flat prof-g prof-req"><div class="between"><b>Majburiy ma'lumotlar</b>${d.complete ? pill("ok", "to'liq") : pill("bad", `${d.total - d.filled} ta bo'sh`)}</div>
    ${req.map((f) => profField(f, d)).join("")}</section>`;
  const optGroups = Object.entries(d.groups).map(([g, name]) => {
    const fs = d.fields.filter((f) => f.group === g && !f.req);
    if (!fs.length) return "";
    const done = fs.filter((f) => f.filled).length;
    return `<details class="card flat prof-g"><summary><b>${g}. ${esc(name)}</b> <span class="tiny">${done}/${fs.length}</span></summary>${fs.map((f) => profField(f, d)).join("")}</details>`;
  }).join("");
  openSheet(`<h3>Profil: ${esc(d.name)}</h3>
    <div class="row" style="gap:10px;margin:6px 0 10px"><div class="bar grow ${d.complete ? "" : "gold"}"><i style="width:${pct}%"></i></div><b>Majburiy ${d.filled}/${d.total}</b></div>
    ${d.complete ? `<div class="banner ok">${icon("check", 18)}<div class="grow">Majburiy ma'lumotlar to'liq</div></div>`
      : `<div class="banner bad">${icon("alert", 18)}<div class="grow">Yulduzchali (<span class="req">*</span>) maydonlar to'ldirilmaguncha profil saqlanmaydi${d.role === "teacher" ? " va o'qituvchiga o'quvchi yoki sinov darsi biriktirilmaydi" : ""}. Avval rasm va fayllarni yuklang, keyin «Saqlash».</div></div>`}
    <div id="prof-form">${reqHtml}
      ${optGroups ? `<h2 class="sec" style="margin-top:14px">Qo'shimcha ma'lumotlar<small>ixtiyoriy · keyinroq to'ldirsa bo'ladi</small></h2>${optGroups}` : ""}</div>
    ${d.groups.D ? "" : `<div class="tiny" style="margin:6px 0">Hujjatlar va to'lov bo'limi faqat rahbariyatga va xodimning o'ziga ko'rinadi.</div>`}
    <div id="prof-err"></div>
    ${d.can_edit ? `<button class="btn primary block" data-act="prof-save">${icon("check", 18)} Saqlash</button>` : `<div class="tiny">Faqat xodimning o'zi yoki rahbar/administrator tahrirlaydi.</div>`}`);
  document.querySelectorAll("[data-prof-file]").forEach((inp) => inp.addEventListener("change", async () => {
    const file = inp.files?.[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) return toast("Fayl 10 MB gacha bo'lsin", "bad");
    const fd = new FormData();
    fd.append("file", file, file.name);
    const draft = d.can_edit ? profCollect() : null;
    try { await upload(`staff/${id}/profile/file/${inp.dataset.profFile}`, fd); toast("✅ Fayl saqlandi"); profileSheet(id, draft); profRefresh(); } catch (e) { toast(e.message, "bad"); }
  }));
}

function profCollect() {
  const d = S.sel.prof.d, out = {};
  for (const f of d.fields) {
    if (!d.can_edit || ["auto", "file"].includes(f.type) || (f.type === "telegram" && f.linked)) continue;
    const el = $("#pr-" + f.key);
    if (!el) continue;
    if (f.type === "select") out[f.key] = el.dataset.v || null;
    else if (f.type === "multi") out[f.key] = [...el.querySelectorAll("input:checked")].map((x) => x.value);
    else if (f.type === "hours") { const h = {}; el.querySelectorAll("input[data-d]").forEach((x) => { h[x.dataset.d] = x.value.trim(); }); out[f.key] = h; }
    else out[f.key] = el.value.trim();
  }
  return out;
}

// Profil saqlangach: yuqoridagi eslatma va Xodimlar ro'yxati yangilansin
async function profRefresh() {
  try { const m = await api("me"); S.me.profile = m.profile; } catch (_) { /* */ }
  if (S.data.people !== undefined) load("people", true); else render();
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

// Olib tashlangan bo'limlar (eski havolalar, bot tugmalari): xodimga yangi joyi ochiladi
const GONE_TABS = { leads: "crm", crm_tasks: "tasks" };
function tabAlias(tab) {
  if (S.me?.user?.role === "student") return ["materials", "exercises", "learn"].includes(tab) ? "study" : tab;
  return GONE_TABS[tab] || (["materials", "exercises", "learn"].includes(tab) ? "lms" : tab);
}
function go(tab, back = false) {
  tab = tabAlias(tab);
  if (!SCREENS[tab]) return;
  if (PANEL && !back && !LMS_SUB.has(tab)) try { history[S.tab && S.tab !== tab ? "pushState" : "replaceState"]({ tab }, "", "?tab=" + tab); } catch (_) { /* */ }
  S.tab = tab;
  haptic("select");
  window.scrollTo({ top: 0 });
  if (S.data[tab] === undefined || S.data[tab] instanceof Error) load(tab);
  else { render(); load(tab, true); }
}

window.addEventListener("popstate", (e) => {
  if (!S.me || !e.state?.tab) return;
  if (S.sheet) closeSheet(true);
  go(e.state.tab, true);
});

// ------------------------------------------------------------------ bottom sheet
function openSheet(html, onMount) {
  closeSheet(true);
  const root = $("#sheet-root");
  root.innerHTML = `<div class="backdrop" data-act="close-sheet"></div><section class="sheet" role="dialog" aria-modal="true"><div class="grab"></div><button class="sheet-x" data-act="close-sheet" aria-label="Yopish">${icon("x", 18)}</button><div class="inner">${html}</div></section>`;
  S.sheet = true;
  try { tg?.BackButton?.show(); } catch (_) { /* */ }
  hydrate(root);
  onMount?.(root);
  const first = root.querySelector(".sheet.nofocus") ? null : root.querySelector("textarea, input");
  if (first && !matchMedia("(pointer:coarse)").matches) first.focus();
}
// Ochiq oynaning ichini yangilash (qayta ochilmaydi — animatsiya va joy saqlanadi)
function sheetUpdate(html) {
  const inner = S.sheet && $("#sheet-root .sheet .inner");
  if (!inner) return openSheet(html);
  const strip = inner.querySelector(".pick-days")?.scrollLeft || 0;
  inner.innerHTML = html;
  hydrate(inner);
  const nd = inner.querySelector(".pick-days");
  if (nd) nd.scrollLeft = strip;
}
function closeSheet(silent) {
  vtStop();
  vfsExit();
  closeViewer();
  $("#sheet-root").innerHTML = "";
  S.sheet = null;
  if (S.me) backSync();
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
  document.querySelectorAll("[data-nowline]").forEach((el) => {
    el.style.top = (calMin(new Date(now).toISOString()) - +el.dataset.nowline * 60) * +el.dataset.px + "px";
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
  const les = lessonNow(home.upcoming) || home.upcoming[0];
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
    ${joinButton(les, "btn btn-white block", "btn btn-ghost-w block")}
    ${canAbsent ? `<button class="btn btn-ghost-w block" data-act="st-absent" data-id="${les.id}">${icon("userx", 18)} ${esc(t("teacher_absent"))}</button>` : ""}
  </section>`;
}

// Hozir qaysi dars: vaqti hozirga eng yaqini. O'quvchi ham, o'qituvchi ham AYNAN shu qoidada tanlaydi (serverda —
// room.closeness): har xil tanlansa, ikkalasi ikki xil video xonada bir-birini kutib qoladi.
function lessonNow(list) {
  const now = Date.now(), at = (l) => new Date(l.starts_at).getTime();
  const away = (l) => Math.max(at(l) - now, now - at(l) - l.duration * 60000, 0);
  const live = (l) => l.status === "in_progress";
  return (list || []).filter((l) => live(l) || (l.status === "scheduled" && now <= at(l) + (l.duration + 30) * 60000))
    .sort((a, b) => away(a) - away(b) || live(b) - live(a) || Math.abs(now - at(a)) - Math.abs(now - at(b)))[0];
}

// Darsga kirish: ilova ichidagi video xona (yoki eski tartibda — Zoom havolasi)
function joinButton(les, cls, idleCls) {
  if (S.me.policy.video !== "zoom") {
    return les.room_open ? `<button class="${cls}" data-act="room-join" data-id="${les.id}">${icon("video", 20)} ${esc(t("join"))}</button>`
      : `<button class="${idleCls}" disabled>${icon("video", 20)} ${esc(t("join_soon"))}</button>`;
  }
  return les.join_url ? `<button class="${cls}" data-act="open-url" data-url="${esc(les.join_url)}">${icon("video", 20)} ${esc(t("join"))}</button>`
    : `<button class="${idleCls}" disabled>${icon("video", 20)} ${esc(t("join_soon"))}</button>`;
}

// Lid (sinov bosqichi): faqat sinov darsi — ilovaning to'liq bo'limlari rozi bo'lgach ochiladi.
// Botda anketa to'ldirgan bo'lsa — shu anketa bo'yicha dashboard (kurs, daraja, shtat, sinov vaqti, keyingi qadamlar).
const LESSON_LANG = { uz: "O'zbekcha", ru: "Русский", en: "English" };
// Sinov vaqtini o'quvchi o'zi tanlay oladimi (menejerga o'tgan bo'lsa ham — qayta ko'rib tanlaydi)
function anCanPick(h) {
  const a = h?.anketa;
  if (!a || !a.course_code || !a.tz || a.trial) return false;
  return !(h.recent || []).some((l) => l.kind === "trial" && l.status === "done");
}

function anketaHome(h) {
  const a = h.anketa;
  const tr = a.trial;
  const done = (tr && tr.status === "done") || h.recent.some((l) => l.kind === "trial" && l.status === "done");
  const live = lessonNow(h.upcoming.filter((l) => l.kind === "trial")) || lessonNow(h.upcoming) || h.upcoming[0];
  const canChange = a.can_change && tr && tr.status === "scheduled" && minsUntil(tr.starts_at) > 30;
  const canPick = anCanPick(h);
  const step = (n, on, title, sub) => `<div class="item"><div class="ic" style="background:${on ? "var(--ok-soft)" : "var(--surface-2)"};color:${on ? "var(--ok)" : "var(--ink-3)"}">${on ? icon("check", 18) : n}</div><div class="grow"><div class="t">${esc(title)}</div><div class="s">${esc(sub)}</div></div></div>`;
  let hero;
  if (live && !done) {
    hero = heroLesson(h).replace(/<\/section>\s*$/, `${tr?.confirmed ? `<div class="meta"><span class="glass">${icon("check", 14)} ${esc(t("an_confirmed"))}</span></div>` : ""}
      ${canChange ? `<button class="btn btn-ghost-w block" data-act="an-slots">${icon("swap", 18)} ${esc(t("an_change"))}</button>` : ""}</section>`);
  } else {
    const msg = done ? t("lead_after") : canPick ? t("an_s1d_wait") : a.manager ? t("an_manager") : t("lead_wait");
    hero = `<section class="hero"><div class="label">${icon("calendar", 16)} ${esc(t("lead_trial"))}</div>
      <div class="when" style="font-size:1.35rem">${esc(msg)}</div>
      ${canPick ? `<button class="btn btn-white block" data-act="an-slots">${icon("calendar", 18)} ${esc(t("an_pick"))}</button>` : ""}</section>`;
  }
  const goal = a.course_code ? t("an_goal_" + a.course_code) : "";
  const row = (k, v) => v ? `<dt>${esc(t(k))}</dt><dd>${esc(v)}</dd>` : "";
  const anketa = `<div class="card"><h2 class="sec" style="margin:0 0 10px">${esc(t("an_title"))}${pill("ok", t("an_s0"))}</h2>
    <dl class="kv" style="margin:0">${row("an_course", a.course)}${row("an_level", a.level)}${row("an_state", a.state ? `${a.state}${a.zone ? " · " + a.zone : ""}` : "")}
      ${row("an_lang", LESSON_LANG[a.lang] || "")}${row("an_trial", tr ? `${tr.local} · ${t("an_min", { n: tr.minutes })}${tr.teacher ? " · " + tr.teacher : ""}` : "")}
      <dt>${esc(t("an_need"))}</dt><dd>${a.situation ? esc(a.situation) : `<span class="muted">${esc(t("an_need_none"))}</span>`}</dd></dl>
    ${goal && goal !== "an_goal_" + a.course_code ? `<div class="an-goal">${icon("star", 16)}<div><b>${esc(t("an_goal"))}</b><div class="tiny">${esc(goal)}</div></div></div>` : ""}</div>`;
  const steps = `<div class="card"><div class="list">
    ${step(1, true, t("an_s0"), t("an_s0d"))}
    ${step(2, !!tr || done, tr ? t("an_s1") : t("an_s1_wait"), tr ? `${tr.local}${a.zone ? " (" + a.zone + ")" : ""}` : t("an_s1d_wait"))}
    ${step(3, done, t("lead_s2"), t("lead_s2d"))}${step(4, false, t("lead_s3"), t("lead_s3d"))}</div></div>`;
  const expect = done ? "" : `<h2 class="sec">${esc(t("an_expect"))}</h2><div class="card"><div class="list">
    ${["an_expect1", "an_expect2", "an_expect3"].map((k, i) => `<div class="item"><div class="ic" style="background:var(--brand-soft);color:var(--brand)">${icon(["chart", "book", "help"][i], 18)}</div><div class="grow"><div class="t">${esc(t(k))}</div></div></div>`).join("")}</div></div>`;
  return `<div class="cols"><div class="col">${hero}${anketa}</div>
    <div class="col">${steps}${expect}
    <button class="btn plain block" data-act="st-help">${icon("help", 18)} ${esc(t("help"))}</button></div></div>${catStrip(h.catalog)}`;
}

function leadHome(h) {
  if (h.anketa) return anketaHome(h);
  const trial = lessonNow(h.upcoming.filter((l) => l.kind === "trial")) || lessonNow(h.upcoming) || h.upcoming[0];
  const done = h.recent.find((l) => l.kind === "trial" && l.status === "done");
  const step = (n, on, title, sub) => `<div class="item"><div class="ic" style="background:${on ? "var(--ok-soft)" : "var(--surface-2)"};color:${on ? "var(--ok)" : "var(--ink-3)"}">${on ? icon("check", 18) : n}</div><div class="grow"><div class="t">${esc(title)}</div><div class="s">${esc(sub)}</div></div></div>`;
  return `<div class="cols"><div class="col">${trial ? heroLesson(h) : `<section class="hero"><div class="label">${icon("calendar", 16)} ${esc(t("lead_trial"))}</div>
      <div class="when" style="font-size:1.35rem">${esc(done ? t("lead_after") : t("lead_wait"))}</div></section>`}</div>
    <div class="col"><div class="card"><div class="list">
      ${step(1, !!trial || !!done, t("lead_s1"), t("lead_s1d"))}${step(2, !!done, t("lead_s2"), t("lead_s2d"))}${step(3, false, t("lead_s3"), t("lead_s3d"))}</div></div>
    <button class="btn plain block" data-act="st-help">${icon("help", 18)} ${esc(t("help"))}</button></div></div>${catStrip(h.catalog)}`;
}

function consentSheet() {
  openSheet(`<h3>${icon("shield", 20)} ${esc(t("rules"))}</h3><div class="consent-text">${tgHtml(S.me.consent_text || "")}</div>
    <button class="btn primary block" data-act="consent-ok">${icon("check", 18)} ${esc(t("agree"))}</button>`);
}

function studentBanners(h) {
  const out = [];
  const e = h.enrollment;
  if (e && e.overdue_days >= 0) out.push(`<div class="banner bad tappable" data-act="tab" data-tab="pay"><span class="ic bad action-ic">${icon("alert", 20)}</span><div class="grow"><b>${esc(t("pay_overdue"))}</b><div class="tiny">${esc(t("pay_overdue_s"))}</div></div>${icon("chevR", 18)}</div>`);
  else if (e && h.balance <= 2 && h.balance >= 0 && !h.awaiting_payment) out.push(`<div class="banner tappable" data-act="tab" data-tab="pay"><span>${icon("card", 20)}</span><div class="grow"><b>${esc(t("balance_low"))}</b><div class="tiny">${esc(t("next_payment"))}: ${e.next_due ? esc(fmtDate(e.next_due)) : "—"}</div></div>${icon("chevR", 18)}</div>`);
  if (S.me.policy.self_schedule && e && e.status === "pending_schedule" && e.has_teacher) out.push(`<div class="banner brand tappable" data-act="wk-open"><span>${icon("calendar", 20)}</span><div class="grow"><b>${esc(t("wk_pick"))}</b><div class="tiny">${esc(t("wk_banner_s"))}</div></div>${icon("chevR", 18)}</div>`);
  if (h.awaiting_payment) out.push(`<div class="banner brand"><span>${icon("clock", 20)}</span><div class="grow"><b>${esc(t("pay_pending"))}</b><div class="tiny">${esc(t("pay_pending_s"))}</div></div></div>`);
  if (h.feedback_lesson_id) out.push(`<div class="banner tappable" data-act="st-rate" data-id="${h.feedback_lesson_id}"><span style="color:var(--gold)">${icon("star", 20)}</span><div class="grow"><b>${esc(t("rate"))}</b><div class="tiny">${esc(t("rate_s"))}</div></div>${icon("chevR", 18)}</div>`);
  return out.join("");
}

SCREENS.home = {
  async load() {  // katalog lentasi — alohida so'rov; xato bo'lsa bosh sahifa baribir ochiladi
    const [h, c] = await Promise.all([api("student/home"), api("catalog").catch(() => null)]);
    h.catalog = c ? c.courses : [];
    return h;
  },
  view(h) {
    if (S.me.full === false) return leadHome(h);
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
      <button class="action" data-act="st-resched-list"><span class="ic grey">${icon("swap")}</span>${esc(t("reschedule"))}</button>
      <button class="action" data-act="st-freeze"><span class="ic grey">${icon("snow")}</span>${esc(t("freeze"))}</button>
      <button class="action" data-act="st-help"><span class="ic grey">${icon("help")}</span>${esc(t("help"))}</button>
      <button class="action" data-act="st-msg"><span class="ic grey">${icon("msg")}</span>${esc(t("write_teacher"))}</button>
    </div>
    ${h.recent.length ? `<h2 class="sec">${esc(t("recent"))}</h2><div class="card"><div class="list">${h.recent.slice(0, 5).map((l) => `
      <div class="item"><div class="ic ${l.status === "done" ? "ok" : l.status === "cancelled" ? "" : "bad"}" style="background:var(--surface-2)">${icon(l.status === "done" ? "check" : l.status === "cancelled" ? "x" : "alert", 18)}</div>
      <div class="grow"><div class="t">${esc(fmtDate(l.starts_at))}</div><div class="s">${fmtTime(l.starts_at)} · ${esc(l.teacher)}</div></div>${lessonPill(l.status)}</div>`).join("")}</div></div>` : ""}</div></div>${catStrip(h.catalog)}`;
  },
};

function lessonSlot(l, { teacher = false } = {}) {
  const cls = [SLOT_CLS[l.status] || "", l.kind === "trial" ? "trial" : ""].join(" ");
  return `<div class="slot ${cls}">
    <div class="time">${fmtTime(l.starts_at)}${teacher ? "" : `<small>${esc(tzAbbr(l.starts_at))}</small>`}</div>
    <div class="card tappable" data-act="${teacher ? "tc-lesson" : "st-lesson"}" data-id="${l.id}">
      <div class="between"><b>${esc(teacher ? l.student : t("lesson"))}</b>${lessonPill(l.status)}</div>
      <div class="tiny">${esc(teacher ? [S.me.user.role !== "teacher" ? l.teacher : "", l.level, l.goal].filter(Boolean).join(" · ") || "—" : t("with_teacher") + ": " + l.teacher)}${l.kind === "trial" ? " · " + esc(t("trial")) : l.kind === "makeup" ? " · qayta dars" : ""}</div>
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

// O'quvchi haftalik jadvalni o'zi tanlaydi: kunlar (tepada) → shu kundagi bo'sh vaqtlar
function wkSheet() {
  const { d, pick, day } = S.wk;
  const wds = tArr("wds");
  const n = Object.keys(pick).length;
  const opt = d.options.find((o) => o.wd === day);
  const days = [0, 1, 2, 3, 4, 5, 6].map((wd) => {
    const has = d.options.some((o) => o.wd === wd);
    return `<button class="pick-day${pick[wd] ? " on" : ""}" data-act="wk-day" data-v="${wd}" aria-pressed="${wd === day}" ${has ? "" : "disabled"}>
      <b>${esc(wds[wd])}</b><small>${pick[wd] ? esc(pick[wd]) : has ? "·" : "—"}</small></button>`;
  }).join("");
  const body = !d.options.length ? `<div class="banner"><span>${icon("clock", 18)}</span><div class="grow">${esc(t("wk_none"))}</div></div>`
    : `<div class="pick-days">${days}</div>
      <div class="tiny" style="margin:2px 2px 8px">${esc(LOC[lang()].wd[(day + 1) % 7])}</div>
      ${opt ? `<div class="pick-times">${opt.times.map((tm) => `<button data-act="wk-time" data-v="${tm}" aria-pressed="${pick[day] === tm}">${tm}</button>`).join("")}</div>`
        : `<div class="muted">${esc(t("wk_day_none"))}</div>`}`;
  sheetUpdate(`<h3>${icon("calendar", 20)} ${esc(t(d.pending ? "wk_pick" : "wk_change"))}</h3>
    <div class="muted">${esc(t("wk_pick_s", { n: d.days, t: d.teacher || "—" }))}</div>
    <div class="tiny" style="margin-top:4px">${esc(t("wk_hint", { z: d.tz }))}${d.pending ? "" : " · " + esc(t("wk_keep", { h: S.me.policy.resched_hours }))}</div>
    ${body}
    <div class="pick-foot"><span class="pill ${n === d.days ? "ok" : "grey"}">${esc(t("wk_count", { a: n, n: d.days }))}</span>
      <button class="btn primary" data-act="wk-save" ${n === d.days ? "" : "disabled"}>${icon("check", 18)} ${esc(t("wk_save"))}</button></div>`);
}

// Darsni ko'chirish: kunlar → shu kundagi bo'sh vaqtlar; bosilishi bilan dars ko'chadi
// Kun tugmasining tepasi: «Bugun» / «Ertaga», qolganida hafta kuni (sana pastida)
function mvDayTop(day, iso) {
  const rd = relDay(iso).split(",")[0];
  if (rd !== fmtDate(iso, false)) return rd;
  return tArr("wds")[(new Date(day + "T12:00:00Z").getUTCDay() + 6) % 7] || rd;
}
function mvSheet() {
  const { d, day } = S.mv;
  const days = [...new Map(d.slots.map((x) => [x.day, x.start])).entries()];
  const times = d.slots.filter((x) => x.day === day);
  sheetUpdate(`<h3>${icon("swap", 20)} ${esc(t("reschedule"))}</h3><div class="muted">${esc(t("mv_s"))}</div>
    <div class="tiny" style="margin-top:4px">${esc(t("rule_resched", { h: S.me.policy.resched_hours, n: S.me.policy.resched_per_package }))}</div>
    ${!d.slots.length ? `<div class="banner"><span>${icon("clock", 18)}</span><div class="grow">${esc(t("mv_none"))}</div></div>`
      : `<div class="pick-days scroll">${days.map(([k, iso]) => `<button class="pick-day" data-act="mv-day" data-v="${k}" aria-pressed="${k === day}"><b>${esc(mvDayTop(k, iso))}</b><small>${esc(fmtDate(iso, false))}</small></button>`).join("")}</div>
      <div class="pick-times">${times.map((x) => `<button data-act="mv-pick" data-v="${x.start}">${x.time}</button>`).join("")}</div>`}`);
}

// ------------------------------------------------------------------ kurslar katalogi (o'quvchi)
// Har kursning o'z rangi (gradient muqova) va belgisi; matn — panelda Sozlamalar → Kurslar → «Katalog»
const catVars = (th) => `--c1:${esc(th.c1)};--c2:${esc(th.c2)}`;
const catPrice = (c) => (c.price ? money(c.price).replace(/\.00$/, "") : "");
function catCover(c, big = false) {
  return `<div class="cat-cover${big ? " big" : ""}" style="${catVars(c.theme)}" aria-hidden="true"><i class="cat-o1"></i><i class="cat-o2"></i>
    <span class="cat-ic">${icon(c.theme.icon, big ? 34 : 26)}</span>${c.mine ? `<span class="cat-badge">${icon("check", 12)} ${esc(t("cat_mine"))}</span>` : ""}</div>`;
}
function catCard(c) {
  return `<button class="cat-card" data-act="cat-open" data-id="${c.id}" style="${catVars(c.theme)}">${catCover(c)}
    <span class="cat-body"><b>${esc(c.name)}</b>${c.tagline ? `<span class="cat-tag">${esc(c.tagline)}</span>` : ""}
      <span class="cat-foot">${c.price ? `<span class="cat-price">${esc(t("cat_price", { p: catPrice(c) }))}</span>` : "<span></span>"}<span class="cat-go">${esc(t("cat_more"))} ${icon("chevR", 14)}</span></span></span></button>`;
}
function catList(list, back = false) {
  const head = back ? lmsHead("", t("cat_title")) : `<header class="cat-head"><h1>${esc(t("cat_title"))}</h1><div class="muted">${esc(t("cat_sub"))}</div></header>`;
  return `${head}${list.length ? `<div class="cat-grid">${list.map(catCard).join("")}</div>` : `<div class="card">${empty("grad", t("cat_empty"))}</div>`}`;
}
// Bosh sahifada — gorizontal lenta
function catStrip(list) {
  if (!list || !list.length) return "";
  return `<h2 class="sec">${esc(t("cat_title"))}<button class="sec-link" data-act="cat-all">${esc(t("cat_all"))} ${icon("chevR", 14)}</button></h2>
    <div class="cat-strip">${list.map(catCard).join("")}</div>`;
}
function catPage(c) {
  const isLead = S.me.full === false;
  const sec = (title, inner) => `<section class="card cat-sec"><h2 class="sec" style="margin:0 0 10px">${esc(title)}</h2>${inner}</section>`;
  const bullets = (xs, ic) => `<ul class="cat-ul">${xs.map((x) => `<li><span class="cat-li-ic">${icon(ic, 14)}</span><span>${esc(x)}</span></li>`).join("")}</ul>`;
  const prog = c.program.length ? `<ol class="cat-prog">${c.program.map((m, i) => `<li><span class="cat-num">${i + 1}</span><span class="grow">${esc(m.title)}</span>${m.lessons ? `<small>${esc(t("cat_lessons", { n: m.lessons }))}</small>` : ""}</li>`).join("")}</ol>` : "";
  const facts = [c.lms?.modules ? t("cat_modules", { n: c.lms.modules }) : "", c.lms?.lessons ? t("cat_lessons", { n: c.lms.lessons }) : "", c.teachers ? t("cat_teachers", { n: c.teachers }) : ""].filter(Boolean);
  let cta;
  if (c.mine && !isLead) cta = c.lms ? `<button class="btn primary block" data-act="lms-course" data-id="${c.lms.id}">${icon("book", 18)} ${esc(t("cat_study"))}</button>` : "";
  else if (isLead && anCanPick(S.data.home)) cta = `<button class="btn primary block" data-act="an-slots">${icon("calendar", 18)} ${esc(t("cat_trial"))}</button>`;
  else cta = `<button class="btn primary block" data-act="cat-ask" data-id="${c.id}" data-name="${esc(c.name)}">${icon("msg", 18)} ${esc(t("cat_ask"))}</button>`;
  return `${lmsHead("", c.name)}
    <section class="cat-hero" style="${catVars(c.theme)}"><i class="cat-o1"></i><i class="cat-o2"></i>
      <span class="cat-ic">${icon(c.theme.icon, 36)}</span>
      ${c.mine ? `<span class="cat-badge">${icon("check", 12)} ${esc(t("cat_mine"))}</span>` : ""}
      <h2>${esc(c.name)}</h2>${c.tagline ? `<p>${esc(c.tagline)}</p>` : ""}
      ${facts.length ? `<div class="cat-facts">${facts.map((f) => `<span>${esc(f)}</span>`).join("")}</div>` : ""}</section>
    <div class="cols"><div class="col">
      ${c.about ? sec(t("cat_about"), `<p class="cat-p">${esc(c.about)}</p>`) : ""}
      ${c.for_whom.length ? sec(t("cat_for"), bullets(c.for_whom, "user")) : ""}
      ${c.outcomes.length ? sec(t("cat_learn"), bullets(c.outcomes, "check")) : ""}
    </div><div class="col">
      ${prog ? sec(t("cat_program"), prog) : ""}
      ${sec(t("cat_how"), `<div class="list">${c.format.map((f) => `<div class="item"><span class="ic cat-fic">${icon(f.icon, 18)}</span><div class="grow"><div class="t">${esc(f.text)}</div></div></div>`).join("")}</div>`)}
      ${c.price ? `<div class="card cat-buy" style="${catVars(c.theme)}"><div><span class="tiny">${esc(t("cat_per"))}</span><b class="num">${esc(catPrice(c))}</b></div>${cta}</div>` : cta}
    </div></div>`;
}

// Panel: kurs sahifasi matnini tahrirlash (har til alohida saqlanadi; bo'sh maydon — standart matn)
const CAT_LANGS = [["uz", "O'zbekcha"], ["ru", "Ruscha"], ["en", "Inglizcha"]];
const CAT_FIELDS = [["tagline", "Qisqa tavsif (kartochkada)", "input"], ["about", "Kurs haqida", "area"],
  ["for_whom", "Kimlar uchun — har qatorda bittasi", "list"], ["outcomes", "Nimalarni o'rganadi — har qatorda bittasi", "list"],
  ["program", "Dastur — har qatorda bitta mavzu (kursga darslik ulangan bo'lsa, uning modullari chiqadi)", "list"]];
function catEdKeep() {  // ochiq tilning yozilganlarini eslab qoladi (til almashtirilganda yo'qolmasin)
  const e = S.catEd;
  if (!e || !$("#ce-tagline")) return;
  e.draft[e.lang] = Object.fromEntries(CAT_FIELDS.map(([k]) => [k, $("#ce-" + k).value]));
  e.look.c1 = $("#ce-c1").value; e.look.c2 = $("#ce-c2").value; e.look.hidden = $("#ce-hidden").checked;
  e.name = $("#ce-name").value;
}
function catEditSheet() {
  const { d, lang, draft, look } = S.catEd;
  const cur = draft[lang] || Object.fromEntries(CAT_FIELDS.map(([k]) => [k, Array.isArray(d.langs[lang][k]) ? d.langs[lang][k].join("\n") : d.langs[lang][k] || ""]));
  const changed = d.langs[lang].changed || [];
  const canEdit = can("settings.courses");
  const field = ([k, label, kind]) => `<div class="field" style="margin-top:10px"><label for="ce-${k}">${esc(label)}${changed.includes(k) ? ` ${pill("brand", "o'zgartirilgan")}` : ""}</label>
    ${kind === "input" ? `<input class="input" id="ce-${k}" maxlength="200" value="${esc(cur[k])}">` : `<textarea class="input" id="ce-${k}" rows="${kind === "area" ? 4 : 5}">${esc(cur[k])}</textarea>`}</div>`;
  const preview = { id: d.id, name: d.name, tagline: cur.tagline, price: 0, mine: false, theme: { c1: look.c1, c2: look.c2, icon: look.icon } };
  sheetUpdate(`<h3>${icon("book", 20)} Katalog: ${esc(d.name)}</h3>
    <div class="muted">O'quvchi ilovasidagi kurs kartochkasi va sahifasi. Bo'sh qoldirilgan maydonda standart matn chiqadi.</div>
    <div class="field" style="margin-top:10px"><label for="ce-name">Kurs nomi (botda, ilovada va panelda bir xil)</label>
      <input class="input" id="ce-name" maxlength="100" value="${esc(S.catEd.name ?? d.name)}"></div>
    <div class="cat-ed-prev">${catCover(preview)}</div>
    <div class="row" style="gap:8px;flex-wrap:wrap;margin:8px 0">${d.icons.map((x) => `<button class="btn soft sm" data-act="cat-ed-icon" data-v="${x}" aria-pressed="${x === look.icon}" title="${x}">${icon(x, 18)}</button>`).join("")}</div>
    <div class="row" style="gap:12px;flex-wrap:wrap;align-items:center"><label class="row" style="gap:6px">Rang 1 <input type="color" id="ce-c1" value="${esc(look.c1)}"></label>
      <label class="row" style="gap:6px">Rang 2 <input type="color" id="ce-c2" value="${esc(look.c2)}"></label>
      <label class="row" style="gap:6px"><input type="checkbox" id="ce-hidden" ${look.hidden ? "checked" : ""}> Katalogda ko'rsatilmasin</label></div>
    <div class="seg" style="margin:12px 0 4px">${CAT_LANGS.map(([k, n]) => `<button data-act="cat-ed-lang" data-v="${k}" aria-pressed="${k === lang}">${esc(n)}</button>`).join("")}</div>
    ${CAT_FIELDS.map(field).join("")}
    ${canEdit ? `<button class="btn primary block" data-act="cat-ed-save">${icon("check", 18)} Saqlash (${esc(CAT_LANGS.find((x) => x[0] === lang)[1])})</button>` : `<div class="tiny">Faqat rahbar o'zgartiradi.</div>`}`);
}
SCREENS.courses = { load: () => api("catalog"), view: (d) => catList(d.courses) };
SCREENS.cat_list = { load: () => api("catalog"), view: (d) => catList(d.courses, true) };
SCREENS.cat_course = { load: () => api(`catalog/${S.lms.p.cat}`), view: (c) => catPage(c) };

SCREENS.schedule = {
  load: () => api("student/home"),
  view(h) {
    const up = groupByDay(h.upcoming);
    const e = h.enrollment;
    const self = S.me.policy.self_schedule && e && e.has_teacher && ["active", "pending_schedule"].includes(e.status);
    const wk = !self ? "" : e.status === "pending_schedule"
      ? `<div class="banner brand tappable" data-act="wk-open"><span>${icon("calendar", 20)}</span><div class="grow"><b>${esc(t("wk_pick"))}</b><div class="tiny">${esc(t("wk_banner_s"))}</div></div>${icon("chevR", 18)}</div>`
      : `<button class="btn soft block" data-act="wk-open">${icon("calendar", 18)} ${esc(t("wk_change"))}</button>`;
    return `${wk}<h2 class="sec">${esc(t("upcoming"))}<small>${esc(e?.schedule || "")}</small></h2>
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
      <span class="ic grey" style="width:36px;height:36px;border-radius:8px;display:grid;place-items:center">${icon(ic)}</span>
      <span class="grow"><b>${esc(title)}</b><div class="tiny">${esc(sub)}</div></span></button>`;
    return `
    ${plans.first_deadline ? `<div class="banner"><span style="color:var(--gold)">${icon("bolt", 22)}</span><div class="grow">${esc(t("first_discount"))} <b class="num" data-until="${plans.first_deadline}">--:--</b></div></div>` : ""}
    <div class="card flat pay-c"><div class="grow"><div class="tiny">${esc(t("course"))}</div><b>${esc(plans.course)}</b></div>${pill("brand", t("days_week", { n: plans.days }))}</div>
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
    <div class="grow"><div class="t">№${p.id} · ${esc(t("lessons", { n: p.lessons }))}</div><div class="s">${[p.at ? fmtDate(p.at, false) : "", { stripe: t("card"), zelle: t("zelle"), uzs: t("uzs") }[p.method] || p.method].filter(Boolean).map(esc).join(" · ")}</div></div>
    <div style="text-align:right"><div class="amt">${money(p.amount)}</div>${pill(st[p.status] || "grey", T.uz["ph_" + p.status] ? t("ph_" + p.status) : p.status)}</div></div>`).join("")}</div></div>`;
}

SCREENS.profile = {
  load: () => api("student/home"),
  view(h) {
    const p = S.me.policy;
    return `<div class="card"><div class="list">
      <div class="item"><div class="ic grey">${icon("grad", 18)}</div><div class="grow"><div class="s">${esc(t("course"))}</div><div class="t">${esc(h.student.course || "—")}</div></div></div>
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
    <button class="btn soft block" data-act="st-help">${icon("help", 18)} ${esc(t("help"))}</button>
    <button class="btn plain block" data-act="st-complain">${icon("alert", 18)} ${esc(t("complain"))}</button>`;
  },
};

// ================================================================== O'QITUVCHI — DARSLAR (Google Kalendar ko'rinishi)
// Kun / 3 kun / Hafta — soatlar bo'yicha to'r, dars o'z vaqtida va davomiyligiga teng balandlikda; «Ro'yxat» — eski ko'rinish.
const WD_SHORT = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
const CAL_VIEWS = [["day", "Kun"], ["3day", "3 kun"], ["week", "Hafta"], ["list", "Ro'yxat"]];
const CAL_ST = { scheduled: "Rejada", in_progress: "Ketmoqda", done: "O'tildi", no_show_student: "O'quvchi kelmadi", no_show_teacher: "O'qituvchi kelmadi", cancelled: "Bekor qilindi" };
const calView = () => S.filter.calV || LS.get("calV", null) || (S.wide ? "week" : "day");
const calToday = () => dayKey(new Date().toISOString());
const kAdd = (k, n) => { const [y, m, d] = k.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10); };
const kWd = (k) => { const [y, m, d] = k.split("-").map(Number); return new Date(Date.UTC(y, m - 1, d)).getUTCDay(); };
function calRange() {
  const v = calView(), at = S.filter.calD || calToday();
  if (v === "week") return [kAdd(at, -((kWd(at) + 6) % 7)), 7];  // dushanbadan
  return [at, v === "3day" ? 3 : 1];
}
function calTitle(from, n) {
  const M = LOC.uz.months, p = (k) => k.split("-").map(Number);
  const [y1, m1, d1] = p(from), [y2, m2, d2] = p(kAdd(from, n - 1));
  if (n === 1) return `${d1}-${M[m1 - 1]}, ${LOC.uz.wd[kWd(from)].toLowerCase()}`;
  if (m1 === m2) return `${d1}–${d2}-${M[m1 - 1]}, ${y1}`;
  return `${d1}-${M[m1 - 1]}${y1 !== y2 ? " " + y1 : ""} – ${d2}-${M[m2 - 1]}, ${y2}`;
}
const calMin = (iso) => { const p = dparts(iso); return +p.hh * 60 + +p.mm; };

// Bir vaqtga to'g'ri kelgan darslar yonma-yon (Google'dagidek): har guruhda ustunlar soni
function calLanes(evs) {
  const out = [];
  let group = [], end = -1;
  const flush = () => {
    const lanes = [];
    for (const e of group) {
      let i = lanes.findIndex((x) => x <= e.s);
      if (i < 0) { i = lanes.length; lanes.push(0); }
      lanes[i] = e.e; e.lane = i;
    }
    const g = { n: lanes.length, evs: group };
    group.forEach((e) => { e.cols = lanes.length; e.g = g; out.push(e); });
    group = []; end = -1;
  };
  for (const e of [...evs].sort((a, b) => a.s - b.s || b.e - a.e)) {
    if (group.length && e.s >= end) flush();
    group.push(e); end = Math.max(end, e.e);
  }
  if (group.length) flush();
  return out;
}

function calGrid(d, from, n) {
  const days = Array.from({ length: n }, (_, i) => kAdd(from, i));
  const today = calToday();
  const staff = calAll();
  const evs = d.lessons.map((l) => { const s = calMin(l.starts_at); return { l, k: dayKey(l.starts_at), s, e: Math.min(s + (l.duration || 60), 24 * 60) }; })
    .filter((x) => days.includes(x.k));
  let h0 = 8, h1 = 21;
  evs.forEach((x) => { h0 = Math.min(h0, Math.floor(x.s / 60)); h1 = Math.max(h1, Math.ceil(x.e / 60)); });
  if (days.includes(today)) { const m = calMin(new Date().toISOString()); h0 = Math.min(h0, Math.floor(m / 60)); h1 = Math.max(h1, Math.ceil((m + 1) / 60)); }
  h0 = Math.max(0, h0); h1 = Math.min(24, Math.max(h1, h0 + 1));
  const H = S.wide ? 56 : 52, px = H / 60;
  const hours = Array.from({ length: h1 - h0 }, (_, i) => h0 + i);
  // ustun kengligiga qarab yonma-yon nechta blok sig'adi; ortiqchasi «+N dars» bo'lib bitta blokka yig'iladi
  const colW = ((S.wide ? Math.max(600, Math.min(innerWidth, 1680) - 300) : innerWidth - 24) - 56) / n;
  const maxL = Math.max(2, Math.floor(colW / (n > 1 ? 58 : 120)));
  const cols = days.map((k) => {
    const all = calLanes(evs.filter((x) => x.k === k));
    const more = new Map();
    const mine = all.filter((x) => {
      if (x.cols <= maxL) return true;
      if (x.lane < maxL - 1) { x.cols = maxL; return true; }
      const m = more.get(x.g) || { s: x.s, e: x.e, ids: [] };
      m.s = Math.min(m.s, x.s); m.e = Math.max(m.e, x.e); m.ids.push(x.l.id); more.set(x.g, m);
      return false;
    });
    const moreHtml = [...more.values()].map((m) => {
      const top = (m.s - h0 * 60) * px, h = Math.max((m.e - m.s) * px - 2, 20), w = 100 / maxL;
      return `<button class="cal-ev cal-more" style="top:${top}px;height:${h}px;left:calc(${(maxL - 1) * w}% + 1px);width:calc(${w}% - 3px)"
        data-act="cal-more" data-ids="${m.ids.join(",")}" title="Yana ${m.ids.length} ta dars — ro'yxatni ochish"><b>+${m.ids.length}</b><span class="t">dars</span></button>`;
    }).join("");
    const blocks = moreHtml + mine.map((x) => {
      const l = x.l, top = (x.s - h0 * 60) * px, h = Math.max((x.e - x.s) * px - 2, 20);
      const w = 100 / x.cols, end = `${pad(Math.floor(x.e / 60) % 24)}:${pad(x.e % 60)}`;
      const when = colW / x.cols < 110 ? fmtTime(l.starts_at) : `${fmtTime(l.starts_at)}–${end}`;  // tor ustunda — faqat boshlanishi
      const sub = [staff ? l.teacher : l.level, l.kind === "trial" ? "Sinov" : l.kind === "makeup" ? "Qayta dars" : ""].filter(Boolean).join(" · ");
      return `<button class="cal-ev st-${esc(l.status)}${l.kind === "trial" ? " trial" : ""}${h < 34 ? " tight" : ""}" style="top:${top}px;height:${h}px;left:calc(${x.lane * w}% + 1px);width:calc(${w}% - 3px)"
        data-act="tc-lesson" data-id="${l.id}" title="${esc(`${fmtTime(l.starts_at)}–${end} · ${l.student}${sub ? " · " + sub : ""} · ${CAL_ST[l.status] || l.status}`)}">
        <b>${l.status === "in_progress" ? '<i class="live"></i>' : ""}${esc(l.student)}</b><span class="t">${when}</span>${sub ? `<span class="s">${esc(sub)}</span>` : ""}</button>`;
    }).join("");
    const now = k === today ? `<div class="cal-now" data-nowline="${h0}" data-px="${px}" style="top:${(calMin(new Date().toISOString()) - h0 * 60) * px}px"></div>` : "";
    return `<div class="cal-col${k === today ? " today" : ""}${kWd(k) % 6 === 0 ? " wkend" : ""}" style="height:${hours.length * H}px">${now}${blocks}</div>`;
  }).join("");
  const head = days.map((k) => {
    const c = evs.filter((x) => x.k === k).length;
    return `<button class="cal-dh${k === today ? " today" : ""}" data-act="cal-day" data-v="${k}" title="Shu kunni ochish"><span class="wd">${WD_SHORT[kWd(k)]}</span><span class="dn">${+k.slice(8)}</span>${c ? `<span class="cnt">${c} dars</span>` : `<span class="cnt muted">—</span>`}</button>`;
  }).join("");
  return `<div class="cal" style="--cal-n:${n};--cal-h:${H}px" data-cal="${from}:${n}" data-scroll="${evs.length ? Math.min(...evs.map((x) => x.s)) : 0}" data-h0="${h0}">
    <div class="cal-head"><div class="cal-gut"></div>${head}</div>
    <div class="cal-body"><div class="cal-gut">${hours.map((h) => `<div class="cal-hr" style="height:${H}px"><span>${pad(h)}:00</span></div>`).join("")}</div>
      <div class="cal-cols" style="background-size:100% ${H}px">${cols}</div></div></div>`;
}

function calFocus(d) {
  const now = Date.now();
  const lives = d.lessons.filter((l) => l.status === "in_progress");
  const f = lessonNow(d.lessons);
  if (!f) return "";
  const live = f.status === "in_progress" ? f : null;
  const late = !live && new Date(f.starts_at).getTime() < now;
  // diqqat: «live» klassi yashil nuqta uchun band — panel uchun «is-live»
  return `<div class="cal-focus${live ? " is-live" : late ? " is-late" : ""}"><div class="grow"><div class="tiny">${live ? `<i class="live"></i> Dars ketmoqda${lives.length > 1 ? ` · yana ${lives.length - 1} ta` : ""}` : late ? "Boshlanish vaqti o'tdi" : "Keyingi dars"}</div>
    <b>${esc(f.student)}</b> <span class="muted">· ${esc(relDay(f.starts_at))}, ${fmtTime(f.starts_at)}${calAll() ? " · " + esc(f.teacher) : ""}</span>
    ${live ? ` <span class="pill ok num" data-since="${live.starts_at}">00:00:00</span>` : late ? ` <span class="pill gold num" data-since="${f.starts_at}">00:00</span>` : ` <span class="pill brand num" data-until="${f.starts_at}">--:--</span>`}</div>
    ${!live && lives.length ? `<div class="tiny">Yakunlanmay qolgan dars bor: ${esc(lives.map((l) => `${l.student}, ${fmtTime(l.starts_at)}`).slice(0, 2).join(" · "))} — taqvimda ochib «Tugadi»ni bosing</div>` : ""}
    ${teacherActions(f)}</div>`;
}

// O'qituvchining o'z darsi (rahbariyat uchun — hammasi)
const lesOwn = (l) => S.me.user.role === "teacher" && (!l.teacher_id || l.teacher_id === S.me.user.id);
const calAll = () => S.me.user.role !== "teacher" || can("lessons.all");
const calTeacher = () => S.filter.calT ?? (S.me.user.role === "teacher" && can("lessons.all") ? String(S.me.user.id) : "");
SCREENS.today = {
  load: () => {
    const v = calView(), tid = calTeacher(), tq = tid ? `teacher_id=${tid}` : "";
    if (v === "list") return api("teacher/lessons" + (tq ? "?" + tq : ""));
    const [from, n] = calRange();
    return api(`teacher/lessons?from=${from}&days=${n}${tq ? "&" + tq : ""}`);
  },
  full: true,
  top: () => topbar(fmtDate(new Date().toISOString())),
  view(d) {
    const v = calView();
    const pending = d.lessons.filter((l) => l.outcome_needed && (lesOwn(l) || can("students.status")));
    // Sinovdan keyingi qarorlar — bitta ixcham kartada (ro'yxat uzun bo'lib ketmasin)
    const decide = pending.length ? `<div class="card cal-decide"><div class="cal-dq">${icon("help", 17)}<span><b>Sinov darsi tugadi.</b> O'quvchi davom etishga rozimi?</span></div>
      ${pending.map((l) => `<div class="cal-dec"><b>${esc(l.student)}</b><button class="btn ok sm" data-act="trial-out" data-id="${l.student_id}" data-v="1">${icon("check", 16)} Rozi</button><button class="btn bad sm" data-act="trial-out" data-id="${l.student_id}" data-v="0">Rozi emas</button></div>`).join("")}</div>` : "";
    const [from, n] = calRange();
    const nav = v === "list" ? "" : `<button class="btn soft sm" data-act="cal-go" data-v="0">Bugun</button>
      <button class="btn ghost sm icon-only" data-act="cal-go" data-v="-1" aria-label="Oldingi">${icon("chevL", 18)}</button>
      <button class="btn ghost sm icon-only" data-act="cal-go" data-v="1" aria-label="Keyingi">${icon("chevR", 18)}</button>
      <b class="cal-title">${esc(calTitle(from, n))}</b>`;
    const tsel = d.teachers ? `<select class="input sm cal-tsel" data-change="cal-t" aria-label="O'qituvchi"><option value="">Hamma o'qituvchilar</option>${d.teachers.map((x) => `<option value="${x.id}" ${calTeacher() === String(x.id) ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select>` : "";
    const bar = `<div class="cal-bar">${nav}<span class="grow"></span>${tsel}
      <div class="seg cal-seg">${CAL_VIEWS.map(([k, name]) => `<button data-act="cal-view" data-v="${k}" aria-pressed="${v === k}">${name}</button>`).join("")}</div>
      ${S.me.user.role === "teacher" ? `<button class="btn plain sm" data-act="avail-open">${icon("clock", 16)} Bo'sh vaqtim</button>` : ""}</div>`;
    if (v !== "list") {
      const inRange = d.lessons.length;
      const legend = `<div class="cal-legend tiny">${[["scheduled", "Rejada"], ["in_progress", "Ketmoqda"], ["done", "O'tildi"], ["no_show_student", "Kelmadi"], ["cancelled", "Bekor"], ["trial", "Sinov darsi"]]
        .map(([k, name]) => `<span><i class="cal-sw ${k === "trial" ? "st-scheduled trial" : "st-" + k}"></i>${name}</span>`).join("")}
        <span class="grow"></span><span>${inRange ? `${inRange} dars` : "Bu oraliqda dars yo'q"} · vaqt: ${esc(S.tz)}</span></div>`;
      return `${decide}${calFocus(d)}${bar}${legend}${calGrid(d, from, n)}`;
    }
    // Ro'yxat (eski ko'rinish): bugun va keyingi 7 kun
    const todayKey = calToday();
    const today = d.lessons.filter((l) => dayKey(l.starts_at) === todayKey);
    const doneN = today.filter((l) => l.status === "done").length;
    const groups = groupByDay(d.lessons);
    return `${decide}${calFocus(d)}${bar}<div class="cols"><div class="col">
      <div class="grid2"><div class="card stat"><span class="k">Bugun</span><span class="v">${today.length}<small> dars</small></span></div>
      <div class="card stat"><span class="k">O'tildi</span><span class="v">${doneN}<small> / ${today.length}</small></span></div></div></div><div class="col">
      ${groups.map((g) => `<div class="day"><div class="day-h">${esc(relDay(g.iso))}</div>${g.items.map((l) => lessonSlot(l, { teacher: true })).join("")}</div>`).join("") || `<div class="card">${empty("calendar", "7 kun ichida dars yo'q")}</div>`}</div></div>`;
  },
};

// Kalendar: birinchi ochilishda — hozirgi vaqtga (yoki birinchi darsga) aylantiriladi; qayta chizilganda joyi saqlanadi
function calRenderHook(prevTop, prevKey) {
  const cal = document.querySelector(".cal");
  const body = cal?.querySelector(".cal-body");
  if (!body) return;
  // Ekranga sig'adi: kalendar pastki chetigacha (telefonda — pastki menyu ustigacha)
  const nav = document.querySelector(".tabbar");
  const top = body.getBoundingClientRect().top + window.scrollY;
  const avail = window.innerHeight - top - (nav && getComputedStyle(nav).display !== "none" ? nav.offsetHeight : 0) - 16;
  body.style.maxHeight = Math.max(S.wide ? 440 : 360, avail) + "px";
  const key = cal.dataset.cal;
  if (prevKey === key && prevTop != null) { body.scrollTop = prevTop; return; }
  const H = parseFloat(getComputedStyle(cal).getPropertyValue("--cal-h")) || 56, h0 = +cal.dataset.h0;
  const nowEl = cal.querySelector(".cal-now");
  const target = nowEl ? parseFloat(nowEl.style.top) - H * 1.5 : (+cal.dataset.scroll - h0 * 60) * (H / 60) - H / 2;
  body.scrollTop = Math.max(0, target);
}

function teacherActions(l, onHero = false) {
  const mins = minsUntil(l.starts_at);
  const btnCls = onHero ? "btn btn-white" : "btn primary";
  const ghost = onHero ? "btn btn-ghost-w" : "btn plain";
  const out = [], join = lesOwn(l) || can("lessons.join"), run1 = lesOwn(l) || can("lessons.manage");
  if (S.me.policy.video !== "zoom" && l.room_open && join) out.push(`<button class="${btnCls}" data-act="room-join" data-id="${l.id}">${icon("video", 18)} Darsga kirish</button>`);
  else if (l.join_url && join) out.push(`<button class="${ghost}" data-act="open-url" data-url="${esc(l.join_url)}">${icon("video", 18)} Zoom</button>`);
  if (l.status === "scheduled" && run1) {
    if (mins <= 15) out.push(`<button class="${btnCls}" data-act="tc-do" data-a="start" data-id="${l.id}">${icon("play", 18)} Dars boshlandi</button>`);
    const wait = S.data.today?.no_show_wait ?? 15;
    if (mins <= -wait) out.push(`<button class="${ghost}" data-act="tc-do" data-a="noshow" data-id="${l.id}">${icon("userx", 18)} O'quvchi kelmadi</button>`);
  }
  if (l.status === "in_progress" && run1) out.push(`<button class="${onHero ? "btn btn-white" : "btn ok"}" data-act="tc-do" data-a="finish" data-id="${l.id}">${icon("stop", 18)} Tugadi</button>`);
  return out.length ? `<div class="btns" style="position:relative;z-index:1">${out.join("")}</div>` : "";
}

// O'qituvchi: o'z o'quvchilari; hamma o'quvchini ko'rish ruxsati berilgan bo'lsa — yuqorida almashtirgich
const stMine = () => S.me.user.role === "teacher" && (!can("students.view") || S.filter.stm !== "all");
const stSwitch = () => (S.me.user.role === "teacher" && can("students.view") ? `<div class="seg inline st-sw">${[["", "Mening o'quvchilarim"], ["all", "Hamma o'quvchilar"]].map(([k, n]) =>
  `<button data-act="st-sw" data-v="${k}" aria-pressed="${(S.filter.stm || "") === k}">${n}</button>`).join("")}</div>` : "");
SCREENS.students = {
  load: () => (stMine() ? api("teacher/students") : api("students" + (S.filter.q ? "?q=" + encodeURIComponent(S.filter.q) : S.filter.st === "deleted" ? "?deleted=1" : S.filter.st === "gone" ? "?gone=1" : ""))),
  prime: (d) => (d.can_add ? { act: "st-new", label: "O'quvchi qo'shish" } : null),
  view(d) {
    if (stMine()) {
      return stSwitch() + (d.students.length ? `<div class="card"><div class="list">${d.students.map((s) => `
        <div class="item" style="flex-wrap:wrap"><div class="avatar sm">${esc(initials(s.name))}</div>
        <div class="grow"><div class="t">${esc(s.name)} ${s.trial ? pill(s.status === "agreed" ? "ok" : "gold", s.status === "agreed" ? "rozi bo'ldi" : "sinov") : ""}</div><div class="s">${esc([s.level, s.schedule, s.goal && s.trial ? s.goal : ""].filter(Boolean).join(" · ") || s.course || "")}</div>
        <div class="s">${s.trial ? (s.trial_at ? "Sinov: " + esc(fmtDate(s.trial_at, false)) + " " + fmtTime(s.trial_at) : "") + " · botda emas" : `${s.done} dars${s.feedback ? " · " + "★".repeat(s.feedback) : ""}`}</div></div>
        ${s.trial ? "" : `<button class="btn soft sm" data-act="tc-msg" data-id="${s.student_id}" data-name="${esc(s.name)}">${icon("msg", 16)}</button>`}
        ${s.outcome_needed ? `<div class="btns tight" style="${S.wide ? "" : "flex-basis:100%"}"><button class="btn ok sm" data-act="trial-out" data-id="${s.student_id}" data-v="1">${icon("check", 16)} Rozi</button><button class="btn bad sm" data-act="trial-out" data-id="${s.student_id}" data-v="0">Rozi emas</button></div>` : ""}</div>`).join("")}</div></div>`
        : `<div class="card">${empty("users", "O'quvchi biriktirilmagan")}</div>`);
    }
    const f = S.filter.st || "all";
    const del = f === "deleted" || f === "gone";  // serverdan alohida ro'yxat
    const list = d.students.filter((s) => del || f === "all" || (f === "risk" && s.risk === "high") || (f === "debt" && s.overdue) || (f === "free" && !s.teacher));
    const cnt = del ? { all: "", risk: "", debt: "", free: "", deleted: d.deleted || 0, gone: d.gone || 0 }
      : { all: d.students.length, risk: d.students.filter((s) => s.risk === "high").length, debt: d.students.filter((s) => s.overdue).length, free: d.students.filter((s) => !s.teacher).length, deleted: d.deleted || 0, gone: d.gone || 0 };
    const chipList = [["all", "Hammasi"], ["free", "O'qituvchisiz"], ["risk", "Xavf yuqori"], ["debt", "Qarzdor"], ...(d.gone || f === "gone" ? [["gone", "Tugatgan / yo'qotilgan"]] : []), ...(d.deleted || f === "deleted" ? [["deleted", "O'chirilganlar"]] : [])];
    const RISK = { high: 0, medium: 1, low: 2 };
    const L = ltList("students", list, { qHtml: `<input class="input q" id="q" type="search" placeholder="Ism, telefon yoki ID…" value="${esc(S.filter.q || "")}" data-input="search">`,
      filters: [{ k: "t", label: "O'qituvchi", get: (s) => s.teacher || "Biriktirilmagan" }, { k: "c", label: "Kurs", get: (s) => s.course || "Ko'rsatilmagan" },
        { k: "l", label: "Daraja", get: (s) => s.level || "Ko'rsatilmagan" }, { k: "s", label: "Holat", get: (s) => s.status, name: (v) => STATUS_UZ[v] || v },
        { k: "m", label: "Menejer", get: (s) => s.sales || "Biriktirilmagan" }, { k: "src", label: "Manba", get: (s) => (s.source === "import" ? "Jadvaldan ko'chirilgan" : s.source || "Ko'rsatilmagan") }],
      sorts: [["risk", "Xavfi yuqorilar tepada", (s) => RISK[s.risk] ?? 3, 1], ["name", "Ism: A–Z", (s) => s.name, 1], ["bal", "Qolgan dars: kamdan", (s) => s.balance, 1], ["due", "Keyingi to'lov: yaqin", (s) => s.next_due, 1],
        ["new", "Yangi qo'shilgani", (s) => s.created_at, -1], ["teacher", "O'qituvchi bo'yicha", (s) => s.teacher, 1], ["course", "Kurs bo'yicha", (s) => s.course, 1], ["status", "Holat bo'yicha", (s) => STATUS_UZ[s.status] || s.status, 1]] });
    const rows = L.rows;
    const teacherLine = (s) => (s.teacher ? esc(s.teacher) : `<span style="color:var(--bad)">O'qituvchi biriktirilmagan</span>`);
    const riskDot = { high: "var(--bad)", medium: "var(--gold)", low: "var(--ok)" };
    const stPill = (s) => s.active === false ? pill("bad", "o'chirilgan") : pill(s.status === "active" ? "ok" : s.status === "suspended" ? "bad" : s.status === "frozen" ? "violet" : "grey", STATUS_UZ[s.status] || s.status);
    if (S.wide) {
      const riskPill = { high: pill("bad", "yuqori"), medium: pill("gold", "o'rta"), low: pill("ok", "past") };
      return `${stSwitch()}<div class="chips">${chipList.map(([k, n]) => `<button class="chip" data-act="filter" data-k="st" data-v="${k}" data-reload="1" aria-pressed="${f === k}">${n}<span class="n">${cnt[k]}</span></button>`).join("")}</div>${L.bar}
        ${rows.length ? table([["O'quvchi", "", "name"], ["O'qituvchi", "", "teacher"], ["Kurs / daraja", "", "course"], ["Holat", "", "status"], ["Xavf", "", "risk"], ["Qolgan dars", "r", "bal"], ["Keyingi to'lov", "", "due"], "Aloqa"], rows.map((s) => `<tr class="click" data-act="st-open" data-id="${s.id}">
          <td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(s.name))}</div><div><b>${esc(s.name)}</b> <span class="tiny">#${s.id}</span>${s.reasons.length ? `<div class="tiny" style="color:var(--bad)">${esc(s.reasons.join("; "))}</div>` : ""}</div></div></td>
          <td class="nw">${s.teacher ? esc(s.teacher) : pill("bad", "biriktirilmagan")}</td>
          <td class="nw">${esc(s.course || "—")}${s.level ? `<div class="tiny">${esc(s.level)}</div>` : ""}</td><td>${stPill(s)}</td><td>${riskPill[s.risk] || "—"}</td>
          <td class="r num">${s.balance ?? "—"}</td><td>${s.next_due ? esc(fmtDate(s.next_due, false)) : "—"}${s.overdue ? " " + pill("bad", "kechikkan") : ""}</td>
          <td>${s.phone ? `<a href="tel:${esc(s.phone)}">${esc(s.phone)}</a>` : "—"}${s.tg ? `<div class="tiny">@${esc(s.tg)}</div>` : ""}</td></tr>`), L)
          : ltNone(L, `<div class="card">${empty("users", "Topilmadi")}</div>`)}`;
    }
    return `${stSwitch()}<div class="chips">${chipList.map(([k, n]) => `<button class="chip" data-act="filter" data-k="st" data-v="${k}" data-reload="1" aria-pressed="${f === k}">${n}<span class="n">${cnt[k]}</span></button>`).join("")}</div>${L.bar}
      ${rows.length ? `<div class="card"><div class="list">${rows.map((s) => `
        <div class="item click" style="align-items:flex-start" data-act="st-open" data-id="${s.id}"><div class="avatar sm" style="position:relative">${esc(initials(s.name))}<i style="position:absolute;right:-3px;top:-3px;width:12px;height:12px;border-radius:50%;border:2px solid var(--surface);background:${riskDot[s.risk] || "var(--ink-3)"}"></i></div>
        <div class="grow"><div class="between"><div class="t">${esc(s.name)} <span class="tiny">#${s.id}</span></div>${stPill(s)}</div>
          <div class="s">${teacherLine(s)}</div>
          <div class="s">${esc(s.course || "")}${s.level ? " · " + esc(s.level) : ""}${s.balance !== null ? ` · ${s.balance} dars qoldi` : ""}${s.next_due ? " · to'lov " + esc(fmtDate(s.next_due, false)) : ""}</div>
          ${s.reasons.length ? `<div class="s" style="color:var(--bad)">${esc(s.reasons.join("; "))}</div>` : ""}
          ${s.phone ? `<div class="s"><a href="tel:${esc(s.phone)}">${esc(s.phone)}</a>${s.tg ? ` · @${esc(s.tg)}` : ""}</div>` : ""}</div></div>`).join("")}</div></div>`
        : ltNone(L, `<div class="card">${empty("users", f === "deleted" ? "O'chirilgan o'quvchi yo'q" : "Topilmadi")}</div>`)}`;
  },
};

// ================================================================== YANA (telefonda qolgan bo'limlar)
SCREENS.more = {
  load: async () => ({}),
  view() {
    const items = moreItems();
    return `<button class="find big" data-act="cmdk">${icon("search", 18)}<span>Bo'lim yoki o'quvchini topish</span></button>
      <div class="more-grid">${items.map((x, i) => `${x.g && x.g !== items[i - 1]?.g ? `<div class="more-h">${esc(x.g)}</div>` : ""}<button class="more-tile" data-act="tab" data-tab="${x.id}"><span class="ic">${icon(x.ic, 18)}</span><span>${esc(x.label)}</span></button>`).join("")}</div>`;
  },
};

// ================================================================== XODIMLAR
const ROLE_PILL = { owner: "violet", finance: "gold", sales: "brand", admin: "ok", teacher: "brand", developer: "grey", expert: "violet" };
SCREENS.people = {
  load: () => api("people"),
  prime: (d) => (d.can_invite ? { act: "person-new", label: "Xodim qo'shish", float: true } : null),
  view(d) {
    const f = S.filter.prole || "all";
    const roles = [["all", "Hammasi"], ["teacher", "O'qituvchilar"], ["admin", "Admin"], ["sales", "Sotuv"], ["marketing", "Targetolog"], ["expert", "Kurs eksperti"], ["finance", "Moliya"], ["off", "O'chirilgan"]];
    const list = d.people.filter((p) => (f === "all" ? p.active : f === "off" ? !p.active : p.active && p.role === f));
    const cnt = (k) => d.people.filter((p) => (k === "all" ? p.active : k === "off" ? !p.active : p.active && p.role === k)).length;
    const chips = `<div class="chips">${roles.map(([k, n]) => `<button class="chip" data-act="filter" data-k="prole" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt(k)}</span></button>`).join("")}</div>`;
    const profPill = (p) => !p.profile ? "" : p.profile.complete ? pill("ok", "profil to'liq") : pill(p.role === "teacher" ? "bad" : "warn", `profil ${p.profile.filled}/${p.profile.total}`);
    const xp = (p) => (p.extra_perms ? ` <span class="pill violet" title="Rolidan tashqari berilgan ruxsatlar">+${p.extra_perms} ruxsat</span>` : "");
    const sub = (p) => [p.hours ? p.hours : p.role === "teacher" ? "ish vaqti kiritilmagan" : "", p.role === "teacher" ? `${p.students || 0} o'quvchi` : "",
      p.target ? `maqsad ${coins(p.target)}` : "", p.in_bot ? "" : "botga kirmagan"].filter(Boolean).join(" · ");
    const L = ltList("people", list, {
      search: (p) => `${p.name} ${p.username || ""} ${p.phone || ""} #${p.id}`, ph: "Ism, telefon, @username yoki ID…",
      filters: [{ k: "prof", label: "Profil", opts: [["full", "To'liq"], ["part", "To'liq emas"]], test: (p, v) => (v === "full") === !!p.profile?.complete },
        { k: "bot", label: "Bot", opts: [["in", "Botda"], ["out", "Botga kirmagan"]], test: (p, v) => (v === "in") === !!p.in_bot },
        ...(d.people.some((p) => p.extra_perms) ? [{ k: "xp", label: "Ruxsatlar", opts: [["1", "Qo'shimcha ruxsati bor"]], test: (p) => !!p.extra_perms }] : [])],
      sorts: [["role", "Rol bo'yicha", (p) => p.role_name, 1], ["name", "Ism: A–Z", (p) => p.name, 1], ["seen", "Oxirgi faollik", (p) => p.last_seen, -1], ["stud", "O'quvchilari ko'pi", (p) => (p.role === "teacher" ? p.students || 0 : null), -1],
        ["prof", "Profili to'lmaganlar", (p) => (p.profile ? p.profile.filled / (p.profile.total || 1) : null), 1]] });
    if (S.wide) {
      return chips + L.bar + (L.rows.length ? table([["Xodim", "", "name"], ["Rol", "", "role"], "Ish vaqti (Toshkent)", ["Profil", "", "prof"], ["Holat", "", "stud"], ["Oxirgi faollik", "", "seen"], ""], L.rows.map((p) => `<tr class="click" data-act="person-open" data-id="${p.id}">
        <td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(p.name))}</div><div><b>${esc(p.name)}</b> <span class="tiny">#${p.id}</span>${p.username ? `<div class="tiny">@${esc(p.username)}</div>` : ""}</div></div></td>
        <td>${pill(ROLE_PILL[p.role] || "grey", p.role_name)}${xp(p)}</td><td class="tiny" style="max-width:240px">${esc(p.hours || (p.role === "teacher" ? "kiritilmagan" : "—"))}</td>
        <td><button class="plain-link" data-act="prof-open" data-id="${p.id}">${profPill(p)}</button></td>
        <td>${!p.active ? pill("bad", "o'chirilgan") : p.in_bot ? pill("ok", "botda") : pill("gold", "botga kirmagan")}${p.role === "teacher" ? `<div class="tiny">${p.students || 0} o'quvchi</div>` : ""}</td>
        <td>${p.last_seen ? esc(fmtDate(p.last_seen, false)) + " " + fmtTime(p.last_seen) : "—"}</td>
        <td class="r"><button class="btn soft sm" data-act="person-open" data-id="${p.id}">Boshqarish</button></td></tr>`), L) : ltNone(L, `<div class="card">${empty("user", "Hech kim yo'q")}</div>`));
    }
    return chips + L.bar + (L.rows.length ? `<div class="card"><div class="list">${L.rows.map((p) => `
      <div class="item click" data-act="person-open" data-id="${p.id}"><div class="avatar sm">${esc(initials(p.name))}</div>
      <div class="grow"><div class="between"><div class="t">${esc(p.name)}</div>${pill(ROLE_PILL[p.role] || "grey", p.role_name)}</div><div class="s">${esc(sub(p) || "—")}</div><div style="margin-top:4px">${profPill(p)}${xp(p)}</div></div></div>`).join("")}</div></div>`
      : ltNone(L, `<div class="card">${empty("user", "Hech kim yo'q")}</div>`));
  },
};

// Bitta odam (xodim yoki o'quvchi) bilan amallar — botdagi buyruqlarning hammasi
const PERSON_ACTIONS = {
  reinvite: { label: "Yangi havola (botga qayta ulash)", ic: "share", confirm: "Eski Telegram akkaunt uziladi va yangi havola chiqadi. Davom etamizmi?" },
  agree: { label: "Sinovdan keyin rozi bo'ldi", ic: "check", body: { agreed: true } },
  edit: { label: "Ma'lumotlarni tahrirlash", ic: "pen" },  // personEdit
  level: { label: "Daraja", ic: "grad", form: (p) => [["value", "Daraja (A1, A2, B1…)", p.level || ""]] },
  tz: { label: "Vaqt zonasi", ic: "clock", form: (p) => [["value", "IANA zona (America/Chicago, Asia/Tashkent…)", p.tz || ""]] },
  maxday: { label: "Kunlik maksimum dars", ic: "calendar", form: (p) => [["value", "Dars soni (0 — umumiy qoida)", p.max_lessons_day || 0, "number"]] },
  shift: { label: "Smena", ic: "clock", form: (p) => [["value", "Toshkent vaqti: 16:00-23:00 (bir nechta: 16:00-23:00,04:00-10:00; bo'sh = 24/7)", p.shift || ""]] },
  zoom: { label: "Zoom havolasi", ic: "video", form: (p) => [["link", "Zoom havola (https://zoom.us/j/…)", p.zoom || ""], ["meeting_id", "Meeting ID (bo'sh — havoladan olinadi)", p.zoom_id || ""]] },
  target: { label: "Oylik maqsad (coin)", ic: "coin", form: (p) => [["value", "Coin (20 o'quvchi = 100 coin)", p.target ? p.target / 100 : ""], ["period", "Oy (YYYY-MM, bo'sh — joriy)", p.period || ""]] },
  discount: { label: "Shaxsiy chegirma", ic: "star", form: (p) => [["value", "Foiz (boshqa chegirmalar bilan qo'shilmaydi)", p.discount || 0, "number"]] },
  result: { label: "Natija bonusi o'qituvchiga", ic: "star", form: () => [["note", "Izoh (fuqarolik / sertifikat)", ""]] },
  installment: { label: "Bo'lib to'lash (ruxsat)", ic: "card", form: () => [["months", "Necha oylik paket", 2, "number"], ["first_usd", "1-qism, $", "", "number"], ["method", "Usul: zelle | stripe | uzs", "zelle"], ["close_days", "Qoldiq muddati, kun (bo'sh — siyosat)", "", "number"]] },
  installment_request: { label: "Bo'lib to'lash so'rovi (rahbarga)", ic: "card", form: () => [["note", "Izoh", ""]] },
  lost: { label: "Yo'qotildi deb belgilash", ic: "userx", danger: true, form: () => [["reason", "Sabab", ""]] },
  restore: { label: "Lidlarga qaytarish", ic: "refresh" },
  unlink: { label: "Botdan uzish", ic: "logout", danger: true, confirm: "Telegram akkaunt uziladi — u botga va ilovaga kira olmaydi, toki yangi havola berilmaguncha. Davom etamizmi?" },
  deactivate: { label: "O'chirish (faolsizlantirish)", ic: "x", danger: true, confirm: "Butunlay o'chiriladi: botdan uziladi, hamma ro'yxatlardan chiqadi, kelgusi darslari bekor bo'ladi — faqat «O'chirilganlar» da turadi. Davom etamizmi?" },
  activate: { label: "Qayta yoqish", ic: "check" },
};

async function personSheet(id) {
  const p = await run(() => api(`people/${id}`));
  if (!p) return;
  S.sel.person = p;
  const acts = p.actions.filter((a) => PERSON_ACTIONS[a] && !(a === "activate" && p.active) && !(a === "deactivate" && !p.active)
    && !(a === "unlink" && !p.in_bot) && !(a === "restore" && p.status !== "lost") && !(a === "lost" && p.status === "lost")
    && !(a === "agree" && !["lead", "trial_scheduled", "trial_done"].includes(p.status))
    && !(a === "shift" && p.role === "teacher"));  // o'qituvchi ish vaqti — «Profil» da (har kun uchun alohida)
  const info = [["Rol", p.role_name], p.status ? ["Holat", STATUS_UZ[p.status] || p.status] : null, ["Bot", !p.active ? "o'chirilgan" : p.in_bot ? "ulangan" + (p.username ? " · @" + p.username : "") : p.role === "student" && !p.can_join ? "sinovdan keyin" : "kirmagan"],
    p.phone ? ["Telefon", p.phone] : null, p.hours || p.shift ? [p.role === "student" ? "Smena" : "Ish vaqti", p.hours || p.shift] : null, ["Zona", p.tz], p.level ? ["Daraja", p.level] : null,
    p.discount ? ["Chegirma", p.discount + "%"] : null, p.lost_reason ? ["Sabab", p.lost_reason] : null, p.zoom ? ["Zoom", p.zoom] : null,
    p.source ? ["Manba", p.source] : null, p.legacy_lessons ? ["Avval o'tilgan", p.legacy_lessons + " dars"] : null, p.note ? ["Izoh", p.note] : null,
    p.max_lessons_day ? ["Kunlik maksimum", p.max_lessons_day + " dars"] : null,
    p.availability?.approved?.length ? ["Bo'sh vaqti", p.availability.approved.map((x) => `${x.day} ${x.start}–${x.end}`).join(", ")] : null,
    p.availability?.pending?.length ? ["Bo'sh vaqt (kutilmoqda)", p.availability.pending.map((x) => `${x.day} ${x.start}–${x.end}`).join(", ")] : null].filter(Boolean);
  openSheet(`<h3>${esc(p.name)} <span class="tiny">#${p.id}</span></h3>
    <div class="card flat">${info.map(([k, v]) => `<div class="between"><span class="muted">${esc(k)}</span><b style="text-align:right;word-break:break-all">${esc(v)}</b></div>`).join("")}</div>
    <div class="act-list">${p.extra_perms === undefined ? "" : `<button class="method pm-open" data-act="pm-open" data-id="${p.id}">${icon("shield", 18)}<span class="grow">Qo'shimcha ruxsatlar<span class="tiny">${p.extra_perms ? `rolidan tashqari ${p.extra_perms} ta berilgan` : "rolida yo'q ishlarga ruxsat berish"}</span></span>${icon("chevR", 16)}</button>`}${acts.map((a) => `<button class="method${PERSON_ACTIONS[a].danger ? " danger" : ""}" data-act="person-do" data-a="${a}">${icon(PERSON_ACTIONS[a].ic, 18)}<span class="grow">${esc(PERSON_ACTIONS[a].label)}</span></button>`).join("") || `<div class="tiny">Bu odam uchun sizda amal yo'q.</div>`}</div>
    <div class="btns" style="margin-top:8px">${p.role === "student" ? `<button class="btn soft" data-act="st-open" data-id="${p.id}">${icon("users", 18)} O'qituvchi va jadval</button>`
      : `<button class="btn ${p.profile && !p.profile.complete ? "primary" : "soft"}" data-act="prof-open" data-id="${p.id}">${icon("user", 18)} Profil${p.profile ? ` ${p.profile.filled}/${p.profile.total}` : ""}</button>`}
      ${p.role === "expert" ? `<button class="btn primary" data-act="expert-courses" data-id="${p.id}">${icon("book", 18)} Biriktirilgan kurslar</button>` : ""}
      ${S.me.can_switch && !S.me.acting && (S.me.act_roles || []).includes(p.role) && p.active ? `<button class="btn plain" data-act="act-pick" data-id="${p.id}">${icon("eye", 18)} Uning ko'zi bilan</button>` : ""}</div>`);
}

// ------------------------------------------------------------------ Qo'shimcha ruxsatlar (faqat Rahbar beradi)
// Har ruxsat alohida belgilanadi. Rolida bori ko'rsatiladi, lekin o'zgarmaydi. Kerakli bog'liq ruxsat o'zi birga yoqiladi.
async function permSheet(id) {
  const d = await run(() => api(`people/${id}/perms`));
  if (!d) return;
  const all = Object.fromEntries(d.groups.flatMap((g) => g.items.map((x) => [x.key, x])));
  S.pm = { id, d, all, on: new Set(d.extra), was: new Set(d.extra), q: "", f: "all", open: new Set(d.groups.filter((g) => g.items.some((x) => x.on)).map((g) => g.id)) };
  const base = Object.values(all).filter((x) => x.base).length;
  openSheet(`<h3>Qo'shimcha ruxsatlar</h3>
    <div class="pm-who"><div class="avatar sm">${esc(initials(d.person.name))}</div><div class="grow"><b>${esc(d.person.name)}</b> ${pill(ROLE_PILL[d.person.role] || "grey", d.person.role_name)}
      <div class="tiny">Rolida ${base} ta ruxsat bor — ular o'zgarmaydi. Shu xodimga yana nima kerak bo'lsa, belgilang.</div></div></div>
    <div class="filters pm-f"><input class="input q" type="search" placeholder="Ruxsatni qidirish: chegirma, to'lov, oylik…" data-input="pm-q" aria-label="Ruxsatni qidirish"><div class="seg inline" id="pm-seg"></div></div>
    <div id="pm-list" class="pm-list"></div>
    <div class="pm-foot"><span class="grow" id="pm-sum"></span><button class="btn primary" data-act="pm-save">${icon("check", 18)} Saqlash</button></div>`,
  (root) => { root.querySelector(".sheet").classList.add("wide", "nofocus"); permDraw(); });
}
function permDraw() {
  const P = S.pm, q = normQ(P.q), hit = (x) => !q || normQ(`${x.title} ${x.hint}`).includes(q);
  const vis = (x) => hit(x) && (P.f === "all" || P.on.has(x.key));
  $("#pm-seg").innerHTML = [["all", "Hammasi", ""], ["on", "Berilgani", P.on.size]].map(([k, n, c]) => `<button data-act="pm-f" data-v="${k}" aria-pressed="${P.f === k}">${n}${c === "" ? "" : ` <span class="n">${c}</span>`}</button>`).join("");
  $("#pm-list").innerHTML = P.d.groups.map((g) => {
    const free = g.items.filter((x) => !x.base), base = P.f === "all" ? g.items.filter((x) => x.base && hit(x)) : [];
    const show = free.filter(vis), n = free.filter((x) => P.on.has(x.key)).length;
    if (!show.length && !base.length) return "";
    const open = !!q || P.f === "on" || P.open.has(g.id);
    return `<section class="pm-g${open ? " open" : ""}">
      <div class="pm-gh"><button class="pm-gt" data-act="pm-g" data-v="${g.id}" aria-expanded="${open}">${icon("chevD", 16)}<b>${esc(g.name)}</b>
        ${free.length ? `<span class="tiny">${n ? `<b class="c-brand">${n}</b> / ${free.length}` : `${free.length} ta`}</span>` : `<span class="tiny">rolida hammasi bor</span>`}</button>
        ${open && free.length > 1 && P.f === "all" && !q ? `<button class="lnk" data-act="pm-all" data-v="${g.id}">${n === free.length ? "Hammasini olib tashlash" : "Hammasini belgilash"}</button>` : ""}</div>
      ${open ? `<div class="pm-items">${show.map((x) => `<label class="pm-i${P.on.has(x.key) ? " on" : ""}"><input type="checkbox" data-change="pm-tg" data-k="${x.key}" ${P.on.has(x.key) ? "checked" : ""}>
        <span class="grow"><span class="pm-t">${esc(x.title)}${x.sensitive ? ` ${pill("warn", "muhim")}` : ""}</span>${x.hint ? `<span class="tiny">${esc(x.hint)}</span>` : ""}</span></label>`).join("")}
        ${base.length ? `<details class="pm-base" ${q ? "open" : ""}><summary>${icon("check", 14)} Rolida bor: ${base.length} ta</summary>${base.map((x) => `<div class="tiny">${esc(x.title)}</div>`).join("")}</details>` : ""}</div>` : ""}</section>`;
  }).join("") || empty("search", P.f === "on" && !q ? "Hali qo'shimcha ruxsat berilmagan" : "Bunday ruxsat topilmadi");
  const add = [...P.on].filter((k) => !P.was.has(k)).length, del = [...P.was].filter((k) => !P.on.has(k)).length;
  $("#pm-sum").innerHTML = `<b>${P.on.size} ta</b> qo'shimcha ruxsat${add || del ? `<span class="tiny"> · ${[add ? `${add} ta qo'shildi` : "", del ? `${del} ta olindi` : ""].filter(Boolean).join(", ")} — hali saqlanmadi</span>` : ""}`;
  $('.pm-foot [data-act="pm-save"]').disabled = !add && !del;
}
// Belgilanganda — ishlashi uchun keraklilari birga yoqiladi; olib tashlanganda — unga bog'liqlari birga o'chadi
function permSet(keys, on) {
  const { all, on: set } = S.pm, moved = [];
  const step = (k) => {
    const x = all[k];
    if (!x || x.base || set.has(k) === on) return;
    if (on) set.add(k); else set.delete(k);
    if (!keys.includes(k)) moved.push(x.title);
    (on ? x.needs : Object.values(all).filter((y) => y.needs.includes(k)).map((y) => y.key)).forEach(step);
  };
  keys.forEach(step);
  if (moved.length) toast(`${on ? "Birga yoqildi" : "Birga o'chdi"}: ${moved.join(", ")}`);
}

// Kurs eksperti: qaysi kurslarning material va mashqlarini tahrirlay oladi
async function expertCourses(id) {
  const d = await run(() => api(`lms/experts?user_id=${id}`));
  if (!d) return;
  openSheet(`<h3>Biriktirilgan kurslar</h3><div class="tiny">${esc(d.name || "")} — faqat belgilangan kurslarning darslari, materiallari va mashqlarini yaratadi va tahrirlaydi. Kurs sozlamalari, guruhlar va o'quvchilar unga ko'rinmaydi.</div>
    ${d.courses.length ? `<div class="card flat" style="margin-top:8px">${d.courses.map((c) => `<label class="chk" style="display:flex;gap:10px;padding:6px 0"><input type="checkbox" class="ex-c" value="${c.id}" ${c.on ? "checked" : ""}><span>${esc(c.title)}${c.status === "draft" ? ` <span class="tiny">(qoralama)</span>` : c.status === "archived" ? ` <span class="tiny">(arxivda)</span>` : ""}</span></label>`).join("")}</div>`
      : empty("book", "Hali kurs yo'q", "Avval Kurslar bo'limida kurs yarating")}
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`);
  S.sheetSubmit = async () => {
    const ids = [...document.querySelectorAll(".ex-c:checked")].map((x) => +x.value);
    const r = await run(() => api("lms/experts", { method: "POST", body: { user_id: id, course_ids: ids } }), "Saqlandi");
    if (r) personSheet(id);
  };
}

// Ma'lumotlarni tahrirlash: o'quvchi — hammasi bitta oynada; xodim — ism, telefon, til (qolgani «Profil» da)
const LANGS = [["uz", "O'zbekcha"], ["ru", "Ruscha"], ["en", "Inglizcha"]];
const fmOpt = (items, cur, none = "—") => `${none === null ? "" : `<option value="">${none}</option>`}${items.map(([v, n]) => `<option value="${esc(v)}" ${String(v) === String(cur ?? "") ? "selected" : ""}>${esc(n)}</option>`).join("")}`;
const fmIn = (id, label, v = "", attrs = "") => `<div class="field"><label for="${id}">${label}</label><input class="input" id="${id}" value="${esc(v ?? "")}" ${attrs}></div>`;
const fmSel = (id, label, items, cur, none = "—", attrs = "") => `<div class="field"><label for="${id}">${label}</label><select class="input" id="${id}" ${attrs}>${fmOpt(items, cur, none)}</select></div>`;
const tzItems = (states, cur) => [...new Set([...(cur ? [cur] : []), ...Object.values(states), "Asia/Tashkent"])].sort().map((z) => [z, z === "Asia/Tashkent" ? "Toshkent (Asia/Tashkent)" : z.replace(/_/g, " ")]);
async function personEdit(id, back) {
  const p = await run(() => api(`people/${id}`));
  if (!p) return;
  if (!p.actions.includes("edit") || !p.form) return toast("Bu ma'lumotlarni tahrirlashga ruxsat yo'q", "bad");
  const st = p.role === "student", F = p.form, keys = ["full_name", "phone", ...(p.in_bot ? [] : ["username"]), "lang"];
  if (st) keys.push("course_id", "level", "state", "goal", "profession", "source", "note", ...(F.full ? ["tz"] : []));
  const tg = p.in_bot ? `<div class="field"><label>Telegram</label><div class="input ro">${icon("check", 14)} ${p.username ? "@" + esc(p.username) : "ulangan"}</div></div>`
    : fmIn("ed-username", "Telegram", p.username || "", 'placeholder="@username"');
  const srcs = [...new Set([...(p.source ? [p.source] : []), ...F.sources])].map((x) => [x, x === "import" ? "Jadvaldan ko'chirilgan" : x]);
  openSheet(`<h3>Ma'lumotlarni tahrirlash</h3><div class="tiny">${esc(p.name)} · #${p.id}</div>
    ${fmIn("ed-full_name", "FIO", p.name)}
    <div class="grid2">${fmIn("ed-phone", "Telefon", p.phone || "", 'type="tel" placeholder="+1 … yoki +998 …"')}${tg}</div>
    ${st ? `<div class="grid2">${fmSel("ed-course_id", "Kurs", F.courses.map((c) => [c.id, c.name]), p.course_id)}${fmSel("ed-level", "Daraja", [...(p.level && !F.levels.includes(p.level) ? [p.level] : []), ...F.levels].map((x) => [x, x]), p.level)}</div>
      <div class="grid2">${fmSel("ed-state", "Shtat", Object.keys(F.states).sort().map((x) => [x, x]), p.state, "—", 'data-change="ed-state"')}${F.full ? fmSel("ed-tz", "Vaqt zonasi", tzItems(F.states, p.tz), p.tz, null) : fmSel("ed-lang", "Til", LANGS, p.lang, null)}</div>
      ${F.full ? `<div class="grid2">${fmSel("ed-lang", "Til", LANGS, p.lang, null)}${fmSel("ed-source", "Qayerdan kelgan", srcs, p.source)}</div>` : fmSel("ed-source", "Qayerdan kelgan", srcs, p.source)}
      <div class="grid2">${fmIn("ed-goal", "Maqsadi", p.goal || "")}${fmIn("ed-profession", "Kasbi", p.profession || "")}</div>
      <div class="field"><label for="ed-note">Izoh</label><textarea class="input" id="ed-note" rows="2">${esc(p.note || "")}</textarea></div>
      <div class="tiny">Kurs o'zgarsa — keyingi to'lov shu kurs narxida hisoblanadi. Vaqt zonasi o'zgarsa — jadvalni qayta saqlang. O'qituvchi va jadval — o'quvchi kartasida.</div>`
      : `${fmSel("ed-lang", "Til", LANGS, p.lang, null)}<div class="tiny">Tug'ilgan sana, malaka, ish vaqti, hujjatlar va boshqalar — «Profil» da.</div>
      <button class="btn soft block" data-act="prof-open" data-id="${p.id}">${icon("user", 18)} Profilni ochish</button>`}
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`);
  S.sel.edStates = F.states || {};
  S.sheetSubmit = async () => {
    const body = {}, was = { full_name: p.name };
    for (const k of keys) {  // faqat o'zgargani yuboriladi
      const v = $("#ed-" + k)?.value.trim();
      if (v !== undefined && v !== String((k in was ? was[k] : p[k]) ?? "")) body[k] = v;
    }
    if (body.full_name !== undefined && body.full_name.length < 2) return toast("⚠️ FIO kiriting");
    if (!Object.keys(body).length) return toast("O'zgarish yo'q");
    const r = await run(() => api(`people/${p.id}/edit`, { method: "POST", body }));
    if (!r) return;
    toast("✅ " + (r.message || "Saqlandi"), "ok");
    (back || personSheet)(p.id);
    if (S.data[S.tab] !== undefined) load(S.tab, true);
  };
}
// Allaqachon o'qiyotgan, lekin bazaga kiritilmagan o'quvchini qo'lda qo'shish (administrator, moliya, rahbar)
const ST_DAYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];
async function studentNewSheet() {
  const m = await run(() => api("student-form"));
  if (!m) return;
  openSheet(`<h3>${icon("plus", 20)} O'quvchi qo'shish</h3>
    <div class="tiny">O'qiyotgan, lekin bazaga kiritilmagan o'quvchi uchun: darrov «faol» bo'ladi. Hali o'qimaydigan, qiziqqan odamni — CRM → Voronka → «Yangi lid» orqali kiriting.</div>
    ${fmIn("sn-name", `FIO <span class="req">*</span>`, "", 'placeholder="Ism Familiya"')}
    <div class="grid2">${fmIn("sn-phone", "Telefon", "", 'type="tel" placeholder="+1 … yoki +998 …"')}${fmIn("sn-telegram", "Telegram", "", 'placeholder="@username"')}</div>
    <div class="grid2">${fmSel("sn-course_id", `Kurs <span class="req">*</span>`, m.courses.map((c) => [c.id, c.name]), "", "Tanlang")}${fmSel("sn-level", "Daraja", m.levels.map((x) => [x, x]))}</div>
    <div class="grid2">${fmSel("sn-state", "Shtat (AQSH)", Object.keys(m.states).sort().map((x) => [x, x]))}${fmSel("sn-lang", "Til", LANGS, "uz", null)}</div>
    <b class="fm-h">O'qituvchi va jadval</b>
    ${fmSel("sn-teacher_id", "O'qituvchi", m.teachers.map((x) => [x.id, x.name]), "", "Keyin biriktiraman")}
    <div class="field"><label>Dars kunlari va soati</label><div class="sn-days">${ST_DAYS.map((d, i) => `<div class="sn-day"><button type="button" class="chip" data-act="sn-day" data-i="${i}" aria-pressed="false">${d}</button><input class="input sm" type="time" id="sn-t${i}" value="19:00" aria-label="${d} soati" hidden></div>`).join("")}</div></div>
    ${fmSel("sn-tz", "Soatlar qaysi vaqt bo'yicha", [["", "O'quvchi vaqti (shtati bo'yicha)"], ["Asia/Tashkent", "Toshkent vaqti"]], "", null)}
    <b class="fm-h">To'lov</b>
    <div class="grid2">${fmIn("sn-lessons_left", "Qolgan to'langan darslar", "", 'type="number" min="0" inputmode="numeric"')}${fmIn("sn-next_payment", "Keyingi to'lov sanasi", "", 'type="date"')}</div>
    <div class="grid2">${fmIn("sn-amount", "Oxirgi to'lov, $", "", 'inputmode="decimal"')}${fmIn("sn-paid_at", "To'langan sana", "", 'type="date"')}</div>
    <div class="grid2">${fmSel("sn-method", "To'lov usuli", [["zelle", "Zelle"], ["stripe", "Karta (Stripe)"], ["uzs", "So'm"]])}${fmSel("sn-source", "Qayerdan kelgan", m.sources.map((x) => [x, x]), "", "Eski o'quvchi")}</div>
    <div class="field"><label for="sn-note">Izoh</label><textarea class="input" id="sn-note" rows="2"></textarea></div>
    <div id="sn-res"></div>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Qo'shish va havola olish</button>`);
  S.sheetSubmit = async (force) => {
    const v = (k) => $("#sn-" + k).value.trim();
    if (v("name").length < 2) return toast("⚠️ FIO kiriting");
    if (!v("course_id")) return toast("⚠️ Kursni tanlang");
    const body = { force: force === true };
    for (const k of ["name", "phone", "telegram", "course_id", "level", "state", "lang", "teacher_id", "tz", "lessons_left", "next_payment", "amount", "paid_at", "method", "source", "note"]) if (v(k)) body[k] = v(k);
    const sch = ST_DAYS.map((d, i) => [d, $("#sn-t" + i)]).filter(([, t2]) => !t2.hidden && t2.value).map(([d, t2]) => `${d} ${t2.value}`);
    if (sch.length) body.schedule = sch.join(", ");
    const r = await run(() => api("students/new", { method: "POST", body }), (x) => (x.ok ? "✅ O'quvchi qo'shildi" : ""));
    if (!r) return;
    if (r.ok === false) {
      $("#sn-res").innerHTML = `<div class="banner warn"><span>${icon("alert", 18)}</span><div class="grow"><b>${esc(r.error)}</b><div class="tiny">${esc(r.duplicate.name)} · #${r.duplicate.id} · ${esc(STATUS_UZ[r.duplicate.status] || r.duplicate.status)}</div>
        <div class="btns"><button class="btn soft sm" data-act="st-open" data-id="${r.duplicate.id}">Kartasini ochish</button>${r.same === "name" ? `<button class="btn plain sm" data-act="sn-force">Boshqa odam — baribir qo'shish</button>` : ""}</div></div></div>`;
      $("#sn-res").scrollIntoView({ block: "center" });
      return;
    }
    if (S.tab === "students") load("students", true);
    openSheet(`<div class="empty" style="padding:8px"><div class="ic" style="background:var(--ok-soft);color:var(--ok)">${icon("check", 28)}</div><b>${esc(r.name)} qo'shildi</b>
        <span class="tiny">${r.teacher ? `O'qituvchi: ${esc(r.teacher)} · ` : ""}qolgan darslar: ${r.lessons_left}</span></div>
      ${(r.warnings || []).length ? `<div class="banner"><span>${icon("alert", 18)}</span><div class="grow tiny">${esc(r.warnings.join("; "))}</div></div>` : ""}
      <div class="tiny">Havolani o'quvchiga yuboring — bosganda botga o'z kartasi bilan kiradi (14 kun, bir marta ishlaydi).</div>
      <div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}" aria-label="Nusxa">${icon("copy", 16)}</button></div>
      <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Yuborish</button>
      <button class="btn soft block" data-act="st-open" data-id="${r.id}">${icon("users", 18)} Kartasini ochish</button>`);
  };
}

async function personDo(a) {
  const p = S.sel.person, spec = PERSON_ACTIONS[a];
  if (a === "edit") return personEdit(p.id);
  const send = async (body) => {
    const r = await run(() => api(`people/${p.id}/${a}`, { method: "POST", body }));
    if (!r) return;
    if (r.invite) {
      openSheet(`<h3>Shaxsiy havola</h3><div class="tiny">${esc(r.message || "14 kun amal qiladi, bir marta ishlaydi")}</div>
        <div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}">${icon("copy", 16)}</button></div>
        <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Yuborish</button>`);
    } else {
      toast("✅ " + (r.message || "Saqlandi"));
      personSheet(p.id);
    }
    if (S.data[S.tab] !== undefined) load(S.tab, true);
  };
  if (spec.form) {
    const flds = spec.form(p);
    openSheet(`<h3>${esc(spec.label)}</h3><div class="tiny">${esc(p.name)}</div>
      ${flds.map(([k, label, v, type]) => `<div class="field"><label for="pf-${k}">${esc(label)}</label><input class="input" id="pf-${k}" ${type === "number" ? 'type="number" inputmode="decimal" step="any"' : ""} value="${esc(v ?? "")}"></div>`).join("")}
      <button class="btn ${spec.danger ? "bad" : "primary"} block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`);
    S.sheetSubmit = () => { const body = {}; flds.forEach(([k]) => { body[k] = $("#pf-" + k).value.trim(); }); return send(body); };
    return;
  }
  if (spec.confirm && !(await confirmDialog(spec.confirm))) return;
  return send(spec.body || {});
}

// ================================================================== SOZLAMALAR
const ARCHIVE_STATE = { off: "ulanmagan (sozlanmagan)", ok: "ulangan", missing: "ulanish uzilgan" };
function storageHtml(st) {
  const gb = (x) => `${x.free_gb} GB bo'sh / ${x.total_gb} GB`;
  const r = st.recordings || {};
  const n = (k) => (r[k] ? `${r[k].count} ta (${r[k].gb} GB)` : "0");
  const low = st.disk && st.disk.free_gb < st.min_free_gb * 1.5;
  return `<div style="margin-top:8px;border-top:1px solid var(--line);padding-top:8px">
    <div class="between"><span>Server diski</span><b${low ? ' style="color:var(--bad)"' : ""}>${st.disk ? gb(st.disk) : "—"}</b></div>
    <div class="between"><span>Storage Box</span><b${st.archive.state === "missing" ? ' style="color:var(--bad)"' : ""}>${esc(ARCHIVE_STATE[st.archive.state] || st.archive.state)}${st.archive.free_gb != null ? ` · ${gb(st.archive)}` : ""}</b></div>
    <div class="between"><span>Dars yozuvlari</span><b>serverda ${n("local")}${st.archive.state === "off" ? "" : ` · Storage Box'da ${n("archive")}`}</b></div>
    <div class="tiny" style="margin-top:4px">${st.keep_days ? `Yozuv ${st.keep_days} kun saqlanadi (o'chirilgani: ${r.gone ? r.gone.count : 0} ta)` : "Yozuvlar muddatsiz saqlanadi"}${st.archive.state === "off" ? "" : `; ${st.local_days} kundan keyin Storage Box'ga ko'chadi`}.
      Serverda ${st.min_free_gb} GB dan kam joy qolsa, eski yozuvlar o'zi ko'chiriladi yoki o'chiriladi va sizga xabar keladi.</div>
    ${st.archive.state === "ok" ? "" : `<div class="tiny" style="margin-top:4px">${st.archive.state === "off" ? "Ulash" : "Qayta ulash"}: serverda <code>cd /opt/lisan &amp;&amp; sudo bash deploy/storagebox.sh</code> — login va parolni so'raydi (qo'llanma, 4b).</div>`}</div>`;
}
const POLICY_GROUPS = [["Chegirma va narx", /discount|price|rate|fee|bonus|fine|cents|pct|installment/], ["Darslar", /lesson|late|no_show|resched|freeze|trial|feedback|minutes/],
  ["Vazifa va hisobot", /task|sla|report|kpi|risk|reminder|hours|work/], ["To'lov rekvizitlari", /details|zelle|uzs|stripe/]];
SCREENS.settings = {
  load: async () => {
    const tech = can("calls.settings");
    const [d, quo, rc, ai, va] = await Promise.all([api("settings"), ...["quo/status", "ringcentral/status", "callai", "voice"].map((x) => (tech ? api(x).catch(() => null) : null))]);
    return { ...d, quo, rc, ai, va };
  },
  view(d) {
    const group = (key) => (POLICY_GROUPS.find(([, re]) => re.test(key)) || ["Boshqa"])[0];
    const groups = {};
    d.policy.forEach((x) => { (groups[group(x.key)] ||= []).push(x); });
    const val = (x) => (x.type === "bool" ? (x.value ? "Ha" : "Yo'q") : x.type === "json" ? JSON.stringify(x.value) : String(x.value ?? ""));
    const canExport = can("export"); // bazani yuklab olish — faqat Axmadali va u ruxsat bergan xodim
    const h = d.health;
    return `${canExport || d.can_fx ? `<div class="set-g">${canExport ? `<section class="card"><div><b>Excel eksport</b><div class="tiny">Oylik ma'lumot. Google Sheets'ga ham import qilinadi.</div></div>
        <div class="in-row"><input class="input" id="ex-period" type="month" value="${S.period}" aria-label="Oy">
        <button class="btn primary" data-act="export">${icon("download", 17)} ${PANEL ? "Yuklab olish" : "Botga yuborish"}</button></div></section>` : ""}
      ${d.can_fx ? `<section class="card"><div><b>Dollar kursi</b><div class="tiny">${d.fx.rate ? esc([`1$ = ${d.fx.rate} so'm`, d.fx.date, d.fx.source].filter(Boolean).join(" · ")) : "o'rnatilmagan"}</div></div>
        <div class="in-row"><input class="input" id="fx-rate" inputmode="decimal" placeholder="12850" value="${d.fx.rate || ""}" aria-label="Dollar kursi"><button class="btn soft" data-act="fx-save">${icon("check", 17)} Saqlash</button></div></section>` : ""}</div>` : ""}
      <h2 class="sec"><span>Kurslar va narxlar<small> · 1 dars uchun</small></span>${d.can_courses ? `<button class="btn soft sm" data-act="course-new">${icon("plus", 16)} Yangi kurs</button>` : ""}</h2>
      <div class="card"><div class="list">${d.courses.map((c) => `<div class="item crs"><div class="grow"><div class="t">${esc(c.name)}</div><div class="s">${esc(c.code)}${c.active ? "" : " · nofaol"}</div></div>
        <b class="num">${money(c.price)}</b><div class="btns tight">${d.can_price ? `<button class="btn soft sm" data-act="price-edit" data-id="${c.id}">${icon("pen", 15)} Narxi</button>` : ""}
        <button class="btn soft sm" data-act="cat-edit" data-id="${c.id}" title="O'quvchi ilovasidagi kurs sahifasi">${icon("book", 15)} Katalog</button></div></div>`).join("")}</div></div>
      ${Object.entries(groups).map(([g, items]) => `<h2 class="sec">${esc(g)}<small>${items.length}</small></h2><div class="card"><div class="list">${items.map((x) => `
        <div class="item${d.can_edit ? " click" : ""}" title="${esc(x.key)}" ${d.can_edit ? `data-act="policy-edit" data-k="${x.key}"` : ""}><div class="grow"><div class="t">${esc(x.desc || x.key)}</div>${x.changed ? `<div class="s">o'zgartirilgan</div>` : ""}</div>
        <b class="pol-v">${esc(val(x).slice(0, 60))}</b></div>`).join("")}</div></div>`).join("")}
      ${h ? `<h2 class="sec">Tizim holati</h2><div class="card"><div class="between"><span>Navbatdagi xabarlar</span><b>${h.backlog}</b></div><div class="between"><span>Xatoli xabarlar</span><b>${h.failed}</b></div>
        <div class="tiny" style="margin-top:6px">${Object.entries(h.flags).map(([k, v]) => `${esc(k)}: ${v ? "bor" : "—"}`).join(" · ")}</div>
        ${h.storage ? storageHtml(h.storage) : ""}
        <div class="tiny" style="margin-top:6px">${h.jobs.map((j) => `• ${esc(j.name)} ${esc(j.key || "")} (${esc(fmtDate(j.at, false))} ${fmtTime(j.at)})`).join("<br>")}</div></div>` : ""}
      ${d.rc ? rcHtml(d.rc) : ""}
      ${d.va ? vaHtml(d.va) : ""}
      ${d.quo && (d.quo.api_key || d.quo.webhook_secret) ? quoHtml(d.quo) : ""}
      ${d.ai ? aiHtml(d.ai) : ""}`;
  },
};

// ================================================================== HISOBOT
const tgHtml = (html) => esc(html).replace(/&lt;(\/?)(b|i|u|s|code)&gt;/g, "<$1$2>").replace(/\n/g, "<br>");
SCREENS.report = {
  load: () => api("report"),
  view(d) {
    // Bot matni bo'laklarga ajratiladi: sarlavha, ko'rsatkichlar va «•» bilan boshlangan ro'yxatlar
    const secs = [];
    let cur = { title: "", rows: [], items: [] };
    for (const raw of d.html.split("\n")) {
      const line = raw.replace(/✅\s*(?=\d)/g, "o'tildi ").replace(/⏰/g, "· kechikib").replace(/\p{Extended_Pictographic}\uFE0F?\s*/gu, "").trim(), h = line.match(/^[^\p{L}<]*<b>([^<]+?):?<\/b>:?$/u);
      if (!line) continue;
      if (h) { if (cur.title || cur.rows.length || cur.items.length) secs.push(cur); cur = { title: h[1], rows: [], items: [] }; }
      else if (/^[•–-]\s/.test(line)) cur.items.push(line.replace(/^[•–-]\s*(\[[A-Z]\]\s*)?/, ""));
      else cur.rows.push(line);
    }
    secs.push(cur);
    return `<div class="note">${icon("send", 16)}<span>Shu hisobot har kuni guruhga avtomatik yuboriladi. Excel eksport — «Sozlamalar» bo'limida.</span></div>
      <div class="rep">${secs.map((x) => `<section class="card">${x.title ? `<div class="card-h"><b>${tgHtml(x.title)}</b>${x.items.length && !x.rows.length ? `<span class="cnt">${x.items.length}</span>` : ""}</div>` : ""}
        ${x.rows.length ? `<div class="rep-r">${x.rows.map((r) => { const m = r.match(/^([^:<]{2,24}):\s+(.*)$/); return m ? `<div><span>${tgHtml(m[1])}</span><p>${tgHtml(m[2])}</p></div>` : `<p>${tgHtml(r)}</p>`; }).join("")}</div>` : ""}
        ${x.items.length ? `<ul>${x.items.map((r) => `<li>${tgHtml(r)}</li>`).join("")}</ul>` : ""}</section>`).join("")}</div>`;
  },
};

// ================================================================== ISH JARAYONLARI (administrator, Umida, Axmadali)
SCREENS.ops = {
  load: async () => {
    const [av, wb] = await Promise.all([can("lessons.availability") ? api("availability?pending=1") : null, can("winback.edit") ? api("winback") : null]);
    return { av, wb };
  },
  view(d) {
    const av = !d.av ? "" : d.av.pending.length ? d.av.pending.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.name)} <span class="tiny">smena ${esc(x.shift || "—")}</span></div>
      <div class="s">${x.pending.map((p) => `${p.day} ${p.start}–${p.end}`).join(", ")}</div>${x.approved.length ? `<div class="s">Hozirgi: ${x.approved.map((p) => `${p.day} ${p.start}–${p.end}`).join(", ")}</div>` : ""}</div>
      <button class="btn ok sm" data-act="avail-decide" data-id="${x.id}" data-v="1">${icon("check", 16)}</button><button class="btn bad sm" data-act="avail-decide" data-id="${x.id}" data-v="0">${icon("x", 16)}</button></div>`).join("")
      : `<div class="tiny">Tasdiqlashni kutayotgan bo'sh vaqt yo'q</div>`;
    const WB = { empty: ["yozilmagan", "grey"], pending: ["Umida tasdiqlashi kerak", "gold"], approved: ["tasdiqlangan", "ok"] };
    const wb = !d.wb ? "" : d.wb.items.map((x) => `<div class="card flat"><div class="between"><b>${x.month}-oy</b>${pill(WB[x.status][1], WB[x.status][0])}</div>
      <textarea class="input" id="wb-${x.month}" rows="3" placeholder="Foydali maslahat, ibora, mini-dars… (sotuv yo'q)">${esc(x.text)}</textarea>
      <div class="btns tight"><button class="btn soft sm" data-act="wb-save" data-v="${x.month}">${icon("check", 16)} Saqlash</button>
      ${x.status === "pending" && d.wb.can_approve ? `<button class="btn ok sm" data-act="wb-approve" data-v="${x.month}">Tasdiqlash</button>` : ""}</div></div>`).join("");
    return `<div class="cols">${d.av || can("students.import") ? `<div class="col">
      ${!d.av ? "" : `<section class="card"><h3>${icon("clock", 18)} O'qituvchilar bo'sh vaqti</h3><div class="tiny">O'qituvchi o'z smenasi ichida kiritadi — 3 soat ichida tasdiqlang.</div><div class="list">${av}</div></section>`}
      ${!can("students.import") ? "" : `<section class="card"><h3>${icon("upload", 18)} O'quvchilarni jadvaldan ko'chirish</h3>
        <div class="tiny">Excel (.xlsx) yoki CSV. Sarlavhalar: <b>FIO, Telefon, Telegram, Shtat, Kurs, Daraja, O'qituvchi, Jadval</b> (Du 19:00, Ch 19:00), <b>Jadval zonasi</b> (Toshkent — soatlar O'zbekiston vaqtida bo'lsa), <b>To'lov summasi, To'lov sanasi, To'lov usuli, To'langan darslar, Qolgan darslar, Keyingi to'lov</b> (2026-12-20), <b>Izoh</b>. O'quvchilar lid emas — darrov «o'qiyapti» bo'lib, o'qituvchisiga biriktiriladi. Avval tekshiriladi, keyin ko'chiriladi va har biriga shaxsiy havola chiqadi. Umida tekshiradi.</div>
        <label class="check" style="margin-top:8px"><input type="checkbox" id="imp-newt" ${S.sel.impNewT ? "checked" : ""}><span>Bazada yo'q o'qituvchilarni yangi o'qituvchi qilib qo'shish<div class="tiny">Ism bo'yicha qidiriladi: «Zarifa» bazadagi yagona «Zarifa …» ga biriktiriladi</div></span></label>
        <label class="btn soft block" style="margin-top:8px">${icon("file", 18)} Faylni tanlash<input type="file" id="imp-file" accept=".xlsx,.csv,text/csv" hidden></label>
        <div id="imp-res"></div></section>`}</div>` : ""}
      ${!d.wb ? "" : `<div class="col"><section class="card"><h3>${icon("msg", 18)} Yo'qotilgan o'quvchilarga oylik xabar</h3>
        <div class="tiny">Yo'qotilganidan keyin 6 oy davomida oyiga bitta foydali xabar. Administrator yozadi, Umida tasdiqlaydi. Bot har kuni o'zi yuboradi.</div>${wb}</section></div>`}</div>`;
  },
};

// ================================================================== AXMADALI VA UMIDA: tahlil, shikoyatlar, yozishmalar, matnlar
const pct = (x) => (x === null || x === undefined ? "—" : x + "%");
const srcName = (x) => (x === "—" ? "Manba ko'rsatilmagan" : x);
const LTV_DIMS = [["source", "Manba"], ["course", "Kurs"], ["sales", "Sotuv menejeri"], ["teacher", "O'qituvchi"]];
SCREENS.analytics = {
  load: async () => { const [ltv, ads] = await Promise.all([api("analytics/ltv"), can("marketing.spend") ? api("analytics/ads?period=" + S.period) : null]); return { ltv, ads }; },
  view(d) {
    const L = d.ltv, A = d.ads;
    const dim = S.filter.ltvdim || "source";
    const Lv = ltList("ltv", L.by[dim] || [], { sorts: [["ltv", "LTV: kattadan", (r) => r.ltv, -1], ["students", "O'quvchilar soni", (r) => r.students, -1], ["revenue", "Tushum", (r) => r.revenue, -1], ["profit", "Foyda", (r) => r.profit, -1], ["ltvp", "LTV (foyda)", (r) => r.ltv_profit, -1], ["months", "O'rtacha oy", (r) => r.months, -1], ["key", "Nomi: A–Z", (r) => r.key, 1]] });
    const rows = Lv.rows;
    const target = L.target ? `${money(L.target)} · ${L.ltv >= L.target ? "bajarilmoqda" : "past"}` : "belgilanmagan";
    const targetNote = L.target ? "" : L.suggest_target ? "belgilash vaqti keldi" : `${L.observed_days} kundan beri o'lchanmoqda`;
    const ltvRows = rows.length ? (S.wide ? table([[LTV_DIMS.find((x) => x[0] === dim)[1], "", "key"], ["O'quvchi", "r", "students"], ["Tushum", "r", "revenue"], ["Foyda", "r", "profit"], ["LTV", "r", "ltv"], ["LTV (foyda)", "r", "ltvp"], ["O'rt. oy", "r", "months"]],
      rows.map((r) => `<tr><td><b>${esc(r.key)}</b></td><td class="r">${r.students}</td><td class="r num">${money(r.revenue)}</td><td class="r num">${money(r.profit)}</td><td class="r num"><b>${money(r.ltv)}</b></td><td class="r num">${money(r.ltv_profit)}</td><td class="r">${r.months}</td></tr>`), Lv)
      : `${Lv.bar}<div class="card"><div class="list">${rows.map((r) => `<div class="item"><div class="grow"><div class="t">${esc(r.key)}</div><div class="s">${r.students} o'quvchi · ${r.months} oy · tushum ${money(r.revenue)}</div></div>
        <div style="text-align:right"><div class="amt">${money(r.ltv)}</div><div class="tiny">foyda ${money(r.ltv_profit)}</div></div></div>`).join("")}</div></div>`)
      : `<div class="card">${empty("chart", "Hali ma'lumot yo'q", "Tasdiqlangan (va Zelle/so'm uchun — tekshirilgan) to'lovlar kerak")}</div>`;
    return `<section class="card fig row-w"><div class="grow"><div class="fig-k">LTV — bitta o'quvchidan jami tushum</div>
      <div class="fig-v num">${money(L.ltv)}</div>
      ${figs([["Foyda bo'yicha", money(L.ltv_profit)], ["O'quvchilar", L.students], ["Maqsad", esc(target), targetNote]])}</div>
      ${can("settings.policy") ? `<button class="btn soft sm" data-act="ltv-target">${icon("star", 16)} Maqsadni belgilash</button>` : ""}</section>
    <div class="chips">${LTV_DIMS.map(([k, n]) => `<button class="chip" data-act="filter" data-k="ltvdim" data-v="${k}" aria-pressed="${dim === k}">${n}</button>`).join("")}</div>
    ${ltvRows}
    ${A ? adsHtml(A) : ""}`;
  },
};

// Reklama hisoboti: manba bo'yicha xarajat, lid, yangi sotuv, CPL, CAC, ROI (Marketing hisobotidagi hisob) va xarajat kiritish
const AD_PART = { aware: "Tanilish uchun", value: "Qiymat tanilishi uchun", sales: "Sotuv uchun", resale: "Qayta sotuv uchun" };
const AD_HOW = "CPL = xarajat ÷ lid · CAC = xarajat ÷ yangi sotuv · ROI = (tushum − xarajat) ÷ xarajat";
function adsHtml(A, title = true) {
    const autoSrc = new Set(A.spend.filter((x) => x.auto).map((x) => x.source)), T = A.total;
    const Lsp = ltList("spend", A.spend, { filters: [{ k: "src", label: "Manba", get: (x) => x.source }], sorts: [["new", "Oxirgi kiritilgani", (x) => x.id, -1], ["amt", "Summa: kattadan", (x) => x.amount, -1], ["src", "Manba: A–Z", (x) => x.source, 1]] });
    const La = ltList("ads", A.rows, {
      filters: [{ k: "sp", label: "Xarajat", opts: [["1", "Xarajati bor"], ["0", "Xarajatsiz"]], test: (r, v) => (v === "1") === !!r.spend }],
      sorts: [["spend", "Xarajat: kattadan", (r) => r.spend || null, -1], ["leads", "Lidlar soni", (r) => r.leads, -1], ["trials", "Sinov", (r) => r.trials, -1], ["conv", "Konversiya", (r) => r.conv, -1], ["sales", "Yangi sotuv", (r) => r.sales, -1],
        ["revenue", "Tushum", (r) => r.revenue, -1], ["cpl", "Lid narxi: arzondan", (r) => r.cpl, 1], ["cac", "CAC: arzondan", (r) => r.cac, 1], ["roi", "ROI: yuqoridan", (r) => r.roi, -1], ["name", "Manba: A–Z", (r) => srcName(r.source), 1]] });
    const adRows = A.rows.length ? L0(La, S.wide ? table([["Manba", "", "name"], ["Xarajat", "r", "spend"], ["Lid", "r", "leads"], ["CPL", "r", "cpl"], ["Sinov", "r", "trials"], ["Konversiya", "r", "conv"], ["Yangi sotuv", "r", "sales"], ["CAC", "r", "cac"], ["Tushum", "r", "revenue"], ["ROI", "r", "roi"]],
      La.rows.map((r) => `<tr><td><b>${esc(srcName(r.source))}</b></td><td class="r num">${r.spend ? xm(r.spend) : "—"}</td><td class="r num">${r.leads}</td><td class="r num">${xm(r.cpl)}</td><td class="r num">${r.trials}</td><td class="r num">${xpc(r.conv)}</td><td class="r num">${r.sales}</td>
        <td class="r num">${xm(r.cac)}</td><td class="r num">${xm(r.revenue)}</td><td class="r num"><b>${xpc(r.roi)}</b></td></tr>`), La)
      : `<div class="card"><div class="list">${La.rows.map((r) => `<div class="item"><div class="grow"><div class="t">${esc(srcName(r.source))}</div>
        <div class="s">xarajat ${r.spend ? xm(r.spend) : "—"} · lid ${r.leads} · sinov ${r.trials} · yangi sotuv ${r.sales}</div>
        <div class="s">CPL ${xm(r.cpl)} · CAC ${xm(r.cac)}</div></div>
        <div style="text-align:right"><div class="amt">${xm(r.revenue)}</div><div class="tiny">ROI ${xpc(r.roi)}</div></div></div>`).join("")}</div></div>`)
      : `<div class="card">${empty("chart", "Bu oyda reklama ma'lumoti yo'q")}</div>`;
    return `${title ? `<h2 class="sec">Reklama hisoboti<small>${AD_HOW}</small></h2>` : ""}
    ${periodNav()}
    <div class="kpis x-kpis">${kpi("Umumiy byudjet", xm(T.spend))}${kpi("Lidlar", num(T.leads))}${kpi("CPL", xm(T.cpl), "byudjet ÷ lid")}${kpi("Yangi sotuv", num(T.sales), xm(T.revenue))}${kpi("CAC", xm(T.cac), "byudjet ÷ sotuv")}${kpi("ROI", xpc(T.roi), "(tushum − byudjet) ÷ byudjet")}</div>
    ${adRows}
    <div class="card"><b>${icon("plus", 16)} Xarajat qo'shish (${esc(A.period)})</b>
      <div class="row wrap" style="gap:8px;margin-top:8px"><input class="input" id="ad-src" list="ad-src-l" placeholder="Manba" value="${esc(A.sources.find((x) => !autoSrc.has(x)) || "")}" style="max-width:200px"><datalist id="ad-src-l">${[...new Set([...A.sources, ...A.rows.map((r) => r.source).filter((x) => x !== "—")])].map((x) => `<option value="${esc(x)}">`).join("")}</datalist>
        <input class="input" id="ad-usd" inputmode="decimal" placeholder="$ summa" style="max-width:140px"><input class="input" id="ad-note" placeholder="Izoh (ixtiyoriy)" style="max-width:240px">
        <button class="btn primary" data-act="ads-add">${icon("check", 18)} Qo'shish</button></div>
      ${A.spend.length ? `${Lsp.bar ? `<div style="margin-top:10px">${Lsp.bar}</div>` : ""}<div class="list" style="margin-top:8px">${Lsp.rows.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.source)} · ${money(x.amount)} ${x.auto ? pill("brand", "Meta · avtomatik") : autoSrc.has(x.source) ? pill("warn", "takror bo'lishi mumkin") : ""}</div>${x.day || x.part || x.note ? `<div class="s">${esc([x.day && `${x.day.slice(8)}.${x.day.slice(5, 7)}`, AD_PART[x.part], x.note].filter(Boolean).join(" · "))}</div>` : ""}</div>
        ${x.auto ? "" : `<button class="btn plain sm" data-act="ads-del" data-id="${x.id}" aria-label="O'chirish">${icon("trash", 16)}</button>`}</div>`).join("")}</div>` : ""}
      ${autoSrc.size ? `<div class="tiny" style="margin-top:8px">${esc([...autoSrc].join(" va "))} xarajati Meta reklama kabinetidan o'zi olinadi — ularni qo'lda kiritmang (ikki marta sanaladi). Bu yerga faqat boshqa manbalar (Google, YouTube, Telegram...) xarajatini yozing.</div>` : ""}</div>`;
}

// ================================================================== MARKETING: lidlar dinamikasi, manbalar, voronka, menejerlar, qo'ng'iroqlar
const PERIODS = [["month", "Oy"], ["7d", "7 kun"], ["30d", "30 kun"], ["90d", "90 kun"]];
const perMode = (k) => S.filter[k] || "month";
const perSeg = (k) => `<div class="seg" style="min-width:260px">${PERIODS.map(([v, n]) => `<button data-act="per-set" data-k="${k}" data-v="${v}" aria-pressed="${perMode(k) === v}">${n}</button>`).join("")}</div>`;
const MK_DIMS = [["source", "Manba"], ["via", "Kanal"], ["campaign", "Kampaniya"], ["adset", "Reklama to'plami"], ["ad", "Reklama"], ["form", "Forma"]];
const perOf = (k) => (perMode(k) === "month" ? S.period : perMode(k));
const canFeeds = () => can("marketing.feeds");
const num = (n) => (n ?? 0).toLocaleString("en-US");
const share = (a, b) => (b ? Math.round((100 * a) / b) : null);
function fmtMin(m) {
  if (m === null || m === undefined) return "—";
  if (m < 1) return "<1 daq";
  if (m < 60) return `${Math.round(m)} daq`;
  if (m < 1440) { const h = Math.floor(m / 60), r = Math.round(m % 60); return r ? `${h} soat ${r} daq` : `${h} soat`; }
  return `${Math.round(m / 1440)} kun`;
}
const fmtDur = (s) => (s ? `${Math.floor(s / 60)}:${pad(s % 60)}` : "0:00");
function fmtTalk(s) {
  const m = Math.round((s || 0) / 60);
  return m < 60 ? `${m} daq` : `${(m / 60).toFixed(1).replace(/\.0$/, "")} soat`;
}
const dayTitle = (iso) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${LOC.uz.months[m - 1]}, ${LOC.uz.wd[new Date(y, m - 1, d).getDay()].toLowerCase()}`; };
const dayShort = (iso) => { const [, m, d] = iso.split("-"); return `${d}.${m}`; };

// Rang manbaga bog'lanadi, o'rniga emas: siyosatdagi manbalar tartibi bo'yicha doimiy rang, qolganlari — kulrang
function seriesCls(keys, order = []) {
  const out = {}, used = new Set();
  const REST = "Qolgan manbalar";
  keys.forEach((k) => { const i = order.indexOf(k); if (k !== REST && i >= 0 && i < 5) { out[k] = "s" + (i + 1); used.add(i); } });
  keys.forEach((k) => {
    if (k === REST) { out[k] = "sx"; return; }
    if (out[k]) return;
    for (let i = 0; i < 5; i++) if (!used.has(i)) { out[k] = "s" + (i + 1); used.add(i); break; }
  });
  return out;
}

// ---- ustunli grafik: kunlar bo'yicha, kesimlar ustma-ust. Kenglik joyida o'lchanadi (hydrate → drawChart)
S.charts = {};
function chartBox(id, spec) {
  S.charts[id] = spec;
  const legend = spec.keys.length > 1 ? `<div class="key">${spec.keys.map((k) => `<span><i class="${spec.cls[k]}"></i>${esc(spec.names?.[k] || k)}</span>`).join("")}</div>` : "";
  return `${legend}<div class="chart" data-chart="${id}" style="height:${spec.h || 220}px" role="img" aria-label="${esc(spec.label || "")}"></div>`;
}
function niceStep(max, n = 4) {
  const raw = Math.max(1, max) / n, p = 10 ** Math.floor(Math.log10(raw)), m = raw / p;
  return Math.max(1, (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p);
}
function drawChart(el) {
  const sp = S.charts[el.dataset.chart];
  if (!sp || !el.clientWidth) return;
  // fmt — o'q va izoh uchun qiymat ko'rinishi (pul: $1.2k), head — izoh sarlavhasi, xlab — pastdagi yozuv
  const fmt = sp.fmt || ((v) => v), head = sp.head || dayTitle, xlab = sp.xlab || dayShort, tf = sp.tipFmt || fmt;
  const tot = sp.days.map((d) => sp.keys.reduce((a, k) => a + (d.v[k] || 0), 0));
  const max = Math.max(sp.min || 1, ...tot), step = niceStep(max), top = Math.ceil(max / step) * step;
  const W = el.clientWidth, H = sp.h || 220, L = Math.max(30, 12 + 6.4 * String(fmt(top)).length), R = 4, T = 10, B = 22;
  const n = sp.days.length, iw = W - L - R, ih = H - T - B;
  const y = (v) => T + ih - (v / top) * ih;
  const slot = iw / n, bw = Math.max(2, Math.min(26, slot * 0.66));
  let grid = "";
  for (let v = 0; v <= top; v += step) grid += `<line class="${v ? "gl" : "ax"}" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${esc(fmt(v))}</text>`;
  const every = Math.max(1, Math.ceil(n / Math.max(2, Math.floor(iw / 52))));
  let cols = "", xl = "";
  sp.days.forEach((d, i) => {
    const x0 = L + slot * i + (slot - bw) / 2;
    const ks = sp.keys.filter((k) => d.v[k] > 0);
    let acc = 0, segs = "";
    ks.forEach((k, j) => {
      const yb = y(acc) - (j ? 2 : 0); acc += d.v[k];
      const yt = y(acc), h = Math.max(1, yb - yt);
      const r = j === ks.length - 1 ? Math.min(4, bw / 2, h) : 0;
      segs += r
        ? `<path class="seg-r ${sp.cls[k]}" d="M${x0},${yt + h}V${yt + r}Q${x0},${yt} ${x0 + r},${yt}H${x0 + bw - r}Q${x0 + bw},${yt} ${x0 + bw},${yt + r}V${yt + h}Z"/>`
        : `<rect class="seg-r ${sp.cls[k]}" x="${x0}" y="${yt}" width="${bw}" height="${h}"/>`;
    });
    cols += `<g class="bcol" tabindex="0" data-i="${i}" aria-label="${esc(head(d.day))}: ${esc(fmt(tot[i]))}"><rect class="hit" x="${L + slot * i}" y="${T}" width="${slot}" height="${ih}"/>${segs}</g>`;
    if (i % every === 0) xl += `<text x="${L + slot * i + slot / 2}" y="${H - 6}" text-anchor="middle">${esc(xlab(d.day))}</text>`;
  });
  el.innerHTML = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${grid}${xl}${cols}</svg><div class="tip" hidden></div>`;
  const tip = el.querySelector(".tip");
  const show = (g) => {
    const i = +g.dataset.i, d = sp.days[i];
    const rows = sp.keys.filter((k) => d.v[k]).map((k) => `<div class="tr"><i class="${sp.cls[k]}"></i><span>${esc(sp.names?.[k] || k)}</span><b>${esc(tf(d.v[k]))}</b></div>`).join("");
    tip.innerHTML = `<div class="th">${esc(head(d.day))}</div>${rows || `<div class="tr"><span>${esc(sp.zero || "Yo'q")}</span></div>`}
      ${sp.keys.length > 1 && tot[i] ? `<div class="tr" style="border-top:1px solid var(--line);margin-top:4px;padding-top:4px"><span>${esc(sp.totalName || "Jami")}</span><b>${esc(tf(tot[i]))}</b></div>` : ""}
      ${sp.extra ? sp.extra(d) : ""}`;
    tip.hidden = false;
    // ustun ustida; joy yetmasa — ustunning yonida (ustunni yopmasin)
    const cx = L + slot * i + slot / 2, tw = tip.offsetWidth, th = tip.offsetHeight;
    let left = cx - tw / 2, top = y(tot[i]) - th - 10;
    if (top < -T) { top = T; left = cx + bw / 2 + 10 + tw > W ? cx - bw / 2 - 10 - tw : cx + bw / 2 + 10; }
    tip.style.left = Math.max(0, Math.min(W - tw, left)) + "px";
    tip.style.top = top + "px";
  };
  el.querySelectorAll(".bcol").forEach((g) => {
    g.addEventListener("mouseenter", () => show(g));
    g.addEventListener("focus", () => show(g));
    g.addEventListener("mouseleave", () => { tip.hidden = true; });
    g.addEventListener("blur", () => { tip.hidden = true; });
  });
}
let chartTimer = null;
window.addEventListener("resize", () => { clearTimeout(chartTimer); chartTimer = setTimeout(() => document.querySelectorAll("[data-chart]").forEach(drawChart), 120); });

function kpi(k, v, d = "", title = "") {
  return `<div class="kpi" ${title ? `title="${esc(title)}"` : ""}><span class="k">${k}</span><span class="v">${v}</span>${d ? `<span class="d">${d}</span>` : ""}</div>`;
}
function rateCell(a, b) {
  const p = share(a, b);
  return p === null ? "—" : `<span class="rate"><span class="num">${p}%</span><span class="bar"><i style="width:${p}%"></i></span></span>`;
}

// ---- jadvallar ro'yxati (Google Sheets va boshqalar)
function feedState(f) {
  if (!f.enabled) return ["grey", "O'chirilgan"];
  if (f.error) return ["bad", "Xato"];
  if (!f.last_ok_at) return ["gold", "Kutilmoqda"];
  return ["ok", "Ishlayapti"];
}
// Jadval varaqlari: hammasi o'qiladi (Meta formalari, sayt «Landing» formasi …)
function feedTabs(tabs) {
  if (!tabs?.length) return "";
  return `<div class="feed-tabs">${icon("table", 12)} ${tabs.map((t) => `<span class="${t.ok ? "" : "off"}" title="${t.ok ? `${t.rows} qator` : "Ism yoki telefon ustuni yo'q — o'qilmaydi"}">${esc(t.title)} <b class="num">${t.ok ? t.rows : "—"}</b></span>`).join("")}</div>`;
}
function feedsHtml(feeds) {
  const mng = canFeeds();
  const L = ltList("feeds", feeds, { search: (f) => `${f.title} ${f.source}`, ph: "Jadval nomi…",
    filters: [{ k: "st", label: "Holat", get: (f) => feedState(f)[1] }, { k: "src", label: "Manba", get: (f) => f.source }],
    sorts: [["id", "Ulangan tartibda", (f) => f.id, 1], ["new", "Yangi lidlari ko'pi", (f) => f.counts?.new || 0, -1], ["rows", "Qatorlari ko'pi", (f) => f.rows, -1], ["sync", "Oxirgi tekshirilgani", (f) => f.last_sync_at, -1], ["name", "Nomi: A–Z", (f) => f.title, 1]] });
  const list = L.rows.map((f) => {
    const [cls, st] = feedState(f), c = f.counts || {};
    return `<div class="feed"><div class="ic grey" style="width:34px;height:34px;border-radius:8px;display:grid;place-items:center;flex:none;background:var(--surface-2)">${icon("table", 17)}</div>
      <div class="grow"><div class="row" style="gap:8px"><b>${esc(f.title)}</b>${pill(cls, st)}<span class="tiny">${esc(f.source)}</span></div>
        <div class="url">${esc(f.url)}</div>
        ${feedTabs(f.tabs)}
        <div class="tiny" style="margin-top:3px">${f.rows} qator · ${c.new || 0} yangi lid · ${c.duplicate || 0} takror${c.no_phone ? ` · ${c.no_phone} raqamsiz` : ""}${c.history ? ` · ${c.history} eski (ulashdan oldingi)` : ""}
          ${f.last_sync_at ? ` · tekshirildi ${esc(fmtDate(f.last_sync_at, false))} ${fmtTime(f.last_sync_at)}` : ""}</div>
        ${f.error ? `<div class="tiny" style="color:var(--bad);margin-top:3px">${esc(f.error)}</div>` : ""}</div>
      ${mng ? `<div class="btns tight"><button class="btn plain sm" data-act="feed-sync" data-id="${f.id}" title="Hozir tekshirish">${icon("sync", 15)}<span class="hide-sm">Yangilash</span></button>
        <button class="btn plain sm" data-act="feed-edit" data-id="${f.id}" title="Sozlash">${icon("cog", 15)}</button></div>` : ""}</div>`;
  }).join("");
  return `<section class="card"><div class="card-h"><b>Lidlar jadvallari</b>${mng ? `<button class="btn soft sm" data-act="feed-new">${icon("plus", 15)} Jadval ulash</button>` : ""}</div>
    ${feeds.length ? `${L.bar}<div>${list || ltNone(L, "")}</div>` : `<div class="tiny">Targetolog bergan Google Sheets havolasini ulang — yangi anketalar har 5 daqiqada lid bo'lib tushadi, sotuv menejeriga vazifa chiqadi.</div>`}</section>`;
}

// ---- Reklama → Telegram bot: havolalar, anketa savollari, voronka
const adUrl = (l) => l.go_url || l.tg_url;
const copyRow = (v) => `<div class="copy"><code>${esc(v)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(v)}" aria-label="Nusxa">${icon("copy", 15)}</button></div>`;
const BOT_STEPS = [["clicks", "Bosdi"], ["started", "Botga kirdi"], ["contact", "Raqam berdi"], ["done", "Anketa to'ldirdi"]];
function adLinksHtml(A) {
  const mng = canFeeds();
  const L = ltList("adl", A.links, { search: (l) => [l.title, l.campaign, l.adset, l.ad].join(" "), ph: "Havola yoki kampaniya nomi…",
    filters: [{ k: "st", label: "Holat", opts: [["1", "Faol"], ["0", "O'chirilgan"]], test: (l, v) => (v === "1") === !!l.active }, { k: "src", label: "Manba", get: (l) => l.source }],
    sorts: [["new", "Yangi yaratilgani", (l) => l.id, -1], ["contact", "Raqam berganlar", (l) => l.contact, -1], ["clicks", "Bosishlar", (l) => l.clicks, -1], ["started", "Botga kirganlar", (l) => l.started, -1], ["name", "Nomi: A–Z", (l) => l.title, 1]] });
  const list = L.rows.map((l) => `<div class="feed"><div class="ic" style="width:34px;height:34px;border-radius:8px;display:grid;place-items:center;flex:none;background:var(--brand-soft);color:var(--brand)">${icon("send", 17)}</div>
      <div class="grow"><div class="row" style="gap:8px"><b>${esc(l.title)}</b>${pill(l.active ? "ok" : "grey", l.active ? "Faol" : "O'chirilgan")}<span class="tiny">${esc(l.source)}</span></div>
        ${l.campaign || l.ad ? `<div class="tiny">${esc([l.campaign, l.adset, l.ad].filter(Boolean).join(" · "))}</div>` : ""}
        <div style="margin-top:6px">${copyRow(adUrl(l))}</div>
        <div class="tiny" style="margin-top:5px">${A.days} kun: ${BOT_STEPS.map(([k, n]) => `${n.toLowerCase()} <b>${num(l[k])}</b>`).join(" → ")}${l.dup ? ` · ${l.dup} takror` : ""}</div></div>
      ${mng ? `<div class="btns tight"><button class="btn plain sm" data-act="adl-edit" data-id="${l.id}" title="Sozlash">${icon("cog", 15)}</button></div>` : ""}</div>`).join("");
  return `<section class="card"><div class="card-h"><b>Reklama → Telegram bot</b>${mng ? `<button class="btn soft sm" data-act="adl-new">${icon("plus", 15)} Reklama havolasi</button>` : ""}</div>
    ${A.links.length ? `${L.bar}<div>${list || ltNone(L, "")}</div>` : `<div class="tiny">Instagram reklamasidagi tugma shu havolaga ulanadi: odam bosadi → darhol botga o'tadi → «Raqamni yuborish» → anketani botning o'zida to'ldiradi → lid bo'ladi, sotuv menejeriga vazifa chiqadi. Marketing sahifasida qaysi reklamadan kelgani ko'rinadi.</div>`}</section>`;
}
const BF_TYPES = { choice: "Tugmalar (variantlar)", text: "Matn bilan javob", course: "Kurs (ro'yxatdan)" };
function botFormHtml(A) {
  const mng = canFeeds();
  const q = A.form;
  const opts = (x) => (x.type === "course" ? A.courses : x.options || []);
  return `<section class="card"><div class="card-h"><b>Botdagi anketa</b>${mng ? `<button class="btn soft sm" data-act="bf-edit">${icon("pen", 15)} Savollarni o'zgartirish</button>` : ""}</div>
    <ol class="bf-list">
      <li><b>Telefon raqami</b><div class="tiny">«📱 Raqamni yuborish» tugmasi — bir bosish. Ism, username va til Telegram'dan o'zi olinadi.</div></li>
      ${q.map((x) => `<li><b>${esc(x.text)}</b><div class="tiny">${esc(BF_TYPES[x.type] || x.type)}${x.field ? ` · lid kartasida: ${esc(A.fields[x.field] || x.field)}` : ""}</div>
        ${x.type !== "text" && opts(x).length ? `<div class="bf-opts">${opts(x).map((o) => `<span>${esc(o)}</span>`).join("")}</div>` : ""}</li>`).join("")}
    </ol>
    ${q.length ? "" : `<div class="tiny">Savol yo'q — raqam berishi bilan lid bo'ladi.</div>`}</section>`;
}
function botFunnelHtml(B) {
  const T = B.total, base = T.clicks || T.started || 0;
  const steps = `<div class="funnel">${BOT_STEPS.map(([k, n]) => `<div class="fstep"><span class="lbl">${n}</span><span class="trk"><i style="width:${base ? (100 * T[k]) / base : 0}%"></i></span>
      <span class="val num">${num(T[k])}<small>${base && k !== "clicks" ? share(T[k], base) + "%" : ""}</small></span></div>`).join("")}</div>`;
  const L = ltList("mk-bot", B.links.filter((r) => r.clicks || r.started || r.contact), { sorts: [["leads", "Yangi lidlar", (r) => r.leads, -1], ...BOT_STEPS.map(([k, n]) => [k, n, (r) => r[k], -1]), ["dup", "Takror", (r) => r.dup, -1], ["src", "Manba: A–Z", (r) => r.source, 1], ["name", "Nomi: A–Z", (r) => r.title, 1]] });
  const links = L.rows;
  const tbl = links.length > 1 || (links.length === 1 && links[0].id === null) ? (S.wide
    ? `<div class="table-wrap" style="margin-top:14px"><table class="tbl">${thead([["Havola", "", "name"], ["Manba", "", "src"], ...BOT_STEPS.map(([k, n]) => [n, "r", k]), ["Yangi lid", "r", "leads"], ["Takror", "r", "dup"]], L)}<tbody>
      ${links.map((r) => `<tr><td><b>${esc(r.title)}</b></td><td>${esc(r.source || "—")}</td>${BOT_STEPS.map(([k]) => `<td class="r num">${num(r[k])}</td>`).join("")}<td class="r num"><b>${num(r.leads)}</b></td><td class="r num">${r.dup || "—"}</td></tr>`).join("")}</tbody></table></div>`
    : `<div style="margin-top:10px">${L.bar}</div><div class="list">${links.map((r) => `<div class="item"><div class="grow"><div class="t">${esc(r.title)}</div><div class="s">${esc(r.source || "")} · bosdi ${r.clicks} · botga kirdi ${r.started} · anketa ${r.done}${r.dup ? ` · takror ${r.dup}` : ""}</div></div>
      <div style="text-align:right"><div class="amt num">${r.leads}</div><div class="tiny">yangi lid</div></div></div>`).join("")}</div>`) : "";
  const hint = base ? `<dl class="kv" style="margin:14px 0 0;padding-top:12px;border-top:1px solid var(--line)">
      <dt>Yangi lid</dt><dd class="num"><b>${num(T.leads)}</b>${T.dup ? ` <span class="tiny">· ${T.dup} takror (bazada bor edi)</span>` : ""}</dd>
      <dt>Bosgandan raqam berganga</dt><dd class="num">${pct(share(T.contact, T.clicks))}</dd>
      <dt>Raqam berib, anketani tugatgan</dt><dd class="num">${pct(share(T.done, T.contact))}</dd></dl>`
    : `<div class="tiny" style="margin-top:10px">Bu davrda reklama havolasi bosilmagan.${canFeeds() ? ` Havola yaratish: <a href="#" data-act="tab" data-tab="feeds">Lid manbalari</a>.` : ""}</div>`;
  return `<section class="card"><div class="card-h"><b>Reklama → Telegram bot</b><span class="tiny">anketani botda to'ldirganlar · forma «Telegram bot»</span></div>${steps}${hint}${tbl}</section>`;
}

function mkFilters(d) {
  const O = d.opts || { campaigns: [], vias: [], managers: [] }, f = S.filter;
  const pick = (k, label, items) => (items.length > 1 || f[k] ? ltSelect(`data-change="mk-f" data-k="${k}"`, label, items, f[k]) : "");
  const keep = (items, cur) => (cur && !items.some(([v]) => String(v) === cur) ? [...items, [cur, cur]] : items);
  return pick("mksrc", "Manba", keep(d.sources.map((x) => [x, x === "—" ? "Ko'rsatilmagan" : x]), f.mksrc)) + pick("mkcamp", "Kampaniya", keep(O.campaigns.map((x) => [x, x]), f.mkcamp))
    + pick("mkvia", "Kanal", keep(O.vias.map((x) => [x, x]), f.mkvia)) + pick("mkmgr", "Menejer", keep(O.managers.map((x) => [x.id, x.name]), f.mkmgr));
}
SCREENS.marketing = {
  load: () => { const f = S.filter; return api("marketing?" + new URLSearchParams({ period: perOf("mkp"), source: f.mksrc || "", campaign: f.mkcamp || "", via: f.mkvia || "", manager: f.mkmgr || "" })); },
  view(d) {
    const T = d.total, u = T.leads;
    const keys = d.series_keys.length ? d.series_keys : [d.source || "Lid"];
    const cls = seriesCls(keys, d.source_order);
    const chart = chartBox("mk-leads", { keys, cls, names: { "—": "Manba ko'rsatilmagan" }, h: S.wide ? 240 : 200, label: "Kunlik lidlar", zero: "Lid yo'q", totalName: "Jami lid",
      days: d.series.map((x) => ({ day: x.day, v: d.series_keys.length ? x.by : { [keys[0]]: x.total }, paid: x.paid })),
      extra: (x) => (x.paid ? `<div class="tr"><span>Shulardan to'lagan</span><b>${x.paid}</b></div>` : "") });
    const dim = S.filter.mkdim || "source";
    const nm0 = (k) => (k === "—" ? null : k), rate = (a, b) => (b ? a / b : null);
    const Lb = ltList("mk-by", d.by[dim] || [], { search: (r) => r.key, ph: "Nomi bo'yicha qidirish…",
      sorts: [["leads", "Lidlar soni", (r) => r.leads, -1], ["dup", "Takrorlar", (r) => r.dup, -1], ["cont", "Bog'lanildi, %", (r) => rate(r.contacted, r.leads), -1], ["trial", "Sinov", (r) => r.trial, -1], ["paid", "To'lov", (r) => r.paid, -1], ["conv", "Konversiya", (r) => r.conv, -1], ["name", "Nomi: A–Z", (r) => nm0(r.key), 1]] });
    const rows = Lb.rows;
    const Lg = ltList("mk-mgr", d.managers, { sorts: [["leads", "Lidlar soni", (m) => m.leads, -1], ["cont", "Bog'lanildi, %", (m) => rate(m.contacted, m.leads), -1], ["fast", "Tez javob, %", (m) => rate(m.fast, m.leads), -1], ["med", "Javob vaqti: tezdan", (m) => m.median_min, 1], ["trial", "Sinov", (m) => m.trial, -1], ["paid", "To'lov", (m) => m.paid, -1], ["conv", "Konversiya", (m) => m.conv, -1], ["name", "Ism: A–Z", (m) => m.name, 1]] });
    const dimName = MK_DIMS.find((x) => x[0] === dim)[1];
    const nm = (k) => (k === "—" ? (dim === "source" ? "Manba ko'rsatilmagan" : "Ko'rsatilmagan") : k);
    const brk = rows.length ? (S.wide ? `<div class="table-wrap"><table class="tbl">${thead([[dimName, "", "name"], ["Lid", "r", "leads"], ["Takror", "r", "dup"], ["Bog'lanildi", "", "cont"], ["Sinov", "r", "trial"], ["To'lov", "r", "paid"], ["Konversiya", "r", "conv"]], Lb)}<tbody>
        ${rows.map((r) => `<tr><td><b>${esc(nm(r.key))}</b></td><td class="r num">${r.leads}</td><td class="r num">${r.dup || "—"}</td><td>${rateCell(r.contacted, r.leads)}</td><td class="r num">${r.trial}</td><td class="r num">${r.paid}</td><td class="r num"><b>${pct(r.conv)}</b></td></tr>`).join("")}</tbody></table></div>`
      : `<div class="list">${rows.map((r) => `<div class="item"><div class="grow"><div class="t">${esc(nm(r.key))}</div><div class="s">bog'lanildi ${pct(share(r.contacted, r.leads))} · sinov ${r.trial} · to'lov ${r.paid}${r.dup ? ` · takror ${r.dup}` : ""}</div></div>
        <div style="text-align:right"><div class="amt num">${r.leads}</div><div class="tiny">konv. ${pct(r.conv)}</div></div></div>`).join("")}</div>`)
      : Lb.active ? ltNone(Lb, "") : `<div class="tiny" style="padding:12px 0">${dim === "source" || dim === "via" ? "Bu davrda lid yo'q" : `Jadvalda «${esc(dimName)}» ustuni yo'q yoki bo'sh`}</div>`;
    const cs = Object.fromEntries((d.calls?.by_staff || []).map((x) => [x.name, x]));
    const callCell = (m) => (cs[m.name] ? `${cs[m.name].calls} <span class="tiny">· ${fmtTalk(cs[m.name].talk_s)}</span>` : "—");
    const mgr = d.managers.length ? (S.wide ? `<div class="table-wrap"><table class="tbl">${thead([["Menejer", "", "name"], ["Lid", "r", "leads"], ["Bog'lanildi", "", "cont"], [`${d.sla_min} daq ichida`, "", "fast"], ["Median javob", "r", "med"], ...(d.calls ? [["Qo'ng'iroq", "r"]] : []), ["Sinov", "r", "trial"], ["To'lov", "r", "paid"], ["Konversiya", "r", "conv"]], Lg)}<tbody>
        ${Lg.rows.map((m) => `<tr><td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(m.name))}</div><b>${esc(m.name)}</b></div></td><td class="r num">${m.leads}</td><td>${rateCell(m.contacted, m.leads)}</td><td>${rateCell(m.fast, m.leads)}</td>
          <td class="r num">${fmtMin(m.median_min)}</td>${d.calls ? `<td class="r num">${callCell(m)}</td>` : ""}<td class="r num">${m.trial}</td><td class="r num">${m.paid}</td><td class="r num"><b>${pct(m.conv)}</b></td></tr>`).join("")}</tbody></table></div>`
      : `${Lg.bar}<div class="list">${Lg.rows.map((m) => `<div class="item"><div class="avatar xs">${esc(initials(m.name))}</div><div class="grow"><div class="t">${esc(m.name)}</div>
        <div class="s">bog'lanildi ${pct(share(m.contacted, m.leads))} · ${d.sla_min} daq ichida ${pct(share(m.fast, m.leads))} · median ${fmtMin(m.median_min)}</div>
        ${cs[m.name] ? `<div class="s">${cs[m.name].calls} qo'ng'iroq · ${fmtTalk(cs[m.name].talk_s)}</div>` : ""}</div>
        <div style="text-align:right"><div class="amt num">${m.leads}</div><div class="tiny">to'lov ${m.paid} · ${pct(m.conv)}</div></div></div>`).join("")}</div>`)
      : `<div class="tiny">Bu davrda lid yo'q</div>`;
    const C = d.calls;
    let calls;
    if (C) {
      const ck = ["out", "in", "missed"], cn = { out: "Chiquvchi", in: "Kiruvchi", missed: "Javobsiz" };
      const cc = { out: "s1", in: "s3", missed: "s2" };
      const cchart = chartBox("mk-calls", { keys: ck, cls: cc, names: cn, h: 150, label: "Kunlik qo'ng'iroqlar", zero: "Qo'ng'iroq yo'q",
        days: d.series.map((x) => ({ day: x.day, v: C.days[x.day] || {} })) });
      calls = `<section class="card"><div class="card-h"><b>Qo'ng'iroqlar</b></div>
        <div class="kpis" style="grid-template-columns:repeat(2,minmax(0,1fr))">${kpi("Jami", num(C.total))}${kpi("Chiquvchi", num(C.out))}${kpi("Javobsiz", `<span style="color:${C.missed ? "var(--bad)" : "inherit"}">${num(C.missed)}</span>`)}${kpi("Gaplashilgan vaqt", fmtTalk(C.talk_s))}</div>
        ${cchart}</section>`;
    } else {
      calls = `<section class="card"><div class="card-h"><b>Qo'ng'iroqlar</b>${pill("grey", "ulanmagan")}</div>
        <div class="tiny">IP telefoniya (RingCentral) ulangach, har bir qo'ng'iroq lid kartasiga o'zi yoziladi: kim, qachon, qancha gaplashdi, yozuv va qisqa xulosa. Javobsiz qo'ng'iroqqa menejerga vazifa chiqadi.</div>
        ${can("calls.settings") ? `<div class="btns"><button class="btn soft sm" data-act="tab" data-tab="settings">${icon("cog", 15)} Sozlamalarda ulash</button></div>` : ""}</section>`;
    }
    const skipped = [T.dup ? `${num(T.dup)} ta takroriy anketa` : "", T.bad ? `${num(T.bad)} ta raqamsiz` : ""].filter(Boolean).join(", ");
    return `<div class="filters">
        ${perSeg("mkp")}
        ${ltMore("mk", ["mksrc", "mkcamp", "mkvia", "mkmgr"].filter((k) => S.filter[k]).length, mkFilters(d))}${d.source || d.narrowed ? `<button class="lnk tiny" data-act="mk-clear">tozalash</button>` : ""}
        </div>
      ${xBarTop(d)}
      ${xMarketing(d)}
      ${xsec("Lidlar bilan ishlash", `${esc(xWhen(d))}${d.month.monthly ? ": shu oyda" : ""} kelgan lidlar · bir odam bitta lid${skipped ? ` · lid deb sanalmadi: ${skipped}` : ""}`)}
      ${xTiles([kpi("Bog'lanildi", pct(share(T.contacted, u)), `${num(T.contacted)} / ${num(u)} lid`), kpi("Sinov darsi", num(T.trial), `${pct(share(T.trial, u))} liddan`),
        kpi("To'lov qildi", num(T.paid), `konversiya ${pct(share(T.paid, u))}`), kpi("Birinchi javob", fmtMin(d.median_response_min), `median · me'yor ${d.sla_min} daq`, "Lid kelganidan menejer birinchi bog'langangacha")])}
      <section class="card"><div class="card-h"><b>Kunlik lidlar</b><span class="tiny">manbalar bo'yicha</span></div>${chart}</section>
      <div class="cols"><div class="col"><section class="card"><div class="card-h"><b>Sotuv voronkasi</b><span class="tiny">foiz lid sonidan</span></div>${u ? xFunnel(d.marketing.sales_funnel) : `<div class="tiny">Lid yo'q</div>`}</section></div>
        <div class="col">${calls}</div></div>
      ${d.bot && (d.bot.total.clicks || d.bot.total.contact || canFeeds()) ? botFunnelHtml(d.bot) : ""}
      <section class="card"><div class="tabs" role="tablist">${MK_DIMS.map(([k, n]) => `<button data-act="filter" data-k="mkdim" data-v="${k}" aria-pressed="${dim === k}">${n}</button>`).join("")}</div>${Lb.bar ? `<div style="margin:12px 0 4px">${Lb.bar}</div>` : ""}${brk}</section>
      <section class="card"><div class="card-h"><b>Sotuv menejerlari</b><span class="tiny">javob tezligi va natija</span></div>${mgr}</section>
      ${canFeeds() ? "" : feedsHtml(d.feeds)}`;
  },
};

SCREENS.ads = {
  load: () => api("analytics/ads?period=" + S.period),
  view(A) {
    return `<div class="tiny" style="margin-bottom:2px">Instagram/Facebook xarajati Meta reklama kabinetidan o'zi tushadi; boshqa manbalarni oy bo'yicha qo'lda kiriting — CPL, CAC va ROI o'zi hisoblanadi.
      ${AD_HOW}. ${canTab("adcab") ? ` Batafsil: <a href="#" data-act="tab" data-tab="adcab">Reklama kabineti</a>.` : ""}</div>${adsHtml(A, false)}`;
  },
};
// ================================================================== REKLAMA KABINETI (Meta Ads Manager)
// Xarajat qo'lda kiritilmaydi: balans, kampaniyalar va kunlik natija Meta'dan har soatda o'zi olinadi.
const cmoney = (c, cur) => (c === null || c === undefined ? "—" : !cur || cur === "USD" ? money(c).replace(/\.00$/, "")
  : (c < 0 ? "-" : "") + (Math.abs(c) / 100).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " " + cur);
const cshort = (c, cur) => (!cur || cur === "USD" ? moneyShort(c) : moneyShort(c).replace("$", "") + " " + cur);
function agoTxt(iso) {
  if (!iso) return "hali olinmagan";
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (m < 1) return "hozirgina";
  if (m < 60) return `${m} daqiqa oldin`;
  if (m < 1440) return `${Math.round(m / 60)} soat oldin`;
  return `${Math.round(m / 1440)} kun oldin`;
}
const pctDelta = (a, b) => (b ? (100 * (a - b)) / b : null);
const ADC_PLAT = { instagram: "s1", facebook: "s2", other: "s3" };
const ADC_PLAT_N = { instagram: "Instagram", facebook: "Facebook", other: "Boshqa joylar" };

function adcSetup(d) {
  const ok = (b) => (b ? pill("ok", "bor") : pill("grey", "yo'q"));
  return `<section class="card dcard"><div class="dcard-h"><div class="grow"><b>Meta reklama kabinetini ulash</b>
      <div class="tiny">Ulangach balans, xarajat, kampaniyalar va lidlar shu yerda har soatda o'zi yangilanadi — qo'lda hech narsa kiritilmaydi.</div></div></div>
    <dl class="kv"><dt>Token (META_ADS_TOKEN)</dt><dd>${ok(d.token)}</dd><dt>Reklama hisobi (META_AD_ACCOUNT_IDS)</dt><dd>${d.account_ids.length ? esc(d.account_ids.join(", ")) : pill("grey", "yo'q")}</dd></dl>
    <ol class="tiny" style="margin:12px 0 0;padding-left:18px;line-height:1.75">
      <li><b>business.facebook.com</b> → Business Settings → Users → <b>System users</b> → «Add» (rol: Employee).</li>
      <li>Shu foydalanuvchiga <b>Assign assets</b> → Ad accounts → reklama hisobini tanlang → «View performance» (balans uchun «Manage» ham).</li>
      <li>«Generate new token» → ilovani tanlang → ruxsat: <b>ads_read</b> → tokenni nusxa oling.</li>
      <li>Serverdagi <b>.env</b> fayliga yozing: <code>META_ADS_TOKEN=...</code> va <code>META_AD_ACCOUNT_IDS=act_...</code> (Ads Manager havolasidagi <code>act=</code> raqami). Botni qayta ishga tushiring.</li>
      <li>Tokenni chatga yoki boshqa joyga yubormang — faqat serverdagi .env da turadi.</li></ol></section>`;
}

function adcBalance(d) {
  const B = d.balance, cur = d.currency, acc = d.accounts;
  const bad = acc.find((a) => a.tone === "bad");
  let label, big, note;
  if (B.kind === "prepaid") { label = "Hisobdagi qoldiq"; big = B.available; note = "oldindan to'langan balans"; }
  else if (B.kind === "cap") { label = "Limitgacha qoldi"; big = B.cap_left; note = "hisob xarajat limiti bo'yicha"; }
  else { label = "To'lanadigan summa"; big = B.due; note = "karta orqali yechiladi — hisobda oldindan pul turmaydi"; }
  const days = B.days_left;
  const low = B.kind !== "postpaid" && days !== null && days !== undefined && days < 3;
  return `<section class="card fig${low ? " low" : ""}">
      <div class="fig-k">${esc(label)}${acc.length === 1 && acc[0].name ? ` · ${esc(acc[0].name)}` : ""}</div>
      <div class="fig-v num">${esc(cmoney(big, cur))}</div><div class="tiny">${esc(note)}</div>
      ${figs([days === null || days === undefined ? null : ["Yetadi", days < 1 ? "1 kundan kam" : `${Math.floor(days)} kun`, "taxminan"],
        B.avg7 ? ["Kuniga o'rtacha", esc(cmoney(B.avg7, cur)), "7 kun"] : null, B.daily_budget ? ["Kunlik byudjet", esc(cmoney(B.daily_budget, cur)), "faol kampaniyalar"] : null,
        B.lifetime_spent !== null ? ["Umumiy sarflangan", esc(cmoney(B.lifetime_spent, cur))] : null, B.kind === "prepaid" && B.due ? ["To'lanmagan", esc(cmoney(B.due, cur))] : null,
        bad ? ["Hisob holati", `<span class="c-bad">${esc(bad.status_label)}</span>`] : null])}
      ${low ? `<div class="note bad">${icon("alert", 16)}<span><b>Balans tugayapti</b> — reklama to'xtab qolmasligi uchun hisobni to'ldiring.</span></div>` : ""}</section>`;
}

function adcTree(d) {
  const cur = d.currency;
  if (!d.campaigns.length) return empty("chart", "Bu davrda reklamaga pul sarflanmagan");
  const names = (x) => [x.name, ...(x.adsets || []).flatMap((a) => [a.name, ...a.ads.map((y) => y.name)])].join(" ");
  const L = ltList("adc", d.campaigns, { search: names, ph: "Kampaniya, to'plam yoki reklama nomi…",
    filters: [{ k: "st", label: "Holat", get: (x) => x.status_label }, { k: "obj", label: "Maqsad", get: (x) => x.objective },
      { k: "res", label: "Natija", opts: [["lead", "Lid bergan"], ["none", "Lid bermagan"], ["paid", "To'lov bo'lgan"]], test: (x, v) => (v === "paid" ? x.our_paid > 0 : (v === "lead") === (x.leads + x.our_leads > 0)) }],
    sorts: [["spend", "Xarajat: kattadan", (x) => x.spend, -1], ["impr", "Ko'rishlar", (x) => x.impressions, -1], ["clk", "Havola bosildi", (x) => x.link_clicks, -1], ["cpc", "CPC: arzondan", (x) => x.cpc, 1], ["leads", "Meta lidlari", (x) => x.leads, -1], ["cpl", "CPL (Meta): arzondan", (x) => x.cpl, 1],
      ["our", "Bizga kelgan lidlar", (x) => x.our_leads, -1], ["ocpl", "Haqiqiy CPL: arzondan", (x) => x.our_cpl, 1], ["paid", "To'lov qildi", (x) => x.our_paid, -1], ["name", "Nomi: A–Z", (x) => x.name, 1]] });
  const C = L.rows.map((c) => ({ ...c, adsets: L.sort(c.adsets).map((a) => ({ ...a, ads: L.sort(a.ads) })) }));
  if (!C.length) return `${L.bar}${ltNone(L, "")}`;
  const st = (x) => (x.status_label ? pill(x.tone || "grey", x.status_label) : "");
  const bud = (x) => (x.daily ? `${cmoney(x.daily, cur)}/kun` : x.lifetime ? `${cmoney(x.lifetime, cur)} jami` : "");
  const cells = (x) => `<td class="r num"><b>${esc(cmoney(x.spend, cur))}</b><div class="adc-share"><i style="width:${x.share || 0}%"></i></div></td>
    <td class="r num">${num(x.impressions)}</td><td class="r num">${num(x.link_clicks)}<div class="tiny">CTR ${x.ctr ?? "—"}%</div></td>
    <td class="r num">${x.cpc ? esc(cmoney(x.cpc, cur)) : "—"}</td>
    <td class="r num">${num(x.leads)}${x.messages ? `<div class="tiny">+${num(x.messages)} yozishma</div>` : ""}</td><td class="r num">${x.cpl ? esc(cmoney(x.cpl, cur)) : "—"}</td>
    <td class="r num">${num(x.our_leads)}</td><td class="r num">${x.our_cpl ? esc(cmoney(x.our_cpl, cur)) : "—"}</td>
    <td class="r num">${num(x.our_paid)}${x.cac ? `<div class="tiny">CAC ${esc(cmoney(x.cac, cur))}</div>` : ""}</td>`;
  if (S.wide) {
    const rows = C.map((c) => {
      const sets = c.adsets.map((a) => {
        const ads = a.ads.map((ad) => `<tr class="adc-l3" data-parent="${esc(a.id)}" data-root="${esc(c.id)}" hidden><td><div class="adc-name">${esc(ad.name)}</div>
            <div class="tiny">${Object.entries(ad.platforms || {}).map(([k, v]) => `${esc(k)} ${esc(cmoney(v, cur))}`).join(" · ")}</div></td>${cells(ad)}</tr>`).join("");
        return `<tr class="adc-l2" data-parent="${esc(c.id)}" data-root="${esc(c.id)}" hidden><td><button class="adc-tog" data-act="adc-tog" data-id="${esc(a.id)}" aria-expanded="false">${icon("chevR", 14)}<span class="adc-name">${esc(a.name)}</span></button>
            <div class="tiny">${st(a)} ${esc(bud(a))} · ${a.ads.length} reklama</div></td>${cells(a)}</tr>${ads}`;
      }).join("");
      return `<tr class="adc-l1"><td><button class="adc-tog" data-act="adc-tog" data-id="${esc(c.id)}" data-top="1" aria-expanded="false">${icon("chevR", 14)}<b class="adc-name">${esc(c.name)}</b></button>
          <div class="tiny">${st(c)} ${c.objective ? esc(c.objective) + " · " : ""}${esc(bud(c))}${bud(c) ? " · " : ""}${c.adsets.length} to'plam</div></td>${cells(c)}</tr>${sets}`;
    }).join("");
    const T = d.total;
    const all = d.campaigns;
    return `<div style="margin-bottom:10px">${L.bar}</div><div class="table-wrap"><table class="tbl adc-tbl">${thead([["Kampaniya → to'plam → reklama", "", "name"], ["Xarajat", "r", "spend"], ["Ko'rish", "r", "impr"], ["Havola bosildi", "r", "clk"], ["CPC", "r", "cpc"],
        ["Meta lid", "r", "leads"], ["CPL (Meta)", "r", "cpl"], ["Bizga kelgan", "r", "our"], ["Haqiqiy CPL", "r", "ocpl"], ["To'lov qildi", "r", "paid"]], L)}
      <tbody>${rows}</tbody><tfoot><tr><td>${L.active ? "Jami (barcha kampaniyalar)" : "Jami"}</td><td class="r num">${esc(cmoney(T.spend, cur))}</td><td class="r num">${num(T.impressions)}</td><td class="r num">${num(T.link_clicks)}</td>
        <td class="r num">${T.cpc ? esc(cmoney(T.cpc, cur)) : "—"}</td><td class="r num">${num(T.leads)}</td><td class="r num">${T.cpl ? esc(cmoney(T.cpl, cur)) : "—"}</td>
        <td class="r num">${num(all.reduce((a, c) => a + c.our_leads, 0))}</td><td></td><td class="r num">${num(all.reduce((a, c) => a + c.our_paid, 0))}</td></tr></tfoot></table></div>`;
  }
  const line = (x) => `<div class="s">${esc(cmoney(x.spend, cur))}${x.share !== null ? ` · ${x.share}%` : ""} · Meta lid ${num(x.leads)}${x.cpl ? ` (${esc(cmoney(x.cpl, cur))})` : ""} · bizga ${num(x.our_leads)} · to'lov ${num(x.our_paid)}</div>`;
  return `<div style="margin-bottom:10px">${L.bar}</div><div class="adc-mob">${C.map((c) => `<details class="adc-d"><summary><div class="grow"><div class="t">${esc(c.name)}</div><div class="tiny">${st(c)} ${esc(bud(c))}</div>${line(c)}</div>
      <div class="amt num">${esc(cshort(c.spend, cur))}</div></summary>
      ${c.adsets.map((a) => `<div class="adc-sub"><div class="t">${esc(a.name)} ${st(a)}</div>${line(a)}
        ${a.ads.map((ad) => `<div class="adc-ad"><span class="grow">${esc(ad.name)}</span><span class="num">${esc(cmoney(ad.spend, cur))} · ${num(ad.leads)} lid</span></div>`).join("")}</div>`).join("")}</details>`).join("")}</div>`;
}

SCREENS.adcab = {
  load: () => api(`marketing/ads-cabinet?period=${encodeURIComponent(perOf("mkp"))}`),
  view(d) {
    const mode = perMode("mkp");
    const filters = `<div class="filters">
        ${perSeg("mkp")}
        <span class="grow"></span>
        ${d.configured ? `<span class="tiny">${icon("clock", 13)} Meta'dan yangilandi: ${esc(agoTxt(d.synced_at))}</span>
          <button class="btn soft sm" data-act="adc-sync">${icon("refresh", 15)} Yangilash</button>` : ""}</div>
      ${mode === "month" ? periodNav() : ""}`;
    if (!d.configured) return filters + adcSetup(d);
    const errs = d.accounts.filter((a) => a.error);
    const errBox = errs.length ? `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow">${errs.map((a) => `<b>${esc(a.name || a.id)}</b>: ${esc(a.error)}`).join("<br>")}
        <div class="tiny">${d.synced_at ? "Pastdagi raqamlar oxirgi muvaffaqiyatli yangilanishdan. " : ""}Sababini va nima qilish kerakligini ko'rish uchun — «Sababini tekshirish».</div>
        <div style="margin-top:8px"><button class="btn soft sm" data-act="adc-check">${icon("search", 15)} Sababini tekshirish</button></div></div></div>` : "";
    if (!d.synced_at) return filters + errBox + `<section class="card">${empty("refresh", "Meta'dan ma'lumot hali olinmagan — «Yangilash» ni bosing")}</section>`;
    const cur = d.currency, T = d.total, P = d.prev;
    const sp = d.daily.map((x) => d.daily_keys.reduce((a, k) => a + (x.v[k] || 0), 0));
    const k = (o) => dashKpi(o);
    const kpis = `<div class="dk-row">
      ${k({ label: "Sarflandi", value: cmoney(T.spend, cur), fmt: "text", delta: pctDelta(T.spend, P.spend), good: "none", hint: d.label, spark: sp })}
      ${k({ label: "Meta lidlari", value: T.leads, delta: pctDelta(T.leads, P.leads), good: "up", hint: T.messages ? `+${num(T.messages)} yozishma` : "forma va sayt orqali", spark: d.daily.map((x) => x.leads) })}
      ${k({ label: "Lid narxi (Meta)", value: T.cpl ? cmoney(T.cpl, cur) : null, fmt: "text", delta: T.cpl && P.cpl ? pctDelta(T.cpl, P.cpl) : null, good: "down", hint: "xarajat ÷ Meta lidi" })}
      ${k({ label: "Bizga kelgan lidlar", value: T.our_leads, hint: d.crm_sources.length ? d.crm_sources.join(", ") + " · CRM va bot" : "Instagram/Facebook · CRM va bot" })}
      ${k({ label: "Haqiqiy lid narxi", value: T.our_cpl ? cmoney(T.our_cpl, cur) : null, fmt: "text", hint: "xarajat ÷ bizga kelgan lid" })}
      ${k({ label: "To'lov qildi", value: T.our_paid, hint: T.cac ? `bitta o'quvchi narxi (CAC) ${cmoney(T.cac, cur)}` : "shu lidlardan" })}</div>`;
    const chart = boardCard("Kunlik xarajat", `${esc(d.label)} · jami <b class="num">${esc(cmoney(T.spend, cur))}</b>`,
      chartBox("adc-spend", { keys: d.daily_keys, cls: ADC_PLAT, names: ADC_PLAT_N, h: S.wide ? 240 : 190, fmt: (v) => cshort(v, cur), tipFmt: (v) => cmoney(v, cur), label: "Kunlik reklama xarajati", zero: "Xarajat yo'q", totalName: "Jami xarajat",
        days: d.daily, extra: (x) => (x.leads ? `<div class="tr"><span>Meta lidlari</span><b>${x.leads}</b></div>` : "") }));
    const pt = d.platforms.reduce((a, x) => a + x.spend, 0);
    const plats = boardCard("Qayerda ko'rsatildi", "Instagram yoki Facebook — pul qayerga ketdi", d.platforms.length
      ? `<div class="stack tall">${d.platforms.filter((x) => x.spend).map((x) => `<i class="${ADC_PLAT[x.key]}" style="flex:${x.spend}" title="${esc(x.name)}"></i>`).join("")}</div>
        <div class="list" style="margin-top:8px">${d.platforms.map((x) => `<div class="item"><span class="dot-s ${ADC_PLAT[x.key]}"></span><div class="grow"><div class="t">${esc(x.name)}</div>
          <div class="s">${x.detail ? esc(x.detail) + " · " : ""}${num(x.leads)} lid${x.cpl ? ` · lid ${esc(cmoney(x.cpl, cur))}` : ""} · CTR ${x.ctr ?? "—"}%</div></div>
          <div style="text-align:right"><div class="amt num">${esc(cmoney(x.spend, cur))}</div><div class="tiny">${pt ? Math.round((100 * x.spend) / pt) : 0}%</div></div></div>`).join("")}</div>`
      : empty("chart", "Ma'lumot yo'q"));
    const eff = boardCard("Reklama ko'rsatkichlari", "Meta hisoblagan", `<dl class="kv">
        <dt>Ko'rishlar</dt><dd class="num">${num(T.impressions)}</dd>
        <dt>1000 ko'rish narxi (CPM)</dt><dd class="num">${T.cpm ? esc(cmoney(T.cpm, cur)) : "—"}</dd>
        <dt>Bosishlar (CTR)</dt><dd class="num">${num(T.clicks)} · ${T.ctr ?? "—"}%</dd>
        <dt>Havola bosildi · narxi (CPC)</dt><dd class="num">${num(T.link_clicks)} · ${T.cpc ? esc(cmoney(T.cpc, cur)) : "—"}</dd>
        <dt>Yozishma boshlandi</dt><dd class="num">${num(T.messages)}</dd>
        <dt>Natija narxi (lid yoki yozishma)</dt><dd class="num">${T.cpr ? esc(cmoney(T.cpr, cur)) : "—"}</dd></dl>
      ${d.actions.length ? `<div class="tiny" style="margin:14px 0 6px;padding-top:12px;border-top:1px solid var(--line)">Boshqa natijalar · soni va bittasining narxi</div>
        <dl class="kv">${d.actions.map((a) => `<dt>${esc(a.name)}</dt><dd class="num"><b>${num(a.count)}</b>${a.cost ? ` <span class="tiny">· ${esc(cmoney(a.cost, cur))}</span>` : ""}</dd>`).join("")}</dl>` : ""}`);
    const B = d.balance;
    const hist = boardCard("Balans tarixi", B.topups_period ? `shu davrda ${esc(cmoney(B.topups_period, cur))}` : "to'ldirish va to'lovlar", B.topups.length
      ? `<div class="list">${B.topups.map((t) => `<div class="item"><span class="dot ${t.kind === "topup" ? "ok" : "brand"}"></span><div class="grow"><div class="t">${t.kind === "topup" ? "Hisob to'ldirildi" : "Kartadan yechildi"}</div>
          <div class="s">${esc(fmtDate(t.at, false))} ${fmtTime(t.at)}${d.accounts.length > 1 ? ` · ${esc(t.account)}` : ""}</div></div><div class="amt num">${esc(cmoney(t.amount, cur))}</div></div>`).join("")}</div>`
      : `<div class="tiny">Hali to'ldirish ko'rinmadi. Balans har soatda yoziladi — keyingi to'ldirishdan boshlab shu yerda chiqadi.</div>`);
    const accs = boardCard(d.accounts.length > 1 ? "Reklama hisoblari" : "Reklama hisobi", "", `<div class="list">${d.accounts.map((a) => `<div class="item"><div class="grow">
        <div class="t">${esc(a.name || a.id)} ${pill(a.tone, a.status_label)}</div>
        <div class="s">${esc(a.id)} · ${esc(a.currency || "")}${a.timezone ? ` · ${esc(a.timezone)}` : ""}${a.funding ? ` · ${esc(a.funding)}` : ""}</div>
        <div class="s">faol kampaniya: ${a.active_campaigns} / ${a.campaigns_total}${a.spend_cap ? ` · limit ${esc(cmoney(a.spend_cap, a.currency))}` : ""} · yangilandi ${esc(agoTxt(a.synced_at))}</div></div></div>`).join("")}</div>
      ${d.unconverted.length ? `<div class="tiny" style="margin-top:8px">${esc(d.unconverted.join(", "))}: valyutasi boshqa — jami summaga qo'shilmadi.</div>` : ""}`);
    const idle = d.idle.length ? `<div class="tiny" style="margin:12px 0 6px">Faol, lekin bu davrda xarajati yo'q</div><div class="list">${d.idle.map((c) => `<div class="item"><div class="grow"><div class="t">${esc(c.name)}</div>
        <div class="s">${c.objective ? esc(c.objective) + " · " : ""}${c.daily ? esc(cmoney(c.daily, cur)) + "/kun" : ""}</div></div>${pill(c.tone, c.status_label)}</div>`).join("")}</div>` : "";
    const tree = boardCard("Pul nimaga ketdi", "kampaniya → reklama to'plami → reklama · bosib oching", adcTree(d) + idle);
    const how = `<div class="tiny adc-note">${icon("eye", 13)} <b>Meta lid</b> — Meta o'zi sanagan (lid formasi va sayt). <b>Bizga kelgan</b> — CRM yoki Telegram botga haqiqatan tushgan lid (kampaniya, to'plam va reklama nomi bo'yicha moslanadi).
      Xarajat — Meta Ads Manager'dagi bilan bir xil; oxirgi 7 kun har soatda qayta olinadi. Oylik xarajat «Xarajat va ROI» hisobotiga o'zi yoziladi.</div>`;
    return `${filters}${errBox}<div class="adc-top">${adcBalance(d)}</div>${kpis}
      <div class="bgrid"><div class="bcol-l">${chart}</div><div class="bcol-r">${plats}</div></div>
      ${tree}
      <div class="bgrid"><div class="bcol-l">${eff}</div><div class="bcol-r">${hist}${accs}</div></div>${how}`;
  },
};
SCREENS.feeds = {
  load: async () => { const [f, ad] = await Promise.all([api("leadfeeds"), api("adlinks")]); return { ...f, ad }; },
  view(d) {
    const A = d.ad, demo = A.links.find((l) => l.active) || A.links[0];
    const how = `<section class="card"><div class="card-h"><b>Instagram reklamasini botga ulash</b></div>
        <ol class="tiny" style="margin:0;padding-left:18px;line-height:1.75">
          <li>Yuqorida <b>«Reklama havolasi»</b> ni bosing — nom bering (masalan «Instagram — dekabr»). Havola tayyor bo'ladi.</li>
          <li>Meta Ads Manager: maqsad <b>Traffic</b> (yoki Engagement), joy — <b>Website</b>. <b>Website URL</b> ga shu havolani qo'ying, tugma: <b>Sign up</b> yoki <b>Learn more</b>.</li>
          ${A.https ? `<li><b>URL parameters</b> maydoniga quyidagini qo'ying — shunda Instagram yoki Facebook'dan, qaysi kampaniya va reklamadan kelgani o'zi yoziladi:<div style="margin:6px 0">${copyRow(A.url_params)}</div></li>`
            : `<li>Server hali https emas — to'g'ridan-to'g'ri t.me havolasi beriladi. Bunda kampaniya nomini havolaning o'zida yozing (har reklamaga alohida havola).</li>`}
          <li>Odam tugmani bosadi → Telegram ochiladi → <b>START</b> → «📱 Raqamni yuborish» (bitta bosish) → anketa savollari tugmalar bilan → lid. Sotuv menejeriga darhol vazifa chiqadi.</li>
          <li>Telegram qoidasiga ko'ra raqamni odam o'zi bitta tugma bilan beradi — buni chetlab bo'lmaydi. Ism, username, til va qaysi reklamadan kelgani esa o'zi olinadi.</li>
          <li>Raqam bergan, lekin anketani tugatmaganlar ham 10 daqiqadan keyin lid bo'ladi; ularga bir marta «Davom etish» eslatmasi boradi.</li>
        </ol>${demo ? `<div class="tiny" style="margin-top:8px">Tekshirish: havolani o'zingiz oching — bot «✅ Reklama havolasi ishlayapti» deb javob beradi (xodimlar uchun anketa chiqmaydi).</div>` : ""}</section>`;
    return `${adLinksHtml(A)}${botFormHtml(A)}${how}${feedsHtml(d.feeds)}
      <section class="card"><div class="card-h"><b>Jadval qanday bo'lishi kerak</b></div>
        <ol class="tiny" style="margin:0;padding-left:18px;line-height:1.75">
          <li>Meta «Lead Ads» anketalari Google Sheets'ga tushadi (Meta integratsiyasi, Zapier yoki Make orqali).</li>
          <li>Jadvalda: <b>Ulashish → Havolaga ega har kim → Ko'ruvchi</b>. Google Docs (matn) emas — aynan Sheets.</li>
          <li>Ustunlar: ism va telefon shart; sana, kampaniya, reklama to'plami, reklama, forma bo'lsa — statistika shular kesimida chiqadi.</li>
          <li>Bot jadvalni har 5 daqiqada o'qiydi. Yangi anketa — yangi lid, sotuv menejeriga darhol vazifa. Raqami bazada bo'lsa — takror hisoblanadi.</li>
          <li>Bitta kampaniya yoki forma uchun alohida jadval bo'lsa — har birini alohida ulang, manbasini to'g'ri yozing (Instagram, Facebook, TikTok...).</li>
        </ol></section>`;
  },
};

// ---- lid kartasi ichida: qo'ng'iroqlar va anketa
const CALL_VIA = { ringcentral: "RingCentral", quo: "Quo", twilio: "Twilio" };
function callsHtml(calls) {
  return calls.map((c) => {
    const out = c.direction === "outgoing";
    const t = c.missed ? "Javobsiz qo'ng'iroq" : out ? "Chiquvchi" : "Kiruvchi";
    return `<div class="call"><span class="ic ${c.missed ? "bad" : ""}">${icon(out ? "callOut" : "callIn", 15)}</span><div class="grow">
      <div class="between"><b style="font-size:.88rem">${t}${c.duration ? ` · ${fmtDur(c.duration)}` : ""}</b><span class="tiny">${esc(fmtDate(c.at, false))} ${fmtTime(c.at)}</span></div>
      ${c.staff ? `<div class="tiny">${esc(c.staff)}</div>` : ""}
      ${c.summary ? `<div class="sum">${esc(c.summary)}</div>` : ""}
      ${c.transcript ? `<details class="more" style="margin-top:4px"><summary>Suhbat matni</summary><div class="sum">${esc(c.transcript)}</div></details>` : ""}
      ${c.recording ? `<audio controls preload="none" src="${esc(c.recording)}"></audio>` : ""}${callLink(c, c.id)}</div></div>`;
  }).join("");
}
// Qo'ng'iroq qatoridan tahlilga o'tish (lid kartasi, o'quvchi aloqalari); gaplashilmagan bo'lsa — kerak emas
const callLink = (x, id) => (x.open && x.review ? `<button class="cl-link" data-act="call-open" data-id="${id}">${clBadge(x.review) || pill("grey", "Suhbat")}<span>${x.review.status === "done" ? "AI tahlili" : "Batafsil"}</span>${icon("chevR", 14)}</button>` : "");
const ORIGIN_KEYS = [["campaign", "Kampaniya"], ["adset", "Reklama to'plami"], ["ad", "Reklama"], ["form", "Forma"], ["platform", "Platforma"]];
function originHtml(list) {
  if (!list?.length) return "";
  const o = list[0];
  const q = (k) => { const t = String(k).replace(/[_]+/g, " ").trim(); return t.charAt(0).toUpperCase() + t.slice(1); };
  const rows = [...ORIGIN_KEYS.filter(([k]) => o[k]).map(([k, n]) => [n, o[k]]), ...Object.entries(o.answers || {}).map(([k, v]) => [q(k), v])];
  return `<div class="card flat"><div class="between"><b>Anketa</b><span class="tiny">${esc(o.source)}${o.at ? ` · ${esc(fmtDate(o.at, false))} ${fmtTime(o.at)}` : ""}</span></div>
    ${rows.length ? `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : ""}
    ${list.length > 1 ? `<div class="tiny">Anketani ${list.length} marta to'ldirgan</div>` : ""}</div>`;
}

// ================================================================== QO'NG'IROQLAR: suhbatlar va ularning AI tahlili
const CL_PERIODS = [["today", "Bugun"], ["yesterday", "Kecha"], ["7d", "7 kun"], ["30d", "30 kun"]];
const clCls = (score) => (score === null || score === undefined ? "grey" : score >= 75 ? "ok" : score >= 60 ? "warn" : "bad");
const clColor = (score) => ({ ok: "var(--ok)", warn: "var(--warn)", bad: "var(--bad)", grey: "var(--ink-3)" })[clCls(score)];
const clHms = (s) => { const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60); return h ? `${h} soat ${m} daq` : `${m} daq`; };
const clRing = (score) => ring(score === null || score === undefined ? "—" : Math.round(score), score === null || score === undefined ? 0 : 100, clColor(score)).replace(/stroke-dashoffset="[^"]*"/, (x) => (score ? `stroke-dashoffset="${2 * Math.PI * 27 * (1 - score / 100)}"` : x));
// Ro'yxat va lid kartasidagi belgi: ball yoki tahlil holati
function clBadge(r) {
  if (!r) return "";
  if (r.status === "queued") return pill("brand", "Tahlil qilinmoqda");
  if (r.status === "failed") return pill("bad", "Tahlil bo'lmadi");
  if (r.status !== "done") return "";
  if (r.ask) return pill("warn", "Menejer kim?");
  if (r.score === null || r.score === undefined) return pill("grey", "Suhbat bo'lmagan");
  return `<span class="pill ${clCls(r.score)}" title="AI bahosi: ${esc(r.level)}">${r.score.toFixed(1)}</span>`;
}
const clName = (c) => c.client || c.number || "Noma'lum raqam";
const clKind = (c) => (c.talked ? (c.out ? "Chiquvchi" : "Kiruvchi") : c.out ? "Yetib borilmadi" : "Javobsiz");
SCREENS.calls = {
  load: () => api(`calls?period=${S.filter.clp || "7d"}${S.filter.cls ? "&staff=" + S.filter.cls : ""}`),
  view(d) {
    const k = d.kpi, p = S.filter.clp || "7d", ai = d.ai, who = d.managers.find((m) => String(m.id) === S.filter.cls);
    const note = !d.telephony && !d.total ? `<div class="banner warn"><span>${icon("phone", 20)}</span><div class="grow"><b>IP telefoniya ulanmagan</b><div class="tiny">Sozlamalar → «IP telefoniya» bo'limida ulanadi. Shundan keyin qo'ng'iroqlar shu yerda ko'rinadi.</div></div></div>`
      : d.unmapped ? `<div class="banner warn"><span>${icon("phone", 20)}</span><div class="grow"><b>Telefon raqamingiz sizga bog'lanmagan</b><div class="tiny">Rahbar «Sozlamalar → RingCentral foydalanuvchilari» ro'yxatida sizni tanlashi kerak.</div></div></div>`
      : ai.error ? `<div class="banner bad"><span>${icon("alert", 20)}</span><div class="grow"><b>AI tahlil to'xtab turibdi</b><div class="tiny">${esc(ai.error)}</div></div>${ai.settings ? `<button class="btn soft sm" data-act="tab" data-tab="settings">Sozlamalar</button>` : ""}</div>`
      : !ai.enabled && ai.settings ? `<div class="banner"><span>${icon("bolt", 20)}</span><div class="grow"><b>AI suhbat tahlili hali ulanmagan</b><div class="tiny">Kalitlar yozilgach, har suhbatga ball va tavsiya chiqadi.</div></div><button class="btn soft sm" data-act="tab" data-tab="settings">Ulash</button></div>` : "";
    const Lm = ltList("cl-m", d.managers, { sorts: [["calls", "Qo'ng'iroqlar soni", (m) => m.calls, -1], ["rate", "Bog'lanish", (m) => m.rate, -1], ["talk", "Suhbat vaqti", (m) => m.talk_s, -1], ["score", "O'rtacha ball", (m) => m.score, -1], ["name", "Ism: A–Z", (m) => m.name, 1]] });
    const L = ltList("cl", d.calls, {
      search: (c) => `${c.client || ""} ${c.number || ""} ${c.staff || ""}`, ph: "Mijoz ismi yoki raqami…",
      filters: [{ k: "st", label: "Holati", opts: [["talk", "Suhbat bo'ldi"], ["no", "Yetib borilmadi / javobsiz"]], get: (c) => (c.talked ? "talk" : "no") },
        { k: "ai", label: "AI bahosi", opts: [["hi", "75 va undan yuqori"], ["mid", "60–74"], ["low", "60 dan past"], ["none", "Baholanmagan"]],
          get: (c) => { const s = c.review?.score; return s === null || s === undefined ? "none" : s >= 75 ? "hi" : s >= 60 ? "mid" : "low"; } },
        { k: "out", label: "Natija", get: (c) => c.review?.outcome }],
      sorts: [["at", "Yangi qo'ng'iroqlar", (c) => c.at, -1], ["score", "AI bahosi", (c) => c.review?.score, -1], ["dur", "Davomiyligi", (c) => c.duration, -1], ["client", "Mijoz: A–Z", (c) => c.client || c.number, 1]],
    });
    const sub = (c) => (c.talked ? c.review?.outcome || "" : clKind(c));
    const list = S.wide
      ? table([["Mijoz", "", "client"], ["Vaqti", "", "at"], ["Davomiyligi", "r", "dur"], ...(d.mine ? [] : ["Menejer"]), "Natija", ["AI bahosi", "r", "score"]], L.rows.map((c) => `<tr class="click" data-act="call-open" data-id="${c.id}" tabindex="0">
          <td><div class="row" style="gap:10px"><span class="cl-ic ${c.talked ? "" : "bad"}" title="${clKind(c)}">${icon(c.out ? "callOut" : "callIn", 15)}</span><div><b>${esc(clName(c))}</b>${c.client && c.number ? `<div class="tiny num">${esc(c.number)}</div>` : ""}</div></div></td>
          <td class="num">${esc(fmtDate(c.at, false))} ${fmtTime(c.at)}</td><td class="r num">${c.talked ? fmtDur(c.duration) : "—"}</td>
          ${d.mine ? "" : `<td>${c.staff ? esc(c.staff) : `<span class="tiny">bog'lanmagan</span>`}</td>`}<td>${c.talked ? esc(sub(c)) || "—" : `<span class="c-bad">${esc(sub(c))}</span>`}</td><td class="r">${c.agent ? pill("brand", "Yordamchi") : clBadge(c.review) || "—"}</td></tr>`), L)
      : `<div class="card"><div class="list">${L.rows.map((c) => `<div class="item click" data-act="call-open" data-id="${c.id}"><span class="cl-ic ${c.talked ? "" : "bad"}">${icon(c.out ? "callOut" : "callIn", 15)}</span>
          <div class="grow"><div class="t">${esc(clName(c))}</div><div class="s">${esc([`${fmtDate(c.at, false)} ${fmtTime(c.at)}`, c.talked ? fmtDur(c.duration) : "", d.mine ? "" : c.staff, sub(c)].filter(Boolean).join(" · "))}</div></div>${c.agent ? pill("brand", "Yordamchi") : clBadge(c.review)}</div>`).join("")}</div></div>`;
    return `<div class="filters"><div class="seg" style="min-width:300px">${CL_PERIODS.map(([v, n]) => `<button data-act="cl-period" data-v="${v}" aria-pressed="${p === v}">${n}</button>`).join("")}</div>
        ${d.managers.length > 1 || who ? ltSelect(`data-change="cl-staff"`, "Menejer", d.managers.map((m) => [m.id, m.name]), S.filter.cls || "") : ""}</div>
      ${note}
      <div class="kpis">
        ${kpi("Yetib borilmagan", num(k.unreached), `${num(k.out)} ta chiquvchidan`)}
        ${kpi("Bog'lanish darajasi", k.rate === null ? "—" : `${k.rate.toFixed(1)}%`, k.out ? `${num(k.reached)} ta suhbat bo'ldi` : "chiquvchi yo'q")}
        ${kpi("Suhbat vaqti", clHms(k.talk_s), `${num(k.calls)} ta qo'ng'iroq`)}
        ${kpi("O'rtacha ball", k.score === null ? "—" : `<span style="color:${clColor(k.score)}">${k.score.toFixed(1)}</span>`, `${num(k.reviewed)} ta suhbat baholandi`)}
        ${kpi("Kiruvchi", num(k.in), "mijozlar qilgan")}
        ${kpi("Javobsiz qolgan", `<span${k.missed ? ' class="c-bad"' : ""}>${num(k.missed)}</span>`, "kiruvchidan")}
      </div>
      ${d.managers.length ? `<section class="card"><div class="card-h"><b>Menejerlar</b><span class="tiny">tanlangan davr</span></div>
        ${S.wide ? table([["Menejer", "", "name"], ["Qo'ng'iroq", "r", "calls"], ["Bog'lanish", "", "rate"], ["Suhbat vaqti", "r", "talk"], ["O'rtacha ball", "r", "score"], "Ko'proq ishlash kerak"], Lm.rows.map((m) => `<tr class="click" data-act="cl-pick" data-id="${m.id}" tabindex="0"><td><b>${esc(m.name)}</b></td><td class="r num">${num(m.calls)}</td><td>${rateCell(m.reached, m.out)}</td>
            <td class="r num">${clHms(m.talk_s)}</td><td class="r">${m.score === null ? "—" : `<span class="pill ${clCls(m.score)}">${m.score.toFixed(1)}</span>`}</td><td>${m.weak ? `${esc(m.weak.name)} <span class="tiny num">${m.weak.score}</span>` : `<span class="tiny">—</span>`}</td></tr>`), Lm)
        : `<div class="list">${Lm.rows.map((m) => `<div class="item click" data-act="cl-pick" data-id="${m.id}"><div class="grow"><div class="t">${esc(m.name)}</div><div class="s">${num(m.calls)} ta · bog'lanish ${m.rate === null ? "—" : m.rate + "%"} · ${clHms(m.talk_s)}${m.weak ? ` · e'tibor: ${esc(m.weak.name.toLowerCase())}` : ""}</div></div>${m.score === null ? "" : `<span class="pill ${clCls(m.score)}">${m.score.toFixed(1)}</span>`}</div>`).join("")}</div>`}</section>` : ""}
      <h2 class="sec">${who ? `Qo'ng'iroqlar: ${esc(who.name)}` : "Qo'ng'iroqlar"}<small>${num(d.total)}</small></h2>
      ${L.bar}${L.rows.length ? list : ltNone(L, `<div class="card">${empty("phone", "Bu davrda qo'ng'iroq yo'q")}</div>`)}
      ${d.total > d.calls.length ? `<div class="tiny">Oxirgi ${d.calls.length} tasi ko'rsatilgan. Qisqaroq davrni tanlang.</div>` : ""}`;
  },
};

// ---- bitta suhbat: ball, nutq, bosqichlar, tavsiya, yozuv va matn
const clTime = (s) => `${Math.floor(s / 60)}:${pad(Math.floor(s % 60))}`;
function agentHtml(d) {
  const a = d.agent;
  return `<div class="cl-head"><h3>${esc(clName(d))}</h3><div class="tiny">${esc(["AI yordamchi javob berdi", `${fmtDate(d.at, false)} ${fmtTime(d.at)}`, clTime(d.duration || 0), d.client && d.number].filter(Boolean).join(" · "))}</div></div>
    ${a.summary ? `<p class="cl-sum">${esc(a.summary)}</p>` : ""}
    ${a.rows.length ? `<dl class="kv">${a.rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>` : ""}
    ${d.recording ? `<section><h4>Yozuv</h4><audio id="cl-audio" controls preload="none" src="${esc(d.recording)}"></audio><div class="tiny" style="margin-top:6px">Yozuv ${a.keep_days} kun saqlanadi, matni doim turadi.</div></section>` : ""}
    ${a.lines.length ? `<details class="more" open><summary>Suhbat matni</summary><div class="cl-lines">${a.lines.map((x) => `<div class="${x.who === "m" ? "m" : ""}"><button class="lnk num" data-act="call-seek" data-t="${x.t}" title="Shu joydan eshitish">${clTime(x.t)}</button><div><b>${x.who === "m" ? "Yordamchi" : "Mijoz"}</b> ${esc(x.x)}</div></div>`).join("")}</div></details>` : ""}
    <div class="btns">${d.lead_id ? `<button class="btn soft sm" data-act="crm-lead" data-id="${d.lead_id}">${icon("kanban", 15)} Lidni ochish</button>` : ""}
      ${d.number ? `<a class="btn soft sm" href="tel:${esc(d.number)}">${icon("phone", 15)} Qo'ng'iroq qilish</a>` : ""}</div>`;
}
function callHtml(d) {
  if (d.agent) return agentHtml(d);
  const r = d.report, rv = d.review, you = d.own ? "Siz" : "Menejer";
  const li = (xs) => `<ul class="cl-ul">${xs.map((x) => `<li>${x}</li>`).join("")}</ul>`;
  const why = !d.talked ? (d.out ? "Mijoz bilan suhbat bo'lmagan." : "Qo'ng'iroqqa javob berilmagan.")
    : !d.recording ? "Suhbat yozuvi yo'q. Telefoniyada yozib olish yoqilgan bo'lsa, yozuv bir necha daqiqada keladi."
    : !d.ai.enabled ? "AI tahlil hali ulanmagan." : (d.duration || 0) < d.ai.min_s ? `Suhbat ${d.ai.min_s} soniyadan qisqa, o'zi tahlil qilinmaydi.` : "Bu suhbat hali tahlil qilinmagan.";
  let main;
  if (rv?.status === "queued") main = `<div class="card flat cl-wait"><span class="spin"></span><div class="grow"><b>Tahlil qilinmoqda</b><div class="tiny">${rv.error ? esc(rv.error) : "Yozuv matnga aylantirilyapti va baholanyapti. Odatda bir necha daqiqa."}</div></div></div>`;
  else if (!r) main = `<div class="card flat"><b>${rv?.status === "failed" ? "Tahlil bo'lmadi" : "Tahlil yo'q"}</b><div class="tiny" style="margin-top:2px">${esc(rv?.error || why)}</div>
      ${d.talked && d.recording && d.ai.enabled && rv?.status !== "skipped" ? `<div class="btns"><button class="btn primary sm" data-act="call-review" data-id="${d.id}">${icon(rv ? "refresh" : "bolt", 15)} ${rv ? "Qayta urinish" : "AI tahlil qilish"}</button></div>` : ""}</div>`;
  else {
    const sc = rv.score, scored = r.criteria.filter((c) => c.score !== null), diff = r.day_avg === null || sc === null ? null : sc - r.day_avg;
    const stat = (k, v, h = "") => `<div><span class="tiny">${k}</span><b class="num">${v}</b>${h ? `<span class="tiny">${h}</span>` : ""}</div>`;
    const ask = sc === null && r.speakers.length > 1 && !r.mgr;  // ikki ovozdan qaysi biri menejer ekani aniqlanmagan
    main = `${ask ? `<div class="card flat"><b>Menejer kim?</b><div class="tiny">Ikki ovozdan qaysi biri menejerniki ekani aniqlanmadi. Belgilang: ball shu zahoti chiqadi, menejerning ovozi esa yodlab olinadi.</div>
        <div class="cl-who">${r.speakers.map((x) => `<button data-act="call-mgr" data-id="${d.id}" data-who="${x.id}"><b>${x.id} so'zlovchi <span class="tiny num">${x.pct}%</span></b><span>«${esc(x.first)}»</span></button>`).join("")}</div></div>`
        : sc === null ? `<div class="card flat"><b>Suhbat bo'lmagan</b><div class="tiny" style="margin-top:2px">${esc(r.summary || "")}</div></div>` : `
      <div class="card flat cl-score">${clRing(sc)}<div class="grow"><b>${sc.toFixed(1)} ball — ${esc(rv.level)}</b><div>${esc(rv.outcome || "")}</div>
        ${diff === null ? "" : `<div class="tiny">Shu kungi boshqa suhbatlar o'rtachasi ${r.day_avg}: bunisi ${diff >= 1 ? "yuqori" : diff <= -1 ? "past" : "bir xil"}</div>`}</div></div>
      <p class="cl-sum">${esc(r.summary || "")}</p>
      ${d.can_redo && r.engine === "local" ? `<div class="card flat cl-rate"><div class="grow"><label for="cl-human"><b>Mening bahom</b></label>
        <div class="tiny">${r.human === null ? "O'z balingizni qo'ying: baholash keyingi suhbatlarda shunga yaqinlashadi." : `Siz ${r.human} ball qo'ygansiz. Dastur shundan o'rganadi.`}</div></div>
        <input class="input num" id="cl-human" name="score" type="number" min="0" max="100" inputmode="numeric" placeholder="0–100" value="${r.human ?? ""}"><button class="btn soft sm" data-act="call-rate" data-id="${d.id}">Saqlash</button></div>` : ""}`}
      ${r.wrong_facts.length ? `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow"><b>Rasmiy ma'lumotga to'g'ri kelmadi</b>${li(r.wrong_facts.map(esc))}</div></div>` : ""}
      ${r.share === null || r.share === undefined ? "" : `<section><h4>Muloqot balansi</h4>
        <div class="cl-bal" role="img" aria-label="${you} ${r.share}%, mijoz ${100 - r.share}% gapirgan"><i class="s1" style="flex:${r.share}"></i><i class="s2" style="flex:${100 - r.share}"></i></div>
        <div class="between cl-key"><span><i class="s1"></i>${you} <b class="num">${r.share}%</b></span><span><i class="s2"></i>Mijoz <b class="num">${100 - r.share}%</b></span></div>
        <div class="cl-stats">${stat("Berilgan savol", r.me.questions)}${stat("Eng uzun gap", clTime(r.me.longest), "to'xtovsiz")}${stat("Nutq tezligi", r.me.wpm ?? "—", "so'z/daqiqa")}</div></section>`}
      ${scored.length ? `<section><h4>Baholar</h4><div class="cl-crit">${r.criteria.map((c) => `<div class="${c.score === null ? "off" : ""}"><div class="between"><span>${esc(c.name)}</span><b class="num">${c.score === null ? "—" : c.score}</b></div>
        ${c.score === null ? "" : `<div class="bar"><i style="width:${c.score}%;background:${clColor(c.score)}"></i></div>`}${c.why ? `<div class="tiny">${esc(c.why)}</div>` : c.score === null ? `<div class="tiny">Bu suhbatda o'rni bo'lmagan</div>` : ""}</div>`).join("")}</div></section>` : ""}
      ${r.advice.length ? `<section><h4>Keyingi suhbat uchun</h4>${r.advice.map((a) => `<div class="cl-adv"><b>${esc(a.what)}</b>${a.phrase ? `<div>«${esc(a.phrase)}»</div>` : ""}</div>`).join("")}</section>` : ""}
      ${r.strengths.length ? `<section><h4>Yaxshi chiqqani</h4>${li(r.strengths.map(esc))}</section>` : ""}
      ${r.objections.length ? `<section><h4>Mijoz e'tirozlari</h4>${li(r.objections.map((o) => `${esc(o.text)} ${o.handled ? pill("ok", "javob berildi") : pill("warn", "javobsiz qoldi")}`))}</section>` : ""}
      ${r.need || r.next_step ? `<dl class="kv">${r.need ? `<dt>Mijozga kerak</dt><dd>${esc(r.need)}</dd>` : ""}${r.next_step ? `<dt>Keyingi qadam</dt><dd>${esc(r.next_step)}</dd>` : ""}</dl>` : ""}`;
  }
  const lines = r?.lines || [];
  return `<div class="cl-head"><h3>${esc(clName(d))}</h3><div class="tiny">${esc([clKind(d), `${fmtDate(d.at, false)} ${fmtTime(d.at)}`, d.talked ? clTime(d.duration || 0) : "", d.staff || (d.own ? "" : "menejer bog'lanmagan"), d.client && d.number].filter(Boolean).join(" · "))}</div></div>
    ${main}
    ${d.recording ? `<section><h4>Yozuv</h4><audio id="cl-audio" controls preload="none" src="${esc(d.recording)}"></audio></section>` : ""}
    ${lines.length ? `<details class="more" ${rv.score === null ? "" : "open"}><summary>Suhbat matni</summary>${r.conf !== null && r.conf < 60 ? `<div class="tiny c-warn" style="margin-top:6px">Yozuv sifati past: matnda xato ko'p bo'lishi mumkin.</div>` : ""}
      ${r.mgr && r.speakers.length > 1 ? `<button class="btn ghost sm" data-act="call-mgr" data-id="${d.id}" data-who="${r.speakers.find((x) => x.id !== r.mgr).id}">${icon("refresh", 15)} Menejer va mijoz almashib qolgan</button>` : ""}
      <div class="cl-lines">${lines.map((x) => `<div class="${x.who === "m" ? "m" : ""}"><button class="lnk num" data-act="call-seek" data-t="${x.t}" title="Shu joydan eshitish">${clTime(x.t)}</button><div><b>${x.who === "m" ? you : x.who === "c" ? "Mijoz" : x.who + " so'zlovchi"}</b> ${esc(x.x)}</div></div>`).join("")}</div></details>` : ""}
    ${r ? `<div class="tiny">${r.engine === "local" ? "Baho o'z serverimizda qoidalar bo'yicha hisoblanadi: matn nutqdan avtomatik olingan, shuning uchun xato bo'lishi mumkin." : "Baho AI tomonidan yozuv matni bo'yicha qo'yiladi va xato qilishi mumkin. Ohang ovozdan emas, so'zlardan baholanadi."}</div>` : ""}
    <div class="btns">${d.lead_id ? `<button class="btn soft sm" data-act="crm-lead" data-id="${d.lead_id}">${icon("kanban", 15)} Lidni ochish</button>` : ""}
      ${d.number ? `<a class="btn soft sm" href="tel:${esc(d.number)}">${icon("phone", 15)} Qo'ng'iroq qilish</a>` : ""}
      ${r && d.can_redo && d.ai.enabled ? `<button class="btn ghost sm" data-act="call-review" data-id="${d.id}" data-redo="1">${icon("refresh", 15)} Qayta baholash</button>` : ""}</div>`;
}
let clPoll = null;
function callShow(d, fresh) {
  const html = `<div class="cl-sheet" data-call="${d.id}">${callHtml(d)}</div>`;
  if (fresh) openSheet(html); else sheetUpdate(html);
  $("#sheet-root .sheet")?.classList.add("nofocus");
  clearTimeout(clPoll);
  if (d.review?.status === "queued") clPoll = setTimeout(() => callPoll(d.id), 6000);
}
async function callPoll(id) {
  const open = () => document.querySelector(`#sheet-root .cl-sheet[data-call="${id}"]`);
  if (!open()) return;
  if (document.hidden) { clPoll = setTimeout(() => callPoll(id), 6000); return; }
  const d = await api("calls/" + id).catch(() => null);
  if (!open()) return;
  if (d && d.review?.status !== "queued") { callShow(d); if (S.tab === "calls") load("calls", true); } else clPoll = setTimeout(() => callPoll(id), 6000);
}

// ---- Sozlamalar: AI suhbat tahlili
function aiHtml(q) {
  const line = (cls, x) => `<div class="status-line"><span class="dot ${cls}"></span><div class="grow">${x}</div></div>`;
  const sel = (k, label, items, hint = "") => `<div class="field"><label for="ai-${k}">${label}</label><select class="input" id="ai-${k}" data-change="ai-set" data-k="${k}">${items.map(([v, n]) => `<option value="${v}" ${String(q[k]) === String(v) ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>${hint ? `<div class="tiny">${hint}</div>` : ""}</div>`;
  const own = q.engine === "local", sp = q.speech || {}, lr = q.learn;
  const state = !q.enabled ? "ulanmagan" : own && !sp.ready ? "tayyorlanmoqda" : q.error ? "to'xtab turibdi" : q.on ? "ishlayapti" : "o'chirilgan";
  const lead = own ? `
      ${line(sp.ready ? "ok" : sp.error ? "bad" : "", sp.ready ? "Nutq modeli o'z serverimizda ishlayapti. Kalit kerak emas, yozuvlar tashqariga chiqmaydi" : sp.error ? `<span class="c-bad">${esc(sp.error)}</span>` : `Nutq xizmati: ${esc(sp.text)}. Birinchi marta model yuklanadi, bu bir necha daqiqa oladi`)}
      ${line(q.voices.length ? "ok" : "", q.voices.length ? `Ovozi tanilgan menejerlar: ${q.voices.map((v) => `<span class="cl-voice">${esc(v.name)} <span class="tiny num">${v.n} suhbat</span><button class="lnk" data-act="ai-forget" data-id="${v.id}" aria-label="${esc(v.name)} ovozini o'chirish">${icon("x", 13)}</button></span>`).join(" ")}` : "Menejerlar ovozi hali tanilmagan. Birinchi suhbatlardan o'zi yodlab oladi")}
      ${line(lr.on ? "ok" : "", lr.on ? `Baholash sizning ${lr.n} ta bahoingizdan o'rgandi: farq ${lr.was} balldan ${lr.now} ballga tushdi`
        : lr.n >= lr.need ? `${lr.n} ta bahoingiz bor. Hozircha odatdagi qoidalar aniqroq (farq ${lr.was} ball), shuning uchun o'shalar ishlatilyapti` : `Sizning bahoingizdan o'rganish: ${lr.n} / ${lr.need}. Suhbatni ochib, «Mening bahom» ga ball qo'ying`)}` : `
      ${line(q.stt ? "ok" : "bad", q.stt ? "ElevenLabs kaliti yozilgan (suhbatni matnga aylantiradi)" : "ElevenLabs kaliti yo'q: <code>ELEVENLABS_API_KEY</code>")}
      ${line(q.ai ? "ok" : "bad", q.ai ? "Claude kaliti yozilgan (tahlil qiladi)" : "Claude kaliti yo'q: <code>ANTHROPIC_API_KEY</code>")}`;
  return `<h2 class="sec">AI suhbat tahlili<small>${state}</small></h2>
    <section class="card">
      ${q.enabled ? lead : line("bad", "Nutq xizmati ishga tushmagan")}
      ${q.enabled ? line(q.error ? "bad" : q.ok_at ? "ok" : "", q.error ? `<span class="c-bad">${esc(q.error)}</span>` : q.ok_at ? `Oxirgi tahlil: ${esc(fmtDate(q.ok_at, false))} ${fmtTime(q.ok_at)}` : "Hali tahlil qilinmagan. Yangi suhbat yozuvi kelishi bilan boshlanadi") : ""}
      ${q.recordings ? "" : line("bad", "Oxirgi 30 kunda birorta suhbat yozuvi kelmagan. Telefoniyada avtomatik yozib olishni yoqing (RingCentral → Call Recording → Automatic)")}
      <div class="tiny">Shu oyda ${q.done} ta suhbat tahlil qilindi${q.queued ? `, navbatda ${q.queued} ta` : ""}${q.failed ? `, ${q.failed} tasi bo'lmadi` : ""}. Matnga aylantirilgan vaqt: ${own ? `${q.used_h} soat` : `${q.used_h} / ${q.hours} soat`}</div>
      <div class="map-grid" style="margin-top:12px">
        ${q.speech && q.cloud ? sel("engine", "Tahlil usuli", [["local", "O'z serverimizda (bepul)"], ["cloud", "ElevenLabs va Claude (pullik)"]]) : ""}
        ${sel("on", "Yangi suhbatlar", [["true", "O'zi tahlil qilinsin"], ["false", "Faqat qo'lda bosilganda"]])}
        ${sel("who", "Kimning suhbatlari", [["sales", "Faqat sotuv menejerlari"], ["all", "Hamma xodimlar"]])}
        ${sel("min_s", "Eng qisqa suhbat", q.min_choices.map((s) => [s, s < 60 ? `${s} soniya` : s % 60 ? `${Math.floor(s / 60)} daqiqa ${s % 60} soniya` : `${s / 60} daqiqa`]))}
        ${own ? "" : `<div class="field"><label for="ai-hours">Oylik limit, soat</label><input class="input" id="ai-hours" type="number" min="1" max="2000" inputmode="numeric" value="${q.hours}" data-change="ai-set" data-k="hours"></div>`}</div>
      ${q.enabled ? "" : `<details class="more" open><summary>Qanday ulanadi</summary><ol class="crm-steps">
        <li>Telefoniyada <b>avtomatik yozib olish</b> yoqilgan bo'lsin (RingCentral: Phone System → Call Recording). Yozuvsiz tahlil bo'lmaydi.</li>
        <li>Serverda <code>bash deploy/update.sh</code>. Nutq xizmati o'zi o'rnatiladi, kalit kerak emas. Birinchi marta nutq modeli (625 MB) yuklanadi, bu bir necha daqiqa.</li>
        <li>Shu sahifani yangilang: holat «ishlayapti» bo'lsa, tayyor.</li></ol></details>`}
      <div class="tiny">AQSh mijozlari bilan suhbat yozib olinishi va tahlil qilinishi haqida suhbat boshida ogohlantiring: ba'zi shtatlarda ikkala tomonning roziligi shart.</div>
      <div class="btns"><button class="btn soft sm" data-act="ai-check" ${q.enabled ? "" : "disabled"}>${icon("check", 15)} ${own ? "Ishlashini tekshirish" : "Kalitlarni tekshirish"}</button></div>
    </section>`;
}

// ---- Sozlamalar: telefonga o'zi javob beradigan ovozli yordamchi (ElevenLabs)
function vaHtml(q) {
  const line = (cls, x) => `<div class="status-line"><span class="dot ${cls}"></span><div class="grow">${x}</div></div>`;
  const sel = (k, label, items) => `<div class="field"><label for="va-${k}">${label}</label><select class="input" id="va-${k}">${items.map(([v, n]) => `<option value="${v}" ${q[k] === v ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></div>`;
  const numIn = (k, label, lo, hi) => `<div class="field"><label for="va-${k}">${label}</label><input class="input num" id="va-${k}" type="number" min="${lo}" max="${hi}" inputmode="numeric" value="${q[k]}"></div>`;
  const state = !q.key ? "ulanmagan" : !q.ready ? "yaratilmagan" : q.error ? "xato bor" : q.phone ? "ishlayapti" : "raqam ulanmagan";
  if (!q.key) return `<h2 class="sec">Ovozli yordamchi<small>${state}</small></h2>
    <section class="card"><div><b>Telefonga o'zi javob beradi</b><div class="tiny">Xodim ko'tara olmagan qo'ng'iroqqa sof o'zbek tilida javob beradi, kurs va narxlarni aytadi, mijozning ismi va so'rovini lidga yozib, xodimga qayta qo'ng'iroq vazifasini qo'yadi.</div></div>
      <details class="more" open><summary>Qanday ulanadi</summary><ol class="crm-steps">
        <li><a href="https://elevenlabs.io/pricing/agents" target="_blank" rel="noopener">elevenlabs.io</a> da hisob oching. Suhbat daqiqasi pullik, tarif shu sahifada.</li>
        <li><b>Developers → API Keys → Create Key</b>. Kalitni hech kimga yubormang.</li>
        <li>Serverda <code>nano /opt/lisan/.env</code> ni ochib, <code>ELEVENLABS_API_KEY=</code> dan keyin kalitni yozing. Keyin <code>bash deploy/update.sh</code>.</li>
        <li>Shu sahifani yangilang va «Yordamchini yaratish» ni bosing.</li></ol></details></section>`;
  return `<h2 class="sec">Ovozli yordamchi<small>${state}</small></h2>
    <section class="card">
      ${line(q.ready ? "ok" : "", q.ready ? `Yordamchi tayyor. Kurs yoki narx o'zgarsa, o'zi yangilanadi` : "ElevenLabs kaliti yozilgan. Endi yordamchini yaratish kerak")}
      ${q.ready ? line(q.phone ? "ok" : "bad", q.phone ? `Shu raqamga javob beradi: <b class="num">${esc(q.phone)}</b>` : "Telefon raqami hali ulanmagan. Hozircha faqat shu yerda sinash mumkin") : ""}
      ${q.error ? line("bad", `<span class="c-bad">${esc(q.error)}</span>`) : ""}
      ${q.ready ? `<div class="tiny">Shu oyda ${num(q.calls)} ta qo'ng'iroqqa javob berdi, ${num(q.minutes)} daqiqa gaplashdi</div>
      <div class="btns"><button class="btn primary sm" data-act="va-test">${icon("mic", 15)} Gaplashib ko'rish</button><button class="btn soft sm" data-act="va-numbers">${icon("phone", 15)} Raqam ulash</button></div>`
      : `<div class="btns"><button class="btn primary sm" data-act="va-setup">${icon("plus", 15)} Yordamchini yaratish</button></div>`}
      <div class="map-grid" style="margin-top:12px">
        <div class="field"><label for="va-name">Yordamchining ismi</label><input class="input" id="va-name" maxlength="40" value="${esc(q.name)}"></div>
        <div class="field"><label>Ovozi</label><button class="input va-pick" data-act="va-voices"><span>${esc(q.voice_name || "O'zi tanlanadi")}</span>${icon("chevR", 15)}</button></div>
        ${sel("speed", "Javob tezligi", q.speeds)}${sel("model", "Ovoz modeli", q.models)}
        ${numIn("max_min", "Bitta suhbat, ko'pi bilan daqiqa", 1, 30)}${numIn("daily", "Kuniga ko'pi bilan qo'ng'iroq", 1, 5000)}</div>
      <div class="field" style="margin-top:10px"><label for="va-facts">Qo'shimcha ma'lumot</label><textarea class="input" id="va-facts" rows="4" maxlength="6000" placeholder="Masalan: ish vaqti, to'lov usullari, ko'p beriladigan savollar va javoblari">${esc(q.facts)}</textarea>
        <div class="tiny">Kurslar, narxlar va chegirmalarni yordamchi platformadan o'zi oladi. Bu yerga faqat ularda yo'g'ini yozing.</div></div>
      <div class="tiny va-first"><b>Birinchi gapi:</b> ${esc(q.greeting)} <br>Sun'iy intellekt ekani va yozib olinishi qonun va ElevenLabs shartnomasi bo'yicha aytilishi shart, shuning uchun bu qismi o'zgarmaydi.</div>
      <div class="btns"><button class="btn ${q.ready ? "primary" : "soft"} sm" data-act="va-save">${icon("check", 15)} Saqlash</button></div>
    </section>`;
}
let VAO = null; // oxirgi yuklangan ovozlar ro'yxati
async function vaVoices() {
  openSheet(`<h3>Ovozni tanlang</h3><div class="card flat cl-wait"><span class="spin"></span><div class="tiny">ElevenLabs'dan yuklanmoqda…</div></div>`);
  const o = await run(() => api("voice/options"), "");
  if (!o) return closeSheet();
  VAO = o.voices;
  const row = (v, i) => `<div class="item"><div class="grow"><div class="t">${esc(v.name)}</div><div class="s">${esc([v.gender, v.uz ? "o'zbekcha" : "", v.owner ? "kutubxonadan" : "hisobingizda"].filter(Boolean).join(" · "))}</div></div>
    <div class="btns tight">${v.preview ? `<button class="btn ghost sm" data-act="va-play" data-i="${i}" aria-label="${esc(v.name)} ovozini eshitish">${icon("play", 14)} Eshitish</button>` : ""}<button class="btn soft sm" data-act="va-voice" data-i="${i}">Tanlash</button></div></div>`;
  const uz = o.voices.map((v, i) => [v, i]).filter(([v]) => v.uz), rest = o.voices.map((v, i) => [v, i]).filter(([v]) => !v.uz);
  sheetUpdate(`<h3>Ovozni tanlang</h3><audio id="va-audio" hidden></audio>
    ${uz.length ? `<div class="list">${uz.map(([v, i]) => row(v, i)).join("")}</div>` : `<div class="tiny">O'zbekcha deb belgilangan ovoz topilmadi. Pastdagi ovozlar ham o'zbekcha gapiradi, lekin talaffuzi boshqacha bo'lishi mumkin.</div>`}
    ${rest.length ? `<details class="more" ${uz.length ? "" : "open"}><summary>Boshqa ovozlar (${rest.length})</summary><div class="list">${rest.map(([v, i]) => row(v, i)).join("")}</div></details>` : ""}
    <div class="tiny">Tanlagach, «Gaplashib ko'rish» bilan o'zbekcha qanday chiqishini tekshiring. Kutubxonadagi ba'zi ovozlar faqat pullik tarifda ishlaydi.</div>`);
}
async function vaNumbers() {
  openSheet(`<h3>Raqam ulash</h3><div class="card flat cl-wait"><span class="spin"></span><div class="tiny">ElevenLabs'dan yuklanmoqda…</div></div>`);
  const o = await run(() => api("voice/options"), "");
  if (!o) return closeSheet();
  sheetUpdate(`<h3>Raqam ulash</h3>
    ${o.numbers.length ? `<div class="list">${o.numbers.map((n) => `<div class="item"><div class="grow"><div class="t num">${esc(n.number)}</div><div class="s">${esc([n.label, n.other ? "hozir boshqa yordamchida: " + n.other : ""].filter(Boolean).join(" · "))}</div></div>
      ${n.mine ? pill("ok", "Ulangan") : `<button class="btn primary sm" data-act="va-phone" data-id="${esc(n.id)}">Ulash</button>`}</div>`).join("")}</div>` : `<div class="banner warn"><span>${icon("phone", 20)}</span><div class="grow"><b>ElevenLabs hisobida raqam yo'q</b><div class="tiny">Pastdagi 1- va 2-qadamni bajarib, shu oynani qayta oching.</div></div></div>`}
    <details class="more" ${o.numbers.some((n) => n.mine) ? "" : "open"}><summary>Qadamlar</summary><ol class="crm-steps">
      <li><a href="https://console.twilio.com" target="_blank" rel="noopener">Twilio</a> dan bitta AQSh raqami oling (Phone Numbers → Buy a number, «Voice» bo'lsin). Bu raqam faqat yordamchi uchun, mijozlarga aytilmaydi.</li>
      <li>ElevenLabs'da <a href="https://elevenlabs.io/app/agents/channels/telephony" target="_blank" rel="noopener">Channels → Telephony</a> → <b>Import number → From Twilio</b>: raqam, Account SID va Auth Token.</li>
      <li>Shu oynada raqam yonidagi «Ulash» ni bosing va unga qo'ng'iroq qilib tekshiring.</li>
      <li>RingCentral Admin Portal: raqam egasi (User yoki Call Queue) → <b>Call Handling &amp; Forwarding</b>. Shu raqamni qo'shib, bir necha marta jiringlagandan keyin unga o'tadigan qiling. Mijozlar avvalgi raqamingizga qo'ng'iroq qilaveradi.</li></ol></details>`);
}

// ---- Yordamchi bilan brauzerda gaplashib ko'rish: mikrofon → ElevenLabs → karnay, hammasi oqim bilan
let VT = null;
const VT_WORKLET = `registerProcessor("va-mic", class extends AudioWorkletProcessor {
  constructor(o) { super(); this.k = sampleRate / o.processorOptions.rate; this.n = Math.round(o.processorOptions.rate * 0.05); this.out = new Int16Array(this.n); this.i = 0; this.pos = 0; this.sum = 0; this.cnt = 0; this.e = 0; }
  process(inputs) {
    const x = inputs[0][0];
    if (x) for (let j = 0; j < x.length; j++) {
      this.sum += x[j]; this.cnt++; this.pos++;
      if (this.pos >= this.k) {
        const v = Math.max(-1, Math.min(1, this.sum / this.cnt));
        this.pos -= this.k; this.sum = 0; this.cnt = 0; this.e += v * v;
        this.out[this.i++] = v * 32767;
        if (this.i === this.n) { this.port.postMessage({ pcm: this.out.buffer, rms: Math.sqrt(this.e / this.n) }, [this.out.buffer]); this.out = new Int16Array(this.n); this.i = 0; this.e = 0; }
      }
    }
    return true;
  }
});`;
const b64 = (buf) => { const u = new Uint8Array(buf); let r = ""; for (let i = 0; i < u.length; i += 8192) r += String.fromCharCode(...u.subarray(i, i + 8192)); return btoa(r); };
const pcmRate = (f) => +(/^pcm_(\d+)$/.exec(f || "")?.[1] || 0);
function vtHtml(t) {
  const [cls, text] = t.over ? ["", t.error || "Suhbat tugadi"] : { wait: ["", "Ulanmoqda…"], listen: ["listen", "Tinglayapti, gapiring"], talk: ["talk", "Gapirmoqda"] }[t.state];
  const avg = t.lat.length ? t.lat.reduce((a, b) => a + b, 0) / t.lat.length : null;
  return `<h3>Gaplashib ko'rish</h3>
    <div class="vt-top"><span class="vt-orb ${cls}">${icon("mic", 26)}</span><div class="grow"><b role="status">${esc(text)}</b><div class="tiny">${avg === null ? "Mijoz bo'lib savol bering: narx, sinov darsi, kurslar" : `Javob boshlanishi: o'rtacha <b class="num">${avg.toFixed(1)}</b> soniya`}</div></div>
      ${t.over ? "" : `<button class="btn bad sm" data-act="va-stop">Tugatish</button>`}</div>
    ${t.lines.length ? `<div class="cl-lines vt-lines">${t.lines.map((x) => `<div class="${x.who === "m" ? "m" : ""}"><b>${x.who === "m" ? "Yordamchi" : "Siz"}</b><div>${esc(x.x)}</div></div>`).join("")}</div>` : ""}
    ${t.over ? (t.result ? `<section><h4>Lidga shunday yozilardi</h4><dl class="kv">${t.result.rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>${t.result.summary ? `<p class="cl-sum">${esc(t.result.summary)}</p>` : ""}<div class="tiny">Sinov suhbatidan lid ochilmaydi.</div></section>`
      : t.checking ? `<div class="card flat cl-wait"><span class="spin"></span><div class="tiny">Lidga nima yozilishi tayyorlanmoqda…</div></div>` : "") + `<div class="btns"><button class="btn primary sm" data-act="va-test">${icon("refresh", 15)} Qayta sinash</button></div>` : ""}`;
}
function vtDraw(t) {
  if (!S.sheet || !document.querySelector("#sheet-root .vt")) return;
  sheetUpdate(`<div class="vt cl-sheet">${vtHtml(t)}</div>`);
  const l = document.querySelector("#sheet-root .vt-lines");
  if (l) l.scrollTop = l.scrollHeight;
}
async function vtStart() {
  if (!navigator.mediaDevices?.getUserMedia || !window.AudioWorkletNode) return toast("Bu yerda mikrofon ochilmaydi. Kompyuterdagi panelda sinab ko'ring", "bad");
  const t = { state: "wait", lines: [], lat: [], until: 0, nodes: new Set(), lastVoice: 0, cut: -1 };
  openSheet(`<div class="vt cl-sheet">${vtHtml(t)}</div>`);
  VT = t;
  try {
    t.ac = new AudioContext();
    t.mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    const src = URL.createObjectURL(new Blob([VT_WORKLET], { type: "text/javascript" }));
    const [{ url }] = await Promise.all([api("voice/test"), t.ac.audioWorklet.addModule(src), t.ac.resume()]);
    URL.revokeObjectURL(src);
    if (VT !== t) return vtFree(t);  // ulanguncha oyna yopilgan
    t.ws = new WebSocket(url);
  } catch (e) {
    vtFree(t);
    t.over = true;
    t.error = e.name === "NotAllowedError" ? "Mikrofonga ruxsat berilmagan. Manzil qatoridagi belgidan ruxsat bering" : e.name === "NotFoundError" ? "Mikrofon topilmadi" : e.message || "Ulanib bo'lmadi";
    if (VT === t) { VT = null; vtDraw(t); }
    return;
  }
  t.ws.onopen = () => t.ws.send(JSON.stringify({ type: "conversation_initiation_client_data" }));
  t.ws.onmessage = (m) => { let e; try { e = JSON.parse(m.data); } catch (_) { return; } vtEvent(t, e); };
  t.ws.onclose = (e) => vtOver(t, t.conv ? "" : e.reason || "ElevenLabs ulanishni yopdi");
}
function vtMic(t, rate) {
  const node = new AudioWorkletNode(t.ac, "va-mic", { numberOfOutputs: 0, processorOptions: { rate } });
  node.port.onmessage = ({ data }) => {
    if (t.ws?.readyState !== 1) return;
    if (data.rms > 0.012 && t.state === "listen") t.lastVoice = performance.now();
    t.ws.send(JSON.stringify({ user_audio_chunk: b64(data.pcm) }));
  };
  t.ac.createMediaStreamSource(t.mic).connect(node);
}
function vtPlay(t, data) {
  const raw = Uint8Array.from(atob(data), (c) => c.charCodeAt(0)), pcm = new Int16Array(raw.buffer, 0, raw.length >> 1);
  if (!pcm.length) return;
  const buf = t.ac.createBuffer(1, pcm.length, t.rate), ch = buf.getChannelData(0);
  for (let i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768;
  const node = t.ac.createBufferSource(), at = Math.max(t.ac.currentTime + 0.02, t.until);
  node.buffer = buf; node.connect(t.ac.destination); node.start(at);
  t.until = at + buf.duration;
  t.nodes.add(node);
  node.onended = () => { t.nodes.delete(node); if (!t.nodes.size && !t.over) { t.state = "listen"; vtDraw(t); } };
  if (t.state !== "talk") {
    const lat = (performance.now() - t.lastVoice) / 1000;
    if (t.heard && t.lastVoice && lat > 0.15 && lat < 15) t.lat.push(lat);  // 0.15 dan kam — xonadagi shovqin, javob emas
    t.heard = false; t.state = "talk"; vtDraw(t);
  }
}
function vtEvent(t, e) {
  if (t.over) return;
  if (e.type === "conversation_initiation_metadata") {
    const x = e.conversation_initiation_metadata_event || {}, inRate = pcmRate(x.user_input_audio_format);
    t.conv = x.conversation_id; t.rate = pcmRate(x.agent_output_audio_format);
    if (!inRate || !t.rate) return vtOver(t, "Ovoz formati mos kelmadi");
    vtMic(t, inRate);
    if (t.state === "wait") { t.state = "listen"; vtDraw(t); }
  } else if (e.type === "ping") {
    t.ws.send(JSON.stringify({ type: "pong", event_id: e.ping_event?.event_id }));
  } else if (e.type === "audio") {
    if ((e.audio_event?.event_id ?? 0) > t.cut && e.audio_event?.audio_base_64) vtPlay(t, e.audio_event.audio_base_64);
  } else if (e.type === "interruption") {
    t.cut = e.interruption_event?.event_id ?? t.cut;  // gapi bo'lindi: navbatdagi ovoz o'chiriladi
    t.nodes.forEach((n) => { n.onended = null; n.stop(); });
    t.nodes.clear(); t.until = 0; t.state = "listen"; vtDraw(t);
  } else if (e.type === "user_transcript") {
    const x = e.user_transcription_event?.user_transcript?.trim();
    if (x) { t.heard = true; t.lines.push({ who: "c", x }); vtDraw(t); }
  } else if (e.type === "agent_response") {
    const x = (e.agent_response_event?.agent_response || "").replace(/\[[a-z ]{2,30}\]\s*/g, "").trim();
    if (x) { t.lines.push({ who: "m", x }); vtDraw(t); }
  } else if (e.type === "agent_response_correction") {
    const x = e.agent_response_correction_event?.corrected_agent_response, last = t.lines.findLast((l) => l.who === "m");
    if (x && last) { last.x = x.replace(/\[[a-z ]{2,30}\]\s*/g, "").trim(); vtDraw(t); }
  }
}
function vtFree(t) {
  t.nodes.forEach((n) => { n.onended = null; try { n.stop(); } catch (_) { /* */ } });
  t.mic?.getTracks().forEach((x) => x.stop());
  if (t.ws && t.ws.readyState < 2) { t.ws.onclose = null; t.ws.close(); }
  if (t.ac && t.ac.state !== "closed") t.ac.close();
}
// Suhbat tugadi (tugma, yordamchi xayrlashdi yoki aloqa uzildi): oyna ochiq qoladi, natija ko'rsatiladi
async function vtOver(t, error) {
  if (t.over) return;
  t.over = true; t.error = error || ""; t.checking = !!t.conv && t.lines.some((x) => x.who === "c");
  const left = Math.max(0, t.until - (t.ac?.currentTime || 0));  // oxirgi gapi oxirigacha eshitilsin
  setTimeout(() => vtFree(t), t.ws?.readyState === 3 ? left * 1000 : 0);
  if (VT === t) VT = null;
  vtDraw(t);
  for (let i = 0; t.checking && i < 20; i++) {
    await new Promise((r) => setTimeout(r, 3000));
    if (!document.querySelector("#sheet-root .vt") || VT) return;
    const r = await api("voice/test/" + encodeURIComponent(t.conv)).catch(() => null);
    if (r && !r.wait) { t.result = r; break; }
  }
  t.checking = false;
  if (!VT) vtDraw(t);
}
function vtStop() { if (VT) { const t = VT; VT = null; t.over = true; vtFree(t); } }

// ---- RingCentral bloki (Sozlamalar)
const RC_REDIRECT = "https://apps.ringcentral.com/integration/ringcentral-embeddable/latest/redirect.html";
function rcHtml(q) {
  const line = (cls, t) => `<div class="status-line"><span class="dot ${cls}"></span><div class="grow">${t}</div></div>`;
  const mng = can("calls.map"), on = q.enabled && q.widget;
  const none = q.missing.length === 3 && !q.widget;
  return `<h2 class="sec">IP telefoniya — RingCentral<small>${none ? "ulanmagan" : on && !q.error ? "ulangan" : "qisman ulangan"}</small></h2>
    <section class="card">
      ${line(q.enabled ? "ok" : "bad", q.enabled ? "Qo'ng'iroqlar tarixi: kalitlar yozilgan" : `Qo'ng'iroqlar tarixi: ${q.missing.map((k) => `<code>${k}</code>`).join(", ")} yo'q`)}
      ${line(q.widget ? "ok" : "bad", q.widget ? "Paneldagi telefon oynasi yoqilgan" : `Paneldagi telefon oynasi: <code>RINGCENTRAL_WIDGET_CLIENT_ID</code> yo'q`)}
      ${q.enabled ? line(q.error ? "bad" : q.ok_at ? "ok" : "", q.error ? `<span class="c-bad">${esc(q.error)}</span>` : q.ok_at ? `Oxirgi o'qish: ${esc(fmtDate(q.ok_at, false))} ${fmtTime(q.ok_at)} <span class="tiny">har daqiqada</span>` : "Hali o'qilmagan — bir necha daqiqa kuting yoki «Ulanishni tekshirish» ni bosing") : ""}
      ${q.sandbox ? line("bad", "Sinov muhiti (sandbox) yoqilgan — haqiqiy qo'ng'iroqlar ko'rinmaydi") : ""}
      <div class="tiny">Oxirgi 30 kunda ${q.calls_30d} ta qo'ng'iroq yozildi</div>
      <details class="more" ${none ? "open" : ""}><summary>Qanday ulanadi</summary>
        <div class="tiny" style="margin-top:6px">RingCentral'da <b>ikkita ilova</b> ochiladi (developers.ringcentral.com → Console → <b>Register App</b> → <b>REST API App</b>). Kalitlar faqat serverdagi <code>.env</code> ga yoziladi, chatga emas.</div>
        <ol class="crm-steps"><li><b>1-ilova — tarix va yozuvlar.</b> Auth: <b>JWT auth flow</b>. Kim ishlatadi: <b>Private</b> (faqat o'z hisobingiz). Ruxsatlar: <b>Read Accounts, Read Call Log, Read Call Recording</b>. → <code>RINGCENTRAL_CLIENT_ID</code>, <code>RINGCENTRAL_CLIENT_SECRET</code></li>
          <li>Super Admin sifatida: ismingiz → <b>Credentials</b> → <b>Create JWT</b> → <code>RINGCENTRAL_JWT</code></li>
          <li><b>2-ilova — panel telefoni.</b> Auth: <b>3-legged OAuth</b> → <b>Client-side web app</b>. Redirect URI ikkita: panel uchun va botdagi ilova uchun. Ruxsatlar: Call Control, Edit Message, Edit Presence, Internal Messages, Read Accounts, Read Call Log, Read Call Recording, Read Contacts, Read Messages, Read Presence, RingOut, SMS, VoIP Calling, WebSocket Subscriptions. → <code>RINGCENTRAL_WIDGET_CLIENT_ID</code></li>
          <li>Serverda <code>bash deploy/update.sh</code>, so'ng shu yerda <b>«Ulanishni tekshirish»</b> va pastda foydalanuvchilarni xodimlarga bog'lang.</li></ol>
        ${[["Panel uchun", RC_REDIRECT], ["Botdagi ilova uchun", q.app_redirect]].filter((x) => x[1]).map(([t, v]) => `<div class="tiny" style="margin-top:8px">Redirect URI — ${t}</div>
          <div class="copy"><code>${esc(v)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(v)}" aria-label="Nusxa">${icon("copy", 15)}</button></div>`).join("")}</details>
      <div class="btns"><button class="btn soft sm" data-act="rc-check" ${q.enabled ? "" : "disabled"}>${icon("check", 15)} Ulanishni tekshirish</button>
        <button class="btn soft sm" data-act="rc-sync" ${q.enabled ? "" : "disabled"}>${icon("refresh", 15)} Hozir yangilash</button></div>
    </section>
    ${q.users.length ? `<section class="card"><div class="card-h"><b>RingCentral foydalanuvchilari → xodimlar</b><span class="tiny">qo'ng'iroq kimniki ekanini bilish uchun</span></div>
      <div class="list">${q.users.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.name || x.id)}</div><div class="s">${x.ext ? `ichki raqam ${esc(x.ext)}` : ""}</div></div>
        <select class="input" style="max-width:220px" data-change="rc-map" data-id="${esc(x.id)}" aria-label="Xodim" ${mng ? "" : "disabled"}><option value="">— bog'lanmagan —</option>
          ${q.staff.map((s) => `<option value="${s.id}" ${s.id === x.staff_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select></div>`).join("")}</div></section>` : ""}`;
}

// ---- Quo bloki (Sozlamalar)
function quoHtml(q) {
  const ok = q.api_key && q.webhook_secret;
  const line = (on, t) => `<div class="status-line"><span class="dot ${on ? "ok" : "bad"}"></span>${t}</div>`;
  const ev = q.last_event;
  const canMap = can("calls.map");
  return `<h2 class="sec">IP telefoniya — Quo<small>${ok ? "ulangan" : "ulanmagan"}</small></h2>
    <section class="card">
      ${line(q.api_key, `API kaliti ${q.api_key ? "yozilgan" : "yo'q"} <span class="tiny">QUO_API_KEY</span>`)}
      ${line(q.webhook_secret, `Webhook siri ${q.webhook_secret ? "yozilgan" : "yo'q"} <span class="tiny">QUO_WEBHOOK_SECRET</span>`)}
      ${line(!!ev, ev ? `Oxirgi hodisa: ${esc(ev.type || "")} · ${esc(fmtDate(ev.at, false))} ${fmtTime(ev.at)}` : "Quo'dan hali hodisa kelmagan")}
      <div class="tiny">Oxirgi 30 kunda ${q.calls_30d} ta qo'ng'iroq yozildi</div>
      ${q.webhook_url ? `<div class="field" style="margin:4px 0 0"><label>Webhook manzili (Quo → Settings → Webhooks)</label>
        <div class="copy"><code>${esc(q.webhook_url)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(q.webhook_url)}" aria-label="Nusxa">${icon("copy", 15)}</button></div></div>`
        : `<div class="tiny">Webhook manzili domen (https) ulangach chiqadi: <code>https://domen/webhooks/quo</code></div>`}
      ${ok ? "" : `<details class="more"><summary>Qanday ulanadi</summary><ol class="tiny" style="margin:6px 0 0;padding-left:18px;line-height:1.7">
        <li>Quo → Settings → API → «Generate API key». Kalitni serverdagi <code>.env</code> fayliga yozing: <code>QUO_API_KEY=…</code></li>
        <li>Quo → Settings → Webhooks → «Create webhook»: yuqoridagi manzil, hodisalar: call.completed, call.recording.completed, call.summary.completed, call.transcript.completed.</li>
        <li>Webhook ochilgach «Signing secret» ni <code>.env</code> ga yozing: <code>QUO_WEBHOOK_SECRET=…</code> va botni qayta ishga tushiring.</li>
        <li>Shu yerda «Ulanishni tekshirish» → Quo foydalanuvchilarini xodimlarga bog'lang.</li></ol></details>`}
      <div class="btns"><button class="btn soft sm" data-act="quo-check" ${q.api_key ? "" : "disabled"}>${icon("refresh", 15)} Ulanishni tekshirish</button></div>
    </section>
    ${q.users.length ? `<section class="card"><div class="card-h"><b>Quo foydalanuvchilari → xodimlar</b><span class="tiny">qo'ng'iroq kimniki ekanini bilish uchun</span></div>
      <div class="list">${q.users.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.name || x.id)}</div><div class="s"><code>${esc(x.id)}</code></div></div>
        <select class="input" style="max-width:220px" data-change="quo-map" data-id="${esc(x.id)}" ${canMap ? "" : "disabled"}><option value="">— bog'lanmagan —</option>
          ${q.staff.map((s) => `<option value="${s.id}" ${s.id === x.staff_id ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select></div>`).join("")}</div></section>` : ""}`;
}

// ---- jadval ulash / sozlash oynasi
const syncText = (s) => (s.new || s.duplicate || s.no_phone ? `Yangi lid: ${s.new} · takror: ${s.duplicate}${s.no_phone ? ` · raqamsiz: ${s.no_phone}` : ""}` : s.history ? `Jadval ulandi: ${s.history} ta eski qator statistikaga yozildi` : "Yangi anketa yo'q");
const MAP_ORDER = ["name", "phone", "date", "course", "campaign", "adset", "ad", "form", "platform", "state", "email", "id"];
function mappingHtml(cols, map, labels, p = null) {
  const sel = (f) => `<div class="field"><label>${esc(labels[f] || f)}${["name", "phone"].includes(f) ? " *" : ""}</label><select class="input" data-map="${f}">
    <option value="">— yo'q —</option>${cols.map((c) => `<option ${map[f] === c ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></div>`;
  const miss = (p?.missing || []).filter((f) => f !== "date");
  const multi = (p?.tabs || []).length > 0;
  const scol = [...(multi ? ["tab"] : []), ...["name", "phone", "date", "course", "campaign"].filter((f) => map[f])];
  const slab = (f) => (f === "tab" ? "Varaq" : labels[f]);
  const sample = p?.sample?.length ? `<div class="table-wrap" style="border:1px solid var(--line);border-radius:var(--r-md)"><table class="tbl sample"><thead><tr>${scol.map((f) => `<th>${esc(slab(f))}</th>`).join("")}</tr></thead>
    <tbody>${p.sample.map((r) => `<tr>${scol.map((f) => `<td>${esc(r[f] || "")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : "";
  return `${p ? `<div class="status-line" style="margin:4px 0"><span class="dot ok"></span>Jadval ochildi: ${p.rows} qator, ${cols.length} ustun${multi ? `, ${p.tabs.filter((t) => t.ok).length} ta varaq` : ""}</div>` : ""}
    ${multi ? `${feedTabs(p.tabs)}<div class="tiny" style="margin:2px 0 6px">Hamma varaqlar o'qiladi; keyin qo'shilgan yangi varaq ham o'zi topiladi.</div>` : ""}
    ${miss.length ? `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow tiny">Topilmadi: <b>${miss.map((f) => esc(labels[f])).join(", ")}</b>. Quyida qaysi ustun ekanini tanlang.</div></div>` : ""}
    ${sample ? `<div class="tiny" style="margin:6px 0 4px">Oxirgi anketalar</div>${sample}` : ""}
    <details class="more" ${miss.length || !p ? "open" : ""} style="margin-top:8px"><summary>Ustunlar moslashuvi</summary><div class="map-grid" style="margin-top:8px">${MAP_ORDER.filter((f) => labels[f]).map(sel).join("")}</div></details>`;
}
function feedSheet(f) {
  const srcs = S.data.marketing?.source_order || S.data.feeds?.sources || [];
  const cur = f?.source || "Instagram";
  const opts = [...new Set([cur, ...srcs])];
  S.sel.fdAuto = f ? f.mapping : null;
  openSheet(`<h3>${f ? "Jadvalni sozlash" : "Lidlar jadvalini ulash"}</h3>
    <div class="muted">${f ? (f.all_tabs ? "Jadvalning hamma varaqlari o'qiladi (Meta formalari, sayt «Landing» formasi …). Keyin qo'shilgan varaqdagi oxirgi 14 kunlik anketalar ham lid bo'ladi." : "Havolada bitta varaq tanlangan (#gid=…) — faqat o'sha varaq o'qiladi. Hammasini o'qish uchun havoladan #gid=… qismini olib tashlang.")
      : "Targetolog bergan Google Sheets havolasi. Jadvalda «Ulashish → Havolaga ega har kim → Ko'ruvchi» bo'lishi kerak. Hamma varaqlar (Meta formalari, sayt «Landing» formasi) o'qiladi. Excel yoki CSV havolasi ham bo'ladi."}</div>
    <div class="field"><label for="fd-url">Havola</label><div class="row" style="gap:8px"><input class="input" id="fd-url" inputmode="url" placeholder="https://docs.google.com/spreadsheets/d/…" value="${esc(f?.url || "")}">
      <button class="btn soft" data-act="feed-preview">${f ? "Tekshirish" : "Ochish"}</button></div></div>
    <div class="grid2"><div class="field"><label for="fd-title">Nomi</label><input class="input" id="fd-title" placeholder="Instagram — dekabr kampaniyasi" value="${esc(f?.title || "")}"></div>
      <div class="field"><label for="fd-src">Manba</label><input class="input" id="fd-src" list="fd-src-l" value="${esc(cur)}" placeholder="Instagram"><datalist id="fd-src-l">${opts.map((x) => `<option value="${esc(x)}">`).join("")}</datalist></div></div>
    ${f ? `<label class="check"><input type="checkbox" id="fd-on" ${f.enabled ? "checked" : ""}><span>Faol — har 5 daqiqada yangi anketalarni olib turadi</span></label>`
      : `<label class="check"><input type="checkbox" id="fd-old"><span>Jadvaldagi hozirgi qatorlarni ham lid qilish<div class="tiny">Belgilanmasa — faqat bundan keyin kelgan anketalar lid bo'ladi, eskilari faqat statistikaga yoziladi</div></span></label>`}
    <div id="fd-prev">${f && f.columns.length ? mappingHtml(f.columns, f.mapping, S.data.feeds?.labels || FEED_LABELS) : ""}</div>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} ${f ? "Saqlash" : "Ulash"}</button>
    ${f ? `<button class="btn plain block" data-act="feed-delete" data-id="${f.id}" style="color:var(--bad)">${icon("trash", 16)} Jadvalni uzish</button>` : ""}`,
  (root) => root.querySelector(".sheet").classList.add("wide"));
  S.sheetSubmit = async () => {
    const body = { url: $("#fd-url").value.trim(), title: $("#fd-title").value.trim(), source: $("#fd-src").value };
    if (!body.url) return toast("Havolani kiriting");
    const sels = [...document.querySelectorAll("#fd-prev [data-map]")];
    if (sels.length) {
      const auto = S.sel.fdAuto || {};
      const m = { ...(f?.manual || {}) };
      sels.forEach((x) => { if (x.value !== (auto[x.dataset.map] || "")) m[x.dataset.map] = x.value; });
      body.mapping = m;
    }
    if (f) body.enabled = $("#fd-on").checked; else body.import_existing = $("#fd-old").checked;
    const r = await run(() => api(f ? `leadfeeds/${f.id}` : "leadfeeds", { method: "POST", body }));
    if (!r) return;
    closeSheet();
    toast(r.sync ? (r.sync.ok ? syncText(r.sync) : "Saqlandi, lekin jadval ochilmadi: " + (r.sync.error || "")) : "Saqlandi", r.sync && !r.sync.ok ? "bad" : "ok");
    load(S.tab, true);
  };
}
// ---- reklama havolasi: yaratish va sozlash
function adlSheet(l) {
  const A = S.data.feeds?.ad || {};
  const opts = [...new Set([l?.source || "Instagram", "Instagram", "Facebook", ...(A.sources || [])])];
  openSheet(`<h3>${l ? "Reklama havolasi" : "Yangi reklama havolasi"}</h3>
    <div class="muted">${l ? "" : "Instagram/Facebook reklamasidagi tugma shu havolaga ulanadi — odam bosishi bilan botga o'tadi."}</div>
    ${l ? `<div class="field"><label>Reklamaga qo'yiladigan havola</label>${copyRow(adUrl(l))}</div>` : ""}
    <div class="grid2"><div class="field"><label for="al-title">Nomi</label><input class="input" id="al-title" placeholder="Instagram — dekabr" value="${esc(l?.title || "")}"></div>
      <div class="field"><label for="al-src">Manba</label><input class="input" id="al-src" list="al-src-l" value="${esc(l?.source || "Instagram")}"><datalist id="al-src-l">${opts.map((x) => `<option value="${esc(x)}">`).join("")}</datalist>
        <div class="tiny">Instagram yoki Facebook bo'lsa — qaysi biridan bosilgani Meta parametridan o'zi aniqlanadi</div></div></div>
    <details class="more" ${l?.campaign || l?.ad ? "open" : ""}><summary>Kampaniya (ixtiyoriy)</summary>
      <div class="tiny" style="margin:6px 0">URL parametrlari qo'yilgan bo'lsa, bular Meta'dan o'zi keladi. Faqat parametrsiz (t.me) havola uchun yozing.</div>
      <div class="field"><label for="al-camp">Kampaniya</label><input class="input" id="al-camp" value="${esc(l?.campaign || "")}"></div>
      <div class="grid2"><div class="field"><label for="al-set">Reklama to'plami</label><input class="input" id="al-set" value="${esc(l?.adset || "")}"></div>
        <div class="field"><label for="al-ad">Reklama</label><input class="input" id="al-ad" value="${esc(l?.ad || "")}"></div></div></details>
    ${l ? `<label class="check"><input type="checkbox" id="al-on" ${l.active ? "checked" : ""}><span>Faol<div class="tiny">O'chirilsa — havola «Havola topilmadi» deydi, statistika qoladi</div></span></label>
      ${l.go_url ? `<div class="field"><label>To'g'ridan-to'g'ri Telegram havolasi (bio, stories, DM uchun)</label>${copyRow(l.tg_url)}</div>` : ""}` : ""}
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} ${l ? "Saqlash" : "Havola yaratish"}</button>`);
  S.sheetSubmit = async () => {
    const body = { title: $("#al-title").value.trim(), source: $("#al-src").value.trim(), campaign: $("#al-camp").value.trim(), adset: $("#al-set").value.trim(), ad: $("#al-ad").value.trim() };
    if (l) body.active = $("#al-on").checked;
    const r = await run(() => api(l ? `adlinks/${l.id}` : "adlinks", { method: "POST", body }));
    if (!r) return;
    if (l) { closeSheet(); toast("Saqlandi"); load(S.tab, true); return; }
    load(S.tab, true);
    openSheet(`<h3>✅ Havola tayyor</h3>
      <div class="field"><label>${r.go_url ? "Meta Ads → Website URL" : "Reklama tugmasiga qo'yiladigan havola"}</label>${copyRow(r.go_url || r.tg_url)}</div>
      ${r.go_url ? `<div class="field"><label>Meta Ads → URL parameters</label>${copyRow(A.url_params || "")}<div class="tiny">Shu bilan Instagram/Facebook, kampaniya, to'plam va reklama nomi o'zi yoziladi</div></div>
        <div class="field"><label>Telegram havolasi (bio, stories, DM uchun)</label>${copyRow(r.tg_url)}</div>` : ""}
      <div class="tiny">Tekshirish: havolani o'zingiz oching — bot «✅ Reklama havolasi ishlayapti» deydi.</div>
      <button class="btn primary block" data-act="close-sheet">Tayyor</button>`);
  };
}

// ---- botdagi anketa savollari muharriri
function bfRead() {
  return [...document.querySelectorAll("#bf-qs .bf-q")].map((el) => ({
    text: el.querySelector("[data-k=text]").value.trim(), type: el.querySelector("[data-k=type]").value,
    field: el.querySelector("[data-k=field]").value,
    options: el.querySelector("[data-k=opts]").value.split("\n").map((x) => x.trim()).filter(Boolean),
  }));
}
function bfDraw() {
  const A = S.data.feeds?.ad || {}, qs = S.sel.bf;
  const fld = Object.entries(A.fields || {});
  $("#bf-qs").innerHTML = qs.map((q, i) => `<div class="bf-q card flat">
    <div class="between"><b>${i + 1}-savol</b><div class="btns tight">
      <button class="btn plain sm" data-act="bf-move" data-i="${i}" data-d="-1" ${i ? "" : "disabled"} aria-label="Yuqoriga">↑</button>
      <button class="btn plain sm" data-act="bf-move" data-i="${i}" data-d="1" ${i < qs.length - 1 ? "" : "disabled"} aria-label="Pastga">↓</button>
      <button class="btn plain sm" data-act="bf-del" data-i="${i}" aria-label="O'chirish" style="color:var(--bad)">${icon("trash", 15)}</button></div></div>
    <div class="field"><input class="input" data-k="text" maxlength="300" placeholder="Savol matni" value="${esc(q.text || "")}"></div>
    <div class="grid2"><div class="field"><label>Javob turi</label><select class="input" data-k="type" data-change="bf-type">${Object.entries(BF_TYPES).map(([k, n]) => `<option value="${k}" ${q.type === k ? "selected" : ""}>${n}</option>`).join("")}</select></div>
      <div class="field" ${q.type === "course" ? "hidden" : ""}><label>Lid kartasida qaysi maydonga</label><select class="input" data-k="field">${fld.filter(([k]) => k !== "course").map(([k, n]) => `<option value="${k}" ${q.field === k ? "selected" : ""}>${k ? esc(n) : "— faqat anketada —"}</option>`).join("")}</select></div></div>
    <div class="field" ${q.type === "choice" ? "" : "hidden"}><label>Variantlar — har biri yangi qatorda (2–8 ta, har biri 40 belgigacha)</label>
      <textarea class="input" data-k="opts" rows="4" style="min-height:0">${esc((q.options || []).join("\n"))}</textarea></div>
    ${q.type === "course" ? `<div class="tiny">Variantlar — faol kurslar: ${esc((A.courses || []).join(", ") || "kurs yo'q")}</div>` : ""}
    ${q.type === "text" ? `<div class="tiny">Odam javobni yozib yuboradi.${q.field === "state" ? " Shtat nomi yoki qisqartmasi (NY, Texas) tushunib olinadi, vaqt zonasi ham qo'yiladi." : ""}</div>` : ""}
  </div>`).join("") || `<div class="tiny">Savol yo'q — odam raqam berishi bilan lid bo'ladi.</div>`;
  $("#bf-add").disabled = qs.length >= 8;
}
function bfSheet() {
  const A = S.data.feeds?.ad || {};
  S.sel.bf = (A.form || []).map((q) => ({ ...q, options: [...(q.options || [])] }));
  openSheet(`<h3>Botdagi anketa</h3>
    <div class="muted">Raqam olingandan keyin bot shu savollarni ketma-ket beradi. Tugmali savollar tezroq to'ldiriladi — iloji boricha variant bering. 8 tagacha savol.</div>
    <div id="bf-qs" style="display:flex;flex-direction:column;gap:10px;margin:10px 0"></div>
    <button class="btn soft block" id="bf-add" data-act="bf-add">${icon("plus", 16)} Savol qo'shish</button>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`,
  (root) => root.querySelector(".sheet").classList.add("wide"));
  bfDraw();
  S.sheetSubmit = async () => {
    const qs = bfRead();
    const bad = qs.findIndex((q) => !q.text);
    if (bad >= 0) return toast(`${bad + 1}-savol matnini yozing`);
    const r = await run(() => api("botform", { method: "POST", body: { questions: qs } }));
    if (!r) return;
    closeSheet(); toast("Anketa saqlandi"); load(S.tab, true);
  };
}

const FEED_LABELS = { name: "Ism", phone: "Telefon", date: "Sana", campaign: "Kampaniya", adset: "Reklama to'plami", ad: "Reklama", form: "Forma", platform: "Platforma", state: "Shtat", email: "Email", course: "Kurs", id: "Lid ID" };

SCREENS.complaints = {
  load: () => api("complaints"),
  view(d) {
    const f = S.filter.cmp || "open";
    const list = d.items.filter((x) => f === "all" || x.status === f);
    const cnt = (k) => d.items.filter((x) => k === "all" || x.status === k).length;
    const L = ltList("cmp", list, { search: (x) => `${x.student} ${x.text} ${x.note || ""} #${x.id}`, ph: "O'quvchi, matn yoki #raqam…",
      filters: [{ k: "by", label: "Hal qilgan", get: (x) => x.resolved_by }],
      sorts: [["new", "Yangilari tepada", (x) => x.created_at, -1], ["old", "Eng uzoq kutgani", (x) => x.created_at, 1], ["name", "O'quvchi: A–Z", (x) => x.student, 1]] });
    return `<div class="tiny" style="margin-bottom:6px">Shikoyatlar faqat Axmadali va Umidaga tushadi — administrator va boshqalar ko'rmaydi.</div>
    <div class="chips">${[["open", "Ochiq"], ["resolved", "Hal qilingan"], ["all", "Hammasi"]].map(([k, n]) => `<button class="chip" data-act="filter" data-k="cmp" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt(k)}</span></button>`).join("")}</div>
    ${L.bar}${L.rows.length ? `<div class="cards">${L.rows.map((x) => `<article class="card task ${x.status === "open" ? "red" : ""}">
      <div class="head"><span class="dot"></span><div class="title">${esc(x.student)} <span class="tiny">#${x.id} · ${esc(fmtDate(x.created_at, false))} ${fmtTime(x.created_at)}</span></div></div>
      <div class="body">${esc(x.text)}</div>
      ${x.note ? `<div class="tiny">${icon("check", 13)} ${esc(x.resolved_by || "")}: ${esc(x.note)}</div>` : ""}
      <div class="btns"><button class="btn plain sm" data-act="st-open" data-id="${x.student_id}">${icon("users", 16)} O'quvchi</button>
        <button class="btn plain sm" data-act="cv-open" data-id="${x.student_id}">${icon("msg", 16)} Yozishmalar</button>
        ${x.status === "open" ? `<button class="btn ok sm" data-act="cmp-resolve" data-id="${x.id}">${icon("check", 16)} Hal qilindi</button>` : ""}</div></article>`).join("")}</div>`
      : ltNone(L, `<div class="card">${empty("msg", f === "open" ? "Ochiq shikoyat yo'q" : "Shikoyat yo'q")}</div>`)}`;
  },
};

// Materiallar himoyasi jurnali (rahbar): kim qaysi materialni qachon ochgani, darsdan tashqari ko'rishlar, skrinshotga urinishlar
SCREENS.protect = {
  load: () => api(`protect/journal?days=${S.filter.pjDays || 7}&only=${S.filter.pjOnly || ""}`),
  view(d) {
    const only = S.filter.pjOnly || "", days = String(S.filter.pjDays || 7);
    const EV = { view: ["eye", "", "ochdi"], shot: ["alert", "bad", "skrinshotga urindi"], print: ["file", "bad", "chop etishga urindi"] };
    const chip = (k, v, n) => `<button class="chip" data-act="pj-filter" data-k="${k}" data-v="${v}" aria-pressed="${(k === "pjOnly" ? only : days) === v}">${n}</button>`;
    const intro = `<details class="note"><summary>${icon("lock", 17)}<span><b>Yuklab olish faqat Rahbarda</b> — qolganlar materiallarni faqat ilovada ko'radi.</span><span class="lnk">Batafsil</span></summary>
      <div class="tiny">O'qituvchi kurs va kutubxona materiallarini faqat dars vaqtida ochadi (darsdan 20 daqiqa oldin va dars davomida). Nusxalash va chop etish yopiq; ekranda ism, ID va vaqt belgisi turadi — Zoom/Meet'da ekran ulashilsa yoki yozib olinsa ham kim tarqatgani ko'rinadi.
      Brauzer telefon kamerasi yoki tizim skrinshotini 100% to'sa olmaydi, shuning uchun shu jurnal: darsdan tashqari ko'rishlar va skrinshot tugmasini bosishlar shu yerda. Himoyani Sozlamalar → «Boshqa» → «Materiallar himoyasi» bilan o'chirish mumkin.</div></details>`;
    const filters = `<div class="filters"><div class="chips">${chip("pjOnly", "", "Hammasi")}${chip("pjOnly", "outside", "Darsdan tashqari")}${chip("pjOnly", "shot", "Skrinshot / chop etish")}</div><span class="grow"></span>
      <div class="seg inline">${chip("pjDays", "1", "Bugun")}${chip("pjDays", "7", "7 kun")}${chip("pjDays", "30", "30 kun")}</div></div>`.replace(/(<div class="seg inline">.*?<\/div>)/s, (m) => m.replaceAll('class="chip" ', ""));
    const people = !d.summary.length ? "" : !S.wide ? `<div class="card"><div class="list">${d.summary.map((p) => `<div class="item${p.role === "student" ? " click" : ""}"${p.role === "student" ? ` data-act="st-open" data-id="${p.id}"` : ""}><div class="avatar xs">${esc(initials(p.name))}</div>
      <div class="grow"><div class="t">${esc(p.name)}</div><div class="s">${esc(ROLE_NAMES[p.role] || p.role)} · ${p.views} marta ochgan</div>
      ${p.outside || p.shots ? `<div class="row wrap" style="gap:6px;margin-top:4px">${p.outside ? pill("warn", `darsdan tashqari ${p.outside}`) : ""}${p.shots ? pill("bad", `skrinshot ${p.shots}`) : ""}</div>` : ""}</div></div>`).join("")}</div></div>` : table(["Kim", ["Ochgan", "num"], ["Darsdan tashqari", "num"], ["Skrinshot", "num"]], d.summary.map((p) => `<tr${p.role === "student" ? ` class="click" data-act="st-open" data-id="${p.id}"` : ""}>
      <td><b>${esc(p.name)}</b> <span class="tiny">${esc(ROLE_NAMES[p.role] || p.role)} · #${p.id}</span></td><td class="num">${p.views}</td>
      <td class="num">${p.outside ? pill("warn", p.outside) : "0"}</td><td class="num">${p.shots ? pill("bad", p.shots) : "0"}</td></tr>`));
    const rows = d.items.map((x) => {
      const [ic, cls, verb] = EV[x.event] || EV.view;
      const flag = x.event === "view" && !x.in_lesson ? "warn" : cls;
      return `<div class="pj-row"><span class="pj-ic ${flag}">${icon(ic, 16)}</span><div class="grow"><b>${esc(x.user.name)}</b> <span class="tiny">${esc(ROLE_NAMES[x.user.role] || x.user.role)}</span>
        <div>${esc(verb)}: ${esc(x.title || "—")}</div>
        <div class="tiny">${esc(fmtDate(x.at, false))} ${fmtTime(x.at)} · ${x.in_lesson ? "dars vaqtida" : "darsdan tashqari"}</div></div></div>`;
    }).join("");
    return `${intro}${filters}${people ? `<h2 class="sec">Kim qancha</h2>${people}` : ""}
      <h2 class="sec">Jurnal <small>${d.items.length}</small></h2>
      ${rows ? `<div class="card">${rows}</div>` : `<div class="card">${empty("lock", "Hozircha yozuv yo'q", "O'qituvchi yoki o'quvchi himoyalangan materialni ochganda shu yerda ko'rinadi")}</div>`}`;
  },
};

SCREENS.convos = {
  load: () => api("conversations?q=" + encodeURIComponent(S.filter.cvq || "")),
  view(d) {
    const ago = (x, n) => x.last_at && Date.now() - new Date(x.last_at).getTime() < n * 864e5;
    const L = ltList("cv", d.items, {
      filters: [{ k: "fl", label: "Belgi", opts: [["1", "Kontakt almashgan"], ["0", "Belgilanmagan"]], test: (x, v) => (v === "1") === !!x.flagged },
        { k: "at", label: "Oxirgi xabar", opts: [["1", "Oxirgi 24 soat"], ["7", "7 kun"], ["30", "30 kun"]], test: (x, v) => ago(x, +v) }],
      sorts: [["at", "Oxirgi xabar", (x) => x.last_at, -1], ["n", "Xabarlari ko'pi", (x) => x.messages, -1], ["name", "Ism: A–Z", (x) => x.name, 1]] });
    return `<div class="tiny" style="margin-bottom:6px">O'quvchining o'qituvchi bilan yozishmasi, murojaatlari, video dars chati va dars yozuvlari. Har bir ochilish jurnalga yoziladi.</div>
    <input class="input" id="cv-q" type="search" placeholder="O'quvchi ismi…" value="${esc(S.filter.cvq || "")}" data-input="cv-search">
    ${L.bar}${L.rows.length ? `<div class="card"><div class="list">${L.rows.map((x) => `<div class="item click" data-act="cv-open" data-id="${x.id}"><div class="avatar xs">${esc(initials(x.name))}</div>
      <div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${x.messages} xabar${x.last_at ? " · " + esc(fmtDate(x.last_at, false)) + " " + fmtTime(x.last_at) : ""}</div></div>
      ${x.flagged ? pill("bad", "kontakt") : ""}${icon("eye", 18)}</div>`).join("")}</div></div>`
      : ltNone(L, `<div class="card">${empty("msg", "Yozishma topilmadi")}</div>`)}`;
  },
};

const CV_CH = { teacher: ["O'qituvchi bilan", "brand"], support: ["Murojaat", "gold"], room: ["Video dars chati", "violet"] };
async function cvOpen(id) {
  const d = await run(() => api(`conversations/${id}`));
  if (!d) return;
  const me = d.student.name;
  openSheet(`<h3>${icon("msg", 20)} ${esc(me)}</h3><div class="tiny">Ko'rganingiz jurnalga yozildi.</div>
    ${d.recordings.length ? `<div class="card flat"><b>${icon("video", 16)} Dars yozuvlari</b>${d.recordings.map((r) => `<div class="between"><span>${esc(r.lesson)} · ${r.kind === "trial" ? "sinov" : "dars"} · ${Math.round(r.duration / 60)} daq</span>
      <button class="btn soft sm" data-act="open-url" data-url="${esc(r.url)}">${icon("play", 14)}</button></div>`).join("")}</div>` : ""}
    <div class="chat-log" style="max-height:55vh;overflow:auto;display:flex;flex-direction:column;gap:6px">${d.items.length ? d.items.map((m) => {
      const mine = m.role === "student";
      return `<div class="card flat" style="padding:8px 10px;${mine ? "" : "background:var(--brand-soft)"}">
        <div class="between"><b class="tiny">${esc(m.from)}</b>${pill(CV_CH[m.channel][1], CV_CH[m.channel][0])}</div>
        <div style="white-space:pre-wrap;word-break:break-word">${esc(m.text)}</div>
        <div class="tiny">${esc(fmtDate(m.at, false))} ${fmtTime(m.at)}${m.lesson ? " · dars " + esc(m.lesson) : ""}${m.masked ? " · kontakt yashirildi" : ""}${m.flagged ? " · belgilangan" : ""}</div></div>`;
    }).join("") : empty("msg", "Yozishma yo'q")}</div>
    ${d.tickets.length ? `<div class="tiny">Murojaatlar: ${d.tickets.map((x) => `#${x.id} (${esc(x.status)})`).join(", ")}</div>` : ""}`);
}

SCREENS.texts = {
  load: () => api("texts"),
  view(d) {
    const lang = S.filter.txlang || "uz";
    const f = S.filter.tx || (d.pending ? "pending" : "all");
    const q = (S.filter.txq || "").toLowerCase();
    const rows = d.items.filter((x) => !x.locked && x.lang === lang && (f === "all" || (f === "pending" && x.pending_id) || (f === "changed" && x.active))
      && (!q || x.key.toLowerCase().includes(q) || x.default.toLowerCase().includes(q) || (x.active || "").toLowerCase().includes(q)));
    const cnt = (k) => d.items.filter((x) => !x.locked && x.lang === lang && (k === "all" || (k === "pending" && x.pending_id) || (k === "changed" && x.active))).length;
    return `<div class="note">${icon("pen", 16)}<span>${d.can_approve ? "Siz o'zgartirgan matn darhol kuchga kiradi. Umida o'zgartirganlarini shu yerda tasdiqlaysiz." : "O'zgartirganingiz Axmadali tasdiqlagach kuchga kiradi. Narx va chegirma matnlarini faqat Axmadali o'zgartiradi."} {…} — bot o'zi qo'yadigan qiymatlar (ism, summa), ularni o'chirmang.</span></div>
    <div class="filters"><input class="input q" id="tx-q" type="search" placeholder="Matn yoki kalit…" value="${esc(S.filter.txq || "")}" data-input="tx-search"><div class="seg inline">${[["uz", "O'zbekcha"], ["ru", "Русский"], ["en", "English"]].map(([k, n]) => `<button data-act="filter" data-k="txlang" data-v="${k}" aria-pressed="${lang === k}">${n}</button>`).join("")}</div></div>
    <div class="chips">${[["pending", "Tasdiq kutmoqda"], ["changed", "O'zgartirilgan"], ["all", "Hammasi"]].map(([k, n]) => `<button class="chip" data-act="filter" data-k="tx" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt(k)}</span></button>`).join("")}</div>
    ${rows.length ? `<div class="cards">${rows.map((x) => `<article class="card">
      <div class="between"><code class="tiny">${esc(x.key)}</code><span class="row" style="gap:6px">${x.price ? pill("gold", "narx") : ""}${x.active ? pill("ok", "o'zgartirilgan") : ""}${x.can_edit ? `<button class="btn soft xs" data-act="tx-edit" data-k="${esc(x.key)}" data-l="${x.lang}">${icon("pen", 14)} Tahrirlash</button>` : ""}</span></div>
      <div class="tx-b">${esc(x.active || x.default)}</div>
      ${x.pending ? `<div class="banner" style="margin-top:6px"><div class="grow"><b class="tiny">Tasdiq kutmoqda:</b><div style="white-space:pre-wrap">${esc(x.pending)}</div></div></div>` : ""}
      ${x.pending_id && d.can_approve ? `<div class="btns tight"><button class="btn ok sm" data-act="tx-decide" data-id="${x.pending_id}" data-v="1">${icon("check", 16)} Tasdiqlash</button><button class="btn bad sm" data-act="tx-decide" data-id="${x.pending_id}" data-v="0">Rad</button></div>` : ""}</article>`).join("")}</div>`
      : `<div class="card">${empty("pen", f === "pending" ? "Tasdiq kutayotgan matn yo'q" : "Topilmadi")}</div>`}`;
  },
};

// ================================================================== MASHQ VA MATERIALLAR
const EX_TYPES = { choice: "Test", short: "Qisqa javob", text: "Yozma", audio: "Ovozli javob", file: "Fayl / rasm" };
const EX_ST = { draft: ["Qoralama", "grey"], published: ["E'lon qilingan", "ok"], closed: ["Yopiq", "violet"] };
// O'quvchida: Kurslar (darslik) · Mashqlar (o'qituvchi bergan) · Materiallar
const studySeg = (d) => {
  const ok = d.lms ? ["lms", "ex", "mat"] : ["ex", "mat"];
  if (ok.includes(S.filter.study)) return S.filter.study;
  return d.lms && (d.lms.courses.length || !d.ex.exercises.length) ? "lms" : "ex";
};
SCREENS.study = {
  load: async () => {
    const student = S.me.user.role === "student";
    const mine = student || S.me.user.role === "teacher";
    const [ex, mat, lms] = await Promise.all([mine || can("exercises.view") ? api("exercises") : null, mine || can("materials.view") ? api("materials") : null, student ? api("lms/home").catch(() => null) : null]);
    return { ex, mat, lms };
  },
  prime: (d) => {
    const seg = studySeg(d);
    return seg === "lms" ? null : seg === "ex" ? (d.ex.can_create ? { act: "ex-new", label: "Mashq yaratish" } : null) : SCREENS.materials.prime(d.mat);
  },
  view(d) {
    const seg = studySeg(d);
    const student = S.me.user.role === "student";
    const segs = [...(d.lms ? [["lms", t("lms_courses")]] : []), ...(d.ex ? [["ex", student ? t("tab_exercises") : "Mashqlar"]] : []), ...(d.mat ? [["mat", t("tab_materials")]] : [])];
    const tabs = `<div class="seg" style="margin-bottom:4px">${segs.map(([k, n]) =>
      `<button data-act="filter" data-k="study" data-v="${k}" aria-pressed="${seg === k}">${esc(n)}</button>`).join("")}</div>`;
    return tabs + (seg === "lms" ? lmsStudentHome(d.lms) : seg === "mat" ? SCREENS.materials.view(d.mat) : exList(d.ex));
  },
};

function exList(d) {
  const student = S.me.user.role === "student";
  if (!d.exercises.length) {
    return `<div class="card">${empty("pen", student ? "Hozircha mashq yo'q" : "Mashq yo'q", student ? "O'qituvchi mashq berganda shu yerda chiqadi" : "Pastdagi «+» bilan test, yozma yoki ovozli mashq yarating")}</div>`;
  }
  const mineSt = (m) => (!m ? pill("brand", "Yangi") : m.status === "graded" ? pill("ok", `${m.score}/${m.max_score}`) : m.status === "returned" ? pill("bad", "Qayta bajaring") : pill("gold", "Tekshirilmoqda"));
  return `<div class="card"><div class="list">${d.exercises.map((x) => {
    const late = x.due_at && new Date(x.due_at).getTime() < Date.now() && (!x.mine || x.mine.status === "returned");
    const sub = student ? [x.author, x.due_at ? "muddat " + fmtDate(x.due_at, false) + " " + fmtTime(x.due_at) : "", `${x.count} savol`].filter(Boolean).join(" · ")
      : [x.student ? "→ " + x.student : "→ hamma o'quvchilar", `${x.count} savol · ${x.max_score} ball`, x.stats ? `${x.stats.submitted}/${x.stats.assigned} topshirdi` : "",
        x.stats && x.stats.to_grade ? `${x.stats.to_grade} tekshiruvda` : "", x.stats && x.stats.avg !== null ? `o'rtacha ${x.stats.avg}` : ""].filter(Boolean).join(" · ");
    return `<div class="item click" data-act="${student ? "ex-open" : "ex-manage"}" data-id="${x.id}"><div class="ic mat-ic">${icon("pen", 18)}</div>
      <div class="grow"><div class="t">${esc(x.title)}</div><div class="s">${esc(sub)}</div>${x.material ? `<div class="s ex-matline" style="--mc:${matT(x.material).c}">${icon(matT(x.material).ic, 13)} ${esc(x.material.title)}</div>` : ""}</div>
      <div style="display:flex;flex-direction:column;gap:4px;align-items:flex-end">${student ? mineSt(x.mine) : pill(EX_ST[x.status][1], EX_ST[x.status][0])}${late ? pill("bad", "muddat o'tdi") : ""}</div></div>`;
  }).join("")}</div></div>`;
}

// Auth bilan faylni olib, brauzer URL ga aylantirish (audio/rasm ko'rish uchun)
async function authBlobUrl(path) {
  const auth = PANEL ? { "X-Lisan-Panel": "1" } : { Authorization: "tma " + INIT_DATA };
  const res = await fetch("/app/api/" + path, { credentials: "same-origin", headers: auth });
  if (!res.ok) throw new Error("Fayl ochilmadi");
  return URL.createObjectURL(await res.blob());
}

// ---------------------------------------------------------------- o'quvchi: mashqni bajarish
async function exOpen(id) {
  const d = await run(() => api(`exercises/${id}`));
  if (!d) return;
  const mine = d.mine;
  const head = `<h3>${esc(d.title)}</h3><div class="tiny">${esc([d.author, `${d.max_score} ball`, d.due_at ? "muddat " + fmtDate(d.due_at, false) + " " + fmtTime(d.due_at) : ""].filter(Boolean).join(" · "))}</div>
    ${d.instructions ? `<div class="card flat" style="white-space:pre-wrap">${esc(d.instructions)}</div>` : ""}${d.material ? `<section class="ex-mat"><div class="ex-mat-h">${icon(matT(d.material).ic, 15)} ${esc(t("mat_material"))}: <b>${esc(d.material.title)}</b></div>
      ${matViewer(d.material)}<div class="btns">${matActions({ ...d.material, can_delete: false })}</div></section>` : ""}`;
  if (mine && mine.status !== "returned") {
    const res = d.questions.map((q, i) => {
      const a = mine.answers?.[q.id];
      const ok = mine.marks?.[q.id];
      const shown = q.type === "choice" ? (q.options[a] ?? "—") : (a && a.file) ? `fayl: ${a.name}` : (a ?? "—");
      const verdict = q.type in { choice: 1, short: 1 } ? (mine.status === "graded" ? (ok ? pill("ok", `+${q.points}`) : pill("bad", "0")) : "")
        : mine.status === "graded" ? pill("brand", `${mine.manual?.[q.id] ?? 0}/${q.points}`) : pill("gold", "tekshirilmoqda");
      const right = mine.status === "graded" && !ok && q.type === "choice" ? `<div class="tiny" style="color:var(--ok)">To'g'ri: ${esc(q.options[q.answer])}</div>`
        : mine.status === "graded" && !ok && q.type === "short" ? `<div class="tiny" style="color:var(--ok)">To'g'ri: ${esc((q.accept || []).join(" / "))}</div>` : "";
      return `<div class="card flat"><div class="between"><b>${i + 1}. ${esc(q.prompt)}</b>${verdict}</div><div style="white-space:pre-wrap">${esc(String(shown))}</div>${right}</div>`;
    }).join("");
    return openSheet(`${head}<div class="banner ${mine.status === "graded" ? "ok" : ""}"><span>${icon(mine.status === "graded" ? "check" : "clock", 18)}</span><div class="grow">${mine.status === "graded"
      ? `<b>Natija: ${mine.score}/${mine.max_score}</b>` : `<b>Topshirildi</b> — o'qituvchi tekshirmoqda (test qismi: ${mine.auto_score})`}${mine.comment ? `<div class="tiny">O'qituvchi izohi: ${esc(mine.comment)}</div>` : ""}</div></div>${res}`);
  }
  S.sel.exAns = {};
  S.sel.exRec = {};
  S.sel.exQ = d.questions;
  const prev = mine?.answers || {};
  const qhtml = d.questions.map((q, i) => {
    const label = `<div class="between"><b>${i + 1}. ${esc(q.prompt)}</b><span class="tiny">${q.points} ball</span></div>`;
    if (q.type === "choice") {
      if (prev[q.id] !== undefined) S.sel.exAns[q.id] = prev[q.id];
      return `<div class="card flat">${label}<div class="opts" data-qid="${q.id}">${q.options.map((o, k) => `<button class="method" data-act="ex-pick" data-q="${q.id}" data-v="${k}" aria-pressed="${prev[q.id] === k}">${esc(o)}</button>`).join("")}</div></div>`;
    }
    if (q.type === "short") return `<div class="card flat">${label}<input class="input" data-exa="${q.id}" value="${esc(prev[q.id] ?? "")}" autocomplete="off"></div>`;
    if (q.type === "text") return `<div class="card flat">${label}<textarea class="input" data-exa="${q.id}" rows="5" placeholder="Javobingizni yozing…">${esc(prev[q.id] ?? "")}</textarea></div>`;
    if (q.type === "audio") return `<div class="card flat">${label}<div class="rec" id="rec-${q.id}">${recUi(q.id, prev[q.id])}</div></div>`;
    return `<div class="card flat">${label}${prev[q.id]?.file ? `<div class="tiny">Avvalgi fayl: ${esc(prev[q.id].name)} (yangisini tanlamasangiz — shu qoladi)</div>` : ""}
      <input class="input" type="file" data-exf="${q.id}" accept="image/*,application/pdf,.doc,.docx,.ppt,.pptx,audio/*,video/*"></div>`;
  }).join("");
  openSheet(`${head}${mine?.status === "returned" ? `<div class="banner bad"><span>${icon("swap", 18)}</span><div class="grow"><b>O'qituvchi qayta bajarishni so'radi</b>${mine.comment ? `<div class="tiny">O'qituvchi izohi: ${esc(mine.comment)}</div>` : ""}</div></div>` : ""}
    ${qhtml}<div id="ex-err"></div><button class="btn primary block" data-act="ex-submit" data-id="${d.id}">${icon("send", 18)} Topshirish</button>`);
}

function recUi(qid, prev) {
  const r = S.sel.exRec?.[qid];
  if (r?.state === "rec") return `<button class="btn bad" data-act="rec-stop" data-q="${qid}">${icon("stop", 18)} To'xtatish <b class="num" data-since="${r.since}">00:00</b></button>`;
  if (r?.url) return `<audio controls src="${r.url}"></audio><button class="btn plain sm" data-act="rec-start" data-q="${qid}">${icon("refresh", 16)} Qayta yozish</button>`;
  return `<button class="btn soft" data-act="rec-start" data-q="${qid}">${icon("mic", 16)} Ovoz yozish</button>${prev?.file ? `<div class="tiny">Avvalgi yozuv saqlangan — yangisini yozmasangiz shu qoladi</div>` : ""}`;
}

async function recStart(qid) {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"].find((m) => window.MediaRecorder?.isTypeSupported?.(m)) || "";
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks = [];
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((tr) => tr.stop());
      const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
      S.sel.exRec[qid] = { state: "done", blob, url: URL.createObjectURL(blob), ext: (rec.mimeType || "").includes("mp4") ? "m4a" : "webm" };
      const box = $("#rec-" + qid); if (box) box.innerHTML = recUi(qid);
    };
    rec.start();
    S.sel.exRec[qid] = { state: "rec", rec, since: new Date().toISOString() };
    const box = $("#rec-" + qid); if (box) box.innerHTML = recUi(qid);
    tick();
  } catch (e) {
    toast("Mikrofonga ruxsat bering (yoki faylni «Fayl» orqali yuboring)");
  }
}

// ---------------------------------------------------------------- o'qituvchi: mashqni boshqarish va baholash
async function exManage(id) {
  const [d, subs] = await Promise.all([run(() => api(`exercises/${id}`)), run(() => api(`exercises/${id}/submissions`))]);
  if (!d || !subs) return;
  const stPill = (x) => (x.status === "graded" ? pill("ok", `${x.score}/${x.max_score}`) : x.status === "returned" ? pill("bad", "qaytarildi") : pill("gold", "tekshirish kerak"));
  openSheet(`<h3>${esc(d.title)}</h3>
    <div class="tiny">${esc([d.student ? "→ " + d.student : "→ hamma o'quvchilar", `${d.count} savol · ${d.max_score} ball`, d.due_at ? "muddat " + fmtDate(d.due_at, false) : "", EX_ST[d.status][0]].filter(Boolean).join(" · "))}</div>
    ${d.material ? `<button class="mat-chip" data-act="mat-show" data-id="${d.material.id}" style="--mc:${matT(d.material).c}">${icon(matT(d.material).ic, 15)} ${esc(d.material.title)}</button>` : ""}
    <div class="btns" style="margin:10px 0">${d.can_edit ? `${d.status === "draft" ? `<button class="btn primary sm" data-act="ex-do" data-a="publish" data-id="${d.id}">${icon("send", 16)} E'lon qilish</button>` : ""}
      ${!subs.submissions.length ? `<button class="btn soft sm" data-act="ex-edit" data-id="${d.id}">${icon("pen", 16)} Tahrirlash</button>` : ""}
      ${d.status === "published" ? `<button class="btn plain sm" data-act="ex-do" data-a="close" data-id="${d.id}">Yopish</button>` : d.status === "closed" ? `<button class="btn plain sm" data-act="ex-do" data-a="reopen" data-id="${d.id}">Qayta ochish</button>` : ""}
      <button class="btn plain sm" data-act="ex-copy" data-id="${d.id}">${icon("copy", 16)} Nusxa</button>
      <button class="btn bad sm" data-act="ex-do" data-a="delete" data-id="${d.id}">${icon("trash", 16)}</button>` : ""}</div>
    <h2 class="sec">Topshirganlar<small>${subs.submissions.length}</small></h2>
    ${subs.submissions.length ? `<div class="list">${subs.submissions.map((x) => `<button class="method" data-act="sub-open" data-id="${x.id}" style="margin-bottom:8px"><div class="avatar xs">${esc(initials(x.student))}</div>
      <div class="grow"><b>${esc(x.student)}</b><div class="tiny">${esc(fmtDate(x.submitted_at, false))} ${fmtTime(x.submitted_at)}${x.attempts > 1 ? ` · ${x.attempts}-urinish` : ""}</div></div>${stPill(x)}</button>`).join("")}</div>`
      : `<div class="tiny">Hali hech kim topshirmagan.</div>`}
    ${subs.not_submitted.length ? `<div class="tiny" style="margin-top:8px">Topshirmaganlar: ${esc(subs.not_submitted.map((x) => x.name).join(", "))}</div>` : ""}
    <h2 class="sec">Savollar</h2>${d.questions.map((q, i) => `<div class="card flat"><div class="between"><b>${i + 1}. ${esc(q.prompt)}</b>${pill("grey", EX_TYPES[q.type])}</div>
      ${q.type === "choice" ? q.options.map((o, k) => `<div class="tiny opt${k === q.answer ? " right" : ""}">${k === q.answer ? icon("check", 13) : "<i></i>"}${esc(o)}</div>`).join("") : q.type === "short" ? `<div class="tiny">✅ ${esc(q.accept.join(" / "))}</div>` : ""}</div>`).join("")}`);
}

async function subOpen(id) {
  const d = await run(() => api(`submissions/${id}`));
  if (!d) return;
  const s = d.submission;
  S.sel.gradeQ = d.questions;
  const rows = d.questions.map((q, i) => {
    const a = s.answers[q.id];
    let body;
    if (q.type === "choice") body = `${esc(q.options[a] ?? "—")} ${s.marks[q.id] ? pill("ok", "+" + q.points) : pill("bad", "0")}${!s.marks[q.id] ? `<div class="tiny" style="color:var(--ok)">To'g'ri: ${esc(q.options[q.answer])}</div>` : ""}`;
    else if (q.type === "short") body = `${esc(a ?? "—")} ${s.marks[q.id] ? pill("ok", "+" + q.points) : pill("bad", "0")}${!s.marks[q.id] ? `<div class="tiny" style="color:var(--ok)">Kutilgan: ${esc(q.accept.join(" / "))}</div>` : ""}`;
    else if (q.type === "text") body = `<div style="white-space:pre-wrap">${esc(a ?? "—")}</div>`;
    else body = a?.file ? `<div class="sub-file" data-sub="${s.id}" data-q="${q.id}" data-mime="${esc(a.mime || "")}" data-name="${esc(a.name)}"><span class="tiny">Yuklanmoqda…</span></div>` : "—";
    const grade = q.type in { text: 1, audio: 1, file: 1 } && d.can_grade ? `<div class="row" style="gap:8px;margin-top:6px"><span class="tiny">Ball</span>
      <input class="input" type="number" min="0" max="${q.points}" data-gp="${q.id}" value="${s.manual?.[q.id] ?? ""}" style="max-width:90px"><span class="tiny">/ ${q.points}</span></div>` : "";
    return `<div class="card flat"><b>${i + 1}. ${esc(q.prompt)}</b> ${pill("grey", EX_TYPES[q.type])}<div style="margin-top:6px">${body}</div>${grade}</div>`;
  }).join("");
  openSheet(`<h3>${esc(s.student)} · ${esc(d.exercise.title)}</h3>
    <div class="tiny">Test qismi: ${s.auto_score} · jami ${s.max_score} ball${s.status === "graded" ? ` · baho: ${s.score}` : ""}</div>${rows}
    ${d.can_grade ? `<div class="field"><label for="gr-c">Izoh o'quvchiga</label><textarea class="input" id="gr-c" rows="3">${esc(s.comment || "")}</textarea></div>
    <div class="btns"><button class="btn plain" data-act="sub-grade" data-id="${s.id}" data-r="1">${icon("swap", 18)} Qayta bajarishga</button>
    <button class="btn primary" data-act="sub-grade" data-id="${s.id}">${icon("check", 18)} Baholash</button></div>` : ""}`);
  document.querySelectorAll(".sub-file").forEach(async (el) => {
    try {
      const url = await authBlobUrl(`submissions/${el.dataset.sub}/file/${el.dataset.q}`);
      const m = el.dataset.mime;
      el.innerHTML = m.startsWith("audio/") || el.dataset.name.match(/\.(webm|m4a|mp3|ogg|wav)$/i) ? `<audio controls src="${url}"></audio>`
        : m.startsWith("image/") ? `<img src="${url}" alt="" style="max-width:100%;border-radius:12px">`
        : m.startsWith("video/") ? `<video controls src="${url}" style="max-width:100%;border-radius:12px"></video>`
        : `<a class="btn soft sm" href="${url}" download="${esc(el.dataset.name)}">${icon("file", 15)} ${esc(el.dataset.name)}</a>`;
    } catch (e) { el.textContent = e.message; }
  });
}

// ---------------------------------------------------------------- o'qituvchi: mashq tuzish
const blankQ = (type) => ({ type, prompt: "", points: type in { choice: 1, short: 1 } ? 1 : 5, options: type === "choice" ? ["", ""] : undefined, answer: type === "choice" ? 0 : undefined, accept: type === "short" ? "" : undefined });
function exBuilder(base) {
  const d = S.data.study?.ex || { students: [], materials: [] };
  S.sel.exb = base;
  const teacher = S.me.user.role === "teacher";
  openSheet(`<h3>${icon("pen", 20)} ${base.id ? "Mashqni tahrirlash" : "Yangi mashq"}</h3>
    <div class="field"><label for="eb-title">Nomi</label><input class="input" id="eb-title" data-exb="title" value="${esc(base.title || "")}" placeholder="Masalan: 5-dars — so'zlar testi"></div>
    <div class="field"><label for="eb-ins">Ko'rsatma (ixtiyoriy)</label><textarea class="input" id="eb-ins" data-exb="instructions" rows="3" placeholder="Materialni o'qing va savollarga javob bering">${esc(base.instructions || "")}</textarea></div>
    <div class="grid2"><div class="field"><label for="eb-to">Kimga</label><select class="input" id="eb-to" data-exb="student_id">${teacher ? `<option value="">Hamma o'quvchilarim</option>` : ""}${d.students.map((x) => `<option value="${x.id}" ${x.id === base.student_id ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></div>
    <div class="field"><label for="eb-mat">Material</label><select class="input" id="eb-mat" data-exb="material_id"><option value="">—</option>${d.materials.map((m) => `<option value="${m.id}" ${m.id === base.material_id ? "selected" : ""}>${esc(m.title)}</option>`).join("")}</select></div></div>
    <div class="field"><label for="eb-due">Muddat (ixtiyoriy)</label><input class="input" id="eb-due" type="datetime-local" data-exb="due_at" value="${esc(base.due_at || "")}"></div>
    <h2 class="sec">Savollar</h2><div id="eb-qs"></div>
    <div class="add-q">${Object.entries(EX_TYPES).map(([k, n]) => `<button class="btn soft sm" data-act="eb-add" data-t="${k}">${icon("plus", 14)} ${esc(n)}</button>`).join("")}</div>
    <div id="eb-err"></div>
    <div class="btns" style="margin-top:12px"><button class="btn plain" data-act="eb-save">Qoralama</button><button class="btn primary" data-act="eb-save" data-p="1">${icon("send", 18)} E'lon qilish</button></div>`);
  ebRender();
}
function ebRender() {
  const qs = S.sel.exb.questions;
  $("#eb-qs").innerHTML = qs.map((q, i) => `<div class="card flat eb-q">
    <div class="between"><b>${i + 1}. ${esc(EX_TYPES[q.type])}</b><div class="row" style="gap:6px"><input class="input" type="number" min="1" max="100" data-q="${i}" data-f="points" value="${q.points}" style="width:70px" title="Ball"><button class="icon-btn" data-act="eb-del" data-i="${i}" aria-label="O'chirish">${icon("trash", 16)}</button></div></div>
    <textarea class="input" rows="2" data-q="${i}" data-f="prompt" placeholder="${q.type === "audio" ? "Masalan: O'zingiz haqingizda 1 daqiqa gapiring" : q.type === "file" ? "Masalan: Daftaringizdagi mashqni rasmga olib yuboring" : "Savol matni"}">${esc(q.prompt)}</textarea>
    ${q.type === "choice" ? `<div class="tiny">To'g'ri variantni belgilang:</div>${q.options.map((o, k) => `<div class="row" style="gap:8px;margin-top:6px">
      <button class="radio" data-act="eb-ans" data-i="${i}" data-k="${k}" aria-pressed="${q.answer === k}" aria-label="To'g'ri javob"></button>
      <input class="input" data-q="${i}" data-o="${k}" value="${esc(o)}" placeholder="${k + 1}-variant">${q.options.length > 2 ? `<button class="icon-btn" data-act="eb-odel" data-i="${i}" data-k="${k}" aria-label="Variantni o'chirish">${icon("x", 14)}</button>` : ""}</div>`).join("")}
      ${q.options.length < 8 ? `<button class="btn plain sm" data-act="eb-oadd" data-i="${i}" style="margin-top:6px">${icon("plus", 14)} Variant</button>` : ""}`
    : q.type === "short" ? `<input class="input" data-q="${i}" data-f="accept" value="${esc(q.accept || "")}" placeholder="To'g'ri javob(lar): went | had gone">
      <div class="tiny">Bir nechta to'g'ri javobni | bilan ajrating. Katta-kichik harf va oxirgi nuqta farq qilmaydi.</div>`
    : `<div class="tiny">O'qituvchi tekshiradi: ${q.type === "text" ? "o'quvchi matn yozadi" : q.type === "audio" ? "o'quvchi ilovada ovoz yozib yuboradi" : "o'quvchi rasm yoki fayl yuklaydi"}.</div>`}
  </div>`).join("") || `<div class="tiny">Pastdagi tugmalar bilan savol qo'shing.</div>`;
}

// ================================================================== DARS MATERIALLARI
// Tur bo'yicha ko'rinish: video — kadr va ▶, rasm — o'zi, PDF/Word/Excel — rangli nishon va o'z tugmasi
const MAT_T = {
  video: { c: "#e5484d", ic: "play", open: "mo_watch" },
  image: { c: "#8e4ec6", ic: "image", open: "mo_view" },
  audio: { c: "#f76b15", ic: "music", open: "mo_listen" },
  pdf: { c: "#dc3e42", ic: "file", open: "mo_read", tag: "PDF" },
  doc: { c: "#2b579a", ic: "file", open: "mo_open", tag: "DOC" },
  sheet: { c: "#217346", ic: "file", open: "mo_open", tag: "XLS" },
  slides: { c: "#c43e1c", ic: "file", open: "mo_open", tag: "PPT" },
  archive: { c: "#64748b", ic: "file", open: "mo_dl", tag: "ZIP" },
  link: { c: "#0b84f3", ic: "link", open: "mo_open" },
  text: { c: "#12a594", ic: "pen", open: "mo_read" },
  file: { c: "#64748b", ic: "file", open: "mo_open" },
};
const matT = (m) => MAT_T[m.type] || MAT_T.file;
const ytId = (u) => (String(u || "").match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?(?:.*&)?v=|embed\/|shorts\/|live\/))([\w-]{11})/) || [])[1];
const matHost = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch (_) { return ""; } };
const matGroup = (m) => (["pdf", "doc", "sheet", "slides", "archive", "file", "text"].includes(m.type) ? "docs" : m.type === "image" ? "image" : m.type);
const PLAY = `<span class="mp-play" aria-hidden="true"><svg width="26" height="26" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5Z"/></svg></span>`;

// Kartaning yuqori qismi: nima ekani bir qarashda ko'rinadi
function matPreview(m) {
  const T = matT(m);
  if (m.type === "video") {
    const frame = m.file_url && m.local ? `<video class="mp-media" data-src="${esc(m.file_url)}#t=0.5" preload="none" muted playsinline tabindex="-1" aria-hidden="true"></video>` : "";
    return `<span class="mp mp-video">${frame}${PLAY}${m.size ? `<span class="mp-tag">${esc(fmtSize(m.size))}</span>` : ""}</span>`;
  }
  if (m.type === "image" && m.file_url) return `<span class="mp mp-doc" style="--mc:${T.c}"><span class="mp-ic">${icon("image", 30)}</span><img class="mp-media" src="${esc(m.file_url)}" alt="" loading="lazy" onerror="this.remove()"></span>`;
  const yt = m.type === "link" && ytId(m.url);
  if (yt) return `<span class="mp mp-video"><img class="mp-media" src="https://i.ytimg.com/vi/${yt}/hqdefault.jpg" alt="" loading="lazy" onerror="this.remove()">${PLAY}<span class="mp-tag">YouTube</span></span>`;
  if (m.type === "text") return `<span class="mp mp-text">${esc((m.text || "").slice(0, 260))}</span>`;
  if (m.type === "audio") return `<span class="mp mp-doc" style="--mc:${T.c}"><span class="mp-wave">${"<i></i>".repeat(16)}</span>${PLAY}</span>`;
  const badge = T.tag ? `<span class="mp-file">${esc(m.ext || T.tag)}</span>` : `<span class="mp-ic">${icon(T.ic, 30)}</span>`;
  return `<span class="mp mp-doc" style="--mc:${T.c}">${badge}${m.type === "link" ? `<span class="mp-host">${esc(matHost(m.url))}</span>` : ""}</span>`;
}

function matCard(m, student) {
  const T = matT(m);
  const meta = [fmtSize(m.size), student ? m.author : (m.student ? "→ " + m.student : "→ hamma o'quvchilar"), fmtDate(m.created_at, false)].filter(Boolean).join(" · ");
  const ex = m.exercises ? `<span class="mc-ex${m.ex_todo ? " todo" : ""}">${icon("pen", 13)} ${esc(m.ex_todo ? t("ex_todo", { n: m.ex_todo }) : t("ex_n", { n: m.exercises }))}</span>` : "";
  return `<article class="mc">
    <button class="mc-prev" data-act="mat-show" data-id="${m.id}" aria-label="${esc(t(T.open) + ": " + m.title)}">${matPreview(m)}</button>
    <div class="mc-b">
      <span class="mc-type" style="--mc:${T.c}">${icon(T.ic, 13)} ${esc(m.ext && T.tag ? m.ext : t("mt_" + (m.type || "file")))}</span>
      <button class="mc-t" data-act="mat-show" data-id="${m.id}">${esc(m.title)}</button>
      <div class="mc-s">${esc(meta)}</div>${ex}
      <div class="mc-f"><button class="btn soft sm" data-act="mat-show" data-id="${m.id}">${icon(T.ic === "file" ? "eye" : T.ic, 15)} ${esc(t(T.open))}</button>
        ${m.can_delete ? `<button class="icon-btn" data-act="mat-del" data-id="${m.id}" aria-label="O'chirish" title="O'chirish">${icon("trash", 16)}</button>` : ""}</div>
    </div></article>`;
}

// Material ochilganda: o'zi (pleer, rasm, PDF, matn) — keyin tugmalar
function matViewer(m, { autoplay = false } = {}) {
  const T = matT(m);
  const url = m.file_url ? esc(m.file_url) : "";
  if (m.type === "video" && url) return `<video class="mv-video" controls playsinline preload="metadata" ${autoplay ? "autoplay" : ""} src="${url}"></video>`;
  if (m.type === "image" && url) return `<button class="mv-imgbtn" data-act="mat-zoom" data-src="${url}" aria-label="Kattalashtirish"><img class="mv-img" src="${url}" alt="${esc(m.title)}"><span class="mv-zoom">${icon("expand", 16)}</span></button>`;
  if (m.type === "audio" && url) return `<div class="mv-audio" style="--mc:${T.c}"><span class="mp-wave">${"<i></i>".repeat(24)}</span><audio controls preload="metadata" ${autoplay ? "autoplay" : ""} src="${url}"></audio></div>`;
  if (m.type === "pdf" && url) return `<div class="mv-pdf" data-pdf="${url}" data-title="${esc(m.title)}"><button class="mv-pdf-page" data-act="pdf-read" data-src="${url}" data-title="${esc(m.title)}">
      <span class="mp mp-doc" style="--mc:${T.c}"><span class="mp-file">PDF</span></span></button>
      <div class="mv-pdf-bar"><span class="tiny" data-pdf-info>${esc(t("pdf_loading"))}</span><button class="btn primary sm" data-act="pdf-read" data-src="${url}" data-title="${esc(m.title)}">${icon("book", 16)} ${esc(t("mo_read"))}</button></div></div>`;
  const yt = m.type === "link" && ytId(m.url);
  if (yt) return `<div class="mv-yt"><iframe src="https://www.youtube-nocookie.com/embed/${yt}?rel=0&playsinline=1${autoplay ? "&autoplay=1" : ""}" title="${esc(m.title)}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe></div>`;
  if (m.type === "text") return `<div class="mv-text">${esc(m.text || "")}</div>`;
  const nofile = m.has_file && !url && m.type !== "link";
  return `<div class="mv-doc" style="--mc:${T.c}">${matPreview(m)}<div class="grow"><b>${esc(m.file_name || m.title)}</b>
    <div class="tiny">${esc([m.type === "link" ? matHost(m.url) : t("mt_" + (m.type || "file")), fmtSize(m.size)].filter(Boolean).join(" · "))}</div>
    ${nofile ? `<div class="tiny">${esc(t("mat_nofile"))}</div>` : ""}</div></div>`;
}

// Turga xos tugmalar (asosiysi birinchi)
function matActions(m) {
  const out = [];
  const url = m.file_url;
  if (m.type === "link") out.push(`<button class="btn primary sm" data-act="open-url" data-url="${esc(m.url)}">${icon("share", 16)} ${esc(t("mo_browser"))}</button>`);
  if (m.has_file && m.view_only) {
    // himoya: yuklab olish yo'q; brauzerda ochilmaydigan fayl (Word/Excel…) — Telegram'da himoyalangan xabar bo'lib keladi
    if (m.bot_ok && !url) out.push(`<button class="btn primary sm" data-act="mat-send" data-id="${m.id}">${icon("send", 16)} ${esc(t("mo_tg"))}</button>`);
    out.push(`<span class="prot-note">${icon("lock", 13)} ${esc(t(url ? "mat_prot_view" : "mat_prot_tg"))}</span>`);
  } else if (m.has_file) {
    const officeLike = ["doc", "sheet", "slides", "archive", "file"].includes(m.type);
    if (!PANEL && m.bot_ok) out.push(`<button class="btn ${officeLike ? "primary" : "soft"} sm" data-act="mat-send" data-id="${m.id}">${icon("send", 16)} ${esc(t("mo_tg"))}</button>`);
    if (url && PANEL) out.push(`<a class="btn ${officeLike ? "primary" : "soft"} sm" href="${esc(url)}&dl=1" download="${esc(m.file_name || m.title)}">${icon("download", 16)} ${esc(t("mo_dl"))}</a>`);
    else if (url) out.push(`<button class="btn soft sm" data-act="mat-open" data-id="${m.id}" data-url="${esc(url)}" data-name="${esc(m.file_name || m.title)}">${icon("download", 16)} ${esc(t("mo_dl"))}</button>`);
    else if (PANEL) out.push(`<span class="tiny">${esc(t("mat_nofile"))}</span>`);
  }
  if (m.can_delete) out.push(`<button class="btn plain sm" data-act="mat-del" data-id="${m.id}">${icon("trash", 16)} O'chirish</button>`);
  return out.join("");
}

// Shu material bo'yicha mashq qatori: o'quvchiga — «Bajarish», o'qituvchiga — natijalar
function matExRow(x, student) {
  const meta = [t("ex_q", { n: x.count }), `${x.max_score} ball`, x.due_at ? "muddat " + fmtDate(x.due_at, false) + " " + fmtTime(x.due_at) : ""].filter(Boolean).join(" · ");
  if (student) {
    const m = x.mine;
    const late = x.due_at && new Date(x.due_at).getTime() < Date.now() && (!m || m.status === "returned");
    const [pl, btn] = !m ? [late ? pill("bad", "muddat o'tdi") : "", `<button class="btn primary sm" data-act="ex-open" data-id="${x.id}">${icon("pen", 15)} ${esc(t("ex_do"))}</button>`]
      : m.status === "returned" ? [pill("bad", t("ex_redo")), `<button class="btn primary sm" data-act="ex-open" data-id="${x.id}">${icon("refresh", 15)} ${esc(t("ex_redo"))}</button>`]
      : m.status === "graded" ? [pill("ok", `${m.score}/${m.max_score}`), `<button class="btn soft sm" data-act="ex-open" data-id="${x.id}">${esc(t("ex_result"))}</button>`]
      : [pill("gold", t("ex_checking")), `<button class="btn soft sm" data-act="ex-open" data-id="${x.id}">${esc(t("ex_see"))}</button>`];
    return `<div class="mex${!m || m.status === "returned" ? " todo" : ""}"><span class="ic mat-ic">${icon("pen", 18)}</span><div class="grow"><b>${esc(x.title)}</b><div class="tiny">${esc(meta)}</div>${pl}</div>${btn}</div>`;
  }
  const st = x.stats ? [`${x.stats.submitted}/${x.stats.assigned} topshirdi`, x.stats.to_grade ? `${x.stats.to_grade} tekshiruvda` : "", x.stats.avg !== null ? `o'rtacha ${x.stats.avg}` : ""].filter(Boolean).join(" · ") : "";
  return `<div class="mex"><span class="ic mat-ic">${icon("pen", 18)}</span><div class="grow"><b>${esc(x.title)}</b><div class="tiny">${esc(meta)}</div><div class="tiny">${esc(st)}</div>${pill(EX_ST[x.status][1], EX_ST[x.status][0])}</div>
    <button class="btn soft sm" data-act="ex-manage" data-id="${x.id}">Natijalar</button></div>`;
}

async function matShow(id) {
  const m = await run(() => api(`materials/${id}`));
  if (!m) return;
  const student = S.me.user.role === "student";
  const T = matT(m);
  const meta = [m.ext && T.tag ? m.ext : t("mt_" + (m.type || "file")), fmtSize(m.size), student ? m.author : (m.student ? "→ " + m.student : "→ hamma o'quvchilar"), fmtDate(m.created_at, false)].filter(Boolean).join(" · ");
  const todo = m.exercises.filter((x) => student && x.status === "published" && (!x.mine || x.mine.status === "returned")).length;
  openSheet(`<div class="mv" data-mat="${m.id}"${m.view_only ? " data-vo" : ""}>${matViewer(m, { autoplay: true })}</div>
    <div><h3>${esc(m.title)}</h3><div class="tiny">${esc(meta)}</div></div>
    ${m.type !== "text" ? `<div class="btns">${matActions(m)}</div>` : m.can_delete ? `<div class="btns">${matActions(m)}</div>` : ""}
    <section id="mv-ex" class="mv-ex"><h2 class="sec"><span class="sec-l">${icon("pen", 18)} ${esc(t("mat_ex"))}</span><small>${m.exercises.length}</small></h2>
      ${m.exercises.length ? `<div class="mex-list">${m.exercises.map((x) => matExRow(x, student)).join("")}</div>` : `<div class="tiny">${esc(t("mat_ex_none"))}</div>`}
      ${m.can_add_exercise ? `<button class="btn soft block" data-act="ex-new" data-mat="${m.id}" style="margin-top:8px">${icon("plus", 18)} Shu material bo'yicha topshiriq tuzish</button>` : ""}</section>
    ${m.related.length ? `<section><h2 class="sec">${esc(t("mat_more"))}</h2><div class="mstrip">${m.related.map((r) => `<button class="mmini" data-act="mat-show" data-id="${r.id}">${matPreview(r)}<span class="mmini-t">${esc(r.title)}</span>
      <span class="mmini-s" style="--mc:${matT(r).c}">${icon(matT(r).ic, 12)} ${esc(t("mt_" + (r.type || "file")))}${r.exercises ? ` · ${icon("pen", 12)} ${r.exercises}` : ""}</span></button>`).join("")}</div></section>` : ""}`,
  (root) => {
    // Video tugagach — pastdagi topshiriqlarga olib tushadi
    root.querySelector("video.mv-video")?.addEventListener("ended", () => {
      const sec = root.querySelector("#mv-ex");
      sec?.scrollIntoView({ behavior: "smooth", block: "start" });
      sec?.classList.add("pulse");
      if (todo) { toast(t("mat_done_video")); haptic("success"); }
    });
  });
}

// Ilova ichida ko'rish: rasm va PDF — to'liq ekranda (mashq varag'i yopilmaydi, javoblar saqlanadi)
function openViewer(title, html, onMount) {
  closeViewer();
  const v = document.createElement("div");
  v.id = "viewer";
  v.className = "viewer";
  v.setAttribute("role", "dialog");
  v.setAttribute("aria-modal", "true");
  if (prot() && (PROT_TABS.has(S.tab) || document.querySelector("#sheet-root [data-vo]"))) v.dataset.vo = "1";
  v.innerHTML = `<div class="viewer-top"><b class="grow">${esc(title || "")}</b><button class="icon-btn" data-act="viewer-close" aria-label="Yopish">${icon("x", 20)}</button></div><div class="viewer-body">${html}</div>`;
  document.body.appendChild(v);
  try { tg?.BackButton?.show(); } catch (_) { /* */ }
  onMount?.(v);
}
function closeViewer() {
  const v = $("#viewer");
  if (!v) return false;
  v.remove();
  if (!S.sheet) { try { tg?.BackButton?.hide(); } catch (_) { /* */ } }
  return true;
}

// pdf.js — serverning o'zidan, faqat PDF ochilganda yuklanadi
let pdfLib = null;
const pdfDocs = new Map();
function pdfjs() {
  if (!pdfLib) {
    pdfLib = import("/app/static/vendor/pdfjs/pdf.min.js?v=4.10.38").then((lib) => {
      lib.GlobalWorkerOptions.workerSrc = "/app/static/vendor/pdfjs/pdf.worker.min.js?v=4.10.38";
      return lib;
    });
    pdfLib.catch(() => { pdfLib = null; });
  }
  return pdfLib;
}
function pdfDoc(url) {
  if (!pdfDocs.has(url)) {
    const p = pdfjs().then((lib) => lib.getDocument({ url, disableAutoFetch: true, isEvalSupported: false }).promise);
    p.catch(() => pdfDocs.delete(url));
    pdfDocs.set(url, p);
  }
  return pdfDocs.get(url);
}
async function pdfRender(doc, n, canvas, cssWidth) {
  const page = await doc.getPage(n);
  const base = page.getViewport({ scale: 1 });
  const dpr = Math.min(2, window.devicePixelRatio || 1);
  const vp = page.getViewport({ scale: (cssWidth / base.width) * dpr });
  canvas.width = Math.floor(vp.width);
  canvas.height = Math.floor(vp.height);
  canvas.style.aspectRatio = `${base.width} / ${base.height}`;
  await page.render({ canvasContext: canvas.getContext("2d"), viewport: vp }).promise;
  if (prot()) wmCanvas(canvas);  // belgi sahifa rasmining o'ziga ham chiziladi
}
// Varaqdagi PDF: birinchi bet ko'rinadi va necha betligi yoziladi
async function pdfThumb(box) {
  if (box.dataset.done) return;
  box.dataset.done = "1";
  const info = box.querySelector("[data-pdf-info]");
  try {
    const doc = await pdfDoc(box.dataset.pdf);
    const c = document.createElement("canvas");
    c.className = "mv-pdf-canvas";
    await pdfRender(doc, 1, c, Math.min(560, box.clientWidth || 360));
    const slot = box.querySelector(".mv-pdf-page");
    slot.innerHTML = "";
    slot.appendChild(c);
    if (info) info.textContent = "PDF · " + t("mat_pages", { n: doc.numPages });
  } catch (e) {
    if (info) info.textContent = t("pdf_fail");
  }
}
function pdfReader(url, title) {
  openViewer(title, `<div class="pdf-pages"><div class="viewer-msg">${esc(t("pdf_loading"))}</div></div>`, async (v) => {
    const pages = v.querySelector(".pdf-pages");
    try {
      const doc = await pdfDoc(url);
      const first = (await doc.getPage(1)).getViewport({ scale: 1 });
      const w = Math.min(pages.clientWidth || innerWidth, 900);
      pages.innerHTML = Array.from({ length: doc.numPages }, (_, i) => `<canvas class="pdf-page" data-n="${i + 1}" style="aspect-ratio:${first.width} / ${first.height}"></canvas>`).join("");
      const io = new IntersectionObserver((ents) => ents.forEach((e) => {
        if (!e.isIntersecting) return;
        io.unobserve(e.target);
        pdfRender(doc, +e.target.dataset.n, e.target, w).catch(() => {});
      }), { root: v.querySelector(".viewer-body"), rootMargin: "800px 0px" });
      pages.querySelectorAll("canvas").forEach((c) => io.observe(c));
    } catch (e) {
      pages.innerHTML = `<div class="viewer-msg">${esc(t("pdf_fail"))}${prot() ? "" : `<div class="btns" style="justify-content:center;margin-top:12px">
        <button class="btn white sm" data-act="open-url" data-url="${esc(location.origin + url)}">${icon("share", 16)} ${esc(t("mo_browser"))}</button></div>`}</div>`;
    }
  });
}

// Ekranga chiqqanda: video kadrini yuklash (ro'yxatda hammasi birdan yuklanmasin), PDF birinchi beti
let mediaIo = null;
// Avatar rangi ismdan (bosh harflardan) — har kim doim bir xil rangda, ro'yxatda ko'z bilan tez topiladi
const avHue = (s) => { let h = 0; for (const ch of String(s)) h = (h * 31 + ch.charCodeAt(0)) % 360; return (h * 7) % 360; };
// Tugma → unga kerakli ruxsat (bittasi yetarli; rol nomi ham bo'lishi mumkin). Ruxsati yo'q tugma ko'rinmaydi, baribir server ham tekshiradi.
const ACT_PERM = {
  "x-plan-sales": "exec.edit", "x-plan-fin": "exec.edit", "x-plan-study": "exec.edit", "x-weeks": "exec.edit", "x-parts": "exec.edit", "x-kpi": "exec.edit", "x-rules": "exec.edit", "x-fin-rules": "exec.edit", "x-spend": "marketing.spend",
  "st-open": "students.view", "st-edit": "students.edit", "st-new": "students.add", "asg-show": "students.teacher students.teacher_change", "trial-out": "students.status teacher",
  "enr-schedule": "lessons.schedule", "resched-open": "lessons.schedule", "resched-reject": "lessons.schedule", "sub-open": "lessons.substitute", "rec-share": "lessons.rec_share",
  "rec-view": "lessons.recordings teacher", "steps-open": "teacher sales lessons.all lessons.substitute", "verify-one": "lessons.verify", "verify-all": "lessons.verify", "avail-decide": "lessons.availability",
  "fz-decide": "students.freeze", "ticket-answer": "tickets.answer", "ticket-close": "tickets.answer", "cv-open": "convos", "cmp-resolve": "complaints", "task-new": "tasks.create",
  "person-open": "staff.view students.view teacher", "person-new": "staff.invite", "expert-courses": "courses.experts", "imp-run": "students.import", "wb-save": "winback.edit", "wb-approve": "winback.approve",
  "policy-edit": "settings.policy", "ltv-target": "settings.policy", "price-edit": "settings.price", "course-new": "settings.courses", "cat-ed-save": "settings.courses", "cat-edit": "settings.courses admin finance",
  "fx-save": "settings.fx", export: "export", "tx-edit": "texts.edit", "tx-decide": "texts.approve", "ads-add": "marketing.spend", "ads-del": "marketing.spend",
  "feed-new": "marketing.feeds", "feed-edit": "marketing.feeds", "feed-sync": "marketing.feeds", "feed-delete": "marketing.feeds", "adl-new": "marketing.feeds", "adl-edit": "marketing.feeds", "bf-edit": "marketing.feeds",
  "adc-sync": "marketing.ads", "adc-check": "marketing.ads", "rc-check": "calls.settings", "rc-sync": "calls.settings", "quo-check": "calls.settings", "ai-check": "calls.settings", "va-setup": "calls.settings", "va-save": "calls.settings", "va-voices": "calls.settings", "va-numbers": "calls.settings", "va-test": "calls.settings", "call-open": "calls.view", "call-review": "calls.view", "call-mgr": "calls.view", "call-rate": "calls.settings", "ai-forget": "calls.settings",
  "lead-claim": "sales.attempt", "lead-call": "sales.attempt", "lead-trial": "sales.trial", "lead-invite": "sales.trial sales.enroll", "lead-enroll": "sales.enroll", "lead-transfer": "leads.transfer", "lead-back": "leads.transfer",
  "crm-lead": "crm.view", "crm-by-user": "crm.view", "crm-new": "crm.create", "crm-accept": "crm.move", "crm-decline": "crm.move", "crm-save": "crm.edit", "crm-note": "crm.edit", "crm-task-add": "crm.edit", "crm-task-done": "crm.edit",
  "crm-platform": "crm.edit", "crm-send": "crm.chats", "crm-del": "crm.delete", "crm-contact": "crm.contacts",
  "pay-confirm": "payments.confirm", "pay-reject": "payments.confirm", "pay-audit-ok": "payments.audit", "pay-audit-bad": "payments.audit", payroll: "payroll.manage",
  "lms-new": "courses.manage", "lms-course-menu": "courses.manage", "lms-exode": "courses.import", "lms-enroll": "courses.enroll", "lms-unenroll": "courses.enroll", "lms-group": "courses.enroll", "lms-gdel": "courses.enroll",
  "lms-review": "courses.review", "lms-grade": "courses.review", "lms-lstats": "courses.stats", "lms-lib-new": "library.add", "lms-lib-del": "library.manage",
};
const actOk = (act) => !ACT_PERM[act] || ACT_PERM[act].split(" ").some((k) => k === S.me.user.role || can(k));
function permGate(root) {
  if (!S.me?.perms) return;  // o'quvchi
  root.querySelectorAll("[data-act]").forEach((el) => {
    const act = el.dataset.act, tab = act === "tab" ? el.dataset.tab : "";
    if (tab ? !(S.me.extra.length && X_TABS.some((x) => x[1] === tab) && !canTab(tab)) : actOk(act)) return;
    if (el.tagName === "BUTTON" && !el.matches(".lnk, .plain-link, .pill") && !el.querySelector(".v, .stat, .k")) {  // oddiy tugma — olib tashlanadi
      const box = el.parentElement;
      el.remove();
      if (box?.classList.contains("btns") && !box.children.length) box.remove();
    } else { el.removeAttribute("data-act"); el.removeAttribute("role"); el.removeAttribute("tabindex"); el.classList.remove("click"); }  // karta yoki qator — shunchaki bosilmaydi
  });
}
function hydrate(root) {
  if (!root) return;
  permGate(root);
  root.querySelectorAll(".avatar:not([data-h])").forEach((a) => { a.dataset.h = "1"; a.style.setProperty("--av-h", avHue(a.textContent.trim())); });
  const vids = root.querySelectorAll("video[data-src]");
  if (vids.length) {
    if (!("IntersectionObserver" in window)) vids.forEach((x) => { x.preload = "metadata"; x.src = x.dataset.src; x.removeAttribute("data-src"); });
    else {
      mediaIo = mediaIo || new IntersectionObserver((ents) => ents.forEach((e) => {
        if (!e.isIntersecting) return;
        mediaIo.unobserve(e.target);
        const x = e.target;
        x.preload = "metadata";
        x.src = x.dataset.src;
        x.removeAttribute("data-src");
        x.addEventListener("loadeddata", () => x.classList.add("ready"), { once: true });
      }), { rootMargin: "300px 0px" });
      vids.forEach((x) => mediaIo.observe(x));
    }
  }
  root.querySelectorAll(".mv-pdf[data-pdf]").forEach((b) => pdfThumb(b));
  root.querySelectorAll("[data-chart]").forEach((el) => drawChart(el));
}

// Katta fayl: bo'laklab (8 MB) yuklash — uzilsa shu bo'lakni qayta yuboradi, foiz ko'rsatiladi
// job — yuklash holati {uid, seq}: xatodan keyin shu obyekt bilan qayta chaqirilsa, uzilgan joyidan davom etadi.
// job.stop = true va job.xhr.abort() — to'xtatish.
const UP_CHUNK = 4 * 1048576;
function uploadPart(url, blob, job, onBytes) {
  return new Promise((resolve) => {
    const x = new XMLHttpRequest();
    let timer = null;
    const end = (res) => { clearTimeout(timer); job.xhr = null; resolve(res); };
    const alive = () => { clearTimeout(timer); timer = setTimeout(() => x.abort(), 90000); };  // tarmoq «qotib» qolsa — qayta urinamiz
    x.open("POST", url);
    if (PANEL) x.setRequestHeader("X-Lisan-Panel", "1"); else x.setRequestHeader("Authorization", "tma " + INIT_DATA);
    x.setRequestHeader("Content-Type", "application/octet-stream");
    x.upload.onprogress = (e) => { alive(); onBytes(e.loaded); };
    x.onload = () => { let d = {}; try { d = JSON.parse(x.responseText); } catch (_) { /* */ } end({ status: x.status, error: d.error }); };
    x.onerror = x.onabort = () => end({ status: 0 });
    job.xhr = x;
    alive();
    x.send(blob);
  });
}
async function uploadChunked(file, onProgress, path = "materials/chunk", job = {}) {
  job.uid = job.uid || [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, "0")).join("");
  job.seq = job.seq || 0;
  while (job.seq * UP_CHUNK < file.size) {
    const off = job.seq * UP_CHUNK, part = file.slice(off, off + UP_CHUNK);
    for (let attempt = 0; ; attempt++) {
      if (job.stop) throw new Error("To'xtatildi");
      const res = await uploadPart(`/app/api/${path}?uid=${job.uid}&seq=${job.seq + 1}&total=${file.size}`, part, job,
        (n) => onProgress(Math.min(1, (off + Math.min(n, part.size)) / file.size)));
      if (job.stop) throw new Error("To'xtatildi");
      if (res.status >= 200 && res.status < 300) break;
      if (res.status >= 400 && res.status < 500 && res.status !== 409) throw new Error(res.error || "Yuklab bo'lmadi");
      if (attempt >= 7) throw new Error("Internet uzildi — qayta urinib ko'ring");
      await new Promise((r) => setTimeout(r, Math.min(10000, 1500 * (attempt + 1))));
    }
    job.seq += 1;
    onProgress(Math.min(1, (off + part.size) / file.size));
  }
  return job.uid;
}
const mbText = (mb) => (mb >= 1000 ? `${+(mb / 1000).toFixed(1)} GB` : `${mb} MB`);
const fmtSize = (n) => (!n ? "" : n >= 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB");
SCREENS.materials = {
  load: () => api("materials"),
  prime: (d) => (d.can_upload ? { act: "mat-new", label: "Material yuklash", ic: "upload" } : null),
  view(d) {
    const student = S.me.user.role === "student";
    const intro = d.can_upload ? `<div class="note">${icon("book", 18)}<span>PDF, Word, rasm, audio, video (${d.max_mb} MB gacha) yoki havola yuklang — o'quvchiga botda darhol boradi va shu yerda saqlanadi. Faylni botga to'g'ridan-to'g'ri yuborsangiz ham bo'ladi (Telegram chegarasi — 2 GB).</span></div>` : "";
    if (!d.materials.length) return `${intro}<div class="card">${empty("book", student ? t("tab_materials") : "Material yo'q", student ? "" : "Pastdagi tugma bilan yuklang")}</div>`;
    const groups = [["all", t("mat_all")], ["video", t("mt_video")], ["docs", t("mat_docs")], ["image", t("mt_image")], ["audio", t("mt_audio")], ["link", t("mt_link")]]
      .filter(([k]) => k === "all" || d.materials.some((m) => matGroup(m) === k));
    const f = groups.some(([k]) => k === S.filter.mt) ? S.filter.mt : "all";
    const list = f === "all" ? d.materials : d.materials.filter((m) => matGroup(m) === f);
    const cnt = (k) => (k === "all" ? d.materials.length : d.materials.filter((m) => matGroup(m) === k).length);
    const chips = groups.length > 2 ? `<div class="chips">${groups.map(([k, n]) => `<button class="chip" data-act="filter" data-k="mt" data-v="${k}" aria-pressed="${f === k}">${esc(n)}<span class="n">${cnt(k)}</span></button>`).join("")}</div>` : "";
    return `${intro}${chips}<div class="mgrid">${list.map((m) => matCard(m, student)).join("")}</div>`;
  },
};

SCREENS.wallet = {
  load: () => api("coins"),
  view(d) {
    const total = d.confirmed + d.pending;
    const pct = d.target ? Math.min(100, Math.round((100 * total) / d.target)) : null;
    return `<section class="card fig">
      <div class="fig-k">Tasdiqlangan · ${esc(d.period)}</div>
      <div class="fig-v num">${coins(d.confirmed)} <small>coin</small></div>
      ${pct !== null ? `<div class="between tiny"><span>Oylik maqsad ${coins(d.target)}</span><b>${pct}%</b></div><div class="bar"><i style="width:${pct}%"></i></div>` : ""}
      ${figs([["Kutilmoqda", coins(d.pending), "tasdiqlangach qo'shiladi"], ["Jami", coins(total), "1 coin = $1"]])}
    </section>
    ${d.kpi ? `<div class="card"><div class="between"><b>Administrator KPI</b>${pill("brand", "≈ " + coins(d.kpi.estimate) + " coin")}</div>
      <div class="bar"><i style="width:${d.kpi.possible ? Math.round((100 * d.kpi.earned) / d.kpi.possible) : 100}%"></i></div>
      <div class="grid4" style="grid-template-columns:repeat(3,1fr)"><div class="stat"><span class="k">Muddatida</span><span class="v">${d.kpi.done - d.kpi.late}</span></div><div class="stat"><span class="k">Kech</span><span class="v" style="color:var(--warn)">${d.kpi.late}</span></div><div class="stat"><span class="k">Bajarilmagan</span><span class="v" style="color:var(--bad)">${d.kpi.missed}</span></div></div></div>` : ""}
    <h2 class="sec">Amallar<small>${d.entries.length}</small></h2>
    ${d.entries.length ? `<div class="card"><div class="list">${d.entries.map((e) => `
      <div class="item"><div class="ic" style="background:${e.amount >= 0 ? "var(--ok-soft)" : "var(--bad-soft)"};color:${e.amount >= 0 ? "var(--ok)" : "var(--bad)"}">${icon(e.amount >= 0 ? "plus" : "alert", 18)}</div>
      <div class="grow"><div class="t">${esc(e.label)}</div><div class="s">${esc(fmtDate(e.at, false))} ${fmtTime(e.at)}${e.status === "pending" ? " · kutilmoqda" : ""}</div></div>
      <div class="amt ${e.amount >= 0 ? "plus" : "minus"}">${e.amount >= 0 ? "+" : ""}${coins(e.amount)}</div></div>`).join("")}</div></div>` : `<div class="card">${empty("coin", "Bu oy hali amal yo'q")}</div>`}`;
  },
};

// ================================================================== VAZIFALAR (hamma xodimlar)
// Bitta ro'yxat: platforma vazifalari (dars, to'lov, murojaat…) va lidlar bo'yicha (Voronka/CRM) vazifalar birga.
const crmTm = () => S.filter.crmtm || (S.me.user.role === "sales" ? "mine" : "all");
// Vazifa turlari: bo'lim (chip) va bosilganda qayerga olib borishi
const TASK_CAT = { lead: ["Lidlar", "kanban"], pay: ["To'lovlar", "card"], lesson: ["Darslar", "calendar"], student: ["O'quvchilar", "users"],
  ticket: ["Murojaatlar", "msg"], other: ["Boshqa", "check"] };
const TASK_KIND_CAT = {
  new_lead: "lead", lead_call: "lead", lead_followup: "lead", lead_back: "lead", missed_call: "lead", ai_call: "lead", trial_noshow: "lead", trial_declined: "lead", trial_review: "lead", trial: "lead", trial_booking: "lead",
  payment_confirm: "pay", payment_issue: "pay", payment_failed: "pay", payment_notice: "pay", payment_followup: "pay", dispute: "pay", installment: "pay", installment_request: "pay", suspended: "pay", debtors: "pay",
  short_lesson: "lesson", noshow: "lesson", teacher_absent: "lesson", not_started: "lesson", no_consent: "lesson", reschedule: "lesson", makeup: "lesson", substitute: "lesson", schedule: "lesson", rec_share: "lesson", availability: "lesson", verify: "lesson", trial_teacher: "lesson",
  risk: "student", risk_review: "student", churn: "student", feedback: "student", contact: "student", freeze: "student", before_after: "student", import_check: "student",
  ticket: "ticket",
};
const taskCat = (x) => TASK_KIND_CAT[x.kind] || ((x.ref || "").startsWith("lead:") ? "lead" : "other");
// Bosilganda: [amal, qo'shimcha atributlar, tugma matni, ikonka] — null bo'lsa, karta bosilmaydi
function taskTarget(x) {
  const ref = (x.ref || "").split(":"), sid = x.student_id;
  const tabGo = (tab, label, ic, k, v) => (canTab(tab) ? ["task-tab", `data-tab="${tab}"${k ? ` data-k="${k}" data-v="${v}"` : ""}`, label, ic] : null);
  const student = sid && can("students.view") ? ["st-open", `data-id="${sid}"`, "O'quvchi", "users"] : null;
  switch (x.kind) {
    case "verify": return tabGo("verify", "Yozuvsiz darslar", "shield");
    case "debtors": return tabGo("students", "Qarzdorlar", "card", "st", "debt");
    case "risk_review": return tabGo("students", "Xavfi yuqorilar", "alert", "st", "risk");
    case "import_check": return tabGo("students", "O'quvchilar", "users");
    case "schedule": return ref[0] === "enr" && can("lessons.schedule") ? ["enr-schedule", `data-id="${ref[1]}"`, "Jadval tuzish", "calendar"] : student;
    case "reschedule": case "makeup": return ref[0] === "resched" && can("lessons.schedule") ? ["resched-open", `data-id="${ref[1]}"`, "Yangi vaqt", "swap"] : tabGo("today", "Darslar", "calendar");
    case "substitute": return ref[0] === "sub" && can("lessons.substitute") ? ["sub-open", `data-id="${ref[1]}"`, "O'rinbosar tanlash", "swap"] : tabGo("today", "Darslar", "calendar");
    case "availability": return can("lessons.availability") ? ["avail-review", "", "Ko'rib chiqish", "clock"] : null;
    case "rec_share": return ref[0] === "recshare" && can("lessons.rec_share") ? ["rec-share", `data-id="${ref[1]}" data-v="1"`, "Yozuvni ochish", "eye"] : null;
    case "ticket": return ref[0] === "ticket" && can("tickets.answer") ? ["ticket-answer", `data-id="${ref[1]}"`, "Javob berish", "msg"] : student;
    case "payment_confirm": case "payment_issue": case "payment_failed": case "dispute": case "installment":
      return tabGo("payments", "To'lovlar", "card") || student;
    case "trial_teacher": return tabGo("today", "Darslar", "calendar");
    default:
      if (ref[0] === "crm" && can("crm.view")) return ["crm-lead", `data-id="${ref[1]}"`, "Lid kartasi", "kanban"];
      if (taskCat(x) === "lead" && sid && can("crm.view")) return ["crm-by-user", `data-id="${sid}"`, "Lid kartasi", "kanban"];
      if (ref[0] === "lesson" && !sid) return tabGo("today", "Darslar", "calendar");
      return student;
  }
}
// Eski vazifa nomlaridagi bot buyruqlari: «… (yozuvsiz darslar: /verify)» → «…»
const cleanTitle = (t) => (t || "").replace(/\s*\((?:[^()]*:\s*)?\/[a-z_]+\)/gi, "").trim();
// Vazifa — bitta qator: chapda «bajarildi» doirasi, o'rtada nima va kim, o'ngda muddat. Qator bosilsa — kerakli joy ochiladi.
const slaTag = (at) => (at ? `<span class="sla" data-until="${at}">--:--</span>` : "");
function platTaskRow(x) {
  const ref = (x.ref || "").split(":"), go2 = taskTarget(x), [cn, ci] = TASK_CAT[taskCat(x)], body = x.body ? cleanBody(x.body) : "";
  const extra = x.kind === "ticket" && ref[0] === "ticket" ? `<button class="btn soft xs" data-act="ticket-close" data-id="${ref[1]}">Yopish</button>`
    : x.kind === "freeze" && ref[0] === "freeze" && can("students.freeze") ? `<button class="btn ok xs" data-act="fz-decide" data-id="${ref[1]}" data-v="ok">${icon("snow", 14)} Tasdiqlash</button><button class="btn bad xs" data-act="fz-decide" data-id="${ref[1]}" data-v="no">Rad</button>`
    : x.kind === "churn" && x.student_id && can("convos") ? `<button class="btn soft xs" data-act="cv-open" data-id="${x.student_id}">${icon("msg", 14)} Yozishmalar</button>` : "";
  const ack = (x.severity === "red" || x.severity === "yellow") && !x.ack ? `<button class="btn soft xs" data-act="task-ack" data-id="${x.id}">${icon("eye", 14)} Qabul qildim</button>` : "";
  return `<div class="trow${go2 ? " click" : ""}"${go2 ? ` role="button" tabindex="0" data-act="${go2[0]}" ${go2[1]}` : ""}>
    <button class="tcheck" data-act="task-done" data-id="${x.id}" title="Bajarildi" aria-label="Bajarildi">${icon("check", 14)}</button>
    <div class="grow"><div class="tt">${x.severity === "red" ? `<i class="dot bad" title="Qizil"></i>` : x.severity === "yellow" ? `<i class="dot warn"></i>` : ""}${esc(cleanTitle(x.title))}</div>
      ${body ? `<div class="tb">${esc(body)}</div>` : ""}<div class="tm">${S.wide ? "" : slaTag(x.due_at)}${icon(ci, 13)} ${esc(cn)}${go2 && go2[2] !== cn ? ` · ${esc(go2[2])}` : ""}</div></div>
    ${ack || extra ? `<div class="ta">${ack}${extra}</div>` : ""}
    ${S.wide ? slaTag(x.due_at) : ""}${go2 ? icon("chevR", 16) : ""}</div>`;
}
function crmTaskRow(t) {
  return `<div class="trow${t.done ? " done" : ""}${t.lead_id ? " click" : ""}"${t.lead_id ? ` role="button" tabindex="0" data-act="crm-lead" data-id="${t.lead_id}"` : ""}>
    ${t.done ? `<span class="tcheck on">${icon("check", 14)}</span>` : `<button class="tcheck" data-act="crm-task-done" data-id="${t.id}" data-from="list" title="Bajarildi" aria-label="Bajarildi">${icon("check", 14)}</button>`}
    <div class="grow"><div class="tt">${esc(t.text || t.type)}${t.lead ? ` <span class="muted">· ${esc(t.lead)}</span>` : ""}</div>
      <div class="tm">${S.wide || t.done ? "" : slaTag(t.due)}${icon("kanban", 13)} ${esc(t.type)}${S.wide || t.done ? ` · ${esc(crmDue(t.due))}` : ""}${t.responsible ? ` · ${esc(t.responsible)}` : ""}${t.result ? ` · natija: ${esc(t.result)}` : ""}</div></div>
    ${S.wide && !t.done ? slaTag(t.due) : ""}${t.lead_id ? icon("chevR", 16) : ""}</div>`;
}
// Muddat bo'yicha guruhlar; har guruhda dastlab 25 ta qator
const TASK_GR = [["late", "Muddati o'tgan"], ["today", "Bugun"], ["tomorrow", "Ertaga"], ["later", "Keyinroq"], ["none", "Muddatsiz"]];
function taskGroups(rows, grouped) {
  const row = (r) => (r.x ? platTaskRow(r.x) : crmTaskRow(r.t));
  const box = (key, xs) => { const n = S.filter["tk_" + key] ? xs.length : 25; return `<div class="card tlist">${xs.slice(0, n).map(row).join("")}${xs.length > n ? `<button class="tmore" data-act="filter" data-k="tk_${key}" data-v="1">Yana ${xs.length - n} ta ko'rsatish ${icon("chevD", 15)}</button>` : ""}</div>`; };
  if (!grouped) return box("all", rows);
  const now = Date.now(), d0 = dayKey(new Date(now).toISOString()), d1 = dayKey(new Date(now + 864e5).toISOString());
  const of = (r) => (r.late ? "late" : !r.due ? "none" : dayKey(r.due) === d0 ? "today" : dayKey(r.due) === d1 ? "tomorrow" : "later");
  return TASK_GR.map(([k, n]) => [k, n, rows.filter((r) => of(r) === k)]).filter(([, , xs]) => xs.length)
    .map(([k, n, xs]) => `<section class="tg ${k}"><h2 class="sec"><span>${n} <span class="cnt${k === "late" ? " bad" : ""}">${xs.length}</span></span></h2>${box(k, xs)}</section>`).join("");
}
SCREENS.tasks = {
  load: async () => {
    const crm = can("crm.view");
    const [d, c] = await Promise.all([api("tasks"),
      crm ? api(`crm/tasks?mine=${crmTm() === "mine" ? 1 : ""}&done=${S.filter.crmtd === "1" ? 1 : ""}`).catch(() => null) : null]);
    return { ...d, crm: c };
  },
  prime: () => (can("tasks.create") ? { act: "task-new", label: "Yangi vazifa" } : null),
  view(d) {
    const now = Date.now(), today = dayKey(new Date().toISOString());
    const crmAll = d.crm?.items || [], crmOpen = crmAll.filter((t) => !t.done);
    const platLate = (x) => x.overdue || (x.due_at && new Date(x.due_at).getTime() < now);
    // bo'limlar: lidlar, to'lovlar, darslar, o'quvchilar, murojaatlar — faqat vazifasi borlari chiqadi
    const catCnt = {};
    d.tasks.forEach((x) => { const c = taskCat(x); catCnt[c] = (catCnt[c] || 0) + 1; });
    catCnt.lead = (catCnt.lead || 0) + crmOpen.length;
    const keys = [["all", "Hammasi"], ["late", "Muddati o'tgan"], ["red", "Qizil"],
      ...Object.keys(TASK_CAT).filter((k) => catCnt[k]).map((k) => [k, TASK_CAT[k][0]])];
    const want = S.filter.task === "crm" ? "lead" : S.filter.task;
    const f = keys.some(([k]) => k === want) ? want : "all";
    const cnt = { all: d.tasks.length + crmOpen.length, red: d.tasks.filter((x) => x.severity === "red").length,
      late: d.tasks.filter(platLate).length + crmOpen.filter((t) => t.late).length, ...catCnt };
    const plat = d.tasks.filter((x) => f === "all" || (f === "red" && x.severity === "red") || (f === "late" && platLate(x)) || taskCat(x) === f);
    const crm = ["all", "late", "lead"].includes(f) ? crmOpen.filter((t) => f !== "late" || t.late) : [];
    // muddati o'tganlar tepada, keyin muddat bo'yicha; muddatsizlar oxirida
    const all = [...plat.map((x) => ({ late: !!platLate(x), due: x.due_at, red: x.severity === "red", at: x.created_at, title: cleanTitle(x.title), text: x.body || "", who: ROLE_NAMES[x.role] || "Shaxsan", x })),
      ...crm.map((t) => ({ late: !!t.late, due: t.due, red: !!t.late, at: t.created_at, title: `${t.text || t.type} ${t.lead || ""}`, text: "", who: t.responsible || "Biriktirilmagan", t }))]
      .sort((a, b) => (b.late - a.late) || (b.red - a.red) || ((a.due ? new Date(a.due).getTime() : 9e15) - (b.due ? new Date(b.due).getTime() : 9e15)));
    const dueIn = (r, n) => r.due && new Date(r.due).getTime() - now < n * 864e5;
    const L = ltList("tasks", all, { search: (r) => `${r.title} ${r.text}`, ph: "Vazifa, o'quvchi yoki lid…",
      filters: [{ k: "who", label: "Kimga", get: (r) => r.who }, { k: "due", label: "Muddat", opts: [["today", "Bugun"], ["3", "3 kun ichida"], ["7", "7 kun ichida"], ["none", "Muddatsiz"]],
        test: (r, v) => (v === "none" ? !r.due : v === "today" ? !!r.due && dayKey(r.due) === today : dueIn(r, +v)) }],
      sorts: [["imp", "Muhimlari tepada", () => 0, 1], ["due", "Muddati yaqin", (r) => (r.due ? new Date(r.due).getTime() : null), 1], ["new", "Yangi qo'shilgani", (r) => r.at, -1], ["old", "Eng eskisi", (r) => r.at, 1], ["name", "Nomi: A–Z", (r) => r.title, 1]] });
    const rows = L.rows;
    const chips = `<div class="chips">${keys.map(([k, n]) => `<button class="chip" data-act="filter" data-k="task" data-v="${k}" aria-pressed="${f === k}">${n}<span class="n">${cnt[k]}</span></button>`).join("")}</div>`;
    const tm = crmTm();
    const crmBar = d.crm && (f === "lead" || f === "all") ? `<div class="seg inline" role="group" aria-label="Lidlar vazifalari"><button data-act="crm-tm" data-v="mine" aria-pressed="${tm === "mine"}">Mening lidlarim</button><button data-act="crm-tm" data-v="all" aria-pressed="${tm === "all"}">Hamma lidlar</button></div>
        ${f === "lead" ? `<button class="chip" data-act="crm-td" aria-pressed="${S.filter.crmtd === "1"}">${icon("check", 14)} Bajarilganlar (14 kun)</button>` : ""}` : "";
    const done = f === "lead" && S.filter.crmtd === "1" ? crmAll.filter((t) => t.done) : [];
    return `${chips}${S.wide ? L.bar.replace(/<\/div>$/, `<span class="grow"></span>${crmBar}</div>`) : (crmBar ? `<div class="filters">${crmBar}</div>` : "") + L.bar}
    ${rows.length ? taskGroups(rows, ["imp", "due"].includes(L.s)) : ltNone(L, `<div class="card">${empty("check", "Ochiq vazifa yo'q", "Hammasi bajarilgan")}</div>`)}
    ${done.length ? `<h2 class="sec">Bajarilgan<span class="cnt">${done.length}</span></h2><div class="card tlist">${done.map(crmTaskRow).join("")}</div>` : ""}`;
  },
};

// Bot buyruqlari (/move 3) Mini App'da tugma bilan almashtirilgan — matndan olib tashlaymiz
const cleanBody = (b) => b.split("\n")
  .map((l) => l.replace(/[^\n·.]*\/[a-z_]+ \d+[^\n·]*/gi, "").replace(/(\s*·\s*)+$/, "").replace(/^\s*·\s*/, "").trim())
  .filter((l) => /[\p{L}\d]/u.test(l)).join("\n");

// ================================================================== ADMINISTRATOR
// ================================================================== BOSH SAHIFA (har bir xodim uchun bitta qarashda)
// Ko'rsatkichlar o'tgan oyning shu kunigacha bo'lgan davr bilan solishtiriladi (1–7 dek ↔ 1–7 noy) — adolatli taqqos.
const moneyShort = (c) => {
  const v = Math.abs(c || 0) / 100;
  const s = v >= 1e6 ? (v / 1e6).toFixed(v >= 1e7 ? 0 : 1) + "M" : v >= 1e3 ? (v / 1e3).toFixed(v >= 1e4 ? 0 : 1) + "k" : String(Math.round(v));
  return (c < 0 ? "-$" : "$") + s.replace(/\.0(?=[kM])/, "");
};
const canTab = (id) => !!id && [...secsFor(S.me.user.role), ...tabsFor(S.me.user.role)].some((x) => x.id === id);
function kpiVal(k) {
  if (k.value === null || k.value === undefined) return "—";
  if (k.fmt === "money") return money(k.value).replace(/\.00$/, "");
  if (k.fmt === "pct") return k.value + "%";
  if (k.fmt === "text") return esc(k.value);
  return num(k.value);
}
// O'zgarish belgisi: rang faqat yaxshi/yomon ma'nosida, yonida doim strelka va son (rangsiz ham o'qiladi)
function deltaChip(delta, good = "up") {
  if (delta === null || delta === undefined) return "";
  const flat = Math.abs(delta) < 0.5, up = delta > 0;
  const tone = flat || good === "none" ? "flat" : up === (good === "up") ? "good" : "bad";
  const v = Math.abs(delta) < 10 ? Math.abs(delta).toFixed(1).replace(/\.0$/, "") : Math.round(Math.abs(delta));
  return `<span class="delta ${tone}" title="O'tgan davrga nisbatan">${flat ? "" : icon(up ? "arrowUp" : "arrowDown", 12)}${flat ? "0%" : (up ? "+" : "−") + v + "%"}</span>`;
}
// Kichik trend chizig'i (KPI ichida): karta kengligiga cho'ziladi, chiziq qalinligi 2px saqlanadi, ostida ~10% maydon
function spark(values) {
  if (!values || values.length < 2 || !values.some((v) => v)) return "";
  const n = values.length, max = Math.max(...values), min = Math.min(0, ...values), W = 100, H = 30;
  const x = (i) => (i * W) / (n - 1), y = (v) => 2 + (H - 4) * (1 - (v - min) / (max - min || 1));
  const pts = values.map((v, i) => `${x(i).toFixed(2)},${y(v).toFixed(2)}`).join("L");
  return `<svg class="spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><path class="a" d="M0,${H}L${pts}L${W},${H}Z"/><path class="l" d="M${pts}"/></svg>`;
}
function dashKpi(k) {
  const tag = canTab(k.tab) ? `button data-act="tab" data-tab="${k.tab}"` : "div";
  return `<${tag} class="dk" ${k.hint ? `title="${esc(k.label)}: ${esc(k.hint)}"` : ""}>
    <span class="dk-l">${esc(k.label)}</span>
    <span class="dk-v num">${kpiVal(k)}</span>
    <span class="dk-f">${deltaChip(k.delta, k.good)}<span class="dk-h">${esc(k.hint || "")}</span></span>
    ${spark(k.spark)}</${tag.split(" ")[0]}>`;
}
const weekTitle = (iso) => {
  const [y, m, d] = iso.split("-").map(Number), e = new Date(y, m - 1, d + 6);
  const mo = (i) => LOC.uz.months[i];
  return e.getMonth() === m - 1 ? `${d}–${e.getDate()} ${mo(m - 1)} haftasi` : `${d} ${mo(m - 1)} – ${e.getDate()} ${mo(e.getMonth())} haftasi`;
};
const weekShort = (iso) => { const [, m, d] = iso.split("-").map(Number); return `${d}-${LOC.uz.months[m - 1].slice(0, 3)}`; };
const ALERT_IC = { bad: "alert", warn: "clock", info: "inbox" };
function greet() {
  const h = +new Intl.DateTimeFormat("en-GB", { hour: "numeric", hour12: false, timeZone: S.tz }).format(new Date());
  return h < 5 ? "Xayrli tun" : h < 12 ? "Xayrli tong" : h < 18 ? "Xayrli kun" : "Xayrli kech";
}
function boardCard(title, sub, body, more = "", cls = "") {
  return `<section class="card dcard ${cls}"><div class="dcard-h"><div class="grow"><b>${esc(title)}</b>${sub ? `<div class="tiny">${sub}</div>` : ""}</div>${more}</div>${body}</section>`;
}
const moreBtn = (tab, label = "Hammasi") => (tab !== S.tab && canTab(tab) ? `<button class="btn ghost xs" data-act="tab" data-tab="${tab}">${esc(label)} ${icon("chevR", 14)}</button>` : "");

SCREENS.board = {
  load: () => api("dashboard"),
  top: (d) => {
    const name = d && !(d instanceof Error) ? d.name : S.me.user.name.split(" ")[0], day = fmtDate(new Date().toISOString(), true);
    return S.wide ? topbar(`${day} · raqamlar oy boshidan, o'tgan oyning shu kunlari bilan solishtiriladi`, `${greet()}, ${name}`) : topbar(`${greet()} · ${day}`, name);
  },
  head: (d) => SCREENS.board.top(d),
  view(d) {
    const ch = d.charts || {};
    const parts = [];
    parts.push(`<div class="dk-row">${d.kpis.map(dashKpi).join("")}</div>`);

    // diqqat talab qiladi — eng muhimi tepada
    const alerts = d.alerts.length
      ? `<div class="alist">${d.alerts.map((a) => `<button class="arow ${a.tone}" ${canTab(a.tab) ? `data-act="tab" data-tab="${a.tab}"` : "disabled"}>
          <span class="aic">${icon(ALERT_IC[a.tone], 16)}</span><span class="grow"><span class="at">${esc(a.label)}</span>${a.hint ? `<span class="as">${esc(a.hint)}</span>` : ""}</span>
          <b class="an num">${num(a.count)}</b>${icon("chevR", 14)}</button>`).join("")}</div>`
      : `<div class="allok">${icon("check", 18)}<div><b>Hammasi joyida</b><div class="tiny">Kechikkan ish, qarz yoki kutayotgan tekshiruv yo'q</div></div></div>`;
    const alertCard = boardCard("Diqqat talab qiladi", d.alerts.length ? `${d.alerts.reduce((a, x) => a + x.count, 0)} ta ish` : "", alerts, "", "b-alerts");

    // asosiy grafik: tushum (rahbar/moliya) yoki darslar
    let main = "";
    if (ch.revenue) {
      const days = d.week_dates.map((w, i) => ({ day: w, v: { rev: ch.revenue.values[i] } }));
      const total = ch.revenue.values.reduce((a, b) => a + b, 0);
      main = boardCard("Tushum — haftalar bo'yicha", `So'nggi 12 hafta · jami <b class="num">${esc(moneyShort(total))}</b>`,
        chartBox("b-rev", { keys: ["rev"], cls: { rev: "s1" }, names: { rev: "Tushum" }, days, h: 230, fmt: moneyShort, head: weekTitle, xlab: weekShort, label: "Haftalik tushum", zero: "Tushum yo'q" }),
        moreBtn("dash", "Moliya"));
    }
    let lessonsCard = "";
    if (ch.lessons) {
      const days = ch.lessons.dates.map((day, i) => ({ day, v: { done: ch.lessons.done[i], missed: ch.lessons.missed[i] } }));
      const done = ch.lessons.done.reduce((a, b) => a + b, 0), missed = ch.lessons.missed.reduce((a, b) => a + b, 0);
      lessonsCard = boardCard("Darslar — so'nggi 14 kun", `<b class="num">${done}</b> o'tildi · <b class="num">${missed}</b> qoldirildi`,
        chartBox("b-les", { keys: ["done", "missed"], cls: { done: "s1", missed: "s2" }, names: { done: "O'tildi", missed: "Qoldirildi" }, days, h: 210, label: "Kunlik darslar", zero: "Dars bo'lmagan" }),
        moreBtn("today", "Darslar"));
    }
    let leadsCard = "";
    if (ch.leads) {
      const days = d.week_dates.map((w, i) => ({ day: w, v: { n: ch.leads.values[i] } }));
      const f = ch.funnel || [], base = f[0]?.count || 0;
      const funnel = `<div class="funnel">${f.map((x, i) => `<div class="fstep"><span class="lbl">${esc(x.name)}</span>
          <span class="trk"><i class="${["s1", "sx", "s3", "s2"][i] || "s1"}" style="width:${base ? Math.max(1, (100 * x.count) / base) : 0}%"></i></span>
          <span class="val num">${num(x.count)}${i && base ? `<small>${Math.round((100 * x.count) / base)}%</small>` : ""}</span></div>`).join("")}</div>`;
      leadsCard = boardCard(S.me.user.role === "sales" && !can("leads.all") ? "Mening lidlarim" : "Lidlar", "Haftalik yangi lidlar · pastda — shu oy kelganlar qayerda",
        `${chartBox("b-leads", { keys: ["n"], cls: { n: "s1" }, names: { n: "Yangi lid" }, days, h: 150, head: weekTitle, xlab: weekShort, label: "Haftalik lidlar", zero: "Lid kelmagan" })}${funnel}`,
        moreBtn("crm", "Voronka"));
    }
    let agenda = "";
    if (d.agenda) {
      const a = d.agenda;
      agenda = boardCard("Bugungi darslar", `${a.total} ta · ${a.done} tasi o'tdi`, a.items.length
        ? `<div class="list">${a.items.map((x) => `<div class="item ag">
            <div class="ag-t num">${fmtTime(x.starts_at)}<span class="tiny">${x.duration} daq</span></div>
            <div class="grow"><div class="t">${x.live ? '<i class="live"></i> ' : ""}${esc(x.student)}</div><div class="s">${esc(x.teacher)}${x.kind === "trial" ? " · sinov" : x.kind === "makeup" ? " · qo'shimcha" : ""}</div></div>
            ${lessonPill(x.live && x.status === "scheduled" ? "in_progress" : x.status)}</div>`).join("")}</div>`
        : empty("calendar", a.total ? "Bugungi darslar tugadi" : "Bugun dars yo'q"), moreBtn("today", "Jadval"), "b-agenda");
    }
    const tasks = boardCard("Mening vazifalarim", d.tasks_total ? `${d.tasks_total} ta ochiq` : "", d.tasks.length
      ? `<div class="list">${d.tasks.map((x) => `<div class="item tk"><span class="dot ${x.severity === "red" || x.overdue ? "bad" : x.severity === "yellow" ? "warn" : "brand"}"></span>
          <div class="grow"><div class="t">${esc(x.title)}</div>${x.due_at ? `<div class="s ${x.overdue ? "late" : ""}">${x.overdue ? "Kechikdi · " : ""}${esc(relDay(x.due_at))} ${fmtTime(x.due_at)}</div>` : ""}</div></div>`).join("")}</div>`
      : empty("check", "Ochiq vazifa yo'q"), moreBtn("tasks"));
    let people = "";
    if (d.students) {
      const st = d.students, seg = [["active", "Faol", "s1"], ["frozen", "Muzlatilgan", "s4"], ["suspended", "To'xtatilgan", "s2"], ["leads", "Lid / sinov", "sx"]];
      const tot = seg.reduce((a, [k]) => a + (st[k] || 0), 0);
      people = boardCard("O'quvchilar tarkibi", `${num(tot)} kishi`, `<div class="stack tall">${seg.filter(([k]) => st[k]).map(([k, , c]) => `<i class="${c}" style="flex:${st[k]}" title="${esc(k)}"></i>`).join("") || '<i style="flex:1;background:var(--surface-2)"></i>'}</div>
        <div class="legend">${seg.map(([k, n, c]) => `<span><em class="${c}"></em>${n}<b>${num(st[k] || 0)}</b></span>`).join("")}</div>
        <div class="risk"><span class="tiny">Ketib qolish xavfi</span>${pill(st.risk.high ? "bad" : "grey", `yuqori ${st.risk.high}`)}${pill(st.risk.medium ? "warn" : "grey", `o'rta ${st.risk.medium}`)}${pill("grey", `past ${st.risk.low}`)}</div>`,
      moreBtn("students"));
    }
    let lms = "";
    if (d.lms) {
      lms = boardCard("Ta'lim platformasi", "", `<div class="mini-stats">
          <div><span class="v num">${num(d.lms.waiting)}</span><span class="k">tekshiruv kutmoqda${d.lms.oldest_h !== null ? ` · eng eskisi ${d.lms.oldest_h} soat` : ""}</span></div>
          <div><span class="v num">${num(d.lms.active_7d)}</span><span class="k">o'quvchi 7 kunda mashq qildi</span></div></div>`, moreBtn("lms_review", "Tekshirish"));
    }
    const left = [main, lessonsCard, leadsCard].filter(Boolean);
    let right = [alertCard, agenda, tasks, people, lms].filter(Boolean);
    // grafik bitta bo'lsa — ustunlar teng bo'lsin: bugungi darslar va tarkib chap tomonga
    if (left.length === 1) { left.push(...[agenda, people].filter(Boolean)); right = right.filter((x) => !left.includes(x)); }
    if (!left.length) return parts.join("") + `<div class="bgrid one"><div class="bcol-l">${right.join("")}</div></div>`;
    return parts.join("") + `<div class="bgrid"><div class="bcol-l">${left.join("")}</div><div class="bcol-r">${right.join("")}</div></div>`;
  },
};

// ================================================================== RAHBAR DASHBOARDI: Sotuv, Marketing, KPI, Moliya, Ta'lim
// Rahbarning Excel shablonlaridagi mantiq: Reja → Fakt → Prognoz, voronka foizi lid sonidan, CPL/CAC/ROI, KPI = mukofot × indeks × koeffitsient.
// Hisob serverda (services/exec_dash.py). Bu yerda faqat ko'rsatiladi; nolga bo'linadigan joyda «—».
const X_SECS = [["sales", "Sotuv", "trend"], ["marketing", "Marketing", "send"], ["kpi", "KPI", "coin"], ["finance", "Moliya", "wallet"], ["study", "Ta'lim", "grad"]];
const X_CH = { lead: "s1", old: "s2", ref: "s3", other: "sx" };
const X_PART = { aware: "s1", value: "s2", sales: "s3", resale: "s4" };
const nil = (v) => v === null || v === undefined;
const xm = (c) => (nil(c) ? "—" : money(c).replace(/\.00$/, ""));
const xn = (v, unit = "") => (nil(v) ? "—" : num(v) + unit);
const xpc = (v) => xn(v, "%");
const xk = (v, cur) => (nil(v) ? "—" : cur === "usd" ? "$" + num(v) : uzs(v));
const xu = (v, unit) => (nil(v) ? "—" : unit === "$" ? "$" + num(v) : unit === "%" ? v + "%" : num(v) + (unit && unit !== "ball" && unit !== "ta" ? " " + unit : ""));
const xgap = (v, f = xm, good = "up") => (nil(v) ? "—" : `<b class="${v === 0 ? "" : v > 0 === (good === "up") ? "c-ok" : "c-bad"}">${v > 0 ? "+" : ""}${f(v)}</b>`);
const xDay = (iso) => { const [y, m, d] = iso.split("-").map(Number); return `${d}-${LOC.uz.months[m - 1].slice(0, 3)}, ${LOC.uz.wd[new Date(y, m - 1, d).getDay()].slice(0, 2).toLowerCase()}`; };
const xMonth = (k) => { const [y, m] = k.split("-").map(Number); const n = LOC.uz.months[m - 1]; return `${n[0].toUpperCase()}${n.slice(1)} ${y}`; };
// Bajarilish chizig'i: to'lgan qismi — fakt, tikcha — bugungi kunga kelib bo'lishi kerak bo'lgan joy
const xbar = (pct, due) => `<span class="xbar" ${nil(due) ? "" : `title="Bugungi kunga kelib ${due}% bo'lishi kerak"`}><i style="width:${Math.max(0, Math.min(100, pct || 0))}%"></i>${nil(due) || due >= 100 ? "" : `<em style="left:${due}%"></em>`}</span>`;
const xdone = (pct, due) => (nil(pct) ? "—" : `<span class="xdone"><b class="num">${pct}%</b>${xbar(pct, due)}</span>`);
// Jadval: head — tayyor <tr>lar, total — «Umumiy» qatori (Excel'dagidek), birinchi ustun yonga surganda joyida turadi
const xt = (head, rows, total = "", cls = "") => `<div class="table-wrap card xt ${cls}"><table class="tbl"><thead>${head}</thead><tbody>${total}${rows.join("")}</tbody></table></div>`;
const xh = (cols) => `<tr>${cols.map((c, i) => `<th class="${i ? "r" : ""}">${esc(c)}</th>`).join("")}</tr>`;
const xr = (cells, cls = "") => `<tr class="${cls}">${cells.map((c, i) => `<td class="${i ? "r num" : ""}">${c}</td>`).join("")}</tr>`;
const xsec = (title, sub, act = "") => `<div class="x-h"><div class="grow"><h2>${esc(title)}</h2>${sub ? `<div class="tiny">${sub}</div>` : ""}</div>${act ? `<div class="btns">${act}</div>` : ""}</div>`;
const xbtn = (d, act, label, ic = "pen", attrs = "") => (d.can_edit ? `<button class="btn soft sm" data-act="${act}" ${attrs}>${icon(ic, 15)} ${esc(label)}</button>` : "");
// Davr nomi: bosh sahifada doim oy, bo'limlarda oxirgi 7/30/90 kun ham bo'ladi
const xWhen = (d) => (d.month.monthly ? xMonth(d.month.key) : `Oxirgi ${d.month.total} kunda`);
const xIn0 = (d) => (d.month.monthly ? "Bu oyda" : "Bu davrda");
const xDue = (d) => (d.month.current ? Math.round((100 * d.month.passed) / d.month.total) : null);
const xnotes = (xs) => { const l = xs.filter(Boolean); return l.length ? `<div class="x-notes">${l.map(([cls, html]) => `<div class="note ${cls}">${icon(cls === "bad" ? "alert" : "help", 16)}<span>${html}</span></div>`).join("")}</div>` : ""; };

// ---- 5 ta karta. Karta ma'lumoti bitta joyda: bosh sahifadagi karta ham, bo'lim tepasidagi qator (xTop) ham shundan
const X_CARD = {
  sales(d) {
    const s = d.sales, own = !s.money && s.sellers.find((r) => r.id === S.me.user.id), t = own || s.total;
    return { v: xm(t.fact), k: own ? "mening tushumim" : "tushum", delta: deltaChip(s.delta), pct: t.pct, due: xDue(d), none: "Reja qo'yilmagan",
      rows: [s.plans && ["Reja", xm(t.plan)], d.month.monthly && ["Prognoz", xm(t.forecast)], ["Yangi sotuv", xn(own ? own.new : s.new, " ta")]].filter(Boolean) };
  },
  marketing(d) {
    const m = d.marketing, w = m.weekly;
    return { v: xm(m.total.budget), k: "byudjet", delta: deltaChip(m.delta_budget, "none"), pct: w.planned ? share(w.total.revenue, w.total.plan) : null, due: w.planned ? share(w.due, w.total.plan) : null, none: "ROI rejasi qo'yilmagan",
      rows: [["Lid · CPL", `${xn(m.total.leads)} · ${xm(m.total.cpl)}`], ["Sotuv · CAC", `${xn(m.total.sales)} · ${xm(m.total.cac)}`], ["ROI", xpc(m.total.roi)]] };
  },
  kpi(d) {
    const k = d.kpi;
    return { v: xpc(k.avg), k: "o'rtacha bajarilish", pct: k.avg, none: !k.rows.length ? "KPI belgilanmagan" : d.month.passed ? "Fakt hali yo'q" : "Oy hali boshlanmagan",
      rows: [["Oylik", xk(k.total.fixed, k.cur)], ["KPI va savdo", xk(k.total.kpi + k.total.own, k.cur)], ["Jami", xk(k.total.all, k.cur)]] };
  },
  finance(d) {
    const f = d.finance, profit = f.pnl[f.pnl.length - 1];
    return { v: xm(f.profit), k: "sof foyda", delta: "", pct: profit.done, due: xDue(d), none: nil(f.margin) ? "Tushum yo'q" : `Marja ${f.margin}%`,
      rows: [["Tushum", xm(f.gross)], ["Xarajat", xm(f.cost)], ["Qarz", f.snap ? `${xm(f.debt)} · ${f.debt_n} ta` : "—"]] };
  },
  study(d) {
    const e = d.study;
    return { v: xn(e.live), k: "faol o'quvchi", delta: "", pct: e.lessons.attendance, none: "Dars o'tilmagan", bar: "davomat",
      rows: [["Keldi · ketdi", `${xn(e.flow.came)} · ${xn(e.flow.left)}`], ["O'tilgan dars", `${xn(e.lessons.done)} / ${xn(e.lessons.planned)}`], ["Saqlab qolish", xpc(e.retention)]] };
  },
};
const xCap = (t) => t[0].toUpperCase() + t.slice(1);
// Kartochkalar qatori: ustunlar soni kartochkalar soniga qarab, bo'sh katak qolmaydi
const xTiles = (xs) => { const t = xs.filter(Boolean), n = t.length; return `<div class="kpis x-kpis n" style="--n:${n > 6 ? Math.ceil(n / 2) : n};--m:${n % 4 ? 3 : 4}">${t.join("")}</div>`; };
// Bo'lim sahifasining tepasi: bosh sahifadagi karta — o'sha sonlar, qator ko'rinishida
function xTop(id, d, extra = []) {
  const c = X_CARD[id](d);
  return xTiles([kpi(esc(xCap(c.k)), c.v, `${c.delta || ""}${nil(c.pct) ? (c.delta ? "" : esc(c.none)) : `<span class="x-tb">${xbar(c.pct, c.due)}<b class="num">${c.pct}%</b> ${esc(c.bar || "")}</span>`}`), ...c.rows.map(([a, b]) => kpi(esc(a), b)), ...extra]);
}
// Davr qatori: oy tanlash va kunlar hisobi
const xBarTop = (d) => (d.month.monthly ? `<div class="x-bar">${periodNav()}<div class="x-days"><span>O'tgan kun <b class="num">${d.month.passed}</b></span><span>Qolgan <b class="num">${d.month.left}</b></span><span>Umumiy <b class="num">${d.month.total}</b></span></div></div>`
  : `<div class="tiny">${esc(xDay(d.month.first))} dan ${esc(xDay(d.month.last))} gacha. Reja va prognoz oy bo'yicha hisoblanadi, shuning uchun faqat «Oy»da chiqadi.</div>`);
const xFunnel = (steps) => { const n0 = steps[0].n; return `<div class="funnel x-fn"><div class="fstep x-fh"><span>Bosqich</span><span></span><span class="val">Soni · konversiya</span></div>${steps.map((x) => `<div class="fstep"><span class="lbl">${esc(x.name)}</span>
    <span class="trk"><i style="width:${n0 ? Math.max(x.n ? 1 : 0, (100 * x.n) / n0) : 0}%"></i></span><span class="val num"><b>${num(x.n)}</b><small>${xpc(x.pct)}</small></span></div>`).join("")}</div>`; };
function xCards(d) {
  const cards = Object.fromEntries(X_SECS.map(([id]) => [id, X_CARD[id](d)]));
  const cur = xCur();
  return `<div class="x-cards" role="tablist" aria-label="Ko'rsatkichlar">${X_SECS.map(([id, name, ic]) => {
    const c = cards[id];
    return `<button class="x-card" role="tab" aria-selected="${cur === id}" data-act="x-sec" data-v="${id}">
      <span class="x-t"><span class="ic">${icon(ic, 17)}</span>${esc(name)}</span>
      <span class="x-v num">${c.v}</span><span class="x-k">${esc(c.k)}${c.delta || ""}</span>
      <span class="x-b">${nil(c.pct) ? `<span class="tiny">${esc(c.none)}</span>` : `${xbar(c.pct, c.due)}<b class="num">${c.pct}%</b>${c.bar ? `<span class="tiny">${esc(c.bar)}</span>` : ""}`}</span>
      <span class="x-r">${c.rows.map(([a, b]) => `<span>${esc(a)}<b class="num">${b}</b></span>`).join("")}</span></button>`;
  }).join("")}</div>`;
}
const xCur = () => (X_SECS.some(([x]) => x === S.filter.xs) ? S.filter.xs : "sales");

// ---- 1. Sotuv
function xSales(d) {
  const s = d.sales, due = xDue(d), t = s.total, n0 = s.funnel[0].n, ch = s.channels, keys = s.daily.some((x) => ch.some((c) => x.v[c.key])) ? ch.map((c) => c.key) : [];
  const planRow = (r, cls = "") => xr([cls ? "Umumiy" : `<b>${esc(r.name)}</b>${r.active === false && r.id ? ' <span class="tiny">o\'chirilgan</span>' : ""}`, xm(r.plan), `<b>${xm(r.fact)}</b>`, xdone(r.pct, due), xm(r.forecast), xgap(r.gap)], cls);
  const pf = (x) => (s.plans ? [xm(x.plan), `<b>${xm(x.fact)}</b>`] : [`<b>${xm(x.fact)}</b>`]);
  const chRow = (r, cls = "") => xr([cls ? "Umumiy" : `<b>${esc(r.name)}</b>`, ...ch.flatMap((c) => pf(r.ch[c.key])), ...pf(r)], cls);
  const chHead = s.plans ? `<tr><th rowspan="2">Menejer</th>${ch.map((c) => `<th colspan="2" class="g">${esc(c.name)}</th>`).join("")}<th colspan="2" class="g">Umumiy</th></tr><tr>${"<th class=\"r g\">Reja</th><th class=\"r\">Fakt</th>".repeat(ch.length + 1)}</tr>` : xh(["Menejer", ...ch.map((c) => c.name), "Umumiy"]);
  const funnel = boardCard("Sotuv voronkasi", `${esc(xWhen(d))}${d.month.monthly ? ": shu oyda" : ""} kelgan lidlar · foiz lid sonidan`, n0 ? xFunnel(s.funnel) : empty("kanban", `${xIn0(d)} lid kelmagan`), moreBtn("crm", "Voronka"));
  const none = `<div class="card">${empty("users", "Sotuvchi yo'q", "Xodimlar bo'limida sotuv menejerini qo'shing")}</div>`;
  return `${s.money ? `<div class="x-two">${funnel}
    ${boardCard("Kunlik sotuv", `${s.new} ta yangi sotuv · o'rtacha chek ${xm(s.avg)}`, keys.length ? chartBox("x-sales", { keys, cls: X_CH, names: Object.fromEntries(ch.map((c) => [c.key, c.name])), days: s.daily, h: 230, fmt: moneyShort, tipFmt: xm, label: "Kunlik sotuv kanallar bo'yicha", zero: "Sotuv yo'q" }) : empty("chart", `${xIn0(d)} sotuv yo'q`))}</div>` : funnel}
    ${s.plans ? `${xsec("Reja va fakt", "Prognoz = fakt ÷ o'tgan kun × oydagi kun", xbtn(d, "x-plan-sales", "Reja kiritish"))}
    ${s.sellers.length ? xt(xh(["Menejer", "Reja", "Fakt", "Bajarildi", "Prognoz", "Prognoz − reja"]), s.sellers.map((r) => planRow(r)), s.money ? planRow(t, "sum") : "") : none}` : ""}
    ${xnotes([s.money ? null : ["", "Tushum va reja faqat o'zingizniki ko'rinadi. Lid, sotuv soni va konversiya hammaniki."], nil(t.gap) ? null : t.gap < 0 ? ["bad", `Prognoz bo'yicha rejaga yetmayapti: <b>${xm(-t.gap)}</b>`] : ["", `Prognoz bo'yicha reja bajariladi, ortig'i <b>${xm(t.gap)}</b>`],
      s.held.n ? ["warn", `<b>${xm(s.held.sum)}</b> (${s.held.n} ta Zelle/so'm to'lov) hali tekshirilmagan, shuning uchun faktga qo'shilmagan. ${canTab("payments") ? `<a href="#" data-act="tab" data-tab="payments">Tekshirish</a>` : ""}`] : null])}
    ${s.sellers.length ? `${xsec("Menejerlar kanallar kesimida", "Eski baza: takroriy to'lovlar va ko'chirilgan o'quvchilar")}
      ${xt(chHead, s.sellers.map((r) => chRow(r)), s.money ? chRow(t, "sum") : "", s.plans ? "x-gr" : "")}
      ${xsec("Menejerlar voronkasi", `${d.month.monthly ? "Shu oyda" : "Shu kunlarda"} kelgan lidlar bo'yicha`)}
      ${xt(xh(["Menejer", "Lid", "Aloqa", "Uchrashuv", "Taklif", "Sotuv", "Konversiya", "Yangi sotuv", "O'rtacha chek"]), s.sellers.map((r) => xr([`<b>${esc(r.name)}</b>`, ...["lead", "contact", "meeting", "offer", "sale"].map((k) => num(r.funnel[k])), `<b>${xpc(r.conv)}</b>`, num(r.new), xm(r.avg)])),
        xr(["Umumiy", ...s.funnel.map((x) => num(x.n)), xpc(n0 ? Math.round((1000 * s.funnel[4].n) / n0) / 10 : null), num(s.new), xm(s.avg)], "sum"))}` : ""}
    ${xnotes([s.late_sales ? ["", `Yangi sotuvlarning ${s.late_sales} tasi oldinroq kelgan yoki lidi yo'q mijozlardan. Ular «Yangi sotuv»da bor, voronkada yo'q.`] : null,
      s.won_unpaid ? ["warn", `Voronkada ${s.won_unpaid} ta lid «To'lov qildi» bosqichida, lekin tasdiqlangan to'lovi yo'q. Ular sotuv deb sanalmadi.`] : null])}`;
}

// ---- 2. Marketing
function xMarketing(d) {
  const m = d.marketing, t = m.total, P = m.parts, w = m.weekly, W = w?.total, sp = (v) => (m.known ? xm(v) : "—");
  const money0 = d.money !== false;  // reklama tushumini ko'rish ruxsati (bosh sahifada doim bor)
  const days = m.daily.map((r) => ({ day: r.day, v: r.parts })), keys = m.daily.some((r) => r.budget) ? P.map((p) => p.key) : [];
  const row = (name, r, cls = "") => xr([name, ...P.map((p) => sp(r.parts[p.key])), `<b>${sp(r.budget)}</b>`, num(r.leads), xm(r.cpl), num(r.sales), xm(r.cac)], cls);
  const wk = (r) => xr([`<b>${r.n}-hafta</b> <span class="tiny">${dayShort(r.from)}–${dayShort(r.to)}</span>`, xm(r.budget), num(r.sales), xm(r.cac), `<b>${xm(r.revenue)}</b>`, xpc(r.roi), xm(r.plan), xgap(r.gap)], r.now ? "now" : r.started ? "" : "dim");
  const spend = can("marketing.spend") ? `<button class="btn soft sm" data-act="x-spend">${icon("plus", 15)} Xarajat qo'shish</button>` : "";
  return `${xTiles([kpi("Umumiy byudjet", sp(t.budget), m.known ? deltaChip(m.delta_budget, "none") : "bo'linmaydi"), kpi("Lidlar", num(t.leads), deltaChip(m.delta_leads)), kpi("CPL", xm(t.cpl), "byudjet ÷ lid"),
      kpi("Yangi sotuv", num(t.sales), money0 ? xm(t.revenue) : ""), kpi("CAC", xm(t.cac), "byudjet ÷ sotuv"), money0 && kpi("ROI", xpc(t.roi), "(tushum − byudjet) ÷ byudjet")])}
    ${xnotes([m.known ? null : ["warn", "Reklama xarajati menejer va kanal bo'yicha bo'linmaydi. Byudjet, CPL, CAC va ROI manba yoki kampaniya tanlanganda chiqadi."],
      m.left_out ? ["warn", `Oy bo'yicha, sanasiz kiritilgan <b>${xm(m.left_out)}</b> xarajat bu yerga qo'shilmadi. U faqat «Oy» ko'rinishida hisoblanadi.`] : null])}
    ${boardCard("Kunlik byudjet", "Byudjetning 4 qismi bo'yicha", keys.length ? chartBox("x-mk", { keys, cls: X_PART, names: Object.fromEntries(P.map((p) => [p.key, p.name])), days, h: 220, fmt: moneyShort, tipFmt: xm, label: "Kunlik reklama byudjeti", zero: "Xarajat yo'q" }) : empty("chart", m.known ? `${xIn0(d)} reklama xarajati yo'q` : "Bu filtrda xarajat bo'linmaydi"), moreBtn("adcab", "Reklama kabineti"))}
    ${xsec("Kunlik jadval", m.meta ? "Meta xarajati o'zi olinadi, boshqa manbalarni qo'lda qo'shing" : "Meta reklama ulanmagan, xarajat qo'lda kiritiladi", spend + (m.camps.length ? xbtn(d, "x-parts", "Kampaniya qismlari", "sort") : ""))}
    ${xt(xh(["Sana", ...P.map((p) => p.name.replace(" uchun", "")), "Umumiy byudjet", "Lidlar soni", "CPL", "Sotuv soni", "CAC"]), [...(m.undated ? [row(`Sana ko'rsatilmagan`, m.undated)] : []), ...m.daily.map((r) => row(esc(xDay(r.day)), r, r.day === d.month.today ? "now" : ""))], row("Umumiy", t, "sum"), "x-tall")}
    ${xnotes([m.unconverted.length ? ["bad", `Valyutasi dollarga o'girilmagan akkaunt: <b>${esc(m.unconverted.join(", "))}</b>. Uning xarajati bu hisobda yo'q.`] : null])}
    ${w ? `${xsec("Haftalik ROI rejasi", `ROI (summa): shu haftadagi yangi sotuvlar tushumi · 15 hafta, ${esc(dayShort(w.start))} dan`, xbtn(d, "x-weeks", w.planned ? "Rejani o'zgartirish" : "Reja kiritish"))}
    ${xt(xh(["Hafta", "Umumiy byudjet", "Sotuv soni", "CAC", "ROI (summa)", "ROI", "Reja", "Farq"]), w.rows.map(wk),
      xr(["Umumiy", xm(W.budget), num(W.sales), xm(W.cac), xm(W.revenue), xpc(W.roi), xm(W.plan), xgap(nil(W.plan) ? null : W.revenue - W.plan)], "sum")
      + (w.planned ? xr(["Bugungi kunga kelib bo'lishi kerak edi", "", "", "", "", "", xm(w.due), xgap(w.due_gap)], "due") : ""))}
    ${xnotes([w.undated ? ["warn", `Sanasi yozilmagan <b>${xm(w.undated)}</b> xarajat haftalarga qo'shilmadi.`] : null])}` : ""}
    ${xsec("Kontentlar", `${d.month.monthly ? "Shu oyda" : "Shu kunlarda"} kelgan lidlar va ularning to'lovi · CAC${money0 ? " va ROI" : ""} har bir reklama bo'yicha`)}
    ${m.content.length ? xt(xh(["Kontent", "Ko'rishlar", "Byudjet", "Kliklar", "Lidlar", "Sotuv", "CAC", "ROI", "Marketing qismi"]), m.content.map((x) => xr([`<div class="x-ad"><b>${esc(x.name)}</b>${x.campaign ? `<span class="tiny">${esc(x.campaign)}</span>` : ""}</div>`, m.known ? num(x.views) : "—", sp(x.budget), m.known ? num(x.clicks) : "—", num(x.leads), num(x.sales), xm(x.cac), xpc(x.roi), esc(x.part_name || "—")])), "", "x-tall") : `<div class="card">${empty("chart", `${xIn0(d)} kontent ma'lumoti yo'q`)}</div>`}`;
}

// ---- 3. KPI
// Xodim kartasi — rahbar bergan Excel'dagi ustunlar: KPI (reja, fakt, indeks, koeffitsient, qiymati, jami), shaxsiy savdo, oylik, umumiy ish haqi
const xTone = (v, R) => (nil(v) ? "none" : v <= 100 * (R.coefs[0]?.[0] ?? 0.6) ? "bad" : v <= 100 * (R.coefs[1]?.[0] ?? 0.85) ? "warn" : "ok");
const xBar = (v, tone) => `<span class="kp-bar ${tone}"><i style="width:${Math.max(0, Math.min(100, v || 0))}%"></i></span>`;
const xKs = (v, cur) => (cur === "usd" ? xk(v, cur) : uzs(v).replace(/ so'm$/, ""));  // karta ichida so'm yozuvi takrorlanmaydi — pastdagi jamida bor
const xPhotos = new Map();  // rasm fayli → blob havola (sahifa yopilguncha)
function xAva(u) {
  const url = u.photo && xPhotos.get(u.photo);
  return `<div class="avatar kp-ava" ${u.photo && !url ? `data-photo="${esc(u.photo)}" data-uid="${u.id}"` : ""}>${url ? `<img src="${url}" alt="">` : esc(initials(u.name))}</div>`;
}
// Rasm fayli kirish kaliti bilan olinadi, shuning uchun karta chizilgach yuklanadi
function xPhotoHook() {
  document.querySelectorAll(".kp-ava[data-photo]").forEach((el) => {
    const f = el.dataset.photo;
    el.removeAttribute("data-photo");
    authBlobUrl(`staff/${el.dataset.uid}/profile/file/photo`).then((url) => {
      xPhotos.set(f, url);
      el.innerHTML = `<img src="${url}" alt="">`;
    }).catch(() => { /* rasm ochilmasa — ismning bosh harflari qoladi */ });
  });
}
function xPerson(d, r) {
  const { cur, rules: R } = d.kpi, tone = xTone(r.score, R);
  const cells = (xs) => `<dl class="kp-c">${xs.map(([k, v, b]) => `<div><dt>${k}</dt><dd class="num${b ? " b" : ""}">${v}</dd></div>`).join("")}</dl>`;
  const box = (ic, no, name, fact, plan, done, t, xs) => `<div class="kp-i ${t}"><div class="kp-t"><i class="kp-ic">${icon(ic, 16)}</i><div class="kp-nm"><span class="tiny">${no}</span><b>${esc(name)}</b></div>
    <div class="kp-v" title="Fakt / Reja"><b class="num">${fact}</b><span class="num">/ ${plan}</span></div></div>${xBar(done, t)}${cells(xs)}</div>`;
  const items = r.items.map((x, i) => { const t = xTone(x.index, R);
    return box(t === "ok" ? "check" : t === "none" ? "help" : "alert", `KPI ${i + 1} · ${num(x.share)}%${x.lower ? " · kami yaxshi" : ""}`, x.name, nil(x.fact) && x.manual && d.can_edit ? `<button class="lnk" data-act="x-kpi" data-id="${r.id}">kiriting</button>` : xu(x.fact, x.unit), xu(x.plan, x.unit), x.index, t,
      [["Indeks", xpc(x.index)], ["Koeffitsient", "×" + x.coef], ["Qiymati", xKs(x.reward, cur)], ["Jami", xKs(x.bonus, cur), 1]]); }).join("");
  const o = r.own, ot = !o || nil(o.done) ? "none" : o.done >= 100 ? "ok" : o.pct ? "warn" : "bad";
  return `<article class="card kp" aria-label="${esc(r.name)}">
    <div class="kp-h">${xAva(r)}<div class="kp-who"><b>${esc(r.name)}</b><span class="tiny">${icon("brief", 13)} ${esc(ROLE_NAMES[r.role] || r.role)}${r.active ? "" : " · o'chirilgan"}</span></div>
      ${r.items.length ? `<div class="kp-sc"><span class="tiny">KPI BALLI</span><div class="kp-n ${tone}"><b class="num">${nil(r.score) ? "—" : num(Math.round(r.score))}</b><span class="num">/ 100</span></div>${xBar(r.score, tone)}</div>` : ""}</div>
    ${items}
    ${o ? box("trend", "Shaxsiy savdo", "Sotuv rejasi", xm(o.fact), xm(o.plan), o.done, ot, [["Bajarilishi", xpc(o.done)], ["Foizi", nil(o.pct) ? "—" : o.pct + "%"], ["Jami", xKs(o.bonus, cur), 1]]) : ""}
    ${o?.no_rate ? `<div class="note warn">${icon("alert", 16)}<span>Dollar kursi yo'q, savdo bonusi so'mga o'girilmadi.</span></div>` : ""}
    <div class="kp-f"><div><span class="tiny">Oylik</span><b class="num">${xk(r.fixed, cur)}</b></div><div class="all"><span class="tiny">Umumiy ish haqi</span><b class="num">${xk(r.total, cur)}</b></div>${d.can_edit ? `<button class="icon-btn" data-act="x-kpi" data-id="${r.id}" title="KPI shartini o'zgartirish" aria-label="${esc(r.name)}: KPI shartini o'zgartirish">${icon("pen", 17)}</button>` : ""}</div>
  </article>`;
}
function xKpi(d) {
  const k = d.kpi, cur = k.cur, T = k.total, R = k.rules, mx = Math.max(0, ...k.rows.map((r) => r.items.length));
  const own = (r) => (r.own ? xk(r.own.bonus, cur) : "—");
  const sum = k.rows.length ? xt(xh(["Xodim", "Oylik", ...Array.from({ length: mx }, (_, i) => `KPI ${i + 1}`), "Shaxsiy savdo", "Jami"]), k.rows.map((r) => xr([`<b>${esc(r.name)}</b>`, xk(r.fixed, cur), ...Array.from({ length: mx }, (_, i) => (r.items[i] ? xk(r.items[i].bonus, cur) : "—")), own(r), `<b>${xk(r.total, cur)}</b>`])),
    xr(["Umumiy", xk(T.fixed, cur), ...Array.from({ length: mx }, (_, i) => xk(k.rows.reduce((a, r) => a + (r.items[i]?.bonus || 0), 0), cur)), xk(T.own, cur), xk(T.all, cur)], "sum"))
    : `<div class="card">${empty("coin", "KPI hali belgilanmagan", d.can_edit ? "Pastdagi ro'yxatdan xodimni tanlang: oylik, KPI rejasi va mukofotini yozing" : "Rahbar KPI shartini kiritgach shu yerda chiqadi")}</div>`;
  return `${xsec("Xodimlar KPI", "Har bir ko'rsatkich: fakt / reja. Jami = qiymati × indeks × koeffitsient", xbtn(d, "x-rules", "KPI sozlamalari", "cog"))}
    ${k.rows.length ? `<div class="kp-grid">${k.rows.map((r) => xPerson(d, r)).join("")}</div>` : ""}
    ${k.rows.length ? xsec("Ish haqi hisobi", `Jami = oylik + KPI bonuslari + shaxsiy savdo${cur === "uzs" && k.rate ? ` · kurs $1 = ${uzs(Math.round(k.rate))}` : ""}`, moreBtn("payroll", "Oyliklar")) : ""}
    ${sum}${xnotes([k.missing ? ["warn", `${k.missing} ta ko'rsatkichda fakt yo'q (qo'lda kiritilmagan yoki bu oy ma'lumoti yo'q). Ularning bonusi 0.`] : null])}
    ${k.none.length ? boardCard("KPI belgilanmagan xodimlar", `${k.none.length} kishi`, `<div class="list">${k.none.map((u) => `<div class="item"><div class="avatar xs">${esc(initials(u.name))}</div><div class="grow"><div class="t">${esc(u.name)}</div><div class="s">${esc(ROLE_NAMES[u.role] || u.role)}</div></div>${xbtn(d, "x-kpi", "KPI belgilash", "plus", `data-id="${u.id}"`)}</div>`).join("")}</div>`) : ""}
    ${xsec("Hisob qoidalari", "Koeffitsient va shaxsiy savdo foizi")}
    <div class="x-two">${boardCard("Koeffitsient", "Indeks (fakt ÷ reja) bo'yicha", `<div class="table-wrap xt flat"><table class="tbl"><thead>${xh(["Bajarilishi", "Koeffitsient"])}</thead><tbody>${R.coefs.map(([a, b], i) => xr([nil(a) ? `${Math.round(R.coefs[i - 1][0] * 100)}% dan yuqori` : `${Math.round(a * 1000) / 10}% gacha`, "×" + b])).join("")}</tbody></table></div>`)}
    ${boardCard("Shaxsiy savdo foizi", "Sotuv rejasi bajarilishi bo'yicha", `<div class="table-wrap xt flat"><table class="tbl"><thead>${xh(["Reja bajarilishi", "Sotuvdan foiz"])}</thead><tbody>${R.tiers.map(([a, b], i) => xr([nil(a) ? `${R.tiers[i - 1][0]}% dan yuqori` : `${a}% gacha${i === R.tiers.length - 1 ? " va yuqori" : ""}`, b + "%"])).join("")}</tbody></table></div>`)}</div>`;
}

// ---- 4. Moliya: holat → og'ish → prognoz → chora (rahbar bergan «Moliya paneli» mantig'i)
const X_ST = { ok: ["ok", "Yaxshi"], warn: ["warn", "Ehtiyot"], bad: ["bad", "Xavf"] };
const xst = (s) => (s ? pill(...X_ST[s]) : "—");
const xsm = (s) => (s ? `<span class="x-stm">${xst(s)}</span>` : "");  // telefonda holat nom ostida turadi
const xdev = (v, good) => (nil(v) ? "—" : `<span class="${!v || !good ? "" : v > 0 === (good === "up") ? "c-ok" : "c-bad"}">${v > 0 ? "+" : ""}${num(v)}%</span>`);
const xfu = (v, u) => (nil(v) ? "—" : u === "$" ? xm(v) : num(v) + (u === "%" ? "%" : ""));
const xmini = (rows, head, foot) => `<div class="table-wrap xt flat"><table class="tbl"><thead>${xh(head)}</thead><tbody>${rows.map((r) => xr(r)).join("")}${foot ? xr(foot, "sum") : ""}</tbody></table></div>`;
function xFinance(d) {
  const f = d.finance, R = f.rules, S3 = f.scenarios, cur = d.month.current, md = f.months.map((x) => ({ day: x.m + "-01", v: { rev: x.sum } }));
  const auto = (r) => (r.auto && !nil(r.plan) ? ` <span class="tiny" title="Reja kiritilmagan, o'zi hisoblandi">o'zi</span>` : "");
  const cells = (r) => [xfu(r.plan, r.unit) + auto(r), `<b>${xfu(r.fact, r.unit)}</b>`];
  const tail = (r) => [r.snap ? "hozirgi" : xfu(r.forecast, r.unit), xdev(r.dev, r.good), xfu(r.prev, r.unit), xdev(r.mom, r.good), xst(r.status)];
  const COLS = ["Prognoz", "Rejadan og'ish", "O'tgan oy", "O'tgan oyga", "Holat"];
  const pnl = f.pnl.map((r) => xr([(r.kind === "item" ? `<span class="x-sub">−\u00a0${esc(r.name)}</span>` : esc(r.name)) + xsm(r.status), ...cells(r), xpc(r.share), ...tail(r)], r.kind === "sum" ? "sum" : ""));
  const mc = (v) => (nil(v) ? "" : v >= R.good ? "c-ok" : v >= R.low ? "c-warn" : "c-bad");
  const G = f.actions.filter((a) => a.kind === "gross"), P = f.actions.filter((a) => a.kind === "profit"), sum = (xs, k) => xs.reduce((n, a) => n + a[k], 0);
  const sc = (name, k, fn) => [name, ...["low", "base", "high", "plan"].map((x) => (x === "base" ? `<b>${fn(S3[x][k])}</b>` : fn(S3[x][k])))];
  const gap = S3 && !nil(S3.plan.gross) ? S3.base.gross - S3.plan.gross : null;
  return `${xsec("Foyda-zarar", cur ? "Holat prognoz bo'yicha: fakt ÷ o'tgan kun × oydagi kun, keyin reja bilan solishtiriladi" : "Oy yopilgan: fakt reja bilan solishtiriladi", xbtn(d, "x-plan-fin", "Reja kiritish") + xbtn(d, "x-fin-rules", "Qoidalar", "sort"))}
    ${xt(xh(["Ko'rsatkich", "Reja", "Fakt", "Tushumdan", ...COLS]), pnl)}
    ${xsec("Asosiy ko'rsatkichlar", `Yomon tomonga ${num(R.ok)}% gacha chetlashsa «Yaxshi», ${num(R.warn)}% gacha «Ehtiyot», undan ortiq «Xavf»`)}
    ${xt(xh(["Ko'rsatkich", "Reja", "Fakt", ...COLS]), f.main.map((r) => xr([`<b>${esc(r.name)}</b>${xsm(r.status)}`, ...cells(r), ...tail(r)])))}
    ${xnotes([f.cash_known ? null : ["", `Kassa qoldig'i chiqishi uchun «Reja kiritish»da oy boshidagi kassani yozing.`],
      ["", `Kassa oqimi = tushum − Stripe komissiyasi − to'langan oyliklar − reklama xarajati. Ijara, soliq kabi platformaga yozilmaydigan chiqimlar unga kirmagan.`]])}
    ${S3 ? `<div class="x-two">${boardCard("Oy yakuni prognozi", "Pessimist: chora ko'rilmasa · Baza: choralarning ehtimoliy nafi bilan · Optimist: hammasi bajarilsa", `${xmini([sc("Tushum", "gross", xm), sc("Sof foyda", "profit", xm), sc("Sof marja", "margin", xpc), sc("Kassa oqimi", "flow", xm)], ["", "Pessimist", "Baza", "Optimist", "Reja"])}
        ${nil(gap) ? "" : `<div class="note ${S3.enough ? "" : "warn"}">${icon(S3.enough ? "check" : "alert", 16)}<span>Baza ssenariyda tushum rejadan <b>${xm(Math.abs(gap))}</b> ${gap < 0 ? "kam" : "ko'p"}${S3.enough ? "" : ", rejaning 90% iga yetmaydi"}.</span></div>`}`)}
      ${boardCard("Nima qilish kerak", "Kutilgan naf = to'liq naf × ehtimol", f.actions.length ? xmini([...G, ...P].map((a) => [`<div class="x-ad"><b>${esc(a.name)}</b><span class="tiny">${[a.n ? `${a.n} ta` : "", a.kind === "profit" ? "foydaga" : "tushumga"].filter(Boolean).join(" · ")}</span></div>`, xm(a.full), num(a.p) + "%", `<b>${xm(a.expected)}</b>`]),
        ["Chora", "To'liq naf", "Ehtimol", "Kutilgan naf"], G.length ? ["Tushumga jami", xm(sum(G, "full")), "", xm(sum(G, "expected"))] : null) : `<div class="allok">${icon("check", 18)}<div><b>Shoshilinch chora yo'q</b><div class="tiny">Qarz ham, tekshirilmagan to'lov ham yo'q</div></div></div>`, canTab("payments") ? moreBtn("payments", "To'lovlar") : "")}</div>` : ""}
    <div class="x-two">${boardCard("Tushum oylar bo'yicha", "Oxirgi 12 oy", chartBox("x-fin", { keys: ["rev"], cls: { rev: "s1" }, names: { rev: "Tushum" }, days: md, h: 230, fmt: moneyShort, tipFmt: xm, head: (x) => xMonth(x.slice(0, 7)), xlab: (x) => LOC.uz.months[+x.slice(5, 7) - 1].slice(0, 3), label: "Oylik tushum", zero: "Tushum yo'q" }), moreBtn("dash", "Moliya"))}
      ${boardCard("Oylik dinamika", cur ? "Joriy oy hali tugamagan" : "", xmini(f.trend.map((x) => [esc(xMonth(x.m)), `<b>${xm(x.gross)}</b>`, xm(x.margin1), xm(x.profit), xpc(x.margin), x.m === d.month.key && cur ? "—" : xdev(x.growth, "up")]), ["Oy", "Tushum", "Yalpi foyda", "Sof foyda", "Marja", "O'sish"]))}</div>
    ${cur ? `<div class="x-two">${boardCard("Qarz yoshi", "Muddati o'tgan to'lovlar: qoldiq qism yoki keyingi oy narxi", f.debt_n ? xmini(f.ages.map((x) => [esc(x.name), num(x.n), `<b>${xm(x.sum)}</b>`, xpc(x.share)]), ["Muddat", "O'quvchi", "Summa", "Ulushi"], ["Jami", num(f.debt_n), xm(f.debt), "100%"]) : `<div class="allok">${icon("check", 18)}<div><b>Qarzdor o'quvchi yo'q</b></div></div>`)}
      ${boardCard("Qarzdorlar", f.debt_n > f.debtors.length ? `Eng eski ${f.debtors.length} tasi, jami ${f.debt_n} ta` : f.debt_n ? `${f.debt_n} o'quvchi` : "", f.debtors.length ? `<div class="list x-scroll">${f.debtors.map((x) => `<div class="item click" data-act="st-open" data-id="${x.id}"><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${esc(x.course)}${x.stopped ? " · to'xtatilgan" : ""}</div></div><b class="num">${xm(x.sum)}</b>${pill(x.days > 30 ? "bad" : x.days > 7 ? "warn" : "grey", x.days ? `${x.days} kun` : "bugun")}</div>`).join("")}</div>` : `<div class="tiny">Hamma o'quvchi vaqtida to'lagan</div>`)}</div>` : ""}
    ${xsec("Kurslar daromadliligi", `Foyda = tushum − o'qituvchi haqi − Stripe komissiyasi. Marja ${num(R.low)}% dan past yoki qarz bo'lsa «Ehtiyot», ikkalasi ham bo'lsa yoki qarz tushumdan oshsa «Xavf»`)}
    ${f.courses.length ? xt(xh(["Kurs", "To'lovlar", "Tushum", "Ulushi", "Darsga xarajat", "Foyda", "Marja", "Muddati o'tgan", "Holat"]), f.courses.map((c) => xr([`<b>${esc(c.name)}</b>${xsm(c.status)}`, num(c.n), `<b>${xm(c.revenue)}</b>`, xpc(c.share), xm(c.direct), xm(c.profit), `<span class="${mc(c.margin)}">${xpc(c.margin)}</span>`, c.debt ? xm(c.debt) : "—", xst(c.status)]))) : `<div class="card">${empty("grad", "Bu oyda kurslar bo'yicha pul harakati yo'q")}</div>`}
    <div class="x-two">${boardCard("To'lov usullari", "", f.methods.length ? xmini(f.methods.map((x) => [esc(payM(x.key)), `<b>${xm(x.sum)}</b>`, xpc(x.share)]), ["Usul", "Summa", "Ulushi"], ["Umumiy", xm(f.gross), "100%"]) : empty("card", "To'lov yo'q"))}
    ${boardCard("Kutilayotgan pul", "Hozirgi holat, hali tushum yoki xarajatga kirmagan", xmini([
      ["Tekshirilmagan (Zelle, so'm)", num(f.held.n), `<b>${xm(f.held.sum)}</b>`], ["To'lov kutilmoqda", num(f.awaiting.n), `<b>${xm(f.awaiting.sum)}</b>`], ["To'lanmagan oyliklar", num(f.payouts.n), `<b>${xm(f.payouts.sum)}</b>`],
      ...(f.accrued ? [["Shu oyda hisoblangan ish haqi", "", `<b>${xm(f.accrued)}</b>`]] : []),
      ["Marketing cho'ntagi", `<span class="tiny">reklamaga ${xm(f.ads.spent)}</span>`, `<b class="${f.ads.left < 0 ? "c-bad" : ""}">${xm(f.ads.left)} qoldi</b>`]], ["", "Soni", "Summa"]))}</div>`;
}

// ---- 5. Ta'lim
function xStudy(d) {
  const e = d.study, L = e.lessons, F = e.flow, p = e.practice, due = xDue(d);
  return `${xsec("Reja va fakt", "Belgilanmagan reja bo'sh turadi", xbtn(d, "x-plan-study", "Reja kiritish"))}
    ${xt(xh(["Ko'rsatkich", "Reja", "Fakt", "Bajarildi", "Prognoz"]), e.table.map((r) => xr([`<b>${esc(r.name)}</b>`, xu(r.plan, r.unit) + (r.auto ? ` <span class="tiny">${r.key === "lessons" ? "jadvaldan" : "sozlamadan"}</span>` : ""), `<b>${xu(r.fact, r.unit)}</b>`, xdone(r.pct, nil(r.forecast) ? null : due), xn(r.forecast)])))}
    <div class="x-two">${boardCard("Darslar", `${num(L.done)} o'tildi · ${num(L.ns)} o'quvchi kelmadi · ${num(L.nt)} o'qituvchi kelmadi · ${num(L.left)} qoldi`, L.done + L.ns + L.nt ? chartBox("x-les", { keys: ["done", "ns", "nt"], cls: { done: "s1", ns: "s2", nt: "s4" }, names: { done: "O'tildi", ns: "O'quvchi kelmadi", nt: "O'qituvchi kelmadi" }, days: e.daily, h: 220, label: "Kunlik darslar", zero: "Dars bo'lmagan" }) : empty("calendar", "Bu oyda dars o'tilmagan"), moreBtn("today", "Darslar"))}
    ${boardCard("O'quvchilar harakati", "Oy boshidan hozirgacha", `<div class="table-wrap xt flat"><table class="tbl"><tbody>${[["Oy boshida faol", F.begin], ["Yangi va qaytgan", `<span class="c-ok">+${F.came}</span>`], ["Ketgan yoki to'xtagan", `<span class="c-bad">−${F.left}</span>`]].map((r) => xr([r[0], `<b>${r[1]}</b>`])).join("")}${xr(["Hozir faol", num(F.end)], "sum")}</tbody></table></div>
      ${figs([["Muzlatilgan", num(e.frozen)], ["To'xtatilgan", num(e.suspended)], ["Saqlab qolish", xpc(e.retention), `chegara ${e.retention_min}%`]])}`, moreBtn("students", "O'quvchilar"))}</div>
    ${xsec("O'qituvchilar", "Vaqtida: kechikmasdan boshlangan darslar ulushi")}
    ${e.teachers.length ? xt(xh(["O'qituvchi", "O'quvchi", "O'tildi", "O'quvchi kelmadi", "O'qituvchi kelmadi", "Kechikdi", "Vaqtida", "Davomat", "Baho"]), e.teachers.map((r) => xr([`<b>${esc(r.name)}</b>`, num(r.students), `<b>${num(r.done)}</b>`, num(r.ns), r.nt ? `<span class="c-bad">${r.nt}</span>` : 0, num(r.late), xpc(r.ontime), xpc(r.attendance), nil(r.rating) ? "—" : `${r.rating} <span class="tiny">(${r.rated})</span>`]))) : `<div class="card">${empty("users", "O'qituvchi yo'q")}</div>`}
    ${xsec("Kurslar", "Amaliyot natijasi: tekshirilgan ishlarning o'rtacha foizi")}
    ${xt(xh(["Kurs", "O'quvchi", "O'tilgan dars", "Davomat", "Tugatilgan mavzu", "Amaliyot topshirdi", "Natija"]), e.courses.map((c) => xr([`<b>${esc(c.name)}</b>`, num(c.students), num(c.done), xpc(c.attendance), num(c.studied), num(c.works), xpc(c.avg)])))}
    <div class="kpis x-kpis">${kpi("Topshirilgan amaliyot", num(p.works), "shu oyda")}${kpi("O'rtacha natija", xpc(p.avg))}${kpi("Tekshiruv kutmoqda", num(p.waiting), p.waiting ? `eng eskisi ${p.oldest_h} soat` : "hammasi tekshirilgan")}
      ${kpi("O'quvchilar bahosi", nil(e.rating) ? "—" : `${e.rating}<small>/ 5</small>`, `${e.rated} ta baho`)}${kpi("Ochiq shikoyat", num(e.complaints))}${kpi("Tugatilgan mavzular", num(p.studied), "platformada")}</div>`;
}

const X_VIEW = { sales: xSales, marketing: xMarketing, kpi: xKpi, finance: xFinance, study: xStudy };
SCREENS.exec = {
  load: () => api("exec?period=" + S.period),
  head: () => topbar(fmtDate(new Date().toISOString(), true)),
  view(d) {
    return `${xBarTop(d)}
      ${xCards(d)}<div class="x-body" id="x-body">${X_VIEW[xCur()](d)}</div>`;
  },
};
// Rahbarning bosh sahifasi — faqat shu 5 ta ko'rsatkich; boshqa rollarda — o'z ish stoli
const boardIsExec = () => S.me.user.role === "owner";
{
  const own = SCREENS.board;
  SCREENS.board = {
    load: () => (boardIsExec() ? SCREENS.exec.load() : own.load()),
    top: (d) => (boardIsExec() ? SCREENS.exec.head(d) : own.top(d)),
    head: (d) => (boardIsExec() ? SCREENS.exec.head(d) : own.head(d)),
    view: (d) => (boardIsExec() ? SCREENS.exec.view(d) : own.view(d)),
  };
}
// Bo'lim sahifalari: bosh sahifadagi ko'rsatkichning o'zi, tagida shu bo'limning ish ro'yxatlari
SCREENS.kpi = { load: () => api("kpi?period=" + S.period), view: (d) => `${xBarTop(d)}${xTop("kpi", d)}${xKpi(d)}` };
SCREENS.study = {
  load: () => api("study?period=" + S.period),
  view(d) {
    const R = d.study.risk, n = R.high + R.medium + R.low + R.none;
    return `${xBarTop(d)}${xTop("study", d)}${xStudy(d)}
      ${boardCard("Ketib qolish xavfi", "Hozirgi faol o'quvchilar", `<div class="stack">${n ? `<i style="flex:${R.high};background:var(--bad)"></i><i style="flex:${R.medium};background:var(--gold)"></i><i style="flex:${R.low};background:var(--ok)"></i><i style="flex:${R.none};background:var(--surface-3)"></i>` : '<i style="flex:1;background:var(--surface-2)"></i>'}</div>
        <div class="legend"><span><em style="background:var(--bad)"></em>Yuqori<b>${num(R.high)}</b></span><span><em style="background:var(--gold)"></em>O'rta<b>${num(R.medium)}</b></span><span><em style="background:var(--ok)"></em>Past<b>${num(R.low)}</b></span>${R.none ? `<span><em style="background:var(--surface-3)"></em>Hali baholanmagan<b>${num(R.none)}</b></span>` : ""}</div>`, moreBtn("students", "O'quvchilar"))}`;
  },
};
const xData = () => S.data[S.tab];
async function xSave(path, body, msg) {
  const d = await run(() => api("exec/" + path, { method: "POST", body: { ...body, period: S.period } }), msg);
  if (!d) return;
  closeSheet(true);
  if (S.tab !== "exec" && !(S.tab === "board" && boardIsExec())) return load(S.tab, true);  // bo'lim sahifasi o'z ma'lumotini qayta oladi
  S.data[S.tab] = d;
  render();
}
const xSheet = (html, onMount) => openSheet(html, (root) => { const el = root.querySelector(".sheet"); el.classList.add("wide"); onMount?.(el); });  // tinglovchi oyna bilan birga yo'qoladi
const xSaveBtn = (label = "Saqlash", extra = "") => `<div class="btns"><button class="btn primary" data-act="sheet-submit">${icon("check", 18)} ${label}</button>${extra}</div>`;
const xIn = (id, label, val, ph = "", attrs = "") => `<div class="field"><label for="${id}">${esc(label)}</label><input class="input" id="${id}" inputmode="decimal" autocomplete="off" value="${esc(val ?? "")}" placeholder="${esc(ph)}" ${attrs}></div>`;
const xNum = (v) => { const n = Number(String(v ?? "").replace(/[\s\u00a0]/g, "").replace(",", ".")); return Number.isFinite(n) ? n : 0; };
const xUsd = (c) => (c ? String(c / 100) : "");

// Sotuv rejasi: menejer × kanal
function xPlanSales(copied) {
  const d = xData(), s = d.sales, rows = s.sellers.filter((r) => r.id && (r.active || r.plan));
  if (!rows.length) return toast("Avval sotuv menejerini qo'shing");
  const val = (r, k) => (copied ? copied[r.id]?.[k] : r.ch[k].plan);
  xSheet(`<h3>${icon("pen", 20)} Sotuv rejasi: ${esc(xMonth(S.period))}</h3><div class="tiny">Dollarda. Har menejerga kanal bo'yicha yozing, jami o'zi qo'shiladi.</div>
    ${rows.map((r) => `<fieldset class="x-fs" data-u="${r.id}"><legend>${esc(r.name)} <b class="num" data-sum></b></legend><div class="x-f4">${s.channels.map((c) => xIn(`xp-${r.id}-${c.key}`, c.name, xUsd(val(r, c.key)), "0", `data-k="${c.key}"`)).join("")}</div></fieldset>`).join("")}
    <div class="x-tot">Umumiy reja <b class="num" id="xp-tot"></b></div>
    ${xSaveBtn("Saqlash", `<button class="btn plain" data-act="x-plan-copy">O'tgan oydan ko'chirish</button>`)}`, (root) => {
    const sum = () => {
      let all = 0;
      root.querySelectorAll("fieldset").forEach((f) => { const n = [...f.querySelectorAll("input")].reduce((a, i) => a + xNum(i.value), 0); all += n; f.querySelector("[data-sum]").textContent = xm(n * 100); });
      $("#xp-tot").textContent = xm(all * 100);
    };
    root.addEventListener("input", sum);
    sum();
  });
  S.sheetSubmit = () => {
    const values = {};
    document.querySelectorAll("#sheet-root fieldset[data-u]").forEach((f) => { values[f.dataset.u] = Object.fromEntries([...f.querySelectorAll("input")].map((i) => [i.dataset.k, i.value])); });
    return xSave("plan", { section: "sales", values }, "Sotuv rejasi saqlandi");
  };
}
// Reklama xarajati: sana va byudjet qismi bilan
function xSpend() {
  const d = xData(), m = d.marketing, def = d.month.current ? d.month.today : d.month.passed ? d.month.last : d.month.first;
  openSheet(`<h3>${icon("plus", 20)} Reklama xarajati</h3>${m.meta ? `<div class="note">${icon("help", 16)}<span>Facebook va Instagram xarajati Meta'dan o'zi olinadi, uni bu yerga yozmang (ikki marta sanaladi).</span></div>` : ""}
    <div class="grid2"><div class="field"><label for="xs-day">Sana</label><input class="input" id="xs-day" type="date" value="${def}" min="${d.month.first}" max="${d.month.last}"></div>${xIn("xs-usd", "Summa ($)", "", "50")}</div>
    <div class="field"><label for="xs-part">Byudjet qismi</label><select class="input" id="xs-part">${m.parts.map((p) => `<option value="${p.key}" ${p.key === "sales" ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>
    <div class="field"><label for="xs-src">Manba</label><input class="input" id="xs-src" list="xs-l" placeholder="Masalan: YouTube"><datalist id="xs-l">${m.sources.map((x) => `<option value="${esc(x)}">`).join("")}</datalist></div>
    <div class="field"><label for="xs-note">Izoh</label><input class="input" id="xs-note" maxlength="200" placeholder="Ixtiyoriy"></div>${xSaveBtn("Qo'shish")}`);
  S.sheetSubmit = async () => {
    const body = { day: $("#xs-day").value, part: $("#xs-part").value, source: $("#xs-src").value, usd: $("#xs-usd").value, note: $("#xs-note").value };
    if (!body.day) return toast("Sanani tanlang");
    if (await run(() => api("analytics/ads", { method: "POST", body }), "Xarajat qo'shildi")) { closeSheet(true); load(S.tab, true); }
  };
}
// Rahbarning Excel shablonidagi haftalik ROI rejasi (15 hafta, jami 110 000 $)
const X_WEEKS = [0, 0, 5000, 6000, 7500, 9000, 10000, 12000, 12000, 11000, 10000, 9000, 7500, 6000, 5000];
function xWeeks() {
  const w = xData().marketing.weekly;
  xSheet(`<h3>${icon("pen", 20)} Haftalik ROI rejasi</h3><div class="tiny">Har hafta yangi sotuvlardan qancha tushum bo'lishi kerak ($). 15 hafta, dushanbadan boshlanadi.</div>
    <div class="grid2"><div class="field"><label for="xw-start">Birinchi hafta boshlanishi</label><input class="input" id="xw-start" type="date" value="${w.planned ? w.start : xData().month.first}"></div>
      <div class="field"><label>Umumiy</label><div class="input ro"><b class="num" id="xw-tot"></b></div></div></div>
    <div class="x-f5">${w.rows.map((r, i) => xIn(`xw-${i}`, `${i + 1}-hafta`, xUsd(r.plan), "0", "data-w")).join("")}</div>
    ${xSaveBtn("Saqlash", `<button class="btn plain" data-act="x-weeks-tpl">Excel'dagi rejani qo'yish</button>`)}`, (root) => {
    const sum = () => { $("#xw-tot").textContent = xm([...root.querySelectorAll("[data-w]")].reduce((a, i) => a + xNum(i.value), 0) * 100); };
    root.addEventListener("input", sum);
    sum();
  });
  S.sheetSubmit = () => xSave("weeks", { start: $("#xw-start").value, plan: [...document.querySelectorAll("#sheet-root [data-w]")].map((i) => i.value || 0) }, "Haftalik reja saqlandi");
}
function xParts() {
  const m = xData().marketing, nm = Object.fromEntries(m.parts.map((p) => [p.key, p.name]));
  xSheet(`<h3>${icon("sort", 20)} Kampaniyalar qaysi qismga kiradi</h3><div class="tiny">Avtomatik: Meta'dagi maqsadiga qarab (tanilish, trafik, lid). Nomida «retarget» yoki «qayta» bo'lsa, qayta sotuv.</div>
    <div class="list">${m.camps.map((c) => `<div class="item x-camp"><div class="grow"><div class="t">${esc(c.name)}</div><div class="s">${esc([c.objective, xm(c.spend)].filter(Boolean).join(" · "))}</div></div>
      <select class="input" data-c="${esc(c.id)}" aria-label="${esc(c.name)}"><option value="">Avtomatik: ${esc(nm[c.auto])}</option>${m.parts.map((p) => `<option value="${p.key}" ${c.part === p.key && c.part !== c.auto ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>`).join("")}</div>${xSaveBtn()}`);
  S.sheetSubmit = () => xSave("parts", { values: Object.fromEntries([...document.querySelectorAll("#sheet-root [data-c]")].map((s) => [s.dataset.c, s.value])) }, "Saqlandi");
}
// Oddiy reja oynasi (Moliya, Ta'lim)
function xPlanForm(section, title, sub, fields, msg) {
  openSheet(`<h3>${icon("pen", 20)} ${esc(title)}: ${esc(xMonth(S.period))}</h3>${sub ? `<div class="tiny">${esc(sub)}</div>` : ""}<div class="grid2 x-form">${fields.map(([k, label, val, ph]) => xIn("xf-" + k, label, val, ph, `data-k="${k}"`)).join("")}</div>${xSaveBtn()}`);
  S.sheetSubmit = () => xSave("plan", { section, values: Object.fromEntries([...document.querySelectorAll("#sheet-root [data-k]")].map((i) => [i.dataset.k, i.value])) }, msg);
}
// Xodim KPI'si: oylik, umumiy mukofot, 3 tagacha ko'rsatkich (reja, ulush), shaxsiy savdo
const X_KPI_TPL = { sales: [["conv", 50], ["avg_check", 30], ["manual", 20]], teacher: [["ontime_lessons", 50], ["attendance", 30], ["rating", 20]], marketing: [["leads", 50], ["cpl", 30], ["roi", 20]], expert: [["reviews24", 100]] };
function xKpiSheet(id) {
  const d = xData(), k = d.kpi, r = k.rows.find((x) => x.id === id), u = r || k.none.find((x) => x.id === id);
  if (!u) return;
  const cfg = r?.cfg || { sales: u.role === "sales", items: (X_KPI_TPL[u.role] || [["tasks", 100]]).map(([metric, share]) => ({ metric, share })) };
  const cur = k.cur === "uzs" ? "so'm" : "$", mt = Object.fromEntries(k.metrics.map((x) => [x.key, x]));
  const mine = k.metrics.filter((x) => x.roles.includes(u.role)), rest = k.metrics.filter((x) => !x.roles.includes(u.role));
  const opts = (sel) => { const o = (x) => `<option value="${x.key}" ${x.key === sel ? "selected" : ""}>${esc(x.name)}</option>`; return `<option value="">Tanlanmagan</option>${mine.length ? `<optgroup label="${esc(ROLE_NAMES[u.role] || "")} uchun">${mine.map(o).join("")}</optgroup>` : ""}<optgroup label="Boshqalar">${rest.map(o).join("")}</optgroup>`; };
  xSheet(`<h3>${icon("coin", 20)} ${esc(u.name)}: KPI</h3><div class="tiny">${esc(xMonth(S.period))} oyidan boshlab har oy amal qiladi, oldingi oylar hisobi o'zgarmaydi.</div>
    <div class="grid2 x-form">${xIn("xk-fixed", `Oylik (${cur})`, cfg.fixed || "", "0")}${xIn("xk-reward", `KPI mukofoti, hammasi 100% bo'lsa (${cur})`, cfg.reward || "", "10 000 000")}</div>
    ${[0, 1, 2].map((i) => { const it = cfg.items?.[i] || {}; return `<fieldset class="x-fs k${i + 1}" data-i="${i}"><legend><i class="x-dot k${i + 1}"></i>KPI ${i + 1} <b class="num" data-sum></b></legend>
      <div class="field"><label for="xk-m${i}">Ko'rsatkich</label><select class="input" id="xk-m${i}" data-f="metric">${opts(it.metric)}</select></div>
      <div class="field" data-man><label for="xk-n${i}">Nomi</label><input class="input" id="xk-n${i}" data-f="name" maxlength="120" value="${esc(it.name || "")}" placeholder="Masalan: 9:00 da ishga kelish"></div>
      <div class="x-f3">${xIn(`xk-p${i}`, "Reja", it.plan ?? "", "", 'data-f="plan"')}${xIn(`xk-s${i}`, "Ulushi, %", it.share ?? "", "0", 'data-f="share"')}<div data-man>${xIn(`xk-f${i}`, "Shu oy fakti", r?.items[i]?.manual ? r.items[i].fact : "", "", 'data-f="fact"')}</div></div></fieldset>`; }).join("")}
    <div class="x-tot"><span>Ulushlar yig'indisi <b class="num" id="xk-sum"></b></span><span id="xk-ok"></span></div>
    <label class="chk"><input type="checkbox" id="xk-sales" ${cfg.sales ? "checked" : ""}> Shaxsiy savdodan foiz (sotuv rejasi bo'yicha)</label>
    ${xSaveBtn("Saqlash", r ? `<button class="btn plain" data-act="x-kpi-off" data-id="${u.id}">KPI ni o'chirish</button>` : "")}`, (root) => {
    const upd = () => {
      let sum = 0;
      const reward = xNum($("#xk-reward").value);
      root.querySelectorAll("fieldset[data-i]").forEach((f) => {
        const g = (n) => f.querySelector(`[data-f="${n}"]`), key = g("metric").value, sh = key ? xNum(g("share").value) : 0, x = mt[key];
        sum += sh;
        f.classList.toggle("off", !key);
        f.querySelectorAll("[data-man]").forEach((el) => { el.hidden = key !== "manual"; });
        f.querySelector('label[for^="xk-p"]').textContent = "Reja" + (x?.unit ? ` (${x.unit}${x.lower ? ", kam bo'lgani yaxshi" : ""})` : "");
        f.querySelector("[data-sum]").textContent = sh && reward ? xk(Math.round((reward * sh) / 100), k.cur) : "";
      });
      sum = Math.round(sum * 100) / 100;
      $("#xk-sum").textContent = sum + "%";
      $("#xk-ok").innerHTML = sum === 100 ? pill("ok", "To'g'ri") : sum ? pill("bad", "Xato: 100% bo'lishi kerak") : "";
    };
    root.addEventListener("input", upd);
    root.addEventListener("change", upd);
    upd();
  });
  S.sheetSubmit = () => {
    const facts = {}, items = [];
    document.querySelectorAll("#sheet-root fieldset[data-i]").forEach((f) => {
      const g = (n) => f.querySelector(`[data-f="${n}"]`).value;
      if (!g("metric")) return;
      if (g("metric") === "manual") facts[items.length] = g("fact");
      items.push({ metric: g("metric"), name: g("metric") === "manual" ? g("name") : "", plan: g("plan"), share: g("share") });
    });
    return xSave("kpi", { user_id: id, fixed: $("#xk-fixed").value, reward: $("#xk-reward").value, items, facts, sales: $("#xk-sales").checked }, "KPI saqlandi");
  };
}
function xRules() {
  const R = xData().kpi.rules, last = R.coefs.length - 1;
  const row = (p, i, a, b, la, lb, inf) => `<div class="grid2" data-${p}>${inf ? `<div class="field"><label>${la}</label><div class="input ro">undan yuqori</div></div>` : xIn(`xr-${p}a${i}`, la, a, "", "data-a")}${xIn(`xr-${p}b${i}`, lb, b, "", "data-b")}</div>`;
  xSheet(`<h3>${icon("pen", 20)} KPI hisob qoidalari</h3>
    <div class="field"><label for="xr-cur">Ish haqi valyutasi</label><select class="input" id="xr-cur"><option value="uzs" ${R.cur === "uzs" ? "selected" : ""}>So'm</option><option value="usd" ${R.cur === "usd" ? "selected" : ""}>Dollar</option></select></div>
    <div class="x-two"><fieldset class="x-fs"><legend>Koeffitsient</legend>${R.coefs.map(([a, b], i) => row("c", i, nil(a) ? "" : Math.round(a * 1000) / 10, b, "Bajarilishi, % gacha", "Koeffitsient", i === last && nil(a))).join("")}</fieldset>
    <fieldset class="x-fs"><legend>Shaxsiy savdo foizi</legend>${R.tiers.map(([a, b], i) => row("t", i, a, b, "Reja bajarilishi, % gacha", "Sotuvdan, %")).join("")}</fieldset></div>${xSaveBtn()}`);
  S.sheetSubmit = () => {
    const read = (p, div) => [...document.querySelectorAll(`#sheet-root [data-${p}]`)].map((r) => { const a = r.querySelector("[data-a]"); return [a ? xNum(a.value) / div : null, r.querySelector("[data-b]").value]; });
    return xSave("rules", { cur: $("#xr-cur").value, coefs: read("c", 100), tiers: read("t", 1) }, "Qoidalar saqlandi");
  };
}

SCREENS.overview = {
  load: () => api("admin/overview"),
  view(d) {
    // rang faqat muammo bo'lsa (qizil xabar, qarz, xavf > 0); qolgani — neytral
    const tile = (ic, cls, label, value, tab, sub = "") => `<button class="card tappable" style="text-align:left" data-act="tab" data-tab="${tab}">
      <div class="between"><span class="ic ${value && ["bad", "warn"].includes(cls) ? cls : "grey"}" style="width:34px;height:34px;border-radius:8px;display:grid;place-items:center">${icon(ic, 18)}</span>${icon("chevR", 16)}</div>
      <div class="stat"><span class="v">${value}</span><span class="k">${esc(label)}${sub ? ` · <b style="color:var(--bad)">${esc(sub)}</b>` : ""}</span></div></button>`;
    const L = d.lessons || {};
    const total = Object.values(L).reduce((a, b) => a + b, 0);
    const seg = [["done", "var(--ok)", "o'tildi"], ["in_progress", "var(--gold)", "jonli"], ["scheduled", "var(--brand)", "rejada"], ["no_show_student", "var(--bad)", "kelmadi"], ["no_show_teacher", "var(--warn)", "o'qituvchi yo'q"], ["cancelled", "var(--ink-3)", "bekor"]];
    const isAdmin = can("lessons.verify");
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
  prime: (d) => (d.lessons.length ? { act: "verify-all", label: "Hammasini tasdiqlash", ic: "check" } : null),
  view(d) {
    if (!d.lessons.length) return `<div class="card">${empty("shield", "Hamma darslar tasdiqlangan", "Zoom yozuvi kelmagan darslar shu yerda chiqadi")}</div>`;
    return `<div class="note">${icon("shield", 17)}<span><b>${d.lessons.length} ta darsning yozuvi yo'q.</b> Tasdiqlansa, o'qituvchining coini «kutilmoqda» holatidan chiqadi.</span></div>
      <div class="card"><div class="list">${d.lessons.map((l) => `<div class="item"><div class="avatar xs">${esc(initials(l.teacher))}</div>
        <div class="grow"><div class="t">${esc(l.teacher)} <span class="muted">→ ${esc(l.student)}</span></div><div class="s">${esc(fmtDate(l.starts_at, false))} ${fmtTime(l.starts_at)}</div></div>
        ${S.wide ? lessonPill(l.status) : ""}<button class="btn soft sm" data-act="verify-one" data-id="${l.id}">${icon("check", 16)} Tasdiqlash</button></div>`).join("")}</div></div>`;
  },
};

// ================================================================== SOTUV
const LEAD_ST = { lead: ["Lid", "grey"], trial_scheduled: ["Sinov", "brand"], trial_done: ["Qaror kutilmoqda", "gold"], agreed: ["Rozi bo'ldi", "ok"] };
// Platformadagi lid (o'quvchi) — Voronka kartasidagi «Platforma» bo'limi: keyingi qadam bitta ko'k tugma
const platLead = (id) => (S.platLead?.id === id ? S.platLead : null);
function platDone(reopen) {
  if (reopen && S.crmLead) crmLeadSheet(S.crmLead.id);
  if (S.tab && SCREENS[S.tab]) load(S.tab, true);
}
function leadNext(x) {
  if (!x.claimed) return ["lead-claim", "bolt", "Olish"];
  if (x.trial_room) return ["room-join", "video", "Sinov xonasi", x.trial_id];
  if (x.status === "lead" && !x.attempts) return ["lead-call", "phone", "Aloqa natijasi"];
  if (x.status === "lead") return ["lead-trial", "calendar", "Sinov belgilash"];
  if (x.status === "agreed" && x.can_invite) return ["lead-invite", "share", "Botga havola"];
  if (x.status === "agreed") return ["lead-enroll", "card", "To'lovga"];
  return ["lead-call", "phone", "Aloqa natijasi"];
}
// ================================================================== TO'LOVLAR (xodimlar)
const PAY_M = { stripe: "Karta (Stripe)", zelle: "Zelle", uzs: "So'm" };
const payM = (v) => PAY_M[v] || v || "—";
const PAY_K = { none: "", first: "birinchi to'lov", loyalty: "sodiqlik", prepay: "oldindan", personal: "shaxsiy", referral: "tavsiya", ref: "tavsiya" };
const payPct = (p) => `−${p.pct}% ${String(p.kind || "").split("+").map((k) => PAY_K[k] ?? k).filter(Boolean).join(" + ")}`.trim();
const payList = (key, rows) => ltList(key, rows, { search: (p) => `${p.student} #${p.id}`, ph: "O'quvchi ismi yoki #ID…",
  filters: [{ k: "m", label: "Usul", get: (p) => p.method, name: payM }, { k: "f", label: "O'quvchi", opts: [["1", "Yangi o'quvchi"], ["0", "Davom etayotgan"]], test: (p, v) => (v === "1") === !!p.first },
    { k: "d", label: "Chegirma", opts: [["1", "Chegirmali"], ["0", "Chegirmasiz"]], test: (p, v) => (v === "1") === !!p.pct }],
  sorts: [["at", "Sana: yangisi", (p) => p.at, -1], ["amt", "Summa: kattadan", (p) => p.amount, -1], ["les", "Darslar soni", (p) => p.lessons, -1], ["name", "O'quvchi: A–Z", (p) => p.student, 1], ["m", "Usul bo'yicha", (p) => p.method, 1], ["pct", "Chegirma", (p) => p.pct, -1], ["id", "Raqami (ID)", (p) => p.id, 1]] });
SCREENS.payments = {
  load: () => api("payments"),
  view(d) {
    const Lw = payList("pay-w", d.awaiting), Lu = payList("pay-u", d.unaudited);
    const row = (p, actions) => `<article class="card">
      <div class="between"><div><b>${esc(p.student)}</b> <span class="tiny">#${p.id}</span><div class="tiny">${esc(payM(p.method))} · ${p.lessons} dars${p.pct ? ` · ${esc(payPct(p))}` : ""}${p.first ? " · yangi o'quvchi" : ""}</div></div>
        <div style="text-align:right"><b class="num" style="font-size:1.15rem">${money(p.amount)}</b>${p.amount_uzs ? `<div class="tiny">${esc(uzs(p.amount_uzs))}</div>` : ""}</div></div>
      <div class="btns">${actions}</div></article>`;
    if (S.wide) {
      const cols = [["#", "", "id"], ["O'quvchi", "", "name"], ["Usul", "", "m"], ["Darslar", "r", "les"], ["Chegirma", "", "pct"], ["Summa", "r", "amt"], ["Sana", "", "at"], ""];
      const tr = (p, actions) => `<tr><td class="tiny">${p.id}</td><td><b>${esc(p.student)}</b>${p.first ? `<div class="tiny">yangi o'quvchi</div>` : ""}</td>
        <td>${esc(payM(p.method))}</td><td class="r num">${p.lessons}</td><td>${p.pct ? pill("gold", payPct(p)) : "—"}</td>
        <td class="r num"><b>${money(p.amount)}</b>${p.amount_uzs ? `<div class="tiny">${esc(uzs(p.amount_uzs))}</div>` : ""}</td>
        <td>${p.at ? esc(fmtDate(p.at, false)) + " " + fmtTime(p.at) : ""}</td><td class="r"><div class="btns nowrap">${actions}</div></td></tr>`;
      return `<h2 class="sec">Tasdiq kutayotganlar<span class="cnt">${d.awaiting.length}</span></h2>
        ${d.awaiting.length ? L0(Lw, table(cols, Lw.rows.map((p) => tr(p, `${p.has_proof ? `<button class="btn plain sm" data-act="pay-proof" data-id="${p.id}" title="Chekni botga yuborish" aria-label="Chek">${icon("file", 15)}</button>` : ""}
          <button class="btn bad sm" data-act="pay-reject" data-id="${p.id}">Rad</button><button class="btn ok sm" data-act="pay-confirm" data-id="${p.id}">${icon("check", 16)} Tasdiqlash</button>`)), Lw))
          : `<div class="card">${empty("inbox", "Tasdiq kutayotgan to'lov yo'q")}</div>`}
        ${d.can_audit ? `<h2 class="sec">Tekshirilmagan to'lovlar<span class="cnt">${d.unaudited.length}</span></h2>
        ${d.unaudited.length ? L0(Lu, table(cols, Lu.rows.map((p) => tr(p, `<button class="btn bad sm" data-act="pay-audit-bad" data-id="${p.id}">${icon("alert", 15)} Muammo</button>
          <button class="btn soft sm" data-act="pay-audit-ok" data-id="${p.id}">${icon("check", 16)} Tekshirildi</button>`)), Lu)) : `<div class="card">${empty("shield", "Hammasi tekshirilgan")}</div>`}` : ""}`;
    }
    return `<h2 class="sec">Tasdiq kutayotganlar<span class="cnt">${d.awaiting.length}</span></h2>
      ${d.awaiting.length ? L0(Lw, Lw.rows.map((p) => row(p, `${p.has_proof ? `<button class="btn plain sm" data-act="pay-proof" data-id="${p.id}">${icon("file", 15)} Chek</button>` : ""}
        <button class="btn bad sm" data-act="pay-reject" data-id="${p.id}">Rad etish</button>
        <button class="btn ok sm" data-act="pay-confirm" data-id="${p.id}">${icon("check", 16)} Tasdiqlash</button>`)).join("")) : `<div class="card">${empty("inbox", "Tasdiq kutayotgan to'lov yo'q")}</div>`}
      ${d.can_audit ? `<h2 class="sec">Tekshirilmagan to'lovlar<span class="cnt">${d.unaudited.length}</span></h2>
      ${d.unaudited.length ? L0(Lu, Lu.rows.map((p) => row(p, `<button class="btn bad sm" data-act="pay-audit-bad" data-id="${p.id}">${icon("alert", 15)} Muammo</button>
        <button class="btn soft sm" data-act="pay-audit-ok" data-id="${p.id}">${icon("check", 16)} Tekshirildi</button>`)).join("")) : `<div class="card">${empty("shield", "Hammasi tekshirilgan")}</div>`}` : ""}`;
  },
};

// ================================================================== MOLIYA
// Katta raqam ostidagi tafsilotlar: [nomi, qiymati, izoh]
const figs = (xs) => `<div class="figs">${xs.filter(Boolean).map(([k, v, n]) => `<div><span>${esc(k)}</span><b class="num">${v}</b>${n ? `<small>${esc(n)}</small>` : ""}</div>`).join("")}</div>`;
function periodNav() {
  const p = S.period;
  const [y, m] = p.split("-").map(Number);
  const name = LOC.uz.months[m - 1];
  return `<div class="month"><button data-act="period" data-d="-1" aria-label="Oldingi oy">${icon("chevL", 17)}</button>
    <b>${esc(name)} ${y}</b><button data-act="period" data-d="1" aria-label="Keyingi oy">${icon("chevR", 17)}</button></div>`;
}
SCREENS.dash = {
  load: () => api("finance?period=" + S.period),
  view(d) {
    const parts = [["Foyda", Math.max(d.profit, 0), "var(--series-1)"], ["Marketing " + d.marketing_pct + "%", d.marketing, "var(--series-2)"], ["O'qituvchilar", d.teacher, "var(--series-3)"],
      ["Tizim " + d.system_pct + "%", d.system, "var(--series-4)"], ["Administrator", d.admin, "var(--series-5)"], ["Bonuslar", d.bonuses, "var(--violet)"], ["Komissiya", d.fees, "var(--series-x)"]];
    const M = { stripe: "Karta (Stripe)", zelle: "Zelle", uzs: "So'm" }, keys = ["stripe", "zelle", "uzs"].filter((k) => d.daily.some((x) => x.v[k]));
    const up = d.prev_gross ? deltaChip(Math.round((1000 * (d.gross - d.prev_gross)) / d.prev_gross) / 10) : "";
    return `${xBarTop(d)}${xTop("finance", d)}
    ${d.held ? `<div class="note warn">${icon("clock", 16)}<span>Zelle va so'mdagi <b>${money(d.held)}</b> Axmadali tekshirgach tushumga qo'shiladi.</span></div>` : ""}
    ${xFinance(d)}
    ${xsec("Pul harakati", "Tushumning kunlar va cho'ntaklar bo'yicha taqsimoti")}
    <div class="x-two">${boardCard("Kunlik tushum", `${d.payments} to'lov · ${esc(d.prev_label.toLowerCase())}: ${xm(d.prev_gross)} ${up}`, keys.length ? chartBox("fin-daily", { keys, cls: { stripe: "s1", zelle: "s2", uzs: "s3" }, names: M, days: d.daily, h: 220, fmt: moneyShort, label: "Kunlik tushum", zero: "To'lov yo'q", totalName: "Jami" }) : empty("chart", "Bu oyda tushum yo'q"))}
    ${boardCard("Cho'ntaklar", "Tushum qayerga bo'linadi", `<div class="stack">${d.gross ? parts.filter(([, v]) => v > 0).map(([, v, c]) => `<i style="flex:${v};background:${c}"></i>`).join("") : '<i style="flex:1;background:var(--surface-2)"></i>'}</div>
      <div class="legend">${parts.map(([n, v, c]) => `<span><em style="background:${c}"></em>${esc(n)}<b>${money(v)}</b></span>`).join("")}</div>`)}</div>`;
  },
};

SCREENS.payroll = {
  load: () => api("payroll?period=" + S.period),
  view(d) {
    const total = d.rows.reduce((a, r) => a + r.amount, 0);
    const st = { draft: ["Qoralama", "grey"], approved: ["Tasdiqlangan", "brand"], paid: ["To'landi", "ok"] };
    const L = ltList("pr", d.rows, { search: (r) => r.name, ph: "Xodim ismi…",
      filters: [{ k: "r", label: "Rol", get: (r) => r.role, name: (v) => ROLE_NAMES[v] || v }, { k: "s", label: "Holat", get: (r) => r.status, name: (v) => st[v]?.[0] || v }],
      sorts: [["amt", "To'lanadigan: kattadan", (r) => r.amount, -1], ["pend", "Kutilmoqda: kattadan", (r) => r.pending, -1], ["kpi", "KPI bo'yicha: kattadan", (r) => r.kpi, -1], ["name", "Ism: A–Z", (r) => r.name, 1], ["role", "Rol bo'yicha", (r) => ROLE_NAMES[r.role] || r.role, 1], ["st", "Holat bo'yicha", (r) => st[r.status]?.[0] || r.status, 1]] });
    const kp = d.rows.some((r) => !nil(r.kpi)), only = d.only_kpi || [];
    return `${periodNav()}
    <div class="card fig row-w"><div class="grow"><div class="fig-k">Jami oylik · ${d.rows.length} xodim</div><div class="fig-v num">${money(total)}</div></div>
      ${d.can_manage ? `<div class="btns tight"><button class="btn soft sm" data-act="payroll" data-a="close">${icon("refresh", 16)} Hisoblash</button>
        <button class="btn soft sm" data-act="payroll" data-a="approve">${icon("check", 16)} Tasdiqlash</button>
        <button class="btn primary sm" data-act="payroll" data-a="paid">${icon("coin", 16)} To'landi</button></div>` : ""}</div>
    ${L.bar}${!L.rows.length && L.active ? ltNone(L, "") : d.rows.length && S.wide ? table([["Xodim", "", "name"], ["Rol", "", "role"], ["Kutilmoqda", "r", "pend"], ["To'lanadi", "r", "amt"], ...(kp ? [["KPI bo'yicha", "r", "kpi"]] : []), ["Holat", "", "st"]], L.rows.map((r) => `<tr>
      <td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(r.name))}</div><b>${esc(r.name)}</b></div></td><td>${esc(ROLE_NAMES[r.role] || r.role)}</td>
      <td class="r num">${r.pending ? `<span style="color:var(--warn)">${coins(r.pending)}</span>` : "—"}</td><td class="r num"><b>${money(r.amount)}</b></td>${kp ? `<td class="r num">${xk(r.kpi, d.cur)}</td>` : ""}
      <td>${pill(st[r.status]?.[1] || "grey", st[r.status]?.[0] || r.status)}</td></tr>`), L)
    : d.rows.length ? `<div class="card"><div class="list">${L.rows.map((r) => `<div class="item">
      <div class="avatar sm">${esc(initials(r.name))}</div>
      <div class="grow"><div class="t">${esc(r.name)}</div><div class="s">${esc(ROLE_NAMES[r.role] || r.role)}${r.pending ? ` · kutilmoqda ${coins(r.pending)}` : ""}</div>${nil(r.kpi) ? "" : `<div class="s">KPI bo'yicha ${xk(r.kpi, d.cur)}</div>`}</div>
      <div style="text-align:right"><div class="amt">${money(r.amount)}</div>${pill(st[r.status]?.[1] || "grey", st[r.status]?.[0] || r.status)}</div></div>`).join("")}</div></div>`
      : `<div class="card">${empty("coin", "Bu oy uchun oylik hali hisoblanmagan", d.can_manage ? "«Hisoblash» tugmasi hamma xodimga qoralama tuzadi" : "")}</div>`}
    ${xnotes([kp || only.length ? ["", `«To'lanadi» coin bo'yicha hisoblanadi, «KPI bo'yicha» esa «Xodimlar KPI»dagi umumiy ish haqi (oylik + KPI + shaxsiy savdo). ${canTab("kpi") ? `<a href="#" data-act="tab" data-tab="kpi">Xodimlar KPI</a>` : ""}`] : null,
      only.length ? ["", `KPI bor, lekin shu oy oylik ro'yxatida yo'q: ${only.map((r) => `<b>${esc(r.name)}</b> ${xk(r.kpi, d.cur)}`).join(", ")}`] : null])}`;
  },
};

// ================================================================== AMALLAR
async function run(fn, okMsg) {
  try {
    const r = await fn();
    haptic("success");
    const m = typeof okMsg === "function" ? okMsg(r) : okMsg || "";
    if (m !== "") toast(m, "ok");  // funksiya "" qaytarsa — xabar kerak emas
    return r;
  } catch (e) {
    haptic("error");
    toast(e.message || "Xatolik", "bad");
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

// ------------------------------------------------------------------ rahbar: rollar bo'yicha kirish (Umida — faqat administrator o'rnida)
const actLabel = () => ((S.me.act_roles || []).length === 1 ? "Administrator o'rnida ishlash" : "Rollar bo'yicha kirish");
const ACT_ROLES = [["teacher", "O'qituvchi"], ["student", "O'quvchi"], ["admin", "Admin"], ["sales", "Sotuv"], ["finance", "Moliya"], ["developer", "Dasturchi"], ["marketing", "Targetolog"]];
async function actSheet() {
  const allowed = S.me.act_roles || [];
  if (!allowed.includes(S.sel.actRole)) S.sel.actRole = allowed.includes("teacher") ? "teacher" : allowed[0];
  const roles = await run(() => api("as/roles"));
  if (!roles) return;
  const count = Object.fromEntries(roles.roles.map((r) => [r.role, r.count]));
  const onlyAdmin = allowed.length === 1 && allowed[0] === "admin";
  openSheet(`<h3>${icon("eye", 20)} ${onlyAdmin ? "Administrator o'rnida ishlash" : "Rollar bo'yicha kirish"}</h3>
    <div class="muted">${onlyAdmin ? "Administrator ishlamasa — uning vazifalarini vaqtincha o'zingiz bajarasiz. " : ""}Tanlangan odam ko'rinishida ishlaysiz: uning menyulari, tugmalari va ma'lumotlari. Bot, ilova va panel — hammasida. Har bir amal jurnalda siz nomingizdan ham yoziladi.</div>
    <div class="chips" id="act-roles">${ACT_ROLES.filter(([k]) => allowed.includes(k)).map(([k, n]) => `<button class="chip" data-act="act-role" data-v="${k}" aria-pressed="${S.sel.actRole === k}">${n}<span class="n">${count[k] ?? 0}</span></button>`).join("")}</div>
    <input class="input" id="act-q" type="search" placeholder="Ism yoki ID…" data-input="act-search">
    <div id="act-list" class="list" style="max-height:46vh;overflow:auto">${skeleton()}</div>
    ${S.me.acting ? `<button class="btn soft block" data-act="act-exit">${icon("logout", 18)} O'z rejimimga qaytish</button>` : ""}`);
  actList();
}
async function actList() {
  const q = $("#act-q")?.value || "";
  let d;
  try { d = await api(`as/people?role=${S.sel.actRole}&q=${encodeURIComponent(q)}`); } catch (e) { return toast(e.message, "bad"); }
  const box = $("#act-list");
  if (!box) return;
  box.innerHTML = d.people.length ? d.people.map((p) => `<button class="method" data-act="act-pick" data-id="${p.id}" style="margin-bottom:8px">
      <div class="avatar xs">${esc(initials(p.name))}</div><div class="grow"><b>${esc(p.name)}</b> <span class="tiny">#${p.id}</span>
      <div class="tiny">${esc([p.extra, p.status ? STATUS_UZ[p.status] || p.status : "", p.in_bot ? "" : "botga kirmagan"].filter(Boolean).join(" · ") || "—")}</div></div>${icon("eye", 18)}</button>`).join("")
    : empty("users", "Bu rolda hali hech kim yo'q", "Xodimni botda /invite bilan qo'shing");
}
async function restart(tab) {
  S.me = await api("me");
  wmSync();
  phoneSync();
  S.data = {}; S.badges = {}; S.filter = {}; S.lang = S.me.user.lang || "uz"; S.tz = S.me.user.tz || "Asia/Tashkent";
  closeSheet(true);
  const tabs = navNow().map((x) => x.id);
  go(tab && canTab(tab) ? tab : tabs[0]);
}

// ------------------------------------------------------------------ o'quvchi kartasi: o'qituvchi biriktirish
async function studentSheet(id) {
  const d = await run(() => api(`students/${id}`));
  if (!d) return;
  const e = d.enrollment;
  S.sel.asg = { id: d.id, teacher: e?.teacher_id || null, days: e ? e.days : 3, needDays: !e };
  const teachers = d.teachers.map((x) => `<button class="method" data-act="asg-teacher" data-id="${x.id}" aria-pressed="${x.id === S.sel.asg.teacher}" style="margin-bottom:8px">
      <div class="avatar xs">${esc(initials(x.name))}</div><div class="grow"><b>${esc(x.name)}</b><div class="tiny">${x.load} o'quvchi${x.shift ? " · " + esc(x.shift) : ""}</div></div>
      ${x.id === e?.teacher_id ? pill("ok", "hozirgi") : x.ready === false ? pill("warn", "profil to'liq emas") : ""}</button>`).join("");
  openSheet(`<h3>${esc(d.name)} <span class="tiny">#${d.id}</span></h3>
    <div class="muted">${esc([d.course || "kurs ko'rsatilmagan", d.level, STATUS_UZ[d.status] || d.status].filter(Boolean).join(" · "))}${d.phone ? ` · <a href="tel:${esc(d.phone)}">${esc(d.phone)}</a>` : ""}</div>
    <div class="card" style="margin:12px 0">
      <div class="between"><span class="tiny">O'qituvchi</span>${e?.teacher ? `<b>${esc(e.teacher)}</b>` : pill("bad", "biriktirilmagan")}</div>
      <div class="between"><span class="tiny">Jadval</span><b>${esc(e?.schedule || "—")}</b></div>
      ${e ? `<div class="between"><span class="tiny">Haftasiga</span><b>${e.days} kun</b></div><div class="between"><span class="tiny">Qolgan darslar</span><b>${e.balance}</b></div>` : `<div class="tiny">Paket hali yo'q — biriktirsangiz yozilish ochiladi, to'lov keyin.</div>`}
    </div>
    ${d.can_assign ? `${d.teachers.length ? `<button class="btn ${e?.teacher_id ? "soft" : "primary"} block" data-act="asg-show">${icon("swap", 18)} ${e?.teacher_id ? "O'qituvchini almashtirish" : "O'qituvchi biriktirish"}</button>` : noTeachers(d)}
      <div id="asg-box" hidden>
      ${d.teachers.length ? `<div class="field"><label>${e?.teacher_id ? "Yangi o'qituvchini tanlang" : "O'qituvchini tanlang"}</label>${teachers}</div>` : ""}
      ${!e ? `<div class="field"><label>Haftasiga necha kun</label><div class="seg" id="asg-days">${[1, 2, 3, 4, 5, 6].map((n) => `<button data-act="asg-days" data-v="${n}" aria-pressed="${n === S.sel.asg.days}">${n}</button>`).join("")}</div></div>` : ""}
      ${!d.has_course && !e ? `<div class="banner bad">${icon("alert", 18)}<div class="grow">Kursi ko'rsatilmagan — lid yaratishda kursni tanlang</div></div>` : ""}
      <div id="asg-err"></div>
      ${d.teachers.length ? `<button class="btn primary block" data-act="asg-save">${icon("check", 18)} ${e?.teacher_id ? "Almashtirish" : "Biriktirish"}</button>` : ""}</div>`
      : e?.teacher_id ? "" : `<div class="tiny">O'qituvchini administrator, moliya yoki rahbar biriktiradi.</div>`}
    <div class="act-grid">
      ${e?.teacher_id && d.can_schedule ? `<button class="btn soft" data-act="enr-schedule" data-id="${e.id}">${icon("calendar", 18)} ${e.schedule ? "Jadvalni o'zgartirish" : "Jadval tuzish"}</button>` : ""}
      ${d.can_act ? `<button class="btn soft" data-act="act-pick" data-id="${d.id}">${icon("eye", 18)} Uning ko'zi bilan</button>` : ""}
      ${can("students.edit") ? `<button class="btn soft" data-act="st-edit" data-id="${d.id}">${icon("pen", 18)} Ma'lumotlarni tahrirlash</button>` : ""}
      <button class="btn soft" data-act="person-open" data-id="${d.id}">${icon("cog", 18)} Boshqa amallar</button>
      ${d.crm_lead_id && can("crm.view") ? `<button class="btn soft" data-act="crm-lead" data-id="${d.crm_lead_id}">${icon("kanban", 18)} CRM kartasi</button>` : ""}
    </div>`);
}

function ebSync() {
  const b = S.sel.exb;
  if (!b) return;
  document.querySelectorAll("#sheet-root [data-exb]").forEach((i) => { b[i.dataset.exb] = i.dataset.exb.endsWith("_id") ? (i.value ? +i.value : null) : i.value; });
  document.querySelectorAll("#sheet-root [data-q][data-f]").forEach((i) => { b.questions[+i.dataset.q][i.dataset.f] = i.value; });
  document.querySelectorAll("#sheet-root [data-q][data-o]").forEach((i) => { b.questions[+i.dataset.q].options[+i.dataset.o] = i.value; });
}

const A = {
  cmdk: () => cmdOpen(),
  "user-menu": (el) => userMenu(el),
  rail: () => { S.rail = !S.rail; LS.set("rail", S.rail); render(); },
  "side-fold": (el) => { const g = el.dataset.g; S.folded[g] = !S.folded[g]; if (!S.folded[g]) delete S.folded[g]; LS.set("folded", S.folded); render(); },
  theme: () => {
    const next = isDark() ? "light" : "dark", sys = tg?.colorScheme || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    LS.set("theme", next === sys ? null : next);
    applyTheme();
  },
  tab: (el) => { if (S.sheet) closeSheet(true); go(el.dataset.tab); },
  "act-open": () => actSheet(),
  async "local-open"() {
    try {
      const d = await api("panel/local", { method: "POST", body: {} });
      location.href = d.url;  // localhost: bir martalik havola → shu foydalanuvchi bilan kirgan holda
    } catch (e) { toast(e.message || "Bo'lmadi", "bad"); }
  },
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
  "st-edit": (el) => personEdit(+el.dataset.id, studentSheet),
  "st-new": () => studentNewSheet(),
  "sn-force": () => S.sheetSubmit(true),
  "sn-day": (el) => {
    const on = el.getAttribute("aria-pressed") !== "true";
    el.setAttribute("aria-pressed", String(on));
    $("#sn-t" + el.dataset.i).hidden = !on;
  },
  "ed-state": (el) => { const z = S.sel.edStates?.[el.value], x = $("#ed-tz"); if (z && x) x.value = z; },  // shtat tanlansa — zonasi ham
  // Video dars: imzolangan havola bilan xona sahifasiga (Telegram ichida ham, brauzerda ham)
  "room-join": async (el) => {
    if (S.me.user.role === "student" && !S.me.consent && !S.me.acting) {  // sinovdan oldin qoidalarga rozilik
      S.afterConsent = () => A["room-join"](el);
      return consentSheet();
    }
    const r = await run(() => api(`lessons/${el.dataset.id}/room`, { method: "POST" }));
    if (r) location.href = r.url;
  },
  "rec-view": async (el) => {
    const d = await run(() => api(`lessons/${el.dataset.id}/recordings`));
    if (!d) return;
    openSheet(`<h3>${icon("video", 20)} Dars yozuvi</h3>${d.recordings.length ? d.recordings.map((x) => `<div class="card flat">
      ${x.url ? `<video controls preload="metadata" src="${esc(x.url)}" style="width:100%;border-radius:12px;background:#000"></video>`
        : `<div class="s" style="padding:10px 0">Saqlash muddati${d.keep_days ? ` (${d.keep_days} kun)` : ""} tugagani uchun o'chirilgan${x.removed_at ? ` · ${esc(fmtDate(x.removed_at, false))}` : ""}</div>`}
      <div class="tiny">${Math.round(x.duration / 60)} daqiqa · ${(x.size / 1048576).toFixed(1)} MB · ${esc(fmtDate(x.created_at, false))} ${fmtTime(x.created_at)}${x.done ? "" : " · yuklanmoqda…"}</div></div>`).join("")
      : empty("video", "Yozuv yo'q", "Ilovadagi video darslar avtomatik yoziladi")}`);
  },
  "ex-open": (el) => exOpen(+el.dataset.id),
  "ex-manage": (el) => exManage(+el.dataset.id),
  "sub-open": (el) => subOpen(+el.dataset.id),
  "ex-new": (el) => exBuilder({ title: "", instructions: "", student_id: null, material_id: el?.dataset.mat ? +el.dataset.mat : null, due_at: "", questions: [blankQ("choice")] }),
  "ex-edit": async (el) => {
    const d = await run(() => api(`exercises/${el.dataset.id}`));
    if (d) exBuilder({ id: d.id, title: d.title, instructions: d.instructions, student_id: d.student_id, material_id: d.material?.id || null,
      due_at: d.due_at ? d.due_at.slice(0, 16) : "", questions: d.questions.map((q) => ({ ...q, accept: q.accept ? q.accept.join(" | ") : undefined })) });
  },
  "ex-copy": async (el) => {
    const d = await run(() => api(`exercises/${el.dataset.id}`));
    if (d) exBuilder({ title: d.title + " (nusxa)", instructions: d.instructions, student_id: null, material_id: d.material?.id || null, due_at: "",
      questions: d.questions.map((q) => ({ ...q, accept: q.accept ? q.accept.join(" | ") : undefined })) });
  },
  "eb-add": (el) => { ebSync(); S.sel.exb.questions.push(blankQ(el.dataset.t)); ebRender(); haptic("select"); },
  "eb-del": (el) => { ebSync(); S.sel.exb.questions.splice(+el.dataset.i, 1); ebRender(); },
  "eb-oadd": (el) => { ebSync(); S.sel.exb.questions[+el.dataset.i].options.push(""); ebRender(); },
  "eb-odel": (el) => {
    ebSync();
    const q = S.sel.exb.questions[+el.dataset.i], k = +el.dataset.k;
    q.options.splice(k, 1);
    if (q.answer >= q.options.length || q.answer === k) q.answer = 0;
    ebRender();
  },
  "eb-ans": (el) => { ebSync(); S.sel.exb.questions[+el.dataset.i].answer = +el.dataset.k; ebRender(); haptic("select"); },
  "eb-save": async (el) => {
    ebSync();
    const b = S.sel.exb;
    const body = { id: b.id, title: b.title, instructions: b.instructions, student_id: b.student_id || null, material_id: b.material_id || null,
      due_at: b.due_at ? new Date(b.due_at).toISOString() : null, publish: el.dataset.p === "1",
      questions: b.questions.map((q) => ({ type: q.type, prompt: q.prompt, points: +q.points || 1, options: q.options, answer: q.answer, accept: q.accept })) };
    try {
      const r = await api("exercises", { method: "POST", body });
      haptic("success");
      toast(body.publish ? `✅ E'lon qilindi · ${r.notified} o'quvchiga xabar` : "✅ Qoralama saqlandi");
      closeSheet(true);
      load("study", true);
    } catch (e) {
      haptic("error");
      $("#eb-err").innerHTML = `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow">${esc(e.message)}</div></div>`;
    }
  },
  "ex-do": async (el) => {
    const a = el.dataset.a;
    if (a === "delete" && !(await confirmDialog("Mashq o'chirilsinmi? O'quvchilar ham ko'rmaydi."))) return;
    const r = await run(() => api(`exercises/${el.dataset.id}/${a}`, { method: "POST" }), a === "publish" ? (x) => `✅ E'lon qilindi · ${x.notified} o'quvchiga xabar` : "✅");
    if (r) { closeSheet(true); load("study", true); }
  },
  "ex-pick": (el) => {
    S.sel.exAns[el.dataset.q] = +el.dataset.v;
    el.parentElement.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b === el)));
    haptic("select");
  },
  "rec-start": (el) => recStart(el.dataset.q),
  "rec-stop": (el) => { const r = S.sel.exRec[el.dataset.q]; if (r?.rec && r.rec.state !== "inactive") r.rec.stop(); },
  "ex-submit": async (el) => {
    const fd = new FormData();
    const answers = { ...S.sel.exAns };
    document.querySelectorAll("#sheet-root [data-exa]").forEach((i) => { if (i.value.trim()) answers[i.dataset.exa] = i.value.trim(); });
    document.querySelectorAll("#sheet-root [data-exf]").forEach((i) => { if (i.files[0]) fd.append("file_" + i.dataset.exf, i.files[0], i.files[0].name); });
    for (const [qid, r] of Object.entries(S.sel.exRec || {})) if (r.blob) fd.append("file_" + qid, r.blob, `ovoz-${qid}.${r.ext}`);
    fd.append("answers", JSON.stringify(answers));
    el.disabled = true; el.textContent = "Yuborilmoqda…";
    try {
      const r = await upload(`exercises/${el.dataset.id}/submit`, fd);
      haptic("success");
      toast(r.status === "graded" ? `✅ Natija: ${r.score}/${r.max_score}` : "✅ Topshirildi — o'qituvchi tekshiradi");
      closeSheet(true);
      load("study", true);
    } catch (e) {
      haptic("error");
      el.disabled = false; el.textContent = "Topshirish";
      $("#ex-err").innerHTML = `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow">${esc(e.message)}</div></div>`;
    }
  },
  "sub-grade": async (el) => {
    const points = {};
    document.querySelectorAll("#sheet-root [data-gp]").forEach((i) => { points[i.dataset.gp] = +i.value || 0; });
    const returned = el.dataset.r === "1";
    const r = await run(() => api(`submissions/${el.dataset.id}/grade`, { method: "POST", body: { points, comment: $("#gr-c").value, returned } }),
      (x) => (returned ? "🔁 Qayta bajarishga qaytarildi" : `✅ Baholandi: ${x.score}`));
    if (r) { closeSheet(true); load("study", true); }
  },
  "consent-ok": async () => {
    if (await run(() => api("student/consent", { method: "POST" }))) {
      S.me.consent = true; closeSheet(true); toast("✅");
      const next = S.afterConsent; S.afterConsent = null; if (next) next();
    }
  },
  "person-open": (el) => personSheet(+el.dataset.id),
  "prof-open": (el) => profileSheet(el.dataset.id === "me" ? "me" : +el.dataset.id),
  "prof-hide": () => { S.profHide = true; render(); },
  "prof-seg": (el) => { const seg = el.parentElement; seg.dataset.v = seg.dataset.v === el.dataset.v ? "" : el.dataset.v; seg.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === seg.dataset.v))); },
  "prof-copy": () => { const rows = document.querySelectorAll(".prof-hours input[data-d]"); const v = rows[0]?.value || ""; rows.forEach((x) => { if (+x.dataset.d >= 1 && +x.dataset.d <= 5) x.value = v; }); },
  "prof-file-view": async (el) => {
    try {
      const url = await authBlobUrl(`staff/${S.sel.prof.id}/profile/file/${el.dataset.k}`);
      window.open(url, "_blank", "noopener") || toast("Brauzer oynani to'sib qo'ydi", "bad");
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) { toast(e.message, "bad"); }
  },
  "prof-save": async () => {
    const id = S.sel.prof.id;
    $("#prof-err").innerHTML = "";
    try {
      const r = await api(`staff/${id}/profile`, { method: "POST", body: { fields: profCollect() } });
      toast("✅ Profil saqlandi");
      profileSheet(id);
      profRefresh();
    } catch (e) {
      $("#prof-err").innerHTML = `<div class="banner bad">${icon("alert", 18)}<div class="grow"><b>Saqlanmadi.</b> ${esc(e.message)}</div></div>`;
      $("#prof-err").scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  },
  "expert-courses": (el) => expertCourses(+el.dataset.id),
  "person-do": (el) => personDo(el.dataset.a),
  "pm-open": (el) => permSheet(+el.dataset.id),
  "pm-q": (el) => { S.pm.q = el.value; permDraw(); },
  "pm-f": (el) => { S.pm.f = el.dataset.v; permDraw(); },
  "pm-g": (el) => { const o = S.pm.open, v = el.dataset.v; if (o.has(v)) o.delete(v); else o.add(v); permDraw(); },
  "pm-tg": (el) => { permSet([el.dataset.k], el.checked); permDraw(); $(`#pm-list [data-k="${el.dataset.k}"]`)?.focus({ preventScroll: true }); haptic("select"); },
  "pm-all": (el) => {
    const ks = S.pm.d.groups.find((g) => g.id === el.dataset.v).items.filter((x) => !x.base).map((x) => x.key);
    permSet(ks, !ks.every((k) => S.pm.on.has(k)));
    permDraw();
  },
  "pm-save": async () => {
    const P = S.pm, hot = [...P.on].filter((k) => !P.was.has(k) && P.all[k].sensitive).map((k) => "• " + P.all[k].title);
    if (hot.length && !(await confirmDialog(`${P.d.person.name} ga muhim ruxsat beriladi:\n${hot.slice(0, 8).join("\n")}${hot.length > 8 ? `\n… yana ${hot.length - 8} ta` : ""}\n\nDavom etamizmi?`))) return;
    const res = await run(() => api(`people/${P.id}/perms`, { method: "POST", body: { keys: [...P.on] } }), (x) => (x.extra.length ? `Saqlandi: ${x.extra.length} ta qo'shimcha ruxsat` : "Saqlandi: qo'shimcha ruxsat yo'q"));
    if (!res) return;
    if (S.tab === "people") load("people", true);
    personSheet(P.id);
  },
  "person-new": () => {
    const d = S.data.people;
    if (!d) return;
    openSheet(`<h3>${icon("plus", 20)} Xodim qo'shish</h3>
      <div class="field"><label for="pn-role">Rol</label><select class="input" id="pn-role">${d.roles.map((r) => `<option value="${r.role}">${esc(r.name)}</option>`).join("")}</select></div>
      <div class="field"><label for="pn-name">FIO</label><input class="input" id="pn-name" placeholder="Malika Karimova"></div>
      <div class="field"><label for="pn-shift">Smena — Toshkent vaqti (ixtiyoriy)</label><input class="input" id="pn-shift" placeholder="16:00-23:00 yoki 16:00-23:00,04:00-10:00"></div>
      <div class="field"><label for="pn-phone">Telefon (ixtiyoriy)</label><input class="input" id="pn-phone" type="tel"></div>
      <div class="field"><label for="pn-zoom">Zoom havola — o'qituvchi uchun (ixtiyoriy)</label><input class="input" id="pn-zoom" placeholder="https://zoom.us/j/…"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Qo'shish va havola olish</button>`);
    S.sheetSubmit = async () => {
      const v = (id) => $("#" + id).value.trim();
      if (v("pn-name").length < 2) return toast("FIO kiriting");
      const role = v("pn-role");
      const r = await run(() => api("people", { method: "POST", body: { role, name: v("pn-name"), shift: v("pn-shift"), phone: v("pn-phone"), zoom: v("pn-zoom") } }));
      if (!r) return;
      load("people", true);
      openSheet(`<div class="empty" style="padding:8px"><div class="ic" style="background:var(--ok-soft);color:var(--ok)">${icon("check", 28)}</div><b>${esc(r.name)} qo'shildi</b><span class="tiny">Havolani unga yuboring — bosib botga kiradi (14 kun, bir marta)</span></div>
        <div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}">${icon("copy", 16)}</button></div>
        <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Yuborish</button>
        ${role === "expert" ? `<button class="btn soft block" style="margin-top:8px" data-act="expert-courses" data-id="${r.id}">${icon("book", 18)} Endi kurslarni biriktiring</button>` : ""}`);
    };
  },
  "policy-edit": (el) => {
    const x = S.data.settings.policy.find((p) => p.key === el.dataset.k);
    if (!x) return;
    const input = x.type === "bool" ? `<div class="seg" id="pol-bool">${[["true", "Ha"], ["false", "Yo'q"]].map(([k, n]) => `<button data-act="pol-bool" data-v="${k}" aria-pressed="${String(!!x.value) === k}">${n}</button>`).join("")}</div>`
      : x.type === "json" ? `<textarea class="input" id="pol-v" rows="4">${esc(JSON.stringify(x.value))}</textarea>`
      : `<input class="input" id="pol-v" ${x.type === "number" ? 'inputmode="decimal"' : ""} value="${esc(String(x.value ?? ""))}">`;
    S.sel.polBool = !!x.value;
    openSheet(`<h3>${esc(x.desc || x.key)}</h3><div class="tiny"><code>${esc(x.key)}</code> · standart: ${esc(JSON.stringify(x.default))}</div>
      <div class="field">${input}</div><div id="pol-err"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`);
    S.sheetSubmit = async () => {
      let value;
      if (x.type === "bool") value = S.sel.polBool;
      else if (x.type === "number") value = Number($("#pol-v").value.replace(",", "."));
      else if (x.type === "json") value = $("#pol-v").value;
      else value = $("#pol-v").value;
      if (x.type === "number" && Number.isNaN(value)) return toast("Raqam kiriting");
      if (await run(() => api("settings/policy", { method: "POST", body: { key: x.key, value } }), "✅ Saqlandi")) { closeSheet(true); load("settings", true); }
    };
  },
  "pol-bool": (el) => {
    S.sel.polBool = el.dataset.v === "true";
    document.querySelectorAll("#pol-bool button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === el.dataset.v)));
  },
  "price-edit": (el) => {
    const c = S.data.settings.courses.find((x) => x.id === +el.dataset.id);
    textSheet({ title: `${c.name} — 1 dars narxi`, button: "Saqlash", input: `<input class="input" id="sheet-text" inputmode="decimal" value="${c.price / 100}">`,
      async onSubmit() {
        if (await run(() => api("settings/price", { method: "POST", body: { course_id: c.id, usd: $("#sheet-text").value } }), "✅ Narx saqlandi")) { closeSheet(true); load("settings", true); }
      } });
  },
  "course-new": () => {
    openSheet(`<h3>${icon("plus", 20)} Yangi kurs</h3><div class="muted">Kurslar yopiq ro'yxat — faqat siz qo'shasiz.</div>
      <div class="field"><label>Nomi</label><input class="input" id="cn-name" placeholder="IELTS Preparation"></div>
      <div class="field"><label>Kod (lotincha, bo'sh joysiz)</label><input class="input" id="cn-code" placeholder="ielts"></div>
      <div class="field"><label>1 dars narxi ($)</label><input class="input" id="cn-usd" inputmode="decimal" placeholder="12"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Qo'shish</button>`);
    S.sheetSubmit = async () => {
      if (await run(() => api("settings/course", { method: "POST", body: { name: $("#cn-name").value, code: $("#cn-code").value, usd: $("#cn-usd").value } }), "✅ Kurs qo'shildi")) { closeSheet(true); load("settings", true); }
    };
  },
  "ltv-target": () => {
    const L = S.data.analytics?.ltv;
    textSheet({ title: "LTV maqsadi ($)", sub: `Hozirgi LTV: ${money(L?.ltv || 0)} · bot ${L?.observed_days || 0} kundan beri o'lchayapti. 0 — maqsad yo'q.`, button: "Saqlash",
      input: `<input class="input" id="sheet-text" inputmode="decimal" value="${L?.target ? L.target / 100 : ""}" placeholder="600">`,
      async onSubmit() {
        const v = Number(($("#sheet-text").value || "0").replace(",", "."));
        if (Number.isNaN(v) || v < 0) return toast("Raqam kiriting");
        if (await run(() => api("settings/policy", { method: "POST", body: { key: "ltv_target_cents", value: Math.round(v * 100) } }), "✅ LTV maqsadi saqlandi")) { closeSheet(true); load("analytics", true); }
      } });
  },
  "x-sec": (el) => {
    S.filter.xs = el.dataset.v;
    haptic("select");
    render();
    if (!S.wide) $("#x-body")?.scrollIntoView({ block: "start", behavior: "smooth" });
    else document.querySelector('.x-card[aria-selected="true"]')?.focus({ preventScroll: true });
  },
  "x-plan-sales": () => xPlanSales(),
  "x-plan-copy": async () => {
    const [y, m] = S.period.split("-").map(Number), p = m === 1 ? `${y - 1}-12` : `${y}-${pad(m - 1)}`;
    const d = await run(() => api((S.tab === "crm_report" ? "crm/report" : "exec") + "?period=" + p));
    if (!d) return;
    if (!d.sales.total.plan) return toast(`${xMonth(p)}: reja qo'yilmagan`);
    xPlanSales(Object.fromEntries(d.sales.sellers.map((r) => [r.id, Object.fromEntries(Object.entries(r.ch).map(([k, v]) => [k, v.plan]))])));
  },
  "x-plan-fin": () => {
    const f = xData().finance, cap = { gross: "Tushum rejasi", cash_open: "Oy boshidagi kassa (fakt)" };
    xPlanForm("finance", "Moliya rejasi", "Bo'sh qolgani o'zi hisoblanadi (kul rang son). O'qituvchilar haqi yozilsa, foyda rejasi ham chiqadi.",
      f.plans.map((p) => [p.key, `${cap[p.key] || p.name}, ${p.unit}`, nil(p.value) ? "" : p.unit === "$" ? p.value / 100 : p.value, nil(p.auto) ? "" : String(Math.round(p.auto / 100))]), "Moliya rejasi saqlandi");
  },
  "x-fin-rules": () => {
    const { rules: R, p_names: N } = xData().finance;
    xSheet(`<h3>${icon("sort", 20)} Moliya qoidalari</h3><fieldset class="x-fs"><legend>Holat chegaralari, %</legend><div class="x-f4">${xIn("xg-ok", "«Yaxshi»: rejadan og'ish", R.ok)}${xIn("xg-warn", "«Ehtiyot»: rejadan og'ish", R.warn)}${xIn("xg-low", "Past marja", R.low)}${xIn("xg-good", "Yaxshi marja", R.good)}</div></fieldset>
      <fieldset class="x-fs"><legend>Chora natija berish ehtimoli, %</legend><div class="tiny">Baza prognoz shu foizlar bilan hisoblanadi. O'z tajribangizga qarab o'zgartiring.</div><div class="grid2">${Object.entries(N).map(([k, n]) => xIn("xg-p-" + k, n, R.p[k], "", `data-p="${k}"`)).join("")}</div></fieldset>${xSaveBtn()}`);
    S.sheetSubmit = () => xSave("rules", { section: "finance", ...Object.fromEntries(["ok", "warn", "low", "good"].map((k) => [k, $("#xg-" + k).value])), p: Object.fromEntries([...document.querySelectorAll("#sheet-root [data-p]")].map((i) => [i.dataset.p, i.value])) }, "Qoidalar saqlandi");
  },
  "x-plan-study": () => xPlanForm("study", "Ta'lim rejasi", "Bo'sh qoldirilgani hisoblanmaydi yoki jadvaldan olinadi.",
    xData().study.table.map((r) => [r.key, r.name + (r.unit ? `, ${r.unit}` : ""), r.auto || nil(r.plan) ? "" : r.plan, r.auto ? String(r.plan) : ""]), "Ta'lim rejasi saqlandi"),
  "x-spend": () => xSpend(),
  "x-weeks": () => xWeeks(),
  "x-weeks-tpl": () => { const xs = document.querySelectorAll("#sheet-root [data-w]"); xs.forEach((i, n) => { i.value = X_WEEKS[n]; }); xs[0]?.dispatchEvent(new Event("input", { bubbles: true })); },
  "x-parts": () => xParts(),
  "x-rules": () => xRules(),
  "x-kpi": (el) => xKpiSheet(+el.dataset.id),
  "x-kpi-off": (el) => { if (confirm("Bu xodimning KPI hisobi shu oydan boshlab o'chirilsinmi?")) return xSave("kpi", { user_id: +el.dataset.id, off: true }, "KPI o'chirildi"); },
  "ads-add": async () => {
    const body = { period: S.period, source: $("#ad-src").value, usd: $("#ad-usd").value, note: $("#ad-note").value };
    if (await run(() => api("analytics/ads", { method: "POST", body }), "✅ Xarajat qo'shildi")) load(S.tab, true);
  },
  "ads-del": async (el) => {
    if (!confirm("Xarajat yozuvini o'chirasizmi?")) return;
    if (await run(() => api(`analytics/ads/${el.dataset.id}/delete`, { method: "POST" }), "🗑 O'chirildi")) load(S.tab, true);
  },
  "cmp-resolve": (el) => textSheet({ title: "Shikoyat qanday hal qilindi?", placeholder: "Masalan: o'qituvchi bilan gaplashildi, 1 dars bepul qo'shildi", button: "Saqlash",
    async onSubmit() {
      if (await run(() => api(`complaints/${el.dataset.id}/resolve`, { method: "POST", body: { note: $("#sheet-text").value } }), "✅ Hal qilindi")) { closeSheet(true); load("complaints", true); }
    } }),
  "cv-open": (el) => cvOpen(el.dataset.id),
  "tx-edit": (el) => {
    const x = S.data.texts.items.find((r) => r.key === el.dataset.k && r.lang === el.dataset.l);
    if (!x) return;
    const ph = [...new Set((x.default.match(/\{[a-z_0-9]+\}/g) || []))];
    openSheet(`<h3>${icon("pen", 20)} <code>${esc(x.key)}</code> · ${esc(x.lang)}</h3>
      <div class="tiny">Asl matn:</div><div class="card flat" style="white-space:pre-wrap">${esc(x.default)}</div>
      ${ph.length ? `<div class="tiny">Bot o'zi qo'yadigan qiymatlar: ${ph.map((p) => `<code>${esc(p)}</code>`).join(" ")}</div>` : ""}
      <textarea class="input" id="tx-text" rows="6" maxlength="4000">${esc(x.pending || x.active || x.default)}</textarea>
      <div class="btns"><button class="btn primary" data-act="sheet-submit">${icon("check", 18)} ${can("texts.approve") ? "Saqlash" : "Tasdiqlashga yuborish"}</button>
        ${x.active ? `<button class="btn plain" data-act="tx-reset">Asl matnga qaytarish</button>` : ""}</div>`);
    const save = async (text) => {
      if (await run(() => api("texts", { method: "POST", body: { key: x.key, lang: x.lang, text } }), (r) => "✅ " + r.message)) { closeSheet(true); load("texts", true); }
    };
    S.sheetSubmit = () => save($("#tx-text").value);
    S.txReset = () => save("");
  },
  "tx-reset": () => S.txReset?.(),
  "tx-decide": async (el) => {
    if (await run(() => api(`texts/${el.dataset.id}/decide`, { method: "POST", body: { approve: el.dataset.v === "1" } }), el.dataset.v === "1" ? "✅ Tasdiqlandi — kuchga kirdi" : "Rad etildi")) load("texts", true);
  },
  "st-complain": () => textSheet({ title: t("complain"), sub: esc(t("complain_sub")), placeholder: t("complain_ph"), button: t("send"),
    async onSubmit() {
      if (await run(() => api("complaints", { method: "POST", body: { text: $("#sheet-text").value } }), t("complain_ok"))) closeSheet(true);
    } }),
  "fx-save": async () => {
    if (await run(() => api("settings/fx", { method: "POST", body: { rate: $("#fx-rate").value } }), "✅ Kurs saqlandi")) load("settings", true);
  },
  export: async () => {
    const period = $("#ex-period")?.value || S.period;
    if (!PANEL) return run(() => api("export/send", { method: "POST", body: { period } }), "📨 Excel bot chatiga yuborildi");
    try {
      const res = await fetch(`/app/api/export?period=${period}`, { credentials: "same-origin", headers: { "X-Lisan-Panel": "1" } });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || "Yuklab bo'lmadi");
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: `lisan_${period}.xlsx` });
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch (e) { toast(e.message, "bad"); }
  },
  "ls-admin": async (el) => {
    const a = el.dataset.a;
    const ask = { cancel: "Dars bekor qilinsinmi (hisobsiz)?", teacher_noshow: "O'qituvchi kelmadi deb tasdiqlansinmi? Jarima yoziladi.", student_noshow: "O'quvchi kelmadi deb belgilansinmi?" }[a];
    if (ask && !(await confirmDialog(ask))) return;
    if (await run(() => api(`admin/lessons/${el.dataset.id}/${a}`, { method: "POST" }), "✅ Bajarildi")) { closeSheet(true); load(S.tab, true); }
  },
  "fz-decide": async (el) => {
    if (await run(() => api(`admin/freezes/${el.dataset.id}/${el.dataset.v}`, { method: "POST" }), el.dataset.v === "ok" ? "❄️ Freeze tasdiqlandi" : "Rad etildi")) load("tasks", true);
  },
  "ticket-close": async (el) => {
    if (await run(() => api(`tickets/${el.dataset.id}/close`, { method: "POST" }), "✅ Murojaat yopildi")) load("tasks", true);
  },
  "mat-new": () => {
    const d = S.data.study?.mat || S.data.materials;
    if (!d) return toast("Yuklanmoqda… bir soniyadan keyin qayta bosing");
    S.sel.matMode = "file";
    const opts = (S.me.user.role === "teacher" ? `<option value="0">Hamma o'quvchilarim</option>` : "") + d.students.map((x) => `<option value="${x.id}">${esc(x.name)}</option>`).join("");
    if (!opts) return toast("Sizga hali o'quvchi biriktirilmagan");
    openSheet(`<h3>${icon("upload", 20)} Material yuklash</h3>
      <div class="field"><label for="mt-to">Kimga</label><select class="input" id="mt-to">${opts}</select></div>
      <div class="seg" id="mt-mode">${[["file", "Fayl"], ["url", "Havola"], ["text", "Matn"]].map(([k, n]) => `<button data-act="mat-mode" data-v="${k}" aria-pressed="${k === "file"}">${n}</button>`).join("")}</div>
      <div class="field" data-mode="file"><label for="mt-file">Fayl (${d.max_mb} MB gacha — PDF, Word, rasm, audio, video)</label><input class="input" id="mt-file" type="file"></div>
      <div id="mt-prog" hidden><div class="bar"><i style="width:0%"></i></div><div class="tiny" id="mt-pct">0%</div></div>
      <div class="field" data-mode="url" hidden><label for="mt-url">Havola</label><input class="input" id="mt-url" type="url" placeholder="https://…"></div>
      <div class="field" data-mode="text" hidden><label for="mt-text">Matn</label><textarea class="input" id="mt-text" placeholder="Uyga vazifa, so'zlar ro'yxati…"></textarea></div>
      <div class="field"><label for="mt-title">Nomi (ixtiyoriy)</label><input class="input" id="mt-title" placeholder="Masalan: 5-dars — so'zlar"></div>
      <div id="mt-err"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("send", 18)} Yuklash va yuborish</button>`);
    S.sheetSubmit = async () => {
      const to = $("#mt-to").value, title = $("#mt-title").value.trim();
      const mode = S.sel.matMode;
      const btn = document.querySelector('#sheet-root [data-act="sheet-submit"]');
      const busy = (txt) => { if (btn) { btn.disabled = !!txt; btn.textContent = txt || "Yuklash va yuborish"; } };
      let body = { student_id: to, title };
      if (mode === "file") {
        const f = $("#mt-file").files[0];
        if (!f) return toast("Faylni tanlang");
        if (!f.size) return toast("Fayl bo'sh");
        if (f.size > d.max_mb * 1048576) return toast(`Fayl ${d.max_mb} MB dan katta`);
        $("#mt-prog").hidden = false;
        busy("Yuklanmoqda… 0%");
        try {
          const uid = await uploadChunked(f, (p) => {
            const pct = Math.round(p * 100);
            const bar = document.querySelector("#mt-prog .bar i"); if (bar) bar.style.width = pct + "%";
            const t = $("#mt-pct"); if (t) t.textContent = `${pct}% · ${fmtSize(Math.round(f.size * p))} / ${fmtSize(f.size)}`;
            busy(`Yuklanmoqda… ${pct}%`);
          });
          body = { ...body, upload: { uid, name: f.name, mime: f.type || "" } };
        } catch (e) { busy(""); haptic("error"); return toast(e.message, "bad"); }
      } else if (mode === "url") {
        if (!$("#mt-url").value.trim()) return toast("Havolani kiriting");
        body.url = $("#mt-url").value.trim();
      } else {
        if (!$("#mt-text").value.trim()) return toast("Matnni yozing");
        body.text = $("#mt-text").value.trim();
      }
      busy("Saqlanmoqda…");
      const r = await run(() => api("materials", { method: "POST", body }), (x) => `✅ Yuklandi · botda yetkazildi ${x.delivered}/${x.total}`);
      busy("");
      if (!r) return;
      closeSheet(true); load(S.tab, true);
    };
  },
  "mat-mode": (el) => {
    S.sel.matMode = el.dataset.v;
    document.querySelectorAll("#mt-mode button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.sel.matMode)));
    document.querySelectorAll("#sheet-root [data-mode]").forEach((f) => { f.hidden = f.dataset.mode !== S.sel.matMode; });
    haptic("select");
  },
  "mat-show": (el) => matShow(+el.dataset.id),
  "mat-zoom": (el) => openViewer("", `<img class="viewer-img" src="${esc(el.dataset.src)}" alt="">`),
  "pj-filter": (el) => { S.filter[el.dataset.k] = el.dataset.v; haptic("select"); load(S.tab); },
  vfs: (el) => { const w = el.closest(".vwrap"); if (w) vfsSet(w, !w.classList.contains("theater")); },
  "media-view": (el) => openViewer(el.dataset.title, el.dataset.type === "audio"
    ? `<div class="viewer-msg"><audio controls autoplay src="${esc(el.dataset.src)}"></audio></div>`
    : `<video class="mv-video viewer-video" controls playsinline autoplay src="${esc(el.dataset.src)}"></video>`),
  "pdf-read": (el) => pdfReader(el.dataset.src, el.dataset.title),
  "viewer-close": () => closeViewer(),
  "mat-open": (el) => {
    const url = location.origin + el.dataset.url + "&dl=1";
    if (tg?.downloadFile && tg.isVersionAtLeast?.("8.0")) {
      try { return tg.downloadFile({ url, file_name: el.dataset.name || "material" }); } catch (_) { /* eski klient */ }
    }
    openLink(url);
  },
  "mat-send": async (el) => { await run(() => api(`materials/${el.dataset.id}/send`, { method: "POST" }), "📨 Botda yuborildi — chatni oching"); },
  "mat-del": async (el) => {
    if (!(await confirmDialog("Material o'chirilsinmi? O'quvchilar ro'yxatidan ham olib tashlanadi."))) return;
    if (await run(() => api(`materials/${el.dataset.id}/delete`, { method: "POST" }), "🗑 O'chirildi")) load(S.tab, true);
  },
  "trial-out": async (el) => {
    const agreed = el.dataset.v === "1";
    if (!agreed && !(await confirmDialog("O'quvchi davom etishga rozi emasmi? Sotuv menejeriga vazifa qo'yiladi."))) return;
    const r = await run(() => api(`students/${el.dataset.id}/trial-outcome`, { method: "POST", body: { agreed } }),
      agreed ? "✅ Rozi — sotuv menejeriga botga havola yuborildi" : "Belgilandi");
    if (!r) return;
    if (r.invite) openSheet(`<h3>Botga qo'shish havolasi</h3><div class="tiny">O'quvchi rozi bo'ldi — endi uni botga (ilovaga) qo'shing. 14 kun amal qiladi.</div>
      <div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}">${icon("copy", 16)}</button></div>
      <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Yuborish</button>`);
    else if (S.crmLead && platLead(+el.dataset.id)) crmLeadSheet(S.crmLead.id);
    load(S.tab, true);
  },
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
    if (S.tab === "students") load(S.tab, true);
    if (r.needs_schedule && can("lessons.schedule")) return A["enr-schedule"]({ dataset: { id: r.enrollment_id } });
    studentSheet(a.id);
  },
  refresh: () => { haptic("light"); load(S.tab); },
  // ro'yxatlar: filtr va saralash (ltList)
  "lt-f": (el) => { ltState(el.dataset.l).f[el.dataset.k] = el.value; const id = el.id; render(); ltRefocus(id); },
  "lt-s": (el) => { const c = S.lt[el.dataset.l]?.cfg, x = c?.sorts.find((y) => y[0] === el.value), id = el.id; ltSetSort(el.dataset.l, el.value, x ? x[1] : 1); ltRefocus(id); },
  "lt-d": (el) => { const c = S.lt[el.dataset.l]?.cfg; if (c) ltSetSort(el.dataset.l, c.s, -c.d); },
  "lt-h": (el) => {
    const c = S.lt[el.dataset.l]?.cfg, k = el.dataset.k;
    if (c) ltSetSort(el.dataset.l, k, c.s === k ? -c.d : c.sorts.find((y) => y[0] === k)?.[1] || 1);
  },
  "lt-open": (el) => { const x = ltState(el.dataset.l); x.open = !x.open; render(); },
  "lt-clear": (el) => { const x = ltState(el.dataset.l); x.f = {}; x.q = ""; render(); },
  "close-sheet": () => closeSheet(),
  "open-url": (el) => openLink(el.dataset.url),
  "st-sw": (el) => { S.filter.stm = el.dataset.v; haptic("select"); load("students"); },
  filter: (el) => {
    const was = S.filter[el.dataset.k];
    S.filter[el.dataset.k] = el.dataset.v;
    haptic("select");
    const srv = (v) => v === "deleted" || v === "gone";  // serverdan alohida ro'yxat
    if (el.dataset.reload && was !== el.dataset.v && (srv(was) || srv(el.dataset.v))) return load(S.tab);
    render();
  },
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
      ${future && l.kind !== "trial" ? `<button class="btn soft block" data-act="st-resched" data-id="${l.id}">${icon("swap", 18)} ${esc(t("reschedule"))}</button>` : ""}
      ${l.status === "done" && l.rec_shared ? `<button class="btn primary block" data-act="rec-view" data-id="${l.id}">${icon("video", 18)} ${esc(t("rec_watch"))}</button>`
        : l.status === "done" && l.has_rec ? `<button class="btn soft block" data-act="rec-req" data-id="${l.id}">${icon("video", 18)} ${esc(t("rec_ask"))}</button>` : ""}`);
  },
  "st-resched-list": () => {
    const h = S.data.home || S.data.schedule;
    const list = (h?.upcoming || []).filter((l) => l.status === "scheduled" && l.kind !== "trial" && minsUntil(l.starts_at) > 0).slice(0, 6);
    if (!list.length) return toast(t("no_lessons"));
    openSheet(`<h3>${esc(t("reschedule"))}</h3><div class="list">${list.map((l) => `<button class="method" data-act="st-resched" data-id="${l.id}" style="margin-bottom:8px">
      <span class="ic grey" style="width:36px;height:36px;border-radius:8px;display:grid;place-items:center">${icon("calendar")}</span>
      <span class="grow"><b>${esc(relDay(l.starts_at))}</b><div class="tiny">${fmtTime(l.starts_at)} · ${esc(l.teacher)}</div></span>${icon("chevR", 18)}</button>`).join("")}</div>`);
  },
  "st-resched": (el) => {
    const id = +el.dataset.id;
    if (S.me.policy.self_schedule) return A["mv-open"]({ dataset: { id } });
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
  // ---- kurslar katalogi
  "cat-edit": async (el) => {
    const d = await run(() => api(`settings/course/${el.dataset.id}/info`));
    if (!d) return;
    S.catEd = { d, lang: "uz", draft: {}, look: { ...d.theme, hidden: d.hidden } };
    closeSheet(true);
    catEditSheet();
  },
  "cat-ed-lang": (el) => { catEdKeep(); S.catEd.lang = el.dataset.v; catEditSheet(); },
  "cat-ed-icon": (el) => { catEdKeep(); S.catEd.look.icon = el.dataset.v; catEditSheet(); },
  "cat-ed-save": async (el) => {
    catEdKeep();
    const { d, lang, draft, look } = S.catEd;
    el.disabled = true;
    const name = $("#ce-name")?.value.trim();
    const r = await run(() => api(`settings/course/${d.id}/info`, { method: "POST", body: { lang, ...draft[lang], name, icon: look.icon, c1: look.c1, c2: look.c2, hidden: look.hidden } }), "✅ Saqlandi");
    el.disabled = false;
    if (r) { delete draft[lang]; S.catEd.d = r; S.catEd.name = null; catEditSheet(); load("settings", true); }
  },
  "cat-open": (el) => lmsGo("cat_course", { cat: +el.dataset.id }),
  "cat-all": () => lmsGo("cat_list"),
  "cat-ask": (el) => {  // kurs haqida savol — sotuvga lid (yordam murojaati emas)
    const id = +el.dataset.id, name = el.dataset.name || "";
    textSheet({ title: t("cat_ask"), placeholder: t("help_ph"), button: t("send"), async onSubmit() {
      const text = $("#sheet-text").value.trim();
      if (!text) return;
      const r = await run(() => api(`catalog/${id}/ask`, { method: "POST", body: { text } }));
      if (r) { closeSheet(true); toast(t("cat_asked"), "ok"); }
    } });
    const ta = $("#sheet-text");
    if (ta) ta.value = t("cat_ask_text", { c: name });
  },
  // ---- o'quvchi vaqtni o'zi tanlaydi: haftalik jadval
  "wk-open": async () => {
    const d = await run(() => api("student/week"));
    if (!d) return;
    closeSheet(true);
    S.wk = { d, pick: {}, day: null };
    for (const c of d.current) S.wk.pick[c.wd] = c.time;
    S.wk.day = d.options.find((o) => S.wk.pick[o.wd])?.wd ?? d.options[0]?.wd ?? null;
    wkSheet();
  },
  "wk-day": (el) => { S.wk.day = +el.dataset.v; wkSheet(); },
  "wk-time": (el) => {
    const wd = S.wk.day, tm = el.dataset.v;
    if (S.wk.pick[wd] === tm) delete S.wk.pick[wd];
    else if (S.wk.pick[wd] || Object.keys(S.wk.pick).length < S.wk.d.days) S.wk.pick[wd] = tm;
    else return toast(t("wk_full", { n: S.wk.d.days }));
    haptic("light");
    wkSheet();
  },
  "wk-save": async (el) => {
    const slots = Object.entries(S.wk.pick).map(([wd, time]) => ({ wd: +wd, time }));
    el.disabled = true;
    try {
      await api("student/week", { method: "POST", body: { slots } });
      haptic("success");
      closeSheet(true);
      toast(t("wk_saved"), "ok");
      load(S.tab, true);
    } catch (e) {
      haptic("error");
      el.disabled = false;
      toast(e.status === 409 ? t("an_taken") : e.message || "Xatolik", "bad");
      if (e.status === 409) A["wk-open"]();
    }
  },
  // ---- darsni o'zi ko'chiradi (darhol)
  "mv-open": async (el) => {
    const id = +el.dataset.id;
    const d = await run(() => api(`student/lesson/${id}/slots`));
    if (!d) return;
    if (!d.ok) {
      if (d.reason === "limit") { closeSheet(true); return toast(t("limit")); }
      if (d.reason === "too_late") {
        return openSheet(`<h3>${esc(t("reschedule"))}</h3><div class="banner bad"><span>${icon("alert", 20)}</span><div class="grow">${esc(t("too_late", { h: S.me.policy.resched_hours }))}</div></div>
          <button class="btn bad block" data-act="st-skip" data-id="${id}">${esc(t("skip"))}</button>
          <button class="btn plain block" data-act="close-sheet">${esc(t("cancel"))}</button>`);
      }
      return toast(t("mv_none"));
    }
    closeSheet(true);
    S.mv = { id, d, day: d.slots[0]?.day || null };
    mvSheet();
  },
  "mv-day": (el) => { S.mv.day = el.dataset.v; mvSheet(); },
  "mv-pick": async (el) => {
    el.disabled = true;
    try {
      const r = await api(`student/lesson/${S.mv.id}/move`, { method: "POST", body: { start: el.dataset.v } });
      if (!r.ok) { el.disabled = false; return toast(r.reason === "limit" ? t("limit") : t("too_late", { h: S.me.policy.resched_hours }), "bad"); }
      haptic("success");
      closeSheet(true);
      toast(t("mv_done"), "ok");
      load(S.tab, true);
    } catch (e) {
      haptic("error");
      if (e.status === 409) { toast(t("an_taken"), "bad"); return A["mv-open"]({ dataset: { id: S.mv.id } }); }
      el.disabled = false;
      toast(e.message || "Xatolik", "bad");
    }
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
  "an-slots": async () => {
    const r = await run(() => api("student/trial/slots"));
    if (!r) return;
    openSheet(`<h3>${icon("calendar", 20)} ${esc(t("an_pick"))}</h3><div class="muted">${esc(t("an_pick_s", { zone: r.zone }))}</div>
      ${r.slots.length ? `<div class="an-slots">${r.slots.map((x) => `<button class="btn soft block" data-act="an-book" data-start="${esc(x.start)}">${icon("clock", 18)} ${esc(x.label)}</button>`).join("")}</div>`
        : `<div class="banner"><span>${icon("clock", 18)}</span><div class="grow">${esc(t("an_none_slots"))}</div></div>
          <button class="btn soft block" data-act="an-slots">${icon("refresh", 18)} ${esc(t("an_again"))}</button>`}
      <button class="btn plain block" data-act="an-other">${icon("msg", 18)} ${esc(t("an_other"))}</button>`);
  },
  "an-book": async (el) => {
    el.disabled = true;
    try {
      await api("student/trial/book", { method: "POST", body: { start: el.dataset.start } });
      haptic("success");
      closeSheet(true);
      toast(t("an_booked"), "ok");
      load(S.tab, true);
    } catch (e) {
      haptic("error");
      if (e.status === 409) { toast(t("an_taken"), "bad"); return A["an-slots"](); }
      el.disabled = false;
      toast(e.message || "Xatolik", "bad");
    }
  },
  "an-other": async () => {
    const r = await run(() => api("student/trial/other", { method: "POST", body: {} }));
    if (!r) return;
    closeSheet(true);
    toast(t("an_other_ok"), "ok");
    load(S.tab, true);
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
      const r = await run(() => api("student/feedback", { method: "POST", body: { lesson_id: lessonId, score: S.sel.rate, comment: $("#sheet-text").value.trim() } }), "Rahmat, bahoyingiz qabul qilindi");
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
  "cal-view": (el) => { S.filter.calV = el.dataset.v; LS.set("calV", el.dataset.v); load("today"); },
  "cal-go": (el) => {
    const v = +el.dataset.v;
    if (!v) S.filter.calD = calToday();
    else { const [from, n] = calRange(); S.filter.calD = kAdd(from, v * n); }
    load("today");
  },
  "cal-day": (el) => { S.filter.calD = el.dataset.v; S.filter.calV = "day"; load("today"); },
  "cal-t": (el) => { S.filter.calT = el.value; load("today"); },
  "tc-lesson": (el) => {
    const l = (S.data.today?.lessons || []).find((x) => x.id === +el.dataset.id);
    if (!l) return;
    const lm = can("lessons.manage"), mine = lesOwn(l);
    openSheet(`<h3>${esc(l.student)}</h3>
      <div class="card flat"><div class="between"><span class="muted">Vaqt</span><b>${esc(relDay(l.starts_at))}, ${fmtTime(l.starts_at)}</b></div>
      <div class="between"><span class="muted">Turi</span><b>${esc(l.kind === "trial" ? "Sinov darsi" : l.kind === "makeup" ? "Qayta dars" : "Dars")}</b></div>
      <div class="between"><span class="muted">Holat</span>${lessonPill(l.status)}</div>
      ${l.level ? `<div class="between"><span class="muted">Daraja</span><b>${esc(l.level)}</b></div>` : ""}
      ${l.goal ? `<div class="between"><span class="muted">Maqsad</span><b>${esc(l.goal)}</b></div>` : ""}
      ${l.late_min ? `<div class="between"><span class="muted">Kechikish</span><b style="color:var(--bad)">${l.late_min} daq</b></div>` : ""}</div>
      ${teacherActions(l)}
      ${can("lessons.all") ? `<div class="field"><label>Boshqarish</label><div class="btns">
        ${lm && l.status === "scheduled" ? `<button class="btn soft sm" data-act="ls-admin" data-a="start" data-id="${l.id}">${icon("play", 16)} Boshlandi</button>` : ""}
        ${lm && l.status === "in_progress" ? `<button class="btn soft sm" data-act="ls-admin" data-a="finish" data-id="${l.id}">${icon("stop", 16)} Tugadi</button>` : ""}
        ${lm && l.status === "scheduled" ? `<button class="btn plain sm" data-act="ls-admin" data-a="student_noshow" data-id="${l.id}">${icon("userx", 16)} O'quvchi kelmadi</button>
          <button class="btn plain sm" data-act="ls-admin" data-a="teacher_noshow" data-id="${l.id}">O'qituvchi kelmadi</button>` : ""}
        ${lm && ["scheduled", "in_progress"].includes(l.status) ? `<button class="btn bad sm" data-act="ls-admin" data-a="cancel" data-id="${l.id}">Bekor (hisobsiz)</button>` : ""}
        ${can("lessons.verify") && l.status === "done" ? `<button class="btn soft sm" data-act="ls-admin" data-a="verify" data-id="${l.id}">${icon("check", 16)} Yozuv tasdiqlandi</button>` : ""}
        ${l.has_rec ? `<button class="btn soft sm" data-act="rec-view" data-id="${l.id}">${icon("video", 16)} Yozuvni ko'rish</button>
          <button class="btn plain sm" data-act="rec-share" data-id="${l.id}" data-v="${l.rec_shared ? 0 : 1}">${icon("eye", 16)} ${l.rec_shared ? "Yozuvni o'quvchidan yopish" : "Yozuvni o'quvchiga ochish"}</button>` : ""}
        ${l.status === "scheduled" ? `<button class="btn soft sm" data-act="sub-open" data-id="${l.id}">${icon("swap", 16)} O'rinbosar</button>` : ""}
        ${l.kind === "trial" ? `<button class="btn plain sm" data-act="steps-open" data-id="${l.id}">${icon("tasks", 16)} Sinov qadamlari</button>` : ""}
        <button class="btn plain sm" data-act="st-open" data-id="${l.student_id}">${icon("users", 16)} O'quvchi</button></div></div>` : ""}
      ${l.note ? `<div class="tiny">${esc(l.note)}</div>` : ""}
      <div class="btns">${mine ? `<button class="btn plain" data-act="tc-msg" data-id="${l.student_id}" data-name="${esc(l.student)}">${icon("msg", 18)} Yozish</button>` : ""}
      ${l.status === "scheduled" && minsUntil(l.starts_at) > 0 && mine ? `<button class="btn plain" data-act="tc-resched" data-id="${l.id}">${icon("swap", 18)} Ko'chirish</button>
        <button class="btn plain" data-act="cant-come" data-id="${l.id}">${icon("userx", 18)} Kela olmayman</button>` : ""}
      ${l.kind === "trial" && mine ? `<button class="btn soft" data-act="steps-open" data-id="${l.id}">${icon("tasks", 18)} 8 qadam</button>` : ""}</div>`);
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
      if (r) { closeSheet(true); toast(!r.ok ? "O'quvchi botga kirmagan" : r.masked ? "⚠️ Yuborildi · kontakt yashirildi" : "Yuborildi"); }
    } });
  },

  // ---- o'qituvchi: bo'sh vaqt, kela olmayman, sinov qadamlari
  "avail-open": async () => {
    const d = await run(() => api("availability"));
    if (!d) return;
    S.sel.slots = (d.pending.length ? d.pending : d.approved).map((x) => ({ ...x }));
    if (!S.sel.slots.length) S.sel.slots = [{ weekday: 0, start: "", end: "" }];
    const draw = () => {
      $("#av-rows").innerHTML = S.sel.slots.map((x, i) => `<div class="av-row">
        <select class="input" data-i="${i}" data-k="weekday">${d.weekdays.map((w, j) => `<option value="${j}" ${+x.weekday === j ? "selected" : ""}>${w}</option>`).join("")}</select>
        <input class="input" type="time" data-i="${i}" data-k="start" value="${esc(x.start)}"><span>–</span><input class="input" type="time" data-i="${i}" data-k="end" value="${esc(x.end)}">
        <button class="icon-btn" data-act="av-del" data-i="${i}" aria-label="O'chirish">${icon("trash", 18)}</button></div>`).join("");
    };
    openSheet(`<h3>Haftalik bo'sh vaqtim</h3>
      <div class="tiny">Smenangiz: <b>${esc(d.shift || "belgilanmagan")}</b> (Toshkent vaqti). Bo'sh vaqtni shu smena ichida kiriting — administrator tasdiqlaydi.</div>
      ${d.approved.length ? `<div class="card flat"><b>Tasdiqlangan</b><div class="tiny">${d.approved.map((x) => `${x.day} ${x.start}–${x.end}`).join(", ")}</div></div>` : ""}
      ${d.pending.length ? `<div class="banner"><span>${icon("clock", 18)}</span><div class="grow tiny">Tasdiqlash kutilmoqda</div></div>` : ""}
      <div id="av-rows"></div><button class="btn plain block" data-act="av-add">${icon("plus", 18)} Oraliq qo'shish</button>
      <button class="btn primary block" data-act="sheet-submit">${icon("send", 18)} Tasdiqlashga yuborish</button>`, draw);
    S.avDraw = draw;
    S.sheetSubmit = async () => {
      document.querySelectorAll("#av-rows [data-k]").forEach((inp) => { S.sel.slots[+inp.dataset.i][inp.dataset.k] = inp.value; });
      const slots = S.sel.slots.filter((x) => x.start && x.end).map((x) => ({ weekday: +x.weekday, start: x.start, end: x.end }));
      if (!slots.length) return toast("Kamida bitta oraliq kiriting");
      if (await run(() => api("availability", { method: "POST", body: { slots } }), (r) => "✅ " + r.message)) closeSheet(true);
    };
  },
  "av-add": () => {
    document.querySelectorAll("#av-rows [data-k]").forEach((inp) => { S.sel.slots[+inp.dataset.i][inp.dataset.k] = inp.value; });
    const last = S.sel.slots[S.sel.slots.length - 1] || { weekday: -1, start: "", end: "" };
    S.sel.slots.push({ weekday: Math.min(+last.weekday + 1, 6), start: last.start, end: last.end }); S.avDraw();
  },
  "av-del": (el) => {
    document.querySelectorAll("#av-rows [data-k]").forEach((inp) => { S.sel.slots[+inp.dataset.i][inp.dataset.k] = inp.value; });
    S.sel.slots.splice(+el.dataset.i, 1); S.avDraw();
  },
  "avail-review": () => go("ops"),
  "avail-decide": async (el) => {
    if (await run(() => api(`availability/${el.dataset.id}/decide`, { method: "POST", body: { approve: el.dataset.v === "1" } }), (r) => "✅ " + r.message)) load("ops", true);
  },
  "cant-come": (el) => {
    const id = +el.dataset.id;
    textSheet({ title: "Darsga kela olmayman", sub: "Administrator o'rinbosar o'qituvchi topadi (darsgacha 2 soatdan kam qolgan bo'lsa — 15 daqiqada).", placeholder: "Sabab: kasalman, internet yo'q…", button: "Administratorga yuborish", async onSubmit() {
      const reason = $("#sheet-text").value.trim();
      if (!reason) return toast("Sababini yozing");
      if (await run(() => api(`lessons/${id}/cant-come`, { method: "POST", body: { reason } }), (r) => "✅ " + r.message)) closeSheet(true);
    } });
  },
  "steps-open": async (el) => {
    const id = +el.dataset.id;
    const d = await run(() => api(`lessons/${id}/steps`));
    if (!d) return;
    const mine = S.me.user.role === "teacher";
    const draw = (steps) => steps.map((x) => `<label class="item" style="gap:10px"><input type="checkbox" ${x.done ? "checked" : ""} ${mine ? `data-step="${x.n}" data-les="${id}"` : "disabled"} style="width:20px;height:20px">
      <span class="grow" style="${x.done ? "opacity:.6;text-decoration:line-through" : ""}">${esc(x.text)}</span></label>`).join("");
    openSheet(`<h3>Sinov darsi · 8 qadam</h3><div class="tiny">${mine ? "Har bir qadamni bajargach belgilang (~50 daqiqa). Video xonada ham «Sinov qadamlari» tugmasi bor." : "O'qituvchi belgilagan qadamlar"}</div>
      <div class="list" id="steps-list">${draw(d.steps)}</div>`);
    S.stepsDraw = draw;
  },
  "sub-open": async (el) => {
    const id = +el.dataset.id;
    const d = await run(() => api(`lessons/${id}/substitutes`));
    if (!d) return;
    openSheet(`<h3>O'rinbosar o'qituvchi</h3>
      <div class="card flat"><b>${esc(d.lesson.student)}</b><div class="tiny">${esc(fmtDate(d.lesson.starts_at, false))} ${fmtTime(d.lesson.starts_at)} · hozir: ${esc(d.lesson.teacher)}</div></div>
      <div id="sub-err"></div>
      <div class="list">${d.teachers.map((x) => `<button class="item click" data-act="sub-pick" data-les="${id}" data-id="${x.id}" ${x.busy || x.limit ? "disabled" : ""} style="text-align:left;width:100%;background:none;border:0">
        <div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${esc(x.shift || "")} ${x.busy ? pill("bad", "band") : ""}${x.limit ? pill("bad", "kunlik limit") : ""}${x.available === true ? pill("ok", "bo'sh vaqtida") : x.available === false ? pill("gold", "bo'sh vaqtidan tashqari") : ""}</div></div>${icon("chevR", 18)}</button>`).join("") || empty("users", "Boshqa o'qituvchi yo'q")}</div>`);
  },
  "sub-pick": async (el) => {
    if (!(await confirmDialog("Shu darsni bu o'qituvchi o'tadimi? O'quvchi va ikkala o'qituvchiga xabar boradi."))) return;
    const r = await run(() => api(`lessons/${el.dataset.les}/substitute`, { method: "POST", body: { teacher_id: +el.dataset.id } }));
    if (!r) return;
    if (!r.ok) { $("#sub-err").innerHTML = clashBox(r.clash); return; }
    closeSheet(true); toast("✅ " + r.message); if (S.tab === "tasks") load("tasks", true); else load(S.tab, true);
  },
  "rec-share": async (el) => {
    if (await run(() => api(`lessons/${el.dataset.id}/rec-share`, { method: "POST", body: { open: el.dataset.v === "1" } }), (r) => "✅ " + r.message)) { closeSheet(true); load(S.tab, true); }
  },
  "rec-req": async (el) => { if (await run(() => api(`lessons/${el.dataset.id}/rec-request`, { method: "POST" }), (r) => "✅ " + r.message)) closeSheet(true); },
  "wb-save": async (el) => {
    const m = +el.dataset.v;
    if (await run(() => api("winback", { method: "POST", body: { month: m, text: $("#wb-" + m).value } }), (r) => r.status === "approved" ? "✅ Saqlandi va tasdiqlandi" : "✅ Saqlandi — Umida tasdiqlaydi")) load("ops", true);
  },
  "wb-approve": async (el) => { if (await run(() => api(`winback/${el.dataset.v}/approve`, { method: "POST" }), "✅ Tasdiqlandi")) load("ops", true); },
  "imp-run": async () => {
    const rows = (S.sel.imp || []).filter((r) => !r.errors.length);
    if (!rows.length) return;
    const nt = new Set(rows.filter((r) => r.new_teacher).map((r) => r.teacher)).size;
    if (!(await confirmDialog(`${rows.length} ta o'quvchi ko'chirilsinmi?${nt ? ` ${nt} ta yangi o'qituvchi qo'shiladi.` : ""} Yozilish, jadval, to'lov va qolgan darslar yaratiladi.`))) return;
    const r = await run(() => api("import/run", { method: "POST", body: { rows, new_teachers: !!S.sel.impNewT } }));
    if (!r) return;
    const teachers = r.teachers || [];
    const links = [...teachers.map((x) => `O'qituvchi ${x.name}: ${x.invite}`), ...r.created.map((x) => `${x.name}${x.teacher ? " (" + x.teacher + ")" : ""}${x.phone ? " " + x.phone : ""}: ${x.invite}`)].join("\n");
    $("#imp-res").innerHTML = `<div class="banner"><span style="color:var(--ok)">${icon("check", 20)}</span><div class="grow"><b>${r.created.length} ta o'quvchi ko'chirildi</b>${teachers.length ? ` · ${teachers.length} ta yangi o'qituvchi` : ""}${r.skipped.length ? ` · ${r.skipped.length} ta o'tkazib yuborildi` : ""}</div></div>
      <button class="btn primary block" data-act="copy" data-v="${esc(links)}">${icon("copy", 18)} Barcha havolalarni nusxalash</button>
      ${teachers.length ? `<div class="tiny" style="margin-top:8px"><b>Yangi o'qituvchilar</b> — havolani o'qituvchiga yuboring, botga shu orqali kiradi:</div><div class="list">${teachers.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">o'qituvchi</div></div>
        <button class="btn soft sm" data-act="share" data-v="${esc(x.invite)}">${icon("share", 16)}</button></div>`).join("")}</div>` : ""}
      <div class="list">${r.created.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${esc([x.teacher, x.lessons_left != null ? x.lessons_left + " dars qolgan" : "", x.phone, x.telegram ? "@" + x.telegram : ""].filter(Boolean).join(" · "))}</div></div>
        <button class="btn soft sm" data-act="share" data-v="${esc(x.invite)}">${icon("share", 16)}</button></div>`).join("")}
        ${r.skipped.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.name)} · ${x.row}-qator</div><div class="s" style="color:var(--bad)">${esc(x.error)}</div></div></div>`).join("")}</div>`;
  },

  // ---- vazifalar
  "asg-show": (el) => { const b = $("#asg-box"); if (!b) return; b.hidden = false; el.remove(); b.scrollIntoView({ behavior: "smooth", block: "start" }); },
  "cal-more": (el) => {
    const ids = el.dataset.ids.split(",").map(Number), ls = (S.data.today?.lessons || []).filter((l) => ids.includes(l.id));
    const staff = calAll();
    openSheet(`<h3>${icon("calendar", 20)} ${ls.length} ta dars · ${ls[0] ? esc(relDay(ls[0].starts_at)) : ""}</h3>
      <div class="list">${ls.map((l) => `<div class="item click" role="button" tabindex="0" data-act="tc-lesson" data-id="${l.id}"><span class="cal-sw st-${esc(l.status)}${l.kind === "trial" ? " trial" : ""}"></span>
        <div class="grow"><div class="t">${esc(l.student)}${l.kind === "trial" ? " " + pill("violet", "sinov") : ""}</div><div class="s">${fmtTime(l.starts_at)} · ${esc(staff ? l.teacher : l.level || "")} · ${esc(CAL_ST[l.status] || l.status)}</div></div>${icon("chevR", 16)}</div>`).join("")}</div>`);
  },
  "task-tab": (el) => { if (el.dataset.k) S.filter[el.dataset.k] = el.dataset.v; go(el.dataset.tab); },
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
  share: (el) => {
    const url = "https://t.me/share/url?url=" + encodeURIComponent(el.dataset.v) + "&text=" + encodeURIComponent("Lisan Academy botiga kirish uchun shaxsiy havola");
    if (tg?.openTelegramLink) tg.openTelegramLink(url); else openLink(url);
  },


  // ---- sotuv voronkasi: olish, aloqa natijasi, topshirish, orqaga qaytarish
  "lead-claim": async (el) => { if (await run(() => api(`students/${el.dataset.id}/claim`, { method: "POST" }), "✅ Lid sizda")) platDone(true); },
  // ---- marketing
  "per-set": (el) => { S.filter[el.dataset.k] = el.dataset.v; haptic("select"); load(S.tab); },
  "adc-sync": async (el) => {
    el.disabled = true;
    const r = await run(() => api("marketing/ads-cabinet/sync", { method: "POST" }));
    if (r) { toast(r.ok ? "✅ Meta'dan yangilandi" : "⚠️ " + r.errors.join("; ")); load("adcab", true); } else el.disabled = false;
  },
  "adc-check": async (el) => {
    el.disabled = true;
    const d = await run(() => api("marketing/ads-cabinet/check"));
    el.disabled = false;
    if (!d) return;
    const ok = (b) => (b ? `<span style="color:var(--ok)">✅</span>` : `<span style="color:var(--bad)">❌</span>`);
    const tk = d.token || {};
    const perms = d.perms || {};
    const vis = d.visible;
    openSheet(`<h3>${icon("search", 20)} Meta ulanishini tekshirish</h3>
      <div class="card flat">
        <div class="between"><span class="muted">Token</span><b>${ok(tk.ok)} ${esc(tk.ok ? (tk.name || "ishlaydi") : "ishlamayapti")}</b></div>
        ${tk.ok ? "" : `<div style="margin-top:6px">${esc(tk.verdict || tk.error?.text || "")}</div>
          ${tk.error?.meta ? `<div class="tiny" style="margin-top:4px">Meta javobi: ${esc(tk.error.meta)}</div>` : ""}
          ${(tk.steps || []).length ? `<div class="tiny" style="margin:8px 0 2px">Nima qilish kerak (tartib bilan):</div><ol class="tiny" style="margin:0 0 0 18px;padding:0">${tk.steps.map((x) => `<li style="margin:4px 0">${esc(x)}</li>`).join("")}</ol>` : ""}`}
        ${d.app ? `<div class="between"><span class="muted">Ilova</span><b>${esc(d.app.name || d.app.id)}</b></div>` : ""}
        ${perms.granted ? `<div class="between"><span class="muted">Ruxsatlar</span><b>${ok(perms.ads_read)} ${esc(perms.granted.join(", ") || "—")}</b></div>` : ""}
      </div>
      ${vis ? `<div class="tiny" style="margin:10px 0 4px">Token ko'radigan reklama hisoblari (${vis.length}):</div>
        <div class="card flat">${vis.length ? vis.map((v) => `<div class="between"><span>${esc(v.name || v.id)} <span class="tiny">${esc(v.id)}${v.business ? " · " + esc(v.business) : ""}</span></span>
          <b class="tiny">${esc(v.status_label || "")}${v.disable_reason ? " — " + esc(v.disable_reason) : ""}</b></div>`).join("") : `<div class="tiny">Hech qanday hisob biriktirilmagan</div>`}</div>` : ""}
      <div class="tiny" style="margin:10px 0 4px">Sozlangan hisoblar (META_AD_ACCOUNT_IDS):</div>
      ${d.accounts.map((a) => `<div class="card flat" style="margin-bottom:8px">
        <div class="between"><b>${ok(a.ok)} ${esc(a.name || a.id)}</b><span class="tiny">${esc(a.id)}${a.status_label ? " · " + esc(a.status_label) : ""}</span></div>
        <div style="margin-top:6px">${esc(a.verdict)}</div>
        ${a.steps.length ? `<ol class="tiny" style="margin:6px 0 0 18px;padding:0">${a.steps.map((x) => `<li style="margin:3px 0">${esc(x)}</li>`).join("")}</ol>` : ""}
        ${[a.info_error, a.insights_error].filter(Boolean).length ? `<details class="tiny" style="margin-top:6px"><summary>Meta javobi</summary>${[a.info_error, a.insights_error].filter(Boolean).map((e) => esc(`(#${e.code ?? "?"}) ${e.meta || e.text}`)).join("<br>")}</details>` : ""}
      </div>`).join("")}
      <div class="tiny">Tuzatgandan keyin 1–2 daqiqa kuting va «Yangilash» ni bosing. Tokenni hech kimga yubormang — u faqat serverdagi .env da.</div>`);
  },
  "adc-tog": (el) => {
    const id = el.dataset.id, open = el.getAttribute("aria-expanded") !== "true";
    el.setAttribute("aria-expanded", open);
    const rows = [...el.closest("tbody").querySelectorAll("tr[data-parent]")];
    if (open) rows.filter((r) => r.dataset.parent === id).forEach((r) => { r.hidden = false; });
    else {
      rows.filter((r) => (el.dataset.top ? r.dataset.root : r.dataset.parent) === id)
        .forEach((r) => { r.hidden = true; r.querySelector(".adc-tog")?.setAttribute("aria-expanded", "false"); });
    }
  },
  "mk-f": (el) => { S.filter[el.dataset.k] = el.value; load("marketing", true); },
  "mk-clear": () => { ["mksrc", "mkcamp", "mkvia", "mkmgr"].forEach((k) => { S.filter[k] = ""; }); load("marketing", true); },
  "adl-new": () => adlSheet(null),
  "adl-edit": (el) => adlSheet((S.data.feeds?.ad?.links || []).find((l) => l.id === +el.dataset.id)),
  "bf-edit": () => bfSheet(),
  "bf-add": () => { S.sel.bf = bfRead(); if (S.sel.bf.length >= 8) return; S.sel.bf.push({ text: "", type: "choice", field: "", options: [] }); bfDraw(); $("#bf-qs .bf-q:last-child [data-k=text]")?.focus(); },
  "bf-del": (el) => { S.sel.bf = bfRead(); S.sel.bf.splice(+el.dataset.i, 1); bfDraw(); },
  "bf-move": (el) => {
    const qs = bfRead(), i = +el.dataset.i, j = i + +el.dataset.d;
    if (j < 0 || j >= qs.length) return;
    [qs[i], qs[j]] = [qs[j], qs[i]]; S.sel.bf = qs; bfDraw();
  },
  "bf-type": () => { S.sel.bf = bfRead(); bfDraw(); },
  "feed-new": () => feedSheet(null),
  "feed-edit": (el) => feedSheet([...(S.data.feeds?.feeds || []), ...(S.data.marketing?.feeds || [])].find((f) => f.id === +el.dataset.id)),
  "feed-sync": async (el) => {
    el.disabled = true;
    const r = await run(() => api(`leadfeeds/${el.dataset.id}/sync`, { method: "POST" }));
    if (r) toast(r.ok ? syncText(r.sync) : r.sync.error || "Jadval ochilmadi", r.ok ? "ok" : "bad");
    load(S.tab, true);
  },
  "feed-preview": async () => {
    const url = $("#fd-url").value.trim();
    if (!url) return toast("Havolani kiriting");
    const box = $("#fd-prev");
    box.innerHTML = `<div class="skeleton w60"></div>`;
    const p = await run(() => api("leadfeeds/preview", { method: "POST", body: { url } }));
    if (!p) { box.innerHTML = ""; return; }
    S.sel.fdAuto = p.mapping;
    box.innerHTML = mappingHtml(p.columns, p.mapping, p.labels, p) ;
  },
  "feed-delete": async (el) => {
    if (!(await confirmDialog("Jadval uzilsinmi? Undan kelgan lidlar va statistika qoladi."))) return;
    if (await run(() => api(`leadfeeds/${el.dataset.id}/delete`, { method: "POST" }), "Jadval uzildi")) { closeSheet(); load(S.tab, true); }
  },
  // ---- Qo'ng'iroqlar va AI tahlil
  "cl-period": (el) => { S.filter.clp = el.dataset.v; haptic("select"); load("calls", true); },
  "cl-staff": (el) => { S.filter.cls = el.value; load("calls", true); },
  "cl-pick": (el) => { S.filter.cls = S.filter.cls === el.dataset.id ? "" : el.dataset.id; load("calls", true); },
  "call-open": async (el) => { const d = await run(() => api("calls/" + el.dataset.id), ""); if (d) callShow(d, true); },
  "call-review": async (el) => {
    el.disabled = true;
    const d = await run(() => api(`calls/${el.dataset.id}/review`, { method: "POST", body: { redo: !!el.dataset.redo } }), "Tahlil boshlandi");
    if (d) { callShow(d); if (S.tab === "calls") load("calls", true); } else el.disabled = false;
  },
  "call-seek": (el) => { const a = $("#cl-audio"); if (!a) return; const go = () => { a.currentTime = +el.dataset.t; a.play().catch(() => {}); }; if (a.readyState) go(); else { a.addEventListener("loadedmetadata", go, { once: true }); a.preload = "metadata"; a.load(); } a.scrollIntoView({ block: "nearest", behavior: "smooth" }); },
  "call-mgr": async (el) => {
    el.disabled = true;
    const d = await run(() => api(`calls/${el.dataset.id}/manager`, { method: "POST", body: { who: el.dataset.who } }), "Ball qayta hisoblandi");
    if (d) { callShow(d); if (S.tab === "calls") load("calls", true); } else el.disabled = false;
  },
  "call-rate": async (el) => {
    const v = $("#cl-human").value.trim();
    const d = await run(() => api(`calls/${el.dataset.id}/rate`, { method: "POST", body: { score: v === "" ? null : +v } }), v === "" ? "Baho olib tashlandi" : "Bahoingiz saqlandi");
    if (d) callShow(d);
  },
  "ai-forget": async (el) => {
    if (!(await confirmDialog("Bu menejerning yodlangan ovozi o'chirilsinmi? Keyingi suhbatlardan qaytadan o'rganiladi."))) return;
    if (await run(() => api("callai/forget", { method: "POST", body: { id: +el.dataset.id } }), "Ovoz o'chirildi")) load("settings", true);
  },
  "ai-set": async (el) => {
    const k = el.dataset.k, v = k === "on" ? el.value === "true" : k === "who" || k === "engine" ? el.value : +el.value;
    await run(() => api("callai", { method: "POST", body: { [k]: v } }), "Saqlandi");
    load("settings", true);
  },
  "ai-check": async (el) => {
    el.disabled = true;
    const r = await run(() => api("callai/check", { method: "POST", body: {} }), "");
    el.disabled = false;
    if (!r) return;
    toast(r.ok ? (r.state.engine === "local" ? "Nutq xizmati ishlayapti" : "Ikkala kalit ishlayapti") : [r.stt, r.ai].filter(Boolean).join(". "), r.ok ? "ok" : "bad");
    load("settings", true);
  },
  // ---- ovozli yordamchi
  "va-setup": async (el) => {
    el.disabled = true; el.innerHTML = `<span class="spin"></span> Yaratilmoqda…`;
    await run(() => api("voice/setup", { method: "POST", body: {} }), "Yordamchi tayyor. Endi gaplashib ko'ring");
    load("settings", true);
  },
  "va-save": async (el) => {
    el.disabled = true;
    const body = Object.fromEntries(["name", "speed", "model", "max_min", "daily", "facts"].map((k) => [k, $("#va-" + k).value]));
    const r = await run(() => api("voice", { method: "POST", body }), "Saqlandi");
    el.disabled = false;
    if (r) load("settings", true);
  },
  "va-voices": () => vaVoices(),
  "va-play": (el) => {
    const a = $("#va-audio"), v = VAO?.[+el.dataset.i];
    if (!v?.preview) return;
    if (a.src === v.preview && !a.paused) return a.pause();
    a.src = v.preview; a.play().catch(() => toast("Namuna ochilmadi", "bad"));
  },
  "va-voice": async (el) => {
    const v = VAO?.[+el.dataset.i];
    if (!v) return;
    el.disabled = true;
    const r = await run(() => api("voice", { method: "POST", body: { voice_id: v.id, voice_name: v.name, owner: v.owner } }), `Ovoz tanlandi: ${v.name}`);
    if (r) { closeSheet(); load("settings", true); } else el.disabled = false;
  },
  "va-numbers": () => vaNumbers(),
  "va-phone": async (el) => {
    el.disabled = true;
    const r = await run(() => api("voice/phone", { method: "POST", body: { id: el.dataset.id } }), "Raqam ulandi. Unga qo'ng'iroq qilib tekshiring");
    if (r) { vaNumbers(); load("settings", true); } else el.disabled = false;
  },
  "va-test": () => vtStart(),
  "va-stop": () => { if (VT) { const t = VT; vtOver(t); vtFree(t); } },
  // ---- RingCentral
  "rc-check": async (el) => {
    el.disabled = true;
    const r = await run(() => api("ringcentral/check", { method: "POST" }), (x) => `✅ RingCentral ulandi: ${x.users} ta foydalanuvchi, ${x.mapped} tasi xodimga bog'langan`);
    el.disabled = false;
    if (r) load("settings", true);
  },
  "rc-sync": async (el) => {
    el.disabled = true;
    const r = await run(() => api("ringcentral/sync", { method: "POST" }), (x) => (x.history ? `✅ ${x.new} ta eski qo'ng'iroq tarixga olindi` : `✅ Yangi qo'ng'iroq: ${x.new}`));
    el.disabled = false;
    if (r) load("settings", true);
  },
  "rc-map": async (el) => {
    await run(() => api("ringcentral/users", { method: "POST", body: { id: el.dataset.id, staff_id: el.value || null } }), "Saqlandi");
  },
  "ph-toggle": () => phoneShow(!PH.open),
  "ph-app": () => { const n = PH.want?.n || PH.seen; if (n) dialPick(n); else toast("Avval lid raqamini bosing"); },
  "ph-login-open": () => { if (PH.login) openLink(PH.login.uri); },
  "ph-login-stop": () => phoneLoginStop(),
  "dial-close": () => $("#dial")?.remove(),
  "dial-copy": (el) => { copyText(el.dataset.v); $("#dial")?.remove(); },
  "dial-rc": (el) => {  // raqam # dan keyin: server jurnaliga tushmaydi
    $("#dial")?.remove();
    openLink(`${location.origin}/app/static/dial.html#${el.dataset.v}`);
  },
  "ph-lead": () => {
    const x = PH.who;
    if (!S.wide) phoneShow(false);  // telefonda oyna butun ekranni egallaydi: karta ko'rinsin, suhbat davom etadi
    if (x?.lead_id) crmLeadSheet(x.lead_id);
    else if (x?.student_id) A["st-open"]({ dataset: { id: x.student_id } });
  },
  // ---- Quo
  "quo-check": async (el) => {
    el.disabled = true;
    const r = await run(() => api("quo/check", { method: "POST" }), (x) => `Quo ulandi: ${x.numbers.length} ta raqam, ${x.users} ta foydalanuvchi`);
    el.disabled = false;
    if (r) load("settings", true);
  },
  "quo-map": async (el) => {
    await run(() => api("quo/users", { method: "POST", body: { quo_user_id: el.dataset.id, staff_id: el.value || null } }), "Saqlandi");
  },
  "lead-more": (el) => {
    const x = platLead(+el.dataset.id);
    if (!x) return;
    const row = (act, ic, title, sub, id = x.id) => `<button class="method" data-act="${act}" data-id="${id}"><span class="ic grey" style="width:32px;height:32px;border-radius:8px;display:grid;place-items:center">${icon(ic, 16)}</span><div class="grow"><b>${title}</b><div class="tiny">${sub}</div></div>${icon("chevR", 16)}</button>`;
    openSheet(`<h3>${esc(x.name)}</h3><div class="act-list" style="margin-top:0">
      ${row("lead-call", "phone", "Aloqa natijasi va tarix", "Qo'ng'iroqlar, anketa javoblari, izohlar")}
      ${["lead", "trial_scheduled"].includes(x.status) ? row("lead-trial", "calendar", "Sinov darsi", "O'qituvchi va vaqtni tanlash") : ""}
      ${x.can_invite ? row("lead-invite", "share", "Botga havola", "O'quvchiga yuboriladigan shaxsiy havola") : ""}
      ${row("st-open", "users", "O'qituvchi va jadval", "Biriktirish, freeze, o'quvchi kartasi")}
      ${S.leadMeta?.can_manage ? row("lead-transfer", "swap", "Boshqa menejerga topshirish", "Sabab majburiy") : ""}
      ${S.leadMeta?.can_manage && x.status !== "lead" ? row("lead-back", "refresh", "Bosqichni orqaga qaytarish", "Sabab majburiy") : ""}
    </div>`);
  },
  "lead-call": async (el) => {
    const lead = platLead(+el.dataset.id);
    if (!lead) return;
    const [hist, con] = await Promise.all([api(`students/${lead.id}/attempts`).catch(() => ({ attempts: [] })),
      api(`students/${lead.id}/contact`).catch(() => ({ calls: [], origin: [] }))]);
    const oc = S.leadMeta?.outcomes || { reached: "Gaplashildi", no_answer: "Bog'lanib bo'lmadi", later: "Keyinroq o'qiydi", refused: "Rad etdi" };
    S.sel.outcome = "reached";
    const tomorrow = new Date(Date.now() + 864e5);
    openSheet(`<h3>Aloqa natijasi · ${esc(lead.name)}</h3>
      ${lead.phone ? `<a class="btn soft block" href="tel:${esc(lead.phone)}">${icon("phone", 18)} ${esc(lead.phone)}</a>` : ""}
      <div class="field"><label>Natija</label><div class="seg wrap" id="oc-seg">${Object.entries(oc).map(([k, n]) => `<button data-act="oc-pick" data-v="${k}" aria-pressed="${k === "reached"}">${esc(n)}</button>`).join("")}</div></div>
      <div class="field" id="oc-date" hidden><label for="oc-at">Qachon qayta murojaat qilinadi</label><input class="input" id="oc-at" type="datetime-local" value="${tomorrow.getFullYear()}-${pad(tomorrow.getMonth() + 1)}-${pad(tomorrow.getDate())}T11:00"></div>
      <div class="field"><label for="oc-note" id="oc-note-l">Izoh</label><textarea class="input" id="oc-note" rows="2" placeholder="Nima gaplashildi, e'tirozlar…"></textarea></div>
      <div class="tiny" id="oc-hint">Gaplashilgach 1 soat ichida sinov o'qituvchisini belgilang.</div>
      <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>
      ${hist.attempts.length ? `<div class="card flat"><b>Aloqa tarixi</b><div class="list">${hist.attempts.map((a) => `<div class="item"><div class="grow"><div class="t">${esc(a.label)}</div><div class="s">${esc(fmtDate(a.at, false))} ${fmtTime(a.at)} · ${esc(a.by)}${a.note ? " · " + esc(a.note) : ""}</div></div></div>`).join("")}</div></div>` : ""}
      ${con.calls.length ? `<div class="card flat"><div class="between"><b>Qo'ng'iroqlar</b><span class="tiny">${esc([...new Set(con.calls.map((c) => CALL_VIA[c.via] || ""))].filter(Boolean).join(", "))}</span></div>${callsHtml(con.calls)}</div>` : ""}
      ${originHtml(con.origin)}`);
    S.sheetSubmit = async () => {
      const o = S.sel.outcome, note = $("#oc-note").value.trim();
      if (o === "refused" && !note) return toast("Rad etish sababini yozing");
      const body = { outcome: o, note };
      if (o === "later") body.followup_at = new Date($("#oc-at").value).toISOString();
      if (await run(() => api(`students/${lead.id}/attempt`, { method: "POST", body }), o === "no_answer" ? "✅ 5 ta qayta qo'ng'iroq vazifasi yaratildi (mijozning kunduzgi vaqtiga)" : "✅ Saqlandi")) { closeSheet(); platDone(true); }
    };
  },
  "oc-pick": (el) => {
    S.sel.outcome = el.dataset.v;
    document.querySelectorAll("#oc-seg button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.v === S.sel.outcome)));
    $("#oc-date").hidden = S.sel.outcome !== "later";
    $("#oc-note-l").textContent = S.sel.outcome === "refused" ? "Rad etish sababi (majburiy)" : "Izoh";
    $("#oc-hint").textContent = { reached: "Gaplashilgach 1 soat ichida sinov o'qituvchisini belgilang.", no_answer: "Shu kun, ertasi, 3-kun, 1 hafta va 1 oyda qayta qo'ng'iroq vazifalari yaratiladi — har biri mijozning kunduzgi vaqtiga (AQSh vaqti bilan 9:00–21:00) suriladi.",
      later: "Tanlangan sanada eslatma vazifa yaratiladi.", refused: "Lid yopiladi (yo'qotilgan). Umida yoki Axmadali orqaga qaytara oladi." }[S.sel.outcome];
  },
  "lead-transfer": (el) => {
    const lead = platLead(+el.dataset.id);
    if (!lead) return;
    openSheet(`<h3>Boshqa menejerga topshirish · ${esc(lead.name)}</h3>
      <div class="field"><label for="tf-to">Menejer</label><select class="input" id="tf-to">${(S.leadMeta?.sales || []).map((u) => `<option value="${u.id}" ${u.id === lead.sales_id ? "disabled" : ""}>${esc(u.name)}${u.shift ? " · " + esc(u.shift) : ""}</option>`).join("")}</select></div>
      <div class="field"><label for="tf-why">Sabab (majburiy)</label><input class="input" id="tf-why" placeholder="ta'til, smena, til…"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("swap", 18)} Topshirish</button>`);
    S.sheetSubmit = async () => {
      const reason = $("#tf-why").value.trim();
      if (!reason) return toast("Sababini yozing");
      if (await run(() => api(`students/${lead.id}/transfer`, { method: "POST", body: { sales_id: +$("#tf-to").value, reason } }), "✅ Topshirildi")) { closeSheet(); platDone(true); }
    };
  },
  "lead-back": (el) => {
    const lead = platLead(+el.dataset.id);
    if (!lead) return;
    openSheet(`<h3>Bosqichni orqaga qaytarish · ${esc(lead.name)}</h3>
      <div class="tiny">Hozir: <b>${esc(LEAD_ST[lead.status]?.[0] || lead.status)}</b>. Bitta bosqich orqaga qaytadi (sinovdan lidga qaytsa — rejalashtirilgan sinov bekor bo'ladi).</div>
      <div class="field"><label for="rb-why">Sabab (majburiy)</label><input class="input" id="rb-why" placeholder="xato bosilgan…"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("refresh", 18)} Qaytarish</button>`);
    S.sheetSubmit = async () => {
      const reason = $("#rb-why").value.trim();
      if (!reason) return toast("Sababini yozing");
      if (await run(() => api(`students/${lead.id}/rollback`, { method: "POST", body: { reason } }), "✅ Qaytarildi")) { closeSheet(); platDone(true); }
    };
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
    const lead = platLead(+el.dataset.id);
    if (!lead) return;
    const m = await run(() => api("meta"));  // har safar yangidan: o'qituvchi hozirgina qo'shilgan bo'lishi mumkin
    if (!m) return;
    S.meta = m;
    if (!m.teachers.length) return openSheet(`<h3>Sinov darsi · ${esc(lead.name)}</h3>${noTeachers(m)}`);
    const tomorrow = new Date(Date.now() + 864e5);
    const def = `${tomorrow.getFullYear()}-${pad(tomorrow.getMonth() + 1)}-${pad(tomorrow.getDate())}T19:00`;
    openSheet(`<h3>Sinov darsi · ${esc(lead.name)}</h3>
      <div class="field"><label for="tr-teacher">O'qituvchi</label><select class="input" id="tr-teacher">${m.teachers.map((x) => `<option value="${x.id}">${esc(x.name)}${x.shift ? " · " + esc(x.shift) : ""}</option>`).join("")}</select></div>
      ${lead.state ? "" : `<div class="field"><label for="tr-state">Shtat (vaqt zonasi uchun)</label><select class="input" id="tr-state"><option value="">— tanlang —</option>${(m.states || []).map((x) => `<option>${x}</option>`).join("")}</select></div>`}
      <div class="field"><label for="tr-at">Vaqt — o'quvchi zonasida${lead.state ? ` (${esc(lead.state)})` : " (tanlangan shtat)"}</label><input class="input" id="tr-at" type="datetime-local" value="${def}"></div>
      <div class="tiny">Sinov darsi ilovada video orqali bo'ladi — o'quvchi botda bo'lsa, bot eslatadi.</div>
      <div id="tr-err"></div>
      <button class="btn primary block" data-act="sheet-submit">${icon("calendar", 18)} Belgilash</button>`);
    S.sheetSubmit = async () => {
      const state = $("#tr-state")?.value;
      if ($("#tr-state") && !state) return toast("Shtatni tanlang — dars vaqti o'quvchi zonasida bo'ladi");
      const r = await run(() => api(`sales/leads/${lead.id}/trial`, { method: "POST", body: { teacher_id: +$("#tr-teacher").value, at: $("#tr-at").value, state } }));
      if (!r) return;
      if (!r.ok) { $("#tr-err").innerHTML = clashBox(r.clash); haptic("error"); return; }
      platDone();
      openSheet(`<div class="empty" style="padding:8px"><div class="ic" style="background:var(--ok-soft);color:var(--ok)">${icon("check", 28)}</div><b>Sinov belgilandi</b><span class="tiny">${esc(r.teacher)} · ${esc(fmtDate(r.at, false))} ${fmtTime(r.at)}</span></div>
        <div class="banner brand"><span>${icon("video", 18)}</span><div class="grow tiny">Dars ilovada video orqali bo'ladi. ${lead.in_bot ? "O'quvchi botda — bot unga eslatadi." : "O'quvchi hali botda emas — «Botga havola» ni yuboring."}</div></div>`);
    };
  },
  "lead-enroll": (el) => {
    const lead = platLead(+el.dataset.id);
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
      $("#en-res").innerHTML = `<div class="card flat"><b>${esc(r.teacher || "O'qituvchi keyin biriktiriladi")}</b>${r.quotes.map((q) => `<div class="between"><span>${q.months} oy · ${q.lessons} dars</span><span><b class="num">${money(q.total)}</b>${q.pct ? " " + pill("gold", "−" + q.pct + "%") : ""}</span></div>`).join("")}</div>
        ${r.invite ? `<div class="field"><label>O'quvchi hali botda emas — shu havolani yuboring, kirgach to'lov tugmasi chiqadi</label><div class="copy"><code>${esc(r.invite)}</code><button class="btn soft sm" data-act="copy" data-v="${esc(r.invite)}">${icon("copy", 16)}</button></div></div>
        <button class="btn primary block" data-act="share" data-v="${esc(r.invite)}">${icon("share", 18)} Havolani yuborish</button>` : ""}`;
      platDone();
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
      ${e.teachers.length ? "" : noTeachers(e)}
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

// ================================================================== CRM: o'zimizning voronka (amoCRM o'rniga)
// Lidlar o'zi keladi: Telegram bot va reklama havolalari, Google jadval (Meta formalari), sayt formasi,
// Telegram biznes akkaunt chatlari, Instagram/Messenger, Quo qo'ng'iroqlari. Hammasi shu bazada.
const crmAdmin = () => can("crm.settings");
const usd = (v) => "$" + Math.round(+v || 0).toLocaleString("en-US");
const crmColor = (c) => (/^#[0-9a-f]{3,8}$/i.test(c || "") ? c : "var(--line-2)");
const crmPipe = (n) => (String(n || "").match(/\(([^)]+)\)/) || [])[1] || n || "";
const crmWhen = (iso) => (iso ? `${fmtDate(iso, false)}, ${fmtTime(iso)}` : "—");
const CH = { tg: ["send", "Telegram"], ig: ["image", "Instagram"], fb: ["msg", "Facebook"], bot: ["send", "Bot"], sheet: ["table", "Lid formasi"],
  form: ["link", "Sayt formasi"], call: ["phone", "Qo'ng'iroq"], manual: ["user", "Qo'lda"], platform: ["bolt", "Platforma"] };
const crmCh = (c, size = 12) => (CH[c] ? `<span class="ch" title="${esc(CH[c][1])}">${icon(CH[c][0], size)}</span>` : "");
function crmAgo(iso) {
  if (!iso) return "—";
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  return m < 1 ? "hozirgina" : m < 60 ? `${m} daq oldin` : m < 1440 ? `${Math.round(m / 60)} soat oldin` : `${Math.round(m / 1440)} kun oldin`;
}
function crmDue(iso) {
  if (!iso) return "";
  const k = dayKey(iso), today = dayKey(new Date().toISOString()), tmr = dayKey(new Date(Date.now() + 86400000).toISOString());
  return k === today ? `bugun ${fmtTime(iso)}` : k === tmr ? `ertaga ${fmtTime(iso)}` : fmtDate(iso, false);
}
// datetime-local uchun qiymat kompaniya zonasida (Toshkent)
function crmLocal(tz, ms) {
  const p = dparts(new Date(ms).toISOString(), tz);
  return `${p.y}-${pad(p.mo)}-${pad(p.d)}T${p.hh}:${p.mm}`;
}
function crmAt(tz, dayAdd, hh) {
  const p = dparts(new Date(Date.now() + dayAdd * 86400000).toISOString(), tz);
  return `${p.y}-${pad(p.mo)}-${pad(p.d)}T${pad(hh)}:00`;
}

// ---------------------------------------------------------------- voronka (kanban)
function crmQs() {
  const f = S.filter, q = new URLSearchParams();
  if (f.crmp) q.set("pipeline", f.crmp);
  if (f.crmq) q.set("q", f.crmq);
  if (f.crmmgr) q.set("responsible", f.crmmgr);
  if (f.crmcourse) q.set("course", f.crmcourse);
  if (f.crmsrc) q.set("source", f.crmsrc);
  if (f.crmmine === "1") q.set("mine", "1");
  if (f.crmch) q.set("channel", f.crmch);
  if (f.crmtask) q.set("task", f.crmtask);
  if (f.crmdays) q.set("days", f.crmdays);
  if (f.crmunr) q.set("unread", "1");
  const so = crmSort();
  if (so !== "updated") q.set("sort", so);
  return q.toString();
}
const CRM_SORTS = [["updated", "Oxirgi o'zgargani"], ["new", "Yangi kelganlari"], ["old", "Eng eski lidlar"], ["task", "Vazifa muddati"], ["price", "Byudjet: kattadan"], ["name", "Ism: A–Z"]];
const crmSort = () => S.ltSort.crm?.[0] || "updated";
const CRM_FKEYS = ["crmmgr", "crmcourse", "crmsrc", "crmch", "crmtask", "crmdays", "crmunr"];
function crmCard(x, st) {
  const uns = st?.kind === "unsorted", open = st && st.kind === "open";
  const due = x.task ? `<span class="due ${x.task.late ? "late" : dayKey(x.task.due) === dayKey(new Date().toISOString()) ? "today" : ""}">${icon("clock", 12)}${x.task.late ? "Kechikdi · " : ""}${esc(crmDue(x.task.due))}</span>`
    : open && !S.data.crm?.code ? `<span class="due none">${icon("alert", 12)}Vazifa yo'q</span>` : "";
  const who = [x.contact && x.contact !== x.name ? x.contact : "", x.phone || x.telegram].filter(Boolean);
  return `<article class="bcard${x.unread ? " unread" : ""}" role="button" tabindex="0" data-act="crm-lead" data-id="${x.id}" data-st="${st?.id || ""}" ${S.wide && can("crm.move") ? 'draggable="true"' : ""}>
    <span class="t">${crmCh(x.channel)}<span class="nm">${esc(x.name || "Lid #" + x.id)}</span>${x.unread ? `<span class="ub" title="O'qilmagan xabar">${x.unread}</span>` : ""}${x.price ? `<span class="p">${usd(x.price)}</span>` : ""}</span>
    ${who.length ? `<span class="s">${esc(who.join(" · "))}</span>` : ""}
    ${x.badges?.length ? `<span class="tags">${x.badges.map((b) => `<span>${esc(b)}</span>`).join("")}</span>` : ""}
    ${uns ? `<span class="f acc"><button class="btn ok sm" data-act="crm-accept" data-id="${x.id}">${icon("check", 14)} Qabul qilish</button><button class="btn ghost sm" data-act="crm-decline" data-id="${x.id}" title="Keraksiz murojaat">${icon("x", 14)}</button><span class="tiny ago"${x.responsible ? ` title="Mas'ul: ${esc(x.responsible)}"` : ""}>${x.responsible ? esc(x.responsible.split(" ")[0]) + " · " : ""}${crmAgo(x.created_at)}</span></span>`
      : `<span class="f">${due}<span class="grow"></span>${x.responsible ? `<span title="Mas'ul: ${esc(x.responsible)}">${esc(x.responsible.split(" ")[0])}</span>` : `<span class="c-warn" title="Mas'ul biriktirilmagan">—</span>`}</span>`}
  </article>`;
}
SCREENS.crm = {
  load: () => api("crm/board?" + crmQs()),
  full: true,
  prime: (d) => { const w = CRM_WORD[d.code || ""] || CRM_WORD[""]; return w.add ? { act: "crm-new", label: w.add } : null; },
  view(d) {
    const f = S.filter;
    const cols = d.columns.filter((c) => c.kind !== "unsorted" || c.count || !d.code);  // sotuvda har bir yangi lid shu ustundan boshlanadi
    const open = cols.filter((c) => c.kind === "open"), uns = d.columns.find((c) => c.kind === "unsorted");
    const openN = open.reduce((a, c) => a + c.count, 0), openSum = open.reduce((a, c) => a + c.sum, 0);
    const openLeads = open.flatMap((c) => c.leads);
    const late = openLeads.filter((x) => x.task?.late).length, noTask = openLeads.filter((x) => !x.task).length;
    const nf = CRM_FKEYS.filter((k) => f[k]).length, filtered = f.crmq || nf || f.crmmine === "1";
    const code = d.code || "", word = CRM_WORD[code] || CRM_WORD[""];
    const pipes = d.pipelines.length > 1 ? `<div class="seg inline">${d.pipelines.map((p) => `<button data-act="crm-pipe" data-v="${p.id}" aria-pressed="${p.id === d.pipeline_id}">${esc(crmPipe(p.name))}</button>`).join("")}</div>` : "";
    const sel = (k, label, items) => ltSelect(`data-change="crm-f" data-k="${k}"`, label, items.map((e) => [e.id, e.value]), f[k]);
    const main = [!code && (S.me.user.role !== "sales" || !d.own_only) ? sel("crmmgr", "Menejer", d.managers) : "",
      code !== "teachers" ? sel("crmcourse", "Kurs", d.courses) : "", !code ? sel("crmsrc", "Manba", d.sources) : ""].join("");
    const rest = [d.channels?.length > 1 && !code ? sel("crmch", "Kanal", d.channels) : "",
      sel("crmtask", "Vazifa", [{ id: "late", value: "Kechikkan" }, { id: "today", value: "Bugun" }, { id: "none", value: "Vazifasiz" }]),
      sel("crmdays", "Kelgan vaqti", [{ id: "1", value: "Oxirgi 24 soat" }, { id: "7", value: "7 kun" }, { id: "30", value: "30 kun" }, { id: "90", value: "90 kun" }]),
      sel("crmunr", "Xabarlar", [{ id: "1", value: "O'qilmagan" }])].join("");
    const restN = ["crmch", "crmtask", "crmdays", "crmunr"].filter((k) => f[k]).length;
    const sorter = `<select class="input" data-change="crm-sort" aria-label="Saralash" title="Saralash">${CRM_SORTS.map(([k, n]) => `<option value="${k}" ${k === crmSort() ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>`;
    const search = `<input class="input q" id="crm-q" type="search" placeholder="Ism, telefon, Telegram yoki #ID…" value="${esc(f.crmq || "")}" data-input="crm-search">`;
    const mine = `<button class="chip" data-act="crm-mine" aria-pressed="${f.crmmine === "1"}">${icon("user", 14)} Meniki</button>`;
    const sum = `<div class="crm-sum"><span><b class="num">${num(openN)}</b> ${word.open}</span>${openSum ? `<span><b class="num">${usd(openSum)}</b> byudjet</span>` : ""}
      ${uns?.count ? `<span class="c-brand">${icon("inbox", 13)} ${uns.count} ta qabul kutmoqda</span>` : ""}
      ${late ? `<button class="lnk c-bad" data-act="tasks-late">${icon("clock", 13)} ${late} ta vazifa kechikdi</button>` : ""}
      ${noTask && !code ? `<span class="c-warn" title="Har bir ochiq lidda keyingi qadam (vazifa) bo'lishi kerak">${icon("alert", 13)} ${noTask} ta lidda vazifa yo'q</span>` : ""}
      ${code === "students" ? `<span class="tiny">Kartalar platformadan o'zi ochiladi va o'quvchi holatiga qarab o'zi suriladi</span>` : ""}
      <span class="grow"></span><span class="tiny">${d.own_only && S.me.user.role === "sales" ? "Sizning va biriktirilmagan lidlar" : ""}${filtered ? ` · <button class="lnk" data-act="crm-clear">filtrni tozalash</button>` : ""}</span></div>`;
    if (S.wide) {
      return `<div class="crm-top">${pipes}${sum}</div>
        <div class="crm-bar">${search}${main}${sorter}${mine}${ltMore("crm", restN, rest, false)}</div>
        <div class="board">${cols.map((c) => `<section class="bcol${c.closed ? " closed" : ""}${c.kind === "unsorted" ? " uns" : ""}" data-st="${c.id}" data-pid="${d.pipeline_id}" ${c.kind === "unsorted" ? 'data-nodrop="1"' : ""} style="--stage:${crmColor(c.color)}">
          <div class="bcol-h"><div class="nm"><span>${esc(c.name)}</span><span class="n num">${c.count}</span></div>
            <div class="meta">${c.sum ? usd(c.sum) : "&nbsp;"}${c.closed ? `<span class="tiny"> · 30 kun</span>` : ""}</div></div>
          <div class="bcol-b">${c.leads.map((x) => crmCard(x, c)).join("") || `<div class="bempty">${c.kind === "unsorted" && !filtered ? "Yangi lidlar shu yerga tushadi" : "Bo'sh"}</div>`}
            ${c.more ? `<div class="tiny bempty">yana ${c.more} ta — qidiruv bilan toping</div>` : ""}</div></section>`).join("")}</div>`;
    }
    const cur = cols.find((c) => String(c.id) === String(f.crmst)) || (uns?.count ? uns : null) || open.find((c) => c.count) || cols[0];
    return `${pipes ? `<div class="hs">${pipes}</div>` : ""}<div class="filters lt">${search}${ltMore("crm", nf + (f.crmmine === "1" ? 1 : 0), mine + sorter + main + rest, false)}</div>
      <div class="chips">${cols.map((c) => `<button class="chip" data-act="filter" data-k="crmst" data-v="${c.id}" aria-pressed="${c.id === cur?.id}"><i class="sdot" style="--stage:${crmColor(c.color)}"></i>${esc(c.name)}<span class="n">${c.count}</span></button>`).join("")}</div>
      ${sum}
      <div class="cards">${cur?.leads.map((x) => crmCard(x, cur)).join("") || `<div class="card">${empty("kanban", word.none)}</div>`}</div>`;
  },
};
// voronka turiga qarab so'zlar: sotuv | o'qiyotgan o'quvchilar | o'qituvchi nomzodlari
const CRM_WORD = {
  "": { open: "ochiq lid", add: "Yangi lid", none: "Bu bosqichda lid yo'q" },
  students: { open: "o'quvchi", add: "", none: "Bu bosqichda o'quvchi yo'q" },
  teachers: { open: "nomzod", add: "Yangi nomzod", none: "Bu bosqichda nomzod yo'q" },
};

// ---------------------------------------------------------------- lid kartasi
function crmInput(f, pre = "cf") {
  const id = `${pre}-${f.id}`, v = f.value;
  const req = f.required?.length ? ` <em class="req" title="Ba'zi bosqichlarga o'tishda majburiy">*</em>` : "";
  const lab = `<label for="${id}">${esc(f.name)}${req}</label>`;
  const wide = ["textarea", "multiselect"].includes(f.type) ? " wide" : "";
  const init = (x) => `data-cf="${f.id}" data-init="${esc(x ?? "")}"`;
  let el;
  if (["select", "staff"].includes(f.type)) {
    el = `<select class="input" id="${id}" ${init(v)}><option value="">—</option>${f.enums.map((e) => `<option value="${e.id}" ${String(e.id) === String(v) ? "selected" : ""}>${esc(e.value)}</option>`).join("")}</select>`;
  } else if (f.type === "multiselect") {
    const cur = (v || []).map(String);
    el = `<div class="ms" id="${id}" data-ms="1" ${init(JSON.stringify([...cur].sort()))}>${f.enums.map((e) => `<label class="chk"><input type="checkbox" value="${e.id}" ${cur.includes(String(e.id)) ? "checked" : ""}> ${esc(e.value)}</label>`).join("")}</div>`;
  } else if (f.type === "checkbox") {
    return `<div class="field"><label class="chk"><input type="checkbox" id="${id}" ${init(v ? "1" : "")} ${v ? "checked" : ""}> ${esc(f.name)}</label></div>`;
  } else if (f.type === "datetime") {
    el = `<input class="input" type="datetime-local" id="${id}" value="${esc(v || "")}" ${init(v)}>`;
  } else if (f.type === "date") {
    el = `<input class="input" type="date" id="${id}" value="${esc(v || "")}" ${init(v)}>`;
  } else if (f.type === "textarea") {
    el = `<textarea class="input" rows="2" id="${id}" ${init(v)}>${esc(v || "")}</textarea>`;
  } else if (f.type === "url") {
    el = `<div class="url-in"><input class="input" id="${id}" value="${esc(v || "")}" placeholder="https://…" ${init(v)}>${v ? `<button class="btn ghost sm" data-act="open-url" data-url="${esc(v)}" title="Ochish" aria-label="Ochish">${icon("ext", 15)}</button>` : ""}</div>`;
  } else {
    el = `<input class="input" id="${id}" value="${esc(v ?? "")}"${f.type === "number" ? ' inputmode="decimal"' : ""} ${init(v)}>`;
  }
  return `<div class="field${wide}">${lab}${el}</div>`;
}
function crmRead(root) {
  const out = {};
  root?.querySelectorAll("[data-cf]").forEach((el) => {
    const init = el.dataset.init ?? "";
    if (el.dataset.ms) {
      const ids = [...el.querySelectorAll("input:checked")].map((i) => i.value).sort();
      if (JSON.stringify(ids) !== init) out[el.dataset.cf] = ids;
      return;
    }
    if (el.type === "checkbox") { if ((el.checked ? "1" : "") !== init) out[el.dataset.cf] = el.checked; return; }
    const v = el.value.trim();
    if (v !== init) out[el.dataset.cf] = v;
  });
  return out;
}
const NOTE_IC = { call_in: "callIn", call_out: "callOut", system: "bolt", stage: "chevR", note: "msg" };
const crmMsgs = (d) => d.messages.map((m) => `<div class="msg ${m.dir}${m.status === "failed" ? " failed" : ""}"><div class="b">${esc(m.text)}</div>
      <div class="tiny">${m.dir === "out" ? esc(m.author || "Telefondan") + " · " : ""}${crmWhen(m.at)}${m.status === "failed" ? ` · <span class="c-bad">yuborilmadi: ${esc(m.error || "")}</span>` : ""}</div></div>`).join("");
// Ochiq yozishma va «Chatlar» ro'yxati o'zi yangilanib turadi (sahifani yangilash shart emas). Kompyuter oldida odam
// bo'lmasa — so'ralmaydi: karta ochiq qolib ketgani uchun xabar «o'qilgan» bo'lib qolmasin.
let crmActive = Date.now();
for (const ev of ["pointermove", "pointerdown", "keydown", "touchstart"]) addEventListener(ev, () => { crmActive = Date.now(); }, { passive: true });
setInterval(async () => {
  if (document.hidden || !S.me || Date.now() - crmActive > 180000) return;
  const box = $("#lc-chat"), cur = S.crmLead;
  if (box && cur) {
    const d = await api(`crm/leads/${cur.id}`).catch(() => null);
    if (!d || S.crmLead !== cur || !$("#lc-chat")) return;
    if (d.reply?.can !== cur.reply?.can && !$("#ch-text")?.value.trim()) return crmLeadSheet(cur.id, true);
    const sig = (x) => x.messages.map((m) => m.id + (m.status || "")).join();
    if (sig(d) === sig(cur)) return;
    cur.messages = d.messages;
    box.innerHTML = crmMsgs(d);
    box.scrollTop = box.scrollHeight;
  } else if (S.tab === "crm_chats" && !S.sheet && !document.activeElement?.matches?.("input,select,textarea")) load("crm_chats", true);
}, 15000);
function crmChat(d) {
  if (!d.messages.length && !d.reply?.can) return "";
  const ch = d.reply?.channel || d.messages[d.messages.length - 1]?.channel;
  const msgs = crmMsgs(d);
  return `<section class="lc-box"><div class="lc-bh"><b>Chat</b>${ch ? `<span class="tiny">${crmCh(ch, 13)} ${esc(CH[ch]?.[1] || "")}${d.reply?.via ? ` · ${esc(d.reply.via)}` : ""}</span>` : ""}</div>
    <div class="chat" id="lc-chat">${msgs || `<div class="tiny">Hali xabar yo'q</div>`}</div>
    ${d.reply?.can ? `<div class="row chat-in"><textarea class="input" id="ch-text" rows="2" placeholder="Javob yozing — mijozga ${esc(CH[ch]?.[1] || "")}${d.reply?.via ? ` (${esc(d.reply.via)})` : ""} orqali boradi" maxlength="4000"></textarea>
      <button class="btn primary sm" data-act="crm-send" aria-label="Yuborish">${icon("send", 16)}</button></div>`
      : d.reply?.late ? `<div class="banner warn chat-late"><span>${icon("clock", 18)}</span><div class="grow tiny" style="color:var(--ink)">${esc(d.reply.why)}</div>
        ${d.reply.open ? `<button class="btn soft sm" data-act="open-url" data-url="${esc(d.reply.open)}">${icon("image", 15)} Instagram'da ochish</button>` : ""}</div>`
      : d.reply?.why ? `<div class="tiny">Javob yozish uchun: ${esc(d.reply.why)}${crmAdmin() ? ` — <button class="lnk" data-act="tab" data-tab="crm_settings">CRM sozlamalari</button>` : ""}</div>` : ""}</section>`;
}
// «Platforma» bo'limi (avvalgi «Platforma lidlari»): sinov darsi, aloqa natijasi, botga havola, to'lovga o'tkazish
const canPlat = () => can("sales.attempt", "sales.trial", "sales.enroll");
function platBox(d) {
  const box = (body, side = "") => `<section class="lc-box plat"><div class="lc-bh"><b>Platforma</b>${side}</div>${body}</section>`;
  if (!d.platform) {
    return box(`<div class="tiny">Sinov darsi, o'qituvchi va to'lov platformada bo'ladi. Qo'shish uchun kontaktda telefon raqami bo'lsin.</div>
      <div class="btns"><button class="btn soft sm" data-act="crm-platform">${icon("plus", 15)} Platformaga qo'shish</button></div>`);
  }
  const card = `<button class="btn ghost sm" data-act="st-open" data-id="${d.platform.id}">${icon("user", 15)} O'quvchi kartasi</button>`;
  const x = S.platLead;
  if (!x || !x.pipeline) return box(`<div class="btns">${card}</div>`, pill("ok", STATUS_UZ[d.platform.status] || d.platform.status || ""));
  const st = LEAD_ST[x.status] || [STATUS_UZ[x.status] || x.status, "grey"];
  const hot = x.status === "trial_done" && x.discount_deadline && new Date(x.discount_deadline).getTime() > Date.now();
  const f = (ic, html, cls = "") => `<span class="${cls}">${icon(ic, 14)}${html}</span>`;
  const facts = [
    !x.claimed ? f("alert", "Olinmagan", "bad") : x.sales ? f("user", esc(x.sales)) : "",
    x.attempts ? f("callOut", `${x.attempts} urinish${x.reached_at ? " · gaplashildi" : ""}`, x.reached_at ? "ok" : "warn")
      : x.reached_at ? f("check", "Gaplashildi", "ok") : x.claimed ? f("callOut", "Aloqa yo'q", "bad") : "",
    x.calls ? f("phone", `${x.calls} qo'ng'iroq`) : "",
    x.trial_at ? f("calendar", `Sinov ${esc(fmtDate(x.trial_at, false))}, ${fmtTime(x.trial_at)}${x.trial_teacher ? " · " + esc(x.trial_teacher) : ""}`) : "",
    x.followup_at ? f("clock", "Qayta: " + esc(fmtDate(x.followup_at, false)), "warn") : "",
    x.trial_id && x.steps_done ? `<span><button class="pill line" style="cursor:pointer" data-act="steps-open" data-id="${x.trial_id}">${x.steps_done}/8 qadam</button></span>` : "",
    f(x.in_bot ? "check" : "send", x.in_bot ? "Botda" : "Botda emas", x.in_bot ? "ok" : ""),
  ].filter(Boolean);
  const [act, ic, label, aid] = leadNext(x);
  const sec = [];
  if (act !== "lead-call" && x.claimed) sec.push(["lead-call", "phone", "Aloqa natijasi"]);
  if (["lead", "trial_scheduled"].includes(x.status) && act !== "lead-trial") sec.push(["lead-trial", "calendar", "Sinov"]);
  if (["trial_done", "agreed"].includes(x.status) && act !== "lead-enroll") sec.push(["lead-enroll", "card", "To'lovga"]);
  if (x.can_invite && act !== "lead-invite" && x.status !== "lead") sec.push(["lead-invite", "share", "Botga havola"]);
  return box(`${hot ? `<div class="timer">${icon("clock", 15)}<span class="grow">10% chegirma tugashiga</span><b data-until="${x.discount_deadline}">--:--</b></div>` : ""}
    ${facts.length ? `<div class="facts">${facts.join("")}</div>` : ""}
    ${x.status === "trial_done" ? `<div class="btns"><button class="btn ok sm" data-act="trial-out" data-id="${x.id}" data-v="1">${icon("check", 15)} Rozi bo'ldi</button><button class="btn bad sm" data-act="trial-out" data-id="${x.id}" data-v="0">Rozi emas</button></div>` : ""}
    <div class="lead-acts"><button class="btn primary sm" data-act="${act}" data-id="${aid ?? x.id}">${icon(ic, 15)} ${label}</button>
      ${sec.map(([a, i2, l]) => `<button class="btn soft sm" data-act="${a}" data-id="${x.id}">${icon(i2, 15)} ${l}</button>`).join("")}
      <span class="spacer"></span>${card}<button class="btn ghost sm" data-act="lead-more" data-id="${x.id}" aria-label="Boshqa amallar" title="Boshqa amallar">${icon("dots", 16)}</button></div>`,
    pill(st[1], st[0]));
}
async function crmLeadSheet(id, scrollChat) {
  const d = await run(() => api(`crm/leads/${id}`));
  if (!d) return;
  S.crmLead = d;
  S.platLead = null;
  if (d.platform && canPlat()) {
    const [pl, lm] = await Promise.all([api(`sales/leads/${d.platform.id}`).catch(() => null),
      S.leadMeta ? null : api("leads/meta").catch(() => null)]);
    S.platLead = pl;
    if (lm) S.leadMeta = lm;
  }
  const p = d.pipelines.find((x) => x.id === d.pipeline_id) || { statuses: [] };
  const unsorted = d.status.kind === "unsorted", closed = d.status.closed;
  const steps = p.statuses.filter((s) => s.kind === "open"), mv = can("crm.move"), ed = can("crm.edit");
  const ci = steps.findIndex((s) => s.id === d.status.id);
  const won = p.statuses.find((s) => s.kind === "won"), lost = p.statuses.find((s) => s.kind === "lost");
  const stageBar = unsorted ? "" : `<div class="stages" role="group" aria-label="Bosqich">${steps.map((s, i) => `<button data-act="crm-stage" data-pid="${p.id}" data-st="${s.id}" style="--stage:${crmColor(s.color)}"
      class="${i < ci ? "done" : i === ci ? "cur" : ""}" ${i === ci || !mv ? "disabled" : ""} aria-pressed="${i === ci}" title="${esc(s.name)}">${esc(s.name)}</button>`).join("")}</div>
    ${!mv ? "" : `<div class="stage-end">${won ? `<button class="btn sm ${d.status.kind === "won" ? "ok" : "soft"}" data-act="crm-stage" data-pid="${p.id}" data-st="${won.id}" ${d.status.kind === "won" ? "disabled" : ""}>${icon("check", 15)} ${esc(won.name)}</button>` : ""}
      ${lost ? `<button class="btn sm bad" data-act="crm-stage" data-pid="${p.id}" data-st="${lost.id}" ${d.status.kind === "lost" ? "disabled" : ""}>${icon("x", 15)} ${esc(lost.name)}</button>` : ""}
      ${d.pipelines.filter((x) => x.id !== p.id && (x.code || "") === (d.code || "")).length ? `<select class="input sm" data-change="crm-pipemove" aria-label="Boshqa voronkaga"><option value="">Boshqa voronkaga…</option>${d.pipelines.filter((x) => x.id !== p.id && (x.code || "") === (d.code || "")).map((x) => `<optgroup label="${esc(x.name)}">${x.statuses.filter((s) => s.kind !== "unsorted").map((s) => `<option value="${x.id}:${s.id}">${esc(s.name)}</option>`).join("")}</optgroup>`).join("")}</select>` : ""}</div>`}`;
  const banners = [
    unsorted ? `<div class="banner brand acts"><span>${icon("inbox", 18)}</span><div class="grow"><b>Yangi murojaat</b> · ${esc(d.channel_name || "")}<div class="tiny" style="color:var(--ink)">${mv ? "Qabul qiling — lid sizga biriktiriladi va voronkaga o'tadi. Keraksiz bo'lsa — rad eting." : "Hali hech kim qabul qilmagan."}</div></div>
      ${!mv ? "" : `<select class="input sm" id="acc-st" aria-label="Bosqich"><option value="">Manbaga qarab</option>${steps.map((s) => `<option value="${s.id}">${esc(s.name)}</option>`).join("")}</select>`}
      <button class="btn ok sm" data-act="crm-accept" data-id="${d.id}" data-from="card">${icon("check", 15)} Qabul qilish</button><button class="btn ghost sm" data-act="crm-decline" data-id="${d.id}" data-from="card">Rad etish</button>${d.channel === "tg" || d.channel === "ig" || d.channel === "fb" ? `<button class="btn ghost sm" data-act="crm-decline" data-id="${d.id}" data-from="card" data-personal="1" title="Tanish yoki hamkasb — bundan keyin bu odamning xabarlari CRM'ga olinmaydi">${icon("user", 14)} Shaxsiy chat</button>` : ""}</div>` : "",
    closed ? `<div class="banner ${d.status.won ? "ok" : "bad"}"><span>${icon(d.status.won ? "check" : "x", 18)}</span><div class="grow">Lid yopilgan: <b>${esc(d.status.name)}</b>${d.closed_at ? ` · ${crmWhen(d.closed_at)}` : ""}</div></div>` : "",
  ].join("");
  const c = d.contact;
  const ct = c ? `<div class="lc-ct"><div class="between"><b>${esc(c.name || "Kontakt")}</b><button class="btn ghost sm" data-act="crm-contact" data-id="${c.id}">${icon("pen", 14)} Tahrirlash</button></div>
      ${c.phones.map((ph) => `<div class="row"><a href="tel:${esc(ph)}">${icon("phone", 14)} ${esc(ph)}</a><button class="btn ghost sm" data-act="copy" data-v="${esc(ph)}" aria-label="Nusxa">${icon("copy", 14)}</button></div>`).join("")}
      ${c.telegram ? `<div><button class="lnk" data-act="open-url" data-url="${esc("https://t.me/" + c.telegram.replace(/^@/, ""))}">${icon("send", 14)} ${esc(c.telegram)}</button></div>` : ""}
      ${c.instagram ? `<div><button class="lnk" data-act="open-url" data-url="${esc("https://instagram.com/" + encodeURIComponent(c.instagram))}">${icon("image", 14)} @${esc(c.instagram)}</button></div>` : ""}
      ${c.email ? `<div class="tiny">${esc(c.email)}</div>` : ""}
      ${!c.phones.length && !c.telegram && !c.email ? `<div class="tiny c-warn">Telefon yozilmagan — chatda so'rang</div>` : ""}</div>
      ${d.other_leads.length ? `<details class="lc-done"><summary class="tiny">Boshqa lidlari: ${d.other_leads.length}</summary>${d.other_leads.map((x) => `<div class="item click" data-act="crm-lead" data-id="${x.id}"><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${esc(x.status)} · ${crmAgo(x.updated_at)}</div></div></div>`).join("")}</details>` : ""}`
    : `<div class="tiny">Kontakt biriktirilmagan</div>`;
  const open = d.tasks.filter((t) => !t.done), done = d.tasks.filter((t) => t.done);
  const task = (t) => `<div class="lc-task${t.late ? " late" : ""}${t.done ? " done" : ""}">
      ${t.done ? `<span class="tcheck on">${icon("check", 13)}</span>` : `<button class="tcheck" data-act="crm-task-done" data-id="${t.id}" title="Bajarildi" aria-label="Bajarildi"></button>`}
      <div class="grow"><div><b>${esc(t.type)}</b> · <span class="${t.late ? "c-bad" : ""}">${esc(crmDue(t.due))}</span>${t.responsible ? ` · ${esc(t.responsible)}` : ""}</div>
        <div>${esc(t.text)}</div>${t.result ? `<div class="tiny">Natija: ${esc(t.result)}</div>` : ""}</div></div>`;
  const tz = d.tz || "Asia/Tashkent";
  const presets = [["1 soatdan", crmLocal(tz, Date.now() + 3600000)], ["Bugun 18:00", crmAt(tz, 0, 18)], ["Ertaga 10:00", crmAt(tz, 1, 10)], ["3 kundan", crmAt(tz, 3, 10)]];
  const nf = S.filter.crmnf || "all";
  const shown = d.notes.filter((n) => nf === "all" || (nf === "note" ? ["note", "call_in", "call_out"].includes(n.type) : true));
  const notes = shown.map((n) => `<div class="lc-note ${n.type}"><span class="ic">${icon(NOTE_IC[n.type] || "msg", 14)}</span><div class="grow">
      <div class="tiny">${esc(n.author || "Tizim")} · ${crmWhen(n.at)}</div><div class="nt">${esc(n.text)}</div>${callLink(n, n.call_id)}</div></div>`).join("") || `<div class="tiny">Yozuv yo'q</div>`;
  const users = (sel) => d.users.map((u) => `<option value="${u.id}" ${u.id === sel ? "selected" : ""}>${esc(u.value)}</option>`).join("");
  openSheet(`<div class="lc-head">
      <div class="lc-top"><span class="sdot lg" style="--stage:${crmColor(d.status.color)}"></span><input class="input lc-name" id="lc-name" value="${esc(d.name)}" aria-label="Lid nomi">
        ${d.can_delete ? `<button class="btn ghost sm" data-act="crm-del" title="Lidni o'chirish" aria-label="O'chirish">${icon("trash", 15)}</button>` : ""}</div>
      <div class="tiny">#${d.id} · ${esc(crmPipe(p.name))} · <b>${esc(d.status.name)}</b>${d.channel_name ? ` · ${crmCh(d.channel)} ${esc(d.channel_name)}` : ""} · yaratilgan ${crmWhen(d.created_at)} · bosqichda ${crmAgo(d.stage_at).replace(" oldin", "")}</div>
    </div>
    ${stageBar}${banners}
    <div class="lc-grid">
      <div class="lc-main" id="lc-fields">
        <div class="lc-fields"><div class="field" ${d.code ? "hidden" : ""}><label for="lc-price">Byudjet, $</label><input class="input" id="lc-price" inputmode="decimal" value="${d.price || ""}"></div>
          <div class="field"><label for="lc-resp">Mas'ul</label><select class="input" id="lc-resp"><option value="">—</option>${users(d.responsible_user_id)}</select></div></div>
        ${d.sections.map((s) => `<details class="lc-sec" open><summary>${esc(s.title)}</summary><div class="lc-fields">${s.items.map((f) => crmInput(f)).join("")}</div></details>`).join("")}
        ${d.utm.length ? `<details class="lc-sec"><summary>Reklama / UTM</summary><div class="lc-fields">${d.utm.map(([k, v]) => `<div class="field"><label>${esc(k)}</label><div class="ro">${esc(v)}</div></div>`).join("")}</div></details>` : ""}
        <div class="lc-save"><button class="btn primary" data-act="crm-save">${icon("check", 17)} Saqlash</button><span class="tiny">O'zgarishlar lid tarixiga yoziladi</span></div>
      </div>
      <div class="lc-side">
        ${d.code === "teachers" ? teacherBox(d, won) : canPlat() ? platBox(d) : ""}
        ${crmChat(d)}
        <section class="lc-box"><div class="lc-bh"><b>Kontakt</b></div>${ct}</section>
        <section class="lc-box"><div class="lc-bh"><b>Vazifalar</b><span class="tiny">${open.length ? `${open.length} ta ochiq` : ""}</span></div>
          ${open.map(task).join("") || (closed ? "" : `<div class="banner"><span>${icon("alert", 16)}</span><div class="grow tiny" style="color:var(--ink)">Keyingi qadam yo'q${ed ? " — vazifa qo'ying" : ""}</div></div>`)}
          <div class="lc-add">
            <div class="row"><select class="input sm" id="tk-type" aria-label="Turi">${d.task_types.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("")}</select>
              <input class="input sm" type="datetime-local" id="tk-due" value="${presets[2][1]}" aria-label="Muddat"></div>
            <div class="chips">${presets.map(([n, v]) => `<button class="chip" data-act="crm-due" data-v="${v}">${n}</button>`).join("")}</div>
            <div class="row"><input class="input sm" id="tk-text" placeholder="Nima qilish kerak? (masalan: qayta qo'ng'iroq)" maxlength="1000">
              <select class="input sm" id="tk-resp" aria-label="Mas'ul" style="max-width:130px">${users(d.responsible_user_id || d.me)}</select>
              <button class="btn primary sm" data-act="crm-task-add" aria-label="Vazifa qo'shish">${icon("plus", 15)}</button></div>
          </div>
          ${done.length ? `<details class="lc-done"><summary class="tiny">Bajarilgan: ${done.length}</summary>${done.slice(0, 20).map(task).join("")}</details>` : ""}</section>
        <section class="lc-box"><div class="lc-bh"><b>Izohlar va tarix</b><div class="seg inline mini"><button data-act="crm-nf" data-v="all" aria-pressed="${nf === "all"}">Hammasi</button><button data-act="crm-nf" data-v="note" aria-pressed="${nf === "note"}">Izohlar</button></div></div>
          <div class="row"><textarea class="input" id="nt-text" rows="2" placeholder="Izoh yozing" maxlength="4000"></textarea></div>
          <div class="btns" style="justify-content:flex-end"><button class="btn soft sm" data-act="crm-note">${icon("send", 15)} Qo'shish</button></div>
          <div class="lc-notes">${notes}</div></section>
      </div>
    </div>`, (root) => {
    root.querySelector(".sheet").classList.add("wide", "xwide", "nofocus");
    if (!ed) {  // faqat ko'rish ruxsati: maydonlar o'zgarmaydi, vazifa va izoh qo'shilmaydi
      root.querySelectorAll("#lc-name, #lc-fields input, #lc-fields select, #lc-fields textarea").forEach((x) => { x.disabled = true; });
      root.querySelectorAll(".lc-save, .lc-add").forEach((x) => x.remove());
      root.querySelector("#nt-text")?.closest(".row").remove();
    }
    const ch = root.querySelector("#lc-chat");
    if (ch) { ch.scrollTop = ch.scrollHeight; if (scrollChat) ch.closest(".lc-box").scrollIntoView({ block: "nearest" }); }
  });
}

async function crmMove(id, pid, st, cf) {
  const r = await run(() => api(`crm/leads/${id}/move`, { method: "POST", body: { pipeline_id: pid, status_id: st, cf: cf || {} } }));
  if (!r) { if (S.tab === "crm") load("crm", true); return false; }
  if (r.ok === false) {
    if (S.tab === "crm") load("crm", true);
    if (r.missing?.length) { crmRequired(id, pid, st, r); return false; }
    toast(r.error || "Bo'lmadi", "bad");
    return false;
  }
  toast("✅ Bosqich o'zgardi");
  if (S.tab === "crm") load("crm", true);
  if (r.hired) { crmHired(r.hired); return false; }  // ishga olindi — havola oynasi ochiq qolsin
  return true;
}
// O'qituvchi nomzodi «Ishga olindi»: platformadagi profil va botga kirish havolasi
function crmHired(h) {
  openSheet(`<h3>${icon("check", 20)} Ishga olindi: ${esc(h.name)}</h3>
    ${h.invite ? `<div class="muted">Platformada o'qituvchi profili ochildi. Havolani o'qituvchiga yuboring — u botga kirib, profilining majburiy maydonlarini to'ldiradi (F.I.Sh, tug'ilgan sana, telefon, Telegram, sertifikat nusxasi, rasm). Shundan keyingina unga o'quvchi va sinov darsi biriktiriladi.</div>
      <div class="row"><input class="input" readonly value="${esc(h.invite)}" aria-label="Botga kirish havolasi"><button class="btn soft sm" data-act="copy" data-v="${esc(h.invite)}">${icon("copy", 14)} Nusxa</button></div>`
      : `<div class="muted">Bu telefon raqamli o'qituvchi platformada avvaldan bor — nomzod kartasi shu profilga bog'landi.</div>`}
    <div class="btns"><button class="btn ghost" data-act="person-open" data-id="${h.id}">${icon("user", 15)} O'qituvchi profili</button></div>`);
}
function teacherBox(d, won) {
  const t = d.teacher;
  return `<section class="lc-box plat"><div class="lc-bh"><b>O'qituvchi profili</b>${t ? pill(t.tg ? "ok" : "warn", t.tg ? "botga ulangan" : "botga hali kirmagan") : ""}</div>
    ${t ? `<div class="btns"><button class="btn ghost sm" data-act="person-open" data-id="${t.id}">${icon("user", 15)} ${esc(t.name)}</button></div>`
      : `<div class="tiny">Nomzod «${esc(won?.name || "Ishga olindi")}» bosqichiga o'tkazilsa — platformada o'qituvchi profili va botga kirish havolasi o'zi yaratiladi.</div>`}</section>`;
}
function crmStageName(pid, st) {
  const ps = S.crmLead?.pipelines || S.data.crm?.pipelines || [];
  return ps.find((p) => p.id === pid)?.statuses.find((s) => s.id === st)?.name || "";
}
function crmRequired(id, pid, st, r) {
  const reopen = S.sheet && S.crmLead?.id === id;
  openSheet(`<h3>«${esc(crmStageName(pid, st))}» bosqichi uchun</h3>
    <div class="muted">Qoida: bu bosqichga o'tkazishdan oldin quyidagilarni to'ldiring.</div>
    <div class="lc-fields one" id="req-f">${r.missing.map((f) => crmInput(f, "rq")).join("")}</div>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash va o'tkazish</button>`);
  S.sheetSubmit = async () => {
    const cf = crmRead($("#req-f"));
    if (Object.keys(cf).length < r.missing.length) return toast("⚠️ Hamma maydonni to'ldiring");
    if (await crmMove(id, pid, st, cf)) { if (reopen) crmLeadSheet(id); else closeSheet(); }
  };
}
// Kanban: sichqoncha bilan sudrab bosqichni o'zgartirish
function crmDrop(id, from, to, pid) {
  const d = S.data.crm;
  const a = d?.columns?.find((c) => c.id === from), b = d?.columns?.find((c) => c.id === to);
  const i = a ? a.leads.findIndex((x) => x.id === id) : -1;
  if (i >= 0 && b) {
    const [x] = a.leads.splice(i, 1);
    b.leads.unshift(x);
    a.count--; b.count++; a.sum -= x.price || 0; b.sum += x.price || 0;
    render();
  }
  crmMove(id, pid, to);
}
let crmDrag = null;
document.addEventListener("dragstart", (e) => {
  const c = e.target.closest?.(".bcard[draggable]");
  if (!c) return;
  crmDrag = { id: +c.dataset.id, st: +c.dataset.st };
  e.dataTransfer.effectAllowed = "move";
  e.dataTransfer.setData("text/plain", c.dataset.id);
  requestAnimationFrame(() => c.classList.add("drag"));
});
document.addEventListener("dragend", () => {
  document.querySelectorAll(".bcard.drag, .bcol.over").forEach((x) => x.classList.remove("drag", "over"));
  crmDrag = null;
});
document.addEventListener("dragover", (e) => {
  const col = e.target.closest?.(".bcol[data-st]");
  if (!col || !crmDrag || col.dataset.nodrop) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = "move";
  document.querySelectorAll(".bcol.over").forEach((x) => x !== col && x.classList.remove("over"));
  col.classList.add("over");
});
document.addEventListener("drop", (e) => {
  const col = e.target.closest?.(".bcol[data-st]");
  if (!col || !crmDrag) return;
  e.preventDefault();
  col.classList.remove("over");
  const { id, st } = crmDrag;
  crmDrag = null;
  if (+col.dataset.st !== st && !col.dataset.nodrop) crmDrop(id, st, +col.dataset.st, +col.dataset.pid);
});
// role="button" kartalar klaviaturadan ham ochilsin
document.addEventListener("keydown", (e) => {
  if ((e.key === "Enter" || e.key === " ") && e.target.matches?.('[role="button"][data-act]')) { e.preventDefault(); e.target.click(); }
});

// ---------------------------------------------------------------- chatlar
SCREENS.crm_chats = {
  load: () => api("crm/chats" + (S.filter.crmcu === "1" ? "?unread=1" : "")),
  view(d) {
    const u = S.filter.crmcu === "1";
    const head = `<div class="filters"><div class="seg inline"><button data-act="crm-cu" data-v="" aria-pressed="${!u}">Hammasi</button><button data-act="crm-cu" data-v="1" aria-pressed="${u}">O'qilmagan</button></div>
      <span class="grow"></span><span class="tiny">Telegram biznes akkaunt, bot, Instagram va Messenger yozishmalari</span></div>`;
    if (!d.items.length) return `${head}<div class="card">${empty("msg", u ? "O'qilmagan xabar yo'q" : "Hali yozishma yo'q", crmAdmin() ? "Telegram biznes akkaunt va Instagram'ni CRM sozlamalari → Ulanishlar bo'limida ulang" : "")}</div>`;
    const L = ltList("chats", d.items, {
      search: (x) => `${x.name} ${x.text}`, ph: "Ism yoki xabar matni…",
      filters: [{ k: "ch", label: "Kanal", get: (x) => x.channel_name }, { k: "st", label: "Bosqich", get: (x) => x.stage },
        { k: "mgr", label: "Mas'ul", get: (x) => x.responsible || "Biriktirilmagan" }],
      sorts: [["at", "Oxirgi xabar", (x) => x.at, -1], ["unread", "O'qilmaganlar tepada", (x) => x.unread || 0, -1], ["name", "Ism: A–Z", (x) => x.name, 1]] });
    return `${head}${L.bar}${L.rows.length ? "" : ltNone(L, "")}<div class="card"${L.rows.length ? "" : " hidden"}><div class="list">${L.rows.map((x) => `<div class="item click chat-row${x.unread ? " unread" : ""}" data-act="crm-lead" data-id="${x.lead_id}" data-chat="1">
        <div class="avatar xs">${esc(initials(x.name))}</div>
        <div class="grow"><div class="t">${crmCh(x.channel, 13)} ${esc(x.name || "—")} ${x.unsorted ? pill("brand", "yangi") : `<i class="sdot" style="--stage:${crmColor(x.stage_color)}" title="${esc(x.stage)}"></i><span class="tiny">${esc(x.stage)}</span>`}</div>
          <div class="s">${x.dir === "out" ? "Siz: " : ""}${esc(x.text)}</div></div>
        <div class="r"><div class="tiny">${crmAgo(x.at)}</div>${x.unread ? `<span class="ub">${x.unread}</span>` : x.responsible ? `<div class="tiny">${esc(x.responsible.split(" ")[0])}</div>` : ""}</div></div>`).join("")}</div></div>`;
  },
};

// ---------------------------------------------------------------- kontaktlar
SCREENS.crm_contacts = {
  load: () => api("crm/contacts?" + new URLSearchParams({ q: S.filter.crmcq || "", sort: S.filter.crmcs || "", has: S.filter.crmch2 || "" })),
  view(d) {
    const f = S.filter;
    const search = `<div class="filters lt"><input class="input q" id="crm-cq" type="search" placeholder="Ism, telefon, Telegram, email…" value="${esc(f.crmcq || "")}" data-input="crm-csearch">
      ${ltSelect('data-change="crm-cf" data-k="crmch2"', "Kontaktlar", [["lead", "Lidi bor"], ["nolead", "Lidi yo'q"], ["tg", "Telegram bor"], ["ig", "Instagram bor"], ["nophone", "Telefonsiz"]], f.crmch2)}
      <select class="input" data-change="crm-cf" data-k="crmcs" aria-label="Saralash">${[["", "Oxirgi o'zgargani"], ["new", "Yangi qo'shilgani"], ["name", "Ism: A–Z"], ["leads", "Lidlari ko'pi"]].map(([k, n]) => `<option value="${k}" ${k === (f.crmcs || "") ? "selected" : ""}>${n}</option>`).join("")}</select></div>`;
    if (!d.items.length) return `${search}<div class="card">${empty("contacts", f.crmcq || f.crmch2 ? "Topilmadi" : "Kontakt yo'q")}</div>`;
    const chs = (x) => `${x.tg ? crmCh("tg") : ""}${x.ig ? crmCh("ig") : ""}`;
    return `${search}${S.wide ? table(["Ism", "Telefon", "Telegram", ["Lidlar", "r"], "Yangilangan"], d.items.map((x) => `<tr class="click" data-act="crm-contact" data-id="${x.id}">
        <td><div class="row" style="gap:10px"><div class="avatar xs">${esc(initials(x.name))}</div><b>${esc(x.name || "—")}</b>${chs(x)}</div></td>
        <td class="num">${esc(x.phones.join(", ") || "—")}</td><td>${esc(x.telegram || "—")}</td><td class="r num">${x.leads}</td><td class="tiny">${crmAgo(x.updated_at)}</td></tr>`))
      : `<div class="card"><div class="list">${d.items.map((x) => `<div class="item click" data-act="crm-contact" data-id="${x.id}"><div class="avatar xs">${esc(initials(x.name))}</div>
          <div class="grow"><div class="t">${esc(x.name || "—")} ${chs(x)}</div><div class="s">${esc([x.phones[0], x.telegram].filter(Boolean).join(" · "))}</div></div><span class="tiny">${x.leads} lid</span></div>`).join("")}</div></div>`}
      ${d.items.length >= 300 ? `<div class="tiny">Birinchi 300 tasi ko'rsatildi — qidiruv yoki filtrdan foydalaning</div>` : ""}`;
  },
};
async function crmContactSheet(id) {
  const fromLead = S.sheet && S.crmLead ? S.crmLead.id : null;  // lid kartasidan ochilgan bo'lsa — saqlagach qaytamiz
  const c = await run(() => api(`crm/contacts/${id}`));
  if (!c) return;
  openSheet(`<h3>${esc(c.name || "Kontakt")}</h3>
    <div class="field"><label for="ct-name">Ism</label><input class="input" id="ct-name" value="${esc(c.name || "")}"></div>
    <div class="field"><label for="ct-ph">Telefon(lar) — har biri alohida qatorda</label><textarea class="input" id="ct-ph" rows="2">${esc(c.phones.join("\n"))}</textarea></div>
    <div class="grid2"><div class="field"><label for="ct-tg">Telegram</label><input class="input" id="ct-tg" value="${esc(c.telegram || "")}" placeholder="@username"></div>
      <div class="field"><label for="ct-em">Email</label><input class="input" id="ct-em" type="email" value="${esc(c.email || "")}"></div></div>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>
    ${c.leads.length ? `<div class="field"><label>Lidlari</label><div class="list">${c.leads.map((x) => `<div class="item click" data-act="crm-lead" data-id="${x.id}"><div class="grow"><div class="t">${esc(x.name)}</div><div class="s">${esc(x.status)} · ${crmAgo(x.updated_at)}</div></div>${x.price ? `<span class="amt">${usd(x.price)}</span>` : ""}</div>`).join("")}</div></div>` : ""}`);
  S.sheetSubmit = async () => {
    const body = { name: $("#ct-name").value.trim(), phones: $("#ct-ph").value, telegram: $("#ct-tg").value.trim(), email: $("#ct-em").value.trim() };
    const r = await run(() => api(`crm/contacts/${id}`, { method: "POST", body }), (x) => (x.changed === false ? "O'zgarish yo'q" : "✅ Saqlandi"));
    if (!r) return;
    closeSheet();
    if (fromLead) crmLeadSheet(fromLead);
    if (S.tab === "crm_contacts") load("crm_contacts", true);
  };
}

// ---------------------------------------------------------------- sotuv hisoboti
function hbars(rows, { val = (r) => r.count, label = (r) => r.name, sub = () => "" } = {}) {
  const max = Math.max(1, ...rows.map(val));
  return `<div class="funnel">${rows.map((r) => `<div class="fstep"><span class="lbl" title="${esc(label(r))}">${esc(label(r))}</span><span class="trk"><i style="width:${(100 * val(r)) / max}%"></i></span>
    <span class="val num">${num(val(r))}${sub(r) ? `<small>${sub(r)}</small>` : ""}</span></div>`).join("")}</div>`;
}
SCREENS.crm_report = {
  load: () => {
    const f = S.filter, q = new URLSearchParams({ period: perOf("crmrp") });
    for (const [k, p] of [["crmrpp", "pipeline"], ["crmrm", "responsible"], ["crmrs", "source"], ["crmrc", "course"]]) if (f[k]) q.set(p, f[k]);
    return api("crm/report?" + q);
  },
  view(d) {
    const k = d.kpi, X = d.sales, cash = X.money;
    const lead = (r, extra) => `<div class="item click" data-act="crm-lead" data-id="${r.id}"><div class="grow"><div class="t">${esc(r.name)}</div><div class="s">${extra}</div></div></div>`;
    const f = S.filter;
    const cutTbl = (key, name, rows, nm) => {
      const L = ltList(key, rows, { sorts: [["leads", "Lidlar soni", (r) => r.leads, -1], ["trial", "Sinov", (r) => r.trial, -1], ["paid", "To'lov qildi", (r) => r.paid, -1], ["conv", "Konversiya", (r) => r.conv, -1], ["buyers", "Yangi sotuv", (r) => r.buyers, -1], ...(cash ? [["rev", "Tushum", (r) => r.new_revenue, -1]] : []), ["name", "Nomi: A–Z", (r) => nm(r.key), 1]] });
      return rows.length ? tblOrList([[name, "", "name"], ["Lid", "r", "leads"], ["Sinov", "r", "trial"], ["To'lov", "r", "paid"], ["Konversiya", "r", "conv"], ["Yangi sotuv", "r", "buyers"], ...(cash ? [["Tushum", "r", "rev"]] : [])], L.rows,
        (r) => [`<b>${esc(nm(r.key))}</b>`, num(r.leads), num(r.trial), num(r.paid), `<b>${xpc(r.conv)}</b>`, num(r.buyers), ...(cash ? [xm(r.new_revenue)] : [])], L) : `<div class="tiny">${xIn0(d)} lid yo'q</div>`;
    };
    const Lst = ltList("rep-st", d.stale, { sorts: [["days", "Ko'p kutgani", (r) => r.days, -1], ["manager", "Menejer", (r) => r.manager, 1], ["name", "Ism: A–Z", (r) => r.name, 1]] });
    const Ld = ltList("rep-d", d.debtors || [], { sorts: [["days", "Ko'p kechikkani", (r) => r.days, -1], ["sum", "Summa: kattadan", (r) => r.sum, -1], ["name", "Ism: A–Z", (r) => r.name, 1]] });
    const O = d.opts || { managers: [], sources: [], courses: [] }, pick = (k, label, items) => (items.length ? ltSelect(`data-change="crm-rf" data-k="${k}"`, label, items, f[k]) : "");
    const flt = [pick("crmrm", "Menejer", [...O.managers.map((e) => [e.id, e.value]), ["0", "Biriktirilmagan"]]), pick("crmrs", "Manba", O.sources.map((e) => [e.id, e.value])), pick("crmrc", "Kurs", O.courses.map((e) => [e.id, e.value]))].join("");
    const nf = ["crmrm", "crmrs", "crmrc"].filter((x) => f[x]).length;
    const tblOrList = (head, rows, cells, L) => (S.wide ? table(head, rows.map((r) => `<tr>${cells(r).map((c, i) => `<td class="${i ? "r num" : ""}">${c}</td>`).join("")}</tr>`), L)
      : `${L.bar}<div class="list">${rows.map((r) => { const c = cells(r); return `<div class="item"><div class="grow"><div class="t">${c[0]}</div><div class="s">${head.slice(1).map((h, i) => `${esc(Array.isArray(h) ? h[0] : h).toLowerCase()} ${c[i + 1]}`).join(" · ")}</div></div></div>`; }).join("")}</div>`);
    const fun = d.funnel.filter((x) => x.count || x.kind === "open");
    const byPipe = [...new Set(fun.map((x) => x.pipeline))];
    const debt = d.debtors, owe = (debt || []).reduce((n, r) => n + r.sum, 0);  // null — qarzdorlarni ko'rish ruxsati yo'q
    return `<div class="filters">
        ${perSeg("crmrp")}
        ${d.pipelines.length > 1 ? `<div class="seg inline"><button data-act="crm-rpp" data-v="" aria-pressed="${!S.filter.crmrpp}">Hammasi</button>${d.pipelines.map((p) => `<button data-act="crm-rpp" data-v="${p.id}" aria-pressed="${String(p.id) === String(S.filter.crmrpp || "")}">${esc(crmPipe(p.name))}</button>`).join("")}</div>` : ""}
        ${ltMore("rep", nf, flt)}</div>
      ${xBarTop(d)}
      ${xTop("sales", d, [kpi("Lidlar", num(k.leads), `${num(k.open)} ta ochiq lid hozir${k.unsorted ? ` · ${k.unsorted} ta qabul qilinmagan` : ""}`), kpi("Rad etildi", num(k.lost), d.month.monthly ? "shu oyda yopilganlar" : "shu kunlarda yopilganlar"),
        kpi("Qotib qolgan", num(d.stale_total), "3 kundan beri harakatsiz ochiq lid"), debt && kpi("Qarzdorlik", owe ? `<span class="c-bad">${xm(owe)}</span>` : xm(0), `${debt.length} ta qarzdor, hozir`)])}
      ${xSales(d)}
      ${xsec("Hozirgi ish holati", "Voronka va diqqat talab qiladigan ro'yxatlar")}
      <div class="cols"><div class="col"><section class="card"><div class="card-h"><b>Voronka hozir</b><span class="tiny">yopilganlar — tanlangan davrda</span></div>
          ${byPipe.map((pn) => `${byPipe.length > 1 ? `<div class="tiny" style="margin-top:8px"><b>${esc(crmPipe(pn))}</b></div>` : ""}${hbars(fun.filter((x) => x.pipeline === pn), { sub: (r) => (r.sum ? usd(r.sum) : "") })}`).join("")}</section></div>
        <div class="col"><section class="card"><div class="card-h"><b>Rad etish sabablari</b>${pill("grey", String(k.lost))}</div>
          ${d.loss_reasons.length ? hbars(d.loss_reasons, { sub: (r) => (k.lost ? share(r.count, k.lost) + "%" : "") }) : `<div class="tiny">Bu davrda rad etilgan lid yo'q</div>`}</section>
          ${d.teachers.length ? `<section class="card"><div class="card-h"><b>O'qituvchilar yuklamasi</b><span class="tiny">faol o'quvchilar</span></div>${hbars(d.teachers.slice(0, 10))}</section>` : ""}</div></div>
      ${xsec("Manba va kurslar", "«To'lov» — shu davrda kelgan lidlardan to'laganlari, «Yangi sotuv» — shu davrda birinchi marta to'laganlar")}
      <section class="card"><div class="card-h"><b>Manbalar</b></div>${cutTbl("rep-s", "Manba", d.sources, srcName)}</section>
      <section class="card"><div class="card-h"><b>Kurslar</b></div>${cutTbl("rep-c", "Kurs", d.courses, (v) => (v === "—" ? "Kurs ko'rsatilmagan" : v))}</section>
      <div class="cols"><div class="col">
          <section class="card"><div class="card-h"><b>Yaqin sinov darslari</b>${pill("brand", String(d.upcoming_trials.length))}</div>
            ${d.upcoming_trials.length ? `<div class="list">${d.upcoming_trials.slice(0, 15).map((r) => lead(r, esc([crmWhen(r.when), r.course, r.manager].filter(Boolean).join(" · ")))).join("")}</div>` : `<div class="tiny">Keyingi 7 kunda sinov belgilanmagan</div>`}</section>
          <section class="card"><div class="card-h"><b>Kursi tugayotganlar</b><span class="tiny">14 kun ichida — uzaytirishni taklif qiling</span></div>
            ${d.ending.length ? `<div class="list">${d.ending.slice(0, 15).map((r) => lead(r, esc([fmtDate(r.end, false), r.course, r.teacher].filter(Boolean).join(" · ")))).join("")}</div>` : `<div class="tiny">Yo'q</div>`}</section></div>
        <div class="col">
          <section class="card"><div class="card-h"><b>Qotib qolgan lidlar</b>${d.stale_total ? pill("warn", String(d.stale_total)) : ""}</div>
            ${d.stale.length ? `${Lst.bar}<div class="list">${Lst.rows.slice(0, 15).map((r) => lead(r, `${esc(r.status)} · <span class="c-warn">${r.days} kun</span>${r.manager ? " · " + esc(r.manager) : ""}`)).join("")}</div>` : `<div class="tiny">Hammasi harakatda</div>`}</section>
          ${debt ? `<section class="card"><div class="card-h"><b>Qarzdorlar</b>${debt.length ? pill("bad", String(debt.length)) : ""}</div>
            ${debt.length ? `${Ld.bar}<div class="list">${Ld.rows.slice(0, 15).map((r) => `<div class="item click" data-act="st-open" data-id="${r.id}"><div class="grow"><div class="t">${esc(r.name)}</div><div class="s">${esc([r.course, r.manager].filter(Boolean).join(" · "))}${r.stopped ? " · to'xtatilgan" : ""}</div></div><b class="num">${xm(r.sum)}</b>${pill(r.days > 30 ? "bad" : r.days > 7 ? "warn" : "grey", r.days ? `${r.days} kun` : "bugun")}</div>`).join("")}</div>` : `<div class="tiny">Qarzdor yo'q</div>`}</section>` : ""}</div></div>`;
  },
};

// ---------------------------------------------------------------- CRM sozlamalari: voronka, maydonlar, ulanishlar
const FT = { text: "Matn", textarea: "Katta matn", number: "Raqam", select: "Ro'yxat", multiselect: "Bir nechta tanlov", date: "Sana", datetime: "Sana va vaqt", url: "Havola", checkbox: "Belgi (ha/yo'q)", staff: "Xodim" };
const KIND = { unsorted: ["Saralanmagan", "brand"], won: ["Muvaffaqiyatli", "ok"], lost: ["Yo'qotilgan", "grey"] };
SCREENS.crm_settings = {
  load: () => api("crm/settings"),
  view(d) {
    const tab = S.filter.crmset || "pipes", ed = d.can_edit;
    const seg = `<div class="seg" style="max-width:520px">${[["pipes", "Voronka va bosqichlar"], ["fields", "Karta maydonlari"], ["src", "Lid manbalari"]].map(([v, n]) => `<button data-act="crm-set" data-v="${v}" aria-pressed="${tab === v}">${n}</button>`).join("")}</div>`;
    if (tab === "fields") {
      const secs = [...new Set(d.fields.map((f) => f.section))];
      const stName = (id) => d.pipelines.flatMap((p) => p.statuses.map((s) => ({ ...s, p: crmPipe(p.name) }))).find((s) => s.id === id);
      return `${seg}<section class="card"><div class="card-h"><b>Lid kartasidagi maydonlar</b>${ed ? `<button class="btn primary sm" data-act="crm-field" data-id="">${icon("plus", 15)} Maydon qo'shish</button>` : ""}</div>
        <div class="tiny">Bo'limlar kartada shu tartibda chiqadi. «*» — ba'zi bosqichlarga o'tishda majburiy.</div>
        ${secs.map((sec) => `<div class="set-sec"><div class="tiny"><b>${esc(sec)}</b></div><div class="list">${d.fields.filter((f) => f.section === sec).map((f) => `<div class="item${ed ? " click" : ""}" ${ed ? `data-act="crm-field" data-id="${f.id}"` : ""}>
            <div class="grow"><div class="t">${esc(f.name)}${f.required.length ? ` <em class="req">*</em>` : ""}</div>
              <div class="s">${esc(FT[f.type] || f.type)}${f.options.length ? ` · ${f.options.length} ta variant` : ""}${f.type === "staff" && f.role ? ` · ${esc(ROLE_NAMES[f.role] || f.role)}lar` : ""}${f.required.length ? ` · majburiy: ${f.required.map((id) => stName(id)).filter(Boolean).map((s) => esc(`${s.name} (${s.p})`)).join(", ")}` : ""}</div></div>
            ${ed ? icon("chevR", 16) : ""}</div>`).join("")}</div></div>`).join("")}</section>`;
    }
    if (tab === "src") return seg + crmSources(d.integrations);
    return `${seg}
      <section class="card"><div class="card-h"><b>Kim nimani ko'radi</b></div>
        <label class="chk"><input type="checkbox" data-change="crm-own" ${d.own_only ? "checked" : ""} ${ed ? "" : "disabled"}> Sotuv menejeri faqat o'z lidlarini va hali biriktirilmagan murojaatlarni ko'radi</label>
        <div class="tiny">Rahbar, Umida va administrator hamma lidlarni ko'radi.</div></section>
      ${d.pipelines.map((p) => `<section class="card"><div class="card-h"><div class="row" style="gap:8px;flex:1">${ed ? `<input class="input" value="${esc(p.name)}" data-change="crm-pname" data-id="${p.id}" aria-label="Voronka nomi" style="max-width:320px">` : `<b>${esc(p.name)}</b>`}
          ${p.main ? pill("brand", "asosiy") : p.code ? pill("grey", p.code === "students" ? "platformadan o'zi to'ladi" : "faqat rahbariyat va administrator") : ed ? `<button class="btn ghost sm" data-act="crm-pmain" data-id="${p.id}">Asosiy qilish</button>` : ""}
          ${p.lang === "ru" ? pill("grey", "rus tilidagi lidlar") : ""}</div>
          ${ed && !p.main ? `<button class="btn ghost sm" data-act="crm-parch" data-id="${p.id}" title="Voronkani yashirish">${icon("trash", 15)}</button>` : ""}</div>
        <div class="list stages-ed">${p.statuses.map((s, i, arr) => `<div class="item"><input type="color" value="${esc(/^#[0-9a-f]{6}$/i.test(s.color) ? s.color : "#99ccff")}" data-change="crm-scolor" data-id="${s.id}" ${ed ? "" : "disabled"} aria-label="Rang">
            <div class="grow">${ed ? `<input class="input sm" value="${esc(s.name)}" data-change="crm-sname" data-id="${s.id}" aria-label="Bosqich nomi">` : `<b>${esc(s.name)}</b>`}</div>
            ${KIND[s.kind] ? pill(KIND[s.kind][1], KIND[s.kind][0]) : ""}<span class="tiny num" title="Lidlar soni">${s.leads}</span>
            ${ed && s.kind === "open" ? `<div class="btns nowrap"><button class="btn ghost sm" data-act="crm-smove" data-id="${s.id}" data-pid="${p.id}" data-v="-1" ${arr[i - 1]?.kind !== "open" ? "disabled" : ""} aria-label="Yuqoriga">↑</button>
              <button class="btn ghost sm" data-act="crm-smove" data-id="${s.id}" data-pid="${p.id}" data-v="1" ${arr[i + 1]?.kind !== "open" ? "disabled" : ""} aria-label="Pastga">↓</button>
              <button class="btn ghost sm" data-act="crm-sdel" data-id="${s.id}" aria-label="O'chirish">${icon("trash", 14)}</button></div>` : ""}</div>`).join("")}</div>
        ${ed ? `<div class="btns"><button class="btn soft sm" data-act="crm-sadd" data-pid="${p.id}">${icon("plus", 15)} Bosqich qo'shish</button></div>` : ""}</section>`).join("")}
      ${ed ? `<button class="btn soft" data-act="crm-padd">${icon("plus", 16)} Yangi voronka</button>` : ""}`;
  },
};
function crmSources(x) {
  const n = (k, label = "") => (x.counts[k] ? `<span class="tiny">${label ? label + ": " : ""}${x.counts[k]} ta lid</span>` : "");
  const ok = (b, on = "ulangan", off = "ulanmagan") => pill(b ? "ok" : "grey", b ? on : off);
  const noUrl = !x.https ? `<div class="banner warn"><span>${icon("alert", 18)}</span><div class="grow tiny" style="color:var(--ink)">Tashqi manzil (https) yo'q — serverdagi <code>.env</code> ga <code>PUBLIC_BASE_URL</code> yozilgach, quyidagi webhook manzillari chiqadi.</div></div>` : "";
  const biz = x.tg_business;
  return `${noUrl}
    <section class="card"><div class="card-h"><b>${icon("send", 16)} Telegram bot va reklama havolalari</b>${ok(true, "ishlayapti")}</div>
      <div class="tiny">@${esc(x.bot || "bot")} ga /start bosib raqam bergan, reklama havolasidan (/go) kelib anketani to'ldirgan har bir odam voronkaga o'zi tushadi: manba, kurs, kampaniya va javoblari bilan. Platformada sinov belgilansa / o'tsa / to'lasa — lid ham shu bosqichga suriladi.</div>
      <div class="src-f">${n("bot")}<span class="grow"></span><button class="btn soft sm" data-act="tab" data-tab="feeds">Reklama havolalari</button></div></section>
    <section class="card"><div class="card-h"><b>${icon("table", 16)} Instagram / Facebook lid formalari (Google jadval)</b>${ok(x.feeds.length, `${x.feeds.length} ta jadval`)}</div>
      <div class="tiny">Targetolog bergan jadvaldagi har bir yangi anketa — lid (Instagram bosqichiga). Takroriy raqam yangi lid ochmaydi, mavjudiga izoh yoziladi.</div>
      ${x.feeds.map((f) => `<div class="tiny">${f.ok ? "✅" : "⚠️"} ${esc(f.title)} · ${esc(f.source)}${f.error ? ` · <span class="c-bad">${esc(f.error)}</span>` : ""}</div>`).join("")}
      <div class="src-f">${n("sheet")}<span class="grow"></span><button class="btn soft sm" data-act="tab" data-tab="feeds">Jadvallar</button></div></section>
    <section class="card"><div class="card-h"><b>${icon("send", 16)} Telegram biznes akkaunt chatlari</b>${ok(biz.connected, (biz.accounts || []).filter((a) => a.enabled).length > 1 ? `${biz.accounts.filter((a) => a.enabled).length} ta akkaunt ulangan` : biz.name ? `ulangan · ${biz.name}` : "ulangan")}</div>
      <div class="tiny">Whatcrm o'rniga: akademiya Telegram akkauntiga yozgan har bir odam «Saralanmagan»ga tushadi, yozishma lid kartasida ko'rinadi, javobni panelning o'zidan yozasiz (mijozga akkaunt nomidan boradi).</div>
      ${(biz.accounts || []).map((a) => `<div class="tiny">${a.enabled ? "✅" : "⛔"} ${esc(a.name || "")}${a.username ? ` (@${esc(a.username)})` : ""}${!a.enabled ? " — botdan uzilgan" : a.can_reply === false ? ` — <span class="c-bad">javob ruxsati yo'q</span>` : ""}</div>`).join("")}
      ${biz.connected ? (biz.can_reply === false ? `<div class="banner warn"><span>${icon("alert", 16)}</span><div class="grow tiny" style="color:var(--ink)">Botga «xabarlarga javob berish» ruxsati berilmagan — o'sha akkauntdagi chatlarga paneldan javob ketmaydi. Telegram → Biznes → Chat-botlar → @${esc(x.bot)} → ruxsatlarni yoqing.</div></div>` : "")
        + `<div class="tiny" style="margin-top:6px">Yana akkaunt ulash mumkin: o'sha akkauntda Telegram → Sozlamalar → <b>Telegram Business → Chat-botlar</b> → @${esc(x.bot)}. Javob har doim mijoz yozgan akkaunt nomidan ketadi.</div>`
        : `${biz.secretary == null ? "" : `<div class="tiny" style="margin-top:6px">${biz.secretary ? "✅" : "❌"} Telegram'ga ko'ra @${esc(x.bot || "bot")} da <b>Secretary Mode ${biz.secretary ? "yoqilgan" : "o'chiq"}</b>${biz.secretary ? " — bot tayyor, endi akkauntda ulang (3–4-qadam)." : " — 1-qadamni bajaring."}</div>`}<ol class="crm-steps"><li><b>@BotFather</b> → /mybots → @${esc(x.bot || "bot")} → Bot Settings → <b>Secretary Mode</b> (eski nomi «Business Mode») → yoqing (bir marta).</li><li>Akademiya akkauntida <b>Telegram Premium</b> bo'lsin.</li><li>Telegram → Sozlamalar → <b>Telegram Business</b> → <b>Chat-botlar</b>.</li><li>Bot manzili: <b>@${esc(x.bot || "bot")}</b> → «Hamma shaxsiy chatlar» va «Xabarlarga javob berish» ruxsatini yoqing.</li><li>Tamom — keyingi xabardan boshlab hammasi shu yerga tushadi.</li></ol>`}
      <details class="lc-sec" ${biz.connected ? "open" : ""}><summary>Qaysi chatlar lid bo'ladi</summary>
        <div class="tiny">Lid <b>bo'lmaydi</b>: xodim va o'qituvchilar, o'qiyotgan o'quvchilar (platformadagi Telegram'i bo'yicha), ulangan akkauntlarning o'zi
          va chat kartasida «Shaxsiy chat» deb belgilanganlar. Tanish yoki hamkasb yozsa — lid kartasida <b>«Shaxsiy chat»</b> ni bosing, keyingi xabarlari kelmaydi.</div>
        <div class="tiny" style="margin-top:6px">Eski shaxsiy yozishmalar kelmasligi uchun Telegram'da: Sozlamalar → Telegram Business → Chat-botlar → «Chatlarga kirish»:
          <b>All 1-to-1 Chats Except…</b> (hamma shaxsiy chatlar, quyidagilardan tashqari) → <b>Existing Chats</b> (mavjud chatlar) ni belgilang. Mijozlarni telefon kontaktiga saqlamasangiz — <b>Contacts</b> ni ham belgilash mumkin.</div>
        <div class="field" style="margin-top:8px"><label for="tg-kw">Reklama so'zlari (ixtiyoriy) — yangi suhbat faqat shular bilan boshlansa lid bo'ladi</label>
          <textarea class="input" id="tg-kw" rows="2" placeholder="Masalan, Instagram reklamasidagi tayyor matn: Assalomu alaykum, kurs haqida ma'lumot olmoqchiman">${esc((biz.keywords || []).join("\n"))}</textarea>
          <div class="between"><span class="tiny">Har qatorga bittasi. Bo'sh bo'lsa — yuqoridagilardan boshqa har bir yangi suhbat «Yangi murojaat» bo'ladi.</span>
          <button class="btn soft sm" data-act="crm-tgkw">${icon("check", 14)} Saqlash</button></div></div></details>
      <div class="src-f">${n("tg")}${x.last_msg.tg ? `<span class="tiny">oxirgi xabar ${crmAgo(x.last_msg.tg)}</span>` : ""}<span class="grow"></span><button class="btn soft sm" data-act="tab" data-tab="crm_chats">Chatlar</button></div></section>
    ${crmInstagram(x, n)}
    <section class="card"><div class="card-h"><b>${icon("msg", 16)} Facebook Messenger va Meta lid formalari</b>${ok(x.meta_secret && x.meta_token)}</div>
      <div class="tiny">Ixtiyoriy. Facebook sahifasiga yozganlar va Facebook/Instagram ichidagi lid formalari (kampaniya, reklama va javoblar bilan) «Saralanmagan»ga tushadi. Formalar Google jadvaldan kelayotgan bo'lsa, bu shart emas.</div>
      ${x.meta_conn && x.meta_token ? `<div class="tiny" style="margin-top:6px">${x.meta_conn.ok ? "✅" : "⚠️"} Meta'ga ulangan: sahifa «${esc(x.meta_conn.page || "")}»${x.meta_conn.instagram ? `, Instagram @${esc(x.meta_conn.instagram)}` : ""} · ${crmAgo(x.meta_conn.at)}</div>` : ""}
      <ol class="crm-steps"><li>developers.facebook.com → ilova → <b>Messenger</b> mahsulotini qo'shing.</li>
        <li>Serverdagi <code>.env</code>: <code>META_APP_SECRET</code> ${x.meta_secret ? "✅" : "—"} va <code>META_PAGE_TOKEN</code> ${x.meta_token ? "✅" : "—"} (sahifa tokeni) → <code>bash deploy/update.sh</code>.</li>
        <li>Pastdagi <b>«Avtomatik ulash»</b> — webhook va sahifa obunasini o'zi sozlaydi (Meta sahifalarida qo'lda qilish shart emas).</li>
        <li>Begona odamlarning xabarlari kelishi uchun Meta ilovani tekshiruvdan o'tkazish (App Review) kerak.</li></ol>
      ${x.meta_url && crmAdmin() ? `<details class="tiny"><summary>Qo'lda ulash uchun: Callback URL va Verify token</summary>${copyRow(x.meta_url)}${copyRow(x.meta_verify)}</details>` : ""}
      <div class="src-f">${n("fb")}${crmAdmin() ? `<span class="grow"></span><button class="btn ghost sm" data-act="crm-rot" data-v="rotate_meta">Tokenni yangilash</button>${x.meta_secret && x.meta_token ? `<button class="btn primary sm" data-act="crm-meta">Avtomatik ulash</button>` : ""}` : ""}</div></section>
    <section class="card"><div class="card-h"><b>${icon("link", 16)} Sayt formasi, Tilda, Make / Zapier</b>${ok(x.form_url && x.counts.form, "keldi", "tayyor")}</div>
      <div class="tiny">Formadagi ism, telefon, email, kurs, izoh va utm_* belgilar o'zi taniladi (JSON yoki oddiy forma). Tilda → Sayt sozlamalari → Formalar → Webhook.</div>
      ${x.form_url ? copyRow(x.form_url) : ""}
      <div class="tiny">Misol: <code>{"name": "Ali", "phone": "+1 917 555 0101", "course": "General English", "utm_source": "instagram"}</code></div>
      <div class="src-f">${n("form")}${crmAdmin() ? `<span class="grow"></span><button class="btn ghost sm" data-act="crm-rot" data-v="rotate_form" title="Eski manzil ishlamay qoladi">Manzilni yangilash</button>` : ""}</div></section>
    <section class="card"><div class="card-h"><b>${icon("phone", 16)} Qo'ng'iroqlar (IP telefoniya)</b>${ok(x.telephony?.length, (x.telephony || []).join(", "))}</div>
      <div class="tiny">Har bir qo'ng'iroq lid tarixiga yoziladi (davomiyligi, kim gaplashgani, yozuvi). Bazada yo'q raqamdan qo'ng'iroq kelsa yoki siz notanish raqamga qilib gaplashsangiz — yangi lid «Saralanmagan»ga tushadi, qabul qilingach voronkadagi «IP telefoniya» ustuniga o'tadi.</div>
      <div class="src-f">${n("call")}</div></section>`;
}
// Instagram Direct: bitta token bilan (services/instagram.py). Token yozilmagan bo'lsa — qadamlar, yozilgan bo'lsa — holat.
function crmInstagram(x, n) {
  const g = x.instagram || {}, adm = crmAdmin();
  const viaPage = !g.on && x.meta_secret && x.meta_token;  // eski yo'l: Facebook sahifasi orqali
  const state = !g.on ? pill(viaPage ? "ok" : "grey", viaPage ? "sahifa orqali" : "ulanmagan")
    : g.error ? pill("bad", "uzilgan") : g.ok ? pill("ok", `@${g.username}`) : pill("warn", "ulanmoqda…");
  const row = (good, text) => `<div class="tiny ig-row">${good === true ? "✅" : good === false ? "❌" : "⚠️"} <span>${text}</span></div>`;
  const hook = x.meta_url && adm ? `<details class="lc-sec"${g.on && !g.live ? " open" : ""}><summary>Xabarlar darhol kelishi uchun (webhook)</summary>
      <div class="tiny">Meta ilovasida: Instagram → API setup with Instagram login → <b>Configure webhooks</b> → shu ikki qatorni qo'ying → <b>Verify and save</b> → <b>messages</b> ni yoqing.</div>
      <div class="tiny" style="margin-top:8px">Callback URL</div>${copyRow(x.meta_url)}<div class="tiny" style="margin-top:8px">Verify token</div>${copyRow(x.meta_verify)}
      <div class="tiny" style="margin-top:8px">Ilovani <b>Live</b> qilishda so'raladigan havola (Privacy policy; ma'lumotni o'chirish uchun oxiriga <code>#delete</code> qo'shing)</div>${copyRow(`${x.base}/privacy`)}</details>` : "";
  const body = g.on ? `
      ${g.error ? `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow tiny" style="color:var(--ink)"><b>${esc(g.error)}</b>${g.raw ? `<br>Meta javobi: ${esc(g.raw)}` : ""}<br>Shu vaqtda yozganlar yo'qolmaydi: ulanish tiklansa, server ularni o'zi o'qib oladi.</div></div>`
        : g.ok ? row(true, `Akkaunt <b>@${esc(g.username)}</b> · oxirgi tekshiruv ${crmAgo(g.polled || g.checked)}`) : row(null, "Server ulanmoqda — bir daqiqadan keyin sahifani yangilang.")}
      ${g.ok ? row(!g.refresh_error || null, `Token ${esc(fmtDate(g.expires, false))} gacha${g.refresh_error ? ` — uzaymadi: ${esc(g.refresh_error)}` : ", server uni o'zi uzaytirib turadi"}`) : ""}
      ${g.ok ? (g.hook_bad ? row(false, "Meta xabar yubordi, lekin imzosi mos kelmadi: <code>INSTAGRAM_APP_SECRET</code> noto'g'ri. Xabarlar hozir ~1 daqiqa kechikib keladi.")
        : g.live ? row(true, `Xabarlar darhol keladi (webhook ${crmAgo(g.hook)})`)
        : row(null, g.hook_test ? "Webhook sinovi keldi. Birinchi haqiqiy xabardan keyin darhol kelish yoqiladi, hozircha ~1 daqiqa kechikadi." : "Xabarlar ~1 daqiqa kechikib keladi. Darhol kelishi uchun pastdagi webhookni sozlang.")) : ""}
      ${g.ok && !g.secret ? row(null, "<code>INSTAGRAM_APP_SECRET</code> yozilmagan — webhook ishlamaydi.") : ""}
      ${g.denied ? row(null, `Ba'zi suhbatlarni Meta ko'rsatmadi (${esc(g.denied)}). Bunda ilovani App Review'dan o'tkazish kerak.`) : ""}`
    : `<ol class="crm-steps"><li>Telefonda akademiya Instagram'i: <b>Professional akkaunt</b> bo'lsin va sozlamalarda <b>«Разрешить доступ к сообщениям»</b> yoqilsin (Сообщения → Подключенные инструменты).</li>
        <li>developers.facebook.com → ilova → <b>Instagram → API setup with Instagram login</b> → <b>Add account</b> → <b>Generate token</b>.</li>
        <li>Serverdagi <code>.env</code> ga: <code>INSTAGRAM_TOKEN=</code> va shu sahifadagi <code>INSTAGRAM_APP_SECRET=</code>${g.secret ? " ✅" : ""}</li>
        <li><code>bash deploy/update.sh</code> — qolganini server o'zi qiladi, shu kartada akkaunt nomi chiqadi.</li></ol>`;
  return `<section class="card"><div class="card-h"><b>${icon("image", 16)} Instagram Direct</b>${state}</div>
      <div class="tiny">Akademiya Instagram'iga yozgan har bir odam «Saralanmagan»ga tushadi, yozishma lid kartasida, javob paneldan Instagram'ga ketadi. Facebook sahifasi kerak emas.</div>
      ${body}${hook}
      <div class="src-f">${n("ig")}${x.last_msg.ig ? `<span class="tiny">oxirgi xabar ${crmAgo(x.last_msg.ig)}</span>` : ""}<span class="grow"></span>
        ${adm && g.on ? `<button class="btn primary sm" data-act="crm-ig">Tekshirish</button>` : ""}<button class="btn soft sm" data-act="tab" data-tab="crm_chats">Chatlar</button></div></section>`;
}
function crmFieldSheet(f) {
  const d = S.data.crm_settings;
  const isNew = !f, type = f?.type || "text";
  const opts = (f?.options || []).map((o) => `<div class="row opt"><input class="input sm" data-oid="${o.id}" value="${esc(o.value)}" aria-label="Variant"><button class="btn ghost sm" data-act="crm-optdel" aria-label="O'chirish">${icon("x", 14)}</button></div>`).join("");
  const secs = [...new Set(d.fields.map((x) => x.section))];
  openSheet(`<h3>${isNew ? "Yangi maydon" : esc(f.name)}</h3>
    <div class="field"><label for="fd-name">Nomi</label><input class="input" id="fd-name" value="${esc(f?.name || "")}" placeholder="Masalan: Shtat"></div>
    <div class="grid2"><div class="field"><label for="fd-type">Turi</label><select class="input" id="fd-type" ${isNew ? "" : "disabled"} data-change="crm-ftype">${Object.entries(FT).map(([k, v]) => `<option value="${k}" ${k === type ? "selected" : ""}>${v}</option>`).join("")}</select></div>
      <div class="field"><label for="fd-sec">Bo'lim</label><input class="input" id="fd-sec" list="fd-secs" value="${esc(f?.section || secs[0] || "Asosiy")}"><datalist id="fd-secs">${secs.map((s) => `<option value="${esc(s)}">`).join("")}</datalist></div></div>
    <div class="field" id="fd-opts" ${["select", "multiselect"].includes(type) ? "" : "hidden"}><label>Variantlar</label><div id="fd-ol">${opts}</div><button class="btn soft sm" data-act="crm-optadd">${icon("plus", 14)} Variant</button></div>
    <div class="field" id="fd-role" ${type === "staff" ? "" : "hidden"}><label for="fd-r">Kimlar ro'yxati</label><select class="input" id="fd-r"><option value="teacher" ${f?.role === "teacher" ? "selected" : ""}>O'qituvchilar</option><option value="sales" ${f?.role === "sales" ? "selected" : ""}>Sotuv menejerlari</option><option value="" ${f && !f.role ? "selected" : ""}>Hamma xodimlar</option></select></div>
    <div class="field"><label>Majburiy — shu bosqichlarga o'tishda</label><div class="ms">${d.pipelines.map((p) => p.statuses.filter((s) => s.kind !== "unsorted").map((s) => `<label class="chk"><input type="checkbox" value="${s.id}" data-req="1" ${(f?.required || []).includes(s.id) ? "checked" : ""}> ${esc(s.name)} <span class="tiny">${esc(crmPipe(p.name))}</span></label>`).join("")).join("")}</div></div>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>
    ${!isNew ? `<button class="btn ghost block" data-act="crm-fdel" data-id="${f.id}">${icon("trash", 16)} Maydonni o'chirish</button>` : ""}`);
  S.sheetSubmit = async () => {
    const body = { id: f?.id, name: $("#fd-name").value.trim(), section: $("#fd-sec").value.trim(), type: $("#fd-type").value, role: $("#fd-r").value,
      required: [...document.querySelectorAll("[data-req]:checked")].map((i) => +i.value) };
    if (!body.name) return toast("⚠️ Nomini yozing");
    if (["select", "multiselect"].includes(body.type)) body.options = [...document.querySelectorAll("#fd-ol input")].map((i) => ({ id: i.dataset.oid || null, value: i.value.trim() })).filter((o) => o.value);
    if (await run(() => api("crm/settings/field", { method: "POST", body }), "✅ Saqlandi")) { closeSheet(); load("crm_settings", true); }
  };
}

// ---------------------------------------------------------------- yangi lid
function crmNewSheet() {
  const b = S.data.crm && !(S.data.crm instanceof Error) ? S.data.crm : null;
  if (!b) return toast("Voronka hali yuklanmadi");
  const pid = b.pipeline_id, p = b.pipelines.find((x) => x.id === pid), cand = b.code === "teachers";
  if (b.code === "students") return toast("O'quvchi kartalari platformadan o'zi ochiladi");
  const uns = !cand && (p?.statuses || []).find((s) => s.kind === "unsorted");
  const steps = [...(uns ? [uns] : []), ...(p?.statuses || []).filter((s) => s.kind === "open")];
  const opt = (items) => `<option value="">—</option>${items.map((e) => `<option value="${e.id}">${esc(e.value)}</option>`).join("")}`;
  openSheet(`<h3>${cand ? "Yangi nomzod" : "Yangi lid"} · ${esc(crmPipe(p?.name))}</h3>
    <div class="grid2"><div class="field"><label for="nl-name">Ism</label><input class="input" id="nl-name" placeholder="Ism Familiya"></div>
      <div class="field"><label for="nl-phone">Telefon</label><input class="input" id="nl-phone" inputmode="tel" placeholder="+1 … yoki +998 …"></div></div>
    <div class="grid2"><div class="field"><label for="nl-tg">Telegram</label><input class="input" id="nl-tg" placeholder="@username"></div>
      <div class="field"><label for="nl-st">Bosqich</label><select class="input" id="nl-st">${steps.map((s) => `<option value="${s.id}" ${!uns && s.code === "new" ? "selected" : ""}>${esc(s.name)}</option>`).join("")}</select></div></div>
    ${cand ? "" : `<div class="grid2"><div class="field"><label for="nl-src">Manba</label><select class="input" id="nl-src">${opt(b.sources || [])}</select></div>
      <div class="field"><label for="nl-course">Kurs</label><select class="input" id="nl-course">${opt(b.courses || [])}</select></div></div>`}
    <div class="tiny">${cand ? "Nomzod sizga biriktiriladi. Yo'nalishlari, darajasi va suhbat vaqtini kartada to'ldirasiz." : "Lid avval «Saralanmagan» ustuniga tushadi va sizga biriktiriladi. Shu raqamning ochiq lidi bo'lsa — ogohlantiramiz."}</div>
    <button class="btn primary block" data-act="sheet-submit">${icon("plus", 18)} Yaratish</button>`);
  S.sheetSubmit = async (force) => {
    const name = $("#nl-name").value.trim(), phone = $("#nl-phone").value.trim();
    if (!name && !phone) return toast("⚠️ Ism yoki telefon kiriting");
    const cf = {};
    if ($("#nl-src")?.value && b.fids.source) cf[b.fids.source] = $("#nl-src").value;
    if ($("#nl-course")?.value && b.fids.course) cf[b.fids.course] = $("#nl-course").value;
    const r = await run(() => api("crm/leads", { method: "POST", body: { name: name || phone, phone, telegram: $("#nl-tg").value.trim(), pipeline_id: pid, status_id: +$("#nl-st").value === uns?.id ? null : +$("#nl-st").value, cf, force: force === true } }));
    if (!r) return;
    if (r.ok === false && r.duplicate) {
      if (confirm(`Bu odamning ochiq lidi bor: «${r.duplicate.name}» (${r.duplicate.status}).\nOK — o'sha lidni ochish, Bekor — baribir yangisini yaratish.`)) return crmLeadSheet(r.duplicate.id);
      return S.sheetSubmit(true);
    }
    toast(cand ? "✅ Nomzod qo'shildi" : "✅ Lid yaratildi", "ok");
    load("crm", true);
    crmLeadSheet(r.id);
  };
}

// ---------------------------------------------------------------- amallar
let crmTimer = null;
document.addEventListener("input", (e) => {
  const k = e.target.dataset?.input;
  if (k !== "crm-search" && k !== "crm-csearch") return;
  const tab = k === "crm-search" ? "crm" : "crm_contacts", fk = k === "crm-search" ? "crmq" : "crmcq", sel = "#" + e.target.id;
  S.filter[fk] = e.target.value.trim();
  clearTimeout(crmTimer);
  crmTimer = setTimeout(async () => {
    const pos = e.target.selectionStart;
    await load(tab, true);
    const q = $(sel);
    if (q) { q.focus(); try { q.setSelectionRange(pos, pos); } catch (_) { /* search */ } }
  }, 350);
});
const crmSet = async (url, body, msg) => { if (await run(() => api(url, { method: "POST", body }), msg)) load("crm_settings", true); };
Object.assign(A, {
  "crm-lead": (el) => crmLeadSheet(+el.dataset.id, el.dataset.chat === "1"),
  "crm-contact": (el) => crmContactSheet(+el.dataset.id),
  "crm-new": () => crmNewSheet(),
  "crm-pipe": (el) => { S.filter.crmp = el.dataset.v; S.filter.crmst = ""; load("crm"); },
  "crm-mine": () => { S.filter.crmmine = S.filter.crmmine === "1" ? "" : "1"; load("crm", true); },
  "crm-f": (el) => { S.filter[el.dataset.k] = el.value; load("crm", true); },
  "crm-clear": () => { S.filter.crmq = S.filter.crmmine = ""; CRM_FKEYS.forEach((k) => { S.filter[k] = ""; }); load("crm", true); },
  "crm-sort": (el) => { S.ltSort.crm = [el.value, 1]; LS.set("ltSort", S.ltSort); load("crm", true); },
  "crm-cf": (el) => { S.filter[el.dataset.k] = el.value; load("crm_contacts", true); },
  "crm-rf": (el) => { S.filter[el.dataset.k] = el.value; load("crm_report", true); },
  "crm-tm": (el) => { S.filter.crmtm = el.dataset.v; load("tasks", true); },
  "crm-td": () => { S.filter.crmtd = S.filter.crmtd === "1" ? "" : "1"; load("tasks", true); },
  "crm-by-user": async (el) => {  // platforma o'quvchisi (lid) → Voronkadagi kartasi
    const r = await run(() => api(`crm/leads/by-user/${el.dataset.id}`));
    if (r?.id) crmLeadSheet(r.id); else if (r) studentSheet(+el.dataset.id);
  },
  "tasks-late": () => { S.filter.task = "late"; go("tasks"); },
  "crm-cu": (el) => { S.filter.crmcu = el.dataset.v; load("crm_chats", true); },
  "crm-rpp": (el) => { S.filter.crmrpp = el.dataset.v; load("crm_report", true); },
  "crm-nf": (el) => { S.filter.crmnf = el.dataset.v; if (S.crmLead) crmLeadSheet(S.crmLead.id); },
  "crm-due": (el) => { const i = $("#tk-due"); if (i) i.value = el.dataset.v; },
  "crm-accept": async (el) => {
    const fromCard = el.dataset.from === "card", st = fromCard ? +($("#acc-st")?.value || 0) : null;
    if (await run(() => api(`crm/leads/${el.dataset.id}/accept`, { method: "POST", body: { status_id: st || null } }), "✅ Qabul qilindi — lid sizga biriktirildi")) {
      if (S.tab === "crm") load("crm", true);
      if (fromCard || !S.wide) crmLeadSheet(+el.dataset.id);
    }
  },
  "crm-decline": async (el) => {
    const personal = el.dataset.personal === "1";
    if (!confirm(personal ? "Bu shaxsiy chatmi (tanish, hamkasb)? Yozishma CRM'dan olib tashlanadi va bu odamning keyingi xabarlari lid bo'lmaydi."
      : "Murojaat keraksiz deb rad etilsinmi? (Rad etildi bosqichiga o'tadi)")) return;
    if (await run(() => api(`crm/leads/${el.dataset.id}/decline`, { method: "POST", body: { personal } }), personal ? "Shaxsiy chat — olib tashlandi" : "Rad etildi")) {
      if (el.dataset.from === "card") closeSheet();
      load(S.tab, true);
    }
  },
  "crm-stage": async (el) => {
    const d = S.crmLead;
    if (!d) return;
    if (await crmMove(d.id, +el.dataset.pid, +el.dataset.st)) crmLeadSheet(d.id);
  },
  "crm-pipemove": async (el) => {
    const d = S.crmLead, [pid, st] = (el.value || "").split(":").map(Number);
    if (!d || !st) return;
    if (await crmMove(d.id, pid, st)) crmLeadSheet(d.id);
    else el.value = "";
  },
  "crm-save": async () => {
    const d = S.crmLead;
    if (!d) return;
    const body = { cf: crmRead($("#lc-fields")) };
    const nm = $("#lc-name").value.trim();
    if (nm && nm !== d.name) body.name = nm;
    const pr = $("#lc-price").value.trim();
    if (pr !== String(d.price || "")) body.price = pr || "0";
    const rs = +$("#lc-resp").value;
    if (rs && rs !== d.responsible_user_id) body.responsible_user_id = rs;
    if (!Object.keys(body.cf).length && Object.keys(body).length === 1) return toast("O'zgarish yo'q");
    const r = await run(() => api(`crm/leads/${d.id}`, { method: "POST", body }));
    if (!r) return;
    if (r.ok === false) return toast(r.error || "Bo'lmadi", "bad");
    toast(r.changed === false ? "O'zgarish yo'q" : "✅ Saqlandi");
    crmLeadSheet(d.id);
    if (S.tab === "crm") load("crm", true);
  },
  "crm-note": async () => {
    const d = S.crmLead, text = $("#nt-text")?.value.trim();
    if (!d || !text) return toast("Izoh bo'sh");
    if (await run(() => api(`crm/leads/${d.id}/note`, { method: "POST", body: { text } }), "✅ Izoh qo'shildi")) crmLeadSheet(d.id);
  },
  "crm-send": async (el) => {
    const d = S.crmLead, text = $("#ch-text")?.value.trim();
    if (!d || !text) return toast("Xabar bo'sh");
    el.disabled = true;
    const r = await run(() => api(`crm/leads/${d.id}/send`, { method: "POST", body: { text } }));
    el.disabled = false;
    if (!r) return;
    if (r.ok === false) toast(r.error || "Yuborilmadi", "bad");
    crmLeadSheet(d.id, true);
  },
  "crm-platform": async () => {
    const d = S.crmLead;
    if (d && await run(() => api(`crm/leads/${d.id}/platform`, { method: "POST" }), "✅ Platformaga qo'shildi — endi sinov darsi va o'qituvchi belgilash mumkin")) crmLeadSheet(d.id);
  },
  "crm-del": async () => {
    const d = S.crmLead;
    if (!d || !confirm(`«${d.name}» lidi o'chirilsinmi?`)) return;
    if (await run(() => api(`crm/leads/${d.id}/delete`, { method: "POST" }), "O'chirildi")) { closeSheet(); load(S.tab, true); }
  },
  "crm-task-add": async () => {
    const d = S.crmLead, text = $("#tk-text")?.value.trim();
    if (!d) return;
    if (!text) return toast("⚠️ Vazifa matnini yozing");
    const body = { text, due: $("#tk-due").value, type: $("#tk-type").value, responsible_user_id: +$("#tk-resp").value || null };
    if (await run(() => api(`crm/leads/${d.id}/task`, { method: "POST", body }), "✅ Vazifa qo'yildi")) { crmLeadSheet(d.id); if (S.tab === "crm") load("crm", true); }
  },
  "crm-task-done": (el) => {
    const id = +el.dataset.id, lead = S.crmLead, fromList = el.dataset.from === "list";
    textSheet({ title: "Vazifa bajarildi", sub: "Natijani qisqa yozing — lid tarixida qoladi", placeholder: "Masalan: gaplashdik, ertaga sinovga keladi", button: "Bajarildi",
      onSubmit: async () => {
        const r = await run(() => api(`crm/tasks/${id}/done`, { method: "POST", body: { result: $("#sheet-text").value.trim() } }), "✅ Bajarildi");
        if (!r) return;
        closeSheet();
        if (!fromList && lead) crmLeadSheet(lead.id);
        load(S.tab, true);
      } });
  },
  // sozlamalar
  "crm-set": (el) => { S.filter.crmset = el.dataset.v; render(); },
  "crm-tgkw": () => crmSet("crm/settings/option", { key: "tg_keywords", value: $("#tg-kw").value }, "✅ Saqlandi"),
  "crm-own": (el) => crmSet("crm/settings/option", { key: "own_only", on: el.checked }, "✅ Saqlandi"),
  "crm-meta": async (el) => {
    el.disabled = true; el.textContent = "Ulanmoqda…";
    const r = await run(() => api("crm/settings/meta_connect", { method: "POST", body: {} }));
    el.disabled = false; el.textContent = "Avtomatik ulash";
    if (!r) return;
    openSheet(`<h3>${r.ok ? "✅ Meta ulandi" : "⚠️ Meta qisman ulandi"}</h3>
      <div class="tiny">Ilova «${esc(r.app || "")}» · sahifa «${esc(r.page || "")}»${r.instagram ? ` · Instagram @${esc(r.instagram)}` : ""}</div>
      ${r.steps.map((x) => `<div class="tiny" style="margin-top:6px">${x.ok ? "✅" : "❌"} ${esc(x.title)}${x.ok ? "" : `<br><span class="c-bad">${esc(x.error || "Meta javob bermadi")}</span>`}</div>`).join("")}
      <div class="tiny" style="margin-top:10px">${r.ok ? "Sinov: ilova admini akademiya sahifasiga Messenger'dan yozsin — xabar CRM → Chatlar'da chiqadi. Begona odamlarniki App Review'dan keyin keladi." : "❌ qatordagi xatoni o'qing: odatda ilovaga Instagram/Messenger mahsuloti qo'shilmagan yoki token olishda sahifa/Instagram belgilanmagan."}</div>
      <div class="row" style="margin-top:12px"><button class="btn soft" data-act="close-sheet">Yopish</button></div>`);
    load("crm_settings", true);
  },
  "crm-ig": async (el) => {
    el.disabled = true; el.textContent = "Tekshirilmoqda…";
    const r = await run(() => api("crm/settings/instagram", { method: "POST", body: {} }));
    el.disabled = false; el.textContent = "Tekshirish";
    if (!r) return;
    openSheet(`<h3>${r.ok ? `Instagram ulandi: @${esc(r.username)}` : "Instagram to'liq ulanmadi"}</h3>
      ${r.steps.map((x) => `<div class="tiny ig-row">${x.ok ? "✅" : "❌"} <span>${esc(x.title)}${x.ok ? "" : `<br><span class="c-bad">${esc(x.error)}</span>${x.raw ? `<br>Meta javobi: ${esc(x.raw)}` : ""}`}</span></div>`).join("")}
      <div class="tiny" style="margin-top:12px">${r.ok ? "Sinov: boshqa Instagram akkauntdan akademiyaga yozing. Xabar bir daqiqa ichida CRM → Chatlar'da chiqadi." : "❌ qatordagi sababni tuzating va qayta tekshiring."}</div>
      <div class="row" style="margin-top:12px"><button class="btn soft" data-act="close-sheet">Yopish</button></div>`);
    load("crm_settings", true);
  },
  "crm-rot": (el) => { if (confirm("Eski manzil/token ishlamay qoladi. Davom etilsinmi?")) crmSet("crm/settings/option", { key: el.dataset.v }, "✅ Yangilandi"); },
  "crm-pname": (el) => el.value.trim() && crmSet("crm/settings/pipeline", { id: +el.dataset.id, name: el.value.trim() }, "✅ Saqlandi"),
  "crm-pmain": (el) => crmSet("crm/settings/pipeline", { id: +el.dataset.id, main: true }, "✅ Asosiy voronka"),
  "crm-parch": (el) => { if (confirm("Voronka yashirilsinmi? Lidlari bazada qoladi.")) crmSet("crm/settings/pipeline", { id: +el.dataset.id, archive: true }, "Yashirildi"); },
  "crm-padd": () => textSheet({ title: "Yangi voronka", placeholder: "Masalan: Korporativ mijozlar", button: "Yaratish", input: "input",
    onSubmit: async () => { const name = $("#sheet-text").value.trim(); if (!name) return; if (await run(() => api("crm/settings/pipeline", { method: "POST", body: { name } }), "✅ Yaratildi")) { closeSheet(); load("crm_settings", true); } } }),
  "crm-sname": (el) => el.value.trim() && crmSet("crm/settings/stage", { id: +el.dataset.id, name: el.value.trim() }, "✅ Saqlandi"),
  "crm-scolor": (el) => crmSet("crm/settings/stage", { id: +el.dataset.id, color: el.value }),
  "crm-sadd": (el) => crmSet("crm/settings/stage", { pipeline_id: +el.dataset.pid, name: "Yangi bosqich" }, "✅ Bosqich qo'shildi — nomini yozing"),
  "crm-sdel": (el) => { if (confirm("Bosqich o'chirilsinmi?")) crmSet("crm/settings/stage", { id: +el.dataset.id, delete: true }, "O'chirildi"); },
  "crm-smove": (el) => {
    const p = S.data.crm_settings.pipelines.find((x) => x.id === +el.dataset.pid);
    const ids = p.statuses.filter((s) => s.kind === "open").map((s) => s.id), i = ids.indexOf(+el.dataset.id), j = i + +el.dataset.v;
    if (i < 0 || j < 0 || j >= ids.length) return;
    [ids[i], ids[j]] = [ids[j], ids[i]];
    crmSet("crm/settings/stages/order", { ids });
  },
  "crm-field": (el) => crmFieldSheet(el.dataset.id ? S.data.crm_settings.fields.find((f) => f.id === +el.dataset.id) : null),
  "crm-ftype": (el) => { $("#fd-opts").hidden = !["select", "multiselect"].includes(el.value); $("#fd-role").hidden = el.value !== "staff"; },
  "crm-optadd": () => { $("#fd-ol").insertAdjacentHTML("beforeend", `<div class="row opt"><input class="input sm" data-oid="" placeholder="Variant" aria-label="Variant"><button class="btn ghost sm" data-act="crm-optdel" aria-label="O'chirish">${icon("x", 14)}</button></div>`); $("#fd-ol").lastElementChild.querySelector("input").focus(); },
  "crm-optdel": (el) => el.closest(".opt")?.remove(),
  "crm-fdel": async (el) => {
    if (!confirm("Maydon o'chirilsinmi? Lidlardagi qiymatlari kartada ko'rinmay qoladi.")) return;
    if (await run(() => api("crm/settings/field", { method: "POST", body: { id: +el.dataset.id, delete: true } }), "O'chirildi")) { closeSheet(); load("crm_settings", true); }
  },
});

// ================================================================== TA'LIM (darslik): kurslar → modullar → darslar → amaliyot
// O'quvchi: «Ta'lim» bo'limi (kurslar, dars, amaliyot). Xodimlar: Kurslar, Amaliyot tekshiruvi, Kutubxona.
// Hammasi platformaning o'z akkauntlari bilan — alohida login yo'q. API: /app/api/lms/*

const LMS_T = {
  uz: {
    tab_learn: "Ta'lim", lms_courses: "Kurslar", lms_continue: "Davom etish", lms_left_at: "Siz to'xtagan joy", lms_stars: "Yulduz",
    lms_streak_l: "kun ketma-ket", lms_certs: "Sertifikatlar", lms_rating: "Reyting", lms_week: "Bu hafta", lms_all_time: "Hamma vaqt",
    lms_no_courses: "Hozircha kurs yo'q", lms_no_courses_hint: "Sizni kursga qo'shishganda shu yerda chiqadi",
    lms_lessons_n: "{a}/{b} dars", lms_checking: "{n} ta ish o'qituvchida tekshirilmoqda", lms_feedback: "O'qituvchi izohlari",
    lms_contents: "Mundarija", lms_group_chat: "Guruh chati", lms_about: "Kurs haqida", lms_locked: "Avval oldingi darslarni yakunlang",
    lms_read: "Darsni o'qib chiqdim", lms_done: "Dars yakunlandi", lms_need_practice: "Darsni yakunlash uchun amaliyotni bajaring",
    lms_prev: "Oldingi", lms_next: "Keyingi", lms_useful: "Dars foydali bo'ldimi?", lms_like: "Ha", lms_dislike: "Yo'q", lms_thanks: "Rahmat!",
    lms_files: "Dars materiallari", lms_practice: "Amaliyot", lms_mode_learning: "O'rganish", lms_mode_test: "Test", lms_mode_exam: "Imtihon",
    lms_hint_learning: "Har bir javobni darhol tekshirib, to'g'ri javobni ko'rasiz", lms_hint_test: "Natija va xatolar oxirida ko'rinadi",
    lms_hint_exam: "To'g'ri javoblar ko'rsatilmaydi — faqat ball", lms_start: "Amaliyotni boshlash", lms_resume: "Davom ettirish",
    lms_retry: "Qayta urinish", lms_tasks_n: "{n} ta topshiriq", lms_pass: "o'tish bali {n}%", lms_time: "{n} daqiqa",
    lms_attempts_left: "{n} ta urinish qoldi", lms_deadline: "muddat", lms_best: "Eng yaxshi natija", lms_history: "Urinishlar",
    lms_check: "Tekshirish", lms_correct: "To'g'ri", lms_wrong: "Noto'g'ri", lms_partly: "Qisman to'g'ri", lms_answer_is: "To'g'ri javob",
    lms_submit: "Yakunlash va topshirish", lms_submit_q: "{n} ta topshiriqqa javob berilmagan. Baribir topshirasizmi?", lms_submit_ok: "Topshirildi",
    lms_result: "Natija", lms_passed: "O'tdingiz", lms_failed: "O'tish bali to'planmadi", lms_in_review: "O'qituvchi tekshirmoqda — natija keyin chiqadi",
    lms_pending: "tekshiruvda", lms_time_left: "Qolgan vaqt", lms_true: "To'g'ri", lms_false: "Noto'g'ri", lms_choose: "Tanlang",
    lms_tap_words: "So'zlarni bosib gap tuzing", lms_words: "{n} so'z", lms_min_words: "kamida {n} so'z", lms_attach: "Fayl biriktirish",
    lms_rec: "Ovoz yozish", lms_rec_stop: "To'xtatish", lms_rec_again: "Qayta yozish", lms_rec_saved: "Javob saqlandi", lms_listen: "Tinglash",
    lms_mic: "Mikrofonga ruxsat bering yoki audio faylni biriktiring", lms_uploading: "Yuklanmoqda…", lms_comment: "O'qituvchi izohi",
    lms_explanation: "Izoh", lms_votes: "{n} ovoz", lms_open: "Ochish", lms_cert_got: "Kurs tugatildi — sertifikat", lms_score: "{a} / {b} ball",
    lms_library: "Kutubxona", lms_finished: "Kurs tugatildi", lms_no_lessons: "Darslar hali qo'shilmagan", lms_attempt_n: "{n}-urinish",
    lms_st_done: "tekshirildi", lms_st_review: "tekshiruvda", lms_st_in_progress: "jarayonda", lms_to_lesson: "Darsga qaytish",
    lms_progress: "{n}% tugatildi", lms_now: "hozirgi", lms_task: "Topshiriq", lms_of: "{a} / {b}", lms_teacher: "O'qituvchi",
    lms_time_up: "Vaqt tugadi — javoblar topshirildi", lms_answered: "{a}/{b} javob berildi", lms_sample: "Namuna matn", lms_saved_file: "Fayl saqlangan",
    lms_rating_hint: "Yulduzlar dars va amaliyot uchun beriladi", lms_me: "Siz", lms_no_rating: "Hali yulduz yo'q", lms_verify: "Tekshirish havolasi",
    lms_exercises: "Mashqlar", lms_open_course: "Kursni ochish", lms_completed_n: "{n} ta dars tugatildi", lms_pts: "{n} ball",
  },
  ru: {
    tab_learn: "Обучение", lms_courses: "Курсы", lms_continue: "Продолжить", lms_left_at: "Вы остановились здесь", lms_stars: "Звёзды",
    lms_streak_l: "дн. подряд", lms_certs: "Сертификаты", lms_rating: "Рейтинг", lms_week: "Неделя", lms_all_time: "За всё время",
    lms_no_courses: "Пока нет курсов", lms_no_courses_hint: "Курс появится здесь, когда вас добавят",
    lms_lessons_n: "{a}/{b} уроков", lms_checking: "На проверке у преподавателя: {n}", lms_feedback: "Комментарии преподавателя",
    lms_contents: "Содержание", lms_group_chat: "Чат группы", lms_about: "О курсе", lms_locked: "Сначала завершите предыдущие уроки",
    lms_read: "Урок изучен", lms_done: "Урок пройден", lms_need_practice: "Чтобы завершить урок, выполните практику",
    lms_prev: "Назад", lms_next: "Далее", lms_useful: "Урок был полезен?", lms_like: "Да", lms_dislike: "Нет", lms_thanks: "Спасибо!",
    lms_files: "Материалы урока", lms_practice: "Практика", lms_mode_learning: "Обучение", lms_mode_test: "Тест", lms_mode_exam: "Экзамен",
    lms_hint_learning: "Каждый ответ проверяется сразу, видно правильный ответ", lms_hint_test: "Результат и ошибки — в конце",
    lms_hint_exam: "Правильные ответы не показываются — только баллы", lms_start: "Начать практику", lms_resume: "Продолжить",
    lms_retry: "Ещё попытка", lms_tasks_n: "Заданий: {n}", lms_pass: "проходной балл {n}%", lms_time: "{n} мин",
    lms_attempts_left: "Осталось попыток: {n}", lms_deadline: "срок", lms_best: "Лучший результат", lms_history: "Попытки",
    lms_check: "Проверить", lms_correct: "Верно", lms_wrong: "Неверно", lms_partly: "Частично верно", lms_answer_is: "Правильный ответ",
    lms_submit: "Завершить и отправить", lms_submit_q: "Без ответа заданий: {n}. Всё равно отправить?", lms_submit_ok: "Отправлено",
    lms_result: "Результат", lms_passed: "Пройдено", lms_failed: "Проходной балл не набран", lms_in_review: "Проверяет преподаватель — результат будет позже",
    lms_pending: "на проверке", lms_time_left: "Осталось", lms_true: "Верно", lms_false: "Неверно", lms_choose: "Выберите",
    lms_tap_words: "Нажимайте слова, чтобы составить предложение", lms_words: "слов: {n}", lms_min_words: "минимум {n} слов", lms_attach: "Прикрепить файл",
    lms_rec: "Записать голос", lms_rec_stop: "Стоп", lms_rec_again: "Перезаписать", lms_rec_saved: "Ответ сохранён", lms_listen: "Прослушать",
    lms_mic: "Разрешите микрофон или прикрепите аудиофайл", lms_uploading: "Загрузка…", lms_comment: "Комментарий преподавателя",
    lms_explanation: "Пояснение", lms_votes: "голосов: {n}", lms_open: "Открыть", lms_cert_got: "Курс пройден — сертификат", lms_score: "{a} из {b} баллов",
    lms_library: "Библиотека", lms_finished: "Курс пройден", lms_no_lessons: "Уроков пока нет", lms_attempt_n: "Попытка {n}",
    lms_st_done: "проверено", lms_st_review: "на проверке", lms_st_in_progress: "в процессе", lms_to_lesson: "К уроку",
    lms_progress: "Пройдено {n}%", lms_now: "сейчас", lms_task: "Задание", lms_of: "{a} из {b}", lms_teacher: "Преподаватель",
    lms_time_up: "Время вышло — ответы отправлены", lms_answered: "Отвечено {a}/{b}", lms_sample: "Текст-образец", lms_saved_file: "Файл сохранён",
    lms_rating_hint: "Звёзды даются за уроки и практику", lms_me: "Вы", lms_no_rating: "Пока нет звёзд", lms_verify: "Ссылка для проверки",
    lms_exercises: "Задания", lms_open_course: "Открыть курс", lms_completed_n: "Пройдено уроков: {n}", lms_pts: "{n} балл.",
  },
  en: {
    tab_learn: "Learning", lms_courses: "Courses", lms_continue: "Continue", lms_left_at: "Pick up where you left off", lms_stars: "Stars",
    lms_streak_l: "day streak", lms_certs: "Certificates", lms_rating: "Leaderboard", lms_week: "This week", lms_all_time: "All time",
    lms_no_courses: "No courses yet", lms_no_courses_hint: "A course shows up here once you're added to it",
    lms_lessons_n: "{a}/{b} lessons", lms_checking: "{n} awaiting teacher review", lms_feedback: "Teacher feedback",
    lms_contents: "Contents", lms_group_chat: "Group chat", lms_about: "About the course", lms_locked: "Finish the previous lessons first",
    lms_read: "Mark as read", lms_done: "Lesson complete", lms_need_practice: "Do the practice to complete the lesson",
    lms_prev: "Previous", lms_next: "Next", lms_useful: "Was this lesson helpful?", lms_like: "Yes", lms_dislike: "No", lms_thanks: "Thanks!",
    lms_files: "Lesson files", lms_practice: "Practice", lms_mode_learning: "Learning", lms_mode_test: "Test", lms_mode_exam: "Exam",
    lms_hint_learning: "Each answer is checked right away, with the correct answer shown", lms_hint_test: "Score and mistakes are shown at the end",
    lms_hint_exam: "Correct answers aren't shown — only the score", lms_start: "Start practice", lms_resume: "Resume",
    lms_retry: "Try again", lms_tasks_n: "{n} tasks", lms_pass: "pass mark {n}%", lms_time: "{n} min",
    lms_attempts_left: "{n} attempts left", lms_deadline: "due", lms_best: "Best result", lms_history: "Attempts",
    lms_check: "Check", lms_correct: "Correct", lms_wrong: "Incorrect", lms_partly: "Partly correct", lms_answer_is: "Correct answer",
    lms_submit: "Finish and submit", lms_submit_q: "{n} tasks have no answer. Submit anyway?", lms_submit_ok: "Submitted",
    lms_result: "Result", lms_passed: "Passed", lms_failed: "Below the pass mark", lms_in_review: "Your teacher is reviewing — the result comes later",
    lms_pending: "in review", lms_time_left: "Time left", lms_true: "True", lms_false: "False", lms_choose: "Choose",
    lms_tap_words: "Tap the words to build the sentence", lms_words: "{n} words", lms_min_words: "at least {n} words", lms_attach: "Attach a file",
    lms_rec: "Record", lms_rec_stop: "Stop", lms_rec_again: "Record again", lms_rec_saved: "Answer saved", lms_listen: "Listen",
    lms_mic: "Allow the microphone or attach an audio file", lms_uploading: "Uploading…", lms_comment: "Teacher comment",
    lms_explanation: "Explanation", lms_votes: "{n} votes", lms_open: "Open", lms_cert_got: "Course completed — certificate", lms_score: "{a} of {b} points",
    lms_library: "Library", lms_finished: "Course completed", lms_no_lessons: "No lessons yet", lms_attempt_n: "Attempt {n}",
    lms_st_done: "reviewed", lms_st_review: "in review", lms_st_in_progress: "in progress", lms_to_lesson: "Back to lesson",
    lms_progress: "{n}% complete", lms_now: "now", lms_task: "Task", lms_of: "{a} of {b}", lms_teacher: "Teacher",
    lms_time_up: "Time is up — your answers were submitted", lms_answered: "{a}/{b} answered", lms_sample: "Sample text", lms_saved_file: "File saved",
    lms_rating_hint: "Stars are earned for lessons and practice", lms_me: "You", lms_no_rating: "No stars yet", lms_verify: "Verification link",
    lms_exercises: "Exercises", lms_open_course: "Open course", lms_completed_n: "{n} lessons completed", lms_pts: "{n} pt",
  },
};
for (const l of Object.keys(LMS_T)) Object.assign(T[l], LMS_T[l]);

Object.assign(ICONS, {
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  flame: '<path d="M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.8 2.3-5 .2 1.7 1 2.8 2.2 3.3C11 8.6 11.3 5.6 12 3Z"/>',
  award: '<circle cx="12" cy="9" r="6"/><path d="m8.5 14-1.5 7 5-2.5 5 2.5-1.5-7"/>',
  like: '<path d="M7 11v9H4v-9h3Zm0 0 4-7a2 2 0 0 1 2.9 2.2L13 10h5.6a2 2 0 0 1 2 2.4l-1.4 6A2 2 0 0 1 17.2 20H7"/>',
  dislike: '<path d="M7 13V4H4v9h3Zm0 0 4 7a2 2 0 0 0 2.9-2.2L13 14h5.6a2 2 0 0 0 2-2.4l-1.4-6A2 2 0 0 0 17.2 4H7"/>',
  grip: '<circle cx="9" cy="6" r="1.1"/><circle cx="15" cy="6" r="1.1"/><circle cx="9" cy="12" r="1.1"/><circle cx="15" cy="12" r="1.1"/><circle cx="9" cy="18" r="1.1"/><circle cx="15" cy="18" r="1.1"/>',
  eyeoff: '<path d="M3 3l18 18"/><path d="M10.6 5.1A10 10 0 0 1 12 5c5.5 0 9.5 7 9.5 7a17 17 0 0 1-3 3.7M6.6 6.6C3.9 8.3 2.5 12 2.5 12s4 7 9.5 7a9.6 9.6 0 0 0 4.4-1.1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
  up: '<path d="m6 15 6-6 6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  minus: '<path d="M5 12h14"/>',
  code: '<path d="m8 8-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14"/>',
  type: '<path d="M5 7V5h14v2M12 5v14M9 19h6"/>',
  layers: '<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5"/>',
  list: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/>',
  back: '<path d="M10 5 3 12l7 7M3 12h18"/>',
});

// ------------------------------------------------------------------ navigatsiya: ichki sahifalar (kurs, dars, muharrir, amaliyot)
const LMS_SUB = new Set(["lms_course", "lms_lesson", "lms_edit", "lms_attempt", "cat_course", "cat_list"]);
S.lms = { stack: [], p: {} };
const lmsIsEditor = () => can("courses.edit");
const lmsStudent = () => S.me.user.role === "student";
const lmsHomeTab = () => S.lms.stack[0]?.tab || (lmsStudent() ? "study" : "lms");
// Menyuda qaysi bo'lim yonib tursin: ichki sahifada — u ochilgan bo'lim
const curTab = () => (LMS_SUB.has(S.tab) ? lmsHomeTab() : S.tab);

function lmsGo(tab, params = {}, replace = false) {
  if (S.sheet) closeSheet(true);
  if (!LMS_SUB.has(S.tab)) S.lms.stack = [{ tab: S.tab }];
  else if (!replace) S.lms.stack.push({ tab: S.tab, p: { ...S.lms.p } });
  S.lms.p = { ...S.lms.p, ...params };
  S.data[tab] = undefined;
  go(tab);
}
function lmsBack() {
  if (S.sheet) closeSheet(true);
  const prev = S.lms.stack.length > 1 ? S.lms.stack.pop() : { tab: lmsHomeTab() };
  if (prev.p) S.lms.p = prev.p;
  if (LMS_SUB.has(prev.tab)) S.data[prev.tab] = undefined;
  go(prev.tab);
}
// Ichki sahifa sarlavhasi: orqaga tugmasi + nom + o'ng tomonda tugmalar
function lmsHead(over, title, right = "") {
  return `<header class="lm-head"><button class="icon-btn" data-act="lms-back" aria-label="Orqaga" title="Orqaga">${icon("back", 20)}</button>
    <div class="grow"><div class="hello">${esc(over || "")}</div><h1 class="lm-title">${esc(title || "…")}</h1></div>${right}${themeBtn()}</header>`;
}
const lmsBar = (pct, color) => `<div class="lm-bar"${color ? ` style="--cc:${esc(color)}"` : ""}><i style="width:${Math.max(0, Math.min(100, pct || 0))}%"></i></div>`;
const lmsModeLabel = (m) => t("lms_mode_" + (m || "learning"));
const LMS_STATUS = { draft: ["Qoralama", "grey"], published: ["E'lon qilingan", "ok"], archived: ["Arxiv", "gold"] };
const lmsStatus = (s) => pill((LMS_STATUS[s] || LMS_STATUS.draft)[1], (LMS_STATUS[s] || LMS_STATUS.draft)[0]);
const lmsAbs = (url) => (/^https?:/.test(url || "") ? url : location.origin + (url || ""));
function lmsAgo(iso) {
  if (!iso) return "";
  const h = (Date.now() - new Date(iso).getTime()) / 3600000;
  if (h < 1) return `${Math.max(1, Math.round(h * 60))} daq oldin`;
  if (h < 24) return `${Math.round(h)} soat oldin`;
  return `${Math.round(h / 24)} kun oldin`;
}

// ------------------------------------------------------------------ bloklar (o'quvchiga ko'rinishi; muharrirda — oldindan ko'rish)
function lmsEmbedUrl(url) {
  const u = String(url || "");
  const yt = ytId(u);
  if (yt) return `https://www.youtube-nocookie.com/embed/${yt}?rel=0&playsinline=1`;
  let m = u.match(/vimeo\.com\/(?:video\/)?(\d+)/);
  if (m) return `https://player.vimeo.com/video/${m[1]}`;
  m = u.match(/kinescope\.io\/(?:embed\/)?([\w-]+)/);
  if (m) return `https://kinescope.io/embed/${m[1]}`;
  m = u.match(/rutube\.ru\/video\/(\w+)/);
  if (m) return `https://rutube.ru/play/embed/${m[1]}`;
  return "";
}
const lmsIsFile = (u, exts) => new RegExp(`\\.(${exts})(\\?|#|$)`, "i").test(u || "");

function lmsFileRow(f) {
  const ext = f.type === "link" ? "URL" : f.ext || (f.type || "FAYL").toUpperCase().slice(0, 4);
  let btns = "";
  if (f.type === "link") btns = `<button class="btn soft sm" data-act="open-url" data-url="${esc(f.url)}">${icon("ext", 15)} ${esc(t("lms_open"))}</button>`;
  else if (f.url) {
    if (f.type === "pdf") btns += `<button class="btn soft sm" data-act="pdf-read" data-src="${esc(f.url)}" data-title="${esc(f.title)}">${icon("book", 15)}</button>`;
    if (f.type === "image") btns += `<button class="btn soft sm" data-act="mat-zoom" data-src="${esc(f.url)}">${icon("eye", 15)}</button>`;
    if (f.view_only && (f.type === "video" || f.type === "audio")) btns += `<button class="btn soft sm" data-act="media-view" data-src="${esc(f.url)}" data-type="${f.type}" data-title="${esc(f.title || f.name)}">${icon("eye", 15)}</button>`;
    if (f.view_only) btns += `<span class="prot-note" title="${esc(t("mat_prot_view"))}">${icon("lock", 13)}</span>`;
    else btns += PANEL ? `<a class="btn soft sm" href="${esc(f.url)}&dl=1" download="${esc(f.name || f.title)}">${icon("download", 15)}</a>`
      : `<button class="btn soft sm" data-act="mat-open" data-url="${esc(f.url)}" data-name="${esc(f.name || f.title)}">${icon("download", 15)}</button>`;
  } else if (f.view_only) btns = `<span class="prot-note">${icon("lock", 13)} ${esc(t("mat_prot_short"))}</span>`;
  return `<div class="lm-file"${f.view_only ? " data-vo" : ""}><span class="lm-ext">${esc(ext)}</span><div class="grow"><b>${esc(f.title || f.name)}</b><div class="tiny">${esc(fmtSize(f.size))}</div></div><div class="btns nowrap">${btns}</div></div>`;
}

function lmsMediaHtml(kind, b) {
  const d = b.data || {}, m = b.media;
  if (kind === "video") {
    if (m?.url && m.type === "video") return `<video class="mv-video" controls playsinline preload="metadata" src="${esc(m.url)}"></video>`;
    const url = m?.url || d.url;
    const emb = lmsEmbedUrl(url);
    if (emb) return `<div class="mv-yt"><iframe src="${esc(emb)}" title="${esc(d.title || "Video")}" loading="lazy" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe></div>`;
    if (lmsIsFile(url, "mp4|webm|mov|m4v")) return `<video class="mv-video" controls playsinline preload="metadata" src="${esc(url)}"></video>`;
    return url ? `<button class="btn soft block" data-act="open-url" data-url="${esc(url)}">${icon("play", 18)} ${esc(d.title || "Video")}</button>` : "";
  }
  const url = m?.url || d.url;
  if (!url) return "";
  if (m?.url || lmsIsFile(url, "mp3|m4a|ogg|oga|wav|webm|aac|opus")) return `<audio class="lb-audio" controls preload="metadata" ${prot() ? 'controlsList="nodownload"' : ""} src="${esc(url)}"></audio>`;
  return `<button class="btn soft block" data-act="open-url" data-url="${esc(url)}">${icon("music", 18)} ${esc(d.title || "Audio")}</button>`;
}

const LMS_TONE = { tip: "brand", info: "grey", warning: "gold" };
// opts: {editor} — muharrirda interaktiv qismlar o'chiq
function lmsBlockHtml(b, opts = {}) {
  const d = b.data || {}, ed = !!opts.editor;
  const title = (x) => (x ? `<h3 class="lb-t">${esc(x)}</h3>` : "");
  const jobs = ed ? upOf("b" + b.id) : [];
  if (jobs.length) return `${title(d.title)}${jobs.map(upRow).join("")}`;
  switch (b.type) {
    case "text": return `${title(d.title)}<div class="lms-html">${d.html || (ed ? '<p class="tiny">Matn hali yozilmagan</p>' : "")}</div>`;
    case "image": {
      const src = b.media?.url || d.url;
      const img = src ? `<button class="lb-img" data-act="mat-zoom" data-src="${esc(src)}" aria-label="Kattalashtirish"><img src="${esc(src)}" alt="${esc(d.caption || d.title || "")}" loading="lazy"></button>` : ed ? '<div class="tiny">Rasm tanlanmagan</div>' : "";
      return `${title(d.title)}${img}${d.caption ? `<div class="lb-cap">${esc(d.caption)}</div>` : ""}`;
    }
    case "video": case "audio": {
      const body = lmsMediaHtml(b.type, b);
      return `${title(d.title)}${body || (ed ? `<div class="tiny">${b.type === "video" ? "Video" : "Audio"} tanlanmagan</div>` : "")}${d.description ? `<div class="lb-desc">${esc(d.description)}</div>` : ""}`;
    }
    case "files": return `${title(d.title)}${(b.files || []).length ? `<div class="lm-files">${b.files.map(lmsFileRow).join("")}</div>` : ed ? '<div class="tiny">Fayl tanlanmagan</div>' : ""}`;
    case "message": return `<div class="lb-msg ${LMS_TONE[d.tone] || "brand"}"><div class="avatar xs">${esc(initials(d.author || t("lms_teacher")))}</div>
      <div class="lb-bubble"><b>${esc(d.author || t("lms_teacher"))}</b><div class="lms-html">${d.html || ""}</div></div></div>`;
    case "quiz": return ed ? lmsQuizPreview(d.task || {}) : lmsQuizHtml(b);
    case "checklist": {
      const done = new Set(b.state?.done || []);
      return `${title(d.title)}<div class="lb-check">${(d.items || []).map((x, i) => `<label class="check"><input type="checkbox" data-change="lms-chk" data-id="${b.id}" data-i="${i}" ${done.has(i) ? "checked" : ""} ${ed ? "disabled" : ""}><span>${esc(x)}</span></label>`).join("")}</div>`;
    }
    case "poll": return lmsPollHtml(b, ed);
    case "button": {
      const cls = d.style === "outline" ? "soft" : "primary";
      return `<button class="btn ${cls} block lb-btn${d.style === "telegram" ? " tg" : ""}" data-act="open-url" data-url="${esc(d.url || "")}" ${d.url ? "" : "disabled"}>${icon(d.style === "telegram" ? "send" : "ext", 18)} ${esc(d.text || "Ochish")}</button>${d.note ? `<div class="tiny" style="text-align:center">${esc(d.note)}</div>` : ""}`;
    }
    case "divider": return `<div class="lb-div"><span>${esc(d.title || "")}</span></div>`;
    case "embed": return `${title(d.title)}${d.url ? `<iframe class="lb-embed" src="${esc(d.url)}" style="height:${+d.height || 520}px" loading="lazy" sandbox="allow-scripts allow-same-origin allow-forms allow-popups" title="${esc(d.title || "Embed")}"></iframe>` : ed ? '<div class="tiny">Havola kiritilmagan</div>' : ""}`;
    case "code": return `<pre class="lb-code">${d.language ? `<span class="lb-lang">${esc(d.language)}</span>` : ""}${esc(d.code || "")}</pre>`;
    default: return "";
  }
}

function lmsPollHtml(b, ed) {
  const d = b.data || {}, r = b.results;
  const opts = d.options || [];
  if (r && !ed) {
    return `<div class="lb-poll"><b>${esc(d.question || "")}</b>${opts.map((o, i) => `<button class="lb-pv${r.mine === i ? " mine" : ""}" data-act="lms-poll" data-id="${b.id}" data-i="${i}">
      <i style="width:${r.percents[i] || 0}%"></i><span>${esc(o)}</span><b class="num">${r.percents[i] || 0}%</b></button>`).join("")}
      <div class="tiny">${esc(t("lms_votes", { n: r.total }))}</div></div>`;
  }
  return `<div class="lb-poll"><b>${esc(d.question || (ed ? "Savol yozilmagan" : ""))}</b>${opts.map((o, i) => `<button class="btn soft block" data-act="lms-poll" data-id="${b.id}" data-i="${i}" ${ed ? "disabled" : ""}>${esc(o)}</button>`).join("")}</div>`;
}

// Dars ichidagi tezkor savol: muharrirdagi qisqa ko'rinish
function lmsQuizPreview(task) {
  const d = task.data || {};
  let body = "";
  if (task.type === "single" || task.type === "multiple") {
    const right = [].concat(d.correct || []);
    body = (d.options || []).map((o) => `<div class="tiny opt${right.includes(o.id) ? " right" : ""}">${right.includes(o.id) ? icon("check", 13) : "<i></i>"}${esc(o.text || "—")}</div>`).join("");
  } else if (task.type === "true_false") body = `<div class="tiny">✓ ${d.correct ? "To'g'ri" : "Noto'g'ri"}</div>`;
  else if (task.type === "short") body = `<div class="tiny">✓ ${esc((d.accepted || []).join(" / ") || "—")}</div>`;
  else if (task.type === "fill_gaps") body = `<div class="tiny">${esc(d.text || "")}</div>`;
  return `<div class="lb-quiz"><div class="lb-qh">${icon("help", 16)} Tezkor savol</div><b>${esc(task.title || "Savol yozilmagan")}</b>${body}</div>`;
}

// Tezkor savol (o'quvchi): topshiriq bilan bir xil kiritish, «Tekshirish» — baholanmaydi
function lmsQuizHtml(b) {
  const task = b.data?.task;
  if (!task) return "";
  const key = "q" + b.id;
  const st = b.state;
  LT[key] = { task, ans: LT[key]?.ans || st?.answer || {}, locked: !!st, result: st ? { correct: st.correct, detail: st.detail, solution: st.solution } : null };
  return `<div class="lb-quiz" id="ltw-${key}">${lmsQuizInner(b.id)}</div>`;
}
function lmsQuizInner(bid) {
  const key = "q" + bid, s = LT[key];
  return `<div class="lb-qh">${icon("help", 16)} ${esc(t("lms_check"))}</div><div class="lt-q">${esc(s.task.title)}</div>
    <div class="lt-in" id="lt-${key}">${ltInput(key)}</div>${s.result ? ltResult(key) : ""}
    ${s.locked ? `<button class="btn plain sm" data-act="lms-quiz-again" data-id="${bid}">${icon("refresh", 15)} ${esc(t("lms_retry"))}</button>`
      : `<button class="btn primary sm" data-act="lms-quiz" data-id="${bid}">${icon("check", 15)} ${esc(t("lms_check"))}</button>`}`;
}

// ------------------------------------------------------------------ o'quvchi: Ta'lim bosh sahifasi
function lmsWeekDay(w) {
  if (S.lang === "uz" || !lmsStudent()) return w.label;
  try { return new Date(w.day + "T12:00:00Z").toLocaleDateString(S.lang, { weekday: "short", timeZone: "UTC" }); } catch (_) { return w.label; }
}
function lmsStudentHome(d) {
  if (!d) return `<div class="card">${empty("grad", t("lms_no_courses"), t("lms_no_courses_hint"))}</div>`;
  const today = d.week.length ? d.week[d.week.length - 1].day : "";
  const cont = d.continue ? `<section class="hero lm-hero" style="--cc:${esc(d.continue.course.color)}"><div class="label">${icon("play", 15)} ${esc(t("lms_left_at"))}</div>
      <div class="when lm-hero-t">${esc(d.continue.lesson)}</div><div class="lm-hero-s">${esc(d.continue.course.title)} · ${esc(t("lms_progress", { n: d.continue.percent }))}</div>
      ${lmsBar(d.continue.percent, "#fff")}<button class="btn btn-white" data-act="lms-lesson" data-id="${d.continue.lesson_id}">${icon("play", 16)} ${esc(t("lms_continue"))}</button></section>` : "";
  const stats = `<div class="card lm-stats"><div class="lm-st2">
      <button class="lm-stat" data-act="lms-rating"><span class="lm-ic gold">${icon("star", 18)}</span><span><b class="num">${d.stars}</b><small>${esc(t("lms_stars"))}</small></span></button>
      <div class="lm-stat"><span class="lm-ic bad">${icon("flame", 18)}</span><span><b class="num">${d.streak}</b><small>${esc(t("lms_streak_l"))}</small></span></div>
      ${d.certificates ? `<button class="lm-stat" data-act="lms-certs"><span class="lm-ic ok">${icon("award", 18)}</span><span><b class="num">${d.certificates}</b><small>${esc(t("lms_certs"))}</small></span></button>` : ""}</div>
    <div class="lm-week" aria-label="${esc(t("lms_week"))}">${d.week.map((w) => `<span class="${w.active ? "on" : ""}${w.day === today ? " today" : ""}"><i>${w.active ? icon("check", 12) : ""}</i><small>${esc(lmsWeekDay(w))}</small></span>`).join("")}</div></div>`;
  const waiting = d.waiting ? `<div class="banner brand"><span>${icon("clock", 18)}</span><div class="grow">${esc(t("lms_checking", { n: d.waiting }))}</div></div>` : "";
  const courses = d.courses.length ? `<h2 class="sec">${esc(t("lms_courses"))}<small>${d.courses.length}</small></h2><div class="lm-courses">${d.courses.map((c) => `
      <button class="lm-cc" data-act="lms-course" data-id="${c.id}" style="--cc:${esc(c.color)}"><span class="lm-cc-ic">${icon("grad", 20)}</span>
        <span class="grow"><b>${esc(c.title)}</b>${c.short ? `<span class="tiny">${esc(c.short)}</span>` : ""}${lmsBar(c.percent, c.color)}
        <span class="tiny">${esc(t("lms_lessons_n", { a: c.completed, b: c.total }))} · ${c.percent}%${c.stars ? ` · ★ ${c.stars}` : ""}</span></span>${icon("chevR", 18)}</button>`).join("")}</div>`
    : `<div class="card">${empty("grad", t("lms_no_courses"), t("lms_no_courses_hint"))}</div>`;
  const fb = d.feedback.length ? `<h2 class="sec">${esc(t("lms_feedback"))}</h2><div class="card"><div class="list">${d.feedback.map((f) => `
      <div class="item click" data-act="lms-attempt" data-id="${f.attempt_id}"><span class="ic lm-ic brand">${icon("msg", 16)}</span><div class="grow"><div class="t">${esc(f.lesson)}</div>
        <div class="s">${esc(f.comment || "—")}</div></div>${f.score !== null && f.score !== undefined ? pill("ok", String(f.score)) : ""}</div>`).join("")}</div></div>` : "";
  return `${cont}${stats}${waiting}${courses}${fb}
    <div class="btns"><button class="btn soft sm" data-act="lms-rating">${icon("chart", 16)} ${esc(t("lms_rating"))}</button>
      <button class="btn soft sm" data-act="lms-lib-student">${icon("book", 16)} ${esc(t("lms_library"))}</button></div>`;
}

async function lmsRatingSheet(period = "week", course = "") {
  const d = await run(() => api(`lms/rating?period=${period}${course ? "&course=" + course : ""}`));
  if (!d) return;
  const meId = S.me.user.id;
  openSheet(`<h3>${icon("chart", 20)} ${esc(t("lms_rating"))}</h3>
    <div class="seg">${[["week", t("lms_week")], ["all", t("lms_all_time")]].map(([k, n]) => `<button data-act="lms-rating" data-p="${k}" data-c="${course}" aria-pressed="${period === k}">${esc(n)}</button>`).join("")}</div>
    ${d.streak !== null && d.streak !== undefined ? `<div class="btns tight"><span class="pill gold">★ ${d.my_stars}</span><span class="pill bad">${icon("flame", 12)} ${d.streak} ${esc(t("lms_streak_l"))}</span></div>` : ""}
    ${d.rows.length ? `<div class="list lm-rank">${d.rows.map((r) => `<div class="item${r.user_id === meId ? " me" : ""}"><span class="lm-place p${r.place}">${r.place}</span>
      <div class="grow"><div class="t">${esc(r.name)}${r.user_id === meId ? ` · ${esc(t("lms_me"))}` : ""}</div></div><b class="num">★ ${r.stars}</b></div>`).join("")}</div>`
      : empty("star", t("lms_no_rating"), t("lms_rating_hint"))}
    <div class="tiny">${esc(t("lms_rating_hint"))}</div>`);
}

async function lmsCertsSheet() {
  const d = await run(() => api("lms/certificates"));
  if (!d) return;
  openSheet(`<h3>${icon("award", 20)} ${esc(t("lms_certs"))}</h3>${d.items.map((c) => `<div class="lm-cert" style="--cc:${esc(c.color)}">
      <span class="lm-ic ok">${icon("award", 22)}</span><div class="grow"><b>${esc(c.course)}</b><div class="tiny">${esc(fmtDate(c.issued_at, false))} · ${c.score}% · <span class="num">${esc(c.code)}</span></div></div>
      <button class="btn soft sm" data-act="open-url" data-url="${esc(lmsAbs(c.url))}">${icon("ext", 15)}</button></div>`).join("") || empty("award", t("lms_certs"))}`);
}

async function lmsLibStudent() {
  const d = await run(() => api("lms/library"));
  if (!d) return;
  openSheet(`<h3>${icon("book", 20)} ${esc(t("lms_library"))}</h3>${d.items.length ? `<div class="lm-files">${d.items.map((m) => lmsFileRow(lmsLibAsMedia(m))).join("")}</div>` : empty("book", t("lms_library"))}`);
}
const lmsLibAsMedia = (m) => ({ id: m.id, title: m.title, type: m.type, name: m.file_name, size: m.size, url: m.type === "link" ? m.url : m.file_url, view_only: m.view_only,
  ext: (m.file_name || "").includes(".") ? m.file_name.split(".").pop().toUpperCase().slice(0, 5) : "" });

// ------------------------------------------------------------------ kurs: o'quvchiga mundarija, xodimga — boshqaruv
SCREENS.lms_course = {
  load: () => { S.lmsSub = null; return api(`lms/courses/${S.lms.p.course}`); },
  head: (d) => {
    const ok = d && !(d instanceof Error);
    const staff = ok && !lmsStudent();
    const right = staff ? `${lmsStatus(d.course.status)}${d.can_manage ? `<button class="icon-btn" data-act="lms-course-menu" title="Amallar" aria-label="Amallar">${icon("dots", 20)}</button>` : ""}` : "";
    return lmsHead(lmsStudent() ? t("lms_courses") : "Kurslar", ok ? d.course.title : "", right);
  },
  view: (d) => (lmsStudent() ? lmsOutline(d) : lmsCourseStaff(d)),
};

function lmsStateIcon(st) {
  return st === "done" ? icon("check", 15) : st === "locked" ? icon("lock", 14) : st === "current" ? icon("play", 13) : "";
}
function lmsOutline(d) {
  const c = d.course;
  const head = `<section class="card lm-cp" style="--cc:${esc(c.color)}"><div class="row">${ring(d.completed, d.total, c.color)}
      <div class="grow"><b>${esc(t("lms_progress", { n: d.percent }))}</b><div class="tiny">${esc(t("lms_lessons_n", { a: d.completed, b: d.total }))}${c.level ? " · " + esc(c.level) : ""}</div>
      ${d.stars ? `<div class="tiny">★ ${d.stars}</div>` : ""}</div></div>
      <div class="btns">${d.current_id ? `<button class="btn primary sm" data-act="lms-lesson" data-id="${d.current_id}">${icon("play", 15)} ${esc(t("lms_continue"))}</button>` : ""}
        ${d.chat_url ? `<button class="btn soft sm" data-act="open-url" data-url="${esc(d.chat_url)}">${icon("send", 15)} ${esc(t("lms_group_chat"))}</button>` : ""}
        <button class="btn soft sm" data-act="lms-rating" data-c="${c.id}">${icon("chart", 15)} ${esc(t("lms_rating"))}</button></div></section>`;
  const cert = d.certificate ? `<div class="banner ok"><span>${icon("award", 18)}</span><div class="grow"><b>${esc(t("lms_cert_got"))}</b>
      <div class="tiny">${d.certificate.score}% · <span class="num">${esc(d.certificate.code)}</span></div></div><button class="btn soft sm" data-act="lms-certs">${icon("eye", 15)}</button></div>` : "";
  const about = c.description ? `<details class="card lm-about"><summary>${icon("book", 16)} ${esc(t("lms_about"))}</summary><div class="lms-html">${c.description}</div></details>` : "";
  const mods = d.tree.filter((m) => m.lessons.length);
  return `${head}${cert}${about}${mods.length ? mods.map((m) => `<h2 class="sec">${esc(m.title)}<small>${m.done}/${m.lessons.length}</small></h2>
    <div class="card lm-ol">${m.lessons.map((l) => `<button class="lm-row ${l.state}" data-act="lms-lesson" data-id="${l.id}" data-state="${l.state}">
      <span class="lm-dot">${lmsStateIcon(l.state)}</span><span class="grow"><span class="t">${esc(l.title)}</span>
      ${l.practice ? `<span class="s">${icon("pen", 12)} ${esc(t("lms_practice"))} · ${esc(lmsModeLabel(l.mode))}</span>` : ""}</span>
      ${l.state === "current" ? pill("brand", t("lms_now")) : l.state === "locked" ? "" : icon("chevR", 16)}</button>`).join("")}</div>`).join("")
    : `<div class="card">${empty("book", t("lms_no_lessons"))}</div>`}`;
}

// ------------------------------------------------------------------ dars (o'quvchi; xodim uchun — «o'quvchi ko'zi bilan»)
SCREENS.lms_lesson = {
  load: () => api(`lms/lessons/${S.lms.p.lesson}`),
  head: (d) => {
    const ok = d && !(d instanceof Error);
    return lmsHead(ok ? d.course.title : "", ok ? d.lesson.title : "", ok ? `<button class="icon-btn" data-act="lms-toc" title="${esc(t("lms_contents"))}" aria-label="${esc(t("lms_contents"))}">${icon("list", 20)}</button>` : "");
  },
  view(d) {
    const pr = d.progress, protect = d.course.protect_copy && !d.preview;
    const top = `<div class="lm-lp">${lmsBar(d.percent, d.course.color)}<span class="tiny num">${d.percent}%</span></div>`;
    const prev = d.preview ? `<div class="banner brand"><span>${icon("eye", 18)}</span><div class="grow"><b>O'quvchi ko'zi bilan</b><div class="tiny">Belgilash, savollar va amaliyot faqat o'quvchida ishlaydi${d.lesson.status === "draft" ? " · dars hali qoralama — o'quvchilar ko'rmaydi" : ""}</div></div>
      ${lmsIsEditor() ? `<button class="btn soft sm" data-act="lms-edit" data-id="${d.lesson.id}">${icon("pen", 15)} Tahrirlash</button>` : ""}</div>` : "";
    const blocks = d.blocks.map((b) => `<section class="lb lb-${b.type}" id="lb-${b.id}">${lmsBlockHtml(b)}</section>`).join("");
    const pinned = d.pinned.length ? `<section class="lb"><h3 class="lb-t">${icon("file", 16)} ${esc(t("lms_files"))}</h3><div class="lm-files">${d.pinned.map(lmsFileRow).join("")}</div></section>` : "";
    let finish = "";
    if (!d.preview) {
      if (pr.completed) finish = `<div class="banner ok"><span>${icon("check", 18)}</span><div class="grow"><b>${esc(t("lms_done"))}</b></div></div>`;
      else if (!pr.read) finish = `<button class="btn primary block" data-act="lms-read" data-id="${d.lesson.id}">${icon("check", 18)} ${esc(t("lms_read"))}</button>`;
      else if (d.practice.has) finish = `<div class="banner"><span>${icon("pen", 18)}</span><div class="grow">${esc(t("lms_need_practice"))}</div></div>`;
    }
    const fbk = !d.preview && (pr.read || pr.completed) ? `<div class="lm-fb"><span>${esc(t("lms_useful"))}</span>
      <button class="btn ${pr.feedback === 1 ? "ok" : "soft"} sm" data-act="lms-fb" data-id="${d.lesson.id}" data-v="1">${icon("like", 16)} ${esc(t("lms_like"))}</button>
      <button class="btn ${pr.feedback === -1 ? "bad" : "soft"} sm" data-act="lms-fb" data-id="${d.lesson.id}" data-v="-1">${icon("dislike", 16)} ${esc(t("lms_dislike"))}</button></div>` : "";
    const nav = `<div class="lm-nav">${d.prev ? `<button class="btn soft" data-act="lms-lesson" data-id="${d.prev.id}" data-replace="1">${icon("chevL", 16)} <span>${esc(t("lms_prev"))}</span></button>` : "<span></span>"}
      ${d.next ? `<button class="btn ${pr.completed || d.preview ? "primary" : "soft"}" data-act="lms-lesson" data-id="${d.next.id}" data-replace="1" ${d.next_locked && !d.preview ? 'data-state="locked"' : ""}>
        <span>${esc(t("lms_next"))}</span> ${icon(d.next_locked && !d.preview ? "lock" : "chevR", 16)}</button>` : "<span></span>"}</div>`;
    return `<div class="lm-narrow">${top}${prev}<article class="lm-lesson${protect ? " noselect" : ""}">${blocks || `<div class="card">${empty("book", "—")}</div>`}${pinned}</article>
      ${lmsPracticeCard(d)}${finish}${fbk}${nav}</div>`;
  },
};

function lmsPracticeCard(d) {
  const p = d.practice;
  if (!p.has) return "";
  const meta = [t("lms_tasks_n", { n: p.tasks }), p.pass ? t("lms_pass", { n: p.pass }) : "", p.time_min ? t("lms_time", { n: p.time_min }) : "",
    p.attempts_left !== null && p.attempts_left !== undefined ? t("lms_attempts_left", { n: p.attempts_left }) : "",
    p.deadline ? `${t("lms_deadline")} ${fmtDate(p.deadline, false)}` : ""].filter(Boolean);
  const best = p.best ? `<div class="lm-best"><span>${esc(t("lms_best"))}</span><b class="num">${p.best.percent}%</b><span class="tiny">${esc(t("lms_score", { a: p.best.score, b: p.best.max_score }))}</span>
      ${p.best.passed === true ? pill("ok", t("lms_passed")) : p.best.passed === false && p.pass ? pill("bad", t("lms_failed")) : ""}</div>` : "";
  let btn;
  if (d.preview) btn = `<div class="tiny">O'quvchi shu yerdan boshlaydi · muharrirda «Amaliyot» bo'limi</div>`;
  else if (p.active_id) btn = `<button class="btn primary block" data-act="lms-attempt" data-id="${p.active_id}">${icon("play", 18)} ${esc(t("lms_resume"))}</button>`;
  else if (p.can_start) btn = `<button class="btn primary block" data-act="lms-start" data-id="${d.lesson.id}">${icon("pen", 18)} ${esc(p.history.length ? t("lms_retry") : t("lms_start"))}</button>`;
  else btn = `<div class="tiny">${esc(p.reason || "")}</div>`;
  const hist = p.history.filter((a) => a.status !== "in_progress");
  return `<section class="card lm-pc"><div class="card-h"><b>${icon("pen", 16)} ${esc(t("lms_practice"))}</b>${pill("brand", p.mode_label ? lmsModeLabel(p.mode) : "")}</div>
    ${p.description ? `<div class="muted" style="white-space:pre-wrap">${esc(p.description)}</div>` : ""}
    <div class="tiny">${esc(t("lms_hint_" + p.mode))}</div><div class="lm-meta">${meta.map((x) => `<span>${esc(x)}</span>`).join("")}</div>${best}${btn}
    ${hist.length ? `<details class="lm-hist"><summary>${esc(t("lms_history"))} · ${hist.length}</summary>${hist.map((a, i) => `<button class="lm-hrow" data-act="lms-attempt" data-id="${a.id}">
      <span>${esc(t("lms_attempt_n", { n: hist.length - i }))}</span><span class="tiny">${esc(fmtDate(a.submitted_at || a.started_at, false))}</span>
      ${a.status === "review" ? pill("gold", t("lms_st_review")) : `<b class="num">${a.percent}%</b>`}</button>`).join("")}</details>` : ""}</section>`;
}

function lmsTocSheet(d) {
  openSheet(`<h3>${icon("list", 20)} ${esc(t("lms_contents"))}</h3><div class="tiny">${esc(d.course.title)} · ${d.percent}%</div>
    ${d.tree.filter((m) => m.lessons.length).map((m) => `<h2 class="sec">${esc(m.title)}</h2><div class="lm-ol">${m.lessons.map((l) => `<button class="lm-row ${l.state}${l.id === d.lesson.id ? " here" : ""}" data-act="lms-lesson" data-id="${l.id}" data-state="${d.preview ? "" : l.state}" data-replace="1">
      <span class="lm-dot">${lmsStateIcon(l.state)}</span><span class="grow"><span class="t">${esc(l.title)}</span></span></button>`).join("")}</div>`).join("")}`);
}

// ------------------------------------------------------------------ topshiriq kiritish (amaliyot va tezkor savol uchun umumiy)
// LT[key] = {task (javobsiz ko'rinish), ans, locked, result, save?: (key) => void}
const LT = {};
const ltDis = (s) => (s.locked ? "disabled" : "");

// «Complete the sentences: I ___ here.» — gap pastda kataklari bilan turibdi, sarlavhada takrorlanmasin
function ltTitle(x) {
  const title = x.title || "";
  if (!x.segments?.length) return title;
  const line = x.segments.map((g) => (g.t != null ? g.t : "___")).join("").trim();
  return line && title.endsWith(line) ? title.slice(0, -line.length).replace(/[:\s]+$/, "") : title;
}

function ltInput(key) {
  const s = LT[key], task = s.task, a = s.ans || {}, dis = ltDis(s);
  const sol = s.result?.solution || {}, det = s.result?.detail || {};
  switch (task.type) {
    case "single": case "multiple": {
      const multi = task.type === "multiple";
      const chosen = multi ? a.choices || [] : [a.choice];
      const right = sol.correct === undefined ? null : [].concat(sol.correct);
      return `<div class="lt-opts">${(task.options || []).map((o) => {
        const on = chosen.includes(o.id);
        const cls = right ? (right.includes(o.id) ? " right" : on ? " wrong" : "") : "";
        return `<button class="lt-opt${cls}" data-act="lt-opt" data-k="${key}" data-v="${esc(o.id)}" aria-pressed="${on}" ${dis}><span class="lt-mk ${multi ? "sq" : ""}"></span><span class="grow">${esc(o.text)}</span></button>`;
      }).join("")}</div>`;
    }
    case "true_false": {
      const right = sol.correct === undefined ? null : sol.correct;
      return `<div class="lt-tf">${[[true, t("lms_true")], [false, t("lms_false")]].map(([v, n]) => {
        const on = a.value === v;
        const cls = right === null ? "" : right === v ? " right" : on ? " wrong" : "";
        return `<button class="lt-opt${cls}" data-act="lt-tf" data-k="${key}" data-v="${v ? 1 : 0}" aria-pressed="${on}" ${dis}><span class="lt-mk"></span><span class="grow">${esc(n)}</span></button>`;
      }).join("")}</div>`;
    }
    case "short": {
      const cls = s.result ? (s.result.correct === true ? " right" : s.result.correct === false ? " wrong" : "") : "";
      return `<input class="input lt-short${cls}" data-lt="${key}" data-f="text" value="${esc(a.text || "")}" placeholder="${esc(task.placeholder || "")}" autocomplete="off" ${dis}>`;
    }
    case "fill_gaps": {
      const gaps = a.gaps || [], flags = det.gaps || [];
      const bank = task.bank ? [...new Set(task.bank)] : null;
      return `<div class="lt-gaps">${(task.segments || []).map((g) => {
        if (g.t !== undefined) return `<span>${esc(g.t)}</span>`;
        const v = gaps[g.gap] || "", cls = flags.length ? (flags[g.gap] ? " right" : " wrong") : "";
        if (bank) return `<select class="lt-gap${cls}" data-lt="${key}" data-f="gap" data-i="${g.gap}" ${dis}><option value="">…</option>${bank.map((w) => `<option${w === v ? " selected" : ""}>${esc(w)}</option>`).join("")}</select>`;
        return `<input class="lt-gap${cls}" data-lt="${key}" data-f="gap" data-i="${g.gap}" value="${esc(v)}" size="${Math.max(4, v.length + 1)}" autocomplete="off" autocapitalize="off" ${dis}>`;
      }).join("")}</div>${sol.gaps && flags.some((x) => !x) ? `<div class="lt-sol">${esc(t("lms_answer_is"))}: ${esc(sol.gaps.join(", "))}</div>` : ""}`;
    }
    case "matching": {
      const pairs = a.pairs || {}, flags = det.pairs || {};
      return `<div class="lt-match">${(task.lefts || []).map((l) => {
        const cls = Object.keys(flags).length ? (flags[l.id] ? " right" : " wrong") : "";
        const rightTxt = sol.pairs && !flags[l.id] ? (task.rights || []).find((r) => r.id === sol.pairs[l.id])?.text : "";
        return `<div class="lt-mrow${cls}"><span class="lt-ml">${esc(l.text)}</span><select class="input sm" data-lt="${key}" data-f="pair" data-i="${esc(l.id)}" ${dis}>
          <option value="">${esc(t("lms_choose"))}</option>${(task.rights || []).map((r) => `<option value="${esc(r.id)}"${pairs[l.id] === r.id ? " selected" : ""}>${esc(r.text)}</option>`).join("")}</select>
          ${rightTxt ? `<span class="lt-sol">→ ${esc(rightTxt)}</span>` : ""}</div>`;
      }).join("")}</div>`;
    }
    case "word_order": {
      const chosen = a.tokens || [], byId = Object.fromEntries((task.tokens || []).map((x) => [x.id, x.text]));
      const pool = (task.tokens || []).filter((x) => !chosen.includes(x.id));
      const cls = s.result ? (s.result.correct ? " right" : " wrong") : "";
      return `<div class="lt-built${cls}">${chosen.length ? chosen.map((id, i) => `<button class="lt-tok on" data-act="lt-untok" data-k="${key}" data-i="${i}" ${dis}>${esc(byId[id] || "")}</button>`).join("")
          : `<span class="tiny">${esc(t("lms_tap_words"))}</span>`}</div>
        <div class="lt-pool">${pool.map((x) => `<button class="lt-tok" data-act="lt-tok" data-k="${key}" data-v="${esc(x.id)}" ${dis}>${esc(x.text)}</button>`).join("")}</div>
        ${sol.sentence && !s.result.correct ? `<div class="lt-sol">${esc(t("lms_answer_is"))}: ${esc(sol.sentence)}</div>` : ""}`;
    }
    case "essay": {
      const n = (a.text || "").trim().split(/\s+/).filter(Boolean).length;
      return `<textarea class="input lt-essay" data-lt="${key}" data-f="text" rows="6" placeholder="${esc(task.placeholder || "")}" ${dis}>${esc(a.text || "")}</textarea>
        <div class="tiny" id="ltw-n-${key}">${esc(t("lms_words", { n }))}${task.min_words ? " · " + esc(t("lms_min_words", { n: task.min_words })) : ""}</div>
        ${task.allow_file ? ltFileUi(key, "*/*") : ""}`;
    }
    case "speaking":
      return `${task.sample_text ? `<div class="lt-sample"><div class="tiny">${esc(t("lms_sample"))}</div>${esc(task.sample_text)}</div>` : ""}<div class="lt-rec" id="ltr-${key}">${ltRecUi(key)}</div>`;
    default: return "";
  }
}

// Fayl biriktirish (yozma javob) — saqlangan bo'lsa tinglash/ko'rish
function ltFileUi(key, accept) {
  const s = LT[key];
  return `<div class="lt-file">${s.has_file ? `<button class="btn plain sm" data-act="lt-play" data-k="${key}">${icon("file", 15)} ${esc(t("lms_saved_file"))}</button>` : ""}
    ${s.locked ? "" : `<label class="btn soft sm">${icon("upload", 15)} ${esc(t("lms_attach"))}<input type="file" hidden accept="${accept}" data-change="lt-file" data-k="${key}"></label>`}</div>`;
}

// Ovozli javob: brauzerda yozish → darhol serverga; avvalgi yozuvni tinglash
function ltRecUi(key) {
  const s = LT[key], r = s.rec;
  if (r?.state === "rec") return `<button class="btn bad" data-act="lt-rec-stop" data-k="${key}">${icon("stop", 18)} ${esc(t("lms_rec_stop"))} <b class="num" data-since="${r.since}">00:00</b></button>
    <span class="tiny">max ${s.task.max_seconds || 120} s</span>`;
  if (r?.state === "up") return `<span class="tiny">${esc(t("lms_uploading"))}</span>`;
  const audio = r?.url ? `<audio controls src="${r.url}"></audio>` : s.has_file ? `<button class="btn plain sm" data-act="lt-play" data-k="${key}">${icon("play", 15)} ${esc(t("lms_listen"))}</button>` : "";
  if (s.locked) return audio || `<span class="tiny">—</span>`;
  return `${audio}<div class="btns tight"><button class="btn ${s.has_file ? "soft" : "primary"}" data-act="lt-rec" data-k="${key}">${icon(s.has_file ? "refresh" : "mic", 18)} ${esc(t(s.has_file ? "lms_rec_again" : "lms_rec"))}</button>
    <label class="btn plain sm">${icon("upload", 15)} ${esc(t("lms_attach"))}<input type="file" hidden accept="audio/*" data-change="lt-file" data-k="${key}"></label></div>
    ${s.has_file ? `<div class="tiny">${icon("check", 12)} ${esc(t("lms_rec_saved"))}</div>` : ""}`;
}

function ltResult(key) {
  const s = LT[key], r = s.result;
  if (!r) return "";
  const sol = r.solution || {};
  const st = r.pending ? ["gold", t("lms_in_review")] : r.correct === true ? ["ok", t("lms_correct")] : r.correct === false && r.score > 0 ? ["gold", t("lms_partly")]
    : r.correct === false ? ["bad", t("lms_wrong")] : null;
  const typ = s.task.type;
  let ans = "";
  if (typ === "short" && sol.accepted && r.correct !== true) ans = sol.accepted.join(" / ");
  return `<div class="lt-res ${st ? st[0] : ""}">${st ? `<b>${icon(st[0] === "ok" ? "check" : st[0] === "bad" ? "x" : "clock", 15)} ${esc(st[1])}</b>` : ""}
    ${r.max !== undefined && r.score !== undefined && !r.pending ? `<span class="num tiny">${esc(t("lms_score", { a: +(+r.score).toFixed(2), b: r.max }))}</span>` : ""}
    ${ans ? `<div>${esc(t("lms_answer_is"))}: <b>${esc(ans)}</b></div>` : ""}
    ${sol.explanation ? `<div class="lt-exp"><b>${esc(t("lms_explanation"))}:</b> ${esc(sol.explanation)}</div>` : ""}
    ${r.comment ? `<div class="lt-exp"><b>${esc(t("lms_comment"))}:</b> ${esc(r.comment)}</div>` : ""}</div>`;
}

function ltRedraw(key) {
  const box = $("#lt-" + key);
  if (box) box.innerHTML = ltInput(key);
}
function ltChanged(key) {
  const s = LT[key];
  if (s?.save) s.save(key);
}

// Kiritish hodisalari: matn, bo'sh joy, moslashtirish
function ltOnInput(el, final) {
  const key = el.dataset.lt, s = LT[key];
  if (!s || s.locked) return;
  const a = (s.ans = s.ans || {});
  if (el.dataset.f === "text") {
    a.text = el.value;
    if (s.task.type === "essay") {
      const n = el.value.trim().split(/\s+/).filter(Boolean).length, box = $("#ltw-n-" + key);
      if (box) box.textContent = t("lms_words", { n }) + (s.task.min_words ? " · " + t("lms_min_words", { n: s.task.min_words }) : "");
    }
  } else if (el.dataset.f === "gap") {
    a.gaps = a.gaps || [];
    a.gaps[+el.dataset.i] = el.value;
    for (let i = 0; i < a.gaps.length; i++) if (a.gaps[i] === undefined) a.gaps[i] = "";
    if (el.tagName === "INPUT") el.size = Math.max(4, el.value.length + 1);
  } else if (el.dataset.f === "pair") {
    a.pairs = a.pairs || {};
    if (el.value) a.pairs[el.dataset.i] = el.value; else delete a.pairs[el.dataset.i];
  }
  if (final || el.tagName === "SELECT") ltChanged(key);
  else { clearTimeout(s.timer); s.timer = setTimeout(() => ltChanged(key), 900); }
}
document.addEventListener("input", (e) => { if (e.target.dataset?.lt) ltOnInput(e.target, false); });
document.addEventListener("change", (e) => { if (e.target.dataset?.lt) ltOnInput(e.target, true); });

// ------------------------------------------------------------------ amaliyot (urinish): o'quvchi bajaradi; xodim — ko'radi
SCREENS.lms_attempt = {
  load: () => api(`lms/attempts/${S.lms.p.attempt}`),
  head: (d) => {
    const ok = d && !(d instanceof Error);
    const timer = ok && d.attempt.status === "in_progress" && d.attempt.deadline_at
      ? `<span class="lt-timer" title="${esc(t("lms_time_left"))}">${icon("clock", 15)} <b class="num" data-until="${lmsLocalDeadline(d)}">--:--</b></span>` : "";
    return lmsHead(ok ? `${t("lms_practice")} · ${lmsModeLabel(d.practice.mode)}` : t("lms_practice"), ok ? d.lesson.title : "", timer);
  },
  view: (d) => lmsAttemptView(d),
};
// Server va telefon soati farqini hisobga olib — taymer to'g'ri tugashi uchun
function lmsLocalDeadline(d) {
  const skew = d.server_time ? new Date(d.server_time).getTime() - (d._loaded || Date.now()) : 0;
  return new Date(new Date(d.attempt.deadline_at).getTime() - skew).toISOString();
}

function lmsAttemptView(d) {
  d._loaded = d._loaded || Date.now();
  const a = d.attempt, live = a.status === "in_progress", mine = lmsStudent();
  const learning = d.practice.mode === "learning";
  d.tasks.forEach((x) => {
    const key = "a" + x.id, old = LT[key];
    LT[key] = { task: x, ans: old && old.aid === a.id && live ? old.ans : x.answer || {}, locked: x.locked || !mine, result: x.result || null,
      has_file: x.has_file, answer_id: x.answer_id, aid: a.id, rec: old?.aid === a.id ? old.rec : null, save: live && mine ? lmsSaveAnswer : null };
  });
  const answered = d.tasks.filter((x) => lmsAnswered(LT["a" + x.id])).length;
  let head = "";
  if (!live) {
    const review = a.status === "review";
    const ok = a.passed === true, bad = a.passed === false && d.practice.pass;
    head = `<section class="card lm-sum ${review ? "gold" : ok ? "ok" : bad ? "bad" : ""}"><div class="row">${ring(Math.round(a.percent), 100, review ? "var(--gold)" : ok ? "var(--ok)" : bad ? "var(--bad)" : "var(--brand)")}
      <div class="grow"><b>${esc(t("lms_result"))}: ${a.percent}%</b><div class="tiny">${esc(t("lms_score", { a: a.score, b: a.max_score }))}${a.submitted_at ? " · " + esc(fmtDate(a.submitted_at, false)) + " " + fmtTime(a.submitted_at) : ""}</div>
      ${review ? `<div class="tiny c-warn">${esc(t("lms_in_review"))}</div>` : ok ? pill("ok", t("lms_passed")) : bad ? pill("bad", t("lms_failed")) : ""}</div></div>
      <button class="btn soft sm" data-act="lms-back">${icon("chevL", 15)} ${esc(t("lms_to_lesson"))}</button></section>`;
  } else {
    head = `${d.practice.description ? `<div class="card flat" style="white-space:pre-wrap">${esc(d.practice.description)}</div>` : ""}
      <div class="lt-top"><span class="tiny">${esc(t("lms_hint_" + d.practice.mode))}</span><span class="tiny num" id="lt-count">${esc(t("lms_answered", { a: answered, b: d.tasks.length }))}</span></div>`;
  }
  const seq = live && d.practice.display === "sequential" && d.tasks.length > 1;
  const step = Math.min(S.lms.p.step || 0, d.tasks.length - 1);
  const list = d.tasks.map((x, i) => (seq && i !== step ? "" : lmsTaskCard(x, i, d.tasks.length, live, learning))).join("");
  const dots = seq ? `<div class="lt-dots">${d.tasks.map((x, i) => `<button class="${i === step ? "on" : ""}${lmsAnswered(LT["a" + x.id]) ? " done" : ""}" data-act="lt-step" data-i="${i}" aria-label="${i + 1}">${i + 1}</button>`).join("")}</div>` : "";
  const stepNav = seq ? `<div class="lm-nav"><button class="btn soft" data-act="lt-step" data-i="${step - 1}" ${step ? "" : "disabled"}>${icon("chevL", 16)} ${esc(t("lms_prev"))}</button>
      ${step < d.tasks.length - 1 ? `<button class="btn soft" data-act="lt-step" data-i="${step + 1}">${esc(t("lms_next"))} ${icon("chevR", 16)}</button>` : "<span></span>"}</div>` : "";
  const submit = live && mine && (!seq || step === d.tasks.length - 1)
    ? `<button class="btn primary block" data-act="lt-submit" data-id="${a.id}">${icon("send", 18)} ${esc(t("lms_submit"))}</button>` : "";
  return `<div class="lm-narrow">${head}${dots}<div class="cards">${list}</div>${stepNav}${submit}</div>`;
}

function lmsTaskCard(x, i, n, live, learning) {
  const key = "a" + x.id, s = LT[key];
  const canCheck = live && learning && !s.locked && !["essay", "speaking"].includes(x.type) && lmsStudent();
  return `<section class="card lt-card" id="ltw-${key}"><div class="lt-h"><span class="lt-n">${i + 1}</span><span class="tiny">${esc(x.label)} · ${esc(t("lms_pts", { n: x.points }))}</span></div>
    ${ltTitle(x) ? `<div class="lt-q">${esc(ltTitle(x))}</div>` : ""}${x.media ? lmsTaskMedia(x.media) : ""}
    <div class="lt-in" id="lt-${key}">${ltInput(key)}</div>
    <div id="ltres-${key}">${ltResult(key)}</div>
    ${canCheck ? `<button class="btn soft sm" data-act="lt-check" data-k="${key}">${icon("check", 15)} ${esc(t("lms_check"))}</button>` : ""}</section>`;
}
function lmsTaskMedia(m) {
  if (m.type === "image" && m.url) return `<button class="mv-imgbtn lt-img" data-act="mat-zoom" data-src="${esc(m.url)}"><img class="mv-img" src="${esc(m.url)}" alt=""></button>`;
  if (m.type === "audio" && m.url) return `<audio class="lt-audio" controls preload="metadata" src="${esc(m.url)}"></audio>`;
  if (m.type === "video" && m.url) return `<video class="mv-video" controls playsinline preload="metadata" src="${esc(m.url)}"></video>`;
  return lmsFileRow(m);
}

function lmsAnswered(s) {
  if (!s) return false;
  const a = s.ans || {};
  switch (s.task.type) {
    case "single": return !!a.choice;
    case "multiple": return !!(a.choices || []).length;
    case "true_false": return typeof a.value === "boolean";
    case "short": case "essay": return !!(a.text || "").trim() || !!s.has_file;
    case "fill_gaps": return (a.gaps || []).some((g) => String(g || "").trim());
    case "matching": return !!Object.keys(a.pairs || {}).length;
    case "word_order": return !!(a.tokens || []).length;
    case "speaking": return !!s.has_file;
    default: return false;
  }
}
function lmsCountAnswered() {
  const d = S.data.lms_attempt, box = $("#lt-count");
  if (!d || !box || d instanceof Error) return;
  box.textContent = t("lms_answered", { a: d.tasks.filter((x) => lmsAnswered(LT["a" + x.id])).length, b: d.tasks.length });
  const dot = document.querySelectorAll(".lt-dots button");
  dot.forEach((b, i) => b.classList.toggle("done", lmsAnswered(LT["a" + d.tasks[i]?.id])));
}

// Javob o'zgarishi bilan serverga saqlanadi (internet uzilsa — keyingi o'zgarishda yana)
async function lmsSaveAnswer(key) {
  const s = LT[key];
  lmsCountAnswered();
  if (!s?.aid || s.locked) return;
  try { await api(`lms/attempts/${s.aid}/answer/${s.task.id}`, { method: "POST", body: { answer: s.ans || {} } }); }
  catch (e) {
    if (e.status === 400 || e.status === 403) { toast(e.message, "bad"); if (/vaqt|tugagan|yakun/i.test(e.message)) load("lms_attempt", true); }
  }
}

async function lmsUploadAnswer(key, blob, name) {
  const s = LT[key];
  const fd = new FormData();
  fd.append("file", blob, name);
  if (s.rec) s.rec.state = "up";
  if (s.task.type === "speaking") { const box = $("#ltr-" + key); if (box) box.innerHTML = ltRecUi(key); }
  try {
    const r = await upload(`lms/attempts/${s.aid}/file/${s.task.id}`, fd);
    s.has_file = true;
    s.answer_id = r.answer_id;
    if (s.rec) s.rec.state = "done";
    toast(t("lms_rec_saved"), "ok");
  } catch (e) {
    if (s.rec) s.rec.state = s.rec.url ? "done" : null;
    toast(e.message || "Xatolik", "bad");
  }
  if (s.task.type === "speaking") { const box = $("#ltr-" + key); if (box) box.innerHTML = ltRecUi(key); } else ltRedraw(key);
  lmsCountAnswered();
}

async function ltRecStart(key) {
  const s = LT[key];
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"].find((m) => window.MediaRecorder?.isTypeSupported?.(m)) || "";
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks = [];
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((tr) => tr.stop());
      clearTimeout(s.rec?.limit);
      const type = rec.mimeType || "audio/webm";
      const blob = new Blob(chunks, { type });
      s.rec = { state: "done", url: URL.createObjectURL(blob) };
      lmsUploadAnswer(key, blob, "ovoz." + (type.includes("mp4") ? "m4a" : type.includes("ogg") ? "ogg" : "webm"));
    };
    rec.start();
    s.rec = { state: "rec", rec, since: new Date().toISOString(), limit: setTimeout(() => rec.state === "recording" && rec.stop(), (s.task.max_seconds || 120) * 1000) };
    const box = $("#ltr-" + key);
    if (box) box.innerHTML = ltRecUi(key);
    tick();
    haptic("medium");
  } catch (_) {
    toast(t("lms_mic"), "bad");
  }
}

// Vaqt tugasa — javoblar o'zi topshiriladi (server ham muddatdan keyin qabul qilmaydi)
setInterval(() => {
  const d = S.data.lms_attempt;
  if (S.tab !== "lms_attempt" || !d || d instanceof Error || d.attempt.status !== "in_progress" || !d.attempt.deadline_at || !lmsStudent()) return;
  if (new Date(lmsLocalDeadline(d)).getTime() > Date.now() - 1500 || S.lms.autoSent === d.attempt.id) return;
  S.lms.autoSent = d.attempt.id;
  api(`lms/attempts/${d.attempt.id}/submit`, { method: "POST", body: {} }).catch(() => {}).finally(() => { toast(t("lms_time_up")); load("lms_attempt", true); });
}, 1000);

// ------------------------------------------------------------------ xodimlar: kurslar ro'yxati
SCREENS.lms = {
  load: () => api("lms/home"),
  prime: (d) => (d.can_edit ? { act: "lms-new", label: "Yangi kurs" } : null),
  view(d) {
    const k = d.kpi;
    const kp = !k ? !d.expert ? "" : `<div class="note">${icon("grad", 18)}<span><b>Kurs eksperti</b> — sizga biriktirilgan kurslar.
      Modul, dars, bloklar va amaliyot topshiriqlarini yaratasiz va tahrirlaysiz. Kurs sozlamalari, o'quvchilar va o'chirish — rahbariyatda.</span></div>` : `<div class="kpis lm-kpis">${kpi("O'qiyotganlar", k.learners, `${k.active_7d} ta 7 kunda faol`)}${kpi("Tugatilgan darslar", k.lessons_done, lmsDelta(k.lessons_delta), "Oxirgi 30 kun")}
      ${kpi("Topshirilgan amaliyot", k.submitted, lmsDelta(k.submitted_delta))}${kpi("O'rtacha natija", k.avg_percent + "%")}
      <button class="kpi lm-kpi-btn" data-act="tab" data-tab="lms_review"><span class="k">Tekshiruv kutmoqda</span><span class="v${k.oldest_wait_h > 24 ? " c-bad" : ""}">${k.waiting}</span>
        <span class="d">${k.waiting ? `eng eskisi ${k.oldest_wait_h} soat` : "hammasi tekshirilgan"}</span></button>
      ${kpi("Tekshirish tezligi", k.review_avg_h ? k.review_avg_h + " soat" : "—", k.review_24h_pct !== null && k.review_24h_pct !== undefined ? `${k.review_24h_pct}% — 24 soat ichida` : "")}</div>`;
    const f = S.filter.lmsSt || "all";
    const cnt = (s) => d.courses.filter((c) => s === "all" || c.status === s).length;
    const chips = `<div class="filters"><div class="chips">${[["all", "Hammasi"], ["published", "E'lon qilingan"], ["draft", "Qoralama"], ...(d.can_edit ? [["archived", "Arxiv"]] : [])]
      .map(([v, n]) => `<button class="chip" data-act="filter" data-k="lmsSt" data-v="${v}" aria-pressed="${f === v}">${n}<span class="n">${cnt(v)}</span></button>`).join("")}</div>
      ${d.can_edit || d.can_import ? `<span class="grow"></span>` : ""}${d.can_import ? `<button class="btn soft sm" data-act="lms-exode">${icon("download", 15)} Exode'dan ko'chirish</button>` : ""}${d.can_edit ? `<label class="btn plain sm">${icon("upload", 15)} JSON import<input type="file" hidden accept=".json,application/json" data-change="lms-import"></label>` : ""}</div>`;
    const list = d.courses.filter((c) => f === "all" || c.status === f);
    const intro = !d.courses.length ? `<div class="card">${empty("grad", d.expert ? "Sizga hali kurs biriktirilmagan" : "Kurs yo'q", d.expert ? "Rahbariyat Xodimlar bo'limida sizga kurs biriktiradi" : d.can_edit ? "«Yangi kurs» bilan boshlang: modul → dars → bloklar va amaliyot" : "Rahbariyat kurs yaratganda shu yerda chiqadi")}</div>` : "";
    return `${kp}${chips}${intro}<div class="lm-grid">${list.map((c) => `<button class="lm-course" data-act="lms-course" data-id="${c.id}" style="--cc:${esc(c.color)}">
      <span class="lm-cover"><span>${icon("grad", 22)}</span>${lmsStatus(c.status)}</span>
      <span class="lm-cb"><b>${esc(c.title)}</b>${c.short ? `<span class="tiny">${esc(c.short)}</span>` : ""}
      <span class="lm-cm"><span>${icon("layers", 13)} ${c.modules} modul</span><span>${icon("book", 13)} ${c.published_lessons}/${c.lessons} dars</span><span>${icon("users", 13)} ${c.learners}</span>
      ${c.waiting ? `<span class="c-warn">${icon("clock", 13)} ${c.waiting}</span>` : ""}</span></span></button>`).join("")}</div>
      ${S.me.user.role === "teacher" || can("materials.view") || added("exercises.view", "exercises.edit") ? `<div class="tiny lm-legacy">Mashq va materiallar endi kurslar ichida yaratiladi (dars bloklari, amaliyot, «Kutubxona»).
        Avval alohida berilgan mashq va materiallar saqlanib qolgan: <button class="lnk" data-act="tab" data-tab="study">eski «Mashq va materiallar»</button></div>` : ""}`;
  },
};
const lmsDelta = (v) => (v === null || v === undefined ? "" : `<span class="${v >= 0 ? "up" : "down"}">${v >= 0 ? "+" : ""}${v}%</span> oldingi davrga`);

// ------------------------------------------------------------------ xodimlar: kurs ichida — bo'limlar
const LMS_CTABS = [["structure", "Tuzilma", "layers"], ["settings", "Sozlamalar", "cog"], ["groups", "Guruhlar", "users"], ["students", "O'quvchilar", "user"], ["stats", "Statistika", "chart"]];
function lmsCourseStaff(d) {
  const see = { settings: d.can_manage, groups: d.can_enroll, students: d.can_stats || d.can_enroll, stats: d.can_stats };
  const tabs = LMS_CTABS.filter(([k]) => see[k] !== false);
  const cur = tabs.some(([k]) => k === S.filter.lmsC) ? S.filter.lmsC : "structure";
  const bar = `<div class="tabs">${tabs.map(([k, n, ic]) => `<button data-act="lms-ctab" data-v="${k}" aria-pressed="${cur === k}">${icon(ic, 15)} ${n}</button>`).join("")}</div>`;
  let body = "";
  if (cur === "structure") body = lmsStructure(d);
  else if (cur === "settings") body = lmsSettings(d);
  else if (cur === "groups") body = lmsGroups(d);
  else {  // oldingi javob xotirada bo'lsa — darhol (oyna o'lchami o'zgarganda qayta yuklanmaydi)
    const sub = S.lmsSub;
    body = sub && sub.key === lmsSubKey(d) ? `<div id="lm-sub" data-loaded="1">${cur === "students" ? lmsStudentsView(d, sub.r) : lmsCourseStats(d, sub.r)}</div>`
      : `<div id="lm-sub">${skeleton()}</div>`;
  }
  return bar + body;
}
const lmsSubKey = (d) => `${S.filter.lmsC}:${d.course.id}:${S.filter.lmsG || ""}:${S.filter.lmsQ || ""}`;
// O'quvchilar va statistika — alohida so'rov (kurs ochilganda emas, bo'lim tanlanganda)
async function lmsSubLoad() {
  const d = S.data.lms_course;
  const cur = S.filter.lmsC;
  if (S.tab !== "lms_course" || !d || d instanceof Error || !["students", "stats"].includes(cur)) return;
  if (!$("#lm-sub")) return;
  const key = lmsSubKey(d);
  let html;
  try {
    const g = S.filter.lmsG || "", q = S.filter.lmsQ || "";
    const r = await api(cur === "students" ? `lms/courses/${d.course.id}/students?group=${g}&q=${encodeURIComponent(q)}` : `lms/courses/${d.course.id}/stats`);
    S.lmsSub = { key, r };
    html = cur === "students" ? lmsStudentsView(d, r) : lmsCourseStats(d, r);
  } catch (e) { html = `<div class="card">${empty("alert", e.message)}</div>`; }
  const box = $("#lm-sub");  // kutish paytida ekran qayta chizilgan bo'lishi mumkin
  if (!box || S.tab !== "lms_course" || S.data.lms_course !== d || lmsSubKey(d) !== key) return;
  box.innerHTML = html;
  box.dataset.loaded = "1";
  hydrate(box);
}

// ---- Tuzilma: modullar va darslar (sudrab tashlash — kompyuterda; tugmalar bilan — hamma joyda)
function lmsStructure(d) {
  const ed = d.can_edit;
  const mods = d.tree;
  const lrow = (l, i, m, mi) => `<div class="lm-lr" ${ed && S.wide ? `draggable="true" data-drag="lesson" data-id="${l.id}"` : ""} data-lid="${l.id}">
      ${ed && S.wide ? `<span class="lm-grip" title="Sudrab ko'chiring">${icon("grip", 16)}</span>` : ""}${/^\d+(\.\d+)*[.)]?\s/.test(l.title) ? "" : `<span class="lm-num num">${mi + 1}.${i + 1}</span>`}
      <button class="lm-lt" data-act="${ed ? "lms-edit" : "lms-lesson"}" data-id="${l.id}"><span class="t">${esc(l.title)}</span>
        <span class="s">${l.blocks} blok${l.tasks ? ` · ${l.tasks} topshiriq` : ""}${l.practice ? ` · ${esc(lmsModeLabel(l.mode))}` : ""}</span></button>
      ${l.status === "published" ? pill("ok", "E'lon") : pill("grey", "Qoralama")}
      <div class="lm-acts">${ed ? `<button class="icon-btn sm" data-act="lms-lmove" data-id="${l.id}" data-d="-1" title="Yuqoriga" ${i === 0 && mi === 0 ? "disabled" : ""}>${icon("up", 16)}</button>
        <button class="icon-btn sm" data-act="lms-lmove" data-id="${l.id}" data-d="1" title="Pastga" ${i === m.lessons.length - 1 && mi === mods.length - 1 ? "disabled" : ""}>${icon("down", 16)}</button>` : ""}
        <button class="icon-btn sm" data-act="lms-lesson" data-id="${l.id}" title="O'quvchi ko'zi bilan">${icon("eye", 16)}</button>
        ${ed ? `<button class="icon-btn sm" data-act="lms-lmenu" data-id="${l.id}" title="Amallar">${icon("dots", 16)}</button>` : ""}</div></div>`;
  const mcard = (m, mi) => `<section class="card lm-mod" data-mid="${m.id}" ${ed && S.wide ? 'data-drop="module"' : ""}>
      <div class="lm-mh">${ed ? `<div class="lm-acts"><button class="icon-btn sm" data-act="lms-mmove" data-id="${m.id}" data-d="-1" ${mi === 0 ? "disabled" : ""} title="Modulni yuqoriga">${icon("up", 16)}</button>
        <button class="icon-btn sm" data-act="lms-mmove" data-id="${m.id}" data-d="1" ${mi === mods.length - 1 ? "disabled" : ""} title="Modulni pastga">${icon("down", 16)}</button></div>` : ""}
        <div class="grow"><b>${esc(m.title)}</b><div class="tiny">${m.lessons.length} dars</div></div>
        ${m.status === "published" ? "" : pill("grey", "Yashirin")}
        ${ed ? `<button class="icon-btn sm" data-act="lms-mmenu" data-id="${m.id}" title="Modul amallari">${icon("dots", 16)}</button>` : ""}</div>
      <div class="lm-lessons">${m.lessons.map((l, i) => lrow(l, i, m, mi)).join("") || `<div class="tiny lm-empty">Bu modulda dars yo'q</div>`}</div>
      ${ed ? `<button class="btn ghost sm lm-add" data-act="lms-lnew" data-id="${m.id}">${icon("plus", 15)} Dars qo'shish</button>` : ""}</section>`;
  const intro = ed ? `<div class="note">${icon("layers", 18)}<span>Kurs → modul → dars. Darsni bosing — muharrir ochiladi (bloklar va amaliyot).
      ${S.wide ? "Darslarni sichqoncha bilan sudrab boshqa joyga yoki modulga ko'chirish mumkin." : "Tartibni ↑ ↓ tugmalari bilan o'zgartiring."} Dars o'quvchiga «E'lon» holatida va modul yashirin bo'lmaganda ko'rinadi.</span></div>` : "";
  return `${intro}${mods.map(mcard).join("")}${ed ? `<button class="btn soft block" data-act="lms-mnew">${icon("plus", 18)} Modul qo'shish</button>` : ""}`;
}

function lmsLayout(tree) { return tree.map((m) => ({ id: m.id, lessons: m.lessons.map((l) => l.id) })); }
async function lmsSaveLayout(tree) {
  const d = S.data.lms_course;
  render();
  if (!(await run(() => api(`lms/courses/${d.course.id}/reorder`, { method: "POST", body: { layout: lmsLayout(tree) } })))) load("lms_course", true);
}
function lmsMoveLesson(id, dir) {
  const tree = S.data.lms_course.tree;
  const flat = tree.flatMap((m, mi) => m.lessons.map((l, li) => ({ m: mi, l: li, id: l.id })));
  const pos = flat.findIndex((x) => x.id === id);
  if (pos < 0) return;
  const { m, l } = flat[pos];
  const lesson = tree[m].lessons[l];
  if (dir < 0) {
    if (l > 0) { tree[m].lessons.splice(l, 1); tree[m].lessons.splice(l - 1, 0, lesson); }
    else if (m > 0) { tree[m].lessons.splice(l, 1); tree[m - 1].lessons.push(lesson); }
  } else if (l < tree[m].lessons.length - 1) { tree[m].lessons.splice(l, 1); tree[m].lessons.splice(l + 1, 0, lesson); }
  else if (m < tree.length - 1) { tree[m].lessons.splice(l, 1); tree[m + 1].lessons.unshift(lesson); }
  lmsSaveLayout(tree);
}

// Sudrab tashlash (kompyuter): dars → boshqa dars ustiga (oldiga) yoki modul bo'sh joyiga (oxiriga)
document.addEventListener("dragstart", (e) => {
  const el = e.target.closest?.("[data-drag]");
  if (!el) return;
  S.lms.drag = { kind: el.dataset.drag, id: +el.dataset.id };
  e.dataTransfer.effectAllowed = "move";
  try { e.dataTransfer.setData("text/plain", el.dataset.id); } catch (_) { /* */ }
  el.classList.add("dragging");
});
document.addEventListener("dragend", (e) => { e.target.closest?.("[data-drag]")?.classList.remove("dragging"); document.querySelectorAll(".drop-over").forEach((x) => x.classList.remove("drop-over")); });
document.addEventListener("dragover", (e) => {
  if (!S.lms.drag) return;
  const tgt = e.target.closest?.(S.lms.drag.kind === "lesson" ? "[data-lid], [data-drop='module']" : "[data-bid]");
  if (!tgt) return;
  e.preventDefault();
  document.querySelectorAll(".drop-over").forEach((x) => x !== tgt && x.classList.remove("drop-over"));
  tgt.classList.add("drop-over");
});
document.addEventListener("drop", (e) => {
  const dr = S.lms.drag;
  S.lms.drag = null;
  if (!dr) return;
  document.querySelectorAll(".drop-over").forEach((x) => x.classList.remove("drop-over"));
  if (dr.kind === "lesson" && S.tab === "lms_course") {
    const tree = S.data.lms_course.tree;
    const row = e.target.closest("[data-lid]"), mod = e.target.closest("[data-mid]");
    if (!mod) return;
    e.preventDefault();
    let lesson = null;
    tree.forEach((m) => { const i = m.lessons.findIndex((l) => l.id === dr.id); if (i >= 0) lesson = m.lessons.splice(i, 1)[0]; });
    if (!lesson) return;
    const tm = tree.find((m) => m.id === +mod.dataset.mid);
    const at = row ? tm.lessons.findIndex((l) => l.id === +row.dataset.lid) : -1;
    if (at >= 0 && +row.dataset.lid !== dr.id) tm.lessons.splice(at, 0, lesson); else tm.lessons.push(lesson);
    lmsSaveLayout(tree);
  } else if (dr.kind === "block" && S.tab === "lms_edit") {
    const row = e.target.closest("[data-bid]");
    if (!row) return;
    e.preventDefault();
    const d = S.data.lms_edit, from = d.blocks.findIndex((b) => b.id === dr.id), to = d.blocks.findIndex((b) => b.id === +row.dataset.bid);
    if (from < 0 || to < 0 || from === to) return;
    const [b] = d.blocks.splice(from, 1);
    d.blocks.splice(to, 0, b);
    lmsSaveBlockOrder();
  }
});

// ---- Sozlamalar
function lmsSettings(d) {
  const c = d.course, m = d.meta;
  const chk = (k, label, hint = "") => `<label class="check"><input type="checkbox" name="${k}" ${c[k] ? "checked" : ""}><span>${label}${hint ? `<span class="tiny" style="display:block">${hint}</span>` : ""}</span></label>`;
  return `<form class="card lm-form" id="lm-cset" onsubmit="return false">
    <div class="field"><label>Kurs nomi</label><input class="input" name="title" value="${esc(c.title)}" maxlength="200"></div>
    <div class="field"><label>Qisqa tavsif (kartada)</label><input class="input" name="short" value="${esc(c.short)}" maxlength="500"></div>
    <div class="grid2"><div class="field"><label>Daraja</label><input class="input" name="level" value="${esc(c.level)}" placeholder="A1, Beginner…" maxlength="40"></div>
      <div class="field"><label>Holati</label><select class="input" name="status">${Object.entries(LMS_STATUS).map(([k, v]) => `<option value="${k}"${c.status === k ? " selected" : ""}>${v[0]}</option>`).join("")}</select></div></div>
    <div class="field"><label>Rang</label><div class="lm-colors">${m.colors.map((x) => `<label><input type="radio" name="color" value="${x}" ${c.color === x ? "checked" : ""}><i style="background:${x}"></i></label>`).join("")}</div></div>
    <div class="field"><label>Kurs haqida (o'quvchi kurs sahifasida ko'radi)</label>${lmsRte("lm-cdesc", c.description)}</div>
    <h2 class="sec">Kirish</h2>
    <div class="field"><label>Platformadagi kurs</label><select class="input" name="platform_course_id"><option value="">— har qanday kurs —</option>${m.platform_courses.map((p) => `<option value="${p.id}"${c.platform_course_id === p.id ? " selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>
    ${chk("auto_access", "Faol o'quvchilarga avtomatik ochilsin", "Shu platforma kursida o'qiyotgan (faol, freeze, rozi bo'lgan) o'quvchilar qo'shimcha qo'shilmasdan ko'radi. O'chirilsa — faqat «O'quvchilar» bo'limida qo'shilganlar.")}
    ${chk("free_navigation", "Erkin harakat", "Yoqilmasa darslar ketma-ket ochiladi: oldingisi tugamaguncha keyingisi yopiq")}
    ${chk("protect_copy", "Matnni nusxalashdan himoya", "Darsdagi matnni belgilab nusxalab bo'lmaydi")}
    <div class="field"><label>Telegram guruh havolasi (kurs uchun umumiy)</label><input class="input" name="chat_url" value="${esc(c.chat_url)}" placeholder="https://t.me/…"></div>
    <h2 class="sec">Rag'bat</h2>
    ${chk("gamification", "Yulduzlar va reyting")}
    <div class="grid2"><div class="field"><label>Har bir dars uchun yulduz</label><input class="input" type="number" min="0" max="1000" name="stars_per_lesson" value="${c.stars_per_lesson}"></div>
      <div class="field"><label>Amaliyotdagi 1 ball uchun</label><input class="input" type="number" min="0" max="100" name="stars_per_point" value="${c.stars_per_point}"></div></div>
    ${chk("certificate_enabled", "Kurs tugaganda sertifikat", "Hamma darslar tugatilsa va o'rtacha natija chegaradan yuqori bo'lsa — avtomatik beriladi, tekshirish havolasi bilan")}
    <div class="field"><label>Sertifikat uchun o'rtacha natija, %</label><input class="input" type="number" min="0" max="100" name="certificate_min_score" value="${c.certificate_min_score}"></div>
    <button class="btn primary block" data-act="lms-cset">${icon("check", 18)} Saqlash</button></form>`;
}
function lmsFormData(form) {
  const out = {};
  form.querySelectorAll("input[name], select[name], textarea[name]").forEach((el) => {
    if (el.type === "checkbox") out[el.name] = el.checked;
    else if (el.type === "radio") { if (el.checked) out[el.name] = el.value; }
    else if (el.type === "number") out[el.name] = el.value === "" ? null : +el.value;
    else out[el.name] = el.value;
  });
  return out;
}

// ---- Guruhlar: kurator (tekshiruvchi o'qituvchi), Telegram chat, kirish muddati
function lmsGroups(d) {
  return `<div class="note">${icon("users", 18)}<span>Guruh — o'quvchilar to'plami: kurator (shu guruh ishlarini tekshiradi va bildirishnoma oladi), Telegram chati va kirish muddati. O'quvchini guruhga «O'quvchilar» bo'limida qo'shasiz.</span></div>
    ${d.groups.length ? `<div class="card"><div class="list">${d.groups.map((g) => `<div class="item"><span class="ic lm-ic brand">${icon("users", 16)}</span>
      <div class="grow"><div class="t">${esc(g.title)}</div><div class="s">${esc([g.curator ? "kurator: " + g.curator : "kurator yo'q", `${g.members} o'quvchi`, g.access_days ? `${g.access_days} kun kirish` : "muddatsiz"].join(" · "))}</div>
      ${g.chat_url ? `<div class="s">${icon("send", 12)} ${esc(g.chat_url)}</div>` : ""}</div>
      <div class="btns nowrap"><button class="btn soft sm" data-act="lms-group" data-id="${g.id}">${icon("pen", 15)}</button><button class="btn bad sm" data-act="lms-gdel" data-id="${g.id}">${icon("trash", 15)}</button></div></div>`).join("")}</div></div>`
      : `<div class="card">${empty("users", "Guruh yo'q", "Guruhsiz ham ishlaydi: o'quvchini to'g'ridan-to'g'ri kursga qo'shish mumkin")}</div>`}
    <button class="btn soft block" data-act="lms-group">${icon("plus", 18)} Guruh qo'shish</button>`;
}
function lmsGroupSheet(id) {
  const d = S.data.lms_course, g = d.groups.find((x) => x.id === id) || { title: "", curator_id: null, chat_url: "", access_days: null };
  openSheet(`<h3>${id ? "Guruhni tahrirlash" : "Yangi guruh"}</h3><form id="lm-gform" class="lm-form" onsubmit="return false">
    <div class="field"><label>Nomi</label><input class="input" name="title" value="${esc(g.title)}" placeholder="Masalan: Speaking — kechki guruh" maxlength="120"></div>
    <div class="field"><label>Kurator (ishlarni tekshiradi)</label><select class="input" name="curator_id"><option value="">— tanlanmagan —</option>${d.meta.curators.map((u) => `<option value="${u.id}"${g.curator_id === u.id ? " selected" : ""}>${esc(u.name)} · ${esc(ROLE_NAMES[u.role] || u.role)}</option>`).join("")}</select></div>
    <div class="field"><label>Telegram guruh havolasi</label><input class="input" name="chat_url" value="${esc(g.chat_url)}" placeholder="https://t.me/+…"></div>
    <div class="field"><label>Kirish muddati, kun (bo'sh — muddatsiz)</label><input class="input" type="number" min="1" max="3650" name="access_days" value="${g.access_days || ""}"></div></form>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`);
  S.sheetSubmit = async () => {
    const f = lmsFormData($("#lm-gform"));
    const body = { id: id || null, title: f.title, curator_id: f.curator_id ? +f.curator_id : null, chat_url: f.chat_url, access_days: f.access_days };
    if (await run(() => api(`lms/courses/${d.course.id}/groups`, { method: "POST", body }), "✅ Saqlandi")) { closeSheet(); load("lms_course", true); }
  };
}

// ---- O'quvchilar: qayerda to'xtagan, natija, kirish; ommaviy qo'shish
function lmsStudentsView(d, r) {
  const g = S.filter.lmsG || "";
  const groups = d.groups.length ? `<div class="chips">${[["", "Hammasi"], ...d.groups.map((x) => [String(x.id), x.title])].map(([v, n]) => `<button class="chip" data-act="lms-sg" data-v="${v}" aria-pressed="${g === v}">${esc(n)}</button>`).join("")}</div>` : "";
  const tools = `<div class="filters"><input class="input grow" type="search" id="lm-sq" placeholder="Ism bo'yicha qidirish…" value="${esc(S.filter.lmsQ || "")}" data-lms-search="1">
    ${r.can_edit ? `<button class="btn primary sm" data-act="lms-enroll">${icon("plus", 15)} O'quvchi qo'shish</button>` : ""}</div>`;
  const auto = d.course.auto_access ? `<div class="tiny">Kursga avtomatik kirish yoqilgan: ${d.course.platform_course_id ? "shu platforma kursidagi" : "barcha"} faol o'quvchilar ro'yxatda. Qo'lda qo'shilganlar — «qo'shilgan» belgisi bilan.</div>` : "";
  if (!r.students.length) return `${tools}${groups}${auto}<div class="card">${empty("users", "O'quvchi yo'q", r.can_edit ? "«O'quvchi qo'shish» — ro'yxatdan belgilang yoki telefon/ism ro'yxatini joylang" : "")}</div>`;
  const L = ltList("lms-st", r.students, { filters: [{ k: "p", label: "Progress", opts: [["0", "Boshlamagan"], ["1", "O'qiyapti"], ["2", "Tugatgan"]], test: (s, v) => (v === "0" ? !s.percent : v === "2" ? s.percent >= 100 : s.percent > 0 && s.percent < 100) }],
    sorts: [["name", "Ism: A–Z", (s) => s.name, 1], ["pr", "Progress: yuqoridan", (s) => s.percent, -1], ["avg", "O'rtacha ball", (s) => s.avg_score, -1], ["star", "Yulduzlar", (s) => s.stars, -1], ["last", "Oxirgi faollik", (s) => s.last, -1]] });
  const rows = L.rows.map((s) => `<tr><td><b>${esc(s.name)}</b>${s.member ? ` ${pill("brand", "qo'shilgan")}` : ""}${s.group ? `<div class="tiny">${esc(s.group)}</div>` : ""}</td>
    <td class="r"><span class="rate"><span class="num">${s.percent}%</span><span class="bar"><i style="width:${s.percent}%"></i></span></span><div class="tiny">${s.completed} dars</div></td>
    <td>${esc(s.current)}</td><td class="r num">${s.avg_score !== null && s.avg_score !== undefined ? s.avg_score + "%" : "—"}</td><td class="r num">★ ${s.stars}</td>
    <td>${s.last ? esc(lmsAgo(s.last)) : "—"}${s.access_until ? `<div class="tiny">kirish ${esc(fmtDate(s.access_until, false))} gacha</div>` : ""}</td>
    <td class="r">${r.can_edit && s.member ? `<button class="icon-btn sm" data-act="lms-unenroll" data-id="${s.id}" title="Kursdan chiqarish">${icon("userx", 15)}</button>` : ""}</td></tr>`);
  return `${tools}${groups}${auto}${L.bar}${rows.length ? table([["O'quvchi", "", "name"], ["Progress", "r", "pr"], "Hozirgi dars", ["O'rtacha", "r", "avg"], ["Yulduz", "r", "star"], ["Oxirgi faollik", "", "last"], ""], rows, L) : ltNone(L, "")}`;
}

async function lmsEnrollSheet() {
  const d = S.data.lms_course;
  S.sel.lmsPick = new Set();
  openSheet(`<h3>${icon("users", 20)} O'quvchi qo'shish</h3>
    <div class="seg" id="lm-en-mode"><button data-act="lms-en-mode" data-v="list" aria-pressed="true">Ro'yxatdan</button><button data-act="lms-en-mode" data-v="text" aria-pressed="false">Matndan (ommaviy)</button></div>
    <div id="lm-en-list"><input class="input" type="search" id="lm-en-q" placeholder="Ism bo'yicha qidirish…" data-lms-pick="1"><div class="list lm-pick" id="lm-en-res">${skeleton()}</div></div>
    <div id="lm-en-text" hidden><textarea class="input" id="lm-en-txt" rows="7" placeholder="Har qatorda bitta: telefon (+998…), @username yoki to'liq ism"></textarea>
      <div class="tiny">Excel yoki Telegramdan nusxa olib joylashingiz mumkin. Topilmaganlar ro'yxati qo'shilgandan keyin ko'rsatiladi.</div></div>
    <div class="grid2"><div class="field"><label>Guruh</label><select class="input" id="lm-en-g"><option value="">— guruhsiz —</option>${d.groups.map((g) => `<option value="${g.id}">${esc(g.title)}</option>`).join("")}</select></div>
      <div class="field"><label>Kirish muddati, kun</label><input class="input" id="lm-en-days" type="number" min="1" max="3650" placeholder="muddatsiz"></div></div>
    <div id="lm-en-out"></div><button class="btn primary block" data-act="lms-en-save">${icon("check", 18)} Qo'shish</button>`);
  lmsPickLoad();
}
async function lmsPickLoad() {
  const q = $("#lm-en-q")?.value || "";
  let r;
  try { r = await api(`lms/students-pick?q=${encodeURIComponent(q)}`); } catch (e) { return toast(e.message, "bad"); }
  const box = $("#lm-en-res");
  if (!box) return;
  box.innerHTML = r.students.length ? r.students.map((s) => `<label class="check lm-pk"><input type="checkbox" data-change="lms-pk" value="${s.id}" ${S.sel.lmsPick.has(s.id) ? "checked" : ""}>
      <span class="grow">${esc(s.name)} <span class="tiny">${esc(STATUS_UZ[s.status] || s.status || "")}</span></span></label>`).join("") : empty("users", "Topilmadi");
}

// ---- Statistika: qayerda to'xtashadi, qaysi topshiriq qiyin, reyting
function lmsCourseStats(d, r) {
  const k = `<div class="kpis lm-kpis">${kpi("O'qiyotganlar", r.learners)}${kpi("Kursni tugatgan", r.finished)}${kpi("O'rtacha progress", r.avg_progress + "%")}${kpi("O'rtacha natija", r.avg_percent + "%")}${kpi("Sertifikatlar", r.certificates)}</div>`;
  const maxOpen = Math.max(1, ...r.funnel.map((x) => x.opened));
  const funnel = r.funnel.length ? table(["Dars", ["Ochgan", "r"], ["Tugatgan", "r"], ["Amaliyot", "r"], ["O'rtacha", "r"], ["Kutmoqda", "r"], ["Baho", "r"], ""],
    r.funnel.map((x) => `<tr><td><b>${esc(x.title)}</b><div class="tiny">${esc(x.module)}</div></td>
      <td class="r"><span class="rate"><span class="num">${x.opened}</span><span class="bar"><i style="width:${Math.round((100 * x.opened) / maxOpen)}%"></i></span></span></td>
      <td class="r num">${x.done} <span class="tiny">${x.done_pct}%</span></td><td class="r num">${x.attempts}</td>
      <td class="r num">${x.avg_percent !== null && x.avg_percent !== undefined ? x.avg_percent + "%" : "—"}</td><td class="r num${x.waiting ? " c-warn" : ""}">${x.waiting || "—"}</td>
      <td class="r num">${x.likes || x.dislikes ? `<span class="c-ok">${x.likes}</span> / <span class="c-bad">${x.dislikes}</span>` : "—"}</td>
      <td class="r">${x.attempts ? `<button class="btn plain xs" data-act="lms-lstats" data-id="${x.id}">${icon("chart", 13)}</button>` : ""}</td></tr>`)) : `<div class="card">${empty("chart", "Hali ma'lumot yo'q")}</div>`;
  const drop = r.funnel.length > 1 ? (() => {
    let worst = null;
    for (let i = 1; i < r.funnel.length; i++) {
      const a = r.funnel[i - 1].opened, b = r.funnel[i].opened;
      if (a >= 3 && (!worst || a - b > worst.lost)) worst = { lost: a - b, from: r.funnel[i - 1].title, to: r.funnel[i].title, pct: Math.round((100 * (a - b)) / a) };
    }
    return worst && worst.lost > 0 ? `<div class="banner"><span>${icon("alert", 18)}</span><div class="grow"><b>Eng ko'p to'xtash joyi</b><div class="tiny">«${esc(worst.from)}» dan keyin ${worst.lost} o'quvchi (${worst.pct}%) «${esc(worst.to)}» ni ochmagan</div></div></div>` : "";
  })() : "";
  const hard = r.hardest.length ? `<h2 class="sec">Eng qiyin topshiriqlar</h2><div class="card"><div class="list">${r.hardest.map((x) => `<div class="item"><div class="grow"><div class="t">${esc(x.title || x.label)}</div>
      <div class="s">${esc(x.lesson)} · ${esc(x.label)} · ${x.answers} javob</div></div><b class="num ${x.avg_pct < 50 ? "c-bad" : ""}">${x.avg_pct}%</b></div>`).join("")}</div></div>` : "";
  const rating = r.rating.length ? `<h2 class="sec">Haftalik reyting<small>yulduzlar</small></h2><div class="card"><div class="list lm-rank">${r.rating.map((x) => `<div class="item"><span class="lm-place p${x.place}">${x.place}</span><div class="grow"><div class="t">${esc(x.name)}</div></div><b class="num">★ ${x.stars}</b></div>`).join("")}</div></div>` : "";
  return `${k}${drop}<h2 class="sec">Darslar bo'yicha voronka</h2>${funnel}${hard}${rating}`;
}

async function lmsLessonStats(id) {
  const r = await run(() => api(`lms/lessons/${id}/stats`));
  if (!r) return;
  const labels = ["0–19%", "20–39%", "40–59%", "60–79%", "80–100%"], max = Math.max(1, ...r.buckets);
  openSheet(`<h3>${icon("chart", 20)} ${esc(r.lesson.title)}</h3>
    <div class="kpis">${kpi("Urinishlar", r.attempts)}${kpi("O'quvchilar", r.students)}${kpi("O'rtacha natija", r.avg_percent + "%")}${kpi("Tekshiruvda", r.waiting)}</div>
    <h2 class="sec">Natijalar taqsimoti</h2><div class="lm-bk">${r.buckets.map((n, i) => `<div><span class="tiny">${labels[i]}</span><span class="bar"><i style="width:${Math.round((100 * n) / max)}%"></i></span><b class="num">${n}</b></div>`).join("")}</div>
    <h2 class="sec">Topshiriqlar</h2><div class="list">${r.tasks.map((x, i) => `<div class="item"><span class="lm-num num">${i + 1}</span><div class="grow"><div class="t">${esc(x.title || x.label)}</div>
      <div class="s">${esc(x.label)}${x.variant > 1 ? ` · ${x.variant}-variant` : ""} · ${x.answers} javob</div></div>${x.correct_pct !== null && x.correct_pct !== undefined ? `<b class="num ${x.correct_pct < 50 ? "c-bad" : ""}">${x.correct_pct}%</b>` : "—"}</div>`).join("")}</div>
    ${r.mistakes.length ? `<h2 class="sec">Ko'p uchraydigan xato javoblar</h2>${r.mistakes.map((m) => `<div class="card flat"><b>${esc(m.title)}</b>${m.items.map((x) => `<div class="between tiny"><span>«${esc(x.text)}»</span><b>${x.count} marta</b></div>`).join("")}</div>`).join("")}` : ""}`);
}

// ------------------------------------------------------------------ dars muharriri (rahbariyat): bloklar + amaliyot
const LMS_BLOCK_IC = { text: "type", image: "image", video: "video", audio: "music", files: "file", message: "msg", quiz: "help", checklist: "tasks", poll: "chart",
  button: "link", divider: "minus", embed: "ext", code: "code" };
SCREENS.lms_edit = {
  load: () => api(`lms/lessons/${S.lms.p.edit}/edit`),
  head: (d) => {
    const ok = d && !(d instanceof Error);
    const right = ok ? `${d.can_edit ? `<button class="btn ${d.lesson.status === "published" ? "soft" : "primary"} sm" data-act="lms-lpub" data-id="${d.lesson.id}" data-v="${d.lesson.status === "published" ? "draft" : "published"}">
        ${d.lesson.status === "published" ? `${icon("eyeoff", 15)} Yashirish` : `${icon("send", 15)} E'lon qilish`}</button>` : ""}
      <button class="icon-btn" data-act="lms-lesson" data-id="${d.lesson.id}" title="O'quvchi ko'zi bilan" aria-label="O'quvchi ko'zi bilan">${icon("eye", 20)}</button>` : "";
    return lmsHead(ok ? d.course.title : "", ok ? d.lesson.title : "", right);
  },
  view(d) {
    const tab = S.filter.lmsE === "practice" ? "practice" : "content";
    const bar = `<div class="tabs"><button data-act="lms-etab" data-v="content" aria-pressed="${tab === "content"}">${icon("book", 15)} Kontent · ${d.blocks.length}</button>
      <button data-act="lms-etab" data-v="practice" aria-pressed="${tab === "practice"}">${icon("pen", 15)} Amaliyot · ${d.tasks.length}</button>
      <button data-act="lms-lstats" data-id="${d.lesson.id}">${icon("chart", 15)} Statistika</button></div>`;
    const title = d.can_edit ? `<div class="lm-etitle"><span class="tiny">${d.lesson.status === "published" ? pill("ok", "E'lon qilingan") : pill("grey", "Qoralama — o'quvchilar ko'rmaydi")}</span>
      <button class="btn ghost sm" data-act="lms-lrename" data-id="${d.lesson.id}">${icon("pen", 14)} Nomini o'zgartirish</button></div>` : "";
    return `<div class="lm-narrow wide-ed">${bar}${title}${tab === "practice" ? lmsPracticeEditor(d) : lmsContentEditor(d)}</div>`;
  },
};

function lmsContentEditor(d) {
  const ed = d.can_edit;
  const ins = (after) => (ed ? `<div class="lm-ins"><button class="lm-ins-b" data-act="lms-badd" data-after="${after || ""}" title="Shu yerga blok qo'shish">${icon("plus", 14)}</button></div>` : "");
  const blocks = d.blocks.map((b, i) => `<section class="lm-eb${b.visible ? "" : " hidden-b"}" data-bid="${b.id}" ${ed && S.wide ? 'draggable="true" data-drag="block"' : ""} data-id="${b.id}">
      <div class="lm-ebh">${ed && S.wide ? `<span class="lm-grip">${icon("grip", 15)}</span>` : ""}<span class="lm-num num">№${i + 1}</span>
        <span class="lm-bt">${icon(LMS_BLOCK_IC[b.type] || "file", 14)} ${esc(lmsBlockLabel(d, b.type))}</span>
        ${b.visible ? "" : pill("gold", "O'quvchilarga ko'rinmaydi")}<span class="grow"></span>
        ${ed ? `<button class="icon-btn sm" data-act="lms-bmove" data-id="${b.id}" data-d="-1" ${i ? "" : "disabled"} title="Yuqoriga">${icon("up", 15)}</button>
        <button class="icon-btn sm" data-act="lms-bmove" data-id="${b.id}" data-d="1" ${i < d.blocks.length - 1 ? "" : "disabled"} title="Pastga">${icon("down", 15)}</button>
        <button class="icon-btn sm" data-act="lms-bvis" data-id="${b.id}" title="${b.visible ? "O'quvchilardan yashirish" : "O'quvchilarga ko'rsatish"}">${icon(b.visible ? "eye" : "eyeoff", 15)}</button>
        <button class="icon-btn sm" data-act="lms-bcopy" data-id="${b.id}" title="Nusxa">${icon("copy", 15)}</button>
        <button class="icon-btn sm" data-act="lms-bdel" data-id="${b.id}" title="O'chirish">${icon("trash", 15)}</button>` : ""}</div>
      <div class="lm-ebb lb lb-${b.type}" ${ed ? `data-act="lms-bedit" data-id="${b.id}" role="button" tabindex="0" title="Tahrirlash uchun bosing"` : ""}>${lmsBlockHtml(b, { editor: true })}</div></section>${ins(b.id)}`).join("");
  const pinned = `<section class="card"><div class="card-h"><b>${icon("file", 16)} Darsga biriktirilgan fayllar</b>${ed ? `<button class="btn soft sm" data-act="lms-pin">${icon("plus", 15)} Fayl qo'shish</button>` : ""}</div>
      <div id="lm-pinned">${lmsPinnedHtml(d)}</div></section>`;
  return `${d.blocks.length ? "" : `<div class="card">${empty("book", "Dars bo'sh", "Bloklar qo'shing: matn, video, audio, fayllar, savol, chek-list…")}</div>`}
    ${ins("")}${blocks}${ed ? `<button class="btn soft block" data-act="lms-badd">${icon("plus", 18)} Blok qo'shish</button>` : ""}${pinned}`;
}
function lmsPinnedHtml(d) {
  const jobs = upOf("p" + d.lesson.id);
  return d.pinned.length || jobs.length ? `<div class="lm-files">${d.pinned.map((f) => `<div class="lm-file"><span class="lm-ext">${esc(f.ext || "FAYL")}</span><div class="grow"><b>${esc(f.title)}</b><div class="tiny">${esc(fmtSize(f.size))}</div></div>
        ${d.can_edit ? `<button class="icon-btn sm" data-act="lms-unpin" data-id="${f.id}" title="Olib tashlash">${icon("x", 15)}</button>` : ""}</div>`).join("")}${jobs.map(upRow).join("")}</div>`
    : `<div class="tiny">Dars oxirida «Dars materiallari» bo'lib chiqadi (PDF, ish varag'i, audio)</div>`;
}
const lmsBlockLabel = (d, type) => d.meta.block_types.find((x) => x.id === type)?.label || type;

// ---- Exode'dan ko'chirish: eksport fayli → ko'rib chiqish → fon ishi (holati har 2 soniyada)
function lmsExodeStop() { clearTimeout(S.exodeTimer); S.exodeTimer = null; }
async function lmsExodeOpen() {
  lmsExodeStop();
  let st = null;
  try { st = await api("lms/exode/status"); } catch (e) { return toast(e.message, "bad"); }
  if (st.running) return lmsExodeProgress(st.state);
  openSheet(`<h3>${icon("download", 20)} Exode'dan ko'chirish</h3>
    <div class="tiny">Exode'dagi kurslar — modullar, darslar, dars bloklari (matn, rasm, video, audio, fayl, savollar) va amaliyot mashqlari shu yerga xuddi o'shanday ko'chiriladi. Rasm, audio, video va fayllar serverga yuklab olinib, Kutubxonadagi «Exode / kurs nomi» papkasiga tushadi.</div>
    <label class="btn primary block">${icon("upload", 18)} Exode eksport faylini tanlash (.json)<input type="file" hidden accept=".json,application/json" data-change="lms-exode-file"></label>
    <div class="tiny" id="lm-exup"></div><div id="lm-exprev"></div>
    ${st.state && st.state.status !== "running" ? `<details class="lm-exlast"><summary>Oxirgi ko'chirish natijasi</summary>${lmsExodeResult(st.state)}</details>` : ""}`);
}
function lmsExodePreview(courses) {
  const box = $("#lm-exprev");
  if (!box) return;
  S.sel.exode = courses;
  box.innerHTML = `<h4 class="sec">Faylda ${courses.length} ta kurs</h4><div class="list">${courses.map((c, i) => `
    <label class="item lm-exc"><input type="checkbox" data-exc="${i}" ${c.exists ? "" : "checked"}><div class="grow"><div class="t">${esc(c.title)} ${c.exists ? pill("warn", "avval ko'chirilgan") : ""}</div>
      <div class="s">${c.modules} modul · ${c.lessons} dars · ${c.blocks} blok · ${c.tasks} mashq · ${c.media} fayl${c.warnings ? ` · ${c.warnings} ogohlantirish` : ""}</div></div></label>`).join("")}</div>
    <div class="lm-exopts"><label class="check"><input type="checkbox" id="lm-exmedia" checked><span>Rasm, audio, video va fayllarni serverga yuklab olish (tavsiya etiladi — Exode o'chirilsa ham ishlaydi)</span></label>
    <label class="check"><input type="checkbox" id="lm-exrepl" data-change="lms-exode-repl"><span>Avval ko'chirilganlarini qaytadan yozish (eski nusxa va undagi o'quvchi natijalari o'chadi)</span></label>
    <label class="check"><input type="checkbox" id="lm-expub"><span>Kurslarni darhol e'lon qilish (aks holda qoralama — tekshirib, keyin e'lon qilasiz)</span></label></div>
    <button class="btn primary block" data-act="lms-exode-start">${icon("play", 18)} Ko'chirishni boshlash</button>`;
}
function lmsExodeResult(st) {
  const c = st.counts || {};
  const head = st.status === "done" ? `<div class="banner ok"><span>${icon("check", 18)}</span><div class="grow"><b>Ko'chirish tugadi</b></div></div>`
    : st.status === "running" ? "" : `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow"><b>${st.status === "interrupted" ? "Ko'chirish to'xtab qoldi (server qayta ishga tushgan)" : "Ko'chirishda xato"}</b><div class="tiny">Qaytadan boshlang — ko'chib bo'lganlari o'tkazib yuboriladi</div></div></div>`;
  const nums = `<div class="lm-exnums">${[["Kurs", c.courses], ["Modul", c.modules], ["Dars", c.lessons], ["Blok", c.blocks], ["Mashq", c.tasks], ["Fayl", c.media_ok]].map(([k, v]) => `<span><b class="num">${v || 0}</b><small>${k}</small></span>`).join("")}</div>`;
  const failed = c.media_failed ? `<div class="tiny c-warn">${c.media_failed} ta fayl yuklab olinmadi — ularning o'rnida Exode havolasi qoldi</div>` : "";
  const created = (st.created || []).length ? `<div class="list">${st.created.map((x) => `<div class="item click" role="button" tabindex="0" data-act="lms-course" data-id="${x.id}"><span class="ic lm-ic brand">${icon("grad", 16)}</span><div class="grow"><div class="t">${esc(x.title)}</div><div class="s">Yangi kurs — ochish</div></div>${icon("chevR", 18)}</div>`).join("")}</div>` : "";
  const skipped = (st.skipped || []).length ? `<div class="tiny">O'tkazib yuborildi: ${st.skipped.map((x) => `${esc(x.title)} (${esc(x.reason)})`).join("; ")}</div>` : "";
  const warns = (st.warnings || []).length ? `<details><summary>${st.warnings.length} ta ogohlantirish</summary><ul class="lm-exwarn">${st.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></details>` : "";
  return `${head}${nums}${failed}${created}${skipped}${warns}`;
}
function lmsExodeProgress(st) {
  const pct = st && st.total ? Math.round((st.done / st.total) * 100) : 0;
  const running = !st || st.status === "running";
  const html = `<h3>${icon("download", 20)} Exode'dan ko'chirish</h3>${running ? `<div class="tiny">Ko'chirilmoqda: ${st ? st.done : 0} / ${st ? st.total : "…"} kurs${st?.current ? ` — <b>${esc(st.current)}</b>` : ""}. Videolar ko'p bo'lsa, bu bir necha soat olishi mumkin — oynani yopsangiz ham davom etadi.</div>${lmsBar(pct)}` : ""}
    <div id="lm-exres">${st ? lmsExodeResult(st) : skeleton()}</div>`;
  if ($("#lm-exbox")) $("#lm-exbox").innerHTML = html;
  else openSheet(`<div id="lm-exbox">${html}</div>`);
  lmsExodeStop();
  if (running) {
    S.exodeTimer = setTimeout(async () => {
      if (!$("#lm-exbox")) return lmsExodeStop();
      try { const r = await api("lms/exode/status"); lmsExodeProgress(r.running ? r.state : (r.state || { status: "done" })); }
      catch (_) { S.exodeTimer = setTimeout(() => lmsExodeProgress(st), 4000); }
    }, 2000);
  } else if (S.tab === "lms") load("lms", true);
}

function lmsBlockTypeSheet(after) {
  const d = S.data.lms_edit;
  openSheet(`<h3>Blok qo'shish</h3><div class="lm-types">${d.meta.block_types.map((x) => `<button class="lm-type" data-act="lms-bnew" data-v="${x.id}" data-after="${after || ""}">
    <span class="lm-ic brand">${icon(LMS_BLOCK_IC[x.id] || "file", 18)}</span><span><b>${esc(x.label)}</b><span class="tiny">${esc(x.hint)}</span></span></button>`).join("")}</div>`);
}

// ---- Matn muharriri (contenteditable): sarlavha, qalin, ro'yxat, havola, iqtibos — server baribir tozalaydi
function lmsRte(id, html) {
  const b = (cmd, ic, title, val = "") => `<button type="button" data-act="rte" data-cmd="${cmd}" data-val="${val}" data-rte="${id}" title="${title}">${ic}</button>`;
  return `<div class="rte"><div class="rte-bar">${b("bold", "<b>B</b>", "Qalin")}${b("italic", "<i>I</i>", "Kursiv")}${b("underline", "<u>U</u>", "Tagiga chizish")}
    ${b("formatBlock", "H2", "Sarlavha", "h2")}${b("formatBlock", "H3", "Kichik sarlavha", "h3")}${b("formatBlock", "¶", "Oddiy matn", "p")}
    ${b("insertUnorderedList", "•", "Ro'yxat")}${b("insertOrderedList", "1.", "Raqamli ro'yxat")}${b("formatBlock", "❝", "Iqtibos", "blockquote")}
    ${b("createLink", icon("link", 14), "Havola")}${b("removeFormat", icon("x", 14), "Formatni tozalash")}</div>
    <div class="rte-area lms-html" id="${id}" contenteditable="true">${html || "<p><br></p>"}</div></div>`;
}

function lmsBlockEditor(id) {
  const d = S.data.lms_edit, b = d.blocks.find((x) => x.id === id);
  if (!b || !d.can_edit) return;
  const v = b.data || {};
  const inp = (k, label, val, ph = "", type = "text") => `<div class="field"><label>${label}</label><input class="input" name="${k}" type="${type}" value="${esc(val ?? "")}" placeholder="${esc(ph)}"></div>`;
  const area = (k, label, val, ph = "", rows = 4) => `<div class="field"><label>${label}</label><textarea class="input" name="${k}" rows="${rows}" placeholder="${esc(ph)}">${esc(val ?? "")}</textarea></div>`;
  let f = "";
  S.sel.lmsMedia = null;
  S.sel.lmsT = "b" + b.id;  // yuklanayotgan fayl qaysi oynaga tegishli
  switch (b.type) {
    case "text": f = inp("title", "Sarlavha (ixtiyoriy)", v.title) + `<div class="field"><label>Matn</label>${lmsRte("lm-rte", v.html)}</div>`; break;
    case "video": case "audio":
      S.sel.lmsMedia = b.media ? [b.media] : [];
      f = inp("title", "Sarlavha", v.title) + `<div class="field"><label>${b.type === "video" ? "Video" : "Audio"}</label><div id="lm-media"></div></div>`
        + inp("url", b.type === "video" ? "yoki havola (YouTube, Vimeo, Kinescope, Rutube)" : "yoki havola (.mp3 va h.k.)", v.url, "https://…") + area("description", "Tavsif", v.description, "", 3); break;
    case "image":
      S.sel.lmsMedia = b.media ? [b.media] : [];
      f = inp("title", "Sarlavha (ixtiyoriy)", v.title) + `<div class="field"><label>Rasm</label><div id="lm-media"></div></div>`
        + inp("url", "yoki rasm havolasi", v.url, "https://….jpg") + area("caption", "Izoh (rasm ostida)", v.caption, "", 2); break;
    case "files":
      S.sel.lmsMedia = (b.files || []).slice();
      f = inp("title", "Sarlavha", v.title, "Masalan: Ish varag'i") + `<div class="field"><label>Fayllar</label><div id="lm-media"></div></div>`; break;
    case "message":
      f = inp("author", "Kimdan", v.author, "O'qituvchi") + `<div class="field"><label>Ko'rinishi</label><select class="input" name="tone">${[["tip", "Maslahat (ko'k)"], ["info", "Eslatma (kulrang)"], ["warning", "Diqqat (sariq)"]].map(([k, n]) => `<option value="${k}"${v.tone === k ? " selected" : ""}>${n}</option>`).join("")}</select></div>`
        + `<div class="field"><label>Xabar</label>${lmsRte("lm-rte", v.html)}</div>`; break;
    case "quiz": {
      const task = v.task || { type: "single", data: {} };
      S.sel.lmsTask = { type: task.type, title: task.title || "", data: JSON.parse(JSON.stringify(task.data || {})), explanation: task.explanation || "", points: 1 };
      S.sel.lmsTaskQuiz = true;
      f = `<div class="field"><label>Savol turi</label><select class="input" data-change="lms-qtype">${["single", "multiple", "true_false", "short", "fill_gaps"].map((k) => `<option value="${k}"${task.type === k ? " selected" : ""}>${esc(d.meta.task_types.find((x) => x.id === k)?.label || k)}</option>`).join("")}</select></div>
        <div id="lm-tform">${lmsTaskForm(S.sel.lmsTask, true)}</div>`; break;
    }
    case "checklist": f = inp("title", "Sarlavha", v.title) + area("items", "Bandlar (har qatorda bittadan)", (v.items || []).join("\n"), "", 6); break;
    case "poll": f = inp("question", "Savol", v.question) + area("options", "Variantlar (har qatorda bittadan)", (v.options || []).join("\n"), "", 5); break;
    case "button": f = inp("text", "Tugma matni", v.text) + inp("url", "Havola", v.url, "https://t.me/…")
      + `<div class="field"><label>Ko'rinishi</label><select class="input" name="style">${[["primary", "Asosiy"], ["outline", "Oddiy"], ["telegram", "Telegram"]].map(([k, n]) => `<option value="${k}"${v.style === k ? " selected" : ""}>${n}</option>`).join("")}</select></div>`
      + inp("note", "Tugma ostidagi izoh", v.note); break;
    case "divider": f = inp("title", "Bo'lim nomi", v.title, "Masalan: 2-qism. Mashqlar"); break;
    case "embed": f = inp("title", "Sarlavha", v.title) + inp("url", "Havola (https — Google Forms, Notion, Quizlet…)", v.url, "https://") + inp("height", "Balandligi, px", v.height || 520, "", "number"); break;
    case "code": f = inp("language", "Til / izoh", v.language) + area("code", "Matn", v.code, "", 10); break;
  }
  openSheet(`<h3>${icon(LMS_BLOCK_IC[b.type] || "file", 20)} ${esc(lmsBlockLabel(d, b.type))}</h3><form id="lm-bform" class="lm-form" onsubmit="return false">${f}</form>
    <label class="check"><input type="checkbox" id="lm-bvis" ${b.visible ? "checked" : ""}><span>O'quvchilarga ko'rinadi</span></label>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`, () => lmsMediaDraw(b.type));
  S.sheetSubmit = async () => {
    const form = $("#lm-bform"), data = lmsFormData(form);
    if ($("#lm-rte")) data.html = $("#lm-rte").innerHTML;
    if (b.type === "checklist") data.items = (data.items || "").split("\n").map((x) => x.trim()).filter(Boolean);
    if (b.type === "poll") data.options = (data.options || "").split("\n").map((x) => x.trim()).filter(Boolean);
    await Promise.allSettled(upOf("b" + b.id).map((j) => j.attach));  // fayl aynan shu payt blokka qo'yilayotgan bo'lsa
    if (b.type === "video" || b.type === "audio" || b.type === "image") data.material_id = S.sel.lmsMedia?.[0]?.id || null;
    if (b.type === "files") data.material_ids = (S.sel.lmsMedia || []).map((m) => m.id);
    if (b.type === "quiz") { lmsTaskCollect(); const tk = S.sel.lmsTask; data.task = { type: tk.type, title: tk.title, data: tk.data, explanation: tk.explanation }; }
    const r = await run(() => api(`lms/blocks/${b.id}`, { method: "POST", body: { data, visible: $("#lm-bvis").checked } }), "✅ Saqlandi");
    if (!r) return;
    Object.assign(b, r.block);
    closeSheet();
    render();
  };
}

// ---- Faylni to'g'ridan-to'g'ri yuklash. Yuklash fonda ketadi: oynani yopib, darsni tahrirlashda davom etsa bo'ladi —
// tugagach fayl o'zi blokka qo'yiladi. UPL: kalit → {key, t: "b12" (blok) | "p5" (dars fayllari) | "t7" (topshiriq), file, p, err}
const UPL = new Map();
let upChain = Promise.resolve(), upSeq = 0, upWake = null;
const upLive = () => [...UPL.values()].some((j) => !j.err);
const upOf = (t) => [...UPL.values()].filter((j) => j.t === t);
async function upGuard() {  // yuklash paytida ilova tasodifan yopilmasin, telefon ekrani o'chmasin
  const live = upLive();
  try { if (live) tg?.enableClosingConfirmation?.(); else if (!PH.active) tg?.disableClosingConfirmation?.(); } catch (_) { /* */ }
  try {
    if (live && !upWake) { upWake = await navigator.wakeLock?.request("screen"); upWake?.addEventListener("release", () => { upWake = null; }); }
    else if (!live && upWake) { const w = upWake; upWake = null; await w.release(); }
  } catch (_) { upWake = null; }
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && UPL.size) upGuard(); });
const upText = (j) => (j.err ? j.err : j.wait ? "Navbatda…" : j.p >= 1 ? "Saqlanmoqda…" : `Yuklanmoqda… ${Math.floor(j.p * 100)}% · ${fmtSize(Math.round(j.file.size * j.p)) || "0 MB"} / ${fmtSize(j.file.size)}`);
const upRow = (j) => `<div class="lm-up${j.err ? " bad" : ""}" data-up="${j.key}"><div class="lm-file"><span class="lm-ext">${esc((j.file.name.match(/\.([a-z0-9]{1,5})$/i)?.[1] || "fayl").toUpperCase())}</span>
    <div class="grow"><b>${esc(j.file.name)}</b><div class="tiny num" data-up-t>${esc(upText(j))}</div></div>
    ${j.err ? `<button type="button" class="btn soft sm" data-act="lms-upretry" data-k="${j.key}">Qayta urinish</button>` : ""}
    <button type="button" class="icon-btn sm" data-act="lms-upstop" data-k="${j.key}" title="To'xtatish" aria-label="To'xtatish">${icon("x", 15)}</button></div>
    ${j.err ? "" : `<div class="bar"><i style="width:${j.p * 100}%"></i></div>`}</div>`;
function upTick(j) {
  document.querySelectorAll(`[data-up="${j.key}"]`).forEach((el) => {
    el.querySelector("[data-up-t]").textContent = upText(j);
    const i = el.querySelector(".bar>i");
    if (i) i.style.width = j.p * 100 + "%";
  });
}
// Yuklash boshlandi/tugadi/xato: ochiq oyna va dars sahifasidagi blokni yangilash (boshqa joyga tegilmaydi)
function upRedraw(j) {
  if (S.sel.lmsT === j.t && $("#lm-media")) lmsMediaDraw(j.btype);
  const pin = j.t[0] === "p" && $("#lm-pinned");
  if (pin) pin.innerHTML = lmsPinnedHtml(S.data.lms_edit);
  const id = +j.t.slice(1), b = j.t[0] === "b" && S.data.lms_edit?.blocks?.find((x) => x.id === id);
  const box = b && document.querySelector(`.lm-ebb[data-id="${id}"]`);
  if (box) { box.innerHTML = lmsBlockHtml(b, { editor: true }); hydrate(box); }
}
function upStart(j) {
  j.err = ""; j.stop = false; j.wait = true;
  UPL.set(j.key, j);
  upRedraw(j);
  upGuard();
  upChain = upChain.then(() => upRun(j));  // bittalab: telefon internetida parallel yuklash sekinroq
}
async function upRun(j) {
  if (j.stop) return;
  j.wait = false;
  upTick(j);
  try {
    if (!j.item) j.item = await lmsLibUpload(j.file, { title: j.title, folder: j.folder, job: j, onProgress: (p) => { j.p = p; upTick(j); } });
    if (j.stop) return;
    j.attach = upAttach(j);
    const msg = await j.attach;
    UPL.delete(j.key);
    upRedraw(j);
    haptic("success");
    toast(msg, "ok");
  } catch (e) {
    if (j.stop) return;
    j.err = e.message || "Yuklab bo'lmadi";
    upRedraw(j);
    haptic("error");
    toast(j.err, "bad");
  } finally { j.attach = null; upGuard(); }
}
function upStop(j) {
  j.stop = true;
  UPL.delete(j.key);
  j.xhr?.abort();
  upRedraw(j);
  upGuard();
}
// Yuklangan faylni joyiga qo'yish
async function upAttach(j) {
  const d = S.data.lms_edit, id = +j.t.slice(1), open = S.sel.lmsT === j.t && $("#lm-media");
  if (j.t[0] === "b") {
    const r = await api(`lms/blocks/${id}`, { method: "POST", body: { material_id: j.item.id } });
    const b = S.data.lms_edit?.blocks?.find((x) => x.id === id);
    if (b) Object.assign(b, r.block);
    if (open) S.sel.lmsMedia = j.btype === "files" ? [...(S.sel.lmsMedia || []).filter((m) => m.id !== j.item.id), lmsLibAsMedia(j.item)] : [r.block.media];
    return `✅ ${LMS_UP[j.btype]?.done || "Fayl yuklandi"} va darsga qo'yildi`;
  }
  if (j.t[0] === "p" && d?.lesson?.id === id) {
    const list = [...d.pinned.filter((m) => m.id !== j.item.id), lmsLibAsMedia(j.item)];
    const r = await api(`lms/lessons/${id}`, { method: "POST", body: { pinned: list.map((m) => m.id) } });
    d.pinned = list;
    d.lesson = r.lesson;
    if (open) S.sel.lmsMedia = list.slice();
    return "✅ Fayl yuklandi va darsga biriktirildi";
  }
  if (j.t[0] === "t" && open) { S.sel.lmsMedia = [lmsLibAsMedia(j.item)]; return "✅ Yuklandi — endi «Saqlash»ni bosing"; }
  return "✅ Fayl kutubxonaga yuklandi — «Kutubxonadan tanlash» orqali qo'ying";
}
const LMS_UP = {
  video: { btn: "Videoni yuklash", accept: "video/*", types: ["video"], done: "Video yuklandi", hint: "MP4 yoki MOV", ext: /\.(mp4|mov|m4v|webm|3gp)$/i },
  audio: { btn: "Audioni yuklash", accept: "audio/*", types: ["audio"], done: "Audio yuklandi", hint: "MP3, M4A yoki WAV", ext: /\.(mp3|m4a|aac|wav|ogg|oga|opus)$/i },
  image: { btn: "Rasmni yuklash", accept: "image/*", types: ["image"], done: "Rasm yuklandi", hint: "JPG yoki PNG", ext: /\.(jpe?g|png|webp|gif)$/i },
  task: { btn: "Fayl yuklash", accept: "image/*,audio/*,video/*", types: ["image", "audio", "video"], hint: "Rasm, audio yoki video", ext: /\.(jpe?g|png|webp|gif|mp3|m4a|aac|wav|ogg|oga|opus|mp4|mov|m4v|webm|3gp)$/i },
};
// iPhone «HEVC» videosi hamma qurilmada ochilmaydi — MP4/MOV ichidagi kodek nomini o'qiymiz (faylning o'zi yuklanmaydi)
async function videoIsHevc(file) {
  try {
    for (let off = 0, i = 0; i < 64 && off + 8 <= file.size; i++) {
      const h = new DataView(await file.slice(off, off + 16).arrayBuffer());
      const type = String.fromCharCode(...[4, 5, 6, 7].map((k) => h.getUint8(k)));
      let size = h.getUint32(0);
      if (size === 1) size = Number(h.getBigUint64(8)); else if (size === 0) size = file.size - off;
      if (type === "moov") {
        const moov = await file.slice(off, off + Math.min(size, 32 * 1048576)).arrayBuffer();
        return /stsd[\s\S]{12}(hvc1|hev1|dvh1|dvhe)/.test(new TextDecoder("latin1").decode(moov));
      }
      if (size < 8) return false;
      off += size;
    }
  } catch (_) { /* o'qib bo'lmadi — server va brauzer o'zi hal qiladi */ }
  return false;
}
// Tanlangan fayl yaroqlimi: xato matni yoki ""
function lmsUpCheck(file, btype) {
  const spec = LMS_UP[btype], max = S.data.lms_edit?.meta?.max_mb || 500;
  const ext = file.name.match(/\.([a-z0-9]{1,5})$/i)?.[1] || "";
  if (!file.size) return "Fayl bo'sh";
  if (file.size > max * 1048576) return `Fayl ${fmtSize(file.size)} — ${mbText(max)} dan oshmasin`;
  if (spec && /^(avi|wmv|flv|mpe?g|vob|mts|m2ts|mkv)$/i.test(ext)) return `${ext.toUpperCase()} formati telefon va brauzerda ochilmaydi — videoni MP4 qilib saqlang`;
  if (spec && !spec.types.some((x) => (file.type || "").startsWith(x + "/")) && !spec.ext.test(file.name)) return `Bu fayl mos emas. ${spec.hint} tanlang`;
  return "";
}
// Kutubxonadagi nomi: sarlavha → faylning o'z nomi → (telefon bergan IMG_1234 kabi nom bo'lsa) dars nomi
function lmsUpTitle(file) {
  const own = file.name.replace(/\.[^.]+$/, "").trim();
  const raw = !own || /^[0-9a-f-]{16,}$/i.test(own)
    || /^(img|vid|mov|video|dji|pxl|trim|image|photo|screen ?recording|rpreplay_final|record|telegram|whatsapp video)?[\s_\-().,:\d]*(at)?[\s_\-().,:\d]*$/i.test(own);
  return $('#lm-bform [name="title"]')?.value.trim() || (raw ? S.data.lms_edit?.lesson?.title : own) || own;
}

// Oynadagi media: tanlangan/yuklanayotgan fayllar + yuklash va kutubxonadan tanlash
function lmsMediaDraw(btype) {
  const box = $("#lm-media");
  if (!box) return;
  const multi = btype === "files" || btype === "pin";
  const list = S.sel.lmsMedia || [], jobs = upOf(S.sel.lmsT), spec = LMS_UP[btype];
  const rows = list.map((m, i) => `<div class="lm-file"><span class="lm-ext">${esc(m.ext || (m.type || "").toUpperCase().slice(0, 4) || "FAYL")}</span>
      <div class="grow"><b>${esc(m.title)}</b><div class="tiny">${esc(fmtSize(m.size))}</div></div><button type="button" class="icon-btn sm" data-act="lms-munpick" data-i="${i}" data-t="${btype}" title="Olib tashlash" aria-label="Olib tashlash">${icon("x", 15)}</button></div>`).join("") + jobs.map(upRow).join("");
  const add = multi || (!list.length && !jobs.length);
  box.innerHTML = `${rows ? `<div class="lm-files">${rows}</div>` : ""}
    ${jobs.some((j) => !j.err) && S.sel.lmsT[0] === "b" ? `<div class="tiny">Kutib turish shart emas: «Saqlash»ni bosib, ishda davom eting. Fayl yuklanib bo'lgach darsga o'zi qo'yiladi. Faqat ilovani yopmang.</div>` : ""}
    ${add ? `<div class="lm-upbtns"><label class="btn primary">${icon("upload", 18)} ${spec?.btn || "Fayl yuklash"}<input type="file" hidden ${spec ? `accept="${spec.accept}"` : ""}${multi ? " multiple" : ""} data-change="lms-mupload" data-t="${btype}"></label>
      <button type="button" class="btn soft" data-act="lms-mpick" data-t="${btype}">${icon("book", 16)} Kutubxonadan tanlash</button></div>
      <div class="tiny">${esc([spec?.hint || "PDF, Word, rasm, audio, video", `${mbText(S.data.lms_edit?.meta?.max_mb || 500)} gacha`].join(", "))}</div>` : ""}<div id="lm-mp"></div>`;
}
async function lmsMediaPicker(btype) {
  const box = $("#lm-mp");
  if (!box) return;
  box.innerHTML = skeleton();
  const want = btype === "video" ? ["video"] : btype === "audio" ? ["audio"] : btype === "image" ? ["image"] : btype === "task" ? ["image", "audio", "video"] : null;
  let r;
  try { r = await api("lms/library"); } catch (e) { box.innerHTML = ""; return toast(e.message, "bad"); }
  const items = r.items.filter((m) => !want || want.includes(m.type));
  box.innerHTML = `<div class="lm-mpick">${items.length ? items.map((m) => `<button type="button" class="lm-mrow" data-act="lms-mchoose" data-id="${m.id}" data-t="${btype}">
      <span class="lm-ext">${esc(lmsLibAsMedia(m).ext || (m.type || "").toUpperCase().slice(0, 4))}</span><span class="grow"><b>${esc(m.title)}</b><span class="tiny">${esc([m.folder, fmtSize(m.size)].filter(Boolean).join(" · "))}</span></span>${icon("plus", 15)}</button>`).join("")
      : `<div class="tiny">Kutubxonada mos fayl yo'q — yangisini yuklang</div>`}</div>`;
  S.sel.lmsLib = Object.fromEntries(r.items.map((m) => [m.id, lmsLibAsMedia(m)]));
}

// Kutubxonaga yuklash (bo'laklab) — keyin material sifatida saqlanadi
async function lmsLibUpload(file, { title = "", folder = "", isPublic = false, onProgress, job = {} } = {}) {
  const uid = await uploadChunked(file, onProgress || (() => {}), "lms/library/chunk", job);
  const r = await api("lms/library", { method: "POST", body: { upload: { uid, name: file.name, mime: file.type || "", size: file.size }, title: title || file.name.replace(/\.[^.]+$/, ""), folder, public: isPublic } });
  return r.item;
}

// ---- Amaliyot: sozlamalar + topshiriqlar (variantlar, import, savollar bazasi)
function lmsPracticeEditor(d) {
  const p = d.lesson.practice, ed = d.can_edit;
  const variants = [...new Set([...(d.variants || [1]), ...(S.sel.lmsVarExtra || [])])].sort((a, b) => a - b);
  const vcur = variants.includes(S.filter.lmsV) ? S.filter.lmsV : variants[0];
  const tasks = d.tasks.filter((x) => x.variant === vcur);
  const modeHint = { learning: "Har bir javob darhol tekshiriladi, to'g'ri javob va izoh ko'rinadi. Mashq qilish uchun.",
    test: "Natija oxirida chiqadi: qaysi javob to'g'ri/noto'g'ri — ko'rinadi, to'g'ri javob ko'rsatilmaydi.", exam: "Faqat umumiy ball ko'rinadi. Odatda vaqt va urinish cheklanadi." };
  const settings = `<form class="card lm-form" id="lm-pset" onsubmit="return false"><div class="card-h"><b>${icon("cog", 16)} Amaliyot sozlamalari</b>
      <label class="check"><input type="checkbox" name="enabled" ${p.enabled ? "checked" : ""} ${ed ? "" : "disabled"}><span>Yoqilgan</span></label></div>
    <div class="seg">${Object.entries(d.meta.modes).map(([k, n]) => `<button type="button" data-act="lms-pmode" data-v="${k}" aria-pressed="${p.mode === k}" ${ed ? "" : "disabled"}>${esc(n)}</button>`).join("")}</div>
    <div class="tiny" id="lm-pmode-h">${esc(modeHint[p.mode] || "")}</div><input type="hidden" name="mode" value="${esc(p.mode)}">
    <div class="field"><label>Ko'rsatma (o'quvchi boshlashdan oldin o'qiydi)</label><textarea class="input" name="description" rows="2">${esc(p.description)}</textarea></div>
    <div class="grid2"><div class="field"><label>O'tish bali, %</label><input class="input" type="number" min="1" max="100" name="pass" value="${p.pass || ""}" placeholder="yo'q"></div>
      <div class="field"><label>Urinishlar soni</label><input class="input" type="number" min="1" max="100" name="attempts" value="${p.attempts || ""}" placeholder="cheksiz"></div>
      <div class="field"><label>Vaqt, daqiqa</label><input class="input" type="number" min="1" max="600" name="time_min" value="${p.time_min || ""}" placeholder="cheksiz"></div>
      <div class="field"><label>Muddat, kun (dars ochilgandan)</label><input class="input" type="number" min="1" max="365" name="deadline_days" value="${p.deadline_days || ""}" placeholder="yo'q"></div></div>
    <div class="field"><label>Ko'rinishi</label><select class="input" name="display"><option value="list"${p.display === "list" ? " selected" : ""}>Hamma topshiriq bitta sahifada</option><option value="sequential"${p.display === "sequential" ? " selected" : ""}>Bittadan (keyingi/oldingi)</option></select></div>
    <label class="check"><input type="checkbox" name="shuffle_tasks" ${p.shuffle_tasks ? "checked" : ""}><span>Topshiriqlar tartibini aralashtirish</span></label>
    <label class="check"><input type="checkbox" name="shuffle_options" ${p.shuffle_options ? "checked" : ""}><span>Javob variantlarini aralashtirish</span></label>
    <div class="tiny">O'tish bali qo'yilsa — dars shu natijaga yetganda yakunlanadi. Qo'yilmasa — amaliyot topshirilishi bilan.</div>
    ${ed ? `<button class="btn primary sm" data-act="lms-pset">${icon("check", 16)} Sozlamalarni saqlash</button>` : ""}</form>`;
  const vbar = `<div class="filters"><div class="chips">${variants.map((v) => `<button class="chip" data-act="lms-var" data-v="${v}" aria-pressed="${v === vcur}">${v}-variant<span class="n">${d.tasks.filter((x) => x.variant === v).length}</span></button>`).join("")}
      ${ed ? `<button class="chip" data-act="lms-var-add" title="Yangi variant — har bir o'quvchiga tasodifiy variant tushadi">${icon("plus", 13)} variant</button>` : ""}</div></div>
    ${variants.length > 1 ? `<div class="tiny">Har bir urinishda o'quvchiga variantlardan biri tasodifiy tushadi — ko'chirishning oldini oladi.</div>` : ""}`;
  const list = tasks.length ? tasks.map((x, i) => `<section class="card lm-task" data-tid="${x.id}"><div class="lm-ebh"><span class="lt-n">${i + 1}</span><span class="lm-bt">${esc(x.label)}</span>
      <span class="tiny num">${x.points} ball</span><span class="grow"></span>
      ${ed ? `<button class="icon-btn sm" data-act="lms-tmove" data-id="${x.id}" data-d="-1" ${i ? "" : "disabled"} title="Yuqoriga">${icon("up", 15)}</button>
      <button class="icon-btn sm" data-act="lms-tmove" data-id="${x.id}" data-d="1" ${i < tasks.length - 1 ? "" : "disabled"} title="Pastga">${icon("down", 15)}</button>
      <button class="icon-btn sm" data-act="lms-tcopy" data-id="${x.id}" title="Nusxa">${icon("copy", 15)}</button>
      <button class="icon-btn sm" data-act="lms-tbank" data-id="${x.id}" title="Savollar bazasiga saqlash">${icon("book", 15)}</button>
      <button class="icon-btn sm" data-act="lms-tdel" data-id="${x.id}" title="O'chirish">${icon("trash", 15)}</button>` : ""}</div>
      <button class="lm-tsum" data-act="${ed ? "lms-tedit" : "noop"}" data-id="${x.id}"><b>${esc(x.title || "—")}</b>${lmsTaskSummary(x)}${x.media ? `<span class="tiny">${icon("image", 12)} ${esc(x.media.title)}</span>` : ""}</button></section>`).join("")
    : `<div class="card">${empty("pen", "Topshiriq yo'q", ed ? "Pastdagi tugmalar bilan qo'shing yoki matndan import qiling" : "")}</div>`;
  const add = ed ? `<div class="btns"><button class="btn primary sm" data-act="lms-tadd" data-v="${vcur}">${icon("plus", 16)} Topshiriq</button>
      <button class="btn soft sm" data-act="lms-timport" data-v="${vcur}">${icon("upload", 16)} Matndan import</button>
      <button class="btn soft sm" data-act="lms-tfrombank" data-v="${vcur}">${icon("book", 16)} Bazadan</button></div>` : "";
  return `${settings}<h2 class="sec">Topshiriqlar<small>${d.tasks.length} ta · ${d.tasks.filter((x) => x.variant === vcur).reduce((s, x) => s + x.points, 0)} ball</small></h2>${vbar}<div class="lm-tlist">${list}</div>${add}`;
}

function lmsTaskSummary(x) {
  const d = x.data || {};
  switch (x.type) {
    case "single": case "multiple": {
      const right = [].concat(d.correct || []);
      return (d.options || []).map((o) => `<span class="tiny opt${right.includes(o.id) ? " right" : ""}">${right.includes(o.id) ? icon("check", 13) : "<i></i>"}${esc(o.text || "—")}</span>`).join("");
    }
    case "true_false": return `<span class="tiny opt right">${icon("check", 13)}${d.correct ? "To'g'ri" : "Noto'g'ri"}</span>`;
    case "short": return `<span class="tiny">✓ ${esc((d.accepted || []).join(" / ") || "javob kiritilmagan")}</span>`;
    case "fill_gaps": return `<span class="tiny">${esc(d.text || "")}</span>`;
    case "matching": return `<span class="tiny">${(d.pairs || []).map((p) => `${esc(p.left)} → ${esc(p.right)}`).join(" · ")}</span>`;
    case "word_order": return `<span class="tiny">✓ ${esc((d.accepted || [])[0] || "")}</span>`;
    case "essay": return `<span class="tiny">Yozma javob${d.min_words ? ` · kamida ${d.min_words} so'z` : ""}${d.allow_file ? " · fayl mumkin" : ""} · o'qituvchi tekshiradi</span>`;
    case "speaking": return `<span class="tiny">Ovozli javob · ${d.max_seconds || 120} s gacha · o'qituvchi tekshiradi</span>`;
    default: return "";
  }
}

// ---- Topshiriq muharriri (9 tur). S.sel.lmsTask — tahrirlanayotgan nusxa
function lmsTaskForm(tk, quiz = false) {
  const d = tk.data || {};
  const row = (inner) => `<div class="lm-orow">${inner}</div>`;
  let f = `<div class="field"><label>${quiz ? "Savol" : "Topshiriq matni"}</label><textarea class="input" data-tf="title" rows="2">${esc(tk.title || "")}</textarea></div>`;
  switch (tk.type) {
    case "single": case "multiple": {
      const right = [].concat(d.correct || []);
      f += `<div class="field"><label>Variantlar — to'g'risini belgilang</label><div id="lm-opts">${(d.options || []).map((o, i) => row(`
        <input type="${tk.type === "single" ? "radio" : "checkbox"}" name="lm-ok" data-tf="correct" value="${esc(o.id)}" ${right.includes(o.id) ? "checked" : ""}>
        <input class="input sm" data-tf="opt" data-i="${i}" data-oid="${esc(o.id)}" value="${esc(o.text)}" placeholder="${i + 1}-variant">
        <button type="button" class="icon-btn sm" data-act="lms-optdel" data-i="${i}">${icon("x", 14)}</button>`)).join("")}</div>
        <button type="button" class="btn ghost sm" data-act="lms-optadd">${icon("plus", 14)} Variant</button></div>
        ${tk.type === "multiple" ? `<label class="check"><input type="checkbox" data-tf="partial" ${d.partial ? "checked" : ""}><span>Qisman ball (to'g'ri belgilanganlar ulushi)</span></label>` : ""}`;
      break;
    }
    case "true_false": f += `<div class="field"><label>To'g'ri javob</label><select class="input" data-tf="tf"><option value="1"${d.correct ? " selected" : ""}>To'g'ri</option><option value="0"${d.correct ? "" : " selected"}>Noto'g'ri</option></select></div>`; break;
    case "short": f += `<div class="field"><label>Qabul qilinadigan javoblar (har qatorda bittadan)</label><textarea class="input" data-tf="accepted" rows="3">${esc((d.accepted || []).join("\n"))}</textarea>
        <div class="tiny">Katta-kichik harf, apostrof turlari va oxirgi nuqta hisobga olinmaydi</div></div>
      ${quiz ? "" : `<label class="check"><input type="checkbox" data-tf="case_sensitive" ${d.case_sensitive ? "checked" : ""}><span>Katta-kichik harf muhim</span></label>
      <label class="check"><input type="checkbox" data-tf="manual_if_wrong" ${d.manual_if_wrong ? "checked" : ""}><span>Mos kelmasa — o'qituvchi tekshirsin</span></label>`}`; break;
    case "fill_gaps": f += `<div class="field"><label>Matn — bo'sh joylarni [kvadrat qavsda] yozing</label><textarea class="input" data-tf="text" rows="4">${esc(d.text || "")}</textarea>
        <div class="tiny">Masalan: I [am] from Uzbekistan. She [is|'s] a teacher. — «|» bilan muqobil javoblar</div></div>
      <div class="field"><label>Javob usuli</label><select class="input" data-tf="mode"><option value="input"${d.mode === "bank" ? "" : " selected"}>O'quvchi yozadi</option><option value="bank"${d.mode === "bank" ? " selected" : ""}>So'zlar ro'yxatidan tanlaydi</option></select></div>
      <div class="field"><label>Qo'shimcha (chalg'ituvchi) so'zlar, vergul bilan</label><input class="input" data-tf="extra_words" value="${esc((d.extra_words || []).join(", "))}"></div>`; break;
    case "matching": f += `<div class="field"><label>Juftliklar (chap → o'ng)</label><div id="lm-pairs">${(d.pairs || []).map((p, i) => row(`
        <input class="input sm" data-tf="pl" data-i="${i}" value="${esc(p.left)}" placeholder="chap"><span>→</span><input class="input sm" data-tf="pr" data-i="${i}" value="${esc(p.right)}" placeholder="o'ng">
        <button type="button" class="icon-btn sm" data-act="lms-pairdel" data-i="${i}">${icon("x", 14)}</button>`)).join("")}</div>
        <button type="button" class="btn ghost sm" data-act="lms-pairadd">${icon("plus", 14)} Juftlik</button></div>
      <div class="field"><label>Ortiqcha o'ng variantlar (har qatorda)</label><textarea class="input" data-tf="distractors" rows="2">${esc((d.distractors || []).join("\n"))}</textarea></div>`; break;
    case "word_order": f += `<div class="field"><label>To'g'ri gap (har qatorda bitta muqobil; birinchisi asosiy)</label><textarea class="input" data-tf="accepted" rows="2">${esc((d.accepted || []).join("\n"))}</textarea></div>
      <div class="field"><label>Ortiqcha so'zlar (bo'sh joy bilan)</label><input class="input" data-tf="distractors" value="${esc((d.distractors || []).join(" "))}"></div>`; break;
    case "essay": f += `<div class="grid2"><div class="field"><label>Kamida so'z</label><input class="input" type="number" min="0" data-tf="min_words" value="${d.min_words || 0}"></div>
      <div class="field"><label>Matn maydonidagi yozuv</label><input class="input" data-tf="placeholder" value="${esc(d.placeholder || "")}"></div></div>
      <label class="check"><input type="checkbox" data-tf="allow_file" ${d.allow_file ? "checked" : ""}><span>Fayl biriktirish mumkin (rasm, PDF, Word)</span></label>`; break;
    case "speaking": f += `<div class="field"><label>Eng uzun yozuv, soniya</label><input class="input" type="number" min="10" max="600" data-tf="max_seconds" value="${d.max_seconds || 120}"></div>
      <div class="field"><label>Namuna matn (o'qib berish uchun, ixtiyoriy)</label><textarea class="input" data-tf="sample_text" rows="3">${esc(d.sample_text || "")}</textarea></div>`; break;
  }
  if (!quiz) f += `<div class="grid2"><div class="field"><label>Ball</label><input class="input" type="number" min="0.5" step="0.5" data-tf="points" value="${tk.points ?? 1}"></div>
    <div class="field"><label>Teglar</label><input class="input" data-tf="tags" value="${esc(tk.tags || "")}" placeholder="grammar, to be"></div></div>
    <div class="field"><label>Rasm yoki audio (ixtiyoriy)</label><div id="lm-media"></div></div>`;
  f += `<div class="field"><label>Izoh (javobdan keyin ko'rinadi)</label><textarea class="input" data-tf="explanation" rows="2">${esc(tk.explanation || "")}</textarea></div>`;
  return f;
}
// Formadagi qiymatlarni S.sel.lmsTask ga yig'ish
function lmsTaskCollect() {
  const tk = S.sel.lmsTask, box = $("#lm-tform") || $("#lm-bform");
  if (!tk || !box) return tk;
  const q = (k) => box.querySelector(`[data-tf="${k}"]`);
  const lines = (k) => (q(k)?.value || "").split("\n").map((x) => x.trim()).filter(Boolean);
  const d = tk.data = tk.data || {};
  if (q("title")) tk.title = q("title").value;
  if (q("explanation")) tk.explanation = q("explanation").value;
  if (q("points")) tk.points = +q("points").value || 1;
  if (q("tags")) tk.tags = q("tags").value;
  switch (tk.type) {
    case "single": case "multiple": {
      d.options = [...box.querySelectorAll('[data-tf="opt"]')].map((el) => ({ id: el.dataset.oid, text: el.value }));
      const checked = [...box.querySelectorAll('[data-tf="correct"]:checked')].map((el) => el.value);
      d.correct = tk.type === "single" ? checked[0] || d.options[0]?.id : checked;
      if (q("partial")) d.partial = q("partial").checked;
      break;
    }
    case "true_false": d.correct = q("tf").value === "1"; break;
    case "short": d.accepted = lines("accepted"); if (q("case_sensitive")) { d.case_sensitive = q("case_sensitive").checked; d.manual_if_wrong = q("manual_if_wrong").checked; } break;
    case "fill_gaps": d.text = q("text").value; d.mode = q("mode").value; d.extra_words = q("extra_words").value.split(",").map((x) => x.trim()).filter(Boolean); break;
    case "matching": {
      const ls = [...box.querySelectorAll('[data-tf="pl"]')], rs = [...box.querySelectorAll('[data-tf="pr"]')];
      d.pairs = ls.map((el, i) => ({ left: el.value, right: rs[i]?.value || "" }));
      d.distractors = lines("distractors");
      break;
    }
    case "word_order": d.accepted = lines("accepted"); d.distractors = q("distractors").value.split(/\s+/).filter(Boolean); break;
    case "essay": d.min_words = +q("min_words").value || 0; d.placeholder = q("placeholder").value; d.allow_file = q("allow_file").checked; break;
    case "speaking": d.max_seconds = +q("max_seconds").value || 120; d.sample_text = q("sample_text").value; break;
  }
  return tk;
}
function lmsTaskRedraw() {
  const box = $("#lm-tform");
  if (box) box.innerHTML = lmsTaskForm(S.sel.lmsTask, !!S.sel.lmsTaskQuiz);
  if (!S.sel.lmsTaskQuiz) lmsMediaDraw("task");
}

function lmsTaskEditor(id) {
  const d = S.data.lms_edit, x = d.tasks.find((t2) => t2.id === id);
  if (!x) return;
  S.sel.lmsTask = JSON.parse(JSON.stringify({ id: x.id, type: x.type, title: x.title, data: x.data, points: x.points, explanation: x.explanation, tags: x.tags }));
  S.sel.lmsTaskQuiz = false;
  S.sel.lmsMedia = x.media ? [x.media] : [];
  S.sel.lmsT = "t" + x.id;
  openSheet(`<h3>${icon("pen", 20)} ${esc(x.label)}</h3><div id="lm-tform" class="lm-form">${lmsTaskForm(S.sel.lmsTask)}</div>
    <button class="btn primary block" data-act="sheet-submit">${icon("check", 18)} Saqlash</button>`, () => lmsMediaDraw("task"));
  S.sheetSubmit = async () => {
    if (upOf("t" + x.id).some((j) => !j.err)) return toast("Fayl yuklanmoqda — tugashini kuting", "bad");
    const tk = lmsTaskCollect();
    const body = { title: tk.title, data: tk.data, points: tk.points, explanation: tk.explanation, tags: tk.tags, media_id: S.sel.lmsMedia?.[0]?.id || null };
    const r = await run(() => api(`lms/tasks/${x.id}`, { method: "POST", body }), "✅ Saqlandi");
    if (!r) return;
    Object.assign(x, r.task);
    closeSheet();
    render();
  };
}

function lmsImportSheet(variant) {
  const d = S.data.lms_edit;
  openSheet(`<h3>${icon("upload", 20)} Topshiriqlarni matndan import</h3>
    <div class="tiny">Word yoki Google Docs'dan nusxa olib joylang. Har bir topshiriq bo'sh qator bilan ajratiladi. Namuna:</div>
    <pre class="lb-code lm-help">${esc(d.meta.import_help)}</pre>
    <textarea class="input" id="lm-imp" rows="10" placeholder="Shu yerga joylang…"></textarea><div id="lm-imp-res"></div>
    <div class="btns"><button class="btn soft" data-act="lms-timp-check" data-v="${variant}">${icon("eye", 16)} Tekshirish</button>
      <button class="btn primary" data-act="lms-timp-run" data-v="${variant}">${icon("check", 16)} ${variant}-variantga qo'shish</button></div>`);
}

async function lmsBankSheet(variant) {
  const q = $("#lm-bq")?.value || "";
  const r = await run(() => api(`lms/bank?q=${encodeURIComponent(q)}`));
  if (!r) return;
  S.sel.lmsBank = new Set();
  const html = `<h3>${icon("book", 20)} Savollar bazasi</h3><div class="tiny">Topshiriq kartasidagi ${icon("book", 12)} tugmasi bilan saqlangan topshiriqlar — istalgan darsga nusxa qilib qo'shiladi.</div>
    <input class="input" type="search" id="lm-bq" placeholder="Qidirish…" value="${esc(q)}" data-lms-bank="${variant}">
    <div class="list lm-pick">${r.tasks.length ? r.tasks.map((x) => `<label class="check lm-pk"><input type="checkbox" data-change="lms-bk" value="${x.id}"><span class="grow"><b>${esc(x.title || "—")}</b>
      <span class="tiny" style="display:block">${esc(x.label)} · ${x.points} ball${x.tags ? " · " + esc(x.tags) : ""}</span></span>
      <button type="button" class="icon-btn sm" data-act="lms-bkdel" data-id="${x.id}" title="Bazadan o'chirish">${icon("trash", 14)}</button></label>`).join("") : empty("book", "Baza bo'sh")}</div>
    <button class="btn primary block" data-act="lms-bk-add" data-v="${variant}">${icon("plus", 18)} Tanlanganlarni qo'shish</button>`;
  if ($("#lm-bq") && S.sheet) { $("#sheet-root .inner").innerHTML = html; const el = $("#lm-bq"); el.focus(); el.setSelectionRange(q.length, q.length); }
  else openSheet(html);
}

// ------------------------------------------------------------------ Amaliyot tekshiruvi: eng uzoq kutayotgan — birinchi, 24 soatdan oshsa — qizil
const lmsReviewQs = () => {
  const f = S.filter;
  return `status=${f.lrSt || "waiting"}&course=${f.lrC || ""}&mine=${f.lrMine ? 1 : ""}&q=${encodeURIComponent(f.lrQ || "")}`;
};
SCREENS.lms_review = {
  load: () => api("lms/review?" + lmsReviewQs()),
  view(d) {
    const f = S.filter, st = f.lrSt || "waiting";
    const late = d.items.filter((x) => x.status === "review" && (Date.now() - new Date(x.submitted_at).getTime()) > 864e5).length;
    const tools = `<div class="filters"><div class="seg inline">${[["waiting", "Kutayotgan"], ["done", "Tekshirilgan"], ["all", "Hammasi"]].map(([k, n]) => `<button data-act="lms-rf" data-k="lrSt" data-v="${k}" aria-pressed="${st === k}">${n}</button>`).join("")}</div>
      <select class="input sm" data-change="lms-rc"><option value="">Barcha kurslar</option>${d.courses.map((c) => `<option value="${c.id}"${String(c.id) === String(f.lrC || "") ? " selected" : ""}>${esc(c.title)}</option>`).join("")}</select>
      ${d.teacher ? "" : `<button class="chip" data-act="lms-rf" data-k="lrMine" data-v="${f.lrMine ? "" : "1"}" aria-pressed="${!!f.lrMine}">Mening o'quvchilarim</button>`}
      <input class="input q" type="search" placeholder="O'quvchi ismi…" value="${esc(f.lrQ || "")}" data-lms-rq="1" id="lm-rq"></div>`;
    const info = d.teacher ? `<div class="tiny">Faqat sizning o'quvchilaringiz (guruh kuratori yoki biriktirilgan o'qituvchi) ishlari ko'rinadi.</div>` : "";
    const head = st === "waiting" && d.items.length ? `<div class="banner ${late ? "bad" : "brand"}"><span>${icon(late ? "alert" : "inbox", 18)}</span><div class="grow"><b>${d.items.length} ta ish tekshiruvni kutmoqda</b>
      <div class="tiny">${late ? `${late} tasi 24 soatdan ortiq kutmoqda` : "Hammasi 24 soat ichida"} · eng uzoq kutayotgani birinchi</div></div></div>` : "";
    if (!d.items.length) return `${tools}${info}<div class="card">${empty("check", st === "waiting" ? "Tekshirish kerak bo'lgan ish yo'q" : "Ish topilmadi", st === "waiting" ? "Yozma va ovozli javoblar topshirilganda shu yerda chiqadi" : "")}</div>`;
    return `${tools}${info}${head}<div class="card"><div class="list">${d.items.map((x) => {
      const h = (Date.now() - new Date(x.submitted_at).getTime()) / 36e5;
      const wait = x.status === "review" ? pill(h > 24 ? "bad" : h > 12 ? "gold" : "grey", lmsAgo(x.submitted_at)) : pill("ok", `${x.percent}%`);
      return `<div class="item click lm-rv${x.status === "review" && h > 24 ? " late" : ""}" data-act="lms-review" data-id="${x.id}"><div class="avatar xs">${esc(initials(x.student))}</div>
        <div class="grow"><div class="t">${esc(x.student)}</div><div class="s"><span class="lm-dotc" style="background:${esc(x.color || "var(--brand)")}"></span>${esc(x.course)} · ${esc(x.lesson)}</div>
        <div class="s">${esc(lmsModeLabel(x.mode))} · ${esc(fmtDate(x.submitted_at, false))} ${fmtTime(x.submitted_at)}${x.pending ? ` · ${x.pending} ta javob tekshiruvda` : ""}</div></div>${wait}</div>`;
    }).join("")}</div></div>`;
  },
};

async function lmsReviewSheet(id) {
  const d = await run(() => api(`lms/attempts/${id}/review`));
  if (!d) return;
  const a = d.attempt;
  const item = (x, i) => {
    const tk = x.task, open = !x.auto || x.pending;
    const res = x.auto && !x.pending ? (x.correct ? pill("ok", "to'g'ri") : x.score > 0 ? pill("gold", "qisman") : pill("bad", "noto'g'ri")) : x.pending ? pill("gold", "tekshirish kerak") : pill("ok", "tekshirilgan");
    const answer = tk.type === "speaking" || x.has_file ? `<div class="lm-ra" data-ans="${x.answer_id}" data-mime="${esc(x.file_mime || "")}">${x.has_file ? `<span class="tiny">${esc(t("lms_uploading"))}</span>` : "—"}</div>` : "";
    const form = d.can_grade && x.answer_id ? `<details class="lm-grade"${open ? " open" : ""}><summary>${open ? "Baholash" : "Bahoni o'zgartirish / izoh"}</summary>
      <div class="row"><input class="input sm lm-score" type="number" min="0" max="${tk.points}" step="0.5" id="lg-s-${x.answer_id}" value="${x.pending ? "" : x.score}" placeholder="0–${tk.points}">
        <span class="tiny">/ ${tk.points} ball</span><button type="button" class="btn ghost xs" data-act="lms-gmax" data-id="${x.answer_id}" data-v="${tk.points}">max</button></div>
      <textarea class="input" id="lg-c-${x.answer_id}" rows="2" placeholder="Izoh o'quvchiga (ixtiyoriy)">${esc(x.comment || "")}</textarea>
      <button class="btn primary sm" data-act="lms-grade" data-id="${x.answer_id}" data-att="${a.id}">${icon("check", 15)} Saqlash</button></details>` : "";
    return `<section class="card lm-ri${x.pending ? " pend" : ""}"><div class="lt-h"><span class="lt-n">${i + 1}</span><span class="tiny">${esc(tk.label)} · ${tk.points} ball</span><span class="grow"></span>${res}</div>
      <div class="lt-q">${esc(tk.title)}</div>${tk.media ? lmsTaskMedia(tk.media) : ""}
      <div class="lm-rans"><span class="tiny">O'quvchi javobi</span><div class="lm-rtext">${esc(x.answer_text)}</div>${answer}</div>
      ${x.solution_text ? `<div class="tiny">To'g'ri javob: <b>${esc(x.solution_text)}</b></div>` : ""}
      ${!x.pending && x.comment ? `<div class="tiny">Izoh: ${esc(x.comment)}</div>` : ""}${form}</section>`;
  };
  openSheet(`<h3>${esc(d.student.name)}</h3><div class="tiny">${esc(d.course.title)} · ${esc(d.lesson.title)} · ${esc(lmsModeLabel(a.mode))}${a.variant > 1 ? ` · ${a.variant}-variant` : ""}</div>
    <div class="lm-rsum">${a.status === "review" ? pill("gold", "tekshiruvda") : pill("ok", "tekshirilgan")}<b class="num">${a.percent}%</b><span class="tiny">${a.score} / ${a.max_score} ball · ${esc(fmtDate(a.submitted_at, false))} ${fmtTime(a.submitted_at)}</span></div>
    <div class="cards">${d.items.map(item).join("")}</div>`, (root) => {
    root.querySelectorAll("[data-ans]").forEach(async (el) => {
      if (!el.dataset.ans || el.dataset.ans === "null" || !el.querySelector(".tiny")) return;
      try {
        const url = await authBlobUrl(`lms/answers/${el.dataset.ans}/file`);
        const m = el.dataset.mime || "";
        el.innerHTML = m.startsWith("audio/") || m.includes("webm") || m.includes("ogg") ? `<audio controls src="${url}"></audio>`
          : m.startsWith("image/") ? `<img class="mv-img" src="${url}" alt="">` : `<a class="btn soft sm" href="${url}" download>${icon("download", 15)} Faylni ochish</a>`;
      } catch (e) { el.innerHTML = `<span class="tiny c-bad">${esc(e.message)}</span>`; }
    });
  });
}

// ------------------------------------------------------------------ Kutubxona: kurs fayllari bitta joyda (papkalar, ochiq/yopiq)
SCREENS.lms_library = {
  load: () => api("lms/library"),
  prime: (d) => (d.can_add ? { act: "lms-lib-new", label: "Fayl yuklash", ic: "upload" } : null),
  view(d) {
    if (d.locked) return `<div class="card">${empty("lock", "Materiallar yopiq", d.locked)}</div>`;
    const fo = S.filter.llF ?? "", q = (S.filter.llQ || "").toLowerCase();
    const list = d.items.filter((m) => (fo === "" || (m.folder || "") === fo) && (!q || (m.title || "").toLowerCase().includes(q)));
    const chips = `<div class="filters"><input class="input q" type="search" placeholder="Fayl nomi…" value="${esc(S.filter.llQ || "")}" data-lms-lq="1" id="lm-lq"></div><div class="chips">${[["", "Hammasi", d.folders.reduce((n, f) => n + f.count, 0)], ...d.folders.filter((f) => f.name).map((f) => [f.name, f.name, f.count])].map(([v, n, c]) => `<button class="chip" data-act="filter" data-k="llF" data-v="${esc(v)}" aria-pressed="${fo === v}">${v ? icon("folder", 13) : ""} ${esc(n)}<span class="n">${c}</span></button>`).join("")}</div>`;
    const intro = d.can_add ? `<details class="note"><summary>${icon("book", 17)}<span><b>Kurslar uchun fayllar</b> — video, audio, PDF, taqdimot, ish varaqlari. ${d.max_mb} MB gacha.</span><span class="lnk">Batafsil</span></summary><div class="tiny">Darsdagi blokning o'zidan ham yuklash mumkin — fayl shu yerda ham saqlanadi; tayyorini «Kutubxonadan tanlash» orqali qo'yasiz.
      «Ochiq» belgilanganlarini o'quvchilar ham Ta'lim → Kutubxona'da ko'radi.</div></details>` : "";
    if (!list.length) return `${intro}${chips}<div class="card">${empty("book", "Fayl yo'q", d.can_add ? "«Yuklash» bilan qo'shing" : "")}</div>`;
    return `${intro}${chips}<div class="lm-lib">${list.map((m) => {
      const T2 = matT(m);
      return `<button class="lm-li" data-act="lms-lib-open" data-id="${m.id}" style="--mc:${T2.c}"><span class="lm-li-ic">${icon(T2.ic, 20)}</span><span class="grow"><b>${esc(m.title)}</b>
        <span class="tiny">${esc([m.folder, t("mt_" + (m.type || "file")), fmtSize(m.size)].filter(Boolean).join(" · "))}</span></span>${m.public ? pill("ok", "ochiq") : ""}</button>`;
    }).join("")}</div>`;
  },
};

function lmsLibSheet(id) {
  const d = S.data.lms_library, m = d.items.find((x) => x.id === id);
  if (!m) return;
  openSheet(`<h3>${esc(m.title)}</h3>${matViewer(m)}<div class="btns">${matActions({ ...m, can_delete: false })}</div>
    ${d.can_upload ? `<form id="lm-lform" class="lm-form" onsubmit="return false"><div class="field"><label>Nomi</label><input class="input" name="title" value="${esc(m.title)}"></div>
      <div class="field"><label>Papka</label><input class="input" name="folder" value="${esc(m.folder)}" list="lm-folders" placeholder="Masalan: Speaking 1"><datalist id="lm-folders">${d.folders.filter((f) => f.name).map((f) => `<option value="${esc(f.name)}">`).join("")}</datalist></div>
      <label class="check"><input type="checkbox" name="public" ${m.public ? "checked" : ""}><span>Ochiq — o'quvchilar ham kutubxonada ko'radi</span></label></form>
      <div class="btns"><button class="btn primary" data-act="sheet-submit">${icon("check", 16)} Saqlash</button><button class="btn bad" data-act="lms-lib-del" data-id="${m.id}">${icon("trash", 16)} O'chirish</button></div>` : ""}`);
  S.sheetSubmit = async () => {
    const f = lmsFormData($("#lm-lform"));
    if (await run(() => api(`lms/library/${m.id}`, { method: "POST", body: f }), "✅ Saqlandi")) { closeSheet(); load("lms_library", true); }
  };
}

function lmsLibNewSheet() {
  const d = S.data.lms_library || { folders: [] };
  openSheet(`<h3>${icon("upload", 20)} Kutubxonaga qo'shish</h3>
    <div class="seg" id="lm-ln-mode">${[["file", "Fayl"], ["url", "Havola"], ["text", "Matn"]].map(([k, n], i) => `<button data-act="lms-ln-mode" data-v="${k}" aria-pressed="${i === 0}">${n}</button>`).join("")}</div>
    <form id="lm-lnform" class="lm-form" onsubmit="return false">
      <div data-ln="file"><input class="input" type="file" id="lm-ln-file" multiple></div>
      <div data-ln="url" hidden><input class="input" name="url" placeholder="https://… (YouTube, Google Drive, sayt)"></div>
      <div data-ln="text" hidden><textarea class="input" name="text" rows="5" placeholder="Matn"></textarea></div>
      <div class="field"><label>Nomi (bo'sh qolsa — fayl nomi)</label><input class="input" name="title"></div>
      <div class="field"><label>Papka</label><input class="input" name="folder" list="lm-folders2" value="${esc(S.filter.llF || "")}" placeholder="Masalan: Grammar"><datalist id="lm-folders2">${d.folders.filter((f) => f.name).map((f) => `<option value="${esc(f.name)}">`).join("")}</datalist></div>
      <label class="check"><input type="checkbox" name="public"><span>Ochiq — o'quvchilar ham ko'radi</span></label></form>
    <div id="lm-ln-prog" class="tiny"></div><button class="btn primary block" data-act="lms-ln-save">${icon("upload", 18)} Qo'shish</button>`);
}

// ------------------------------------------------------------------ amallar
async function lmsCreateCourse() {
  textSheet({ title: "Yangi kurs", input: `<input class="input" id="sheet-text" placeholder="Masalan: Boshlang'ich Speaking" maxlength="200">`, button: "Yaratish",
    sub: "Kurs qoralama holatida yaratiladi: modullar, darslar va amaliyotni qo'shib, keyin «E'lon qilingan» qilasiz.",
    onSubmit: async () => {
      const title = $("#sheet-text").value.trim();
      if (!title) return toast("Nomini yozing", "bad");
      const r = await run(() => api("lms/courses", { method: "POST", body: { title } }));
      if (r) { closeSheet(); S.filter.lmsC = "structure"; lmsGo("lms_course", { course: r.id }); }
    } });
}
async function lmsAsk(title, value, onOk, ph = "") {
  textSheet({ title, input: `<input class="input" id="sheet-text" value="${esc(value || "")}" placeholder="${esc(ph)}" maxlength="200">`, button: "Saqlash",
    onSubmit: async () => { const v = $("#sheet-text").value.trim(); if (!v) return toast("Bo'sh bo'lmasin", "bad"); await onOk(v); } });
}
const lmsReloadCourse = () => load("lms_course", true);
const lmsReloadEdit = () => load("lms_edit", true);
function lmsFindModule(id) { return S.data.lms_course?.tree.find((m) => m.id === id); }
function lmsFindLesson(id) { for (const m of S.data.lms_course?.tree || []) { const l = m.lessons.find((x) => x.id === id); if (l) return l; } return null; }
async function lmsSaveBlockOrder() {
  const d = S.data.lms_edit;
  render();
  if (!(await run(() => api(`lms/lessons/${d.lesson.id}/blocks/order`, { method: "POST", body: { ids: d.blocks.map((b) => b.id) } })))) lmsReloadEdit();
}
async function lmsDownloadExport(c) {
  try {
    const url = await authBlobUrl(`lms/courses/${c.id}/export`);
    const a = document.createElement("a");
    a.href = url;
    a.download = (c.title || "kurs").replace(/[^\wЀ-ӿ-]+/g, "-").slice(0, 40) + ".json";
    document.body.appendChild(a);
    a.click();
    a.remove();
  } catch (e) { toast(e.message, "bad"); }
}

Object.assign(A, {
  "lms-back": () => lmsBack(),
  "lms-course": (el) => { S.filter.lmsC = "structure"; lmsGo("lms_course", { course: +el.dataset.id }); },
  "lms-lesson": (el) => {
    if (el.dataset.state === "locked") { haptic("error"); return toast(t("lms_locked")); }
    lmsGo("lms_lesson", { lesson: +el.dataset.id }, !!el.dataset.replace && S.tab === "lms_lesson");
  },
  "lms-edit": (el) => { S.filter.lmsE = "content"; lmsGo("lms_edit", { edit: +el.dataset.id }); },
  "lms-attempt": (el) => { S.lms.p.step = 0; lmsGo("lms_attempt", { attempt: +el.dataset.id }); },
  "lms-toc": () => { const d = S.data.lms_lesson; if (d && !(d instanceof Error)) lmsTocSheet(d); },
  "lms-rating": (el) => lmsRatingSheet(el.dataset.p || "week", el.dataset.c || ""),
  "lms-certs": () => lmsCertsSheet(),
  "lms-lib-student": () => lmsLibStudent(),
  noop: () => {},
  // ---- o'quvchi: dars
  "lms-read": async (el) => {
    const r = await run(() => api(`lms/lessons/${el.dataset.id}/read`, { method: "POST", body: {} }));
    if (!r) return;
    toast(r.completed ? t("lms_done") : r.needs_practice ? t("lms_need_practice") : t("saved"), r.completed ? "ok" : undefined);
    load("lms_lesson", true);
  },
  "lms-fb": async (el) => {
    if (await run(() => api(`lms/lessons/${el.dataset.id}/feedback`, { method: "POST", body: { value: +el.dataset.v } }), t("lms_thanks"))) load("lms_lesson", true);
  },
  "lms-start": async (el) => {
    const r = await run(() => api(`lms/lessons/${el.dataset.id}/start`, { method: "POST", body: {} }));
    if (r) { S.lms.p.step = 0; lmsGo("lms_attempt", { attempt: r.id }); }
  },
  "lms-chk": async (el) => {
    if (!(await run(() => api(`lms/blocks/${el.dataset.id}/checklist`, { method: "POST", body: { index: +el.dataset.i, checked: el.checked } })))) el.checked = !el.checked;
    else haptic("select");
  },
  "lms-poll": async (el) => {
    const r = await run(() => api(`lms/blocks/${el.dataset.id}/poll`, { method: "POST", body: { option: +el.dataset.i } }));
    if (!r) return;
    const b = S.data.lms_lesson?.blocks?.find((x) => x.id === +el.dataset.id);
    if (b) { b.results = r; const sec = $("#lb-" + b.id); if (sec) sec.innerHTML = lmsBlockHtml(b); }
  },
  "lms-quiz": async (el) => {
    const key = "q" + el.dataset.id, s = LT[key];
    const r = await run(() => api(`lms/blocks/${el.dataset.id}/quiz`, { method: "POST", body: { answer: s.ans || {} } }));
    if (!r) return;
    s.locked = true;
    s.result = r;
    haptic(r.correct ? "success" : "error");
    const box = $("#ltw-" + key);
    if (box) box.innerHTML = lmsQuizInner(+el.dataset.id);
  },
  "lms-quiz-again": (el) => {
    const key = "q" + el.dataset.id, s = LT[key];
    Object.assign(s, { locked: false, result: null, ans: {} });
    const box = $("#ltw-" + key);
    if (box) box.innerHTML = lmsQuizInner(+el.dataset.id);
  },
  // ---- topshiriq kiritish
  "lt-opt": (el) => {
    const key = el.dataset.k, s = LT[key];
    if (!s || s.locked) return;
    const a = (s.ans = s.ans || {});
    if (s.task.type === "multiple") {
      const set = new Set(a.choices || []);
      set.has(el.dataset.v) ? set.delete(el.dataset.v) : set.add(el.dataset.v);
      a.choices = [...set];
    } else a.choice = el.dataset.v;
    haptic("select");
    ltRedraw(key);
    ltChanged(key);
  },
  "lt-tf": (el) => {
    const key = el.dataset.k, s = LT[key];
    if (!s || s.locked) return;
    s.ans = { value: el.dataset.v === "1" };
    haptic("select");
    ltRedraw(key);
    ltChanged(key);
  },
  "lt-tok": (el) => {
    const key = el.dataset.k, s = LT[key];
    if (!s || s.locked) return;
    s.ans = { tokens: [...(s.ans?.tokens || []), el.dataset.v] };
    haptic("select");
    ltRedraw(key);
    ltChanged(key);
  },
  "lt-untok": (el) => {
    const key = el.dataset.k, s = LT[key];
    if (!s || s.locked) return;
    const tk = [...(s.ans?.tokens || [])];
    tk.splice(+el.dataset.i, 1);
    s.ans = { tokens: tk };
    ltRedraw(key);
    ltChanged(key);
  },
  "lt-rec": (el) => ltRecStart(el.dataset.k),
  "lt-rec-stop": (el) => { const r = LT[el.dataset.k]?.rec?.rec; if (r && r.state === "recording") r.stop(); },
  "lt-play": async (el) => {
    const s = LT[el.dataset.k];
    if (!s?.answer_id) return;
    try {
      const url = await authBlobUrl(`lms/answers/${s.answer_id}/file`);
      if (s.task.type === "speaking") { s.rec = { state: "done", url }; const box = $("#ltr-" + el.dataset.k); if (box) box.innerHTML = ltRecUi(el.dataset.k); }
      else openLink(url);
    } catch (e) { toast(e.message, "bad"); }
  },
  "lt-file": async (el) => {
    const f = el.files?.[0];
    if (!f) return;
    if (f.size > 50 * 1048576) return toast("50 MB dan katta", "bad");
    await lmsUploadAnswer(el.dataset.k, f, f.name);
  },
  "lt-check": async (el) => {
    const key = el.dataset.k, s = LT[key];
    clearTimeout(s.timer);
    const r = await run(() => api(`lms/attempts/${s.aid}/check/${s.task.id}`, { method: "POST", body: { answer: s.ans || {} } }));
    if (!r) return;
    s.locked = true;
    s.result = r;
    haptic(r.correct ? "success" : "error");
    const card = $("#ltw-" + key);
    const d = S.data.lms_attempt;
    if (card && d) { const i = d.tasks.findIndex((x) => x.id === s.task.id); const x = d.tasks[i]; x.locked = true; x.result = r; x.answer = s.ans; card.outerHTML = lmsTaskCard(x, i, d.tasks.length, true, true); }
  },
  "lt-step": (el) => {
    const d = S.data.lms_attempt;
    const i = Math.max(0, Math.min(+el.dataset.i, (d?.tasks.length || 1) - 1));
    S.lms.p.step = i;
    render();
    window.scrollTo({ top: 0 });
  },
  "lt-submit": async (el) => {
    const d = S.data.lms_attempt;
    Object.values(LT).forEach((s) => clearTimeout(s.timer));
    // so'nggi o'zgarishlar serverga yetib borsin
    await Promise.all(d.tasks.map((x) => { const s = LT["a" + x.id]; return s && !s.locked && lmsAnswered(s) ? api(`lms/attempts/${s.aid}/answer/${x.id}`, { method: "POST", body: { answer: s.ans || {} } }).catch(() => {}) : null; }));
    const left = d.tasks.filter((x) => !lmsAnswered(LT["a" + x.id])).length;
    if (left && !(await confirmDialog(t("lms_submit_q", { n: left })))) return;
    const r = await run(() => api(`lms/attempts/${el.dataset.id}/submit`, { method: "POST", body: {} }), t("lms_submit_ok"));
    if (r) { S.lms.p.step = 0; load("lms_attempt", true); window.scrollTo({ top: 0 }); }
  },
  // ---- xodimlar: kurslar
  "lms-new": () => lmsCreateCourse(),
  "lms-ctab": (el) => { S.filter.lmsC = el.dataset.v; S.lmsSub = null; render(); },  // o'quvchilar/statistika — lmsRenderHook yuklaydi
  "lms-course-menu": () => {
    const c = S.data.lms_course.course;
    openSheet(`<h3>${esc(c.title)}</h3><div class="list">
      <button class="method" data-act="lms-cstatus" data-v="${c.status === "published" ? "draft" : "published"}">${icon(c.status === "published" ? "eyeoff" : "send", 18)}<div class="grow"><b>${c.status === "published" ? "Qoralamaga qaytarish" : "E'lon qilish"}</b><div class="tiny">${c.status === "published" ? "O'quvchilar ko'rmay qoladi" : "Kirish huquqi bor o'quvchilar ko'radi"}</div></div></button>
      <button class="method" data-act="lms-cexport">${icon("download", 18)}<div class="grow"><b>JSON eksport</b><div class="tiny">Zaxira yoki boshqa joyga ko'chirish uchun (o'quvchi natijalarisiz)</div></div></button>
      ${c.status !== "archived" ? `<button class="method" data-act="lms-cstatus" data-v="archived">${icon("folder", 18)}<div class="grow"><b>Arxivga</b><div class="tiny">O'quvchilarga yopiladi, natijalar saqlanadi</div></div></button>`
        : `<button class="method danger" data-act="lms-cdel">${icon("trash", 18)}<div class="grow"><b>Butunlay o'chirish</b><div class="tiny">Darslar, topshiriqlar va natijalar o'chadi</div></div></button>`}</div>`);
  },
  "lms-cstatus": async (el) => {
    const c = S.data.lms_course.course;
    if (await run(() => api(`lms/courses/${c.id}`, { method: "POST", body: { status: el.dataset.v } }), "✅ Saqlandi")) { closeSheet(); lmsReloadCourse(); }
  },
  "lms-cexport": () => { closeSheet(); lmsDownloadExport(S.data.lms_course.course); },
  "lms-cdel": async () => {
    const c = S.data.lms_course.course;
    if (!(await confirmDialog(`«${c.title}» butunlay o'chirilsinmi? Qaytarib bo'lmaydi.`))) return;
    if (await run(() => api(`lms/courses/${c.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) { closeSheet(); S.lms.stack = [{ tab: "lms" }]; S.data.lms = undefined; go("lms"); }
  },
  "lms-exode": () => lmsExodeOpen(),
  "lms-exode-file": async (el) => {
    const f = el.files?.[0];
    el.value = "";
    if (!f) return;
    const prog = $("#lm-exup");
    try {
      S.sel.exodeUid = await uploadChunked(f, (p) => { if (prog) prog.textContent = `Yuklanmoqda… ${Math.round(p * 100)}%`; }, "lms/library/chunk");
      if (prog) prog.textContent = "Fayl o'qilmoqda…";
      const r = await api("lms/exode/preview", { method: "POST", body: { upload: { uid: S.sel.exodeUid } } });
      if (prog) prog.textContent = `${f.name} — tayyor`;
      lmsExodePreview(r.courses);
    } catch (e) { if (prog) prog.textContent = ""; toast(e.message, "bad"); }
  },
  "lms-exode-repl": (el) => {
    const list = S.sel.exode || [];
    document.querySelectorAll("[data-exc]").forEach((x) => { if (list[+x.dataset.exc]?.exists) x.checked = el.checked; });
  },
  "lms-exode-start": async () => {
    const list = S.sel.exode || [];
    const only = [...document.querySelectorAll("[data-exc]")].filter((x) => x.checked).map((x) => list[+x.dataset.exc]?.source).filter(Boolean);
    if (!only.length) return toast("Kamida bitta kursni belgilang", "bad");
    const body = { upload: { uid: S.sel.exodeUid }, only, media: $("#lm-exmedia").checked, replace: $("#lm-exrepl").checked, publish: $("#lm-expub").checked };
    if (body.replace && !confirm("Avval ko'chirilgan kurslar o'chirilib, qaytadan yoziladi. O'quvchilarning shu kurslardagi natijalari ham o'chadi. Davom etilsinmi?")) return;
    if (await run(() => api("lms/exode/import", { method: "POST", body }), "Ko'chirish boshlandi")) lmsExodeProgress(null);
  },
  "lms-import": async (el) => {
    const f = el.files?.[0];
    el.value = "";
    if (!f) return;
    let payload;
    try { payload = JSON.parse(await f.text()); } catch (_) { return toast("Fayl JSON emas", "bad"); }
    const r = await run(() => api("lms/courses", { method: "POST", body: { import: payload } }), "✅ Kurs import qilindi (qoralama)");
    if (r) { S.filter.lmsC = "structure"; lmsGo("lms_course", { course: r.id }); }
  },
  "lms-cset": async () => {
    const c = S.data.lms_course.course, f = lmsFormData($("#lm-cset"));
    f.description = $("#lm-cdesc")?.innerHTML || "";
    f.platform_course_id = f.platform_course_id ? +f.platform_course_id : null;
    if (await run(() => api(`lms/courses/${c.id}`, { method: "POST", body: f }), "✅ Saqlandi")) lmsReloadCourse();
  },
  "lms-mnew": () => lmsAsk("Yangi modul", "", async (title) => {
    if (await run(() => api(`lms/courses/${S.data.lms_course.course.id}/modules`, { method: "POST", body: { title } }))) { closeSheet(); lmsReloadCourse(); }
  }, "Masalan: 2-modul. Present Simple"),
  "lms-mmenu": (el) => {
    const m = lmsFindModule(+el.dataset.id);
    openSheet(`<h3>${esc(m.title)}</h3><div class="list">
      <button class="method" data-act="lms-mrename" data-id="${m.id}">${icon("pen", 18)}<div class="grow"><b>Nomini o'zgartirish</b></div></button>
      <button class="method" data-act="lms-mstatus" data-id="${m.id}" data-v="${m.status === "published" ? "draft" : "published"}">${icon(m.status === "published" ? "eyeoff" : "eye", 18)}<div class="grow"><b>${m.status === "published" ? "O'quvchilardan yashirish" : "O'quvchilarga ko'rsatish"}</b></div></button>
      <button class="method danger" data-act="lms-mdel" data-id="${m.id}">${icon("trash", 18)}<div class="grow"><b>Modulni o'chirish</b><div class="tiny">Ichidagi ${m.lessons.length} dars ham o'chadi</div></div></button></div>`);
  },
  "lms-mrename": (el) => { const m = lmsFindModule(+el.dataset.id); lmsAsk("Modul nomi", m.title, async (title) => { if (await run(() => api(`lms/modules/${m.id}`, { method: "POST", body: { title } }))) { closeSheet(); lmsReloadCourse(); } }); },
  "lms-mstatus": async (el) => { if (await run(() => api(`lms/modules/${el.dataset.id}`, { method: "POST", body: { status: el.dataset.v } }), "✅ Saqlandi")) { closeSheet(); lmsReloadCourse(); } },
  "lms-mdel": async (el) => {
    const m = lmsFindModule(+el.dataset.id);
    if (!(await confirmDialog(`«${m.title}» moduli va ichidagi ${m.lessons.length} dars o'chirilsinmi?`))) return;
    if (await run(() => api(`lms/modules/${m.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) { closeSheet(); lmsReloadCourse(); }
  },
  "lms-mmove": (el) => {
    const tree = S.data.lms_course.tree, i = tree.findIndex((m) => m.id === +el.dataset.id), j = i + +el.dataset.d;
    if (i < 0 || j < 0 || j >= tree.length) return;
    [tree[i], tree[j]] = [tree[j], tree[i]];
    lmsSaveLayout(tree);
  },
  "lms-lnew": (el) => lmsAsk("Yangi dars", "", async (title) => {
    const r = await run(() => api(`lms/modules/${el.dataset.id}/lessons`, { method: "POST", body: { title } }));
    if (r) { closeSheet(); S.filter.lmsE = "content"; lmsGo("lms_edit", { edit: r.id }); }
  }, "Masalan: 1.1 Tanishuv"),
  "lms-lmove": (el) => lmsMoveLesson(+el.dataset.id, +el.dataset.d),
  "lms-lmenu": (el) => {
    const l = lmsFindLesson(+el.dataset.id);
    openSheet(`<h3>${esc(l.title)}</h3><div class="list">
      <button class="method" data-act="lms-edit" data-id="${l.id}">${icon("pen", 18)}<div class="grow"><b>Tahrirlash</b><div class="tiny">Bloklar va amaliyot</div></div></button>
      <button class="method" data-act="lms-lpub" data-id="${l.id}" data-v="${l.status === "published" ? "draft" : "published"}">${icon(l.status === "published" ? "eyeoff" : "send", 18)}<div class="grow"><b>${l.status === "published" ? "Qoralamaga qaytarish" : "E'lon qilish"}</b></div></button>
      <button class="method" data-act="lms-lrename" data-id="${l.id}">${icon("type", 18)}<div class="grow"><b>Nomini o'zgartirish</b></div></button>
      <button class="method" data-act="lms-lcopy" data-id="${l.id}">${icon("copy", 18)}<div class="grow"><b>Nusxa olish</b><div class="tiny">Bloklar va topshiriqlar bilan, qoralama bo'lib</div></div></button>
      <button class="method" data-act="lms-lstats" data-id="${l.id}">${icon("chart", 18)}<div class="grow"><b>Statistika</b><div class="tiny">Natijalar va ko'p uchraydigan xatolar</div></div></button>
      <button class="method danger" data-act="lms-ldel" data-id="${l.id}">${icon("trash", 18)}<div class="grow"><b>O'chirish</b></div></button></div>`);
  },
  "lms-lpub": async (el) => {
    if (!(await run(() => api(`lms/lessons/${el.dataset.id}`, { method: "POST", body: { status: el.dataset.v } }), el.dataset.v === "published" ? "✅ E'lon qilindi" : "Qoralamaga qaytarildi"))) return;
    closeSheet(true);
    if (S.tab === "lms_edit") lmsReloadEdit(); else lmsReloadCourse();
  },
  "lms-lrename": (el) => {
    const cur = S.tab === "lms_edit" ? S.data.lms_edit.lesson.title : lmsFindLesson(+el.dataset.id)?.title;
    lmsAsk("Dars nomi", cur, async (title) => {
      if (!(await run(() => api(`lms/lessons/${el.dataset.id}`, { method: "POST", body: { title } })))) return;
      closeSheet();
      if (S.tab === "lms_edit") lmsReloadEdit(); else lmsReloadCourse();
    });
  },
  "lms-lcopy": async (el) => { if (await run(() => api(`lms/lessons/${el.dataset.id}/copy`, { method: "POST", body: {} }), "✅ Nusxa yaratildi (qoralama)")) { closeSheet(); lmsReloadCourse(); } },
  "lms-ldel": async (el) => {
    const l = lmsFindLesson(+el.dataset.id);
    if (!(await confirmDialog(`«${l?.title || "Dars"}» o'chirilsinmi? Bloklar, topshiriqlar va o'quvchi natijalari ham o'chadi.`))) return;
    if (await run(() => api(`lms/lessons/${el.dataset.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) { closeSheet(); lmsReloadCourse(); }
  },
  "lms-lstats": (el) => lmsLessonStats(+el.dataset.id),
  "lms-group": (el) => lmsGroupSheet(el.dataset.id ? +el.dataset.id : null),
  "lms-gdel": async (el) => {
    if (!(await confirmDialog("Guruh o'chirilsinmi? O'quvchilar kursda qoladi, faqat guruhsiz bo'ladi."))) return;
    if (await run(() => api(`lms/groups/${el.dataset.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) lmsReloadCourse();
  },
  "lms-sg": (el) => { S.filter.lmsG = el.dataset.v; lmsSubLoad(); },
  "lms-enroll": () => lmsEnrollSheet(),
  "lms-en-mode": (el) => {
    document.querySelectorAll("#lm-en-mode button").forEach((b) => b.setAttribute("aria-pressed", String(b === el)));
    $("#lm-en-list").hidden = el.dataset.v !== "list";
    $("#lm-en-text").hidden = el.dataset.v !== "text";
  },
  "lms-pk": (el) => { const id = +el.value; el.checked ? S.sel.lmsPick.add(id) : S.sel.lmsPick.delete(id); },
  "lms-en-save": async () => {
    const d = S.data.lms_course, text = $("#lm-en-text").hidden ? "" : $("#lm-en-txt").value.trim();
    const body = { student_ids: $("#lm-en-text").hidden ? [...S.sel.lmsPick] : [], text, group_id: $("#lm-en-g").value ? +$("#lm-en-g").value : null, access_days: $("#lm-en-days").value || null };
    const r = await run(() => api(`lms/courses/${d.course.id}/enroll`, { method: "POST", body }));
    if (!r) return;
    toast(`✅ ${r.added} ta qo'shildi${r.updated ? `, ${r.updated} ta yangilandi` : ""}`, "ok");
    if (r.missing.length) $("#lm-en-out").innerHTML = `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow"><b>Topilmadi: ${r.missing.length}</b><div class="tiny">${esc(r.missing.slice(0, 30).join("; "))}</div></div></div>`;
    else closeSheet();
    S.filter.lmsC = "students";
    render();
    lmsSubLoad();
  },
  "lms-unenroll": async (el) => {
    if (!(await confirmDialog("O'quvchi kursdan chiqarilsinmi? Natijalari saqlanadi."))) return;
    if (await run(() => api(`lms/courses/${S.data.lms_course.course.id}/unenroll`, { method: "POST", body: { user_id: +el.dataset.id } }), "Chiqarildi")) lmsSubLoad();
  },
  // ---- dars muharriri
  "lms-etab": (el) => { S.filter.lmsE = el.dataset.v; render(); },
  "lms-badd": (el) => lmsBlockTypeSheet(el.dataset.after ? +el.dataset.after : null),
  "lms-bnew": async (el) => {
    const d = S.data.lms_edit;
    const r = await run(() => api(`lms/lessons/${d.lesson.id}/blocks`, { method: "POST", body: { type: el.dataset.v, after_id: el.dataset.after ? +el.dataset.after : null } }));
    if (!r) return;
    const at = el.dataset.after ? d.blocks.findIndex((b) => b.id === +el.dataset.after) + 1 : d.blocks.length;
    d.blocks.splice(at, 0, r.block);
    closeSheet(true);
    render();
    if (r.block.type !== "divider") lmsBlockEditor(r.block.id);
  },
  "lms-bedit": (el) => { if (!e_isInteractive()) lmsBlockEditor(+el.dataset.id); },
  "lms-bmove": (el) => {
    const d = S.data.lms_edit, i = d.blocks.findIndex((b) => b.id === +el.dataset.id), j = i + +el.dataset.d;
    if (i < 0 || j < 0 || j >= d.blocks.length) return;
    [d.blocks[i], d.blocks[j]] = [d.blocks[j], d.blocks[i]];
    lmsSaveBlockOrder();
  },
  "lms-bvis": async (el) => {
    const b = S.data.lms_edit.blocks.find((x) => x.id === +el.dataset.id);
    const r = await run(() => api(`lms/blocks/${b.id}`, { method: "POST", body: { visible: !b.visible } }), b.visible ? "Blok o'quvchilardan yashirildi" : "✅ Blok o'quvchilarga ko'rinadi");
    if (r) { Object.assign(b, r.block); render(); }
  },
  "lms-bcopy": async (el) => {
    const d = S.data.lms_edit;
    const r = await run(() => api(`lms/blocks/${el.dataset.id}/copy`, { method: "POST", body: {} }), "✅ Nusxa");
    if (r) { d.blocks.splice(d.blocks.findIndex((b) => b.id === +el.dataset.id) + 1, 0, r.block); render(); }
  },
  "lms-bdel": async (el) => {
    if (!(await confirmDialog("Blok o'chirilsinmi?"))) return;
    if (await run(() => api(`lms/blocks/${el.dataset.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) {
      const d = S.data.lms_edit;
      upOf("b" + el.dataset.id).forEach(upStop);
      d.blocks = d.blocks.filter((b) => b.id !== +el.dataset.id);
      render();
    }
  },
  rte: (el) => {
    const area = $("#" + el.dataset.rte);
    if (!area) return;
    area.focus();
    if (el.dataset.cmd === "createLink") {
      const url = prompt("Havola (https://…)");
      if (url && /^(https?:|mailto:|tel:|tg:)/i.test(url.trim())) document.execCommand("createLink", false, url.trim());
      return;
    }
    document.execCommand(el.dataset.cmd, false, el.dataset.val ? `<${el.dataset.val}>` : null);
  },
  "lms-mpick": (el) => lmsMediaPicker(el.dataset.t),
  "lms-mchoose": (el) => {
    const m = S.sel.lmsLib?.[+el.dataset.id];
    if (!m) return;
    const multi = el.dataset.t === "files" || el.dataset.t === "pin";
    S.sel.lmsMedia = multi ? [...(S.sel.lmsMedia || []).filter((x) => x.id !== m.id), m] : [m];
    lmsMediaDraw(el.dataset.t);
    if (el.dataset.t === "pin") lmsPinSave();
  },
  "lms-munpick": (el) => { S.sel.lmsMedia.splice(+el.dataset.i, 1); lmsMediaDraw(el.dataset.t); if (el.dataset.t === "pin") lmsPinSave(); },
  "lms-mupload": async (el) => {
    const btype = el.dataset.t, t = S.sel.lmsT, d = S.data.lms_edit;
    for (const file of [...(el.files || [])]) {
      const bad = lmsUpCheck(file, btype);
      if (bad) { el.value = ""; haptic("error"); toast(bad, "bad"); continue; }
      if ((btype === "video" || btype === "task") && (await videoIsHevc(file))
        && !(await confirmDialog("Bu video HEVC (iPhone) formatida — ayrim kompyuter va telefonlarda ochilmasligi mumkin. MP4 (H.264) ishonchliroq. Baribir yuklaymizmi?"))) { el.value = ""; continue; }
      upStart({ key: "u" + ++upSeq, t, btype, file, p: 0, title: btype === "files" || btype === "pin" ? "" : lmsUpTitle(file), folder: d?.course?.title || "" });
    }
  },
  "lms-upretry": (el) => { const j = UPL.get(el.dataset.k); if (j) upStart(j); },
  "lms-upstop": async (el) => {
    const j = UPL.get(el.dataset.k);
    if (!j || (!j.err && !(await confirmDialog("Yuklash to'xtatilsinmi?"))) || !UPL.has(j.key)) return;
    upStop(j);
  },
  "lms-pin": () => {
    const d = S.data.lms_edit;
    S.sel.lmsMedia = d.pinned.slice();
    S.sel.lmsT = "p" + d.lesson.id;
    openSheet(`<h3>${icon("file", 20)} Darsga biriktirilgan fayllar</h3><div class="tiny">O'quvchi dars oxirida «Dars materiallari» bo'limida ko'radi va yuklab oladi.</div><div id="lm-media"></div>
      <button class="btn primary block" data-act="close-sheet">Tayyor</button>`, () => { lmsMediaDraw("pin"); lmsMediaPicker("pin"); });
  },
  "lms-unpin": async (el) => {
    const d = S.data.lms_edit;
    S.sel.lmsMedia = d.pinned.filter((m) => m.id !== +el.dataset.id);
    await lmsPinSave();
  },
  // ---- amaliyot sozlamalari va topshiriqlar
  "lms-pmode": (el) => {
    document.querySelectorAll('[data-act="lms-pmode"]').forEach((b) => b.setAttribute("aria-pressed", String(b === el)));
    $('#lm-pset input[name="mode"]').value = el.dataset.v;
    const hints = { learning: "Har bir javob darhol tekshiriladi, to'g'ri javob va izoh ko'rinadi. Mashq qilish uchun.", test: "Natija oxirida chiqadi: qaysi javob to'g'ri/noto'g'ri — ko'rinadi, to'g'ri javob ko'rsatilmaydi.", exam: "Faqat umumiy ball ko'rinadi. Odatda vaqt va urinish cheklanadi." };
    $("#lm-pmode-h").textContent = hints[el.dataset.v] || "";
  },
  "lms-pset": async () => {
    const d = S.data.lms_edit, f = lmsFormData($("#lm-pset"));
    const r = await run(() => api(`lms/lessons/${d.lesson.id}`, { method: "POST", body: { practice: f } }), "✅ Saqlandi");
    if (r) { d.lesson = r.lesson; render(); }
  },
  "lms-var": (el) => { S.filter.lmsV = +el.dataset.v; render(); },
  "lms-var-add": () => {
    const d = S.data.lms_edit, all = [...new Set([...(d.variants || [1]), ...(S.sel.lmsVarExtra || [])])];
    const v = Math.max(...all) + 1;
    if (v > 20) return toast("20 tagacha variant", "bad");
    S.sel.lmsVarExtra = [...(S.sel.lmsVarExtra || []), v];
    S.filter.lmsV = v;
    render();
  },
  "lms-tadd": (el) => {
    const d = S.data.lms_edit;
    openSheet(`<h3>Topshiriq turi</h3><div class="lm-types">${d.meta.task_types.map((x) => `<button class="lm-type" data-act="lms-tnew" data-v="${x.id}" data-var="${el.dataset.v}">
      <span class="lm-ic ${x.auto ? "brand" : "gold"}">${icon(x.id === "speaking" ? "mic" : x.id === "essay" ? "pen" : "check", 18)}</span><span><b>${esc(x.label)}</b><span class="tiny">${x.auto ? "avtomatik tekshiriladi" : "o'qituvchi tekshiradi"}</span></span></button>`).join("")}</div>`);
  },
  "lms-tnew": async (el) => {
    const d = S.data.lms_edit;
    const r = await run(() => api(`lms/lessons/${d.lesson.id}/tasks`, { method: "POST", body: { type: el.dataset.v, variant: +el.dataset.var || 1 } }));
    if (!r) return;
    d.tasks.push(r.task);
    d.variants = [...new Set([...(d.variants || []), r.task.variant])];
    closeSheet(true);
    render();
    lmsTaskEditor(r.task.id);
  },
  "lms-tedit": (el) => lmsTaskEditor(+el.dataset.id),
  "lms-tmove": async (el) => {
    const d = S.data.lms_edit, x = d.tasks.find((t2) => t2.id === +el.dataset.id);
    const same = d.tasks.filter((t2) => t2.variant === x.variant);
    const i = same.indexOf(x), j = i + +el.dataset.d;
    if (j < 0 || j >= same.length) return;
    [same[i], same[j]] = [same[j], same[i]];
    d.tasks = [...d.tasks.filter((t2) => t2.variant !== x.variant), ...same];
    render();
    if (!(await run(() => api(`lms/lessons/${d.lesson.id}/tasks/order`, { method: "POST", body: { ids: same.map((t2) => t2.id) } })))) lmsReloadEdit();
  },
  "lms-tcopy": async (el) => { if (await run(() => api(`lms/tasks/${el.dataset.id}/copy`, { method: "POST", body: {} }), "✅ Nusxa")) lmsReloadEdit(); },
  "lms-tbank": async (el) => { await run(() => api(`lms/tasks/${el.dataset.id}/bank`, { method: "POST", body: {} }), "✅ Savollar bazasiga saqlandi"); },
  "lms-tdel": async (el) => {
    if (!(await confirmDialog("Topshiriq o'chirilsinmi? O'quvchilarning shu topshiriqqa javoblari natijada hisobga olinmay qoladi."))) return;
    if (await run(() => api(`lms/tasks/${el.dataset.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) {
      const d = S.data.lms_edit;
      d.tasks = d.tasks.filter((x) => x.id !== +el.dataset.id);
      render();
    }
  },
  "lms-optadd": () => {
    const tk = lmsTaskCollect();
    const ids = new Set((tk.data.options || []).map((o) => o.id));
    let n = (tk.data.options || []).length + 1;
    while (ids.has("o" + n)) n += 1;
    tk.data.options = [...(tk.data.options || []), { id: "o" + n, text: "" }];
    lmsTaskRedraw();
  },
  "lms-optdel": (el) => {
    const tk = lmsTaskCollect();
    if ((tk.data.options || []).length <= 2) return toast("Kamida 2 ta variant", "bad");
    tk.data.options.splice(+el.dataset.i, 1);
    lmsTaskRedraw();
  },
  "lms-pairadd": () => { const tk = lmsTaskCollect(); tk.data.pairs = [...(tk.data.pairs || []), { left: "", right: "" }]; lmsTaskRedraw(); },
  "lms-pairdel": (el) => { const tk = lmsTaskCollect(); tk.data.pairs.splice(+el.dataset.i, 1); lmsTaskRedraw(); },
  "lms-qtype": (el) => {
    const tk = lmsTaskCollect();
    tk.type = el.value;
    tk.data = { single: { options: [{ id: "o1", text: "" }, { id: "o2", text: "" }], correct: "o1" }, multiple: { options: [{ id: "o1", text: "" }, { id: "o2", text: "" }], correct: [] },
      true_false: { correct: true }, short: { accepted: [] }, fill_gaps: { text: "", mode: "input", extra_words: [] } }[el.value];
    lmsTaskRedraw();
  },
  "lms-timport": (el) => lmsImportSheet(+el.dataset.v || 1),
  "lms-timp-check": async (el) => {
    const d = S.data.lms_edit;
    const r = await run(() => api(`lms/lessons/${d.lesson.id}/tasks/import`, { method: "POST", body: { text: $("#lm-imp").value, variant: +el.dataset.v, preview: true } }));
    if (!r) return;
    $("#lm-imp-res").innerHTML = `${r.errors.length ? `<div class="banner bad"><span>${icon("alert", 18)}</span><div class="grow"><b>Xatolar: ${r.errors.length}</b>${r.errors.map((x) => `<div class="tiny">${esc(x)}</div>`).join("")}</div></div>` : ""}
      ${r.tasks.length ? `<div class="banner ok"><span>${icon("check", 18)}</span><div class="grow"><b>${r.tasks.length} ta topshiriq tayyor</b>${r.tasks.map((x, i) => `<div class="tiny">${i + 1}. ${esc(x.label)} — ${esc(x.title)}</div>`).join("")}</div></div>` : ""}`;
  },
  "lms-timp-run": async (el) => {
    const d = S.data.lms_edit;
    const r = await run(() => api(`lms/lessons/${d.lesson.id}/tasks/import`, { method: "POST", body: { text: $("#lm-imp").value, variant: +el.dataset.v } }));
    if (!r) return;
    if (r.errors.length) { A["lms-timp-check"](el); return toast("Xatolarni tuzating — hech narsa qo'shilmadi", "bad"); }
    toast(`✅ ${r.created} ta topshiriq qo'shildi`, "ok");
    closeSheet();
    lmsReloadEdit();
  },
  "lms-tfrombank": (el) => lmsBankSheet(+el.dataset.v || 1),
  "lms-bk": (el) => { const id = +el.value; el.checked ? S.sel.lmsBank.add(id) : S.sel.lmsBank.delete(id); },
  "lms-bk-add": async () => {
    const d = S.data.lms_edit;
    if (!S.sel.lmsBank?.size) return toast("Topshiriq tanlang", "bad");
    const r = await run(() => api(`lms/lessons/${d.lesson.id}/tasks/from-bank`, { method: "POST", body: { ids: [...S.sel.lmsBank] } }));
    if (r) { toast(`✅ ${r.added} ta qo'shildi`, "ok"); closeSheet(); lmsReloadEdit(); }
  },
  "lms-bkdel": async (el) => {
    if (!(await confirmDialog("Bazadan o'chirilsinmi? Darslardagi nusxalar qoladi."))) return;
    if (await run(() => api(`lms/bank/${el.dataset.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) lmsBankSheet(1);
  },
  // ---- tekshiruv
  "lms-rf": (el) => { S.filter[el.dataset.k] = el.dataset.v; load("lms_review"); },
  "lms-rc": (el) => { S.filter.lrC = el.value; load("lms_review"); },
  "lms-review": (el) => lmsReviewSheet(+el.dataset.id),
  "lms-gmax": (el) => { const i = $("#lg-s-" + el.dataset.id); if (i) i.value = el.dataset.v; },
  "lms-grade": async (el) => {
    const id = el.dataset.id, score = $("#lg-s-" + id).value;
    if (score === "") return toast("Ball kiriting", "bad");
    const r = await run(() => api(`lms/answers/${id}/grade`, { method: "POST", body: { score: +score, comment: $("#lg-c-" + id).value } }), "✅ Baholandi");
    if (!r) return;
    load("lms_review", true);
    lmsReviewSheet(+el.dataset.att);
  },
  // ---- kutubxona
  "lms-lib-open": (el) => lmsLibSheet(+el.dataset.id),
  "lms-lib-new": () => lmsLibNewSheet(),
  "lms-lib-del": async (el) => {
    if (!(await confirmDialog("Fayl o'chirilsinmi? Darslardagi bloklarda ham ko'rinmay qoladi."))) return;
    if (await run(() => api(`lms/library/${el.dataset.id}/delete`, { method: "POST", body: {} }), "🗑 O'chirildi")) { closeSheet(); load("lms_library", true); }
  },
  "lms-ln-mode": (el) => {
    document.querySelectorAll("#lm-ln-mode button").forEach((b) => b.setAttribute("aria-pressed", String(b === el)));
    document.querySelectorAll("[data-ln]").forEach((x) => { x.hidden = x.dataset.ln !== el.dataset.v; });
    S.sel.lmsLn = el.dataset.v;
  },
  "lms-ln-save": async (el) => {
    const mode = S.sel.lmsLn || "file", f = lmsFormData($("#lm-lnform")), prog = $("#lm-ln-prog");
    el.disabled = true;
    try {
      if (mode === "file") {
        const files = [...($("#lm-ln-file").files || [])];
        if (!files.length) throw new Error("Fayl tanlang");
        const max = S.data.lms_library?.max_mb || 500, big = files.find((x) => x.size > max * 1048576);
        if (big) throw new Error(`${big.name} — ${mbText(max)} dan oshmasin`);
        for (const [i, file] of files.entries()) {
          await lmsLibUpload(file, { title: files.length === 1 ? f.title : "", folder: f.folder, isPublic: f.public,
            onProgress: (p) => { prog.textContent = `${files.length > 1 ? `${i + 1}/${files.length} · ` : ""}${file.name}: ${Math.round(p * 100)}%`; } });
        }
      } else {
        await api("lms/library", { method: "POST", body: { [mode]: f[mode], title: f.title, folder: f.folder, public: f.public } });
      }
      toast("✅ Qo'shildi", "ok");
      S.sel.lmsLn = "file";
      closeSheet();
      load("lms_library", true);
    } catch (e) { toast(e.message, "bad"); el.disabled = false; }
  },
});

// Blok ichidagi tugma/savol bosilganda muharrir ochilmasin
let lmsLastClick = null;
document.addEventListener("click", (e) => { lmsLastClick = e.target; }, true);
function e_isInteractive() { return !!lmsLastClick?.closest?.("a, audio, video, iframe, input, select, textarea, details summary"); }

async function lmsPinSave() {
  const d = S.data.lms_edit;
  const ids = (S.sel.lmsMedia || []).map((m) => m.id);
  const r = await run(() => api(`lms/lessons/${d.lesson.id}`, { method: "POST", body: { pinned: ids } }));
  if (r) { d.pinned = (S.sel.lmsMedia || []).slice(); d.lesson = r.lesson; if (!S.sheet) render(); }
}

// Qidiruv maydonlari (yozish to'xtagach yuklanadi)
let lmsSearchTimer = null;
document.addEventListener("input", (e) => {
  const el = e.target;
  if (!el.dataset) return;
  const later = (fn, ms = 350) => { clearTimeout(lmsSearchTimer); lmsSearchTimer = setTimeout(fn, ms); };
  if (el.dataset.lmsSearch) later(() => { S.filter.lmsQ = el.value; lmsSubLoad().then(() => { const q = $("#lm-sq"); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } }); });
  else if (el.dataset.lmsPick) later(lmsPickLoad);
  else if (el.dataset.lmsBank) later(() => lmsBankSheet(+el.dataset.lmsBank));
  else if (el.dataset.lmsRq) later(async () => { S.filter.lrQ = el.value; await load("lms_review", true); const q = $("#lm-rq"); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } });
  else if (el.dataset.lmsLq) later(() => { S.filter.llQ = el.value; render(); const q = $("#lm-lq"); if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); } }, 200);
});
// Kurs sahifasi chizilgach — tanlangan bo'lim (o'quvchilar/statistika) ma'lumoti
const lmsRenderHook = () => { if (S.tab === "lms_course" && ["students", "stats"].includes(S.filter.lmsC) && $("#lm-sub") && !$("#lm-sub").dataset.loaded) { $("#lm-sub").dataset.loaded = "1"; lmsSubLoad(); } };
// Matnni nusxalashdan himoya (kurs sozlamasi)
document.addEventListener("contextmenu", (e) => { if (e.target.closest?.(".noselect")) e.preventDefault(); });
document.addEventListener("copy", (e) => { if (e.target.closest?.(".noselect") || window.getSelection()?.anchorNode?.parentElement?.closest?.(".noselect")) e.preventDefault(); });

// ------------------------------------------------------------------ materiallar himoyasi
// Brauzer operatsion tizimning skrinshoti, ekran yozuvi yoki Zoom/Meet ekran ulashishini 100% to'sa olmaydi. Shuning uchun:
// material ko'rinib turganda ekranda ism + ID + vaqt belgisi (ekran ulashilsa ham, yozib olinsa ham — kim tarqatgani ko'rinadi),
// belgilash/nusxalash/chop etish/yuklab olish yo'q, video — o'zimizning to'liq ekranda (belgi bilan), skrinshot tugmasi —
// ekran qorayadi va urinish rahbar jurnaliga yoziladi. Faqat o'qituvchi (boshqa odam yuklagan material) va o'quvchida.
Object.assign(T.uz, { mat_prot_view: "Himoyalangan: faqat ilovada ko'rish", mat_prot_tg: "Himoyalangan: Telegram'da ochiladi, saqlab/uzatib bo'lmaydi", mat_prot_short: "Himoyalangan", prot_shot: "⛔ Skrinshot olish taqiqlangan — urinish jurnalga yozildi", prot_print: "⛔ Materialni chop etish va saqlash taqiqlangan", prot_fs: "To'liq ekran" });
Object.assign(T.ru, { mat_prot_view: "Защищено: только просмотр в приложении", mat_prot_tg: "Защищено: откроется в Telegram без сохранения/пересылки", mat_prot_short: "Защищено", prot_shot: "⛔ Скриншоты запрещены — попытка записана в журнал", prot_print: "⛔ Печать и сохранение материалов запрещены", prot_fs: "Во весь экран" });
Object.assign(T.en, { mat_prot_view: "Protected: view in the app only", mat_prot_tg: "Protected: opens in Telegram, no saving/forwarding", mat_prot_short: "Protected", prot_shot: "⛔ Screenshots are not allowed — the attempt was logged", prot_print: "⛔ Printing and saving materials is not allowed", prot_fs: "Full screen" });
const prot = () => !!S.me?.protect?.on;
// Kurs/kutubxona — doim; o'quvchida — hamma material; o'qituvchida — faqat boshqa odam yuklagan material ([data-vo])
const PROT_TABS = new Set(["lms_course", "lms_lesson", "lms_attempt", "lms_library"]);
const PROT_SEL = ".mv, .mv-pdf, .pdf-pages, .viewer, .lm-lesson, .lm-file, video";
const xmlEsc = (x) => String(x).replace(/[<>&"']/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&apos;" })[c]);
const wmStamp = () => { const d = new Date(); return `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
// Kulrang yarim shaffof matn — oq sahifada ham, qora videoda ham ko'rinadi
function wmTile() {
  const w = 380, h = 210;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}"><g transform="rotate(-22 ${w / 2} ${h / 2})" text-anchor="middle" font-family="system-ui,-apple-system,Segoe UI,Roboto,sans-serif" fill="rgb(128,128,128)" fill-opacity=".26">`
    + `<text x="${w / 2}" y="${h / 2 - 6}" font-size="15" font-weight="700">${xmlEsc(S.me.protect.mark)}</text><text x="${w / 2}" y="${h / 2 + 14}" font-size="12" font-weight="600">${xmlEsc(wmStamp())}</text></g></svg>`;
  return `url("data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}")`;
}
// PDF sahifasining o'ziga belgi (canvas'dan rasm olinsa ham ism qoladi)
function wmCanvas(c) {
  const g = c.getContext("2d"), k = c.width / 640, text = `${S.me.protect.mark} · ${wmStamp()}`;
  const dx = 440 * k, dy = 150 * k, R = Math.hypot(c.width, c.height);
  g.save();
  g.fillStyle = "rgba(128,128,128,.24)";
  g.font = `700 ${Math.max(10, Math.round(15 * k))}px system-ui, -apple-system, Segoe UI, Roboto, sans-serif`;
  g.textAlign = "center";
  g.translate(c.width / 2, c.height / 2);
  g.rotate(-0.38);
  for (let row = 0, y = -R; y < R; y += dy, row++) for (let x = -R + (row % 2) * dx / 2; x < R; x += dx) g.fillText(text, x, y);
  g.restore();
}
let wmMin = "", wmRaf = 0;
function wmSync() {
  const html = document.documentElement, p = prot();
  html.classList.toggle("prot", p);
  if (!$(".vwrap.theater")) html.classList.remove("theater-on");
  const student = S.me?.user?.role === "student";
  const on = p && (PROT_TABS.has(S.tab) || !!document.querySelector("[data-vo]")
    || (student && (S.tab === "study" || !!document.querySelector(PROT_SEL))));
  html.classList.toggle("wm-on", on);
  if (!p) return;
  document.querySelectorAll("video:not([data-guard])").forEach(vGuard);
  if (!on) return;
  let el = $("#wm");
  if (!el) { el = document.createElement("div"); el.id = "wm"; el.setAttribute("aria-hidden", "true"); document.body.appendChild(el); }
  const st = wmStamp();
  if (wmMin !== st) { wmMin = st; el.style.backgroundImage = wmTile(); }
}
new MutationObserver(() => { if (!wmRaf) wmRaf = requestAnimationFrame(() => { wmRaf = 0; wmSync(); }); }).observe(document.body, { childList: true, subtree: true });
setInterval(() => { if (prot()) wmSync(); }, 20000);
// Darsda bir nechta audio bor: birini bossa, oldingisi to'xtaydi
document.addEventListener("play", (e) => {
  const box = e.target.closest?.(".lm-lesson");
  if (box) box.querySelectorAll("audio,video").forEach((x) => { if (x !== e.target && !x.paused) x.pause(); });
}, true);
// Video: yuklab olish / boshqa oynaga chiqarish (PiP) / tizim to'liq ekrani yo'q — o'zimizning to'liq ekran (belgi ustida qoladi)
function vGuard(v) {
  v.dataset.guard = "1";
  v.setAttribute("controlsList", "nodownload nofullscreen noremoteplayback");
  v.setAttribute("disablepictureinpicture", "");
  v.disablePictureInPicture = true;
  v.addEventListener("webkitbeginfullscreen", () => { try { v.webkitExitFullscreen(); } catch (_) { /* */ } });
  if (!v.controls || v.closest(".vwrap") || !v.parentNode) return;
  const w = document.createElement("div");
  w.className = "vwrap";
  v.parentNode.insertBefore(w, v);
  w.appendChild(v);
  w.insertAdjacentHTML("beforeend", `<button class="vfs" data-act="vfs" title="${esc(t("prot_fs"))}" aria-label="${esc(t("prot_fs"))}">${icon("expand", 18)}</button>`);
}
document.addEventListener("fullscreenchange", () => { if (prot() && document.fullscreenElement?.tagName === "VIDEO") document.exitFullscreen().catch(() => {}); });
function vfsSet(w, on) {
  const b = w.querySelector(".vfs");
  if (on) {
    w._home = { parent: w.parentNode, next: w.nextSibling };  // varaq ichida «transform» bor — to'liq ekran uchun body'ga ko'chadi
    document.body.appendChild(w);
  } else if (w._home?.parent?.isConnected) w._home.parent.insertBefore(w, w._home.next);
  else w.remove();
  w.classList.toggle("theater", on);
  document.documentElement.classList.toggle("theater-on", on);
  if (b) b.innerHTML = icon(on ? "x" : "expand", 18);
  try {
    if (on) { if (tg?.isVersionAtLeast?.("8.0")) tg.requestFullscreen(); else document.documentElement.requestFullscreen?.().catch(() => {}); }
    else if (tg?.isFullscreen) tg.exitFullscreen();
    else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  } catch (_) { /* eski klient */ }
}
function vfsExit() {
  const w = $(".vwrap.theater");
  if (!w) return false;
  vfsSet(w, false);
  return true;
}
const protEditable = (el) => !!el?.closest?.("input, textarea, [contenteditable=''], [contenteditable='true']");
const wmOn = () => document.documentElement.classList.contains("wm-on");
function protRef() {
  const mv = document.querySelector("#sheet-root .mv[data-mat]");
  if (mv) return { material_id: +mv.dataset.mat };
  if (S.tab === "lms_lesson" && S.lms?.p?.lesson) return { lms_lesson_id: +S.lms.p.lesson };
  return { title: secsFor(S.me.user.role).find((x) => x.id === S.tab)?.label || S.tab };
}
const protLog = (event) => { if (wmOn()) api("protect/event", { method: "POST", body: { event, ...protRef() } }).catch(() => {}); };
let shotAt = 0;
function shotGuard() {
  const html = document.documentElement;
  html.classList.add("shot");
  setTimeout(() => html.classList.remove("shot"), 1600);
  try { navigator.clipboard?.writeText?.("Lisan Academy — himoyalangan material").catch(() => {}); } catch (_) { /* */ }
  if (Date.now() - shotAt < 3000) return;
  shotAt = Date.now();
  protLog("shot");
  toast(t("prot_shot"), "bad");
}
document.addEventListener("keydown", (e) => {
  if (!prot()) return;
  const k = (e.key || "").toLowerCase();
  if ((e.ctrlKey || e.metaKey) && (k === "p" || k === "s")) { e.preventDefault(); toast(t("prot_print"), "bad"); if (k === "p") protLog("print"); }
  else if (e.metaKey && e.shiftKey && ["3", "4", "5", "#", "$", "%"].includes(e.key)) shotGuard();  // macOS
});
document.addEventListener("keyup", (e) => { if (e.key === "PrintScreen" && prot()) shotGuard(); });
window.addEventListener("beforeprint", () => { if (prot()) protLog("print"); });
document.addEventListener("contextmenu", (e) => { if (wmOn() && !protEditable(e.target)) e.preventDefault(); });
for (const ev of ["copy", "cut"]) document.addEventListener(ev, (e) => { if (wmOn() && !protEditable(e.target)) e.preventDefault(); });
document.addEventListener("dragstart", (e) => { if (wmOn() && e.target.closest?.("img, video, canvas, a")) e.preventDefault(); });

// ------------------------------------------------------------------ tezkor qidiruv (Ctrl/⌘ K): bo'limlar, amallar, o'quvchilar
const normQ = (s) => String(s || "").toLowerCase().replace(/[ʻʼ'`‘’]/g, "").replace(/\s+/g, " ").trim();
const CMD_KINDS = ["Bo'limlar", "O'quvchilar", "Amallar"];
function cmdItems(q) {
  const role = S.me.user.role, nq = normQ(q);
  const nav = secsFor(role).map((x) => ({ kind: "Bo'limlar", ic: x.ic, label: x.label, sub: [x.g, hubOf(x.id)?.label].filter((n) => n && n !== x.label).join(" · "), run: () => go(x.id) }));
  const acts = [
    { kind: "Amallar", ic: "refresh", label: "Sahifani yangilash", run: () => load(S.tab) },
    { kind: "Amallar", ic: isDark() ? "sun" : "moon", label: themeLabel(), run: () => A.theme() },
    S.wide && { kind: "Amallar", ic: "rail", label: S.rail ? "Menyuni yoyish" : "Menyuni yig'ish", run: () => A.rail() },
    S.me.can_switch && { kind: "Amallar", ic: "eye", label: actLabel(), run: () => actSheet() },
    S.me.profile && { kind: "Amallar", ic: "user", label: "Mening profilim", run: () => profileSheet("me") },
    PANEL && { kind: "Amallar", ic: "logout", label: "Paneldan chiqish", run: () => A.logout() },
  ].filter(Boolean);
  const hit = [...nav, ...acts].filter((x) => !nq || normQ(x.label + " " + x.sub).includes(nq));
  const score = (x) => CMD_KINDS.indexOf(x.kind) * 2 + (nq && normQ(x.label).startsWith(nq) ? 0 : 1);
  return [...hit, ...(S.cmd.people || [])].map((x, i) => [x, i]).sort((a, b) => score(a[0]) - score(b[0]) || a[1] - b[1]).map((p) => p[0]);
}
function cmdOpen() {
  if (S.cmd) return cmdClose();
  if (!S.me || S.me.user.role === "student") return;
  if (S.sheet) closeSheet(true);
  S.cmd = { q: "", i: 0, people: [], items: [] };
  const root = document.createElement("div");
  root.id = "cmdk";
  root.innerHTML = `<div class="backdrop" data-cmd="close"></div><div class="cmdk" role="dialog" aria-modal="true" aria-label="Qidirish">
    <div class="cmdk-in">${icon("search", 18)}<input id="cmdk-q" type="text" placeholder="Bo'lim, amal yoki o'quvchi ismi…" autocomplete="off" spellcheck="false"
      role="combobox" aria-expanded="true" aria-controls="cmdk-list"><kbd>Esc</kbd></div>
    <div class="cmdk-list" id="cmdk-list" role="listbox"></div>
    <div class="cmdk-foot"><span><kbd>↑</kbd> <kbd>↓</kbd> tanlash</span><span><kbd>Enter</kbd> ochish</span><span><kbd>Esc</kbd> yopish</span></div></div>`;
  document.body.appendChild(root);
  const inp = $("#cmdk-q");
  inp.addEventListener("input", () => { S.cmd.q = inp.value; S.cmd.i = 0; cmdDraw(); cmdPeople(); });
  inp.addEventListener("keydown", (e) => {
    const n = S.cmd.items.length;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (n) { S.cmd.i = (S.cmd.i + (e.key === "ArrowDown" ? 1 : n - 1)) % n; cmdMark(); }
    } else if (e.key === "Enter") { e.preventDefault(); cmdRun(S.cmd.i); }
  });
  root.addEventListener("click", (e) => {
    if (e.target.closest("[data-cmd=close]")) return cmdClose();
    const it = e.target.closest("[data-ci]");
    if (it) cmdRun(+it.dataset.ci);
  });
  root.addEventListener("mousemove", (e) => { const it = e.target.closest("[data-ci]"); if (it && +it.dataset.ci !== S.cmd.i) { S.cmd.i = +it.dataset.ci; cmdMark(false); } });
  cmdDraw();
  inp.focus();
}
function cmdClose() { $("#cmdk")?.remove(); S.cmd = null; }
function cmdRun(i) { const x = S.cmd?.items[i]; cmdClose(); if (x) x.run(); }
function cmdMark(scroll = true) {
  document.querySelectorAll("#cmdk-list [data-ci]").forEach((el) => {
    const on = +el.dataset.ci === S.cmd.i;
    el.setAttribute("aria-selected", String(on));
    if (on && scroll) el.scrollIntoView({ block: "nearest" });
  });
}
function cmdDraw() {
  const list = $("#cmdk-list");
  if (!list) return;
  const items = (S.cmd.items = cmdItems(S.cmd.q));
  if (!items.length) { list.innerHTML = `<div class="cmdk-empty">${S.cmd.busy ? "Qidirilmoqda…" : "Hech narsa topilmadi"}</div>`; return; }
  let html = "", kind = "";
  items.forEach((x, i) => {
    if (x.kind !== kind) { kind = x.kind; html += `<div class="cmdk-g">${esc(kind)}</div>`; }
    html += `<div class="cmdk-it" role="option" id="ci-${i}" data-ci="${i}" aria-selected="${i === S.cmd.i}">${icon(x.ic, 17)}<span class="grow">${esc(x.label)}</span>${x.sub ? `<span class="tiny">${esc(x.sub)}</span>` : ""}</div>`;
  });
  list.innerHTML = html;
}
let cmdTimer = null;
function cmdPeople() {
  clearTimeout(cmdTimer);
  const q = S.cmd.q.trim();
  if (q.length < 2 || !can("students.view")) {
    if (S.cmd.people.length) { S.cmd.people = []; cmdDraw(); }
    return;
  }
  cmdTimer = setTimeout(async () => {
    S.cmd.busy = true;
    try {
      const d = await api("students?q=" + encodeURIComponent(q));
      if (!S.cmd || S.cmd.q.trim() !== q) return;
      S.cmd.people = (d.students || []).slice(0, 6).map((p) => ({ kind: "O'quvchilar", ic: "user", label: p.name, sub: p.teacher || p.phone || "",
        run: () => studentSheet(+p.id) }));
      S.cmd.busy = false;
      cmdDraw();
    } catch (_) { if (S.cmd) S.cmd.busy = false; }
  }, 220);
}
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === "k") { e.preventDefault(); cmdOpen(); return; }
  if (e.key === "Escape" && S.cmd) { e.stopImmediatePropagation(); cmdClose(); return; }
  if (e.key === "/" && !S.cmd && !S.sheet && S.wide && !e.target.closest?.("input,textarea,select,[contenteditable]")) { e.preventDefault(); cmdOpen(); }
}, true);

// ------------------------------------------------------------------ IP telefoniya oynasi (RingCentral Embeddable)
// Rasmiy oyna alohida iframe'da turadi: panel kodiga ham, sessiyaga ham kira olmaydi. Ular faqat postMessage bilan gaplashadi.
const PH = { box: null, frame: null, open: false, logged: false, ready: false, active: false, want: null, who: null, seen: "", login: null };
// Panel (brauzer): RingCentral kirish oynasini o'zi ochadi. Botdagi ilova: Telegram ichida yangi oyna yo'q — kirish brauzerda (phoneLogin).
const phoneSrc = () => (PANEL ? S.me?.phone?.src : S.me?.phone?.app_src);
const phoneOn = () => !!phoneSrc() && !!navigator.mediaDevices?.getUserMedia;
const phoneMem = (v) => { try { if (v === undefined) return localStorage.getItem("ph-on") === "1"; localStorage.setItem("ph-on", v ? "1" : "0"); } catch (_) { /* */ } return false; };
function phoneSync() {  // kirgandan keyin: tugma chiqadi, avval ishlatgan bo'lsa oyna orqada yuklanadi (kiruvchi qo'ng'iroq jiringlashi uchun)
  document.body.classList.toggle("has-ph", phoneOn());
  if (!phoneOn()) { PH.box?.remove(); Object.assign(PH, { box: null, frame: null, open: false, logged: false, ready: false, active: false, who: null, login: null }); return; }
  if (!PH.box) {
    PH.box = document.createElement("div");
    PH.box.id = "ph";
    PH.box.innerHTML = `<section class="ph-win" role="dialog" aria-label="Telefon — RingCentral"><div class="ph-top"><button class="btn ghost sm" data-act="ph-toggle" aria-label="Yig'ish">${icon("chevL", 20)}</button><b class="grow">Telefon</b>
        <button class="btn soft sm" data-act="ph-app">RingCentral ilovasida</button></div><div class="ph-who" hidden></div><div class="ph-body"><div class="ph-login" hidden></div></div></section>
      <button class="ph-btn" data-act="ph-toggle" aria-expanded="false" title="Telefon — RingCentral">${icon("phone", 20)}<span>Telefon</span><i class="dot"></i></button>`;
    document.body.append(PH.box);
  }
  if (phoneMem()) phoneMount();
}
function phoneMount() {
  if (PH.frame || !PH.box) return;
  PH.frame = document.createElement("iframe");
  PH.frame.title = "RingCentral";
  PH.frame.allow = "autoplay; microphone";
  PH.frame.src = phoneSrc();
  PH.box.querySelector(".ph-body").append(PH.frame);
}
function phoneShow(on) {
  if (!PH.box) return;
  if (on) { phoneMount(); phoneMem(true); }
  PH.open = on;
  PH.box.classList.toggle("open", on);
  if (!PANEL) try { if (on || S.sheet) tg?.BackButton?.show(); else backSync(); } catch (_) { /* */ }
  PH.box.querySelector(".ph-btn").setAttribute("aria-expanded", String(on));
}
const phonePost = (m) => PH.frame?.contentWindow?.postMessage(m, S.me.phone.origin);
function phoneDial(number) {
  phoneShow(true);
  PH.want = { n: number, at: Date.now() };
  if (PH.logged && PH.ready) return phoneFlush();
  toast("RingCentral'ga kiring — raqam tayyor turadi");
}
function phoneFlush() {
  const w = PH.want;
  if (!w || !PH.logged || !PH.ready) return;
  PH.want = null;
  if (Date.now() - w.at > 300000) return;
  phonePost({ type: "rc-adapter-new-call", phoneNumber: w.n, toCall: Date.now() - w.at < 15000 });  // login uzoq cho'zilsa — faqat raqam yoziladi
  phoneWho(w.n);
}
// Botdagi ilovada kirish: manzil brauzerda ochiladi, natijasi serverimiz orqali qaytadi (parol ham, token ham bizga kelmaydi)
const LOGIN_MS = 600000;
async function phoneLogin(uri) {
  let u;
  try { u = new URL(uri); } catch (_) { return; }
  const state = (u.searchParams.get("state") || "").replace(/ /g, "+");
  if (PANEL || !state || u.protocol !== "https:" || !/(^|\.)ringcentral\.com$/.test(u.hostname)) return;
  const r = await run(() => api("ringcentral/login", { method: "POST", body: { state } }));
  if (!r) return;
  clearTimeout(PH.login?.timer);
  PH.login = { state, uri, until: Date.now() + LOGIN_MS };
  phoneLoginView();
  openLink(uri);
  phoneLoginPoll();
}
function phoneLoginView() {
  const el = PH.box?.querySelector(".ph-login");
  if (!el) return;
  el.hidden = !PH.login;
  el.innerHTML = PH.login ? `<b>Brauzerda RingCentral'ga kiring</b>
    <ol><li>Ochilgan sahifada RingCentral emailingiz va parolingizni yozing.</li><li><b>«Davom etish»</b> ni bosing.</li><li><b>Darrov</b> shu yerga qayting — telefon o'zi ulanadi.</li></ol>
    <button class="btn primary block" data-act="ph-login-open">Brauzerni qayta ochish</button><button class="btn ghost block" data-act="ph-login-stop">Bekor qilish</button>` : "";
}
function phoneLoginStop(msg) { clearTimeout(PH.login?.timer); PH.login = null; phoneLoginView(); if (msg) toast(msg, "bad"); }
async function phoneLoginPoll() {
  const l = PH.login;
  if (!l || l.busy) return;
  clearTimeout(l.timer);
  if (Date.now() > l.until) return phoneLoginStop("Kirish vaqti tugadi — qayta urinib ko'ring");
  l.busy = true;
  const r = await api("ringcentral/login/result", { method: "POST", body: { state: l.state } }).catch(() => ({ wait: true }));
  l.busy = false;
  if (PH.login !== l) return;
  if (r.wait) { l.timer = setTimeout(phoneLoginPoll, 2000); return; }
  if (r.gone) return phoneLoginStop("Kirish eskirgan — qayta urinib ko'ring");
  phonePost({ type: "rc-adapter-authorization-code", callbackUri: r.callback });
  phoneLoginStop(r.age > 55 ? "Qaytish 1 daqiqadan oshdi — ulanmasa, qayta kiring" : "");
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && PH.login) phoneLoginPoll(); });
async function phoneWho(raw) {  // kim bilan gaplashilyapti: lid/o'quvchi ismi va kartasiga tugma
  const n = String(raw || ""), el = PH.box?.querySelector(".ph-who");
  if (!el || n.replace(/\D/g, "").length < 7) return;
  PH.seen = n;
  const x = await api(`ringcentral/lookup?phone=${encodeURIComponent(n)}`).catch(() => null);
  if (!x || PH.seen !== n) return;
  PH.who = x;
  const sub = x.note || (x.manager ? `Menejer: ${x.manager}` : x.name ? "" : "Bazada yo'q — yangi mijoz bo'lishi mumkin");
  el.innerHTML = `<div class="grow"><b>${esc(x.name || x.phone || n)}</b>${sub ? `<div class="tiny">${esc(sub)}</div>` : ""}</div>${x.lead_id || x.student_id ? `<button class="btn primary sm" data-act="ph-lead">Kartasi</button>` : ""}`;
  el.hidden = false;
}
function phoneState() { const b = PH.box?.querySelector(".ph-btn"); if (!b) return; b.classList.toggle("on", PH.logged); b.classList.toggle("talk", PH.active); b.querySelector("span").textContent = PH.active ? "Suhbat davom etmoqda" : "Telefon"; }
window.addEventListener("message", (e) => {
  if (!PH.frame || e.origin !== S.me?.phone?.origin || e.source !== PH.frame.contentWindow || !e.data) return;
  const d = e.data, c = d.call || {};
  switch (d.type) {
    case "rc-login-popup-notify": phoneLogin(d.oAuthUri); break;
    case "rc-login-status-notify": PH.logged = !!d.loggedIn; if (PH.logged && PH.login) phoneLoginStop(); phoneState(); phoneFlush(); break;
    case "rc-dialer-status-notify": PH.ready = !!d.ready; phoneFlush(); break;
    case "rc-call-ring-notify": phoneShow(true); phoneWho(c.from); break;
    case "rc-call-init-notify": phoneWho(c.to); break;
    case "rc-call-start-notify": PH.active = true; phoneState(); try { tg?.enableClosingConfirmation?.(); } catch (_) { /* */ } break;
    case "rc-call-end-notify": PH.active = false; api("ringcentral/ended", { method: "POST" }).catch(() => {}); phoneState(); try { tg?.disableClosingConfirmation?.(); } catch (_) { /* */ } break;
    default:
  }
});
window.addEventListener("beforeunload", (e) => { if (PH.active || upLive()) e.preventDefault(); });  // suhbat yoki yuklash paytida sahifa tasodifan yopilmasin
document.addEventListener("click", (e) => {  // telefon raqami bosildi: RingCentral oynasi; u ishlamaydigan joyda — tanlov
  const a = S.me?.phone && e.target.closest('a[href^="tel:"]:not([data-sim])');
  if (!a) return;
  e.preventDefault();
  e.stopPropagation();
  const n = decodeURIComponent(a.getAttribute("href").slice(4));
  if (phoneOn()) phoneDial(n); else dialPick(n);
}, true);
// Zaxira yo'l («RingCentral ilovasida» tugmasi yoki mikrofon berilmagan joy): qo'ng'iroq RingCentral'ning o'z ilovasidan ketadi.
// Telegram ichidan boshqa ilova to'g'ridan-to'g'ri ochilmaydi, shuning uchun oraliq sahifa (dial.html) brauzerda ochiladi.
const dialNum = (raw) => { const d = String(raw).replace(/\D/g, ""); return String(raw).trim().startsWith("+") ? `+${d}` : d.length === 10 ? `+1${d}` : d.length === 9 ? `+998${d}` : `+${d}`; };
function dialPick(raw) {
  const n = dialNum(raw);
  $("#dial")?.remove();
  const el = document.createElement("div");
  el.id = "dial";
  el.innerHTML = `<div class="dial-bg" data-act="dial-close"></div><section class="dial-box" role="dialog" aria-modal="true" aria-label="Qo'ng'iroq qilish">
    <b class="dial-n">${esc(n)}</b>
    <button class="btn primary block" data-act="dial-rc" data-v="${esc(n)}">${icon("phone", 18)} RingCentral orqali qo'ng'iroq</button>
    <div class="tiny">Mijozga akademiya raqami ko'rinadi, qo'ng'iroq lid tarixiga o'zi yoziladi.</div>
    <div class="btns"><button class="btn soft" data-act="dial-copy" data-v="${esc(n)}">${icon("copy", 16)} Nusxalash</button>
      <a class="btn soft" data-sim href="tel:${esc(n)}">SIM-kartadan</a></div>
    <div class="tiny">SIM-kartadan qilingan qo'ng'iroq tarixga yozilmaydi.</div>
    <button class="btn ghost block" data-act="dial-close">Bekor qilish</button></section>`;
  document.body.append(el);
  el.querySelector(".btn.primary").focus();
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && $("#dial")) { e.stopImmediatePropagation(); $("#dial").remove(); } }, true);

// ------------------------------------------------------------------ hodisalar
document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-act]");
  if (!el || el.disabled) return;
  const link = e.target.closest("a[href]");
  if (link && el !== link && el.contains(link)) return; // kartadagi telefon havolasi o'zi ishlasin
  const fn = A[el.dataset.act];
  if (fn) { e.preventDefault(); fn(el); }
});
// Belgilash katakchalari va fayl tanlash (sinov qadamlari, jadvaldan ko'chirish)
document.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.dataset.change && A[el.dataset.change]) return A[el.dataset.change](el);
  if (el.dataset.step) {
    const r = await run(() => api(`lessons/${el.dataset.les}/steps`, { method: "POST", body: { n: +el.dataset.step, done: el.checked } }));
    if (r && $("#steps-list") && S.stepsDraw) $("#steps-list").innerHTML = S.stepsDraw(r.steps);
    else if (!r) el.checked = !el.checked;
    return;
  }
  if (el.id === "imp-newt") {
    S.sel.impNewT = el.checked;
    if (S.sel.impFile) impCheck();
    return;
  }
  if (el.id === "imp-file" && el.files[0]) {
    const f = el.files[0];
    if (f.size > 1400 * 1024) return toast("Fayl 1.4 MB dan katta — CSV qilib saqlang");
    const data = await new Promise((ok, bad) => { const fr = new FileReader(); fr.onload = () => ok(String(fr.result).split(",")[1] || ""); fr.onerror = bad; fr.readAsDataURL(f); });
    el.value = "";
    S.sel.impFile = { name: f.name, data };
    impCheck();
  }
});
async function impCheck() {
  const f = S.sel.impFile;
  const d = await run(() => api("import/check", { method: "POST", body: { ...f, new_teachers: !!S.sel.impNewT } }));
  if (!d) return;
  S.sel.imp = d.rows;
  const money = (v) => (v ? "$" + (+v).toFixed(v % 1 ? 2 : 0) : "");
  const miss = d.missing_teachers || [];
  $("#imp-res").innerHTML = `<div class="banner ${d.bad ? "" : "brand"}"><span>${icon("file", 18)}</span><div class="grow"><b>${d.ok} ta tayyor</b>${d.bad ? ` · <span style="color:var(--bad)">${d.bad} ta xato</span>` : ""}${(d.new_teachers || []).length ? ` · ${d.new_teachers.length} ta yangi o'qituvchi: ${esc(d.new_teachers.join(", "))}` : ""}</div></div>
    ${miss.length && !S.sel.impNewT ? `<div class="banner warn"><span>${icon("alert", 18)}</span><div class="grow tiny" style="color:var(--ink)">Bazada yo'q o'qituvchilar: <b>${esc(miss.join(", "))}</b>. Yuqoridagi «yangi o'qituvchi qilib qo'shish» belgisini qo'ying yoki avval Xodimlar bo'limida qo'shing.</div></div>` : ""}
    <div class="list">${d.rows.map((r) => `<div class="item"><div class="grow"><div class="t">${esc(r.name || "—")} <span class="tiny">${r.row}-qator</span></div>
      <div class="s">${esc([r.course, r.level, r.teacher ? r.teacher + (r.new_teacher ? " (yangi)" : "") : "", r.schedule ? r.schedule + (r.tz === "Asia/Tashkent" ? " Toshkent" : "") : "", money(r.amount), r.paid_at ? "to'langan " + r.paid_at : "", r.lessons_paid ? r.lessons_paid + " darsga" : "", r.lessons_left != null ? r.lessons_left + " dars qolgan" : "", r.next_payment ? "keyingi to'lov " + r.next_payment : "", r.phone, r.state].filter(Boolean).join(" · "))}</div>
      ${r.note ? `<div class="s">${esc(r.note)}</div>` : ""}
      ${(r.warnings || []).length ? `<div class="s" style="color:var(--warn)">${esc(r.warnings.join("; "))}</div>` : ""}
      ${r.errors.length ? `<div class="s" style="color:var(--bad)">${esc(r.errors.join("; "))}</div>` : ""}</div>${r.errors.length ? pill("bad", "xato") : (r.warnings || []).length ? pill("gold", "tekshiring") : pill("ok", "ok")}</div>`).join("")}</div>
    ${d.ok ? `<button class="btn primary block" data-act="imp-run">${icon("upload", 18)} ${d.ok} ta o'quvchini ko'chirish</button>` : ""}`;
}
let searchTimer = null;
let actTimer = null;
document.addEventListener("input", (e) => {
  if (e.target.dataset.input === "lt-q") {
    const el = e.target;
    ltState(el.dataset.l).q = el.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => { const pos = el.selectionStart; render(); ltRefocus(el.id, pos); }, 200);
    return;
  }
  if (e.target.dataset.input === "tx-search") {
    S.filter.txq = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => { const pos = e.target.selectionStart; render(); const q = $("#tx-q"); if (q) { q.focus(); q.setSelectionRange(pos, pos); } }, 250);
    return;
  }
  if (e.target.dataset.input === "cv-search") {
    S.filter.cvq = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(async () => {
      const pos = e.target.selectionStart;
      await load("convos", true);
      const q = $("#cv-q");
      if (q) { q.focus(); q.setSelectionRange(pos, pos); }
    }, 350);
    return;
  }
  if (e.target.dataset.input === "pm-q") return A["pm-q"](e.target);
  if (e.target.dataset.input === "act-search") {
    clearTimeout(actTimer);
    actTimer = setTimeout(actList, 300);
    return;
  }
  if (e.target.dataset.input === "search") {
    S.filter.q = e.target.value;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(async () => {
      try { S.data.students = await SCREENS.students.load(); } catch (err) { return toast(err.message, "bad"); }
      const pos = e.target.selectionStart;
      render();
      const q = $("#q");
      if (q) { q.focus(); q.setSelectionRange(pos, pos); }
    }, 350);
  }
});

// ------------------------------------------------------------------ ishga tushirish
const isDark = () => (document.documentElement.dataset.theme || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")) === "dark";
function applyTheme() {
  const scheme = LS.get("theme", null) || tg?.colorScheme;  // tugmada tanlangani, bo'lmasa Telegram yoki tizim mavzusi
  if (scheme) document.documentElement.dataset.theme = scheme;
  else delete document.documentElement.dataset.theme;
  const bg = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  try {
    tg?.setHeaderColor?.(bg);
    tg?.setBackgroundColor?.(bg);
    if (tg?.isVersionAtLeast?.("7.10")) tg.setBottomBarColor(bg);
  } catch (_) { /* eski klient */ }
  themeSync();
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
      if (d.status === "ok") { clearInterval(loginTimer); $("#login-status").textContent = "Kirildi"; boot(); }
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

// Rahbar ruxsat berdi yoki oldi: ilovaga qaytilganda menyu yangilanadi (sahifani qayta ochish shart emas)
let meAt = Date.now();
document.addEventListener("visibilitychange", async () => {
  if (document.hidden || !S.me?.perms || Date.now() - meAt < 30000) return;
  meAt = Date.now();
  const me = await api("me").catch(() => null);
  if (!me?.perms || me.user.id !== S.me.user.id || me.perms.join() === S.me.perms.join()) return;
  S.me = me;
  if (canTab(S.tab) || LMS_SUB.has(S.tab) || S.tab === "more") { if (!S.sheet) render(); } else go(navNow()[0].id);
});

async function boot() {
  try { tg?.ready(); tg?.expand(); if (tg?.isVersionAtLeast?.("7.7")) tg.disableVerticalSwipes(); } catch (_) { /* */ }
  applyTheme();
  tg?.onEvent?.("themeChanged", () => { applyTheme(); });
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener?.("change", () => applyTheme());
  tg?.BackButton?.onClick(() => { if (vfsExit() || closeViewer()) return; if ($("#dial")) return $("#dial").remove(); if (PH.open) return phoneShow(false); if (S.sheet) return closeSheet(); if (LMS_SUB.has(S.tab)) return lmsBack(); if (underMore()) go("more"); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !vfsExit() && !closeViewer() && S.sheet) closeSheet(); });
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
  const tabs = [...new Set([...secsFor(S.me.user.role), ...tabsFor(S.me.user.role)].map((x) => x.id))];
  const alias = { overview: "board", today: S.me.user.role === "student" ? "home" : "today", payments: S.me.user.role === "student" ? "pay" : "payments" };
  const want = alias[start] && !tabs.includes(start) ? alias[start] : tabAlias(start);
  if (start === "materials") S.filter.study = "mat";
  if (start === "exercises") S.filter.study = "ex";
  if (start === "learn") S.filter.study = "lms";
  const home = navNow()[0].id;  // xodimlar — «Bosh sahifa»dan
  go(want && tabs.includes(want) ? want : home);
  phoneSync();
  if (S.me.user.role === "student" && S.me.full && !S.me.consent && !S.me.acting) setTimeout(consentSheet, 400);
  const lessonParam = new URLSearchParams(location.search).get("lesson");
  if (lessonParam && A["room-join"]) A["room-join"]({ dataset: { id: lessonParam } });
  const callParam = new URLSearchParams(location.search).get("call");  // botdagi «Batafsil va yozuvi» tugmasi
  if (/^\d+$/.test(callParam || "") && can("calls.view")) A["call-open"]({ dataset: { id: callParam } });
  // menyudagi qizil raqamlar
  if (tabs.includes("tasks")) api("tasks").then((d) => { S.badges = { tasks: d.tasks.filter((x) => x.severity === "red" || x.overdue).length }; if (!S.sheet) render(); }).catch(() => {});
}

boot();
