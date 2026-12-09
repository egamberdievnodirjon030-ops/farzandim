// O'yin va imtihon: savollar birma-bir, yuraklar, combo, XP, natija ekrani.
import {
  api, post, h, mount, clear, go, toast, errToast, confirmBox, sound, confetti, setBeforeLeave, starsText,
} from "./core.js";

const LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H"];
const PAIR_COLORS = ["#6c4cf1", "#ff8a3d", "#1fb5a8", "#ef5da8", "#22b35e", "#f2a900", "#3d8bfd", "#e5484d", "#8b5cf6", "#0ea5e9", "#84cc16", "#f43f5e"];
const PRAISE = ["Barakalla!", "Zo'r!", "Ajoyib!", "To'g'ri!", "Super!", "Qoyil!", "Aql bovar qilmaydi!"];
const pick = (arr) => arr[(Math.random() * arr.length) | 0];

// =================================================================== topshiriq kiritish maydonlari
// Har biri: { el, answer(), answered(), lock(), showResult(result) }
export function taskInput(task, { onChange = () => {}, answer = null, onSubmit = () => {} } = {}) {
  const make = INPUTS[task.type] || INPUTS.short;
  return make(task, answer, () => { onChange(); }, onSubmit);
}

const INPUTS = {
  single(task, prev, changed) {
    let choice = prev?.choice || null;
    const btns = task.options.map((o, i) => {
      const b = h("button.opt" + (o.id === choice ? ".on" : ""), { type: "button" }, h("span.k", LETTERS[i]), h("span.grow", o.text));
      b.onclick = () => { if (b.disabled) return; choice = o.id; btns.forEach((x) => x.classList.toggle("on", x === b)); sound.tap(); changed(); };
      b.dataset.id = o.id;
      return b;
    });
    const long = task.options.some((o) => o.text.length > 28);
    return {
      el: h("div.opts" + (long ? ".one" : ""), btns),
      answer: () => ({ choice }), answered: () => !!choice,
      lock: () => btns.forEach((b) => (b.disabled = true)),
      key(k) { const i = Number(k) - 1; if (btns[i]) btns[i].click(); },
      showResult(r) {
        btns.forEach((b) => { b.disabled = true; if (b.dataset.id === r.solution?.correct) b.classList.add("good"); else if (b.dataset.id === choice) b.classList.add("bad"); });
      },
    };
  },
  multiple(task, prev, changed) {
    const chosen = new Set(prev?.choices || []);
    const btns = task.options.map((o, i) => {
      const b = h("button.opt" + (chosen.has(o.id) ? ".on" : ""), { type: "button" }, h("span.k", LETTERS[i]), h("span.grow", o.text));
      b.dataset.id = o.id;
      b.onclick = () => { if (b.disabled) return; chosen.has(o.id) ? chosen.delete(o.id) : chosen.add(o.id); b.classList.toggle("on"); sound.tap(); changed(); };
      return b;
    });
    return {
      el: h("div", h("div.hint-line", `${task.need || "Bir nechta"} ta javobni tanlang`), h("div.opts", btns)),
      answer: () => ({ choices: [...chosen] }), answered: () => chosen.size > 0,
      lock: () => btns.forEach((b) => (b.disabled = true)),
      key(k) { const i = Number(k) - 1; if (btns[i]) btns[i].click(); },
      showResult(r) {
        const right = new Set(r.solution?.correct || []);
        btns.forEach((b) => { b.disabled = true; if (right.has(b.dataset.id)) b.classList.add("good"); else if (chosen.has(b.dataset.id)) b.classList.add("bad"); });
      },
    };
  },
  true_false(task, prev, changed) {
    let value = typeof prev?.value === "boolean" ? prev.value : null;
    const mk = (v, e, t) => {
      const b = h("button.opt" + (value === v ? ".on" : ""), { type: "button" }, h("span.e", e), t);
      b.onclick = () => { if (b.disabled) return; value = v; yes.classList.toggle("on", v); no.classList.toggle("on", !v); sound.tap(); changed(); };
      return b;
    };
    const yes = mk(true, "👍", "To'g'ri"); const no = mk(false, "👎", "Noto'g'ri");
    return {
      el: h("div.tf", yes, no), answer: () => ({ value }), answered: () => value !== null,
      lock: () => { yes.disabled = no.disabled = true; },
      key(k) { if (k === "1") yes.click(); if (k === "2") no.click(); },
      showResult(r) {
        yes.disabled = no.disabled = true;
        const good = r.solution?.correct ? yes : no; good.classList.add("good");
        if (value !== null && value !== r.solution?.correct) (value ? yes : no).classList.add("bad");
      },
    };
  },
  short(task, prev, changed, submit) {
    const inp = h("input", { type: "text", value: prev?.text || "", placeholder: task.numeric ? "?" : (task.placeholder || "Javob"), autocomplete: "off", autocapitalize: "off", spellcheck: false, inputMode: task.numeric ? "decimal" : "text", enterKeyHint: "done" });
    inp.addEventListener("input", changed);
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); submit(); } });
    const wrap = h("div", h("div.answer-input", inp, task.unit ? h("span.unit", task.unit) : null));
    let pad = null;
    if (task.numeric) {
      const keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", ",", "0", "⌫"];
      pad = h("div.keypad", keys.map((k) => h("button", { type: "button", onclick: () => {
        if (inp.disabled) return;
        inp.value = k === "⌫" ? inp.value.slice(0, -1) : inp.value + k; sound.tap(); changed();
      } }, k)));
      wrap.append(pad);
    }
    setTimeout(() => { if (!matchMedia("(pointer: coarse)").matches) inp.focus(); }, 50);
    return {
      el: wrap, answer: () => ({ text: inp.value.trim() }), answered: () => inp.value.trim() !== "",
      lock: () => { inp.disabled = true; pad?.querySelectorAll("button").forEach((b) => (b.disabled = true)); },
      ownsKeys: true,
      showResult(r) {
        inp.disabled = true; pad?.remove();
        inp.style.borderColor = r.correct ? "var(--green)" : "var(--red)";
        inp.style.background = r.correct ? "#e6f9ee" : "#ffecee";
      },
    };
  },
  fill_gaps(task, prev, changed) {
    const n = task.segments.filter((s) => "gap" in s).length;
    const vals = Array.from({ length: n }, (_, i) => (prev?.gaps || [])[i] || "");
    const slots = [];
    let locked = false;
    if (task.mode === "input") {
      const line = h("div.gaps-text", task.segments.map((s) => {
        if (!("gap" in s)) return s.t;
        const inp = h("input.gap", { value: vals[s.gap], autocomplete: "off", spellcheck: false });
        inp.oninput = () => { vals[s.gap] = inp.value; changed(); };
        slots[s.gap] = inp; return inp;
      }));
      return {
        el: line, answer: () => ({ gaps: vals.map((v) => v.trim()) }), answered: () => vals.some((v) => v.trim()),
        lock: () => slots.forEach((s) => (s.disabled = true)), ownsKeys: true,
        showResult(r) { const f = r.detail?.gaps || []; slots.forEach((s, i) => { s.disabled = true; s.classList.add(f[i] ? "good" : "bad"); if (!f[i] && r.solution?.gaps) s.value = `${s.value || "…"} → ${r.solution.gaps[i]}`; }); },
      };
    }
    // so'zlar banki: so'zni bosing → keyingi bo'sh joyga tushadi; to'ldirilgan joyni bosing → qaytadi
    const bankWords = task.bank.map((w, i) => ({ w, i, used: -1 }));
    for (let g = 0; g < n; g++) { const bw = bankWords.find((b) => b.used < 0 && b.w === vals[g]); if (bw) bw.used = g; else vals[g] = ""; }
    const chips = bankWords.map((bw) => {
      const c = h("button.word", { type: "button" }, bw.w);
      c.onclick = () => {
        if (locked || bw.used >= 0) return;
        const g = vals.findIndex((v) => !v); if (g < 0) return;
        vals[g] = bw.w; bw.used = g; sound.tap(); paint(); changed();
      };
      return c;
    });
    const line = h("div.gaps-text", task.segments.map((s) => {
      if (!("gap" in s)) return s.t;
      const slot = h("span.gap", { role: "button", tabindex: 0 });
      slot.onclick = () => {
        if (locked || !vals[s.gap]) return;
        const bw = bankWords.find((b) => b.used === s.gap); if (bw) bw.used = -1;
        vals[s.gap] = ""; sound.tap(); paint(); changed();
      };
      slots[s.gap] = slot; return slot;
    }));
    function paint() {
      const next = vals.findIndex((v) => !v);
      slots.forEach((s, i) => { s.textContent = vals[i] || " "; s.classList.toggle("filled", !!vals[i]); s.classList.toggle("next", i === next && !locked); });
      chips.forEach((c, i) => c.classList.toggle("used", bankWords[i].used >= 0));
    }
    paint();
    return {
      el: h("div", line, h("div.bank", chips)),
      answer: () => ({ gaps: [...vals] }), answered: () => vals.some(Boolean),
      lock: () => { locked = true; paint(); },
      showResult(r) {
        locked = true; paint();
        const f = r.detail?.gaps || [];
        slots.forEach((s, i) => { s.classList.remove("next"); s.classList.add(f[i] ? "good" : "bad"); if (!f[i] && r.solution?.gaps) s.textContent = r.solution.gaps[i]; });
      },
    };
  },
  matching(task, prev, changed) {
    const pairs = { ...(prev?.pairs || {}) }; // chap → o'ng
    let sel = null; let locked = false;
    const colorOf = {}; let ci = 0;
    const L = {}; const R = {};
    const leftBtns = task.lefts.map((l) => { const b = h("button.opt", { type: "button" }, l.text); b.onclick = () => clickLeft(l.id); L[l.id] = b; return b; });
    const rightBtns = task.rights.map((r) => { const b = h("button.opt", { type: "button" }, r.text); b.onclick = () => clickRight(r.id); R[r.id] = b; return b; });
    function clickLeft(id) {
      if (locked) return;
      if (pairs[id]) { delete pairs[id]; sel = null; changed(); } else sel = sel === id ? null : id;
      sound.tap(); paint();
    }
    function clickRight(id) {
      if (locked) return;
      const owner = Object.keys(pairs).find((k) => pairs[k] === id);
      if (owner) { delete pairs[owner]; if (!sel) { sound.tap(); paint(); changed(); return; } }
      if (!sel) { toast("Avval chap ustundan birini tanlang 👈"); return; }
      pairs[sel] = id; sel = null; sound.tap(); paint(); changed();
    }
    function paint() {
      for (const b of [...leftBtns, ...rightBtns]) { b.classList.remove("sel", "paired"); b.querySelector(".tag")?.remove(); b.style.removeProperty("--pc"); }
      let n = 0;
      for (const [l, r] of Object.entries(pairs)) {
        if (!colorOf[l]) colorOf[l] = PAIR_COLORS[ci++ % PAIR_COLORS.length];
        n++;
        for (const b of [L[l], R[r]]) { if (!b) continue; b.classList.add("paired"); b.style.setProperty("--pc", colorOf[l]); b.append(h("span.tag", String(n))); }
      }
      if (sel && L[sel]) L[sel].classList.add("sel");
    }
    paint();
    return {
      el: h("div", h("div.hint-line", "Chapdagini, keyin unga mos o'ngdagini bosing"), h("div.match", h("div.col", leftBtns), h("div.col", rightBtns))),
      answer: () => ({ pairs: { ...pairs } }), answered: () => Object.keys(pairs).length > 0,
      lock: () => { locked = true; },
      showResult(r) {
        locked = true;
        const flags = r.detail?.pairs || {};
        for (const [l, b] of Object.entries(L)) { b.disabled = true; b.classList.add(flags[l] ? "good" : "bad"); }
        for (const [l, rid] of Object.entries(pairs)) { if (R[rid]) R[rid].classList.add(flags[l] ? "good" : "bad"); }
        Object.values(R).forEach((b) => (b.disabled = true));
      },
    };
  },
  word_order(task, prev, changed) {
    const order = [...(prev?.tokens || [])].filter((id) => task.tokens.some((t) => t.id === id));
    let locked = false;
    const line = h("div.order-line");
    const pool = h("div.bank");
    const chips = {};
    for (const t of task.tokens) {
      const c = h("button.word", { type: "button" }, t.text);
      c.onclick = () => { if (locked) return; const i = order.indexOf(t.id); if (i >= 0) order.splice(i, 1); else order.push(t.id); sound.tap(); paint(); changed(); };
      chips[t.id] = c;
    }
    function paint() {
      clear(line, order.map((id) => chips[id]));
      clear(pool, task.tokens.map((t) => (order.includes(t.id) ? h("span.word.ghost", t.text) : chips[t.id])));
    }
    paint();
    return {
      el: h("div", h("div.hint-line", "So'zlarni to'g'ri tartibda bosing"), line, pool),
      answer: () => ({ tokens: [...order] }), answered: () => order.length > 0,
      lock: () => { locked = true; },
      showResult(r) { locked = true; line.classList.add(r.correct ? "good" : "bad"); Object.values(chips).forEach((c) => (c.disabled = true)); },
    };
  },
};

