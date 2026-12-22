/** Mushaf: sham yorug'ida, varaqlab o'qiladigan Qur'on. Matn telefon ichida — internet kerak emas */
import { calm } from "../live/calm";
import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import { dkey, today } from "../lib/dates";
import { useAmbience } from "../lib/ambience";
import { keepAwake } from "../lib/native";
import { sidOf } from "../lib/planner";
import { back } from "../lib/router";
import { getState, setState, toggleDone, useStore } from "../lib/store";
import { LiveArt } from "../live";
import { Icon } from "../ui/icons";
import { ChipRow, haptic, Sheet, toast } from "../ui/kit";
import { Book } from "./book";
import { ayahPage, juzOf, loadQuran, suraOf, type Quran } from "./data";
import { PAGES, plain, SURA } from "./names";
import { canListen } from "./engine";
import { drawPage, type Look } from "./page";
import { ReciteBar, ReciteError, ReciteNote, ReciteResult, ReciteSetup, useRecite } from "./recite";
import { rustle, wakeAudio } from "./rustle";
import type { Part } from "./track";

const SUNNAH = "quron-har-kuni";
/** Shuncha vaqt ochiq turgan sahifa o'qilgan hisoblanadi (ms) */
const DWELL = 15000;

const label = (d: Quran, n: number) => `${SURA[suraOf(d, n)]} surasi, ${n}-sahifa`;

export function Mushaf({ s, a, p }: { s?: number; a?: number; p?: number }) {
  const [d, setD] = useState<Quran | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    let dead = false;
    loadQuran().then(
      (x) => !dead && setD(x),
      () => !dead && setErr(true),
    );
    return () => {
      dead = true;
    };
  }, []);
  if (d) return <Reader d={d} first={p || (s ? (a ? ayahPage(d, s, a) : d.s[s - 1][1]) : 0)} aim={s ? [s, a || 1] : undefined} />;
  return (
    <div class="mushaf" data-esc>
      <Room />
      {err && (
        <div class="mushaf-ask">
          <p>Mushaf ochilmadi</p>
          <button class="btn sm" onClick={() => back("bugun")}>
            Orqaga
          </button>
        </div>
      )}
    </div>
  );
}

/** Xontaxta, baxmal va yonib turgan sham */
function Room() {
  const [wide, setWide] = useState(innerWidth > innerHeight);
  useEffect(() => {
    const f = () => setWide(innerWidth > innerHeight);
    window.addEventListener("resize", f);
    return () => window.removeEventListener("resize", f);
  }, []);
  return <LiveArt k={wide ? "m-mushaf-w" : "m-mushaf"} class="dk" focus={0} fps={40} eager />;
}

