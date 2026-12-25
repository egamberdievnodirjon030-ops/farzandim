// Lisan Academy — ilova ichidagi video dars (Zoom o'rniga). WebRTC peer-to-peer, signal — /app/room/ws.
// Imkoniyatlar: kamera/mikrofon tekshiruvi, qurilma tanlash, ovoz/kamera o'chirish, kamerani almashtirish, ekran
// ulashish, chat (fayl bilan), qo'l ko'tarish, reaksiyalar, ishtirokchilar, kutish zali, hammani ovozsiz qilish,
// doska, yozib olish (dars tekshiruvi uchun), galereya/spiker ko'rinishi, pin, PiP, to'liq ekran, fonni xiralashtirish,
// aloqa sifati, qayta ulanish.
const $ = (s, r = document) => r.querySelector(s);
const tg = window.Telegram?.WebApp;
const IN_TG = !!tg?.initData;
let TOKEN = new URLSearchParams(location.search).get("t") || "";
const ROOT = $("#room");

const I18N = {
  uz: { join: "Darsga kirish", joining: "Ulanmoqda…", mic: "Mikrofon", cam: "Kamera", leave: "Chiqish", end: "Yakunlash", share: "Ekran", chat: "Chat",
    people: "Ishtirokchilar", hand: "Qo'l", react: "Reaksiya", board: "Doska", more: "Yana", flip: "Almashtirish", rec: "Yozuv",
    waitTeacher: "O'qituvchi hali kirmadi — kuting", lobby: "Kutish zali", lobbyText: "O'qituvchi sizni tez orada darsga qo'shadi",
    ended: "Dars yakunlandi", left: "Darsdan chiqdingiz", back: "Ilovaga qaytish", again: "Qayta kirish", noMedia: "Kamera yoki mikrofonga ruxsat berilmadi",
    noMediaHint: "Telefon sozlamalarida Telegram'ga kamera va mikrofon ruxsatini bering yoki darsni brauzerda oching.",
    openBrowser: "Brauzerda ochish", joinNoCam: "Kamerasiz kirish", send: "Yuborish", typeMsg: "Xabar yozing…", you: "Siz",
    reconnect: "Aloqa uzildi — qayta ulanmoqda…", poor: "Internet sust", netSlow: "📶 Internetingiz sekin — video sifati vaqtincha pasaytirildi, ovoz ustuvor", cpuBusy: "💻 Qurilma yuklangan — video pasaytirildi. Boshqa dastur va oynalarni yoping", muted: "{n} mikrofoningizni o'chirdi", notStarted: "Dars hali boshlanmagan",
    settings: "Sozlamalar", speaker: "Dinamik", blur: "Fonni xiralashtirish", mirror: "O'zimni oynadek ko'rsatish", hideSelf: "O'zimni yashirish",
    pip: "Kichik oyna (PiP)", full: "To'liq ekran", layout: "Ko'rinish", teacher: "O'qituvchi", student: "O'quvchi", observer: "Kuzatuvchi", sales: "Sotuv menejeri", steps: "Sinov qadamlari", masked: "Kontakt yashirildi: telefon/Telegram almashish taqiqlangan", salesTalk: "Dars tugadi — menejer siz bilan gaplashadi",
    linking: "Darsga ulanmoqda…", waitStudent: "O'quvchi hali kirmadi — kuting", inRoom: "Siz darsdasiz. {n} kirishi bilan video o'zi ulanadi", peerLink: "Ulanmoqda…",
    peerFail: "Video ulanmayapti. VPN yoqilgan bo'lsa o'chiring yoki Wi-Fi o'rniga mobil internetga o'ting (yoki aksincha)", elsewhere: "Dars boshqa oynada ochildi",
    elsewhereText: "Siz bu darsga boshqa oyna yoki qurilmadan kirdingiz. Davom etish uchun bitta oynada qoling.", here: "Shu yerda davom etish", moved: "{n} shu darsda — ikkalangiz bitta darsga ulandingiz", tapSound: "🔊 Ovozni yoqish uchun ekranga bosing",
    file: "Fayl", raised: "{n} qo'l ko'tardi", denied: "Kirish rad etildi", kicked: "Siz darsdan chiqarildingiz", lessonDone: "Dars yozildi" },
  ru: { join: "Войти на урок", joining: "Подключение…", mic: "Микрофон", cam: "Камера", leave: "Выйти", end: "Завершить", share: "Экран", chat: "Чат",
    people: "Участники", hand: "Рука", react: "Реакция", board: "Доска", more: "Ещё", flip: "Сменить", rec: "Запись",
    waitTeacher: "Преподаватель ещё не вошёл — подождите", lobby: "Зал ожидания", lobbyText: "Преподаватель скоро впустит вас на урок",
    ended: "Урок завершён", left: "Вы вышли из урока", back: "В приложение", again: "Войти снова", noMedia: "Нет доступа к камере или микрофону",
    noMediaHint: "Разрешите Telegram доступ к камере и микрофону в настройках телефона или откройте урок в браузере.",
    openBrowser: "Открыть в браузере", joinNoCam: "Войти без камеры", send: "Отправить", typeMsg: "Напишите сообщение…", you: "Вы",
    reconnect: "Связь прервалась — переподключение…", poor: "Слабый интернет", netSlow: "📶 Медленный интернет — качество видео временно снижено, звук в приоритете", cpuBusy: "💻 Устройство перегружено — видео снижено. Закройте другие программы и вкладки", muted: "{n} выключил ваш микрофон", notStarted: "Урок ещё не начался",
    settings: "Настройки", speaker: "Динамик", blur: "Размыть фон", mirror: "Зеркальное изображение", hideSelf: "Скрыть себя",
    pip: "Картинка в картинке", full: "Полный экран", layout: "Вид", teacher: "Преподаватель", student: "Ученик", observer: "Наблюдатель", sales: "Менеджер", steps: "Шаги пробного", masked: "Контакт скрыт: обмен телефонами/Telegram запрещён", salesTalk: "Урок окончен — с вами поговорит менеджер",
    linking: "Подключаемся к уроку…", waitStudent: "Ученик ещё не вошёл — подождите", inRoom: "Вы на уроке. Видео включится само, как только войдёт {n}", peerLink: "Подключение…",
    peerFail: "Видео не подключается. Выключите VPN или смените Wi-Fi на мобильный интернет (или наоборот)", elsewhere: "Урок открыт в другом окне",
    elsewhereText: "Вы вошли на этот урок в другом окне или на другом устройстве. Оставьте одно окно.", here: "Продолжить здесь", moved: "{n} на этом уроке — вы оба подключены", tapSound: "🔊 Нажмите на экран, чтобы включить звук",
    file: "Файл", raised: "{n} поднял руку", denied: "Вход отклонён", kicked: "Вас удалили с урока", lessonDone: "Урок засчитан" },
  en: { join: "Join lesson", joining: "Connecting…", mic: "Mic", cam: "Camera", leave: "Leave", end: "End", share: "Screen", chat: "Chat",
    people: "People", hand: "Hand", react: "React", board: "Board", more: "More", flip: "Flip", rec: "Record",
    waitTeacher: "Your teacher hasn't joined yet — please wait", lobby: "Waiting room", lobbyText: "Your teacher will let you in shortly",
    ended: "The lesson has ended", left: "You left the lesson", back: "Back to the app", again: "Rejoin", noMedia: "No access to camera or microphone",
    noMediaHint: "Allow Telegram to use the camera and microphone in your phone settings, or open the lesson in a browser.",
    openBrowser: "Open in browser", joinNoCam: "Join without camera", send: "Send", typeMsg: "Type a message…", you: "You",
    reconnect: "Connection lost — reconnecting…", poor: "Weak connection", netSlow: "📶 Slow internet — video quality temporarily lowered, audio comes first", cpuBusy: "💻 Device is overloaded — video lowered. Close other apps and tabs", muted: "{n} muted your microphone", notStarted: "The lesson hasn't started yet",
    settings: "Settings", speaker: "Speaker", blur: "Blur background", mirror: "Mirror my video", hideSelf: "Hide self view",
    pip: "Picture-in-picture", full: "Full screen", layout: "Layout", teacher: "Teacher", student: "Student", observer: "Observer", sales: "Manager", steps: "Trial steps", masked: "Contact hidden: sharing phone/Telegram is not allowed", salesTalk: "The lesson is over — our manager will talk with you",
    linking: "Connecting to the lesson…", waitStudent: "Your student hasn't joined yet — please wait", inRoom: "You are in the lesson. Video starts by itself when {n} joins", peerLink: "Connecting…",
    peerFail: "Video can't connect. Turn off your VPN or switch between Wi-Fi and mobile data", elsewhere: "The lesson is open in another window",
    elsewhereText: "You joined this lesson from another window or device. Keep only one open.", here: "Continue here", moved: "{n} is in this lesson — you are both connected now", tapSound: "🔊 Tap the screen to turn the sound on",
    file: "File", raised: "{n} raised a hand", denied: "Entry declined", kicked: "You were removed from the lesson", lessonDone: "Lesson recorded" },
};
let LANG = "uz";
const MONTHS = {
  uz: ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"],
  ru: ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"],
  en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
};
const t = (k, v = {}) => (I18N[LANG][k] || I18N.uz[k] || k).replace(/\{(\w+)\}/g, (_, x) => v[x] ?? "");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const initials = (n) => String(n || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0]).join("").toUpperCase();
const pad = (n) => String(n).padStart(2, "0");

