import type { ComponentChildren } from "preact";
import { isNative, nativeShare } from "../lib/native";
import { useEffect, useRef, useState } from "preact/hooks";
import { byId } from "../data/index";
import type { Sunnah } from "../data/types";
import { addTasbih, getState } from "../lib/store";
import { Icon } from "./icons";

/* ─────────── Global hodisalar (toast, bayram) ─────────── */

type Listener = (v: unknown) => void;
const bus = new Map<string, Set<Listener>>();
export const emit = (ev: string, v?: unknown) => bus.get(ev)?.forEach((f) => f(v));
export function useBus(ev: string, f: Listener) {
  useEffect(() => {
    if (!bus.has(ev)) bus.set(ev, new Set());
    bus.get(ev)!.add(f);
    return () => {
      bus.get(ev)!.delete(f);
    };
  }, [ev, f]);
}

export const toast = (msg: string) => emit("toast", msg);
export const celebrate = (sid?: string) => emit("celebrate", sid);
export const openCounter = (sid: string) => emit("counter", sid);

export const haptic = (ms: number | number[] = 12) => {
  try {
    if (getState().settings.motion) navigator.vibrate?.(ms);
  } catch {
    /* qo'llab-quvvatlanmaydi */
  }
};

/* ─────────── Progress halqa ─────────── */

export function Ring({ v, size = 64, w = 7, children, color }: { v: number; size?: number; w?: number; children?: ComponentChildren; color?: string }) {
  const r = (size - w) / 2;
  const C = 2 * Math.PI * r;
  const p = Math.max(0, Math.min(1, v || 0));
  return (
    <div class="ring" style={`width:${size}px;height:${size}px`}>
      <svg width={size} height={size}>
        <circle class="bg" cx={size / 2} cy={size / 2} r={r} stroke-width={w} />
        <circle
          class="fg"
          cx={size / 2}
          cy={size / 2}
          r={r}
          stroke-width={w}
          stroke-dasharray={C.toFixed(2)}
          stroke-dashoffset={(C * (1 - p)).toFixed(2)}
          style={color ? `stroke:${color}` : undefined}
        />
      </svg>
      <div class="lbl">{children}</div>
    </div>
  );
}

/* ─────────── Belgilash doirachasi ─────────── */

export function Check({ on, onClick, label }: { on: boolean; onClick: () => void; label: string }) {
  return (
    <button
      class={`check ${on ? "on" : ""}`}
      onClick={(e) => {
        e.stopPropagation();
        haptic(on ? 8 : [10, 40, 16]);
        onClick();
      }}
      aria-pressed={on}
      aria-label={label}
    >
      <Icon n="check" s={16} w={3} />
    </button>
  );
}

