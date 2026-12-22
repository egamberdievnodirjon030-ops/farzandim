/**
 * Jonli lavha: avval tiniq surat ko'rinadi, so'ng ekranga kirganda ustidan jonli (WebGL) tasvir silliq ochiladi.
 * Harakat o'chirilgan yoki qurilma sekin bo'lsa — bitta tiniq kadr chiziladi; WebGL yo'q bo'lsa — surat o'zi qoladi.
 */
import { useEffect, useRef, useState } from "preact/hooks";
import { gestures } from "./drag";
import { puff } from "./puff";
import { allowTurn, askTurn } from "./turn";
import { Icon } from "../ui/icons";
import type { Live } from "./types";
import type { View } from "./engine";
import TINT from "./tint.json";

export const ART = `${import.meta.env.BASE_URL}art/`;
export const posterUrl = (k: string, bare = 0) => `${ART}${k.replace("#", "_")}${bare ? `.b${bare}` : ""}.webp`;

type Man = Record<string, Live>;
type Eng = typeof import("./engine");
let man: Man | null = null;
let eng: Eng | null = null;
let boot: Promise<void> | null = null;
const loadLive = () =>
  (boot ||= Promise.all([import("./manifest.json"), import("./engine")]).then(([m, e]) => {
    man = (m.default ?? m) as unknown as Man;
    for (const k in man) man[k].base = ART;
    eng = e;
  }));

const reduced = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;
const motionOn = () => document.documentElement.dataset.motion !== "off" && !reduced();

export interface LiveProps {
  k: string;
  /** kesimda diqqat markazi: 0 — tepa, 1 — past */
  focus?: number;
  fps?: number;
  /** faqat surat (jonlantirilmaydi) */
  still?: boolean;
  /** birinchi ekrandagi asosiy lavha — darhol yuklanadi */
  eager?: boolean;
  label?: string;
  class?: string;
  /** to'liq ekranli «atrofga qarash» rejimi */
  full?: boolean;
  /** katta sahna: atrofi o'zi yuklanadi va telefon burilishi bilan birga buriladi */
  tall?: boolean;
  /** mazmuni chiroqni o'chirish bo'lgan lavhada — shu ishni bajaradigan tugma */
  lamp?: boolean;
  /** sahnadan nechta buyum olingan (surat uchun; jonli ko'rinishda View.bare) */
  bare?: number;
  /** jonli ko'rinish tayyor bo'lganda (null — jonli chizib bo'lmaydi) */
  onView?: (v: View | null, eng: Eng | null) => void;
}

/** Shu lavhaning 360° atrofi bormi (va qurilma chiza oladimi) */
export const whenLook = (k: string) =>
  loadLive()
    .then(() => !!(man?.[k]?.p && eng?.liveSupported()))
    .catch(() => false);

/** Shu lavhada qo'l bilan o'chirib-yoqsa bo'ladigan chiroq bormi */
export const whenLamp = (k: string) =>
  loadLive()
    .then(() => !!(man?.[k] && eng?.liveSupported() && eng.hasLamps(man[k])))
    .catch(() => false);

/** Chiroqlari avval o'chirib qo'yilganmi */
export const lampsOff = (k: string) => loadLive().then(() => !!(man?.[k] && eng?.lampsOut(k, man[k])), () => false);

function lampChanged(k: string, on: boolean) {
  puff(on);
  window.dispatchEvent(new CustomEvent("ihyo-lamp", { detail: { k, on } }));
}
/** Chiroqlarni aniq o'chirish yoki yoqish (ovozi bilan) */
export function lampsTo(v: View, e: Eng, on: boolean) {
  e.setLamps(v, on);
  lampChanged(v.id, on);
}
export function flipLamps(k: string) {
  const on = eng?.toggleLamps(k);
  if (on != null) lampChanged(k, on);
}

