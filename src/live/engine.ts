/**
 * Jonli sahna dvigateli: bitta umumiy WebGL konteksti, ko'rinib turgan sahnalarni navbat bilan chizadi va
 * har birining o'z tuvaliga ko'chiradi. Ko'rinmagan sahna hech narsa sarflamaydi.
 */
import { FRAG, NOISE, VERT } from "./shader";
import { Particles } from "./particles";
import type { Live } from "./types";

type U = Record<string, WebGLUniformLocation | null>;
interface Tex {
  a: WebGLTexture;
  d: WebGLTexture;
  used: number;
}

let gl: WebGLRenderingContext | null = null;
let glc: HTMLCanvasElement | null = null;
let U: U = {};
let noise: WebGLTexture | null = null;
let failed = false;
const cache = new Map<string, Tex>();
const pending = new Map<string, Promise<Tex | null>>();
const views = new Set<View>();
let raf = 0;
let last = 0;
let quality = 1;
let slow = 0;
const MAXTEX = 7;
/** yuklab bo'lmagan sahnalar — qayta-qayta so'ralmaydi */
const bad = new Set<string>();
/** Qurilma eng past sifatda ham ulgurmasa — jonlantirish to'xtaydi, tiniq surat qoladi */
let frozen = false;
const forced = () => {
  try {
    return localStorage.getItem("ihyo-live") === "force";
  } catch {
    return false;
  }
};

export interface View {
  id: string;
  m: Live;
  el: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  w: number;
  h: number;
  focus: number;
  t0: number;
  seed: number;
  parts: Particles;
  /** sekinroq (kichik) ko'rinish */
  fps: number;
  next: number;
  onReady?: () => void;
  ready?: boolean;
  scroll: number;
  dead?: boolean;
  /** bitta tiniq kadr: harakat o'chirilgan yoki qurilma sekin */
  once?: boolean;
}

const compile = (g: WebGLRenderingContext, type: number, src: string) => {
  const s = g.createShader(type)!;
  g.shaderSource(s, src);
  g.compileShader(s);
  if (!g.getShaderParameter(s, g.COMPILE_STATUS)) {
    const e = g.getShaderInfoLog(s);
    if (e) console.warn("Ihyo shader:", e);
    throw new Error("shader");
  }
  return s;
};
const program = (g: WebGLRenderingContext, f: string) => {
  const p = g.createProgram()!;
  g.attachShader(p, compile(g, g.VERTEX_SHADER, VERT));
  g.attachShader(p, compile(g, g.FRAGMENT_SHADER, f));
  g.bindAttribLocation(p, 0, "p");
  g.linkProgram(p);
  if (!g.getProgramParameter(p, g.LINK_STATUS)) throw new Error("link");
  return p;
};

function init(): boolean {
  if (gl) return true;
  if (failed) return false;
  try {
    glc = document.createElement("canvas");
    glc.width = glc.height = 16;
    const o: WebGLContextAttributes = { alpha: false, antialias: false, depth: false, stencil: false, preserveDrawingBuffer: false, powerPreference: "low-power" };
    gl = (glc.getContext("webgl", o) || glc.getContext("experimental-webgl", o)) as WebGLRenderingContext | null;
    if (!gl) throw new Error("webgl");
    // dasturiy (protsessorda hisoblanadigan) WebGL — telefon batareyasini yeydi, surat bilan kifoyalanamiz
    const di = gl.getExtension("WEBGL_debug_renderer_info");
    const rn = String(gl.getParameter(di ? di.UNMASKED_RENDERER_WEBGL : gl.RENDERER) || "");
    if (/swiftshader|llvmpipe|software|basic render/i.test(rn) && !forced()) throw new Error("software");
    glc.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      gl = null;
      cache.clear();
      pending.clear();
      noise = null;
      redraw();
      setTimeout(() => views.size && start(), 600);
    });
    const b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    // shovqin teksturasi
    const S = 256;
    noise = gl.createTexture();
    gl.activeTexture(gl.TEXTURE2);
    gl.bindTexture(gl.TEXTURE_2D, noise);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, S, S, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    const fb = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, noise, 0);
    const np = program(gl, NOISE);
    gl.useProgram(np);
    gl.viewport(0, 0, S, S);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    const p = program(gl, FRAG);
    gl.useProgram(p);
    U = {};
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) as number;
    for (let i = 0; i < n; i++) {
      const nm = gl.getActiveUniform(p, i)!.name;
      U[nm.replace("[0]", "")] = gl.getUniformLocation(p, nm);
    }
    gl.uniform1i(U.A, 0);
    gl.uniform1i(U.D, 1);
    gl.uniform1i(U.N, 2);
    return true;
  } catch {
    failed = true;
    gl = null;
    return false;
  }
}

