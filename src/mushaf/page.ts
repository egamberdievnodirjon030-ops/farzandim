/** Mushaf sahifasini chizadi: hoshiya, sarlavhalar va matn. Matn satrlari bosma nusxadagidek — hech narsa ko'chirilmaydi */
import { FONT, juzOf, suraOf, type Quran } from "./data";
import { isSign, wordsOf } from "./words";

export const PW = 1240;
export const PH = 1860;

const INK = "#1d140c";
const GOLD = "#a9781f";
const GOLD2 = "#d2a64a";
const GREEN = "#1f5c48";
const GREEN2 = "#123f32";
const BLUE = "#24506e";
const RED = "#9c3d2c";
const PAPER = "#f7efdc";
const F = (n: number) => `${n}px "${FONT}"`;
const AR = "٠١٢٣٤٥٦٧٨٩";
const ar = (n: number) => String(n).replace(/\d/g, (c) => AR[+c]);

type X = CanvasRenderingContext2D;

/** Sakkiz qirrali yulduz */
function star(x: X, cx: number, cy: number, r: number, k = 0.76, a0 = 0) {
  x.beginPath();
  for (let i = 0; i < 16; i++) {
    const a = a0 + (i / 16) * Math.PI * 2;
    const q = i % 2 ? r * k : r;
    x[i ? "lineTo" : "moveTo"](cx + Math.cos(a) * q, cy + Math.sin(a) * q);
  }
  x.closePath();
}

/** To'rt bargli gul */
function rose(x: X, cx: number, cy: number, r: number, c1: string, c2: string) {
  for (let i = 0; i < 8; i++) {
    const a = (i * Math.PI) / 4;
    x.save();
    x.translate(cx, cy);
    x.rotate(a);
    x.beginPath();
    x.moveTo(0, 0);
    x.bezierCurveTo(r * 0.34, -r * 0.3, r * 0.3, -r * 0.8, 0, -r * (i % 2 ? 0.78 : 1));
    x.bezierCurveTo(-r * 0.3, -r * 0.8, -r * 0.34, -r * 0.3, 0, 0);
    x.fillStyle = i % 2 ? c2 : c1;
    x.fill();
    x.restore();
  }
  x.beginPath();
  x.arc(cx, cy, r * 0.2, 0, 7);
  x.fillStyle = GOLD2;
  x.fill();
}

/** Hoshiya tasmasi: o'ralgan novda, barg va gullar */
function band(x: X, len: number, w: number, bg: string) {
  x.fillStyle = bg;
  x.fillRect(0, 0, len, w);
  const n = Math.round(len / (w * 2.05));
  const s = len / n;
  const m = w / 2;
  x.lineWidth = w * 0.055;
  for (const f of [1, -1]) {
    x.strokeStyle = f > 0 ? GOLD2 : "rgba(210,166,74,.55)";
    x.beginPath();
    for (let i = 0; i <= n * 24; i++) {
      const q = (i / 24) * s;
      x.lineTo(q, m + f * Math.sin((i / 24) * Math.PI * 2) * w * 0.27);
    }
    x.stroke();
  }
  for (let i = 0; i < n; i++) {
    rose(x, (i + 0.25) * s, m, w * 0.31, "#f3e3bd", "#d98a68");
    rose(x, (i + 0.75) * s, m, w * 0.24, "#e8c877", "#8fb7a4");
  }
}

