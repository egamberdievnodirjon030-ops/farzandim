/* Video nazorati.
   Birinchi ko'rish: oldinga o'tkazib bo'lmaydi, orqaga qaytarish mumkin, tezlik cheklangan,
   boshqa oynaga o'tilsa video to'xtaydi. To'liq ko'rilgach barcha cheklovlar olinadi va
   talabaning videoga qaytishlari yozib boriladi.

   const g = VideoGate(videoEl, { state, maxRate, onChange, onBlock, onDone, onLog });
   state - saqlash uchun oddiy obyekt:
     max, watched, done, blocked   birinchi ko'rish
     heat[s]    s-soniya to'liq ko'rilgandan keyin yana necha marta ko'rilgan
     sec        qayta ko'rishga ketgan video vaqti (soniya)
     fwd, back, again, parts   oldinga / orqaga o'tkazish, tugagach boshidan qo'yish, ko'rilgan bo'laklar soni
     log        [{ at, k: "jump"|"again", a, b }] yoki [{ at, k: "part", a, b, r }]  (a, b soniyada; r tezlik) */
function VideoGate(v, o) {
  const zero = () => ({ max: 0, watched: 0, done: false, blocked: 0, heat: [], sec: 0, fwd: 0, back: 0, again: 0, parts: 0, log: [] });
  const s = Object.assign(zero(), o.state);
  const cb = (n, a) => o[n] && o[n](a);
  const LOG = 500, SETTLE = 400;
  let last = null, lastBlock = 0, bin = -1, part = null, jump = null, silent = false;

  function finish() {
    if (s.done) return;
    s.done = true;
    last = null;
    if (isFinite(v.duration)) s.max = v.duration;
    cb("onDone");
    cb("onChange");
  }
  function block(kind) {
    if (Date.now() - lastBlock > 800) { s.blocked++; lastBlock = Date.now(); cb("onBlock", kind); }
  }

  /* --- to'liq ko'rilgandan keyingi harakatlar --- */
  function add(x) { s.log.push(x); if (s.log.length > LOG) s.log.shift(); cb("onLog"); cb("onChange"); }
  function closePart() {
    const p = part;
    part = null;
    if (p && p.b - p.a >= 1) { s.parts++; add({ at: p.at, k: "part", a: p.a, b: p.b, r: p.r }); }
  }
  function endJump() {            // surish davomidagi ko'p "seeking" bitta o'tkazish hisoblanadi
    if (!jump) return;
    clearTimeout(jump.t);
    const { a, b, at } = jump;
    jump = null; bin = -1; last = b;
    if (a >= v.duration - 0.5 && b < 0.5) { s.again++; add({ at, k: "again", a, b }); }
    else if (Math.abs(b - a) >= 1) { s[b > a ? "fwd" : "back"]++; add({ at, k: "jump", a, b }); }
  }
  function review(from, to) {
    if (!part) part = { at: Date.now(), a: from, b: from, r: v.playbackRate };
    part.b = to;
    part.r = Math.max(part.r, v.playbackRate);
    s.sec += to - from;
    const end = Math.min(Math.floor(to), Math.ceil(v.duration) - 1);
    for (let i = Math.floor(from); i <= end; i++) if (i !== bin) { s.heat[i] = (s.heat[i] || 0) + 1; bin = i; }
  }

  v.addEventListener("timeupdate", () => {
    const t = v.currentTime;
    if (jump || v.seeking) return cb("onChange");
    const from = last, d = from == null ? 0 : t - from;
    last = t;
    if (d > 0 && d < 3) {
      if (s.done) review(from, t);
      else if (d < 2 && t <= s.max + 2) { s.watched += d; s.max = Math.max(s.max, t); }
    }
    cb("onChange");
  });
  v.addEventListener("seeking", () => {
    if (silent) { silent = false; last = v.currentTime; return; }
    if (s.done) {
      if (!jump) { jump = { a: last == null ? v.currentTime : last, at: Date.now() }; closePart(); }
      jump.b = v.currentTime;
      clearTimeout(jump.t);
      jump.t = setTimeout(endJump, SETTLE);
      return;
    }
    if (v.currentTime > s.max + 0.3) { v.currentTime = s.max; block("seek"); }
    last = null;
  });
  v.addEventListener("ratechange", () => {
    const m = o.maxRate || 1;
    if (!s.done && v.playbackRate > m) { v.playbackRate = m; block("rate"); }
  });
  v.addEventListener("ended", () => {
    if (s.done) { last = v.currentTime; closePart(); }
    else if (s.max >= v.duration - 1.5) { finish(); last = v.currentTime; }
  });
  v.addEventListener("pause", () => { if (!jump) closePart(); });
  v.addEventListener("play", () => { if (!jump && !v.seeking) last = v.currentTime; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && !s.done && !v.paused) { v.pause(); cb("onBlock", "hidden"); }
  });

  return {
    state: s,
    finish,
    flush() { endJump(); closePart(); },
    seek(t) { v.currentTime = Math.max(0, Math.min(v.duration || 0, t)); },
    restore(t) { silent = true; v.currentTime = t; },      // sahifa ochilganda joyini tiklash, o'tkazish hisoblanmaydi
    // Necha marta to'liq qayta ko'rilgan: eng kam ko'rilgan soniya bo'yicha (oxirgi soniya hisobga olinmaydi)
    fullAgain(heat = s.heat, D = v.duration) {
      const n = Math.floor(D || 0) - 1;
      if (n < 1) return 0;
      let m = Infinity;
      for (let i = 0; i < n; i++) m = Math.min(m, heat[i] || 0);
      return m;
    },
    // Eng ko'p qaytilgan joylar: ketma-ket, bir xil ko'p ko'rilgan soniyalar
    top(k, heat = s.heat) {
      const r = [];
      for (let i = 0; i < heat.length; i++) {
        const n = heat[i] || 0, p = r[r.length - 1];
        if (!n) continue;
        if (p && p.n === n && p.b === i) p.b = i + 1; else r.push({ a: i, b: i + 1, n });
      }
      return r.filter(x => x.b - x.a >= 2).sort((x, y) => y.n - x.n || (y.b - y.a) - (x.b - x.a)).slice(0, k);
    },
    reset() {
      if (jump) clearTimeout(jump.t);
      jump = part = last = null; bin = -1;
      Object.assign(s, zero());
      v.pause(); v.playbackRate = 1; v.currentTime = 0;
    }
  };
}