function Reader({ d, first, aim }: { d: Quran; first: number; aim?: [number, number] }) {
  const saved = useStore((x) => x.quran);
  const { motion, pageSound } = useStore((x) => x.settings);
  const [page, setPage] = useState(() => first || saved.page);
  const [open, setOpen] = useState(!motion);
  const [ask, setAsk] = useState(motion && !first);
  const [bare, setBare] = useState(false);
  const [zoom, setZoom] = useState(false);
  const [list, setList] = useState(false);
  const [flat, setFlat] = useState(false);
  const [tip, setTip] = useState(false);
  const [setup, setSetup] = useState(false);
  /** WebGL'siz sahifa uchun: belgilar har o'zgarganda yangi qiymat */
  const [look, setLook] = useState<{ l: Look | null }>({ l: null });
  const cv = useRef<HTMLCanvasElement>(null);
  const foot = useRef<HTMLDivElement>(null);
  const book = useRef<Book | null>(null);
  const seen = useRef({ n: page, at: 0 });
  const dk = dkey(today());
  const read = saved.read[dk] || 0;
  const marked = saved.marks.includes(page);
  const sound = useRef(pageSound);
  sound.current = pageSound;
  useAmbience("quran", "isha");
  const rec = useRecite(d, {
    paint: (l, pages) => {
      setLook({ l });
      book.current?.mark(l, pages);
    },
    turn: (n) => {
      const b = book.current;
      const at = b ? b.n : seen.current.n;
      if (n !== at && !(b?.two && (n - 1) >> 1 === (at - 1) >> 1)) go(n);
    },
  });
  const busy = rec.phase === "load" || rec.phase === "on" || rec.phase === "end";
  const live = useRef(busy);
  live.current = busy;
  // ustida oyna turganda fon to'xtaydi, tilovat tinglanayotganda tejaladi — kuch tahlilga qoladi
  const over = setup || list || rec.phase === "err" || rec.phase === "done";
  useEffect(() => {
    calm.level = over ? 2 : busy ? 1 : 0;
    return () => {
      calm.level = 0;
    };
  }, [over, busy]);

  /** O'qilgan sahifani hisobga olish */
  const leave = () => {
    const q = seen.current;
    if (!q.at || Date.now() - q.at < DWELL) return;
    const k = book.current?.two ? 2 : 1;
    q.at = 0;
    setState((x) => {
      x.quran.read = { ...x.quran.read, [dk]: (x.quran.read[dk] || 0) + k };
    });
  };
  const arrive = (n: number) => {
    seen.current = { n, at: Date.now() };
    setPage(n);
    setState((x) => {
      x.quran.page = n;
    });
  };

  useEffect(() => {
    if (!cv.current) return;
    let b: Book | null = null;
    try {
      b = new Book(cv.current, d, {
        page,
        calm: !motion,
        closed: motion,
        lamp: (two) => (two ? [-1.12, 0.92, 0.86] : [0.02, 1.12, 0.78]),
        box: () => {
          const W = innerWidth;
          const H = innerHeight;
          const bot = foot.current?.offsetTop || H - 60;
          if (W > H) return { l: W * 0.2, r: W * 0.985, t: 16, b: bot };
          return { l: -9, r: W + 9, t: Math.min(H * 0.262, Math.max(H * 0.15, bot - W * 1.6)), b: bot };
        },
        onOpening: () => setAsk(false),
        onOpen: () => {
          setOpen(true);
          arrive(b ? b.n : page);
          if (!Object.keys(getState().quran.read).length) setTip(true);
        },
        onPage: (n) => {
          leave();
          arrive(n);
          setTip(false);
        },
        onTap: (z) => {
          if (z === "l") book.current?.next();
          else if (z === "r") book.current?.prev();
          else if (!live.current) setBare((x) => !x);
        },
        onTurn: (k) => {
          // tinglash paytida varaq ovozi mikrofonga tushmasin
          if (sound.current && !live.current) rustle(k);
          haptic(7);
        },
        onZoom: (z) => setZoom(z > 1.02),
      });
      book.current = b;
    } catch {
      setFlat(true); // WebGL yo'q: oddiy sahifa
      setOpen(true);
      arrive(page);
    }
    if (b && !motion) arrive(page);
    // aniq oyat yoki suraga kelinganda kitob o'zi ochiladi
    const t = first && motion ? setTimeout(() => b?.open(), 650) : 0;
    const rs = () => b?.redraw();
    window.addEventListener("resize", rs);
    return () => {
      clearTimeout(t);
      window.removeEventListener("resize", rs);
      leave();
      book.current = null;
      b?.destroy();
    };
  }, [d]);

  useEffect(() => {
    if (!tip) return;
    const t = setTimeout(() => setTip(false), 6000);
    return () => clearTimeout(t);
  }, [tip]);

  const turn = (k: 1 | -1) => {
    if (book.current) k > 0 ? book.current.next() : book.current.prev();
    else if (page + k >= 1 && page + k <= PAGES) {
      leave();
      arrive(page + k);
    }
  };
  const close = () => {
    if (live.current) return rec.cancel();
    leave();
    const st = getState();
    if ((st.quran.read[dk] || 0) > 0 && !Object.keys(st.done[dk] || {}).some((k) => sidOf(k) === SUNNAH)) {
      toggleDone(dk, `x:${SUNNAH}`, true);
      toast("Bugungi tilovat belgilandi");
    }
    back("bugun");
  };
  const act = useRef({ turn, close });
  act.current = { turn, close };

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (document.querySelector(".sheet-wrap")) return;
      if (e.key === "Escape") act.current.close();
      else if (e.key === "ArrowLeft" || e.key === "PageDown" || (e.key === " " && !(e.target as HTMLElement).closest("button"))) {
        e.preventDefault();
        act.current.turn(1);
      } else if (e.key === "ArrowRight" || e.key === "PageUp") act.current.turn(-1);
    };
    window.addEventListener("keydown", key);
    window.addEventListener("pointerdown", wakeAudio);
    document.body.style.overflow = "hidden";
    const rest = keepAwake();
    return () => {
      window.removeEventListener("keydown", key);
      window.removeEventListener("pointerdown", wakeAudio);
      document.body.style.overflow = "";
      rest();
    };
  }, []);

  const last = useRef<Part | null>(null);
  const recite = (p: Part) => {
    setSetup(false);
    setBare(false);
    setTip(false);
    last.current = p;
    rec.start(p);
  };
  const mark = () => {
    setState((x) => {
      const m = x.quran.marks.filter((n) => n !== page);
      x.quran.marks = marked ? m : [...m, page].sort((p, q) => p - q);
    });
    haptic(8);
    toast(marked ? "Xatcho'p olindi" : `Xatcho'p: ${label(d, page)}`);
  };
  const go = (n: number) => {
    setList(false);
    leave();
    if (book.current) book.current.go(n);
    else arrive(n);
  };
  const sajda = useMemo(() => d.sj.some((k) => ayahPage(d, +k.split(":")[0], +k.split(":")[1]) === page), [page]);

  const bar = (
    <>
      <button
        class="icon-btn"
        aria-pressed={pageSound}
        aria-label={pageSound ? "Varaq ovozini o'chirish" : "Varaq ovozini yoqish"}
        onClick={() => {
          if (!pageSound) rustle(0.7);
          setState((x) => {
            x.settings.pageSound = !pageSound;
          });
        }}
      >
        <Icon n={pageSound ? "volume" : "volume-off"} s={20} />
      </button>
      <button class="grow" onClick={() => setList(true)} aria-live="polite">
        <b>{SURA[suraOf(d, page)]} surasi</b>
        <span class="num">
          {page}-sahifa · {juzOf(d, page) + 1}-juz
          {sajda ? " · sajda oyati" : read > 0 ? ` · bugun ${read} sahifa` : ""}
        </span>
      </button>
      <button class={`icon-btn ${marked ? "on" : ""}`} onClick={mark} aria-pressed={marked} aria-label="Xatcho'p">
        <Icon n="bookmark" s={20} fill={marked} />
      </button>
    </>
  );

  return (
    <div class={`mushaf ${open ? "open" : ""} ${(bare || zoom) && !busy ? "bare" : ""} ${busy ? "rec" : ""}`} data-esc role="dialog" aria-modal="true" aria-label="Qur'on">
      <Room />
      {flat ? <Flat d={d} n={page} look={look} onTurn={turn} /> : <canvas class="mushaf-cv" ref={cv} aria-hidden="true" />}
      <p class="sr-only" lang="ar" dir="rtl">
        {open && !(busy && rec.track?.part.heart) ? d.p[page - 1].join(" ") : ""}
      </p>
      <div class="mushaf-top">
        <button class="icon-btn glass" onClick={close} aria-label="Yopish">
          <Icon n="x" s={20} />
        </button>
        {canListen() && open && (
          <button class="rec-open" onClick={() => setSetup(true)}>
            <Icon n="mic" s={17} /> Tilovatni tekshirish
          </button>
        )}
        <button class="icon-btn glass" onClick={() => setList(true)} aria-label="Suralar ro'yxati">
          <Icon n="list" s={21} />
        </button>
      </div>
      {ask && (
        <div class="mushaf-ask" aria-hidden="true">
          <p class="q-ar" lang="ar">
            أَعُوذُ بِٱللَّهِ مِنَ ٱلشَّيۡطَٰنِ ٱلرَّجِيمِ
          </p>
          <span>Ochish uchun mushafni bosing</span>
        </div>
      )}
      <div class={`mushaf-tip ${tip ? "show" : ""}`} aria-hidden="true">
        Varaqni o'ngga suring — keyingi sahifa
      </div>
      <ReciteNote d={d} r={rec} />
      <div class="mushaf-foot" ref={foot}>
        {busy ? <ReciteBar d={d} r={rec} /> : bar}
      </div>
      {list && <Index d={d} page={page} onGo={go} onClose={() => setList(false)} />}
      {setup && <ReciteSetup d={d} page={page} aim={aim} onStart={recite} onClose={() => setSetup(false)} />}
      {rec.phase === "err" && <ReciteError why={rec.why} onRetry={() => last.current && recite(last.current)} onClose={rec.cancel} />}
      {rec.phase === "done" && <ReciteResult d={d} r={rec} onStart={recite} onClose={rec.cancel} />}
    </div>
  );
}