export const liveSupported = () => init();

type Pic = HTMLImageElement | ImageBitmap;
const img = async (url: string): Promise<Pic> => {
  // rasm alohida oqimda ochiladi — varaqlash silliq qoladi
  if (typeof createImageBitmap === "function") {
    try {
      const r = await fetch(url);
      if (r.ok) return await createImageBitmap(await r.blob(), { colorSpaceConversion: "none", premultiplyAlpha: "none" });
    } catch {
      /* pastdagi usul bilan urinib ko'ramiz */
    }
  }
  return new Promise<HTMLImageElement>((res, rej) => {
    const i = new Image();
    i.decoding = "async";
    i.onload = () => (i.decode ? i.decode().then(() => res(i), () => res(i)) : res(i));
    i.onerror = rej;
    i.src = url;
  });
};

function upload(unit: number, im: Pic) {
  const g = gl!;
  const x = g.createTexture()!;
  g.activeTexture(unit);
  g.bindTexture(g.TEXTURE_2D, x);
  g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, 0);
  g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, 0);
  g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, im);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR);
  if ("close" in im) im.close();
  return x;
}

function load(id: string, base: string): Promise<Tex | null> {
  const c = cache.get(id);
  if (c) return Promise.resolve(c);
  let p = pending.get(id);
  if (!p) {
    const f = base + id.replace("#", "_");
    p = Promise.all([img(`${f}.avif`), img(`${f}.d.avif`)])
      .then(([a, d]) => {
        if (!gl) return null;
        const t: Tex = { a: upload(gl.TEXTURE0, a), d: upload(gl.TEXTURE1, d), used: performance.now() };
        cache.set(id, t);
        if (cache.size > MAXTEX) {
          const live = new Set([...views].map((v) => v.id));
          const old = [...cache].filter(([k]) => !live.has(k)).sort((x, y) => x[1].used - y[1].used);
          for (const [k, x] of old.slice(0, cache.size - MAXTEX)) {
            gl.deleteTexture(x.a);
            gl.deleteTexture(x.d);
            cache.delete(k);
          }
        }
        return t;
      })
      .catch(() => {
        bad.add(id);
        return null;
      })
      .finally(() => pending.delete(id));
    pending.set(id, p);
  }
  return p;
}

/** Bir o'lchovli silliq shovqin 0..1 */
const h1 = (n: number) => {
  const x = Math.sin(n * 127.1) * 43758.5453;
  return x - Math.floor(x);
};
export const n1 = (x: number) => {
  const i = Math.floor(x);
  const f = x - i;
  const u = f * f * (3 - 2 * f);
  return h1(i) * (1 - u) + h1(i + 1) * u;
};
const flick = (t: number, s: number) => 0.8 + 0.16 * n1(t * 2.3 + s * 17) + 0.12 * n1(t * 7.1 + s * 31) + 0.06 * n1(t * 17 + s * 5);

