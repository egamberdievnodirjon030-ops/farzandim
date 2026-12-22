import { SITUATIONS } from "../data/activities";
import { APP_HADITHS, byId } from "../data/index";
import { catById, SCENES } from "../data/meta";
import type { PrayerKey } from "../lib/prayer";
import { dkey, fmtHijri, fmtLong, hijri, today } from "../lib/dates";
import { useNow } from "../lib/hooks";
import { allDay, dayEntries, dayProgress, nextPrayer, nowMin, sceneForNow, specials, templateDay, timesFor, type Entry } from "../lib/planner";
import { fmt, PRAYER_NAMES } from "../lib/prayer";
import { go, sunnahHref } from "../lib/router";
import { streak, suggestion } from "../lib/stats";
import { isDone, savePlan, useStore, type State } from "../lib/store";
import { Scene, sceneKey } from "../scenes";
import { Icon, Logo } from "../ui/icons";
import { Check, Ring, toast } from "../ui/kit";
import { Lamp } from "../ui/lamp";
import { SoundButton } from "../ui/sound";
import { LookButton } from "../live/look";
import { markDone, SunnahRow, TimelineItem } from "../ui/timeline";
import { HadithStage } from "../art";
import { Stage } from "../ui/stage";
import { LiveArt } from "../live";
import { HadithBlock } from "./SunnahView";
import { MushafCard } from "../mushaf/card";
import { KunCard } from "../play/card";
import { dueKin } from "../lib/care";
import { KinRow } from "./Care";
import { AskChips } from "./Now";

export function entryStates(entries: Entry[], nm: number) {
  let cur = -1;
  entries.forEach((e, i) => {
    if (e.time <= nm) cur = i;
  });
  const nowIdx = cur >= 0 && nm - entries[cur].time <= 75 ? cur : -1;
  const nextIdx = nowIdx >= 0 ? -1 : cur + 1 < entries.length ? cur + 1 : -1;
  return entries.map((_, i) => (i === nowIdx ? "now" : i === nextIdx ? "next" : i <= cur ? "past" : "")) as ("past" | "now" | "next" | "")[];
}

function greeting(m: number) {
  if (m < 4 * 60) return "Osuda tun";
  if (m < 11 * 60) return "Xayrli tong";
  if (m < 17 * 60) return "Xayrli kun";
  if (m < 22 * 60) return "Xayrli kech";
  return "Osuda tun";
}

export function hadithOfDay(d: Date) {
  const n = Math.floor(d.getTime() / 86400000);
  return APP_HADITHS[(n * 37) % APP_HADITHS.length];
}

export function useApplyTemplate() {
  return (st: State, dk: string) => {
    savePlan(dk, templateDay(st));
    toast("Namunaviy kun tuzildi — xohlaganingizcha o'zgartiring");
  };
}

const ORDER: PrayerKey[] = ["fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha"];

