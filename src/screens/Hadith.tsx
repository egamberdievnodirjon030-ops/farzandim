import { useEffect, useMemo, useState } from "preact/hooks";
import { APP_HADITHS, byId, GRADE_NAMES, SUNNAHS } from "../data/index";
import type { Grade } from "../data/types";
import { BOOKS, bookInfo, gradeUz, loadSection, normAr, sectionOf, type ApiHadith } from "../lib/hadith-api";
import { APP_URL, NET_TEXT, probeNet, useBlocked, whyFailed, type NetFail } from "../lib/net";
import { go } from "../lib/router";
import { setState, toggleBookmark, useStore } from "../lib/store";
import { Icon } from "../ui/icons";
import { copyText, Empty, Seg, toast } from "../ui/kit";
import { HadithBlock } from "./SunnahView";
import { HadithArt } from "../art";

const fmtN = (n: number) => n.toLocaleString("uz-UZ").replace(/,/g, " ");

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

      <a href="#hadislar-ilova" class="card green tap" style="display:block;position:relative;overflow:hidden">
        <div class="pattern" />
        <div style="position:relative">
          <span class="tag" style="background:rgba(255,255,255,.15);color:#fff">
            <Icon n="scroll" s={13} /> O'zbekcha · oflayn
          </span>
          <h2 class="display" style="font-size:24px;margin-top:10px">
            Ilovadagi hadislar
          </h2>
          <p class="muted small" style="margin-top:4px">
            {APP_HADITHS.length} ta sahih va hasan hadis — har biri tekshirilgan manba raqami bilan, o'zbek tiliga tarjima qilingan va amaliy sunnatga bog'langan.
          </p>
          <div class="row" style="margin-top:12px;font-weight:700">
            O'qish <Icon n="arrow-right" s={17} />
          </div>
        </div>
      </a>

      <a href="#hadis-lavhalari" class="li tap" style="margin-top:12px">
        <div class="li-ic" style="width:52px;height:52px;border-radius:16px">
          <Icon n="sparkle" s={24} />
        </div>
        <div class="grow">
          <h3>Hadis lavhalari</h3>
          <p>Har bir hadisga mos jonli rasm — {SUNNAH_HADITHS.length} ta</p>
        </div>
        <Icon n="chevron-right" s={18} class="faint" />
      </a>

      <section class="section">
        <div class="section-h">
          <h2>To'liq to'plamlar</h2>
          <span class="small faint">{fmtN(total)} hadis</span>
        </div>
        <p class="small muted" style="margin:-4px 0 12px">
          Asl arabcha matn va tarjima (rus / ingliz) bilan. Ochiq manbadan internet orqali yuklanadi va o'qilgan bo'limlar qurilmada saqlanadi.
        </p>
        {blocked && <BlockedNote what="To'liq to'plamlar bu oynada ochilmaydi" />}
        <div class="list stagger">
          {BOOKS.map((b) => (
            <a key={b.id} href={`#kitob-${b.id}`} class="li tap">
              <div class="li-ic" style="width:52px;height:52px;border-radius:16px">
                <Icon n="book" s={24} />
              </div>
              <div class="grow">
                <h3>{b.name}</h3>
                <p>
                  {b.author} · {fmtN(b.total)} hadis · {b.sections.length} bo'lim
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
          <div class="list">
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
  const qq = q.trim().toLowerCase().replace(/[ʻʼ'‘’`]/g, "");
  const list = APP_HADITHS.filter((x) => (g === "all" || x.h.g === g || (g === "sahih" && x.h.g === "muttafaq")) && (!qq || (x.h.uz + " " + (x.h.by || "") + " " + byId[x.sid].title).toLowerCase().replace(/[ʻʼ'‘’`]/g, "").includes(qq) || normAr(x.h.ar).includes(normAr(q.trim()))));
  return (
    <div class="page">
      <div class="topbar">
        <button class="icon-btn" onClick={() => go("hadislar")} aria-label="Orqaga">
          <Icon n="chevron-left" s={20} />
        </button>
        <h1>Ilovadagi hadislar</h1>
        <span class="tag">{list.length}</span>
      </div>
      <div class="search">
        <Icon n="search" s={19} />
        <input class="input" type="search" placeholder="O'zbekcha yoki arabcha qidirish" value={q} onInput={(e) => setQ((e.target as HTMLInputElement).value)} />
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
        {list.slice(0, 200).map((x, i) => (
          <div key={i}>
            <HadithBlock h={x.h} art={x.k} />
            <a href={`#sunnat-${x.sid}`} class="row small" style="margin:8px 4px 0;color:var(--primary);font-weight:700;gap:6px">
              <Icon n="leaf" s={15} /> Amalda: {byId[x.sid].title}
            </a>
          </div>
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
        <h1 style="font-size:24px">{b.name}</h1>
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
        <div class="list">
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
          <div class="caps faint">
            {b.name} · {sec}-bo'lim
          </div>
          <h1 style="font-size:22px;font-family:var(--f-display);font-weight:600">{s?.[1]}</h1>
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
                    <span key={g} class="tag gold">
                      {g}
                    </span>
                  ))}
                  <span class="grow" />
                  <button class="icon-btn" style="width:36px;height:36px;background:none" onClick={() => copyText(`${a.text}\n\n${t?.text || ""}\n\n— ${b.name}, ${n}`)} aria-label="Nusxa olish">
                    <Icon n="copy" s={17} />
                  </button>
                  <button
                    class="icon-btn"
                    style={`width:36px;height:36px;background:none;${saved ? "color:var(--primary)" : ""}`}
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
        <span class="tag">{SUNNAH_HADITHS.length}</span>
      </div>
      <p class="small muted" style="margin:0 2px 14px">
        Har bir hadis mazmuniga mos jonli rasm. Odam tasvirlari yo'q — buyumlar, tabiat, nur va yozuv orqali. Rasmni bosib, sunnatning o'zini oching.
      </p>
      <div class="art-grid">
        {SUNNAH_HADITHS.map((x) => (
          <a key={x.k} href={`#sunnat-${x.s.id}`} class="hadith tap has-art art-card">
            <HadithArt k={x.k} />
            <p class="small" style="font-weight:700;color:var(--primary)">{x.s.title}</p>
            <p class="small muted art-q">{x.h.uz}</p>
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
              <a href={APP_URL} target="_blank" rel="noopener" style="font-weight:700;text-decoration:underline">
                Ilovani ochish
              </a>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
