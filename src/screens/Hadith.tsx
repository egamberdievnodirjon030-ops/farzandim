import { useEffect, useMemo, useState } from "preact/hooks";
import { APP_HADITHS, byId, GRADE_NAMES, refLabel, SUNNAHS } from "../data/index";
import type { Grade } from "../data/types";
import { BOOKS, bookInfo, gradeUz, loadSection, normAr, sectionOf, type ApiHadith } from "../lib/hadith-api";
import { APP_URL, NET_TEXT, probeNet, useBlocked, whyFailed, type NetFail } from "../lib/net";
import { go } from "../lib/router";
import { setState, toggleBookmark, useStore } from "../lib/store";
import { Icon } from "../ui/icons";
import { copyText, Empty, Seg, toast } from "../ui/kit";
import { HadithBlock } from "./SunnahView";
import { HadithArt } from "../art";
import { LiveArt } from "../live";
import { MushafCard } from "../mushaf/card";

const fmtN = (n: number) => n.toLocaleString("uz-UZ").replace(/,/g, " ");

/** To'plam muqovasi — har birining o'z charm rangi */
const COVERS: Record<string, string> = {
  bukhari: "#12573f",
  muslim: "#7a2433",
  abudawud: "#24386e",
  tirmidhi: "#0e5a66",
  nasai: "#6b4120",
  ibnmajah: "#553064",
  malik: "#33502a",
  nawawi: "#8a5a12",
  qudsi: "#2a2f38",
};
const BookCover = ({ id }: { id: string }) => (
  <div class="book" style={`--bk:${COVERS[id] || "#3a4a42"}`} aria-hidden="true">
    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.1">
      <path d="M12 2.500 14.800 9.200 21.500 12 14.800 14.800 12 21.500 9.200 14.800 2.500 12 9.200 9.200z" />
      <path d="M5.300 5.300 10.500 8.300M18.700 5.300 15.700 10.500M18.700 18.700 13.500 15.700M5.300 18.700 8.300 13.500" opacity=".7" />
      <circle cx="12" cy="12" r="2.600" />
    </svg>
  </div>
);

