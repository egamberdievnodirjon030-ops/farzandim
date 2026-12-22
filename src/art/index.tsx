/** Hadis lavhasi: har bir hadisning o'z mazmuniga mos jonli surati */
import { LiveArt } from "../live";
import ALTS from "./alts.json";

export const artAlt = (k: string) => (ALTS as Record<string, string>)[k] || "Hadis mazmuniga mos lavha";

/** Hadisining o'zi chiroqni o'chirib yotish haqida — buni lavhada ham qilsa bo'ladi */
const LAMP = new Set(["eshik-idishlarni-yopish", "yotish-sunnati"]);

export function HadithArt({ k, still, wide, eager }: { k: string; still?: boolean; wide?: boolean; eager?: boolean }) {
  return (
    <div class={`photo ${wide ? "wide" : ""}`}>
      <LiveArt k={k} still={still} label={artAlt(k)} eager={eager} look={still ? undefined : artAlt(k)} lamp={!still && LAMP.has(k)} />
    </div>
  );
}
