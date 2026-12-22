/** Yengil zarralar (2D tuvalda): chang, nur uchqunlari, cho'g', barglar, tomchilar, qushlar galasi */
import { curve } from "./engine";
import type { Live } from "./types";

const sprites = new Map<string, HTMLCanvasElement>();
function glow(c: string) {
  let s = sprites.get(c);
  if (!s) {
    s = document.createElement("canvas");
    s.width = s.height = 64;
    const x = s.getContext("2d")!;
    const g = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    g.addColorStop(0, `rgba(${c},1)`);
    g.addColorStop(0.12, `rgba(${c},.75)`);
    g.addColorStop(0.35, `rgba(${c},.16)`);
    g.addColorStop(1, `rgba(${c},0)`);
    x.fillStyle = g;
    x.fillRect(0, 0, 64, 64);
    sprites.set(c, s);
  }
  return s;
}

const R = (n: number) => {
  const x = Math.sin(n * 78.233 + 1.7) * 43758.5453;
  return x - Math.floor(x);
};

let moteC: HTMLCanvasElement | null = null;
/** Fokusdan tashqari chang donasi: yumshoq chetli tekis disk */
function mote() {
  if (moteC) return moteC;
  const c = (moteC = document.createElement("canvas"));
  c.width = c.height = 32;
  const g = c.getContext("2d")!;
  const q = g.createRadialGradient(16, 16, 0, 16, 16, 16);
  q.addColorStop(0, "rgba(255,238,212,.85)");
  q.addColorStop(0.5, "rgba(255,236,208,.7)");
  q.addColorStop(0.78, "rgba(255,232,200,.3)");
  q.addColorStop(1, "rgba(255,230,196,0)");
  g.fillStyle = q;
  g.fillRect(0, 0, 32, 32);
  return c;
}

export class Particles {
  constructor(
    private m: Live,
    private s: number,
  ) {}

