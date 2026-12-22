/** Tasbeh: zikr aytilayotganda donalar barmoq bilan bittalab o'giriladi */
import { useEffect, useRef, useState } from "preact/hooks";
import { byId } from "../data/index";
import type { Sunnah } from "../data/types";
import { dkey, today } from "../lib/dates";
import { sidOf } from "../lib/planner";
import { addTasbih, getState, setState, toggleDone, useStore } from "../lib/store";
import { LiveArt, posterUrl } from "../live";
import { allowTurn } from "../live/turn";
import { Icon } from "../ui/icons";
import { celebrate, emit, haptic, useBus } from "../ui/kit";
import { click, wake } from "./click";
import { STONES, tasbih, type Beads, type Stone } from "./gl";

export function Counter() {
  const [sid, setSid] = useState<string | null>(null);
  useBus("counter", (v) => {
    wake();
    void allowTurn();
    setSid(v as string);
  });
  if (!sid || !byId[sid]) return null;
  return <CounterView s={byId[sid]} onClose={() => (setSid(null), emit("counter-off", sid))} />;
}

const STAGE_TEXT: Record<string, string[]> = {
  "namozdan-keyingi-zikr": ["Subhanalloh", "Alhamdulillah", "Allohu akbar", "La ilaha illalloh..."],
  "fotima-tasbehi": ["Subhanalloh", "Alhamdulillah", "Allohu akbar"],
};

