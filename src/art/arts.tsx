/** Barcha hadis lavhalari (alohida bo'lak bo'lib, kerak bo'lganda yuklanadi) */
import "./art.css";
import { A1 } from "./a1";
import { A2 } from "./a2";
import { A3 } from "./a3";
import { A4 } from "./a4";
import { BG, DARK_BG } from "./kit";
import type { Art } from "./types";

export const ARTS: Record<string, Art> = { ...A1, ...A2, ...A3, ...A4 };

export const hasArt = (k: string) => k in ARTS;
export const artAlt = (k: string) => ARTS[k]?.alt || "";

export function ArtView({ k }: { k: string }) {
  const a = ARTS[k];
  if (!a) return null;
  return (
    <div class={`hart-in ${DARK_BG.has(a.bg) ? "dark" : ""}`} style={`background:${BG[a.bg]}`}>
      <svg class="hart-svg" viewBox="0 0 400 150" preserveAspectRatio="xMidYMid slice" style={a.T ? `--T:${a.T}s` : undefined} aria-hidden="true">
        {a.d()}
      </svg>
    </div>
  );
}
