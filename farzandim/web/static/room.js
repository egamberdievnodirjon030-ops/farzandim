// Farzandim — ilova ichidagi video dars (Lisan Academy room.js asosida, guruh darsiga moslangan).
// WebRTC peer-to-peer, signal — /room/ws. O'qituvchi ↔ o'quvchi: video + ovoz; o'quvchi ↔ o'quvchi: faqat ovoz.
// Imkoniyatlar: kamera/mikrofon tekshiruvi, qurilma tanlash, ekran ulashish (o'qituvchi), doska, chat, qo'l ko'tarish,
// reaksiyalar, kutish zali, mikrofonlarni yopish va «so'z berish», tezkor savol (viktorina, XP bilan), yozib olish,
// galereya/spiker ko'rinishi, to'liq ekran, qayta ulanish, aloqa sifati.
import { AVATARS, confetti, sound } from "./core.js";

const $ = (s, r = document) => r.querySelector(s);
const TOKEN = new URLSearchParams(location.search).get("t") || "";
const ROOT = $("#room");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const initials = (n) => String(n || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((x) => x[0]).join("").toUpperCase();
const pad = (n) => String(n).padStart(2, "0");
const LETTERS = ["A", "B", "C", "D", "E", "F"];
const MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];

const P = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const IC = {
  mic: P('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>'),
  micOff: P('<path d="M3 3l18 18M9 9v2a3 3 0 0 0 5.1 2.1M15 9.3V6a3 3 0 0 0-5.7-1.3"/><path d="M5 11a7 7 0 0 0 11.5 5.4M19 11a7 7 0 0 1-.6 2.8M12 18v3"/>'),
  lock: P('<rect x="5" y="11" width="14" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>'),
  cam: P('<rect x="2.5" y="6" width="13" height="12" rx="3"/><path d="m15.5 10.5 6-3.5v10l-6-3.5"/>'),
  camOff: P('<path d="M3 3l18 18M15.5 15.5V18H5.5a3 3 0 0 1-3-3V9a3 3 0 0 1 2.2-2.9M9 6h3.5a3 3 0 0 1 3 3v1.5l6-3.5v10"/>'),
  screen: P('<rect x="2.5" y="4" width="19" height="13" rx="2.5"/><path d="M8 21h8M12 17v4M9 10.5l3-3 3 3M12 7.5v6"/>'),
  chat: P('<path d="M4 5h16v11H8l-4 4V5Z"/>'),
  people: P('<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6"/>'),
  hand: P('<path d="M7 12V6.5a1.5 1.5 0 0 1 3 0V11M10 11V4.5a1.5 1.5 0 0 1 3 0V11M13 11V5.5a1.5 1.5 0 0 1 3 0V12M16 12V8.5a1.5 1.5 0 0 1 3 0V14a7 7 0 0 1-7 7h-1a6 6 0 0 1-5-2.7L3.6 15a1.6 1.6 0 0 1 2.6-1.8L7 14"/>'),
  smile: P('<circle cx="12" cy="12" r="9"/><path d="M8.5 14.5a4.5 4.5 0 0 0 7 0M9 9.5h.01M15 9.5h.01"/>'),
  board: P('<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20l4-4 4 4M7 10l3-2 3 3 4-3"/>'),
  quiz: P('<path d="M13 2 4 14h7l-1 8 9-12h-7l1-8Z"/>'),
  more: P('<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'),
  phone: P('<path d="M3.5 14.5c5-5 12-5 17 0l-2 2.5-3.5-1.5v-2.5c-2-.7-4-.7-6 0V15.5L5.5 17l-2-2.5Z"/>'),
  flip: P('<path d="M4 8h12l-3-3M20 16H8l3 3"/>'),
  grid: P('<rect x="3" y="3" width="8" height="8" rx="2"/><rect x="13" y="3" width="8" height="8" rx="2"/><rect x="3" y="13" width="8" height="8" rx="2"/><rect x="13" y="13" width="8" height="8" rx="2"/>'),
  x: P('<path d="M6 6l12 12M18 6 6 18"/>'),
  pin: P('<path d="M9 4h6l-1 5 3 3H7l3-3-1-5ZM12 15v6"/>'),
  rec: P('<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5" fill="currentColor"/>'),
  gear: P('<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>'),
  clip: P('<path d="M21 11.5 12.5 20a5 5 0 0 1-7-7L14 4.5a3.5 3.5 0 0 1 5 5L10.5 18a2 2 0 0 1-3-3l7.5-7.5"/>'),
  play: P('<path d="M7 4.5v15l12-7.5-12-7.5Z"/>'),
  eraser: P('<path d="M7 21h10M3.5 14.5 13 5a2 2 0 0 1 2.8 0l3.2 3.2a2 2 0 0 1 0 2.8L11.5 18.5a2 2 0 0 1-1.4.5H7.9a2 2 0 0 1-1.4-.6l-3-3a2 2 0 0 1 0-2.9Z"/>'),
  trash: P('<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>'),
  door: P('<path d="M14 3H6v18h8M14 3l5 2v14l-5 2V3ZM11 12h.01"/>'),
};

const S = {
  info: null, me: null, role: null, pid: null, ws: null, wsTries: 0, leaving: false, ended: false,
  peers: new Map(), // pid -> {pid,name,role,state,can_speak,pc,caller,stream,tile,audioEl,analyser,level,quality}
  local: { stream: null, audio: null, video: null, screen: null, mic: true, cam: true, facing: "user", mirror: true, hideSelf: false },
  devices: { audioinput: [], videoinput: [], audiooutput: [] }, sel: { mic: "", cam: "", spk: "" },
  chat: [], unread: 0, side: null, lobby: [], layout: "auto", pinned: null, active: null, live: {}, hand: false,
  flags: { lobby_on: false, wb_all: false, wb_open: false, rec: false, mic_lock: false, chat_lock: false },
  canSpeak: false, rec: { mine: null }, wb: { open: false, ops: [] },
  quiz: { q: null, mine: null, result: null, progress: null, form: null, bank: null, filter: "" }, top: [],
};
const isHost = () => S.role === "teacher";
const avLink = (p) => isHost() || p.role === "teacher"; // o'qituvchi bilan — video+ovoz, sinfdosh bilan — faqat ovoz
const micLocked = () => !isHost() && S.flags.mic_lock && !S.canSpeak;

function toast(msg, ms = 3200) {
  const el = $("#toast");
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toast._t);
  toast._t = setTimeout(() => { el.hidden = true; }, ms);
}

// ================================================================ boshlash
async function boot() {
  if (!TOKEN) return fatal("Havola noto'g'ri", "«Jonli darslar» sahifasidagi «Darsga kirish» tugmasi orqali qayta kiring.");
  let info;
  try {
    const r = await fetch("/room/info?t=" + encodeURIComponent(TOKEN));
    info = await r.json();
    if (!r.ok) throw new Error(info.error || "Xatolik");
  } catch (e) { return fatal("Darsga kirib bo'lmadi", e.message); }
  S.info = info; S.me = info.me; S.role = info.me.role; S.live = info.live;
  // sinfda: o'quvchi mikrofoni o'chiq holda kiradi (o'qituvchi so'raganda yoqadi), kamera yoqiq
  if (!isHost()) S.local.mic = false;
  document.title = `${info.live.title} · Video dars`;
  prejoin();
}

function fatal(title, text) {
  ROOT.innerHTML = `<div class="center"><div class="big-emoji">🦉</div><h1>${esc(title)}</h1><p class="muted">${esc(text)}</p>
    <button class="btn primary" data-act="back">Platformaga qaytish</button></div>`;
}