export function LiveArt({ k, focus = 0.5, fps = 30, still, eager, label, class: cl = "", full, tall, lamp, bare, onView }: LiveProps) {
  const box = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const [vis, setVis] = useState(false);
  const [on, setOn] = useState(false);
  const [ok, setOk] = useState(true);
  const [turn, setTurn] = useState(false);
  const [burn, setBurn] = useState(true);
  /** jonli chizib bo'lmaydigan qurilma: surat kesilmay, butunligicha turadi */
  const [flat, setFlat] = useState(false);
  const comp = useRef<HTMLButtonElement>(null);
  /** ekrandan chiqib qaytgan sahna o'sha tomonga qarab turaveradi */
  const kept = useRef<{ k: string; look: View["look"] } | null>(null);
  /** yuklangan surat; yangi lavha to'liq ochilguncha ostida eskisi (prev) ko'rinib turadi */
  const [shown, setShown] = useState<string | null>(null);
  const [prev, setPrev] = useState<string | null>(null);

  useEffect(() => {
    const el = box.current;
    if (!el || still) return;
    if (typeof IntersectionObserver === "undefined") {
      setVis(true);
      return;
    }
    const io = new IntersectionObserver(([e]) => setVis(e.isIntersecting && e.intersectionRatio > 0.12), { threshold: [0, 0.13, 0.3] });
    io.observe(el);
    return () => io.disconnect();
  }, [still]);

  useEffect(() => {
    setOn(false);
    setOk(true);
    if (!lamp) return;
    setBurn(true);
    lampsOff(k).then((x) => x && setBurn(false));
    const f = (e: Event) => {
      const d = (e as CustomEvent).detail;
      if (d.k === k) setBurn(d.on);
    };
    window.addEventListener("ihyo-lamp", f);
    return () => window.removeEventListener("ihyo-lamp", f);
  }, [k, lamp]);

  useEffect(() => {
    if (shown !== k) return;
    const t = setTimeout(() => setPrev(k), 450);
    return () => clearTimeout(t);
  }, [shown, k]);

  useEffect(() => {
    if (still || !vis) return;
    let dead = false;
    let off: (() => void) | undefined;
    let view: ReturnType<Eng["addView"]> = null;
    // tez varaqlashda bekorga yuklamaslik uchun qisqa kutish
    const t = setTimeout(
      () => {
        loadLive()
          .then(() => {
            const m = man?.[k];
            if (dead || !m || !cv.current || !eng) return;
            if (tall && !eng.liveSupported()) {
              onView?.(null, null);
              return setFlat(true);
            }
            view = eng.addView({ id: k, m, el: cv.current, focus, fps, once: !motionOn(), full, tall, look: kept.current?.k === k ? kept.current.look : undefined, onReady: () => !dead && setOn(true) });
            if (view) onView?.(view, eng);
            if (!view || !eng.canTurn(m) || !box.current) return;
            const v = view;
            const e = eng;
            kept.current = { k, look: v.look };
            if (tall) askTurn();
            setTurn(true);
            off = gestures(box.current, v, e, (r) => lampChanged(k, r === "lit"));
            // kichik kompas: qayerga burilganini ko'rsatadi, bosilsa asosiy ko'rinishga qaytaradi
            v.look.onTurn = (yaw, pitch) => {
              const c = comp.current;
              if (!c) return;
              c.style.setProperty("--yaw", `${yaw}rad`);
              c.classList.toggle("show", Math.hypot(yaw, pitch) > 0.3);
            };
            if (comp.current)
              comp.current.onclick = (ev) => {
                ev.preventDefault();
                ev.stopPropagation();
                e.recenter(v);
              };
          })
          .catch(() => undefined);
      },
      eager ? 0 : 160,
    );
    return () => {
      dead = true;
      clearTimeout(t);
      off?.();
      if (view && eng) eng.removeView(view);
    };
  }, [k, vis, still, focus, fps, full, tall]);

  const pics = prev && prev !== k ? [prev, k] : [k];
  const tint = (TINT as Record<string, string>)[k];
  return (
    <div
      ref={box}
      class={`live ${on ? "on" : ""} ${ok ? "" : "bad"} ${flat ? "flat" : ""} ${cl}`}
      style={`${tint ? `background-color:#${tint};` : ""}${flat ? `--pic:url("${new URL(posterUrl(k, bare), location.href).href}")` : ""}`}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      {pics.map((x) =>
        x === k && !ok ? null : (
          <img
            key={x}
            class={x === shown || x !== k ? "ready" : ""}
            src={posterUrl(x, x === k ? bare : 0)}
            alt=""
            loading={eager ? "eager" : "lazy"}
            decoding="async"
            draggable={false}
            style={`object-position:50% ${focus * 100}%`}
            onLoad={() => x === k && setShown(k)}
            onError={() => x === k && setOk(false)}
          />
        ),
      )}
      {!still && <canvas ref={cv} />}
      {!still && (
        <div class={`live-ui ${turn || (lamp && on) ? "on" : ""}`}>
          <button class="compass" ref={comp} aria-label="Asosiy ko'rinishga qaytish" tabIndex={-1}>
            <i />
          </button>
          {lamp && on && (
            <button
              class={`look-btn lamp ${burn ? "on" : ""}`}
              onClick={(e) => {
                e.preventDefault();
                e.stopPropagation();
                flipLamps(k);
              }}
            >
              <Icon n="lamp" s={17} /> {burn ? "Chiroqni o'chiring" : "Chiroqni yoqing"}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

/** To'liq ekranda atrofga qarash. iPhone datchik ruxsatini faqat bosish paytida so'raydi */
export function openLook(k: string, title: string) {
  void allowTurn();
  window.dispatchEvent(new CustomEvent("ihyo-look", { detail: { k, title } }));
}

/** Kichik suratcha (ro'yxatlar uchun) */
export const Thumb = ({ k, class: cl = "", focus = 0.5 }: { k: string; class?: string; focus?: number }) => <LiveArt k={k} still class={cl} focus={focus} />;
