/** «Bir kun»: bir mo'min yoki mo'minaning kunini o'z qo'li bilan yashab ko'rish */
import { useCallback, useEffect, useMemo, useRef, useState } from "preact/hooks";
import "./play.css";
import { byId } from "../data/index";
import { useAmbience } from "../lib/ambience";
import { addDays, dkey, today } from "../lib/dates";
import { templateDay, timesFor } from "../lib/planner";
import { fmt, toMin } from "../lib/prayer";
import { back, go } from "../lib/router";
import { getState, savePlan, setState, uid, useStore, type State } from "../lib/store";
import { LiveArt } from "../live";
import type { View } from "../live/engine";
import { HadithBlock } from "../screens/SunnahView";
import { Icon } from "../ui/icons";
import { Sheet, toast } from "../ui/kit";
import { SoundButton } from "../ui/sound";
import { ActView, itemUrl, type Kit } from "./acts";
import { Fx } from "./fx";
import { Scene } from "./scene";
import { route, type Bag, type Ctx, type Step } from "./story";

const LIFE = ["ish", "oqish", "uy"] as const;
const LIFE_NAME: [string, string, string][] = [
  ["Ish", "briefcase", "Do'kondagi halol savdo"],
  ["O'qish", "book", "Ilm yo'li va diqqat"],
  ["Uy", "home", "Uy yumushi va beshik"],
];

export const ctxOf = (st: State): Ctx => ({ g: st.profile.gender, life: st.kun.bag.life ?? LIFE.indexOf(st.profile.life), bag: st.kun.bag });

/** Har bir sahnaning soati: shahar vaqti bilan, orqaga ketmaydi */
export function clocks(steps: Step[], st: State): number[] {
  const t = timesFor(today(), st);
  const sl = toMin(st.profile.sleep);
  const s = sl < 12 * 60 ? sl + 1440 : sl;
  let m = 0;
  return steps.map((x) => (m = Math.max(m + 2, Math.round(x.clock(t, toMin(st.profile.wake), s)))));
}
const hhmm = (m: number) => fmt(((m % 1440) + 1440) % 1440);

export function Play() {
  const at = useStore((s) => s.kun.at);
  const [run, setRun] = useState(false);
  if (at === "yakun") return <End />;
  if (!at || !run) return <Intro at={at} onGo={() => setRun(true)} />;
  return <Runner />;
}

/* ─────────── Kirish ─────────── */

function Intro({ at, onGo }: { at: string; onGo: () => void }) {
  const st = useStore((s) => s);
  const c = ctxOf(st);
  const [life, setLife] = useState(Math.max(0, c.life));
  const steps = route(c);
  const i = steps.findIndex((s) => s.id === at);
  const cont = i > 0 || (i === 0 && st.kun.links.length > 0);
  // o'yin o'rtasida (masalan, mushafdan) qaytilsa — to'g'ri o'sha sahnaga
  useEffect(() => {
    if (cont) onGo();
  }, []);
  useAmbience("night");
  if (cont) return <div class="kun" />;
  const he = c.g === "m";
  return (
    <div class="kun">
      <LiveArt k="uygonish-duosi" full tall eager fps={40} />
      <div class="kun-shade deep" />
      <div class="kun-top">
        <button class="icon-btn glass" onClick={() => back()} aria-label="Orqaga">
          <Icon n="x" s={20} />
        </button>
        <span class="grow" />
        <SoundButton />
      </div>
      <div class="kun-ui intro">
        <h1>{he ? "Bir mo'minning kuni" : "Bir mo'minaning kuni"}</h1>
        <p class="kun-say">Uyg'onishdan uxlashgacha {steps.length} ta sahna. Hamma ishni o'z qo'lingiz bilan bajarasiz va har bir qaroringiz kunning davomiga ta'sir qiladi.</p>
        <p class="kun-ask">Kunduzi nima bilan bandsiz?</p>
        <div class="life" role="radiogroup" aria-label="Kunduzgi mashg'ulot">
          {LIFE_NAME.map(([n, ic, sub], j) => (
            <button key={n} role="radio" aria-checked={life === j} class={life === j ? "on" : ""} onClick={() => setLife(j)}>
              <Icon n={ic} s={22} />
              <b>{n}</b>
              <small>{sub}</small>
            </button>
          ))}
        </div>
        <button
          class="btn block light"
          onClick={() => {
            setState((s) => {
              s.kun = { ...s.kun, at: "uygonish", bag: { life }, links: [] };
            });
            onGo();
          }}
        >
          Kunni boshlash
        </button>
        <p class="kun-foot">Istalgan sahnada to'xtab, keyin davom ettirsangiz bo'ladi.</p>
      </div>
    </div>
  );
}

