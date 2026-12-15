/**
 * Payg'ambarimiz (s.a.v.) davri sahnalari — Madina, Uhud tog'i, xurmozorlar,
 * ilk Masjidi Nabaviy (xurmo tanasidan ustunlar, xurmo shoxidan tom), loy-g'isht uylar.
 * Odam tasvirlari ishlatilmaydi — faqat muhit, buyumlar va hayvonlar.
 */
import { h, type JSX } from "preact";
import { useMemo } from "preact/hooks";
import { SCENES } from "../data/meta";
import type { SceneId, Tod } from "../data/types";

interface Pal {
  far: string;
  far2: string;
  ground: string;
  ground2: string;
  palm: string;
  palm2: string;
  trunk: string;
  house: string;
  house2: string;
  shade: string;
  door: string;
  win: string;
  sun: string;
  thatch: string;
  ink: string;
  dark: boolean;
}

const WARM: Pal = {
  far: "#ead5b4",
  far2: "#dfc39e",
  ground: "#f3e6cb",
  ground2: "#e9d5b0",
  palm: "#2f7d5b",
  palm2: "#1f6b4f",
  trunk: "#8a6440",
  house: "#e4cba4",
  house2: "#d1b087",
  shade: "#b8946a",
  door: "#7a5434",
  win: "#6b4a2e",
  sun: "#f5c66c",
  thatch: "#b99b66",
  ink: "#4a3826",
  dark: false,
};
const FRESH: Pal = {
  ...WARM,
  far: "#dde7df",
  far2: "#ccdccf",
  ground: "#f0e7d1",
  ground2: "#e4d7b8",
  palm: "#2a7a57",
  palm2: "#1a6447",
  house: "#e8d5b4",
  house2: "#d6bb95",
  sun: "#f7d27a",
};
const DUSK: Pal = {
  ...WARM,
  far: "#cf9474",
  far2: "#b9785b",
  ground: "#e7c39b",
  ground2: "#d6aa80",
  palm: "#3d4d38",
  palm2: "#2e3c2a",
  trunk: "#5c4532",
  house: "#d4a17a",
  house2: "#bd885f",
  shade: "#a0704c",
  door: "#5e3f28",
  win: "#f3c76a",
  sun: "#f4a062",
  thatch: "#9c7b52",
};
const DARK: Pal = {
  far: "#0f3d30",
  far2: "#0b3226",
  ground: "#082a20",
  ground2: "#06231b",
  palm: "#0e4434",
  palm2: "#0b382b",
  trunk: "#0c3528",
  house: "#134a3b",
  house2: "#0f3e31",
  shade: "#0b3127",
  door: "#072a20",
  win: "#f3c76a",
  sun: "#f6e7b0",
  thatch: "#124235",
  ink: "#f3c76a",
  dark: true,
};
const RAIN: Pal = { ...FRESH, far: "#c4d3cd", far2: "#b5c7bf", ground: "#dfe5d3", ground2: "#cfd9c1", house: "#d9c7a8", house2: "#c7b08c" };

const PAL: Record<SceneId, Pal> = {
  dawn: WARM,
  day: FRESH,
  dusk: DUSK,
  night: DARK,
  water: FRESH,
  masjid: FRESH,
  meal: WARM,
  drink: FRESH,
  miswak: FRESH,
  clothing: FRESH,
  home: WARM,
  journey: WARM,
  market: WARM,
  rain: RAIN,
  garden: FRESH,
  quran: DARK,
  family: WARM,
  health: FRESH,
  study: WARM,
  road: FRESH,
  moon: DARK,
  friday: FRESH,
  sleep: DARK,
  sport: WARM,
  animals: FRESH,
};

type El = JSX.Element;

/* ─────────────── Asosiy bo'laklar ─────────────── */

const rng = (seed: number) => {
  let s = seed;
  return () => (s = (s * 9301 + 49297) % 233280) / 233280;
};

function Stars({ seed = 7, n = 46, color = "#fff7da" }: { seed?: number; n?: number; color?: string }) {
  const r = rng(seed);
  const out: El[] = [];
  for (let i = 0; i < n; i++) {
    const x = r() * 400;
    const y = -260 + r() * 390;
    const rad = 0.5 + r() * 1.1;
    out.push(<circle key={i} cx={x.toFixed(1)} cy={y.toFixed(1)} r={rad.toFixed(2)} fill={color} class="a-twinkle" style={`animation-delay:${(-r() * 3).toFixed(2)}s`} />);
  }
  return (
    <g>
      {out}
      <path d="M88 34l1.2 3.6 3.6 1.2-3.6 1.2L88 43.6l-1.2-3.6-3.6-1.2 3.6-1.2z" fill={color} class="a-twinkle" />
      <path d="M332 104l1 3 3 1-3 1-1 3-1-3-3-1 3-1z" fill={color} class="a-twinkle" style="animation-delay:-1.4s" />
    </g>
  );
}

function Sun({ x, y, r, c, rays }: { x: number; y: number; r: number; c: string; rays?: boolean }) {
  const ls: El[] = [];
  if (rays)
    for (let i = 0; i < 12; i++) {
      const a = (i * Math.PI) / 6;
      ls.push(
        <line
          key={i}
          x1={(x + Math.cos(a) * r * 1.45).toFixed(1)}
          y1={(y + Math.sin(a) * r * 1.45).toFixed(1)}
          x2={(x + Math.cos(a) * r * 2.1).toFixed(1)}
          y2={(y + Math.sin(a) * r * 2.1).toFixed(1)}
        />,
      );
    }
  return (
    <g>
      <circle cx={x} cy={y} r={r * 2.8} fill={c} opacity=".13" class="a-glow" />
      <circle cx={x} cy={y} r={r * 1.7} fill={c} opacity=".22" />
      {rays && (
        <g class="a-rays" stroke={c} stroke-width="2.2" stroke-linecap="round" opacity=".55">
          {ls}
        </g>
      )}
      <circle cx={x} cy={y} r={r} fill={c} />
    </g>
  );
}

function Moon({ x, y, r, thin, c = "#fbefc4" }: { x: number; y: number; r: number; thin?: boolean; c?: string }) {
  const k = 0.25;
  const yy = Math.sqrt(1 - k * k) * r;
  const R = (thin ? 0.98 : 1.12) * r;
  return (
    <g>
      <circle cx={x} cy={y} r={r * 2.6} fill={c} opacity=".07" class="a-glow" />
      <circle cx={x} cy={y} r={r * 1.5} fill={c} opacity=".1" />
      <path d={`M${x + k * r} ${y - yy}A${r} ${r} 0 1 0 ${x + k * r} ${y + yy}A${R} ${R} 0 0 1 ${x + k * r} ${y - yy}Z`} fill={c} />
    </g>
  );
}

function Cloud({ y, s = 1, c = "#fff", delay = 0, slow }: { y: number; s?: number; c?: string; delay?: number; slow?: boolean }) {
  return (
    <g class={slow ? "a-drift2" : "a-drift"} style={`animation-delay:${delay}s`}>
      <path
        transform={`translate(0 ${y}) scale(${s})`}
        d="M0 0a10 10 0 0 1 9-13a14 14 0 0 1 26-5a11 11 0 0 1 17 7a8 8 0 0 1 2 11Z"
        fill={c}
        opacity=".92"
      />
    </g>
  );
}

function Birds({ x, y, c = "#2c4a3e", alt }: { x: number; y: number; c?: string; alt?: boolean }) {
  return (
    <g class={alt ? "a-fly2" : "a-fly"}>
      <g transform={`translate(${x} ${y})`} stroke={c} stroke-width="1.6" fill="none" stroke-linecap="round">
        <path class="a-wing" d="M0 0q4-4 8 0q4-4 8 0" />
        <path class="a-wing" style="animation-delay:-.2s" d="M20 -8q3-3 6 0q3-3 6 0" />
        <path class="a-wing" style="animation-delay:-.35s" d="M-14 -12q3-3 6 0q3-3 6 0" />
      </g>
    </g>
  );
}

