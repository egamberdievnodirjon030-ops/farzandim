/**
 * Katta sahna: bosh sahifadagidek butun enni egallaydi. Pastga surilganda sahna yig'ilib boradi —
 * ko'rinib turgan qismining markazi doim sahnaning markazi bo'lib qoladi.
 * `bar` berilsa, yig'ilgan sahna tepada ingichka sarlavha bo'lib turadi.
 */
import type { ComponentChildren } from "preact";
import { useEffect, useRef } from "preact/hooks";

const near = new Set<HTMLElement>();
let raf = 0;
let io: IntersectionObserver | null = null;

function lay() {
  raf = 0;
  for (const el of near) {
    const h = el.offsetHeight;
    const room = h - (el.classList.contains("pin") ? barH(el) : 0);
    const c = Math.max(0, Math.min(1, -el.getBoundingClientRect().top / Math.max(1, room)));
    if (el.dataset.c === String(c)) continue;
    el.dataset.c = String(c);
    el.style.setProperty("--c", c.toFixed(4));
    el.style.setProperty("--up", `${(c * room).toFixed(1)}px`);
    el.classList.toggle("shut", c > 0.985);
  }
}
const barH = (el: HTMLElement) => parseFloat(getComputedStyle(el).getPropertyValue("--bar-px")) || el.querySelector<HTMLElement>(".stage-bar")?.offsetHeight || 66;
const ask = () => {
  if (!raf) raf = requestAnimationFrame(lay);
};

function watch(el: HTMLElement) {
  if (typeof IntersectionObserver === "undefined") return () => undefined;
  if (!io) {
    io = new IntersectionObserver((es) => {
      for (const e of es) {
        if (e.isIntersecting) near.add(e.target as HTMLElement);
        else near.delete(e.target as HTMLElement);
      }
      ask();
    });
    window.addEventListener("scroll", ask, { passive: true });
    window.addEventListener("resize", ask);
  }
  io.observe(el);
  return () => {
    io!.unobserve(el);
    near.delete(el);
  };
}

export function Stage({ class: cl = "", bar, as: As = "div", children }: { class?: string; bar?: boolean; as?: "div" | "header"; children?: ComponentChildren }) {
  const el = useRef<HTMLElement>(null);
  useEffect(() => (el.current ? watch(el.current) : undefined), []);
  return (
    <As ref={el as never} class={`photo stage ${bar ? "pin" : ""} ${cl}`}>
      {children}
    </As>
  );
}