export function HadithHome() {
  const bm = useStore((s) => s.bookmarks);
  const total = BOOKS.reduce((a, b) => a + b.total, 0);
  const blocked = useBlocked();
  useEffect(probeNet, []);
  return (
    <div class="page">
      <div class="topbar">
        <h1>Hadislar</h1>
      </div>

      <MushafCard />

      <a href="#hadislar-ilova" class="pcard tap" style="margin-top:12px">
        <div class="photo shade-b">
          <LiveArt k="ilm-yoli" />
          <div class="over">
            <h3>O'zbekcha hadislar</h3>
            <p>{APP_HADITHS.length} ta sahih va hasan hadis · internetsiz ochiladi</p>
          </div>
        </div>
      </a>

      <a href="#hadis-lavhalari" class="srow tap" style="margin-top:12px">
        <div class="photo">
          <LiveArt k="tahlil-100" still />
        </div>
        <div class="grow">
          <h3>Hadis lavhalari</h3>
          <p>Har bir hadisning o'z jonli surati, {SUNNAH_HADITHS.length} ta</p>
        </div>
      </a>

      <section class="section">
        <div class="section-h">
          <h2>To'liq to'plamlar</h2>
          <span class="small faint">{fmtN(total)} hadis</span>
        </div>
        <p class="small muted" style="margin:-8px 0 14px">
          Asl arabcha matn va tarjima (rus / ingliz) bilan. Ochiq manbadan internet orqali yuklanadi va o'qilgan bo'limlar qurilmada saqlanadi.
        </p>
        {blocked && <BlockedNote what="To'liq to'plamlar bu oynada ochilmaydi" />}
        <div class="group">
          {BOOKS.map((b) => (
            <a key={b.id} href={`#kitob-${b.id}`} class="li tap">
              <BookCover id={b.id} />
              <div class="grow">
                <h3>{b.name}</h3>
                <p>
                  {b.author}
                  <br />
                  {fmtN(b.total)} hadis
                </p>
              </div>
              <Icon n="chevron-right" s={18} class="faint" />
            </a>
          ))}
        </div>
      </section>

      {bm.length > 0 && (
        <section class="section">
          <div class="section-h">
            <h2>Saqlanganlar</h2>
          </div>
          <div class="group">
            {bm.map((k) => {
              const [book, num] = k.split(":");
              const b = bookInfo(book);
              const sec = sectionOf(book, +num);
              return (
                <a key={k} class="li tap" href={sec ? `#kitob-${book}-${sec}-h${num}` : `#kitob-${book}`}>
                  <div class="li-ic">
                    <Icon n="bookmark" s={20} fill />
                  </div>
                  <div class="grow">
                    <h3>
                      {b?.name}, {num}
                    </h3>
                  </div>
                  <Icon n="chevron-right" s={18} class="faint" />
                </a>
              );
            })}
          </div>
        </section>
      )}

      <section class="section">
        <div class="info">
          <div class="li-ic">
            <Icon n="info" s={20} />
          </div>
          <div>
            <b>Manba haqida</b>
            <p class="small">
              To'liq to'plamlar ochiq «hadith-api» loyihasidan (fawazahmed0, Unlicense) olinadi. Raqamlash: Buxoriy — sunnah.com, Muslim — Muhammad Fuod Abdulboqiy. Ilovadagi o'zbekcha hadislar arabcha asl matn bilan
              solishtirilgan.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}

export function AppHadiths() {
  const [q, setQ] = useState("");
  const [g, setG] = useState<"all" | Grade>("all");
  const plain = (x: string) => x.toLowerCase().replace(/[ʻʼ'‘’`,;]/g, "");
  const words = plain(q).split(/\s+/).filter(Boolean);
  const ar = normAr(q.trim());
  // so'z, roviy, sunnat nomi yoki manba («Buxoriy 6464») bo'yicha
  const list = APP_HADITHS.filter((x) => {
    if (g !== "all" && x.h.g !== g && !(g === "sahih" && x.h.g === "muttafaq")) return false;
    if (!words.length) return true;
    const hay = plain(`${x.h.uz} ${x.h.by || ""} ${x.h.refs.map(refLabel).join(" ")} ${byId[x.sid].title}`);
    return words.every((w) => hay.includes(w)) || normAr(x.h.ar).includes(ar);
  });
  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => go("hadislar")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>Ilovadagi hadislar</h1>
        <span class="count">{list.length} ta</span>
      </div>
      <div class="search">
        <Icon n="search" s={19} />
        <input class="input" type="search" placeholder="So'z yoki manba: Buxoriy 6464" aria-label="Hadis qidirish" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} />
      </div>
      <div class="chips" style="margin-top:12px">
        {(
          [
            ["all", "Barchasi"],
            ["muttafaq", GRADE_NAMES.muttafaq],
            ["sahih", "Sahih"],
            ["hasan-sahih", GRADE_NAMES["hasan-sahih"]],
            ["hasan", GRADE_NAMES.hasan],
          ] as ["all" | Grade, string][]
        ).map(([v, l]) => (
          <button key={v} class={`chip ${g === v ? "on" : ""}`} onClick={() => setG(v)}>
            {l}
          </button>
        ))}
      </div>
      <div class="col" style="gap:14px;margin-top:18px">
        {list.map((x) => (
          <HadithBlock key={x.k} h={x.h} art={x.k} sid={x.sid} />
        ))}
        {!list.length && <Empty icon="search" title="Topilmadi" />}
      </div>
    </div>
  );
}

export function Book({ book, sec, h }: { book: string; sec?: number; h?: number }) {
  const b = bookInfo(book);
  const [num, setNum] = useState("");
  if (!b) return <Empty icon="book" title="Kitob topilmadi" />;
  if (sec != null) return <Reader book={book} sec={sec} hl={h} />;
  const jump = () => {
    const n = parseInt(num, 10);
    const s = n ? sectionOf(book, n) : null;
    if (s) go(`kitob-${book}-${s}-h${n}`);
    else toast("Bunday raqam topilmadi");
  };
  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => go("hadislar")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>{b.name}</h1>
      </div>
      <p class="muted small">
        {b.author} · {fmtN(b.total)} hadis
      </p>
      <form
        class="row"
        style="margin-top:14px"
        onSubmit={(e) => {
          e.preventDefault();
          jump();
        }}
      >
        <div class="search grow">
          <Icon n="search" s={19} />
          <input class="input" inputMode="numeric" placeholder={book === "muslim" ? "Hadis raqami (Abdulboqiy)" : "Hadis raqami"} value={num} onInput={(e) => setNum((e.target as HTMLInputElement).value.replace(/\D/g, ""))} />
        </div>
        <button class="btn" type="submit" style="height:52px" aria-label="O'tish">
          <Icon n="arrow-right" s={20} />
        </button>
      </form>
      <section class="section">
        <div class="group">
          {b.sections.map(([k, name, a, z, af, az]) => (
            <a key={k} class="li tap" href={`#kitob-${book}-${k}`}>
              <span class="num-badge">{k}</span>
              <div class="grow">
                <h3>{name}</h3>
                <p>{book === "muslim" ? `${af}–${az}` : `${a}–${z}`}</p>
              </div>
              <Icon n="chevron-right" s={18} class="faint" />
            </a>
          ))}
        </div>
      </section>
    </div>
  );
}

