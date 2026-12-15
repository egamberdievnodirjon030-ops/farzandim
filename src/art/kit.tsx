/**
 * Hadis lavhalari uchun chizma bo'laklari. Koordinatalar: 400×150, yer chizig'i ≈ y 124.
 * Odam tasviri yo'q — faqat buyumlar, tabiat, nur, yozuv va hayvonlar.
 * Bo'laklar odatda (x, y) — pastki o'rta nuqta bo'yicha joylashadi.
 *
 * Diqqat: CSS animatsiyasi `transform`ni o'zgartiradigan elementga `transform` atributi berilmaydi —
 * u tashqi <g transform> ichiga o'raladi.
 */
import type { ComponentChildren, JSX } from "preact";

export type El = JSX.Element;
export type Kids = ComponentChildren;

/** CSS o'zgaruvchilar va xossalar: sv({"--mx": "-40px"}) */
export const sv = (o: Record<string, string | number>) =>
  Object.entries(o)
    .map(([k, v]) => `${k}:${v}`)
    .join(";");

export const G = ({ x = 0, y = 0, s = 1, r = 0, children, class: c, style, o }: { x?: number; y?: number; s?: number; r?: number; children?: Kids; class?: string; style?: string; o?: number }) => (
  <g transform={`translate(${x} ${y})${r ? ` rotate(${r})` : ""}${s !== 1 ? ` scale(${s})` : ""}`} class={c} style={style} opacity={o}>
    {children}
  </g>
);
/** Animatsiya qatlami (transform atributisiz) */
export const A = ({ c, st, children, o }: { c: string; st?: string; children?: Kids; o?: number }) => (
  <g class={c} style={st} opacity={o}>
    {children}
  </g>
);

/* ─────────────── Fon va yer ─────────────── */

export const BG = {
  dawn: "linear-gradient(180deg,#f0c9a2 0%,#f7e2c4 55%,#fcf3e4 100%)",
  day: "linear-gradient(180deg,#d4ebe6 0%,#ecf5ee 60%,#f8f5ea 100%)",
  noon: "linear-gradient(180deg,#c4e3ee 0%,#e6f3f1 60%,#f7f2e4 100%)",
  asr: "linear-gradient(180deg,#efd9ad 0%,#f7eacf 60%,#fbf4e4 100%)",
  dusk: "linear-gradient(180deg,#d08066 0%,#eab08a 45%,#f6d9b2 100%)",
  night: "linear-gradient(180deg,#031812 0%,#09332a 65%,#0e4434 100%)",
  predawn: "linear-gradient(180deg,#09232b 0%,#284650 55%,#b98c74 100%)",
  room: "linear-gradient(180deg,#eedcbd 0%,#f6ead4 100%)",
  roomN: "linear-gradient(180deg,#10221c 0%,#1a3128 100%)",
  masjid: "linear-gradient(180deg,#e6eee3 0%,#f6f2e5 100%)",
  green: "linear-gradient(180deg,#d8eddf 0%,#f2f8ee 100%)",
  gold: "linear-gradient(180deg,#f6e4b8 0%,#fcf4e0 100%)",
  rain: "linear-gradient(180deg,#b4c7c0 0%,#dbe5df 100%)",
  sea: "linear-gradient(180deg,#02141a 0%,#052a30 50%,#08393c 100%)",
} as const;
export type Bg = keyof typeof BG;
export const DARK_BG = new Set<Bg>(["night", "predawn", "roomN", "sea"]);

type LandK = "sand" | "green" | "night" | "dusk" | "dawn" | "rain";
const LAND: Record<LandK, [string, string, string, string]> = {
  sand: ["#e9d6b2", "#dfc59b", "#f1e4c8", "#e6d3ac"],
  green: ["#cfe1d1", "#bed5c1", "#ede5cc", "#e1d5b3"],
  night: ["#0f3d30", "#0b3226", "#082a20", "#06231b"],
  dusk: ["#c98d70", "#b57a5c", "#e6c09a", "#d6a97f"],
  dawn: ["#e6c6a6", "#dab38f", "#f3e2c7", "#e8d0ad"],
  rain: ["#a9bcb4", "#9bb0a7", "#d9e1cf", "#cad6bd"],
};
/** Uzoq tepaliklar (Uhud) va yer */
export function Land({ k = "sand", y = 124, hills = true }: { k?: LandK; y?: number; hills?: boolean }) {
  const [h1, h2, g1, g2] = LAND[k];
  return (
    <g>
      {hills && (
        <>
          <path d={`M-10 ${y - 10}Q30 ${y - 30} 70 ${y - 24}Q110 ${y - 44} 150 ${y - 32}Q185 ${y - 42} 220 ${y - 28}Q270 ${y - 40} 310 ${y - 26}Q350 ${y - 36} 410 ${y - 20}V${y + 30}H-10Z`} fill={h1} />
          <path d={`M-10 ${y - 4}Q60 ${y - 20} 120 ${y - 12}Q190 ${y - 26} 260 ${y - 12}Q330 ${y - 22} 410 ${y - 8}V${y + 30}H-10Z`} fill={h2} />
        </>
      )}
      <path d={`M-10 ${y}Q100 ${y - 7} 200 ${y - 2}T410 ${y - 3}V160H-10Z`} fill={g1} />
      <path d={`M-10 ${y + 13}Q120 ${y + 6} 240 ${y + 12}T410 ${y + 9}V160H-10Z`} fill={g2} />
    </g>
  );
}

