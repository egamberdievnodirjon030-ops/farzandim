import { useMemo } from "preact/hooks";
import { byId } from "../data/index";
import { CATEGORIES } from "../data/meta";
import { addDays, dkey, fmtDate, today, WEEKDAYS_SHORT } from "../lib/dates";
import { badges, bestStreak, doneCount, streak, totals } from "../lib/stats";
import { useStore } from "../lib/store";
import { LiveArt } from "../live";
import { Icon } from "../ui/icons";
import { Stage } from "../ui/stage";
import { Empty } from "../ui/kit";

export function Progress() {
  const st = useStore((s) => s);
  const t = useMemo(() => totals(st), [st.done, st.tasbih]);
  const sk = streak(st);
  const best = Math.max(sk, bestStreak(st));
  const t0 = today();
  const week = Array.from({ length: 7 }, (_, i) => addDays(t0, i - 6));
  const wv = week.map((d) => doneCount(st, dkey(d)));
  const wmax = Math.max(4, ...wv);
  // 12 hafta: dushanbadan boshlanadigan ustunlar
  const start = addDays(t0, -(7 * 11 + ((t0.getDay() + 6) % 7)));
  const heat = Array.from({ length: 84 }, (_, i) => addDays(start, i));
  const lvl = (n: number) => (n === 0 ? 0 : n < 3 ? 1 : n < 6 ? 2 : n < 10 ? 3 : 4);
  const top = Object.entries(t.perSunnah)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5);
  const cmax = Math.max(1, ...Object.values(t.perCat).map((x) => x || 0));
  const bs = badges(st);
  const got = bs.filter((b) => b.got).length;

  return (
    <div class="page">
      <div class="topbar">
        <h1>Natijalar</h1>
      </div>

      <Stage class="streak bleed">
        <LiveArt k={sk ? "namozdan-keyingi-zikr" : "doimiy-amal"} tall eager />
        <div class="stage-t">
          <div class="n num">
            {sk} <small>kun ketma-ket</small>
          </div>
          <p style="margin-top:10px;font-size:15px;color:rgba(255,255,255,.92)">
            {sk ? `Chirog'ingiz yonib turibdi. Eng uzun davr ${best} kun.` : "Bugun bitta sunnat bajaring — chiroq yonadi."}
          </p>
        </div>
      </Stage>
      <p class="center muted" style="font:400 16.5px/1.5 var(--f-read);margin:16px 10px 4px;text-wrap:balance">
        «Allohga eng sevimli amal — oz bo'lsa ham, doimiy qilinganidir»
        <span class="small faint" style="display:block;font-family:var(--f-ui);margin-top:2px">Buxoriy, 6464; Muslim, 783</span>
      </p>

      <div class="stats">
        <div>
          <b>{t.total}</b>amal
        </div>
        <div>
          <b>{t.unique}</b>xil sunnat
        </div>
        <div>
          <b>{t.tasbih.toLocaleString("ru-RU")}</b>zikr
        </div>
        <div>
          <b>{t.activeDays}</b>faol kun
        </div>
      </div>

      <section class="section">
        <div class="section-h">
          <h2>So'nggi 7 kun</h2>
        </div>
        <div class="card">
          <div class={`bars ${wv.some(Boolean) ? "" : "empty"}`}>
            {!wv.some(Boolean) && <p>Bajargan sunnatlaringiz shu yerda ko'rinadi</p>}
            {week.map((d, i) => (
              <div key={i} class={`bar ${i === 6 ? "today" : ""}`}>
                <span>
                  <em>{wv[i] || ""}</em>
                  <i class={wv[i] ? "" : "z"} style={`height:${wv[i] ? (wv[i] / wmax) * 84 : 3}%;animation-delay:${i * 0.05}s`} />
                </span>
                <small>{WEEKDAYS_SHORT[d.getDay()]}</small>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section class="section">
        <div class="section-h">
          <h2>12 hafta</h2>
          <span class="small faint">
            {fmtDate(start)} — bugun
          </span>
        </div>
        <div class="card">
          <div class="heat" aria-label="12 haftalik faollik xaritasi">
            {heat.map((d) => {
              const n = d > t0 ? -1 : doneCount(st, dkey(d));
              return <i key={dkey(d)} data-l={n < 0 ? undefined : lvl(n)} style={n < 0 ? "opacity:.3" : undefined} title={`${fmtDate(d)}: ${Math.max(0, n)}`} />;
            })}
          </div>
          <div class="row tiny faint" style="justify-content:flex-end;gap:4px;margin-top:10px">
            Kam
            {[0, 1, 2, 3, 4].map((l) => (
              <i key={l} data-l={l} style="width:11px;height:11px;border-radius:3px;display:inline-block" class="heat-key" />
            ))}
            Ko'p
          </div>
        </div>
      </section>

      <section class="section">
        <div class="section-h">
          <h2>Nishonlar</h2>
          <span class="small faint num">
            {got}/{bs.length}
          </span>
        </div>
        <div class="card badges">
          {bs.map((b) => (
            <div key={b.id} class={`badge ${b.got ? "" : "off"}`}>
              <div class="medal">
                <Icon n={b.got ? b.icon : "lock"} s={b.got ? 26 : 21} w={1.9} />
              </div>
              <b>{b.title}</b>
              <small>{b.desc}</small>
            </div>
          ))}
        </div>
      </section>

      <section class="section">
        <div class="section-h">
          <h2>Bo'limlar bo'yicha</h2>
        </div>
        {t.total === 0 ? (
          <div class="card">
            <Empty icon="chart" title="Hali ma'lumot yo'q" text="Sunnatlarni belgilang — bu yerda qaysi yo'nalishda ko'proq amal qilayotganingiz ko'rinadi." />
          </div>
        ) : (
          <div class="card col" style="gap:12px">
            {CATEGORIES.filter((c) => t.perCat[c.id]).map((c) => (
              <div key={c.id}>
                <div class="row small" style="justify-content:space-between;margin-bottom:5px">
                  <span class="row" style="gap:7px;font-weight:500">
                    <Icon n={c.icon} s={15} /> {c.name}
                  </span>
                  <span class="faint">{t.perCat[c.id]}</span>
                </div>
                <div class="hbar">
                  <i style={`width:${((t.perCat[c.id] || 0) / cmax) * 100}%`} />
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {top.length > 0 && (
        <section class="section">
          <div class="section-h">
            <h2>Eng ko'p tiriltirilganlar</h2>
          </div>
          <div class="group">
            {top.map(([id, n]) => (
              <a key={id} class="srow tap" href={`#sunnat-${id}`}>
                <div class="photo" style="width:76px;height:57px">
                  <LiveArt k={id} still />
                </div>
                <div class="grow">
                  <h3>{byId[id]?.title}</h3>
                </div>
                <span class="small muted num" style="padding-right:6px">{n} kun</span>
              </a>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
