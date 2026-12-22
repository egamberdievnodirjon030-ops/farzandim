import { useEffect, useRef, useState } from "preact/hooks";
import { ADHAN_LINES, ADHAN_SOURCE, AFTER_ADHAN, CUSTOM_ID, MUEZZINS, muezzinById } from "../data/adhan";
import { dkey, today } from "../lib/dates";
import {
  ADHAN_PRAYERS,
  adhanState,
  closeAdhan,
  isSaved,
  pauseAdhan,
  playAdhan,
  removeCustom,
  resumeAdhan,
  saveCustom,
  setAdhanVolume,
  stopAdhan,
  stopNativeAdhan,
  useAdhan,
  type AdhanPrayer,
} from "../lib/adhan";
import { APP_URL, NET_TEXT, probeNet, useBlocked } from "../lib/net";
import { isNative, Native, type NativeStatus } from "../lib/native";
import { PRAYER_TOD, timesFor, todNow } from "../lib/planner";
import { fmt, PRAYER_NAMES } from "../lib/prayer";
import { sunnahHref } from "../lib/router";
import { getState, isDone, setState, useStore } from "../lib/store";
import { Scene } from "../scenes";
import { Icon } from "./icons";
import { Seg, Sheet, toast, Toggle } from "./kit";
import { markDone } from "./timeline";

const muezzinName = (id: string) => (id === CUSTOM_ID ? "O'z azoningiz" : muezzinById[id]?.name || "Azon");
/** Yuklab bo'lmaganda qisqa holat matni */
const failText = (why: string | null) =>
  why === "blocked"
    ? "Bu oynada azon ovozi ochilmaydi"
    : why === "offline"
      ? "Internet yo'q — azon yuklanmadi"
      : why === "custom"
        ? "Faylingiz topilmadi — qaytadan qo'shing"
        : "Manba javob bermadi — qayta bosing";

/** O'z azon faylingizni tekshirib saqlash va tanlash */
async function addCustomAdhan(f: File, fajr?: boolean) {
  if (!f.type.startsWith("audio/") && !/\.(mp3|m4a|aac|ogg|wav|opus)$/i.test(f.name)) {
    toast("Bu audio fayl emas");
    return false;
  }
  if (f.size > 25 * 1024 * 1024) {
    toast("Fayl juda katta (25 MB dan oshmasin)");
    return false;
  }
  await saveCustom(f);
  setState((s) => {
    if (fajr) s.settings.fajrMuezzin = CUSTOM_ID;
    else s.settings.muezzin = CUSTOM_ID;
  });
  return true;
}