function frame(x: X, l: number, t: number, w: number, h: number, bw: number, bg: string) {
  x.save();
  x.beginPath();
  x.rect(l, t, w, h);
  x.rect(l + bw, t + bw, w - 2 * bw, h - 2 * bw);
  x.clip("evenodd");
  for (const [tx, ty, r, n] of [
    [l, t, 0, w],
    [l + w, t + h, Math.PI, w],
    [l, t + h, -Math.PI / 2, h],
    [l + w, t, Math.PI / 2, h],
  ]) {
    x.save();
    x.translate(tx, ty);
    x.rotate(r);
    x.beginPath(); // burchaklar 45° da tutashadi
    x.moveTo(0, 0);
    x.lineTo(n, 0);
    x.lineTo(n - bw, bw);
    x.lineTo(bw, bw);
    x.clip();
    band(x, n, bw, bg);
    x.restore();
  }
  x.restore();
  for (const [a, b] of [[l, t], [l + w, t], [l, t + h], [l + w, t + h]]) {
    const cx = a + (a === l ? bw / 2 : -bw / 2);
    const cy = b + (b === t ? bw / 2 : -bw / 2);
    x.fillStyle = GREEN2;
    x.fillRect(cx - bw / 2, cy - bw / 2, bw, bw);
    star(x, cx, cy, bw * 0.46, 0.7);
    x.fillStyle = GOLD2;
    x.fill();
    rose(x, cx, cy, bw * 0.3, "#f3e3bd", "#c96f52");
  }
  const ln = (o: number, k: number, c: string) => {
    x.strokeStyle = c;
    x.lineWidth = k;
    x.strokeRect(l + o, t + o, w - 2 * o, h - 2 * o);
  };
  ln(0, 5, GOLD);
  ln(bw, 5, GOLD);
  ln(-9, 2, GREEN);
  ln(bw + 9, 2, GREEN);
}

/** Sura sarlavhasi */
function title(x: X, d: Quran, sura: number, y: number, l: number, w: number, h: number) {
  const t = y - h / 2;
  const g = x.createLinearGradient(0, t, 0, t + h);
  g.addColorStop(0, "#276b55");
  g.addColorStop(1, GREEN2);
  x.fillStyle = g;
  x.fillRect(l, t, w, h);
  x.save();
  x.beginPath();
  x.rect(l, t, w, h);
  x.clip();
  for (const s of [-1, 1]) {
    // yon naqsh
    const cx = l + w / 2 + s * (w / 2 - h * 0.72);
    star(x, cx, y, h * 0.46, 0.72);
    x.fillStyle = "rgba(210,166,74,.95)";
    x.fill();
    star(x, cx, y, h * 0.38, 0.72);
    x.fillStyle = BLUE;
    x.fill();
    rose(x, cx, y, h * 0.33, "#f3e3bd", "#d98a68");
    for (let i = 0; i < 5; i++) {
      x.beginPath();
      x.arc(cx - s * (h * 0.62 + i * h * 0.2), y, h * (0.085 - i * 0.013), 0, 7);
      x.fillStyle = GOLD2;
      x.fill();
    }
  }
  x.restore();
  // oq kartush
  const cw = w * 0.52;
  const cx = l + w / 2;
  const r = h * 0.38;
  x.beginPath();
  x.moveTo(cx - cw / 2, y);
  x.quadraticCurveTo(cx - cw / 2 + r * 0.55, y - r * 0.12, cx - cw / 2 + r, y - r);
  x.lineTo(cx + cw / 2 - r, y - r);
  x.quadraticCurveTo(cx + cw / 2 - r * 0.55, y - r * 0.12, cx + cw / 2, y);
  x.quadraticCurveTo(cx + cw / 2 - r * 0.55, y + r * 0.12, cx + cw / 2 - r, y + r);
  x.lineTo(cx - cw / 2 + r, y + r);
  x.quadraticCurveTo(cx - cw / 2 + r * 0.55, y + r * 0.12, cx - cw / 2, y);
  x.closePath();
  x.fillStyle = "#fbf4e2";
  x.fill();
  x.strokeStyle = GOLD2;
  x.lineWidth = 5;
  x.stroke();
  x.strokeStyle = GOLD;
  x.lineWidth = 5;
  x.strokeRect(l, t, w, h);
  x.strokeStyle = "rgba(210,166,74,.6)";
  x.lineWidth = 2;
  x.strokeRect(l + 9, t + 9, w - 18, h - 18);
  x.fillStyle = INK;
  x.textAlign = "center";
  let f = h * 0.52;
  x.font = F(f);
  const tx = `سُورَةُ ${d.s[sura - 1][0]}`;
  const mw = x.measureText(tx).width;
  if (mw > cw - 2.4 * r) x.font = F((f *= (cw - 2.4 * r) / mw));
  x.fillText(tx, cx, y + f * 0.24);
}

const isMark = (t: string) => t.charCodeAt(0) === 0x06dd;

