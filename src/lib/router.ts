import { useEffect, useState } from "preact/hooks";
import type { Tod } from "../data/types";

const TODS: Tod[] = ["fajr", "morning", "noon", "asr", "maghrib", "isha"];

export type Route =
  | { name: "bugun" }
  | { name: "kun" }
  | { name: "reja"; date?: string }
  | { name: "sunnatlar"; cat?: string }
  | { name: "sunnat"; id: string; tod?: Tod }
  | { name: "hadislar" }
  | { name: "ilova" }
  | { name: "hlavha" }
  | { name: "kitob"; book: string; sec?: number; h?: number }
  | { name: "quron"; s?: number; a?: number; p?: number }
  | { name: "natija" }
  | { name: "sozlamalar" }
  | { name: "eslatmalar" }
  | { name: "hozir"; act?: string }
  | { name: "boshlash" }
  | { name: "lavhalar"; id?: string };

export function parse(hash: string): Route {
  const h = decodeURIComponent(hash.replace(/^#/, ""));
  let m: RegExpMatchArray | null;
  if (!h || h === "bugun") return { name: "bugun" };
  if (h === "bir-kun") return { name: "kun" };
  if (h === "reja") return { name: "reja" };
  if ((m = h.match(/^reja-(\d{4}-\d{2}-\d{2})$/))) return { name: "reja", date: m[1] };
  if (h === "sunnatlar") return { name: "sunnatlar" };
  if ((m = h.match(/^sunnatlar-([a-z]+)$/))) return { name: "sunnatlar", cat: m[1] };
  if ((m = h.match(/^sunnat-([a-z0-9-]+?)(?:--([a-z]+))?$/)))
    return { name: "sunnat", id: m[1], tod: TODS.includes(m[2] as Tod) ? (m[2] as Tod) : undefined };
  if (h === "hadislar") return { name: "hadislar" };
  if (h === "hadislar-ilova") return { name: "ilova" };
  if (h === "hadis-lavhalari") return { name: "hlavha" };
  if ((m = h.match(/^kitob-([a-z]+)(?:-(\d+))?(?:-h(\d+))?$/)))
    return { name: "kitob", book: m[1], sec: m[2] ? +m[2] : undefined, h: m[3] ? +m[3] : undefined };
  // mushaf: #quron, #quron-s18 (sura), #quron-2-255 (oyat), #quron-b293 (sahifa)
  if (h === "quron") return { name: "quron" };
  if ((m = h.match(/^quron-s(\d+)$/)) && +m[1] >= 1 && +m[1] <= 114) return { name: "quron", s: +m[1] };
  if ((m = h.match(/^quron-b(\d+)$/)) && +m[1] >= 1 && +m[1] <= 604) return { name: "quron", p: +m[1] };
  if ((m = h.match(/^quron-(\d+)-(\d+)$/)) && +m[1] >= 1 && +m[1] <= 114) return { name: "quron", s: +m[1], a: +m[2] };
  if (h === "natija") return { name: "natija" };
  if (h === "sozlamalar") return { name: "sozlamalar" };
  if (h === "eslatmalar") return { name: "eslatmalar" };
  // «Hozir nima bilan bandsiz?»: #hozir, #hozir-ish
  if ((m = h.match(/^hozir(?:-([a-z-]+))?$/))) return { name: "hozir", act: m[1] };
  if (h === "boshlash") return { name: "boshlash" };
  if (h === "lavhalar") return { name: "lavhalar" };
  if ((m = h.match(/^lavha-([a-z]+)$/))) return { name: "lavhalar", id: m[1] };
  return { name: "bugun" };
}

/** Sunnat sahifasi havolasi; `tod` bo'lsa — sahna o'sha vaqtda ko'rinadi */
export const sunnahHref = (id: string, tod?: Tod) => `#sunnat-${id}${tod ? `--${tod}` : ""}`;

export const go = (hash: string) => {
  const target = "#" + hash.replace(/^#/, "");
  if (location.hash === target) window.dispatchEvent(new HashChangeEvent("hashchange"));
  else location.hash = target;
};

let navigated = false;

/** Ilova ichida yurilgan bo'lsa — orqaga, aks holda (to'g'ridan-to'g'ri havola) — asosiy sahifaga */
export const back = (fallback = "bugun") => {
  if (navigated && history.length > 1) history.back();
  else go(fallback);
};

export function useRoute() {
  const [r, setR] = useState(() => parse(location.hash));
  useEffect(() => {
    const f = () => {
      navigated = true;
      setR(parse(location.hash));
    };
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  return r;
}

/** Tab (pastki menyu) qaysi marshrutga tegishli */
export function tabOf(r: Route) {
  switch (r.name) {
    case "bugun":
    case "hozir":
      return "bugun";
    case "reja":
      return "reja";
    case "sunnatlar":
    case "sunnat":
    case "lavhalar":
      return "sunnatlar";
    case "hadislar":
    case "ilova":
    case "kitob":
      return "hadislar";
    case "natija":
      return "natija";
    default:
      return "";
  }
}
