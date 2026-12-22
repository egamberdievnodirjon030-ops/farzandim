/** Sahnadagi ishlar: har birini foydalanuvchi o'z qo'li bilan bajaradi */
import type { ComponentChildren } from "preact";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { ADHAN_LINES } from "../data/adhan";
import { byId } from "../data/index";
import { playAdhan, stopAdhan } from "../lib/adhan";
import { dkey, today } from "../lib/dates";
import { nowMin, timesFor } from "../lib/planner";
import { fmt, PRAYER_NAMES } from "../lib/prayer";
import { go } from "../lib/router";
import { getState, useStore } from "../lib/store";
import { allowTurn } from "../live/turn";
import { Icon } from "../ui/icons";
import { haptic, openCounter, useBus } from "../ui/kit";
import type { Fx } from "./fx";
import type { Scene } from "./scene";
import { pourSound, sfx } from "./sfx";
import { LIMBS, litr, THOUGHTS, type Act, type At, type Bag, type Ctx, type Thing } from "./story";

const ITEM = `${import.meta.env.BASE_URL}play/`;
export const itemUrl = (n: string) => `${ITEM}${n}.webp`;

export interface Kit {
  sc: Scene;
  fx: Fx;
  k: string;
  c: Ctx;
  set: (b: Bag) => void;
  /** izoh: to'g'ri (ok) yoki tuzatish */
  note: (t: string, ok?: boolean) => void;
  next: (wait?: number) => void;
}
type P<T extends Act["t"]> = { a: Extract<Act, { t: T }>; q: Kit };

const Say = ({ children }: { children: ComponentChildren }) => <p class="kun-say">{children}</p>;

/* ─────────── Sahnaga mixlangan nishon ─────────── */

function Spot({ q, at, label, n = 1, got = 0, lock, edge, onTap }: { q: Kit; at: At; label: string; n?: number; got?: number; lock?: boolean; edge?: boolean; onTap: () => void }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => (el.current ? q.sc.pin({ el: el.current, at, edge }) : undefined), [at.x, at.y]);
  const done = got >= n;
  return (
    <div class={`kpin ${done ? "done" : ""} ${lock ? "lock" : ""}`} ref={el}>
      <button class="spot" onClick={() => (edge && q.sc.face(at) ? haptic(6) : onTap())} disabled={done} aria-label={label}>
        <i class="halo" />
        <i class="core">{done ? <Icon n="check" s={18} w={3} /> : n > 1 ? <b>{got}</b> : null}</i>
        <span>{label}</span>
        <i class="way" />
      </button>
    </div>
  );
}

function Spots({ a, q }: P<"spots">) {
  const [got, setGot] = useState<Record<string, number>>({});
  const live = useRef(got);
  live.current = got;
  const full = (x: Thing, g = live.current) => (g[x.id] || 0) >= (x.n || 1);
  const hit = (x: Thing, quiet?: boolean) => {
    if (full(x)) return;
    if (x.after && !full(a.things.find((y) => y.id === x.after)!)) {
      sfx.no();
      haptic([10, 40, 10]);
      q.note(a.early || "Avval boshqasi.", false);
      return;
    }
    const g = { ...live.current, [x.id]: (live.current[x.id] || 0) + 1 };
    live.current = g;
    setGot(g);
    haptic(12);
    const [px, py] = q.sc.where(x.at);
    if (x.fx === "splash") {
      sfx.splash();
      q.fx.splash(px, py, 22);
      q.sc.ripple({ x: x.at.x, y: x.at.y + 0.3 });
    } else if (x.fx === "dust") {
      sfx.sweep();
      q.fx.dust(px, py, 16);
    } else if (x.fx === "step") sfx.step();
    else if (x.fx === "lamp") {
      if (!quiet) q.sc.lamps(false);
      if (a.things.some((y) => y !== x && !full(y, g))) {
        q.set({ erta: 1 });
        q.note("Qorong'i tushdi. Qolganini endi paypaslab topasiz.", false);
      }
    } else sfx.tok();
    if (x.takes != null) {
      q.sc.left(x.takes);
      q.fx.dust(px, py + 12, 8);
    }
    if (x.re && full(x, g)) q.note(x.re);
    if (a.things.every((y) => full(y, g))) {
      setTimeout(sfx.done, 260);
      q.next(x.re ? 1900 : 900);
    }
  };
  // alanganing o'ziga tegib o'chirsa ham bo'ladi
  useEffect(() => {
    const l = a.things.find((x) => x.fx === "lamp");
    if (!l) return;
    const f = (e: Event) => {
      const d = (e as CustomEvent).detail;
      if (d.k === q.k && !d.on) hit(l, true);
    };
    window.addEventListener("ihyo-lamp", f);
    return () => window.removeEventListener("ihyo-lamp", f);
  }, []);
  return (
    <>
      {a.things.map((x) => (
        <Spot key={x.id} q={q} at={x.at} label={x.label} n={x.n} got={got[x.id]} edge onTap={() => hit(x)} lock={!!x.after && !(got[x.after] >= (a.things.find((y) => y.id === x.after)?.n || 1))} />
      ))}
      <Say>{a.say}</Say>
    </>
  );
}

function Find({ a, q }: P<"find">) {
  const can = !!q.sc.v && !!q.sc.eng?.canTurn(q.sc.v.m);
  const [ok, setOk] = useState(false);
  return (
    <>
      <Spot
        q={q}
        at={can ? a.at : { x: 0.5, y: 0.45 }}
        label={a.label}
        got={ok ? 1 : 0}
        edge
        onTap={() => {
          setOk(true);
          sfx.done();
          haptic(14);
          q.note(a.re);
          q.next(1700);
        }}
      />
      <Say>{a.say}</Say>
    </>
  );
}

/* ─────────── Ko'z qovoqlari ─────────── */