/** Kun yo'li: olti vaqt va ular orasida quyosh (kechasi — oy) */
function DayPath({ st, now }: { st: State; now: Date }) {
  const t = timesFor(now, st);
  const m = nowMin(st, now);
  const next = ORDER.findIndex((k) => t[k] > m);
  let x = next === 0 ? 0 : 1;
  if (next > 0) {
    const a = t[ORDER[next - 1]];
    x = (next - 1 + (m - a) / Math.max(1, t[ORDER[next]] - a)) / 5;
  }
  const night = next <= 1 && !(next === 1 && t.sunrise - m < 6);
  const pct = `${(x * 100).toFixed(2)}%`;
  return (
    <div class="daypath">
      <div class="dp-track" aria-hidden="true">
        <i class="fill" style={`width:${pct}`} />
        {ORDER.map((k, i) => (
          <b key={k} class={`dot ${t[k] <= m ? "past" : ""}`} style={`left:${i * 20}%`} />
        ))}
        <span class={`dp-orb ${night ? "moon" : ""}`} style={`left:${pct}`} />
      </div>
      <div class="dp-cols">
        {ORDER.map((k, i) => (
          <div key={k} class={i === next ? "next" : ""}>
            {k === "sunrise" ? "Quyosh" : PRAYER_NAMES[k]}
            <b>{fmt(t[k])}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

/** Hozirgi vaqtning sunnatlari — har biri o'z jonli lavhasi bilan */
export function NowCard({ sid, dk, k, href }: { sid: string; dk: string; k: string; href: string }) {
  const s = byId[sid];
  const on = useStore((x) => isDone(x, dk, k));
  if (!s) return null;
  return (
    <article class="slide">
      <HadithStage k={sid} class="round">
        <div class="row" style="align-items:flex-end;gap:14px">
          <a class="grow" href={href}>
            <h3>{s.title}</h3>
            <p class="clamp2">{s.short}</p>
          </a>
          <Check on={on} onClick={() => markDone(dk, k, sid)} label={`${s.title} — ${on ? "bajarilgan" : "bajarildi deb belgilash"}`} />
        </div>
      </HadithStage>
    </article>
  );
}

export function Today() {
  const st = useStore((s) => s);
  const now = useNow(30000);
  const applyTemplate = useApplyTemplate();
  const d = today();
  const dk = dkey(d);
  const h = hijri(d, st.settings.hijriAdjust);
  const { scene, tod } = sceneForNow(st, now);
  const entries = dayEntries(d, st);
  const nm = nowMin(st, now);
  const states = entryStates(entries, nm);
  const prog = dayProgress(d, st);
  const np = nextPrayer(st, now);
  const sp = specials(d, h, st.profile.gender);
  const hasPlan = (st.plans[dk] || []).length > 0;
  const sk = streak(st);
  const hd = hadithOfDay(d);
  const sug = suggestion(st, d);
  const nowIdx = states.findIndex((x) => x === "now" || x === "next");
  const nowE = nowIdx >= 0 ? entries[nowIdx] : null;
  const ratio = prog.total ? prog.done / prog.total : 0;
  const msg = !prog.total
    ? "Rejangizni tuzing"
    : prog.done === 0
      ? "Birinchisini boshlang"
      : ratio < 0.5
        ? "Yaxshi boshlanish!"
        : ratio < 1
          ? "Oz qoldi, davom eting"
          : "Bugun to'liq bajarildi!";
  const kin = st.care.kin.on ? dueKin(st.care.kin.people) : [];
  const left = Math.max(0, Math.round(np.left));
  const lh = Math.floor(left / 60);
  const lm = left % 60;

  return (
    <div class="page flush">
      <Stage as="header" class="window shade-t">
        <Scene id={scene} tod={tod} label={SCENES[scene].name} eager fps={40} focus={0.62} tall />
        <div class="on-photo">
          <div class="row" style="gap:8px">
            <span class="wordmark">
              <Logo s={30} /> Ihyo
            </span>
            <LookButton k={sceneKey(scene, tod)} title={SCENES[scene].name} />
            <SoundButton />
            <a class="icon-btn glass" href="#sozlamalar" aria-label="Sozlamalar">
              <Icon n="sliders" s={20} />
            </a>
          </div>
          <div class="when">
            <p class="hi">
              {greeting(nm)}
              {st.profile.name ? `, ${st.profile.name}` : ""}
            </p>
            <h1 class="left num">
              {lh > 0 && (
                <>
                  {lh}
                  <small>soat</small>{" "}
                </>
              )}
              {(lm > 0 || !lh) && (
                <>
                  {lm}
                  <small>daqiqa</small>
                </>
              )}
            </h1>
            <p class="to">{np.key === "sunrise" ? "quyosh chiqishigacha" : `${PRAYER_NAMES[np.key].toLowerCase()} namozigacha`}</p>
            <p class="date">
              {fmtLong(d)} · {fmtHijri(h)}
            </p>
          </div>
          <DayPath st={st} now={now} />
        </div>
      </Stage>

      <div class="pad">
        <div class="today-sum">
          <Ring v={ratio} size={72} w={7}>
            <b class="num" style="font-size:20px">{prog.done}</b>
            <span class="tiny faint num">/{prog.total}</span>
          </Ring>
          <div class="grow">
            <h2>{msg}</h2>
            <p class="small muted" style="margin-top:2px">
              {!prog.total ? "Har ishingizga mos sunnat topiladi" : prog.total > 15 && ratio < 1 ? `${prog.total} ta imkoniyat bor, hammasi shart emas` : `Bugun ${prog.total} ta sunnat`}
            </p>
          </div>
          <a href="#natija" class="lampbox" aria-label={`Ketma-ket ${sk} kun`}>
            <Lamp n={sk} />
            <span>
              <b>{sk}</b>kun
            </span>
          </a>
        </div>

        {st.care.ask.on && (
          <section class="section">
            <div class="section-h">
              <h2>Hozir nima bilan bandsiz?</h2>
              <a class="link" href="#eslatmalar">
                Eslatmalar
              </a>
            </div>
            <AskChips />
          </section>
        )}

        {sp.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>{sp[0].reason}</h2>
            </div>
            <div class="card" style="padding:5px 16px">
              {sp.map((s) => (
                <SunnahRow key={s.id} sid={s.id} dk={dk} k={`s:${s.id}`} sub={s.reason === sp[0].reason ? undefined : s.reason} />
              ))}
            </div>
          </section>
        )}

        {!hasPlan && (
          <section class="section">
            <div class="card">
              <h3 class="display" style="font-size:20px">Bugungi rejangizni tuzing</h3>
              <p class="muted" style="margin-top:6px;font-size:15px">
                Kunlik ishlaringizni kiriting. Ilova har biriga mos sunnatni topib, eng oson bajarish yo'lini ko'rsatadi.
              </p>
              <div class="row" style="margin-top:16px">
                <button class="btn sm grow" onClick={() => applyTemplate(st, dk)}>
                  Namunaviy kun
                </button>
                <button class="btn sm line grow" onClick={() => go(`reja-${dk}`)}>
                  O'zim tuzaman
                </button>
              </div>
            </div>
          </section>
        )}

        {nowE && nowE.sunnahs.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>{states[nowIdx] === "now" ? `Hozir: ${nowE.title}` : `Keyingisi: ${nowE.title}`}</h2>
              <span class="small faint num">{fmt(nowE.time)}</span>
            </div>
            <div class="rail slides">
              {nowE.sunnahs.map((s) => (
                <NowCard key={s} sid={s} dk={dk} k={nowE.prefix + s} href={sunnahHref(s, nowE.tod)} />
              ))}
            </div>
          </section>
        )}

        {kin.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>Silai rahm</h2>
              <a class="link" href="#eslatmalar">
                Yaqinlarim
              </a>
            </div>
            <div class="card" style="padding:4px 16px">
              {kin.slice(0, 3).map((p) => (
                <KinRow key={p.id} p={p} due />
              ))}
            </div>
          </section>
        )}

        <section class="section">
          <KunCard />
        </section>

        <section class="section">
          <MushafCard />
        </section>

        {entries.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>Kun tartibi</h2>
              <a class="link" href={`#reja-${dk}`}>
                Tahrirlash
              </a>
            </div>
            <div class="tl">
              {entries.map((e, i) => (
                <TimelineItem key={e.key} e={e} dk={dk} state={states[i]} open={false} />
              ))}
            </div>
          </section>
        )}

        <section class="section">
          <div class="section-h">
            <h2>Kun davomida</h2>
          </div>
          <div class="card" style="padding:5px 16px">
            {allDay(st).map((s) => (
              <SunnahRow key={s} sid={s} dk={dk} k={`d:${s}`} />
            ))}
          </div>
        </section>

        <section class="section">
          <div class="section-h">
            <h2>Kutilmagan vaziyatlar</h2>
          </div>
          <div class="rail">
            {SITUATIONS.filter((x) => byId[x.id]).map((x) => (
              <a key={x.id} class="sit photo shade-b tap" href={`#sunnat-${x.id}`}>
                <LiveArt k={x.id} still />
                <span>{x.title}</span>
              </a>
            ))}
          </div>
        </section>

        {sug && (
          <section class="section">
            <div class="section-h">
              <h2>Bugun amal qiling</h2>
              <a class="link" href={`#sunnatlar-${sug.cat}`}>
                {catById[sug.cat].name}
              </a>
            </div>
            <HadithStage k={sug.id} class="bleed">
              <a href={`#sunnat-${sug.id}`}>
                <h3>{sug.title}</h3>
                <p>{sug.short}</p>
              </a>
            </HadithStage>
          </section>
        )}

        {hd && (
          <section class="section">
            <div class="section-h">
              <h2>Kun hadisi</h2>
              <a class="link" href="#hadislar-ilova">
                Barchasi
              </a>
            </div>
            <HadithBlock h={hd.h} art={hd.k} sid={hd.sid} />
          </section>
        )}
        <p class="center small faint" style="margin:32px 0 8px">«Albatta, sizlar uchun Rasulullohda go'zal namuna bor» (Ahzob, 21)</p>
      </div>
    </div>
  );
}