/** Tashqi ulanish yopiq oynada: o'z azoningizni qo'shib, shu yerning o'zida eshitish */
function BlockedAdhan({ prayer, play }: { prayer: AdhanPrayer | null; play: boolean }) {
  const file = useRef<HTMLInputElement>(null);
  const onFile = async (e: Event) => {
    const f = (e.target as HTMLInputElement).files?.[0];
    (e.target as HTMLInputElement).value = "";
    if (!f || !(await addCustomAdhan(f, prayer === "fajr"))) return;
    toast("Azoningiz qo'shildi");
    if (play) void playAdhan(prayer, { muezzin: CUSTOM_ID });
  };
  return (
    <div class="info" style="margin-bottom:14px">
      <div class="li-ic">
        <Icon n="info" s={20} />
      </div>
      <div>
        <b>Azon yozuvlari bu oynada ochilmaydi</b>
        <p class="small">
          {NET_TEXT.blockedWhere} Ilovaning o'z saytida yoki telefonga o'rnatilgan ilovada azon o'zi yangraydi. Hozir eshitish uchun telefoningizdagi sevimli azon faylini qo'shing — u shu yerda ham yangraydi.
        </p>
        <div class="row" style="gap:8px;margin-top:10px;flex-wrap:wrap">
          <button class="btn sm" onClick={() => file.current?.click()}>
            <Icon n="upload" s={16} /> Azon faylini tanlash
          </button>
          {APP_URL && (
            <a class="btn sm line" href={APP_URL} target="_blank" rel="noopener">
              <Icon n="arrow-up-right" s={16} /> Ilovani ochish
            </a>
          )}
        </div>
        <input ref={file} type="file" accept="audio/*" hidden onChange={onFile} />
      </div>
    </div>
  );
}

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** Azon vaqtidagi to'liq ekran oynasi: azon, unga javob va azondan keyingi duo */
export function AdhanOverlay() {
  const A = useAdhan();
  const st = useStore((s) => s);
  const p = A.prayer;
  const dk = dkey(today());
  const key = p ? `p:${p}:azonga-javob` : "";
  const answered = useStore((s) => (key ? isDone(s, dk, key) : false));
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!A.open) return;
    box.current?.focus();
    const k = (e: KeyboardEvent) => e.key === "Escape" && closeAdhan();
    window.addEventListener("keydown", k);
    document.documentElement.classList.add("no-scroll");
    return () => {
      window.removeEventListener("keydown", k);
      document.documentElement.classList.remove("no-scroll");
    };
  }, [A.open]);
  if (!A.open) return null;
  const tod = p ? PRAYER_TOD[p] : todNow(st);
  const at = p ? fmt(timesFor(new Date(), st)[p]) : "";
  const lines = ADHAN_LINES.filter((l) => !l.fajr || p === "fajr");
  const native = A.status === "native";
  const playing = A.status === "playing" || native;
  const pct = A.dur ? Math.min(100, (A.t / A.dur) * 100) : 0;
  const toggle = () => {
    if (A.status === "loading") return;
    if (native) return stopNativeAdhan();
    if (playing) pauseAdhan();
    else if (A.status === "error" || A.status === "idle") void playAdhan(p, { muezzin: A.muezzin });
    else resumeAdhan();
  };
  return (
    <div class="adhan" role="dialog" aria-modal="true" aria-label={p ? `${PRAYER_NAMES[p]} azoni` : "Azon"} tabIndex={-1} ref={box}>
      <div class="adhan-hero photo shade-t">
        <Scene id="masjid" tod={tod} eager fps={40} />
        <button class="icon-btn glass adhan-x" onClick={closeAdhan} aria-label="Yopish">
          <Icon n="x" s={20} />
        </button>
        <div class="adhan-title">
          <span class="caps">{p ? `Namoz vaqti kirdi · ${at}` : "Azon"}</span>
          <h2 class="display">{p ? `${PRAYER_NAMES[p]} azoni` : "Azon"}</h2>
          <p>{muezzinName(A.muezzin)}</p>
        </div>
      </div>

      <div class="adhan-player">
        <button class={`adhan-play ${playing ? "on" : ""}`} onClick={toggle} aria-label={native ? "To'xtatish" : playing ? "To'xtatib turish" : "Eshitish"}>
          {A.status === "loading" ? <span class="spin" /> : <Icon n={native ? "stop" : playing ? "pause" : "play"} s={26} fill={!playing} />}
        </button>
        <div class="grow">
          <div class="adhan-bar">
            <i style={`width:${pct}%`} />
          </div>
          <div class="row small faint" style="justify-content:space-between;margin-top:6px">
            <span>
              {A.status === "loading"
                ? "Azon yuklanmoqda…"
                : native
                  ? "Azon yangramoqda"
                : A.status === "blocked"
                  ? "Eshitish uchun tugmani bosing"
                  : A.status === "error"
                    ? failText(A.why)
                    : A.status === "ended"
                      ? "Azon tugadi — endi duo qiling"
                      : mmss(A.t)}
            </span>
            <span>{A.dur ? mmss(A.dur) : ""}</span>
          </div>
        </div>
      </div>

      <div class="adhan-body">
        {A.status === "error" && A.why === "blocked" && <BlockedAdhan prayer={p} play />}
        <h3>Muazzin bilan birga</h3>
        <div style="margin:6px 0 14px">
          <p class="muted" style="font-size:15px">
            Muazzin aytganini takrorlang, «Hayya 'alas-solah» va «Hayya 'alal-falah»da esa «Laa havla va laa quvvata illaa billah» deng (Muslim, 385).
          </p>
        </div>
        {lines.map((l, i) => (
          <div class="adhan-line" key={i}>
            <div class="row" style="align-items:flex-start;gap:10px">
              <div class="grow">
                <p class="ar" lang="ar">
                  {l.ar}
                </p>
                <p class="tr">{l.tr}</p>
                <p class="small muted">{l.uz}</p>
              </div>
              <span class="small faint num">{l.n} marta</span>
            </div>
            {l.reply ? (
              <div class="adhan-reply">
                <span class="caps">Javob</span>
                <p class="ar" lang="ar">
                  {l.reply.ar}
                </p>
                <p class="tr">{l.reply.tr}</p>
                <p class="small muted">{l.reply.uz}</p>
              </div>
            ) : (
              <p class="adhan-same">
                <Icon n="repeat" s={14} /> Javob: xuddi shunday takrorlanadi
              </p>
            )}
          </div>
        ))}

        <h3 style="margin:28px 0 12px">Azondan so'ng</h3>
        {AFTER_ADHAN.map((d) => (
          <div class="adhan-line" key={d.title}>
            <span class="caps">{d.title}</span>
            <p class="ar" lang="ar" style="margin-top:6px">
              {d.ar}
            </p>
            <p class="tr">{d.tr}</p>
            <p class="small muted">{d.uz}</p>
            <p class="tiny faint" style="margin-top:6px">
              {d.ref}
            </p>
          </div>
        ))}

        <div class="row" style="margin-top:16px;gap:10px">
          {key && (
            <button
              class={`btn grow ${answered ? "line" : ""}`}
              onClick={() => {
                if (answered) return closeAdhan();
                markDone(dk, key, "azonga-javob");
                toast("Azonga javob belgilandi — Alloh qabul qilsin");
              }}
            >
              <Icon n="check" s={18} /> {answered ? "Javob berildi · Yopish" : "Javob berdim"}
            </button>
          )}
          <a class="btn line grow" href={sunnahHref("azonga-javob", tod)} onClick={() => closeAdhan()}>
            Batafsil
          </a>
        </div>
      </div>
    </div>
  );
}

