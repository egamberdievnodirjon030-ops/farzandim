/** Sahnani barmoq yoki sichqoncha bilan aylantirish. Ro'yxat ichida tik surish sahifani varaqlaydi, yonga surish sahnani buradi */
import type { View } from "./engine";

type Eng = typeof import("./engine");

/** gorizontal varaqlanadigan qator ichidami */
const inScroller = (el: HTMLElement) => {
  for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
    if (p.scrollWidth > p.clientWidth + 8 && /auto|scroll/.test(getComputedStyle(p).overflowX)) return true;
  }
  return false;
};

export function gestures(box: HTMLElement, v: View, eng: Eng, onLamp?: (r: "out" | "lit") => void): () => void {
  const L = v.look;
  // matn va tugmalar lavha ustida turadi — hodisalar umumiy idishda tinglanadi
  const el = L.full ? box : (box.closest(".photo") as HTMLElement | null);
  if (!el || (!L.full && inScroller(el))) return () => undefined;
  el.classList.add(L.full ? "turn-free" : "turn-x");
  const pts = new Map<number, { x: number; y: number }>();
  let x0 = 0;
  let y0 = 0;
  let lx = 0;
  let ly = 0;
  let lt = 0;
  let mode: "idle" | "wait" | "drag" = "idle";
  let moved = false;
  let gap = 0;

  const down = (e: PointerEvent) => {
    if (e.button || (e.target as HTMLElement).closest("button,input,select,.tod-chips,[data-nodrag]")) return;
    pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pts.size === 2 && L.full) {
      const [a, b] = [...pts.values()];
      gap = Math.hypot(a.x - b.x, a.y - b.y) / L.zoom;
      return;
    }
    if (pts.size > 1) return;
    x0 = lx = e.clientX;
    y0 = ly = e.clientY;
    lt = e.timeStamp;
    mode = "wait";
    moved = false;
    if (L.full) grab(e);
  };
  const grab = (e: PointerEvent) => {
    mode = "drag";
    L.hold = true;
    L.vy = L.vp = 0;
    try {
      el.setPointerCapture(e.pointerId);
    } catch {
      /* ko'rsatkich allaqachon qo'yib yuborilgan */
    }
    eng.start();
  };
  const move = (e: PointerEvent) => {
    const p = pts.get(e.pointerId);
    if (!p) return;
    p.x = e.clientX;
    p.y = e.clientY;
    if (pts.size === 2 && L.full) {
      const [a, b] = [...pts.values()];
      L.zoom = Math.max(0.7, Math.min(2.6, Math.hypot(a.x - b.x, a.y - b.y) / Math.max(1, gap)));
      lx = e.clientX;
      ly = e.clientY;
      moved = true;
      return;
    }
    if (mode === "wait") {
      const dx = Math.abs(e.clientX - x0);
      const dy = Math.abs(e.clientY - y0);
      if (dx < 7 && dy < 7) return;
      if (dy > dx && e.pointerType !== "mouse") {
        mode = "idle";
        return;
      }
      lx = e.clientX;
      ly = e.clientY;
      grab(e);
      moved = true;
      return;
    }
    if (mode !== "drag") return;
    const dx = e.clientX - lx;
    const dy = e.clientY - ly;
    if (Math.abs(e.clientX - x0) + Math.abs(e.clientY - y0) > 6) moved = true;
    const dt = Math.max(0.008, (e.timeStamp - lt) / 1000);
    lx = e.clientX;
    ly = e.clientY;
    lt = e.timeStamp;
    const a = -dx * L.pp;
    const b = L.full || e.pointerType === "mouse" ? dy * L.pp : 0;
    L.dy += a;
    L.dp += b;
    const cap = (q: number) => Math.max(-4, Math.min(4, q));
    L.vy = L.vy * 0.6 + cap(a / dt) * 0.4;
    L.vp = L.vp * 0.6 + cap(b / dt) * 0.4;
  };
  const up = (e: PointerEvent) => {
    if (!pts.delete(e.pointerId)) return;
    if (pts.size) {
      const [a] = [...pts.values()];
      lx = a.x;
      ly = a.y;
      return;
    }
    if (e.timeStamp - lt > 90) L.vy = L.vp = 0;
    L.hold = false;
    mode = "idle";
  };
  const link = !L.full && !!el.closest("a,button");
  /** aylantirgandan keyin havola ochilib ketmasin; qimirlamay bosilsa — sahnaga tegildi */
  const click = (e: MouseEvent) => {
    if (!moved) {
      if (link || (e.target as HTMLElement).closest("a,button,input,select,[data-nodrag]")) return;
      const r = eng.tap(v, e.clientX, e.clientY);
      if (typeof r === "string") {
        onLamp?.(r);
        e.preventDefault();
        e.stopPropagation();
      }
      return;
    }
    moved = false;
    e.preventDefault();
    e.stopPropagation();
  };
  const wheel = (e: WheelEvent) => {
    e.preventDefault();
    L.zoom = Math.max(0.7, Math.min(2.6, L.zoom * Math.exp(-e.deltaY * 0.0012)));
  };
  const nodrag = (e: DragEvent) => e.preventDefault();
  const dbl = () => eng.recenter(v);
  el.addEventListener("pointerdown", down);
  el.addEventListener("pointermove", move);
  el.addEventListener("pointerup", up);
  el.addEventListener("pointercancel", up);
  el.addEventListener("click", click, true);
  el.addEventListener("dragstart", nodrag);
  if (L.full) {
    el.addEventListener("wheel", wheel, { passive: false });
    el.addEventListener("dblclick", dbl);
  }
  return () => {
    el.classList.remove("turn-x", "turn-free");
    el.removeEventListener("pointerdown", down);
    el.removeEventListener("pointermove", move);
    el.removeEventListener("pointerup", up);
    el.removeEventListener("pointercancel", up);
    el.removeEventListener("click", click, true);
    el.removeEventListener("dragstart", nodrag);
    el.removeEventListener("wheel", wheel);
    el.removeEventListener("dblclick", dbl);
  };
}
