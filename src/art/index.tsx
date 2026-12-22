/** Hadis lavhasi: har bir hadisning o'z mazmuniga mos jonli surati */
import type { ComponentChildren } from "preact";
import { LiveArt } from "../live";
import { Stage } from "../ui/stage";
import ALTS from "./alts.json";

export const artAlt = (k: string) => (ALTS as Record<string, string>)[k] || "Hadis mazmuniga mos lavha";

/** Hadisining o'zi chiroqni o'chirib yotish haqida — buni lavhada ham qilsa bo'ladi */
const LAMP = new Set(["eshik-idishlarni-yopish", "yotish-sunnati"]);

export function HadithArt({ k, still, wide, eager, tall }: { k: string; still?: boolean; wide?: boolean; eager?: boolean; tall?: boolean }) {
  return (
    <div class={`photo ${wide ? "wide" : ""}`}>
      <LiveArt k={k} still={still} label={artAlt(k)} eager={eager} tall={tall} lamp={!still && LAMP.has(k)} />
    </div>
  );
}

/** Hadis sahnasi butun kattaligida: bosh sahifadagi sahna bilan bir xil o'lchamda, pastga surilganda yig'iladi */
export function HadithStage({ k, eager, class: cl = "", children }: { k: string; eager?: boolean; class?: string; children?: ComponentChildren }) {
  return (
    <Stage class={cl}>
      <LiveArt k={k} label={artAlt(k)} eager={eager} tall fps={36} lamp={LAMP.has(k)} />
      {children && <div class="stage-t">{children}</div>}
    </Stage>
  );
}
