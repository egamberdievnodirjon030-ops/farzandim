// Umumiy yordamchilar: API, DOM, marshrutlar, modal oynalar, tovushlar, konfetti.

export const state = { me: null, sound: localStorage.getItem("fz_sound") !== "0" };

// ---------------------------------------------------------------- API
export class ApiError extends Error {
  constructor(msg, status, code, data) { super(msg); this.status = status; this.code = code; this.data = data; }
}

export async function api(path, { method = "GET", body, raw, signal } = {}) {
  const opt = { method, headers: { "X-Fz": "1" }, credentials: "same-origin", signal };
  if (raw !== undefined) { opt.body = raw; }
  else if (body !== undefined) { opt.method = method === "GET" ? "POST" : method; opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
  let r;
  try { r = await fetch(path.startsWith("/") ? path : "/api/" + path, opt); }
  catch (e) { if (e.name === "AbortError") throw e; throw new ApiError("Internet aloqasi yo'q. Qayta urinib ko'ring", 0, "network"); }
  let data = {};
  try { data = await r.json(); } catch { /* bo'sh javob */ }
  if (!r.ok) {
    if (r.status === 401 && data.code === "auth" && path !== "me" && !path.startsWith("/auth")) {
      state.me = null;
      if (!["/login", "/register"].includes(currentPath())) go("/login");
    }
    throw new ApiError(data.error || "Xatolik yuz berdi", r.status, data.code, data);
  }
  return data;
}
export const post = (path, body = {}) => api(path, { method: "POST", body });

// ---------------------------------------------------------------- DOM
export function h(tag, attrs, ...children) {
  const [name, ...cls] = tag.split(".");
  const el = document.createElement(name || "div");
  if (cls.length) el.className = cls.join(" ");
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) { children.unshift(attrs); attrs = null; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className += (el.className ? " " : "") + v;
    else if (k === "style" && typeof v === "object") { for (const [sk, sv] of Object.entries(v)) { if (sk.startsWith("--")) el.style.setProperty(sk, sv); else el.style[sk] = sv; } }
    else if (k === "value") el.value = v;
    else if (k === "html") el.innerHTML = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  add(el, children);
  return el;
}
export function put(el, ...items) { add(el, items); return el; }  // append, null/false o'tkazib yuboriladi
function add(el, items) {
  for (const c of items.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}
export const $ = (sel, root = document) => root.querySelector(sel);
export function mount(...nodes) { const app = $("#app"); app.replaceChildren(...nodes.flat()); window.scrollTo(0, 0); return app; }
export function clear(el, ...nodes) { el.replaceChildren(...nodes.flat().filter((n) => n !== null && n !== undefined && n !== false)); return el; }

// ---------------------------------------------------------------- marshrutlar (#/yo'l)
const routes = [];
export function route(pattern, fn) {
  const keys = [];
  const re = new RegExp("^" + pattern.replace(/:(\w+)/g, (_, k) => { keys.push(k); return "([^/]+)"; }) + "/?$");
  routes.push({ re, keys, fn });
}
export function go(path, replace = false) {
  const url = "#" + path;
  if (location.hash === url) { render(); return; }
  if (replace) location.replace(url); else location.hash = url;
}
export function currentPath() { return (location.hash || "#/").slice(1).split("?")[0] || "/"; }
export function query() { return new URLSearchParams((location.hash.split("?")[1]) || ""); }
let renderToken = 0;
export let beforeLeave = null;
export function setBeforeLeave(fn) { beforeLeave = fn; }
export async function render() {
  const token = ++renderToken;
  if (beforeLeave) { const fn = beforeLeave; beforeLeave = null; fn(); }
  const path = currentPath();
  for (const r of routes) {
    const m = path.match(r.re);
    if (!m) continue;
    const params = Object.fromEntries(r.keys.map((k, i) => [k, decodeURIComponent(m[i + 1])]));
    try { await r.fn(params, () => token === renderToken); }
    catch (e) { if (token === renderToken) showError(e); }
    return;
  }
  go("/", true);
}
export function showError(e) {
  console.error(e);
  if (e && e.status === 401) return;
  mount(h("div.page", h("div.card.empty", h("span.big-emoji", "🙈"), h("h2", "Voy, nimadir xato ketdi"),
    h("p.muted", e?.message || String(e)), h("button.btn", { onclick: () => render() }, "Qayta urinish"))));
}

// ---------------------------------------------------------------- toast, modal
export function toast(msg, kind = "") {
  const t = h("div.toast" + (kind ? "." + kind : ""), msg);
  $("#toasts").append(t);
  setTimeout(() => t.remove(), kind === "err" ? 4500 : 2600);
}
export function errToast(e) { toast(e?.message || String(e), "err"); }

export function modal(title, body, { wide = false, onClose } = {}) {
  const bg = h("div.modal-bg");
  const close = () => { bg.remove(); document.removeEventListener("keydown", esc); onClose && onClose(); };
  const esc = (ev) => { if (ev.key === "Escape") close(); };
  const box = h("div.modal" + (wide ? ".wide" : ""), h("div.modal-head", h("h2", title), h("button.icon-btn", { onclick: close, "aria-label": "Yopish" }, "✕")), body);
  bg.append(box);
  bg.addEventListener("mousedown", (ev) => { if (ev.target === bg) close(); });
  document.addEventListener("keydown", esc);
  document.body.append(bg);
  const first = box.querySelector("input, select, textarea");
  if (first) setTimeout(() => first.focus(), 30);
  return { close, box };
}
export function confirmBox(text, { ok = "Ha", danger = false } = {}) {
  return new Promise((resolve) => {
    let done = false;
    const m = modal("Tasdiqlang", h("div",
      h("p", { style: { fontSize: "17px" } }, text),
      h("div.modal-foot",
        h("button.btn.ghost", { onclick: () => { done = true; m.close(); resolve(false); } }, "Bekor qilish"),
        h("button.btn" + (danger ? ".red" : ""), { onclick: () => { done = true; m.close(); resolve(true); } }, ok))),
    { onClose: () => { if (!done) resolve(false); } });
  });
}
export function promptBox(title, { label = "", value = "", type = "text", ok = "Saqlash" } = {}) {
  return new Promise((resolve) => {
    let done = false;
    const inp = h("input.input", { type, value });
    const submit = () => { done = true; m.close(); resolve(inp.value.trim()); };
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") submit(); });
    const m = modal(title, h("div", h("label.field", h("span", label), inp),
      h("div.modal-foot", h("button.btn.ghost", { onclick: () => m.close() }, "Bekor qilish"), h("button.btn", { onclick: submit }, ok))),
    { onClose: () => { if (!done) resolve(null); } });
  });
}

// Tugma bosilganda: ikki marta yuborilmasin, xato bo'lsa — xabar
export function busy(btn, fn) {
  return async (ev) => {
    ev?.preventDefault?.();
    if (btn.disabled) return;
    btn.disabled = true;
    try { await fn(ev); } catch (e) { errToast(e); } finally { if (btn.isConnected) btn.disabled = false; }
  };
}
export function button(label, cls, fn) {
  const b = h("button.btn" + (cls ? "." + cls.split(" ").join(".") : ""), { type: "button" }, label);
  b.addEventListener("click", busy(b, fn));
  return b;
}

// ---------------------------------------------------------------- formatlash
export const AVATARS = { lion: "🦁", panda: "🐼", fox: "🦊", tiger: "🐯", koala: "🐨", frog: "🐸", unicorn: "🦄", penguin: "🐧", owl: "🦉", rabbit: "🐰", cat: "🐱", dog: "🐶" };
export const ava = (key, size = "md") => h("span.ava." + size, AVATARS[key] || "🙂");
export const money = (n) => (Number(n) || 0).toLocaleString("ru-RU").replace(/,/g, " ") + " so'm";
const MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"];
const WEEK = ["Yakshanba", "Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba"];
// Server vaqti UTC; foydalanuvchiga Toshkent vaqtida (UTC+5) ko'rsatiladi
export function tash(iso) { if (!iso) return null; const d = new Date(iso); return new Date(d.getTime() + 5 * 3600e3); }
export function fmtDate(iso, withTime = false) {
  const d = tash(iso); if (!d) return "—";
  const s = `${d.getUTCDate()}-${MONTHS[d.getUTCMonth()]}`;
  return withTime ? `${s}, ${fmtTime(iso)}` : s;
}
export function fmtTime(iso) { const d = tash(iso); return d ? `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")}` : ""; }
export function weekday(iso) { const d = tash(iso); return d ? WEEK[d.getUTCDay()] : ""; }
export function localInput(iso) { const d = tash(iso); return d ? d.toISOString().slice(0, 16) : ""; }
export function ago(iso) {
  if (!iso) return "hali kirmagan";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 90) return "hozirgina";
  if (s < 3600) return `${Math.round(s / 60)} daqiqa oldin`;
  if (s < 86400) return `${Math.round(s / 3600)} soat oldin`;
  return `${Math.round(s / 86400)} kun oldin`;
}
export function daysLeft(iso) { if (!iso) return 0; return Math.ceil((new Date(iso).getTime() - Date.now()) / 86400e3); }
export function starsText(n, max = 3) { return "⭐".repeat(n) + "☆".repeat(Math.max(0, max - n)); }
export function plural(n, word) { return `${n} ta ${word}`; }

// ---------------------------------------------------------------- tovushlar (WebAudio — fayl yuklanmaydi)
let ac = null;
function tone(freq, start, dur, type = "sine", vol = 0.18) {
  if (!state.sound) return;
  try {
    ac = ac || new (window.AudioContext || window.webkitAudioContext)();
    const t0 = ac.currentTime + start;
    const o = ac.createOscillator(); const g = ac.createGain();
    o.type = type; o.frequency.setValueAtTime(freq, t0);
    g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(vol, t0 + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
    o.connect(g).connect(ac.destination); o.start(t0); o.stop(t0 + dur + 0.05);
  } catch { /* tovush ixtiyoriy */ }
}
export const sound = {
  good() { tone(660, 0, 0.12); tone(990, 0.1, 0.22); },
  bad() { tone(220, 0, 0.18, "square", 0.08); tone(160, 0.14, 0.25, "square", 0.08); },
  tap() { tone(520, 0, 0.05, "triangle", 0.08); },
  combo() { tone(784, 0, 0.1); tone(988, 0.08, 0.1); tone(1318, 0.16, 0.2); },
  win() { [523, 659, 784, 1046].forEach((f, i) => tone(f, i * 0.12, 0.3)); tone(1318, 0.5, 0.5); },
  lose() { [392, 330, 262].forEach((f, i) => tone(f, i * 0.18, 0.3, "triangle")); },
};
export function setSound(on) { state.sound = on; localStorage.setItem("fz_sound", on ? "1" : "0"); }

// ---------------------------------------------------------------- konfetti
export function confetti(n = 140) {
  const cv = h("canvas.confetti"); document.body.append(cv);
  const ctx = cv.getContext("2d"); const W = (cv.width = innerWidth), H = (cv.height = innerHeight);
  const colors = ["#6c4cf1", "#ff8a3d", "#1fb5a8", "#ef5da8", "#ffc93c", "#22b35e"];
  const ps = Array.from({ length: n }, () => ({ x: W / 2 + (Math.random() - 0.5) * W * 0.3, y: H * 0.35, vx: (Math.random() - 0.5) * 16, vy: -Math.random() * 16 - 6, s: 6 + Math.random() * 8, r: Math.random() * 6, vr: (Math.random() - 0.5) * 0.4, c: colors[(Math.random() * colors.length) | 0] }));
  let frame = 0;
  (function tick() {
    ctx.clearRect(0, 0, W, H);
    for (const p of ps) { p.vy += 0.45; p.vx *= 0.99; p.x += p.vx; p.y += p.vy; p.r += p.vr; ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.r); ctx.fillStyle = p.c; ctx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); ctx.restore(); }
    if (++frame < 160) requestAnimationFrame(tick); else cv.remove();
  })();
}

