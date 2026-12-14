import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { ACTIVITIES, actById, GROUPS, type Activity } from "../data/activities";
import { byId, forGender, SUNNAHS } from "../data/index";
import { addDays, dkey, fmtHijri, fmtLong, hijri, parseKey, today, WEEKDAYS_SHORT } from "../lib/dates";
import { useNow } from "../lib/hooks";
import { dayEntries, dayProgress, nowMin, specials, templateDay, tomorrowHint } from "../lib/planner";
import { fmt } from "../lib/prayer";
import { go } from "../lib/router";
import { savePlan, uid, useStore, type PlanItem } from "../lib/store";
import { Icon } from "../ui/icons";
import { Empty, Ring, Sheet, toast } from "../ui/kit";
import { SunnahRow, TimelineItem } from "../ui/timeline";
import { entryStates } from "./Today";

export function Plan({ date }: { date?: string }) {
  const st = useStore((s) => s);
  const now = useNow(60000);
  const t0 = today();
  const d = date ? parseKey(date) : t0;
  const dk = dkey(d);
  const isToday = dk === dkey(t0);
  const items = st.plans[dk] || [];
  const entries = dayEntries(d, st);
  const states = isToday ? entryStates(entries, nowMin(st, now)) : entries.map(() => (d < t0 ? "past" : "") as "past" | "");
  const h = hijri(d, st.settings.hijriAdjust);
  const sp = specials(d, h, st.profile.gender);
  const hint = tomorrowHint(d, st);
  const prog = dayProgress(d, st);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<PlanItem | null>(null);

  const days = useMemo(() => Array.from({ length: 17 }, (_, i) => addDays(t0, i - 3)), [dkey(t0)]);
  const strip = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = strip.current?.querySelector<HTMLElement>(`[data-k="${dk}"]`);
    const box = strip.current;
    if (el && box) box.scrollTo({ left: el.offsetLeft - box.clientWidth / 2 + el.clientWidth / 2, behavior: "smooth" });
  }, [dk]);

  const copyPrev = () => {
    const prev = st.plans[dkey(addDays(d, -1))] || [];
    if (!prev.length) return toast("Oldingi kunda reja yo'q");
    savePlan(
      dk,
      prev.map((p) => ({ ...p, id: uid() })),
    );
    toast("Kechagi reja nusxalandi");
  };

  return (
    <div class="page">
      <div class="topbar">
        <h1>Reja</h1>
        {items.length > 0 && (
          <button
            class="icon-btn"
            aria-label="Rejani tozalash"
            onClick={() => {
              if (confirm("Shu kunning rejasi o'chirilsinmi?")) savePlan(dk, []);
            }}
          >
            <Icon n="trash" s={19} />
          </button>
        )}
      </div>

      <div class="days" role="tablist" aria-label="Kunlar" ref={strip}>
        {days.map((x) => {
          const k = dkey(x);
          return (
            <button
              key={k}
              role="tab"
              aria-selected={k === dk}
              class={`day ${k === dk ? "on" : ""} ${k === dkey(t0) ? "today" : ""}`}
              onClick={() => go(`reja-${k}`)}
              data-k={k}
            >
              <small>{WEEKDAYS_SHORT[x.getDay()]}</small>
              <b>{x.getDate()}</b>
              {(st.plans[k] || []).length > 0 && <i />}
            </button>
          );
        })}
      </div>

      <div class="card soft row" style="margin-top:14px;gap:14px">
        <Ring v={prog.total ? prog.done / prog.total : 0} size={56} w={6}>
          <b style="font-size:14px">{prog.done}</b>
        </Ring>
        <div class="grow">
          <b style="font-size:16px">{isToday ? "Bugun" : fmtLong(d)}</b>
          <div class="small muted">
            {fmtHijri(h)} · {items.length} reja · {prog.total} sunnat
          </div>
        </div>
      </div>

      {hint && (
        <div class="info gold" style="margin-top:12px">
          <div class="li-ic">
            <Icon n="info" s={20} />
          </div>
          <p class="small" style="align-self:center">
            {hint}
          </p>
        </div>
      )}

      {sp.length > 0 && (
        <section class="section">
          <div class="section-h">
            <h2>Shu kunning alohida sunnatlari</h2>
          </div>
          <div class="card">
            {sp.map((s) => (
              <SunnahRow key={s.id} sid={s.id} dk={dk} k={`s:${s.id}`} sub={s.reason} />
            ))}
          </div>
        </section>
      )}

      <section class="section">
        <div class="section-h">
          <h2>Kun tartibi</h2>
          {items.length > 0 && <span class="small faint">namoz vaqtlari bilan</span>}
        </div>
        {!items.length && (
          <div class="card">
            <Empty icon="calendar" title="Reja hali yo'q" text="Kunlik ishlaringizni qo'shing — har biriga mos sunnatlar avtomatik bog'lanadi.">
              <div class="col" style="gap:10px">
                <button
                  class="btn block"
                  onClick={() => {
                    savePlan(dk, templateDay(st));
                    toast("Namunaviy kun tuzildi");
                  }}
                >
                  <Icon n="wand" s={18} /> Namunaviy kunni qo'llash
                </button>
                <button class="btn line block" onClick={() => setAdding(true)}>
                  <Icon n="plus" s={18} /> Bittalab qo'shish
                </button>
                <button class="btn ghost block" onClick={copyPrev}>
                  <Icon n="copy" s={18} /> Kechagi rejani nusxalash
                </button>
              </div>
            </Empty>
          </div>
        )}
        <div class="tl">
          {entries.map((e, i) => (
            <TimelineItem
              key={e.key + dk}
              e={e}
              dk={dk}
              state={states[i]}
              open={e.kind === "plan" && !isToday}
              onEdit={e.item ? () => setEditing(e.item!) : undefined}
            />
          ))}
        </div>
      </section>

      <button class="btn fab" onClick={() => setAdding(true)}>
        <Icon n="plus" s={20} w={2.4} /> Reja qo'shish
      </button>

      {adding && <AddSheet dk={dk} gender={st.profile.gender} onClose={() => setAdding(false)} items={items} />}
      {editing && <EditSheet dk={dk} item={editing} items={items} gender={st.profile.gender} onClose={() => setEditing(null)} />}
    </div>
  );
}

