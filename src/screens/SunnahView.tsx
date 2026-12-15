import { useEffect, useState } from "preact/hooks";
import { PRAYER_SUNNAHS } from "../data/activities";
import { byId, GRADE_HINT, GRADE_NAMES, LIBRARY_BOOKS, refLabel, SUNNAHS } from "../data/index";
import { catById, SCENES } from "../data/meta";
import type { Hadith, Ref, SceneId, Sunnah, Tod } from "../data/types";
import { addDays, dkey, fmtDate, today, WEEKDAYS_SHORT } from "../lib/dates";
import { sectionOf } from "../lib/hadith-api";
import { useAmbience } from "../lib/ambience";
import { sidOf, todNow } from "../lib/planner";
import { back } from "../lib/router";
import { getState, savePlan, toggleDone, toggleFav, uid, useStore, type State } from "../lib/store";
import { isDarkScene, Scene, TOD_NAMES, todAware } from "../scenes";
import { Icon } from "../ui/icons";
import { celebrate, ChipRow, copyText, Empty, openCounter, shareText, Sheet, toast } from "../ui/kit";
import { SoundButton } from "../ui/sound";
import { SunnahCard } from "./Library";
import { HadithArt } from "../art";

export function refLink([b, n]: Ref) {
  if (n == null || !LIBRARY_BOOKS.includes(b)) return null;
  const num = typeof n === "number" ? n : parseInt(String(n), 10);
  if (!num) return null;
  const sec = sectionOf(b, num);
  return sec ? `#kitob-${b}-${sec}-h${num}` : null;
}

export function HadithBlock({ h, title, art }: { h: Hadith; title?: string; art?: string }) {
  const [hint, setHint] = useState(false);
  return (
    <div class={`hadith ${art ? "has-art" : ""}`}>
      {art && <HadithArt k={art} />}
      <span class="quote-mark">“</span>
      {title && (
        <div class="caps" style="color:var(--primary);margin-bottom:8px">
          {title}
        </div>
      )}
      <p class="ar" lang="ar">
        {h.ar}
      </p>
      <p class="uz">{h.uz}</p>
      {h.by && <p class="by">— {h.by}</p>}
      <div class="refs">
        {h.refs.map((r, i) => {
          const link = refLink(r);
          return link ? (
            <a key={i} class="tag" href={link} title="Kutubxonada asl matnini ochish">
              <Icon n="book" s={12} /> {refLabel(r)}
            </a>
          ) : (
            <span key={i} class="tag">
              {refLabel(r)}
            </span>
          );
        })}
        <button class="tag gold" onClick={() => setHint(!hint)} aria-expanded={hint}>
          <Icon n="info" s={12} /> {GRADE_NAMES[h.g]}
        </button>
      </div>
      {hint && <p class="small muted" style="margin-top:8px">{GRADE_HINT[h.g]}</p>}
    </div>
  );
}

type Chip = [Tod, string, string];
/** Namoz sunnatlari sahnasini har namoz vaqtida ko'rish */
const PRAYER_CHIPS: Chip[] = [
  ["fajr", "Bomdod", "sunrise"],
  ["noon", "Peshin", "sun"],
  ["asr", "Asr", "sun-low"],
  ["maghrib", "Shom", "sunset"],
  ["isha", "Xufton", "moon"],
];
/** Taom sunnatlari sahnasini har ovqat vaqtida ko'rish */
const MEAL_CHIPS: Chip[] = [
  ["fajr", "Saharlik", "stars"],
  ["morning", "Nonushta", "sunrise"],
  ["noon", "Tushlik", "sun"],
  ["maghrib", "Iftor", "sunset"],
  ["isha", "Kechki ovqat", "moon"],
];
/** O'z vaqti aniq sunnatlar */
const SUNNAH_TOD: Record<string, Tod> = {
  "zuho-namozi": "morning",
  "tahlil-100": "morning",
  qaylula: "noon",
  "iftor-berish": "maghrib",
};
const PRAYER_SET = new Set(Object.values(PRAYER_SUNNAHS).flat());
const MEAL_SCENES = new Set<SceneId>(["meal", "drink"]);