/** Tilovat paytida so'zlar ko'rinishi (k — so'zning mushafdagi tartib raqami) */
export interface Look {
  /** yoddan o'qishda hali aytilmagan so'z */
  hide(k: number): boolean;
  /** now — hozir o'qilayotgan, slip — xato, owed — tushib qolgan, soft — noaniq eshitilgan */
  tint(k: number): "read" | "now" | "slip" | "owed" | "soft" | null;
}
const TINT = { read: "rgba(52,122,92,.13)", now: "rgba(222,158,44,.42)", slip: "rgba(196,54,36,.2)", owed: "rgba(224,140,30,.26)", soft: "rgba(120,92,40,.12)" };
const EDGE = { slip: "#b5301c", owed: "#c27a12", soft: "rgba(140,104,44,.75)" } as Record<string, string>;

/** Yumaloq burchakli to'rtburchak; eski WebView'da (99 dan past) — oddiy */
function slab(x: X, l: number, t: number, w: number, h: number, r: number) {
  x.beginPath();
  if (r && x.roundRect) x.roundRect(l, t, w, h, r);
  else x.rect(l, t, w, h);
  x.fill();
}

/** Bitta satr: so'zlar oralig'i (kerak bo'lsa eni) satrni to'ldirguncha tekis taqsimlanadi. k0 — birinchi so'zining raqami */
function line(x: X, s: string, y: number, cx: number, w: number, f: number, mid: boolean, look?: Look | null, k0 = 0) {
  x.font = F(f);
  x.textAlign = "right";
  const t = s.split(" ");
  const ws = t.map((q) => x.measureText(q).width);
  const sum = ws.reduce((a, b) => a + b, 0);
  const sp = f * 0.215;
  let k = 1;
  let gap = sp;
  let full = sum + sp * (t.length - 1);
  if (!mid) {
    // avval oraliq (0,13–0,42 em), yetmasa harflar eni o'zgaradi
    gap = Math.min(f * 0.42, Math.max(f * 0.13, (w - sum) / Math.max(1, t.length - 1)));
    k = w / (sum + gap * (t.length - 1));
    if (k > 1.08) {
      k = 1.08;
      gap = (w / k - sum) / (t.length - 1);
    }
    full = w / k;
  }
  x.save();
  x.translate(cx + (full * k) / 2, y);
  x.scale(k, 1);
  const at: number[] = [];
  let q = 0;
  ws.forEach((o) => {
    at.push(q);
    q -= o + gap;
  });
  const ks = look ? t.map((o) => (isSign(o) ? -1 : k0++)) : null;
  if (look && ks)
    ks.forEach((o, i) => {
      const c = o < 0 ? null : look.tint(o);
      if (!c) return;
      const l = at[i] - ws[i];
      // yonma-yon o'qilgan so'zlar uzluksiz tasma bo'lib ko'rinadi
      const pad = c === "read" ? gap / 2 + 0.3 : Math.min(gap / 2, f * 0.1);
      x.fillStyle = TINT[c];
      slab(x, l - pad, -f * 0.94, ws[i] + pad * 2, f * 1.42, c === "read" ? 0 : f * 0.16);
      if (EDGE[c]) {
        x.fillStyle = EDGE[c];
        x.fillRect(l, f * 0.4, ws[i], f * 0.055);
      }
    });
  t.forEach((o, i) => {
    if (look && ks && ks[i] >= 0 && look.hide(ks[i])) {
      x.fillStyle = "rgba(120,88,46,.45)";
      slab(x, at[i] - ws[i], f * 0.04, ws[i], f * 0.05, f * 0.03);
      return;
    }
    x.fillStyle = isMark(o) ? GOLD : o === "۞" ? RED : INK;
    x.fillText(o, at[i], 0);
  });
  x.restore();
}

const fits = new Map<number, number>();
/** Sahifaning harf o'lchami: satrlar o'rtacha hisobda hech cho'zilmay joylashadi */
function size(x: X, d: Quran, n: number, w: number) {
  const c = fits.get(n);
  if (c) return c;
  x.font = F(100);
  const a = d.p[n - 1].map((s) => x.measureText(s).width).filter((q) => q > 1150);
  a.sort((p, q) => p - q);
  const m = a.length ? a[Math.floor(a.length * 0.6)] : 1600;
  const f = Math.min(73, Math.max(58, (w / m) * 100));
  fits.set(n, f);
  return f;
}