const P = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const IC = {
  mic: P('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>'),
  micOff: P('<path d="M3 3l18 18M9 9v2a3 3 0 0 0 5.1 2.1M15 9.3V6a3 3 0 0 0-5.7-1.3"/><path d="M5 11a7 7 0 0 0 11.5 5.4M19 11a7 7 0 0 1-.6 2.8M12 18v3"/>'),
  cam: P('<rect x="2.5" y="6" width="13" height="12" rx="3"/><path d="m15.5 10.5 6-3.5v10l-6-3.5"/>'),
  camOff: P('<path d="M3 3l18 18M15.5 15.5V18H5.5a3 3 0 0 1-3-3V9a3 3 0 0 1 2.2-2.9M9 6h3.5a3 3 0 0 1 3 3v1.5l6-3.5v10"/>'),
  screen: P('<rect x="2.5" y="4" width="19" height="13" rx="2.5"/><path d="M8 21h8M12 17v4M9 10.5l3-3 3 3M12 7.5v6"/>'),
  chat: P('<path d="M4 5h16v11H8l-4 4V5Z"/>'),
  steps: P('<path d="M10 6h10M10 12h10M10 18h10"/><path d="m3.5 6 1.5 1.5L7.5 5M3.5 12l1.5 1.5L7.5 11M3.5 18l1.5 1.5L7.5 17"/>'),
  people: P('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6"/>'),
  hand: P('<path d="M7 12V6.5a1.5 1.5 0 0 1 3 0V11M10 11V4.5a1.5 1.5 0 0 1 3 0V11M13 11V5.5a1.5 1.5 0 0 1 3 0V12M16 12V8.5a1.5 1.5 0 0 1 3 0V14a7 7 0 0 1-7 7h-1a6 6 0 0 1-5-2.7L3.6 15a1.6 1.6 0 0 1 2.6-1.8L7 14"/>'),
  smile: P('<circle cx="12" cy="12" r="9"/><path d="M8.5 14.5a4.5 4.5 0 0 0 7 0M9 9.5h.01M15 9.5h.01"/>'),
  board: P('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20l4-4 4 4M7 10l3-2 3 3 4-3"/>'),
  more: P('<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'),
  phone: P('<path d="M3.5 14.5c5-5 12-5 17 0l-2 2.5-3.5-1.5v-2.5c-2-.7-4-.7-6 0V15.5L5.5 17l-2-2.5Z"/>'),
  flip: P('<path d="M4 8h12l-3-3M20 16H8l3 3"/>'),
  grid: P('<rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="8" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/><rect x="13" y="13" width="8" height="8" rx="2"/>'),
  x: P('<path d="M6 6l12 12M18 6 6 18"/>'),
  pin: P('<path d="M9 4h6l-1 5 3 3H7l3-3-1-5ZM12 15v6"/>'),
  rec: P('<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5" fill="currentColor"/>'),
  gear: P('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.8 1.2V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-2.8-1.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3.1 14H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.2-2.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 3.1V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 2.8 1.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1A1.7 1.7 0 0 0 20.9 10H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1Z"/>'),
  clip: P('<path d="M21 11.5 12.5 20a5 5 0 0 1-7-7L14 4.5a3.5 3.5 0 0 1 5 5L10.5 18a2 2 0 0 1-3-3l7.5-7.5"/>'),
  play: P('<path d="M7 4.5v15l12-7.5-12-7.5Z"/>'),
  pen: P('<path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5Z"/>'),
  eraser: P('<path d="M7 21h10M3.5 14.5 13 5a2 2 0 0 1 2.8 0l3.2 3.2a2 2 0 0 1 0 2.8L11.5 18.5a2 2 0 0 1-1.4.5H7.9a2 2 0 0 1-1.4-.6l-3-3a2 2 0 0 1 0-2.9Z"/>'),
  trash: P('<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>'),
};

const S = {
  info: null, me: null, role: null, pid: null, ws: null, wsTries: 0, linked: false, pingAt: 0, relay: false, waiting: [], leaving: false, ended: false,
  peers: new Map(), // pid -> {pid,name,role,state,pc,caller,stream,tile,video,iceQ,analyser,level,quality}
  local: { stream: null, audio: null, video: null, screen: null, mic: true, cam: true, facing: "user", blur: false, mirror: true, hideSelf: false },
  devices: { audioinput: [], videoinput: [], audiooutput: [] }, sel: { mic: "", cam: "", spk: "" },
  chat: [], unread: 0, side: null, lobby: [], lobbyOn: false, layout: "speaker", pinned: null, active: null,
  lesson: { status: "scheduled", started_at: null }, rec: { on: false, mine: null }, wb: { open: false, ops: [] }, hand: false,
};

function toast(msg, ms = 3200) {
  const el = $("#toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, ms);
}

// ================================================================ boshlash
async function boot() {
  try { tg?.ready(); tg?.expand(); if (tg?.isVersionAtLeast?.("7.7")) tg.disableVerticalSwipes(); tg?.setHeaderColor?.("#0b1020"); tg?.setBackgroundColor?.("#0b1020"); } catch (_) { /* */ }
  if (!TOKEN) return fatal("Havola noto'g'ri", "Ilovadagi «Darsga kirish» tugmasi orqali qayta kiring.");
  let info;
  try {
    const r = await fetch("/app/room/info?t=" + encodeURIComponent(TOKEN));
    info = await r.json();
    if (!r.ok) throw new Error(info.error || "Xatolik");
  } catch (e) { return fatal("Darsga kirib bo'lmadi", e.message); }
  S.info = info; S.me = info.me; S.role = info.me.role; S.lesson = { status: info.lesson.status, started_at: info.lesson.started_at };
  if (S.role === "observer") { S.local.mic = false; S.local.cam = false; }  // kuzatuvchi: kerak bo'lsa o'zi yoqadi
  LANG = I18N[info.me.lang] ? info.me.lang : "uz";
  document.documentElement.lang = LANG;
  tg?.BackButton?.show?.(); tg?.BackButton?.onClick?.(() => leave());
  prejoin();
}

function fatal(title, text) {
  ROOT.innerHTML = `<div class="center"><h1>${esc(title)}</h1><p class="muted">${esc(text)}</p>
    <button class="btn primary" data-act="back">${esc(t("back"))}</button></div>`;
}

// ================================================================ kirishdan oldin: kamera va mikrofon tekshiruvi
async function getMedia({ video = true, audio = true } = {}) {
  const constraints = {
    audio: audio ? { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: { ideal: 1 },
      sampleRate: { ideal: 48000 }, ...(S.sel.mic ? { deviceId: { exact: S.sel.mic } } : {}) } : false,
    video: video ? { width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 30, max: 30 },
      ...(S.sel.cam ? { deviceId: { exact: S.sel.cam } } : { facingMode: S.local.facing }) } : false,
  };
  const stream = await navigator.mediaDevices.getUserMedia(constraints);
  stream.getAudioTracks().forEach((x) => { try { x.contentHint = "speech"; } catch (_) { /* */ } });
  return stream;
}

async function listDevices() {
  try {
    const all = await navigator.mediaDevices.enumerateDevices();
    S.devices = { audioinput: [], videoinput: [], audiooutput: [] };
    all.forEach((d) => S.devices[d.kind]?.push(d));
  } catch (_) { /* */ }
}

async function prejoin(errText) {
  const lesson = S.info.lesson;
  const when = new Date(lesson.starts_at);
  ROOT.innerHTML = `<div class="prejoin">
    <div><div class="preview" id="pv"><video id="pv-video" autoplay playsinline muted></video><div class="off" id="pv-off" hidden>${IC.camOff}</div>
      <div class="ctrls"><button class="ctl" id="pv-mic" data-act="pv-mic" aria-label="${esc(t("mic"))}">${IC.mic}</button><button class="ctl" id="pv-cam" data-act="pv-cam" aria-label="${esc(t("cam"))}">${IC.cam}</button></div></div>
      <div class="meter" aria-hidden="true"><i id="pv-meter"></i></div></div>
    <div class="join-card">
      <h1>${esc(lesson.kind === "trial" ? (LANG === "ru" ? "Пробный урок" : LANG === "en" ? "Trial lesson" : "Sinov darsi") : (LANG === "ru" ? "Урок" : LANG === "en" ? "Lesson" : "Dars"))}</h1>
      <div class="who"><div class="av">${esc(initials(S.role === "student" ? lesson.teacher : lesson.student))}</div><div><b>${esc(S.role === "student" ? lesson.teacher : lesson.student)}</b>
        <div class="tiny">${when.getDate()} ${MONTHS[LANG][when.getMonth()]} · ${pad(when.getHours())}:${pad(when.getMinutes())} · ${lesson.duration} min</div></div></div>
      <div id="pv-err">${errText ? `<div class="warnbox">${esc(errText)}</div>` : ""}</div>
      <div class="dev" id="pv-dev"></div>
      <button class="btn primary block" id="join-btn" data-act="join">${IC.cam} ${esc(t("join"))}</button>
      ${IN_TG ? `<button class="btn ghost block" data-act="open-browser">${esc(t("openBrowser"))}</button>` : ""}
      <div class="tiny">${esc(S.me.name)} · ${esc(t(S.role))}</div>
    </div></div>`;
  await startPreview();
}

async function startPreview() {
  stopLocal();
  if (!navigator.mediaDevices?.getUserMedia) return mediaFailed(new Error("insecure"));
  try {
    S.local.stream = await getMedia({ video: S.local.cam, audio: true });
  } catch (e) {
    try { S.local.stream = await getMedia({ video: false, audio: true }); S.local.cam = false; toast(t("noMedia") + " (" + t("cam") + ")"); }
    catch (e2) { return mediaFailed(e2); }
  }
  S.local.audio = S.local.stream.getAudioTracks()[0] || null;
  S.local.video = S.local.stream.getVideoTracks()[0] || null;
  if (S.local.audio) S.local.audio.enabled = S.local.mic;
  await listDevices();
  S.sel.mic = S.local.audio?.getSettings().deviceId || S.sel.mic;
  S.sel.cam = S.local.video?.getSettings().deviceId || S.sel.cam;
  const v = $("#pv-video");
  if (v) { v.srcObject = S.local.stream; v.play().catch(() => {}); }
  renderPreviewState();
  renderDeviceSelects($("#pv-dev"));
  meter(S.local.audio, $("#pv-meter"));
}

function mediaFailed(e) {
  const box = $("#pv-err");
  if (box) box.innerHTML = `<div class="warnbox"><b>${esc(t("noMedia"))}</b><div>${esc(t("noMediaHint"))}</div></div>
    <button class="btn ghost block" data-act="join-nomedia" style="margin-top:8px">${esc(t("joinNoCam"))}</button>`;
  const j = $("#join-btn"); if (j) j.disabled = true;
  console.warn("media", e);
}

function renderPreviewState() {
  $("#pv-mic")?.classList.toggle("off", !S.local.mic);
  if ($("#pv-mic")) $("#pv-mic").innerHTML = S.local.mic ? IC.mic : IC.micOff;
  $("#pv-cam")?.classList.toggle("off", !S.local.cam);
  if ($("#pv-cam")) $("#pv-cam").innerHTML = S.local.cam ? IC.cam : IC.camOff;
  const off = $("#pv-off"); if (off) off.hidden = S.local.cam && !!S.local.video;
}

function renderDeviceSelects(box) {
  if (!box) return;
  const opt = (list, cur, label) => list.map((d, i) => `<option value="${esc(d.deviceId)}" ${d.deviceId === cur ? "selected" : ""}>${esc(d.label || label + " " + (i + 1))}</option>`).join("");
  box.innerHTML = `${S.devices.videoinput.length ? `<label for="sel-cam">${esc(t("cam"))}</label><select id="sel-cam" data-dev="cam">${opt(S.devices.videoinput, S.sel.cam, t("cam"))}</select>` : ""}
    ${S.devices.audioinput.length ? `<label for="sel-mic">${esc(t("mic"))}</label><select id="sel-mic" data-dev="mic">${opt(S.devices.audioinput, S.sel.mic, t("mic"))}</select>` : ""}
    ${S.devices.audiooutput.length && "setSinkId" in HTMLMediaElement.prototype ? `<label for="sel-spk">${esc(t("speaker"))}</label><select id="sel-spk" data-dev="spk">${opt(S.devices.audiooutput, S.sel.spk, t("speaker"))}</select>` : ""}`;
}

let meterCtx = null;
function meter(track, bar) {
  if (!track || !bar) return;
  try {
    meterCtx = meterCtx || new (window.AudioContext || window.webkitAudioContext)();
    const src = meterCtx.createMediaStreamSource(new MediaStream([track]));
    const an = meterCtx.createAnalyser(); an.fftSize = 512; src.connect(an);
    const buf = new Uint8Array(an.fftSize);
    const loop = () => {
      if (!bar.isConnected) return;
      an.getByteTimeDomainData(buf);
      let sum = 0; for (const x of buf) sum += (x - 128) ** 2;
      bar.style.width = Math.min(100, Math.sqrt(sum / buf.length) * 4) + "%";
      requestAnimationFrame(loop);
    };
    loop();
  } catch (_) { /* */ }
}