// ================================================================ kirishdan oldin: kamera va mikrofon tekshiruvi
async function getMedia({ video = true, audio = true } = {}) {
  const hd = isHost(); // o'qituvchi — 1280×720; o'quvchi — 640×360 (o'qituvchiga yetarli, internet tejaladi)
  const constraints = {
    audio: audio ? { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: { ideal: 1 },
      ...(S.sel.mic ? { deviceId: { exact: S.sel.mic } } : {}) } : false,
    video: video ? { width: { ideal: hd ? 1280 : 640 }, height: { ideal: hd ? 720 : 360 }, frameRate: { ideal: hd ? 30 : 20, max: 30 },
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
  const lv = S.info.live;
  const when = new Date(lv.starts_at);
  const ava = AVATARS[S.me.avatar] || "🦉";
  ROOT.innerHTML = `<div class="prejoin">
    <div><div class="preview" id="pv"><video id="pv-video" autoplay playsinline muted></video><div class="off" id="pv-off" hidden><span>${esc(ava)}</span></div>
      <div class="ctrls"><button class="ctl" id="pv-mic" data-act="pv-mic" aria-label="Mikrofon">${IC.mic}</button><button class="ctl" id="pv-cam" data-act="pv-cam" aria-label="Kamera">${IC.cam}</button></div></div>
      <div class="meter" aria-hidden="true"><i id="pv-meter"></i></div>
      <div class="tiny" style="margin-top:8px">🎙 Gapirib ko'ring — yashil chiziq harakatlansa, mikrofon ishlayapti.</div></div>
    <div class="join-card">
      <div class="badge-live">📺 Jonli dars</div>
      <h1>${esc(lv.title)}</h1>
      <div class="who"><div class="av">${esc(initials(lv.teacher || "U"))}</div><div><b>${esc(lv.teacher || "O'qituvchi")}</b>
        <div class="tiny">${when.getDate()}-${MONTHS[when.getMonth()]} · ${pad(when.getHours())}:${pad(when.getMinutes())} · ${lv.duration} daqiqa</div></div></div>
      ${isHost() ? `<div class="tipbox">Siz darsni boshqarasiz: o'quvchilarni ko'rasiz, doska, ekran, tezkor savol va yozib olish sizda.</div>`
        : `<div class="tipbox">📏 Qoidalar: mikrofon o'chiq turadi — gapirmoqchi bo'lsangiz ✋ qo'l ko'taring. Sinfdoshlarni hurmat qiling 💜</div>`}
      <div id="pv-err">${errText ? `<div class="warnbox">${esc(errText)}</div>` : ""}</div>
      <div class="dev" id="pv-dev"></div>
      <button class="btn primary block big" id="join-btn" data-act="join">${IC.cam} Darsga kirish</button>
      <div class="tiny">${esc(S.me.name)} · ${isHost() ? "o'qituvchi" : "o'quvchi"}</div>
    </div></div>`;
  await startPreview();
}

async function startPreview() {
  stopLocal();
  if (!navigator.mediaDevices?.getUserMedia) return mediaFailed(new Error("insecure"));
  try {
    S.local.stream = await getMedia({ video: S.local.cam, audio: true });
  } catch (e) {
    try { S.local.stream = await getMedia({ video: false, audio: true }); S.local.cam = false; toast("Kamera topilmadi — faqat ovoz bilan"); }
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
  if (box) box.innerHTML = `<div class="warnbox"><b>Kamera yoki mikrofonga ruxsat berilmadi</b><div>Brauzer manzil satridagi 🔒 belgisini bosib, kamera va mikrofonga ruxsat bering, keyin sahifani yangilang.</div></div>
    <button class="btn ghost block" data-act="join-nomedia" style="margin-top:8px">Kamerasiz kirish</button>`;
  const j = $("#join-btn"); if (j) j.disabled = true;
  console.warn("media", e);
}

function renderPreviewState() {
  const mic = $("#pv-mic"), cam = $("#pv-cam");
  if (mic) { mic.classList.toggle("off", !S.local.mic); mic.innerHTML = S.local.mic ? IC.mic : IC.micOff; }
  if (cam) { cam.classList.toggle("off", !S.local.cam); cam.innerHTML = S.local.cam ? IC.cam : IC.camOff; }
  const off = $("#pv-off"); if (off) off.hidden = S.local.cam && !!S.local.video;
}

function renderDeviceSelects(box) {
  if (!box) return;
  const opt = (list, cur, label) => list.map((d, i) => `<option value="${esc(d.deviceId)}" ${d.deviceId === cur ? "selected" : ""}>${esc(d.label || label + " " + (i + 1))}</option>`).join("");
  box.innerHTML = `${S.devices.videoinput.length ? `<label for="sel-cam">Kamera</label><select id="sel-cam" data-dev="cam">${opt(S.devices.videoinput, S.sel.cam, "Kamera")}</select>` : ""}
    ${S.devices.audioinput.length ? `<label for="sel-mic">Mikrofon</label><select id="sel-mic" data-dev="mic">${opt(S.devices.audioinput, S.sel.mic, "Mikrofon")}</select>` : ""}
    ${S.devices.audiooutput.length && "setSinkId" in HTMLMediaElement.prototype ? `<label for="sel-spk">Dinamik</label><select id="sel-spk" data-dev="spk">${opt(S.devices.audiooutput, S.sel.spk, "Dinamik")}</select>` : ""}`;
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
function wsUrl() { return `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/room/ws?t=${encodeURIComponent(TOKEN)}`; }

function connect() {
  const ws = new WebSocket(wsUrl());
  S.ws = ws;
  ws.onopen = () => { S.wsTries = 0; $(".banner-net")?.remove(); };
  ws.onmessage = (ev) => { try { onMessage(JSON.parse(ev.data)); } catch (e) { console.error(e); } };
  ws.onclose = (ev) => {
    if (S.leaving || S.ended || ev.code === 4000) return;
    for (const p of S.peers.values()) closePeer(p.pid);
    showNetBanner("Aloqa uzildi — qayta ulanmoqda…");
    const delay = Math.min(10000, 1000 * 2 ** S.wsTries++);
    setTimeout(() => { if (!S.leaving && !S.ended) connect(); }, delay);
  };
}
const send = (msg) => { if (S.ws?.readyState === 1) S.ws.send(JSON.stringify(msg)); };
setInterval(() => send({ t: "ping" }), 20000);

function showNetBanner(text) {
  if (!$(".call")) return;
  let b = $(".banner-net");
  if (!b) { b = document.createElement("div"); b.className = "banner-net"; $(".call").insertBefore(b, $(".main")); }
  b.textContent = text;
}

async function join(noMedia = false) {
  if (noMedia) { stopLocal(); S.local.cam = false; S.local.mic = false; }
  try { meterCtx?.resume(); } catch (_) { /* */ }
  try { await navigator.wakeLock?.request("screen"); } catch (_) { /* */ }
  renderCall();
  connect();
}

function onMessage(m) {
  switch (m.t) {
    case "welcome":
      S.pid = m.pid; S.live = m.live; S.lobby = m.lobby || []; S.canSpeak = !!m.can_speak; S.top = m.top || [];
      setFlags(m, false);
      S.chat = m.chat || []; S.wb.ops = m.wb || [];
      if (m.quiz) { S.quiz.q = m.quiz; S.quiz.mine = m.my_answer ?? null; S.quiz.result = null; }
      if (micLocked() && S.local.mic) toggleMic(false, true);
      ROOT.querySelector(".lobby-screen")?.remove();
      renderCall();
      sendState();
      for (const p of m.peers) addPeer(p, true); // men yangi kelganman — men taklif yuboraman
      if (S.flags.wb_open && !S.wb.open) S.wb.open = true;
      renderAll();
      break;
    case "join": addPeer(m.peer, false); renderAll(); tuneAll(); if (isHost() && m.peer.role !== "teacher") sound.tap(); break;
    case "leave": closePeer(m.pid); renderAll(); tuneAll(); break;
    case "signal": onSignal(m.from, m.data); break;
    case "state": {
      const p = S.peers.get(m.pid);
      if (p) {
        if (m.state.hand && !p.state?.hand && isHost()) { toast(`✋ ${p.name} qo'l ko'tardi`); sound.tap(); }
        p.state = m.state; if (m.can_speak !== undefined) p.can_speak = m.can_speak;
        updateTile(p); renderStrip(); sideIf("people");
      }
      break;
    }
    case "flags": setFlags(m, true); break;
    case "speak":
      S.canSpeak = m.on;
      if (m.on) { S.hand = false; toast("🎤 Sizga so'z berildi — gapiring!", 4000); sound.good(); toggleMic(true); }
      else { toast("Rahmat! Mikrofon yopildi"); if (S.local.mic && S.flags.mic_lock) toggleMic(false, true); }
      sendState(); renderControls(); refreshMine();
      break;
    case "chat": S.chat.push(m); if (S.side !== "chat" && m.pid !== S.pid) S.unread++; sideIf("chat"); renderControls(); break;
    case "notice": toast(m.text); break;
    case "react": floatEmoji(m.emoji, m.pid); break;
    case "wb": S.wb.ops.push(m.op); if (m.op.k === "clear") S.wb.ops = []; wbDrawOp(m.op); break;
    case "wb-open":
      S.flags.wb_open = m.open;
      if (m.open !== S.wb.open) { S.wb.open = m.open; renderStage(); renderControls(); if (m.open) toast("📋 O'qituvchi doskani ochdi"); }
      break;
    case "lobby": renderLobbyScreen(); break;
    case "knock": S.lobby.push({ pid: m.pid, name: m.name }); renderLobbyBar(); toast(`🚪 ${m.name} kirmoqchi`); break;
    case "lobby-left": S.lobby = S.lobby.filter((x) => x.pid !== m.pid); renderLobbyBar(); break;
    case "mute": if (S.local.mic) { toggleMic(false, true); toast(`${m.by} mikrofoningizni o'chirdi`); } break;
    case "lesson": S.live = m.live; renderTop(); if (!isHost()) toast("▶ Dars boshlandi!"); break;
    case "quiz":
      S.quiz.q = m.q; S.quiz.mine = null; S.quiz.result = null; S.quiz.progress = { answered: 0, total: studentCount() };
      if (isHost()) { S.side = "quiz"; renderSide(); renderControls(); } else sound.combo();
      renderQuiz();
      break;
    case "quiz-ok": S.quiz.mine = m.i; renderQuiz(); break;
    case "quiz-progress": S.quiz.progress = { answered: m.answered, total: m.total }; sideIf("quiz"); break;
    case "quiz-result": onQuizResult(m); break;
    case "quiz-close": S.quiz.q = null; S.quiz.result = null; renderQuiz(); sideIf("quiz"); break;
    case "ended": if (!S.leaving) finish("Dars yakunlandi. Rahmat! 🎉", true); break;
    case "kicked": finish("O'qituvchi sizni darsdan chiqardi"); break;
    case "denied": finish("Darsga kirishga ruxsat berilmadi"); break;
    default: break;
  }
}

function setFlags(m, announce) {
  const old = { ...S.flags };
  for (const k of Object.keys(S.flags)) if (k in m) S.flags[k] = !!m[k];
  if (announce && !isHost()) {
    if (S.flags.mic_lock && !old.mic_lock) toast("🔒 O'qituvchi mikrofonlarni yopdi — gapirish uchun ✋ qo'l ko'taring", 4500);
    if (!S.flags.mic_lock && old.mic_lock) toast("🎤 Mikrofonlar ochildi");
    if (S.flags.chat_lock !== old.chat_lock) toast(S.flags.chat_lock ? "💬 Chat vaqtincha yopildi" : "💬 Chat ochildi");
    if (S.flags.wb_all && !old.wb_all) toast("✏️ Endi doskada siz ham chiza olasiz");
  }
  if (micLocked() && S.local.mic) toggleMic(false, true);
  renderTop(); renderControls(); sideIf("people", "chat"); if (S.wb.open && old.wb_all !== S.flags.wb_all) renderStage();
}

function sideIf(...names) { if (names.includes(S.side)) renderSide(); }
const shortName = (full) => { const p = String(full || "").split(/\s+/).filter(Boolean); return p.length >= 2 ? `${p[0]} ${p[1][0]}.` : p[0] || ""; };

function sendState() {
  send({ t: "state", state: { mic: S.local.mic && !!S.local.audio, cam: S.local.cam && !!S.local.video, screen: !!S.local.screen, hand: S.hand } });
}

// ================================================================ WebRTC: har bir ishtirokchi bilan alohida ulanish
function addPeer(info, caller) {
  if (S.peers.has(info.pid)) return;
  const p = { ...info, caller, iceQ: [], stream: new MediaStream(), level: 0, quality: 3 };
  p.audioEl = new Audio(); p.audioEl.autoplay = true; // ovoz plitkadan alohida: ekran qayta chizilganda uzilmaydi
  if (S.sel.spk && p.audioEl.setSinkId) p.audioEl.setSinkId(S.sel.spk).catch(() => {});
  S.peers.set(info.pid, p);
  if (caller) { makePc(p); negotiate(p); }
}

function makePc(p) {
  const pc = new RTCPeerConnection({ iceServers: S.info.ice, bundlePolicy: "max-bundle" });
  p.pc = pc;
  if (p.caller) {
    p.tA = pc.addTransceiver("audio", { direction: "sendrecv" });
    if (avLink(p)) p.tV = pc.addTransceiver("video", { direction: "sendrecv" });
    attachLocal(p);
  }
  pc.onicecandidate = (e) => { if (e.candidate) send({ t: "signal", to: p.pid, data: { candidate: e.candidate } }); };
  pc.ontrack = (e) => {
    if (!p.stream.getTracks().includes(e.track)) p.stream.addTrack(e.track);
    e.track.onunmute = () => updateTile(p);
    if (e.track.kind === "audio") {
      p.audioEl.srcObject = new MediaStream(p.stream.getAudioTracks());
      p.audioEl.play().catch(() => {});
      watchLevel(p, e.track);
    }
    updateTile(p, true);
  };
  pc.onconnectionstatechange = () => {
    if (pc.connectionState === "failed") {
      if (p.caller) restartIce(p); else send({ t: "signal", to: p.pid, data: { restart: true } });
    }
    if (pc.connectionState === "connected") { $(".banner-net")?.remove(); tunePeer(p); }
    updateTile(p);
  };
  return pc;
}

function senderTrack(kind) {
  if (kind === "audio") return S.local.audio;
  return S.local.screen || S.local.video;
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

// ---------------------------------------------------------------- sifat: o'qituvchi internetini o'quvchilarga teng bo'lish
const studentCount = () => [...S.peers.values()].filter((p) => p.role !== "teacher").length;

async function tuneSender(sender, enc, extra = {}) {
  if (!sender?.track) return;
  try {
    const prm = sender.getParameters();
    if (!prm.encodings?.length) return; // hali kelishilmagan — ulangach qayta chaqiriladi
    Object.assign(prm.encodings[0], enc);
    Object.assign(prm, extra);
    await sender.setParameters(prm);
  } catch (err) { console.warn("sifat", err); }
}

function videoEnc() {
  if (!isHost()) return { maxBitrate: 350_000, maxFramerate: 20, scaleResolutionDownBy: 1 }; // o'quvchi → o'qituvchi
  const n = Math.max(1, studentCount());
  // o'qituvchining yuklash tezligi (~4 Mbit/s) o'quvchilarga bo'linadi; ko'p bo'lsa — 640×360
  const bitrate = Math.max(250_000, Math.min(1_500_000, Math.round(4_000_000 / n)));
  if (S.local.screen) return { maxBitrate: Math.max(400_000, bitrate), maxFramerate: 12, scaleResolutionDownBy: 1 };
  return { maxBitrate: bitrate, maxFramerate: n > 8 ? 20 : 30, scaleResolutionDownBy: n > 4 ? 2 : 1 };
}

function tunePeer(p) {
  if (!p.pc) return;
  p.tuneQ = (p.tuneQ || Promise.resolve()).then(async () => {
    if (!p.pc || p.pc.signalingState === "closed") return;
    // ovoz — doim birinchi: internet torayganda video pasayadi, ovoz uzilmaydi
    await tuneSender(p.tA?.sender, { maxBitrate: isHost() ? 48_000 : 32_000, priority: "high", networkPriority: "high" });
    await tuneSender(p.tV?.sender, { ...videoEnc(), priority: "low", networkPriority: "low" },
      { degradationPreference: S.local.screen ? "maintain-resolution" : "balanced" });
  });
}
const tuneAll = () => { for (const p of S.peers.values()) tunePeer(p); };

// Ovoz: RED (paket yo'qolsa ham ovoz uzilmaydi), so'ng Opus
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

// Opus: FEC (yo'qolgan bo'lakni tiklash), aniq nutq
const OPUS = { minptime: "10", useinbandfec: "1", stereo: "0", "sprop-stereo": "0" };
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
    sdp = re.test(sdp) ? sdp.replace(re, (_, cur) => `a=fmtp:${pt} ${merge(cur)}`) : sdp.replace(m[0], `${m[0]}\r\na=fmtp:${pt} ${merge("")}`);
    return { type: desc.type, sdp };
  } catch (_) { return desc; }
}

async function negotiate(p, iceRestart = false) {
  try {
    const offer = await p.pc.createOffer({ iceRestart });
    await p.pc.setLocalDescription(tuneSdp(offer));
    send({ t: "signal", to: p.pid, data: { sdp: p.pc.localDescription } });
  } catch (e) { console.error("offer", e); }
}

function restartIce(p) {
  if (p.restarting) return;
  p.restarting = true;
  showNetBanner("Aloqa uzildi — qayta ulanmoqda…");
  try { p.pc.restartIce?.(); } catch (_) { /* */ }
  negotiate(p, true).finally(() => setTimeout(() => { p.restarting = false; }, 4000));
}

async function onSignal(from, data) {
  const p = S.peers.get(from);
  if (!p) return;
  if (data.restart) { if (p.caller) restartIce(p); return; }
  if (!p.pc) makePc(p);
  const pc = p.pc;
  try {
    if (data.sdp) {
      await pc.setRemoteDescription(data.sdp);
      for (const c of p.iceQ.splice(0)) await pc.addIceCandidate(c).catch(() => {});
      if (data.sdp.type === "offer") {
        attachLocal(p); // javob beruvchi: taklifdagi transceiverlarga o'z kamera/mikrofonini ulaydi
        await pc.setLocalDescription(tuneSdp(await pc.createAnswer()));
        send({ t: "signal", to: from, data: { sdp: pc.localDescription } });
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
  try { p.audioEl.srcObject = null; } catch (_) { /* */ }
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
    const on = p.level > 6 && p.state?.mic !== false;
    p.tile?.classList.toggle("speaking", on);
    document.querySelector(`.mate[data-pid="${p.pid}"]`)?.classList.toggle("speaking", on);
    if (on && p.level > bestL) { best = p.pid; bestL = p.level; }
  }
  if (best && best !== S.active) { S.active = best; if (isHost() && S.layout === "speaker" && !S.pinned) renderStage(); }
}, 350);

setInterval(async () => {
  for (const p of S.peers.values()) {
    if (!p.pc || p.pc.connectionState !== "connected" || !p.tile) continue;
    try {
      const stats = await p.pc.getStats();
      let rtt = 0, lost = 0, recv = 0, h = 0;
      stats.forEach((r) => {
        if (r.type === "candidate-pair" && r.nominated && r.currentRoundTripTime) rtt = r.currentRoundTripTime;
        if (r.type === "inbound-rtp" && r.kind === "video") { lost = r.packetsLost || 0; recv = r.packetsReceived || 0; h = r.frameHeight || 0; }
      });
      const lossRate = recv ? (lost - (p.lastLost || 0)) / Math.max(1, recv - (p.lastRecv || 0)) : 0;
      p.lastLost = lost; p.lastRecv = recv;
      p.quality = rtt > 0.6 || lossRate > 0.08 ? 1 : rtt > 0.3 || lossRate > 0.03 ? 2 : 3;
      const q = p.tile.querySelector(".q");
      if (q) { q.className = "q l" + p.quality; q.title = h ? `${h}p · ${Math.round(rtt * 1000)} ms` : ""; }
    } catch (_) { /* */ }
  }
}, 3000);

// ================================================================ ekran
function renderCall() {
  ROOT.innerHTML = `<div class="call ${isHost() ? "host" : "pupil"}">
    <div class="topbar"><div class="logo">🦉</div><div class="title"><b>${esc(S.info.live.title)}</b><div class="tiny" id="top-sub"></div></div>
      <span id="top-chips"></span>
      ${isHost() ? `<button class="icon-btn" data-act="layout" aria-label="Ko'rinish" title="Ko'rinish">${IC.grid}</button>` : ""}</div>
    <div id="lobby-bar"></div>
    <div class="main"><div class="stage-wrap"><div class="stage" id="stage"></div><div id="strip"></div></div><div id="side-wrap"></div></div>
    <div class="controls" id="controls"></div><div id="quiz-layer"></div></div>`;
  renderAll();
}

function renderAll() { renderTop(); renderStage(); renderStrip(); renderControls(); renderSide(); renderLobbyBar(); renderQuiz(); }

function renderTop() {
  const chips = $("#top-chips");
  if (!chips) return;
  const live = !!S.live.started_at;
  chips.innerHTML = `${S.flags.rec ? `<span class="chip rec"><i></i>REC</span> ` : ""}${S.flags.mic_lock ? `<span class="chip">${IC.lock} Mikrofonlar yopiq</span> ` : ""}${live ? `<span class="chip live"><i></i><span id="timer">00:00</span></span>`
    : `<span class="chip">Dars hali boshlanmagan</span>`}${isHost() && !live ? ` <button class="btn sm primary" data-act="start">${IC.play} Boshlash</button>` : ""}`;
  const sub = $("#top-sub");
  if (sub) {
    const n = studentCount();
    sub.textContent = isHost() ? `${n} o'quvchi xonada` : `${S.info.live.teacher || "O'qituvchi"} · ${n + 1} ishtirokchi`;
  }
}
setInterval(() => {
  const el = $("#timer");
  if (!el || !S.live.started_at) return;
  const s = Math.max(0, Math.floor((Date.now() - new Date(S.live.started_at).getTime()) / 1000));
  el.textContent = (s >= 3600 ? Math.floor(s / 3600) + ":" : "") + pad(Math.floor((s % 3600) / 60)) + ":" + pad(s % 60);
}, 1000);

function makeTile(p, me = false) {
  const el = document.createElement("div");
  el.className = "tile" + (me ? " me" : "");
  el.dataset.pid = p.pid;
  el.innerHTML = `<video autoplay playsinline muted></video><div class="avatar"><span>${esc(initials(p.name))}</span></div>
    <div class="hand">✋</div>${me ? "" : `<div class="q l3"><i></i><i></i><i></i></div>${isHost() ? `<button class="icon-btn pin" data-act="pin" data-pid="${p.pid}" aria-label="Kattalashtirish">${IC.pin}</button>` : ""}`}
    <div class="label"><span class="mi"></span><b>${esc(me ? `${p.name} (siz)` : p.name)}</b></div>`;
  return el;
}

function micIcon(st) { return st.mic === false ? `<span class="mic-off">${IC.micOff}</span>` : ""; }

function updateTile(p, rebind = false) {
  const el = p.tile;
  if (!el) return;
  const v = el.querySelector("video");
  if (rebind || v.srcObject !== p.stream) { v.srcObject = p.stream; v.play().catch(() => {}); }
  const st = p.state || {};
  const hasVideo = p.stream.getVideoTracks().some((x) => x.readyState === "live" && !x.muted);
  el.classList.toggle("camoff", st.cam === false || !hasVideo);
  el.classList.toggle("hand-up", !!st.hand);
  el.classList.toggle("contain", !!st.screen);
  el.querySelector(".mi").innerHTML = micIcon(st);
}

function myTile() {
  const el = makeTile({ pid: "me", name: S.me.name }, true);
  const v = el.querySelector("video");
  v.srcObject = new MediaStream([senderTrack("video")].filter(Boolean));
  v.play().catch(() => {});
  if (S.local.mirror && !S.local.screen && S.local.facing === "user") v.classList.add("mirror");
  el.classList.toggle("camoff", !S.local.cam && !S.local.screen || !senderTrack("video"));
  el.classList.toggle("contain", !!S.local.screen);
  el.classList.toggle("hand-up", S.hand);
  el.querySelector(".mi").innerHTML = micIcon({ mic: S.local.mic && !!S.local.audio });
  return el;
}

function cols(n) { return n <= 1 ? 1 : n <= 4 ? 2 : n <= 9 ? 3 : n <= 16 ? 4 : 5; }

function renderStage() {
  const stage = $("#stage");
  if (!stage) return;
  stage.innerHTML = "";
  const mine = S.local.hideSelf ? null : myTile();
  if (isHost()) {
    // o'qituvchi: o'quvchilar to'ri (yoki tanlangan / gapirayotgan o'quvchi katta)
    const kids = [...S.peers.values()];
    for (const p of kids) { p.tile = makeTile(p); updateTile(p, true); p.tile.classList.toggle("pinned", S.pinned === p.pid); }
    if (!kids.length) {
      const grid = document.createElement("div"); grid.className = "grid"; grid.style.setProperty("--cols", 1);
      if (mine) grid.appendChild(mine);
      stage.appendChild(grid);
      stage.insertAdjacentHTML("beforeend", `<div class="waiting"><div class="spinner"></div><b>O'quvchilar kutilmoqda…</b><span class="tiny">Ular dars boshlanishiga 15 daqiqa qolganda kira oladi</span></div>`);
    } else if (S.pinned && S.peers.get(S.pinned) || S.layout === "speaker") {
      const main = (S.pinned && S.peers.get(S.pinned)) || (S.active && S.peers.get(S.active)) || kids[0];
      const grid = document.createElement("div"); grid.className = "grid"; grid.style.setProperty("--cols", 1); grid.style.position = "relative";
      grid.appendChild(main.tile);
      if (mine) { mine.classList.add("self-pip"); grid.appendChild(mine); }
      stage.appendChild(grid);
      const others = kids.filter((p) => p !== main);
      if (others.length) { const fs = document.createElement("div"); fs.className = "filmstrip"; others.forEach((p) => fs.appendChild(p.tile)); stage.appendChild(fs); }
    } else {
      const grid = document.createElement("div"); grid.className = "grid";
      const n = kids.length + (mine ? 1 : 0);
      grid.style.setProperty("--cols", cols(n));
      if (mine) grid.appendChild(mine);
      kids.forEach((p) => grid.appendChild(p.tile));
      stage.appendChild(grid);
    }
  } else {
    // o'quvchi: o'qituvchi katta, o'zi — burchakda
    const teacher = [...S.peers.values()].find((p) => p.role === "teacher");
    for (const p of S.peers.values()) p.tile = null;
    const grid = document.createElement("div"); grid.className = "grid"; grid.style.setProperty("--cols", 1); grid.style.position = "relative";
    if (teacher) { teacher.tile = makeTile(teacher); teacher.tile.classList.add("teacher"); updateTile(teacher, true); grid.appendChild(teacher.tile); }
    if (teacher && S.wb.open) teacher.tile.classList.add("self-pip", "over-board"); // doska ochiq — o'qituvchi burchakda ko'rinib turadi
    else if (mine) { if (teacher) mine.classList.add("self-pip"); grid.appendChild(mine); }
    stage.appendChild(grid);
    if (!teacher) stage.insertAdjacentHTML("beforeend", `<div class="waiting"><div class="spinner"></div><b>O'qituvchi hali kirmadi — biroz kuting</b><span class="tiny">Kamera va mikrofon tayyor 👍</span></div>`);
  }
  if (S.wb.open) stage.appendChild(boardEl());
}

// o'quvchi ekranida sinfdoshlar: video emas, avatar (internet tejaladi), gapirayotgani yonadi
function renderStrip() {
  const box = $("#strip");
  if (!box) return;
  if (isHost()) { box.innerHTML = ""; return; }
  const mates = [...S.peers.values()].filter((p) => p.role !== "teacher");
  box.innerHTML = mates.length ? `<div class="mates"><span class="tiny">Sinfdoshlar · ${mates.length}</span>${mates.map((p) => `<div class="mate${p.state?.hand ? " hand-up" : ""}" data-pid="${p.pid}" title="${esc(p.name)}">
    <span class="bubble">${esc(initials(p.name))}</span>${p.state?.hand ? `<i class="h">✋</i>` : ""}${p.state?.mic === false ? "" : `<i class="m">🎤</i>`}<b>${esc(p.name)}</b></div>`).join("")}</div>` : "";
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
  if (pid !== S.pid && isHost()) { const p = S.peers.get(pid); if (p && S.peers.size > 1) toast(`${p.name} ${emoji}`, 1500); }
}

// ================================================================ boshqaruv tugmalari
function ctl(act, icon, label, cls = "", badge = 0) {
  return `<button class="ctl ${cls}" data-act="${act}" aria-label="${esc(label)}" title="${esc(label)}">${icon}<span>${esc(label)}</span>${badge ? `<i class="badge">${badge}</i>` : ""}</button>`;
}
function renderControls() {
  const box = $("#controls");
  if (!box) return;
  const locked = micLocked();
  const main = [
    ctl("mic", locked ? IC.lock : S.local.mic ? IC.mic : IC.micOff, locked ? "Yopiq" : "Mikrofon", locked ? "off locked" : S.local.mic ? "" : "off"),
    ctl("cam", S.local.cam ? IC.cam : IC.camOff, "Kamera", S.local.cam ? "" : "off"),
    isHost() ? null : ctl("hand", IC.hand, S.hand ? "Tushirish" : "Qo'l", S.hand ? "on" : ""),
    ctl("chat", IC.chat, "Chat", S.side === "chat" ? "on" : "", S.unread),
  ].filter(Boolean);
  const extra = extraControls();
  const leaveBtn = ctl("leave", IC.phone, isHost() ? "Yakunlash" : "Chiqish", "end");
  box.innerHTML = matchMedia("(max-width:640px)").matches
    ? [...main, ctl("more", IC.more, "Yana", "", isHost() ? S.lobby.length : 0), leaveBtn].join("")
    : [...main.slice(0, 2), ...extra, ...main.slice(2), leaveBtn].join("");
  const pop = $(".pop.menu");
  if (pop) pop.innerHTML = extra.join("");
}

function extraControls() {
  const canShare = isHost() && !!navigator.mediaDevices?.getDisplayMedia;
  return [
    S.devices.videoinput.length > 1 ? ctl("flip", IC.flip, "Almashtirish") : "",
    canShare ? ctl("share", IC.screen, "Ekran", S.local.screen ? "on" : "") : "",
    ctl("people", IC.people, "Ishtirokchilar", S.side === "people" ? "on" : "", isHost() ? S.lobby.length : 0),
    ctl("react", IC.smile, "Reaksiya"),
    isHost() || S.flags.wb_open ? ctl("board", IC.board, "Doska", S.wb.open ? "on" : "") : "",
    isHost() ? ctl("quiz", IC.quiz, "Tezkor savol", S.side === "quiz" ? "on" : "") : "",
    isHost() ? ctl("rec", IC.rec, S.rec.mine ? "To'xtatish" : "Yozish", S.rec.mine ? "off" : "") : "",
    ctl("settings", IC.gear, "Sozlamalar", S.side === "settings" ? "on" : ""),
  ].filter(Boolean);
}

async function toggleMic(on = !S.local.mic, silent = false) {
  if (on && micLocked()) {
    if (!silent) toast("🔒 Mikrofonlar yopiq. Gapirmoqchi bo'lsangiz ✋ qo'l ko'taring — o'qituvchi so'z beradi", 4500);
    return;
  }
  S.local.mic = on;
  if (on && !S.local.audio) {
    try { const s = await getMedia({ video: false, audio: true }); S.local.audio = s.getAudioTracks()[0]; replaceAll("audio"); recAudioAdd(S.local.audio, true); }
    catch (_) { S.local.mic = false; toast("Mikrofonga ruxsat berilmadi"); }
  }
  if (S.local.audio) S.local.audio.enabled = S.local.mic;
  sendState(); renderControls(); refreshMine();
}

async function toggleCam(on = !S.local.cam) {
  S.local.cam = on;
  if (on && !S.local.video) {
    try { const s = await getMedia({ video: true, audio: false }); S.local.video = s.getVideoTracks()[0]; replaceAll("video"); }
    catch (_) { S.local.cam = false; toast("Kameraga ruxsat berilmadi"); }
  } else if (!on && S.local.video && !S.local.screen) {
    S.local.video.stop(); S.local.video = null; replaceAll("video"); // kamera chirog'i o'chsin
  }
  sendState(); renderControls(); refreshMine();
}

function refreshMine() {
  const old = document.querySelector(".tile.me");
  if (!old) return renderStage();
  const fresh = myTile();
  fresh.className = old.className;
  fresh.classList.toggle("camoff", !S.local.cam && !S.local.screen || !senderTrack("video"));
  fresh.classList.toggle("contain", !!S.local.screen);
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
    replaceAll("video"); refreshMine();
  } catch (_) { toast("Kamera ochilmadi"); }
}

async function switchAudioDevice() {
  try {
    const s = await getMedia({ video: false, audio: true });
    S.local.audio?.stop();
    S.local.audio = s.getAudioTracks()[0];
    S.local.audio.enabled = S.local.mic;
    replaceAll("audio"); recAudioAdd(S.local.audio, true);
  } catch (_) { toast("Mikrofon ochilmadi"); }
}

async function toggleShare() {
  if (S.local.screen) return stopShare();
  try {
    const s = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 12 }, audio: false });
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

// ================================================================ yon panel: chat, ishtirokchilar, tezkor savol, sozlamalar
const SIDE_TITLES = { chat: "Chat", people: "Ishtirokchilar", quiz: "⚡ Tezkor savol", settings: "Sozlamalar" };
function toggleSide(name) {
  S.side = S.side === name ? null : name;
  if (S.side === "chat") S.unread = 0;
  if (S.side === "quiz" && !S.quiz.bank) loadBank();
  renderSide(); renderControls();
}

function renderSide() {
  const wrap = $("#side-wrap");
  if (!wrap) return;
  if (!S.side) { wrap.innerHTML = ""; return; }
  // yozayotgan matn qayta chizishda yo'qolmasin
  const keep = {};
  wrap.querySelectorAll("[data-keep]").forEach((el) => { keep[el.dataset.keep] = el.type === "checkbox" || el.type === "radio" ? el.checked : el.value; });
  const focused = document.activeElement?.dataset?.keep;
  const caret = focused ? [document.activeElement.selectionStart, document.activeElement.selectionEnd] : null;
  const narrow = matchMedia("(max-width:900px)").matches;
  let body = "", foot = "";
  if (S.side === "chat") {
    body = S.chat.map((m) => `<div class="msg ${m.pid === S.pid ? "mine" : ""} ${m.role === "teacher" ? "teach" : ""}"><div class="who">${m.role === "teacher" ? "👩‍🏫 " : ""}${esc(m.name)} · ${new Date(m.at).toLocaleTimeString("uz", { hour: "2-digit", minute: "2-digit" })}</div>
      ${m.text ? `<div>${linkify(m.text)}</div>` : ""}${m.file ? `<a href="${esc(m.file.url)}" target="_blank" rel="noopener">📎 ${esc(m.file.name)}</a>` : ""}</div>`).join("")
      || `<div class="tiny" style="text-align:center;margin-top:20px">Hali xabar yo'q. Savolingizni yozing!</div>`;
    const blocked = S.flags.chat_lock && !isHost();
    foot = blocked ? `<div class="chat-locked">🔒 O'qituvchi chatni vaqtincha yopdi</div>`
      : `<form id="chat-form">${isHost() ? `<label class="icon-btn" title="Fayl yuborish" style="margin:0">${IC.clip}<input type="file" id="chat-file" hidden></label>` : ""}
      <input id="chat-input" data-keep="chat" placeholder="Xabar yozing…" autocomplete="off" maxlength="${isHost() ? 2000 : 500}"><button class="btn primary sm" type="submit">Yuborish</button></form>`;
  } else if (S.side === "people") {
    const row = (name, role, st, pid, me, canSpeak) => `<div class="person"><div class="av">${esc(initials(name))}</div><div class="grow"><b>${esc(name)}${me ? " (siz)" : ""}</b>
      <div class="tiny">${role === "teacher" ? "O'qituvchi" : "O'quvchi"}${canSpeak ? " · 🎤 so'z berilgan" : ""}</div></div>${st.hand ? "✋" : ""}<span class="mi-ind ${st.mic === false ? "off" : ""}">${st.mic === false ? IC.micOff : IC.mic}</span>
      ${isHost() && !me && role !== "teacher" ? `<button class="btn sm ${canSpeak ? "ghost" : "green"}" data-act="speak" data-pid="${pid}" data-on="${canSpeak ? 0 : 1}" title="${canSpeak ? "So'zni olish" : "So'z berish"}">${canSpeak ? "🔇" : "🎤"}</button><button class="btn sm ghost" data-act="mute-one" data-pid="${pid}" title="Mikrofonini o'chirish">${IC.micOff}</button><button class="btn sm ghost" data-act="kick" data-pid="${pid}" title="Darsdan chiqarish">${IC.x}</button>` : ""}</div>`;
    const peers = [...S.peers.values()].sort((a, b) => (b.state?.hand ? 1 : 0) - (a.state?.hand ? 1 : 0) || (a.role === "teacher" ? -1 : 1));
    body = (isHost() && S.lobby.length ? `<div class="tiny">Kutish zali</div>${S.lobby.map((x) => `<div class="person"><div class="av">${esc(initials(x.name))}</div><div class="grow"><b>${esc(x.name)}</b></div>
      <button class="btn sm primary" data-act="admit" data-pid="${x.pid}">✓</button><button class="btn sm ghost" data-act="deny" data-pid="${x.pid}">✕</button></div>`).join("")}` : "")
      + row(S.me.name, S.role, { mic: S.local.mic, hand: S.hand }, "me", true, S.canSpeak)
      + peers.map((p) => row(p.name, p.role, p.state || {}, p.pid, false, p.can_speak)).join("")
      + (isHost() ? `<div class="host-tools"><button class="btn ghost block" data-act="mute-all">${IC.micOff} Hammani ovozsiz qilish</button>
        <label class="sw"><input type="checkbox" data-flag="mic-lock" ${S.flags.mic_lock ? "checked" : ""}> 🔒 Mikrofonlarni yopish (faqat so'z berilganda)</label>
        <label class="sw"><input type="checkbox" data-flag="chat-lock" ${S.flags.chat_lock ? "checked" : ""}> 💬 O'quvchilar chatini yopish</label>
        <label class="sw"><input type="checkbox" data-flag="wb-all" ${S.flags.wb_all ? "checked" : ""}> ✏️ O'quvchilar doskada chiza oladi</label>
        <label class="sw"><input type="checkbox" data-flag="lobby" ${S.flags.lobby_on ? "checked" : ""}> 🚪 Kutish zali (kirishni men tasdiqlayman)</label></div>` : "");
  } else if (S.side === "quiz") {
    body = quizPanel();
  } else if (S.side === "settings") {
    body = `<div class="dev" id="side-dev"></div>
      <label class="sw"><input type="checkbox" id="opt-mirror" ${S.local.mirror ? "checked" : ""}> O'zimni oynadek ko'rsatish</label>
      <label class="sw"><input type="checkbox" id="opt-hide" ${S.local.hideSelf ? "checked" : ""}> O'zimni yashirish</label>
      <button class="btn ghost block" data-act="fullscreen">To'liq ekran</button>`;
  }
  wrap.innerHTML = `${narrow ? `<div class="backdrop" data-act="close-side"></div>` : ""}<aside class="side" aria-label="${esc(SIDE_TITLES[S.side])}">
    <header><h2>${esc(SIDE_TITLES[S.side])}</h2><button class="icon-btn" data-act="close-side" aria-label="Yopish">${IC.x}</button></header>
    <div class="body" id="side-body">${body}</div>${foot}</aside>`;
  wrap.querySelectorAll("[data-keep]").forEach((el) => {
    const k = el.dataset.keep;
    if (k in keep) { if (el.type === "checkbox" || el.type === "radio") el.checked = keep[k]; else el.value = keep[k]; }
    if (k === focused) { el.focus(); try { el.setSelectionRange(...caret); } catch (_) { /* */ } }
  });
  if (S.side === "settings") renderDeviceSelects($("#side-dev"));
  const b = $("#side-body"); if (S.side === "chat" && b) b.scrollTop = b.scrollHeight;
}

const linkify = (s) => esc(s).replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');

function renderLobbyBar() {
  const box = $("#lobby-bar");
  if (!box) return;
  box.innerHTML = isHost() && S.lobby.length ? `<div class="lobby-bar"><span>🚪</span><div class="grow"><b>${esc(S.lobby.map((x) => x.name).join(", "))}</b> — kutish zalida</div>
    <button class="btn sm primary" data-act="admit" data-pid="all">✓ Hammasini qabul qilish</button></div>` : "";
  renderControls();
}

function renderLobbyScreen() {
  ROOT.innerHTML = `<div class="center lobby-screen"><div class="preview" style="width:min(520px,92vw)"><video id="pv-video" autoplay playsinline muted style="transform:scaleX(-1)"></video></div>
    <h1>🚪 Kutish zali</h1><p class="muted">O'qituvchi sizni tez orada darsga qo'shadi</p><div class="spinner"></div>
    <button class="btn ghost" data-act="leave">Chiqish</button></div>`;
  const v = $("#pv-video"); if (v && S.local.stream) { v.srcObject = S.local.stream; v.play().catch(() => {}); }
}

// ================================================================ tezkor savol (o'yin): o'qituvchi so'raydi, sinf javob beradi
async function loadBank() {
  try {
    const r = await fetch("/room/bank?t=" + encodeURIComponent(TOKEN));
    const d = await r.json();
    S.quiz.bank = r.ok ? d.items : [];
  } catch (_) { S.quiz.bank = []; }
  if (S.side === "quiz") renderSide();
}

function quizForm() {
  return S.quiz.form || (S.quiz.form = { text: "", options: ["", "", "", ""], correct: 0, seconds: 30, image: null });
}

function quizPanel() {
  const q = S.quiz.q, res = S.quiz.result;
  if (q && !res) {
    const pr = S.quiz.progress || { answered: q.answered || 0, total: studentCount() };
    return `<div class="qp-live"><div class="tiny">Savol ketmoqda…</div><b>${esc(q.text)}</b>
      ${q.options.map((o, i) => `<div class="qp-opt ${i === q.correct ? "ok" : ""}"><i>${LETTERS[i]}</i>${esc(o)}${i === q.correct ? " ✓" : ""}</div>`).join("")}
      <div class="qp-prog"><b>${pr.answered}</b> / ${pr.total} javob berdi</div>
      <button class="btn primary block" data-act="quiz-reveal">Natijani ochish</button>
      <button class="btn ghost block" data-act="quiz-close">Bekor qilish</button></div>`;
  }
  if (res && q) {
    const total = Math.max(1, res.answered);
    return `<div class="qp-live"><b>${esc(q.text)}</b>
      ${q.options.map((o, i) => `<div class="qp-bar ${i === res.correct ? "ok" : ""}"><span><i>${LETTERS[i]}</i>${esc(o)}</span><em>${res.counts[i]}</em><u style="width:${Math.round(100 * res.counts[i] / total)}%"></u></div>`).join("")}
      <div class="qp-prog">${res.answered} / ${res.total} javob berdi · to'g'ri: <b>${res.counts[res.correct]}</b></div>
      ${res.fast.length ? `<div class="tiny">⚡ Eng tezkorlar: ${res.fast.map((f) => `${esc(f.name)} (${(f.ms / 1000).toFixed(1)} s)`).join(", ")}</div>` : ""}
      <button class="btn primary block" data-act="quiz-next">Keyingi savol</button>
      <button class="btn ghost block" data-act="quiz-close">Natijani yopish</button>
      ${topList(res.top)}</div>`;
  }
  const f = quizForm();
  const bank = S.quiz.bank;
  const flt = S.quiz.filter.toLowerCase();
  const items = (bank || []).filter((x) => !flt || (x.text + " " + x.lesson).toLowerCase().includes(flt)).slice(0, 60);
  return `<div class="qp-form">
    <label for="qf-text">Savol</label><textarea id="qf-text" data-keep="qf-text" rows="3" placeholder="Masalan: 7 × 8 = ?">${esc(f.text)}</textarea>
    ${f.image ? `<div class="qf-img"><img src="${esc(f.image)}" alt=""><button class="btn sm ghost" data-act="qf-noimg">Rasmni olib tashlash</button></div>` : ""}
    ${f.options.map((o, i) => `<div class="qf-opt"><label class="qf-c" title="To'g'ri javob"><input type="radio" name="qf-correct" value="${i}" ${f.correct === i ? "checked" : ""}><i>${LETTERS[i]}</i></label>
      <input data-qopt="${i}" data-keep="qopt${i}" value="${esc(o)}" placeholder="Javob ${LETTERS[i]}">${f.options.length > 2 ? `<button class="icon-btn" data-act="qf-del" data-i="${i}" aria-label="O'chirish">${IC.x}</button>` : ""}</div>`).join("")}
    <div class="row">${f.options.length < 6 ? `<button class="btn sm ghost" data-act="qf-add">+ Javob</button>` : ""}<span class="grow"></span>
      <select id="qf-sec">${[15, 20, 30, 45, 60, 90].map((s) => `<option value="${s}" ${f.seconds === s ? "selected" : ""}>${s} soniya</option>`).join("")}</select></div>
    <div class="tiny">Doirachani bosib to'g'ri javobni belgilang. Javob bergan o'quvchilarga +10 XP, eng tez 3 kishiga +5 XP.</div>
    <button class="btn primary block big" data-act="quiz-go">⚡ Savolni yuborish</button>
    <h3 class="qb-h">📚 Savollar bankidan</h3>
    <input id="qb-filter" data-keep="qb-filter" placeholder="Qidirish…" value="${esc(S.quiz.filter)}">
    <div class="qb-list">${bank === null ? `<div class="tiny">Yuklanmoqda…</div>` : items.length ? items.map((x) => `<div class="qb-item">
      ${x.image ? `<img src="${esc(x.image)}" alt="">` : ""}<div class="grow"><b>${esc(x.text.length > 140 ? x.text.slice(0, 140) + "…" : x.text)}</b><div class="tiny">${esc(x.lesson)}${x.level ? " · " + esc(x.level) : ""}</div></div>
      <button class="btn sm ghost" data-act="qb-use" data-id="${x.id}" title="Formaga olish">✏️</button><button class="btn sm primary" data-act="qb-go" data-id="${x.id}" title="Darhol yuborish">${IC.play}</button></div>`).join("")
      : `<div class="tiny">Bu sinf uchun tayyor savol topilmadi</div>`}</div></div>`;
}

function topList(top) {
  if (!top?.length) return "";
  return `<div class="qtop"><div class="tiny">🏆 Dars reytingi</div>${top.map((r, i) => `<div class="qtop-row"><i>${["🥇", "🥈", "🥉"][i] || i + 1}</i><b>${esc(r.name)}</b><span>${r.points} XP</span></div>`).join("")}</div>`;
}

function readQuizForm() {
  const f = quizForm();
  const t = $("#qf-text"); if (t) f.text = t.value;
  document.querySelectorAll("[data-qopt]").forEach((el) => { f.options[+el.dataset.qopt] = el.value; });
  const c = document.querySelector('input[name="qf-correct"]:checked'); if (c) f.correct = +c.value;
  const sec = $("#qf-sec"); if (sec) f.seconds = +sec.value;
  return f;
}

function sendQuiz(q) {
  const options = q.options.map((o) => o.trim());
  const filled = options.map((o, i) => [o, i]).filter(([o]) => o);
  if (!q.text.trim()) return toast("Savol matnini yozing");
  if (filled.length < 2) return toast("Kamida 2 ta javob yozing");
  if (!options[q.correct]) return toast("To'g'ri javobni belgilang");
  const correct = filled.findIndex(([, i]) => i === q.correct);
  if (!studentCount()) toast("Xonada hali o'quvchi yo'q — savol ular kirganda ham ko'rinadi");
  send({ t: "quiz", q: { text: q.text.trim(), options: filled.map(([o]) => o), correct, seconds: q.seconds || 30, image: q.image || null } });
}

function renderQuiz() {
  const layer = $("#quiz-layer");
  if (!layer) return;
  const q = S.quiz.q, res = S.quiz.result;
  if (isHost() || !q) { layer.innerHTML = ""; clearInterval(renderQuiz.timer); return; }
  const answered = S.quiz.mine !== null && S.quiz.mine !== undefined;
  const status = res
    ? (res.mine === res.correct ? `<div class="qres ok">🎉 To'g'ri! <b>+${res.xp} XP</b></div>` : res.mine === null || res.mine === undefined ? `<div class="qres">⏰ Vaqt tugadi. To'g'ri javob: <b>${LETTERS[res.correct]}</b></div>` : `<div class="qres bad">Afsus 😕 To'g'ri javob: <b>${LETTERS[res.correct]}</b></div>`)
    : answered ? `<div class="qres wait">✅ Javobingiz qabul qilindi! Natijani kutamiz…</div>` : "";
  layer.innerHTML = `<div class="quiz-card${res ? " done" : ""}">
    <div class="qhead"><span>⚡ Tezkor savol</span>${res ? "" : `<span class="qtime" id="qtime"></span>`}</div>
    ${res ? "" : `<div class="qbar"><i id="qbar"></i></div>`}
    <div class="qtext">${esc(q.text)}</div>
    ${q.image ? `<div class="qimg"><img src="${esc(q.image)}" alt=""></div>` : ""}
    <div class="qopts n${q.options.length}">${q.options.map((o, i) => {
      let cls = "c" + i;
      if (res) cls += i === res.correct ? " right" : i === res.mine ? " wrong" : " dim";
      else if (answered) cls += i === S.quiz.mine ? " picked" : " dim";
      return `<button class="qopt ${cls}" data-act="quiz-answer" data-i="${i}" ${answered || res ? "disabled" : ""}><i>${LETTERS[i]}</i><span>${esc(o)}</span>${res ? `<em>${res.counts[i]}</em>` : ""}</button>`;
    }).join("")}</div>
    ${status}
    ${res ? `${res.fast.length ? `<div class="tiny qfast">⚡ Eng tezkorlar: ${res.fast.map((f) => esc(f.name)).join(", ")}</div>` : ""}${topList(res.top)}<button class="btn ghost block" data-act="quiz-hide">Yopish</button>` : ""}
  </div>`;
  clearInterval(renderQuiz.timer);
  if (!res) {
    const end = Date.now() + (q.left ?? q.seconds) * 1000;
    const tick = () => {
      const left = Math.max(0, (end - Date.now()) / 1000);
      const tEl = $("#qtime"), bEl = $("#qbar");
      if (tEl) tEl.textContent = Math.ceil(left) + " s";
      if (bEl) { bEl.style.width = (100 * left / q.seconds) + "%"; bEl.classList.toggle("hurry", left < 5); }
      if (!left) clearInterval(renderQuiz.timer);
    };
    tick(); renderQuiz.timer = setInterval(tick, 200);
  }
}

function onQuizResult(m) {
  S.quiz.result = m; S.top = m.top || [];
  if (!isHost()) {
    if (m.mine === m.correct) { sound.win(); confetti(110); } else if (m.mine !== null && m.mine !== undefined) sound.bad();
  }
  renderQuiz(); sideIf("quiz");
}

// ================================================================ doska (o'qituvchi chizadi; ruxsat bersa — o'quvchilar ham)
const WB = { color: "#1e1745", width: 3, eraser: false, canvas: null, ctx: null, drawing: null, pending: [] };
const canDraw = () => isHost() || S.flags.wb_all;
function boardEl() {
  const el = document.createElement("div");
  el.className = "wb";
  const colors = ["#1e1745", "#ef4d5a", "#2563eb", "#22b35e", "#ff8a3d", "#6c4cf1"];
  el.innerHTML = `<canvas></canvas><div class="tools">${canDraw() ? colors.map((c) => `<button data-act="wb-color" data-c="${c}" aria-pressed="${!WB.eraser && WB.color === c}" aria-label="Rang"><span class="sw-c" style="background:${c}"></span></button>`).join("")
    + `<button data-act="wb-width" aria-label="Qalinlik">${WB.width > 3 ? "●" : "•"}</button><button data-act="wb-eraser" aria-pressed="${WB.eraser}" aria-label="O'chirg'ich">${IC.eraser}</button>` : `<span class="wb-note">📋 Doska</span>`}
    ${isHost() ? `<button data-act="wb-clear" aria-label="Tozalash">${IC.trash}</button>` : ""}
    <button data-act="board" aria-label="Yopish">${IC.x}</button></div>`;
  const cv = el.querySelector("canvas");
  WB.canvas = cv; WB.ctx = cv.getContext("2d");
  requestAnimationFrame(() => wbResize());
  if (canDraw()) {
    cv.addEventListener("pointerdown", (e) => { cv.setPointerCapture(e.pointerId); WB.drawing = { last: wbPt(e) }; WB.pending = [WB.drawing.last]; });
    cv.addEventListener("pointermove", (e) => {
      if (!WB.drawing) return;
      const pt = wbPt(e);
      WB.pending.push(pt);
      wbSegment({ c: WB.color, w: WB.width, e: WB.eraser, p: [WB.drawing.last, pt] });
      WB.drawing.last = pt;
    });
    const up = () => { if (WB.drawing) { wbFlush(); WB.drawing = null; } };
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
  } else cv.style.cursor = "default";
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
window.addEventListener("resize", () => { wbResize(); renderSide(); renderControls(); });
function wbSegment(op) {
  const ctx = WB.ctx, cv = WB.canvas;
  if (!ctx || !cv?.isConnected) return;
  const r = cv.getBoundingClientRect();
  ctx.save();
  ctx.globalCompositeOperation = op.e ? "destination-out" : "source-over";
  ctx.strokeStyle = op.c; ctx.lineWidth = op.e ? op.w * 6 : op.w; ctx.lineCap = "round"; ctx.lineJoin = "round";
  ctx.beginPath();
  (op.p || []).forEach(([x, y], i) => (i ? ctx.lineTo(x * r.width, y * r.height) : ctx.moveTo(x * r.width, y * r.height)));
  ctx.stroke(); ctx.restore();
}
function wbDrawOp(op) {
  if (op.k === "clear") { const r = WB.canvas?.getBoundingClientRect(); if (r && WB.ctx) WB.ctx.clearRect(0, 0, r.width, r.height); return; }
  if (op.k === "seg") wbSegment(op);
}
function toggleBoard(open = !S.wb.open) {
  S.wb.open = open;
  if (isHost()) { S.flags.wb_open = open; send({ t: "wb-open", open }); }
  renderStage(); renderControls();
}

// ================================================================ yozib olish (o'qituvchi brauzerida; o'quvchilar keyin ko'radi)
const REC = { ctx: null, dest: null };
function recAudioAdd(track, replaceMine = false) {
  if (!S.rec.mine || !track) return;
  try {
    if (replaceMine && REC.mine) REC.mine.disconnect();
    const src = REC.ctx.createMediaStreamSource(new MediaStream([track]));
    src.connect(REC.dest);
    if (replaceMine) REC.mine = src;
  } catch (_) { /* */ }
}

async function startRec() {
  if (!window.MediaRecorder) return toast("Bu brauzer yozib olishni qo'llamaydi (Chrome tavsiya etiladi)");
  const W = 1280, H = 720; // dars yozuvi: doska / ekran / o'qituvchi kamerasi
  const canvas = Object.assign(document.createElement("canvas"), { width: W, height: H });
  const c2d = canvas.getContext("2d");
  REC.ctx = new (window.AudioContext || window.webkitAudioContext)();
  await REC.ctx.resume().catch(() => {});
  REC.dest = REC.ctx.createMediaStreamDestination();
  const mime = ["video/webm;codecs=vp8,opus", "video/webm", "video/mp4"].find((m) => MediaRecorder.isTypeSupported(m)) || "";
  const stream = new MediaStream([...canvas.captureStream(15).getVideoTracks(), ...REC.dest.stream.getAudioTracks()]);
  const rec = new MediaRecorder(stream, { ...(mime ? { mimeType: mime } : {}), videoBitsPerSecond: 900_000, audioBitsPerSecond: 64_000 });
  const rid = [...crypto.getRandomValues(new Uint8Array(12))].map((b) => b.toString(16).padStart(2, "0")).join("");
  S.rec.mine = { rec, rid, seq: 0, queue: Promise.resolve(), started: Date.now(), mime: rec.mimeType || mime || "video/webm" };
  if (S.local.audio) recAudioAdd(S.local.audio, true);
  for (const p of S.peers.values()) p.stream.getAudioTracks().forEach((tr) => recAudioAdd(tr));
  const selfVid = document.createElement("video"); selfVid.muted = true; selfVid.playsInline = true;
  const draw = () => {
    if (!S.rec.mine) return;
    c2d.fillStyle = "#17123a"; c2d.fillRect(0, 0, W, H);
    const track = senderTrack("video");
    if (track && selfVid.srcObject?.getVideoTracks()[0] !== track) { selfVid.srcObject = new MediaStream([track]); selfVid.play().catch(() => {}); }
    const boardCv = S.wb.open ? WB.canvas : null;
    const fit = (el, sw, sh, x, y, w, h) => { const k = Math.min(w / sw, h / sh); c2d.drawImage(el, x + (w - sw * k) / 2, y + (h - sh * k) / 2, sw * k, sh * k); };
    if (boardCv) {
      c2d.fillStyle = "#fff"; c2d.fillRect(0, 0, W, H); fit(boardCv, boardCv.width, boardCv.height, 0, 0, W, H);
      if (selfVid.videoWidth && !S.local.screen) { const w = 240, h = w * selfVid.videoHeight / selfVid.videoWidth; c2d.drawImage(selfVid, W - w - 14, H - h - 14, w, h); }
    } else if (selfVid.videoWidth && track?.readyState === "live") {
      fit(selfVid, selfVid.videoWidth, selfVid.videoHeight, 0, 0, W, H);
    } else {
      c2d.fillStyle = "#fff"; c2d.font = "800 54px Nunito, system-ui"; c2d.textAlign = "center"; c2d.fillText("🦉 " + (S.info.live.teacher || ""), W / 2, H / 2); c2d.textAlign = "left";
    }
    c2d.fillStyle = "rgba(0,0,0,.5)"; c2d.fillRect(14, 14, 520, 34);
    c2d.fillStyle = "#fff"; c2d.font = "700 18px Nunito, system-ui";
    c2d.fillText(`● Farzandim · ${S.info.live.title}`.slice(0, 54), 24, 37);
  };
  S.rec.timer = setInterval(draw, 66);
  rec.ondataavailable = (e) => { if (e.data && e.data.size) uploadChunk(e.data); };
  rec.onstop = () => finishRec();
  rec.start(5000);
  send({ t: "rec", on: true });
  toast("● Yozib olish boshlandi — dars tugagach o'quvchilar yozuvni ko'ra oladi");
  renderControls();
}

function uploadChunk(blob) {
  const m = S.rec.mine;
  if (!m) return;
  const seq = ++m.seq;
  m.queue = m.queue.then(async () => {
    for (let attempt = 0; attempt < 6; attempt++) {
      try {
        const r = await fetch(`/room/rec?t=${encodeURIComponent(TOKEN)}&rid=${m.rid}&seq=${seq}`, { method: "POST", body: blob, headers: { "Content-Type": m.mime.split(";")[0] } });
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
  try { await fetch(`/room/rec/done?t=${encodeURIComponent(TOKEN)}&rid=${m.rid}&dur=${dur}`, { method: "POST" }); } catch (_) { /* */ }
  REC.ctx?.close().catch(() => {});
  if (!S.ended) { toast("✓ Yozuv saqlandi"); renderControls(); }
  m.done?.();
}

// ================================================================ chiqish va yakun
async function leave(endForAll = false) {
  S.leaving = true;
  if (endForAll) send({ t: "end" });
  await stopRec();
  finish(endForAll ? "Dars yakunlandi. Rahmat! 🎉" : "Darsdan chiqdingiz", endForAll);
}

function finish(text, ended = false) {
  S.ended = true;
  stopRec().then(() => { const el = $("#rec-saving"); if (el) el.textContent = "✓ Yozuv saqlandi — o'quvchilar «Jonli darslar» sahifasida ko'ra oladi"; const b = document.querySelector('[data-act="back"]'); if (b) b.disabled = false; });
  for (const p of S.peers.values()) { try { p.pc?.close(); } catch (_) { /* */ } try { p.audioEl.srcObject = null; } catch (_) { /* */ } }
  S.peers.clear();
  S.local.screen?.stop(); stopLocal();
  try { S.ws?.close(); } catch (_) { /* */ }
  clearInterval(renderQuiz.timer);
  const mine = S.top.find((r) => r.name && S.me && r.name === shortName(S.me.name));
  const saving = !!S.rec.mine;
  ROOT.innerHTML = `<div class="center"><div class="big-emoji">${ended ? "🎓" : "👋"}</div><h1>${esc(text)}</h1>
    ${ended && S.top.length ? `<div class="end-top">${topList(S.top)}</div>` : ""}${mine && !isHost() ? `<p>Siz darsda <b>${mine.points} XP</b> to'pladingiz! ⭐</p>` : ""}
    ${saving ? `<p class="muted" id="rec-saving">⏳ Dars yozuvi saqlanmoqda — sahifani yopmang…</p>` : ""}
    <button class="btn primary" data-act="back" ${saving ? "disabled" : ""}>Platformaga qaytish</button>
    ${ended ? "" : `<button class="btn ghost" data-act="rejoin">Qayta kirish</button>`}</div>`;
}

function goBack() { location.href = S.info?.return || "/"; }

// ================================================================ hodisalar
const A = {
  back: goBack,
  rejoin: () => location.reload(),
  "pv-mic": () => { S.local.mic = !S.local.mic; if (S.local.audio) S.local.audio.enabled = S.local.mic; renderPreviewState(); },
  "pv-cam": async () => { S.local.cam = !S.local.cam; if (!S.local.cam) { S.local.video?.stop(); S.local.video = null; const v = $("#pv-video"); if (v) v.srcObject = S.local.audio ? new MediaStream([S.local.audio]) : null; renderPreviewState(); } else { await startPreview(); } },
  join: () => { const b = $("#join-btn"); b.disabled = true; b.textContent = "Ulanmoqda…"; join(); },
  "join-nomedia": () => join(true),
  mic: () => toggleMic(),
  cam: () => toggleCam(),
  flip: () => flipCam(),
  share: () => toggleShare(),
  chat: () => toggleSide("chat"),
  people: () => toggleSide("people"),
  quiz: () => toggleSide("quiz"),
  settings: async () => { await listDevices(); toggleSide("settings"); },
  "close-side": () => { S.side = null; renderSide(); renderControls(); },
  hand: () => { S.hand = !S.hand; sendState(); renderControls(); refreshMine(); if (S.hand) toast("✋ Qo'lingiz ko'tarildi — o'qituvchi ko'radi"); },
  react: () => {
    const old = $(".pop");
    if (old) return old.remove();
    const pop = document.createElement("div");
    pop.className = "pop";
    pop.innerHTML = ["👍", "👏", "❤️", "😂", "😮", "🎉", "🙌", "🤔", "✅", "❓", "⭐", "🔥"].map((e) => `<button data-act="emoji" data-e="${e}">${e}</button>`).join("");
    $(".call").appendChild(pop);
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
  layout: () => { S.layout = S.layout === "speaker" ? "auto" : "speaker"; S.pinned = null; renderStage(); },
  pin: (el) => { S.pinned = S.pinned === el.dataset.pid ? null : el.dataset.pid; renderStage(); },
  fullscreen: async () => { try { if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen(); } catch (_) { /* */ } },
  start: () => send({ t: "start" }),
  admit: (el) => { send({ t: "admit", pid: el.dataset.pid }); S.lobby = el.dataset.pid === "all" ? [] : S.lobby.filter((x) => x.pid !== el.dataset.pid); renderLobbyBar(); renderSide(); },
  deny: (el) => { send({ t: "deny", pid: el.dataset.pid }); S.lobby = S.lobby.filter((x) => x.pid !== el.dataset.pid); renderLobbyBar(); renderSide(); },
  speak: (el) => send({ t: "speak", pid: el.dataset.pid, on: el.dataset.on === "1" }),
  "mute-one": (el) => send({ t: "mute", pid: el.dataset.pid }),
  "mute-all": () => { send({ t: "mute", pid: "all" }); toast("✓ Hamma ovozsiz"); },
  kick: (el) => { if (confirm("Bu o'quvchi darsdan chiqarilsinmi?")) send({ t: "kick", pid: el.dataset.pid }); },
  "quiz-answer": (el) => { if (S.quiz.mine !== null && S.quiz.mine !== undefined) return; S.quiz.mine = +el.dataset.i; sound.tap(); send({ t: "quiz-answer", id: S.quiz.q.id, i: +el.dataset.i }); renderQuiz(); },
  "quiz-hide": () => { S.quiz.q = null; S.quiz.result = null; renderQuiz(); },
  "quiz-go": () => { sendQuiz(readQuizForm()); },
  "quiz-reveal": () => send({ t: "quiz-reveal" }),
  "quiz-close": () => send({ t: "quiz-close" }),
  "quiz-next": () => { send({ t: "quiz-close" }); S.quiz.form = null; },
  "qf-add": () => { const f = readQuizForm(); if (f.options.length < 6) f.options.push(""); renderSide(); },
  "qf-del": (el) => { const f = readQuizForm(); const i = +el.dataset.i; f.options.splice(i, 1); if (f.correct >= f.options.length || f.correct === i) f.correct = 0; else if (f.correct > i) f.correct--; renderSide(); },
  "qf-noimg": () => { readQuizForm().image = null; renderSide(); },
  "qb-use": (el) => { const x = S.quiz.bank.find((b) => String(b.id) === el.dataset.id); if (!x) return; S.quiz.form = { text: x.text, options: [...x.options], correct: x.correct, seconds: readQuizForm().seconds, image: x.image }; renderSide(); $("#side-body").scrollTop = 0; },
  "qb-go": (el) => { const x = S.quiz.bank.find((b) => String(b.id) === el.dataset.id); if (x) sendQuiz({ text: x.text, options: [...x.options], correct: x.correct, seconds: readQuizForm().seconds, image: x.image }); },
  leave: () => {
    if (isHost()) {
      if (confirm("Dars hamma uchun yakunlansinmi?\n\nOK — darsni yakunlash, Bekor — faqat o'zingiz chiqasiz (dars davom etadi)")) return leave(true);
    }
    leave(false);
  },
};

document.addEventListener("click", (e) => {
  const el = e.target.closest("[data-act]");
  if (!el || el.disabled) return;
  const fn = A[el.dataset.act];
  if (el.closest(".pop.menu") && el.dataset.act !== "more") $(".pop.menu")?.remove();
  if (fn) { e.preventDefault(); fn(el); }
});
document.addEventListener("change", async (e) => {
  const el = e.target;
  if (el.dataset.dev) {
    S.sel[el.dataset.dev] = el.value;
    if (el.dataset.dev === "cam") { if ($("#pv-video") && !$(".call")) await startPreview(); else await switchVideoDevice(); }
    if (el.dataset.dev === "mic") { if ($("#pv-video") && !$(".call")) await startPreview(); else await switchAudioDevice(); }
    if (el.dataset.dev === "spk") { for (const p of S.peers.values()) p.audioEl.setSinkId?.(el.value).catch(() => {}); }
  }
  if (el.dataset.flag) send({ t: el.dataset.flag, on: el.checked });
  if (el.id === "opt-mirror") { S.local.mirror = el.checked; refreshMine(); }
  if (el.id === "opt-hide") { S.local.hideSelf = el.checked; renderStage(); }
  if (el.name === "qf-correct" || el.id === "qf-sec") readQuizForm();
  if (el.id === "chat-file" && el.files[0]) {
    const fd = new FormData(); fd.append("file", el.files[0], el.files[0].name);
    toast("Fayl yuklanmoqda…");
    try {
      const r = await fetch(`/room/file?t=${encodeURIComponent(TOKEN)}`, { method: "POST", body: fd });
      const d = await r.json();
      if (!r.ok) throw new Error(d.error);
      send({ t: "chat", text: "", file: d });
    } catch (err) { toast(err.message || "Fayl yuborilmadi"); }
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "qb-filter") { S.quiz.filter = e.target.value; const pos = e.target.selectionStart; renderSide(); const f = $("#qb-filter"); if (f) { f.focus(); f.setSelectionRange(pos, pos); } }
  else if (e.target.id === "qf-text" || e.target.dataset.qopt !== undefined) readQuizForm();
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
