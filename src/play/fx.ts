/** Sahna ustidagi mayda jismlar: oqayotgan suv, tomchi, chang, ko'pik. Hammasi og'irlik kuchi bilan harakatlanadi */
interface Dot {
  x: number;
  y: number;
  vx: number;
  vy: number;
  r: number;
  life: number;
  max: number;
  kind: "drop" | "dust" | "foam" | "glow";
  c?: string;
}

export class Fx {
  dots: Dot[] = [];
  /** quyilayotgan suv: qayerdan, qayerga, kuchi */
  stream: { x0: number; y0: number; x1: number; y1: number; k: number } | null = null;
  private flow = 0;
  private g: CanvasRenderingContext2D | null;
  private spill = 0;
  constructor(private cv: HTMLCanvasElement) {
    this.g = cv.getContext("2d");
  }
  splash(x: number, y: number, n = 16, p = 1, c?: string) {
    for (let i = 0; i < n; i++) {
      const a = -Math.PI / 2 + (Math.random() - 0.5) * 2.2;
      const v = (90 + Math.random() * 190) * p;
      this.dots.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, r: 0.9 + Math.random() * 1.9, life: 0, max: 0.7, kind: "drop", c });
    }
  }
  dust(x: number, y: number, n = 14, dx = 0) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 6.28;
      const v = 12 + Math.random() * 46;
      this.dots.push({ x: x + (Math.random() - 0.5) * 60, y: y + (Math.random() - 0.5) * 24, vx: Math.cos(a) * v + dx * 0.25, vy: Math.sin(a) * v * 0.5 - 24, r: 3 + Math.random() * 12, life: 0, max: 1.1 + Math.random() * 1.1, kind: "dust" });
    }
  }
  foam(x: number, y: number, n = 5) {
    for (let i = 0; i < n; i++) this.dots.push({ x: x + (Math.random() - 0.5) * 22, y: y + (Math.random() - 0.5) * 16, vx: (Math.random() - 0.5) * 20, vy: 10 + Math.random() * 24, r: 1.4 + Math.random() * 3.4, life: 0, max: 0.9 + Math.random() * 0.6, kind: "foam" });
  }
  glow(x: number, y: number, n = 14) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 6.28;
      this.dots.push({ x: x + Math.cos(a) * 16, y: y + Math.sin(a) * 12, vx: Math.cos(a) * 22, vy: -26 - Math.random() * 44, r: 0.8 + Math.random() * 1.6, life: 0, max: 1.2 + Math.random(), kind: "glow" });
    }
  }
  frame(now: number, dt: number) {
    const { cv, g } = this;
    if (!g) return;
    const d = Math.min(2, window.devicePixelRatio || 1);
    const w = cv.clientWidth;
    const h = cv.clientHeight;
    const busy = this.dots.length || this.stream || this.flow > 0.01;
    if (cv.width !== Math.round(w * d) || cv.height !== Math.round(h * d)) {
      cv.width = Math.round(w * d);
      cv.height = Math.round(h * d);
    }
    if (!busy) {
      if (this.spill !== -1) g.clearRect(0, 0, cv.width, cv.height);
      this.spill = -1;
      return;
    }
    if (this.spill < 0) this.spill = 0;
    g.setTransform(d, 0, 0, d, 0, 0);
    g.clearRect(0, 0, w, h);
    const s = this.stream;
    const want = s ? s.k : 0;
    this.flow += (want - this.flow) * Math.min(1, dt * (want ? 9 : 14));
    if (s && this.flow > 0.03) this.water(g, s, now / 1000, dt);
    for (let i = this.dots.length - 1; i >= 0; i--) {
      const p = this.dots[i];
      p.life += dt;
      if (p.life >= p.max) {
        this.dots.splice(i, 1);
        continue;
      }
      const q = p.life / p.max;
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      if (p.kind === "drop") {
        p.vy += 900 * dt;
        const l = Math.min(9, Math.hypot(p.vx, p.vy) * 0.016);
        const a = Math.atan2(p.vy, p.vx);
        g.strokeStyle = `rgba(${p.c || "226,240,246"},${(0.8 * (1 - q)).toFixed(3)})`;
        g.lineWidth = p.r * 1.5;
        g.lineCap = "round";
        g.beginPath();
        g.moveTo(p.x - Math.cos(a) * l, p.y - Math.sin(a) * l);
        g.lineTo(p.x, p.y);
        g.stroke();
      } else if (p.kind === "dust") {
        p.vx *= 1 - dt * 1.4;
        p.vy *= 1 - dt * 1.2;
        const a = Math.sin(Math.min(1, q * 3) * 1.57) * (1 - q) * 0.2;
        const r = p.r * (1 + q * 1.8);
        const gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
        gr.addColorStop(0, `rgba(226,206,172,${a.toFixed(3)})`);
        gr.addColorStop(1, "rgba(226,206,172,0)");
        g.fillStyle = gr;
        g.fillRect(p.x - r, p.y - r, r * 2, r * 2);
      } else if (p.kind === "foam") {
        g.fillStyle = `rgba(250,251,248,${(0.75 * (1 - q)).toFixed(3)})`;
        g.beginPath();
        g.arc(p.x, p.y, p.r, 0, 6.29);
        g.fill();
      } else {
        const a = Math.sin(q * 3.14) * 0.9;
        g.fillStyle = `rgba(255,222,150,${a.toFixed(3)})`;
        g.beginPath();
        g.arc(p.x + Math.sin(p.life * 4 + p.r * 9) * 4, p.y, p.r, 0, 6.29);
        g.fill();
      }
    }
  }
  private water(g: CanvasRenderingContext2D, s: NonNullable<Fx["stream"]>, t: number, dt: number) {
    const H = Math.max(20, s.y1 - s.y0);
    const N = 26;
    const k = this.flow;
    const L: [number, number, number][] = [];
    for (let i = 0; i <= N; i++) {
      const q = i / N;
      // tushgan sari tezlashadi va ingichkalashadi
      const y = s.y0 + H * q;
      const fall = Math.sqrt(q);
      const x = s.x0 + (s.x1 - s.x0) * Math.min(1, fall * 1.05) + Math.sin(t * 9 - q * 7) * 0.7 * q;
      const wd = k * (5.4 - 3 * fall + 0.7 * Math.sin(t * 23 - q * 21) + 0.5 * Math.sin(t * 37 - q * 44)) * (q < 0.05 ? 0.7 + q * 6 : 1);
      L.push([x, y, Math.max(0.5, wd)]);
    }
    const path = (f: number, o: number) => {
      g.beginPath();
      L.forEach(([x, y, w], i) => (i ? g.lineTo(x - w * f + o, y) : g.moveTo(x - w * f + o, y)));
      for (let i = N; i >= 0; i--) g.lineTo(L[i][0] + L[i][2] * f + o, L[i][1]);
      g.closePath();
    };
    path(1, 0);
    g.fillStyle = `rgba(190,214,224,${(0.42 * k).toFixed(3)})`;
    g.fill();
    // chetlaridagi sinish chizig'i va ichidagi yaltirash
    g.strokeStyle = `rgba(70,92,104,${(0.34 * k).toFixed(3)})`;
    g.lineWidth = 0.8;
    g.stroke();
    path(0.28, -1.1);
    g.fillStyle = `rgba(255,255,255,${(0.72 * k).toFixed(3)})`;
    g.fill();
    this.spill += dt * 46 * k;
    while (this.spill > 1) {
      this.spill--;
      this.splash(s.x1 + (Math.random() - 0.5) * 8, s.y1, 1, 0.5);
    }
  }
}