/** Xona ichi: devor tagidagi pol, gilam yo'li */
export function Floor({ y = 118, dark, rug = true }: { y?: number; dark?: boolean; rug?: boolean }) {
  return (
    <g>
      <rect x="-10" y={y} width="420" height="40" fill={dark ? "#0c1c16" : "#dcc39c"} />
      <rect x="-10" y={y} width="420" height="3" fill={dark ? "#08130f" : "#c9ab80"} />
      {rug && <path d={`M40 ${y + 32}L70 ${y + 8}H330L360 ${y + 32}Z`} fill={dark ? "#123a2e" : "#b8553f"} opacity={dark ? 0.9 : 0.85} />}
      {rug && <path d={`M58 ${y + 28}L80 ${y + 11}H320L342 ${y + 28}Z`} fill="none" stroke={dark ? "#c9a24d" : "#f0d59a"} stroke-width="1.2" opacity=".6" />}
    </g>
  );
}

/** Ravoqli deraza (ichida osmon) */
export function Win({ x, y, w = 40, h = 52, sky = "#f7e2c4", frame = "#c9a77a", children }: { x: number; y: number; w?: number; h?: number; sky?: string; frame?: string; children?: Kids }) {
  const r = w / 2;
  const d = `M${x - r} ${y}V${y - h + r}A${r} ${r} 0 0 1 ${x + r} ${y - h + r}V${y}Z`;
  return (
    <g>
      <path d={d} fill={sky} />
      {children}
      <path d={d} fill="none" stroke={frame} stroke-width="4" />
      <path d={`M${x - r - 4} ${y + 2}h${w + 8}`} stroke={frame} stroke-width="4" stroke-linecap="round" />
    </g>
  );
}

/** Yulduzlar (tun) */
export function Dots({ n = 26, seed = 3, y0 = 4, y1 = 80, c = "#fff4d0" }: { n?: number; seed?: number; y0?: number; y1?: number; c?: string }) {
  let s = seed;
  const r = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  const out: El[] = [];
  for (let i = 0; i < n; i++)
    out.push(<circle key={i} cx={(r() * 400).toFixed(1)} cy={(y0 + r() * (y1 - y0)).toFixed(1)} r={(0.5 + r() * 1).toFixed(2)} fill={c} class="a-twinkle" style={`animation-delay:${(-r() * 3).toFixed(2)}s`} />);
  return <g>{out}</g>;
}

/* ─────────────── Yozuv ─────────────── */

export const T = ({ x, y, t, s = 13, c = "#135e48", a = "middle", cls = "", w }: { x: number; y: number; t: string; s?: number; c?: string; a?: "start" | "middle" | "end"; cls?: string; w?: number }) => (
  <text x={x} y={y} font-size={s} fill={c} text-anchor={a} class={`v-t ${cls}`} font-weight={w}>
    {t}
  </text>
);
export const Ar = ({ x, y, t, s = 20, c = "#135e48", cls = "" }: { x: number; y: number; t: string; s?: number; c?: string; cls?: string }) => (
  <text x={x} y={y} font-size={s} fill={c} text-anchor="middle" class={`v-ar ${cls}`} direction="rtl">
    {t}
  </text>
);

/* ─────────────── Nur va ramzlar ─────────────── */