function stopLocal() {
  const all = new Set([...(S.local.stream?.getTracks() || []), S.local.audio, S.local.video].filter(Boolean));
  all.forEach((x) => x.stop());
  S.local.stream = S.local.audio = S.local.video = null;
}

// ================================================================ xonaga kirish va signal
function wsUrl() { return `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/app/room/ws?t=${encodeURIComponent(TOKEN)}`; }

function connect() {
  dropWs();
  const ws = new WebSocket(wsUrl());
  let opened = false;
  S.ws = ws; S.linked = false; S.pingAt = Date.now();  // 15 s ichida javob kelmasa — qayta ulanadi
  ws.onopen = () => { opened = true; };
  ws.onmessage = (ev) => { S.pingAt = 0; try { onMessage(JSON.parse(ev.data)); } catch (e) { console.error(e); } };
  ws.onclose = (ev) => {
    if (S.ws !== ws || S.leaving || S.ended) return;
    if (ev.code === 4000) return openedElsewhere();
    lost(opened);
  };
}
// Eski ulanish: kech keladigan hodisalari yangisiga xalaqit bermasin
function dropWs() {
  const ws = S.ws;
  S.ws = null; S.linked = false;
  if (!ws) return;
  ws.onopen = ws.onmessage = ws.onclose = ws.onerror = null;
  try { ws.close(); } catch (_) { /* */ }
}
async function lost(opened = true) {
  dropWs();
  for (const p of [...S.peers.values()]) closePeer(p.pid);
  renderAll();
  showNetBanner(t("reconnect"));
  const delay = Math.min(8000, 700 * 2 ** S.wsTries++);
  if (!opened && !(await stillAllowed())) return;
  clearTimeout(lost.t);
  lost.t = setTimeout(() => { if (!S.leaving && !S.ended && !S.ws) connect(); }, delay);
}
// Ulanish rad etilsa (dars yakunlangan, havola eskirgan) — cheksiz «kutish» emas, sababi ko'rsatiladi
async function stillAllowed() {
  try {
    const r = await fetch("/app/room/info?t=" + encodeURIComponent(TOKEN));
    if (r.status !== 403) return true;
    const d = await r.json();
    finish(d.error || t("ended"));
    return false;
  } catch (_) { return true; }  // internet yo'q — qayta urinamiz
}
function openedElsewhere() {
  S.ended = true;
  stopRec();
  for (const p of [...S.peers.values()]) closePeer(p.pid);
  stopBlur(false); S.local.screen?.stop(); stopLocal();  // kamera yangi oynaga bo'shatiladi
  ROOT.innerHTML = `<div class="center"><h1>${esc(t("elsewhere"))}</h1><p class="muted">${esc(t("elsewhereText"))}</p>
    <button class="btn primary" data-act="rejoin">${esc(t("here"))}</button><button class="btn ghost" data-act="back">${esc(t("back"))}</button></div>`;
}
// Server ikkalasini bitta darsga yig'adi (biri eski, yakunlanmagan darsga kirib qolgan bo'lsa)
async function moveTo(token, quiet = false) {
  if (!token || token === TOKEN || S.leaving || S.ended) return;
  stopRec();
  dropWs(); clearTimeout(lost.t);
  for (const p of [...S.peers.values()]) closePeer(p.pid);
  TOKEN = token;
  try { history.replaceState(null, "", location.pathname + "?t=" + encodeURIComponent(token)); } catch (_) { /* */ }
  try {
    const r = await fetch("/app/room/info?t=" + encodeURIComponent(token));
    if (r.ok) { S.info = await r.json(); S.lesson = { status: S.info.lesson.status, started_at: S.info.lesson.started_at }; }
  } catch (_) { /* ma'lumot «welcome» bilan ham keladi */ }
  Object.assign(S, { chat: [], lobby: [], waiting: [], steps: null, unread: 0 }); S.wb.ops = [];
  connect();
  renderCall();
  if (!quiet) toast(t("moved", { n: partnerName() }), 5000);
}
const partnerName = () => (S.role === "student" ? S.info.lesson.teacher : S.info.lesson.student);
const send = (msg) => { if (S.ws?.readyState === 1) S.ws.send(JSON.stringify(msg)); };

// Ulanish tirikmi: telefon uyqudan uyg'onsa yoki tarmoq almashsa soket «ochiq» ko'rinib, aslida o'lik bo'lib qoladi —
// server javob bermasa, o'zimiz qayta ulanamiz (oldin odam bo'sh xonada kutib qolardi)
function ping(limit = 15000) {
  if (!S.ws || S.leaving || S.ended) return;
  if (!S.pingAt) { S.pingAt = Date.now(); send({ t: "ping" }); }  // har qanday xabar kelsa — nolga qaytadi
  else if (Date.now() - S.pingAt >= limit) lost();
}
setInterval(ping, 5000);
function wake() {
  if (!S.joined || S.leaving || S.ended || document.visibilityState === "hidden") return;
  keepScreenOn();
  if (!S.ws) { clearTimeout(lost.t); return connect(); }
  const ws = S.ws;
  S.pingAt = 0; ping();
  setTimeout(() => { if (S.ws === ws && S.pingAt) ping(0); }, 3500);
}
document.addEventListener("visibilitychange", wake);
window.addEventListener("online", wake);
window.addEventListener("pageshow", (e) => { if (e.persisted) wake(); });
window.addEventListener("pagehide", () => { try { S.ws?.close(); } catch (_) { /* */ } });  // server darrov bilsin
// Ekran o'chmasin. Javobini kutmaymiz: ba'zi ilova ichidagi brauzerlarda bu so'rov javobsiz qoladi
function keepScreenOn() { try { navigator.wakeLock?.request("screen")?.catch?.(() => {}); } catch (_) { /* */ } }

function showNetBanner(text) {
  if (!$(".call")) return;
  let b = $(".banner-net");
  if (!b) { b = document.createElement("div"); b.className = "banner-net"; $(".call").insertBefore(b, $(".main")); }
  b.textContent = text;
}

async function join(noMedia = false) {
  if (noMedia) { stopLocal(); S.local.cam = false; S.local.mic = false; }
  try { meterCtx?.resume(); } catch (_) { /* */ }
  keepScreenOn();
  S.joined = true;
  connect();
  renderCall();
}

function onMessage(m) {
  switch (m.t) {
    case "welcome":
      S.pid = m.pid; S.lesson = m.lesson; S.lobbyOn = m.lobby_on; S.lobby = m.lobby || [];
      S.chat = m.chat || []; S.wb.ops = m.wb || []; S.rec.on = m.rec; S.steps = m.steps || null;
      S.linked = true; S.wsTries = 0;
      ROOT.querySelector(".lobby-screen")?.remove();
      renderCall();
      sendState();
      for (const p of m.peers) addPeer(p, true); // men yangi kelganman — men taklif yuboraman
      renderAll();
      maybeAutoRecord();
      break;
    case "join": addPeer(m.peer, false); renderAll(); tuneAll(); break;
    case "leave": closePeer(m.pid); renderAll(); tuneAll(); break;
    case "signal": onSignal(m.from, m.data); break;
    case "state": {
      const p = S.peers.get(m.pid);
      if (p) {
        if (m.state.hand && !p.state?.hand && isHost()) toast(t("raised", { n: p.name }));
        p.state = m.state; updateTile(p); renderSide();
      }
      break;
    }
    case "chat": S.chat.push(m); if (S.side !== "chat" && m.pid !== S.pid) S.unread++; renderSide(); renderControls(); break;
    case "react": floatEmoji(m.emoji, m.pid); break;
    case "wb": S.wb.ops.push(m.op); if (m.op.k === "clear") S.wb.ops = []; wbDrawOp(m.op, true); break;
    case "wb-open": if (m.open && !S.wb.open) { toggleBoard(true, false); toast(`${m.by}: ${t("board")}`); } break;
    case "lobby": S.linked = true; S.wsTries = 0; renderLobbyScreen(); break;
    case "move": moveTo(m.token); break;
    case "waiting": S.waiting = m.items || []; refreshWaiting(); break;
    case "knock": S.lobby.push({ pid: m.pid, name: m.name }); renderLobbyBar(); toast(`🚪 ${m.name}`); break;
    case "lobby-left": S.lobby = S.lobby.filter((x) => x.pid !== m.pid); renderLobbyBar(); break;
    case "lobby-mode": S.lobbyOn = m.on; renderSide(); break;
    case "mute": if (S.local.mic) { toggleMic(false); toast(t("muted", { n: m.by })); } break;
    case "rec": S.rec.on = m.on; renderTop(); if (m.on && !isHost()) toast("● " + t("rec")); break;
    case "lesson": S.lesson = { status: m.status, started_at: m.started_at }; renderTop(); maybeAutoRecord(); break;
    case "ended": finish(t("ended")); break;
    case "steps": S.steps = m.steps; renderSide(); renderControls(); break;
    case "masked": toast("🔒 " + t("masked"), 5000); break;
    case "sales-talk": toast(S.role === "student" ? t("salesTalk") : `${m.by}: ${t("ended")}`); break;
    case "kicked": finish(t("kicked")); break;
    case "denied": finish(t("denied")); break;
    default: break;
  }
}

const isHost = () => S.role === "teacher" || S.role === "observer";
function sendState() {
  send({ t: "state", state: { mic: S.local.mic && !!S.local.audio, cam: S.local.cam && !!S.local.video, screen: !!S.local.screen, hand: S.hand, blur: S.local.blur } });
}

// ================================================================ WebRTC: har bir ishtirokchi bilan alohida ulanish
function addPeer(info, caller) {
  if (S.peers.has(info.pid)) return;
  const p = { ...info, caller, iceQ: [], stream: new MediaStream(), level: 0, quality: 3, since: Date.now(), tries: 0 };
  S.peers.set(info.pid, p);
  if (caller) offerNew(p);
}

// Yangi ulanish taklifi (birinchi marta yoki butunlay qaytadan — `fresh`)
function offerNew(p, fresh = false) {
  try {
    if (fresh && Date.now() - (p.offeredAt || 0) < 4000) return;
    p.offeredAt = Date.now();
    resetPc(p);
    p.gen = (p.gen || 0) + 1;  // eski ulanishdan kechikib kelgan javoblar yangisiga aralashmasin
    makePc(p);
    negotiate(p);
  } catch (e) { console.error("ulanish", e); }
}
function resetPc(p) {
  const old = p.pc;
  p.pc = p.tA = p.tV = null; p.iceQ = [];
  if (!old) return;
  try { old.close(); } catch (_) { /* */ }
  p.stream = new MediaStream();
}

