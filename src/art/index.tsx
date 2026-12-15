/**
 * Hadis lavhasi: har bir hadisga mos animatsiyali rasm.
 * Lavhalar alohida bo'lakda — ekranga yaqinlashganda yuklanadi; ko'rinmay qolganda animatsiya to'xtaydi.
 */
import { useEffect, useRef, useState } from "preact/hooks";

type Mod = typeof import("./arts");
let mod: Mod | null = null;
let loading: Promise<Mod> | null = null;
export const loadArts = () => (loading ||= import("./arts").then((m) => (mod = m)));

export function HadithArt({ k, still }: { k: string; still?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [M, setM] = useState<Mod | null>(mod);
  const [vis, setVis] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (typeof IntersectionObserver === "undefined") {
      setVis(true);
      loadArts().then(setM);
      return;
    }
    const io = new IntersectionObserver(
      ([e]) => {
        setVis(e.isIntersecting);
        if (e.isIntersecting) loadArts().then(setM);
      },
      { rootMargin: "240px 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);
  if (M && !M.hasArt(k)) return null;
  return (
    <div ref={ref} class={`hart ${vis ? "" : "off"} ${still ? "still" : ""}`} role={M ? "img" : undefined} aria-label={M ? M.artAlt(k) : undefined}>
      {M && <M.ArtView k={k} />}
    </div>
  );
}
