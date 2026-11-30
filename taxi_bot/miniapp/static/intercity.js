"use strict";
/* 🛣 Shaharlararo (city to city): yo'lovchi va haydovchi ekranlari. app.js dagi umumiy yordamchilardan foydalanadi. */

const IC = {
  byId: new Map(), regions: [], loaded: null,
  form: null, quote: null, quoteKey: "", quoteTimer: null,
  state: null, sig: "", timer: null,
  pickField: null, pickRegion: null,
  dstate: null, dsig: "", dAt: 0, region: undefined, rate: 5,
};
const icNorm = (s) => String(s || "").toLowerCase().replace(/[‘’ʻʼ`´'"]/g, "").replace(/\s+/g, " ").trim();
const icEnabled = () => !!(S.config && S.config.intercity && S.config.intercity.enabled);
const icShortName = (p) => (p ? p.name.replace(/ (tumani|shahri)$/, "") : "");
const IC_STATUS = {
  open: ["open", "🔎 Haydovchi kutilmoqda"], accepted: ["accepted", "✅ Haydovchi topildi"],
  in_progress: ["in_progress", "🚀 Yo'lda"], completed: ["done", "🏁 Yakunlangan"],
  cancelled: ["off", "❌ Bekor qilingan"], expired: ["off", "😔 Haydovchi topilmadi"],
};

/** Viloyatlar, tumanlar va shaharlar — bir marta yuklanadi (brauzer ham keshlaydi). */
function icLoad() {
  if (!IC.loaded) {
    IC.loaded = fetch("/places.json").then((r) => r.json()).then((data) => {
      IC.regions = data.regions;
      for (const r of data.regions) {
        for (const p of r.places) {
          IC.byId.set(p.id, {
            ...p, region: r.id, regionName: r.name,
            label: p.name === r.name ? p.name : `${p.name}, ${r.short}`,
            keys: [p.name, p.center, ...(p.alt || [])].map(icNorm),
          });
        }
      }
    }).catch((e) => { IC.loaded = null; throw e; });
  }
  return IC.loaded;
}
const icPlace = (id) => IC.byId.get(id) || null;

function icNearest(lat, lon) {
  let best = null; let bd = Infinity;
  for (const p of IC.byId.values()) {
    const d = dist([lat, lon], [p.lat, p.lon]);
    if (d < bd) { bd = d; best = p; }
  }
  return best;
}

function icSearch(q) {
  const n = icNorm(q);
  const starts = []; const has = [];
  for (const p of IC.byId.values()) {
    if (p.keys.some((k) => k.startsWith(n) || k.includes(` ${n}`))) starts.push(p);
    else if (p.keys.some((k) => k.includes(n)) || icNorm(p.regionName).includes(n)) has.push(p);
  }
  return starts.concat(has).slice(0, 40);
}

/** «4 soat 35 daq» — birliklar kichik shriftda (tor katakka sig'adi). HTML qaytaradi. */
function icDuration(s) {
  if (s == null) return "—";
  let h = Math.floor(s / 3600); let m = Math.round((s % 3600) / 60 / 5) * 5;
  if (m === 60) { h += 1; m = 0; }
  const u = (t) => `<small class="unit">${t}</small>`;
  return h ? `${h}${u(" soat")}${m ? ` ${m}${u(" daq")}` : ""}` : `${Math.max(5, m)}${u(" daq")}`;
}

/** Shaharlararo ekranida pastki panel pastroq — xaritada yo'nalish ko'rinib turadi. */
function icMode(on) { document.body.classList.toggle("ic-mode", !!on); }

function icFit(points) {
  const valid = points.filter((p) => p && p[0] != null);
  if (!valid.length || !S.map) return;
  requestAnimationFrame(() => S.map.fitBounds(L.latLngBounds(valid), {
    paddingTopLeft: [36, 78], paddingBottomRight: [36, sheetHeight() + 18], maxZoom: 13, animate: true,
  }));
}

function serviceTabs(active) {
  return `<div class="seg" id="svc-tabs"><button class="${active === "city" ? "on" : ""}" data-svc="city">🚕 Shahar<span class="long"> ichida</span></button>`
    + `<button class="${active === "ic" ? "on" : ""}" data-svc="ic">🛣 Shaharlararo</button></div>`;
}
function bindServiceTabs() {
  const el = $("#svc-tabs");
  if (!el) return;
  el.addEventListener("click", (e) => {
    const b = e.target.closest("[data-svc]");
    if (!b) return;
    haptic();
    if (b.dataset.svc === "ic" && S.mode !== "ic") enterIntercity();
    else if (b.dataset.svc === "city" && S.mode === "ic") leaveIntercity();
  });
}

// ====================================================================== YO'LOVCHI
function icDefaultForm() {
  const at = new Date(Date.now() + 60 * 60 * 1000);
  at.setMinutes(at.getMinutes() < 30 ? 30 : 60, 0, 0);
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const day = Math.round((new Date(at).setHours(0, 0, 0, 0) - today) / 86400000);
  const loc = S.location;
  const from = loc ? icNearest(loc.lat, loc.lon) : null;
  return {
    from: from ? from.id : null, to: null, now: false, day, date: "",
    time: `${String(at.getHours()).padStart(2, "0")}:${String(at.getMinutes()).padStart(2, "0")}`,
    seats: 1, whole: false, price: null, pickup_text: "", dest_text: "", comment: "",
  };
}

function icDepart(f) {
  if (f.now) return "now";
  const [h, m] = (f.time || "08:00").split(":").map(Number);
  let d;
  if (f.day < 0 && f.date) d = new Date(`${f.date}T00:00`);
  else { d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() + Math.max(0, f.day)); }
  d.setHours(h, m, 0, 0);
  return d.toISOString();
}

async function enterIntercity() {
  S.mode = "ic";
  icMode(true);
  hidePin();
  Main.hide();
  Second.hide();
  resetMap();
  S.layers.cars.clearLayers();
  Back.show(leaveIntercity);
  sheet(`${serviceTabs("ic")}<div class="searching-line"><i></i></div>`);
  bindServiceTabs();
  try { await icLoad(); } catch { toast("Hududlar ro'yxati yuklanmadi — internetni tekshiring", true); return leaveIntercity(); }
  if (S.mode !== "ic") return;
  if (!IC.form) IC.form = icDefaultForm();
  IC.sig = "";
  await icRefresh();
  icRender();
  icQuote();
  clearInterval(IC.timer);
  IC.timer = setInterval(() => { if (S.mode === "ic" && !document.hidden) icRefresh(); }, 5000);
}

function leaveIntercity() {
  icMode(false);
  clearInterval(IC.timer);
  IC.timer = null;
  Back.hide();
  Main.hide();
  Second.hide();
  resetMap();
  enterHome();
  passengerPoll(); // shahar ichidagi faol buyurtma bo'lsa — o'sha ochiladi
}

/** Holatni yangilaydi; o'zgargan bo'lsa faqat «Safarlarim» qismi qayta chiziladi (forma tegilmaydi). */
async function icRefresh() {
  try {
    const st = await api("/api/ic/p/state");
    const sig = JSON.stringify([st.trips, st.rate_trip && st.rate_trip.id]);
    IC.state = st;
    if (sig === IC.sig) return;
    const had = IC.sig !== "";
    IC.sig = sig;
    if (had && S.mode === "ic") {
      const box = $("#ic-trips");
      if (box && !!$(".ic-form") === !icFormHidden()) { box.innerHTML = icTripsHtml(); haptic("light"); icMap(); }
      else { icRender(); haptic("light"); } // safar yakunlandi/paydo bo'ldi — ko'rinish o'zgaradi
    }
  } catch { /* tarmoq vaqtincha yo'q */ }
}

function icTripsHtml() {
  const st = IC.state || { trips: [] };
  const parts = [];
  if (st.rate_trip) {
    const t = st.rate_trip;
    parts.push(`<div class="ic-card"><div class="row between"><b>🏁 Yetib keldingiz!</b><span class="muted small">#${t.id}</span></div>
      <div class="ic-route">${esc(t.from.label)} → ${esc(t.to.label)}</div>
      ${t.driver ? `<div class="car"><div class="flex1"><b>${esc(t.driver.car)}</b></div><span class="plate">${esc(t.driver.plate)}</span></div>` : ""}
      <div class="stars" id="ic-stars">${[1, 2, 3, 4, 5].map((n) => `<button data-n="${n}" class="${n <= IC.rate ? "on" : ""}">⭐</button>`).join("")}</div>
      <button class="btn accent" data-act="rate" data-id="${t.id}">Baholash</button></div>`);
  }
  if (st.trips.length) {
    parts.push(`<h3 class="mt">Safarlarim</h3>`);
    for (const t of st.trips) parts.push(icTripCard(t));
  }
  return parts.join("");
}

function icSeatsText(t) { return t.whole_car ? "🚗 butun mashina" : `👥 ${t.seats} o'rin`; }

function icTripCard(t) {
  const [cls, text] = IC_STATUS[t.status] || ["off", t.status];
  const d = t.driver;
  const lines = [
    t.pickup_text ? `<div class="ic-line">📍 ${esc(t.pickup_text)}</div>` : "",
    t.dest_text ? `<div class="ic-line">🏁 ${esc(t.dest_text)}</div>` : "",
    t.comment ? `<div class="ic-line">💬 ${esc(t.comment)}</div>` : "",
  ].join("");
  const btns = [];
  if (d) btns.push(`<button class="btn" data-act="call" data-id="${t.id}">📞 Aloqa</button>`, `<button class="btn" data-act="msg" data-id="${t.id}">💬 Xabar</button>`);
  const cancel = ["open", "accepted"].includes(t.status)
    ? `<button class="btn red mt" data-act="cancel" data-id="${t.id}">Bekor qilish</button>` : "";
  return `<div class="ic-card">
    <div class="row between"><span class="ic-status ${cls}">${text}</span><span class="muted small">#${t.id}</span></div>
    <div class="ic-route">${esc(t.from.label)} → ${esc(t.to.label)}</div>
    <div class="ic-sub">🕒 ${esc(t.when)} · ${icSeatsText(t)}${t.distance_m ? ` · 📏 ${km(t.distance_m)}` : ""}</div>${lines}
    ${d ? `<div class="car"><div class="flex1"><div><b>${esc(d.car)}</b></div><div class="muted small">⭐ ${Number(d.rating).toFixed(2)}</div></div><span class="plate">${esc(d.plate)}</span></div>` : ""}
    <div class="row between mt"><div class="price sm">${money(t.price)}</div><span class="muted small">naqd · haydovchiga</span></div>
    ${btns.length ? `<div class="btns">${btns.join("")}</div>` : ""}${cancel}</div>`;
}

function icRouteCard(f) {
  const a = icPlace(f.from); const b = icPlace(f.to);
  const row = (id, dot, label, p, ph) => `<button class="rc-row" id="${id}"><i class="rc-dot ${dot}"></i><span class="txt"><span class="t2">${label}</span>
      <span class="t1${p ? "" : " muted"}">${esc(p ? p.label : ph)}</span></span><span class="chev">›</span></button>`;
  return `<div class="route-card ic-rc">${row("ic-from", "start", "Qayerdan", a, "Viloyat, tuman yoki shahar")}
    ${row("ic-to", "finish", "Qayerga", b, "Qayerga borasiz?")}
    <button class="swap" id="ic-swap" aria-label="Almashtirish">⇅</button></div>`;
}

function icDayChips(f) {
  const days = [["now", "⚡ Hozir"], [0, "Bugun"], [1, "Ertaga"], [2, "Indinga"]];
  const chips = days.map(([k, v]) => {
    const on = k === "now" ? f.now : !f.now && f.day === k;
    return `<button class="chip ${on ? "home" : ""}" data-day="${k}">${v}</button>`;
  });
  const max = new Date(Date.now() + (S.config.intercity.max_days || 14) * 86400000);
  const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  chips.push(`<label class="chip date-chip ${!f.now && f.day < 0 ? "home" : ""}">📅 <input type="date" id="ic-date" min="${iso(new Date())}" max="${iso(max)}" value="${esc(f.date)}"></label>`);
  return chips.join("");
}

function icSeatsSeg(f) {
  const n = (S.config.intercity && S.config.intercity.seats) || 4;
  const btns = [];
  for (let i = 1; i <= n; i += 1) btns.push(`<button class="${f.seats === i ? "on" : ""}" data-seats="${i}">👤 ${i}</button>`);
  return btns.join("");
}

const icHasTrips = () => !!(IC.state && (IC.state.trips.length || IC.state.rate_trip));
const icFormHidden = () => icHasTrips() && !IC.formOpen;

function icRender() {
  const f = IC.form;
  const hasTrips = icHasTrips();
  if (icFormHidden()) {
    sheet(`${serviceTabs("ic")}<div id="ic-trips">${icTripsHtml()}</div>
      <button class="btn accent mt" id="ic-new">➕ Yangi safar (masalan, qaytish)</button>`);
    bindServiceTabs();
    on("ic-new", () => { haptic(); IC.formOpen = true; icRender(); icQuote(); requestAnimationFrame(() => { const el = $(".ic-form"); if (el) el.scrollIntoView({ block: "start", behavior: "smooth" }); }); });
    $("#ic-trips").addEventListener("click", icTripAction);
    icMap();
    Main.hide();
    return;
  }
  sheet(`${serviceTabs("ic")}
    <div id="ic-trips">${icTripsHtml()}</div>
    <div class="ic-form">
      ${hasTrips ? '<h3 class="mt">Yangi safar</h3>' : '<h2>Shaharlararo safar</h2><div class="muted small">12 viloyat, Qoraqalpog\'iston va Toshkent — barcha tuman va shaharlar</div>'}
      ${icRouteCard(f)}
      <div class="muted small mt">Qachon jo'naysiz?</div>
      <div class="chips" id="ic-days">${icDayChips(f)}</div>
      <div class="field ic-time" ${f.now ? "hidden" : ""}><span class="icon">🕒</span><span class="txt"><input type="time" id="ic-time" step="900" value="${esc(f.time)}"></span></div>
      <div class="muted small mt">Necha kishi?</div>
      <div class="seg seats" id="ic-seats">${icSeatsSeg(f)}</div>
      <button class="toggle-row ${f.whole ? "on" : ""}" id="ic-whole"><span class="lr-ico">🚗</span><span class="txt"><span class="t1">Butun mashina</span>
        <span class="t2">Faqat siz uchun (oila, yuk) — boshqa yo'lovchi olinmaydi</span></span><span class="switch"></span></button>
      <div class="field"><span class="icon">📍</span><span class="txt"><input id="ic-pickup" maxlength="160" value="${esc(f.pickup_text)}" placeholder="Qayerdan olib ketish (mo'ljal, ko'cha)"></span></div>
      <div class="field"><span class="icon">🏁</span><span class="txt"><input id="ic-dest" maxlength="160" value="${esc(f.dest_text)}" placeholder="Qayerga: aniq manzil (ixtiyoriy)"></span></div>
      <div class="field"><span class="icon">💬</span><span class="txt"><input id="ic-comment" maxlength="300" value="${esc(f.comment)}" placeholder="Izoh: yuk, bolalar, konditsioner…"></span></div>
      <div id="ic-price">${icPriceHtml()}</div>
      <div class="muted small mt">🔒 Raqamingiz haydovchiga ko'rinmaydi. To'lov — naqd, haydovchiga.</div>
    </div>`);
  bindServiceTabs();
  on("ic-from", () => icOpenPicker("from"));
  on("ic-to", () => icOpenPicker("to"));
  on("ic-swap", () => { haptic(); [f.from, f.to] = [f.to, f.from]; f.price = null; icRender(); icQuote(); });
  $("#ic-days").addEventListener("click", (e) => {
    const b = e.target.closest("[data-day]");
    if (!b) return;
    haptic();
    f.now = b.dataset.day === "now";
    if (!f.now) { f.day = +b.dataset.day; f.date = ""; }
    $("#ic-days").innerHTML = icDayChips(f);
    $(".ic-time").hidden = f.now;
    icMainButton();
  });
  $("#ic-days").addEventListener("change", (e) => {
    if (e.target.id !== "ic-date" || !e.target.value) return;
    f.now = false; f.day = -1; f.date = e.target.value;
    $("#ic-days").innerHTML = icDayChips(f);
    $(".ic-time").hidden = false;
  });
  $("#ic-time").addEventListener("change", (e) => { f.time = e.target.value || f.time; });
  $("#ic-seats").addEventListener("click", (e) => {
    const b = e.target.closest("[data-seats]");
    if (!b) return;
    haptic();
    f.seats = +b.dataset.seats;
    f.price = null;
    $("#ic-seats").innerHTML = icSeatsSeg(f);
    icQuote();
  });
  on("ic-whole", () => {
    haptic();
    f.whole = !f.whole;
    f.price = null;
    $("#ic-whole").classList.toggle("on", f.whole);
    icQuote();
  });
  for (const [id, key] of [["ic-pickup", "pickup_text"], ["ic-dest", "dest_text"], ["ic-comment", "comment"]]) {
    $(`#${id}`).addEventListener("input", (e) => { f[key] = e.target.value; });
  }
  $("#ic-trips").addEventListener("click", icTripAction);
  $("#ic-price").addEventListener("click", icPriceAction);
  icMap();
  icMainButton();
}

function icPriceHtml() {
  const q = IC.quote; const f = IC.form;
  if (!f.from || !f.to) return "";
  if (!q || IC.quoteKey !== icKey(f)) return '<div class="ic-price"><div class="flex1 center muted">Narx hisoblanmoqda…</div></div>';
  const price = f.price ?? q.price;
  const step = (S.config.intercity && S.config.intercity.price_step) || 5000;
  const per = f.whole ? "butun mashina" : `${f.seats} × ${num(q.seat_price)}`;
  return `<div class="ic-price"><button class="pm" id="ic-minus" ${price - step < q.min_price ? "disabled" : ""}>−</button>
      <div class="flex1 center"><div class="price">${money(price)}</div>
      <div class="muted small">${price === q.price ? "tavsiya etilgan narx" : `tavsiya: ${num(q.price)}`} · ${per}</div></div>
      <button class="pm" id="ic-plus" ${price + step > q.max_price ? "disabled" : ""}>+</button></div>
    <div class="kv"><div><b>${km(q.distance_m)}</b><span>${q.precise ? "yo'l bo'yicha" : "taxminan"}</span></div>
      <div><b>${icDuration(q.duration_s)}</b><span>yo'lda</span></div>
      <div><b>${num(q.car_price)}</b><span>butun mashina</span></div></div>
    <div class="muted small mt">Narxni oshirsangiz, haydovchi tezroq topiladi.</div>`;
}

function icPriceAction(e) {
  const b = e.target.closest("#ic-minus, #ic-plus");
  if (!b || !IC.quote) return;
  haptic();
  const step = (S.config.intercity && S.config.intercity.price_step) || 5000;
  const cur = IC.form.price ?? IC.quote.price;
  const next = cur + (b.id === "ic-plus" ? step : -step);
  IC.form.price = Math.min(IC.quote.max_price, Math.max(IC.quote.min_price, next));
  $("#ic-price").innerHTML = icPriceHtml();
  icMainButton();
}

const icKey = (f) => `${f.from}|${f.to}|${f.whole ? "car" : f.seats}`;

function icQuote() {
  const f = IC.form;
  clearTimeout(IC.quoteTimer);
  if (!f.from || !f.to || f.from === f.to) { icMap(); icMainButton(); return; }
  const key = icKey(f);
  if (IC.quote && IC.quoteKey === key) { icMap(); icMainButton(); return; }
  const box = $("#ic-price");
  if (box) box.innerHTML = icPriceHtml();
  IC.quoteTimer = setTimeout(async () => {
    try {
      const q = await api("/api/ic/quote", { from: f.from, to: f.to, seats: f.seats, whole_car: f.whole });
      if (icKey(IC.form) !== key) return;
      IC.quote = q;
      IC.quoteKey = key;
      if (S.mode !== "ic") return;
      const el = $("#ic-price");
      if (el) el.innerHTML = icPriceHtml();
      icMap(true);
      icMainButton();
    } catch (err) { toast(err.message, true); }
  }, 150);
  icMainButton();
}

/** Xaritada: tanlangan yo'nalish (start → finish) va yo'l chizig'i; forma bo'sh bo'lsa — faol safar. */
function icMap(fit = false) {
  if (!S.map || S.mode !== "ic") return;
  const f = IC.form;
  const formShown = !icFormHidden();
  let a = formShown ? icPlace(f.from) : null; let b = formShown ? icPlace(f.to) : null;
  let car = null;
  const trip = (!a || !b) && IC.state && IC.state.trips[0];
  if (trip) {
    a = trip.pickup ? { ...icPlace(trip.from.id), lat: trip.pickup.lat, lon: trip.pickup.lon } : icPlace(trip.from.id);
    b = icPlace(trip.to.id);
    if (trip.driver && trip.driver.lat != null) car = [trip.driver.lat, trip.driver.lon, trip.driver.heading];
  }
  setPin("start", a ? [a.lat, a.lon] : null, a ? icShortName(a) : "");
  setPin("finish", b ? [b.lat, b.lon] : null, b ? icShortName(b) : "");
  if (car) setCar(car[0], car[1], car[2]); else setCar(null);
  const q = IC.quote && IC.quoteKey === icKey(f) && !trip ? IC.quote : null;
  if (a && b) drawRoute(q ? q.route : [[a.lat, a.lon], [b.lat, b.lon]]);
  else drawRoute(null);
  const pts = [a && [a.lat, a.lon], b && [b.lat, b.lon], car && [car[0], car[1]]].filter(Boolean);
  if (fit || pts.length) {
    const sig = pts.map((p) => p.join(",")).join(";");
    if (fit || sig !== IC.mapSig) { IC.mapSig = sig; if (pts.length) icFit(pts); }
  }
}

function icMainButton() {
  if (S.mode !== "ic") return;
  const f = IC.form;
  if (!f.from) return Main.set("Qayerdan — tanlang", () => icOpenPicker("from"), { progress: false });
  if (!f.to) return Main.set("Qayerga borasiz?", () => icOpenPicker("to"), { progress: false });
  if (f.from === f.to) return Main.set("Qayerga — boshqa joyni tanlang", () => icOpenPicker("to"), { progress: false });
  const q = IC.quote && IC.quoteKey === icKey(f) ? IC.quote : null;
  if (!q) return Main.set("Narx hisoblanmoqda…", () => {}, { active: false, progress: false });
  Main.set(`🛣 Buyurtma berish · ${money(f.price ?? q.price)}`, icCreate);
}

async function icCreate() {
  const f = IC.form;
  const from = icPlace(f.from);
  const body = {
    from: f.from, to: f.to, seats: f.seats, whole_car: f.whole, price: f.price ?? IC.quote.price,
    depart_at: icDepart(f), pickup_text: f.pickup_text.trim(), dest_text: f.dest_text.trim(), comment: f.comment.trim(),
  };
  // Yo'lovchi shu tumanda bo'lsa — aniq olish nuqtasi (faqat qabul qilgan haydovchiga ko'rinadi)
  if (S.location && from && dist([S.location.lat, S.location.lon], [from.lat, from.lon]) < 40000) {
    body.pickup = { lat: S.location.lat, lon: S.location.lon };
  }
  if (!f.now && new Date(body.depart_at).getTime() < Date.now() - 5 * 60000) return toast("Bu vaqt o'tib ketgan — boshqa vaqtni tanlang", true);
  try {
    await api("/api/ic/p/create", body);
    haptic("success");
    toast("✅ So'rovingiz haydovchilarga yuborildi");
    IC.form = { ...icDefaultForm(), from: f.from };
    IC.quote = null; IC.quoteKey = ""; IC.sig = ""; IC.formOpen = false;
    await icRefresh();
    icRender();
  } catch (e) { toast(e.message, true); }
}

async function icTripAction(e) {
  const star = e.target.closest("#ic-stars button");
  if (star) { IC.rate = +star.dataset.n; haptic(); $("#ic-stars").querySelectorAll("button").forEach((b, i) => b.classList.toggle("on", i < IC.rate)); return; }
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const id = +b.dataset.id; const act = b.dataset.act;
  haptic();
  if (act === "call") return openCall(`/api/ic/p/${id}/call`, {});
  if (act === "msg") return icCompose("💬 Haydovchiga xabar", (text) => api(`/api/ic/p/${id}/message`, { text }));
  try {
    if (act === "cancel") {
      if (!(await confirmBox("Shaharlararo safarni bekor qilasizmi?"))) return;
      await api(`/api/ic/p/${id}/cancel`, {});
      toast("Bekor qilindi");
    } else if (act === "rate") {
      await api(`/api/ic/p/${id}/rate`, { stars: IC.rate });
      toast("Rahmat! 🙏");
    }
    haptic("success");
  } catch (err) { toast(err.message, true); }
  IC.sig = "";
  await icRefresh();
  if (S.mode === "ic") icRender();
}

/** Xabar yozish oynasi (bot orqali yetkaziladi, raqamlar yashirin). */
function icCompose(title, send) {
  const box = $("#callbox");
  box.innerHTML = `<div class="callcard"><div class="row between"><h3>${esc(title)}</h3><button class="chip-btn" id="msg-close">✕</button></div>
    <div class="muted small">Xabar Telegram bot orqali yetkaziladi — ikkala tomonning raqami ham yashirin</div>
    <textarea id="msg-text" maxlength="500" rows="3" placeholder="Masalan: soat 8 da bozor oldida turaman"></textarea>
    <button class="btn accent" id="msg-send">Yuborish</button></div>`;
  box.hidden = false;
  const close = () => { box.hidden = true; };
  on("msg-close", close);
  box.onclick = (e) => { if (e.target === box) close(); };
  setTimeout(() => $("#msg-text") && $("#msg-text").focus(), 50);
  on("msg-send", async () => {
    const text = ($("#msg-text").value || "").trim();
    if (!text) return toast("Xabar yozing", true);
    try { await send(text); haptic("success"); toast("💬 Yuborildi"); close(); } catch (err) { toast(err.message, true); }
  });
}

// ---------------------------------------------------------------- viloyat → tuman/shahar tanlash
function icOpenPicker(field) {
  IC.pickField = field;
  const cur = icPlace(IC.form[field]);
  IC.pickRegion = cur ? cur.region : null;
  S.mode = "icpick";
  Main.hide();
  $("#search").hidden = false;
  const input = $("#search-input");
  input.value = "";
  input.placeholder = "Viloyat, tuman yoki shahar nomi";
  icRenderPicker("");
  Back.show(icBackInPicker);
}

function icBackInPicker() {
  if (IC.pickRegion && !$("#search-input").value) { IC.pickRegion = null; icRenderPicker(""); return; }
  icClosePicker();
}

function icClosePicker() {
  $("#search").hidden = true;
  const input = $("#search-input");
  input.blur();
  input.placeholder = "Manzil yoki joy nomi";
  S.mode = "ic";
  Back.show(leaveIntercity);
  icRender();
  icQuote();
}

function icPlaceRow(p) {
  const icon = p.kind === "shahar" ? "🏙" : "🏘";
  const sel = IC.form[IC.pickField] === p.id ? " ✅" : "";
  return `<button class="result" data-ic-place="${p.id}"><span class="icon">${icon}</span>
    <span class="flex1"><b>${esc(p.name)}${sel}</b><div class="muted small">${esc(p.regionName)}</div></span></button>`;
}

function icRenderPicker(q) {
  const title = IC.pickField === "from" ? "🟢 Qayerdan" : "🏁 Qayerga";
  const rows = [`<div class="ic-pick-title">${title}</div>`];
  if (q.trim().length >= 2) {
    const found = icSearch(q);
    rows.push(...found.map(icPlaceRow));
    if (!found.length) rows.push('<div class="empty">Topilmadi — viloyat nomidan boshlab ko\'ring</div>');
  } else if (IC.pickRegion) {
    const r = IC.regions.find((x) => x.id === IC.pickRegion);
    rows.push(`<button class="result" data-ic-back="1"><span class="icon">‹</span><span class="flex1"><b>Barcha viloyatlar</b></span></button>`);
    rows.push(`<div class="ic-pick-sub">${esc(r.name)} · ${r.places.length} ta tuman va shahar</div>`);
    rows.push(...r.places.map((p) => icPlaceRow(icPlace(p.id))));
  } else {
    if (IC.pickField === "from" && S.location) {
      const near = icNearest(S.location.lat, S.location.lon);
      if (near) {
        rows.push(`<button class="result" data-ic-place="${near.id}"><span class="icon">📍</span>
          <span class="flex1"><b>Joylashuvim bo'yicha</b><div class="muted small">${esc(near.label)}</div></span></button>`);
      }
    }
    for (const r of IC.regions) {
      rows.push(`<button class="result" data-ic-region="${r.id}"><span class="icon">🗺</span>
        <span class="flex1"><b>${esc(r.name)}</b><div class="muted small">${r.places.length} ta tuman va shahar</div></span><span class="chev">›</span></button>`);
    }
  }
  $("#search-results").innerHTML = rows.join("");
  $("#search-results").scrollTop = 0;
}

function icInitPicker() {
  $("#search-input").addEventListener("input", (e) => { if (S.mode === "icpick") icRenderPicker(e.target.value); });
  $("#search-results").addEventListener("click", (e) => {
    if (S.mode !== "icpick") return;
    const b = e.target.closest("button.result");
    if (!b) return;
    haptic();
    if (b.dataset.icRegion) { IC.pickRegion = b.dataset.icRegion; $("#search-input").value = ""; return icRenderPicker(""); }
    if (b.dataset.icBack) { IC.pickRegion = null; return icRenderPicker(""); }
    if (b.dataset.icPlace) {
      const other = IC.pickField === "from" ? IC.form.to : IC.form.from;
      if (other === b.dataset.icPlace) return toast("Qayerdan va Qayerga bir xil bo'lmasin", true);
      IC.form[IC.pickField] = b.dataset.icPlace;
      IC.form.price = null;
      icClosePicker();
      if (IC.pickField === "from" && !IC.form.to) setTimeout(() => icOpenPicker("to"), 200);
    }
  });
}

// ====================================================================== HAYDOVCHI
function driverTabs(active) {
  const n = IC.dstate ? IC.dstate.trips.length : 0;
  return `<div class="seg" id="drv-tabs"><button class="${active === "city" ? "on" : ""}" data-dtab="city">🚕 Shahar<span class="long"> ichida</span></button>`
    + `<button class="${active === "ic" ? "on" : ""}" data-dtab="ic">🛣 Shaharlararo${n ? ` <span class="seg-badge">${n}</span>` : ""}</button></div>`;
}
function bindDriverTabs() {
  const el = $("#drv-tabs");
  if (!el) return;
  el.addEventListener("click", async (e) => {
    const b = e.target.closest("[data-dtab]");
    if (!b || b.dataset.dtab === S.dtab) return;
    haptic();
    S.dtab = b.dataset.dtab;
    IC.dsig = "";
    if (S.dtab === "ic") { await icLoad().catch(() => toast("Hududlar yuklanmadi", true)); await icDriverFetch(true); }
    if (S.dstate) renderDriver(S.dstate);
  });
}

/** Haydovchi holati (so'rovlar va safarlarim): har 5 s da yangilanadi. */
async function icDriverFetch(force = false) {
  if (!force && Date.now() - IC.dAt < 4500) return;
  IC.dAt = Date.now();
  try {
    if (IC.region === undefined) { // birinchi marta: «🔔 Xabarlar» hududi bo'yicha
      const st = await api("/api/ic/d/state");
      IC.region = st.region || "";
      if (!IC.region) { IC.dstate = st; return; }
    }
    IC.dstate = await api(`/api/ic/d/state${IC.region ? `?region=${encodeURIComponent(IC.region)}` : ""}`);
  } catch { /* tarmoq */ }
}

function icRegionChips() {
  const chips = [`<button class="chip ${!IC.region ? "home" : ""}" data-region="">Hammasi</button>`];
  for (const r of IC.regions) chips.push(`<button class="chip ${IC.region === r.id ? "home" : ""}" data-region="${r.id}">${esc(r.short)}</button>`);
  return chips.join("");
}

function icDriverTripCard(t) {
  const [cls, text] = IC_STATUS[t.status] || ["off", t.status];
  const near = t.to_gap_m != null && t.to_gap_m <= t.finish_radius_m;
  const lines = [
    t.pickup_text ? `<div class="ic-line">📍 ${esc(t.pickup_text)}</div>` : "",
    t.dest_text ? `<div class="ic-line">🏁 ${esc(t.dest_text)}</div>` : "",
    t.comment ? `<div class="ic-line">💬 ${esc(t.comment)}</div>` : "",
  ].join("");
  let main = "";
  if (t.status === "accepted") {
    main = `<button class="btn green mt" data-act="start" data-id="${t.id}">🚀 Yo'lga chiqdik</button>
      <button class="btn red mt" data-act="cancel" data-id="${t.id}">Voz kechish</button>`;
  } else if (t.status === "in_progress") {
    const left = t.to_gap_m != null ? Math.max(0, t.to_gap_m - t.finish_radius_m) : null;
    main = near
      ? `<button class="btn green mt" data-act="finish" data-id="${t.id}">🏁 Yetib keldik</button>`
      : `<button class="btn mt" data-act="finish" data-id="${t.id}">🏁 Manzilgacha ${left != null ? `~${km(left)}` : "—"}</button>`;
  }
  return `<div class="ic-card">
    <div class="row between"><span class="ic-status ${cls}">${text}</span><span class="muted small">#${t.id}</span></div>
    <div class="ic-route">${esc(t.from.label)} → ${esc(t.to.label)}</div>
    <div class="ic-sub">🕒 ${esc(t.when)} · ${icSeatsText(t)}${t.distance_m ? ` · 📏 ${km(t.distance_m)}` : ""}</div>${lines}
    <div class="row between mt"><div class="price sm">${money(t.price)}</div><span class="muted small">yo'lovchidan naqd</span></div>
    <div class="btns three"><button class="btn" data-act="nav" data-id="${t.id}">🧭 ${t.status === "in_progress" ? "Manzil" : "Olish"}</button>
      <button class="btn" data-act="call" data-id="${t.id}">📞 Aloqa</button><button class="btn" data-act="msg" data-id="${t.id}">💬 Xabar</button></div>
    ${main}</div>`;
}

function icRequestCard(t) {
  const lines = [
    t.pickup_text ? `<div class="ic-line">📍 ${esc(t.pickup_text)}</div>` : "",
    t.dest_text ? `<div class="ic-line">🏁 ${esc(t.dest_text)}</div>` : "",
    t.comment ? `<div class="ic-line">💬 ${esc(t.comment)}</div>` : "",
  ].join("");
  return `<div class="ic-card${t.fits ? "" : " dim"}">
    <div class="ic-route">${esc(t.from.label)} → ${esc(t.to.label)}</div>
    <div class="ic-sub">🕒 ${esc(t.when)} · ${icSeatsText(t)}${t.distance_m ? ` · 📏 ${km(t.distance_m)}` : ""}</div>${lines}
    <div class="row between mt"><div class="price sm">${money(t.price)}</div>
      ${t.fits ? `<button class="btn small green" data-act="accept" data-id="${t.id}">✅ Qabul qilish</button>`
        : '<span class="muted small">mashinaga sig\'maydi</span>'}</div></div>`;
}

function renderDriverIC(st, d) {
  const first = S.mode !== "dic";
  const ic = IC.dstate;
  if (first) { S.layers.markers.clearLayers(); clearPins(); drawRoute(null); S.car = null; showPassengerLive(null); }
  S.mode = "dic";
  icMode(true);
  Main.hide();
  Second.hide();
  const sig = JSON.stringify([ic, IC.region, d.balance]);
  if (!first && sig === IC.dsig) return;
  IC.dsig = sig;
  if (!ic) {
    sheet(`${driverTabs("ic")}<div class="searching-line"><i></i></div>`);
    bindDriverTabs();
    return;
  }
  const region = IC.regions.find((r) => r.id === ic.region);
  const filter = IC.regions.find((r) => r.id === IC.region);
  let alert;
  if (filter && ic.region === filter.id) alert = `🔔 ${esc(filter.short)} so'rovlari haqida xabar olasiz · <u>o'chirish</u>`;
  else if (filter) alert = `🔕 ${esc(filter.short)} bo'yicha yangi so'rovlar haqida botda xabar olish`;
  else alert = region ? `🔔 Xabarlar: ${esc(region.short)} (filtrda hududni tanlab o'zgartiring)` : "🔕 Xabar olish uchun hududni tanlang";
  const low = d.balance < S.config.min_driver_balance;
  sheet(`${driverTabs("ic")}
    ${low ? `<div class="warn">💳 Balans yetarli emas (${money(d.balance)}) — so'rov qabul qilish uchun to'ldiring.</div>` : ""}
    <div id="dic-trips">${ic.trips.length ? `<h3>Safarlarim</h3>${ic.trips.map(icDriverTripCard).join("")}` : ""}</div>
    <div class="row between mt"><h3>So'rovlar</h3><span class="muted small">bo'sh o'rin: ${ic.seats_left} · xizmat haqi ${ic.config.commission_percent}%</span></div>
    <div class="chips" id="dic-regions">${icRegionChips()}</div>
    <button class="link-row" id="dic-alert"><span class="txt"><span class="t2">${alert}</span></span></button>
    <div id="dic-reqs">${ic.requests.length ? ic.requests.map(icRequestCard).join("")
      : '<div class="empty">Hozircha so\'rov yo\'q.<br>Yangi so\'rov chiqsa botda xabar beramiz 🔔</div>'}</div>`);
  bindDriverTabs();
  const sel = $("#dic-regions .chip.home");
  if (sel) $("#dic-regions").scrollLeft = Math.max(0, sel.offsetLeft - 60);
  $("#dic-regions").addEventListener("click", async (e) => {
    const b = e.target.closest("[data-region]");
    if (!b) return;
    haptic();
    IC.region = b.dataset.region;
    await icDriverFetch(true);
    renderDriverIC(st, d);
  });
  on("dic-alert", async () => {
    const target = IC.region && ic.region !== IC.region ? IC.region : (IC.region && ic.region === IC.region ? null : undefined);
    if (target === undefined) return toast("Avval yuqoridan hududni tanlang");
    try {
      await api("/api/ic/d/region", { region: target });
      toast(target ? "🔔 Yangi so'rovlar haqida botda xabar olasiz" : "🔕 Xabarlar o'chirildi");
      haptic("success");
    } catch (err) { toast(err.message, true); }
    await icDriverFetch(true);
    renderDriverIC(st, d);
  });
  $("#dic-trips").addEventListener("click", (e) => icDriverAction(e, d));
  $("#dic-reqs").addEventListener("click", (e) => icDriverAction(e, d));
  icDriverMap(ic, first);
}

function icDriverMap(ic, fit) {
  const t = ic.trips.find((x) => x.status === "in_progress") || ic.trips[0];
  if (!t) { clearPins(); drawRoute(null); IC.dmapSig = ""; return; }
  const a = t.pickup ? [t.pickup.lat, t.pickup.lon] : [t.from.lat, t.from.lon];
  const b = [t.to.lat, t.to.lon];
  setPin("start", t.status === "in_progress" ? null : a, t.status === "in_progress" ? "" : "🙋 Yo'lovchi");
  setPin("finish", b, icShortName(icPlace(t.to.id)) || "Manzil");
  const me = S.location ? [S.location.lat, S.location.lon] : null;
  const sig = `${t.id}:${t.status}`; // yangi safar qabul qilindi yoki yo'lga chiqildi — xarita moslanadi
  if (fit || sig !== IC.dmapSig) { IC.dmapSig = sig; icFit([me, t.status === "in_progress" ? null : a, b]); }
}

async function icDriverAction(e, d) {
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const id = +b.dataset.id; const act = b.dataset.act;
  const ic = IC.dstate || { trips: [], requests: [] };
  const t = ic.trips.find((x) => x.id === id) || ic.requests.find((x) => x.id === id);
  haptic();
  if (act === "call") return openCall(`/api/ic/d/${id}/call`, {});
  if (act === "msg") return icCompose("💬 Yo'lovchiga xabar", (text) => api(`/api/ic/d/${id}/message`, { text }));
  if (act === "nav" && t) {
    const target = t.status === "in_progress" ? [t.to.lat, t.to.lon] : t.pickup ? [t.pickup.lat, t.pickup.lon] : [t.from.lat, t.from.lon];
    return openLink(navUrl(d.navigator, target[0], target[1]));
  }
  try {
    if (act === "accept") {
      if (!(await confirmBox(`${t.from.label} → ${t.to.label}\n${t.when} · ${money(t.price)}\nQabul qilasizmi?`))) return;
      await api(`/api/ic/d/${id}/accept`, {});
      toast("✅ Qabul qilindi — yo'lovchiga xabar berildi");
    } else if (act === "start") {
      // Navigator foydalanuvchi bosgan zahoti ochiladi (Telegram faqat shunda ruxsat beradi)
      if (t) openLink(navUrl(d.navigator, t.to.lat, t.to.lon));
      await api(`/api/ic/d/${id}/start`, {});
      toast("🚀 Oq yo'l! Shahar buyurtmalari safar tugaguncha kelmaydi");
    } else if (act === "finish") {
      const r = await api(`/api/ic/d/${id}/finish`, {});
      toast(r.message || "🏁 Safar yakunlandi");
    } else if (act === "cancel") {
      if (!(await confirmBox("Safardan voz kechasizmi? So'rov boshqa haydovchilarga qaytadi."))) return;
      await api(`/api/ic/d/${id}/cancel`, {});
      toast("So'rov boshqa haydovchilarga qaytarildi");
    }
    haptic("success");
  } catch (err) { toast(err.message, true); }
  await icDriverFetch(true);
  IC.dsig = "";
  if (S.dstate && S.dtab === "ic") renderDriver(S.dstate);
}
