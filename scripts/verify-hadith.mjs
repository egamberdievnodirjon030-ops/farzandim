// Ilovadagi har bir hadis iqtibosini asl arabcha matn bilan solishtiradi.
// Foydalanish: node scripts/verify-hadith.mjs [kesh_papkasi]
// Manba: github.com/fawazahmed0/hadith-api (Buxoriy, Muslim, Abu Dovud, Termiziy, Nasoiy, Ibn Moja)
import fs from 'node:fs';
import path from 'node:path';

const CACHE = process.argv[2] || path.join(process.cwd(), '.hadith-cache');
const BASE = 'https://raw.githubusercontent.com/fawazahmed0/hadith-api/1';
const BOOKS = ['bukhari', 'muslim', 'abudawud', 'tirmidhi', 'nasai', 'ibnmajah'];
fs.mkdirSync(CACHE, { recursive: true });

async function load(file, url) {
  const p = path.join(CACHE, file);
  if (!fs.existsSync(p)) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(url + ' ' + r.status);
    fs.writeFileSync(p, Buffer.from(await r.arrayBuffer()));
  }
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

const norm = (s) =>
  s
    .replace(/[ً-ٰٟـۖ-ۭ‏‎]/g, '')
    .replace(/[إأآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ؤ/g, 'و').replace(/ئ/g, 'ي')
    .replace(/ﷺ/g, ' صلى الله عليه وسلم ')
    .replace(/[^ء-ي ]/g, ' ').replace(/\s+/g, ' ').trim();

const info = await load('info.json', `${BASE}/info.json`);
const texts = {};
for (const b of BOOKS) {
  const ed = await load(`ara-${b}.json`, `${BASE}/editions/ara-${b}.min.json`);
  const map = new Map();
  const an = b === 'muslim' ? new Map(info.muslim.hadiths.map((h) => [h.hadithnumber, h.arabicnumber])) : null;
  for (const h of ed.hadiths) {
    const num = Math.floor(an ? an.get(h.hadithnumber) : h.hadithnumber);
    if (!Number.isFinite(num)) continue;
    map.set(num, (map.get(num) || '') + ' ' + norm(h.text));
  }
  texts[b] = map;
}

const mods = await Promise.all([1, 2, 3, 4].map((i) => import(path.join(process.cwd(), `src/data/sunnah-${i}.ts`))));
const all = mods.flatMap((m) => Object.values(m)[0]);

function score(ar, hay) {
  const segs = norm(ar.replace(/\.\.\./g, '|').replace(/[،:«»؟!.]/g, '|')).split('|');
  let tot = 0, hit = 0;
  for (const seg of segs.flatMap((s) => s.split('  '))) {
    const w = seg.trim().split(' ').filter(Boolean);
    for (let i = 0; i + 3 <= w.length; i++) { tot++; if (hay.includes(w.slice(i, i + 3).join(' '))) hit++; }
  }
  return tot ? hit / tot : 1;
}

let bad = 0, checked = 0;
for (const s of all) {
  for (const h of [s.hadith, ...(s.more || [])]) {
    for (const [b, n] of h.refs) {
      if (!BOOKS.includes(b) || n == null) continue;
      checked++;
      // Buxoriy nashrlarida raqamlash bir necha raqamga siljishi mumkin; Muslimda kichik raqamlar (a, b) farqi bor
      const span = b === 'bukhari' ? 8 : 1;
      const own = (texts[b].get(n) || '').trim();
      if (!own) { console.log(`? ${s.id} → ${b} ${n}: manba nashrida bu raqam bo'sh (tekshirib bo'lmadi)`); continue; }
      const hay = Array.from({ length: span * 2 + 1 }, (_, i) => texts[b].get(n - span + i) || '').join(' ');
      const exact = score(h.ar, own);
      const near = score(h.ar, hay);
      if (exact < 0.6 && near < 0.6) {
        bad++;
        console.log(`${exact < 0.3 ? '✗' : '~'} ${s.id} → ${b} ${n}: ${(exact * 100) | 0}% (±${span}: ${(near * 100) | 0}%)`);
      }
    }
  }
}
console.log(`\nTekshirildi: ${checked} ta iqtibos, shubhali: ${bad}`);