/** Yorug'lik egri chizig'i: "f" — alanga, son — doimiy, [t,v,t,v..] — kalit kadrlar, {k,f} — ikkalasi */
export function curve(c: Live["L"][string] | undefined, u: number, t: number, s: number): number {
  if (c == null) return 1;
  if (typeof c === "number") return c;
  if (c === "f") return flick(t, s);
  if (typeof c === "string") return 1;
  const k = Array.isArray(c) ? c : c.k;
  const f = Array.isArray(c) ? 0 : c.f || 0;
  let v = k[1];
  for (let i = 0; i < k.length; i += 2) {
    if (u >= k[i]) {
      if (i + 2 >= k.length) v = k[i + 1];
      else {
        const q = Math.min(1, (u - k[i]) / Math.max(1e-4, k[i + 2] - k[i]));
        v = k[i + 1] + (k[i + 3] - k[i + 1]) * q * q * (3 - 2 * q);
      }
    }
  }
  return v * (f ? 1 - f + f * flick(t, s) : 1);
}

let tiltX = 0;
let tiltY = 0;
let tX = 0;
let tY = 0;
let tiltOn = false;
function tilt() {
  if (tiltOn || typeof DeviceOrientationEvent === "undefined") return;
  tiltOn = true;
  let bx: number | null = null;
  let by = 0;
  window.addEventListener(
    "deviceorientation",
    (e) => {
      if (e.gamma == null || e.beta == null) return;
      if (bx == null) {
        bx = e.gamma;
        by = e.beta;
      }
      bx += (e.gamma - bx) * 0.01;
      by += (e.beta - by) * 0.01;
      tX = Math.max(-1, Math.min(1, (e.gamma - bx) / 18));
      tY = Math.max(-1, Math.min(1, (e.beta - by) / 18));
    },
    { passive: true },
  );
}

const F3 = (c: number[] | undefined, d: [number, number, number]) => (c && c.length >= 3 ? c : d) as [number, number, number];

