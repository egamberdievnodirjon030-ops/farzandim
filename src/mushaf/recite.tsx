/** Tilovatni tekshirish: sozlash oynasi, tinglash paytidagi qator va natija */
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { soundPlaying, startSound, stopSound } from "../lib/ambience";
import { setState, useStore } from "../lib/store";
import { Icon } from "../ui/icons";
import { haptic, Seg, Sheet, toast, Toggle } from "../ui/kit";
import type { Quran } from "./data";
import { DOWNLOAD, listen, ListenError, release, warm, type Run, type Why } from "./engine";
import { SURA } from "./names";
import type { Look } from "./page";
import { slipName, Track, type Part, type Slip } from "./track";
import { wordsOf } from "./words";

type Phase = "idle" | "load" | "on" | "end" | "done" | "err";
/** Oxirgi so'zdan keyin shuncha jim turilsa, tilovat tugagan hisoblanadi (ms) */
const REST = 3500;

const ayahs = (p: { from: number; to: number }) => (p.from === p.to ? `${p.from}-oyat` : `${p.from}–${p.to}-oyatlar`);

export function useRecite(d: Quran, ui: { paint(look: Look | null, pages?: number[]): void; turn(n: number): void }) {
  const w = wordsOf(d);
  const [phase, setPhase] = useState<Phase>("idle");
  const [load, setLoad] = useState(0);
  const [why, setWhy] = useState<Why>("load");
  const [last, setLast] = useState<Slip | null>(null);
  const [, bump] = useState(0);
  const t = useRef<Track | null>(null);
  const run = useRef<Run | null>(null);
  const gen = useRef(0);
  const halt = useRef<AbortController | null>(null);
  const ring = useRef<HTMLSpanElement>(null);
  const dirty = useRef(new Set<number>());
  const timer = useRef(0);
  const rest = useRef(0);
  const quiet = useRef(false);
  const face = useRef(ui);
  face.current = ui;

  /** So'zlar tez-tez o'zgaradi: sahifa soniyasiga ko'pi bilan o'n marta qayta chiziladi */
  const show = (ks: number[]) => {
    for (const k of ks) dirty.current.add(w.page(k));
    if (timer.current || !dirty.current.size) return;
    timer.current = window.setTimeout(() => {
      timer.current = 0;
      const ps = [...dirty.current];
      dirty.current.clear();
      if (t.current) face.current.paint(t.current.look(), ps);
      bump((x) => x + 1);
    }, 90);
  };
  const hush = () => {
    clearTimeout(timer.current);
    clearTimeout(rest.current);
    timer.current = 0;
    dirty.current.clear();
    if (quiet.current) startSound();
    quiet.current = false;
  };

  const drop = () => {
    halt.current?.abort();
    void run.current?.stop();
    run.current = null;
  };
  const start = (part: Part) => {
    if (!listen) return;
    const id = ++gen.current;
    drop();
    hush();
    const stop = (halt.current = new AbortController());
    const tr = (t.current = new Track(w, part));
    setLast(null);
    setLoad(0);
    setPhase("load");
    // tabiat ovozlari mikrofonga tushmasin
    if (soundPlaying()) {
      quiet.current = true;
      stopSound();
    }
    face.current.turn(w.page(tr.a));
    face.current.paint(tr.look());
    listen(part, {
      load: (f) => id === gen.current && setLoad(f),
      level: (v) => ring.current?.style.setProperty("--v", v.toFixed(2)),
      event: (e) => {
        if (id !== gen.current) return;
        const was = tr.now;
        const r = tr.take(e);
        show(r.changed);
        if (r.slip) {
          setLast(r.slip);
          haptic(18);
        }
        if (tr.now === was) return;
        // sahifaning oxirgi so'zi o'qilishi bilan keyingi sahifa ochiladi
        const n = w.page(tr.now);
        face.current.turn(tr.now === w.span(n)[1] && tr.now < tr.b ? n + 1 : n);
        clearTimeout(rest.current);
        if (tr.done) rest.current = window.setTimeout(() => void finish(), REST);
      },
      fail: () => id === gen.current && void finish(),
      slow: () => id === gen.current && toast("Telefon ulgurmayapti: biroz sekinroq o'qing"),
      signal: stop.signal,
    }).then(
      (r) => {
        if (id !== gen.current) return void r.stop();
        run.current = r;
        setPhase("on");
      },
      (e) => {
        if (id !== gen.current) return;
        hush();
        setWhy(e instanceof ListenError ? e.why : "load");
        setPhase("err");
        face.current.paint(null);
      },
    );
  };

  const finish = async () => {
    const r = run.current;
    const id = gen.current;
    if (!r) return cancel();
    run.current = null;
    clearTimeout(rest.current);
    setPhase("end");
    // tinglovchi oxirgi so'zlar haqidagi qarorini shu yerda aytadi
    await r.stop().catch(() => {});
    if (id !== gen.current) return;
    hush();
    if (!t.current?.read.size && !t.current?.slips.length) {
      setPhase("idle");
      face.current.paint(null);
      toast("Tilovat eshitilmadi. Telefonni yaqinroq tutib, qayta urinib ko'ring");
      return;
    }
    face.current.paint(t.current.look(true));
    setPhase("done");
  };
  const cancel = () => {
    gen.current++;
    drop();
    hush();
    t.current = null;
    setPhase("idle");
    face.current.paint(null);
  };
  const act = useRef({ finish, cancel });
  act.current = { finish, cancel };

  useEffect(() => {
    // ilova yopib qo'yilsa mikrofon band turmaydi
    const f = () => document.hidden && run.current && void act.current.finish();
    document.addEventListener("visibilitychange", f);
    return () => {
      document.removeEventListener("visibilitychange", f);
      gen.current++;
      drop();
      hush();
      release();
    };
  }, []);

  return {
    phase,
    load,
    why,
    last,
    ring,
    track: t.current,
    start,
    finish,
    cancel,
    hint: () => {
      const k = t.current?.hint() ?? -1;
      if (k >= 0) show([k]);
      haptic(8);
    },
    drop: (id: string) => {
      t.current?.drop(id);
      if (t.current) face.current.paint(t.current.look(true));
      bump((x) => x + 1);
    },
  };
}
export type Recite = ReturnType<typeof useRecite>;