export function describeAnswer(task, a) {
  if (!a) return "—";
  switch (task.type) {
    case "single": return task.options.find((o) => o.id === a.choice)?.text || "—";
    case "multiple": return task.options.filter((o) => (a.choices || []).includes(o.id)).map((o) => o.text).join(", ") || "—";
    case "true_false": return a.value === true ? "To'g'ri" : a.value === false ? "Noto'g'ri" : "—";
    case "short": return a.text || "—";
    case "fill_gaps": return (a.gaps || []).map((g) => g || "…").join(", ") || "—";
    case "matching": return Object.entries(a.pairs || {}).map(([l, r]) => `${task.lefts.find((x) => x.id === l)?.text || "?"} → ${task.rights.find((x) => x.id === r)?.text || "?"}`).join("; ") || "—";
    case "word_order": return (a.tokens || []).map((id) => task.tokens.find((t) => t.id === id)?.text || "").join(" ") || "—";
    default: return "—";
  }
}

const LEVEL = { 1: ["🟢", "Oson", 10], 2: ["🟡", "O'rtacha", 15], 3: ["🔴", "Qiyin", 20] };

function questionView(task, inputEl, tools = null, withXp = false) {
  const lv = LEVEL[task.level];
  return h("div",
    h("div.q-head", h("div.q-label", task.label),
      lv ? h(`span.lvl.l${task.level}`, { title: "Qiyinlik" }, `${lv[0]} ${lv[1]}`, withXp ? h("small", ` · +${task.hint ? Math.floor(lv[2] / 2) : lv[2]} XP`) : null) : null,
      h("div.grow"), tools),
    h("div.q-title" + ((task.title || "").length > 110 ? ".long" : ""), task.title),
    task.media?.kind === "image" ? h("div.q-media", h("img", { src: task.media.url, alt: "Savol rasmi" })) : null,
    task.media?.kind === "audio" ? h("audio", { src: task.media.url, controls: true, style: { width: "100%", marginBottom: "16px" } }) : null,
    task.hint ? h("div.hint-box", h("b", "💡 Yordam: "), task.hint) : null,
    inputEl);
}

