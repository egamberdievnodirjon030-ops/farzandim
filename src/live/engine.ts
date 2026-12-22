/**
 * Jonli sahna dvigateli: bitta umumiy WebGL konteksti, ko'rinib turgan sahnalarni navbat bilan chizadi va
 * har birining o'z tuvaliga ko'chiradi. Ko'rinmagan sahna hech narsa sarflamaydi.
 */
import { calm } from "./calm";
import { FRAG, NOISE, VERT } from "./shader";
import { Particles } from "./particles";
import { heading, listen } from "./turn";
import type { Live } from "./types";

type U = Record<string, WebGLUniformLocation | null>;
interface Tex {
  a: WebGLTexture;
  d: WebGLTexture;
  used: number;
}

/** 360° atrof teksturalari */
interface Pan {
  p: WebGLTexture;
  q: WebGLTexture;
  used: number;
}

let gl: WebGLRenderingContext | null = null;
let glc: HTMLCanvasElement | null = null;
let U: U = {};
/** asosiy dastur va 360° dasturi (birinchi burilishda tuziladi) */
let main: { p: WebGLProgram; U: U } | null = null;
let turnp: { p: WebGLProgram; U: U } | null = null;
let turnBusy: Promise<boolean> | null = null;
const pans = new Map<string, Pan>();
const panWait = new Map<string, Promise<Pan | null>>();
const panBad = new Set<string>();
let noise: WebGLTexture | null = null;
let failed = false;
const cache = new Map<string, Tex>();
const pending = new Map<string, Promise<Tex | null>>();
const views = new Set<View>();
let raf = 0;
let last = 0;
/** oldingi kadr chaqirilgan vaqt (0 — aylanish endi boshlandi) */
let beatAt = 0;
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
  /** foydalanuvchi harakatni o'chirgan (qurilma sekinligidan emas) */
  quiet?: boolean;
  /** ozgina qismi ko'rinib turibdi */
  thin?: boolean;
  /** 360°: burilish holati (radian) */
  look: Look;
  /** qo'l bilan o'chirilgan/yoqilgan chiroqlar (guruh nomi bo'yicha) */
  lamps: Map<string, Lamp>;
  /** ko'z qorong'iga o'rganishi: 0 — odatiy, 1 — hamma chiroq o'chgan */
  dusk: number;
  /** suvga tegish: lavhadagi nuqta va vaqti */
  touch?: [number, number, number];
  /** ekran nuqtasi (-1..1) -> lavha nuqtasi (0..1) va ekran nuqtasiga to'g'ri keladigan kenglik */
  at?: (nx: number, ny: number) => [number, number, number] | null;
  /** teskarisi: lavha nuqtasi (yoki atrofdagi yo'nalish, radian) ekranning qayerida: x, y (-1..1) va oldindami */
  put?: (x: number, y: number, dir?: boolean) => [number, number, boolean];
  /** kun vaqtining tusi (chiziqli fazoda ko'paytuvchi) */
  grade?: number[];
  /** sahnadan nechta buyum olingan (0 — hammasi joyida) va jami nechta olib bo'ladi: har biriga alohida chizilgan surat bor */
  bare?: number;
  bares?: number;
}

export interface Lamp {
  on: boolean;
  /** hozirgi yonish kuchi 0..1 */
  k: number;
  /** o'chirilgan vaqt — tutuni shundan boshlanadi */
  off: number;
}