function nextHour() {
  const n = new Date();
  return fmt(Math.min(23 * 60 + 30, (n.getHours() + 1) * 60));
}

function AddSheet({ dk, items, gender, onClose }: { dk: string; items: PlanItem[]; gender: "m" | "f"; onClose: () => void }) {
  const [act, setAct] = useState<Activity | null>(null);
  const [time, setTime] = useState("");
  const [note, setNote] = useState("");
  const [sel, setSel] = useState<string[]>([]);
  const groups = Object.entries(GROUPS) as [Activity["group"], string][];

  const pick = (a: Activity) => {
    setAct(a);
    setTime(a.time || nextHour());
    setSel(forGender(a.sunnahs, gender));
  };

  const add = () => {
    if (!act) return;
    savePlan(dk, [...items, { id: uid(), act: act.id, time: time || "08:00", note: note.trim() || undefined, sunnahs: sel }]);
    toast(`«${act.title}» qo'shildi · ${sel.length} sunnat`);
    onClose();
  };

  return (
    <Sheet title={act ? act.title : "Nima qilmoqchisiz?"} icon={act?.icon} onClose={onClose}>
      {!act ? (
        <>
          <p class="small muted" style="margin-bottom:14px">
            Faoliyatni tanlang — ilova unga mos sunnatlarni topib beradi.
          </p>
          {groups.map(([g, name]) => {
            const list = ACTIVITIES.filter((a) => a.group === g);
            if (!list.length) return null;
            return (
              <div key={g} style="margin-bottom:18px">
                <div class="caps faint" style="margin-bottom:8px">
                  {name}
                </div>
                <div class="acts">
                  {list.map((a) => (
                    <button key={a.id} class="act" onClick={() => pick(a)}>
                      <div class="li-ic">
                        <Icon n={a.icon} s={21} />
                      </div>
                      {a.title}
                    </button>
                  ))}
                </div>
              </div>
            );
          })}
        </>
      ) : (
        <div class="col" style="gap:16px">
          <div class="row" style="gap:12px">
            <label class="field grow">
              <span>Vaqti</span>
              <input class="input" type="time" value={time} onInput={(e) => setTime((e.target as HTMLInputElement).value)} />
            </label>
            <label class="field grow">
              <span>Izoh (ixtiyoriy)</span>
              <input class="input" placeholder="Masalan: ofisda" value={note} onInput={(e) => setNote((e.target as HTMLInputElement).value)} />
            </label>
          </div>
          <div>
            <div class="row" style="justify-content:space-between;margin-bottom:6px">
              <b style="font-size:15px">Mos sunnatlar</b>
              <span class="tag">{sel.length} tanlandi</span>
            </div>
            <SunnahPicker all={forGender(act.sunnahs, gender)} sel={sel} setSel={setSel} gender={gender} />
          </div>
          <div class="row">
            <button class="btn ghost" onClick={() => setAct(null)}>
              <Icon n="chevron-left" s={18} />
            </button>
            <button class="btn grow" onClick={add}>
              <Icon n="plus" s={18} /> Rejaga qo'shish
            </button>
          </div>
        </div>
      )}
    </Sheet>
  );
}

