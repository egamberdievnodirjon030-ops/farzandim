/** Sahna bilan bog'lanish: buyumlarni sahnaga mixlash, kamerani burish va oldinga yurish */
import { lampsTo } from "../live";
import type { View } from "../live/engine";
import type { At } from "./story";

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
  private turn: At | null = null;
  private bare: [number, number] = [0, 0];
  /** buyum olinganda (surat rejimi uchun) */
  onBare: ((n: number) => void) | null = null;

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
    this.turn = null;
    if (v) {
      v.grade = [...this.grade];
      [v.bare, v.bares] = this.bare;
    }
  }
  /** Sahnada nechta buyum yo'qligi va jami nechtasini olib bo'lishi */
  takeable([n, all]: [number, number] = [0, 0]) {
    this.bare = [n, all];
    this.left(n);
  }
  /** Buyum olindi yoki joyiga qo'yildi: sahnada endi n tasi yo'q */
  left(n: number) {
    if (this.bare[0] !== n) this.onBare?.(n);
    this.bare[0] = n;
    const v = this.v;
    if (!v || v.bare === n) return;
    [v.bare, v.bares] = this.bare;
    // harakatsiz rejimda ham yangi holat bir marta qayta chiziladi
    if (v.once) v.ready = false;
    this.eng?.start();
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
  /** Nuqta yon tomonda yoki orqada qolgan bo'lsa o'sha tomonga o'giriladi (true). Ko'rinib turgan bo'lsa — false */
  face(at: At) {
    if (!this.v || !this.eng?.canTurn(this.v.m)) return false;
    const [x, , front] = this.where(at);
    if (front && x > 20 && x < this.w - 20) return false;
    this.turn = at;
    return true;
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
      if (this.turn) {
        const [x, , front] = this.where(this.turn);
        const off = front ? (x - this.w / 2) * L.pp : Math.sign(x - this.w / 2) * 2;
        L.dy += Math.max(-2.6, Math.min(2.6, off * 3.2)) * dt;
        if (L.hold || Math.abs(off) < 0.05) this.turn = null;
      }
      if (this.bob > 0) {
        const d = dt * 2.6;
        const a = Math.sin((1 - this.bob) * Math.PI * 2) * 0.05;
        this.bob = Math.max(0, this.bob - d);
        L.dp += (Math.sin((1 - this.bob) * Math.PI * 2) * 0.05 - a) * 0.4;
      }
      const g = v.grade;
      if (g) for (let i = 0; i < 3; i++) g[i] += (this.grade[i] - g[i]) * Math.min(1, dt * 1.1);
    }
    for (const p of this.pins) {
      let [x, y, front] = this.where(p.at);
      const m = 46;
      const low = Math.min(150, this.h * 0.2);
      const off = !front || x < m * 0.4 || x > this.w - m * 0.4 || y < 90 || y > this.h - low;
      if (off && p.edge) {
        const cx = this.w / 2;
        const cy = this.h * 0.42;
        const a = Math.atan2((front ? y : cy) - cy, x - cx);
        p.el.style.setProperty("--dir", `${a}rad`);
        x = Math.max(m, Math.min(this.w - m, x));
        y = Math.max(130, Math.min(this.h > 520 ? this.h * 0.62 : this.h - low - 34, front ? y : cy));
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