/** 1–2-sahifalar: atrofi to'liq naqsh, matn o'rtadagi oynada */
function opening(x: X, l: number, t: number, w: number, h: number) {
  x.save();
  x.beginPath();
  x.rect(l, t, w, h);
  x.clip();
  x.fillStyle = GREEN;
  x.fillRect(l, t, w, h);
  const s = w / 7;
  for (let j = -1; j <= Math.ceil(h / s) + 1; j++)
    for (let i = 0; i <= 7; i++) {
      const cx = l + i * s;
      const cy = t + h / 2 + (j - Math.ceil(h / s) / 2) * s;
      star(x, cx, cy, s * 0.52, 0.72);
      x.fillStyle = GOLD2;
      x.fill();
      star(x, cx, cy, s * 0.47, 0.72);
      x.fillStyle = (i + j) % 2 ? BLUE : GREEN2;
      x.fill();
      rose(x, cx, cy, s * 0.36, "#f3e3bd", (i + j) % 2 ? "#d98a68" : "#8fb7a4");
      rose(x, cx + s / 2, cy + s / 2, s * 0.17, GOLD2, "#f3e3bd");
    }
  x.restore();
}

let base: { n: number; q: number; c: HTMLCanvasElement } | null = null;
/** Tilovat paytida sahifa tez-tez qayta chiziladi: hoshiya va sarlavhalar bir marta chizib qo'yiladi */
function backing(d: Quran, n: number, q: number) {
  if (base?.n !== n || base.q !== q) {
    const c = base?.c || document.createElement("canvas");
    paint(c, d, n, q, 1);
    base = { n, q, c };
  }
  return base.c;
}
/** Tilovat tugagach xotira bo'shatiladi */
export const dropBacking = () => (base = null);

export function drawPage(c: HTMLCanvasElement, d: Quran, n: number, q = 1, look?: Look | null) {
  if (!look || n < 1 || n > 604) return paint(c, d, n, q, 0);
  const b = backing(d, n, q);
  c.width = b.width;
  c.height = b.height;
  c.getContext("2d")!.drawImage(b, 0, 0);
  paint(c, d, n, q, 2, look);
}

