/**
 * Telefon qayerga qarab turganini aniqlaydi: kamera yo'nalishining azimuti va balandligi (radian).
 * Yotqizib ushlangan telefon uchun ustki chetining yo'nalishi hisobga olinadi — shunda har qanday holatda burilish tabiiy.
 */
export interface Heading {
  yaw: number;
  pitch: number;
  /** burchak tezligi (rad/s), silliqlangan */
  speed: number;
}

let cur: Heading | null = null;
let at = 0;
let on = false;
let cont = 0;

const D = Math.PI / 180;
export function solve(alpha: number, beta: number, gamma: number) {
  const a = alpha * D;
  const b = beta * D;
  const g = gamma * D;
  // orqa kamera yo'nalishi: x — sharq, y — shimol, z — tepa
  const x = -Math.cos(a) * Math.sin(g) - Math.sin(a) * Math.sin(b) * Math.cos(g);
  const y = -Math.sin(a) * Math.sin(g) + Math.cos(a) * Math.sin(b) * Math.cos(g);
  const z = -Math.cos(b) * Math.cos(g);
  // telefon yotiq tutilganda ustki cheti qaragan tomon
  const k = Math.max(0, -z);
  const hx = x - Math.sin(a) * Math.cos(b) * k;
  const hy = y + Math.cos(a) * Math.cos(b) * k;
  return { yaw: Math.atan2(hx, hy), pitch: Math.asin(Math.max(-1, Math.min(1, z))) };
}

function onEvent(e: DeviceOrientationEvent) {
  if (e.alpha == null || e.beta == null || e.gamma == null) return;
  const n = solve(e.alpha, e.beta, e.gamma);
  const t = performance.now();
  let v = 0;
  if (cur) {
    const dt = Math.max(0.004, (t - at) / 1000);
    let d = n.yaw - (cur.yaw % (2 * Math.PI));
    d -= Math.round(d / (2 * Math.PI)) * 2 * Math.PI;
    // tekis burchak: 180° dan o'tganda sakramaydi
    cont += d;
    v = Math.hypot(d, n.pitch - cur.pitch) / dt;
    cur = { yaw: cont, pitch: n.pitch, speed: cur.speed * 0.9 + v * 0.1 };
  } else {
    cont = n.yaw;
    cur = { ...n, speed: 0 };
  }
  at = t;
}

/** Datchik holati; hech ma'lumot kelmagan bo'lsa null. Telefon qimirlamasa hodisa kelmaydi — oxirgi holat saqlanadi */
export const heading = () => {
  if (cur && performance.now() - at > 250) cur.speed = 0;
  return cur;
};

export function listen() {
  if (on || typeof window === "undefined" || typeof DeviceOrientationEvent === "undefined") return;
  on = true;
  window.addEventListener("deviceorientation", onEvent, { passive: true });
}

let asked = false;
/** iPhone ruxsatni faqat bosishda so'raydi: katta sahna ochiq turganda birinchi bosish shunga xizmat qiladi */
export function askTurn() {
  const c = (typeof DeviceOrientationEvent !== "undefined" ? DeviceOrientationEvent : null) as unknown as Ask | null;
  if (asked || typeof c?.requestPermission !== "function") return;
  asked = true;
  window.addEventListener("click", () => void allowTurn(), { once: true, capture: true });
}

type Ask = { requestPermission?: () => Promise<"granted" | "denied"> };
/** iPhone'da datchik uchun ruxsat faqat bosish paytida so'raladi */
export async function allowTurn(): Promise<boolean> {
  const c = (typeof DeviceOrientationEvent !== "undefined" ? DeviceOrientationEvent : null) as unknown as Ask | null;
  if (!c) return false;
  if (typeof c.requestPermission === "function") {
    try {
      if ((await c.requestPermission()) !== "granted") return false;
    } catch {
      return false;
    }
  }
  listen();
  return true;
}
