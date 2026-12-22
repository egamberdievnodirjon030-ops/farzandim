import { useLayoutEffect, useMemo, useRef, useState } from "preact/hooks";
import { SUNNAHS } from "../data/index";
import { CATEGORIES, catById } from "../data/meta";
import type { CategoryId, Sunnah } from "../data/types";
import { dkey, today } from "../lib/dates";
import { go } from "../lib/router";
import { totals } from "../lib/stats";
import { useStore } from "../lib/store";
import { LiveArt } from "../live";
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

export function SunnahCard({ s, n, cat }: { s: Sunnah; n?: number; cat?: boolean }) {
  return (
    <a class="srow tap" href={`#sunnat-${s.id}`}>
      <div class="photo">
        <LiveArt k={s.id} still />
      </div>
      <div class="grow">
        <h3>{s.title}</h3>
        <p class="clamp2">{s.short}</p>
        {(cat || s.min || !!n) && (
          <div class="meta">
            {!!n && (
              <span class="ok">
                <Icon n="check" s={13} w={2.6} /> {n} kun
              </span>
            )}
            {cat && <span>{catById[s.cat].name}</span>}
            {s.min && <span>{s.min} daq</span>}
          </div>
        )}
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

  const chips = useRef<HTMLDivElement>(null);
  // tanlangan bo'lim chiziqda ko'rinib tursin
  useLayoutEffect(() => {
    const box = chips.current;
    const on = box?.querySelector<HTMLElement>(".chip.on");
    if (box && on) box.scrollLeft = Math.max(0, on.offsetLeft - box.offsetLeft - (box.clientWidth - on.offsetWidth) / 2);
  }, [cat]);

  return (
    <div class="page">
      <div class="topbar">
        {cat ? (
          <button class="icon-btn" onClick={() => go("sunnatlar")} aria-label="Orqaga">
            <Icon n="chevron-left" s={20} />
          </button>
        ) : null}
        <h1>{c ? c.name : cat === "sevimli" ? "Sevimlilar" : "Sunnatlar"}</h1>
        <span class="count">{cat || qq ? list.length : visible.length} ta</span>
      </div>
      <div class="search">
        <Icon n="search" s={19} />
        <input class="input" type="search" placeholder="Sunnat yoki duo izlash" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} aria-label="Qidirish" />
      </div>
      <div class="chips" style="margin-top:12px" ref={chips}>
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

      {!qq && !cat && (
        <>
          <section style="margin-top:20px">
            <div class="cats">
              {CATEGORIES.map((x) => {
                const all = visible.filter((s) => s.cat === x.id);
                const got = all.filter((s) => t.perSunnah[s.id]).length;
                return (
                  <a key={x.id} class="cat photo shade-b tap" href={`#sunnatlar-${x.id}`}>
                    <LiveArt k={x.art} still />
                    <div class="over">
                      <b>{x.name}</b>
                      <small>
                        {got > 0 ? `${got}/${all.length}` : `${all.length} sunnat`}
                        {got > 0 && (
                          <span class="hbar">
                            <i style={`width:${(got / all.length) * 100}%`} />
                          </span>
                        )}
                      </small>
                    </div>
                  </a>
                );
              })}
            </div>
          </section>
          <section class="section">
            <a href="#lavhalar" class="pcard tap">
              <div class="photo wide shade-b">
                <Scene id="study" label="Suffa soyaboni" />
                <div class="over">
                  <h3>Sunnat yashagan Madina</h3>
                  <p>25 ta jonli lavha va tarixiy izohlar</p>
                </div>
              </div>
            </a>
          </section>
          <section class="section">
            <div class="section-h">
              <h2>Eng oson boshlanadiganlar</h2>
              <span class="small faint">bir daqiqada</span>
            </div>
            <div class="group">
              {visible
                .filter((s) => (s.min || 9) <= 1)
                .slice(0, 8)
                .map((s) => (
                  <SunnahCard key={s.id} s={s} n={t.perSunnah[s.id]} cat />
                ))}
            </div>
          </section>
        </>
      )}

      {(qq || cat) && (
        <section style="margin-top:18px">
          {list.length ? (
            <div class="group">
              {list.map((s) => (
                <SunnahCard key={s.id} s={s} n={t.perSunnah[s.id]} cat={!c} />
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
