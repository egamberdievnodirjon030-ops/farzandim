// Mushaf sahifalari va pergament matnlari — haqiqiy oyat/duo matni bilan (Amiri shrifti)
import { createRequire } from "node:module";
import path from "node:path";
import fs from "node:fs";
import { fileURLToPath } from "node:url";
const require = createRequire(import.meta.url);
const { chromium } = require("/opt/node22/lib/node_modules/playwright");
const D = path.join(path.dirname(fileURLToPath(import.meta.url)), "tex");
const F = fs.readFileSync(path.join(D, "amiri.ttf")).toString("base64");
const e = (n) => `<b>${String(n).replace(/\d/g, (d) => "٠١٢٣٤٥٦٧٨٩"[d])}</b>`;
const BSM = "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ";
const P = {
  quran_r: ["سُورَةُ الْفَاتِحَةِ", "", `${BSM} ${e(1)} الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ ${e(2)} الرَّحْمَٰنِ الرَّحِيمِ ${e(3)} مَالِكِ يَوْمِ الدِّينِ ${e(4)} إِيَّاكَ نَعْبُدُ وَإِيَّاكَ نَسْتَعِينُ ${e(5)} اهْدِنَا الصِّرَاطَ الْمُسْتَقِيمَ ${e(6)} صِرَاطَ الَّذِينَ أَنْعَمْتَ عَلَيْهِمْ غَيْرِ الْمَغْضُوبِ عَلَيْهِمْ وَلَا الضَّالِّينَ ${e(7)}`, 60],
  quran_l: ["سُورَةُ الْبَقَرَةِ", BSM, `الم ${e(1)} ذَٰلِكَ الْكِتَابُ لَا رَيْبَ ۛ فِيهِ ۛ هُدًى لِلْمُتَّقِينَ ${e(2)} الَّذِينَ يُؤْمِنُونَ بِالْغَيْبِ وَيُقِيمُونَ الصَّلَاةَ وَمِمَّا رَزَقْنَاهُمْ يُنْفِقُونَ ${e(3)} وَالَّذِينَ يُؤْمِنُونَ بِمَا أُنْزِلَ إِلَيْكَ وَمَا أُنْزِلَ مِنْ قَبْلِكَ وَبِالْآخِرَةِ هُمْ يُوقِنُونَ ${e(4)}`, 54],
  kursi: ["آيَةُ الْكُرْسِيِّ", "", `اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ ۚ لَا تَأْخُذُهُ سِنَةٌ وَلَا نَوْمٌ ۚ لَهُ مَا فِي السَّمَاوَاتِ وَمَا فِي الْأَرْضِ ۗ مَنْ ذَا الَّذِي يَشْفَعُ عِنْدَهُ إِلَّا بِإِذْنِهِ ۚ يَعْلَمُ مَا بَيْنَ أَيْدِيهِمْ وَمَا خَلْفَهُمْ ۖ وَلَا يُحِيطُونَ بِشَيْءٍ مِنْ عِلْمِهِ إِلَّا بِمَا شَاءَ ۚ وَسِعَ كُرْسِيُّهُ السَّمَاوَاتِ وَالْأَرْضَ ۖ وَلَا يَئُودُهُ حِفْظُهُمَا ۚ وَهُوَ الْعَلِيُّ الْعَظِيمُ`, 47],
  muavvizat: ["", "", `<i>سُورَةُ الْإِخْلَاصِ</i>${BSM}<br>قُلْ هُوَ اللَّهُ أَحَدٌ ${e(1)} اللَّهُ الصَّمَدُ ${e(2)} لَمْ يَلِدْ وَلَمْ يُولَدْ ${e(3)} وَلَمْ يَكُنْ لَهُ كُفُوًا أَحَدٌ ${e(4)}<i>سُورَةُ الْفَلَقِ</i>${BSM}<br>قُلْ أَعُوذُ بِرَبِّ الْفَلَقِ ${e(1)} مِنْ شَرِّ مَا خَلَقَ ${e(2)} وَمِنْ شَرِّ غَاسِقٍ إِذَا وَقَبَ ${e(3)} وَمِنْ شَرِّ النَّفَّاثَاتِ فِي الْعُقَدِ ${e(4)} وَمِنْ شَرِّ حَاسِدٍ إِذَا حَسَدَ ${e(5)}`, 38],
  kahf: ["سُورَةُ الْكَهْفِ", BSM, `الْحَمْدُ لِلَّهِ الَّذِي أَنْزَلَ عَلَىٰ عَبْدِهِ الْكِتَابَ وَلَمْ يَجْعَلْ لَهُ عِوَجًا ${e(1)} قَيِّمًا لِيُنْذِرَ بَأْسًا شَدِيدًا مِنْ لَدُنْهُ وَيُبَشِّرَ الْمُؤْمِنِينَ الَّذِينَ يَعْمَلُونَ الصَّالِحَاتِ أَنَّ لَهُمْ أَجْرًا حَسَنًا ${e(2)} مَاكِثِينَ فِيهِ أَبَدًا ${e(3)}`, 54],
  mulk: ["سُورَةُ الْمُلْكِ", BSM, `تَبَارَكَ الَّذِي بِيَدِهِ الْمُلْكُ وَهُوَ عَلَىٰ كُلِّ شَيْءٍ قَدِيرٌ ${e(1)} الَّذِي خَلَقَ الْمَوْتَ وَالْحَيَاةَ لِيَبْلُوَكُمْ أَيُّكُمْ أَحْسَنُ عَمَلًا ۚ وَهُوَ الْعَزِيزُ الْغَفُورُ ${e(2)}`, 58],
  baqara2: ["سُورَةُ الْبَقَرَةِ", "", `آمَنَ الرَّسُولُ بِمَا أُنْزِلَ إِلَيْهِ مِنْ رَبِّهِ وَالْمُؤْمِنُونَ ۚ كُلٌّ آمَنَ بِاللَّهِ وَمَلَائِكَتِهِ وَكُتُبِهِ وَرُسُلِهِ لَا نُفَرِّقُ بَيْنَ أَحَدٍ مِنْ رُسُلِهِ ۚ وَقَالُوا سَمِعْنَا وَأَطَعْنَا ۖ غُفْرَانَكَ رَبَّنَا وَإِلَيْكَ الْمَصِيرُ ${e(285)}`, 52],
};
const css = `@font-face{font-family:A;src:url(data:font/ttf;base64,${F})}*{box-sizing:border-box}body{margin:0;width:900px;height:1290px;background:#f1e4c6;font-family:A;color:#1f130a;direction:rtl}
.p{position:absolute;inset:0;background:radial-gradient(120% 90% at 50% 45%,#f5ead0 0,#efdfbd 60%,#dcc597 100%)}
.f{position:absolute;inset:62px 58px;border:3px solid #a9782c;padding:8px}.f:before{content:"";position:absolute;inset:7px;border:20px solid transparent;border-image:repeating-linear-gradient(45deg,#1e5b49 0 9px,#c9a24d 9px 14px,#7a2a24 14px 23px,#c9a24d 23px 28px) 20}
.g{position:absolute;inset:38px;border:2px solid #a9782c;padding:22px 30px;display:flex;flex-direction:column}
h1{margin:0 0 14px;text-align:center;font-size:44px;font-weight:400;color:#f7ecd0;background:#1a5142;border:3px solid #c9a24d;outline:3px solid #1a5142;line-height:1.5;padding:2px 0 10px}
.b{text-align:center;font-size:44px;line-height:1.7}.t{flex:1;text-align:justify;text-align-last:center;line-height:2.02}b{display:inline-block;width:1.02em;height:1.02em;line-height:.88em;border-radius:50%;border:2.5px solid #b98a3a;text-align:center;text-align-last:center;font-size:.6em;font-weight:400;color:#7a2a24;vertical-align:.18em;margin:0 .1em}
i{display:block;font-style:normal;text-align:center;text-align-last:center;color:#f7ecd0;background:#1a5142;border:3px solid #c9a24d;line-height:1.5;margin:8px 0;padding-bottom:6px}`;
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 900, height: 1290 } });
for (const [k, [h, bs, t, s]] of Object.entries(P)) {
  await p.setContent(`<style>${css}</style><div class="p"></div><div class="f"><div class="g">${h ? `<h1>${h}</h1>` : ""}${bs ? `<div class="b">${bs}</div>` : ""}<div class="t" style="font-size:${s}px">${t}</div></div></div>`);
  await p.evaluate(() => document.fonts.ready);
  const over = await p.evaluate(() => { const g = document.querySelector(".g"); return g.scrollHeight - g.clientHeight; });
  await p.screenshot({ path: `${D}/${k}.png` });
  console.log(k, "ortiqcha:", over);
}
// Teri muqova
await p.setViewportSize({ width: 750, height: 1050 });
for (const [k, c1, c2] of [["cover1", "#1d4a3b", "#c69a45"], ["cover2", "#5a2014", "#cfa250"], ["cover3", "#22344f", "#c99c4b"]]) {
  let s = "";
  for (let i = 0; i < 16; i++) s += `<g transform="rotate(${i * 22.5})"><path d="M0-168Q34-120 0-72Q-34-120 0-168Z" fill="none" stroke="${c2}" stroke-width="5"/><circle cy="-188" r="7" fill="${c2}"/><path d="M0-66Q16-44 0-22Q-16-44 0-66Z" fill="${c2}"/></g>`;
  await p.setContent(`<body style="margin:0;background:${c1}"><svg width="750" height="1050" viewBox="-375 -525 750 1050"><rect x="-335" y="-485" width="670" height="970" fill="none" stroke="${c2}" stroke-width="7"/><rect x="-312" y="-462" width="624" height="924" fill="none" stroke="${c2}" stroke-width="3"/>${[[-1,-1],[1,-1],[1,1],[-1,1]].map(([a,b])=>`<g transform="translate(${a*312} ${b*462}) scale(${-a} ${-b})"><path d="M0 170Q20 60 90 90Q60 20 170 0" fill="none" stroke="${c2}" stroke-width="5"/><path d="M12 120Q30 30 120 12L12 12Z" fill="${c2}" opacity=".85"/></g>`).join("")}<ellipse rx="215" ry="290" fill="none" stroke="${c2}" stroke-width="5"/><g transform="scale(1 1.25)">${s}</g></svg>`);
  await p.screenshot({ path: `${D}/${k}.png` });
}
await b.close();