/** Muazzin tanlash (oldindan eshitib ko'rish bilan) */
function MuezzinSheet({ fajr, onClose }: { fajr?: boolean; onClose: () => void }) {
  const A = useAdhan();
  const se = useStore((s) => s.settings);
  const cur = fajr ? se.fajrMuezzin : se.muezzin;
  const [saved, setSaved] = useState<Record<string, boolean>>({});
  const [hasCustom, setHasCustom] = useState(false);
  useEffect(() => {
    let live = true;
    Promise.all(MUEZZINS.map(async (m) => [m.id, await isSaved(m.id)] as const)).then((r) => live && setSaved(Object.fromEntries(r)));
    isSaved(CUSTOM_ID).then((v) => live && setHasCustom(v));
    return () => {
      live = false;
    };
  }, [A.status]);
  // Varaq yopilganda oldindan eshitish to'xtaydi (azon oynasi ochiq bo'lmasa)
  useEffect(() => () => void (adhanState().open || stopAdhan()), []);
  // Bomdod azoni («As-solatu xoyrum minan-navm» bilan) boshqa namozlarga qo'yilmaydi
  const list = fajr ? [...MUEZZINS.filter((m) => m.fajr), ...MUEZZINS.filter((m) => !m.fajr)] : MUEZZINS.filter((m) => !m.fajr);
  const pick = (id: string) =>
    setState((s) => {
      if (fajr) s.settings.fajrMuezzin = id;
      else s.settings.muezzin = id;
    });
  const items = [...list.map((m) => ({ id: m.id, name: m.name, note: m.note })), ...(hasCustom ? [{ id: CUSTOM_ID, name: "O'z azoningiz", note: "Qurilmangizdan qo'shilgan" }] : [])];
  return (
    <Sheet title={fajr ? "Bomdod azoni" : "Muazzin"} icon="mosque" onClose={onClose}>
      <div>
        {fajr && <p class="small muted" style="margin-bottom:8px">Bomdod azonida «As-solatu xoyrum minan-navm» (Namoz uyqudan yaxshiroq) kalimasi bor.</p>}
        {items.map((m) => {
          const previewing = !A.open && A.muezzin === m.id && (A.status === "playing" || A.status === "loading");
          return (
            <div class={`mz-row ${cur === m.id ? "on" : ""}`} key={m.id}>
              <button
                class={`icon-btn ${previewing ? "on-play" : ""}`}
                aria-label={previewing ? "To'xtatish" : `${m.name} — eshitib ko'rish`}
                onClick={() => (previewing ? stopAdhan() : void playAdhan(fajr ? "fajr" : null, { muezzin: m.id, overlay: false }))}
              >
                {previewing && A.status === "loading" ? <span class="spin" /> : <Icon n={previewing ? "stop" : "play"} s={18} fill={!previewing} />}
              </button>
              <button class="grow mz-name" onClick={() => pick(m.id)} aria-pressed={cur === m.id}>
                <b>{m.name}</b>
                <small>
                  {m.note || ""}
                  {saved[m.id] ? `${m.note ? " · " : ""}oflayn saqlangan` : ""}
                </small>
              </button>
              <span class="mz-radio" aria-hidden="true">
                {cur === m.id && <Icon n="check" s={16} w={2.6} />}
              </span>
            </div>
          );
        })}
        {A.status === "error" && !A.open && (A.why === "blocked" ? <div style="margin-top:12px"><BlockedAdhan prayer={fajr ? "fajr" : null} play={false} /></div> : <p class="small" style="color:#c0392b;margin-top:10px">{failText(A.why)}</p>)}
        <p class="tiny faint" style="margin-top:12px;line-height:1.5">
          Yozuvlar ilova ichiga joylanmagan — ochiq to'plamdan ({ADHAN_SOURCE}) eshittiriladi va bir marta eshitilgach qurilmada saqlanib, internetsiz ham yangraydi. Muazzin ismlari fayl nomlaridan olingan.
        </p>
      </div>
    </Sheet>
  );
}