function draw(v: View, x: Tex, at: number) {
  const g = gl!;
  const m = v.m;
  const still = v.once;
  const now = still ? v.t0 : at;
  // tiniq kadrda hamma yorug'lik to'liq yonib turadi
  const level = still ? () => 1 : curve;
  const t = (now - v.t0) / 1000 + v.seed * 40;
  const T = m.T || 14;
  const u = ((((now - v.t0) / 1000 + T * 0.12) % T) + T) % T / T;
  const W = v.el.width;
  const H = v.el.height;
  if (glc!.width < W || glc!.height < H) {
    glc!.width = Math.max(glc!.width, W);
    glc!.height = Math.max(glc!.height, H);
  }
  g.viewport(0, 0, W, H);
  g.activeTexture(g.TEXTURE0);
  g.bindTexture(g.TEXTURE_2D, x.a);
  g.activeTexture(g.TEXTURE1);
  g.bindTexture(g.TEXTURE_2D, x.d);
  x.used = at;
  // «cover» kesimi
  const ia = m.w / m.h;
  const va = W / H;
  let cw = 1;
  let ch = 1;
  if (va > ia) ch = ia / va;
  else cw = va / ia;
  const fxx = m.fx0 ?? 0.5;
  const cx = Math.max(0, Math.min(1 - cw, fxx - cw / 2));
  const cy = Math.max(0, Math.min(1 - ch, v.focus - ch / 2));
  g.uniform4f(U.crop, cx, cy, cw, ch);
  g.uniform2f(U.px, W, H);
  g.uniform1f(U.asp, ia);
  g.uniform1f(U.t, t % 3600);
  const cam = m.cam || [1.035, 0.011, 0.006];
  const a = (t / 19) * Math.PI * 2;
  const sx = still ? 0 : Math.sin(a) * cam[1] + tiltX * 0.012;
  const sy = still ? 0 : Math.sin(a * 0.73 + 1) * cam[2] + tiltY * 0.009 + v.scroll * 0.012;
  g.uniform3f(U.off, sx, sy, m.fz ?? 0.35);
  g.uniform1f(U.zoom, still ? 1.01 : cam[0] + 0.012 * Math.sin(a * 0.5));
  g.uniform1f(U.rows, m.s.length);
  g.uniform1f(U.drows, m.n);
  g.uniform1f(U.gam, m.g ?? 2.4);
  g.uniform1f(U.hr, m.cr ?? 0);
  g.uniform3f(U.sc, m.s[0], m.s[1] || 0, m.s[2] || 0);
  g.uniform2f(U.li, m.c[0] ? level(m.L[m.c[0]] ?? (m.c[0] === "fire" ? "f" : 1), u, t, v.seed) : 0, m.c[1] ? level(m.L[m.c[1]] ?? (m.c[1] === "fire" ? "f" : 1), u, t, v.seed + 1) : 0);
  const mk = Object.keys(m.m);
  const mv = new Float32Array(24);
  mk.slice(0, 6).forEach((k, i) => {
    const [c, s, tint] = m.m[k];
    const l = level(m.L[k], u, t, v.seed + i) * s;
    mv.set([tint[0] * l, tint[1] * l, tint[2] * l, c], i * 4);
  });
  g.uniform4fv(U.m0, mv);
  g.uniform1i(U.mn, Math.min(6, mk.length));
  const fv = new Float32Array(16);
  m.fl.slice(0, 4).forEach((f, i) => fv.set([f[0], f[1], f[3] * f[4], i * 0.37 + v.seed], i * 4));
  g.uniform4fv(U.fl, fv);
  g.uniform1i(U.fn, Math.min(4, m.fl.length));
  const f = m.fx || {};
  const sv = new Float32Array(12);
  const scv = new Float32Array(12);
  (f.steam || []).slice(0, 3).forEach((s, i) => {
    sv.set([s[0], s[1], s[2], s[3] * (s[5] ? level(s[5] as number[], u, t, 0) : 1)], i * 4);
    scv.set([...F3(s[4] as number[], [0.75, 0.75, 0.72]), 0], i * 4);
  });
  g.uniform4fv(U.st, sv);
  g.uniform4fv(U.stc, scv);
  g.uniform1i(U.sn, Math.min(3, (f.steam || []).length));
  const r = f.ray;
  g.uniform4f(U.ray, r ? r[0] : 0, r ? r[1] : 0, r ? r[2] * (r[5] ? level(m.L[r[5]], u, t, 0) : 1) : 0, r ? r[3] : 1);
  g.uniform3fv(U.rayc, F3(r?.[4], [1, 0.86, 0.62]));
  const c = f.cloud;
  g.uniform4f(U.cloud, c ? c[0] : 0, c ? c[1] : 0, c?.[2] ?? 1, f.stars || 0);
  g.uniform3fv(U.cloudc, F3(c?.[3], [1, 1, 1]));
  g.uniform3fv(U.cloudd, F3(c?.[4], [0.5, 0.55, 0.62]));
  g.uniform1f(U.hor, f.hor ?? 0.6);
  g.uniform4f(U.fx, f.water ?? 0, f.wind ?? 0, f.rain ?? 0, f.heat ?? 0);
  const ms = f.mist;
  g.uniform3f(U.mist, ms ? ms[0] : 0, ms ? ms[1] : 0, ms ? ms[2] : 0.1);
  g.uniform3fv(U.mistc, F3(ms?.[3], [0.8, 0.8, 0.8]));
  const rg = f.ring;
  g.uniform4f(U.ring, rg ? rg[0] : 0, rg ? rg[1] : 0, rg ? rg[2] * (rg[5] ? level(rg[5] as unknown as number[], u, t, 0) : 1) : 0, rg ? rg[3] : 3);
  g.uniform3fv(U.ringc, F3(rg?.[4], [1, 0.82, 0.5]));
  g.uniform1f(U.vig, m.vig ?? 0.42);
  g.uniform1f(U.expo, 1);
  g.drawArrays(g.TRIANGLES, 0, 3);
  const x2 = v.ctx;
  x2.globalCompositeOperation = "source-over";
  x2.globalAlpha = 1;
  x2.drawImage(glc!, 0, glc!.height - H, W, H, 0, 0, W, H);
  v.parts.draw(x2, W, H, t, u, { cx, cy, cw, ch });
}