function makePc(p) {
  const pc = new RTCPeerConnection({ iceServers: S.info.ice, bundlePolicy: "max-bundle" });
  p.pc = pc;
  if (p.caller) {
    p.tA = pc.addTransceiver("audio", { direction: "sendrecv" });
    p.tV = pc.addTransceiver("video", { direction: "sendrecv" });
    attachLocal(p);
  }
  pc.onicecandidate = (e) => {
    if (!e.candidate) return;
    if (/ typ relay /.test(e.candidate.candidate)) S.relay = true;
    if (p.pc === pc) send({ t: "signal", to: p.pid, data: { candidate: e.candidate, gen: p.gen } });
  };
  pc.ontrack = (e) => {
    if (p.pc !== pc) return;
    if (!p.stream.getTracks().includes(e.track)) p.stream.addTrack(e.track);
    e.track.onunmute = () => updateTile(p);
    if (e.track.kind === "audio") watchLevel(p, e.track);
    updateTile(p, true);
  };
  pc.onconnectionstatechange = () => {
    if (p.pc !== pc) return;
    if (pc.connectionState === "failed") retry(p);
    if (pc.connectionState === "connected") { p.since = 0; p.tries = 0; $(".banner-net")?.remove(); tunePeer(p); reportLink(p); }
    else if (!p.since) p.since = Date.now();
    updateTile(p);
  };
  return pc;
}

// Video ulanmay qolsa — o'zi qayta urinadi: avval yangi yo'l (ICE), keyin ulanishni butunlay qaytadan quradi
function retry(p) {
  p.tries += 1; p.triedAt = Date.now();
  const fresh = p.tries % 3 === 0 || !p.pc;
  if (!p.caller) send({ t: "signal", to: p.pid, data: { restart: true, fresh } });
  else if (fresh) offerNew(p, true);
  else restartIce(p);
}
setInterval(() => {
  const now = Date.now();
  for (const p of S.peers.values()) {
    if (!p.since || p.pc?.connectionState === "connected") continue;
    if (now - p.since > 9000 && now - (p.triedAt || 0) > 9000) retry(p);
    if (now - p.since > 25000) { p.failed = true; diag("media_fail", S.relay ? "turn bor" : "turn yo'q"); reportTurn(); }
    updateTile(p);
  }
}, 3000);
// Qaysi yo'l bilan ulandi va TURN server javob beryaptimi — jurnalga (serverda `doctor` shu bo'yicha maslahat beradi)
const diag = (k, via = "") => send({ t: "diag", k, via });
function reportLink(p) {
  p.failed = false;
  setTimeout(async () => {
    try {
      const stats = await p.pc.getStats();
      let via = "";
      stats.forEach((r) => { if (r.type === "candidate-pair" && r.nominated && r.state === "succeeded") via = stats.get(r.localCandidateId)?.candidateType || via; });
      diag("media_ok", via);
    } catch (_) { /* */ }
    reportTurn();
  }, 9000);
}
function reportTurn() {
  const hasTurn = (S.info.ice || []).some((x) => [].concat(x.urls).some((u) => /^turns?:/.test(u)));
  if (hasTurn && !S.relay) diag("no_relay");
}

function senderTrack(kind) {
  if (kind === "audio") return S.local.audio;
  return S.local.screen || S.local.blurTrack || S.local.video;
}

function attachLocal(p) {
  const ts = p.pc.getTransceivers();
  const a = p.tA || ts.find((x) => x.receiver.track.kind === "audio");
  const v = p.tV || ts.find((x) => x.receiver.track.kind === "video");
  if (a) { a.direction = "sendrecv"; preferAudioCodecs(a); a.sender.replaceTrack(senderTrack("audio")).catch(() => {}); }
  if (v) { v.direction = "sendrecv"; v.sender.replaceTrack(senderTrack("video")).then(() => tunePeer(p)).catch(() => {}); }
  p.tA = a; p.tV = v;
}

function replaceAll(kind) {
  for (const p of S.peers.values()) {
    const tr = kind === "audio" ? p.tA : p.tV;
    tr?.sender.replaceTrack(senderTrack(kind)).then(() => tunePeer(p)).catch(() => {});
  }
}

// ================================================================ sifat: HD video, aniq ovoz, qotmaslik
// Har bir ishtirokchi bilan alohida ulanish (mesh): kim kimga qancha jo'natishini o'zimiz belgilaymiz, aks holda
// kuzatuvchilar o'qituvchi internetini teng bo'lib oladi va o'quvchiga boradigan video pasayadi.
const HD = { maxBitrate: 2_500_000, maxFramerate: 30, scaleResolutionDownBy: 1 };  // 1280×720, 30 kadr
const LIGHT = { maxBitrate: 600_000, maxFramerate: 24, scaleResolutionDownBy: 2 };  // kuzatuvchilarga 640×360
const SCREEN = { maxBitrate: 2_500_000, maxFramerate: 15, scaleResolutionDownBy: 1 };  // ekran: matn o'tkir

const teacherHere = () => S.role === "teacher" || [...S.peers.values()].some((x) => x.role === "teacher");
const mainRole = (r) => r === "teacher" || r === "student" || (r === "sales" && !teacherHere());
// Asosiy juftlik (o'qituvchi ↔ o'quvchi; darsdan keyin menejer ↔ o'quvchi) yoki xonada ikki kishi — to'liq HD
const isMainLink = (p) => S.peers.size <= 1 || (mainRole(S.role) && mainRole(p.role));

async function tuneSender(sender, enc, extra = {}) {
  if (!sender?.track) return;
  try {
    const prm = sender.getParameters();
    if (!prm.encodings?.length) return;  // hali kelishilmagan — ulangach qayta chaqiriladi
    Object.assign(prm.encodings[0], enc);
    Object.assign(prm, extra);
    await sender.setParameters(prm);
  } catch (err) { console.warn("sifat", err); }
}

function tunePeer(p) {
  if (!p.pc) return;
  // ketma-ket: bir vaqtda ikkita setParameters bir-birini buzmasin; qiymatlar bajarilish paytida hisoblanadi
  p.tuneQ = (p.tuneQ || Promise.resolve()).then(async () => {
    if (!p.pc || p.pc.signalingState === "closed") return;
    const main = isMainLink(p);
    // ovoz — doim birinchi: internet torayganda video pasayadi, ovoz uzilmaydi
    await tuneSender(p.tA?.sender, { maxBitrate: 64_000, priority: "high", networkPriority: "high" });
    const vid = S.local.screen ? (main ? SCREEN : { ...SCREEN, maxBitrate: 1_000_000 }) : (main ? HD : LIGHT);
    // ekran — o'tkirlik (kadr kamaysa ham), kamera — muvozanat (internet torayganda avval kadr, keyin o'lcham)
    await tuneSender(p.tV?.sender, { ...vid, priority: main ? "high" : "low", networkPriority: main ? "high" : "low" },
      { degradationPreference: S.local.screen ? "maintain-resolution" : "balanced" });
  });
}
const tuneAll = () => { for (const p of S.peers.values()) tunePeer(p); };

// Ovoz: RED (har paket oldingisining nusxasini ham olib yuradi — paket yo'qolsa ovoz uzilmaydi), so'ng Opus
function preferAudioCodecs(tr) {
  try {
    const caps = RTCRtpReceiver.getCapabilities?.("audio")?.codecs;
    if (!caps || !tr.setCodecPreferences) return;
    const red = caps.filter((c) => /\/red$/i.test(c.mimeType));
    const opus = caps.filter((c) => /\/opus$/i.test(c.mimeType));
    const rest = caps.filter((c) => !red.includes(c) && !opus.includes(c));
    if (opus.length) tr.setCodecPreferences([...red, ...opus, ...rest]);
  } catch (_) { /* eski brauzer — standart tartib */ }
}

// Opus: FEC (yo'qolgan bo'lakni tiklash), DTX o'chiq (jimlikda ham oqim uzilmaydi), 64 kbit/s — aniq nutq
const OPUS = { minptime: "10", useinbandfec: "1", usedtx: "0", maxaveragebitrate: "64000", stereo: "0", "sprop-stereo": "0" };
function tuneSdp(desc) {
  try {
    let sdp = desc.sdp;
    const m = sdp.match(/a=rtpmap:(\d+) opus\/48000\/2/i);
    if (!m) return desc;
    const pt = m[1];
    const re = new RegExp(`a=fmtp:${pt} ([^\\r\\n]*)`);
    const merge = (cur) => {
      const kv = new Map(cur.split(";").map((x) => x.trim()).filter(Boolean).map((x) => x.split("=")));
      Object.entries(OPUS).forEach(([k, v]) => kv.set(k, v));
      return [...kv].map(([k, v]) => (v === undefined ? k : `${k}=${v}`)).join(";");
    };
    sdp = re.test(sdp) ? sdp.replace(re, (_, cur) => `a=fmtp:${pt} ${merge(cur)}`)
      : sdp.replace(m[0], `${m[0]}\r\na=fmtp:${pt} ${merge("")}`);
    return { type: desc.type, sdp };
  } catch (_) { return desc; }
}

async function negotiate(p, iceRestart = false) {
  const pc = p.pc;
  try {
    const offer = await pc.createOffer({ iceRestart });
    await pc.setLocalDescription(tuneSdp(offer));
    if (p.pc === pc) send({ t: "signal", to: p.pid, data: { sdp: pc.localDescription, gen: p.gen } });
  } catch (e) { console.error("offer", e); }
}

function restartIce(p) {
  if (p.restarting) return;
  if (!p.pc) return offerNew(p, true);
  p.restarting = true;
  showNetBanner(t("reconnect"));
  try { p.pc.restartIce?.(); } catch (_) { /* */ }
  negotiate(p, true).finally(() => setTimeout(() => { p.restarting = false; }, 4000));
}

async function onSignal(from, data) {
  let p = S.peers.get(from);
  if (!p) return;
  if (data.restart) { if (p.caller) { if (data.fresh) offerNew(p, true); else restartIce(p); } return; }
  if (data.gen !== undefined && data.gen !== p.gen) {
    if (data.sdp?.type !== "offer") return;  // eski ulanishning qoldig'i
    if (p.pc) { resetPc(p); updateTile(p, true); }
    p.gen = data.gen;
  }
  if (!p.pc) makePc(p);
  const pc = p.pc;
  try {
    if (data.sdp) {
      await pc.setRemoteDescription(data.sdp);
      for (const c of p.iceQ.splice(0)) await pc.addIceCandidate(c).catch(() => {});
      if (data.sdp.type === "offer") {
        attachLocal(p); // javob beruvchi: taklifdagi transceiverlarga o'z kamera/mikrofonini ulaydi
        await pc.setLocalDescription(tuneSdp(await pc.createAnswer()));
        if (p.pc === pc) send({ t: "signal", to: from, data: { sdp: pc.localDescription, gen: p.gen } });
      }
    } else if (data.candidate) {
      if (pc.remoteDescription) await pc.addIceCandidate(data.candidate).catch(() => {});
      else p.iceQ.push(data.candidate);
    }
  } catch (e) { console.error("signal", e); }
}

function closePeer(pid) {
  const p = S.peers.get(pid);
  if (!p) return;
  try { p.pc?.close(); } catch (_) { /* */ }
  S.peers.delete(pid);
  if (S.pinned === pid) S.pinned = null;
}