function Lids({ a, q }: P<"lids">) {
  const el = useRef<HTMLDivElement>(null);
  const p = useRef(a.open ? 0.06 : 1);
  const go2 = useRef(a.open ? 0.06 : 1);
  const [help, setHelp] = useState(false);
  const end = useRef(false);
  useEffect(() => {
    let raf = 0;
    const f = () => {
      raf = requestAnimationFrame(f);
      p.current += (go2.current - p.current) * 0.13;
      el.current?.style.setProperty("--p", p.current.toFixed(4));
    };
    raf = requestAnimationFrame(f);
    const t = setTimeout(() => setHelp(true), 4500);
    return () => {
      cancelAnimationFrame(raf);
      clearTimeout(t);
    };
  }, []);
  const fin = () => {
    if (end.current) return;
    end.current = true;
    go2.current = a.open ? 1.25 : 0;
    haptic(14);
    if (a.open) q.sc.tint([0.42, 0.5, 0.74]);
    q.next(a.open ? 1300 : 1500);
  };
  const y = useRef<number | null>(null);
  return (
    <>
      <div
        class="lids"
        ref={el}
        style={`--p:${p.current}`}
        onPointerDown={(e) => {
          y.current = e.clientY;
          (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (y.current == null || end.current) return;
          const d = (y.current - e.clientY) / (window.innerHeight * 0.42);
          y.current = e.clientY;
          go2.current = Math.max(0.03, Math.min(1, go2.current + d));
          if (a.open ? go2.current > 0.86 : go2.current < 0.12) fin();
        }}
        onPointerUp={() => {
          y.current = null;
          if (!end.current) go2.current = a.open ? Math.max(0.06, go2.current * 0.55) : Math.min(1, go2.current * 1.4);
        }}
      >
        <i />
        <i />
        <span class={`swipe ${a.open ? "up" : "dn"}`} aria-hidden="true" />
      </div>
      <Say>{a.say}</Say>
      {help && (
        <button class="btn sm glassy" onClick={fin}>
          {a.open ? "Ko'zni ochish" : "Ko'zni yumish"}
        </button>
      )}
    </>
  );
}

/* ─────────── Duo ─────────── */

function DuaAct({ a, q }: P<"dua">) {
  const tr = useStore((s) => s.settings.translit);
  const d = byId[a.sid].dua!;
  return (
    <>
      <Say>{a.say}</Say>
      <div class="kun-dua">
        <p class="ar" lang="ar">
          {d.ar}
        </p>
        {tr && <p class="tr">{d.tr}</p>}
        <p class="uz">{d.uz}</p>
      </div>
      <button
        class="btn block light"
        onClick={() => {
          sfx.done();
          q.next(60);
        }}
      >
        O'qib bo'ldim
      </button>
    </>
  );
}

/* ─────────── Miswak, supurgi, mato, arqon, beshik ─────────── */

function Stroke({ a, q }: P<"stroke">) {
  const [n, setN] = useState(0);
  const im = useRef<HTMLImageElement>(null);
  const s = useRef({ on: false, x: 0, y: 0, tx: 0, ty: 0, dir: 0, run: 0, n: 0, vx: 0, t: 0, warn: 0, ang: 0 });
  useEffect(() => {
    const w = s.current;
    const [x, y] = q.sc.where(a.at);
    w.x = w.tx = Math.max(90, Math.min(q.sc.w - 90, x));
    w.y = w.ty = y + 30;
    const old = q.sc.tick;
    q.sc.tick = (now, dt) => {
      if (!w.on && a.item) {
        // qo'l kutib turgandek yengil suzadi
        w.tx = q.sc.w / 2 + Math.sin(now / 900) * 14;
        w.ty = y + 40 + Math.sin(now / 640) * 5;
      }
      const f = Math.min(1, dt * (w.on ? 24 : 6));
      const px = w.x;
      w.x += (w.tx - w.x) * f;
      w.y += (w.ty - w.y) * f;
      w.vx += ((w.x - px) / Math.max(dt, 0.008) - w.vx) * 0.2;
      w.ang += (Math.max(-16, Math.min(16, w.vx * 0.02)) - w.ang) * 0.2;
      if (im.current) im.current.style.transform = `translate3d(${w.x - a.w / 2}px,${w.y - im.current.offsetHeight * (a.item === "supurgi" ? 0.86 : 0.5)}px,0) rotate(${w.ang.toFixed(2)}deg)`;
      if (a.slow && q.sc.v) q.sc.v.look.dy += (Math.sin(now / 700) * 0.0003 * Math.min(1, Math.abs(w.vx) / 60));
    };
    return () => {
      q.sc.tick = old;
    };
  }, []);
  const end = n >= a.n;
  const count = () => {
    const w = s.current;
    if (w.n >= a.n) return;
    w.n++;
    setN(w.n);
    haptic(8);
    if (w.n >= a.n) {
      setTimeout(sfx.done, 200);
      q.next(1000);
    }
  };
  const move = (e: PointerEvent) => {
    const w = s.current;
    if (!w.on) return;
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    const d = a.down ? y - w.ty : x - w.tx;
    const v = Math.abs(d) / Math.max(0.004, (e.timeStamp - w.t) / 1000);
    w.t = e.timeStamp;
    if (a.slow && q.sc.v) q.sc.v.look.dy -= d * 0.0007;
    w.tx = x;
    w.ty = y;
    if (a.slow && v > 1500 && e.timeStamp - w.warn > 1600) {
      w.warn = e.timeStamp;
      w.run = 0;
      q.note("Sekinroq, uyqusi qochmasin.", false);
      return;
    }
    if (!d) return;
    if (a.down) {
      if (d > 0) w.run += d;
      if (w.run > 120) {
        w.run = 0;
        sfx.creak();
        count();
      }
      return;
    }
    const dir = Math.sign(d);
    if (dir !== w.dir) {
      w.dir = dir;
      w.run = 0;
    }
    const was = w.run;
    w.run += Math.abs(d);
    if (was < 54 && w.run >= 54) {
      if (a.fx === "dust") {
        sfx.sweep(1.4);
        q.fx.dust(x, y + 14, 12, dir * 260);
      } else if (a.fx === "foam") {
        sfx.brush();
        q.fx.foam(x + a.w * 0.42, y, 7);
      } else if (a.slow) sfx.sweep(0.5);
      count();
    }
  };
  return (
    <>
      <div
        class="kun-pad"
        onPointerDown={(e) => {
          const w = s.current;
          const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
          w.on = true;
          w.tx = e.clientX - r.left;
          w.ty = e.clientY - r.top;
          w.t = e.timeStamp;
          (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        }}
        onPointerMove={move}
        onPointerUp={() => (s.current.on = false)}
        onPointerCancel={() => (s.current.on = false)}
      >
        {a.item && <img ref={im} class="held" src={itemUrl(a.item)} alt="" style={`width:${a.w}px`} draggable={false} />}
        {!n && <span class={`swipe ${a.down ? "dn" : "side"}`} aria-hidden="true" />}
      </div>
      <Say>{a.say}</Say>
      <div class="kun-meter" role="progressbar" aria-valuemin={0} aria-valuemax={a.n} aria-valuenow={n}>
        <i style={`width:${(n / a.n) * 100}%`} class={end ? "ok" : ""} />
      </div>
    </>
  );
}

/* ─────────── Ko'zadan suv quyish ─────────── */

/** To'la kosani to'kmay olib borish: har qadam kosani chayqaltiradi, tinchiguncha kutiladi */
function Balance({ a, q }: P<"carry">) {
  const [n, setN] = useState(0);
  const [foot, setFoot] = useState(1);
  const im = useRef<HTMLImageElement>(null);
  const s = useRef({ ang: 0, v: 0, y: 0, last: 0, n: 0, put: 0, warn: 0 });
  useEffect(() => {
    const w = s.current;
    const old = q.sc.tick;
    q.sc.tick = (now, dt) => {
      w.v += (-46 * w.ang - 2.3 * w.v) * dt;
      w.ang += w.v * dt;
      w.y += (0 - w.y) * Math.min(1, dt * 5);
      if (Math.abs(w.ang) > 17 && now - w.warn > 700) {
        w.warn = now;
        const x = q.sc.w / 2 + Math.sign(w.ang) * a.w * 0.44;
        q.fx.splash(x, q.sc.h * 0.55, 14, 0.7, "206,118,48");
        sfx.splash();
        haptic([20, 40, 20]);
        q.set({ tokildi: 1 });
        q.note("Shoshmang, to'kilyapti. Kosa tinchigach keyingi qadamni qo'ying.", false);
      }
      const el = im.current;
      if (!el) return;
      let x = q.sc.w / 2 + Math.sin(now / 800) * 3;
      let y = q.sc.h * 0.6 + w.y + Math.sin(now / 620) * 3;
      let k = 1;
      if (w.put) {
        w.put = Math.min(1, w.put + dt * 1.1);
        const e = w.put * w.put * (3 - 2 * w.put);
        const [tx, ty] = q.sc.where(a.to);
        x += (tx - x) * e;
        y += (ty - y) * e;
        k = 1 - 0.32 * e;
        el.style.opacity = String(Math.min(1, (1 - w.put) * 3.4));
        if (w.put > 0.7 && a.puts != null) q.sc.left(a.puts);
      }
      el.style.transform = `translate3d(${x - a.w / 2}px,${y - el.offsetHeight / 2}px,0) scale(${k}) rotate(${w.ang.toFixed(2)}deg)`;
    };
    return () => {
      q.sc.tick = old;
      q.sc.zoom = 1;
    };
  }, []);
  const step = (f: number) => {
    const w = s.current;
    if (f !== foot || w.n >= a.n) return;
    const now = performance.now();
    const quick = now - w.last < 620;
    w.last = now;
    w.n++;
    w.v += f * (quick ? 118 : 46);
    w.y = 9;
    setN(w.n);
    setFoot(-f);
    sfx.step();
    haptic(10);
    q.sc.step();
    q.sc.zoom = 1 + 0.5 * (w.n / a.n);
    if (w.n >= a.n)
      setTimeout(() => {
        w.put = 0.001;
        setTimeout(() => {
          sfx.tok();
          haptic(16);
          q.note(a.re);
          q.next(2100);
        }, 900);
      }, 500);
  };
  return (
    <>
      <img ref={im} class="held" src={itemUrl(a.item)} alt="" style={`width:${a.w}px;transform-origin:50% 30%`} draggable={false} />
      <Say>{a.say}</Say>
      <Feet foot={foot} onStep={step} />
      <div class="kun-meter">
        <i style={`width:${(n / a.n) * 100}%`} />
      </div>
    </>
  );
}

const JUG = 196;
const TIP = [0.226, 0.053];
const HUB = [0.6, 0.45];
const TILT = -58;

/** Ko'za: bosib turilganda engashadi, jo'mragidan suv nishonga tushadi */
function Jug({ q, at, onFlow, off }: { q: Kit; at: At; onFlow: (dt: number) => void; off?: boolean }) {
  const im = useRef<HTMLImageElement>(null);
  const s = useRef({ on: false, k: 0, off: false });
  s.current.off = !!off;
  const cb = useRef(onFlow);
  cb.current = onFlow;
  useEffect(() => {
    const w = s.current;
    let snd: ReturnType<typeof pourSound> | null = null;
    const old = q.sc.tick;
    q.sc.tick = (now, dt) => {
      const [tx, ty] = q.sc.where(at);
      const flip = tx > q.sc.w * 0.56 ? -1 : 1;
      const on = w.on && !w.off;
      w.k += ((on ? 1 : 0) - w.k) * Math.min(1, dt * 9);
      const ang = TILT * w.k - 5 * (1 - w.k) + Math.sin(now / 760) * 1.2 * (1 - w.k);
      const r = (ang * Math.PI) / 180;
      const dx = (TIP[0] - HUB[0]) * JUG;
      const dy = (TIP[1] - HUB[1]) * JUG;
      const full = (TILT * Math.PI) / 180;
      // to'liq engashganda jo'mrak nishon ustida bo'ladi
      const hx = tx - flip * (dx * Math.cos(full) - dy * Math.sin(full)) + flip * 5;
      const hy = ty - 128 - (dx * Math.sin(full) + dy * Math.cos(full)) - 14 * (1 - w.k);
      if (im.current) im.current.style.transform = `translate3d(${hx - HUB[0] * JUG}px,${hy - HUB[1] * JUG}px,0) scaleX(${flip}) rotate(${ang.toFixed(2)}deg)`;
      const x0 = hx + flip * (dx * Math.cos(r) - dy * Math.sin(r));
      const y0 = hy + dx * Math.sin(r) + dy * Math.cos(r);
      const flow = on && w.k > 0.72;
      q.fx.stream = flow ? { x0, y0, x1: tx, y1: ty, k: 1 } : q.fx.stream && { ...q.fx.stream, x0, y0, k: 0 };
      if (flow) {
        snd ||= pourSound();
        cb.current(dt);
      } else if (snd) {
        snd.stop();
        snd = null;
      }
    };
    const up = () => (w.on = false);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    return () => {
      q.sc.tick = old;
      q.fx.stream = null;
      snd?.stop();
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
    };
  }, []);
  return (
    <div
      class="kun-pad"
      onPointerDown={(e) => {
        e.preventDefault();
        s.current.on = true;
        haptic(6);
      }}
      onContextMenu={(e) => e.preventDefault()}
    >
      <img ref={im} class="held jug" src={itemUrl("koza")} alt="" style={`width:${JUG}px;transform-origin:${HUB[0] * 100}% ${HUB[1] * 100}%`} draggable={false} />
    </div>
  );
}

function RingPin({ q, at, v, label, over }: { q: Kit; at: At; v: number; label?: string; over?: boolean }) {
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => (el.current ? q.sc.pin({ el: el.current, at }) : undefined), []);
  const C = 2 * Math.PI * 30;
  return (
    <div class={`kpin ringpin ${over ? "over" : ""}`} ref={el}>
      <svg width="72" height="72" viewBox="0 0 72 72" aria-hidden="true">
        <circle cx="36" cy="36" r="30" />
        <circle cx="36" cy="36" r="30" stroke-dasharray={C.toFixed(1)} stroke-dashoffset={(C * (1 - Math.min(1, v))).toFixed(1)} transform="rotate(-90 36 36)" />
      </svg>
      {label && <span>{label}</span>}
    </div>
  );
}

const RATE = 0.1;
function Wudu({ a, q }: P<"wudu">) {
  const at = { x: 0.6, y: 0.53 };
  const s = useRef({ i: 0, got: 0, left: 1, again: false, end: false });
  const [, draw] = useState(0);
  const w = s.current;
  const [name, need] = LIMBS[Math.min(w.i, LIMBS.length - 1)];
  const step = () => {
    if (w.end || w.got < need) return;
    w.i++;
    w.got = 0;
    haptic(10);
    sfx.tok();
    if (w.i >= LIMBS.length) {
      w.end = true;
      const suv = w.again ? 0 : Math.max(0, w.left);
      q.set({ suv });
      sfx.done();
      q.note(suv >= 0.1 ? `Tahorat to'liq. Ko'zada ${litr(suv)} suv ortdi.` : "Tahorat to'liq, lekin suv ortmadi.", suv >= 0.1);
      q.next(2100);
    }
    draw((x) => x + 1);
  };
  useEffect(() => {
    window.addEventListener("pointerup", step);
    return () => window.removeEventListener("pointerup", step);
  });
  return (
    <>
      <Jug
        q={q}
        at={at}
        off={w.end}
        onFlow={(dt) => {
          const had = w.got >= need;
          w.got += RATE * dt;
          w.left -= RATE * dt;
          if (!had && w.got >= need) haptic(16);
          if (w.left <= 0) {
            w.left = 0.5;
            w.again = true;
            q.note("Bir mudd suv tugadi. Quduqdan yana oldingiz: bu safar halqa to'lishi bilan qo'yib yuboring.", false);
          }
          draw((x) => x + 1);
        }}
      />
      {!w.end && <RingPin q={q} at={at} v={w.got / need} label={name} over={w.got > need * 1.25} />}
      <div class="kun-gauge" aria-hidden="true">
        <i style={`height:${w.left * 100}%`} />
        <b>{litr(w.left)}</b>
      </div>
      <Say>{w.i === 0 && !w.got ? a.say : w.got > need * 1.25 ? "Yetdi. Ortig'i isrof bo'lyapti, qo'yib yuboring." : `${name}. ${need <= 0.03 ? "Ho'l kaft kifoya, ozgina quying." : "Bosib turing, halqa to'lgach qo'yib yuboring."}`}</Say>
      <div class="dots" aria-hidden="true">
        {LIMBS.map((_, i) => (
          <i key={i} class={i < w.i ? "on" : i === w.i ? "now" : ""} />
        ))}
      </div>
    </>
  );
}

function Pour({ a, q }: P<"pour">) {
  const [v, setV] = useState(0);
  const end = useRef(false);
  const got = useRef(0);
  return (
    <>
      <Jug
        q={q}
        at={a.at}
        off={v >= 1}
        onFlow={(dt) => {
          got.current += (dt * 0.42) / a.need;
          if (got.current >= 1 && !end.current) {
            end.current = true;
            q.set({ ber: 1 });
            haptic([14, 40, 14]);
            setTimeout(sfx.done, 300);
            q.next(1500);
          }
          setV(Math.min(1, got.current));
        }}
      />
      <RingPin q={q} at={a.at} v={v} label={v ? undefined : "Bosib turing"} />
      <Say>{a.say}</Say>
    </>
  );
}

/* ─────────── Azon ─────────── */

const LINES = ADHAN_LINES;
function Adhan({ a, q }: P<"adhan">) {
  const [i, setI] = useState(0);
  const [no, setNo] = useState(false);
  const [voice, setVoice] = useState(false);
  useEffect(() => () => stopAdhan(), []);
  const l = LINES[Math.min(i, LINES.length - 1)];
  const step = () => {
    sfx.tok();
    haptic(9);
    setNo(false);
    if (i + 1 >= LINES.length) {
      sfx.done();
      q.next(700);
    }
    setI(i + 1);
  };
  const same = { tr: l.tr, ok: !l.reply };
  const haw = LINES.find((x) => x.reply)!.reply!;
  const opts = l.reply ? [same, { tr: haw.tr, ok: true }] : [same];
  return (
    <>
      <Say>{i === 0 ? a.say : l.reply ? "Bu jumlaga qanday javob beriladi?" : "Muazzin aytganini takrorlang."}</Say>
      <div class="kun-dua azon" key={i}>
        <p class="ar" lang="ar">
          {l.ar}
        </p>
        <p class="uz">{l.uz}</p>
      </div>
      <div class="col" style="gap:8px">
        {opts.map((o) => (
          <button
            key={o.tr}
            class={`btn block ${o.ok || !no ? "light" : "glassy"}`}
            disabled={i >= LINES.length || (no && !o.ok)}
            onClick={() => {
              if (o.ok) return step();
              setNo(true);
              sfx.no();
              q.note("Muazzin namozga va najotga chaqirsa, takrorlanmaydi: kuch va quvvat Allohdan so'raladi.", false);
            }}
          >
            {o.tr}
          </button>
        ))}
      </div>
      <div class="row" style="justify-content:space-between;margin-top:12px">
        <div class="dots" style="margin:0">
          {LINES.map((_, n) => (
            <i key={n} class={n < i ? "on" : n === i ? "now" : ""} />
          ))}
        </div>
        <button
          class="kun-link"
          onClick={() => {
            if (voice) stopAdhan();
            else void playAdhan("fajr", { overlay: false });
            setVoice(!voice);
          }}
        >
          <Icon n={voice ? "pause" : "volume"} s={16} /> {voice ? "To'xtatish" : "Azonni eshitish"}
        </button>
      </div>
    </>
  );
}

/* ─────────── Qadam ─────────── */

function Feet({ foot, onStep }: { foot: number; onStep: (f: number) => void }) {
  return (
    <div class="feet">
      {[-1, 1].map((f) => (
        <button key={f} class={`kstep ${f === foot ? "now" : ""} ${f > 0 ? "r" : "l"}`} onClick={() => onStep(f)} aria-label={f > 0 ? "O'ng qadam" : "Chap qadam"}>
          <svg viewBox="0 0 40 64" width="40" height="64" aria-hidden="true">
            <path d="M20 3c8 0 13 7 13 17 0 9-4 12-4 20 0 12-2 21-9 21S9 53 9 43c0-9-4-13-4-23C5 10 11 3 20 3Z" />
            <path d="M8 27h23M10 40h19" fill="none" />
          </svg>
        </button>
      ))}
    </div>
  );
}

function Walk({ a, q }: P<"walk">) {
  const [n, setN] = useState(0);
  const [ask, setAsk] = useState(false);
  const [foot, setFoot] = useState(1);
  useEffect(
    () => () => {
      q.sc.zoom = 1;
    },
    [],
  );
  const go2 = (f: number) => {
    if (ask || n >= a.n || f !== foot) return;
    const m = n + 1;
    setN(m);
    setFoot(-f);
    sfx.step();
    haptic(10);
    q.sc.step();
    q.sc.zoom = 1 + 0.75 * (m / a.n);
    if (a.stop === m) setTimeout(() => setAsk(true), 500);
    if (m >= a.n) q.next(1000);
  };
  if (ask && a.ask?.t === "choice")
    return (
      <Choice
        a={a.ask}
        q={{
          ...q,
          next: () =>
            setTimeout(() => setAsk(false), 1500) as unknown as void,
        }}
        after={() => undefined}
      />
    );
  return (
    <>
      <Say>{a.say}</Say>
      <Feet foot={foot} onStep={go2} />
      <div class="kun-meter">
        <i style={`width:${(n / a.n) * 100}%`} />
      </div>
    </>
  );
}

/* ─────────── Tanlov ─────────── */

function Choice({ a, q }: P<"choice"> & { after?: () => void }) {
  const [bad, setBad] = useState<number[]>([]);
  const [ok, setOk] = useState<number | null>(null);
  return (
    <>
      <Say>{a.say}</Say>
      <div class="col" style="gap:9px">
        {a.opts.map((o, i) => (
          <button
            key={i}
            class={`opt ${ok === i ? "ok" : ""} ${bad.includes(i) ? "bad" : ""}`}
            disabled={ok != null || bad.includes(i)}
            onClick={() => {
              if (o.set) q.set(o.set);
              q.note(o.re, o.ok);
              if (o.ok) {
                sfx.done();
                haptic(14);
                setOk(i);
                q.next(2100);
              } else {
                sfx.no();
                haptic([10, 50, 10]);
                setBad([...bad, i]);
              }
            }}
          >
            {o.say}
            {ok === i && <Icon n="check" s={19} w={2.6} />}
          </button>
        ))}
      </div>
    </>
  );
}

/* ─────────── Haqiqiy ibodat: namoz, tasbeh, tilovat ─────────── */

function Namoz({ a, q }: P<"namoz">) {
  const st = getState();
  const t = timesFor(today(), st);
  const end = a.p === "fajr" ? t.sunrise : t.fajr;
  const m = nowMin(st);
  const now = a.p === "fajr" ? m >= t.fajr && m < t.sunrise : m >= t[a.p] || m < t.fajr;
  return (
    <>
      <Say>{a.say}</Say>
      <div class="kun-card">
        <Icon n="mosque" s={24} />
        <div>
          <b>
            {PRAYER_NAMES[a.p]}: {fmt(t[a.p])} – {fmt(end)}
          </b>
          <p>{now ? "Hozir ayni vaqti. O'qib keling, kuningiz shu yerda kutib turadi." : a.also || `Bugun ${st.profile.cityName} vaqti bilan.`}</p>
        </div>
      </div>
      <button class="btn block light" onClick={() => q.next(60)}>
        {now ? "Namozimni o'qidim" : "Davom etish"}
      </button>
    </>
  );
}

function TasbihAct({ a, q }: P<"tasbih">) {
  useBus("counter-off", () => {
    sfx.done();
    q.next(500);
  });
  return (
    <>
      <Say>{a.say}</Say>
      <button
        class="btn block light"
        onClick={() => {
          openCounter("namozdan-keyingi-zikr");
        }}
      >
        <Icon n="beads" s={20} /> Tasbehni qo'lga olish
      </button>
      <button class="kun-link mid" onClick={() => q.next(60)}>
        Keyinroq aytaman
      </button>
    </>
  );
}

function MushafAct({ a, q }: P<"mushaf">) {
  const read = useStore((s) => s.quran.read[dkey(today())] || 0);
  const back = !!q.c.bag.quron;
  return (
    <>
      <Say>{back ? (read ? `Bugun ${read} sahifa o'qidingiz. Oz bo'lsa ham, doimiy bo'lsin.` : "Mushaf yopildi. Yana ochib o'qishingiz ham mumkin.") : a.say}</Say>
      <button
        class={`btn block ${back ? "glassy" : "light"}`}
        onClick={() => {
          q.set({ quron: 1 });
          setTimeout(() => go("quron"), 60);
        }}
      >
        <Icon n="book" s={20} /> {back ? "Yana o'qish" : "Mushafni ochish"}
      </button>
      {back ? (
        <button class="btn block light" style="margin-top:10px" onClick={() => q.next(60)}>
          Davom etish
        </button>
      ) : (
        <button class="kun-link mid" onClick={() => q.next(60)}>
          Keyinroq o'qiyman
        </button>
      )}
    </>
  );
}

/* ─────────── Buyumni surib qo'yish ─────────── */

/** Barmoq ortidan ergashadigan buyum: ko'tarilganda kattalashadi, qo'yib yuborilsa joyiga qaytadi yoki nishonga tushadi */
function useCarry(q: Kit, w: number, home: () => [number, number], drop: (x: number, y: number) => [number, number] | null) {
  const el = useRef<HTMLImageElement>(null);
  const s = useRef({ on: false, x: 0, y: 0, tx: 0, ty: 0, k: 0, set: null as [number, number] | null, ang: 0, init: false });
  const fns = useRef({ home, drop });
  fns.current = { home, drop };
  useEffect(() => {
    const c = s.current;
    let raf = 0;
    let last = 0;
    const f = (now: number) => {
      raf = requestAnimationFrame(f);
      const dt = Math.min(0.05, (now - (last || now)) / 1000);
      last = now;
      if (!c.on) [c.tx, c.ty] = c.set || fns.current.home();
      if (!c.init) {
        c.x = c.tx;
        c.y = c.ty;
        c.init = q.sc.w > 0;
      }
      const e = Math.min(1, dt * (c.on ? 26 : 10));
      const px = c.x;
      c.x += (c.tx - c.x) * e;
      c.y += (c.ty - c.y) * e;
      c.k += ((c.on ? 1 : 0) - c.k) * Math.min(1, dt * 12);
      c.ang += (Math.max(-14, Math.min(14, ((c.x - px) / Math.max(dt, 0.008)) * 0.016)) - c.ang) * 0.16;
      if (el.current) {
        el.current.style.transform = `translate3d(${c.x - w / 2}px,${c.y - el.current.offsetHeight / 2 - c.k * 12}px,0) scale(${1 + c.k * 0.1}) rotate(${c.ang.toFixed(2)}deg)`;
        el.current.style.setProperty("--lift", c.k.toFixed(3));
      }
    };
    raf = requestAnimationFrame(f);
    return () => cancelAnimationFrame(raf);
  }, []);
  const pos = (e: PointerEvent): [number, number] => {
    const r = (e.currentTarget as HTMLElement).closest(".kun")!.getBoundingClientRect();
    return [e.clientX - r.left, e.clientY - r.top];
  };
  const on = {
    onPointerDown: (e: PointerEvent) => {
      const c = s.current;
      if (c.set) return;
      e.stopPropagation();
      c.on = true;
      [c.tx, c.ty] = pos(e);
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
      haptic(8);
    },
    onPointerMove: (e: PointerEvent) => {
      const c = s.current;
      if (c.on) [c.tx, c.ty] = pos(e);
    },
    onPointerUp: () => {
      const c = s.current;
      if (!c.on) return;
      c.on = false;
      c.set = fns.current.drop(c.tx, c.ty);
    },
    onPointerCancel: () => {
      s.current.on = false;
    },
  };
  return { el, on, s };
}

function DragAct({ a, q }: P<"drag">) {
  const [n, setN] = useState(0);
  const all = a.n || 1;
  const goal = useRef<HTMLDivElement>(null);
  useEffect(() => (goal.current ? q.sc.pin({ el: goal.current, at: a.to, edge: true }) : undefined), []);
  const placed = (x: number, y: number) => {
    const [tx, ty] = q.sc.where(a.to);
    if (Math.hypot(x - tx, y - ty) > 84) return null;
    const m = n + 1;
    setN(m);
    haptic(16);
    if (a.fx === "dust") {
      q.fx.dust(tx, ty, 18);
      sfx.step();
    } else sfx.tok();
    if (a.puts != null) q.sc.left(a.puts);
    q.fx.glow(tx, ty - 10, 10);
    if (m >= all) {
      if (a.item === "xurmo") q.set({ berdi: 1 });
      if (a.item === "danak") q.set({ ekdi: 1 });
      if (a.re) q.note(a.re);
      setTimeout(sfx.done, 240);
      q.next(a.re ? 1900 : 1000);
    }
    return [tx, ty] as [number, number];
  };
  return (
    <>
      {n < all && (
        <div class="kpin goal" ref={goal}>
          <i class="halo" />
          <span>{a.label}</span>
          <i class="way" />
        </div>
      )}
      <Carry key={n} q={q} a={a} drop={placed} left={all - n} />
      <Say>{a.say}</Say>
      {all > 1 && (
        <div class="dots">
          {Array.from({ length: all }, (_, i) => (
            <i key={i} class={i < n ? "on" : i === n ? "now" : ""} />
          ))}
        </div>
      )}
    </>
  );
}

const HOMES = [
  [0.5, 0.66],
  [0.22, 0.66],
  [0.78, 0.66],
  [0.22, 0.42],
  [0.78, 0.42],
];
function Carry({ q, a, drop, left }: { q: Kit; a: Extract<Act, { t: "drag" }>; drop: (x: number, y: number) => [number, number] | null; left: number }) {
  const { el, on } = useCarry(
    q,
    a.w,
    () => {
      if (a.from) {
        const [x, y] = q.sc.where(a.from);
        return [Math.max(a.w * 0.4, Math.min(q.sc.w - a.w * 0.4, x)), y];
      }
      // nishondan uzoqroq, bosh barmoq yetadigan joyda turadi
      const [tx, ty] = q.sc.where(a.to);
      const { w, h } = q.sc;
      return HOMES.map(([x, y]) => [x * w, y * h] as [number, number]).find(([x, y]) => Math.hypot(x - tx, y - ty) > 120 + a.w / 3) || [w * 0.5, h * 0.4];
    },
    drop,
  );
  if (left < 1 && a.puts == null) return null;
  return <img ref={el} class={`held carry ${left < 1 ? "melt" : ""}`} src={itemUrl(a.item)} alt="" style={`width:${a.w}px`} draggable={false} {...on} />;
}

/* ─────────── Nonushta: yeyish yoki olib qo'yish ─────────── */

function Eat({ a, q }: P<"eat">) {
  const N = 5;
  const [at, setAt] = useState<(0 | 1 | 2)[]>(Array(N).fill(0));
  const live = useRef(at);
  live.current = at;
  const eaten = at.filter((x) => x === 1).length;
  const kept = at.filter((x) => x === 2).length;
  const zone = (k: 1 | 2): [number, number] => [q.sc.w * (k === 1 ? 0.24 : 0.76), q.sc.h * 0.29];
  const end = useRef(false);
  const fin = () => {
    if (end.current) return;
    end.current = true;
    const v = live.current;
    const saved = v.filter((x) => x === 2).length;
    q.set({ xurmo: saved, danak: 1 });
    sfx.done();
    if (!saved) q.note("Uchdan biri taom uchun edi. Bugun hammasi yeyildi, sadaqaga qolmadi.", false);
    q.next(saved ? 700 : 2300);
  };
  const put = (i: number, k: 1 | 2) => {
    const v = [...live.current];
    v[i] = k;
    live.current = v;
    setAt(v);
    sfx.tok();
    haptic(12);
    if (k === 1 && v.filter((x) => x === 1).length === 1) q.note("Danagini tashlamang: u hali kerak bo'ladi.");
    if (v.every(Boolean)) fin();
  };
  return (
    <>
      <div class="eat">
        <button class="zone" style="left:24%" onClick={() => put(live.current.indexOf(0), 1)} disabled={!at.includes(0)}>
          <i class="halo" />
          <Icon n="bowl" s={30} />
          <span>Yeyman{eaten ? `: ${eaten}` : ""}</span>
        </button>
        <button class="zone bagz" style="left:76%" onClick={() => put(live.current.indexOf(0), 2)} disabled={!at.includes(0)}>
          <img src={itemUrl("xalta")} alt="" draggable={false} />
          <span>Olib qo'yaman{kept ? `: ${kept}` : ""}</span>
        </button>
      </div>
      {at.map((x, i) => (x ? null : <DateItem key={i} i={i} n={N} q={q} zone={zone} put={put} />))}
      <Say>{a.say}</Say>
      {eaten > 0 && at.includes(0) && (
        <button class="btn block light" onClick={fin}>
          Yetarli
        </button>
      )}
    </>
  );
}

function DateItem({ i, n, q, zone, put }: { i: number; n: number; q: Kit; zone: (k: 1 | 2) => [number, number]; put: (i: number, k: 1 | 2) => void }) {
  const { el, on } = useCarry(
    q,
    54,
    () => [q.sc.w / 2 + (i - (n - 1) / 2) * 60, q.sc.h * 0.625 + Math.abs(i - (n - 1) / 2) * 5],
    (x, y) => {
      for (const k of [1, 2] as const) {
        const [zx, zy] = zone(k);
        if (Math.hypot(x - zx, y - zy) < 92) {
          setTimeout(() => put(i, k), 90);
          return [zx, zy];
        }
      }
      return null;
    },
  );
  return <img ref={el} class="held carry" src={itemUrl("xurmo")} alt="Xurmo" style="width:54px" draggable={false} {...on} />;
}

/* ─────────── G'azab: javob qaytarmaslik ─────────── */

function Resist({ a, q }: P<"resist">) {
  const L = 8;
  const [t, setT] = useState(0);
  const [hot, setHot] = useState(0);
  const end = useRef(false);
  useEffect(() => {
    const id = setInterval(() => {
      setT((x) => {
        const n = Math.min(L, x + 0.1);
        if (n >= L && !end.current) {
          end.current = true;
          sfx.done();
          q.note("O'zingizni tutdingiz. Kuchli kishi shudir.");
          q.next(1900);
        }
        return n;
      });
    }, 100);
    return () => clearInterval(id);
  }, []);
  const words = ["Jim turing.", "Nafas oling.", "Nafas chiqaring.", "Yana bir nafas."];
  return (
    <>
      <div class={`rage ${hot ? "hit" : ""}`} key={hot} style={`--r:${(1 - t / L).toFixed(3)}`} aria-hidden="true" />
      <Say>{t < 0.4 && !hot ? a.say : t < L ? words[Math.floor(t / 2) % 4] : "Olov pasaydi."}</Say>
      <div class="kun-meter calm">
        <i style={`width:${(t / L) * 100}%`} />
      </div>
      <button
        class="btn block shout"
        disabled={t >= L}
        style={`--r:${(1 - t / L).toFixed(3)}`}
        onClick={() => {
          setT(0);
          setHot((x) => x + 1);
          sfx.no();
          haptic([40, 30, 60]);
          q.note("Baqirdingiz, olov kuchaydi. Qaytadan: bu safar tugmaga tegmang.", false);
        }}
      >
        Baqirib javob berish
      </button>
    </>
  );
}

/* ─────────── Ko'zani aylantirib ko'rish ─────────── */

function Jar({ a, q }: P<"jar">) {
  const [f, setF] = useState(14);
  const s = useRef({ x: 0, a: 14 * 15, v: 0, on: false });
  const [ok, setOk] = useState(false);
  useEffect(() => {
    let raf = 0;
    const g = () => {
      raf = requestAnimationFrame(g);
      const w = s.current;
      if (!w.on) {
        w.a += w.v;
        w.v *= 0.94;
      }
      setF((((Math.round(w.a / 15) % 24) + 24) % 24) as number);
    };
    raf = requestAnimationFrame(g);
    return () => cancelAnimationFrame(raf);
  }, []);
  const see = f >= 2 && f <= 6;
  return (
    <>
      <div
        class="kun-pad"
        onPointerDown={(e) => {
          const w = s.current;
          w.on = true;
          w.x = e.clientX;
          w.v = 0;
          (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          const w = s.current;
          if (!w.on || ok) return;
          const d = (e.clientX - w.x) * 0.7;
          w.x = e.clientX;
          w.a += d;
          w.v = w.v * 0.5 + d * 0.5;
        }}
        onPointerUp={() => (s.current.on = false)}
      >
        <div class="jar" style={`background-image:url(${itemUrl("darz")});background-position:${(f % 6) * 20}% ${Math.floor(f / 6) * 33.3333}%`}>
          {see && (
            <button
              class={`crack ${ok ? "ok" : ""}`}
              style={`left:${(0.456 + (f - 4) * 0.072) * 100}%;top:57%`}
              aria-label="Darzni ko'rsatish"
              onPointerDown={(e) => e.stopPropagation()}
              onClick={() => {
                if (ok) return;
                setOk(true);
                s.current.v = 0;
                sfx.tok();
                haptic(18);
                q.note("Topdingiz: suv shu yerdan sizadi.");
                q.next(1700);
              }}
            />
          )}
        </div>
        {f > 11 && f < 17 && <span class="swipe side" aria-hidden="true" />}
      </div>
      <Say>{see ? "Mana bu yerga qarang. Chiziqni bosing." : a.say}</Say>
    </>
  );
}

/* ─────────── Keraklisi va keraksizi ─────────── */

function Sort({ a, q }: P<"sort">) {
  const [i, setI] = useState(0);
  const card = THOUGHTS[i];
  const box = useRef<HTMLDivElement>(null);
  const s = useRef({ x: 0, d: 0, on: false });
  const paint = (d: number, ease = false) => {
    const b = box.current;
    if (!b) return;
    b.style.transition = ease ? "transform .3s, opacity .3s" : "none";
    b.style.transform = `translateX(${d}px) rotate(${d * 0.05}deg)`;
  };
  const pick = (keep: boolean) => {
    if (!card) return;
    if (keep !== card[1]) {
      sfx.no();
      haptic([10, 40, 10]);
      paint(0, true);
      q.note(card[1] ? "Bu o'zingizga tegishli, uni tashlamang." : card[2], false);
      return;
    }
    sfx.tok();
    haptic(12);
    paint(keep ? 420 : -420, true);
    q.note(card[2]);
    setTimeout(() => {
      s.current.d = 0;
      setI(i + 1);
      if (i + 1 >= THOUGHTS.length) {
        sfx.done();
        q.next(900);
      }
    }, 280);
  };
  return (
    <>
      <Say>{a.say}</Say>
      <div class="sort">
        {card && (
          <div
            key={i}
            ref={box}
            class="thought"
            onPointerDown={(e) => {
              s.current = { x: e.clientX, d: 0, on: true };
              (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
            }}
            onPointerMove={(e) => {
              if (!s.current.on) return;
              s.current.d = e.clientX - s.current.x;
              paint(s.current.d);
            }}
            onPointerUp={() => {
              s.current.on = false;
              if (Math.abs(s.current.d) > 80) pick(s.current.d > 0);
              else paint(0, true);
            }}
          >
            {card[0]}
          </div>
        )}
      </div>
      <div class="row" style="gap:10px">
        <button class="btn grow glassy" onClick={() => pick(false)} disabled={!card}>
          <Icon n="chevron-left" s={18} /> Sandiqqa
        </button>
        <button class="btn grow light" onClick={() => pick(true)} disabled={!card}>
          Stolga <Icon n="chevron-right" s={18} />
        </button>
      </div>
    </>
  );
}

/* ─────────── O'ng yonboshga yotish ─────────── */

function Lie({ a, q }: P<"lie">) {
  const [r, setR] = useState(0);
  const end = useRef(false);
  const fin = () => {
    if (end.current) return;
    end.current = true;
    setR(1);
    haptic([12, 60, 12]);
    sfx.sweep(1.6);
    q.note("O'ng yonboshingizga yotdingiz.");
    q.next(1600);
  };
  useEffect(() => {
    void allowTurn();
    const f = (e: DeviceOrientationEvent) => {
      if (e.beta == null || e.gamma == null) return;
      const b = (e.beta * Math.PI) / 180;
      const g = (e.gamma * Math.PI) / 180;
      // yer tomoni telefonning o'ng chetiga qanchalik to'g'ri keladi
      const x = Math.cos(b) * Math.sin(g);
      if (end.current) return;
      setR(Math.max(0, Math.min(1, x / 0.8)));
      if (x > 0.78) fin();
    };
    window.addEventListener("deviceorientation", f);
    return () => window.removeEventListener("deviceorientation", f);
  }, []);
  return (
    <>
      <div class="lie" aria-hidden="true" style={`--r:${r.toFixed(3)}`}>
        <i />
      </div>
      <Say>{a.say}</Say>
      <button class="btn block glassy" onClick={fin}>
        O'ng yonboshga yotdim
      </button>
    </>
  );
}

/* ─────────── Umumiy ─────────── */

const ACTS = { lids: Lids, dua: DuaAct, spots: Spots, stroke: Stroke, wudu: Wudu, pour: Pour, adhan: Adhan, walk: Walk, choice: Choice, namoz: Namoz, tasbih: TasbihAct, mushaf: MushafAct, eat: Eat, find: Find, drag: DragAct, carry: Balance, resist: Resist, jar: Jar, sort: Sort, lie: Lie };

export function ActView({ a, q }: { a: Act; q: Kit }) {
  const C = useMemo(() => ACTS[a.t], [a]) as unknown as (p: { a: Act; q: Kit }) => ComponentChildren;
  return <C a={a} q={q} />;
}