function Uhud({ P, y = 0 }: { P: Pal; y?: number }) {
  return (
    <g transform={`translate(0 ${y})`}>
      <path d="M-40 190Q8 168 46 174Q80 148 112 156Q140 126 170 140Q192 130 216 146Q250 136 284 156Q318 144 352 166Q388 158 440 176V280H-40Z" fill={P.far} />
      <path d="M-40 200Q30 180 82 190Q130 170 176 184Q226 168 272 186Q330 174 440 192V280H-40Z" fill={P.far2} />
    </g>
  );
}

function Ground({ P, y = 0 }: { P: Pal; y?: number }) {
  return (
    <g transform={`translate(0 ${y})`}>
      <path d="M-40 204Q100 194 200 201T440 199V280H-40Z" fill={P.ground} />
      <path d="M-40 228Q120 219 240 227T440 223V280H-40Z" fill={P.ground2} />
    </g>
  );
}

function Palm({ x, y, s = 1, P, alt, dates }: { x: number; y: number; s?: number; P: Pal; alt?: boolean; dates?: boolean }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <g class={alt ? "a-sway2" : "a-sway"}>
        <path d="M-3.2 0Q-2 -40 2 -78L6.6 -78Q3.2 -40 3.2 0Z" fill={P.trunk} />
        <path d="M-2.8 -12h6M-2.3 -26h5.6M-1.6 -40h5.2M-.8 -54h5M.2 -66h4.8" stroke={P.dark ? "#000" : "#5a3f26"} stroke-width="1.1" opacity=".35" />
        <g fill={P.palm2}>
          <path d="M4.5 -78Q-22 -78 -33 -50Q-16 -70 4.5 -75Z" />
          <path d="M4.5 -78Q32 -76 43 -48Q24 -70 4.5 -75Z" />
          <path d="M4.5 -78Q2 -102 8 -114Q10 -98 5.5 -77Z" />
        </g>
        <g fill={P.palm}>
          <path d="M4.5 -78Q-14 -91 -39 -70Q-16 -82 4.5 -75Z" />
          <path d="M4.5 -78Q24 -93 49 -70Q24 -83 4.5 -75Z" />
          <path d="M4.5 -78Q-8 -105 -29 -100Q-8 -95 4.5 -76Z" />
          <path d="M4.5 -78Q18 -107 39 -98Q16 -95 4.5 -76Z" />
        </g>
        {dates && (
          <g fill={P.dark ? "#1d4d3c" : "#b5652c"}>
            <circle cx="1" cy="-72" r="2.3" />
            <circle cx="4.6" cy="-70.5" r="2.3" />
            <circle cx="8.2" cy="-72.5" r="2.1" />
            <circle cx="3" cy="-67.5" r="2" />
          </g>
        )}
      </g>
    </g>
  );
}

function House({ x, y, w, h, P, lit, door = true }: { x: number; y: number; w: number; h: number; P: Pal; lit?: boolean; door?: boolean }) {
  const beams: El[] = [];
  for (let bx = 5; bx < w - 4; bx += 11) beams.push(<rect key={bx} x={bx} y={-h + 4} width="3" height="3" rx=".5" fill={P.shade} />);
  return (
    <g transform={`translate(${x} ${y})`}>
      {lit && <circle cx={w * 0.63} cy={-h * 0.64} r={w * 0.28} fill={P.win} opacity=".16" class="a-glow" />}
      <rect x="0" y={-h} width={w} height={h} fill={P.house} />
      <rect x={w * 0.74} y={-h} width={w * 0.26} height={h} fill={P.house2} />
      <rect x="-2" y={-h - 2.5} width={w + 4} height="4" rx="1" fill={P.house2} />
      {beams}
      {door && <path d={`M${w * 0.24} 0V${-h * 0.52}a${w * 0.09} ${w * 0.09} 0 0 1 ${w * 0.18} 0V0Z`} fill={P.door} />}
      <rect x={w * 0.56} y={-h * 0.72} width={w * 0.12} height={h * 0.17} rx="1" fill={lit ? P.win : P.door} class={lit ? "lit" : undefined} />
    </g>
  );
}

/** Ilk Masjidi Nabaviy: past loy devor, xurmo tanasidan ustunlar, xurmo shoxidan tom, uch pog'onali minbar */
function Masjid({ x, y, s = 1, P, minbar }: { x: number; y: number; s?: number; P: Pal; minbar?: boolean }) {
  const cols: El[] = [];
  for (let i = 0; i < 10; i++) cols.push(<rect key={i} x={-88 + i * 19.4} y={-46} width="4.2" height="34" rx="1.5" fill={P.trunk} />);
  const fringe: El[] = [];
  for (let i = 0; i < 37; i++) fringe.push(<path key={i} d={`M${-96 + i * 5.3} -47l2.6 5 2.6-5`} fill={P.thatch} />);
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <rect x="-94" y="-48" width="188" height="36" fill={P.shade} opacity={P.dark ? 0.9 : 0.42} />
      {cols}
      {minbar && <path d="M-9 -12v-6h6v-6h6v-6h5v18Z" fill={P.door} />}
      <rect x="-98" y="-56" width="196" height="10" rx="2" fill={P.thatch} />
      <path d="M-98 -56h196" stroke={P.dark ? "#1d5a47" : "#d2b885"} stroke-width="1.6" />
      {fringe}
      <path d="M-110 0V-18H-16V0ZM16 0V-18H110V0Z" fill={P.house} />
      <path d="M-112 -19h98M14 -19h98" stroke={P.house2} stroke-width="3" stroke-linecap="round" />
      <path d="M-110 0V-18H-96V0ZM96 0V-18H110V0Z" fill={P.house2} />
    </g>
  );
}

function Lamp({ x, y, s = 1, glow = 1 }: { x: number; y: number; s?: number; glow?: number }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <circle cx="-19" cy="-20" r={26 * glow} fill="#ffcf73" opacity=".14" class="a-glow" />
      <circle cx="-19" cy="-20" r={13 * glow} fill="#ffd98c" opacity=".22" class="a-glow" />
      <path d="M-23 -7Q-14 -1 0 -1Q14 -1 18 -8Q16 -15 4 -16Q-8 -16 -16 -12L-23 -11Z" fill="#b97a45" />
      <path d="M17 -9q7-2 6-9" stroke="#b97a45" stroke-width="2.6" fill="none" stroke-linecap="round" />
      <ellipse cx="-1" cy="-14.5" rx="5" ry="1.6" fill="#6e4220" />
      <path d="M-9 -1h17v2.6h-17z" fill="#9d6534" />
      <path class="a-flicker" d="M-21 -12q-4-6 .5-14q2.4 7 4.4 9q1.2 4.6-4.9 5z" fill="#ffbf47" />
      <path class="a-flicker" d="M-20 -13q-1.5-3 .5-6.5q1 3.2 1.8 4q.4 2.4-2.3 2.5z" fill="#fff4c8" />
    </g>
  );
}

/** Tom ostiga osilgan moy chiroq (kechki va tonggi namozlar uchun) */
function HangLamp({ x, y, len = 12, d = 0 }: { x: number; y: number; len?: number; d?: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <circle cx="0" cy={len + 4} r="16" fill="#ffcf73" opacity=".16" class="a-glow" style={`animation-delay:${d}s`} />
      <circle cx="0" cy={len + 4} r="7" fill="#ffd98c" opacity=".3" class="a-glow" style={`animation-delay:${d}s`} />
      <path d={`M0 0V${len}`} stroke="#6e4c2e" stroke-width=".9" />
      <path d={`M-5 ${len + 5}q5 4 10 0l-1.6-3h-6.8z`} fill="#b97a45" />
      <path class="a-flicker" style={`animation-delay:${d}s`} d={`M0 ${len + 2}q-2.4-3.4 0-7q2.4 3.6 0 7z`} fill="#ffbf47" />
    </g>
  );
}

function Jug({ x, y, s = 1, tilt = 0, c = "#c08250" }: { x: number; y: number; s?: number; tilt?: number; c?: string }) {
  return (
    <g transform={`translate(${x} ${y}) rotate(${tilt}) scale(${s})`}>
      <path d="M-10 0Q-16 -12 -9 -22Q-6 -26 -6 -30h12Q6 -26 9 -22Q16 -12 10 0Z" fill={c} />
      <path d="M-7 -30h14v-3h-14z" fill="#9c6232" />
      <path d="M9 -20Q18 -22 22 -32" stroke={c} stroke-width="3.2" fill="none" stroke-linecap="round" />
      <path d="M-9 -24Q-19 -22 -15 -10" stroke="#9c6232" stroke-width="2.6" fill="none" stroke-linecap="round" />
      <path d="M-11 -12h22" stroke="#9c6232" stroke-width="1.4" opacity=".6" />
    </g>
  );
}

