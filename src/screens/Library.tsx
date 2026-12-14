import { useMemo, useState } from "preact/hooks";
import { SUNNAHS } from "../data/index";
import { CATEGORIES, catById } from "../data/meta";
import type { CategoryId, Sunnah } from "../data/types";
import { dkey, today } from "../lib/dates";
import { go } from "../lib/router";
import { totals } from "../lib/stats";
import { useStore } from "../lib/store";
import { Scene } from "../scenes";
import { Icon } from "../ui/icons";
import { Empty } from "../ui/kit";

const norm = (s: string) =>
  s
    .toLowerCase()
    .replace(/[ʻʼ'‘’`]/g, "")
    .replace(/[«»"]/g, "");

function matches(s: Sunnah, q: string) {
  const hay = norm([s.title, s.short, s.steps.join(" "), s.hadith.uz, s.virtue, s.dua?.tr || "", s.dua?.uz || "", catById[s.cat].name].join(" "));
  return q
    .split(/\s+/)
    .filter(Boolean)
    .every((w) => hay.includes(w));
}

export function SunnahCard({ s, n }: { s: Sunnah; n?: number }) {
  return (
    <a class="li tap" href={`#sunnat-${s.id}`}>
      <div class="li-thumb">
        <Scene id={s.scene} still />
      </div>
      <div class="grow">
        <h3>{s.title}</h3>
        <p>{s.short}</p>
        <div class="row" style="gap:6px;margin-top:6px">
          <span class="tag" style="background:var(--surface-2);color:var(--text-2)">
            <Icon n={catById[s.cat].icon} s={12} /> {catById[s.cat].name}
          </span>
          {s.min && <span class="tag" style="background:var(--surface-2);color:var(--text-2)">~{s.min} daq</span>}
          {!!n && (
            <span class="tag">
              <Icon n="check" s={12} w={2.6} /> {n}
            </span>
          )}
        </div>
      </div>
    </a>
  );
}

export function Library({ cat }: { cat?: string }) {
  const st = useStore((s) => s);
  const [q, setQ] = useState("");
  const g = st.profile.gender;
  const t = useMemo(() => totals(st), [st.done]);
  const dk = dkey(today());
  const todayDone = new Set(Object.keys(st.done[dk] || {}).map((k) => k.slice(k.lastIndexOf(":") + 1)));
  const visible = SUNNAHS.filter((s) => !s.who || s.who === g);
  const qq = norm(q.trim());
  let list: Sunnah[] = [];
  if (qq) list = visible.filter((s) => matches(s, qq));
  else if (cat === "sevimli") list = st.favs.map((id) => visible.find((s) => s.id === id)).filter(Boolean) as Sunnah[];
  else if (cat) list = visible.filter((s) => s.cat === cat);
  const c = cat && cat !== "sevimli" ? catById[cat as CategoryId] : null;

  return (
    <div class="page">
      <div class="topbar">
        {cat ? (
          <button class="icon-btn" onClick={() => go("sunnatlar")} aria-label="Orqaga">
            <Icon n="chevron-left" s={20} />
          </button>
        ) : null}
        <h1>{c ? c.name : cat === "sevimli" ? "Sevimlilar" : "Sunnatlar"}</h1>
        <span class="tag">{cat ? list.length : visible.length} ta</span>
      </div>
      <div class="search">
        <Icon n="search" s={19} />
        <input class="input" type="search" placeholder="Sunnat, duo yoki hadis bo'yicha qidirish" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} aria-label="Qidirish" />
      </div>
      <div class="chips" style="margin-top:12px">
        <button class={`chip ${!cat ? "on" : ""}`} onClick={() => go("sunnatlar")}>
          Barchasi
        </button>
        <button class={`chip ${cat === "sevimli" ? "on" : ""}`} onClick={() => go("sunnatlar-sevimli")}>
          <Icon n="heart" s={15} /> Sevimlilar
        </button>
        {CATEGORIES.map((x) => (
          <button key={x.id} class={`chip ${cat === x.id ? "on" : ""}`} onClick={() => go(`sunnatlar-${x.id}`)}>
            <Icon n={x.icon} s={15} /> {x.name}
          </button>
        ))}
      </div>

      {c && <p class="muted" style="margin-top:14px">{c.desc}</p>}

      {!qq && !cat && (
        <>
          <a href="#lavhalar" class="card tap" style="display:block;padding:0;overflow:hidden;margin-top:18px;position:relative">
            <div style="height:132px">
              <Scene id="masjid" label="Ilk Masjidi Nabaviy" />
            </div>
            <div class="row" style="padding:12px 16px 14px">
              <div class="grow">
                <b style="font-size:16px" class="display">
                  Davr lavhalari
                </b>
                <div class="small muted">Sunnat yashagan Madina — 25 lavha</div>
              </div>
              <Icon n="arrow-right" s={20} />
            </div>
          </a>
          <section class="section">
            <div class="grid2 grid3 stagger">
              {CATEGORIES.map((x) => {
                const all = visible.filter((s) => s.cat === x.id);
                const got = all.filter((s) => t.perSunnah[s.id]).length;
                return (
                  <a key={x.id} class="cat tap" href={`#sunnatlar-${x.id}`}>
                    <div class="li-ic">
                      <Icon n={x.icon} s={21} />
                    </div>
                    <div>
                      <b>{x.name}</b>
                      <div class="row" style="gap:8px;margin-top:6px">
                        <small>{all.length} sunnat</small>
                        {got > 0 && (
                          <div class="hbar grow" style="height:5px">
                            <i style={`width:${(got / all.length) * 100}%`} />
                          </div>
                        )}
                      </div>
                    </div>
                  </a>
                );
              })}
            </div>
          </section>
          <section class="section">
            <div class="section-h">
              <h2>Eng oson boshlanadiganlar</h2>
              <span class="small faint">1–2 daqiqa</span>
            </div>
            <div class="list">
              {visible
                .filter((s) => (s.min || 9) <= 1)
                .slice(0, 8)
                .map((s) => (
                  <SunnahCard key={s.id} s={s} n={t.perSunnah[s.id]} />
                ))}
            </div>
          </section>
        </>
      )}

      {(qq || cat) && (
        <section class="section">
          {list.length ? (
            <div class="list">
              {list.map((s) => (
                <SunnahCard key={s.id} s={s} n={t.perSunnah[s.id]} />
              ))}
            </div>
          ) : cat === "sevimli" && !qq ? (
            <Empty icon="heart" title="Hali sevimlilar yo'q" text="Sunnat sahifasidagi yurakcha tugmasini bosing — u shu yerda saqlanadi." />
          ) : (
            <Empty icon="search" title="Hech narsa topilmadi" text="Boshqa so'z bilan qidirib ko'ring." />
          )}
        </section>
      )}
      {todayDone.size > 0 && !qq && !cat && (
        <p class="center small faint" style="margin-top:20px">
          Bugun {todayDone.size} xil sunnat bajarildi
        </p>
      )}
    </div>
  );
}
