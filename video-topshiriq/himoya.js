/* Himoyali yozish rejimi: Safe Exam Browser vazifalarining brauzer ichida bajarib bo'ladigan qismi.

   Ochilganda:  to'liq ekran, tizim tugmalari ushlanadi (Chrome/Edge: Alt+Tab, Win, Esc), bitta oyna.
   Ochilmaydi:  sahifa butun ekranni egallamasa: yonda panel (Claude, Gemini, Copilot) yoki tepada
                "Claude brauzerni boshqaryapti" chizig'i turgan bo'ladi, ular to'liq ekranda ham yo'qolmaydi.
   Yopiladi:    boshqa oyna, ilova yoki tabga o'tilsa, to'liq ekrandan chiqilsa, panel yoki chiziq paydo bo'lsa,
                dastur yozayotgani yoki bosayotgani sezilsa.
   Har safar yozish uchun qaytadan ochiladi.

   Brauzerni boshqaradigan AI yordamchi (kengaytma, debugger) nomidan emas, harakatidan bilinadi:
   tugma bosilmasdan kelgan matn, bir xil yoki juda tez bosishlar, "sakrab" bosilgan sichqoncha, sahifaga qo'shgan oynasi.
   Bosish vaqtini odamdek tasodifiy qiladigan dastur bundan o'tadi.

   Sahifa kompyuterdagi boshqa dasturlarni yopa olmaydi va ikkinchi qurilmani ko'rmaydi.

   Telefonda: matn faqat ekran klaviaturasi ochiq turganda qabul qilinadi (H.telMatn). Klaviatura ochilganda sahifaning
   ko'rinadigan qismi qisqaradi. To'liq ekranda ba'zi brauzerlar buni bildirmaydi, shuning uchun telefonda u ishlatilmaydi.
   Klaviatura ochiq turganda yozadigan dasturni bu ushlamaydi.

   const H = Himoya({ mumkin, tekshir, ekranShart, fokus, kuzat, telKuzat, onOpen, onClose(majburiy, sabab, qachondan), onRobot(sabab), onRad(sabab), onQurilma, onKalit, onXabar });
   H.tayyor() H.och() H.yop() H.ulash(oyna) H.kut() H.odam(click) H.kalitsiz(belgilar) H.telMatn(belgilar) H.shubhali() H.ochiq H.mobil
   sabab: oyna, ekran, yon, tepa, sakrash, begona, klavsiz, belgi va uzildi (ekran-kuzat.js) | tez, bir, kodsiz, kalitsiz, ai (onRobot bilan)
   qachondan: shu vaqtdan keyin yozilgan matnni dastur yozgan bo'lishi mumkin (tepa, tez, bir, kodsiz, klavsiz) */

/* Haqiqiy telefonmi. Brauzer nomini kengaytma yoki sozlama bilan "telefon" qilib qo'yish oson, shuning uchun nomiga
   ishonilmaydi: tizimi va videokartasi ham olinadi, sahifada va fon ishchisida (kengaytma ishchiga yetib bormaydi).
   Qurilma.telefon | Qurilma.soxta: telefon deydi, lekin kompyuter | Qurilma.tayyor: ishchi ham tekshirilgach
   Hammasini birdan almashtiradigan maxsus brauzer bundan o'tadi, uni ekran klaviaturasi tekshiruvi to'xtatadi. */