function SunnahPicker({ all, sel, setSel, gender }: { all: string[]; sel: string[]; setSel: (v: string[]) => void; gender: "m" | "f" }) {
  const [q, setQ] = useState("");
  const [more, setMore] = useState(false);
  const extra = sel.filter((s) => !all.includes(s));
  const list = [...all, ...extra];
  const found = q.trim().length > 1 ? SUNNAHS.filter((s) => (!s.who || s.who === gender) && !list.includes(s.id) && s.title.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 8) : [];
  const toggle = (id: string) => setSel(sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id]);
  return (
    <div>
      {list.map((id) => {
        const s = byId[id];
        const on = sel.includes(id);
        return (
          <button key={id} class={`sn ${on ? "" : "done"}`} style="width:100%;text-align:left" onClick={() => toggle(id)} aria-pressed={on}>
            <span class={`check ${on ? "on" : ""}`}>
              <Icon n="check" s={16} w={3} />
            </span>
            <span class="sn-t">
              {s.title}
              <small>{s.short}</small>
            </span>
          </button>
        );
      })}
      {!more ? (
        <button class="btn ghost sm" style="margin-top:8px" onClick={() => setMore(true)}>
          <Icon n="plus" s={16} /> Boshqa sunnat qo'shish
        </button>
      ) : (
        <div style="margin-top:10px">
          <div class="search">
            <Icon n="search" s={18} />
            <input class="input" placeholder="Sunnat nomi…" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} autoFocus />
          </div>
          {found.map((s) => (
            <button key={s.id} class="sn" style="width:100%;text-align:left" onClick={() => toggle(s.id)}>
              <span class="check">
                <Icon n="plus" s={16} w={2.6} />
              </span>
              <span class="sn-t">{s.title}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function EditSheet({ dk, item, items, gender, onClose }: { dk: string; item: PlanItem; items: PlanItem[]; gender: "m" | "f"; onClose: () => void }) {
  const a = actById[item.act];
  const [time, setTime] = useState(item.time);
  const [note, setNote] = useState(item.note || "");
  const [sel, setSel] = useState(item.sunnahs);
  const save = () => {
    savePlan(
      dk,
      items.map((x) => (x.id === item.id ? { ...x, time, note: note.trim() || undefined, sunnahs: sel } : x)),
    );
    toast("Saqlandi");
    onClose();
  };
  const del = () => {
    savePlan(
      dk,
      items.filter((x) => x.id !== item.id),
    );
    toast("O'chirildi");
    onClose();
  };
  const base = a ? forGender(a.sunnahs, gender) : item.sunnahs;
  return (
    <Sheet title={a?.title || note || "Reja"} icon={a?.icon || "star"} onClose={onClose}>
      <div class="col" style="gap:16px">
        <div class="row" style="gap:12px">
          <label class="field grow">
            <span>Vaqti</span>
            <input class="input" type="time" value={time} onInput={(e) => setTime((e.target as HTMLInputElement).value)} />
          </label>
          <label class="field grow">
            <span>Izoh</span>
            <input class="input" value={note} placeholder="ixtiyoriy" onInput={(e) => setNote((e.target as HTMLInputElement).value)} />
          </label>
        </div>
        <div>
          <b style="font-size:15px;display:block;margin-bottom:6px">Sunnatlar</b>
          <SunnahPicker all={base} sel={sel} setSel={setSel} gender={gender} />
        </div>
        <div class="row">
          <button class="btn ghost" style="color:var(--danger)" onClick={del} aria-label="O'chirish">
            <Icon n="trash" s={18} />
          </button>
          <button class="btn grow" onClick={save}>
            <Icon n="check" s={18} /> Saqlash
          </button>
        </div>
      </div>
    </Sheet>
  );
}
