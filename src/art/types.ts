import type { Bg, El } from "./kit";

/** Bitta hadis lavhasi */
export interface Art {
  bg: Bg;
  /** ekran o'quvchi uchun tavsif (nima chizilgan) */
  alt: string;
  /** tsikl davomiyligi, soniya (odatiy 9) */
  T?: number;
  d: () => El;
}