/* ───────── Tinglash paytidagi pastki qator ───────── */

export function ReciteBar({ d, r }: { d: Quran; r: Recite }) {
  const w = wordsOf(d);
  const t = r.track;
  if (!t) return null;
  const at = t.now >= 0 ? w.at(t.now) : null;
  const on = r.phase === "on";
  const n = t.slips.filter((x) => !x.soft).length;
  return (
    <>
      <button class="icon-btn" onClick={r.cancel} aria-label="Bekor qilish">
        <Icon n="x" s={20} />
      </button>
      <span class={`rec-mic ${on ? "on" : ""}`} ref={r.ring} aria-hidden="true">
        <Icon n="mic" s={18} />
      </span>
      <div class="grow rec-now">
        <b>
          {r.phase === "load" ? "Tayyorlanmoqda…" : r.phase === "end" ? "Yakunlanmoqda…" : at ? `${SURA[at[0] - 1]}, ${at[1]}${t.part.heart ? "" : "-oyat"}` : "Tinglayapman, o'qing"}
        </b>
        {r.phase === "load" ? (
          <i class="rec-load" style={`--v:${Math.round(r.load * 100)}%`} />
        ) : (
          <span class="num">{at ? `${t.read.size} so'z${n ? ` · ${n} belgi` : ""}` : `${SURA[t.part.s - 1]}, ${ayahs(t.part)}`}</span>
        )}
      </div>
      {t.part.heart && (
        <button class="icon-btn" onClick={r.hint} disabled={!on} aria-label="Keyingi so'zni ko'rsatish">
          <Icon n="eye" s={21} />
        </button>
      )}
      <button class="btn sm rec-end" onClick={() => void r.finish()} disabled={!on}>
        Tugatish
      </button>
    </>
  );
}

/** Yangi topilgan xato bir necha soniya ko'rinib turadi */
export function ReciteNote({ d, r }: { d: Quran; r: Recite }) {
  const w = wordsOf(d);
  const [show, setShow] = useState(false);
  useEffect(() => {
    if (!r.last) return setShow(false);
    setShow(true);
    const t = setTimeout(() => setShow(false), 5200);
    return () => clearTimeout(t);
  }, [r.last]);
  const x = r.last;
  return (
    <div class={`rec-note ${show && r.phase === "on" ? "show" : ""}`} role="status">
      {x && (
        <>
          <b class="q-ar" lang="ar" dir="rtl">
            {w.text[x.k]}
          </b>
          <span>
            {slipName(x)}
            {x.note && <small>{x.note}</small>}
          </span>
        </>
      )}
    </div>
  );
}

/* ───────── Boshlash oynasi ───────── */

