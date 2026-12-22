/**
 * Jonli lavha: avval tiniq surat ko'rinadi, so'ng ekranga kirganda ustidan jonli (WebGL) tasvir silliq ochiladi.
 * Harakat o'chirilgan yoki qurilma sekin bo'lsa — bitta tiniq kadr chiziladi; WebGL yo'q bo'lsa — surat o'zi qoladi.
 */
import { useEffect, useRef, useState } from "preact/hooks";
import type { Live } from "./types";
import TINT from "./tint.json";

export const ART = `${import.meta.env.BASE_URL}art/`;
export const posterUrl = (k: string) => `${ART}${k.replace("#", "_")}.webp`;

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
}

export function LiveArt({ k, focus = 0.5, fps = 30, still, eager, label, class: cl = "" }: LiveProps) {
  const box = useRef<HTMLDivElement>(null);
  const cv = useRef<HTMLCanvasElement>(null);
  const [vis, setVis] = useState(false);
  const [on, setOn] = useState(false);
  const [ok, setOk] = useState(true);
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
  }, [k]);

  useEffect(() => {
    if (shown !== k) return;
    const t = setTimeout(() => setPrev(k), 450);
    return () => clearTimeout(t);
  }, [shown, k]);

  useEffect(() => {
    if (still || !vis) return;
    let dead = false;
    let view: ReturnType<Eng["addView"]> = null;
    // tez varaqlashda bekorga yuklamaslik uchun qisqa kutish
    const t = setTimeout(
      () => {
        loadLive()
          .then(() => {
            const m = man?.[k];
            if (dead || !m || !cv.current || !eng) return;
            view = eng.addView({ id: k, m, el: cv.current, focus, fps, once: !motionOn(), onReady: () => !dead && setOn(true) });
          })
          .catch(() => undefined);
      },
      eager ? 0 : 160,
    );
    return () => {
      dead = true;
      clearTimeout(t);
      if (view && eng) eng.removeView(view);
    };
  }, [k, vis, still, focus, fps]);

  const pics = prev && prev !== k ? [prev, k] : [k];
  const tint = (TINT as Record<string, string>)[k];
  return (
    <div
      ref={box}
      class={`live ${on ? "on" : ""} ${ok ? "" : "bad"} ${cl}`}
      style={tint ? `background-color:#${tint}` : undefined}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
    >
      {pics.map((x) =>
        x === k && !ok ? null : (
          <img
            key={x}
            class={x === shown || x !== k ? "ready" : ""}
            src={posterUrl(x)}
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
    </div>
  );
}

/** Kichik suratcha (ro'yxatlar uchun) */
export const Thumb = ({ k, class: cl = "", focus = 0.5 }: { k: string; class?: string; focus?: number }) => <LiveArt k={k} still class={cl} focus={focus} />;
