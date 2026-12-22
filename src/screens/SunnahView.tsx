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
import { Scene, sceneKey, TOD_NAMES, todAware } from "../scenes";
import { LookButton } from "../live/look";
import { Icon } from "../ui/icons";
import { celebrate, ChipRow, copyText, Empty, openCounter, shareText, Sheet, toast } from "../ui/kit";
import { SoundButton } from "../ui/sound";
import { SunnahCard } from "./Library";
import { MushafCard } from "../mushaf/card";
import { ayahLink, SUNNAH_QURAN } from "../mushaf/names";
import { HadithStage } from "../art";
import { Stage } from "../ui/stage";

export function refLink([b, n]: Ref) {
  if (b === "quran") return ayahLink(n);
  if (n == null || !LIBRARY_BOOKS.includes(b)) return null;
  const num = typeof n === "number" ? n : parseInt(String(n), 10);
  if (!num) return null;
  const sec = sectionOf(b, num);
  return sec ? `#kitob-${b}-${sec}-h${num}` : null;
}

export function HadithBlock({ h, title, art, sid }: { h: Hadith; title?: string; art?: string; sid?: string }) {
  const [hint, setHint] = useState(false);
  return (
    <article class={`hadith ${art ? "big" : ""}`}>
      {art && <HadithStage k={art} />}
      <div class="in">
        {title && <p class="k">{title}</p>}
        <p class="ar" lang="ar">
          {h.ar}
        </p>
        <p class="uz">{h.uz}</p>
        {h.by && <p class="by">{h.by}</p>}
        <div class="refs">
          {h.refs.map((r, i) => {
            const link = refLink(r);
            return link ? (
              <a key={i} class="tag" href={link} title={r[0] === "quran" ? "Mushafda ochish" : "Kutubxonada asl matnini ochish"}>
                <Icon n="book" s={13} /> {refLabel(r)}
              </a>
            ) : (
              <span key={i} class="tag">
                {refLabel(r)}
              </span>
            );
          })}
          <button class={`tag grade g-${h.g}`} onClick={() => setHint(!hint)} aria-expanded={hint}>
            {GRADE_NAMES[h.g]}
          </button>
        </div>
        {hint && <p class="small muted" style="margin-top:8px">{GRADE_HINT[h.g]}</p>}
        {sid && (
          <a href={`#sunnat-${sid}`} class="row small" style="margin-top:14px;padding-top:13px;border-top:1px solid var(--line);font-weight:600;color:var(--primary);gap:6px">
            <span class="grow">{byId[sid].title}</span>
            <Icon n="arrow-right" s={17} />
          </a>
        )}
      </div>
    </article>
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
      <Stage as="header" class="hero shade-b shade-t" bar>
        <Scene id={s.scene} tod={tod} label={todLabel ? `${m.name} — ${todLabel}` : m.name} eager fps={40} tall />
        <div class="hero-in">
          <div class="row stage-bar">
            <button class="icon-btn glass" onClick={() => back("sunnatlar")} aria-label="Orqaga">
              <Icon n="chevron-left" s={22} />
            </button>
            <b class="mini">{s.title}</b>
            <LookButton k={sceneKey(s.scene, tod)} title={m.name} />
            <SoundButton />
            <button class={`icon-btn glass fav ${fav ? "on" : ""}`} onClick={() => (toggleFav(id), toast(fav ? "Sevimlilardan olindi" : "Sevimlilarga qo'shildi"))} aria-pressed={fav} aria-label="Sevimli">
              <Icon n="heart" s={20} fill={fav} />
            </button>
            <button class="icon-btn glass" onClick={share} aria-label="Ulashish">
              <Icon n="share" s={20} />
            </button>
          </div>
          <div class="hero-t">
            <a class="k" href={`#sunnatlar-${s.cat}`}>
              <Icon n={c.icon} s={16} /> {c.name}
            </a>
            <h1>{s.title}</h1>
            {chips && <ChipRow glass value={tod} options={chips} onChange={setTod} label="Sahnani qaysi vaqtda ko'rish" />}
          </div>
        </div>
      </Stage>

      <div class="pad">
        <p class="lead">{s.short}</p>
        <div class="facts">
          {s.min && (
            <span>
              <Icon n="clock" s={16} /> {s.min} daqiqa atrofida
            </span>
          )}
          {s.who && (
            <span>
              <Icon n="users" s={16} /> {s.who === "m" ? "Erkaklar uchun" : "Ayollar uchun"}
            </span>
          )}
          {daysDone > 0 && (
            <span class="ok">
              <Icon n="check" s={16} w={2.4} /> {daysDone} kun bajarilgan
            </span>
          )}
          {tasbih > 0 && (
            <span class="ok">
              <Icon n="beads" s={16} /> {tasbih} marta aytilgan
            </span>
          )}
        </div>

        {SUNNAH_QURAN[id] && (
          <section class="section">
            <MushafCard sid={id} />
          </section>
        )}

        <section class="section">
          <div class="section-h">
            <h2>Qanday bajariladi</h2>
            <span class="small faint num">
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
              <h2>{s.dua.n && s.dua.n > 1 ? "Zikr" : "Duo"}</h2>
              {s.dua.n && s.dua.n > 1 && <span class="small muted num">{s.dua.n} marta</span>}
            </div>
            <div class="dua">
              <p class="ar" lang="ar">
                {s.dua.ar}
              </p>
              {st.settings.translit && <p class="tr">{s.dua.tr}</p>}
              <p class="uz">{s.dua.uz}</p>
              <div class="row" style="margin-top:18px;justify-content:center;flex-wrap:wrap">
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
            <div key={i} style="margin-top:22px">
              <HadithBlock h={h} title={h.g === "quran" ? "Qur'ondan" : "Yana bir rivoyat"} art={`${s.id}#${i + 1}`} />
            </div>
          ))}
        </section>

        <section class="section">
          <div class="card" style="padding:2px 18px">
            <div class="note" style="--nc:var(--gold)">
              <Icon n="sparkle" s={22} />
              <b>Fazilati</b>
              <p>{s.virtue}</p>
            </div>
            {s.tip && (
              <div class="note">
                <Icon n="leaf" s={22} />
                <b>Oson yo'li</b>
                <p>{s.tip}</p>
              </div>
            )}
            {s.seerah && (
              <div class="note" style="--nc:var(--t-asr)">
                <Icon n="scroll" s={22} />
                <b>Siyratdan</b>
                <p>{s.seerah}</p>
              </div>
            )}
          </div>
        </section>

        <section class="section">
          <a class="pcard tap" href={`#lavha-${s.scene}`}>
            <div class="photo wide shade-b">
              <Scene id={s.scene} still />
              <div class="over">
                <h3>{m.name}</h3>
              </div>
            </div>
            <p class="tx muted" style="font-size:15px">{m.era}</p>
          </a>
        </section>

        {related.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>Shu bo'limdan</h2>
              <a class="link" href={`#sunnatlar-${s.cat}`}>
                Barchasi
              </a>
            </div>
            <div class="group">
              {related.map((x) => (
                <SunnahCard key={x.id} s={x} />
              ))}
            </div>
          </section>
        )}
        <div style="height:84px" />
      </div>

      <div class="dock">
        <button class="btn line" onClick={() => setPlanOpen(true)} aria-label="Rejaga qo'shish">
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
