/* Himoyali yozish rejimi: Safe Exam Browser vazifalarining brauzer ichida bajarib bo'ladigan qismi.

   Ochilganda:  to'liq ekran, tizim tugmalari ushlanadi (Chrome/Edge: Alt+Tab, Win, Esc), bitta oyna.
   Yopiladi:    boshqa oyna, ilova yoki tabga o'tilsa, to'liq ekrandan chiqilsa, dastur yozayotgani sezilsa.
   Har safar yozish uchun qaytadan ochiladi.

   Sahifa kompyuterdagi boshqa dasturlarni yopa olmaydi va ikkinchi qurilmani ko'rmaydi.

   const H = Himoya({ mumkin, onOpen, onClose(majburiy, sabab), onRobot, onXabar });
   H.och() H.yop() H.ulash(oyna) H.kut() H.ochiq */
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
      H.ochiq = true; vaqt = Date.now(); tez = [];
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
  // Odam tugmani odatda 50-150 ms bosib turadi. Klaviaturani boshqaradigan dastur ko'pincha 0-10 ms da qo'yib yuboradi.
  const TEZ = 12, OYNA = 24, CHEK = 20;
  let tez = [];
  H.ulash = w => {
    const bosilgan = new Map();
    // Muharrir oynasi: rejim yopiq bo'lsa, navbatda qolgan tugmalar ham matnga tushmaydi
    if (w !== window) for (const t of ["keydown", "beforeinput", "compositionstart"]) w.addEventListener(t, e => {
      if (!H.ochiq) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    w.addEventListener("keydown", e => {
      if (!H.ochiq || !e.isTrusted) return;
      const k = (e.key || "").toLowerCase(), m = e.ctrlKey || e.metaKey;
      if (e.key === "F12" || e.key === "PrintScreen" || (m && !e.altKey && ["p", "s", "u", "o", "j", "h"].includes(k)) || (m && e.shiftKey && ["i", "j", "c", "k"].includes(k))) {
        e.preventDefault(); e.stopImmediatePropagation();
        cb("onXabar", "Bu tugma himoyali rejimda yopiq");
        return;
      }
      // Telefon klaviaturasi va IME bosish vaqtini bermaydi, ular tekshirilmaydi
      if (e.key.length === 1 && !m && !e.repeat && !e.isComposing && e.keyCode !== 229 && e.code) bosilgan.set(e.code, e.timeStamp);
    }, true);
    w.addEventListener("keyup", e => {
      const t = bosilgan.get(e.code);
      if (t === undefined) return;
      bosilgan.delete(e.code);
      if (!H.ochiq || !e.isTrusted) return;
      tez.push(e.timeStamp - t < TEZ ? 1 : 0);
      if (tez.length > OYNA) tez.shift();
      if (tez.length === OYNA && tez.reduce((a, b) => a + b, 0) >= CHEK) { tez = []; cb("onRobot"); H.yop(true, "robot"); }
    }, true);
  };
  H.ulash(window);
  return H;
}