/** Ishi qolmagan ko'rinish: bitta kadri chizib bo'lingan */
const resting = (v: View) => !!v.once && !!v.ready;
function redraw() {
  for (const v of views) v.ready = false;
}

function frame(now: number) {
  raf = 0;
  if (document.hidden || ![...views].some((v) => !resting(v) && !bad.has(v.id))) return;
  raf = requestAnimationFrame(frame);
  tiltX += (tX - tiltX) * 0.08;
  tiltY += (tY - tiltY) * 0.08;
  if (!gl && !init()) {
    cancelAnimationFrame(raf);
    raf = 0;
    return;
  }
  let worked = false;
  const t0 = performance.now();
  for (const v of views) {
    if (now < v.next - 4 || resting(v)) continue;
    const x = cache.get(v.id);
    if (!x) {
      if (!pending.has(v.id) && !bad.has(v.id)) void load(v.id, v.m.base!);
      continue;
    }
    if (!size(v)) continue;
    v.next = now + (v.once ? 0 : 1000 / v.fps);
    draw(v, x, now);
    worked = true;
    if (!v.ready) {
      v.ready = true;
      v.onReady?.();
    }
  }
  // sekin qurilmada aniqlikni pasaytirish
  if (worked) {
    const gap = now - last;
    const cost = performance.now() - t0;
    if (cost > 26 || (gap > 70 && gap < 400)) slow++;
    else slow = Math.max(0, slow - 0.25);
    if (slow > 14) {
      if (quality > 0.5) quality = Math.max(0.5, quality * 0.8);
      else if (!forced()) {
        // jonli harakat to'xtaydi, har lavhaning oxirgi kadri to'liq aniqlikda chiziladi
        frozen = true;
        quality = 1;
        for (const v of views) v.once = true;
        redraw();
      }
      slow = 0;
    }
    last = now;
  }
}

function size(v: View) {
  const r = v.el.getBoundingClientRect();
  if (r.width < 4 || r.height < 4) return false;
  const vh = window.innerHeight || 800;
  v.scroll = Math.max(-1, Math.min(1, (r.top + r.height / 2 - vh / 2) / vh));
  const d = Math.min(2, window.devicePixelRatio || 1) * quality;
  const w = Math.min(1100, Math.round(r.width * d));
  const h = Math.round((w * r.height) / r.width);
  if (v.el.width !== w || v.el.height !== h) {
    v.el.width = w;
    v.el.height = h;
  }
  return true;
}

export function start() {
  if (!raf) raf = requestAnimationFrame(frame);
}
if (typeof window !== "undefined")
  window.addEventListener("resize", () => {
    for (const v of views) if (v.once) v.ready = false;
    if (views.size) start();
  });
if (typeof document !== "undefined") document.addEventListener("visibilitychange", () => !document.hidden && views.size && start());

export function addView(o: { id: string; m: Live; el: HTMLCanvasElement; focus: number; fps: number; once?: boolean; onReady?: () => void }): View | null {
  if (!init()) return null;
  const ctx = o.el.getContext("2d", { alpha: false });
  if (!ctx) return null;
  if (!o.once) tilt();
  let s = 0;
  for (const c of o.id) s = (s * 31 + c.charCodeAt(0)) % 997;
  const v: View = { ...o, once: o.once || frozen, ctx, w: 0, h: 0, t0: performance.now(), seed: s / 997, next: 0, scroll: 0, parts: new Particles(o.m, s) };
  views.add(v);
  start();
  return v;
}
export function removeView(v: View) {
  v.dead = true;
  views.delete(v);
}