export interface Look {
  /** barmoq bilan surilgan burilish */
  dy: number;
  dp: number;
  /** ko'rinayotgan (silliqlangan) burilish */
  yaw: number;
  pitch: number;
  /** datchikning boshlang'ich holati */
  ry: number | null;
  rp: number;
  /** panorama tayyor bo'lgach 0 dan 1 ga ochiladi */
  k: number;
  /** barmoq ekranda */
  hold: boolean;
  vy: number;
  vp: number;
  calm: number;
  /** to'liq ekranli "atrofga qarash": kengroq burchak, o'zi markazga qaytmaydi */
  full: boolean;
  /** katta sahna: atrofi darhol yuklanadi, telefon qancha burilsa sahna ham shuncha buriladi */
  tall: boolean;
  /** katta sahnaning ochilishi 0..1 */
  open: number;
  /** oxirgi kadrdan beri sahna burildi */
  moved: boolean;
  /** kattalashtirish (1 — odatiy) */
  zoom: number;
  wide: number;
  /** datchik bilan boshqarilsin */
  sense: boolean;
  onTurn?: (yaw: number, pitch: number) => void;
  told: number;
  /** ekranning bir nuqtasi necha radian */
  pp: number;
}
const newLook = (full: boolean, tall = false): Look => ({ tall, open: 0, moved: false, dy: 0, dp: 0, yaw: 0, pitch: 0, ry: null, rp: 0, k: 0, hold: false, vy: 0, vp: 0, calm: 0, full, zoom: 1, wide: 0, sense: true, told: 0, pp: 0.002 });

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
const uniforms = (g: WebGLRenderingContext, p: WebGLProgram) => {
  const o: U = {};
  g.useProgram(p);
  const n = g.getProgramParameter(p, g.ACTIVE_UNIFORMS) as number;
  for (let i = 0; i < n; i++) {
    const nm = g.getActiveUniform(p, i)!.name;
    o[nm.replace("[0]", "")] = g.getUniformLocation(p, nm);
  }
  g.uniform1i(o.A, 0);
  g.uniform1i(o.D, 1);
  g.uniform1i(o.N, 2);
  if (o.P) g.uniform1i(o.P, 3);
  if (o.Q) g.uniform1i(o.Q, 4);
  return o;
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
      pans.clear();
      panWait.clear();
      main = turnp = null;
      turnBusy = null;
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
    main = { p, U: uniforms(gl, p) };
    U = main.U;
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
  if (import.meta.env.MODE === "single") return createImageBitmap(await (await import("./pack")).packed(url), { colorSpaceConversion: "none", premultiplyAlpha: "none" });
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

const bareId = (id: string, n?: number) => (n ? `${id}.b${n}` : id);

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
          const live = new Set([...views].flatMap((v) => Array.from({ length: (v.bares || 0) + 1 }, (_, i) => bareId(v.id, i))));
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

/** 360° dasturini fonda tuzadi: tayyor bo'lguncha sahna oddiy ko'rinishda ishlayveradi */
function buildTurn(): Promise<boolean> {
  if (turnp) return Promise.resolve(true);
  turnBusy ||= new Promise<boolean>((done) => {
    const g = gl;
    if (!g) return done(false);
    const ext = g.getExtension("KHR_parallel_shader_compile") as { COMPLETION_STATUS_KHR: number } | null;
    const p = g.createProgram()!;
    const sh = ([[g.VERTEX_SHADER, VERT], [g.FRAGMENT_SHADER, "#define PANO\n" + FRAG]] as const).map(([k, src]) => {
      const q = g.createShader(k)!;
      g.shaderSource(q, src);
      g.compileShader(q);
      g.attachShader(p, q);
      return q;
    });
    g.bindAttribLocation(p, 0, "p");
    g.linkProgram(p);
    const end = () => {
      if (g !== gl) return done(false);
      if (!g.getProgramParameter(p, g.LINK_STATUS)) {
        console.warn("Ihyo 360:", sh.map((q) => g.getShaderInfoLog(q)).join(" "), g.getProgramInfoLog(p));
        return done(false);
      }
      turnp = { p, U: uniforms(g, p) };
      if (main) g.useProgram(main.p);
      done(true);
    };
    const wait = () => (ext && !g.isContextLost() && !g.getProgramParameter(p, ext.COMPLETION_STATUS_KHR) ? setTimeout(wait, 40) : end());
    setTimeout(wait, ext ? 40 : 0);
  });
  return turnBusy;
}

const tick = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

/** Katta panoramani bo'laklab yuklaydi — kadrlar uzilib qolmasin */
async function uploadBig(unit: number, im: Pic, repeat: boolean): Promise<WebGLTexture | null> {
  const g = gl;
  if (!g) return null;
  const max = g.getParameter(g.MAX_TEXTURE_SIZE) as number;
  let w = im.width;
  let h = im.height;
  let src: Pic = im;
  if (w > max) {
    h = Math.round((h * max) / w);
    w = max;
    src = await createImageBitmap(im as ImageBitmap, { resizeWidth: w, resizeHeight: h, resizeQuality: "high" });
  }
  const x = g.createTexture()!;
  const bind = () => {
    g.activeTexture(unit);
    g.bindTexture(g.TEXTURE_2D, x);
    g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, 0);
    g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, 0);
  };
  bind();
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, repeat && !(w & (w - 1)) && !(h & (h - 1)) ? g.REPEAT : g.CLAMP_TO_EDGE);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
  g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR);
  const rows = 256;
  if (h <= 1024 || typeof createImageBitmap !== "function" || !(src instanceof ImageBitmap)) g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, src);
  else {
    g.texImage2D(g.TEXTURE_2D, 0, g.RGB, w, h, 0, g.RGB, g.UNSIGNED_BYTE, null);
    for (let y = 0; y < h; y += rows) {
      const cut = await createImageBitmap(src, 0, y, w, Math.min(rows, h - y), { colorSpaceConversion: "none", premultiplyAlpha: "none" });
      await tick();
      if (g !== gl) return null;
      bind();
      g.texSubImage2D(g.TEXTURE_2D, 0, 0, y, g.RGB, g.UNSIGNED_BYTE, cut);
      cut.close();
    }
  }
  if ("close" in src) src.close();
  return x;
}