export function Toggle({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) {
  return <button class={`toggle ${on ? "on" : ""}`} role="switch" aria-checked={on} aria-label={label} onClick={() => onChange(!on)} />;
}

export function Seg<T extends string | number>({ value, options, onChange }: { value: T; options: [T, string][]; onChange: (v: T) => void }) {
  return (
    <div class="seg" role="radiogroup">
      {options.map(([v, l]) => (
        <button key={String(v)} role="radio" aria-checked={v === value} class={v === value ? "on" : ""} onClick={() => onChange(v)}>
          {l}
        </button>
      ))}
    </div>
  );
}

/** Gorizontal tanlov tugmalari (sahna vaqti kabi); tanlangani doim ko'rinib turadi */
export function ChipRow<T extends string | undefined>({ value, options, onChange, label }: { value: T; options: [T, string, string?][]; onChange: (v: T) => void; label: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const first = useRef(true);
  useEffect(() => {
    const box = ref.current;
    const on = box?.querySelector<HTMLElement>(".on");
    if (!box || !on) return;
    const left = Math.max(0, on.offsetLeft - box.offsetLeft - (box.clientWidth - on.offsetWidth) / 2);
    if (first.current) box.scrollLeft = left;
    else box.scrollTo({ left, behavior: "smooth" });
    first.current = false;
  }, [value]);
  return (
    <div class="tod-chips" role="group" aria-label={label} ref={ref}>
      {options.map(([v, l, ic]) => (
        <button key={String(v)} class={`tod-chip ${v === value ? "on" : ""}`} aria-pressed={v === value} onClick={() => onChange(v)}>
          {ic && <Icon n={ic} s={14} />} {l}
        </button>
      ))}
    </div>
  );
}

/* ─────────── Pastki varaq ─────────── */

export function Sheet({ title, onClose, children, icon }: { title: string; onClose: () => void; children: ComponentChildren; icon?: string }) {
  const [closing, setClosing] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const close = () => {
    setClosing(true);
    setTimeout(onClose, 220);
  };
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const k = (e: KeyboardEvent) => e.key === "Escape" && close();
    window.addEventListener("keydown", k);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", k);
      document.body.style.overflow = "";
      prev?.focus?.();
    };
  }, []);
  // Pastga surib yopish
  const y0 = useRef<number | null>(null);
  return (
    <div class={`sheet-wrap ${closing ? "closing" : ""}`}>
      <div class="sheet-bg" onClick={close} />
      <div
        class={`sheet ${closing ? "closing" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        tabIndex={-1}
        ref={ref}
      >
        <div
          onTouchStart={(e) => (y0.current = e.touches[0].clientY)}
          onTouchMove={(e) => {
            if (y0.current != null && e.touches[0].clientY - y0.current > 70) {
              y0.current = null;
              close();
            }
          }}
        >
          <div class="sheet-grip" />
          <div class="sheet-h">
            {icon && (
              <div class="li-ic" style="width:38px;height:38px;border-radius:12px">
                <Icon n={icon} s={20} />
              </div>
            )}
            <h3>{title}</h3>
            <button class="icon-btn" onClick={close} aria-label="Yopish">
              <Icon n="x" s={20} />
            </button>
          </div>
        </div>
        <div class="sheet-b">{children}</div>
      </div>
    </div>
  );
}

/* ─────────── Toast ─────────── */

export function Toasts() {
  const [m, setM] = useState<{ t: string; k: number } | null>(null);
  useBus("toast", (v) => {
    setM({ t: String(v), k: Date.now() });
  });
  useEffect(() => {
    if (!m) return;
    const t = setTimeout(() => setM(null), 2600);
    return () => clearTimeout(t);
  }, [m]);
  return m ? (
    <div class="toast" key={m.k} role="status">
      {m.t}
    </div>
  ) : null;
}

/* ─────────── Bayram: sunnat bajarilganda ─────────── */

const CHEERS = [
  ["Sunnat tirildi!", "«Kim sunnatimni sevsa, meni sevibdi»."],
  ["Barakalla!", "Kichik bo'lsa ham, doimiy amal Allohga eng sevimlisidir."],
  ["Nur ustiga nur", "Har bir sunnat — kuningizga qo'shilgan bir chiroq."],
  ["Mashaalloh!", "Rasululloh (s.a.v.) yo'llaridan yana bir qadam."],
  ["Ajoyib!", "Bugungi amalingiz — ertangi odatingiz."],
];

export function Celebration() {
  const [s, setS] = useState<{ sid?: string; k: number; out?: boolean } | null>(null);
  useBus("celebrate", (v) => {
    if (getState().settings.motion) haptic([12, 60, 24]);
    setS({ sid: v as string | undefined, k: Date.now() });
  });
  useEffect(() => {
    if (!s || s.out) return;
    const t = setTimeout(() => setS((x) => (x ? { ...x, out: true } : x)), 2300);
    return () => clearTimeout(t);
  }, [s]);
  useEffect(() => {
    if (!s?.out) return;
    const t = setTimeout(() => setS(null), 300);
    return () => clearTimeout(t);
  }, [s]);
  if (!s) return null;
  const [h, p] = CHEERS[s.k % CHEERS.length];
  const sn = s.sid ? byId[s.sid] : undefined;
  const parts = Array.from({ length: 18 }, (_, i) => {
    const a = (i / 18) * Math.PI * 2;
    const d = 120 + (i % 3) * 40;
    return <i key={i} style={`--x:${Math.cos(a) * d}px;--y:${Math.sin(a) * d}px;animation-delay:${(i % 4) * 0.04}s;${i % 2 ? "background:#fff" : ""}`} />;
  });
  return (
    <div class="celebrate" onClick={() => setS((x) => (x ? { ...x, out: true } : x))}>
      <div class={`celebrate-card ${s.out ? "out" : ""}`} key={s.k}>
        <div class="pattern" />
        <div class="burst">{parts}</div>
        <div style="position:relative">
          <div style="width:64px;height:64px;margin:0 auto 14px;border-radius:22px;display:grid;place-items:center;background:rgba(255,255,255,.12)">
            <Icon n="check" s={34} w={2.6} />
          </div>
          <h3 class="display" style="font-size:26px">{h}</h3>
          {sn && <p style="margin-top:6px;font-weight:700;opacity:.92">{sn.title}</p>}
          <p class="small" style="margin-top:10px;opacity:.78">{p}</p>
        </div>
      </div>
    </div>
  );
}

/* ─────────── Zikr hisoblagichi ─────────── */

export function Counter() {
  const [sid, setSid] = useState<string | null>(null);
  useBus("counter", (v) => setSid(v as string));
  if (!sid || !byId[sid]) return null;
  return <CounterView s={byId[sid]} onClose={() => setSid(null)} />;
}

function CounterView({ s, onClose }: { s: Sunnah; onClose: () => void }) {
  const stages = s.count?.length ? s.count : [s.dua?.n || 33];
  const [stage, setStage] = useState(0);
  const [n, setN] = useState(0);
  const [bump, setBump] = useState(0);
  const target = stages[stage];
  const total = stages.reduce((a, b) => a + b, 0);
  const doneBefore = stages.slice(0, stage).reduce((a, b) => a + b, 0);
  const finished = stage >= stages.length;
  const translit = getState().settings.translit;

  useEffect(() => {
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        tap();
      }
    };
    window.addEventListener("keydown", k);
    document.body.style.overflow = "hidden";
    return () => {
      window.removeEventListener("keydown", k);
      document.body.style.overflow = "";
    };
  });

  const tap = () => {
    if (finished) return;
    const nn = n + 1;
    addTasbih(s.id);
    setBump((b) => b + 1);
    if (nn >= target) {
      haptic([20, 60, 30]);
      if (stage + 1 >= stages.length) {
        setStage(stage + 1);
        setN(nn);
      } else {
        setStage(stage + 1);
        setN(0);
      }
    } else {
      haptic(10);
      setN(nn);
    }
  };

  const r = 140;
  const C = 2 * Math.PI * r;
  const p = finished ? 1 : n / target;
  const STAGE_TEXT: Record<string, string[]> = {
    "namozdan-keyingi-zikr": ["Subhanalloh", "Alhamdulillah", "Allohu akbar", "La ilaha illalloh..."],
    "fotima-tasbehi": ["Subhanalloh", "Alhamdulillah", "Allohu akbar"],
  };
  const label = STAGE_TEXT[s.id]?.[Math.min(stage, stages.length - 1)];

  return (
    <div class="counter" role="dialog" aria-modal="true" aria-label={`${s.title} — hisoblagich`}>
      <div class="pattern" />
      <div class="row" style="position:relative">
        <button class="icon-btn" style="background:rgba(255,255,255,.1);color:#fff" onClick={onClose} aria-label="Yopish">
          <Icon n="x" s={20} />
        </button>
        <div class="grow center">
          <div class="caps" style="opacity:.7">Hisoblagich</div>
          <div style="font-weight:700;font-size:15px">{s.title}</div>
        </div>
        <button
          class="icon-btn"
          style="background:rgba(255,255,255,.1);color:#fff"
          onClick={() => {
            setStage(0);
            setN(0);
          }}
          aria-label="Qaytadan"
        >
          <Icon n="refresh" s={20} />
        </button>
      </div>
      {s.dua && (
        <div style="position:relative;margin-top:16px;max-width:560px;align-self:center;text-align:center">
          <p class="ar">{s.dua.ar.length > 160 ? s.dua.ar.slice(0, 160) + "…" : s.dua.ar}</p>
          {translit && <p class="small" style="opacity:.75;font-style:italic;margin-top:4px">{s.dua.tr.length > 140 ? s.dua.tr.slice(0, 140) + "…" : s.dua.tr}</p>}
        </div>
      )}
      <div class="counter-pad" onClick={tap}>
        <button class="counter-btn" aria-label={`Sanash: ${n} / ${target}`}>
          <svg class="r" viewBox="0 0 300 300">
            <circle cx="150" cy="150" r={r} fill="none" stroke="rgba(255,255,255,.1)" stroke-width="5" />
            <circle
              cx="150"
              cy="150"
              r={r}
              fill="none"
              stroke="#e0bd6a"
              stroke-width="5"
              stroke-linecap="round"
              stroke-dasharray={C.toFixed(1)}
              stroke-dashoffset={(C * (1 - p)).toFixed(1)}
              style="transition:stroke-dashoffset .3s var(--ease)"
            />
          </svg>
          <div class="center">
            {finished ? (
              <>
                <Icon n="check" s={64} w={2.4} />
                <div style="margin-top:8px;font-weight:700">Tamom! Barakalla</div>
              </>
            ) : (
              <>
                <b key={bump} class="bump">
                  {n}
                </b>
                <div style="opacity:.65;font-weight:700;margin-top:6px">/ {target}</div>
                {label && <div style="margin-top:6px;font-weight:700;color:#f0d58e">{label}</div>}
              </>
            )}
          </div>
        </button>
      </div>
      <div style="position:relative;text-align:center">
        {stages.length > 1 && (
          <div class="row" style="justify-content:center;gap:6px;margin-bottom:10px">
            {stages.map((_, i) => (
              <i key={i} style={`width:${i === stage ? 22 : 8}px;height:8px;border-radius:8px;background:${i < stage ? "#e0bd6a" : i === stage ? "#fff" : "rgba(255,255,255,.25)"};transition:all .3s`} />
            ))}
          </div>
        )}
        <p class="small" style="opacity:.7">
          {finished ? `${total} marta aytildi` : `Ekranga yoki «probel» tugmasiga bosing · jami ${doneBefore + n}/${total}`}
        </p>
        <p class="tiny" style="opacity:.5;margin-top:6px">Rasululloh (s.a.v.) tasbehni o'ng qo'l barmoqlarida sanaganlar (Abu Dovud, 1502)</p>
      </div>
    </div>
  );
}

/* ─────────── Kichik yordamchilar ─────────── */

export function Empty({ icon, title, text, children }: { icon: string; title: string; text?: string; children?: ComponentChildren }) {
  return (
    <div class="empty">
      <div class="li-ic" style="width:64px;height:64px;border-radius:22px;margin:0 auto">
        <Icon n={icon} s={30} />
      </div>
      <h3>{title}</h3>
      {text && <p class="muted small">{text}</p>}
      {children && <div style="margin-top:16px">{children}</div>}
    </div>
  );
}

export async function copyText(t: string) {
  try {
    await navigator.clipboard.writeText(t);
    toast("Nusxa olindi");
  } catch {
    // Eski WebView / brauzerlar uchun
    try {
      const a = document.createElement("textarea");
      a.value = t;
      a.setAttribute("readonly", "");
      a.style.cssText = "position:fixed;opacity:0;top:0;left:0";
      document.body.appendChild(a);
      a.select();
      const ok = document.execCommand("copy");
      a.remove();
      toast(ok ? "Nusxa olindi" : "Nusxa olib bo'lmadi");
    } catch {
      toast("Nusxa olib bo'lmadi");
    }
  }
}

export async function shareText(title: string, text: string) {
  try {
    if (isNative) {
      await nativeShare(title, text);
      return;
    }
    if (navigator.share) {
      await navigator.share({ title, text });
      return;
    }
  } catch {
    return;
  }
  copyText(text);
}

export const plural = (n: number, w: string) => `${n} ${w}`;