// =================================================================== kirish nuqtasi: #/play/:id
export async function playRoute({ id }, alive) {
  const data = await api(`attempts/${id}`);
  if (!alive()) return;
  if (data.attempt.status !== "in_progress") return showResult(data, null);
  if (data.attempt.mode === "exam") return runExam(data);
  return runGame(data);
}

// =================================================================== O'YIN rejimi
function runGame(data) {
  const a = data.attempt;
  const tasks = data.tasks;
  const color = data.course.color || "#6c4cf1";
  let idx = tasks.findIndex((t) => !t.locked); if (idx < 0) idx = tasks.length - 1;
  let answered = tasks.filter((t) => t.locked).length;
  let hearts = a.hearts_left; let combo = a.combo || 0; let xp = a.xp || 0;
  let input = null; let phase = "answer"; let finishedSummary = null; let busyCheck = false;

  const progress = h("i", { style: { width: "0%" } });
  const heartsEl = h("div.hearts");
  const xpEl = h("div.stat-pill.xp");
  const comboEl = h("div.combo");
  const body = h("div.game-body");
  const foot = h("div.game-foot");
  const footIn = h("div.game-foot-in");
  const fb = h("div.feedback");
  const mainBtn = h("button.btn.big.green", { type: "button" }, "Tekshirish");
  foot.append(footIn); footIn.append(fb, mainBtn);

  const exit = async () => {
    if (await confirmBox("O'yindan chiqasizmi? Keyin shu joydan davom ettirish mumkin.", { ok: "Chiqish" })) go(`/lesson/${a.lesson_id}`);
  };
  mount(h("div.game", { style: { "--c": color } },
    h("div.game-top", h("button.x", { onclick: exit, "aria-label": "Chiqish" }, "✕"), h("div.bar.purple", progress), heartsEl, xpEl),
    comboEl, body, foot));

  function paintTop() {
    progress.style.width = `${(100 * answered) / tasks.length}%`;
    heartsEl.replaceChildren(hearts === null || hearts === undefined ? h("span", { title: "Cheksiz" }, "❤️ ∞") : h("span", "❤️ " + hearts));
    xpEl.textContent = `⚡ ${xp} XP`;
  }
  function showQuestion() {
    phase = "answer";
    const t = tasks[idx];
    input = taskInput(t, { answer: t.answer, onChange: () => { mainBtn.disabled = !input.answered(); }, onSubmit: () => mainBtn.click() });
    const hintBtn = t.has_hint && !t.hint && !t.locked
      ? h("button.hint-btn", { type: "button", onclick: () => askHint(t) }, "💡 Yordam") : null;
    clear(body, questionView(t, input.el, hintBtn, true));
    foot.className = "game-foot";
    clear(fb, h("div.muted.small", `${idx + 1} / ${tasks.length}-savol`));
    mainBtn.textContent = "Tekshirish"; mainBtn.className = "btn big green"; mainBtn.disabled = !input.answered();
    paintTop();
  }
  async function askHint(t) {
    const full = LEVEL[t.level]?.[2] || 10;
    if (!(await confirmBox(`Yordam olsangiz, bu savol uchun ${Math.floor(full / 2)} XP beriladi (${full} o'rniga). Yordam kerakmi?`, { ok: "💡 Ha, yordam" }))) return;
    try {
      const out = await post(`attempts/${a.id}/hint/${t.id}`);
      const keep = input.answer();
      t.hint = out.hint; t.answer = input.answered() ? keep : t.answer;
      sound.tap();
      showQuestion();
    } catch (e) { errToast(e); }
  }
  async function check() {
    if (busyCheck || !input.answered()) return;
    busyCheck = true; mainBtn.disabled = true;
    const t = tasks[idx];
    let out;
    try { out = await post(`attempts/${a.id}/check/${t.id}`, { answer: input.answer() }); }
    catch (e) {
      busyCheck = false; mainBtn.disabled = false;
      if (e.code === "finished" || e.status === 409) { toast("Bu savolga javob berilgan"); return reload(); }
      return errToast(e);
    }
    busyCheck = false;
    t.locked = true; answered = out.answered; hearts = out.hearts_left; combo = out.combo; xp = out.xp ?? xp;
    input.showResult(out.result);
    const ok = out.result.correct;
    foot.className = "game-foot " + (ok ? "good" : "bad");
    const sol = out.result.solution || {};
    if (ok) {
      sound.good();
      clear(fb, h("div.t", "🎉 ", pick(PRAISE), out.xp_gain ? h("span.xp-pop", `+${out.xp_gain} XP`) : null),
        sol.explanation ? h("div.ex", sol.explanation) : null);
      if (combo >= 3) { comboEl.textContent = `🔥 ${combo} ta ketma-ket!`; comboEl.classList.add("show"); sound.combo(); setTimeout(() => comboEl.classList.remove("show"), 1400); }
    } else {
      sound.bad();
      heartsEl.classList.remove("shake"); void heartsEl.offsetWidth; heartsEl.classList.add("shake");
      clear(fb, h("div.t", "😕 Xato"), h("div.s", "To'g'ri javob: ", h("b", sol.text || "—")), sol.explanation ? h("div.ex", sol.explanation) : null);
    }
    paintTop();
    phase = "feedback";
    if (out.finished) { finishedSummary = out.summary; mainBtn.textContent = "Natijani ko'rish"; }
    else mainBtn.textContent = "Davom etish";
    mainBtn.className = "btn big " + (ok ? "green" : "red");
    mainBtn.disabled = false; mainBtn.focus();
  }
  function next() {
    if (finishedSummary) {
      mainBtn.disabled = true;
      return api(`attempts/${a.id}`).then((full) => showResult(full, finishedSummary))
        .catch(() => showResult({ ...data, attempt: finishedSummary.attempt }, finishedSummary));
    }
    const n = tasks.findIndex((t, i) => i > idx && !t.locked);
    idx = n >= 0 ? n : tasks.findIndex((t) => !t.locked);
    if (idx < 0) return reload();
    showQuestion();
  }
  async function reload() { go(`/play/${a.id}`); }
  mainBtn.onclick = () => (phase === "answer" ? check() : next());
  const onKey = (e) => {
    if (e.target.tagName === "INPUT" && e.key !== "Enter") return;
    if (e.key === "Enter") { e.preventDefault(); if (!mainBtn.disabled) mainBtn.click(); }
    else if (phase === "answer" && input?.key && /^[1-8]$/.test(e.key)) input.key(e.key);
  };
  document.addEventListener("keydown", onKey);
  setBeforeLeave(() => document.removeEventListener("keydown", onKey));
  showQuestion();
}