function loadPan(v: View): Promise<Pan | null> {
  const id = v.id;
  const c = pans.get(id);
  if (c) return Promise.resolve(c);
  let w = panWait.get(id);
  if (!w) {
    const f = v.m.base! + id.replace("#", "_");
    w = Promise.all([img(`${f}.p.avif`), img(`${f}.q.avif`), buildTurn()])
      .then(async ([a, b, ok]) => {
        if (!ok || !gl) return null;
        const p = await uploadBig(gl.TEXTURE3, a, true);
        const q = gl && (await uploadBig(gl.TEXTURE4, b, false));
        if (!p || !q || !gl) return null;
        const t: Pan = { p, q, used: performance.now() };
        pans.set(id, t);
        // panorama katta: ikkitadan ortig'i xotirada turmaydi
        const live = new Set([...views].filter((x) => x.look.k > 0).map((x) => x.id));
        for (const [k, x] of [...pans].filter(([k]) => k !== id && !live.has(k)).sort((x, y) => x[1].used - y[1].used).slice(0, Math.max(0, pans.size - 2))) {
          gl.deleteTexture(x.p);
          gl.deleteTexture(x.q);
          pans.delete(k);
        }
        return t;
      })
      .catch(() => {
        panBad.add(id);
        return null;
      })
      .finally(() => panWait.delete(id));
    panWait.set(id, w);
  }
  return w;
}

/** ekran markaziga eng yaqin yirik sahna */
let lead: View | null = null;
let leadAt = 0;
const mixn = (a: number, b: number, k: number) => a + (b - a) * k;
const sst = (a: number, b: number, x: number) => {
  const q = Math.max(0, Math.min(1, (x - a) / (b - a)));
  return q * q * (3 - 2 * q);
};
export const wrap = (a: number) => a - Math.round(a / (2 * Math.PI)) * 2 * Math.PI;

/** Sahna aylana oladimi (panoramasi bormi) */
export const canTurn = (m: Live) => !!(m.v && m.p) && !failed;

