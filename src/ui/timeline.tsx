import { useState } from "preact/hooks";
import { byId } from "../data/index";
import { SCENES } from "../data/meta";
import type { Tod } from "../data/types";
import { dayProgress, type Entry } from "../lib/planner";
import { fmt } from "../lib/prayer";
import { getState, isDone, toggleDone, useStore } from "../lib/store";
import { parseKey } from "../lib/dates";
import { sunnahHref } from "../lib/router";
import { playAdhan, type AdhanPrayer } from "../lib/adhan";
import { Scene, TOD_NAMES, todAware } from "../scenes";
import { Icon } from "./icons";
import { celebrate, Check, toast } from "./kit";

/** Belgilash va kun yakunida bayram */
export function markDone(dk: string, key: string, sid: string) {
  const was = isDone(getState(), dk, key);
  toggleDone(dk, key);
  if (!was) {
    const p = dayProgress(parseKey(dk), getState());
    if (p.total > 0 && p.done === p.total) celebrate();
    else if (p.done === Math.ceil(p.total / 2)) toast("Kunning yarmi bajarildi — davom eting!");
    void sid;
  }
}

export function SunnahRow({ sid, dk, k, sub, tod }: { sid: string; dk: string; k: string; sub?: string; tod?: Tod }) {
  const s = byId[sid];
  const href = sunnahHref(sid, tod);
  const on = useStore((st) => isDone(st, dk, k));
  if (!s) return null;
  return (
    <div class={`sn ${on ? "done" : ""}`}>
      <Check on={on} onClick={() => markDone(dk, k, sid)} label={`${s.title} — ${on ? "bajarilgan" : "bajarildi deb belgilash"}`} />
      <a class="sn-t" href={href}>
        <span>{s.title}</span>
        <small class="clamp2">{sub || s.short}</small>
      </a>
      <a href={href} class="faint" aria-hidden="true" tabIndex={-1}>
        <Icon n="chevron-right" s={18} />
      </a>
    </div>
  );
}

export function TimelineItem({
  e,
  dk,
  state,
  open: open0,
  onEdit,
  banner = true,
}: {
  e: Entry;
  dk: string;
  state: "past" | "now" | "next" | "";
  open?: boolean;
  onEdit?: () => void;
  /** ochilganda vaqtga mos sahna ko'rsatilsinmi */
  banner?: boolean;
}) {
  const [open, setOpen] = useState(!!open0);
  const done = useStore((st) => e.sunnahs.filter((s) => isDone(st, dk, e.prefix + s)).length);
  const all = e.sunnahs.length;
  const complete = all > 0 && done === all;
  const show = open ? e.sunnahs : [];
  return (
    <div class={`tl-item t-${e.tod} ${e.kind === "prayer" ? "prayer" : ""} ${state} ${complete ? "ok" : ""}`}>
      <div class="tl-time">
        <b>{fmt(e.time)}</b>
        <div class="tl-dot">{complete ? <Icon n="check" s={18} w={2.8} /> : <Icon n={e.icon} s={18} />}</div>
      </div>
      <div class="tl-card">
        <button class="tl-title" onClick={() => setOpen(!open)} aria-expanded={open}>
          <span class="grow">
            <span class="nm">{e.title}</span>
            {!open && all > 0 && (
              <span class="pv">
                {e.note || e.sunnahs.map((s) => byId[s]?.title).join(", ")}
              </span>
            )}
          </span>
          {all > 0 && (
            <span class={`ct ${complete ? "all" : ""}`}>
              {done}/{all}
            </span>
          )}
          <Icon n="chevron-down" s={18} />
        </button>
        {open && (
          <div class="tl-body">
            {e.note && <p class="small muted" style="margin:-6px 0 10px">{e.note}</p>}
            {banner && <EntryScene e={e} />}
            {show.map((s) => (
              <SunnahRow key={s} sid={s} dk={dk} k={e.prefix + s} tod={e.tod} />
            ))}
            {!all && <p class="small muted">Bu reja uchun sunnat tanlanmagan.</p>}
            <div class="row" style="margin-top:8px;flex-wrap:wrap">
              {e.kind === "prayer" && e.prayer && e.prayer !== "sunrise" && (
                <button class="btn ghost sm" onClick={() => void playAdhan(e.prayer as AdhanPrayer)}>
                  <Icon n="play" s={14} fill /> Azonni tinglash
                </button>
              )}
              {onEdit && (
                <button class="btn ghost sm" onClick={onEdit}>
                  <Icon n="pen" s={16} /> Tahrirlash
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/** Reja yoki namozning o'z vaqtidagi sahnasi */
export function EntryScene({ e }: { e: Entry }) {
  const m = SCENES[e.scene];
  const first = e.sunnahs[0];
  const inner = (
    <>
      <Scene id={e.scene} tod={e.tod} label={`${m.name} — ${TOD_NAMES[e.tod]}`} tall />
      <span class="tag glass">
        {m.name}
        {todAware(e.scene) ? ` · ${TOD_NAMES[e.tod].toLowerCase()}` : ""}
      </span>
    </>
  );
  return first ? (
    <a class="entry-scene photo" href={sunnahHref(first, e.tod)}>
      {inner}
    </a>
  ) : (
    <div class="entry-scene photo">{inner}</div>
  );
}