function CounterView({ s, onClose }: { s: Sunnah; onClose: () => void }) {
  const stages = s.count?.length ? s.count : [s.dua?.n || 33];
  const [pos, setPos] = useState({ stage: 0, n: 0 });
  const [gl, setGl] = useState(true);
  const [learned, setLearned] = useState(false);
  const { translit, motion, stone, beadSound } = useStore((x) => x.settings);
  const cv = useRef<HTMLCanvasElement>(null);
  const beads = useRef<Beads | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const pad = useRef<HTMLDivElement>(null);
  const live = useRef({ pos, stone, beadSound });
  live.current = { pos, stone, beadSound };
  const { stage, n } = pos;
  const finished = stage >= stages.length;
  const target = stages[Math.min(stage, stages.length - 1)];
  const total = stages.reduce((a, b) => a + b, 0);
  const doneBefore = stages.slice(0, stage).reduce((a, b) => a + b, 0);
  const dk = dkey(today());
  const doneToday = useStore((x) => Object.keys(x.done[dk] || {}).some((k) => sidOf(k) === s.id));

  /** Dona joyiga tushgan zahoti sanaladi */
  const count = () => {
    const p = live.current.pos;
    if (p.stage >= stages.length) return;
    addTasbih(s.id);
    const nn = p.n + 1;
    const next = nn >= stages[p.stage] ? { stage: p.stage + 1, n: p.stage + 1 >= stages.length ? nn : 0 } : { stage: p.stage, n: nn };
    haptic(nn >= stages[p.stage] ? [20, 60, 30] : 9);
    live.current.pos = next;
    setPos(next);
    setLearned(true);
  };

  useEffect(() => {
    if (!cv.current) return;
    const b = tasbih(cv.current, {
      stone,
      env: posterUrl(s.id),
      box: () => {
        const p = pad.current;
        return p ? { top: p.offsetTop, bottom: p.offsetTop + p.offsetHeight } : null;
      },
      calm: !motion,
      onClick: (imam) => {
        if (live.current.beadSound) click(live.current.stone, imam);
        if (!imam) count();
      },
    });
    beads.current = b;
    if (!b) setGl(false);
    return () => {
      beads.current = null;
      b?.destroy();
    };
  }, [s.id]);
  useEffect(() => beads.current?.stone(stone), [stone]);

  const tap = () => {
    wake();
    if (live.current.pos.stage >= stages.length) return;
    if (beads.current) beads.current.pull();
    else count();
  };
  useEffect(() => {
    ref.current?.focus();
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if ((e.key === " " || e.key === "Enter") && !(e.target as HTMLElement).closest("button")) {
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
  }, []);

  // barmoq bilan donani pastga tortish
  const drag = useRef<{ id: number; y: number; x: number; far: number } | null>(null);
  const down = (e: PointerEvent) => {
    if (drag.current || e.button) return;
    wake();
    drag.current = { id: e.pointerId, x: e.clientX, y: e.clientY, far: 0 };
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
  };
  const move = (e: PointerEvent) => {
    const d = drag.current;
    if (!d || d.id !== e.pointerId || finished) return;
    const y = e.clientY - d.y;
    d.far = Math.max(d.far, Math.abs(y), Math.abs(e.clientX - d.x));
    if (d.far > 7) beads.current?.drag(Math.max(0, y) / 92);
  };
  const up = (e: PointerEvent) => {
    const d = drag.current;
    if (!d || d.id !== e.pointerId) return;
    drag.current = null;
    if (finished) return;
    if (d.far <= 7 && e.type === "pointerup") tap();
    else if (!beads.current) count();
    else beads.current.release();
  };

  const label = STAGE_TEXT[s.id]?.[Math.min(stage, stages.length - 1)];
  const long = (t: string, m: number) => (t.length > m ? t.slice(0, m).replace(/\s+\S*$/, "") + "…" : t);
  const mark = () => {
    toggleDone(dk, `x:${s.id}`, true);
    onClose();
    celebrate(s.id);
  };

  return (
    <div class={`counter ${gl ? "beads" : ""}`} role="dialog" aria-modal="true" aria-label={`${s.title} — tasbeh`} data-esc tabIndex={-1} ref={ref}>
      <LiveArt k={s.id} class="dk" still eager />
      <canvas class="beads-cv" ref={cv} aria-hidden="true" />
      <div class="row">
        <button class="icon-btn glass" onClick={onClose} aria-label="Yopish">
          <Icon n="x" s={20} />
        </button>
        <div class="grow center">
          <div class="counter-t">{s.title}</div>
        </div>
        <button
          class="icon-btn glass"
          onClick={() => {
            live.current.pos = { stage: 0, n: 0 };
            setPos({ stage: 0, n: 0 });
          }}
          aria-label="Qaytadan"
        >
          <Icon n="refresh" s={20} />
        </button>
      </div>
      {s.dua && (
        <div class="counter-dua">
          <p class="ar" lang="ar">{long(s.dua.ar, 120)}</p>
          {translit && <p class="small">{long(s.dua.tr, 110)}</p>}
        </div>
      )}
      <div class="counter-pad" ref={pad} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
        <div class="counter-n" aria-live="polite">
          {finished ? (
            <>
              <Icon n="check" s={52} w={2.4} />
              <span>Barakalla!</span>
            </>
          ) : (
            <>
              <b key={n} class="bump">
                {n}
              </b>
              <span>{target} tadan</span>
            </>
          )}
        </div>
      </div>
      <div class="counter-b">
        {label && !finished && <p class="counter-l">{label}</p>}
        {stages.length > 1 && (
          <div class="counter-dots" aria-hidden="true">
            {stages.map((_, i) => (
              <i key={i} class={i < stage ? "past" : i === stage ? "now" : ""} />
            ))}
          </div>
        )}
        {finished ? (
          <>
            <p class="small">{total} marta aytildi. Alloh qabul qilsin.</p>
            {!doneToday && (
              <button class="btn" style="margin:12px auto 0" onClick={mark}>
                <Icon n="check" s={18} w={2.4} /> Bajarildi deb belgilash
              </button>
            )}
          </>
        ) : (
          <p class="small">{!learned && gl ? "Donani barmoq bilan pastga torting yoki bosing" : stages.length > 1 ? `Jami ${doneBefore + n}/${total}` : "\u00a0"}</p>
        )}
        {gl && (
          <div class="stones" role="radiogroup" aria-label="Tasbeh toshi">
            {STONES.map((q) => (
              <button
                key={q.id}
                role="radio"
                aria-checked={q.id === stone}
                aria-label={q.name}
                title={q.name}
                class={q.id === stone ? "on" : ""}
                onClick={() => {
                  setState((x) => {
                    x.settings.stone = q.id as Stone;
                  });
                  if (getState().settings.beadSound) click(q.id);
                }}
              >
                <i style={`background:${q.css}`} />
              </button>
            ))}
            <span />
            <button
              class="snd"
              aria-pressed={beadSound}
              aria-label={beadSound ? "Dona ovozini o'chirish" : "Dona ovozini yoqish"}
              onClick={() =>
                setState((x) => {
                  x.settings.beadSound = !beadSound;
                })
              }
            >
              <Icon n={beadSound ? "volume" : "volume-off"} s={18} />
            </button>
          </div>
        )}
        <p class="tiny">Rasululloh (s.a.v.) tasbehni o'ng qo'l barmoqlarida sanaganlar (Abu Dovud, 1502)</p>
      </div>
    </div>
  );
}
