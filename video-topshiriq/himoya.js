/* Himoyali yozish rejimi: Safe Exam Browser vazifalarining brauzer ichida bajarib bo'ladigan qismi.

   Ochilganda:  to'liq ekran, tizim tugmalari ushlanadi (Chrome/Edge: Alt+Tab, Win, Esc), bitta oyna.
   Yopiladi:    boshqa oyna, ilova yoki tabga o'tilsa, to'liq ekrandan chiqilsa, dastur yozayotgani sezilsa.
   Har safar yozish uchun qaytadan ochiladi.

   Brauzerni boshqaradigan AI yordamchi (kengaytma, debugger) nomidan emas, harakatidan bilinadi:
   tugma bosilmasdan kelgan matn, bir xil yoki juda tez bosishlar, "sakrab" bosilgan sichqoncha, sahifaga qo'shgan oynasi.
   Bosish vaqtini odamdek tasodifiy qiladigan dastur bundan o'tadi.

   Sahifa kompyuterdagi boshqa dasturlarni yopa olmaydi va ikkinchi qurilmani ko'rmaydi.

   const H = Himoya({ mumkin, kuzat, onOpen, onClose(majburiy, sabab), onRobot(sabab), onXabar });
   H.och() H.yop() H.ulash(oyna) H.kut() H.odam(click) H.ochiq
   sabab: oyna, ekran, begona | tez, bir, kalitsiz, ai (onRobot bilan) */