// =================================================================== IMTIHON rejimi
function runExam(data) {
  const a = data.attempt;
  const tasks = data.tasks;
  const color = data.course.color || "#f2a900";
  const skew = new Date(data.server_time).getTime() - Date.now();
  const deadline = a.deadline_at ? new Date(a.deadline_at).getTime() : null;
  const answers = Object.fromEntries(tasks.map((t) => [t.id, t.answer]));
  const dirty = new Set();
  let idx = 0; let input = null; let saving = Promise.resolve(); let submitted = false;

  const timer = h("div.timer", "--:--");
  const nav = h("div.qnav");
  const body = h("div.game-body");
  const prevBtn = h("button.btn.ghost", { type: "button" }, "← Oldingi");
  const nextBtn = h("button.btn", { type: "button" }, "Keyingi →");
  const submitBtn = h("button.btn.gold", { type: "button" }, "Topshirish ✓");
  const foot = h("div.game-foot", h("div.game-foot-in", prevBtn, h("div.grow.center.muted", { id: "exam-pos" }), nextBtn));

  mount(h("div.game", { style: { "--c": color } },
    h("div.exam-top", h("button.x.link", { style: { fontSize: "24px" }, onclick: async () => { await flush(); go(`/lesson/${a.lesson_id}`); } }, "✕"),
      h("div.grow", h("b", data.lesson.title), h("div.tiny.muted", "Imtihon · javoblar oxirida tekshiriladi")), timer, submitBtn),
    nav, body, foot));

  function save(tid) {
    dirty.add(tid);
    clearTimeout(save.t); save.t = setTimeout(flush, 600);
  }
  function flush() {
    const ids = [...dirty]; dirty.clear();
    saving = saving.then(() => Promise.all(ids.map((tid) => post(`attempts/${a.id}/answer/${tid}`, { answer: answers[tid] || {} })
      .catch((e) => { if (e.status === 409) { toast(e.message, "err"); } else { dirty.add(tid); errToast(e); } }))));
    return saving;
  }
  function paintNav() {
    clear(nav, tasks.map((t, i) => {
      const filled = answers[t.id] && Object.values(answers[t.id]).some((v) => (Array.isArray(v) ? v.length : typeof v === "object" && v ? Object.keys(v).length : v !== "" && v !== null && v !== undefined));
      return h("button" + (filled ? ".ans" : "") + (i === idx ? ".cur" : ""), { type: "button", onclick: () => { idx = i; show(); } }, String(i + 1));
    }));
  }
  function show() {
    const t = tasks[idx];
    input = taskInput(t, { answer: answers[t.id], onChange: () => { answers[t.id] = input.answer(); save(t.id); paintNav(); }, onSubmit: () => nextBtn.click() });
    clear(body, questionView(t, input.el));
    document.getElementById("exam-pos").textContent = `${idx + 1} / ${tasks.length}`;
    prevBtn.disabled = idx === 0;
    nextBtn.textContent = idx === tasks.length - 1 ? "Topshirish ✓" : "Keyingi →";
    nextBtn.className = "btn " + (idx === tasks.length - 1 ? "gold" : "");
    paintNav(); window.scrollTo(0, 0);
  }
  prevBtn.onclick = () => { if (idx > 0) { idx--; show(); } };
  nextBtn.onclick = () => { if (idx < tasks.length - 1) { idx++; show(); } else submit(); };
  submitBtn.onclick = () => submit();

  async function submit(auto = false) {
    if (submitted) return;
    if (!auto) {
      const empty = tasks.filter((t) => !answers[t.id] || !Object.keys(answers[t.id]).length).length;
      const msg = empty ? `${empty} ta savolga javob berilmagan. Baribir topshirasizmi?` : "Imtihonni topshirasizmi? Keyin javoblarni o'zgartirib bo'lmaydi.";
      if (!(await confirmBox(msg, { ok: "Topshirish" }))) return;
    }
    submitted = true; clearInterval(tick);
    try {
      await flush();
      const summary = await post(`attempts/${a.id}/submit`);
      const full = await api(`attempts/${a.id}`);
      showResult(full, summary);
    } catch (e) { submitted = false; errToast(e); }
  }
  const tick = setInterval(() => {
    if (!deadline) { timer.textContent = "⏱ —"; return; }
    const left = Math.max(0, Math.round((deadline - (Date.now() + skew)) / 1000));
    timer.textContent = `⏱ ${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`;
    timer.classList.toggle("warn", left <= 60);
    if (left === 0) { toast("Vaqt tugadi! Javoblar topshirildi", "err"); submit(true); }
  }, 500);
  setBeforeLeave(() => { clearInterval(tick); if (!submitted) flush(); });
  show();
}

