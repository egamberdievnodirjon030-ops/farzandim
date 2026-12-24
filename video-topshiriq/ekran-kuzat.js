/* Ekran kuzatuvi: Skydive kabi kompyuterni boshqaradigan dastur ekranda o'z belgisi bilan turadi.
   Oddiy sahifa uni ko'rmaydi, shuning uchun talaba butun ekranini ulashadi (Zoom'dagidek) va sahifa rasmni o'zi tekshiradi.
   Rasm shu kompyuterdan chiqmaydi va saqlanmaydi.

   Tekshiriladi:
   1. Bu haqiqatan shu ekranmi: tepada tasodifiy rangli chiziq ko'rsatiladi, ulashilgan rasmda xuddi shu chiziq chiqishi kerak.
   2. Ekran tepasidagi bir xil rangli yo'lakda begona narsa bormi (qimirlamasa ham).
   3. Qolgan joyda sahifaning o'zi o'zgartirmagan, lekin 3-4 soniya uzluksiz qimirlab turgan narsa bormi.
   Bir marta chiqib, keyin qimirlamay turgan xabarnoma (yo'lakdan tashqarida) hisobga olinmaydi.
   Ko'rilmaydi: telefon, ikkinchi qurilma va o'zini ekran yozuvidan yashiradigan dastur.

   const E = EkranKuzat({ yolak, parda, onTopildi(sabab, qachondan), onUzildi });
   E.yopiq '' | 'yoq' | 'ruxsat'    E.ulandi    await E.ulash(davom) -> '' | 'yoq' | 'rad' | 'tizim' | 'oyna'
   await E.boshla() -> '' | 'boshqa' | 'belgi'    E.tugat()    E.ulashOyna(muharrir oynasi) */
