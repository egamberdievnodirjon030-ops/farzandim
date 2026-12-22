/**
 * Android ilovasi (Capacitor) bilan bog'lanish.
 *
 * Ilova telefonga o'rnatilganda:
 *  - azon namoz vaqtida ilova yopiq yoki telefon qulflangan bo'lsa ham yangraydi (Android budilnigi orqali);
 *  - «orqaga» tugmasi avval ochiq oynani yopadi, keyin oldingi sahifaga qaytadi;
 *  - tizim panellari (soat, batareya) mavzuga mos rangda;
 *  - ulashish telefonning o'z ulashish oynasi orqali.
 * Brauzerda (PWA) va ko'rinish oynasida bu fayl hech narsa qilmaydi.
 */
import { Capacitor, registerPlugin, type PluginListenerHandle } from "@capacitor/core";
import { parseState, replaceState, savedAt, setPersistHook } from "./store";

export const isNative = Capacitor.isNativePlatform();

export interface AdhanItem {
  /** vaqt (epoch, ms) */
  at: number;
  prayer: string;
  title: string;
  body: string;
}

export interface NativeStatus {
  /** qurilmada saqlangan azon yozuvlari: slot → muazzin */
  sounds: { main?: string; fajr?: string };
  notifications: "granted" | "denied" | "prompt" | "prompt-with-rationale";
  /** aniq vaqtli budilnikka ruxsat */
  exact: boolean;
  /** batareya tejash ilovani cheklamaydi */
  battery: boolean;
  scheduled: number;
  next: number;
  nextPrayer: string;
  playing: boolean;
  /** hozir azoni yangrayotgan namoz */
  ringing?: string;
}

interface IhyoNativePlugin {
  scheduleAdhan(o: { items: AdhanItem[]; volume: number }): Promise<NativeStatus>;
  cancelAdhan(): Promise<void>;
  saveSound(o: { slot: "main" | "fajr"; id: string; gain: number; data: string }): Promise<void>;
  status(): Promise<NativeStatus>;
  requestNotifications(): Promise<NativeStatus>;
  openNotificationSettings(): Promise<void>;
  requestBattery(): Promise<void>;
  stopAdhan(): Promise<void>;
  share(o: { title: string; text: string }): Promise<void>;
  setTheme(o: { dark: boolean; lightIcons: boolean; color: string }): Promise<void>;
  consumeLaunch(): Promise<{ prayer?: string; playing?: boolean }>;
  saveState(o: { data: string; ts: number }): Promise<void>;
  loadState(): Promise<{ data?: string; ts?: number }>;
  keepAwake(o: { on: boolean }): Promise<void>;
  addListener(ev: "adhan" | "adhanOpen" | "adhanEnded", f: (d: { prayer?: string; playing?: boolean }) => void): Promise<PluginListenerHandle>;
}

export const Native = registerPlugin<IhyoNativePlugin>("IhyoNative");

/** Ilova ochilganda bir marta */
export async function initNative() {
  if (!isNative) return;
  document.documentElement.classList.add("native");
  // Holatning zaxira nusxasi: ilova to'satdan yopilsa ham oxirgi belgilar yo'qolmaydi
  try {
    const r = await Native.loadState();
    if (r.data && (r.ts || 0) > savedAt()) replaceState(parseState(r.data));
  } catch {
    /* zaxira yo'q */
  }
  setPersistHook((data, ts) => void Native.saveState({ data, ts }).catch(() => undefined));
  const { App } = await import("@capacitor/app");
  await App.addListener("backButton", ({ canGoBack }) => {
    // Ochiq oyna (varaq, azon oynasi) bo'lsa — avval uni yopamiz
    if (document.querySelector(".sheet-wrap, .adhan[aria-modal], [data-esc]")) {
      window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
      return;
    }
    const h = location.hash.replace(/^#/, "");
    if (canGoBack && h && h !== "bugun") history.back();
    else if (h && h !== "bugun") location.hash = "bugun";
    else void App.minimizeApp();
  });
}

let themeDark = false;
let sent = "";
let watching = false;
let queued = false;

/** Holat satri (soat, batareya) ostida surat yoki qorong'i oyna turibdimi */
function photoUnderBar() {
  const top = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--safe-area-inset-top")) || 0;
  // eski WebView'da sahifa holat satridan pastda boshlanadi — u yerda faqat mavzu rangi
  if (!top) return false;
  return !!document.elementFromPoint(window.innerWidth / 2, top / 2)?.closest(".live, .shade-t, .shade-b, .photo, .counter, .mushaf, .celebrate, .sheet-wrap");
}

function syncBars() {
  queued = false;
  const lightIcons = themeDark || photoUnderBar();
  const key = `${themeDark}-${lightIcons}`;
  if (key === sent) return;
  sent = key;
  void Native.setTheme({ dark: themeDark, lightIcons, color: themeDark ? "#0b100e" : "#f3f5f2" }).catch(() => (sent = ""));
}

const queueBars = () => {
  if (queued) return;
  queued = true;
  requestAnimationFrame(syncBars);
};

/** Tizim panellari rangini mavzuga va ularning ostidagi suratga moslash */
export function nativeTheme(dark: boolean) {
  if (!isNative) return;
  themeDark = dark;
  sent = "";
  queueBars();
  if (watching) return;
  watching = true;
  window.addEventListener("scroll", queueBars, { passive: true, capture: true });
  window.addEventListener("resize", queueBars);
  // sahifa almashganda, oyna ochilib-yopilganda
  new MutationObserver(queueBars).observe(document.body, { childList: true, subtree: true });
  void import("@capacitor/app").then(({ App }) =>
    App.addListener("resume", () => {
      sent = "";
      queueBars();
    }),
  );
}

/** O'qish paytida ekran o'chib qolmasin; qaytarilgan funksiya bekor qiladi */
export function keepAwake(): () => void {
  if (isNative) {
    void Native.keepAwake({ on: true }).catch(() => undefined);
    return () => void Native.keepAwake({ on: false }).catch(() => undefined);
  }
  let lock: { release(): Promise<void> } | null = null;
  let off = false;
  const take = () => {
    if (document.hidden || off) return;
    (navigator as unknown as { wakeLock?: { request(t: "screen"): Promise<{ release(): Promise<void> }> } }).wakeLock
      ?.request("screen")
      .then((l) => (off ? void l.release() : void (lock = l)))
      .catch(() => undefined);
  };
  take();
  document.addEventListener("visibilitychange", take);
  return () => {
    off = true;
    document.removeEventListener("visibilitychange", take);
    void lock?.release().catch(() => undefined);
  };
}

/** Matnni telefonning ulashish oynasi orqali yuborish */
export async function nativeShare(title: string, text: string) {
  await Native.share({ title, text });
}
