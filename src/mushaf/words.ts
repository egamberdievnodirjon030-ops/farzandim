/**
 * Mushafdagi har bir so'zning tartib raqami (0 dan 77 431 gacha).
 * Tilovatni tekshirishda "sura:oyat:so'z" shu raqamga, raqam esa sahifadagi joyga aylanadi.
 */
import type { Quran } from "./data";

const isAyah = (t: string) => t.charCodeAt(0) === 0x06dd;
/** Rub' al-hizb belgisi so'z emas */
export const isSign = (t: string) => isAyah(t) || t === "۞";

export class Words {
  /** oyat → birinchi so'zining raqami (oxirida jami soni) */
  private off: Int32Array;
  /** sahifa → birinchi so'zining raqami (oxirida jami soni) */
  private pg: Int32Array;
  /** sura → birinchi oyatining umumiy raqami */
  private su: number[] = [];
  readonly text: string[] = [];

  constructor(d: Quran) {
    let n = 0;
    for (const s of d.s) {
      this.su.push(n);
      n += s[2];
    }
    this.su.push(n);
    this.off = new Int32Array(n + 1);
    this.pg = new Int32Array(d.p.length + 1);
    let y = 0;
    d.p.forEach((ls, i) => {
      this.pg[i] = this.text.length;
      for (const l of ls)
        for (const t of l.split(" ")) {
          if (isAyah(t)) this.off[++y] = this.text.length;
          else if (!isSign(t)) this.text.push(t);
        }
    });
    this.pg[d.p.length] = this.text.length;
  }

  /** Tilovat matnida 15:7 dagi «لَّوۡمَا» ikki so'z ("law mā"), bosma mushafda esa bitta */
  of(s: number, a: number, w: number) {
    const y = this.su[s - 1] + a - 1;
    if (s === 15 && a === 7 && w > 1) w--;
    return Math.min(this.off[y] + w - 1, this.off[y + 1] - 1);
  }
  /** so'z raqami → [sura, oyat, so'z] */
  at(k: number): [number, number, number] {
    const y = this.find(this.off, k);
    const s = this.su.findIndex((x) => x > y);
    return [s, y - this.su[s - 1] + 1, k - this.off[y] + 1];
  }
  page(k: number) {
    return this.find(this.pg, k) + 1;
  }
  /** Sahifaning birinchi va oxirgi so'zi */
  span(n: number): [number, number] {
    return [this.pg[n - 1], this.pg[n] - 1];
  }
  /** Oyatning birinchi va oxirgi so'zi */
  ayah(s: number, a: number): [number, number] {
    const y = this.su[s - 1] + a - 1;
    return [this.off[y], this.off[y + 1] - 1];
  }
  private find(m: Int32Array, k: number) {
    let l = 0;
    let r = m.length - 2;
    while (l < r) {
      const q = (l + r + 1) >> 1;
      if (m[q] <= k) l = q;
      else r = q - 1;
    }
    return l;
  }
}

let memo: [Quran, Words] | null = null;
export const wordsOf = (d: Quran) => (memo?.[0] === d ? memo : (memo = [d, new Words(d)]))[1];
