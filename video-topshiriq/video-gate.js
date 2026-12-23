/* Video nazorati.
   Birinchi ko'rish: oldinga o'tkazib bo'lmaydi, orqaga qaytarish mumkin, tezlik cheklangan,
   boshqa oynaga o'tilsa video to'xtaydi. To'liq ko'rilgach barcha cheklovlar olinadi.

   const g = VideoGate(videoEl, { state, maxRate, onChange, onBlock, onDone });
   state: { max, watched, done, blocked, reviews }  - saqlash uchun oddiy obyekt */
function VideoGate(v, o) {
  const s = Object.assign({ max: 0, watched: 0, done: false, blocked: 0, reviews: 0 }, o.state);
  const cb = (n, a) => o[n] && o[n](a);
  let last = null, lastBlock = 0;

  function finish() {
    if (s.done) return;
    s.done = true;
    if (isFinite(v.duration)) s.max = v.duration;
    cb("onDone");
    cb("onChange");
  }
  function block(kind) {
    if (Date.now() - lastBlock > 800) { s.blocked++; lastBlock = Date.now(); cb("onBlock", kind); }
  }

  v.addEventListener("timeupdate", () => {
    const t = v.currentTime, d = last == null ? 0 : t - last;
    last = t;
    if (!s.done && !v.seeking && d > 0 && d < 2 && t <= s.max + 2) {
      s.watched += d;
      s.max = Math.max(s.max, t);
    }
    cb("onChange");
  });
  v.addEventListener("seeking", () => {
    if (!s.done && v.currentTime > s.max + 0.3) { v.currentTime = s.max; block("seek"); }
    last = null;
  });
  v.addEventListener("ratechange", () => {
    const m = o.maxRate || 1;
    if (!s.done && v.playbackRate > m) { v.playbackRate = m; block("rate"); }
  });
  v.addEventListener("ended", () => {
    if (s.max >= v.duration - 1.5) finish();
  });
  v.addEventListener("play", () => { last = v.currentTime; if (s.done) s.reviews++; });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && !s.done && !v.paused) { v.pause(); cb("onBlock", "hidden"); }
  });

  return {
    state: s,
    finish,
    seek(t) { v.currentTime = Math.max(0, Math.min(v.duration || 0, t)); },
    reset() { Object.assign(s, { max: 0, watched: 0, done: false, blocked: 0, reviews: 0 }); last = null; v.pause(); v.playbackRate = 1; v.currentTime = 0; }
  };
}