/** WebGL bo'lmagan qurilmada: tekis sahifa */
function Flat({ d, n, look, onTurn }: { d: Quran; n: number; look: { l: Look | null }; onTurn: (k: 1 | -1) => void }) {
  const cv = useRef<HTMLCanvasElement>(null);
  const x0 = useRef(0);
  useEffect(() => {
    if (cv.current) drawPage(cv.current, d, n, 1, look.l);
  }, [n, look]);
  return (
    <div
      class="mushaf-flat"
      onPointerDown={(e) => (x0.current = e.clientX)}
      onPointerUp={(e) => {
        const dx = e.clientX - x0.current;
        if (Math.abs(dx) > 30) onTurn(dx > 0 ? 1 : -1);
        else if (e.clientX < innerWidth * 0.3) onTurn(1);
        else if (e.clientX > innerWidth * 0.7) onTurn(-1);
      }}
    >
      <canvas ref={cv} />
    </div>
  );
}

function Index({ d, page, onGo, onClose }: { d: Quran; page: number; onGo: (n: number) => void; onClose: () => void }) {
  const marks = useStore((x) => x.quran.marks);
  const [tab, setTab] = useState<"s" | "j" | "m">("s");
  const [q, setQ] = useState("");
  const [at, setAt] = useState(page);
  const cur = suraOf(d, page);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // hozirgi sura ko'rinib tursin
    const el = ref.current?.querySelector<HTMLElement>(".on");
    const box = ref.current?.closest<HTMLElement>(".sheet-b");
    if (el && box) box.scrollTop = Math.max(0, el.offsetTop - box.offsetTop - 210);
  }, [tab]);
  const f = plain(q);
  const rows = SURA.map((_, i) => i).filter((i) => !q.trim() || (f && plain(SURA[i]).includes(f)) || String(i + 1) === q.trim());
  return (
    <Sheet title="Qur'on" icon="quran" onClose={onClose}>
      <div class="q-index" ref={ref}>
        <div class="q-slide">
          <div>
            <b>{SURA[suraOf(d, at)]}</b>
            <span class="num">
              {at}-sahifa · {juzOf(d, at) + 1}-juz
            </span>
          </div>
          <input
            type="range"
            dir="rtl"
            min={1}
            max={PAGES}
            value={at}
            style={`--v:${((at - 1) / (PAGES - 1)) * 100}%`}
            aria-label="Sahifa"
            aria-valuetext={label(d, at)}
            onInput={(e) => setAt(+(e.target as HTMLInputElement).value)}
          />
          {at !== page && (
            <button class="btn sm block" onClick={() => onGo(at)}>
              {at}-sahifani ochish
            </button>
          )}
        </div>
        <ChipRow
          value={tab}
          options={[
            ["s", "Suralar"],
            ["j", "Juzlar"],
            ["m", "Xatcho'plar"],
          ]}
          onChange={setTab}
          label="Ro'yxat turi"
        />
        {tab === "s" && (
          <>
            <label class="search">
              <Icon n="search" s={19} />
              <input class="input" type="search" placeholder="Sura nomi yoki raqami" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} />
            </label>
            {rows.map((i) => (
              <button key={i} class={`q-row ${i === cur ? "on" : ""}`} onClick={() => onGo(d.s[i][1])}>
                <i class="num">{i + 1}</i>
                <span class="grow">
                  <b>{SURA[i]}</b>
                  <small class="num">
                    {d.s[i][3] ? "Makka" : "Madina"} · {d.s[i][2]} oyat · {d.s[i][1]}-sahifa
                  </small>
                </span>
                <span class="q-ar" lang="ar">
                  {d.s[i][0]}
                </span>
              </button>
            ))}
            {!rows.length && <p class="muted center" style="padding:24px 0">Bunday sura topilmadi</p>}
          </>
        )}
        {tab === "j" &&
          d.j.map(([n, k], i) => {
            const [s, a] = k.split(":").map(Number);
            return (
              <button key={i} class={`q-row ${i === juzOf(d, page) ? "on" : ""}`} onClick={() => onGo(n)}>
                <i class="num">{i + 1}</i>
                <span class="grow">
                  <b>{i + 1}-juz</b>
                  <small class="num">
                    {SURA[s - 1]}, {a}-oyatdan · {n}-sahifa
                  </small>
                </span>
              </button>
            );
          })}
        {tab === "m" &&
          (marks.length ? (
            marks.map((n) => (
              <button key={n} class={`q-row ${n === page ? "on" : ""}`} onClick={() => onGo(n)}>
                <i>
                  <Icon n="bookmark" s={16} fill />
                </i>
                <span class="grow">
                  <b>{SURA[suraOf(d, n)]}</b>
                  <small class="num">
                    {n}-sahifa · {juzOf(d, n) + 1}-juz
                  </small>
                </span>
              </button>
            ))
          ) : (
            <p class="muted center" style="padding:26px 12px">
              Sahifadagi xatcho'p belgisini bossangiz, shu yerda saqlanadi
            </p>
          ))}
        <p class="tiny faint center" style="margin-top:18px">
          Hafs rivoyati, Madina mushafi (Qirol Fahd majmuasi). Sahifa va satrlar bosma nusxadagidek.
        </p>
      </div>
    </Sheet>
  );
}
