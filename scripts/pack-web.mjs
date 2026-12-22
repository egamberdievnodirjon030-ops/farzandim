/** build:single natijasini (dist) kam fayl bilan nashr qilish uchun dist/w ga yig'adi: posterlar alohida, jonli sahnalar to'rttadan JSON to'plamda */
import fs from "node:fs";
import path from "node:path";
const D = path.resolve("dist");
const W = path.join(D, "w");
fs.rmSync(W, { recursive: true, force: true });
fs.mkdirSync(path.join(W, "art"), { recursive: true });
for (const f of fs.readdirSync(D)) if (!["art", "w", "icon-512.png"].includes(f)) fs.cpSync(path.join(D, f), path.join(W, f), { recursive: true });
const scenes = new Map();
for (const f of fs.readdirSync(path.join(D, "art")).sort()) {
  if (f.endsWith(".webp")) fs.copyFileSync(path.join(D, "art", f), path.join(W, "art", f));
  else {
    const k = f.slice(0, f.indexOf("."));
    scenes.set(k, [...(scenes.get(k) || []), f]);
  }
}
const index = {};
const keys = [...scenes.keys()];
let n = 0;
for (let i = 0; i < keys.length; i += 4, n++) {
  const pack = {};
  for (const k of keys.slice(i, i + 4)) {
    index[k] = n;
    for (const f of scenes.get(k)) pack[f] = `data:image/avif;base64,${fs.readFileSync(path.join(D, "art", f)).toString("base64")}`;
  }
  fs.writeFileSync(path.join(W, "art", `p${n}.json`), JSON.stringify(pack));
}
fs.writeFileSync(path.join(W, "art", "pack.json"), JSON.stringify(index));
const count = fs.readdirSync(W, { recursive: true, withFileTypes: true }).filter((x) => x.isFile()).length;
console.log(`${keys.length} sahna, ${n} to'plam, jami ${count} fayl`);