function EkranKuzat(o) {
  const E = { ulandi: false };
  const KAFT = 44;                       // brauzerning "Esc bosing" xabari 45 px dan boshlanadi, yo'lak undan tepada tekshiriladi
  const W = 640, W2 = 960, K = 8;        // rasm kichraytirib solishtiriladi
  const v = document.createElement("video");
  v.muted = true; v.playsInline = true;
  const chiz = (w) => { const c = document.createElement("canvas"); c.width = w; return [c, c.getContext("2d", { willReadFrequently: true })]; };
  const [c1, x1] = chiz(W), [c2, x2] = chiz(W2);
  let oqim = null, trek = null, y0 = 0, ish = 0, boshAt = 0, oldingi = null, izlar = [], tepaN = 0, tepaAt = 0, uzukAt = 0;
  let pardalar = [], hammasi = 0, sich = [-999, -999, 0], tepada = 0, joylashuv = "";
  const kut = t => new Promise(r => setTimeout(r, t));
  const rangi = s => (s.match(/[\d.]+/g) || [0, 0, 0]).slice(0, 3).map(Number);
  const kat = () => outerWidth / innerWidth || 1;          // sahifa kattalashtirilgan bo'lsa: 1 css px = kat() ekran px

  E.yopiq = (() => {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) return "yoq";
    const p = document.permissionsPolicy || document.featurePolicy;
    try { if (p && p.allowsFeature && !p.allowsFeature("display-capture")) return "ruxsat"; } catch (e) {}
    return "";
  })();

  /* --- ulashish --- */
  // davom: ulangan zahoti chaqiriladi. Chrome to'liq ekranga faqat shu lahzada, ulashish chizig'i fokusni olmasidan o'tkazadi
  E.ulash = async davom => {
    if (E.yopiq) return E.yopiq;
    let s;
    try {
      s = await navigator.mediaDevices.getDisplayMedia({
        video: { displaySurface: "monitor", cursor: "never", frameRate: 10 }, audio: false,
        monitorTypeSurfaces: "include", selfBrowserSurface: "exclude", surfaceSwitching: "exclude"
      });
    } catch (e) { return /system/i.test(e.message || "") || e.name === "NotReadableError" ? "tizim" : "rad"; }
    const t = s.getVideoTracks()[0];
    const tur = t && t.getSettings().displaySurface;
    if (tur !== "monitor") { s.getTracks().forEach(x => x.stop()); return tur ? "oyna" : "yoq"; }     // turini aytmaydigan brauzerga ishonib bo'lmaydi
    oqim = s; trek = t; E.ulandi = true;
    if (davom) davom();
    t.addEventListener("ended", uzildi);
    v.srcObject = s;
    v.play().catch(() => {});            // kutilmaydi: to'liq ekranga darhol o'tish kerak
    return "";
  };
  function uzildi() {
    if (!E.ulandi) return;
    E.ulandi = false; E.tugat();
    oqim.getTracks().forEach(x => x.stop());
    v.srcObject = null;
    o.onUzildi && o.onUzildi();
  }
  E.uz = () => { const f = o.onUzildi; o.onUzildi = null; uzildi(); o.onUzildi = f; };

  /* --- rasmni sahifa o'lchamida olish --- */
  const ol = (c, x, bal) => {            // sahifaning tepadan bal css px qismi
    const s = v.videoWidth / innerWidth, h = Math.max(1, Math.round(bal * c.width / innerWidth));
    if (c.height !== h) c.height = h;
    x.drawImage(v, 0, y0, v.videoWidth, bal * s, 0, 0, c.width, h);
    return x.getImageData(0, 0, c.width, h).data;
  };
  const uzoq = (d, i, r) => Math.abs(d[i] - r[0]) + Math.abs(d[i + 1] - r[1]) + Math.abs(d[i + 2] - r[2]);

  /* --- 1. shu ekranmi --- */
  const NAQSH = 16, RANG = [[29, 79, 145], [240, 178, 40]];
  async function tanish() {
    const b = Array.from({ length: NAQSH }, (_, i) => i % 2).sort(() => Math.random() - 0.5);
    const n = o.parda.querySelector("i");
    n.replaceChildren(...b.map(k => { const u = document.createElement("u"); u.style.background = `rgb(${RANG[k]})`; return u; }));
    n.style.height = KAFT / kat() + "px";
    n.hidden = false;
    let topildi = false;
    for (let t = Date.now(); !topildi && Date.now() - t < 2500;) {
      await kut(80);
      if (!v.videoWidth) continue;
      const s = v.videoWidth / innerWidth;
      // Mac'da kamera o'yig'i yonidagi qora joy rasmga kiradi, sahifa esa undan pastda turadi
      for (const y of new Set([0, Math.max(0, Math.round(v.videoHeight - innerHeight * s))])) {
        y0 = y;
        const q = n.getBoundingClientRect().height, d = ol(c2, x2, q), qat = c2.height >> 1;
        let mos = 0;
        for (let i = 0; i < NAQSH; i++) if (uzoq(d, 4 * (qat * W2 + Math.round((i + 0.5) * W2 / NAQSH)), RANG[b[i]]) < 150) mos++;
        if (mos >= 10) { topildi = true; break; }
      }
    }
    n.hidden = true;
    return topildi;
  }

  /* --- 2. tepadagi yo'lak --- */
  // Yo'lakdagi o'z yozuvimiz va tugmamiz chetlab o'tiladi, qolgan hamma nuqta bir xil rangda bo'lishi kerak
  function yolakda(el) {
    const q = el.getBoundingClientRect(), bal = Math.min(q.height - 3, KAFT / kat());
    if (q.top > 1 || bal < 10) return 0;
    const d = ol(c2, x2, bal), g = W2 / innerWidth, H2 = c2.height;
    const chet = [...el.querySelectorAll("[data-oz]")].map(e => e.getBoundingClientRect()).map(r => [r.left - 5, r.top - 5, r.right + 5, r.bottom + 5].map(z => z * g));
    chet.push([sich[0] - 34, sich[1] - 34, sich[0] + 34, sich[1] + 34].map(z => z * g));
    const ichida = (x, y) => chet.some(r => x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3]);
    // Monitor rangni biroz o'zgartirishi mumkin, shuning uchun asosiy rang rasmning o'zidan olinadi (o'rtancha qiymat)
    const N = [[], [], []];
    for (let x = 20; x < W2 - 20; x += 7) for (let y = 2; y < H2; y += 5) if (!ichida(x, y)) { const i = 4 * (y * W2 + x); for (let k = 0; k < 3; k++) N[k].push(d[i + k]); }
    if (N[0].length < 20) return 0;
    const r = N.map(a => a.sort((p, q) => p - q)[a.length >> 1]);
    const asl = rangi(getComputedStyle(el).backgroundColor);
    if (uzoq(r, 0, asl) > 130) return 999;                 // yo'lakning o'zi ko'rinmayapti: ustini boshqa oyna yopgan
    let n = 0;
    for (let x = 14; x < W2 - 14; x++) for (let y = 1; y < H2 - 1; y++) if (uzoq(d, 4 * (y * W2 + x), r) > 26 && !ichida(x, y)) n++;
    return n;
  }

  /* --- 3. o'zi qimirlayotgan narsa --- */
  const yop = (r, ms = 800, p = 6) => {
    if (!r || !r.width || !r.height) return;
    if (r.width * r.height > innerWidth * innerHeight * 0.55) { hammasi = Math.max(hammasi, Date.now() + ms); return; }
    pardalar.push([r.left - p, r.top - p, r.right + p, r.bottom + p, Date.now() + ms]);
    if (pardalar.length > 300) pardalar.splice(0, 100);
  };
  const elni = (e, ms) => { if (e && e.nodeType === 3) e = e.parentElement; if (e && e.getBoundingClientRect) yop(e.getBoundingClientRect(), ms); };
  function qimir() {
    const now = Date.now();
    const j = [scrollY, document.documentElement.scrollHeight, innerWidth, innerHeight].join();
    if (j !== joylashuv) { joylashuv = j; hammasi = Math.max(hammasi, now + 800); }
    for (const a of document.getAnimations()) if (a.playState === "running" && a.effect) elni(a.effect.target, 800);
    for (const u of document.querySelectorAll("video")) if (!u.paused || u.seeking) elni(u, 1000);
    const d = ol(c1, x1, innerHeight), g = W / innerWidth, H1 = c1.height, e = oldingi;
    oldingi = d;
    if (!e || e.length !== d.length || now < hammasi) return null;
    pardalar = pardalar.filter(r => r[4] > now);
    const P = pardalar.slice(), z = 1 / kat(), orta = innerWidth / 2;
    if (now - sich[2] < 1000) P.push([sich[0] - 48, sich[1] - 48, sich[0] + 48, sich[1] + 48]);
    if (now - tepada < 6000) P.push([orta - 60 * z, 0, orta + 60 * z, 110 * z]);             // sichqon tepaga borsa chiqadigan × tugmasi
    const R = P.map(r => [r[0] * g, r[1] * g, r[2] * g, r[3] * g]);
    let eng = null;
    for (let cy = 0; cy + K <= H1; cy += K) for (let cx = 0; cx + K <= W; cx += K) {
      if (R.some(r => cx + K > r[0] && cx < r[2] && cy + K > r[1] && cy < r[3])) continue;
      let n = 0, ust = 0;
      for (let y = cy; y < cy + K; y++) for (let x = cx; x < cx + K; x++) {
        const i = 4 * (y * W + x);
        if (Math.abs(d[i] - e[i]) + Math.abs(d[i + 1] - e[i + 1]) + Math.abs(d[i + 2] - e[i + 2]) > 30) { n++; ust |= 1 << (x - cx); }
      }
      // Miltillovchi kursor bir-ikki ustun joy oladi, u hisobga olinmaydi
      const u = ust.toString(2).replace(/0/g, "").length;
      if (n >= 5 && u >= 3 && (!eng || n > eng[2])) eng = [cx, cy, n];
    }
    return eng;
  }

  // Uzluksiz qimirlayaptimi: oxirgi 3 soniyaning har birida kamida 2 marta. Xabarnoma va brauzerning "Chiqish uchun Esc"
  // yozuvi chiqib yo'qoladi, orada qimirlamay turadi. Esc yozuvi tepada, o'rtada, 45-100 px da: u yerda 4 soniya kutiladi
  const atrof = q => izlar.filter(t => Math.hypot(t[0] - q[0], t[1] - q[1]) < 60);
  function doimiy(q) {
    const now = Date.now();
    izlar = izlar.filter(t => now - t[2] < 5000);
    if (!q) return 0;
    izlar.push([q[0], q[1], now]);
    const L = atrof(q), z = W / innerWidth / kat(), esc = q[1] > 30 * z && q[1] < 130 * z && Math.abs(q[0] - W / 2) < 420 * z;
    for (let k = 0; k < (esc ? 4 : 3); k++) if (L.filter(t => now - t[2] >= k * 1000 && now - t[2] < (k + 1) * 1000).length < 2) return 0;
    return L[0][2];
  }

  function tik() {
    if (!ish) return;
    const now = Date.now();
    if (!trek || trek.readyState !== "live") return uzildi();
    if (trek.muted) { uzukAt = uzukAt || now; if (now - uzukAt > 2000) return uzildi(); return; }
    uzukAt = 0;
    if (!v.videoWidth) return;
    if (yolakda(o.yolak) >= 24) { if (!tepaN++) tepaAt = now; } else tepaN = 0;
    if (tepaN >= 3) return topildi(tepaAt - 1500);
    const t = doimiy(qimir());
    if (t) topildi(t - 1500);
  }
  function topildi(t) {
    const bosh = Date.now() - boshAt < 8000;
    E.tugat();
    o.onTopildi("belgi", bosh ? 1 : t);                    // endigina ochilgan bo'lsa, hammasi shu dasturniki bo'lishi mumkin
  }

  /* --- boshlash: to'liq ekranga o'tilgach, yozish maydoni ochilishidan oldin --- */
  E.boshla = async () => {
    E.tugat();
    const s = o.parda;
    s.hidden = false; boshAt = Date.now(); sichTozala();
    try {
      if (!await tanish()) return "boshqa";
      // Butun ekranni bir xil rang yopib turibdi: qimirlab turgan narsa begona. Brauzerning "Esc" xabari chiqadi-yu, qimirlamay turadi
      await kut(200);
      let n = 0, belgi = 0;
      oldingi = null; hammasi = 0; joylashuv = [scrollY, document.documentElement.scrollHeight, innerWidth, innerHeight].join();
      for (let i = 0; i < 11; i++) {
        if (yolakda(s) >= 24) n++;
        const q = qimir();
        doimiy(q);
        if (q && atrof(q).length >= 8) belgi = 1;         // 10 ta solishtirishdan 8 tasida qimirlagan
        await kut(160);
      }
      return n >= 4 || belgi ? "belgi" : "";
    } finally { s.hidden = true; }
  };
  const sichTozala = () => { oldingi = null; izlar = []; tepaN = 0; pardalar = []; hammasi = 0; };
  E.kuzat = () => { sichTozala(); hammasi = Date.now() + 700; clearInterval(ish); ish = setInterval(tik, 200); };
  E.tugat = () => { clearInterval(ish); ish = 0; };

  /* --- sahifaning o'z o'zgarishlari --- */
  const faol = f => e => { if (ish || !o.parda.hidden) f(e); };
  E.ulashOyna = w => {
    const ich = w !== window;
    w.addEventListener("pointermove", faol(e => {
      const r = ich ? w.frameElement.getBoundingClientRect() : { left: 0, top: 0 };
      sich = [e.clientX + r.left, e.clientY + r.top, Date.now()];
      if (sich[1] < 6) tepada = Date.now();
    }), true);
    if (ich) {
      // Yozilayotganda faqat o'sha xatboshi chetlab o'tiladi: belgi matnning boshqa joyida tursa ham seziladi
      const D = w.document, hammasini = () => elni(w.frameElement, 800);
      let boy = 0;
      w.addEventListener("scroll", faol(hammasini), true);
      w.addEventListener("focus", faol(hammasini), true);
      D.addEventListener("selectionchange", faol(() => { const s = D.getSelection(); if (s && !s.isCollapsed) hammasini(); }), true);
      new MutationObserver(faol(L => {
        const h = D.body.scrollHeight, f = w.frameElement.getBoundingClientRect();
        if (h !== boy) { boy = h; return hammasini(); }
        for (const m of L) {
          const e = m.target.nodeType === 3 ? m.target.parentElement : m.target;
          if (!e || !e.closest) continue;
          let b = e;
          while (b.parentElement && b.parentElement !== D.body && b !== D.body) b = b.parentElement;
          if (b === D.body || b === D.documentElement || b === D.head) { if (m.type === "childList") hammasini(); continue; }
          const q = b.getBoundingClientRect();
          yop({ left: q.left + f.left, top: q.top + f.top, right: q.right + f.left, bottom: q.bottom + f.top, width: q.width, height: q.height }, 800, 14);
        }
      })).observe(D, { subtree: true, childList: true, characterData: true, attributes: true });
    }
    // Ovoz va yorug'lik tugmasi kompyuterning o'z belgisini chiqaradi
    w.addEventListener("keydown", faol(e => { if (/Volume|Brightness|Media/.test(e.key + e.code)) { hammasi = Math.max(hammasi, Date.now() + 3500); tepaN = -12; } }), true);
  };
  E.ulashOyna(window);
  for (const t of ["pointerover", "pointerout", "focusin", "focusout", "input"]) document.addEventListener(t, faol(e => elni(e.target.closest ? e.target.closest("button,a,label,li,select,input,textarea,[role]") || e.target : null, 600)), true);
  document.addEventListener("scroll", faol(e => e.target === document ? hammasi = Math.max(hammasi, Date.now() + 700) : elni(e.target, 700)), true);
  new MutationObserver(faol(L => { for (const m of L) if (!o.parda.contains(m.target)) { elni(m.target); m.addedNodes.forEach(x => elni(x)); } }))
    .observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true });
  return E;
}
EkranKuzat.telefon = /Android|iPhone|iPad|Mobile/i.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform));
