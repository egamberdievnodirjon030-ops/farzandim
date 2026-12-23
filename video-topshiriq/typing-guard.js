/* Yozish nazorati: matn faqat klaviaturada teriladi.
   Paste, sudrab tashlash, nusxalash, kesish va o'ng tugma menyusi yopiq.
   Bir harakatda maxInsert dan ko'p belgi tushsa (telefon buferi, skript, diktovka) matn ortga qaytariladi.

   Dastur orqali kiritish ham qaytariladi: sun'iy (isTrusted=false) hodisa, qiymatni skript bilan
   o'zgartirish, execCommand. Klaviaturani tizim darajasida boshqaradigan AI buni chetlab o'tadi:
   uning signali odamnikidan farq qilmaydi.

   const g = TypingGuard(textareaEl, { state, maxInsert, onChange, onBlock });
   state: { text, typed, deleted, activeMs, paste, copy, burst, bot } */
function TypingGuard(ta, o) {
  const zero = { text: "", typed: 0, deleted: 0, activeMs: 0, paste: 0, copy: 0, burst: 0, bot: 0 };
  const s = Object.assign({}, zero, o.state);
  const max = o.maxInsert || 25, IDLE = 5000;
  const cb = (n, a) => o[n] && o[n](a);
  let lastAt = 0, lastBlock = 0, before = false;
  ta.value = s.text;

  function block(kind) {
    if (Date.now() - lastBlock < 150) return;   // bitta harakat bir necha hodisa beradi
    lastBlock = Date.now();
    s[kind]++;
    cb("onBlock", kind);
    cb("onChange");
  }
  const stop = kind => e => { e.preventDefault(); block(kind); };
  ta.addEventListener("paste", stop("paste"));
  ta.addEventListener("drop", stop("paste"));
  ta.addEventListener("dragover", e => e.preventDefault());
  ta.addEventListener("copy", stop("copy"));
  ta.addEventListener("cut", stop("copy"));
  ta.addEventListener("dragstart", e => e.preventDefault());
  ta.addEventListener("contextmenu", e => e.preventDefault());

  function back(kind) {
    const p = Math.min(ta.selectionStart, s.text.length);
    ta.value = s.text;
    ta.setSelectionRange(p, p);
    block(kind);
  }

  ta.addEventListener("beforeinput", e => {
    if (!e.isTrusted) return;
    if (ta.value !== s.text) back("bot");       // hodisasiz, skript bilan o'zgartirilgan
    before = true;
    if (/^insertFrom(Paste|Drop|Yank)/.test(e.inputType)) { e.preventDefault(); block("paste"); }
    else if (e.inputType === "insertText" && (e.data || "").length > max) { e.preventDefault(); block("burst"); }
  });

  // Oldingi va hozirgi matn farqi: o'rtaga qancha qo'shildi, qancha o'chdi
  function diff(a, b) {
    let i = 0, x = a.length, y = b.length;
    while (i < x && i < y && a[i] === b[i]) i++;
    while (x > i && y > i && a[x - 1] === b[y - 1]) { x--; y--; }
    return { add: y - i, del: x - i };
  }
  ta.addEventListener("input", e => {
    const d = diff(s.text, ta.value), undo = /^history/.test(e.inputType || ""), typed = e.isTrusted && before;
    before = false;
    if (!typed && (d.add || d.del)) return back("bot");
    if (d.add > max && !undo) {
      return back("burst");
    }
    const now = Date.now();
    if (lastAt && now - lastAt < IDLE) s.activeMs += now - lastAt;
    lastAt = now;
    if (!undo) { s.typed += d.add; s.deleted += d.del; }
    s.text = ta.value;
    cb("onChange");
  });

  return {
    state: s,
    words: () => (s.text.match(/[\p{L}\p{N}]+(?:['’‘ʻʼ`-][\p{L}\p{N}]+)*/gu) || []).length,
    reset() { Object.assign(s, zero); ta.value = ""; lastAt = 0; }
  };
}