// =================================================================== NATIJA
export function showResult(data, summary) {
  const a = summary?.attempt || data.attempt;
  const s = summary || { percent: a.percent, stars: a.stars, xp: a.xp, correct: a.correct, total: a.total, passed: a.passed, ended: a.ended, new_badges: [], level_up: null, certificate: null, next: null };
  const lost = a.ended === "no_hearts";
  const exam = a.mode === "exam";
  const timeout = a.ended === "timeout";
  const passed = s.passed;
  const stars = h("div.stars", [1, 2, 3].map(() => h("span", "⭐")));
  const head = lost
    ? [h("div.big", "💔"), h("h1", "Yuraklar tugadi"), h("p.muted", "Hech qisi yo'q! Har bir urinish seni kuchliroq qiladi. Qaytadan urinib ko'r 💪")]
    : [h("div.big", passed ? (s.percent >= 100 ? "🏆" : "🎉") : "🙂"),
      h("h1", passed ? (s.percent >= 100 ? "Mukammal natija!" : "Barakalla!") : "Yaxshi harakat!"),
      timeout ? h("p.muted", "Vaqt tugadi — javoblar avtomatik topshirildi.") : null,
      !passed ? h("p.muted", `O'tish uchun ${s.pass ?? data.practice?.pass ?? 60}% kerak. Darsni yana bir ko'rib, qayta urinib ko'r!`) : null,
      stars];
  const statsRow = h("div.res-stats",
    h("div.res-stat", { style: { "--c": "#f2a900" } }, h("span.l", "XP"), h("b", `+${s.xp || 0}`)),
    h("div.res-stat", { style: { "--c": "#22b35e" } }, h("span.l", "NATIJA"), h("b", `${s.percent ?? 0}%`)),
    h("div.res-stat", { style: { "--c": "#6c4cf1" } }, h("span.l", "TO'G'RI"), h("b", `${s.correct ?? 0}/${s.total ?? 0}`)));
  const extras = h("div",
    s.level_up ? h("div.levelup", `⬆️ Yangi daraja: ${s.level_up.level} — ${s.level_up.name}!`) : null,
    (s.new_badges || []).map((b) => h("div.newbadge", h("span.e", b.emoji), h("div", h("b", "Yangi nishon: " + b.title), h("div.small.muted", b.desc)))),
    s.certificate ? h("div.newbadge", h("span.e", "🎓"), h("div.grow", h("b", "Kursni tugatding — sertifikat tayyor!"), h("div", h("a", { href: `/cert/${s.certificate}`, target: "_blank" }, "Sertifikatni ochish →")))) : null);
  const btns = h("div.stack", { style: { marginTop: "18px" } },
    !lost && s.next ? h("button.btn.big.block.green", { onclick: () => go(`/lesson/${s.next.id}`) }, "Keyingi dars: " + s.next.title + " →") : null,
    lost || !passed ? h("button.btn.big.block.orange", { onclick: () => restart(a) }, "🔄 Qayta o'ynash") : null,
    h("button.btn.big.block.ghost", { onclick: () => go(`/course/${a.course_id}`) }, "🗺 Xaritaga qaytish"),
    !exam && passed ? h("button.link", { onclick: () => restart(a) }, "Yana bir marta o'ynash (yarim XP)") : null);
  const review = exam ? reviewList(data) : null;
  mount(h("div.result", h("div.result-in", head, lost ? null : statsRow, extras, btns, review)));
  if (!lost) {
    const n = s.stars || 0;
    [...stars.children].forEach((el, i) => setTimeout(() => { if (i < n) { el.classList.add("on"); sound.tap(); } }, 350 + i * 380));
    setTimeout(() => { if (passed) { sound.win(); confetti(s.percent >= 100 ? 220 : 120); } }, 350 + n * 380);
  } else sound.lose();
}

async function restart(a) {
  try { const r = await post(`lessons/${a.lesson_id}/start`, { restart: true }); go(`/play/${r.id}`); }
  catch (e) { errToast(e); go(`/lesson/${a.lesson_id}`); }
}

function reviewList(data) {
  const items = data.tasks.filter((t) => t.result);
  if (!items.length) return null;
  return h("div.review", h("h2", "Javoblar tahlili"),
    items.map((t, i) => h("div.review-item", { style: { "--c": t.result.correct ? "var(--green)" : "var(--red)" } },
      h("div.q", `${i + 1}. ${t.title}`),
      h("div.small", t.result.correct ? "✅ " : "❌ ", "Sening javobing: ", h("b", describeAnswer(t, t.answer))),
      !t.result.correct ? h("div.small", "To'g'ri javob: ", h("b", t.result.solution?.text || "—")) : null,
      t.result.solution?.explanation ? h("div.small.muted", "💡 ", t.result.solution.explanation) : null)));
}

export { starsText };