export const Glow = ({ x, y, r = 20, c = "#ffd98c", o = 0.35, cls = "a-glow" }: { x: number; y: number; r?: number; c?: string; o?: number; cls?: string }) => (
  <circle cx={x} cy={y} r={r} fill={c} opacity={o} class={cls} />
);
export const Spark = ({ x, y, s = 1, c = "#f3c76a", cls = "a-twinkle", d = 0 }: { x: number; y: number; s?: number; c?: string; cls?: string; d?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 -7l1.6 5.4L7 0l-5.4 1.6L0 7l-1.6-5.4L-7 0l5.4-1.6z" fill={c} class={cls} style={d ? `animation-delay:${d}s` : undefined} />
  </g>
);
export const Heart = ({ x, y, s = 1, c = "#d0645a" }: { x: number; y: number; s?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M0 6C-9 -1 -11 -6 -8 -9.5C-5.5 -12 -2 -11 0 -8C2 -11 5.5 -12 8 -9.5C11 -6 9 -1 0 6Z" fill={c} />
);
export const Coin = ({ x, y, r = 5.5 }: { x: number; y: number; r?: number }) => (
  <g>
    <circle cx={x} cy={y} r={r} fill="#d9a93e" />
    <circle cx={x} cy={y} r={r * 0.68} fill="none" stroke="#f3d27e" stroke-width="1.1" />
  </g>
);
/** Qorong'i tutun — shayton vasvasasi, zarar ramzi */
export const Wisp = ({ x, y, s = 1, c = "#2b2a33" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 0C-8 -2 -10 -10 -5 -14C-7 -20 0 -24 4 -20C9 -24 15 -18 12 -13C17 -9 13 -1 6 -1C4 2 1 2 0 0Z" fill={c} opacity=".82" />
    <circle cx="1" cy="-12" r="1.1" fill="#e9c46a" />
    <circle cx="6" cy="-12.5" r="1.1" fill="#e9c46a" />
  </g>
);
/** Himoya gumbazi (yarim doira nur) */
export const Dome = ({ x, y, r = 50, c = "#f3d27e", o = 0.5 }: { x: number; y: number; r?: number; c?: string; o?: number }) => (
  <g>
    <path d={`M${x - r} ${y}A${r} ${r} 0 0 1 ${x + r} ${y}Z`} fill={c} opacity={o * 0.25} />
    <path d={`M${x - r} ${y}A${r} ${r} 0 0 1 ${x + r} ${y}`} fill="none" stroke={c} stroke-width="2" opacity={o} />
  </g>
);
export const Shield = ({ x, y, s = 1, c = "#135e48", c2 = "#f3d27e" }: { x: number; y: number; s?: number; c?: string; c2?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 -30L18 -24V-10C18 2 8 10 0 14C-8 10 -18 2 -18 -10V-24Z" fill={c} />
    <path d="M0 -25L13 -20.5V-10C13 -1 6 5 0 8.5C-6 5 -13 -1 -13 -10V-20.5Z" fill="none" stroke={c2} stroke-width="1.6" />
  </g>
);
/** Ovoz to'lqinlari (kengayib so'nadigan yoylar) */
export function Waves({ x, y, n = 3, c = "#135e48", dir = 1, r = 10 }: { x: number; y: number; n?: number; c?: string; dir?: 1 | -1; r?: number }) {
  const out: El[] = [];
  for (let i = 0; i < n; i++)
    out.push(
      <g key={i} transform={`translate(${x} ${y})`}>
        <path class="v-ring" style={sv({ "animation-delay": `${(-i * 2.6) / n}s`, "--rs": 2.4 })} d={dir > 0 ? `M0 ${-r}A${r} ${r} 0 0 1 0 ${r}` : `M0 ${-r}A${r} ${r} 0 0 0 0 ${r}`} fill="none" stroke={c} stroke-width="2" stroke-linecap="round" />
      </g>,
    );
  return <g>{out}</g>;
}

/* ─────────────── Uy-ro'zg'or buyumlari ─────────────── */

/** Joynamoz (perspektivada) */
export const Mat = ({ x, y, w = 70, c = "#135e48", c2 = "#e3c37a" }: { x: number; y: number; w?: number; c?: string; c2?: string }) => {
  const h = w * 0.24;
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d={`M${-w / 2} 0L${-w / 2 + h * 0.6} ${-h}H${w / 2 - h * 0.6}L${w / 2} 0Z`} fill={c} />
      <path d={`M${-w / 2 + 5} -2.5L${-w / 2 + h * 0.6 + 3} ${-h + 2.5}H${w / 2 - h * 0.6 - 3}L${w / 2 - 5} -2.5Z`} fill="none" stroke={c2} stroke-width="1.1" />
      <path d={`M${w / 2 - h * 0.6 - 16} ${-h + 2.5}q8 -0 9 ${h * 0.55}q1 -${h * 0.55} 9 -${h * 0.55}`} fill="none" stroke={c2} stroke-width="1.1" />
      <path d={`M${-w / 2 + 2} 1.5H${w / 2 - 2}`} stroke={c2} stroke-width="1.4" stroke-dasharray="1.5 2" />
    </g>
  );
};
/** Ko'rpacha (o'tirish joyi) — majlisdagi kishi o'rni */
export const Cushion = ({ x, y, c = "#1d7a57", w = 30 }: { x: number; y: number; c?: string; w?: number }) => (
  <g transform={`translate(${x} ${y})`}>
    <ellipse cx="0" cy="0" rx={w / 2} ry={w * 0.16} fill="#000" opacity=".08" />
    <path d={`M${-w / 2} -2Q${-w / 2} ${-w * 0.3} 0 ${-w * 0.32}Q${w / 2} ${-w * 0.3} ${w / 2} -2Q0 3 ${-w / 2} -2Z`} fill={c} />
    <path d={`M${-w / 2 + 4} ${-w * 0.2}Q0 ${-w * 0.27} ${w / 2 - 4} ${-w * 0.2}`} stroke="#fff" stroke-width="1" opacity=".35" fill="none" />
  </g>
);
/** Dasturxon (yerga yoyilgan) */
export const Cloth = ({ x, y, w = 150, c = "#f4ead6", b = "#c9a24d" }: { x: number; y: number; w?: number; c?: string; b?: string }) => (
  <g transform={`translate(${x} ${y})`}>
    <ellipse cx="0" cy="0" rx={w / 2} ry={w * 0.12} fill={c} />
    <ellipse cx="0" cy="0" rx={w / 2 - 5} ry={w * 0.12 - 3} fill="none" stroke={b} stroke-width="1.2" stroke-dasharray="3 3" />
  </g>
);
export const Basin = ({ x, y, s = 1, c = "#b98a5a" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-24 -12h48l-6 12h-36z" fill={c} />
    <ellipse cx="0" cy="-12" rx="24" ry="4.5" fill="#8a603a" />
    <ellipse cx="0" cy="-12" rx="20" ry="3.2" fill="#8fc4bd" />
  </g>
);
export const Drop = ({ x, y, s = 1, c = "#6fb4c8" }: { x: number; y: number; s?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M0 -9C3 -4 5 -1 5 2A5 5 0 0 1 -5 2C-5 -1 -3 -4 0 -9Z" fill={c} />
);
/** Oqib tushayotgan suv */
export const Pour = ({ d, c = "#7fc0cf", w = 2.6 }: { d: string; c?: string; w?: number }) => <path d={d} stroke={c} stroke-width={w} fill="none" stroke-linecap="round" class="v-pour" />;
export const Miswak = ({ x, y, len = 46, r = 0, s = 1 }: { x: number; y: number; len?: number; r?: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`}>
    <rect x={-len / 2} y="-2.6" width={len} height="5.2" rx="2.4" fill="#a87b4f" />
    <path d={`M${-len / 2 + 4} -1h${len - 14}`} stroke="#c79c6c" stroke-width="1" />
    <path d={`M${len / 2 - 1} -2.6l7 -1.2M${len / 2 - 1} -1l8 0M${len / 2 - 1} .8l8 1M${len / 2 - 1} 2.4l6 2`} stroke="#e6cfa3" stroke-width="1.1" stroke-linecap="round" />
  </g>
);
/** Past to'shak, yostiq va ko'rpa */
export const Bed = ({ x, y, w = 120, dark }: { x: number; y: number; w?: number; dark?: boolean }) => (
  <g transform={`translate(${x} ${y})`}>
    <rect x={-w / 2} y="-12" width={w} height="12" rx="4" fill={dark ? "#3a5a4c" : "#e6d6b6"} />
    <rect x={-w / 2} y="-4" width={w} height="4" rx="2" fill={dark ? "#2c4a3e" : "#d3bf98"} />
    <path d={`M${-w / 2 + 6} -12Q${-w / 2 + 2} -22 ${-w / 2 + 10} -24H${w / 2 - 34}Q${w / 2 - 28} -18 ${w / 2 - 32} -12Z`} fill={dark ? "#1d6b52" : "#1d7a57"} opacity=".92" />
    <path d={`M${-w / 2 + 12} -19H${w / 2 - 40}`} stroke="#e3c37a" stroke-width="1" stroke-dasharray="3 3" opacity=".7" />
    <rect x={w / 2 - 30} y="-22" width="26" height="11" rx="5" fill={dark ? "#d8d0bf" : "#fbf7ee"} />
  </g>
);
/** Ochiq kitob (mushaf) */
export const Book = ({ x, y, s = 1, c = "#135e48", glow }: { x: number; y: number; s?: number; c?: string; glow?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    {glow && <ellipse cx="0" cy="-12" rx="40" ry="22" fill="#ffe3a0" opacity=".35" class="a-glow" />}
    <path d="M-30 0L-27 -20Q-14 -24 0 -18Q14 -24 27 -20L30 0Q14 -5 0 1Q-14 -5 -30 0Z" fill={c} />
    <path d="M-26 -3L-24 -19Q-12 -22 0 -16Q12 -22 24 -19L26 -3Q12 -7 0 -1Q-12 -7 -26 -3Z" fill="#f6ecd2" />
    <path d="M-21 -15q9-2 17 1M-21 -11q9-2 17 1M-20 -7q8-2 16 1M4 -14q9-3 17-1M4 -10q9-3 17-1M4 -6q8-3 16-1" stroke="#8a6a3e" stroke-width=".9" fill="none" opacity=".6" />
    <path d="M0 -17V0" stroke="#c9a77a" stroke-width="1" />
  </g>
);
export const Gift = ({ x, y, s = 1, c = "#1d7a57", r = "#e3c37a" }: { x: number; y: number; s?: number; c?: string; r?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <rect x="-11" y="-18" width="22" height="18" rx="2" fill={c} />
    <rect x="-13" y="-22" width="26" height="6" rx="1.5" fill={c} />
    <path d="M0 -22V0M-13 -19H13" stroke={r} stroke-width="3" />
    <path d="M0 -22Q-9 -31 -10 -24Q-8 -21 0 -22Q9 -31 10 -24Q8 -21 0 -22Z" fill={r} />
  </g>
);
export const Bottle = ({ x, y, s = 1, c = "#7fb7b0" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-8 0Q-12 -8 -6 -14V-20H6V-14Q12 -8 8 0Z" fill={c} opacity=".9" />
    <path d="M-5 -6Q0 -3 5 -6" stroke="#fff" stroke-width="1" opacity=".6" fill="none" />
    <rect x="-3.5" y="-26" width="7" height="6" rx="1" fill="#c9a24d" />
    <circle cx="0" cy="-29" r="3" fill="#c9a24d" />
  </g>
);
/** Xushbo'y hid burmalari */
export function Scent({ x, y, n = 3, c = "#c9a24d" }: { x: number; y: number; n?: number; c?: string }) {
  const out: El[] = [];
  for (let i = 0; i < n; i++)
    out.push(
      <path
        key={i}
        d={`M${x + (i - (n - 1) / 2) * 7} ${y}q-5 -6 0 -12t0 -12`}
        stroke={c}
        stroke-width="1.6"
        fill="none"
        stroke-linecap="round"
        class="v-float"
        style={sv({ "animation-delay": `${-i * 1.3}s`, "--f": "3.8s", "--rise": "-22px", "--fx": `${(i - 1) * 5}px` })}
      />,
    );
  return <g>{out}</g>;
}
export const Sandals = ({ x, y, s = 1, c = "#8a6440" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-12 0q-4 -12 0 -18q4 -3 6 0q3 9 0 18z" fill={c} />
    <path d="M4 0q-3 -9 0 -18q2 -3 6 0q4 6 0 18z" fill={c} />
    <path d="M-12 -12q3 -2 6 0M4 -12q3 -2 6 0" stroke="#e3c37a" stroke-width="1.6" fill="none" />
  </g>
);
/** Bitta kovush (o'ng/chap) */
export const Sandal = ({ x, y, s = 1, c = "#8a6440", flip }: { x: number; y: number; s?: number; c?: string; flip?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`}>
    <path d="M-4 0q-4 -12 0 -18q4 -3 6 0q3 9 0 18z" fill={c} />
    <path d="M-4 -12q3 -2 6 0" stroke="#e3c37a" stroke-width="1.6" fill="none" />
  </g>
);
export const Footprint = ({ x, y, s = 1, c = "#b79a72", flip }: { x: number; y: number; s?: number; c?: string; flip?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`} fill={c}>
    <ellipse cx="0" cy="0" rx="2.6" ry="4.6" />
    <ellipse cx="0.6" cy="-6.4" rx="2" ry="1.4" />
  </g>
);
export const Pot = ({ x, y, s = 1, steam }: { x: number; y: number; s?: number; steam?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    {steam && (
      <g stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round" opacity=".85">
        <path class="a-steam" d="M-7 -26q-3-5 0-9t0-9" />
        <path class="a-steam" style="animation-delay:-1.1s" d="M1 -26q-3-5 0-9t0-9" />
        <path class="a-steam" style="animation-delay:-2.2s" d="M9 -26q-3-5 0-9t0-9" />
      </g>
    )}
    <path d="M-22 -22h44q2 20 -10 22h-24q-12 -2 -10 -22z" fill="#6b5a4a" />
    <rect x="-25" y="-25" width="50" height="5" rx="2" fill="#4f4134" />
    <path d="M-25 -17h-5M25 -17h5" stroke="#4f4134" stroke-width="3" stroke-linecap="round" />
  </g>
);
export const Bread = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx="0" cy="-3" rx="13" ry="5" fill="#d79a52" />
    <ellipse cx="0" cy="-4" rx="7" ry="2.6" fill="#e8b874" />
    <path d="M-4 -4h1M0 -5h1M3 -3.6h1M-1 -3h1" stroke="#a96a2c" stroke-width="1" />
  </g>
);
/** Xurmo (bitta) */
export const Date1 = ({ x, y, s = 1, c = "#7b3f1d" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx="0" cy="0" rx="4.4" ry="2.8" fill={c} />
    <path d="M-2 -1q2 -1 4 0" stroke="#a8613a" stroke-width=".8" fill="none" />
  </g>
);
/** Suv meshi (charm idish) */
export const Skin = ({ x, y, s = 1, tied }: { x: number; y: number; s?: number; tied?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-16 0Q-22 -14 -10 -22Q-4 -26 4 -24Q18 -22 18 -8Q16 0 4 0Z" fill="#9a6b42" />
    <path d="M4 -24Q8 -30 12 -32" stroke="#9a6b42" stroke-width="5" stroke-linecap="round" />
    {tied && <path d="M8 -27l6 3M9 -31l6 1" stroke="#e3c37a" stroke-width="2" stroke-linecap="round" />}
  </g>
);
/** Eshik (ochilishi `cls="v-door"` bilan) */
export const Door = ({ x, y, w = 30, h = 52, c = "#7a5434", frame = "#c9ab80", light = "#ffe3a0", cls, st }: { x: number; y: number; w?: number; h?: number; c?: string; frame?: string; light?: string; cls?: string; st?: string }) => {
  const r = w / 2;
  const d = `M${-r} 0V${-h + r}A${r} ${r} 0 0 1 ${r} ${-h + r}V0Z`;
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d={d} fill={light} />
      <g class={cls} style={st}>
        <path d={d} fill={c} />
        <path d={`M${-r + 4} -6V${-h + r + 2}M${r - 4} -6V${-h + r + 2}M0 -4V${-h + 6}`} stroke="#000" stroke-width="1" opacity=".18" />
        <circle cx={r - 6} cy={-h * 0.45} r="1.6" fill="#e3c37a" />
      </g>
      <path d={d} fill="none" stroke={frame} stroke-width="3.4" />
    </g>
  );
};
/** Jannat darvozasi (ichida bog' nuri) */
export const Gate = ({ x, y, w = 40, h = 62, c = "#c9a24d" }: { x: number; y: number; w?: number; h?: number; c?: string }) => {
  const r = w / 2;
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d={`M${-r} 0V${-h + r}A${r} ${r} 0 0 1 ${r} ${-h + r}V0Z`} fill="#fff6d6" />
      <circle cx="0" cy={-h * 0.4} r={r * 1.2} fill="#ffe8a8" opacity=".5" class="a-glow" />
      <path d={`M${-r * 0.7} 0Q${-r * 0.5} -10 ${-r * 0.2} -14M${r * 0.7} 0Q${r * 0.5} -12 ${r * 0.1} -16`} stroke="#5f9a6a" stroke-width="3" fill="none" stroke-linecap="round" />
      <path d={`M${-r - 4} 2V${-h + r}A${r + 4} ${r + 4} 0 0 1 ${r + 4} ${-h + r}V2`} fill="none" stroke={c} stroke-width="5" />
      <circle cx="0" cy={-h - 6} r="3" fill={c} />
    </g>
  );
};
/** Gumbazli saroy (jannatdagi uy) */
export const Palace = ({ x, y, s = 1, c = "#f7ecd2", c2 = "#c9a24d" }: { x: number; y: number; s?: number; c?: string; c2?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <circle cx="0" cy="-30" r="44" fill="#ffe8a8" opacity=".35" class="a-glow" />
    <rect x="-28" y="-30" width="56" height="30" fill={c} />
    <path d="M-20 -30A20 20 0 0 1 20 -30Z" fill={c2} />
    <path d="M0 -50v-7" stroke={c2} stroke-width="2" />
    <circle cx="0" cy="-59" r="2" fill={c2} />
    <path d="M-7 0V-12A7 7 0 0 1 7 -12V0Z" fill={c2} opacity=".85" />
    <path d="M-22 -10V-18A4 4 0 0 1 -14 -18V-10ZM14 -10V-18A4 4 0 0 1 22 -18V-10Z" fill="#e3c37a" />
  </g>
);
export const Hourglass = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <rect x="-13" y="-3" width="26" height="3" rx="1" fill="#8a6440" />
    <rect x="-13" y="-44" width="26" height="3" rx="1" fill="#8a6440" />
    <path d="M-10 -41Q-10 -26 0 -22Q10 -26 10 -41ZM-10 -3Q-10 -18 0 -22Q10 -18 10 -3Z" fill="#fff" opacity=".55" stroke="#c9ab80" stroke-width="1" />
    <g class="v-shrink" style={sv({ "--o2": "50% 100%", "--k": 0.2 })}>
      <path d="M-8 -36Q-6 -27 0 -24Q6 -27 8 -36Z" fill="#d9a93e" />
    </g>
    <path d="M0 -24V-6" stroke="#d9a93e" stroke-width="1" class="v-pour" />
    <g class="v-fill">
      <path d="M-9 -3Q-6 -11 0 -12Q6 -11 9 -3Z" fill="#d9a93e" />
    </g>
  </g>
);
/** Tarozi: shayin yelkasi `v-tip`, pallalar `v-pan` */
export function Scales({ x, y, s = 1, tilt = 12, left, right, c = "#8a6440" }: { x: number; y: number; s?: number; tilt?: number; left?: Kids; right?: Kids; c?: string }) {
  const py = Math.sin((tilt * Math.PI) / 180) * 34;
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M0 0V-58M-12 0h24" stroke={c} stroke-width="3" stroke-linecap="round" />
      <circle cx="0" cy="-60" r="3" fill={c} />
      <g class="v-tip" style={sv({ "--tilt": `${-tilt}deg` })}>
        <path d="M-36 -58H36" stroke={c} stroke-width="2.6" stroke-linecap="round" />
      </g>
      <g class="v-pan" style={sv({ "--py": `${-py}px` })}>
        <path d="M-36 -58l-12 26M-36 -58l12 26" stroke={c} stroke-width="1" />
        <path d="M-50 -32q14 8 28 0z" fill="#c9a24d" />
        <g transform="translate(-36 -33)">{left}</g>
      </g>
      <g class="v-pan" style={sv({ "--py": `${py}px` })}>
        <path d="M36 -58l-12 26M36 -58l12 26" stroke={c} stroke-width="1" />
        <path d="M22 -32q14 8 28 0z" fill="#c9a24d" />
        <g transform="translate(36 -33)">{right}</g>
      </g>
    </g>
  );
}
/** Tasbeh: n ta munchoq halqasi; `lit` — yorug'lari soni */
export function Beads({ x, y, r = 26, n = 33, c = "#8a6440", lit = 0, lc = "#e3b24d", spin = true }: { x: number; y: number; r?: number; n?: number; c?: string; lit?: number; lc?: string; spin?: boolean }) {
  const out: El[] = [];
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 - Math.PI / 2;
    out.push(<circle key={i} cx={(x + Math.cos(a) * r).toFixed(1)} cy={(y + Math.sin(a) * r).toFixed(1)} r={Math.max(1.6, (r * 2.4) / n)} fill={i < lit ? lc : c} />);
  }
  return (
    <g>
      <circle cx={x} cy={y} r={r} fill="none" stroke={c} stroke-width=".8" opacity=".5" />
      {out}
      {spin && (
        <g class="v-orb" style={sv({ "transform-origin": `${x}px ${y}px`, "--s": "6s" })}>
          <circle cx={x} cy={y - r} r={Math.max(2.6, (r * 3.4) / n)} fill="#fff3c4" stroke={lc} stroke-width="1.4" />
        </g>
      )}
      <path d={`M${x} ${y + r}v8M${x - 3} ${y + r + 12}l3 -4 3 4`} stroke={c} stroke-width="1.6" fill="none" />
    </g>
  );
}
/** Gap pufagi (ichida yozuv) */
export function Bubble({ x, y, w = 70, h = 22, t, ar, tail = "b", c = "#ffffff", tc = "#135e48", s = 11, cls, st }: { x: number; y: number; w?: number; h?: number; t?: string; ar?: string; tail?: "b" | "l" | "r" | "bl" | "br"; c?: string; tc?: string; s?: number; cls?: string; st?: string }) {
  const tl = tail === "l" ? `M${-w / 2 + 2} -4l-8 6 12 -2z` : tail === "r" ? `M${w / 2 - 2} -4l8 6 -12 -2z` : tail === "bl" ? `M${-w / 4} ${h / 2 - 1}l-6 8 10 -8z` : tail === "br" ? `M${w / 4} ${h / 2 - 1}l6 8 -10 -8z` : `M-5 ${h / 2 - 1}l5 8 5 -8z`;
  return (
    <g transform={`translate(${x} ${y})`}>
      <g class={cls} style={st}>
        <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={h / 2} fill={c} stroke="#000" stroke-opacity=".06" />
        <path d={tl} fill={c} />
        {t && <T x={0} y={s * 0.36} t={t} s={s} c={tc} />}
        {ar && <Ar x={0} y={s * 0.45} t={ar} s={s * 1.3} c={tc} />}
      </g>
    </g>
  );
}
/** Hafta kunlari (Du…Ya); hl — yoritilgan kunlar indekslari */
export function Week({ x, y, hl = [], w = 30, c = "#135e48" }: { x: number; y: number; hl?: number[]; w?: number; c?: string }) {
  const D = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];
  return (
    <g transform={`translate(${x - (w * 7 + 4 * 6) / 2} ${y})`}>
      {D.map((d, i) => (
        <g key={d} transform={`translate(${i * (w + 4)} 0)`}>
          <rect width={w} height={w * 0.9} rx="6" fill={hl.includes(i) ? c : "#ffffff"} opacity={hl.includes(i) ? 1 : 0.75} />
          <T x={w / 2} y={w * 0.58} t={d} s={w * 0.36} c={hl.includes(i) ? "#fff" : "#7e918a"} />
        </g>
      ))}
    </g>
  );
}
/** Kurtak/nihol */
export const Sprout = ({ x, y, s = 1, c = "#4f9a63" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M0 0V-16" stroke="#5f8f4a" stroke-width="2" stroke-linecap="round" />
    <path d="M0 -10Q-12 -12 -12 -22Q-2 -20 0 -10Z" fill={c} />
    <path d="M0 -14Q10 -18 12 -28Q2 -26 0 -14Z" fill={c} />
  </g>
);
/** Gul (5 gulbarg) */
export const Flower = ({ x, y, s = 1, c = "#f2b8a0", core = "#e3b24d", stem = true }: { x: number; y: number; s?: number; c?: string; core?: string; stem?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    {stem && <path d="M0 0V-18M0 -8q-6 -4 -9 -2" stroke="#5f8f4a" stroke-width="1.8" fill="none" />}
    <g transform="translate(0 -22)">
      {[0, 72, 144, 216, 288].map((a) => (
        <ellipse key={a} cx="0" cy="-5" rx="3.4" ry="5.4" fill={c} transform={`rotate(${a})`} />
      ))}
      <circle r="2.8" fill={core} />
    </g>
  </g>
);
export const Leaf = ({ x, y, s = 1, r = 0, c = "#6a9a4f" }: { x: number; y: number; s?: number; r?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) rotate(${r}) scale(${s})`} d="M0 0Q-6 -8 0 -16Q6 -8 0 0Z" fill={c} />
);
export const Stone = ({ x, y, s = 1, c = "#9a9184" }: { x: number; y: number; s?: number; c?: string }) => (
  <path transform={`translate(${x} ${y}) scale(${s})`} d="M-10 0Q-12 -7 -5 -10Q2 -13 8 -8Q12 -3 9 0Z" fill={c} />
);
/** Tikanli shox */
export const Thorn = ({ x, y, s = 1, c = "#7a5a3c" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} stroke={c} stroke-width="2" stroke-linecap="round" fill="none">
    <path d="M-24 -2Q0 -8 24 -4M-8 -5l-4 -7M4 -6l3 -7M14 -5l5 -5M-16 -3l-5 4M10 -5l2 6" />
  </g>
);
/** Baliq (Yunus a.s. qissasi) */
export const Fish = ({ x, y, s = 1, c = "#2e5b62" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-60 0Q-30 -30 20 -20Q46 -14 56 0Q46 14 20 18Q-30 26 -60 0Z" fill={c} />
    <path d="M56 0L80 -18Q74 0 80 18Z" fill={c} />
    <circle cx="-38" cy="-6" r="2.4" fill="#cfe3e0" />
    <path d="M-60 2Q-44 8 -28 6" stroke="#1d4047" stroke-width="2" fill="none" />
    <path d="M0 -20Q6 -30 16 -32Q14 -24 14 -19" fill={c} />
  </g>
);
export const Dog = ({ x, y, s = 1, c = "#a88c6c" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path class="a-tail" d="M16 -16Q24 -22 26 -30" stroke={c} stroke-width="3" fill="none" stroke-linecap="round" />
    <path d="M-18 0V-12Q-22 -16 -24 -10L-30 -6Q-34 -8 -32 -12L-26 -20Q-22 -26 -16 -24Q-12 -20 -10 -18H14Q18 -18 18 -12V0H14V-10H-12V0Z" fill={c} />
    <path d="M-23 -24l-3 -6 6 3z" fill={c} />
    <circle cx="-25" cy="-17" r=".9" fill="#2a1d12" />
  </g>
);
/** Asalari */
export const Bee = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <ellipse cx="0" cy="0" rx="5" ry="3.4" fill="#e3b24d" />
    <path d="M-1.5 -3.2v6.4M1.6 -3v6" stroke="#3d2f1f" stroke-width="1.2" />
    <ellipse cx="-1" cy="-5" rx="3" ry="2" fill="#fff" opacity=".8" class="a-wing" />
    <ellipse cx="2" cy="-5" rx="3" ry="2" fill="#fff" opacity=".7" class="a-wing" />
  </g>
);
/** Asal mumi kataklari */
export function Comb({ x, y, cols = 4, rows = 3, r = 7, fill = 99 }: { x: number; y: number; cols?: number; rows?: number; r?: number; fill?: number }) {
  const out: El[] = [];
  const w = r * Math.sqrt(3);
  let k = 0;
  for (let j = 0; j < rows; j++)
    for (let i = 0; i < cols; i++) {
      const cx = x + i * w + (j % 2 ? w / 2 : 0);
      const cy = y + j * r * 1.5;
      const pts = [0, 1, 2, 3, 4, 5].map((q) => {
        const a = (Math.PI / 3) * q + Math.PI / 6;
        return `${(cx + Math.cos(a) * r).toFixed(1)},${(cy + Math.sin(a) * r).toFixed(1)}`;
      });
      out.push(<polygon key={`${i}-${j}`} points={pts.join(" ")} fill={k < fill ? "#e9b53f" : "#f6e1a6"} stroke="#c98f22" stroke-width="1.2" class={k < fill ? `q${Math.min(7, 1 + Math.floor(k / 2))}` : undefined} />);
      k++;
    }
  return <g>{out}</g>;
}
/** Chodir */
export const Tent = ({ x, y, s = 1, c = "#c7a27a", c2 = "#a9845c" }: { x: number; y: number; s?: number; c?: string; c2?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-40 0L-30 -26L0 -34L30 -26L40 0Z" fill={c} />
    <path d="M-30 -26L0 -34L30 -26" stroke={c2} stroke-width="2" fill="none" />
    <path d="M-8 0L0 -26L8 0Z" fill="#5a4030" />
    <path d="M-30 -26V0M30 -26V0" stroke={c2} stroke-width="2" />
  </g>
);
/** Qulf va kalit */
export const Lock = ({ x, y, s = 1, c = "#8a6440", open }: { x: number; y: number; s?: number; c?: string; open?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d={open ? "M-6 -14V-22A6 6 0 0 1 6 -22" : "M-6 -14V-20A6 6 0 0 1 6 -20V-14"} stroke="#9aa39f" stroke-width="3" fill="none" />
    <rect x="-9" y="-15" width="18" height="15" rx="3" fill={c} />
    <circle cx="0" cy="-9" r="2" fill="#2a1d12" />
    <path d="M0 -8v4" stroke="#2a1d12" stroke-width="1.6" />
  </g>
);
export const Key = ({ x, y, s = 1, c = "#d9a93e" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <circle cx="0" cy="0" r="4" fill="none" stroke={c} stroke-width="2.4" />
    <path d="M4 0H18M14 0v4M17 0v3" stroke={c} stroke-width="2.4" stroke-linecap="round" />
  </g>
);
/** Qaychi */
export const Scissors = ({ x, y, s = 1, c = "#6f7a76" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} stroke={c} stroke-width="2" fill="none" stroke-linecap="round">
    <circle cx="-8" cy="4" r="3.4" />
    <circle cx="-8" cy="-4" r="3.4" />
    <path d="M-5 3L14 -4M-5 -3L14 4" />
  </g>
);
/** Taroq */
export const CombT = ({ x, y, s = 1, c = "#a87b4f" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <rect x="-14" y="-6" width="28" height="5" rx="2" fill={c} />
    <path d="M-12 -1v6M-8 -1v6M-4 -1v6M0 -1v6M4 -1v6M8 -1v6M12 -1v6" stroke={c} stroke-width="1.6" />
  </g>
);
/** Olov tili */
export const Flame = ({ x, y, s = 1, c = "#f08a3c", c2 = "#ffd36a" }: { x: number; y: number; s?: number; c?: string; c2?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <g class="a-flicker">
      <path d="M0 0C-12 0 -14 -12 -8 -20C-6 -14 -3 -14 -2 -16C-4 -24 0 -32 6 -36C5 -28 14 -22 12 -10C11 -3 7 0 0 0Z" fill={c} />
      <path d="M0 0C-5 0 -6 -6 -3 -10C-1 -7 1 -8 1 -10C3 -8 6 -6 5 -3C4 -1 2 0 0 0Z" fill={c2} />
    </g>
  </g>
);
/** Qafas (ochiq eshikli) */
export const Cage = ({ x, y, s = 1, c = "#8a6440" }: { x: number; y: number; s?: number; c?: string }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`} stroke={c} stroke-width="1.6" fill="none">
    <path d="M-20 0V-30A20 20 0 0 1 20 -30V0Z" />
    <path d="M-10 0V-46M0 0V-50M10 0V-46" opacity=".8" />
    <path d="M-22 0H22" stroke-width="3" />
    <path d="M20 -26L34 -32V-6L20 0" stroke-width="1.4" />
  </g>
);
/** Sandiq (xazina) */
export const Chest = ({ x, y, s = 1, open }: { x: number; y: number; s?: number; open?: boolean }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    {open && <circle cx="0" cy="-26" r="30" fill="#ffe08a" opacity=".45" class="a-glow" />}
    <rect x="-22" y="-20" width="44" height="20" rx="2" fill="#8a5a32" />
    <path d={open ? "M-22 -20L-18 -40H18L22 -20" : "M-22 -20Q0 -34 22 -20Z"} fill="#a46b3d" />
    <path d="M-22 -12H22M-8 -20V0M8 -20V0" stroke="#d9a93e" stroke-width="2" />
    <rect x="-3" y="-16" width="6" height="7" rx="1" fill="#d9a93e" />
  </g>
);
/** Uzoq yo'l (perspektivada) */
export const Road = ({ c = "#e7d6b4", y = 150, top = 104, x0 = 200, w0 = 6, w1 = 140 }: { c?: string; y?: number; top?: number; x0?: number; w0?: number; w1?: number }) => (
  <path d={`M${x0 - w0} ${top}L${x0 + w0} ${top}L${x0 + w1} ${y}L${x0 - w1} ${y}Z`} fill={c} />
);
/** Pichoq-bolg'a va sandon (Dovud a.s. — temirchilik) */
export const Anvil = ({ x, y, s = 1 }: { x: number; y: number; s?: number }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M-10 0L-6 -12H6L10 0Z" fill="#4f5552" />
    <path d="M-26 -12H22L28 -18H-14Q-22 -18 -26 -14Z" fill="#5f6663" />
    <rect x="-14" y="-22" width="38" height="5" rx="1" fill="#6f7774" />
  </g>
);

/* ─────────────── Bosqich yordamchilari ─────────────── */

/** s-bosqichda paydo bo'ladi (p — kattalashib), h-bosqichda yana yo'qoladi */
export const Q = ({ s, h, p, children }: { s: number; h?: number; p?: boolean; children?: Kids }) => (
  <g class={`${p ? "p" : "q"}${s}`}>{h ? <g class={`x${h}`}>{children}</g> : children}</g>
);
/** Raqamli doiracha */
export const Num = ({ x, y, n, r = 9, c = "#135e48", tc = "#fff" }: { x: number; y: number; n: number | string; r?: number; c?: string; tc?: string }) => (
  <g>
    <circle cx={x} cy={y} r={r} fill={c} />
    <T x={x} y={y + r * 0.42} t={String(n)} s={r * 1.25} c={tc} />
  </g>
);
/** Yozuvli yumaloq yorliq */
export const Pill = ({ x, y, t, ar, w = 80, h = 20, c = "#ffffff", tc = "#135e48", s = 11 }: { x: number; y: number; t?: string; ar?: string; w?: number; h?: number; c?: string; tc?: string; s?: number }) => (
  <g>
    <rect x={x - w / 2} y={y - h / 2} width={w} height={h} rx={h / 2} fill={c} />
    {t && <T x={x} y={y + s * 0.36} t={t} s={s} c={tc} />}
    {ar && <Ar x={x} y={y + s * 0.42} t={ar} s={s * 1.25} c={tc} />}
  </g>
);
/** Belgi (✓) doirachada */
export const Check = ({ x, y, r = 11, c = "#135e48" }: { x: number; y: number; r?: number; c?: string }) => (
  <g>
    <circle cx={x} cy={y} r={r} fill={c} />
    <path d={`M${x - r * 0.42} ${y}l${r * 0.3} ${r * 0.32} ${r * 0.55} ${-r * 0.62}`} stroke="#fff" stroke-width={r * 0.2} fill="none" stroke-linecap="round" stroke-linejoin="round" />
  </g>
);
/** Ko'tarilib so'nadigan nur zarralari */
export function Rise({ x, y, n = 4, c = "#f3c76a", h = 40, w = 16 }: { x: number; y: number; n?: number; c?: string; h?: number; w?: number }) {
  const out: El[] = [];
  for (let i = 0; i < n; i++)
    out.push(
      <circle
        key={i}
        cx={x + ((i % 3) - 1) * (w / 2)}
        cy={y}
        r={1.8}
        fill={c}
        class="v-float"
        style={sv({ "animation-delay": `${(-i * 3.2) / n}s`, "--f": "3.2s", "--rise": `${-h}px`, "--fx": `${(i % 2 ? 1 : -1) * 4}px` })}
      />,
    );
  return <g>{out}</g>;
}
