type RGB = number[];
/** Yorug'lik egri chizig'i: "f" — alanga tebranishi, son — doimiy, [t,v,...] — kalit kadrlar (t: 0..1), {k,f} — tebranishli kalit kadrlar */
export type Curve = "f" | number | number[] | { k: number[]; f?: number };

export interface Fx {
  /** bug'/tutun: [x, y, o'lcham, kuch, rang?, egri?] */
  steam?: [number, number, number, number, RGB?, number[]?][];
  /** nur ustunlari: [x, y, kuch, so'nish, rang?, guruh?] */
  ray?: [number, number, number, number, RGB?, string?];
  /** bulut: [miqdor, tezlik, masshtab?, yorug' rang?, soya rangi?] */
  cloud?: [number, number, number?, RGB?, RGB?];
  stars?: number;
  hor?: number;
  water?: number;
  wind?: number;
  rain?: number;
  heat?: number;
  /** tuman: [kuch, y, balandlik, rang?] */
  mist?: [number, number, number, RGB?];
  /** tovush/nur halqalari: [x, y, kuch, davr, rang?, egri?] */
  ring?: [number, number, number, number, RGB?, number[]?];
  /** zarralar */
  dust?: number;
  /** nur uchqunlari: [x, y, kenglik, soni, rang, egri?, balandlik?] */
  spark?: [number, number, number, number, string, number[]?, number?][];
  /** qushlar galasi: [y, soni, o'lcham] */
  birds?: [number, number, number];
  /** uchib yuruvchi barg/gulbarg: [soni, rang] */
  leaf?: [number, string];
  /** tomchi: [x, y0, y1, davr, o'lcham, halqa — 0 bo'lsa yo'q (yerga tushadi)] */
  drop?: [number, number, number, number, number, number?][];
  /** cho'g': [x, y, soni] */
  ember?: [number, number, number];
  /** kamalak kuchi */
  rainbow?: number;
  /** suv osti pufakchalari: [x, y, soni] */
  bubble?: [number, number, number];
}

export interface Live {
  w: number;
  h: number;
  s: number[];
  c: string[];
  m: Record<string, [number, number, RGB]>;
  n: number;
  /** rang qatlamlari kodlangan daraja (ko'rsatilmasa 2.4) */
  g?: number;
  /** ma'lumot qatlamida mono yorug'liklarning rang xaritasi turgan qator */
  cr?: number;
  fl: [number, number, number, number, number, string][];
  zn: number;
  zf: number;
  L: Record<string, Curve>;
  T?: number;
  cam?: [number, number, number];
  fz?: number;
  fx0?: number;
  /** kesimda diqqat markazi (y) */
  fy?: number;
  vig?: number;
  fx?: Fx;
  base?: string;
  /** asosiy kameraning ko'rish burchagi: egilish, yarim tangenslar (x, y), linza siljishi (x, y), qiyshayish */
  v?: number[];
  /** 360° atrof: rang masshtabi, kodlash darajasi, ma'lumot qatorlari, chiroq guruhlari */
  /** b — chiroqlar o'chganda qoladigan yorug'lik ulushi va tusi turgan qator */
  p?: { s: number; g: number; n: number; l: string[]; b?: number };
}