/** Burilishni yangilaydi. Qaytaradi: panorama bilan chizish kerakmi */
function steer(v: View, now: number, dt: number): Pan | null {
  const L = v.look;
  const m = v.m;
  if (!canTurn(m) || panBad.has(v.id)) return null;
  const s = L.sense && (!v.quiet || L.full) && (!v.once || L.full || L.tall) ? heading() : null;
  let ty = L.dy;
  let tp = L.dp;
  if (s) {
    if (L.ry == null) {
      L.ry = s.yaw;
      L.rp = s.pitch;
    }
    ty += wrap(s.yaw - L.ry);
    tp += s.pitch - L.rp;
  }
  // barmoq qo'yib yuborilgach inersiya bilan aylanadi
  if (!L.hold && (Math.abs(L.vy) > 1e-4 || Math.abs(L.vp) > 1e-4)) {
    L.dy += L.vy * dt;
    L.dp += L.vp * dt;
    const f = Math.exp(-dt * 3.2);
    L.vy *= f;
    L.vp *= f;
  }
  // tik burchak: tepa va oyoq ostigacha
  const p0 = m.v![0];
  const lim = 1.46;
  const over = p0 + tp > lim ? lim - p0 - tp : p0 + tp < -lim ? -lim - p0 - tp : 0;
  if (over) {
    L.dp += over;
    tp += over;
  }
  const big = Math.hypot(wrap(ty), tp);
  // lentada: qo'l tinch tursa sahna asta o'z ko'rinishiga qaytadi
  const quiet = !L.hold && (!s || s.speed < 0.08) && Math.abs(L.vy) + Math.abs(L.vp) < 0.02;
  L.calm = quiet ? L.calm + dt : 0;
  if (!L.full && !L.tall && L.calm > (big < 0.3 ? 1.2 : 7)) {
    const k = Math.min(1, dt * (big < 0.3 ? 0.35 : 0.9));
    L.dy -= wrap(ty) * k;
    L.dp -= tp * k;
  }
  if (big > (L.k > 0 ? 0.012 : 0.04) || L.full || L.tall) {
    const x = pans.get(v.id);
    if (!x || !turnp) {
      // bir ekranda bir nechta sahna bo'lsa, atrofi faqat asosiysiniki yuklanadi
      if (L.full || L.tall || L.hold || Math.abs(L.dy) > 0.05 || (lead === v && now - leadAt > 450)) void loadPan(v);
      return null;
    }
    x.used = now;
    L.open = v.once ? 1 : Math.min(1, L.open + dt / 1.5);
    L.k = Math.min(1, L.k + dt * 1.8);
    const e = sst(0, 1, L.k);
    const q = Math.min(1, dt * (L.hold ? 26 : 13));
    const gy = wrap(ty * e - L.yaw);
    const gp = tp * e - L.pitch;
    L.moved = Math.abs(gy) + Math.abs(gp) > 0.0012;
    L.yaw += gy * q;
    L.pitch += gp * q;
    if (Math.abs(L.yaw - L.told) > 0.02) {
      L.told = L.yaw || 1e-6;
      L.onTurn?.(wrap(L.yaw), L.pitch);
    }
    return x;
  }
  if (L.k > 0) {
    // markazga qaytdi: oddiy ko'rinishga o'tamiz
    const q = Math.min(1, dt * 10);
    L.yaw -= wrap(L.yaw) * q;
    L.pitch -= L.pitch * q;
    if (Math.abs(wrap(L.yaw)) + Math.abs(L.pitch) < 0.002) {
      L.k = L.yaw = L.pitch = 0;
      if (L.told) L.onTurn?.((L.told = 0), 0);
    }
    return pans.get(v.id) || null;
  }
  return null;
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

/** Chiroqlar holati lavhaga tegishli: ro'yxatdagi va to'liq ekrandagi ko'rinishda bir xil, ilova yopilguncha saqlanadi */
const lampSets = new Map<string, Map<string, Lamp>>();
const lampsOf = (id: string) => {
  let l = lampSets.get(id);
  if (!l) lampSets.set(id, (l = new Map()));
  return l;
};
/** Foydalanuvchi hamma chiroqni o'chirib qo'yganmi */
export const lampsOut = (id: string, m: Live) => m.fl.length > 0 && flames(m).every((g) => lampSets.get(id)?.get(g)?.on === false);

/** Yonib turgan alangasi bor chiroq guruhlari */
const flames = (m: Live) => [...new Set(m.fl.map((f) => f[5]))];
export const hasLamps = (m: Live) => m.fl.length > 0 && !failed;

function light(v: View, g: string, on: boolean) {
  const l = v.lamps.get(g) || { on: !on, k: on ? 0 : 1, off: 0 };
  l.on = on;
  if (!on) l.off = performance.now();
  v.lamps.set(g, l);
  for (const x of views)
    if (x.id === v.id && x.once) {
      l.k = on ? 1 : 0;
      x.dusk = lampsOut(v.id, v.m) ? 1 : 0;
      x.ready = false;
    }
  start();
}
/** Guruh hozir yonib turibdimi (o'zi o'chib-yonadigan sahnalarda ayni lahzadagi holati) */
const lit = (v: View, g: string) => {
  const l = v.lamps.get(g);
  if (l) return l.on;
  if (v.once) return true;
  const T = v.m.T || 14;
  const s = (performance.now() - v.t0) / 1000;
  return curve(v.m.L[g] ?? "f", ((s + T * 0.12) % T) / T, s, v.seed) > 0.25;
};
/** Shu lavhaning barcha chiroqlarini birdan o'chiradi yoki yoqadi. Qaytaradi: endi yonyaptimi */
export function toggleLamps(id: string): boolean | null {
  const v = [...views].find((x) => x.id === id && x.m.fl.length);
  if (!v) return null;
  const gs = flames(v.m);
  const r = !gs.some((g) => lit(v, g));
  for (const g of gs) light(v, g, r);
  return r;
}

/** Chiroqlarni aniq holatga qo'yadi (o'z-o'zidan o'chib-yonishini ham to'xtatadi) */
export function setLamps(v: View, on: boolean, now = false) {
  for (const g of flames(v.m)) {
    const l = v.lamps.get(g);
    if (!l) v.lamps.set(g, { on: !on, k: on ? 1 : 0, off: 0 });
    if (now) v.lamps.get(g)!.k = on ? 1 : 0;
    light(v, g, on);
    if (now && !on) v.lamps.get(g)!.off = -1e6;
  }
  if (now) v.dusk = on || !v.m.fl.length ? 0 : 1;
}
/** Sahnadan chiqilganda: chiroqlar yana o'z holicha yonadi */
export const freeLamps = (id: string) => lampSets.get(id)?.clear();

/** Sahnaga bosildi: chiroqqa tegsa — o'chadi yoki yonadi (true), suvga tegsa — halqa tarqaladi */
export function tap(v: View, x: number, y: number): boolean | "out" | "lit" {
  const r = v.el.getBoundingClientRect();
  const p = v.at?.(((x - r.left) / r.width) * 2 - 1, 1 - ((y - r.top) / r.height) * 2);
  if (!p) return false;
  const [u, w, du] = p;
  const ia = v.m.w / v.m.h;
  let best = "";
  let bd = 1e9;
  for (const f of v.m.fl) {
    // alanga o'rni; barmoq uchun yetarli kenglik
    const d = Math.hypot((u - f[0]) / du, (w - f[1] + f[3] * f[4] * 0.3) / ia / du);
    const lim = Math.max(30, (f[3] * f[4] * 1.5) / ia / du);
    if (d < lim && d < bd) {
      bd = d;
      best = f[5];
    }
  }
  if (best) {
    const on = !lit(v, best);
    light(v, best, on);
    return on ? "lit" : "out";
  }
  if (v.m.fx?.water && !v.once) {
    // suv tekisligidagi nuqta (ko'z balandligi birligida)
    const [p0, tw, th, sx, sy] = v.m.v ?? VIEW0;
    const hx = (u - 0.5) * 2 * tw + sx;
    const hy = (0.5 - w) * 2 * th + sy;
    const down = -(Math.cos(p0) * hy + Math.sin(p0));
    if (down > 0.004) {
      v.touch = [hx / down, (Math.cos(p0) - Math.sin(p0) * hy) / down, performance.now()];
      start();
    }
  }
  return false;
}

const F3 = (c: number[] | undefined, d: [number, number, number]) => (c && c.length >= 3 ? c : d) as [number, number, number];

/** Kamerasi yozilmagan sahna uchun o'rtacha ko'rinish */
const VIEW0 = [-0.2, 0.4, 0.27, 0, 0];

function draw(v: View, x: Tex, at: number, pan: Pan | null) {
  const g = gl!;
  const m = v.m;
  const kit = pan && turnp ? turnp : main!;
  if (U !== kit.U) {
    g.useProgram(kit.p);
    U = kit.U;
  }
  const still = v.once;
  const now = still ? v.t0 : at;
  // tiniq kadrda hamma yorug'lik to'liq yonib turadi
  const level = still ? () => 1 : curve;
  const t = (now - v.t0) / 1000 + v.seed * 40;
  const T = m.T || 14;
  const u = ((((now - v.t0) / 1000 + T * 0.12) % T) + T) % T / T;
  // qo'l tekkan chiroq o'z maromidan chiqib, foydalanuvchiga bo'ysunadi
  const lev = (k: string, c: Live["L"][string] | undefined, s: number) => {
    const l = v.lamps.get(k);
    return l ? l.k * (still ? 1 : flick(t, s)) : level(c, u, t, s);
  };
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
  g.uniform2f(U.li, m.c[0] ? lev(m.c[0], m.L[m.c[0]] ?? (m.c[0] === "fire" ? "f" : 1), v.seed) : 0, m.c[1] ? lev(m.c[1], m.L[m.c[1]] ?? (m.c[1] === "fire" ? "f" : 1), v.seed + 1) : 0);
  const mk = Object.keys(m.m);
  const mv = new Float32Array(24);
  mk.slice(0, 6).forEach((k, i) => {
    const [c, s, tint] = m.m[k];
    const l = lev(k, m.L[k], v.seed + i) * s;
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
  const smoke = [...(v.bare ? [] : v.lamps.size && f.steam && m.fl.length ? f.steam.filter((s) => !s[5]) : f.steam || [])];
  // o'chgan pilikdan ingichka tutun ko'tariladi
  if (v.lamps.size && !still)
    for (const q of m.fl) {
      const l = v.lamps.get(q[5]);
      const a = l && !l.on ? (at - l.off) / 1000 : 99;
      if (a > 6 || smoke.length > 2) continue;
      const z = Math.max(0.1, Math.min(0.34, q[3] * q[4] * 7));
      smoke.push([q[0], q[1], z, 0.62 * Math.min(1, a * 3) * Math.exp(-Math.max(0, a - 0.6) * 0.62), [0.2, 0.2, 0.225]]);
    }
  smoke.slice(0, 3).forEach((s, i) => {
    sv.set([s[0], s[1], s[2], s[3] * (s[5] ? level(s[5] as number[], u, t, 0) : 1)], i * 4);
    scv.set([...F3(s[4] as number[], [0.75, 0.75, 0.72]), 0], i * 4);
  });
  g.uniform4fv(U.st, sv);
  g.uniform4fv(U.stc, scv);
  g.uniform1i(U.sn, Math.min(3, smoke.length));
  const r = f.ray;
  g.uniform4f(U.ray, r ? r[0] : 0, r ? r[1] : 0, r ? r[2] * (r[5] ? lev(r[5], m.L[r[5]], 0) : 1) : 0, r ? r[3] : 1);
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
  const wt = v.touch ? (at - v.touch[2]) / 1000 : 99;
  g.uniform3f(U.tap, v.touch?.[0] ?? 0, v.touch?.[1] ?? 0, wt < 6 ? wt : -1);
  if (m.v) v.look.pp = (2 * m.v[1] * cw) / Math.max(1, v.el.clientWidth);
  const zm = still ? 1.01 : cam[0] + 0.012 * Math.sin(a * 0.5);
  v.at = (nx, ny) => [(cx + (nx * 0.5 + 0.5) * cw - 0.5) / zm + 0.5, (cy + (0.5 - ny * 0.5) * ch - 0.5) / zm + 0.5, cw / zm / Math.max(1, v.el.clientWidth)];
  v.put = (x, y, dir) => (dir ? [x * 4, y * 4, Math.abs(x) < 0.4] : [((x - 0.5) * zm + 0.5 - cx) / (cw / 2) - 1, 1 - ((y - 0.5) * zm + 0.5 - cy) / (ch / 2), true]);
  let crop: { cx: number; cy: number; cw: number; ch: number; away?: boolean } = { cx, cy, cw, ch };
  if (pan && turnp) crop = turnView(v, pan, W, H, crop, lev);
  const vw = m.v ?? VIEW0;
  g.uniform4f(U.hv, vw[1], vw[2], vw[3], vw[4]);
  g.uniform2f(U.pit, Math.cos(vw[0]), Math.sin(vw[0]));
  g.uniform1f(U.vig, m.vig ?? 0.42);
  g.uniform1f(U.expo, 1 + 0.55 * v.dusk);
  const gr = v.grade || WHITE;
  g.uniform3f(U.gr, gr[0], gr[1], gr[2]);
  g.drawArrays(g.TRIANGLES, 0, 3);
  const x2 = v.ctx;
  x2.globalCompositeOperation = "source-over";
  x2.globalAlpha = 1;
  x2.drawImage(glc!, 0, glc!.height - H, W, H, 0, 0, W, H);
  v.parts.draw(x2, W, H, t, u, crop, v.lamps.get("fire")?.k ?? 1, !!v.bare);
}

const WHITE = [1, 1, 1];

/** 360° kadr: ekran nurlarini dunyo yo'nalishiga buradi. Zarralar uchun asosiy kadrning ekrandagi o'rnini qaytaradi */
function turnView(v: View, pan: Pan, W: number, H: number, c: { cx: number; cy: number; cw: number; ch: number }, lev: (k: string, c: Live["L"][string] | undefined, s: number) => number) {
  const g = gl!;
  const m = v.m;
  const L = v.look;
  const [p0, tw, th, sx, sy] = m.v!;
  g.activeTexture(g.TEXTURE3);
  g.bindTexture(g.TEXTURE_2D, pan.p);
  g.activeTexture(g.TEXTURE4);
  g.bindTexture(g.TEXTURE_2D, pan.q);
  const big = Math.hypot(wrap(L.yaw), L.pitch);
  // burilgan sari ko'rish burchagi kengayadi, asosiy ko'rinishga qaytsa — avvalgi kadr
  const far = sst(0.03, 0.6, big);
  // katta sahna atrofi tayyor bo'lgach asta ochiladi: kamera bir qadam orqaga chekingandek
  L.wide = L.tall ? sst(0, 1, L.open) : L.wide + ((L.full ? 1 : 0) - L.wide) * 0.09;
  const w = Math.max(far, L.wide);
  const hy0 = th * c.ch;
  // katta sahnada asosiy kadrning butun eni sig'adi, tepa va pasti atrofdan to'ladi
  const goal = (L.tall ? (L.full ? Math.max((tw * 0.8 * H) / W, th * 1.1) : Math.max((tw * H) / W, th * 0.92)) : L.full ? Math.max(0.84, hy0) : Math.max(0.56, hy0)) / L.zoom;
  const hy = mixn(hy0, goal, w);
  const hx = (hy * W) / H;
  L.pp = (2 * hx) / Math.max(1, v.el.clientWidth);
  const xc = (sx + tw * (2 * c.cx + c.cw - 1)) * (1 - w);
  const yc = (sy + th * (1 - 2 * c.cy - c.ch)) * (1 - w);
  g.uniform4f(U.scr, xc, yc, hx, hy);
  const cp = Math.cos(p0);
  const sp = Math.sin(p0);
  // markaz siljishi yo'qolganda kadr sakramasin: yo'qolgan qism burilishga qo'shiladi
  const yaw = L.yaw + Math.atan(sx + tw * (2 * c.cx + c.cw - 1)) * w;
  const pit = p0 + L.pitch + Math.atan(sy + th * (1 - 2 * c.cy - c.ch)) * w * (L.full ? 0.6 : 1);
  const a = Math.cos(yaw);
  const b = Math.sin(yaw);
  const e = Math.cos(pit);
  const f = Math.sin(pit);
  // ustunlar: o'ng, tepa, oldinga
  g.uniformMatrix3fv(U.rot, false, [a, 0, -b, -f * b, e, -f * a, e * b, f, e * a]);
  const P = m.p!;
  g.uniform4f(U.pa, P.s, P.g, P.n, w);
  const lv = P.l.map((k, i) => lev(k, m.L[k] ?? (k === "fire" ? "f" : 1), v.seed + i) - 1);
  g.uniform3f(U.pl0, lv[0] || 0, lv[1] || 0, lv[2] || 0);
  g.uniform2f(U.pl1, lv[3] || 0, lv[4] || 0);
  g.uniform1f(U.qb, P.b ?? 0);
  const hor = m.fx?.hor ?? 0.6;
  const real = 0.5 - 0.5 * ((Math.tan(-p0) - sy) / th);
  g.uniform3f(U.sh, wrap(L.yaw) / (2 * tw), -L.pitch / (2 * th), (hor - real) * (1 - w));
  // zarralar: ekran markazidagi nur asosiy kadrning qayeriga tushadi
  const ray = (nx: number, ny: number) => {
    const X = xc + nx * hx;
    const Y = yc + ny * hy;
    const wx = a * X - f * b * Y + e * b;
    const wy = e * Y + f;
    const wz = -b * X - f * a * Y + e * a;
    const hz = sp * wy + cp * wz;
    return [0.5 + (0.5 * (wx / hz - sx)) / tw, 0.5 - (0.5 * ((cp * wy - sp * wz) / hz - sy)) / th, hz];
  };
  v.at = (nx, ny) => {
    const a = ray(nx, ny);
    const b = ray(nx + 0.02, ny);
    if (a[2] < 0.2 || a[0] < 0 || a[0] > 1 || a[1] < 0 || a[1] > 1) return null;
    return [a[0], a[1], Math.max(1e-5, Math.hypot(b[0] - a[0], (b[1] - a[1]) * 1.5) / (0.01 * Math.max(1, v.el.clientWidth)))];
  };
  v.put = (x, y, dir) => {
    let wx = Math.cos(y) * Math.sin(x);
    let wy = Math.sin(y);
    let wz = Math.cos(y) * Math.cos(x);
    if (!dir) {
      const Y = sy + th * (1 - 2 * y);
      wx = sx + tw * (2 * x - 1);
      wy = cp * Y + sp;
      wz = cp - sp * Y;
    }
    const z = e * b * wx + f * wy + e * a * wz;
    const X = a * wx - b * wz;
    const Y = -f * b * wx + e * wy - f * a * wz;
    if (z < 0.02) return [Math.sign(X || 1) * 9, Y * 4, false];
    return [(X / z - xc) / hx, (Y / z - yc) / hy, true];
  };
  const o = ray(0, 0);
  const dx = ray(0.2, 0);
  const dy = ray(0, 0.2);
  if (o[2] < 0.35 || dx[2] < 0.2 || dy[2] < 0.2) return { ...c, away: true };
  const nw = Math.abs(dx[0] - o[0]) * 10;
  const nh = Math.abs(dy[1] - o[1]) * 10;
  return { cx: o[0] - nw / 2, cy: o[1] - nh / 2, cw: nw, ch: nh };
}

/** Ishi qolmagan ko'rinish: bitta kadri chizib bo'lingan */
const resting = (v: View) => !!v.once && !!v.ready && !v.look.full && (v.look.tall ? v.quiet && !v.look.hold && !v.look.moved && Math.abs(v.look.vy) < 0.001 : !v.look.hold && !v.look.k && Math.abs(v.look.dy) < 0.002);
function redraw() {
  for (const v of views) v.ready = false;
}

function frame(now: number) {
  raf = 0;
  if (document.hidden || ![...views].some((v) => !resting(v) && !bad.has(v.id))) return;
  raf = requestAnimationFrame(frame);
  const beat = beatAt ? now - beatAt : 0;
  beatAt = now;
  tiltX += (tX - tiltX) * 0.08;
  tiltY += (tY - tiltY) * 0.08;
  if (!gl && !init()) {
    cancelAnimationFrame(raf);
    raf = 0;
    return;
  }
  let best: View | null = null;
  for (const v of views) if (v.el.clientHeight > 150 && (!best || Math.abs(v.scroll) < Math.abs(best.scroll))) best = v;
  if (best !== lead) {
    lead = best;
    leadAt = now;
  }
  let worked = false;
  const t0 = performance.now();
  for (const v of views) {
    if (now < v.next - 4 || resting(v)) continue;
    if (calm.level === 2 && v.ready) {
      v.next = now + 120;
      continue;
    }
    const ask = (id: string) => !cache.has(id) && !bad.has(id) && (pending.has(id) || !!load(id, v.m.base!));
    ask(v.id);
    for (let i = 1; i <= (v.bares || 0); i++) ask(bareId(v.id, i));
    const now1 = bareId(v.id, v.bare);
    // buyumi olingan surati kelmasa — asl sahna; hali kelayotgan bo'lsa — kutiladi
    const x = cache.get(now1) || (bad.has(now1) || v.ready ? cache.get(v.id) : null);
    if (!x) continue;
    if (!size(v)) continue;
    const dt = Math.min(0.1, Math.max(0.001, (now - (v.w || now - 33)) / 1000));
    v.w = now;
    const pan = steer(v, now, dt);
    if (v.once && v.look.tall && canTurn(v.m) && !panBad.has(v.id)) {
      // atrofi kelguncha tayyor surat turadi — kadr sakramaydi
      if (!pan) {
        v.next = now + 40;
        continue;
      }
      if (v.ready && !v.look.moved && !v.look.hold) {
        v.next = now + 33;
        continue;
      }
    }
    if (v.lamps.size && !v.once) {
      let off = 0;
      for (const l of v.lamps.values()) {
        l.k += ((l.on ? 1 : 0) - l.k) * (1 - Math.exp(-dt * (l.on ? 4.5 : 10)));
        if (!l.on) off++;
      }
      const all = off >= flames(v.m).length ? 1 : 0;
      v.dusk += (all - v.dusk) * (1 - Math.exp(-dt * (all ? 0.8 : 3)));
    }
    // burilayotganda harakat silliq bo'lsin
    const busy = v.look.tall ? v.look.moved || v.look.hold || (!!pan && v.look.open < 1) : !!pan;
    v.next = now + (v.once && !v.look.full ? 0 : 1000 / (busy ? 60 : v.thin ? v.fps / 2 : calm.level ? v.fps * 0.4 : v.fps));
    draw(v, x, now, pan);
    worked = true;
    if (!v.ready) {
      v.ready = true;
      v.onReady?.();
    }
  }
  // sekin qurilmada aniqlikni pasaytirish
  if (worked && !calm.level) {
    const gap = now - last;
    const cost = performance.now() - t0;
    // kadrlar orasi 0,4 s dan oshsa — juda sekin qurilma: tezroq xulosa qilinadi
    const crawl = beat >= 400 && beat < 5000;
    if (crawl) slow += 3;
    else if (cost > 26 || (gap > 70 && gap < 400)) slow++;
    else slow = Math.max(0, slow - 0.25);
    if (slow > 14) {
      if (quality > 0.5) quality = crawl ? 0.5 : Math.max(0.5, quality * 0.8);
      else if (!forced()) {
        // jonli harakat to'xtaydi, har lavhaning oxirgi kadri to'liq aniqlikda chiziladi
        frozen = true;
        quality = 1;
        for (const v of views) v.once = true;
        redraw();
      }
      slow = 0;
    }
  }
  if (worked) last = now;
}

function size(v: View) {
  const r = v.el.getBoundingClientRect();
  if (r.width < 4 || r.height < 4) return false;
  const vh = window.innerHeight || 800;
  v.scroll = Math.max(-1, Math.min(1, (r.top + r.height / 2 - vh / 2) / vh));
  const p = v.el.parentElement!.getBoundingClientRect();
  v.thin = Math.min(p.bottom, vh) - Math.max(p.top, 0) < p.height * 0.3;
  const d = Math.min(2, window.devicePixelRatio || 1) * quality;
  const w = Math.min(v.look.full ? 1280 : 1100, Math.round(r.width * d));
  const h = Math.round((w * r.height) / r.width);
  if (v.el.width !== w || v.el.height !== h) {
    v.el.width = w;
    v.el.height = h;
  }
  return true;
}

export function start() {
  if (raf) return;
  beatAt = 0;
  raf = requestAnimationFrame(frame);
}
if (typeof window !== "undefined")
  window.addEventListener("resize", () => {
    for (const v of views) if (v.once) v.ready = false;
    if (views.size) start();
  });
if (typeof document !== "undefined") document.addEventListener("visibilitychange", () => !document.hidden && views.size && start());

export function addView(o: { id: string; m: Live; el: HTMLCanvasElement; focus: number; fps: number; once?: boolean; full?: boolean; tall?: boolean; look?: Look; onReady?: () => void }): View | null {
  if (!init()) return null;
  const ctx = o.el.getContext("2d", { alpha: false });
  if (!ctx) return null;
  if (!o.once) tilt();
  if (!o.once || o.full) listen();
  if (o.tall && canTurn(o.m)) void buildTurn();
  let s = 0;
  for (const c of o.id) s = (s * 31 + c.charCodeAt(0)) % 997;
  const v: View = { ...o, look: o.look || newLook(!!o.full, !!o.tall), quiet: !!o.once, once: o.once || frozen, ctx, w: 0, h: 0, t0: performance.now(), seed: s / 997, next: 0, scroll: 0, lamps: lampsOf(o.id), dusk: 0, parts: new Particles(o.m, s) };
  if (v.look.tall && pans.has(v.id)) v.look.open = 1;
  views.add(v);
  start();
  return v;
}
/** Asosiy ko'rinishga qaytish: qayerga qarab turilgan bo'lsa, shu yer "oldinga" bo'ladi */
export function recenter(v: View) {
  const L = v.look;
  L.dy = L.dp = L.vy = L.vp = 0;
  L.ry = null;
  L.yaw = wrap(L.yaw);
  start();
}
export function removeView(v: View) {
  v.dead = true;
  views.delete(v);
}