// ---------------------------------------------------------------- kim gapiryapti, aloqa sifati
let levelCtx = null;
function watchLevel(p, track) {
  try {
    levelCtx = levelCtx || new (window.AudioContext || window.webkitAudioContext)();
    const src = levelCtx.createMediaStreamSource(new MediaStream([track]));
    const an = levelCtx.createAnalyser(); an.fftSize = 256; src.connect(an);
    p.analyser = an; p.buf = new Uint8Array(an.fftSize);
    recAudioAdd(track);
  } catch (_) { /* */ }
}
setInterval(() => {
  let best = null, bestL = 0;
  for (const p of S.peers.values()) {
    if (!p.analyser) continue;
    p.analyser.getByteTimeDomainData(p.buf);
    let sum = 0; for (const x of p.buf) sum += (x - 128) ** 2;
    p.level = Math.sqrt(sum / p.buf.length);
    p.tile?.classList.toggle("speaking", p.level > 6);
    if (p.level > 6 && p.level > bestL) { best = p.pid; bestL = p.level; }
  }
  if (best && best !== S.active) { S.active = best; if (S.layout === "speaker" && !S.pinned && S.peers.size > 1) renderStage(); }
}, 350);

setInterval(async () => {
  for (const p of S.peers.values()) {
    if (!p.pc || p.pc.connectionState !== "connected") continue;
    try {
      const stats = await p.pc.getStats();
      let rtt = 0, lost = 0, recv = 0, h = 0, fps = 0, limit = "none";
      stats.forEach((r) => {
        if (r.type === "candidate-pair" && r.nominated && r.currentRoundTripTime) rtt = r.currentRoundTripTime;
        if (r.type === "inbound-rtp" && r.kind === "video") {
          lost = r.packetsLost || 0; recv = r.packetsReceived || 0; h = r.frameHeight || 0; fps = Math.round(r.framesPerSecond || 0);
        }
        if (r.type === "outbound-rtp" && r.kind === "video" && r.qualityLimitationReason) limit = r.qualityLimitationReason;
      });
      const lossRate = recv ? (lost - (p.lastLost || 0)) / Math.max(1, recv - (p.lastRecv || 0)) : 0;
      p.lastLost = lost; p.lastRecv = recv;
      p.quality = rtt > 0.6 || lossRate > 0.08 ? 1 : rtt > 0.3 || lossRate > 0.03 ? 2 : 3;
      const q = p.tile?.querySelector(".q");
      if (q) {
        q.className = "q l" + p.quality;
        q.dataset.res = h >= 700 ? "HD" : h ? h + "p" : "";
        q.title = h ? `${h}p · ${fps} fps · ${Math.round(rtt * 1000)} ms` : "";
      }
      // o'zimiz asosiy suhbatdoshga jo'natayotgan video pasaygan bo'lsa (9 s dan ortiq) — sababini aytamiz
      if (isMainLink(p) && S.local.cam && !S.local.screen) {
        p.limitN = limit === "bandwidth" || limit === "cpu" ? (p.limit === limit ? (p.limitN || 0) + 1 : 1) : 0;
        p.limit = limit;
        const now = Date.now();
        if (p.limitN >= 3 && now - (S.limitToastAt || 0) > 120_000) {
          S.limitToastAt = now;
          toast(t(limit === "cpu" ? "cpuBusy" : "netSlow"), 6000);
        }
      }
    } catch (_) { /* */ }
  }
}, 3000);

// ================================================================ ekran: video plitkalar
function renderCall() {
  const lesson = S.info.lesson;
  ROOT.innerHTML = `<div class="call">
    <div class="topbar"><div class="title"><b>${esc(S.role === "student" ? lesson.teacher : lesson.student)}</b><div class="tiny" id="top-sub"></div></div>
      <span id="top-chips"></span>
      <button class="icon-btn" data-act="layout" aria-label="${esc(t("layout"))}" title="${esc(t("layout"))}">${IC.grid}</button></div>
    <div id="lobby-bar"></div>
    <div class="main"><div class="stage" id="stage"></div><div id="side-wrap"></div></div>
    <div class="controls" id="controls"></div></div>`;
  renderAll();
}

// Har bir bo'lak alohida: birida xato chiqsa (eski brauzer), qolganlari va ulanish to'xtamasin
function renderAll() {
  for (const f of [renderTop, renderStage, renderControls, renderSide, renderLobbyBar]) { try { f(); } catch (e) { console.error(f.name, e); } }
}

function renderTop() {
  const chips = $("#top-chips");
  if (!chips) return;
  const live = S.lesson.status === "in_progress";
  chips.innerHTML = `${S.rec.on ? `<span class="chip rec"><i></i>REC</span> ` : ""}${live ? `<span class="chip live"><i></i><span id="timer">00:00</span></span>`
    : `<span class="chip ns">${esc(t("notStarted"))}</span>`}${isHost() && !live && S.lesson.status === "scheduled" ? ` <button class="btn sm primary" data-act="start">${IC.play} Boshlash</button>` : ""}`;
  const sub = $("#top-sub");
  if (sub) sub.textContent = `${S.peers.size + 1} · ${t(S.role)}`;
}
setInterval(() => {
  const el = $("#timer");
  if (!el || !S.lesson.started_at) return;
  const s = Math.max(0, Math.floor((Date.now() - new Date(S.lesson.started_at).getTime()) / 1000));
  el.textContent = (s >= 3600 ? Math.floor(s / 3600) + ":" : "") + pad(Math.floor((s % 3600) / 60)) + ":" + pad(s % 60);
}, 1000);

function makeTile(p, me = false) {
  const el = document.createElement("div");
  el.className = "tile" + (me ? " me" : "");
  el.dataset.pid = p.pid;
  el.innerHTML = `<video autoplay playsinline ${me ? "muted" : ""}></video><div class="avatar"><span>${esc(initials(p.name))}</span></div>
    <div class="hand">✋</div>${me ? "" : `<div class="link" hidden></div><div class="q l3"><i></i><i></i><i></i></div><button class="icon-btn pin" data-act="pin" data-pid="${p.pid}" aria-label="Pin" style="width:30px;height:30px">${IC.pin}</button>`}
    <div class="label"><span class="mi"></span><b>${esc(me ? `${p.name} (${t("you")})` : p.name)}</b></div>`;
  return el;
}

function updateTile(p, rebind = false) {
  const el = p.tile;
  if (!el) return;
  const v = el.querySelector("video");
  if (rebind || v.srcObject !== p.stream) {
    v.srcObject = p.stream;
    v.play().catch((e) => { if (e.name === "NotAllowedError") toast(t("tapSound"), 8000); }); if (S.sel.spk && v.setSinkId) v.setSinkId(S.sel.spk).catch(() => {});
  }
  const link = el.querySelector(".link");
  if (link) { link.hidden = p.pc?.connectionState === "connected"; link.textContent = t(p.failed ? "peerFail" : "peerLink"); link.classList.toggle("bad", !!p.failed); }
  const st = p.state || {};
  const hasVideo = p.stream.getVideoTracks().some((x) => x.readyState === "live" && !x.muted);
  el.classList.toggle("camoff", st.cam === false || !hasVideo);
  el.classList.toggle("hand-up", !!st.hand);
  el.classList.toggle("contain", !!st.screen);
  el.querySelector(".mi").innerHTML = st.mic === false ? `<span style="color:#ff8a8a;display:inline-flex;width:16px">${IC.micOff}</span>` : "";
}

function myTile() {
  const me = { pid: "me", name: S.me.name };
  const el = makeTile(me, true);
  const v = el.querySelector("video");
  v.srcObject = new MediaStream([senderTrack("video")].filter(Boolean));
  v.play().catch(() => {});
  if (S.local.mirror && !S.local.screen && S.local.facing === "user") v.classList.add("mirror");
  el.classList.toggle("camoff", !S.local.cam || !senderTrack("video"));
  el.classList.toggle("hand-up", S.hand);
  el.querySelector(".mi").innerHTML = !S.local.mic ? `<span style="color:#ff8a8a;display:inline-flex;width:16px">${IC.micOff}</span>` : "";
  return el;
}

// Kutish ekrani: nima bo'layotgani aniq — ulanmoqdami, darsdamizmi, qaysi dars, kimdir boshqa joyda kutyaptimi
function waitingHtml() {
  const l = S.info.lesson, d = new Date(l.starts_at);
  const hm = (x) => `${pad(x.getHours())}:${pad(x.getMinutes())}`;
  if (!S.linked) return `<div class="spinner"></div><b>${esc(t("linking"))}</b>`;
  const lobby = isHost() && S.lobby.length
    ? `<button class="btn primary" data-act="admit" data-pid="all">✓ ${esc(S.lobby.map((x) => x.name).join(", "))} — darsga kiritish</button>` : "";
  const other = S.role === "teacher" ? S.waiting.map((x, i) => `<button class="btn primary" data-act="go-waiting" data-i="${i}">${esc(x.name)} sizni ${hm(new Date(x.at))} darsda kutyapti — o'tish</button>`).join("") : "";
  return `${lobby || other ? "" : `<div class="spinner"></div>`}<b>${esc(t(S.role === "student" ? "waitTeacher" : "waitStudent"))}</b>${lobby}${other}
    <span class="tiny">${esc(t("inRoom", { n: partnerName() }))}</span>
    <span class="tiny">${d.getDate()} ${MONTHS[LANG][d.getMonth()]} · ${hm(d)}</span>`;
}

const refreshWaiting = () => { const w = $(".waiting"); if (w) w.innerHTML = waitingHtml(); };  // o'z videosi miltillamasin

function renderStage() {
  const stage = $("#stage");
  if (!stage) return;
  const wbOpen = S.wb.open;
  const peers = [...S.peers.values()];
  stage.innerHTML = "";
  for (const p of peers) { p.tile = makeTile(p); updateTile(p, true); p.tile.classList.toggle("pinned", S.pinned === p.pid); }
  const mine = S.local.hideSelf ? null : myTile();
  if (!peers.length) {
    const wait = document.createElement("div");
    wait.className = "grid solo"; wait.style.setProperty("--cols", 1);
    if (mine) wait.appendChild(mine);
    stage.appendChild(wait);
    const msg = document.createElement("div");
    msg.className = "waiting";
    msg.innerHTML = waitingHtml();
    stage.appendChild(msg);
  } else if (S.layout === "grid" || peers.length > 2) {
    const grid = document.createElement("div");
    grid.className = "grid";
    const n = peers.length + (mine ? 1 : 0);
    grid.style.setProperty("--cols", n <= 1 ? 1 : n <= 4 ? 2 : 3);
    peers.forEach((p) => grid.appendChild(p.tile));
    if (mine) grid.appendChild(mine);
    stage.appendChild(grid);
  } else {
    const main = (S.pinned && S.peers.get(S.pinned)) || peers.find((p) => p.state?.screen) || (S.active && S.peers.get(S.active)) || peers[0];
    const grid = document.createElement("div");
    grid.className = "grid"; grid.style.setProperty("--cols", 1);
    grid.appendChild(main.tile);
    stage.appendChild(grid);
    const others = peers.filter((p) => p !== main);
    if (others.length) { const fs = document.createElement("div"); fs.className = "filmstrip"; others.forEach((p) => fs.appendChild(p.tile)); stage.appendChild(fs); }
    if (mine) { mine.classList.add("self-pip"); grid.style.position = "relative"; grid.appendChild(mine); }
  }
  if (wbOpen) stage.appendChild(boardEl());
}