/** Sozlamalardagi "Azon" bo'limi */
export function AdhanSettings() {
  const se = useStore((s) => s.settings);
  const [sheet, setSheet] = useState<"" | "main" | "fajr">("");
  const [hasCustom, setHasCustom] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const blocked = useBlocked();
  useEffect(() => {
    isSaved(CUSTOM_ID).then(setHasCustom);
    probeNet();
  }, []);
  // Diqqat: setState qaytarilgan qiymatni yangi holat deb oladi — shuning uchun hech narsa qaytarmaymiz
  const upd = (f: (s: typeof se) => unknown) =>
    setState((s) => {
      f(s.settings);
    });
  const onFile = async (e: Event) => {
    const f = (e.target as HTMLInputElement).files?.[0];
    (e.target as HTMLInputElement).value = "";
    if (!f || !(await addCustomAdhan(f))) return;
    setHasCustom(true);
    toast("Azoningiz qo'shildi va tanlandi");
  };
  return (
    <>
      <div class="set-row">
        <div class="grow">
          <b>Namoz vaqtida azon</b>
          <small>{isNative ? "Ilova yopiq bo'lsa ham vaqt kirishi bilan yangraydi" : "Ilova ochiq turganda vaqt kirishi bilan yangraydi"}</small>
        </div>
        <Toggle on={se.adhan} label="Namoz vaqtida azon" onChange={(v) => upd((s) => (s.adhan = v))} />
      </div>
      {se.adhan && isNative && <NativeAdhanRows />}
      {se.adhan && (
        <div class="set-row" style="flex-wrap:wrap;gap:8px">
          {ADHAN_PRAYERS.map((k) => {
            const on = se.adhanPrayers?.[k] !== false;
            return (
              <button key={k} class={`tod-chip ${on ? "on" : ""}`} aria-pressed={on} onClick={() => upd((s) => (s.adhanPrayers = { ...s.adhanPrayers, [k]: !on }))}>
                {PRAYER_NAMES[k]}
              </button>
            );
          })}
        </div>
      )}
      <button class="set-row" onClick={() => setSheet("main")}>
        <div class="grow">
          <b>Muazzin</b>
          <small>{muezzinName(se.muezzin)}</small>
        </div>
        <Icon n="chevron-right" s={18} class="faint" />
      </button>
      <button class="set-row" onClick={() => setSheet("fajr")}>
        <div class="grow">
          <b>Bomdod azoni</b>
          <small>{muezzinName(se.fajrMuezzin)}</small>
        </div>
        <Icon n="chevron-right" s={18} class="faint" />
      </button>
      <div class="set-row">
        <div class="grow">
          <b>Azon balandligi</b>
        </div>
        <div style="width:58%">
          <Seg
            value={se.adhanVol < 0.6 ? 0.45 : se.adhanVol < 0.88 ? 0.75 : 1}
            options={[
              [0.45, "Past"],
              [0.75, "O'rta"],
              [1, "Baland"],
            ]}
            onChange={(v) => {
              setAdhanVolume(v);
              upd((s) => (s.adhanVol = v));
            }}
          />
        </div>
      </div>
      <div class="set-row">
        <div class="grow">
          <b>O'z azoningiz</b>
          <small>
            {hasCustom ? "Qo'shilgan — muazzinlar ro'yxatida" : "Sevimli azoningiz faylini qo'shing (mp3, m4a)"}
            {blocked && " · bu oynada azon faqat shu usulda yangraydi"}
          </small>
        </div>
        {hasCustom && (
          <button
            class="icon-btn"
            aria-label="O'z azoningizni o'chirish"
            onClick={async () => {
              await removeCustom();
              setHasCustom(false);
              upd((s) => {
                if (s.muezzin === CUSTOM_ID) s.muezzin = "alafasy";
                if (s.fajrMuezzin === CUSTOM_ID) s.fajrMuezzin = "fajr-chebae";
              });
            }}
          >
            <Icon n="trash" s={18} />
          </button>
        )}
        <button class="btn sm line" onClick={() => file.current?.click()}>
          <Icon n="upload" s={16} /> Fayl
        </button>
        <input ref={file} type="file" accept="audio/*" hidden onChange={onFile} />
      </div>
      <button class="set-row" onClick={() => void playAdhan(nextAdhanPrayer(), { overlay: true })}>
        <div class="grow">
          <b>Azonni hozir eshitish</b>
          <small>Javob va duolar bilan</small>
        </div>
        <Icon n="play" s={18} fill class="faint" />
      </button>
      {sheet && <MuezzinSheet fajr={sheet === "fajr"} onClose={() => setSheet("")} />}
    </>
  );
}