function Reader({ book, sec, hl }: { book: string; sec: number; hl?: number }) {
  const b = bookInfo(book)!;
  const lang = useStore((s) => s.settings.hadithLang);
  const bm = useStore((s) => s.bookmarks);
  const tr = b.langs.includes(lang) ? lang : "eng";
  const [data, setData] = useState<{ ar: ApiHadith[]; tr: ApiHadith[] } | null>(null);
  const [err, setErr] = useState<NetFail | null>(null);
  const [limit, setLimit] = useState(30);
  const [retry, setRetry] = useState(0);
  const s = b.sections.find((x) => x[0] === sec);
  const useAr = book === "muslim";

  useEffect(() => {
    let alive = true;
    setData(null);
    setErr(null);
    Promise.all([loadSection("ara", book, sec), loadSection(tr, book, sec).catch(() => [] as ApiHadith[])])
      .then(([ar, t]) => alive && setData({ ar, tr: t }))
      .catch(async () => {
        const w = await whyFailed();
        if (alive) setErr(w);
      });
    return () => {
      alive = false;
    };
  }, [book, sec, tr, retry]);

  const rows = useMemo(() => {
    if (!data) return [];
    const m = new Map(data.tr.map((x) => [x.hadithnumber, x]));
    return data.ar.filter((x) => x.text.trim()).map((x) => ({ a: x, t: m.get(x.hadithnumber) }));
  }, [data]);

  // Belgilangan hadisgacha ko'rsatish va unga o'tish
  useEffect(() => {
    if (!hl || !rows.length) return;
    const i = rows.findIndex((r) => Math.floor(useAr ? r.a.arabicnumber : r.a.hadithnumber) === hl);
    if (i >= 0 && i >= limit) setLimit(i + 10);
    setTimeout(() => document.getElementById(`h-${hl}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
  }, [hl, rows.length]);

  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => go(`kitob-${book}`)} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <div class="grow" style="min-width:0">
          <div class="small faint">
            {b.name}, {sec}-bo'lim
          </div>
          <h1 style="font-size:21px">{s?.[1]}</h1>
        </div>
      </div>
      <Seg
        value={tr}
        options={(b.langs.includes("rus") ? [["rus", "Ruscha"]] : []).concat([["eng", "Inglizcha"]]) as [string, string][]}
        onChange={(v) =>
          setState((x) => {
            x.settings.hadithLang = v as "rus" | "eng";
          })
        }
      />
      {!data && !err && (
        <div style="margin-top:16px">
          <div class="skel" />
          <div class="skel" />
          <div class="skel" />
        </div>
      )}
      {err && (
        <div class="card" style="margin-top:16px">
          <Empty
            icon={err === "blocked" ? "info" : "globe"}
            title={err === "blocked" ? "Bu oynada to'liq to'plamlar ochilmaydi" : err === "offline" ? "Internetga ulaning" : "Manba hozir javob bermadi"}
            text={
              err === "blocked"
                ? `${NET_TEXT.blockedWhere} To'liq to'plamlar ilovaning o'z saytida yoki telefonga o'rnatilgan ilovada ochiladi. Ilovadagi o'zbekcha hadislar esa shu yerda ham to'liq.`
                : err === "offline"
                  ? "To'liq to'plamlar ochiq manbadan yuklanadi. Bir marta ochilgan bo'limlar keyin internetsiz ham o'qiladi. Ilovadagi o'zbekcha hadislar esa doim oflayn mavjud."
                  : "Internet bor, lekin to'plamlar joylashgan ochiq manba javob bermadi. Birozdan so'ng qayta urinib ko'ring. Ilovadagi o'zbekcha hadislar esa doim mavjud."
            }
          >
            <div class="row" style="justify-content:center;flex-wrap:wrap">
              {err === "blocked" ? (
                APP_URL && (
                  <a class="btn sm" href={APP_URL} target="_blank" rel="noopener">
                    <Icon n="arrow-up-right" s={16} /> Ilovani ochish
                  </a>
                )
              ) : (
                <button class="btn sm" onClick={() => setRetry(retry + 1)}>
                  <Icon n="refresh" s={16} /> Qayta urinish
                </button>
              )}
              <a class="btn sm line" href="#hadislar-ilova">
                O'zbekcha hadislar
              </a>
            </div>
          </Empty>
        </div>
      )}
      {data && !rows.length && <Empty icon="book" title="Bu bo'lim bo'sh" text="Manbada bu bo'lim uchun matn yo'q." />}
      {data && (
        <div style="margin-top:8px">
          {rows.slice(0, limit).map(({ a, t }) => {
            const n = useAr ? a.arabicnumber : a.hadithnumber;
            const key = `${book}:${Math.floor(n)}`;
            const saved = bm.includes(key);
            const grades = [...new Set((a.grades || t?.grades || []).map((g) => gradeUz(g.grade)))];
            return (
              <article key={a.hadithnumber} id={`h-${Math.floor(n)}`} class={`hcard ${hl && Math.floor(n) === hl ? "hl" : ""}`}>
                <div class="row" style="gap:8px">
                  <span class="num-badge">{n}</span>
                  {grades.slice(0, 2).map((g) => (
                    <span key={g} class="tag">
                      {g}
                    </span>
                  ))}
                  <span class="grow" />
                  <button class="icon-btn flat" onClick={() => copyText(`${a.text}\n\n${t?.text || ""}\n\n— ${b.name}, ${n}`)} aria-label="Nusxa olish">
                    <Icon n="copy" s={17} />
                  </button>
                  <button
                    class={`icon-btn flat ${saved ? "on" : ""}`}
                    onClick={() => {
                      toggleBookmark(key);
                      toast(saved ? "Saqlanganlardan olindi" : "Saqlandi");
                    }}
                    aria-pressed={saved}
                    aria-label="Saqlash"
                  >
                    <Icon n="bookmark" s={18} fill={saved} />
                  </button>
                </div>
                <p class="ar" lang="ar">
                  {a.text}
                </p>
                {t?.text && (
                  <p class="tx" lang={tr === "rus" ? "ru" : "en"}>
                    {t.text}
                  </p>
                )}
              </article>
            );
          })}
          {rows.length > limit && (
            <button class="btn ghost block" style="margin-top:16px" onClick={() => setLimit(limit + 40)}>
              Yana ko'rsatish ({rows.length - limit})
            </button>
          )}
          <div class="row" style="margin-top:20px;gap:10px">
            {sec > b.sections[0][0] && (
              <a class="btn line grow" href={`#kitob-${book}-${sec - 1}`}>
                <Icon n="chevron-left" s={18} /> Oldingi
              </a>
            )}
            {sec < b.sections[b.sections.length - 1][0] && (
              <a class="btn grow" href={`#kitob-${book}-${sec + 1}`}>
                Keyingi <Icon n="chevron-right" s={18} />
              </a>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/** Barcha hadislar (Qur'on oyatlari ham) — lavha kalitlari bilan */
const SUNNAH_HADITHS = SUNNAHS.flatMap((s) => [s.hadith, ...(s.more || [])].map((h, i) => ({ h, s, k: i ? `${s.id}#${i}` : s.id })));

/** Hadis lavhalari ko'rgazmasi: har bir hadisning jonli rasmi va qisqa matni */
export function ArtGallery() {
  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => go("hadislar")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>Hadis lavhalari</h1>
        <span class="count">{SUNNAH_HADITHS.length} ta</span>
      </div>
      <p class="muted" style="margin:-4px 0 18px">
        Har bir hadisning mazmuni buyum, tabiat va nur orqali ko'rsatilgan. Odam tasviri yo'q.
      </p>
      <div class="art-grid">
        {SUNNAH_HADITHS.map((x) => (
          <a key={x.k} href={`#sunnat-${x.s.id}`} class="pcard tap">
            <HadithArt k={x.k} />
            <div class="tx">
              <h3>{x.s.title}</h3>
              <p class="muted clamp3" style="font-size:14.5px;margin-top:4px">{x.h.uz}</p>
            </div>
          </a>
        ))}
      </div>
    </div>
  );
}

/** Tashqi ulanish yopiq oynada ochilganda ko'rsatiladigan izoh */
export function BlockedNote({ what }: { what: string }) {
  return (
    <div class="info" style="margin-bottom:12px">
      <div class="li-ic">
        <Icon n="info" s={20} />
      </div>
      <div>
        <b>{what}</b>
        <p class="small">
          {NET_TEXT.blockedWhere} Ilovaning o'z saytida yoki telefonga o'rnatilgan ilovada hammasi ishlaydi.
          {APP_URL && (
            <>
              {" "}
              <a href={APP_URL} target="_blank" rel="noopener" style="font-weight:600;color:var(--primary);text-decoration:underline">
                Ilovani ochish
              </a>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