export function ReciteSetup({ d, page, aim, onStart, onClose }: { d: Quran; page: number; aim?: [number, number]; onStart: (p: Part) => void; onClose: () => void }) {
  const w = wordsOf(d);
  const pref = useStore((x) => x.settings);
  /** Sahifadagi suralar va ularning shu yerdagi oyatlari */
  const here = useMemo(() => {
    const [a, b] = w.span(page);
    const m = new Map<number, [number, number]>();
    for (let k = a; k <= b; ) {
      const [s, y] = w.at(k);
      const o = m.get(s);
      m.set(s, [o ? o[0] : y, y]);
      k = w.ayah(s, y)[1] + 1;
    }
    return [...m];
  }, [page]);
  // mushaf aniq oyat yoki sura uchun ochilgan bo'lsa, o'shandan boshlanadi
  const first = here.find((x) => x[0] === aim?.[0]) || here[0];
  const [s, setS] = useState(first[0]);
  const [from, setFrom] = useState(first[0] === aim?.[0] && aim[1] >= first[1][0] && aim[1] <= first[1][1] ? aim[1] : first[1][0]);
  const [to, setTo] = useState(first[1][1]);
  const pick = (n: number) => {
    const o = here.find((x) => x[0] === n)![1];
    setS(n);
    setFrom(o[0]);
    setTo(o[1]);
  };
  const nums = Array.from({ length: d.s[s - 1][2] }, (_, i) => i + 1);
  const heart = pref.reciteHeart;
  const save = (k: "reciteHeart" | "reciteTajwid", v: boolean) =>
    setState((x) => {
      x.settings[k] = v;
    });
  useEffect(warm, []);
  const val = (e: Event) => +(e.target as HTMLSelectElement).value;
  return (
    <Sheet title="Tilovatni tekshirish" icon="mic" onClose={onClose}>
      <div class="rec-set">
        <Seg
          value={heart ? "h" : "r"}
          options={[
            ["r", "Qarab o'qish"],
            ["h", "Yoddan o'qish"],
          ]}
          onChange={(v) => save("reciteHeart", v === "h")}
        />
        <p class="muted">
          {heart
            ? "Sahifa matni berkitiladi va to'g'ri o'qiganingiz sari so'zma-so'z ochiladi. Unutib qo'ysangiz, ko'z belgisini bosing: keyingi so'z ko'rinadi."
            : "Siz mushafdan o'qiysiz, ilova so'zma-so'z ergashib boradi. Boshqacha o'qilgan yoki tushib qolgan so'zlar belgilanadi."}
        </p>
        {here.length > 1 && (
          <label class="field">
            <span>Sura</span>
            <select class="input" value={s} onChange={(e) => pick(val(e))}>
              {here.map(([n]) => (
                <option key={n} value={n}>
                  {SURA[n - 1]}
                </option>
              ))}
            </select>
          </label>
        )}
        <div class="rec-range">
          <label class="field">
            <span>{here.length > 1 ? "Qaysi oyatdan" : `${SURA[s - 1]}, qaysi oyatdan`}</span>
            <select
              class="input"
              value={from}
              onChange={(e) => {
                const v = val(e);
                setFrom(v);
                if (to < v) setTo(v);
              }}
            >
              {nums.map((n) => (
                <option key={n} value={n}>
                  {n}-oyat
                </option>
              ))}
            </select>
          </label>
          <label class="field">
            <span>Qaysi oyatgacha</span>
            <select class="input" value={to} onChange={(e) => setTo(val(e))}>
              {nums.slice(from - 1).map((n) => (
                <option key={n} value={n}>
                  {n}-oyat
                </option>
              ))}
            </select>
          </label>
        </div>
        <div class="rec-opt">
          <span class="grow">
            <b>Harflar talaffuzi</b>
            <small>Maxraj, harakat, tashdid va cho'zish ham tekshiriladi. G'unna, qalqala kabi nozik qoidalarni ustozga o'qib bering.</small>
          </span>
          <Toggle on={pref.reciteTajwid} label="Harflar talaffuzi" onChange={(v) => save("reciteTajwid", v)} />
        </div>
        <button class="btn block" onClick={() => onStart({ s, from, to, heart, tajwid: pref.reciteTajwid })}>
          <Icon n="mic" s={19} /> Boshlash
        </button>
        {!!DOWNLOAD && <p class="tiny faint center">Birinchi marta taxminan {DOWNLOAD} MB yuklanadi, keyin internetsiz ishlaydi.</p>}
        <p class="tiny faint center">Ovozingiz faqat telefonning o'zida tahlil qilinadi: yozib olinmaydi va hech qayerga yuborilmaydi. Bu yordamchi vosita, ustoz o'rnini bosmaydi.</p>
      </div>
    </Sheet>
  );
}

/* ───────── Natija ───────── */