function Plate({ x, y, s = 1 }: { x: number; y: number; s?: number }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <ellipse cx="0" cy="0" rx="20" ry="5.5" fill="#c49a6c" />
      <ellipse cx="0" cy="-1.5" rx="16" ry="3.6" fill="#d8b384" />
      <g fill="#7b3f1d">
        <ellipse cx="-8" cy="-5" rx="4.2" ry="2.6" />
        <ellipse cx="0" cy="-6" rx="4.2" ry="2.6" fill="#8e4a22" />
        <ellipse cx="8" cy="-5" rx="4.2" ry="2.6" />
        <ellipse cx="-3" cy="-9" rx="4" ry="2.5" fill="#6b3316" />
        <ellipse cx="5" cy="-9.4" rx="4" ry="2.5" />
      </g>
    </g>
  );
}

function Bowl({ x, y, s = 1, steam }: { x: number; y: number; s?: number; steam?: boolean }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      {steam && (
        <g stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round" opacity=".8">
          <path class="a-steam" d="M-6 -16q-3-5 0-9t0-9" />
          <path class="a-steam" style="animation-delay:-1.1s" d="M2 -16q-3-5 0-9t0-9" />
          <path class="a-steam" style="animation-delay:-2.2s" d="M10 -16q-3-5 0-9t0-9" />
        </g>
      )}
      <path d="M-24 -12h48Q22 4 0 4Q-22 4 -24 -12Z" fill="#a8743f" />
      <ellipse cx="0" cy="-12" rx="24" ry="5" fill="#8a5a2e" />
      <ellipse cx="0" cy="-12.5" rx="20" ry="3.6" fill="#e6c48e" />
      <path d="M-10 -13q3-2 6 0M3 -12.5q3-2 6 0" stroke="#c99a5c" stroke-width="1.4" fill="none" />
    </g>
  );
}

function Cup({ x, y, s = 1, milk }: { x: number; y: number; s?: number; milk?: boolean }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M-11 -20h22l-3 18q-1 2-3 2h-10q-2 0-3-2Z" fill="#c4865a" />
      <ellipse cx="0" cy="-20" rx="11" ry="3" fill={milk ? "#fbf7ee" : "#7fb7b0"} />
      <path d="M-9 -12h18" stroke="#a46a40" stroke-width="1.3" opacity=".7" />
    </g>
  );
}

function Well({ x, y, s = 1, P }: { x: number; y: number; s?: number; P: Pal }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M-20 -24V-56M20 -24V-56" stroke={P.trunk} stroke-width="3.4" stroke-linecap="round" />
      <path d="M-24 -56h48" stroke={P.trunk} stroke-width="3.4" stroke-linecap="round" />
      <path d="M0 -56v14" stroke={P.ink} stroke-width="1" />
      <path d="M-4 -42h8l-1 7h-6z" fill={P.door} />
      <path d="M-24 0V-24h48V0Z" fill={P.house2} />
      <ellipse cx="0" cy="-24" rx="24" ry="5" fill={P.house} />
      <ellipse cx="0" cy="-24" rx="18" ry="3.2" fill={P.dark ? "#06221a" : "#3d6f67"} />
      <path d="M-24 -14h48M-12 -24v10M10 -24v10M-2 -14v14M16 -14v14M-16 -14v14" stroke={P.shade} stroke-width="1.1" opacity=".55" />
    </g>
  );
}

function Camel({ x, y, s = 1, c = "#b0814f", saddle = "#135e48", walk }: { x: number; y: number; s?: number; c?: string; saddle?: string; walk?: boolean }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <g class={walk ? "a-bob" : undefined}>
        <path
          d="M-22 0L-20 -22Q-24 -30 -18 -34Q-10 -48 2 -46Q10 -46 14 -36Q18 -32 22 -32L28 -48Q30 -54 36 -54L40 -52Q42 -50 38 -48L34 -46L28 -28Q26 -22 20 -22L18 0L15 0L15 -20Q4 -18 -8 -20L-10 0L-13 0L-14 -21L-17 -21L-18 0Z"
          fill={c}
        />
        <path d="M-9 -45q9-5 17 0v7h-17z" fill={saddle} />
        <path d="M-10 -38h19" stroke="#c9a24d" stroke-width="1.4" />
        <circle cx="36.5" cy="-51" r=".9" fill="#2a1d12" />
      </g>
    </g>
  );
}

function Cat({ x, y, s = 1, c = "#5a5148" }: { x: number; y: number; s?: number; c?: string }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path class="a-tail" d="M20 -2Q31 -2 31 -13" stroke={c} stroke-width="3" fill="none" stroke-linecap="round" />
      <path d="M0 0Q-2 -14 4 -20Q2 -26 5 -30L6 -37L9.5 -31.5L13 -31.5L16 -37L17 -30Q20 -26 17 -20Q24 -12 22 0Z" fill={c} />
      <circle cx="8.6" cy="-26" r=".9" fill="#f3d68a" />
      <circle cx="13.4" cy="-26" r=".9" fill="#f3d68a" />
    </g>
  );
}

