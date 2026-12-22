import { SUNNAHS } from "../data/index";
import { SCENES } from "../data/meta";
import type { SceneId, Tod } from "../data/types";
import { go } from "../lib/router";
import { useStore } from "../lib/store";
import { useState } from "preact/hooks";
import { Scene, sceneKey, bestTod, TOD_ICONS, TOD_NAMES, TOD_ORDER, todAware } from "../scenes";
import { Icon } from "../ui/icons";
import { ChipRow } from "../ui/kit";
import { SoundButton } from "../ui/sound";
import { Stage } from "../ui/stage";
import { LookButton } from "../live/look";
import { useAmbience } from "../lib/ambience";
import { SunnahCard } from "./Library";

/** Payg'ambarimiz (s.a.v.) davri lavhalari — har bir sahna, tarixiy izoh va unga oid sunnatlar */
export function Eras({ id }: { id?: string }) {
  const g = useStore((s) => s.profile.gender);
  const [tod, setTod] = useState<Tod | undefined>(undefined);
  const ids = Object.keys(SCENES) as SceneId[];
  useAmbience(id && SCENES[id as SceneId] ? (id as SceneId) : null, tod);
  if (id && SCENES[id as SceneId]) {
    const sid = id as SceneId;
    const m = SCENES[sid];
    const list = SUNNAHS.filter((s) => s.scene === sid && (!s.who || s.who === g));
    const i = ids.indexOf(sid);
    return (
      <div class="page flush">
        <Stage as="header" class="hero shade-b shade-t" bar>
          <Scene id={sid} tod={tod} label={tod ? `${m.name} — ${TOD_NAMES[tod]}` : m.name} eager fps={40} tall />
          <div class="hero-in">
            <div class="row stage-bar">
              <button class="icon-btn glass" onClick={() => (setTod(undefined), go("lavhalar"))} aria-label="Orqaga">
                <Icon n="chevron-left" s={22} />
              </button>
              <b class="mini">{m.name}</b>
              <LookButton k={sceneKey(sid, tod)} title={m.name} />
              <SoundButton />
            </div>
            <div class="hero-t">
              <h1>{m.name}</h1>
              {todAware(sid) && (
                <ChipRow<Tod>
                  glass
                  value={tod || bestTod(sid) || "morning"}
                  options={TOD_ORDER.map((k): [Tod, string, string] => [k, TOD_NAMES[k], TOD_ICONS[k]])}
                  onChange={setTod}
                  label="Kun vaqti"
                />
              )}
            </div>
          </div>
        </Stage>
        <div class="pad">
          <p class="lead">{m.era}</p>
          {list.length > 0 && (
            <section class="section">
              <div class="section-h">
                <h2>Shu lavhadagi sunnatlar</h2>
                <span class="small faint">{list.length} ta</span>
              </div>
              <div class="group">
                {list.map((s) => (
                  <SunnahCard key={s.id} s={s} />
                ))}
              </div>
            </section>
          )}
          <div class="row" style="margin-top:22px">
            <a class="btn line grow" href={`#lavha-${ids[(i - 1 + ids.length) % ids.length]}`}>
              <Icon n="chevron-left" s={18} /> Oldingi
            </a>
            <a class="btn grow" href={`#lavha-${ids[(i + 1) % ids.length]}`}>
              Keyingi <Icon n="chevron-right" s={18} />
            </a>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => go("sunnatlar")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>Madina lavhalari</h1>
      </div>
      <p class="muted" style="margin:-4px 0 18px">Rasululloh (s.a.v.) yashagan shahar: xurmozorlar, Uhud tog'i, loy uylar va xurmo tanasidan ustunli ilk masjid.</p>
      <div class="eras">
        {ids.map((k) => (
          <a key={k} href={`#lavha-${k}`} class="era photo shade-b tap">
            <Scene id={k} still />
            <div class="over">
              <b>{SCENES[k].name}</b>
              <small>{SUNNAHS.filter((s) => s.scene === k).length} sunnat</small>
            </div>
          </a>
        ))}
      </div>
    </div>
  );
}
