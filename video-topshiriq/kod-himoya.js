/* Sahifa kodini ochishdan himoya: F12, "Посмотреть код" (Inspect), Ctrl+U.

   Tugmalar va o'ng tugma menyusi yopiladi. Dasturchi oynasi baribir ochilsa (masalan, brauzer menyusidan),
   ikkita yordamchi oqim orqali bilinadi: biri oddiy javob beradi, ikkinchisida "debugger" bor.
   Dasturchi oynasi ochiq bo'lsa, faqat ikkinchisi to'xtab qoladi. Sahifaning o'zi qotmaydi.

   const K = KodHimoya({ faol, onUrinish, onHolat(ochiq), onTeskari(soni) });
   K.ulash(oyna)  K.ochiq
   K.muzlat()     shu paytdan sahifaga tashqaridan kiritilgan har qanday o'zgarish darhol qaytariladi
   K.oz(fn)       sahifaning o'z o'zgarishi (qaytarilmaydi)
   K.bosh()       muzlatishni to'xtatadi */
function KodHimoya(o) {
  const K = { ochiq: false };

  /* --- tugmalar va o'ng tugma --- */
  const kodTugma = e => {
    if (e.key === "F12") return true;
    const m = e.ctrlKey || e.metaKey, c = e.code;
    if (m && !e.altKey && !e.shiftKey && c === "KeyU") return true;                              // sahifa kodi
    if (m && e.shiftKey && ["KeyI", "KeyJ", "KeyC", "KeyK", "KeyE"].includes(c)) return true;    // Windows, Linux
    return e.metaKey && e.altKey && ["KeyI", "KeyJ", "KeyC", "KeyU", "KeyK"].includes(c);        // Mac
  };
  K.ulash = w => {
    w.addEventListener("keydown", e => {
      if (!o.faol() || !e.isTrusted || !kodTugma(e)) return;
      e.preventDefault(); e.stopImmediatePropagation();
      if (!e.repeat) o.onUrinish();
    }, true);
    w.addEventListener("contextmenu", e => { if (o.faol()) e.preventDefault(); }, true);
  };
  K.ulash(window);

  /* --- dasturchi oynasi ochiqmi --- */
  let oddiy, tuzoq, kut = null, toza = 0, n = 0;
  // "Deactivate breakpoints" bosilsa, tuzoq to'xtamay qoladi. Oyna haqiqatan yopilganini konsol tezligi tasdiqlaydi:
  // oyna ochiqligida katta jadval 30-50 ms, yopiqligida 0,2-2 ms oladi (Chrome, Edge)
  const konsolOchiq = () => {
    if (!/Chrome\//.test(navigator.userAgent)) return false;
    const q = Array.from({ length: 60 }, () => Object.fromEntries(Array.from({ length: 60 }, (_, i) => [i, i])));
    let m = Infinity;
    for (let k = 0; k < 3; k++) {
      const a = performance.now();
      for (let i = 0; i < 8; i++) console.table(q);
      m = Math.min(m, performance.now() - a);
    }
    console.clear();
    return m > 12;
  };
  const belgi = v => { if (v !== K.ochiq) { K.ochiq = v; o.onHolat(v); } };
  try {
    const oqim = s => new Worker(URL.createObjectURL(new Blob([s], { type: "text/javascript" })));
    oddiy = oqim("onmessage=e=>postMessage(e.data);postMessage(0)");
    tuzoq = oqim("onmessage=e=>{debugger;postMessage(e.data)};postMessage(0)");
    let tayyor = 0;
    oddiy.onmessage = e => { if (!e.data) tayyor++; else if (kut && kut.n === e.data) kut.oddiy++; };
    tuzoq.onmessage = e => {
      if (!e.data) { tayyor++; return; }
      const sekin = kut && kut.oddiy >= 3;
      kut = null;
      toza = sekin ? 0 : toza + 1;
      if (toza >= 2 && K.ochiq && !konsolOchiq()) belgi(false);     // to'xtovsiz ikki javob: oyna yopilgan
    };
    setInterval(() => {
      if (tayyor < 2 || document.hidden || !(K.ochiq || o.faol())) return;
      if (!kut) { kut = { n: ++n, oddiy: 0 }; tuzoq.postMessage(n); }
      // Kompyuter sekinlashsa, ikkala oqim ham kechikadi. Faqat tuzoq javob bermasa, oyna ochiq.
      else if (kut.oddiy >= 3) belgi(true);
      oddiy.postMessage(kut.n);
    }, 300);
  } catch (e) { /* Worker yo'q: faqat tugmalar yopiladi */ }

  /* --- muzlatish --- */
  const SOZ = { subtree: true, childList: true, attributes: true, attributeOldValue: true, characterData: true, characterDataOldValue: true };
  let bor = false, ichida = false, uslub = [];
  const tashla = t => {
    const el = t.nodeType === 1 ? t : t.parentElement;
    return el && el.closest("#toast, .tox, .tox-tinymce-aux");
  };
  const qaytar = L => {
    L = L.filter(r => !tashla(r.target));
    if (!L.length) return;
    for (const r of L.reverse()) {
      if (r.type === "attributes") {
        if (r.oldValue === null) r.target.removeAttributeNS(r.attributeNamespace, r.attributeName);
        else r.target.setAttributeNS(r.attributeNamespace, r.attributeName, r.oldValue);
      } else if (r.type === "characterData") r.target.data = r.oldValue;
      else {
        r.addedNodes.forEach(x => x.parentNode === r.target && r.target.removeChild(x));
        r.removedNodes.forEach(x => r.target.insertBefore(x, r.nextSibling && r.nextSibling.parentNode === r.target ? r.nextSibling : null));
      }
    }
    kuz.takeRecords();
    o.onTeskari(1);
  };
  const kuz = new MutationObserver(qaytar);
  const matn = s => { try { return [...s.sheet.cssRules].map(r => r.cssText).join(""); } catch (e) { return ""; } };
  K.muzlat = () => {
    if (bor) return;
    bor = true;
    uslub = [...document.querySelectorAll("style")].map(s => [s, s.textContent, matn(s)]);
    kuz.observe(document.body, SOZ);
  };
  K.bosh = () => { if (!bor) return; K.uslub(); qaytar(kuz.takeRecords()); kuz.disconnect(); bor = false; };
  // "Styles" oynasidagi o'zgarish DOM'da ko'rinmaydi, shuning uchun qoidalar alohida solishtiriladi
  K.uslub = () => {
    if (!bor) return;
    for (const [s, asl, q] of uslub) if (matn(s) !== q || s.textContent !== asl || !s.isConnected) {
      if (!s.isConnected) document.head.append(s);
      s.textContent = asl;
      if (s.disabled) s.disabled = false;
      o.onTeskari(1);
    }
  };
  K.oz = fn => {
    if (!bor || ichida) return fn();
    qaytar(kuz.takeRecords());
    ichida = true;
    try { return fn(); } finally { ichida = false; kuz.takeRecords(); }
  };
  return K;
}
