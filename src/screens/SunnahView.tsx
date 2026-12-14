import { useEffect, useState } from "preact/hooks";
import { byId, GRADE_HINT, GRADE_NAMES, LIBRARY_BOOKS, refLabel, SUNNAHS } from "../data/index";
import { catById, SCENES } from "../data/meta";
import type { Hadith, Ref } from "../data/types";
import { addDays, dkey, fmtDate, today, WEEKDAYS_SHORT } from "../lib/dates";
import { sectionOf } from "../lib/hadith-api";
import { sidOf } from "../lib/planner";
import { back } from "../lib/router";
import { getState, savePlan, toggleDone, toggleFav, uid, useStore } from "../lib/store";
import { isDarkScene, Scene } from "../scenes";
import { Icon } from "../ui/icons";
import { celebrate, copyText, Empty, openCounter, shareText, Sheet, toast } from "../ui/kit";
import { SunnahCard } from "./Library";

export function refLink([b, n]: Ref) {
  if (n == null || !LIBRARY_BOOKS.includes(b)) return null;
  const num = typeof n === "number" ? n : parseInt(String(n), 10);
  if (!num) return null;
  const sec = sectionOf(b, num);
  return sec ? `#kitob-${b}-${sec}-h${num}` : null;
}

export function HadithBlock({ h, title }: { h: Hadith; title?: string }) {
  const [hint, setHint] = useState(false);
  return (
    <div class="hadith">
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

export function SunnahView({ id }: { id: string }) {
  const s = byId[id];
  const st = useStore((x) => x);
  const [steps, setSteps] = useState<number[]>([]);
  const [planOpen, setPlanOpen] = useState(false);
  useEffect(() => {
    setSteps([]);
    window.scrollTo(0, 0);
  }, [id]);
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
  const dark = isDarkScene(s.scene);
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
      <header class="hero" style="height:300px">
        <Scene id={s.scene} top={20} label={m.name} />
        <div class="hero-in">
          <div class="row">
            <button class="icon-btn glass" onClick={() => back("sunnatlar")} aria-label="Orqaga">
              <Icon n="chevron-left" s={21} />
            </button>
            <span class="grow" />
            <button class={`icon-btn glass ${fav ? "on" : ""}`} onClick={() => (toggleFav(id), toast(fav ? "Sevimlilardan olindi" : "Sevimlilarga qo'shildi"))} aria-pressed={fav} aria-label="Sevimli">
              <Icon n="heart" s={20} fill={fav} />
            </button>
            <button class="icon-btn glass" onClick={share} aria-label="Ulashish">
              <Icon n="share" s={20} />
            </button>
          </div>
          <span class={`tag ${dark ? "" : "glass"}`} style={`margin-top:auto;align-self:flex-start;${dark ? "background:rgba(255,255,255,.14);color:#fff" : ""}`}>
            <Icon n="palm" s={13} /> {m.name}
          </span>
        </div>
      </header>

      <div class="pad">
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
          <HadithBlock h={s.hadith} />
          {s.more?.map((h, i) => (
            <div key={i} style="margin-top:12px">
              <HadithBlock h={h} title={h.g === "quran" ? "Qur'ondan" : "Yana bir rivoyat"} />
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