function Himoya(o) {
  const cb = (n, ...a) => o[n] && o[n](...a);
  const AUTO = navigator.webdriver === true;
  const H = { ochiq: false, auto: AUTO };
  let vaqt = 0, bosh = null, tekisFs = false, kutT = 0, jarayon = false;

  /* --- bitta tab --- */
  function yakka() {
    if (!navigator.locks) return Promise.resolve(true);
    return new Promise(r => navigator.locks.request("yozma-himoya", { ifAvailable: true }, l => {
      if (!l) { r(false); return; }
      r(true);
      return new Promise(x => { bosh = x; });
    }).catch(() => r(true)));
  }

  H.och = async () => {
    if (H.ochiq || jarayon) return;
    if (AUTO) return cb("onXabar", "Brauzer dastur orqali boshqarilyapti, yozish yopiq");
    if (screen.isExtended) return cb("onXabar", "Ikkinchi monitorni uzing, keyin qayta oching");
    if (o.mumkin && !o.mumkin()) return;
    if (aiBor()) return aiXabar();
    jarayon = true;
    try {
      const el = document.documentElement;
      // Avval to'liq ekran: brauzer uni faqat bosish paytida ruxsat beradi
      if (el.requestFullscreen) await el.requestFullscreen({ navigationUI: "hide" }).catch(() => {});
      if (!await yakka()) {
        chiq();
        return cb("onXabar", "Topshiriq boshqa oynada ochiq. Avval o'sha yerda yoping");
      }
      tekisFs = !!document.fullscreenElement;
      if (tekisFs && navigator.keyboard && navigator.keyboard.lock) navigator.keyboard.lock().catch(() => {});
      H.ochiq = true; vaqt = Date.now(); tozala();
      cb("onOpen");
    } finally { jarayon = false; }
  };

  function chiq() {
    try { navigator.keyboard && navigator.keyboard.unlock && navigator.keyboard.unlock(); } catch (e) {}
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  }
  H.yop = (majbur = false, sabab = "") => {
    if (!H.ochiq) return;
    H.ochiq = false;
    if (bosh) { bosh(); bosh = null; }
    chiq();
    if (majbur && Date.now() - kutT < 120000) { majbur = false; kutT = 0; }
    cb("onClose", majbur, sabab);
  };
  // Rasm tanlash oynasi ham fokusni oladi: shu bitta yopilish "chiqib ketish" deb sanalmaydi
  H.kut = () => { kutT = Date.now(); };

  /* --- kuzatuv --- */
  const fokus = () => {            // muharrir iframe'i fokus olsa ham hasFocus() rost qaytadi
    if (H.ochiq && Date.now() - vaqt > 1200 && !document.hasFocus()) H.yop(true, "oyna");
  };
  addEventListener("blur", () => setTimeout(fokus, 120));
  setInterval(fokus, 500);
  document.addEventListener("visibilitychange", () => { if (document.hidden) H.yop(true, "oyna"); });
  document.addEventListener("fullscreenchange", () => { if (tekisFs && !document.fullscreenElement) { tekisFs = false; H.yop(true, "ekran"); } });

  /* --- tugmalar --- */
  // Odam tugmani odatda 50-150 ms, har safar har xil bosib turadi. Klaviaturani boshqaradigan dastur 0-10 ms da
  // yoki doim bir xil vaqtda qo'yib yuboradi, yoki tugmani umuman bosmasdan matnni o'zini yuboradi.
  const TEZ = 12, OYNA = 12, CHEK = 10, NAMUNA = 24;
  const MOBIL = /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
  let tez = [], bosish = [], oraliq = [], oxirgi = 0, aniq = false;   // aniq: brauzer vaqtni yaxlitlamaydi
  let kredit = 0, kreditAt = 0, soxta = 0;
  const bosilgan = new Map();
  function tozala() { tez = []; bosish = []; oraliq = []; oxirgi = 0; kredit = soxta = 0; bosilgan.clear(); }
  const orta = a => a.reduce((x, y) => x + y, 0) / a.length;
  const farq = a => { const m = orta(a); return Math.sqrt(orta(a.map(x => (x - m) ** 2))); };   // ms
  const nisbat = a => farq(a) / (orta(a) || 1);
  const qosh = (a, x, n) => { a.push(x); if (a.length > n) a.shift(); };
  function robot(sabab) { tozala(); cb("onRobot", sabab); H.yop(true, sabab); }
  function bosildi(e, t) {
    const d = e.timeStamp - t;
    qosh(tez, d < TEZ ? 1 : 0, OYNA);
    qosh(bosish, d, NAMUNA);
    if (!aniq) return;
    if (tez.length === OYNA && tez.reduce((a, b) => a + b, 0) >= CHEK) return robot("tez");
    if (bosish.length < NAMUNA) return;
    // Bir maromda yozadigan odamda ham farq bundan ancha katta: u bekorga ayblanmasligi kerak
    if (farq(bosish) < 2.5 || (oraliq.length === NAMUNA && nisbat(bosish) < 0.08 && nisbat(oraliq) < 0.08)) robot("bir");
  }
  H.ulash = w => {
    const ichida = w !== window;
    // Muharrir oynasi: rejim yopiq bo'lsa, navbatda qolgan tugmalar ham matnga tushmaydi
    if (ichida) for (const t of ["keydown", "beforeinput", "compositionstart"]) w.addEventListener(t, e => {
      if (!H.ochiq) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    w.addEventListener("keydown", e => {
      if (!H.ochiq || !e.isTrusted) return;
      const k = (e.key || "").toLowerCase(), altGr = e.getModifierState("AltGraph"), m = (e.ctrlKey || e.metaKey) && !altGr;
      if (e.key === "PrintScreen" || (m && !e.altKey && ["p", "s", "o", "j", "h"].includes(k))) {
        e.preventDefault(); e.stopImmediatePropagation();
        cb("onXabar", "Bu tugma himoyali rejimda yopiq");
        return;
      }
      if (e.timeStamp % 50) aniq = true;
      const harf = e.key.length === 1 && !m, ime = e.isComposing || e.keyCode === 229;
      if (harf || ime || e.key === "Dead") { kredit = Math.min(4, kredit + (harf ? 1 : 2)); kreditAt = e.timeStamp; }
      // Telefon klaviaturasi va IME bosish vaqtini bermaydi, ular tekshirilmaydi
      if (!harf || ime || e.repeat || !e.code) return;
      if (oxirgi && e.timeStamp - oxirgi < 1000) qosh(oraliq, e.timeStamp - oxirgi, NAMUNA);
      oxirgi = e.timeStamp;
      bosilgan.set(e.code, e.timeStamp);
      if (bosilgan.size >= 8) robot("tez");      // tugmalar bosilgan, lekin birortasi qo'yib yuborilmagan
    }, true);
    w.addEventListener("keyup", e => {
      const t = bosilgan.get(e.code);
      if (t === undefined) return;
      bosilgan.delete(e.code);
      if (H.ochiq && e.isTrusted) bosildi(e, t);
    }, true);
    if (!ichida || MOBIL) return;
    // Kompyuterda har bir harf oldidan tugma bosiladi. Tugmasiz kelgan matn qabul qilinmaydi
    w.addEventListener("beforeinput", e => {
      if (!H.ochiq || !e.isTrusted || e.isComposing || e.inputType !== "insertText" || !e.data) return;
      const n = [...e.data].length;
      if (n <= kredit && e.timeStamp - kreditAt < 1500) { kredit -= n; return; }
      e.preventDefault(); e.stopImmediatePropagation();
      soxta += n;
      if (soxta >= 6) robot("kalitsiz");
      else cb("onXabar", "Matn faqat klaviaturada yoziladi");
    }, true);
  };

  /* --- sichqoncha --- */
  // Odam sichqonchani tugmagacha olib boradi. Dastur bir nuqtadan ikkinchisiga sakraydi
  const yol = [];
  let tur = "mouse";
  addEventListener("pointermove", e => { if (e.isTrusted) qosh(yol, [e.clientX, e.clientY], 40); }, true);
  addEventListener("pointerdown", e => { tur = e.pointerType; }, true);
  H.odam = e => {
    if (!e.isTrusted) return false;
    if (!e.detail || tur !== "mouse") return true;          // klaviatura yoki barmoq
    const x = e.clientX, y = e.clientY;
    return new Set(yol.filter(p => { const d = Math.hypot(p[0] - x, p[1] - y); return d >= 1 && d < 150; }).map(p => p.join())).size >= 3;
  };

  /* --- sahifaga qo'shilgan begona oynalar --- */
  const AI = '[id^="claude-agent"], [class*="claude-agent"], [id^="claude-static"]';
  const aiBor = () => !!document.querySelector(AI);
  const aiXabar = () => cb("onXabar", "Brauzerda AI yordamchi ishlayapti. Uni o'chirib, sahifani yangilang");
  let aiAt = 0;
  function aiKor() {
    if (!(o.kuzat ? o.kuzat() : H.ochiq) || !aiBor()) return false;
    if (Date.now() - aiAt > 60000 || H.ochiq) { aiAt = Date.now(); if (H.ochiq) robot("ai"); else { cb("onRobot", "ai"); aiXabar(); } }
    return true;
  }
  const bizniki = x => x.id === "toast" || /(^|[\s-])(tox|mce)\b/.test(x.getAttribute("class") || "") || [...x.attributes].some(a => a.name.startsWith("data-mce"));
  function begona(x) {                // kengaytma ustiga chiqargan ko'rinadigan oyna
    if (!H.ochiq || !x.isConnected || bizniki(x)) return;
    const s = getComputedStyle(x), q = x.getBoundingClientRect();
    if (["fixed", "absolute", "sticky"].includes(s.position) ? q.width * q.height > 400 && s.visibility !== "hidden" : x.shadowRoot) H.yop(true, "begona");
  }
  const kuz = new MutationObserver(L => {
    if (aiKor() || !H.ochiq) return;
    for (const m of L) for (const x of m.addedNodes) if (x.nodeType === 1) setTimeout(begona, 100, x);
  });
  for (const x of [document.documentElement, document.head, document.body]) if (x) kuz.observe(x, { childList: true });
  setInterval(aiKor, 1000);

  H.ulash(window);
  return H;
}