/** part: 0 — hammasi, 1 — matnsiz sahifa, 2 — faqat matn */
function paint(c: HTMLCanvasElement, d: Quran, n: number, q: number, part: 0 | 1 | 2, look?: Look | null) {
  if (part < 2) {
    c.width = Math.round(PW * q);
    c.height = Math.round(PH * q);
  }
  const x = c.getContext("2d")!;
  x.setTransform(c.width / PW, 0, 0, c.height / PH, 0, 0);
  x.direction = "rtl";
  x.textBaseline = "alphabetic";
  if (part < 2) {
    x.fillStyle = PAPER;
    x.fillRect(0, 0, PW, PH);
  }
  if (n < 1 || n > 604) return;
  // muqova tomoni (tashqi hoshiya) bir oz kengroq
  const out = n % 2 ? 1 : -1; // toq sahifa — o'ngda
  const cx = PW / 2 + out * -10;
  const B = 34;
  const L = cx - 566;
  const W = 1132;
  const T = 118;
  const H = 1628;
  x.textAlign = "center";
  const small = (t: string, px: number, y: number, f: number, col: string, al: CanvasTextAlign = "center") => {
    x.font = F(f);
    x.fillStyle = col;
    x.textAlign = al;
    x.fillText(t, px, y);
  };
  if (part < 2) {
    const sura = suraOf(d, n);
    small(`سُورَةُ ${d.s[sura][0]}`, L + W - 8, 92, 35, "#5b4326", "right");
    small(`الجُزْءُ ${ar(juzOf(d, n) + 1)}`, L + 8, 92, 35, "#5b4326", "left");
    // sahifa raqami
    star(x, cx, 1806, 38, 0.86, Math.PI / 8);
    x.fillStyle = "#efe0ba";
    x.fill();
    x.strokeStyle = GOLD;
    x.lineWidth = 3;
    x.stroke();
    small(ar(n), cx, 1818, 34, "#4a3418");
  }
  let k = look ? wordsOf(d).span(n)[0] : 0;
  /** satr chizilgach raqam keyingi satrning birinchi so'ziga o'tadi */
  const row = (s: string, y: number, w: number, f: number, mid: boolean) => {
    if (part !== 1) line(x, s, y, cx, w, f, mid, look, k);
    if (look) k += s.split(" ").filter((o) => !isSign(o)).length;
  };

  const heads = d.h[n] || [];
  const ls = d.p[n - 1];
  const bis = d.p[0][0].split(" ").slice(0, 4).join(" ");
  if (n < 3) {
    const w = 1010;
    const h = 1100;
    const t = T + (H - h) / 2;
    if (part < 2) {
      opening(x, L, T, W, H);
      x.fillStyle = PAPER;
      x.fillRect(cx - w / 2, t, w, h);
      frame(x, cx - w / 2, t, w, h, 30, GREEN);
      x.strokeStyle = GOLD;
      x.lineWidth = 7;
      x.strokeRect(L, T, W, H);
      title(x, d, n, T + 140, L + 76, W - 152, 124);
    }
    const rows = [...(n === 2 ? [bis] : []), ...ls];
    const st = (h - 150) / rows.length;
    x.font = F(100);
    const f = Math.min(68, ((w - 116) / Math.max(...rows.map((s) => x.measureText(s).width))) * 100);
    rows.forEach((s, i) => {
      const y = t + 75 + st * (i + 0.5) + f * 0.27;
      if (s === bis && n === 2) part !== 1 && line(x, s, y, cx, w - 100, f, true);
      else row(s, y, w - 100, f, true);
    });
    return;
  }
  if (part < 2) frame(x, L, T, W, H, B, GREEN);
  const l = L + B + 24;
  const w = W - 2 * (B + 24);
  const top = T + B + 22;
  const st = (H - 2 * (B + 22)) / 15;
  const f = size(x, d, n, w);
  let r = 0;
  const yOf = (i: number) => top + st * (i + 0.5) + 66 * 0.25;
  ls.forEach((s, i) => {
    const hd = heads.find((q) => q[0] === i);
    if (hd) {
      if (part < 2) title(x, d, hd[1], top + st * (r + 0.5), l - 12, w + 24, st * 0.9);
      r++;
      if (hd[1] !== 1 && hd[1] !== 9) {
        if (part !== 1) line(x, bis, yOf(r), cx, w, f * 1.02, true);
        r++;
      }
    }
    // sura oxiridagi qisqa satr o'rtaga yoziladi
    const end = i === ls.length - 1 || heads.some((q) => q[0] === i + 1);
    x.font = F(f);
    const nat = x.measureText(s).width / w;
    row(s, yOf(r++), w, f, nat < (end ? 0.74 : n > 599 ? 0.62 : 0));
  });
}