function floatEmoji(emoji, pid) {
  const stage = $("#stage");
  if (!stage) return;
  const el = document.createElement("div");
  el.className = "float-emoji";
  el.textContent = emoji;
  el.style.left = (15 + Math.random() * 65) + "%";
  stage.appendChild(el);
  setTimeout(() => el.remove(), 3100);
  if (pid !== S.pid) { const p = S.peers.get(pid); if (p && S.peers.size > 1) toast(`${p.name} ${emoji}`, 1500); }
}

// ================================================================ boshqaruv tugmalari
function ctl(act, icon, label, cls = "", badge = 0) {
  return `<button class="ctl ${cls}" data-act="${act}" aria-label="${esc(label)}" title="${esc(label)}">${icon}<span>${esc(label)}</span>${badge ? `<i class="badge">${badge}</i>` : ""}</button>`;
}
function renderControls() {
  const box = $("#controls");
  if (!box) return;
  const all = extraControls();
  const main = [
    ctl("mic", S.local.mic ? IC.mic : IC.micOff, t("mic"), S.local.mic ? "" : "off"),
    ctl("cam", S.local.cam ? IC.cam : IC.camOff, t("cam"), S.local.cam ? "" : "off"),
    ctl("chat", IC.chat, t("chat"), S.side === "chat" ? "on" : "", S.unread),
    ctl("hand", IC.hand, t("hand"), S.hand ? "on" : ""),
  ];
  const leaveBtn = ctl("leave", IC.phone, isHost() ? t("end") : t("leave"), "end");
  // telefonda: asosiy 4 ta + «Yana» (qolganlari menyuda); kompyuterda — hammasi bir qatorda
  box.innerHTML = matchMedia("(max-width:640px)").matches
    ? [...main, ctl("more", IC.more, t("more"), "", isHost() ? S.lobby.length : 0), leaveBtn].join("")
    : [...main.slice(0, 2), ...all, ...main.slice(2), leaveBtn].join("");
  const pop = $(".pop.menu");
  if (pop) pop.innerHTML = all.join("");
}

function extraControls() {
  const canShare = !!navigator.mediaDevices?.getDisplayMedia;
  const multiCam = S.devices.videoinput.length > 1;
  return [
    multiCam ? ctl("flip", IC.flip, t("flip")) : "",
    canShare ? ctl("share", IC.screen, t("share"), S.local.screen ? "on" : "") : "",
    ctl("people", IC.people, t("people"), S.side === "people" ? "on" : "", isHost() ? S.lobby.length : 0),
    S.steps ? ctl("steps", IC.steps, t("steps"), S.side === "steps" ? "on" : "", `${S.steps.filter((x) => x.done).length}/${S.steps.length}`) : "",
    ctl("react", IC.smile, t("react")),
    ctl("board", IC.board, t("board"), S.wb.open ? "on" : ""),
    isHost() ? ctl("rec", IC.rec, t("rec"), S.rec.mine ? "off" : "") : "",
    ctl("settings", IC.gear, t("settings"), S.side === "settings" ? "on" : ""),
    matchMedia("(max-width:640px)").matches ? ctl("layout", IC.grid, t("layout")) : "",
  ].filter(Boolean);
}

async function toggleMic(on = !S.local.mic) {
  S.local.mic = on;
  if (on && !S.local.audio) {
    try { const s = await getMedia({ video: false, audio: true }); S.local.audio = s.getAudioTracks()[0]; replaceAll("audio"); recAudioAdd(S.local.audio, true); }
    catch (_) { S.local.mic = false; toast(t("noMedia")); }
  }
  if (S.local.audio) S.local.audio.enabled = S.local.mic;
  sendState(); renderControls(); refreshMine();
}

async function toggleCam(on = !S.local.cam) {
  S.local.cam = on;
  if (on && !S.local.video) {
    try { const s = await getMedia({ video: true, audio: false }); S.local.video = s.getVideoTracks()[0]; if (S.local.blur) await startBlur(); replaceAll("video"); }
    catch (_) { S.local.cam = false; toast(t("noMedia")); }
  } else if (!on && S.local.video && !S.local.screen) {
    // kamera chiroqi o'chsin: trek to'xtatiladi, yuborish ham to'xtaydi
    stopBlur(); S.local.video.stop(); S.local.video = null; replaceAll("video");
  }
  sendState(); renderControls(); refreshMine();
}

function refreshMine() {
  const old = document.querySelector(".tile.me");
  if (!old) return renderStage();
  const fresh = myTile();
  fresh.className = old.className;
  fresh.classList.toggle("camoff", !S.local.cam || !senderTrack("video"));
  fresh.classList.toggle("hand-up", S.hand);
  old.replaceWith(fresh);
}

async function flipCam() {
  const cams = S.devices.videoinput;
  if (cams.length < 2) return;
  S.local.facing = S.local.facing === "user" ? "environment" : "user";
  const idx = cams.findIndex((d) => d.deviceId === S.sel.cam);
  S.sel.cam = cams[(idx + 1) % cams.length].deviceId;
  await switchVideoDevice();
}

async function switchVideoDevice() {
  if (!S.local.cam) return;
  try {
    const s = await getMedia({ video: true, audio: false });
    S.local.video?.stop();
    S.local.video = s.getVideoTracks()[0];
    if (S.local.blur) await startBlur();
    replaceAll("video"); refreshMine();
  } catch (_) { toast(t("noMedia")); }
}

async function switchAudioDevice() {
  try {
    const s = await getMedia({ video: false, audio: true });
    S.local.audio?.stop();
    S.local.audio = s.getAudioTracks()[0];
    S.local.audio.enabled = S.local.mic;
    replaceAll("audio"); recAudioAdd(S.local.audio, true);
  } catch (_) { toast(t("noMedia")); }
}

async function toggleShare() {
  if (S.local.screen) return stopShare();
  try {
    const s = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 15 }, audio: false });
    S.local.screen = s.getVideoTracks()[0];
    S.local.screen.contentHint = "detail";
    S.local.screen.onended = () => stopShare();
    replaceAll("video"); sendState(); renderControls(); refreshMine();
  } catch (_) { /* foydalanuvchi bekor qildi */ }
}
function stopShare() {
  S.local.screen?.stop(); S.local.screen = null;
  replaceAll("video"); sendState(); renderControls(); refreshMine();
}

// ---------------------------------------------------------------- fonni xiralashtirish (MediaPipe, ixtiyoriy)
async function startBlur() {
  if (!S.local.video) return;
  try {
    const vision = await import("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs");
    const files = await vision.FilesetResolver.forVisionTasks("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm");
    S.seg = S.seg || await vision.ImageSegmenter.createFromOptions(files, {
      baseOptions: { modelAssetPath: "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite", delegate: "GPU" },
      runningMode: "VIDEO", outputCategoryMask: true,
    });
    stopBlur(false);
    const src = document.createElement("video");
    src.muted = true; src.playsInline = true; src.srcObject = new MediaStream([S.local.video]); await src.play();
    const w = src.videoWidth || 640, h = src.videoHeight || 360;
    const out = Object.assign(document.createElement("canvas"), { width: w, height: h });
    const mask = Object.assign(document.createElement("canvas"), { width: w, height: h });
    const octx = out.getContext("2d"), mctx = mask.getContext("2d");
    const img = mctx.createImageData(w, h);
    let last = -1;
    const loop = () => {
      if (!S.local.blur || !S.local.blurTrack) return;
      const now = performance.now();
      if (src.currentTime !== last) {
        last = src.currentTime;
        S.seg.segmentForVideo(src, now, (res) => {
          const m = res.categoryMask.getAsUint8Array();
          for (let i = 0; i < m.length; i++) { img.data[i * 4 + 3] = m[i] === 0 ? 255 : 0; } // 0 — odam
          mctx.putImageData(img, 0, 0);
          octx.save(); octx.filter = "blur(14px)"; octx.drawImage(src, 0, 0, w, h); octx.restore();
          octx.save(); octx.globalCompositeOperation = "destination-out"; octx.drawImage(mask, 0, 0); octx.restore();
          octx.save(); octx.globalCompositeOperation = "destination-over"; octx.drawImage(src, 0, 0, w, h); octx.restore();
          res.categoryMask.close?.();
        });
      }
      S.blurRaf = requestAnimationFrame(loop);
    };
    // odamni o'tkir, fonni xira qilish: fon (xira) ustidan odam maskasi bilan asl kadr
    S.local.blurTrack = out.captureStream(24).getVideoTracks()[0];
    loop();
    replaceAll("video"); refreshMine(); sendState();
  } catch (e) {
    console.warn("blur", e);
    S.local.blur = false; toast("Fonni xiralashtirish bu qurilmada ishlamaydi");
  }
}
function stopBlur(apply = true) {
  cancelAnimationFrame(S.blurRaf);
  S.local.blurTrack?.stop(); S.local.blurTrack = null;
  if (apply) { replaceAll("video"); refreshMine(); }
}

// ================================================================ yon panel: chat, ishtirokchilar, sozlamalar
function toggleSide(name) {
  S.side = S.side === name ? null : name;
  if (S.side === "chat") S.unread = 0;
  renderSide(); renderControls();
}

