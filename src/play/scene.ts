/** Sahna bilan bog'lanish: buyumlarni sahnaga mixlash, kamerani burish va oldinga yurish */
import { lampsTo } from "../live";
import type { View } from "../live/engine";
import type { At, Hole } from "./story";

type Eng = typeof import("../live/engine");

export interface Pin {
  el: HTMLElement;
  at: At;
  /** ekrandan chiqib ketsa, chetida yo'nalishini ko'rsatib turadi */
  edge?: boolean;
  half?: number;
  lx?: number;
}

export class Scene {
  v: View | null = null;
  eng: Eng | null = null;
  w = 390;
  h = 844;
  zoom = 1;
  /** tez-tez chaqiriladigan ishlar (suv, chang) */
  tick: ((now: number, dt: number) => void) | null = null;
  after: ((now: number, dt: number) => void) | null = null;
  /** sahna surati ekran tepasidan qancha yuqoriga chiqib turadi */
  private oy = 0;
  private ch = 844;
  private pins = new Set<Pin>();
  private raf = 0;
  private last = 0;
  private grade: number[] = [1, 1, 1];
  private bob = 0;
  private holes = new Float32Array(24);
  private want = [0, 0, 0];

  constructor(private box: HTMLElement) {
    const f = (now: number) => {
      this.raf = requestAnimationFrame(f);
      const dt = Math.min(0.05, (now - (this.last || now)) / 1000);
      this.last = now;
      this.frame(now, dt);
    };
    this.raf = requestAnimationFrame(f);
  }
  stop() {
    cancelAnimationFrame(this.raf);
  }
  attach(v: View | null, eng: Eng | null) {
    this.v = v;
    this.eng = eng;
    if (v) {
      v.grade = [...this.grade];
      v.hole = this.holes;
    }
  }
  /** Sahnadagi olib bo'ladigan buyumlar */
  takeable(list: Hole[] = []) {
    this.holes.fill(0);
    list.forEach((h, i) => {
      this.holes.set([h.at[0], h.at[1], h.r[0], h.r[1], h.by[0], h.by[1], h.by[2] ?? 1, h.gone ? 1 : 0], i * 8);
      this.want[i] = h.gone ? 1 : 0;
    });
  }
  /** Buyum olindi (true) yoki joyiga qo'yildi (false) */
  take(i: number, on = true) {
    this.want[i] = on ? 1 : 0;
  }
  tint(g?: number[], now = false) {
    this.grade = g || [1, 1, 1];
    if (now && this.v) this.v.grade = [...this.grade];
  }
  /** Lavha nuqtasining ekrandagi o'rni (piksel) */
  where(at: At): [number, number, boolean] {
    const { w, ch: h, oy, v } = this;
    if (v?.put) {
      const [x, y, front] = v.put(at.x, at.y, at.dir);
      return [((x + 1) / 2) * w, ((1 - y) / 2) * h + oy, front];
    }
    // jonli chizib bo'lmaydigan qurilma: surat butunligicha, o'rtada turadi
    const iw = Math.min(w, h * 1.5);
    if (at.dir) return [w * 0.5, h * 0.4 + oy, true];
    return [w / 2 + (at.x - 0.5) * iw, h / 2 + ((at.y - 0.5) * iw) / 1.5 + oy, true];
  }
  pin(p: Pin) {
    this.pins.add(p);
    return () => this.pins.delete(p);
  }
  /** Suvga tegish: halqa tarqaladi */
  ripple(at: At) {
    if (!this.v || !this.eng) return;
    const [x, y] = this.where(at);
    const r = this.box.getBoundingClientRect();
    this.eng.tap(this.v, r.left + x, r.top + y);
  }
  lamps(on: boolean) {
    if (!this.v || !this.eng) return;
    lampsTo(this.v, this.eng, on);
  }
  /** Qadam tashlaganda yengil silkinish */
  step() {
    this.bob = 1;
  }
  private frame(now: number, dt: number) {
    this.w = this.box.clientWidth;
    this.h = this.box.clientHeight;
    const live = this.box.querySelector<HTMLElement>(".live");
    if (live) {
      this.oy = live.offsetTop;
      this.ch = live.clientHeight;
    }
    const v = this.v;
    if (v) {
      const L = v.look;
      L.zoom += (this.zoom - L.zoom) * Math.min(1, dt * 2.6);
      if (this.bob > 0) {
        const d = dt * 2.6;
        const a = Math.sin((1 - this.bob) * Math.PI * 2) * 0.05;
        this.bob = Math.max(0, this.bob - d);
        L.dp += (Math.sin((1 - this.bob) * Math.PI * 2) * 0.05 - a) * 0.4;
      }
      const g = v.grade;
      if (g) for (let i = 0; i < 3; i++) g[i] += (this.grade[i] - g[i]) * Math.min(1, dt * 1.1);
    }
    for (let i = 0; i < 3; i++) {
      const a = this.holes[i * 8 + 7];
      const d = this.want[i] - a;
      if (d) this.holes[i * 8 + 7] = Math.abs(d) < 0.02 ? this.want[i] : a + Math.sign(d) * Math.min(Math.abs(d), dt * 3.4);
    }
    for (const p of this.pins) {
      let [x, y, front] = this.where(p.at);
      const m = 46;
      const off = !front || x < m * 0.4 || x > this.w - m * 0.4 || y < 90 || y > this.h - 150;
      if (off && p.edge) {
        const cx = this.w / 2;
        const cy = this.h * 0.42;
        const a = Math.atan2((front ? y : cy) - cy, x - cx);
        p.el.style.setProperty("--dir", `${a}rad`);
        x = Math.max(m, Math.min(this.w - m, x));
        y = Math.max(130, Math.min(this.h * 0.62, front ? y : cy));
      }
      p.el.classList.toggle("off", off);
      // yozuvi ekran chetidan chiqib ketmasin
      p.half ??= (p.el.querySelector<HTMLElement>("span")?.offsetWidth || 0) / 2 + 10;
      const lx = Math.max(p.half - x, 0) || Math.min(this.w - p.half - x, 0);
      if (lx !== p.lx) p.el.style.setProperty("--lx", `${(p.lx = lx).toFixed(0)}px`);
      p.el.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0)`;
    }
    this.tick?.(now, dt);
    this.after?.(now, dt);
  }
}
