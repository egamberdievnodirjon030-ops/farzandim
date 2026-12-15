/**
 * Tashqi manbaga (to'liq hadis to'plamlari, azon yozuvlari) ulanib bo'lmaganda — sababini aniqlash.
 *
 *  - "offline": qurilmada internet yo'q;
 *  - "blocked": ilova tashqi saytlarga ulanish yopiq oynada ochilgan (masalan, Claude'dagi
 *    ko'rinish oynasi). Internet bor, lekin brauzer xavfsizlik siyosati so'rovni to'xtatadi;
 *  - "source": internet bor, ammo manba javob bermadi.
 */
import { useEffect, useState } from "preact/hooks";

export type NetFail = "offline" | "blocked" | "source";

/** Ilovaning o'z sayti (o'rnatiladigan to'liq versiya). Bo'sh bo'lsa — havola ko'rsatilmaydi. */
export const APP_URL = "";

let cspBlocked = false;
const subs = new Set<() => void>();

if (typeof document !== "undefined") {
  document.addEventListener("securitypolicyviolation", (e) => {
    const d = e.effectiveDirective || e.violatedDirective || "";
    if (/^(connect-src|media-src|default-src)/.test(d) && /^https?:/.test(e.blockedURI || "")) {
      cspBlocked = true;
      subs.forEach((f) => f());
    }
  });
}

/** Sahifa boshqa sayt ichiga (iframe) joylanganmi */
const framed = () => {
  try {
    return window.self !== window.top;
  } catch {
    return true;
  }
};

/** Tashqi ulanish yopiqligi hozircha ma'lummi */
export const isBlocked = () => cspBlocked;

/** So'rov muvaffaqiyatsiz tugagach — sababini aytadi */
export async function whyFailed(): Promise<NetFail> {
  if (typeof navigator !== "undefined" && navigator.onLine === false) return "offline";
  // Xavfsizlik siyosati hodisasi so'rov xatosidan sal keyin kelishi mumkin
  if (!cspBlocked) await new Promise((r) => setTimeout(r, 60));
  if (cspBlocked) return "blocked";
  return framed() ? "blocked" : "source";
}

let probed = false;
/**
 * Boshqa sayt ichida ochilganda tashqi ulanish bor-yo'qligini oldindan bilib qo'yish
 * (oddiy brauzerda va o'rnatilgan ilovada hech narsa qilmaydi).
 */
export function probeNet() {
  if (probed || !framed()) return;
  probed = true;
  fetch("https://raw.githubusercontent.com/fawazahmed0/hadith-api/1/info.min.json", { method: "HEAD" })
    .then(() => undefined)
    .catch(async () => {
      if ((await whyFailed()) === "blocked" && !cspBlocked) {
        cspBlocked = true;
        subs.forEach((f) => f());
      }
    });
}

/** Tashqi ulanish yopiqligini kuzatuvchi hook */
export function useBlocked() {
  const [b, setB] = useState(cspBlocked);
  useEffect(() => {
    const f = () => setB(true);
    subs.add(f);
    if (cspBlocked) setB(true);
    return () => void subs.delete(f);
  }, []);
  return b;
}

/** Foydalanuvchiga tushuntirish matnlari */
export const NET_TEXT = {
  blockedWhere:
    "Ilova hozir Claude'dagi ko'rinish oynasida ochilgan. Bu oyna xavfsizlik uchun tashqi saytlarga ulanishni yopib qo'yadi — internetingiz joyida, ilovada ham xato yo'q.",
};
