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
import { isDarkScene, Scene, TOD_NAMES, todAware } from "../scenes";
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
        <small>{sub || s.short}</small>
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
    <div class={`tl-item ${e.kind === "prayer" ? "prayer" : ""} ${state}`}>
      <div class="tl-time">
        <div class="tl-dot">{complete ? <Icon n="check" s={18} w={2.6} /> : <Icon n={e.icon} s={18} />}</div>
        <b>{fmt(e.time)}</b>
      </div>
      <div class="tl-card">
        <button class="tl-title" style="width:100%;text-align:left" onClick={() => setOpen(!open)} aria-expanded={open}>
          <span class="grow">{e.title}</span>
          {all > 0 && (
            <span class={`tag ${complete ? "" : "gold"}`} style={complete ? "" : "background:var(--surface-3);color:var(--text-2)"}>
              {done}/{all}
            </span>
          )}
          <Icon n="chevron-down" s={18} class="faint" />
        </button>
        {e.note && <div class="tiny faint" style="margin-top:2px">{e.note}</div>}
        {!open && all > 0 && (
          <div class="small faint" style="margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
            {e.sunnahs
              .slice(0, 3)
              .map((s) => byId[s]?.title)
              .join(" · ")}
            {all > 3 ? ` · +${all - 3}` : ""}
          </div>
        )}
        {open && (
          <div style="margin-top:6px">
            {banner && <EntryScene e={e} />}
            {e.kind === "prayer" && e.prayer && e.prayer !== "sunrise" && (
              <button class="btn line sm" style="margin:2px 0 8px" onClick={() => void playAdhan(e.prayer as AdhanPrayer)}>
                <Icon n="play" s={15} fill /> Azonni tinglash
              </button>
            )}
            {show.map((s) => (
              <SunnahRow key={s} sid={s} dk={dk} k={e.prefix + s} tod={e.tod} />
            ))}
            {!all && <p class="small faint">Bu reja uchun sunnat tanlanmagan.</p>}
            {onEdit && (
              <button class="btn ghost sm" style="margin-top:8px" onClick={onEdit}>
                <Icon n="pen" s={16} /> Tahrirlash
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/** Reja yoki namozning o'z vaqtidagi sahnasi */
export function EntryScene({ e, h = 118 }: { e: Entry; h?: number }) {
  const m = SCENES[e.scene];
  const dark = isDarkScene(e.scene, e.tod);
  const first = e.sunnahs[0];
  const inner = (
    <>
      <Scene id={e.scene} tod={e.tod} top={-56} label={`${m.name} — ${TOD_NAMES[e.tod]}`} />
      <span class={`tag ${dark ? "" : "glass"} scene-tag`} style={dark ? "background:rgba(255,255,255,.16);color:#fff;backdrop-filter:blur(8px)" : ""}>
        <Icon n={e.icon} s={13} /> {m.name}
        {todAware(e.scene) ? ` · ${TOD_NAMES[e.tod]}` : ""}
      </span>
    </>
  );
  return first ? (
    <a class="entry-scene" href={sunnahHref(first, e.tod)} style={`height:${h}px`}>
      {inner}
    </a>
  ) : (
    <div class="entry-scene" style={`height:${h}px`}>
      {inner}
    </div>
  );
}