function chipsFor(s: Sunnah): Chip[] | null {
  if (!todAware(s.scene) || SUNNAH_TOD[s.id]) return null;
  if (s.scene === "masjid" || PRAYER_SET.has(s.id)) return PRAYER_CHIPS;
  if (MEAL_SCENES.has(s.scene) || s.cat === "taom") return MEAL_CHIPS;
  return null;
}

/** Sahifa ochilgandagi vaqt: havoladan, sunnatning o'z vaqtidan yoki hozirgi vaqtdan */
function startTod(s: Sunnah | undefined, tod: Tod | undefined, st: State): Tod | undefined {
  if (!s) return undefined;
  if (tod) return tod;
  if (SUNNAH_TOD[s.id]) return SUNNAH_TOD[s.id];
  const chips = chipsFor(s);
  if (!chips) return undefined;
  const now = todNow(st);
  if (chips.some((c) => c[0] === now)) return now;
  return chips === PRAYER_CHIPS ? "noon" : now === "asr" ? "noon" : "morning";
}

export function SunnahView({ id, tod: tod0 }: { id: string; tod?: Tod }) {
  const s = byId[id];
  const st = useStore((x) => x);
  const [steps, setSteps] = useState<number[]>([]);
  const [planOpen, setPlanOpen] = useState(false);
  const [tod, setTod] = useState<Tod | undefined>(() => startTod(s, tod0, st));
  useEffect(() => {
    setSteps([]);
    window.scrollTo(0, 0);
  }, [id]);
  useEffect(() => {
    if (tod0) setTod(tod0);
  }, [tod0]);
  useAmbience(s ? s.scene : null, tod);
  if (!s) {
    return (
      <div class="page">
        <Empty icon="search" title="Sunnat topilmadi">
          <a class="btn" href="#sunnatlar">
            Sunnatlarga qaytish
          </a>
        </Empty>
      </div>
    );
  }
  const dk = dkey(today());
  const day = st.done[dk] || {};
  const doneToday = Object.keys(day).some((k) => sidOf(k) === id);
  const fav = st.favs.includes(id);
  const m = SCENES[s.scene];
  const dark = isDarkScene(s.scene, tod);
  const chips = chipsFor(s);
  const todLabel = tod && todAware(s.scene) ? chips?.find((c) => c[0] === tod)?.[1] || TOD_NAMES[tod] : "";
  const c = catById[s.cat];
  const related = SUNNAHS.filter((x) => x.cat === s.cat && x.id !== id && (!x.who || x.who === st.profile.gender)).slice(0, 4);
  const tasbih = st.tasbih[id] || 0;
  const daysDone = Object.values(st.done).filter((d) => Object.keys(d).some((k) => sidOf(k) === id)).length;

  const done = () => {
    if (doneToday) {
      // bugungi barcha belgilarni olib tashlash
      Object.keys(day)
        .filter((k) => sidOf(k) === id)
        .forEach((k) => toggleDone(dk, k, false));
      toast("Belgi olib tashlandi");
    } else {
      toggleDone(dk, `x:${id}`, true);
      celebrate(id);
    }
  };

  const share = () => {
    const text = `${s.title}\n\n${s.short}\n\n«${s.hadith.uz}»\n(${s.hadith.refs.map(refLabel).join("; ")})\n\n— Ihyo: sunnatni tiriltir`;
    shareText(s.title, text);
  };

  return (
    <div class="page flush">
      <header class={`hero ${dark ? "dark" : ""}`} style="height:300px">
        <Scene id={s.scene} tod={tod} top={20} label={todLabel ? `${m.name} — ${todLabel}` : m.name} />
        <div class="hero-in">
          <div class="row">
            <button class="icon-btn glass" onClick={() => back("sunnatlar")} aria-label="Orqaga">
              <Icon n="chevron-left" s={21} />
            </button>
            <span class="grow" />
            <SoundButton />
            <button class={`icon-btn glass ${fav ? "on" : ""}`} onClick={() => (toggleFav(id), toast(fav ? "Sevimlilardan olindi" : "Sevimlilarga qo'shildi"))} aria-pressed={fav} aria-label="Sevimli">
              <Icon n="heart" s={20} fill={fav} />
            </button>
            <button class="icon-btn glass" onClick={share} aria-label="Ulashish">
              <Icon n="share" s={20} />
            </button>
          </div>
          <div style="margin-top:auto">
            <span class={`tag ${dark ? "" : "glass"}`} style={dark ? "background:rgba(255,255,255,.16);color:#fff;backdrop-filter:blur(8px)" : ""}>
              <Icon n="palm" s={13} /> {m.name}
              {todLabel && !chips ? ` · ${todLabel}` : ""}
            </span>
          </div>
        </div>
      </header>

      <div class="pad">
        {chips && <ChipRow value={tod} options={chips} onChange={setTod} label="Sahnani qaysi vaqtda ko'rish" />}
        <div class="title-block">
          <div class="row" style="gap:6px;flex-wrap:wrap">
            <a class="tag" href={`#sunnatlar-${s.cat}`}>
              <Icon n={c.icon} s={13} /> {c.name}
            </a>
            {s.min && (
              <span class="tag" style="background:var(--surface-2);color:var(--text-2)">
                <Icon n="clock" s={13} /> ~{s.min} daqiqa
              </span>
            )}
            {s.who && (
              <span class="tag" style="background:var(--surface-2);color:var(--text-2)">
                {s.who === "m" ? "Erkaklar uchun" : "Ayollar uchun"}
              </span>
            )}
          </div>
          <h1>{s.title}</h1>
        </div>
        <p style="font-size:17px;font-weight:600;line-height:1.45;margin-top:10px;color:var(--text-2)">{s.short}</p>

        {(daysDone > 0 || tasbih > 0) && (
          <div class="row" style="gap:8px;margin-top:12px;flex-wrap:wrap">
            {daysDone > 0 && (
              <span class="tag">
                <Icon n="check" s={12} w={2.6} /> {daysDone} kun bajarilgan
              </span>
            )}
            {tasbih > 0 && (
              <span class="tag gold">
                <Icon n="beads" s={12} /> {tasbih} marta aytilgan
              </span>
            )}
          </div>
        )}

        <section class="section">
          <div class="info" style="background:linear-gradient(135deg,var(--accent-soft),var(--surface-2))">
            <div class="li-ic">
              <Icon n="palm" s={20} />
            </div>
            <div>
              <b>U zot (s.a.v.) davrida · {m.name}</b>
              <p>{m.era}</p>
            </div>
          </div>
        </section>

        <section class="section">
          <div class="section-h">
            <h2>Qanday bajariladi</h2>
            <span class="small faint">
              {steps.length}/{s.steps.length}
            </span>
          </div>
          <div class="steps">
            {s.steps.map((t, i) => {
              const on = steps.includes(i);
              return (
                <button key={i} class={`step ${on ? "on" : ""}`} onClick={() => setSteps(on ? steps.filter((x) => x !== i) : [...steps, i])} aria-pressed={on}>
                  <span class="num">{on ? <Icon n="check" s={15} w={3} /> : i + 1}</span>
                  <p>{t}</p>
                </button>
              );
            })}
          </div>
        </section>

        {s.dua && (
          <section class="section">
            <div class="section-h">
              <h2>Duo / zikr</h2>
              {s.dua.n && s.dua.n > 1 && <span class="tag gold">{s.dua.n} marta</span>}
            </div>
            <div class="dua">
              <p class="ar" lang="ar">
                {s.dua.ar}
              </p>
              {st.settings.translit && <p class="tr">{s.dua.tr}</p>}
              <p class="uz">{s.dua.uz}</p>
              <div class="row" style="margin-top:14px;flex-wrap:wrap">
                {(s.count || (s.dua.n && s.dua.n > 1)) && (
                  <button class="btn sm" onClick={() => openCounter(id)}>
                    <Icon n="tap" s={17} /> Sanash
                  </button>
                )}
                <button class="btn sm ghost" onClick={() => copyText(`${s.dua!.ar}\n\n${s.dua!.tr}\n\n${s.dua!.uz}`)}>
                  <Icon n="copy" s={16} /> Nusxa
                </button>
              </div>
            </div>
          </section>
        )}

        {!s.dua && s.count && (
          <section class="section">
            <button class="btn block" onClick={() => openCounter(id)}>
              <Icon n="tap" s={18} /> Hisoblagichni ochish
            </button>
          </section>
        )}

        <section class="section">
          <div class="section-h">
            <h2>Dalil</h2>
          </div>
          <HadithBlock h={s.hadith} art={s.id} />
          {s.more?.map((h, i) => (
            <div key={i} style="margin-top:12px">
              <HadithBlock h={h} title={h.g === "quran" ? "Qur'ondan" : "Yana bir rivoyat"} art={`${s.id}#${i + 1}`} />
            </div>
          ))}
        </section>

        <section class="section">
          <div class="info">
            <div class="li-ic">
              <Icon n="sparkle" s={20} />
            </div>
            <div>
              <b>Fazilati</b>
              <p>{s.virtue}</p>
            </div>
          </div>
          {s.seerah && (
            <div class="info" style="margin-top:10px">
              <div class="li-ic">
                <Icon n="scroll" s={20} />
              </div>
              <div>
                <b>Siyratdan</b>
                <p>{s.seerah}</p>
              </div>
            </div>
          )}
          {s.tip && (
            <div class="info gold" style="margin-top:10px">
              <div class="li-ic">
                <Icon n="lamp" s={20} />
              </div>
              <div>
                <b>Oson yo'li</b>
                <p>{s.tip}</p>
              </div>
            </div>
          )}
        </section>

        {related.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>Shu bo'limdan</h2>
              <a class="link" href={`#sunnatlar-${s.cat}`}>
                Barchasi
              </a>
            </div>
            <div class="list">
              {related.map((x) => (
                <SunnahCard key={x.id} s={x} />
              ))}
            </div>
          </section>
        )}
        <div style="height:80px" />
      </div>

      <div class="dock">
        <button class="btn line" style="background:var(--surface);flex:none" onClick={() => setPlanOpen(true)} aria-label="Rejaga qo'shish">
          <Icon n="calendar" s={19} />
        </button>
        <button class={`btn grow ${doneToday ? "done" : ""}`} onClick={done}>
          <Icon n="check" s={19} w={2.6} /> {doneToday ? "Bugun bajarildi" : "Bajardim"}
        </button>
      </div>

      {planOpen && <AddToPlan sid={id} onClose={() => setPlanOpen(false)} />}
    </div>
  );
}