function Bird({ x, y, s = 1, c = "#5b6e66", flip }: { x: number; y: number; s?: number; c?: string; flip?: boolean }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`}>
      <g class="a-bob">
        <ellipse cx="0" cy="-5" rx="6" ry="4" fill={c} />
        <circle cx="5" cy="-9" r="3" fill={c} />
        <path d="M7.6 -9.4l3 .8-3 .8z" fill="#d49a3a" />
        <path d="M-5 -5l-5 -2 1 3z" fill={c} />
      </g>
    </g>
  );
}

function Garment({ x, y, kind, c = "#ffffff" }: { x: number; y: number; kind: 0 | 1 | 2; c?: string }) {
  const d =
    kind === 0
      ? "M-8 0L-20 7L-16 14L-9 11V48H9V11L16 14L20 7L8 0Q4 4 0 4Q-4 4 -8 0Z"
      : kind === 1
        ? "M-16 0H16L18 34H-18Z"
        : "M-7 0L-17 6L-14 12L-8 9V34H8V9L14 12L17 6L7 0Q3 3 0 3Q-3 3 -7 0Z";
  return (
    <g transform={`translate(${x} ${y})`}>
      <g class="a-hang">
        <path d={d} fill={c} stroke="#d5e2da" stroke-width="1" />
        {kind === 1 && <path d="M-17 26h35" stroke="#1d7a57" stroke-width="2" opacity=".55" />}
        <path d="M-2 -2h4" stroke="#8a6440" stroke-width="2.4" stroke-linecap="round" />
      </g>
    </g>
  );
}

function Sparkle({ x, y, s = 1, c = "#f3c76a", d = 0 }: { x: number; y: number; s?: number; c?: string; d?: number }) {
  return (
    <path
      transform={`translate(${x} ${y}) scale(${s})`}
      d="M0 -7l1.6 5.4L7 0l-5.4 1.6L0 7l-1.6-5.4L-7 0l5.4-1.6z"
      fill={c}
      class="a-twinkle"
      style={`animation-delay:${d}s`}
    />
  );
}

function Scroll({ x, y, s = 1, P }: { x: number; y: number; s?: number; P: Pal }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M-22 -4L-16 -26H20L14 -4Z" fill="#f4e6c4" />
      <path d="M-13 -21h26M-14 -17h25M-15 -13h22M-16 -9h18" stroke={P.dark ? "#7a5a2a" : "#8a6a3e"} stroke-width="1.2" opacity=".7" stroke-dasharray="4 2 7 2" />
      <rect x="-24" y="-6" width="40" height="4" rx="2" fill="#d9c08f" />
      <rect x="-18" y="-28" width="40" height="4" rx="2" fill="#d9c08f" />
    </g>
  );
}

function Rahl({ x, y, s = 1, P }: { x: number; y: number; s?: number; P: Pal }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M-16 0L12 -24M16 0L-12 -24" stroke={P.dark ? "#5b3d22" : P.trunk} stroke-width="4" stroke-linecap="round" />
      <path d="M0 -20Q-12 -27 -24 -26L-22 -36Q-10 -37 0 -30Q10 -37 22 -36L24 -26Q12 -27 0 -20Z" fill="#f4e6c4" />
      <path d="M0 -30v10" stroke="#c9a77a" stroke-width="1" />
      <path d="M-18 -31q8-1 14 2M4 -29q6-3 14-2M-18 -28q8-1 14 2M4 -26q6-3 14-2" stroke="#8a6a3e" stroke-width=".9" fill="none" opacity=".6" />
    </g>
  );
}

function Rain({ n = 34, c = "#6f9a8c" }: { n?: number; c?: string }) {
  const r = rng(11);
  const out: El[] = [];
  for (let i = 0; i < n; i++) {
    const x = 10 + r() * 400;
    const y = -40 + r() * 40;
    out.push(<path key={i} d={`M${x.toFixed(0)} ${y.toFixed(0)}l-2.4 10`} class="a-fall" style={`animation-delay:${(-r() * 1.1).toFixed(2)}s;animation-duration:${(0.9 + r() * 0.4).toFixed(2)}s`} />);
  }
  return (
    <g stroke={c} stroke-width="1.5" stroke-linecap="round">
      {out}
    </g>
  );
}

function Ripple({ x, y, d = 0, w = 16, c = "#5f948a" }: { x: number; y: number; d?: number; w?: number; c?: string }) {
  return <ellipse cx={x} cy={y} rx={w} ry={w * 0.28} fill="none" stroke={c} stroke-width="1.3" class="a-ripple" style={`animation-delay:${d}s`} opacity="0" />;
}

function Tree({ x, y, s = 1, c1 = "#5f8f5a", c2 = "#4b7a48", P }: { x: number; y: number; s?: number; c1?: string; c2?: string; P: Pal }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <g class="a-sway2">
        <path d="M-3 0Q-2 -14 -10 -24M2 0Q2 -16 10 -26M0 0V-28" stroke={P.trunk} stroke-width="4" stroke-linecap="round" fill="none" />
        <g fill={c2}>
          <circle cx="-20" cy="-30" r="14" />
          <circle cx="20" cy="-31" r="15" />
          <circle cx="0" cy="-26" r="13" />
        </g>
        <g fill={c1}>
          <circle cx="-10" cy="-42" r="15" />
          <circle cx="11" cy="-45" r="16" />
          <circle cx="0" cy="-56" r="12" />
        </g>
      </g>
    </g>
  );
}

function Target({ x, y, s = 1, P }: { x: number; y: number; s?: number; P: Pal }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <path d="M-10 0L-4 -26M10 0L4 -26" stroke={P.trunk} stroke-width="3" stroke-linecap="round" />
      <circle cx="0" cy="-38" r="22" fill="#fff" stroke="#d6c4a4" stroke-width="1.5" />
      <circle cx="0" cy="-38" r="16" fill="#135e48" />
      <circle cx="0" cy="-38" r="10" fill="#fff" />
      <circle cx="0" cy="-38" r="4.5" fill="#c9a24d" />
    </g>
  );
}

function Arrow({ x, y, d = 0 }: { x: number; y: number; d?: number }) {
  return (
    <g class="a-arrow" style={`animation-delay:${d}s`}>
      <g transform={`translate(${x} ${y})`}>
        <path d="M-30 0H0" stroke="#7a5434" stroke-width="2" />
        <path d="M0 -3.4L7 0L0 3.4Z" fill="#4a3826" />
        <path d="M-30 0l-5 -4h6l4 4l-4 4h-6z" fill="#c9a24d" />
      </g>
    </g>
  );
}

function Stall({ x, y, P, c1, c2, scales }: { x: number; y: number; P: Pal; c1: string; c2: string; scales?: boolean }) {
  const scallop: El[] = [];
  for (let i = 0; i < 8; i++)
    scallop.push(<path key={i} d={`M${-44 + i * 11} -66a5.5 5.5 0 0 0 11 0z`} fill={i % 2 ? c2 : c1} />);
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="M-42 0V-66M42 0V-66" stroke={P.trunk} stroke-width="3" />
      <path d="M-48 -66L-38 -84H38L48 -66Z" fill={c1} />
      <path d="M-26 -84L-30 -66M-8 -84L-9 -66M10 -84L11 -66M28 -84L32 -66" stroke={c2} stroke-width="7" />
      {scallop}
      <rect x="-46" y="-26" width="92" height="26" rx="2" fill={P.house2} />
      <rect x="-48" y="-29" width="96" height="5" rx="2" fill={P.shade} />
      <g transform="translate(-24 -29)">
        <path d="M-12 0q12 8 24 0z" fill="#9c6232" />
        <g fill="#7b3f1d">
          <circle cx="-6" cy="-1.5" r="3" />
          <circle cx="0" cy="-2.6" r="3" fill="#8e4a22" />
          <circle cx="6" cy="-1.5" r="3" />
          <circle cx="-2.4" cy="-5" r="2.8" />
          <circle cx="3.2" cy="-5" r="2.8" fill="#6b3316" />
        </g>
      </g>
      <g transform="translate(4 -29)">
        <path d="M-10 0q10 7 20 0z" fill="#c4a066" />
        <ellipse cx="0" cy="-2" rx="9" ry="3.5" fill="#e3c986" />
      </g>
      {scales && (
        <g transform="translate(30 -29)" stroke={P.ink} stroke-width="1.3" fill="none">
          <path d="M0 0V-22M-12 -20H12M-12 -20l-4 9M-12 -20l4 9M12 -20l-4 9M12 -20l4 9" />
          <path d="M-17 -11q5 4 10 0zM7 -11q5 4 10 0z" fill="#c9a24d" stroke="none" />
          <path d="M-4 0h8" stroke-width="2" />
        </g>
      )}
    </g>
  );
}

/* ─────────────── Sahnalar ─────────────── */

const BUILD: Record<SceneId, (P: Pal) => El> = {
  dawn: (P) => (
    <>
      <Sun x={200} y={174} r={20} c={P.sun} rays />
      <Birds x={130} y={82} c="#6b5a45" />
      <Uhud P={P} />
      <Ground P={P} />
      <House x={226} y={206} w={48} h={27} P={P} />
      <House x={270} y={208} w={34} h={20} P={P} />
      <Palm x={112} y={214} s={1.05} P={P} dates />
      <Palm x={146} y={210} s={0.78} P={P} alt />
      <Palm x={318} y={214} s={0.95} P={P} alt />
    </>
  ),
  day: (P) => (
    <>
      <Sun x={302} y={50} r={15} c={P.sun} rays />
      <Cloud y={52} s={1.1} delay={-14} />
      <Cloud y={84} s={0.7} delay={-34} slow />
      <Uhud P={P} />
      <Ground P={P} />
      <House x={170} y={206} w={44} h={26} P={P} />
      <House x={212} y={207} w={56} h={32} P={P} />
      <House x={266} y={208} w={30} h={19} P={P} door={false} />
      <Palm x={96} y={214} s={1.05} P={P} dates />
      <Palm x={128} y={212} s={0.8} P={P} alt />
      <Palm x={318} y={214} s={1} P={P} alt />
      <Palm x={344} y={216} s={0.72} P={P} />
    </>
  ),
  dusk: (P) => (
    <>
      <Sun x={200} y={180} r={27} c={P.sun} />
      <Birds x={120} y={96} c="#5b3d2c" alt />
      <Uhud P={P} />
      <Ground P={P} />
      <House x={222} y={207} w={46} h={26} P={P} lit />
      <House x={264} y={208} w={32} h={19} P={P} />
      <Palm x={110} y={214} s={1.05} P={P} />
      <Palm x={140} y={212} s={0.74} P={P} alt />
      <Palm x={322} y={215} s={0.95} P={P} alt />
    </>
  ),
  night: (P) => (
    <>
      <Stars />
      <Moon x={296} y={58} r={17} />
      <Uhud P={P} />
      <Ground P={P} />
      <House x={170} y={206} w={44} h={26} P={P} />
      <House x={212} y={207} w={56} h={32} P={P} lit />
      <House x={266} y={208} w={30} h={19} P={P} />
      <Palm x={104} y={214} s={1.05} P={P} />
      <Palm x={134} y={212} s={0.78} P={P} alt />
      <Palm x={322} y={214} s={0.95} P={P} alt />
    </>
  ),
  water: (P) => (
    <>
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Palm x={84} y={210} s={0.9} P={P} alt />
      <Palm x={334} y={212} s={1} P={P} dates />
      <Well x={112} y={212} s={0.8} P={P} />
      <ellipse cx="208" cy="214" rx="38" ry="9" fill="#b27a4a" />
      <ellipse cx="208" cy="211" rx="32" ry="6" fill="#8fc2b8" />
      <Ripple x={204} y={211} d={0} />
      <Ripple x={204} y={211} d={0.8} w={12} />
      <Ripple x={204} y={211} d={1.6} w={20} />
      <Jug x={236} y={154} s={1.2} tilt={-38} />
      <g fill="#7fbcb2">
        <circle class="a-drop" cx="206" cy="160" r="2.6" />
        <circle class="a-drop" style="animation-delay:.8s" cx="207" cy="160" r="2.2" />
        <circle class="a-drop" style="animation-delay:1.6s" cx="205" cy="160" r="2.4" />
      </g>
      <Sparkle x={262} y={120} d={-0.5} c="#9fd3c7" />
      <Sparkle x={158} y={136} s={0.7} d={-1.8} c="#9fd3c7" />
    </>
  ),
  masjid: (P) => (
    <>
      <Sun x={306} y={46} r={13} c={P.sun} rays />
      <Cloud y={66} s={0.9} delay={-22} />
      <Uhud P={P} y={4} />
      <Ground P={P} />
      <Palm x={92} y={180} s={0.9} P={P} alt />
      <Palm x={316} y={182} s={0.86} P={P} />
      <Masjid x={204} y={208} P={P} minbar />
      <Palm x={60} y={216} s={1.05} P={P} dates />
      <Palm x={350} y={216} s={1} P={P} alt />
      <Birds x={160} y={70} />
    </>
  ),
  meal: (P) => (
    <>
      <Uhud P={P} y={4} />
      <Ground P={P} />
      <House x={252} y={200} w={54} h={34} P={P} />
      <Palm x={318} y={214} s={1.25} P={P} dates />
      <Palm x={86} y={212} s={1.05} P={P} alt />
      <ellipse cx="196" cy="218" rx="86" ry="15" fill="#c8a170" />
      <ellipse cx="196" cy="216" rx="80" ry="12" fill="#d9b88a" />
      <path d="M118 217q78 12 156 0" stroke="#b38a59" stroke-width="1.4" fill="none" stroke-dasharray="3 3" />
      <Plate x={150} y={214} s={1.05} />
      <Bowl x={198} y={214} s={1.15} steam />
      <circle cx="236" cy="216" r="9" fill="#d7a660" />
      <circle cx="236" cy="216" r="6" fill="#e6bc7a" />
      <Jug x={264} y={216} s={0.9} />
    </>
  ),
  drink: (P) => (
    <>
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Palm x={96} y={212} s={1.05} P={P} dates />
      <Palm x={124} y={212} s={0.7} P={P} alt />
      <Well x={312} y={212} s={0.85} P={P} />
      <ellipse cx="206" cy="217" rx="46" ry="8" fill={P.ground2} />
      <Jug x={176} y={216} s={1.2} />
      <Cup x={226} y={216} s={1.3} />
      <g fill="#9fd3c7">
        <circle class="a-steam" cx="222" cy="176" r="3.4" />
        <circle class="a-steam" style="animation-delay:-1.06s" cx="230" cy="176" r="3.4" />
        <circle class="a-steam" style="animation-delay:-2.13s" cx="226" cy="176" r="3.4" />
      </g>
    </>
  ),
  miswak: (P) => (
    <>
      <Sun x={88} y={58} r={13} c={P.sun} />
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Tree x={150} y={208} s={1.25} P={P} />
      <Tree x={318} y={208} s={0.8} P={P} c1="#6f9c63" c2="#58864f" />
      <g transform="translate(218 216) rotate(-12)">
        <rect x="-36" y="-3.2" width="64" height="6.4" rx="3" fill="#b88c5a" />
        <path d="M-36 -3l-7 -2M-36 -1l-8 0M-36 1l-8 1M-36 3l-7 2" stroke="#eadbbf" stroke-width="1.6" stroke-linecap="round" />
        <path d="M-20 -3v6M0 -3v6M16 -3v6" stroke="#9c7244" stroke-width="1" />
      </g>
      <g transform="translate(246 206) rotate(8)">
        <rect x="-26" y="-2.6" width="48" height="5.2" rx="2.6" fill="#c49b68" />
      </g>
      <Sparkle x={172} y={190} d={-0.4} c="#f3c76a" />
      <Sparkle x={186} y={178} s={0.6} d={-1.5} c="#f3c76a" />
      <Cup x={286} y={218} s={0.9} />
    </>
  ),
  clothing: (P) => (
    <>
      <Sun x={312} y={48} r={14} c={P.sun} rays />
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <House x={276} y={208} w={66} h={40} P={P} />
      <path d="M96 210V122M300 210V122" stroke={P.trunk} stroke-width="3.6" stroke-linecap="round" />
      <path d="M96 128Q198 150 300 128" stroke={P.ink} stroke-width="1.3" fill="none" />
      <Garment x={140} y={136} kind={0} />
      <Garment x={198} y={140} kind={1} />
      <Garment x={254} y={136} kind={2} c="#f5fbf7" />
      <Palm x={58} y={216} s={1} P={P} alt />
      <g transform="translate(316 216)">
        <path d="M-6 0h12l-2-14h-8z" fill="#7fb7a3" />
        <rect x="-2" y="-19" width="4" height="5" fill="#c9a24d" />
      </g>
      <Sparkle x={330} y={190} s={0.8} d={-0.8} />
    </>
  ),
  home: (P) => (
    <>
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Palm x={318} y={214} s={1.15} P={P} dates />
      <Palm x={78} y={214} s={1} P={P} alt />
      <g transform="translate(130 210)">
        <rect x="0" y="-74" width="140" height="74" fill={P.house} />
        <rect x="108" y="-74" width="32" height="74" fill={P.house2} />
        <rect x="-3" y="-78" width="146" height="6" rx="1.5" fill={P.house2} />
        {[8, 22, 36, 50, 64, 78, 92, 106, 120].map((b) => (
          <rect key={b} x={b} y="-69" width="4" height="4" rx=".6" fill={P.shade} />
        ))}
        <rect x="46" y="-50" width="36" height="50" rx="2" fill="#f4d79a" opacity=".55" class="lit" />
        <path d="M46 0V-50h18V0Z" fill={P.door} />
        <path d="M64 0V-50l12 4V2Z" fill="#8f6640" />
        <circle cx="60" cy="-24" r="1.6" fill="#c9a24d" />
        <rect x="16" y="-52" width="14" height="14" rx="1.5" fill={P.door} />
        <path d="M23 -52v14M16 -45h14" stroke={P.house2} stroke-width="1.4" />
      </g>
      <Lamp x={222} y={209} s={0.8} glow={0.8} />
      <Cat x={104} y={216} s={0.9} />
    </>
  ),
  journey: (P) => (
    <>
      <Sun x={306} y={118} r={18} c={P.sun} />
      <path d="M-40 190Q60 168 160 182T360 176T440 182V280H-40Z" fill={P.far} />
      <Palm x={330} y={186} s={0.42} P={P} />
      <Palm x={344} y={186} s={0.32} P={P} alt />
      <path d="M-40 204Q80 184 200 198T440 192V280H-40Z" fill={P.far2} />
      <g class="a-walk" style="animation-delay:-26s">
        <Camel x={236} y={204} s={0.72} walk />
        <Camel x={176} y={204} s={0.66} saddle="#a64b3a" walk />
        <Camel x={118} y={204} s={0.62} walk />
        <path d="M262 172L218 178M218 178L162 180" stroke="#6b4a2e" stroke-width=".8" fill="none" />
      </g>
      <path d="M-40 222Q120 206 260 218T440 212V280H-40Z" fill={P.ground} />
      <Birds x={110} y={110} c="#8a6a4a" />
    </>
  ),
  market: (P) => (
    <>
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <House x={84} y={198} w={50} h={30} P={P} />
      <House x={258} y={196} w={62} h={36} P={P} />
      <Palm x={200} y={196} s={0.95} P={P} dates />
      <Stall x={130} y={214} P={P} c1="#f6f2e8" c2="#1d7a57" scales />
      <Stall x={276} y={216} P={P} c1="#e8c47a" c2="#b25a3c" />
      <Bird x={210} y={216} s={0.8} />
    </>
  ),
  rain: (P) => (
    <>
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <House x={210} y={206} w={52} h={30} P={P} />
      <Palm x={110} y={214} s={1.1} P={P} />
      <Palm x={146} y={212} s={0.8} P={P} alt />
      <Palm x={318} y={214} s={1} P={P} alt />
      <ellipse cx="160" cy="222" rx="30" ry="4.5" fill="#b9cfc6" />
      <ellipse cx="282" cy="226" rx="22" ry="3.5" fill="#b9cfc6" />
      <Ripple x={160} y={222} d={0} w={10} />
      <Ripple x={282} y={226} d={1.2} w={8} />
      <Rain />
      <g fill="#9db4ac" opacity=".95">
        <path d="M60 34a16 16 0 0 1 14-20a22 22 0 0 1 40-6a18 18 0 0 1 28 12a14 14 0 0 1 2 18Z" />
        <path d="M200 26a16 16 0 0 1 14-20a22 22 0 0 1 40-6a18 18 0 0 1 28 12a14 14 0 0 1 2 18Z" />
      </g>
      <g fill="#b6c8c1">
        <path d="M124 40a12 12 0 0 1 10-15a17 17 0 0 1 30-4a13 13 0 0 1 21 9a10 10 0 0 1 2 13Z" />
        <path d="M290 46a12 12 0 0 1 10-15a17 17 0 0 1 30-4a13 13 0 0 1 21 9a10 10 0 0 1 2 13Z" />
      </g>
    </>
  ),
  garden: (P) => (
    <>
      <Sun x={96} y={50} r={13} c={P.sun} rays />
      <Uhud P={P} y={8} />
      <path d="M-40 200Q100 192 200 198T440 196V280H-40Z" fill="#dcebd9" />
      <Palm x={150} y={198} s={0.75} P={P} alt />
      <Palm x={256} y={198} s={0.7} P={P} />
      <Palm x={92} y={210} s={1.1} P={P} dates />
      <Palm x={318} y={212} s={1.05} P={P} alt dates />
      <path d="M-40 226Q80 210 190 220T440 214" stroke="#8fc2b8" stroke-width="7" fill="none" stroke-linecap="round" />
      <path d="M-40 226Q80 210 190 220T440 214" stroke="#bfe0d8" stroke-width="2" fill="none" stroke-dasharray="6 10" class="a-drift2" />
      <ellipse cx="206" cy="214" rx="22" ry="5" fill="#a8835a" />
      <g transform="translate(206 212)" class="a-breathe">
        <path d="M0 0V-22" stroke="#4d7d4b" stroke-width="2.4" stroke-linecap="round" />
        <path d="M0 -12Q-12 -14 -14 -24Q-2 -22 0 -12ZM0 -16Q12 -18 14 -28Q2 -26 0 -16ZM0 -22Q-6 -30 0 -38Q6 -30 0 -22Z" fill="#3d9b74" />
      </g>
      <Birds x={150} y={64} />
      <Sparkle x={232} y={176} s={0.7} d={-1} c="#f3c76a" />
    </>
  ),
  quran: (P) => (
    <>
      <rect x="-40" y="-300" width="480" height="600" fill="#0b3328" />
      <circle cx="140" cy="150" r="140" fill="#f3c76a" opacity=".06" class="a-glow" />
      <g>
        <rect x="236" y="34" width="96" height="104" rx="3" fill="#05211a" />
        <Moon x={300} y={70} r={13} />
        <circle cx="258" cy="56" r="1" fill="#fff7da" class="a-twinkle" />
        <circle cx="270" cy="102" r=".9" fill="#fff7da" class="a-twinkle" style="animation-delay:-1s" />
        <circle cx="318" cy="112" r="1.1" fill="#fff7da" class="a-twinkle" style="animation-delay:-2s" />
        <path d="M284 34v104" stroke="#0f3d30" stroke-width="3" />
        <rect x="230" y="28" width="108" height="8" fill="#0f3d30" />
        <rect x="230" y="136" width="108" height="8" fill="#0f3d30" />
      </g>
      <path d="M-40 196H440V300H-40Z" fill="#082a20" />
      <path d="M100 214L130 192H300L326 214Z" fill="#1a5a45" />
      <path d="M112 210L136 196H292L314 210" stroke="#2a7a5e" stroke-width="1.2" fill="none" stroke-dasharray="3 3" />
      <Lamp x={156} y={198} s={1.35} glow={1.4} />
      <Rahl x={236} y={202} s={1.25} P={P} />
    </>
  ),
  family: (P) => (
    <>
      <Sun x={84} y={150} r={16} c="#f4b06a" />
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <House x={186} y={208} w={88} h={50} P={P} lit />
      <House x={270} y={208} w={40} h={28} P={P} lit />
      <g transform="translate(124 212)">
        <Palm x={0} y={0} s={1.15} P={P} dates />
        <g class="a-sway" style="transform-origin:50% 0%">
          <path d="M14 -66V-26M30 -60V-26" stroke={P.ink} stroke-width="1" />
          <rect x="11" y="-27" width="22" height="4" rx="1.5" fill={P.door} />
        </g>
      </g>
      <Cat x={160} y={216} s={0.85} c="#8a7560" />
      <Lamp x={232} y={209} s={0.6} />
      <Palm x={340} y={214} s={0.9} P={P} alt />
    </>
  ),
  health: (P) => (
    <>
      <Uhud P={P} y={8} />
      <path d="M-40 200Q100 192 200 198T440 196V280H-40Z" fill="#e1eddd" />
      <Palm x={86} y={208} s={1} P={P} alt dates />
      <Tree x={318} y={206} s={0.95} P={P} c1="#8aa36f" c2="#748f5b" />
      <g fill="#3f4f2e">
        <ellipse cx="300" cy="166" rx="2.2" ry="3" />
        <ellipse cx="330" cy="160" rx="2.2" ry="3" />
        <ellipse cx="314" cy="150" rx="2.2" ry="3" />
      </g>
      <ellipse cx="204" cy="220" rx="78" ry="11" fill="#d9b88a" />
      <g transform="translate(160 216)">
        <path d="M-14 0V-26Q-14 -32 -8 -32H8Q14 -32 14 -26V0Z" fill="#e9a93a" opacity=".92" />
        <path d="M-14 -20H14V0H-14Z" fill="#d68e1f" opacity=".8" />
        <rect x="-10" y="-38" width="20" height="7" rx="2" fill="#c49b68" />
        <path d="M-6 -31v6q0 3 2 3t2-3" stroke="#f6c55a" stroke-width="2.4" fill="none" />
      </g>
      <g class="a-float">
        <g transform="translate(184 178)">
          <ellipse cx="0" cy="0" rx="4" ry="3" fill="#e0a72e" />
          <path d="M-1.5 -2.6v5.2M1.2 -2.8v5.6" stroke="#3d2c15" stroke-width="1" />
          <ellipse class="a-wing" cx="-1" cy="-4" rx="3" ry="2" fill="#fff" opacity=".8" />
        </g>
      </g>
      <g transform="translate(206 218)">
        <ellipse cx="0" cy="-4" rx="14" ry="5" fill="#a8743f" />
        <ellipse cx="0" cy="-5.5" rx="11" ry="3" fill="#2a2420" />
        <circle cx="-4" cy="-6" r=".9" fill="#4a4038" />
        <circle cx="3" cy="-5" r=".9" fill="#4a4038" />
      </g>
      <Plate x={246} y={218} s={0.95} />
      <g transform="translate(276 214)">
        <path d="M-5 0h10l-1-16h-8z" fill="#b8c47a" opacity=".9" />
        <rect x="-2" y="-20" width="4" height="4" fill="#8a6440" />
      </g>
    </>
  ),
  study: (P) => (
    <>
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Palm x={340} y={214} s={1.05} P={P} dates />
      <g transform="translate(126 204)">
        <rect x="-84" y="-56" width="176" height="56" fill={P.shade} opacity=".4" />
        {[0, 1, 2, 3, 4, 5, 6, 7, 8].map((i) => (
          <rect key={i} x={-80 + i * 20} y={-56} width="4.6" height="56" rx="1.5" fill={P.trunk} />
        ))}
        <rect x="-90" y="-66" width="188" height="12" rx="2" fill={P.thatch} />
        <rect x="-88" y="-8" width="184" height="8" fill={P.house2} />
      </g>
      <g transform="translate(244 216)">
        <path d="M-42 0L-34 -14H38L44 0Z" fill="#8a6440" />
        <path d="M-34 -14H38" stroke="#6e4c2e" stroke-width="2" />
      </g>
      <Scroll x={236} y={202} s={1.1} P={P} />
      <g transform="translate(272 202)">
        <path d="M-6 0Q-8 -8 -4 -10H4Q8 -8 6 0Z" fill="#2c2a26" />
        <path d="M2 -10L14 -30" stroke="#c9a77a" stroke-width="1.8" stroke-linecap="round" />
      </g>
      <Lamp x={200} y={202} s={0.6} glow={0.6} />
    </>
  ),
  road: (P) => (
    <>
      <Sun x={98} y={56} r={12} c={P.sun} />
      <Uhud P={P} y={4} />
      <Ground P={P} />
      <House x={186} y={196} w={22} h={13} P={P} door={false} />
      <House x={206} y={196} w={16} h={10} P={P} door={false} />
      <path d="M196 198Q186 206 204 212Q236 222 180 240H264Q262 224 226 214Q206 207 210 198Z" fill="#f8efdc" />
      <Palm x={140} y={206} s={0.85} P={P} alt />
      <Palm x={270} y={206} s={0.8} P={P} />
      <Palm x={86} y={220} s={1.2} P={P} dates />
      <Palm x={330} y={222} s={1.15} P={P} alt />
      <g transform="translate(286 228)">
        <path d="M-8 0q-2-7 5-9q9-1 11 5q1 4-3 4Z" fill="#a89a86" />
      </g>
      <Sparkle x={290} y={210} s={0.9} d={-0.3} />
      <Birds x={170} y={86} />
    </>
  ),
  moon: (P) => (
    <>
      <Stars seed={3} n={28} />
      <ellipse cx="200" cy="200" rx="260" ry="60" fill="#f3c76a" opacity=".08" />
      <Moon x={226} y={78} r={15} thin />
      <Uhud P={P} />
      <Ground P={P} />
      <Palm x={112} y={214} s={1.05} P={P} />
      <Palm x={140} y={212} s={0.74} P={P} alt />
      <Palm x={320} y={214} s={0.95} P={P} alt />
      <House x={232} y={207} w={40} h={22} P={P} lit />
    </>
  ),
  friday: (P) => (
    <>
      <g opacity=".5">
        <path d="M200 30L120 240H160Z" fill="#fff6d6" opacity=".5" />
        <path d="M200 30L230 240H270Z" fill="#fff6d6" opacity=".45" />
        <path d="M200 30L300 240H330Z" fill="#fff6d6" opacity=".35" />
      </g>
      <Sun x={200} y={30} r={14} c={P.sun} rays />
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Palm x={98} y={182} s={0.9} P={P} />
      <Palm x={306} y={182} s={0.86} P={P} alt />
      <Masjid x={200} y={210} s={1.06} P={P} minbar />
      <Palm x={52} y={218} s={1.05} P={P} alt dates />
      <Palm x={352} y={218} s={1} P={P} dates />
      <Birds x={140} y={80} c="#5f746b" />
      <Birds x={60} y={60} c="#5f746b" alt />
    </>
  ),
  sleep: (P) => (
    <>
      <Stars seed={21} n={60} />
      <Moon x={116} y={64} r={16} />
      <Uhud P={P} />
      <Ground P={P} />
      <House x={196} y={207} w={62} h={34} P={P} />
      <House x={256} y={208} w={32} h={20} P={P} />
      <Palm x={150} y={214} s={1.05} P={P} />
      <Palm x={322} y={214} s={0.95} P={P} alt />
      <Palm x={80} y={216} s={0.8} P={P} alt />
    </>
  ),
  sport: (P) => (
    <>
      <Sun x={96} y={52} r={13} c={P.sun} rays />
      <Uhud P={P} />
      <g class="a-walk" style="animation-duration:22s;animation-delay:-11s">
        <Camel x={196} y={196} s={0.34} c="#9c7651" />
        <Camel x={160} y={196} s={0.32} c="#9c7651" saddle="#a64b3a" />
      </g>
      <Ground P={P} />
      <Palm x={70} y={214} s={1} P={P} alt />
      <Target x={282} y={212} s={1} P={P} />
      <Arrow x={110} y={174} />
      <Arrow x={110} y={170} d={-1.8} />
      <g transform="translate(150 220) rotate(-10)">
        <path d="M-26 0Q0 -16 26 0" stroke="#7a5434" stroke-width="3" fill="none" stroke-linecap="round" />
        <path d="M-26 0H26" stroke={P.ink} stroke-width=".8" />
      </g>
    </>
  ),
  animals: (P) => (
    <>
      <Cloud y={60} s={0.9} delay={-26} />
      <Uhud P={P} y={6} />
      <Ground P={P} />
      <Palm x={78} y={212} s={1.05} P={P} dates />
      <Palm x={330} y={214} s={1} P={P} alt />
      <Camel x={300} y={212} s={0.82} />
      <Well x={158} y={212} s={0.85} P={P} />
      <rect x="182" y="204" width="46" height="10" rx="2" fill={P.house2} />
      <rect x="185" y="204" width="40" height="4" rx="1" fill="#8fc2b8" />
      <Bird x={196} y={204} s={0.7} />
      <Bird x={216} y={204} s={0.65} c="#7a8a6a" flip />
      <Cat x={240} y={218} s={0.85} c="#6b5a48" />
      <Birds x={130} y={72} />
    </>
  ),
};

/* ─────────────── Kun vaqti (namoz va taom vaqtlari) ─────────────── */

export const TOD_ORDER: Tod[] = ["fajr", "morning", "noon", "asr", "maghrib", "isha"];
export const TOD_NAMES: Record<Tod, string> = {
  fajr: "Bomdod",
  morning: "Tong",
  noon: "Peshin",
  asr: "Asr",
  maghrib: "Shom",
  isha: "Xufton",
};

/** O'z vaqti qat'iy bo'lgan sahnalar (tong, shom, tun, Qur'on, hilol, uyqu, yomg'ir, juma) — vaqtga qarab o'zgarmaydi */
const FIXED = new Set<SceneId>(["dawn", "dusk", "night", "quran", "moon", "sleep", "rain", "friday"]);
export const todAware = (id: SceneId) => !FIXED.has(id);

const nightish = (t?: Tod) => t === "fajr" || t === "maghrib" || t === "isha";

/** Osmon rangi (yo'q bo'lsa — sahnaning o'z osmoni) */
const TOD_SKY: Record<Tod, string | null> = {
  fajr: "linear-gradient(180deg,#0a2430 0%,#1d4454 52%,#8f7f80 84%,#c9997e 100%)",
  morning: "linear-gradient(180deg,#d8ebe4,#fdf4e2)",
  noon: null,
  asr: "linear-gradient(180deg,#f0d6a6,#fcf1de)",
  maghrib: "linear-gradient(180deg,#463a62 0%,#a5607a 42%,#ef9a68 76%,#f7c894 100%)",
  isha: "linear-gradient(180deg,#021c15,#0b3d2f)",
};

/**
 * Yorug'lik: rang × ko'paytuvchi + qo'shimcha (RGB).
 * Shu bilan yer, uylar, xurmolar va buyumlar o'sha vaqt nurida ko'rinadi;
 * chiroq alangasi, yoqilgan derazalar, quyosh, oy va yulduzlar o'zgarmaydi.
 */
const LIGHT: Record<Tod, number[] | null> = {
  fajr: [0.3, 0.4, 0.48, 8, 16, 24],
  morning: [1, 0.98, 0.93, 0, 0, 0],
  noon: null,
  asr: [1, 0.91, 0.78, 0, 0, 0],
  maghrib: [0.88, 0.66, 0.6, 16, 6, 10],
  isha: [0.16, 0.3, 0.26, 4, 12, 10],
};

const tintCache = new Map<string, string>();
function tinter(tod?: Tod): (c: string) => string {
  const L = tod && LIGHT[tod];
  if (!L) return (c) => c;
  return (c) => {
    const k = tod + c;
    const hit = tintCache.get(k);
    if (hit) return hit;
    let x = c.trim();
    if (!/^#([0-9a-f]{3}|[0-9a-f]{6})$/i.test(x)) return c;
    if (x.length === 4) x = "#" + x[1] + x[1] + x[2] + x[2] + x[3] + x[3];
    const n = parseInt(x.slice(1), 16);
    const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v, i) => Math.max(0, Math.min(255, Math.round(v * L[i] + L[i + 3]))));
    const out = "#" + ch.map((v) => v.toString(16).padStart(2, "0")).join("");
    tintCache.set(k, out);
    return out;
  };
}

/** Har vaqtning osmon qatlami: quyosh, oy, yulduzlar, bulutlar */
function SkyLayer({ tod }: { tod: Tod }) {
  switch (tod) {
    case "fajr":
      return (
        <>
          <ellipse cx="200" cy="200" rx="280" ry="84" fill="#f0b48c" opacity=".3" />
          <ellipse cx="200" cy="204" rx="160" ry="46" fill="#f7cf9f" opacity=".32" />
          <Stars seed={5} n={30} color="#e6f1ee" />
          <Sparkle x={116} y={96} s={1.15} c="#fff3c4" />
        </>
      );
    case "morning":
      return (
        <>
          <Sun x={158} y={104} r={14} c="#f7d27a" rays />
          <Cloud y={78} s={0.9} delay={-20} />
        </>
      );
    case "noon":
      return (
        <>
          <Sun x={304} y={70} r={14} c="#f7d27a" rays />
          <Cloud y={66} s={1.05} delay={-14} />
          <Cloud y={100} s={0.7} delay={-34} slow />
        </>
      );
    case "asr":
      return (
        <>
          <ellipse cx="260" cy="150" rx="210" ry="72" fill="#f6c27a" opacity=".22" />
          <Sun x={254} y={108} r={16} c="#f3b25a" />
          <Cloud y={86} s={0.85} c="#fbe6c6" delay={-24} slow />
        </>
      );
    case "maghrib":
      return (
        <>
          <ellipse cx="200" cy="170" rx="260" ry="70" fill="#f7a66b" opacity=".35" />
          <Sun x={200} y={142} r={22} c="#f28c4e" />
          <Cloud y={90} s={1.1} c="#f1a08a" delay={-10} slow />
          <Cloud y={66} s={0.7} c="#e48f8e" delay={-30} />
        </>
      );
    case "isha":
      return (
        <>
          <Stars />
          <Moon x={300} y={82} r={15} />
        </>
      );
  }
}

/** Kechki va tonggi vaqtlarda qo'shiladigan chiroqlar */
const NIGHT_EXTRA: Partial<Record<SceneId, () => El>> = {
  masjid: () => (
    <>
      <HangLamp x={148} y={162} />
      <HangLamp x={204} y={162} len={9} d={-0.6} />
      <HangLamp x={260} y={162} d={-1.2} />
    </>
  ),
  meal: () => <Lamp x={306} y={220} s={0.74} glow={1.8} />,
  drink: () => <Lamp x={276} y={218} s={0.62} glow={1.3} />,
  water: () => <Lamp x={292} y={216} s={0.6} glow={1.2} />,
  clothing: () => <Lamp x={330} y={214} s={0.55} glow={1.1} />,
  market: () => <Lamp x={156} y={186} s={0.5} glow={1.1} />,
  health: () => <Lamp x={124} y={218} s={0.6} glow={1.3} />,
};

type Opt = { t: (c: string) => string; drop: Set<unknown>; lit: boolean };
const LIGHTS = new Set<unknown>([Sun, Moon, Stars, Sparkle]);
const KEEP = /\b(a-glow|a-flicker|a-twinkle|lit)\b/;

/**
 * Sahna daraxtini "pishirish": komponentlarni ochib, har bir rangni vaqt nuriga moslash.
 * Osmondagi eski quyosh/oy/bulutlar olib tashlanadi — ularning o'rniga vaqt qatlami chiziladi.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function bake(n: any, o: Opt): any {
  if (n == null || typeof n !== "object") return n;
  if (Array.isArray(n)) return n.map((c) => bake(c, o));
  const type = n.type;
  if (typeof type === "function") {
    if (o.drop.has(type)) return null;
    if (LIGHTS.has(type)) return n;
    const props = type === House && o.lit ? { ...n.props, lit: true } : n.props;
    const out = bake(type(props), o);
    return n.key != null && out && typeof out === "object" && !Array.isArray(out) ? h(out.type, { ...out.props, key: n.key }) : out;
  }
  const p = n.props || {};
  const np: Record<string, unknown> = { ...p };
  if (!(typeof p.class === "string" && KEEP.test(p.class))) {
    if (typeof p.fill === "string") np.fill = o.t(p.fill);
    if (typeof p.stroke === "string") np.stroke = o.t(p.stroke);
  }
  if (p.children !== undefined) np.children = bake(p.children, o);
  if (n.key != null) np.key = n.key;
  return h(type, np);
}

/** Qorong'i sahna (matn oq bo'ladi) */
export const isDarkScene = (id: SceneId, tod?: Tod) => (tod && todAware(id) ? tod === "fajr" || tod === "isha" : SCENES[id].dark);

/**
 * Sahna. `top` — yuqoridan qo'shimcha osmon (baland bloklar uchun; manfiy bo'lsa — osmon qisqaradi).
 * `still` — animatsiyasiz (ro'yxatdagi kichik rasmlar uchun).
 * `tod` — kun vaqti: namoz yoki taom vaqtiga qarab osmon, yorug'lik va chiroqlar o'zgaradi.
 */
export function Scene({ id, top = 0, still, tod, class: cls = "", label }: { id: SceneId; top?: number; still?: boolean; tod?: Tod; class?: string; label?: string }) {
  const m = SCENES[id] || SCENES.day;
  const T = tod && todAware(id) ? tod : undefined;
  const content = useMemo(() => {
    const P0 = PAL[id] || FRESH;
    const build = BUILD[id] || BUILD.day;
    if (!T) return build(P0);
    const night = nightish(T);
    const P = night ? { ...P0, win: "#f3c76a" } : P0;
    const drop = new Set<unknown>([Sun, Moon, Stars, Cloud]);
    if (T === "fajr" || T === "isha") drop.add(Birds);
    const extra = night ? NIGHT_EXTRA[id] : undefined;
    return (
      <>
        <SkyLayer tod={T} />
        {bake(
          <>
            {build(P)}
            {extra && extra()}
          </>,
          { t: tinter(T), drop, lit: night },
        )}
      </>
    );
  }, [id, T]);
  const sky = (T && TOD_SKY[T]) || `linear-gradient(180deg,${m.sky[0]},${m.sky[1]})`;
  return (
    <div class={`scene ${still ? "still" : ""} ${cls}`} style={`background:${sky}`} role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : "true"}>
      <svg viewBox={still ? "90 64 220 176" : `0 ${-top} 400 ${240 + top}`} preserveAspectRatio={still ? "xMidYMid slice" : "xMidYMax slice"}>
        {content}
      </svg>
    </div>
  );
}

/* Hadis lavhalari (src/art) ham shu bo'laklardan foydalanadi */
export type { Pal };
export { WARM, FRESH, DUSK, DARK, rng, Stars, Sun, Moon, Cloud, Birds, Uhud, Ground, Palm, House, Masjid, Lamp, HangLamp, Jug, Plate, Bowl, Cup, Well, Camel, Cat, Bird, Garment, Sparkle, Scroll, Rahl, Rain, Ripple, Tree, Target, Arrow, Stall };