function renderSide() {
  const wrap = $("#side-wrap");
  if (!wrap) return;
  if (!S.side) { wrap.innerHTML = ""; return; }
  const narrow = matchMedia("(max-width:900px)").matches;
  let body = "", foot = "";
  if (S.side === "chat") {
    body = S.chat.map((m) => `<div class="msg ${m.pid === S.pid ? "mine" : ""}"><div class="who">${esc(m.name)} · ${new Date(m.at).toLocaleTimeString(LANG, { hour: "2-digit", minute: "2-digit" })}</div>
      ${m.text ? `<div>${linkify(m.text)}</div>` : ""}${m.file ? `<a href="${esc(m.file.url)}&t=${encodeURIComponent(TOKEN)}" target="_blank" rel="noopener">📎 ${esc(m.file.name)}</a>` : ""}</div>`).join("")
      || `<div class="tiny" style="text-align:center;margin-top:20px">${esc(t("chat"))}</div>`;
    foot = `<form id="chat-form"><label class="icon-btn" title="${esc(t("file"))}" style="margin:0">${IC.clip}<input type="file" id="chat-file" hidden></label>
      <input id="chat-input" placeholder="${esc(t("typeMsg"))}" autocomplete="off" maxlength="2000"><button class="btn primary sm" type="submit">${esc(t("send"))}</button></form>`;
  } else if (S.side === "people") {
    const row = (name, role, st, pid, me) => `<div class="person"><div class="av">${esc(initials(name))}</div><div class="grow"><b>${esc(name)}${me ? ` (${esc(t("you"))})` : ""}</b>
      <div class="tiny">${esc(t(role))}</div></div>${st.hand ? "✋" : ""}<span style="display:inline-flex;width:18px;color:${st.mic === false ? "#ff8a8a" : "var(--ink-2)"}">${st.mic === false ? IC.micOff : IC.mic}</span>
      ${isHost() && !me && role !== "teacher" ? `<button class="btn sm ghost" data-act="mute-one" data-pid="${pid}">${IC.micOff}</button><button class="btn sm ghost" data-act="kick" data-pid="${pid}">${IC.x}</button>` : ""}</div>`;
    body = (isHost() && S.lobby.length ? `<div class="tiny">${esc(t("lobby"))}</div>${S.lobby.map((x) => `<div class="person"><div class="av">${esc(initials(x.name))}</div><div class="grow"><b>${esc(x.name)}</b></div>
      <button class="btn sm primary" data-act="admit" data-pid="${x.pid}">✓</button><button class="btn sm ghost" data-act="deny" data-pid="${x.pid}">✕</button></div>`).join("")}` : "")
      + row(S.me.name, S.role, { mic: S.local.mic, hand: S.hand }, "me", true)
      + [...S.peers.values()].map((p) => row(p.name, p.role, p.state || {}, p.pid, false)).join("")
      + (isHost() ? `<button class="btn ghost block" data-act="mute-all">${IC.micOff} Hammani ovozsiz qilish</button>
        <label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="lobby-toggle" style="width:auto" ${S.lobbyOn ? "checked" : ""}> ${esc(t("lobby"))}</label>` : "");
  } else if (S.side === "steps") {
    const mine = S.role === "teacher";
    body = (S.steps || []).map((x) => `<label class="person" style="cursor:${mine ? "pointer" : "default"}"><input type="checkbox" class="step-box" data-n="${x.n}" style="width:auto" ${x.done ? "checked" : ""} ${mine ? "" : "disabled"}>
      <div class="grow" style="${x.done ? "opacity:.65;text-decoration:line-through" : ""}">${esc(x.text)}</div></label>`).join("")
      + `<div class="tiny">${mine ? "Har bir qadamni bajargach belgilang (~50 daqiqa). Oxirida «Tugatish» — qolgan masalalar sotuv menejeri bilan." : "O'qituvchi belgilagan qadamlar"}</div>`;
  } else if (S.side === "settings") {
    body = `<div class="dev" id="side-dev"></div>
      <label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="opt-blur" style="width:auto" ${S.local.blur ? "checked" : ""}> ${esc(t("blur"))}</label>
      <label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="opt-mirror" style="width:auto" ${S.local.mirror ? "checked" : ""}> ${esc(t("mirror"))}</label>
      <label style="display:flex;gap:8px;align-items:center"><input type="checkbox" id="opt-hide" style="width:auto" ${S.local.hideSelf ? "checked" : ""}> ${esc(t("hideSelf"))}</label>
      ${document.pictureInPictureEnabled ? `<button class="btn ghost block" data-act="pip">${esc(t("pip"))}</button>` : ""}
      <button class="btn ghost block" data-act="fullscreen">${esc(t("full"))}</button>
      ${IN_TG ? `<button class="btn ghost block" data-act="open-browser">${esc(t("openBrowser"))}</button>` : ""}`;
  }
  wrap.innerHTML = `${narrow ? `<div class="backdrop" data-act="close-side"></div>` : ""}<aside class="side" aria-label="${esc(t(S.side))}">
    <header><h2>${esc(t(S.side))}</h2><button class="icon-btn" data-act="close-side" aria-label="Yopish">${IC.x}</button></header>
    <div class="body" id="side-body">${body}</div>${foot}</aside>`;
  if (S.side === "settings") renderDeviceSelects($("#side-dev"));
  const b = $("#side-body"); if (S.side === "chat" && b) b.scrollTop = b.scrollHeight;
}

const linkify = (s) => esc(s).replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');

function renderLobbyBar() {
  const box = $("#lobby-bar");
  if (!box) return;
  box.innerHTML = isHost() && S.lobby.length ? `<div class="lobby-bar"><span>🚪</span><div class="grow"><b>${esc(S.lobby.map((x) => x.name).join(", "))}</b> — ${esc(t("lobby"))}</div>
    <button class="btn sm primary" data-act="admit" data-pid="all">✓ Qabul qilish</button></div>` : "";
  refreshWaiting();
  renderControls();
}

function renderLobbyScreen() {
  ROOT.innerHTML = `<div class="center lobby-screen"><div class="preview" style="width:min(520px,92vw)"><video id="pv-video" autoplay playsinline muted style="transform:scaleX(-1)"></video></div>
    <h1>${esc(t("lobby"))}</h1><p class="muted">${esc(t("lobbyText"))}</p><div class="spinner"></div>
    <button class="btn ghost" data-act="leave">${esc(t("leave"))}</button></div>`;
  const v = $("#pv-video"); if (v && S.local.stream) { v.srcObject = S.local.stream; v.play().catch(() => {}); }
}

// ================================================================ doska (hamma bir vaqtda chizadi)
const WB = { color: "#111827", width: 3, eraser: false, canvas: null, ctx: null, drawing: null, pending: [] };
function boardEl() {
  const el = document.createElement("div");
  el.className = "wb";
  const colors = ["#111827", "#ef4444", "#2563eb", "#16a34a", "#f59e0b"];
  el.innerHTML = `<canvas></canvas><div class="tools">${colors.map((c) => `<button data-act="wb-color" data-c="${c}" aria-pressed="${!WB.eraser && WB.color === c}" aria-label="${c}"><span class="sw" style="background:${c}"></span></button>`).join("")}
    <button data-act="wb-width" aria-label="Qalinlik" style="color:#fff">${WB.width > 3 ? "●" : "•"}</button>
    <button data-act="wb-eraser" aria-pressed="${WB.eraser}" style="color:#fff" aria-label="O'chirg'ich">${IC.eraser}</button>
    ${isHost() ? `<button data-act="wb-clear" style="color:#fff" aria-label="Tozalash">${IC.trash}</button>` : ""}
    <button data-act="board" style="color:#fff" aria-label="Yopish">${IC.x}</button></div>`;
  const cv = el.querySelector("canvas");
  WB.canvas = cv; WB.ctx = cv.getContext("2d");
  requestAnimationFrame(() => { wbResize(); });
  cv.addEventListener("pointerdown", (e) => { cv.setPointerCapture(e.pointerId); WB.drawing = { id: Math.random().toString(36).slice(2, 9), last: wbPt(e) }; WB.pending = [WB.drawing.last]; });
  cv.addEventListener("pointermove", (e) => {
    if (!WB.drawing) return;
    const pt = wbPt(e);
    WB.pending.push(pt);
    wbSegment({ c: WB.color, w: WB.width, e: WB.eraser, p: [WB.drawing.last, pt] });
    WB.drawing.last = pt;
  });
  const up = () => { if (WB.drawing) { wbFlush(); WB.drawing = null; } };
  cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  return el;
}
const wbPt = (e) => { const r = WB.canvas.getBoundingClientRect(); return [+((e.clientX - r.left) / r.width).toFixed(4), +((e.clientY - r.top) / r.height).toFixed(4)]; };
function wbFlush() {
  if (WB.pending.length < 2) { WB.pending = WB.drawing ? [WB.drawing.last] : []; return; }
  const op = { k: "seg", c: WB.color, w: WB.width, e: WB.eraser, p: WB.pending };
  S.wb.ops.push(op); send({ t: "wb", op });
  WB.pending = WB.drawing ? [WB.drawing.last] : [];
}
setInterval(() => { if (WB.drawing && WB.pending.length > 1) wbFlush(); }, 60);
function wbResize() {
  const cv = WB.canvas;
  if (!cv || !cv.isConnected) return;
  const r = cv.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
  cv.width = Math.max(1, r.width * dpr); cv.height = Math.max(1, r.height * dpr);
  WB.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  for (const op of S.wb.ops) wbDrawOp(op);
}
window.addEventListener("resize", () => { wbResize(); renderSide(); });
function wbSegment(op) {
  const ctx = WB.ctx, cv = WB.canvas;
  if (!ctx || !cv?.isConnected) return;
  const r = cv.getBoundingClientRect();
  ctx.save();
  ctx.globalCompositeOperation = op.e ? "destination-out" : "source-over";
  ctx.strokeStyle = op.c; ctx.lineWidth = op.e ? op.w * 6 : op.w; ctx.lineCap = "round"; ctx.lineJoin = "round";
  ctx.beginPath();
  op.p.forEach(([x, y], i) => (i ? ctx.lineTo(x * r.width, y * r.height) : ctx.moveTo(x * r.width, y * r.height)));
  ctx.stroke(); ctx.restore();
}
function wbDrawOp(op, fromRemote = false) {
  if (op.k === "clear") { const r = WB.canvas?.getBoundingClientRect(); if (r) WB.ctx.clearRect(0, 0, r.width, r.height); return; }
  if (op.k === "seg") wbSegment(op);
  if (fromRemote && !S.wb.open) return;
}
function toggleBoard(open = !S.wb.open, announce = true) {
  S.wb.open = open;
  if (announce) send({ t: "wb-open", open });
  renderStage(); renderControls();
}

// ================================================================ yozib olish (o'qituvchi brauzerida; dars tekshiruvi uchun)
const REC = { ctx: null, dest: null, sources: new Set() };
function recAudioAdd(track, replaceMine = false) {
  if (!S.rec.mine || !track) return;
  try {
    if (replaceMine && REC.mine) { REC.mine.disconnect(); }
    const src = REC.ctx.createMediaStreamSource(new MediaStream([track]));
    src.connect(REC.dest);
    if (replaceMine) REC.mine = src;
  } catch (_) { /* */ }
}

function maybeAutoRecord() {
  if (S.role === "teacher" && S.info.policy.auto_record && S.lesson.status === "in_progress" && !S.rec.mine && window.MediaRecorder) startRec();
}

async function startRec() {
  if (!window.MediaRecorder) return toast("Bu brauzer yozib olishni qo'llamaydi");
  // 960×540: yozuv uchun yetarli; 1280×720 o'qituvchi qurilmasini yuklab, jonli video sifatini pasaytirardi
  const W = 960, H = 540;
  const canvas = Object.assign(document.createElement("canvas"), { width: W, height: H });
  const c2d = canvas.getContext("2d");
  REC.ctx = new (window.AudioContext || window.webkitAudioContext)();
  await REC.ctx.resume().catch(() => {});
  REC.dest = REC.ctx.createMediaStreamDestination();
  const mime = ["video/webm;codecs=vp8,opus", "video/webm", "video/mp4"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
  const stream = new MediaStream([...canvas.captureStream(15).getVideoTracks(), ...REC.dest.stream.getAudioTracks()]);
  const rec = new MediaRecorder(stream, { ...(mime ? { mimeType: mime } : {}), videoBitsPerSecond: 500_000, audioBitsPerSecond: 48_000 });
  const rid = [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, "0")).join("");
  S.rec.mine = { rec, rid, token: TOKEN, seq: 0, queue: Promise.resolve(), started: Date.now(), mime: rec.mimeType || mime || "video/webm" };
  if (S.local.audio) recAudioAdd(S.local.audio, true);
  for (const p of S.peers.values()) p.stream.getAudioTracks().forEach((tr) => recAudioAdd(tr));
  const draw = () => {
    if (!S.rec.mine) return;
    c2d.fillStyle = "#0b1020"; c2d.fillRect(0, 0, W, H);
    const boardCv = S.wb.open ? WB.canvas : null;
    const remote = [...document.querySelectorAll(".tile:not(.me) video")].find((v) => v.videoWidth);
    const mainEl = boardCv || remote;
    if (mainEl) {
      const sw = mainEl.videoWidth || mainEl.width, sh = mainEl.videoHeight || mainEl.height;
      const k = Math.min(W / sw, H / sh), dw = sw * k, dh = sh * k;
      if (boardCv) { c2d.fillStyle = "#fff"; c2d.fillRect((W - dw) / 2, (H - dh) / 2, dw, dh); }
      c2d.drawImage(mainEl, (W - dw) / 2, (H - dh) / 2, dw, dh);
    }
    const self = document.querySelector(".tile.me video");
    if (self?.videoWidth) { const w = 200, h = w * self.videoHeight / self.videoWidth; c2d.drawImage(self, W - w - 12, H - h - 12, w, h); }
    c2d.fillStyle = "rgba(0,0,0,.5)"; c2d.fillRect(12, 12, 280, 28);
    c2d.fillStyle = "#fff"; c2d.font = "600 15px system-ui";
    c2d.fillText(`● ${S.info.lesson.teacher} · ${S.info.lesson.student}`, 20, 31);
  };
  S.rec.timer = setInterval(draw, 66);
  rec.ondataavailable = (e) => { if (e.data && e.data.size) uploadChunk(e.data); };
  rec.onstop = () => finishRec();
  rec.start(5000);
  send({ t: "rec", on: true });
  renderControls();
}

