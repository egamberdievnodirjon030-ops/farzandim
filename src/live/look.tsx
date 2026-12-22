/** «Atrofga qarash»: sahna ichida turgandek — telefon qayerga burilsa, o'sha tomon ko'rinadi */
import { useEffect, useState } from "preact/hooks";
import { Icon } from "../ui/icons";
import { SoundButton } from "../ui/sound";
import { flipLamps, lampsOff, LiveArt, openLook, whenLamp, whenLook } from "./index";
import { heading } from "./turn";

/** Sahna sarlavhasidagi tugma: atrofi chizilgan sahnalardagina ko'rinadi */
export function LookButton({ k, title }: { k: string; title: string }) {
  const [has, setHas] = useState(false);
  useEffect(() => {
    let dead = false;
    whenLook(k).then((x) => !dead && setHas(x));
    return () => {
      dead = true;
    };
  }, [k]);
  if (!has) return null;
  return (
    <button class="icon-btn glass" onClick={() => openLook(k, title)} aria-label="Sahnani to'liq ekranda ochish" title="To'liq ekran">
      <Icon n="expand" s={20} />
    </button>
  );
}

/** Sahnadagi chiroqni o'chirish/yoqish: alanganing o'ziga bossa ham bo'ladi, bu tugma — qulaylik uchun */
export function LampButton({ k }: { k: string }) {
  const [has, setHas] = useState(false);
  const [on, setOn] = useState(true);
  useEffect(() => {
    let dead = false;
    setOn(true);
    whenLamp(k).then((x) => !dead && setHas(x));
    lampsOff(k).then((x) => !dead && x && setOn(false));
    const f = (e: Event) => {
      const d = (e as CustomEvent).detail;
      if (d.k === k) setOn(d.on);
    };
    window.addEventListener("ihyo-lamp", f);
    return () => {
      dead = true;
      window.removeEventListener("ihyo-lamp", f);
    };
  }, [k]);
  if (!has) return null;
  const say = on ? "Chiroqni o'chirish" : "Chiroqni yoqish";
  return (
    <button class={`icon-btn glass lamp-btn ${on ? "on" : ""}`} onClick={() => flipLamps(k)} aria-label={say} title={say}>
      <Icon n="lamp" s={21} />
    </button>
  );
}

export function LookView() {
  const [s, setS] = useState<{ k: string; title: string } | null>(null);
  useEffect(() => {
    const f = (e: Event) => setS((e as CustomEvent).detail);
    window.addEventListener("ihyo-look", f);
    return () => window.removeEventListener("ihyo-look", f);
  }, []);
  return s ? <Full key={s.k} {...s} onClose={() => setS(null)} /> : null;
}

function Full({ k, title, onClose }: { k: string; title: string; onClose: () => void }) {
  const [hint, setHint] = useState<"" | "sense" | "drag">("");
  const [out, setOut] = useState(false);
  const close = () => {
    setOut(true);
    setTimeout(onClose, 200);
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === "Escape" && close();
    const hash = () => onClose();
    window.addEventListener("keydown", key);
    window.addEventListener("hashchange", hash);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    // datchik bor-yo'qligiga qarab maslahat
    const a = setTimeout(() => setHint(heading() ? "sense" : "drag"), 700);
    const b = setTimeout(() => setHint(""), 6200);
    return () => {
      window.removeEventListener("keydown", key);
      window.removeEventListener("hashchange", hash);
      document.body.style.overflow = prev;
      clearTimeout(a);
      clearTimeout(b);
    };
  }, []);
  return (
    <div class={`look ${out ? "out" : ""}`} role="dialog" aria-modal="true" aria-label={`Atrofga qarash: ${title}`} data-esc>
      <LiveArt k={k} full eager fps={60} label={title} class="dk" />
      <div class="look-top">
        <button class="icon-btn glass" onClick={close} aria-label="Yopish">
          <Icon n="x" s={20} />
        </button>
        <p>{title}</p>
        <LampButton k={k} />
        <SoundButton />
      </div>
      <div class={`look-hint ${hint ? "show" : ""}`} aria-hidden="true">
        <Icon n="around" s={22} />
        {hint === "drag" ? "Barmoq bilan suring — atrof aylanadi" : "Telefonni aylantiring yoki barmoq bilan suring"}
      </div>
    </div>
  );
}
