/**
 * Kun davomidagi eslatmalar: «Hozir nima bilan bandsiz?» javoblari, joy turlari va har biriga mos sunnatlar.
 * Matnlar alohida yozilmaydi — sunnatlarning o'z sarlavhasi va qisqa mazmunidan olinadi (dalillari o'sha sahifada).
 */
import { actById } from "./activities";
import { byId } from "./index";

/** Javoblar: faoliyat → bildirishnomadagi qisqa yozuv */
export const ANSWERS: [string, string][] = [
  ["ish", "Ishdaman"],
  ["oqish", "O'qishdaman"],
  ["transport", "Yo'ldaman"],
  ["yigilish", "Uchrashuvda"],
  ["savdo", "Bozordaman"],
  ["uy-ishlari", "Uy ishida"],
  ["oila", "Oilam bilan"],
  ["ovqat", "Ovqatdaman"],
  ["choy", "Choy ichyapman"],
  ["bosh-vaqt", "Dam olyapman"],
  ["telefon", "Telefondaman"],
  ["sport", "Sportdaman"],
  ["masjid", "Masjiddaman"],
  ["quron", "Qur'on o'qiyman"],
  ["mehmonga", "Mehmondaman"],
  ["bemor", "Bemor yonida"],
  ["uygonish", "Endi turdim"],
  ["uyqu", "Uxlayman"],
];
export const answerName = Object.fromEntries(ANSWERS) as Record<string, string>;

const meal = (h: number) => (h < 11 ? "nonushta" : h < 16 ? "tushlik" : "kechki-ovqat");
/** Javobga tegishli faoliyat («Ovqatdaman» — vaqtiga qarab nonushta, tushlik yoki kechki ovqat) */
export const answerAct = (id: string, h: number) => actById[id === "ovqat" ? meal(h) : id === "uyqu" && h >= 10 && h < 17 ? "qaylula" : id];

const WORK = { ish: "ish", oqish: "oqish", uy: "uy-ishlari" } as const;
export type Life = keyof typeof WORK;

/** Shu soatda ehtimoli ko'p oltita javob */
export function answersAt(h: number, life: Life): string[] {
  const w = WORK[life];
  if (h < 4) return ["uyqu", "bosh-vaqt", "telefon", "quron", "ish", "transport"];
  if (h < 8) return ["uygonish", "ovqat", "quron", "transport", w, "sport"];
  if (h < 11) return [w, "transport", "yigilish", "ovqat", "savdo", "bosh-vaqt"];
  if (h < 14) return [w, "ovqat", "masjid", "transport", "savdo", "bosh-vaqt"];
  if (h < 17) return [w, "transport", "yigilish", "savdo", "choy", "telefon"];
  if (h < 20) return ["transport", "oila", "ovqat", "savdo", "sport", "bosh-vaqt"];
  return ["oila", "ovqat", "telefon", "mehmonga", "bosh-vaqt", "uyqu"];
}

export interface Kind {
  id: string;
  title: string;
  icon: string;
  /** bildirishnoma sarlavhasi */
  near: string;
  sunnahs: string[];
}

export const KINDS: Kind[] = [
  { id: "uy", title: "Uy", icon: "home", near: "Uyga yaqinlashdingiz", sunnahs: ["uyga-kirish", "uyga-kirib-miswak", "oilaga-yaxshilik", "salomni-yoyish"] },
  { id: "ish", title: "Ishxona", icon: "briefcase", near: "Ishxonaga yaqinlashdingiz", sunnahs: ["niyat", "salomni-yoyish", "qol-mehnati", "yaxshi-soz"] },
  { id: "oqish", title: "O'qish joyi", icon: "book", near: "O'qish joyiga yaqinlashdingiz", sunnahs: ["ilm-duosi", "ilm-yoli", "niyat"] },
  { id: "masjid", title: "Masjid", icon: "mosque", near: "Masjidga yaqinlashdingiz", sunnahs: ["masjidga-kirish", "tahiyyatul-masjid", "namozga-xotirjam"] },
  { id: "ota-ona", title: "Ota-ona uyi", icon: "heart", near: "Ota-onangiz uyiga yaqinlashdingiz", sunnahs: ["ota-onaga-yaxshilik", "hadya", "silai-rahm"] },
  { id: "bozor", title: "Bozor", icon: "basket", near: "Bozorga yaqinlashdingiz", sunnahs: ["savdoda-yumshoqlik", "savdoda-halollik", "salomni-yoyish"] },
];
export const kindById = Object.fromEntries(KINDS.map((k) => [k.id, k])) as Record<string, Kind>;

/** Telefonda uzoq qolganda */
export const SOCIAL_SUNNAHS = ["bosh-vaqt", "keraksizni-tark", "yaxshi-soz"];
export const SOCIAL_NIGHT = "erta-uxlash";

/** Yaqin bilan necha kunda bir gaplashish */
export const RHYTHMS: [number, string][] = [
  [1, "Har kuni"],
  [7, "Haftada"],
  [14, "2 haftada"],
  [30, "Oyda"],
];

/** Faqat kunning shu soatlarida o'rinli sunnatlar: [dan, gacha) */
export const HOURS: Record<string, [number, number]> = { "erta-boshlash": [4, 11], "zuho-namozi": [8, 12] };
const fits = (id: string, h: number) => !HOURS[id] || (h >= HOURS[id][0] && h < HOURS[id][1]);

export const mine = (ids: string[], gender: "m" | "f", h?: number) => ids.filter((id) => byId[id] && (!byId[id].who || byId[id].who === gender) && (h === undefined || fits(id, h)));
