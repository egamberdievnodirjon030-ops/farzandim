import { useMemo } from "preact/hooks";
import { byId } from "../data/index";
import { CATEGORIES } from "../data/meta";
import { addDays, dkey, fmtDate, today, WEEKDAYS_SHORT } from "../lib/dates";
import { badges, bestStreak, doneCount, streak, totals } from "../lib/stats";
import { useStore } from "../lib/store";
import { Icon } from "../ui/icons";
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
  const lampGlow = Math.min(1, sk / 40);

  return (
    <div class="page">
      <div class="topbar">
        <h1>Natijalar</h1>
      </div>

      <div class="card green" style="position:relative;overflow:hidden">
        <div class="pattern" />
        <div class="row" style="position:relative;gap:18px">
          <div style="position:relative;width:92px;height:92px;flex:none;display:grid;place-items:center">
            <div style={`position:absolute;inset:-10px;border-radius:50%;background:radial-gradient(circle,rgba(243,199,106,${0.25 + lampGlow * 0.45}),transparent 70%)`} class="a-glow" />
            <svg viewBox="0 0 64 64" width="84" height="84" aria-hidden="true">
              <path d="M8 40Q20 48 36 48Q50 48 56 38Q52 30 38 29Q24 29 16 33L8 34Z" fill="#c98b52" />
              <path d="M55 37q8-2 6-11" stroke="#c98b52" stroke-width="3.4" fill="none" stroke-linecap="round" />
              <ellipse cx="34" cy="31" rx="7" ry="2" fill="#7a4a24" />
              <path d="M24 48h20v3H24z" fill="#a66b3a" />
              <path class="a-flicker" d={`M10 34q-6-${8 + lampGlow * 8} 1-${18 + lampGlow * 10}q3 ${8 + lampGlow * 4} 6 ${12 + lampGlow * 2}q2 6-7 6z`} fill="#ffc24a" opacity={sk ? 1 : 0.35} />
              <path class="a-flicker" d="M11 33q-2-4 1-9q1.5 4 2.5 5.5q.5 3-3.5 3.5z" fill="#fff3c4" opacity={sk ? 1 : 0.4} />
            </svg>
          </div>
          <div class="grow">
            <div class="caps" style="opacity:.75">{sk ? "Chiroq yonib turibdi" : "Bugun chiroqni yoqing"}</div>
            <div class="display" style="font-size:44px;line-height:1">
              {sk} <span style="font-size:18px">kun</span>
            </div>
            <p class="small muted" style="margin-top:4px">
              Eng uzun: {best} kun · Faol kunlar: {t.activeDays}
            </p>
          </div>
        </div>
        <p class="small" style="position:relative;margin-top:14px;opacity:.85">
          «Allohga eng sevimli amal — oz bo'lsa ham, doimiy qilinganidir» (Buxoriy, 6464; Muslim, 783).
        </p>
      </div>

      <div class="grid2" style="margin-top:12px">
        <div class="card" style="margin:0">
          <div class="caps faint">Jami amal</div>
          <div class="display" style="font-size:30px;margin-top:4px">{t.total}</div>
        </div>
        <div class="card" style="margin:0">
          <div class="caps faint">Xil sunnat</div>
          <div class="display" style="font-size:30px;margin-top:4px">{t.unique}</div>
        </div>
        <div class="card" style="margin:0">
          <div class="caps faint">Zikrlar</div>
          <div class="display" style="font-size:30px;margin-top:4px">{t.tasbih.toLocaleString("ru-RU")}</div>
        </div>
        <div class="card" style="margin:0">
          <div class="caps faint">Nishonlar</div>
          <div class="display" style="font-size:30px;margin-top:4px">
            {got}
            <span class="faint" style="font-size:16px">
              /{bs.length}
            </span>
          </div>
        </div>
      </div>

      <section class="section">
        <div class="section-h">
          <h2>So'nggi 7 kun</h2>
        </div>
        <div class="card">
          <div class="bars">
            {week.map((d, i) => (
              <div key={i} class={`bar ${i === 6 ? "today" : ""}`}>
                <em>{wv[i] || ""}</em>
                <i style={`height:${Math.max(4, (wv[i] / wmax) * 100)}%;animation-delay:${i * 0.05}s`} />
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
        </div>
        <div class="grid2 grid3" style="grid-template-columns:repeat(3,1fr)">
          {bs.map((b) => (
            <div key={b.id} class={`badge ${b.got ? "" : "off"}`}>
              <div class="medal">
                <Icon n={b.icon} s={24} w={2} />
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
                  <span class="row" style="gap:6px;font-weight:700">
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
          <div class="list">
            {top.map(([id, n], i) => (
              <a key={id} class="li tap" href={`#sunnat-${id}`}>
                <span class="num-badge">{i + 1}</span>
                <div class="grow">
                  <h3>{byId[id]?.title}</h3>
                </div>
                <span class="tag">{n} kun</span>
              </a>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