// ---------------------------------------------------------------- umumiy bloklar
export function weekChart(week) {
  const max = Math.max(20, ...week.map((d) => d.xp));
  return h("div.week", week.map((d) => h("div.d" + (d.active ? ".on" : "") + (d.today ? ".today" : ""),
    h("span.f", d.active ? "🔥" : ""), h("i", { style: { height: `${Math.max(6, (d.xp / max) * 80)}px` }, title: `${d.xp} XP` }), h("span", d.label))));
}
export function bar(pct, cls = "") { return h("div.bar" + (cls ? "." + cls : ""), h("i", { style: { width: `${Math.max(0, Math.min(100, pct))}%` } })); }
export function emptyBox(emoji, text, extra) { return h("div.empty", h("span.big-emoji", emoji), h("div", text), extra || null); }
export function field(label, input, hint) { return h("label.field", h("span", label), input, hint ? h("div.tiny.muted", { style: { marginTop: "4px" } }, hint) : null); }
export function select(options, value) {
  return h("select.input", options.map(([v, t]) => h("option", { value: v, selected: String(v) === String(value ?? "") }, t)));
}
export function avatarPicker(current, onPick) {
  const wrap = h("div.ava-pick");
  for (const [k, e] of Object.entries(AVATARS)) {
    const b = h("button" + (k === current ? ".on" : ""), { type: "button", title: k }, e);
    b.onclick = () => { wrap.querySelectorAll("button").forEach((x) => x.classList.remove("on")); b.classList.add("on"); onPick(k); };
    wrap.append(b);
  }
  return wrap;
}
export function youtubeId(url) {
  const m = String(url || "").match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?v=|embed\/|shorts\/|live\/))([\w-]{6,15})/);
  return m ? m[1] : null;
}
export function videoPlayer(block, color) {
  const d = block.data || {};
  const src = block.media?.url || "";
  const yt = !src && youtubeId(d.url);
  let inner;
  if (src) inner = h("video", { src, controls: true, preload: "metadata", playsInline: true, controlsList: "nodownload" });
  else if (yt) inner = h("iframe", { src: `https://www.youtube-nocookie.com/embed/${yt}?rel=0`, allow: "accelerometer; autoplay; encrypted-media; gyroscope; picture-in-picture", allowFullscreen: true, title: d.title || "Video" });
  else if (d.url) inner = h("video", { src: d.url, controls: true, preload: "metadata", playsInline: true });
  else inner = h("div.video-ph", h("div.e", "🎬"), h("div", "Video tez orada qo'shiladi"));
  return h("div", h("div.video-box", { style: { "--c": color } }, inner),
    d.title ? h("div", { style: { fontWeight: 900, marginTop: "10px", fontSize: "18px" } }, "🎬 ", d.title) : null,
    d.caption ? h("div.muted.small", d.caption) : null);
}
export function renderBlock(b, color) {
  const d = b.data || {};
  switch (b.type) {
    case "video": return videoPlayer(b, color);
    case "text": return h("div.card", d.title ? h("h3", d.title) : null, h("div.block-text", { html: d.html || "" }));
    case "image": {
      const src = b.media?.url || d.url;
      return src ? h("figure", { style: { margin: 0 } }, h("img", { src, alt: d.title || "", style: { borderRadius: "18px", display: "block", margin: "0 auto" } }), d.caption ? h("figcaption.muted.small.center", d.caption) : null) : null;
    }
    case "audio": {
      const src = b.media?.url || d.url;
      return src ? h("div.card", h("div", { style: { fontWeight: 900, marginBottom: "8px" } }, "🎧 ", d.title || "Tinglang"), h("audio", { src, controls: true, style: { width: "100%" } })) : null;
    }
    case "files": return (b.files || []).length ? h("div.card", h("h3", "📎 ", d.title || "Ish varaqlari"),
      b.files.map((f) => h("a.file-row", { href: f.url + "&dl=1", target: "_blank", rel: "noopener" }, h("span.ext", f.ext || "FAYL"), h("div.grow", h("b", f.title || f.name), h("div.tiny.muted", Math.max(1, Math.round(f.size / 1024)) + " KB")), h("span", "⬇️")))) : null;
    case "message": return h("div.card.tip." + (d.tone || "tip"), h("span.who", d.tone === "warning" ? "⚠️" : d.tone === "info" ? "💡" : "🦉"), h("div.grow", d.author ? h("b", d.author) : null, h("div.block-text", { html: d.html || "" })));
    case "divider": return h("div.divider", d.title || "");
    default: return null;
  }
}
