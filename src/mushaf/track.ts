/**
 * Tilovat kuzatuvi: tinglovchi (engine.ts) xabarlaridan qaysi so'z o'qilgani, qaysi biri xato
 * yoki tushib qolganini hisoblaydi. Ekranga bog'liq emas.
 */
import type { Look } from "./page";
import type { Words } from "./words";

export interface At {
  surah: number;
  ayah: number;
  word: number;
}
/** Tinglovchi xabarining bizga kerakli qismi */
export type Ev =
  | { type: "position"; state: string; observed: { word: At; span: { start: At; end: At } }[]; withdrawn?: At[] }
  | { type: "checker"; id: string; state: "suspected" | "confirmed" | "resolved" | "uncertain"; errorClass: string; location: At; due?: true; madd?: { held: number; expected: { min: number; max: number }; direction: "short" | "long" } }
  | { type: "capabilities" };

/** Tilovat qilinadigan oraliq (bitta sura ichida) */
export interface Part {
  s: number;
  from: number;
  to: number;
  /** yoddan: matn berkitiladi */
  heart: boolean;
  /** harflar talaffuzi ham tekshiriladi */
  tajwid: boolean;
}

export interface Slip {
  id: string;
  /** so'zning mushafdagi tartib raqami */
  k: number;
  cls: string;
  note?: string;
  /** tahlil ishonchi yetmadi: xato deb emas, qayta o'qish uchun belgilanadi */
  soft?: boolean;
}

/** Tushib qolgan so'zlar alohida rangda */
const owed = (c: string) => c === "omitted_word" || c === "skipped_passage";

const NAMES: Record<string, string> = {
  wrong_word: "Boshqa so'z o'qildi",
  omitted_word: "So'z tushib qoldi",
  added_word: "Shu yerda ortiqcha so'z eshitildi",
  skipped_passage: "Shu yerdan bir qismi o'qilmadi",
  short_vowel: "Harakat boshqacha o'qildi (fatha, kasra, zamma)",
  long_vowel: "Cho'ziq tovush almashdi",
  vowel_length: "Tovushning cho'ziq-qisqaligi",
  consonant_h_ha: "ح va ه harflarining farqi",
  consonant_ain_hamza: "ع va ء harflarining farqi",
  consonant_sad_sin: "ص va س harflarining farqi",
  consonant_dad_dal: "ض va د harflarining farqi",
  consonant_ta_ta: "ط va ت harflarining farqi",
  consonant_qaf_kaf: "ق va ك harflarining farqi",
  consonant_dhal_zay: "ذ harfining maxraji",
  consonant_tha_sin: "ث harfining maxraji",
  consonant_zha_dhal: "ظ harfining maxraji",
  consonant_kha_ha: "خ, ح va غ harflarining farqi",
  consonant_shin_sin: "ش va س harflarining farqi",
  missing_shadda: "Tashdid eshitilmadi",
  madd_natural: "Madd (cho'zish)",
};
/** So'z darajasidagi xatolar (qolganlari — talaffuz) */
const WORD = ["wrong_word", "omitted_word", "added_word", "skipped_passage"];
export const slipName = (x: Slip) => (x.soft ? "Noaniq eshitildi, qayta o'qib ko'ring" : NAMES[x.cls] || "Qayta o'qib ko'ring");

export class Track {
  readonly a: number;
  readonly b: number;
  readonly read = new Set<number>();
  now = -1;
  /** tasdiqlangan xatolar, o'qilish tartibida */
  slips: Slip[] = [];
  /** hali tasdiqlanmagan, lekin o'qilmay o'tib ketilgan so'zlar */
  private due = new Map<string, number>();
  private shown = new Set<number>();
  private bad = new Map<number, "slip" | "owed" | "soft">();
  private waved = new Set<string>();

  constructor(
    private w: Words,
    readonly part: Part,
  ) {
    this.a = w.ayah(part.s, part.from)[0];
    this.b = w.ayah(part.s, part.to)[1];
  }

  /** Oxirgi so'zgacha yetildimi */
  get done() {
    return this.read.has(this.b);
  }
  private k(p: At) {
    return this.w.of(p.surah, p.ayah, p.word);
  }
  private in(k: number) {
    return k >= this.a && k <= this.b;
  }

  /** Xabarni hisobga oladi; ko'rinishi o'zgargan so'zlarni qaytaradi */
  take(e: Ev): { changed: number[]; slip?: Slip } {
    const ch = new Set<number>();
    if (e.type === "position") {
      for (const p of e.withdrawn || []) {
        const k = this.k(p);
        if (this.read.delete(k)) ch.add(k);
      }
      const o = e.state === "locked" ? e.observed[0] : undefined;
      if (o) {
        const n = this.k(o.word);
        for (let k = Math.max(this.a, this.k(o.span.start)); k <= Math.min(n, this.b); k++)
          if (!this.read.has(k)) {
            this.read.add(k);
            ch.add(k);
          }
        if (this.in(n) && n !== this.now) {
          if (this.now >= 0) ch.add(this.now);
          this.now = n;
          ch.add(n);
        }
      }
      return { changed: [...ch] };
    }
    if (e.type !== "checker") return { changed: [] };
    const k = this.k(e.location);
    if (!this.in(k) || this.waved.has(e.id)) return { changed: [] };
    const soft = e.state === "uncertain" && WORD.includes(e.errorClass);
    if (e.state === "confirmed" || soft) {
      this.due.delete(e.id);
      const m = e.madd;
      const slip: Slip = { id: e.id, k, cls: e.errorClass, soft };
      if (m) slip.note = m.direction === "short" ? "Kamroq cho'zildi" : "Ko'proq cho'zildi";
      if (!this.slips.some((x) => x.id === e.id)) {
        this.slips.push(slip);
        this.slips.sort((x, y) => x.k - y.k);
      }
      this.paint();
      return { changed: [k], slip: soft ? undefined : slip };
    }
    if (e.state === "suspected") {
      if (!e.due) return { changed: [] };
      this.due.set(e.id, k);
    } else {
      if (!this.due.delete(e.id) && !this.slips.some((x) => x.id === e.id)) return { changed: [] };
      this.slips = this.slips.filter((x) => x.id !== e.id);
    }
    this.paint();
    return { changed: [k] };
  }

  /** «Bu xato emas» */
  drop(id: string) {
    this.waved.add(id);
    this.slips = this.slips.filter((x) => x.id !== id);
    this.paint();
  }

  /** Yoddan o'qishda unutilgan keyingi so'zni ochish */
  hint() {
    let k = Math.max(this.a, this.now + 1);
    while (k <= this.b && this.open(k)) k++;
    if (k > this.b) return -1;
    this.shown.add(k);
    return k;
  }
  get hints() {
    return this.shown.size;
  }

  private open(k: number) {
    return this.read.has(k) || this.shown.has(k) || this.slips.some((x) => x.k === k);
  }
  private paint() {
    this.bad.clear();
    for (const k of this.due.values()) this.bad.set(k, "owed");
    for (const x of this.slips) {
      const was = this.bad.get(x.k);
      if (x.soft) was || this.bad.set(x.k, "soft");
      else if (was !== "slip") this.bad.set(x.k, owed(x.cls) ? "owed" : "slip");
    }
  }

  /** end — tilovat tugagan: matn to'liq ochiladi, faqat xatolar belgilanadi */
  look(end = false): Look {
    return {
      hide: (k) => !end && this.part.heart && this.in(k) && !this.open(k),
      tint: (k) => this.bad.get(k) || (end || !this.read.has(k) ? null : k === this.now ? "now" : "read"),
    };
  }
}
