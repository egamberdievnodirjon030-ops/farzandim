import { SITUATIONS } from "../data/activities";
import { APP_HADITHS, byId, GRADE_NAMES, refLabel } from "../data/index";
import { catById, SCENES } from "../data/meta";
import { dkey, fmtHijri, fmtLong, hijri, today } from "../lib/dates";
import { fmtLeft, useNow } from "../lib/hooks";
import { allDay, dayEntries, dayProgress, nextPrayer, nowMin, sceneForNow, specials, templateDay, type Entry } from "../lib/planner";
import { PRAYER_NAMES } from "../lib/prayer";
import { go, sunnahHref } from "../lib/router";
import { streak, suggestion } from "../lib/stats";
import { savePlan, useStore, type State } from "../lib/store";
import { isDarkScene, Scene, TOD_NAMES, todAware } from "../scenes";
import { Icon, Logo } from "../ui/icons";
import { Ring, toast } from "../ui/kit";
import { SoundButton } from "../ui/sound";
import { SunnahRow, TimelineItem } from "../ui/timeline";
import { HadithArt } from "../art";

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

export function Today() {
  const st = useStore((s) => s);
  const now = useNow(30000);
  const applyTemplate = useApplyTemplate();
  const d = today();
  const dk = dkey(d);
  const h = hijri(d, st.settings.hijriAdjust);
  const { scene, tod } = sceneForNow(st, now);
  const dark = isDarkScene(scene, tod);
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
      ? "Birinchi sunnatdan boshlang"
      : ratio < 0.5
        ? "Yaxshi boshlanish!"
        : ratio < 1
          ? "Oz qoldi — davom eting"
          : "Bugun to'liq bajarildi!";

  return (
    <div class="page flush">
      <header class={`hero with-card ${dark ? "dark" : ""}`} style="height:372px">
        <Scene id={scene} tod={tod} top={60} label={SCENES[scene].name} />
        <div class="hero-in">
          <div class="row">
            <Logo s={30} />
            <b class="display" style="font-size:22px;flex:1">Ihyo</b>
            <SoundButton />
            <a class="icon-btn glass" href="#sozlamalar" aria-label="Sozlamalar">
              <Icon n="sliders" s={20} />
            </a>
          </div>
          <div class="greet up">
            <div class="row" style="gap:8px;flex-wrap:wrap;margin-bottom:12px">
              <span class="pill">
                <Icon n="calendar" s={15} /> {fmtLong(d)}
              </span>
              <span class="pill">
                <Icon n="crescent" s={15} /> {fmtHijri(h)}
              </span>
            </div>
            <p style="font-weight:700;opacity:.82;margin-bottom:2px">
              {greeting(nm)}
              {st.profile.name ? `, ${st.profile.name}` : ""}
            </p>
            <h1>Assalomu alaykum</h1>
          </div>
        </div>
      </header>

      <div class="pad stagger">
        <div class="card now-card">
          <div class="row" style="gap:16px">
            <Ring v={ratio} size={78} w={8}>
              <b style="font-size:21px">{prog.done}</b>
              <span class="tiny faint">/ {prog.total}</span>
            </Ring>
            <div class="grow">
              <div class="caps" style="color:var(--primary)">Bugungi sunnatlar</div>
              <div style="font-weight:800;font-size:17px;line-height:1.25;margin-top:2px">{msg}</div>
              <div class="small muted row" style="gap:6px;margin-top:6px">
                <Icon n="clock" s={15} />
                <span>
                  {PRAYER_NAMES[np.key]}gacha <b>{fmtLeft(np.left)}</b>
                </span>
              </div>
            </div>
            <a href="#natija" class="center" style="flex:none" aria-label={`${sk} kun ketma-ket`}>
              <div class="li-ic" style={`margin:0 auto;background:var(--accent-soft);color:var(--accent-ink);${sk ? "box-shadow:0 0 22px rgba(224,189,106,.55)" : ""}`}>
                <Icon n="lamp" s={22} />
              </div>
              <b style="display:block;margin-top:4px;font-size:15px">{sk}</b>
              <span class="tiny faint">kun</span>
            </a>
          </div>
        </div>

        {sp.length > 0 && (
          <section class="section">
            <div class="banner">
              <div class="pattern" />
              <div style="position:relative">
                <span class="tag">
                  <Icon n="star" s={13} /> Bugun alohida kun
                </span>
                <h2 class="display" style="font-size:22px;margin-top:8px">{sp[0].reason}</h2>
              </div>
            </div>
            <div class="card" style="margin-top:-14px;padding-top:20px;border-top-left-radius:0;border-top-right-radius:0">
              {sp.map((s) => (
                <SunnahRow key={s.id} sid={s.id} dk={dk} k={`s:${s.id}`} sub={s.reason} />
              ))}
            </div>
          </section>
        )}

        {!hasPlan && (
          <section class="section">
            <div class="card soft" style="position:relative;overflow:hidden">
              <div class="row" style="align-items:flex-start;gap:14px">
                <div class="li-ic" style="background:var(--surface)">
                  <Icon n="wand" s={22} />
                </div>
                <div class="grow">
                  <h3 style="font-size:17px">Bugungi rejangizni tuzing</h3>
                  <p class="small muted" style="margin-top:4px">
                    Kunlik ishlaringizni kiriting — ilova har biriga mos sunnatni topib, eng oson bajarish yo'lini ko'rsatadi.
                  </p>
                </div>
              </div>
              <div class="row" style="margin-top:14px">
                <button class="btn sm grow" onClick={() => applyTemplate(st, dk)}>
                  <Icon n="wand" s={16} /> Namunaviy kun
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
              <h2>{states[nowIdx] === "now" ? "Hozir" : "Navbatda"}</h2>
              <span class="small faint">{nowE.title}</span>
            </div>
            <div class="card" style="padding:0;overflow:hidden">
              <a href={sunnahHref(nowE.sunnahs[0], nowE.tod)} style="display:block;height:150px;position:relative">
                <Scene id={nowE.scene} tod={nowE.tod} top={-50} label={`${SCENES[nowE.scene].name} — ${TOD_NAMES[nowE.tod]}`} />
                <span
                  class={`tag ${isDarkScene(nowE.scene, nowE.tod) ? "" : "glass"}`}
                  style={`position:absolute;left:12px;bottom:12px;${isDarkScene(nowE.scene, nowE.tod) ? "background:rgba(255,255,255,.16);color:#fff;backdrop-filter:blur(8px)" : ""}`}
                >
                  <Icon n={nowE.icon} s={13} /> {SCENES[nowE.scene].name}
                  {todAware(nowE.scene) ? ` · ${TOD_NAMES[nowE.tod]}` : ""}
                </span>
              </a>
              <div style="padding:6px 16px 10px">
                {nowE.sunnahs.slice(0, 4).map((s) => (
                  <SunnahRow key={s} sid={s} dk={dk} k={nowE.prefix + s} tod={nowE.tod} />
                ))}
              </div>
            </div>
          </section>
        )}

        {entries.length > 0 && (
          <section class="section">
            <div class="section-h">
              <h2>Kun yo'l xaritasi</h2>
              <a class="link" href={`#reja-${dk}`}>
                Tahrirlash
              </a>
            </div>
            <div class="tl">
              {entries.map((e, i) => (
                <TimelineItem key={e.key} e={e} dk={dk} state={states[i]} open={states[i] === "now"} banner={!(i === nowIdx && e.sunnahs.length > 0)} />
              ))}
            </div>
          </section>
        )}

        <section class="section">
          <div class="section-h">
            <h2>Kun davomida</h2>
            <span class="small faint">vaqtga bog'liq emas</span>
          </div>
          <div class="card">
            {allDay(st).map((s) => (
              <SunnahRow key={s} sid={s} dk={dk} k={`d:${s}`} />
            ))}
          </div>
        </section>

        {sug && (
          <section class="section">
            <div class="section-h">
              <h2>Bugun tiriltiring</h2>
              <span class="small faint">{catById[sug.cat].name}</span>
            </div>
            <a href={`#sunnat-${sug.id}`} class="card tap" style="display:block;padding:0;overflow:hidden">
              <div style="height:150px">
                <Scene id={sug.scene} label={SCENES[sug.scene].name} />
              </div>
              <div style="padding:14px 16px 16px">
                <h3 style="font-size:18px" class="display">
                  {sug.title}
                </h3>
                <p class="small muted" style="margin-top:4px">
                  {sug.short}
                </p>
                <div class="row" style="margin-top:10px;color:var(--primary);font-weight:700;font-size:14px">
                  Qanday bajariladi <Icon n="arrow-right" s={16} />
                </div>
              </div>
            </a>
          </section>
        )}

        <section class="section">
          <div class="section-h">
            <h2>Hozir nima bo'lyapti?</h2>
          </div>
          <div class="chips" style="gap:10px">
            {SITUATIONS.filter((x) => byId[x.id]).map((x) => (
              <a key={x.id} class="sit tap" href={`#sunnat-${x.id}`}>
                <div class="li-ic">
                  <Icon n={x.icon} s={19} />
                </div>
                <span>{x.title}</span>
              </a>
            ))}
          </div>
        </section>

        {hd && (
          <section class="section">
            <div class="section-h">
              <h2>Kun hadisi</h2>
              <a class="link" href="#hadislar-ilova">
                Barchasi
              </a>
            </div>
            <a href={`#sunnat-${hd.sid}`} class="hadith tap has-art" style="display:block">
              <HadithArt k={hd.k} />
              <span class="quote-mark">“</span>
              <p class="ar">{hd.h.ar}</p>
              <p class="uz">{hd.h.uz}</p>
              {hd.h.by && <p class="by">— {hd.h.by}</p>}
              <div class="refs">
                {hd.h.refs.map((r, i) => (
                  <span key={i} class="tag">
                    {refLabel(r)}
                  </span>
                ))}
                <span class="tag gold">{GRADE_NAMES[hd.h.g]}</span>
              </div>
            </a>
          </section>
        )}
        <p class="center tiny faint" style="margin:28px 0 8px">
          «Albatta, sizlar uchun Rasulullohda go'zal namuna bor» — Ahzob, 21
        </p>
      </div>
    </div>
  );
}