const Qurilma = (() => {
  const n = navigator, ios = /iPhone|iPad|iPod|Macintosh/.test(n.userAgent);
  const da = /Android|iPhone|iPad|iPod|Mobile/i.test(n.userAgent) || (n.maxTouchPoints > 1 && /Mac/.test(n.platform));
  const belgi = () => {
    const n = navigator, u = n.userAgentData, j = { a: n.userAgent, p: n.platform || "", d: u && u.platform || "", g: "" };
    try {
      const c = typeof OffscreenCanvas === "function" ? new OffscreenCanvas(1, 1) : document.createElement("canvas");
      const x = c.getContext("webgl"), e = x.getExtension("WEBGL_debug_renderer_info"), l = x.getExtension("WEBGL_lose_context");
      j.g = String(x.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : x.RENDERER));
      if (l) l.loseContext();
    } catch (e) {}
    return j;
  };
  const kompyuter = j => /^Win|CrOS|x86_64/.test(j.p) || /Direct3D|GeForce|Quadro|Radeon|NVIDIA (?!Tegra)|Intel|Apple M\d/.test(j.g)
    || (ios ? !!j.d : /^Mac/.test(j.p) || (!!j.d && j.d !== "Android") || (/Android/.test(n.userAgent) && !/Android/.test(j.a)));
  const Q = { soxta: false, get telefon() { return da && !Q.soxta; } };
  Q.tayyor = !da ? Promise.resolve() : new Promise(r => {
    Q.soxta = kompyuter(belgi()) || (ios && n.maxTouchPoints === 0);
    if (Q.soxta) return r();
    setTimeout(r, 4000);
    try {
      const u = URL.createObjectURL(new Blob([`postMessage((${belgi})())`], { type: "text/javascript" })), w = new Worker(u);
      const tugadi = () => { w.terminate(); URL.revokeObjectURL(u); r(); };
      w.onmessage = e => { if (kompyuter(e.data)) Q.soxta = true; tugadi(); };
      w.onerror = tugadi;
    } catch (e) { r(); }
  });
  return Q;
})();
function Himoya(o) {
  const cb = (n, ...a) => o[n] && o[n](...a);
  const AUTO = navigator.webdriver === true;
  const H = { ochiq: false, auto: AUTO };
  let vaqt = 0, tor = 0, yoqF = 0, bosh = null, tekisFs = false, kutT = 0, jarayon = false;

  /* --- sahifa butun ekrandami --- */
  const UA = navigator.userAgent;
  const MOBIL = () => Qurilma.telefon;
  const SAFARI = !/Chrome|Firefox/.test(UA) && !navigator.userAgentData;       // oyna o'lchamini boshqacha beradi
  // Yon panel sahifani toraytiradi, tepadagi chiziq pasaytiradi. Eni va bo'yi nisbati olinadi: sahifa
  // kattalashtirilsa (Ctrl +) ikkalasi birga o'zgaradi. Oyna yoki ekran nisbatiga to'g'ri kelsa bo'ldi (Mac kamera o'yig'i)
  const ekran = () => {
    if (MOBIL() || SAFARI || !document.fullscreenElement) return "";
    const n = innerWidth / innerHeight, a = [n / (outerWidth / outerHeight), n / (screen.width / screen.height)];
    if (a.some(x => Math.abs(x - 1) < 0.012)) return "";
    return Math.min(...a) < 1 ? "yon" : "tepa";
  };
  async function tekisla() {           // to'liq ekranga o'tish animatsiyasi tugashini kutadi
    for (let i = 0; i < 24 && ekran(); i++) await new Promise(r => setTimeout(r, 50));
    return ekran();
  }

  /* --- bitta tab --- */
  function yakka() {
    if (!navigator.locks) return Promise.resolve(true);
    return new Promise(r => navigator.locks.request("yozma-himoya", { ifAvailable: true }, l => {
      if (!l) { r(false); return; }
      r(true);
      return new Promise(x => { bosh = x; });
    }).catch(() => r(true)));
  }

  H.tayyor = () => {
    if (H.ochiq || jarayon) return false;
    if (AUTO) { cb("onXabar", "Brauzer dastur orqali boshqarilyapti, yozish yopiq"); return false; }
    if (screen.isExtended) { cb("onXabar", "Ikkinchi monitorni uzing, keyin qayta oching"); return false; }
    if (o.mumkin && !o.mumkin()) return false;
    if (aiBor()) { aiXabar(); return false; }
    return true;
  };
  H.och = async () => {
    if (!H.tayyor()) return;
    jarayon = true;
    try {
      const el = document.documentElement;
      // Avval to'liq ekran: brauzer uni faqat bosish paytida ruxsat beradi
      if (el.requestFullscreen && !MOBIL()) await el.requestFullscreen({ navigationUI: "hide" }).catch(() => {});
      // Ekran ulashilgach, brauzer ba'zan to'liq ekranga o'tkazmaydi (ulashish chizig'i fokusni oladi): yana bitta bosish kerak
      if (o.ekranShart && o.ekranShart() && !document.fullscreenElement) return cb("onRad", "davom");
      const xalal = await tekisla();
      if (xalal) {
        chiq();
        return cb("onRad", xalal);
      }
      if (!await yakka()) {
        chiq();
        return cb("onXabar", "Topshiriq boshqa oynada ochiq. Avval o'sha yerda yoping");
      }
      if (o.tekshir) {                 // ekran kuzatuvi: maydon ochilishidan oldin
        // Ulashish chizig'i fokusni olib qo'yadi. Maydon shu holda ochilsa, "boshqa oynaga o'tdi" deb noto'g'ri yopiladi
        const fs = !!document.fullscreenElement, qaytdi = async () => {
          if (!o.ekranShart || !o.ekranShart()) return true;
          for (let i = 0; i < 6 && document.hasFocus(); i++) await new Promise(r => setTimeout(r, 80));
          return document.hasFocus() || o.fokus();
        };
        const x = await qaytdi() ? await o.tekshir() || (await qaytdi() ? "" : "fokus") : "fokus";
        if (x || (fs && !document.fullscreenElement) || (o.mumkin && !o.mumkin())) {
          if (bosh) { bosh(); bosh = null; }
          chiq();
          return x && x !== "fokus" && cb("onRad", x);
        }
      }
      tekisFs = !!document.fullscreenElement;
      if (tekisFs && navigator.keyboard && navigator.keyboard.lock) navigator.keyboard.lock().catch(() => {});
      H.ochiq = true; vaqt = Date.now(); tor = yoqF = shubha = 0; tozala();
      cb("onOpen");
    } finally { jarayon = false; }
  };

  function chiq() {
    try { navigator.keyboard && navigator.keyboard.unlock && navigator.keyboard.unlock(); } catch (e) {}
    if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  }
  H.yop = (majbur = false, sabab = "", qachondan = 0) => {
    if (!H.ochiq) return;
    H.ochiq = false;
    // Klaviaturasiz kiritilgan matn tekshirilib ulgurmasdan saqlab chiqilsa yoki topshirilsa
    if (H.shubhali()) { majbur = true; sabab = "klavsiz"; qachondan = shubha; }
    shubha = 0;
    if (bosh) { bosh(); bosh = null; }
    chiq();
    if (majbur && Date.now() - kutT < 120000) { majbur = false; kutT = 0; }
    cb("onClose", majbur, sabab, qachondan);
  };
  // Rasm tanlash oynasi ham fokusni oladi: shu bitta yopilish "chiqib ketish" deb sanalmaydi
  H.kut = () => { kutT = Date.now(); };

  /* --- kuzatuv --- */
  const fokus = () => {            // muharrir iframe'i fokus olsa ham hasFocus() rost qaytadi
    if (!H.ochiq) return;
    // To'liq ekrandan chiqishda ham o'lcham bir lahza o'zgaradi, shuning uchun qayta tekshiriladi. Shu orada yozib bo'lmaydi
    const x = ekran();
    if (!x) tor = 0;
    else if (!tor) { tor = Date.now(); setTimeout(fokus, 300); }
    else if (Date.now() - tor > 250) return H.yop(true, x, tor - 1500);
    if (document.hasFocus() || Date.now() - vaqt < 1200) yoqF = 0;
    else if (!yoqF) { yoqF = Date.now(); setTimeout(fokus, 300); }     // yon panel fokusni oldin oladi, sahifa keyin torayadi
    else if (Date.now() - yoqF > 250) { yoqF = 0; H.yop(true, ekran() === "yon" ? "yon" : "oyna"); }
  };
  addEventListener("blur", () => setTimeout(fokus, 120));
  addEventListener("resize", fokus);
  setInterval(fokus, 500);
  document.addEventListener("visibilitychange", () => { if (document.hidden) H.yop(true, "oyna"); });
  document.addEventListener("fullscreenchange", () => { if (tekisFs && !document.fullscreenElement) { tekisFs = false; H.yop(true, "ekran"); } });

  /* --- tugmalar --- */
  // Odam tugmani odatda 50-150 ms, har safar har xil bosib turadi. Klaviaturani boshqaradigan dastur 0-10 ms da
  // yoki doim bir xil vaqtda qo'yib yuboradi, yoki tugmani umuman bosmasdan matnni o'zini yuboradi.
  const TEZ = 12, OYNA = 12, CHEK = 10, NAMUNA = 24;
  let tez = [], bosish = [], oraliq = [], paytlar = [], kodlar = [], oxirgi = 0, aniq = false;   // aniq: brauzer vaqtni yaxlitlamaydi
  let kredit = 0, kreditAt = 0, soxta = 0;
  const bosilgan = new Map();
  let tur = "mouse";               // oxirgi bosish: sichqoncha, barmoq yoki qalam
  function tozala() { tez = []; bosish = []; oraliq = []; paytlar = []; kodlar = []; oxirgi = 0; kredit = soxta = 0; bosilgan.clear(); }
  const orta = a => a.reduce((x, y) => x + y, 0) / a.length;
  const farq = a => { const m = orta(a); return Math.sqrt(orta(a.map(x => (x - m) ** 2))); };   // ms
  const nisbat = a => farq(a) / (orta(a) || 1);
  const qosh = (a, x, n) => { a.push(x); if (a.length > n) a.shift(); };
  function robot(sabab) {
    const t = sabab === "tez" ? paytlar[Math.max(0, paytlar.length - OYNA)] : ["bir", "kodsiz"].includes(sabab) ? paytlar[0] : 0;
    tozala(); cb("onRobot", sabab); H.yop(true, sabab, t || 0);
  }
  // Haqiqiy klaviaturada har bir harfning o'z tugmasi bor. Kompyuterni boshqaradigan dastur (Skydive va boshqalar)
  // harfni tugmasiz yuborsa, Windows'da tugma kodi bo'sh, Mac'da esa hamma harfda bir xil bo'ladi.
  // Windows'ning ekrandagi klaviaturasi ham shunday, shuning uchun barmoq bilan ishlayotganda tekshirilmaydi
  function kodsizmi(e) {
    if (MOBIL() || (tur === "touch" && !Qurilma.soxta)) return false;
    qosh(kodlar, [e.code, e.key.toLowerCase()], NAMUNA);
    if (kodlar.filter(x => !x[0]).length >= 10) return true;
    const h = new Map();
    for (const [c, k] of kodlar) if (c) h.set(c, (h.get(c) || new Set()).add(k));
    return [...h.values()].some(s => s.size >= 6);
  }
  // Muharrirda tugmasiz paydo bo'lgan matn (kengaytma skripti): bekor qilgan tomon necha belgi ekanini aytadi
  H.kalitsiz = n => {
    if (!H.ochiq) return;
    soxta += n;
    if (soxta >= 6) robot("kalitsiz");
  };
  Object.defineProperty(H, "mobil", { get: MOBIL });

  /* --- telefonning ekran klaviaturasi --- */
  const vv = window.visualViewport, asos = new Map();      // asos: sahifaning klaviaturasiz bo'yi, telefon tik va yotiq turganda
  let klavAt = 0, shubha = 0, kalit = 0, kalitAt = 0, sichqon = false;
  function klav() {
    const e = Math.round(vv ? vv.width * vv.scale : innerWidth), b = vv ? vv.height * vv.scale : innerHeight;
    if (!asos.has(e)) {
      // Klaviatura ochiq turganda aylantirilgan bo'lishi mumkin: yangi holatning bo'yi ekran o'lchamidan olinadi
      const u = Math.max(screen.width, screen.height), q = Math.min(screen.width, screen.height);
      asos.set(e, asos.size ? 0.8 * (Math.abs(e - q) < Math.abs(e - u) ? u : q) : b);
    }
    const a = Math.max(asos.get(e), b);
    asos.set(e, a);
    if (a - b < 0.2 * a) return false;                     // manzil qatori 15% gacha oladi, klaviatura 25% dan ko'p
    klavAt = Date.now();
    return true;
  }
  klav();
  if (vv) vv.addEventListener("resize", klav);
  setInterval(() => { if (H.ochiq && MOBIL()) klav(); }, 400);
  H.shubhali = () => !!shubha && !klav() && klavAt < shubha;
  // Matnga n ta belgi qo'shildi. Klaviatura ochilishi biroz kechikib bilinadi, shuning uchun darhol emas, keyinroq hukm qilinadi
  H.telMatn = n => {
    if (!H.ochiq || !MOBIL() || (o.telKuzat && !o.telKuzat())) return;
    const now = Date.now(), k = now - kalitAt < 1500 && kalit > 0;
    if (k) kalit = Math.max(0, kalit - n);
    // Telefonga ulangan klaviatura qabul qilinadi. Yonida sichqoncha ham bo'lsa, bu o'zini telefon qilib ko'rsatgan kompyuter
    if (k && !sichqon && !klav()) return cb("onKalit");
    if (!(k && sichqon) && (klav() || now - klavAt < 1500)) return;
    if (shubha) return;
    const t = shubha = now - 50;
    if (k) klavAt = 0;
    setTimeout(() => {
      if (!H.ochiq || shubha !== t) return;
      if (!klav() && klavAt < t) return H.yop(true, "klavsiz", t);
      shubha = 0;
    }, 1200);
  };
  Qurilma.tayyor.then(() => {
    if (!Qurilma.soxta) return;
    H.yop();
    cb("onQurilma");
  });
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
    kuzatSichqon(w);
    // Muharrir oynasi: rejim yopiq bo'lsa, navbatda qolgan tugmalar ham matnga tushmaydi
    if (ichida) for (const t of ["keydown", "beforeinput", "compositionstart"]) w.addEventListener(t, e => {
      if (!H.ochiq || tor || yoqF) { e.preventDefault(); e.stopImmediatePropagation(); }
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
      if (harf && !ime && e.code && MOBIL()) { kalit = Math.min(8, (Date.now() - kalitAt < 1500 ? kalit : 0) + 1); kalitAt = Date.now(); }
      if (harf || ime || e.key === "Dead") { kredit = Math.min(4, kredit + (harf ? 1 : 2)); kreditAt = e.timeStamp; }
      // Telefon klaviaturasi va IME bosish vaqtini bermaydi, ular tekshirilmaydi
      if (!harf || ime || e.repeat) return;
      qosh(paytlar, Date.now(), NAMUNA);
      if (kodsizmi(e)) { e.preventDefault(); e.stopImmediatePropagation(); return robot("kodsiz"); }
      if (!e.code) return;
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
    if (!ichida) return;
    // Kompyuterda har bir harf oldidan tugma bosiladi. Tugmasiz kelgan matn qabul qilinmaydi
    w.addEventListener("beforeinput", e => {
      if (!H.ochiq || MOBIL() || !e.isTrusted || e.isComposing || e.inputType !== "insertText" || !e.data) return;
      const n = [...e.data].length;
      if (n <= kredit && e.timeStamp - kreditAt < 1500) { kredit -= n; return; }
      e.preventDefault(); e.stopImmediatePropagation();
      soxta += n;
      if (soxta >= 6) robot("kalitsiz");
      else cb("onXabar", "Matn faqat klaviaturada yoziladi");
    }, true);
  };

  /* --- sichqoncha --- */
  // Odam sichqonchani bosadigan joyigacha olib boradi. Dastur bir nuqtadan ikkinchisiga sakraydi.
  // Ekrandagi o'rni olinadi: sahifa bilan muharrir oynasida bir xil
  const yol = new Map();
  const iz = e => {
    if (!e.isTrusted) return;
    if (e.pointerType === "mouse") sichqon = true;
    const L = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
    for (const p of L.length ? L : [e]) {
      const k = p.screenX + "," + p.screenY;
      yol.delete(k); yol.set(k, [p.screenX, p.screenY]);
    }
    for (const k of yol.keys()) { if (yol.size <= 80) break; yol.delete(k); }
  };
  // Oxirgi n nuqtadan nechtasi shu yerga yaqin (oldinroq qolgan iz hisoblanmaydi)
  const yaqin = (e, r, n) => [...yol.values()].slice(-n).filter(p => { const d = Math.hypot(p[0] - e.screenX, p[1] - e.screenY); return d >= 1 && d < r; }).length;
  const kuzatSichqon = w => {
    w.addEventListener("pointermove", iz, true);
    w.addEventListener("pointerdown", e => {
      tur = e.pointerType;
      if (!H.ochiq || !e.isTrusted || tur !== "mouse" || MOBIL() || yaqin(e, 200, 4) >= 2) return;
      e.preventDefault(); e.stopImmediatePropagation();
      H.yop(true, "sakrash");
    }, true);
  };
  H.odam = e => {
    if (!e.isTrusted) return false;
    if (!e.detail || tur !== "mouse") return true;          // klaviatura yoki barmoq
    return yaqin(e, 150, 6) >= 3;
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