export function ReciteResult({ d, r, onStart, onClose }: { d: Quran; r: Recite; onStart: (p: Part) => void; onClose: () => void }) {
  const w = wordsOf(d);
  const t = r.track;
  if (!t) return null;
  const { part, slips } = t;
  const all = t.b - t.a + 1;
  const got = [...t.read].filter((k) => k >= t.a && k <= t.b).length;
  const by = new Map<number, Slip[]>();
  for (const x of slips) {
    const a = w.at(x.k)[1];
    by.set(a, [...(by.get(a) || []), x]);
  }
  const max = d.s[part.s - 1][2];
  // davomi: shu suraning keyingi oyatlari, sahifa oxirigacha
  const next = (() => {
    if (!t.done || part.to >= max) return null;
    const k = w.ayah(part.s, part.to + 1)[0];
    const e = w.at(w.span(w.page(k))[1]);
    return { ...part, from: part.to + 1, to: e[0] === part.s ? e[1] : max };
  })();
  return (
    <Sheet title="Tilovat natijasi" icon="mic" onClose={onClose}>
      <div class="rec-res">
        <div class="rec-sum">
          <b>
            {SURA[part.s - 1]}, {ayahs(part)}
          </b>
          <span class="num">
            {got === all ? `${all} so'zning hammasi o'qildi` : `${all} so'zdan ${got} tasi o'qildi`}
            {t.hints ? ` · ${t.hints} ta so'zda yordam olindi` : ""}
          </span>
        </div>
        {!slips.length && (
          <div class="rec-ok">
            <Icon n="check" s={22} />
            <p>
              <b>Xato eshitilmadi</b>
              Alloh tilovatingizni qabul qilsin. Ilova har bir xatoni ham payqay olmaydi, shuning uchun ustozga ham o'qib berib turing.
            </p>
          </div>
        )}
        {[...by].map(([a, xs]) => {
          const [k0, k1] = w.ayah(part.s, a);
          return (
            <section key={a} class="rec-ayah">
              <header>
                <b>{a}-oyat</b>
                <button class="btn ghost sm" onClick={() => onStart({ ...part, from: a, to: a })}>
                  <Icon n="repeat" s={16} /> Qayta o'qish
                </button>
              </header>
              <p class="q-ar" lang="ar" dir="rtl">
                {w.text.slice(k0, k1 + 1).map((x, i) => {
                  const at = xs.filter((y) => y.k === k0 + i);
                  const bad = at.find((y) => !y.soft) || at[0];
                  return (
                    <>
                      {i ? " " : ""}
                      {bad ? <mark class={bad.soft ? "soft" : bad.cls === "omitted_word" || bad.cls === "skipped_passage" ? "owed" : ""}>{x}</mark> : x}
                    </>
                  );
                })}
              </p>
              {xs.map((x) => (
                <div key={x.id} class="rec-slip">
                  <b class="q-ar" lang="ar" dir="rtl">
                    {w.text[x.k]}
                  </b>
                  <span class="grow">
                    {slipName(x)}
                    {x.note && <small>{x.note}</small>}
                  </span>
                  <button onClick={() => r.drop(x.id)}>Xato emas</button>
                </div>
              ))}
            </section>
          );
        })}
        <div class="rec-go">
          <button class={`btn block ${next ? "line" : ""}`} onClick={() => onStart(part)}>
            Yana bir bor o'qish
          </button>
          {next && (
            <button class="btn block" onClick={() => onStart(next)}>
              Davomi: {ayahs(next)}
            </button>
          )}
        </div>
        {!!slips.length && <p class="tiny faint center">Belgilangan joylarni ustoz yoki ishonchli qori tilovati bilan solishtirib ko'ring: ilova ham yanglishishi mumkin.</p>}
      </div>
    </Sheet>
  );
}

const WHY: Record<Why, [string, string]> = {
  denied: ["Mikrofonga ruxsat berilmagan", "Tilovatni eshitish uchun mikrofon kerak. Telefon sozlamalarida: Ilovalar → Ihyo → Ruxsatlar → Mikrofon."],
  nomic: ["Mikrofon ishlamadi", "Uni boshqa ilova band qilgan bo'lishi mumkin. Qo'ng'iroq yoki ovoz yozish ilovasini yopib, qayta urinib ko'ring."],
  load: ["Tinglovchi tayyor bo'lmadi", "Telefonda bo'sh joy va xotira yetarli ekanini tekshirib, qayta urinib ko'ring."],
};
export function ReciteError({ why, onRetry, onClose }: { why: Why; onRetry: () => void; onClose: () => void }) {
  return (
    <Sheet title={WHY[why][0]} icon="mic" onClose={onClose}>
      <div class="rec-res">
        <p class="muted">{WHY[why][1]}</p>
        <button class="btn block" onClick={onRetry}>
          Qayta urinish
        </button>
      </div>
    </Sheet>
  );
}