/* ─────────── Kun ─────────── */

function Clock({ m }: { m: number }) {
  const [v, setV] = useState(m);
  const from = useRef(m);
  useEffect(() => {
    const a = from.current;
    if (a === m) return;
    let raf = 0;
    const t0 = performance.now();
    const f = (now: number) => {
      const q = Math.min(1, (now - t0) / 1300);
      const e = 1 - (1 - q) ** 3;
      from.current = a + (m - a) * e;
      setV(Math.round(from.current));
      if (q < 1) raf = requestAnimationFrame(f);
    };
    raf = requestAnimationFrame(f);
    return () => cancelAnimationFrame(raf);
  }, [m]);
  return <>{hhmm(v)}</>;
}

function Runner() {
  const st = useStore((s) => s);
  const c = ctxOf(st);
  const steps = useMemo(() => route(c), [c.g, c.life]);
  const times = useMemo(() => clocks(steps, st), [steps]);
  const i = Math.max(0, steps.findIndex((s) => s.id === st.kun.at));
  const step = steps[i];
  const root = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const sc = useRef<Scene | null>(null);
  const fx = useRef<Fx | null>(null);
  const [ready, setReady] = useState("");
  const [phase, setPhase] = useState<"title" | "act" | "link">("title");
  const [ai, setAi] = useState(0);
  const [link, setLink] = useState("");
  const [note, setNote] = useState<{ t: string; ok: boolean; id: number } | null>(null);
  const [had, setHad] = useState(false);
  const [map, setMap] = useState(false);
  /** sahnadan olingan buyumlar soni (jonli chizib bo'lmaydigan qurilmada surat almashadi) */
  const [gone, setGone] = useState({ id: step.id, n: step.bare?.[0] ?? 0 });
  const bare = gone.id === step.id ? gone.n : (step.bare?.[0] ?? 0);
  /** shu sahnaning ishlari boshida qotiriladi: suv yoki xurmo o'zgarsa ham sahna almashib qolmaydi */
  const acts = useMemo(() => (typeof step.acts === "function" ? step.acts(ctxOf(getState())) : step.acts), [step]);
  useAmbience(step.amb[0], step.amb[1]);

  useEffect(() => {
    const s = new Scene(root.current!);
    const f = new Fx(cv.current!);
    s.after = (now, dt) => f.frame(now, dt);
    sc.current = s;
    fx.current = f;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      s.stop();
      document.body.style.overflow = prev;
    };
  }, []);

  // yangi sahna: avval nomi va soati, sahna ko'ringach — ish
  useEffect(() => {
    setPhase("title");
    setAi(0);
    setNote(null);
    const s = sc.current!;
    s.zoom = 1;
    s.takeable(step.bare);
    s.onBare = (n) => setGone({ id: step.id, n });
    s.tint(step.grade, true);
    const t = setTimeout(() => setPhase((p) => (p === "title" ? "act" : p)), 2300);
    return () => clearTimeout(t);
  }, [step]);
  useEffect(() => {
    if (!note) return;
    const t = setTimeout(() => setNote(null), 2600 + note.t.length * 45);
    return () => clearTimeout(t);
  }, [note]);
  useEffect(() => {
    // sahna yuklanmay qolsa ham o'yin to'xtamasin
    const t = setTimeout(() => setReady(step.k), 6000);
    return () => clearTimeout(t);
  }, [step.k]);

  const onView = useCallback(
    (v: View | null, eng: Scene["eng"]) => {
      const s = sc.current;
      if (!s) return;
      s.attach(v, eng);
      s.tint(step.grade, true);
      // g'azab olovi va tun chirog'i o'zicha o'chib-yonmasin
      if (v && eng && v.m.fl.length) eng.setLamps(v, !step.dark, true);
      setReady(step.k);
    },
    [step],
  );
  // sahnadan chiqqanda chiroqlar asl holiga qaytsin
  useEffect(
    () => () => {
      const s = sc.current;
      const { v, eng } = s || {};
      if (v && eng) setTimeout(() => sc.current?.v?.id !== v.id && eng.freeLamps(v.id), 1600);
    },
    [step],
  );

  const leave = () => {
    const nx = steps[i + 1];
    setState((s) => {
      s.kun = { ...s.kun, at: nx ? nx.id : "yakun", runs: s.kun.runs + (nx ? 0 : 1), links: link ? [...s.kun.links.filter((x) => x[0] !== step.id), [step.id, link]] : s.kun.links };
    });
    setLink("");
  };
  const over = () => {
    const l = step.link?.(ctxOf(getState()));
    if (l) {
      setLink(l);
      setPhase("link");
    } else leave();
  };
  const busy = useRef("");
  const kit: Kit = {
    sc: sc.current!,
    fx: fx.current!,
    k: step.k,
    c,
    set: (b: Bag) =>
      setState((s) => {
        s.kun = { ...s.kun, bag: { ...s.kun.bag, ...b } };
      }),
    note: (t, ok = true) => setNote({ t, ok, id: Date.now() }),
    next: (wait = 0) => {
      const key = `${step.id}:${ai}`;
      if (busy.current === key) return;
      busy.current = key;
      setTimeout(() => {
        if (busy.current !== key) return;
        busy.current = "";
        if (ai + 1 < acts.length) setAi(ai + 1);
        else over();
      }, wait);
    },
  };

  const m = times[i];
  const night = m < times[0] + 60 || m > timesFor(today(), st).maghrib + 20;
  const title = phase === "title" || ready !== step.k;
  return (
    <div class="kun" ref={root} style={`--dim:${step.dark ? 0.42 : step.grade ? Math.min(1, 0.36 + 0.9 * step.grade[1]).toFixed(2) : 1}`}>
      <LiveArt k={step.k} bare={bare} full tall eager fps={60} onView={onView} />
      <canvas class="kun-fx" ref={cv} aria-hidden="true" />
      <div class="kun-shade" />

      <div class="kun-top">
        <button class="icon-btn glass" onClick={() => go("bugun")} aria-label="Bugun sahifasiga qaytish">
          <Icon n="x" s={20} />
        </button>
        <button class="kun-time" onClick={() => setMap(true)} aria-label="Kun yo'li">
          <b>
            <Clock m={m} />
          </b>
          <span>{step.title}</span>
        </button>
        <button class="icon-btn glass" onClick={() => setHad(true)} aria-label="Shu sahnaning hadisi" title="Hadisi">
          <Icon n="quote" s={19} />
        </button>
        <SoundButton />
        <div class="kun-path" aria-hidden="true">
          <i style={`width:${(i / (steps.length - 1)) * 100}%`} />
          <b class={night ? "moon" : ""} style={`left:${(i / (steps.length - 1)) * 100}%`} />
        </div>
      </div>

      {title && (
        <div class="kun-title" key={step.id}>
          <p>
            <Clock m={m} />
          </p>
          <h2>{step.title}</h2>
        </div>
      )}
      {!title && phase === "act" && sc.current && (
        <div class="kun-ui" key={`${step.id}:${ai}`}>
          <ActView a={acts[Math.min(ai, acts.length - 1)]} q={kit} />
        </div>
      )}
      {phase === "link" && (
        <div class="kun-ui">
          <div class="kun-link-card">
            <i class="chain" aria-hidden="true" />
            <p>{link}</p>
          </div>
          <button class="btn block light" onClick={leave}>
            Davom etish
          </button>
        </div>
      )}
      {note && (
        <p class={`kun-note ${note.ok ? "ok" : "no"}`} key={note.id} role="status">
          <Icon n={note.ok ? "check" : "info"} s={19} w={note.ok ? 2.6 : 2} />
          <span>{note.t}</span>
        </p>
      )}

      {had && (
        <Sheet title={byId[step.sid].title} icon="quote" onClose={() => setHad(false)}>
          <HadithBlock h={step.h ? byId[step.sid].more![step.h - 1] : byId[step.sid].hadith} sid={step.sid} />
        </Sheet>
      )}
      {map && (
        <DayMap
          steps={steps}
          times={times}
          at={i}
          onClose={() => setMap(false)}
          onPick={(id) => {
            busy.current = "";
            setLink("");
            setState((s) => {
              s.kun = { ...s.kun, at: id };
            });
            setMap(false);
          }}
          onSkip={() => {
            setMap(false);
            busy.current = "";
            leave();
          }}
          onRestart={() => {
            setMap(false);
            busy.current = "";
            setState((s) => {
              s.kun = { ...s.kun, at: "uygonish", bag: { life: s.kun.bag.life }, links: [] };
            });
          }}
        />
      )}
    </div>
  );
}

