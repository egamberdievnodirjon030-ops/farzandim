import { useEffect, useState } from "preact/hooks";

/** Har `ms` millisekundda yangilanadigan joriy vaqt */
export function useNow(ms = 30000) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), ms);
    const v = () => document.visibilityState === "visible" && setNow(new Date());
    document.addEventListener("visibilitychange", v);
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", v);
    };
  }, [ms]);
  return now;
}

export const fmtLeft = (min: number) => {
  const m = Math.max(0, Math.round(min));
  const h = Math.floor(m / 60);
  const r = m % 60;
  if (h && r) return `${h} soat ${r} daqiqa`;
  if (h) return `${h} soat`;
  return `${r} daqiqa`;
};