  draw(x: CanvasRenderingContext2D, W: number, H: number, t: number, u: number, c: { cx: number; cy: number; cw: number; ch: number; away?: boolean }, fire = 1, bare = false) {
    const f = this.m.fx;
    if (!f) return;
    const X = (a: number) => ((a - c.cx) / c.cw) * W;
    const Y = (a: number) => ((a - c.cy) / c.ch) * H;
    const k = W / c.cw / 960; // rasm masshtabi
    const s = this.s;
    if (f.dust) {
      x.globalCompositeOperation = "lighter";
      // chang: yaqindagisi katta va xira (fokusdan tashqari), uzoqdagisi mayda nuqta; nurga kirganda yaltiraydi
      const g = mote();
      const n = Math.round(38 * f.dust);
      for (let i = 0; i < n; i++) {
        const a = R(i + s);
        const b = R(i * 3.1 + s);
        const z = R(i * 7.7 + s) ** 2.2;
        const px = (a + Math.sin(t * (0.05 + z * 0.06) + i) * 0.05 + t * 0.004 * (z - 0.3) + 10) % 1;
        const py = (b - t * (0.003 + z * 0.01) + Math.sin(t * 0.13 + i * 1.7) * 0.012 + 100) % 1;
        const al = Math.max(0, Math.sin(t * (0.2 + (1 - z) * 0.4) + i * 2.4)) * (0.34 - 0.24 * z);
        const r = (1.5 + z * 11) * k;
        x.globalAlpha = al * Math.min(1, f.dust);
        x.drawImage(g, px * W - r, py * H - r, r * 2, r * 2);
      }
    }
    // asosiy kadrga bog'langan zarralar undan yuz o'girilganda chizilmaydi
    for (const e of c.away || bare ? [] : f.spark || []) {
      const [ex, ey, w, n, col, cur, hh = 0.42] = e;
      const lv = cur ? curve(cur, u, t, 0) : 1;
      if (lv < 0.02) continue;
      x.globalCompositeOperation = "lighter";
      const g = glow(col);
      for (let i = 0; i < n; i++) {
        const z = R(i * 5.3 + s);
        const life = (t * (0.09 + z * 0.07) + R(i + s * 2)) % 1;
        const px = ex + (R(i * 2.9 + s) - 0.5) * w + Math.sin(t * 0.7 + i * 1.9) * 0.012 * (0.4 + life);
        const py = ey - life * hh * (0.6 + 0.6 * z);
        const al = Math.sin(Math.PI * life) ** 1.3 * (0.45 + 0.55 * Math.sin(t * 3 + i * 4) ** 2);
        const r = (4 + 10 * z) * k * (1.1 - life * 0.5);
        x.globalAlpha = Math.min(1, al * lv * 0.9);
        x.drawImage(g, X(px) - r, Y(py) - r, r * 2, r * 2);
      }
    }
    if (f.ember && !c.away && fire > 0.3) {
      const [ex, ey, n] = f.ember;
      x.globalCompositeOperation = "lighter";
      const g = glow("255,140,48");
      for (let i = 0; i < n; i++) {
        const z = R(i * 4.7 + s);
        const life = (t * (0.28 + z * 0.3) + R(i * 1.7 + s)) % 1;
        const px = ex + (R(i * 2.3) - 0.5) * 0.06 + Math.sin(t * 2.2 + i * 3) * 0.02 * life + (z - 0.5) * 0.12 * life;
        const r = (2.4 + 5 * z) * k * (1 - life * 0.7);
        x.globalAlpha = (1 - life) * 0.95;
        x.drawImage(g, X(px) - r, Y(ey - life * (0.22 + 0.3 * z)) - r, r * 2, r * 2);
      }
    }
    x.globalCompositeOperation = "source-over";
    if (f.leaf) {
      const [n, col] = f.leaf;
      x.fillStyle = col;
      for (let i = 0; i < n; i++) {
        const z = R(i * 3.7 + s);
        const life = (t * (0.035 + z * 0.035) + R(i + s)) % 1;
        const px = (R(i * 9.1 + s) + life * 0.35 + Math.sin(t * 0.9 + i) * 0.03) % 1;
        const py = life * 1.15 - 0.07;
        const r = (5 + 6 * z) * k;
        x.save();
        x.translate(px * W, py * H);
        x.rotate(t * (0.5 + z) + i);
        x.scale(1, 0.25 + 0.75 * Math.abs(Math.sin(t * (1 + z) + i)));
        x.globalAlpha = 0.85 * Math.min(1, life * 8) * Math.min(1, (1 - life) * 6);
        x.beginPath();
        x.moveTo(-r, 0);
        x.quadraticCurveTo(0, -r * 0.7, r, 0);
        x.quadraticCurveTo(0, r * 0.7, -r, 0);
        x.fill();
        x.restore();
      }
    }
    for (const [dx, y0, y1, per, sz, ring = 1] of c.away ? [] : f.drop || []) {
      const p = (t / per) % 1;
      const a = X(dx);
      const r = sz * k;
      if (p < 0.32) {
        if (y0 === y1) continue; // oqim tushayotgan joy: tomchisiz, faqat halqalar
        const q = p / 0.32;
        const y = Y(y0 + (y1 - y0) * q * q);
        const g = x.createRadialGradient(a - r * 0.3, y - r * 0.4, r * 0.1, a, y, r * 1.2);
        g.addColorStop(0, "rgba(255,255,255,.95)");
        g.addColorStop(0.5, "rgba(210,232,238,.6)");
        g.addColorStop(1, "rgba(120,150,160,.15)");
        x.globalAlpha = 1;
        x.fillStyle = g;
        x.beginPath();
        x.ellipse(a, y, r * 0.8, r * (1 + q * 0.5), 0, 0, 6.3);
        x.fill();
      } else if (p < 0.9 && ring) {
        const q = (p - 0.32) / 0.58;
        x.strokeStyle = "rgba(255,255,255,.75)";
        for (let i = 0; i < 2; i++) {
          const w = Math.max(0, q - i * 0.16);
          if (!w) continue;
          x.globalAlpha = (1 - q) * 0.7;
          x.lineWidth = Math.max(0.6, 1.8 * k * (1 - w));
          x.beginPath();
          x.ellipse(a, Y(y1), r * (1 + 8 * w), r * (0.3 + 2.5 * w), 0, 0, 6.3);
          x.stroke();
        }
      }
    }
    if (f.birds && !c.away) {
      const [by, n, sz] = f.birds;
      const per = 34;
      const q = ((t + s) % per) / per;
      const bx = -0.15 + q * 1.35;
      x.strokeStyle = "rgba(22,20,20,.72)";
      x.lineCap = "round";
      for (let i = 0; i < n; i++) {
        const row = Math.ceil(i / 2) * (i % 2 ? 1 : -1);
        const px = X(bx - Math.abs(row) * 0.022 * sz + 0.006 * Math.sin(t * 0.6 + i));
        const py = Y(by + row * 0.011 * sz + 0.018 * Math.sin(q * 5) + 0.004 * Math.sin(t * 0.8 + i * 2));
        const w = (7 + 2 * R(i)) * sz * k;
        const fl = Math.sin(t * (5.5 + R(i * 3)) + i * 1.3) * (0.4 + 0.6 * Math.max(0, Math.sin(t * 0.5 + i)));
        x.globalAlpha = 1;
        x.lineWidth = Math.max(0.8, 1.5 * sz * k);
        x.beginPath();
        x.moveTo(px - w, py - fl * w * 0.55);
        x.quadraticCurveTo(px - w * 0.4, py - w * 0.12 - fl * w * 0.2, px, py);
        x.quadraticCurveTo(px + w * 0.4, py - w * 0.12 - fl * w * 0.2, px + w, py - fl * w * 0.55);
        x.stroke();
      }
    }
    if (f.rainbow && !c.away) {
      const r = W * 0.86;
      const cx = X(0.6);
      const cy = Y(0.78);
      const g = x.createRadialGradient(cx, cy, r * 0.86, cx, cy, r);
      const a = f.rainbow * (0.75 + 0.25 * Math.sin(t * 0.3));
      const cs = ["130,90,200", "80,130,225", "80,190,190", "110,200,110", "245,220,90", "245,150,70", "235,90,80"];
      g.addColorStop(0, "rgba(130,90,200,0)");
      cs.forEach((q, i) => g.addColorStop(0.18 + (i / 6) * 0.66, `rgba(${q},${0.34 * a})`));
      g.addColorStop(1, "rgba(235,90,80,0)");
      x.globalCompositeOperation = "screen";
      x.save();
      x.beginPath();
      x.rect(0, 0, W, Y(0.56));
      x.clip();
      x.fillStyle = g;
      x.beginPath();
      x.arc(cx, cy, r, Math.PI, 2 * Math.PI);
      x.arc(cx, cy, r * 0.86, 2 * Math.PI, Math.PI, true);
      x.fill();
      x.restore();
      x.globalCompositeOperation = "source-over";
    }
    if (f.bubble && !c.away) {
      const [bx, by, n] = f.bubble;
      for (let i = 0; i < n; i++) {
        const z = R(i * 4.1 + s);
        const life = (t * (0.06 + z * 0.06) + R(i * 1.3 + s)) % 1;
        const px = X(bx + (z - 0.5) * 0.1 + Math.sin(t * 1.4 + i * 2) * 0.012);
        const py = Y(by - life * by * 1.05);
        const r = (2 + 7 * z) * k * (0.7 + life * 0.7);
        x.globalAlpha = Math.min(1, life * 6) * (1 - life) * 0.75;
        x.strokeStyle = "rgba(205,245,245,.9)";
        x.lineWidth = Math.max(0.7, 1.1 * k);
        x.beginPath();
        x.arc(px, py, r, 0, 6.3);
        x.stroke();
        x.fillStyle = "rgba(255,255,255,.8)";
        x.beginPath();
        x.arc(px - r * 0.35, py - r * 0.4, r * 0.2, 0, 6.3);
        x.fill();
      }
    }
    x.globalAlpha = 1;
  }
}