/** Muqova: zarhal naqsh (rang — zar, qora — charm); chap cheti — ochiladigan tomon */
export function drawCover(c: HTMLCanvasElement) {
  c.width = 836;
  c.height = 1272;
  const x = c.getContext("2d")!;
  x.setTransform(0.8, 0, 0, 0.8, 0, 0);
  const W = 1045;
  const H = 1590;
  x.direction = "rtl";
  x.fillStyle = "#4c4c4c";
  x.fillRect(0, 0, W, H);
  const G = "#ffb030";
  const D = "#2b2b2b";
  const box = (o: number, k: number, r: number) => {
    x.beginPath();
    x.roundRect(o, o, W - 2 * o, H - 2 * o, r);
    x.strokeStyle = G;
    x.lineWidth = k;
    x.stroke();
  };
  box(46, 7, 14);
  box(64, 2.5, 8);
  box(146, 2.5, 6);
  box(160, 6, 4);
  // hoshiya: yulduzchalar va novda
  const run = (x0: number, y0: number, dx: number, dy: number, n: number) => {
    for (let i = 0; i <= n; i++) {
      const a = x0 + (dx * i) / n;
      const b = y0 + (dy * i) / n;
      star(x, a, b, 27, 0.7);
      x.fillStyle = G;
      x.fill();
      star(x, a, b, 17, 0.7);
      x.fillStyle = D;
      x.fill();
      x.beginPath();
      x.arc(a, b, 6, 0, 7);
      x.fillStyle = G;
      x.fill();
      if (i < n)
        for (const s of [-1, 1]) {
          x.beginPath();
          const mx = a + dx / n / 2;
          const my = b + dy / n / 2;
          const px = dx ? 0 : 15 * s;
          const py = dx ? 15 * s : 0;
          x.ellipse(mx + px, my + py, dx ? 15 : 6, dx ? 6 : 15, 0, 0, 7);
          x.fill();
        }
    }
  };
  run(105, 105, W - 210, 0, 11);
  run(105, H - 105, W - 210, 0, 11);
  run(105, 105, 0, H - 210, 18);
  run(W - 105, 105, 0, H - 210, 18);
  // burchaklar: chorak shamsa
  x.save();
  x.beginPath();
  x.rect(163, 163, W - 326, H - 326);
  x.clip();
  for (const [a, b] of [[163, 163], [W - 163, 163], [163, H - 163], [W - 163, H - 163]]) shamsa(x, a, b, 205, G, D);
  x.restore();
  const cx = W / 2;
  const cy = H / 2;
  // o'rta shamsa va osma uchlari
  for (const s of [-1, 1]) {
    x.beginPath();
    x.moveTo(cx, cy + s * 268);
    x.bezierCurveTo(cx + 44, cy + s * 318, cx + 40, cy + s * 356, cx, cy + s * 430);
    x.bezierCurveTo(cx - 40, cy + s * 356, cx - 44, cy + s * 318, cx, cy + s * 268);
    x.fillStyle = G;
    x.fill();
    rose(x, cx, cy + s * 338, 27, D, D);
  }
  shamsa(x, cx, cy, 282, G, D);
  x.beginPath();
  x.arc(cx, cy, 168, 0, 7);
  x.fillStyle = "#3b3b3b";
  x.fill();
  x.strokeStyle = G;
  x.lineWidth = 6;
  x.stroke();
  x.fillStyle = G;
  x.textAlign = "center";
  x.textBaseline = "alphabetic";
  x.font = F(104);
  x.fillText("القُرآن", cx, cy + 2);
  x.fillText("الكَرِيم", cx, cy + 104);
}

/** Ko'p bargli gardish */
function shamsa(x: X, cx: number, cy: number, r: number, g: string, d: string) {
  const n = 16;
  const lobe = (q: number, k: number) => {
    x.beginPath();
    for (let i = 0; i <= n * 16; i++) {
      const a = (i / (n * 16)) * Math.PI * 2;
      const m = Math.abs(Math.sin((a * n) / 2));
      const l = q * (1 - k + k * m ** 0.7);
      x.lineTo(cx + Math.cos(a) * l, cy + Math.sin(a) * l);
    }
    x.closePath();
  };
  lobe(r, 0.13);
  x.fillStyle = g;
  x.fill();
  lobe(r * 0.95, 0.13);
  x.fillStyle = d;
  x.fill();
  for (let i = 0; i < n; i++) {
    const a = ((i + 0.5) / n) * Math.PI * 2;
    x.save();
    x.translate(cx + Math.cos(a) * r * 0.77, cy + Math.sin(a) * r * 0.77);
    x.rotate(a + Math.PI / 2);
    x.beginPath();
    x.moveTo(0, -r * 0.11);
    x.bezierCurveTo(r * 0.075, -r * 0.03, r * 0.05, r * 0.07, 0, r * 0.1);
    x.bezierCurveTo(-r * 0.05, r * 0.07, -r * 0.075, -r * 0.03, 0, -r * 0.11);
    x.fillStyle = g;
    x.fill();
    x.restore();
    const b = (i / n) * Math.PI * 2;
    x.beginPath();
    x.arc(cx + Math.cos(b) * r * 0.7, cy + Math.sin(b) * r * 0.7, r * 0.022, 0, 7);
    x.fill();
  }
  x.strokeStyle = g;
  x.lineWidth = r * 0.018;
  x.beginPath();
  x.arc(cx, cy, r * 0.625, 0, 7);
  x.stroke();
}