function uploadChunk(blob) {
  const m = S.rec.mine;
  if (!m) return;
  const seq = ++m.seq;
  m.queue = m.queue.then(async () => {
    for (let attempt = 0; attempt < 6; attempt++) {
      try {
        const r = await fetch(`/app/room/rec?t=${encodeURIComponent(m.token)}&rid=${m.rid}&seq=${seq}`, { method: "POST", body: blob, headers: { "Content-Type": m.mime.split(";")[0] } });
        if (r.ok || r.status === 409) return;
      } catch (_) { /* tarmoq — qayta urinamiz */ }
      await new Promise((res) => setTimeout(res, 1500 * (attempt + 1)));
    }
  });
}

function stopRec() {
  const m = S.rec.mine;
  if (!m) return Promise.resolve();
  if (m.stopping) return m.stopping;
  clearInterval(S.rec.timer);
  m.stopping = new Promise((resolve) => { m.done = resolve; try { m.rec.stop(); } catch (_) { finishRec(); } });
  return m.stopping;
}

async function finishRec() {
  const m = S.rec.mine;
  if (!m) return;
  S.rec.mine = null;
  send({ t: "rec", on: false });
  await m.queue;
  const dur = Math.round((Date.now() - m.started) / 1000);
  try { await fetch(`/app/room/rec/done?t=${encodeURIComponent(m.token)}&rid=${m.rid}&dur=${dur}`, { method: "POST" }); } catch (_) { /* */ }
  REC.ctx?.close().catch(() => {});
  renderControls();
  m.done?.();
}

// ================================================================ chiqish va yakun
async function leave(endForAll = false) {
  if (endForAll) send({ t: "end" });
  S.leaving = true;
  await stopRec();
  finish(endForAll ? t("ended") : t("left"));
}

function finish(text) {
  S.ended = true;
  stopRec();
  for (const p of S.peers.values()) { try { p.pc?.close(); } catch (_) { /* */ } }
  S.peers.clear();
  stopBlur(false); S.local.screen?.stop(); stopLocal();
  try { S.ws?.close(); } catch (_) { /* */ }
  ROOT.innerHTML = `<div class="center"><h1>${esc(text)}</h1>
    <button class="btn primary" data-act="back">${esc(t("back"))}</button>
    ${text === t("left") ? `<button class="btn ghost" data-act="rejoin">${esc(t("again"))}</button>` : ""}</div>`;
}

function goBack() {
  const fromPanel = document.referrer.includes("/panel/");
  if (IN_TG || fromPanel || document.referrer.includes("/app/")) location.href = fromPanel ? "/panel/" : (S.info?.return || "/app/");
  else history.length > 1 ? history.back() : (location.href = "/app/");
}

// ================================================================ hodisalar
const A = {
  back: goBack,
  rejoin: () => location.reload(),
  "go-waiting": (el) => moveTo(S.waiting[+el.dataset.i]?.token, true),
  "open-browser": () => { const url = location.href; if (tg?.openLink) tg.openLink(url); else window.open(url, "_blank"); },
  "pv-mic": () => { S.local.mic = !S.local.mic; if (S.local.audio) S.local.audio.enabled = S.local.mic; renderPreviewState(); },
  "pv-cam": async () => { S.local.cam = !S.local.cam; if (!S.local.cam) { S.local.video?.stop(); S.local.video = null; const v = $("#pv-video"); if (v) v.srcObject = S.local.audio ? new MediaStream([S.local.audio]) : null; renderPreviewState(); } else { await startPreview(); } },
  join: () => { $("#join-btn").disabled = true; $("#join-btn").textContent = t("joining"); join(); },
  "join-nomedia": () => join(true),
  mic: () => toggleMic(),
  cam: () => toggleCam(),
  flip: () => flipCam(),
  share: () => toggleShare(),
  chat: () => toggleSide("chat"),
  people: () => toggleSide("people"),
  steps: () => toggleSide("steps"),
  settings: async () => { await listDevices(); toggleSide("settings"); },
  "close-side": () => { S.side = null; renderSide(); renderControls(); },
  hand: () => { S.hand = !S.hand; sendState(); renderControls(); refreshMine(); },
  react: (el) => {
    const old = $(".pop");
    if (old) return old.remove();
    const pop = document.createElement("div");
    pop.className = "pop";
    pop.innerHTML = ["👍", "👏", "❤️", "😂", "😮", "🎉", "🙌", "🤔", "✅", "❓"].map((e) => `<button data-act="emoji" data-e="${e}">${e}</button>`).join("");
    $(".call").appendChild(pop);
    el.blur();
  },
  emoji: (el) => { send({ t: "react", emoji: el.dataset.e }); $(".pop")?.remove(); },
  more: () => {
    const old = $(".pop.menu");
    if (old) return old.remove();
    const pop = document.createElement("div");
    pop.className = "pop menu";
    pop.innerHTML = extraControls().join("");
    $(".call").appendChild(pop);
  },
  board: () => toggleBoard(),
  "wb-color": (el) => { WB.color = el.dataset.c; WB.eraser = false; renderStage(); },
  "wb-width": () => { WB.width = WB.width > 3 ? 3 : 7; renderStage(); },
  "wb-eraser": () => { WB.eraser = !WB.eraser; renderStage(); },
  "wb-clear": () => { S.wb.ops = []; send({ t: "wb", op: { k: "clear" } }); wbDrawOp({ k: "clear" }); },
  rec: () => (S.rec.mine ? stopRec() : startRec()),
  layout: () => { S.layout = S.layout === "grid" ? "speaker" : "grid"; renderStage(); },
  pin: (el) => { S.pinned = S.pinned === el.dataset.pid ? null : el.dataset.pid; S.layout = "speaker"; renderStage(); },
  pip: async () => {
    const v = document.querySelector(".tile:not(.me) video") || document.querySelector(".tile video");
    try { if (document.pictureInPictureElement) await document.exitPictureInPicture(); else await v?.requestPictureInPicture(); } catch (_) { toast("PiP ishlamaydi"); }
  },
  fullscreen: async () => {
    try {
      if (tg?.requestFullscreen && tg.isVersionAtLeast?.("8.0")) return tg.isFullscreen ? tg.exitFullscreen() : tg.requestFullscreen();
      if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen();
    } catch (_) { /* */ }
  },
  start: () => send({ t: "start" }),
  admit: (el) => { send({ t: "admit", pid: el.dataset.pid }); S.lobby = el.dataset.pid === "all" ? [] : S.lobby.filter((x) => x.pid !== el.dataset.pid); renderLobbyBar(); renderSide(); },
  deny: (el) => { send({ t: "deny", pid: el.dataset.pid }); S.lobby = S.lobby.filter((x) => x.pid !== el.dataset.pid); renderLobbyBar(); renderSide(); },
  "mute-one": (el) => send({ t: "mute", pid: el.dataset.pid }),
  "mute-all": () => { send({ t: "mute", pid: "all" }); toast("✓"); },
  kick: (el) => { if (confirm("Darsdan chiqarilsinmi?")) send({ t: "kick", pid: el.dataset.pid }); },
  leave: () => {
    if (isHost() && S.lesson.status === "in_progress" && S.role === "teacher") {
      if (confirm("Dars hamma uchun yakunlansinmi? (Bekor — faqat o'zingiz chiqasiz)")) return leave(true);
    }
    leave(false);
  },
};

document.addEventListener("click", (e) => {
  document.querySelectorAll(".tile:not(.me) video").forEach((v) => { if (v.paused) v.play().catch(() => {}); });  // iOS: ovoz bosishdan keyin
  const el = e.target.closest("[data-act]");
  if (!el || el.disabled) return;
  const fn = A[el.dataset.act];
  if (el.closest(".pop.menu") && el.dataset.act !== "more") $(".pop.menu")?.remove();
  if (fn) { e.preventDefault(); fn(el); }
});
window.addEventListener("resize", () => renderControls());
document.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.dataset.dev) {
    S.sel[el.dataset.dev] = el.value;
    if (el.dataset.dev === "cam") { if ($("#pv-video")) await startPreview(); else await switchVideoDevice(); }
    if (el.dataset.dev === "mic") { if ($("#pv-video")) await startPreview(); else await switchAudioDevice(); }
    if (el.dataset.dev === "spk") document.querySelectorAll("video").forEach((v) => v.setSinkId?.(el.value).catch(() => {}));
  }
  if (el.id === "opt-blur") { S.local.blur = el.checked; if (el.checked) await startBlur(); else stopBlur(); }
  if (el.id === "opt-mirror") { S.local.mirror = el.checked; refreshMine(); }
  if (el.id === "opt-hide") { S.local.hideSelf = el.checked; renderStage(); }
  if (el.id === "lobby-toggle") send({ t: "lobby", on: el.checked });
  if (el.classList.contains("step-box")) send({ t: "step", n: +el.dataset.n, done: el.checked });
  if (el.id === "chat-file" && el.files[0]) {
    const fd = new FormData(); fd.append("file", el.files[0], el.files[0].name);
    try {
      const r = await fetch(`/app/room/file?t=${encodeURIComponent(TOKEN)}`, { method: "POST", body: fd });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error);
      send({ t: "chat", text: "", file: d });
    } catch (err) { toast(err.message || "Fayl yuborilmadi"); }
  }
});
document.addEventListener("submit", (e) => {
  if (e.target.id !== "chat-form") return;
  e.preventDefault();
  const i = $("#chat-input");
  if (i.value.trim()) send({ t: "chat", text: i.value.trim() });
  i.value = "";
});
document.addEventListener("keydown", (e) => {
  if (!$(".call") || e.target.matches("input,textarea,select")) return;
  if (e.key === "m" || e.key === "M") toggleMic();
  if (e.key === "v" || e.key === "V") toggleCam();
});
window.addEventListener("beforeunload", () => { if (S.rec.mine) { try { S.rec.mine.rec.stop(); } catch (_) { /* */ } } });

boot();
