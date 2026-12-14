import { SUNNAHS } from "../data/index";
import { SCENES } from "../data/meta";
import type { SceneId, Tod } from "../data/types";
import { go } from "../lib/router";
import { useStore } from "../lib/store";
import { useState } from "preact/hooks";
import { isDarkScene, Scene, TOD_NAMES, TOD_ORDER, todAware } from "../scenes";
import { Icon } from "../ui/icons";
import { ChipRow } from "../ui/kit";
import { SoundButton } from "../ui/sound";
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
        <header class={`hero ${isDarkScene(sid, tod) ? "dark" : ""}`} style="height:340px">
          <Scene id={sid} tod={tod} top={40} label={tod ? `${m.name} — ${TOD_NAMES[tod]}` : m.name} />
          <div class="hero-in">
            <div class="row">
              <button class="icon-btn glass" onClick={() => (setTod(undefined), go("lavhalar"))} aria-label="Orqaga">
                <Icon n="chevron-left" s={21} />
              </button>
              <span class="grow" />
              <SoundButton />
            </div>
          </div>
        </header>
        <div class="pad">
          {todAware(sid) && (
            <ChipRow<Tod | undefined>
              value={tod}
              options={[[undefined, "Asl"], ...TOD_ORDER.map((k): [Tod, string] => [k, TOD_NAMES[k]])]}
              onChange={setTod}
              label="Kun vaqti"
            />
          )}
          <div class="title-block">
            <span class="caps faint">
              Lavha {i + 1} / {ids.length}
            </span>
            <h1>{m.name}</h1>
          </div>
          <div class="info" style="margin-top:14px;background:linear-gradient(135deg,var(--accent-soft),var(--surface-2))">
            <div class="li-ic">
              <Icon n="palm" s={20} />
            </div>
            <p>{m.era}</p>
          </div>
          {list.length > 0 && (
            <section class="section">
              <div class="section-h">
                <h2>Shu lavhadagi sunnatlar</h2>
                <span class="small faint">{list.length} ta</span>
              </div>
              <div class="list">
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
        <h1>Davr lavhalari</h1>
      </div>
      <p class="muted">Rasululloh (s.a.v.) yashagan Madina: xurmozorlar, Uhud tog'i, loy-g'isht uylar va xurmo tanasidan ustunli ilk masjid. Har bir lavha — sunnat qayerda va qanday yashagani haqida.</p>
      <div class="grid2" style="margin-top:18px">
        {ids.map((k) => (
          <a key={k} href={`#lavha-${k}`} class="tap" style="display:block;border-radius:var(--r-m);overflow:hidden;background:var(--surface-2)">
            <div style="height:120px">
              <Scene id={k} still />
            </div>
            <div style="padding:10px 12px 12px">
              <b style="font-size:14px;display:block;line-height:1.25">{SCENES[k].name}</b>
              <small class="faint">{SUNNAHS.filter((s) => s.scene === k).length} sunnat</small>
            </div>
          </a>
        ))}
      </div>
    </div>
  );
}