/** Android ilovasi: bildirishnoma va batareya ruxsatlari, keyingi azon */
/** Oxirgi ma'lum holat: qatorlar sahifa bilan birga chiqadi, keyin qo'shilib tugmalarni siljitmaydi */
let lastStatus: NativeStatus | null = null;

function NativeAdhanRows() {
  const [st, setSt] = useState<NativeStatus | null>(lastStatus);
  const sig = useStore((s) => JSON.stringify([s.settings.adhanPrayers, s.settings.method, s.settings.asr, s.settings.offsets, s.profile.lat, s.profile.lng]));
  const refresh = () =>
    void Native.status().then(
      (s) => setSt((lastStatus = s)),
      () => undefined,
    );
  useEffect(refresh, []);
  useEffect(() => {
    // jadval yangilangach (sozlamalar o'zgarganda) holatni qayta o'qiymiz
    const t = setTimeout(refresh, 1200);
    const vis = () => !document.hidden && setTimeout(refresh, 400);
    document.addEventListener("visibilitychange", vis);
    window.addEventListener("focus", vis);
    return () => {
      clearTimeout(t);
      document.removeEventListener("visibilitychange", vis);
      window.removeEventListener("focus", vis);
    };
  }, [sig]);
  if (!st) return null;
  const notifOff = st.notifications !== "granted";
  const next = st.next ? new Date(st.next) : null;
  const sameDay = next && next.toDateString() === new Date().toDateString();
  return (
    <>
      {notifOff && (
        <div class="set-row">
          <div class="grow">
            <b>Bildirishnomalar o'chiq</b>
            <small>Azon vaqtida ekranda xabar va «To'xtatish» tugmasi chiqishi uchun ruxsat bering</small>
          </div>
          <button
            class="btn sm"
            onClick={async () => {
              const r = await Native.requestNotifications().catch(() => null);
              if (!r || r.notifications !== "granted") await Native.openNotificationSettings().catch(() => undefined);
              refresh();
            }}
          >
            Ruxsat
          </button>
        </div>
      )}
      {!st.battery && (
        <div class="set-row">
          <div class="grow">
            <b>Batareya tejash</b>
            <small>Ba'zi telefonlar ilovani uxlatib qo'yadi — azon kechikmasligi uchun cheklovni olib tashlang</small>
          </div>
          <button
            class="btn sm line"
            onClick={async () => {
              await Native.requestBattery().catch(() => undefined);
              setTimeout(refresh, 1500);
            }}
          >
            Sozlash
          </button>
        </div>
      )}
      {next && st.nextPrayer && (
        <div class="set-row">
          <div class="grow">
            <b>Keyingi azon</b>
            <small>
              {PRAYER_NAMES[st.nextPrayer as AdhanPrayer] || ""} · {sameDay ? "bugun" : next.toLocaleDateString("uz-UZ", { day: "numeric", month: "long" })},{" "}
              {String(next.getHours()).padStart(2, "0")}:{String(next.getMinutes()).padStart(2, "0")}
              {!st.exact && " · taxminiy vaqtda (aniq budilnikka ruxsat yo'q)"}
            </small>
          </div>
          <Icon n="clock" s={18} class="faint" />
        </div>
      )}
    </>
  );
}

/** Hozirgi vaqtga mos azonli namoz */
function nextAdhanPrayer(): AdhanPrayer {
  const k = { fajr: "fajr", morning: "dhuhr", noon: "dhuhr", asr: "asr", maghrib: "maghrib", isha: "isha" } as const;
  return k[todNow(getState())];
}