function AddToPlan({ sid, onClose }: { sid: string; onClose: () => void }) {
  const t0 = today();
  const [day, setDay] = useState(0);
  const [time, setTime] = useState(() => {
    const n = new Date();
    const m = Math.min(23 * 60, (n.getHours() + 1) * 60);
    return `${String(Math.floor(m / 60)).padStart(2, "0")}:00`;
  });
  const opts: [number, string][] = [0, 1, 2, 3, 4, 5, 6].map((i) => {
    const d = addDays(t0, i);
    return [i, i === 0 ? "Bugun" : i === 1 ? "Ertaga" : `${WEEKDAYS_SHORT[d.getDay()]} ${d.getDate()}`];
  });
  const add = () => {
    const d = addDays(t0, day);
    const k = dkey(d);
    const items = getState().plans[k] || [];
    savePlan(k, [...items, { id: uid(), act: "", time, sunnahs: [sid], note: byId[sid].title }]);
    toast(`${day === 0 ? "Bugungi" : fmtDate(d)} rejaga qo'shildi`);
    onClose();
  };
  return (
    <Sheet title="Rejaga qo'shish" icon="calendar" onClose={onClose}>
      <div class="col" style="gap:16px">
        <div class="chips">
          {opts.map(([i, l]) => (
            <button key={i} class={`chip ${day === i ? "on" : ""}`} onClick={() => setDay(i)}>
              {l}
            </button>
          ))}
        </div>
        <label class="field">
          <span>Vaqti</span>
          <input class="input" type="time" value={time} onInput={(e) => setTime((e.target as HTMLInputElement).value)} />
        </label>
        <button class="btn block" onClick={add}>
          <Icon n="plus" s={18} /> Qo'shish
        </button>
      </div>
    </Sheet>
  );
}