/** Kun yo'li: o'tgan sahnalarga qaytish, hozirgisini o'tkazib yuborish */
function DayMap({ steps, times, at, onClose, onPick, onSkip, onRestart }: { steps: Step[]; times: number[]; at: number; onClose: () => void; onPick: (id: string) => void; onSkip: () => void; onRestart: () => void }) {
  return (
    <Sheet title="Kun yo'li" icon="sunrise" onClose={onClose}>
      <ol class="daymap">
        {steps.map((s, i) => (
          <li key={s.id} class={i < at ? "past" : i === at ? "now" : ""}>
            <button disabled={i >= at} onClick={() => onPick(s.id)}>
              <span class="num">{hhmm(times[i])}</span>
              <i />
              <b>{s.title}</b>
              {i < at && <Icon n="repeat" s={16} />}
            </button>
          </li>
        ))}
      </ol>
      <div class="row" style="gap:10px;margin-top:16px">
        <button class="btn line sm grow" onClick={onRestart}>
          Boshidan
        </button>
        <button class="btn ghost sm grow" onClick={onSkip}>
          Bu sahnani o'tkazish
        </button>
      </div>
    </Sheet>
  );
}

/* ─────────── Yakun ─────────── */

function End() {
  const st = useStore((s) => s);
  const c = ctxOf(st);
  const steps = useMemo(() => route(c), []);
  const times = useMemo(() => clocks(steps, st), []);
  const [pick, setPick] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);
  useAmbience("sleep");
  const tom = dkey(addDays(today(), 1));
  const inPlan = new Set((st.plans[tom] || templateDay(st)).flatMap((x) => x.sunnahs));
  const cand = steps.filter((s, i) => !inPlan.has(s.sid) && steps.findIndex((x) => x.sid === s.sid) === i);
  const add = () => {
    const now = getState();
    const items = now.plans[tom]?.length ? [...now.plans[tom]] : templateDay(now);
    for (const sid of pick) {
      const i = steps.findIndex((s) => s.sid === sid);
      items.push({ id: uid(), act: "", time: hhmm(Math.min(times[i], 1439)), sunnahs: [sid], note: byId[sid].title });
    }
    savePlan(
      tom,
      items.sort((a, b) => a.time.localeCompare(b.time)),
    );
    setSaved(true);
    toast("Ertangi rejaga qo'shildi");
  };
  const fresh = () => {
    setState((s) => {
      s.kun = { ...s.kun, at: "", bag: {}, links: [] };
    });
  };
  const by = Object.fromEntries(steps.map((s, i) => [s.id, [s, times[i]] as const]));
  return (
    <div class="kun end">
      <LiveArt k="yotish-sunnati" full tall eager fps={30} />
      <div class="kun-shade deep" />
      <div class="kun-scroll">
        <div class="kun-end">
          <h1>Kun yakunlandi</h1>
          <p class="kun-say">Xayrli tun. Bugun {steps.length} ta sahnada yurdingiz{st.kun.links.length > 0 ? ": bir ish ikkinchisiga yo'l ochdi" : ""}.</p>

          {st.kun.links.length > 0 && (
            <ol class="chainlist">
              {st.kun.links.map(([id, t]) => {
                const s = by[id];
                return s ? (
                  <li key={id}>
                    <div class="photo">
                      <LiveArt k={s[0].k} still />
                    </div>
                    <div>
                      <span class="num">{hhmm(s[1])}</span>
                      <p>{t}</p>
                    </div>
                  </li>
                ) : null;
              })}
            </ol>
          )}

          <h2>Ertaga qaysi birini haqiqatda qilasiz?</h2>
          <p class="kun-foot left">Uchtagacha tanlang. Oz bo'lsin, lekin davomli.</p>
          <div class="picks">
            {cand.map((s) => {
              const on = pick.includes(s.sid);
              return (
                <button key={s.sid} class={on ? "on" : ""} aria-pressed={on} disabled={saved || (!on && pick.length >= 3)} onClick={() => setPick(on ? pick.filter((x) => x !== s.sid) : [...pick, s.sid])}>
                  {on && <Icon n="check" s={15} w={2.8} />}
                  {byId[s.sid].title}
                </button>
              );
            })}
          </div>
          <button class="btn block light" disabled={!pick.length && !saved} onClick={() => (saved ? go(`reja-${tom}`) : add())}>
            {saved ? "Ertangi rejani ko'rish" : "Ertangi rejaga qo'shish"}
          </button>
          <div class="row" style="gap:10px;margin-top:10px">
            <button class="btn glassy grow" onClick={fresh}>
              Yana bir kun
            </button>
            <button class="btn glassy grow" onClick={() => go("bugun")}>
              Yopish
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export { itemUrl };
