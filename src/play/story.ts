/**
 * «Bir kun»: mo'min yoki mo'minaning uyg'onishdan uxlashgacha bo'lgan bir kuni.
 * Sahnalar bir-biriga sabab va oqibat bilan bog'langan: tahoratda tejalgan suv kunduzi chanqagan jonivorga yetadi,
 * nonushtadan olib qo'yilgan xurmo sadaqa bo'ladi, danagi esa ekiladi.
 *
 * Hadis va duolar matni bu yerda yozilmaydi — ular sunnatlar ma'lumotidan (src/data) olinadi.
 */
import type { SceneId, Tod } from "../data/types";
import type { PrayerKey } from "../lib/prayer";

export type Bag = Record<string, number>;
export interface Ctx {
  g: "m" | "f";
  life: number;
  bag: Bag;
}
/** lavha nuqtasi (0..1) yoki atrofdagi yo'nalish (radian) */
export type At = { x: number; y: number; dir?: boolean };

export interface Opt {
  say: string;
  /** to'g'ri yo'lmi */
  ok: boolean;
  /** tanlangandan keyingi izoh */
  re: string;
  /** qo'ldagi narsalarga ta'siri */
  set?: Bag;
}
/** Sahnaning o'zidan olinadigan buyum: o'rni, kattaligi va o'rnida ko'rinadigan yer (x, y, masshtab) */
export interface Hole {
  at: [number, number];
  r: [number, number];
  by: [number, number, number?];
  /** boshidan yo'q (qo'lda yoki hali qo'yilmagan) */
  gone?: boolean;
}
export interface Thing {
  id: string;
  at: At;
  label: string;
  /** necha marta bosiladi */
  n?: number;
  /** shu ish bo'lmaguncha mumkin emas */
  after?: string;
  fx?: "splash" | "dust" | "lamp" | "tok" | "step";
  /** sahnadan olinadigan buyum tartibi (Step.holes) */
  takes?: number;
  /** bajarilganda chiqadigan izoh */
  re?: string;
}
export type Act =
  | { t: "lids"; open: boolean; say: string }
  | { t: "dua"; sid: string; say: string }
  | { t: "spots"; say: string; things: Thing[]; early?: string }
  | { t: "stroke"; say: string; item: string; w: number; n: number; fx?: "dust" | "foam"; at: At; slow?: boolean; aim?: number; down?: boolean }
  | { t: "wudu"; say: string }
  | { t: "pour"; say: string; at: At; need: number; from?: "suv" }
  | { t: "adhan"; say: string }
  | { t: "walk"; say: string; n: number; stop?: number; ask?: Act; label: string }
  | { t: "choice"; say: string; opts: Opt[] }
  | { t: "namoz"; say: string; p: PrayerKey; also?: string }
  | { t: "tasbih"; say: string }
  | { t: "mushaf"; say: string }
  | { t: "eat"; say: string }
  | { t: "find"; say: string; at: At; label: string; re: string }
  | { t: "drag"; say: string; item: string; w: number; n?: number; from?: At; to: At; label: string; fx?: "splash" | "dust" | "tok"; re?: string; puts?: number }
  | { t: "carry"; say: string; item: string; w: number; n: number; to: At; puts?: number; re: string }
  | { t: "resist"; say: string }
  | { t: "jar"; say: string }
  | { t: "sort"; say: string }
  | { t: "lie"; say: string };

export interface Step {
  id: string;
  title: string;
  k: string;
  sid: string;
  /** hadis tartibi: 0 — asosiy, 1.. — qo'shimcha rivoyat */
  h?: number;
  amb: [SceneId, Tod?];
  /** kun vaqtining tusi */
  grade?: number[];
  /** chiroqlar boshidan o'chiq */
  dark?: boolean;
  holes?: Hole[];
  /** soat: namoz vaqtlariga nisbatan daqiqa */
  clock: (t: Record<PrayerKey, number>, wake: number, sleep: number) => number;
  when?: (c: Ctx) => boolean;
  acts: Act[] | ((c: Ctx) => Act[]);
  /** shu sahnada paydo bo'lgan bog'lanish */
  link?: (c: Ctx) => string | null;
}

const litr = (q: number) => `${(Math.round(q * 6) / 10).toLocaleString("uz").replace(".", ",")}\u00a0litr`;
export { litr };

const TUN = [0.17, 0.27, 0.6];
const SAHAR = [0.42, 0.5, 0.78];

export const STEPS: Step[] = [
  {
    id: "uygonish",
    title: "Uyg'onish",
    k: "uygonish-duosi",
    sid: "uygonish-duosi",
    amb: ["night"],
    grade: TUN,
    clock: (t) => t.fajr - 40,
    acts: [
      { t: "lids", open: true, say: "Tong otmagan. Ko'zingiz endi ochilyapti: qovog'ingizni barmoq bilan ko'taring." },
      { t: "dua", sid: "uygonish-duosi", say: "Yana bir kun berildi. Birinchi so'zingiz hamd bo'lsin." },
    ],
  },
  {
    id: "qol",
    title: "Qo'l yuvish",
    k: "uygonish-poklik",
    sid: "uygonish-poklik",
    amb: ["water", "fajr"],
    grade: SAHAR,
    clock: (t) => t.fajr - 36,
    acts: [
      {
        t: "spots",
        say: "Tahorat uchun ko'zadagi suv kerak. Lekin qo'lingiz tunni qayerda o'tkazganini bilmaysiz.",
        early: "Shoshilmang: qo'l uch marta yuvilmaguncha idishga solinmaydi.",
        things: [
          { id: "suv", at: { x: 0.424, y: 0.42 }, label: "Qo'lni yuvish", n: 3, fx: "splash" },
          { id: "koza", at: { x: 0.75, y: 0.4 }, label: "Ko'zani olish", after: "suv", fx: "tok", re: "Qo'l toza, ko'za qo'lingizda." },
        ],
      },
    ],
  },
  {
    id: "miswak",
    title: "Miswak",
    k: "miswak",
    sid: "miswak",
    h: 1,
    amb: ["miswak", "fajr"],
    clock: (t) => t.fajr - 32,
    acts: [{ t: "stroke", say: "Miswakni ushlab, tish bo'ylab yengil yuriting: o'ngga va chapga.", item: "miswak", w: 250, n: 8, fx: "foam", at: { x: 0.5, y: 0.5 } }],
  },
  {
    id: "tahorat",
    title: "Tahorat",
    k: "suvni-tejash",
    sid: "suvni-tejash",
    amb: ["water", "fajr"],
    grade: SAHAR,
    clock: (t) => t.fajr - 28,
    acts: [{ t: "wudu", say: "Ko'zada bir mudd suv bor, 0,6\u00a0litrcha. Har a'zoga yetarlicha quying, halqa to'lgach qo'yib yuboring." }],
    link: ({ bag }) => (bag.suv >= 0.1 ? `Tahoratdan ${litr(bag.suv)} suv ortdi. Meshga quyib, yo'lga olasiz.` : "Suv oxirigacha ketdi. Yo'lga olib chiqadigan suv qolmadi."),
  },
  {
    id: "shahodat",
    title: "Sakkiz eshik",
    k: "tahorat-duosi",
    sid: "tahorat-duosi",
    amb: ["garden", "fajr"],
    clock: (t) => t.fajr - 10,
    acts: [{ t: "dua", sid: "tahorat-duosi", say: "Tahoratingiz mukammal bo'ldi. Endi shahodat keltiring." }],
  },
  {
    id: "azon",
    title: "Bomdod azoni",
    k: "azonga-javob",
    sid: "azonga-javob",
    amb: ["masjid", "fajr"],
    clock: (t) => t.fajr,
    acts: [
      { t: "adhan", say: "Muazzin azon aytyapti. Har jumlasiga javob bering." },
      { t: "dua", sid: "azonga-javob", say: "Azon tugadi. Vasila duosini so'rang." },
    ],
  },
  {
    id: "yol",
    title: "Masjid yo'li",
    k: "masjidga-piyoda",
    sid: "masjidga-piyoda",
    amb: ["road", "fajr"],
    when: ({ g }) => g === "m",
    clock: (t) => t.fajr + 8,
    acts: [
      {
        t: "walk",
        label: "Masjidga",
        say: "Tahoratli holda yo'lga chiqdingiz. Qadam tashlang: biri gunohni o'chiradi, biri darajani ko'taradi.",
        n: 12,
        stop: 7,
        ask: {
          t: "choice",
          say: "Uzoqdan iqoma eshitildi. Nima qilasiz?",
          opts: [
            { say: "Yuguraman, ulgurishim kerak", ok: false, re: "«Shoshilmang. Ulgurganingizni o'qing, o'tib ketganini to'ldiring» (Buxoriy, 636)." },
            { say: "Shu maromda, sokin yuraman", ok: true, re: "Sokinlik va viqor: namozga shunday boriladi." },
          ],
        },
      },
    ],
  },
  {
    id: "masjid",
    title: "Masjid ostonasi",
    k: "masjidga-kirish",
    sid: "masjidga-kirish",
    amb: ["masjid", "fajr"],
    grade: [0.6, 0.6, 0.76],
    when: ({ g }) => g === "m",
    clock: (t) => t.fajr + 16,
    acts: [
      {
        t: "choice",
        say: "Kovushni yechdingiz. Ichkariga qaysi oyoq bilan kirasiz?",
        opts: [
          { say: "O'ng oyoq", ok: true, re: "Yaxshi ish o'ngdan boshlanadi." },
          { say: "Chap oyoq", ok: false, re: "Chap oyoq bilan masjiddan chiqiladi. Kirish o'ngdan." },
        ],
      },
      { t: "dua", sid: "masjidga-kirish", say: "Ostonadan o'tayotib rahmat eshiklarini so'rang." },
    ],
  },
  {
    id: "uyda",
    title: "Uydagi namozgoh",
    k: "sunnatni-uyda",
    sid: "sunnatni-uyda",
    amb: ["home", "fajr"],
    when: ({ g }) => g === "f",
    clock: (t) => t.fajr + 8,
    acts: [
      {
        t: "spots",
        say: "Uyda namoz uchun doimiy, toza joyingiz bor. Uni tayyorlang.",
        early: "Avval joyni tayyorlang.",
        things: [
          { id: "joy", at: { x: 0.5, y: 0.86 }, label: "Joynamozni tekislash", n: 2, fx: "dust" },
          { id: "tokcha", at: { x: 0.675, y: 0.33 }, label: "Chiroq yoniga o'tish", after: "joy", fx: "step", re: "Joy pokiza, xona sokin." },
        ],
      },
    ],
  },
  {
    id: "bomdod",
    title: "Bomdod",
    k: "bomdod-sunnati",
    sid: "bomdod-sunnati",
    amb: ["dawn"],
    clock: (t) => t.fajr + 20,
    acts: [{ t: "namoz", p: "fajr", say: "Bomdod vaqti. Namoz o'yinda o'qilmaydi: uni o'zingiz, vaqtida, Robbingiz huzurida o'qiysiz.", also: "Farzdan oldin ikki rakat sunnatni unutmang." }],
  },
  {
    id: "zikr",
    title: "Tasbeh",
    k: "namozdan-keyingi-zikr",
    sid: "namozdan-keyingi-zikr",
    amb: ["masjid", "fajr"],
    clock: (t) => t.fajr + 40,
    acts: [{ t: "tasbih", say: "Joyingizdan turishga shoshilmang. Tasbehni qo'lga oling, donalarni bittalab o'giring." }],
  },
  {
    id: "quron",
    title: "Tong tilovati",
    k: "quron-har-kuni",
    sid: "quron-har-kuni",
    amb: ["quran"],
    clock: (t) => t.sunrise - 20,
    acts: [{ t: "mushaf", say: "Mushaf ochiq turibdi. Kamida bir sahifa o'qing, varaqni o'zingiz o'giring." }],
  },
  {
    id: "nonushta",
    title: "Nonushta",
    k: "bismillah-ong-qol",
    sid: "bismillah-ong-qol",
    amb: ["meal", "morning"],
    clock: (t) => t.sunrise + 25,
    acts: [
      {
        t: "choice",
        say: "Dasturxon yozildi. Qo'l uzatishdan oldin nima deysiz?",
        opts: [
          { say: "«Bismillah»", ok: true, re: "Allohning nomi bilan boshlandi." },
          { say: "Hech narsa, ochiqib ketdim", ok: false, re: "Boshida unutgan kishi eslaganida «Bismillahi avvalahu va oxirahu» deydi." },
        ],
      },
      {
        t: "choice",
        say: "Xurmoni qaysi qo'l bilan olasiz?",
        opts: [
          { say: "Chap qo'l", ok: false, re: "«O'ng qo'ling bilan ye va o'z oldingdan ye» (Buxoriy, 5376)." },
          { say: "O'ng qo'l", ok: true, re: "O'ng qo'l bilan, o'z oldingizdan." },
        ],
      },
      { t: "eat", say: "Beshta xurmo bor. Yeysizmi yoki ko'chada uchraydigan muhtojga olib qo'yasizmi?" },
    ],
    link: ({ bag }) =>
      bag.xurmo > 0
        ? `${bag.xurmo} ta xurmoni sadaqaga olib qo'ydingiz. Danagini ham tashlamadingiz: u tushdan keyin kerak bo'ladi.`
        : "Xurmo sadaqaga qolmadi. Lekin danagini saqlab qo'ydingiz: u tushdan keyin kerak bo'ladi.",
  },
  {
    id: "luqma",
    title: "Tushgan luqma",
    k: "luqma-va-barmoq",
    holes: [{ at: [0.876, 0.622], r: [0.055, 0.075], by: [0.76, 0.64] }],
    sid: "luqma-va-barmoq",
    amb: ["meal", "morning"],
    clock: (t) => t.sunrise + 40,
    acts: [
      {
        t: "spots",
        say: "Bitta xurmo dasturxonga dumalab tushdi. Baraka aynan shundadir, bilmaysiz.",
        things: [{ id: "xurmo", at: { x: 0.876, y: 0.62 }, label: "Olib, tozalab yeyish", fx: "tok", takes: 0, re: "Isrof bo'lmadi." }],
      },
      { t: "dua", sid: "taomdan-keyin-hamd", say: "Yedirgan va rizq qilib bergan Zotga hamd ayting." },
    ],
  },
  {
    id: "kiyish",
    title: "Kovush kiyish",
    k: "ongdan-boshlash",
    holes: [
      { at: [0.572, 0.765], r: [0.062, 0.15], by: [0.8, 0.8] },
      { at: [0.4, 0.685], r: [0.1, 0.12], by: [0.215, 0.7] },
    ],
    sid: "ongdan-boshlash",
    h: 1,
    amb: ["clothing", "morning"],
    clock: (t) => t.sunrise + 70,
    acts: [
      {
        t: "spots",
        say: "Ko'chaga chiqasiz. Kovushingizni kiying.",
        early: "Kiyishda o'ngidan boshlanadi. Chapdan faqat yechiladi.",
        things: [
          { id: "ong", at: { x: 0.575, y: 0.76 }, label: "O'ng kovush", fx: "step", takes: 0 },
          { id: "chap", at: { x: 0.425, y: 0.69 }, label: "Chap kovush", after: "ong", fx: "step", takes: 1 },
        ],
      },
    ],
  },
  {
    id: "chiqish",
    title: "Ostonada",
    k: "uydan-chiqish-duosi",
    sid: "uydan-chiqish-duosi",
    amb: ["home", "morning"],
    clock: (t) => t.sunrise + 75,
    acts: [
      { t: "dua", sid: "uydan-chiqish-duosi", say: "Eshik ochildi. Ostonada to'xtab, Allohga tavakkul qiling." },
      { t: "walk", say: "Endi ko'chaga qadam qo'ying.", n: 3, label: "Ko'chaga" },
    ],
  },
  {
    id: "salom",
    title: "Salom",
    k: "salomni-yoyish",
    grade: [1.2, 1.55, 1.75],
    sid: "salomni-yoyish",
    h: 0,
    amb: ["road", "morning"],
    clock: (t) => t.sunrise + 82,
    acts: [
      {
        t: "choice",
        say: "Ko'chada notanish kishi kelyapti. Kim birinchi salom beradi?",
        opts: [
          { say: "Assalomu alaykum", ok: true, re: "Nabiy (s.a.v.) bunday salomga «O'n» deganlar." },
          { say: "Assalomu alaykum va rohmatullohi va barokatuh", ok: true, re: "Nabiy (s.a.v.) bunday to'liq salomga «O'ttiz» deganlar." },
          { say: "Tanimayman, indamay o'taman", ok: false, re: "Salom taniganga ham, tanimaganga ham beriladi." },
        ],
      },
      { t: "find", say: "Orqangizdan ham kimdir salom berdi. O'girilib, javob bering.", at: { x: 2.75, y: -0.04, dir: true }, label: "Va alaykum assalom", re: "Alik olindi. Ko'cha iliqlashdi." },
    ],
  },
  {
    id: "tikan",
    title: "Yo'ldagi tikan",
    k: "yoldan-ozor-olish",
    holes: [{ at: [0.785, 0.8], r: [0.12, 0.17], by: [0.42, 0.8], gone: true }],
    sid: "yoldan-ozor-olish",
    h: 1,
    amb: ["road", "morning"],
    clock: (t) => t.sunrise + 90,
    acts: [{ t: "drag", say: "Yo'l o'rtasida tikanli shox yotibdi. Ushlab, yo'l chetiga olib qo'ying.", item: "tikan", w: 150, from: { x: 0.4, y: 0.7 }, to: { x: 0.785, y: 0.79 }, label: "Yo'l cheti", fx: "dust", puts: 0, re: "Yo'l ochildi. Keyin yurganlarga ozor yetmaydi." }],
  },
  {
    id: "jonivor",
    title: "Chanqagan jonivor",
    k: "hayvonlarga-mehr",
    sid: "hayvonlarga-mehr",
    amb: ["animals", "noon"],
    clock: (t) => t.dhuhr - 60,
    acts: ({ bag }) =>
      bag.suv >= 0.1
        ? [{ t: "pour", say: `Quduq yonida bir it tilini osiltirib yotibdi. Tongda tejagan ${litr(bag.suv)} suvingiz bor: kosaga quying.`, at: { x: 0.385, y: 0.88 }, need: 1, from: "suv" }]
        : [
            { t: "stroke", say: "Quduq yonida bir it tilini osiltirib yotibdi. Meshingiz bo'sh. Arqonni pastga tortib, quduqdan suv oling.", item: "", w: 0, n: 5, at: { x: 0.27, y: 0.3 }, down: true },
            { t: "pour", say: "Paqir to'ldi. Endi kosaga quying.", at: { x: 0.385, y: 0.88 }, need: 1 },
          ],
    link: ({ bag }) => (bag.suv >= 0.1 ? "Tongda isrof qilinmagan suv peshinda bir jonning chanqog'ini bosdi." : "Suvni quduqdan tortib berdingiz: mehnatingiz ham zoye ketmaydi."),
  },
  // ── kunduzgi mashg'ulot: ish, o'qish yoki uy ──
  {
    id: "savdo",
    title: "Halol savdo",
    k: "savdoda-halollik",
    sid: "savdoda-halollik",
    amb: ["market", "noon"],
    when: ({ life }) => life === 0,
    clock: (t) => t.dhuhr + 70,
    acts: [
      { t: "jar", say: "Do'koningizda xaridor shu ko'zani tanladi. Berishdan oldin har tomonini aylantirib ko'ring." },
      {
        t: "choice",
        say: "Orqasida ingichka darz bor ekan. Xaridor buni ko'rmadi.",
        opts: [
          { say: "Aybini aytib, arzonroq beraman", ok: true, re: "Xaridor rozi bo'ldi. Kamroq foyda, lekin barakali.", set: { halol: 1 } },
          { say: "Indamayman, o'zi ko'rsin edi", ok: false, re: "«Agar yashirsalar, savdolarining barakasi o'chiriladi». Xaridorni ortidan chaqiring, hali kech emas.", set: { kech: 1 } },
        ],
      },
    ],
    link: ({ bag }) => (bag.kech ? "Avval indamadingiz, keyin aybini aytdingiz. Xato tuzatildi, savdo halol bo'ldi." : "Aybini yashirmadingiz. Xaridor buni unutmaydi."),
  },
  {
    id: "ilm",
    title: "Ilm yo'li",
    k: "ilm-yoli",
    sid: "ilm-yoli",
    amb: ["study", "noon"],
    when: ({ life }) => life === 1,
    clock: (t) => t.dhuhr + 60,
    acts: [
      { t: "dua", sid: "ilm-duosi", say: "Darsdan oldin foydali ilm so'rang." },
      { t: "walk", say: "Har bir kitob bitta zina. Shoshmay ko'tariling.", n: 7, label: "Zinaga" },
    ],
  },
  {
    id: "diqqat",
    title: "Keraksizni tark",
    k: "keraksizni-tark",
    sid: "keraksizni-tark",
    amb: ["study", "noon"],
    when: ({ life }) => life === 1,
    clock: (t) => t.dhuhr + 100,
    acts: [{ t: "sort", say: "Dars vaqtida xayolingizga har narsa keladi. O'zingizga tegishlisini stolga, qolganini sandiqqa soling." }],
    link: () => "Keraksiz gaplar sandiqda qoldi. Kunning ikkinchi yarmi bo'shadi.",
  },
  {
    id: "yumush",
    title: "Uy yumushi",
    k: "uy-yumushiga-yordam",
    holes: [{ at: [0.822, 0.36], r: [0.055, 0.22], by: [0.52, 0.36], gone: true }],
    sid: "uy-yumushiga-yordam",
    amb: ["family", "noon"],
    when: ({ life }) => life === 2,
    clock: (t) => t.dhuhr + 60,
    acts: [{ t: "stroke", say: "Uyda ish ko'p. Supurgini olib, gilam atrofini supuring.", item: "supurgi", w: 92, n: 9, fx: "dust", at: { x: 0.5, y: 0.8 } }],
    link: () => "Uy yumushi minnatsiz bitdi. Kechga vaqt va kuch qoldi.",
  },
  {
    id: "beshik",
    title: "Beshik",
    k: "bolalarga-mehr",
    sid: "bolalarga-mehr",
    amb: ["family", "noon"],
    when: ({ life }) => life === 2,
    clock: (t) => t.dhuhr + 100,
    acts: [{ t: "stroke", say: "Chaqaloq uyg'onib ketdi. Beshikni barmoq bilan asta-sekin tebrating.", item: "", w: 0, n: 8, at: { x: 0.47, y: 0.6 }, slow: true }],
  },
  {
    id: "sadaqa",
    title: "Sadaqa",
    k: "kunlik-sadaqa",
    sid: "kunlik-sadaqa",
    amb: ["market", "asr"],
    clock: (t) => t.asr - 30,
    acts: ({ bag }) =>
      bag.xurmo > 0
        ? [{ t: "drag", say: "Yo'lda bir muhtojni uchratdingiz. Nonushtadan olib qo'ygan xurmongiz xaltada.", item: "xurmo", w: 62, n: bag.xurmo, to: { x: 0.5, y: 0.61 }, label: "Unga berish", fx: "tok", re: "Kichik bo'lsa ham, chin ko'ngildan." }]
        : [
            {
              t: "choice",
              say: "Yo'lda bir muhtojni uchratdingiz. Xaltada xurmo qolmagan.",
              opts: [
                { say: "Yaxshi so'z aytib, ko'nglini ko'taraman", ok: true, re: "Yaxshi so'z ham sadaqa. Ertaga bittasini albatta olib qo'yasiz." },
                { say: "Ko'rmaganga olib o'tib ketaman", ok: false, re: "Hech bir yaxshilik kichik emas: ochiq yuz va yaxshi so'z ham yetadi." },
              ],
            },
          ],
    link: ({ bag }) => (bag.xurmo > 0 ? "Tongda olib qo'yilgan xurmo muhtojning qo'liga yetdi." : null),
  },
  {
    id: "gazab",
    title: "G'azab",
    k: "gazabni-yutish",
    sid: "gazabni-yutish",
    amb: ["garden", "asr"],
    clock: (t) => t.asr + 40,
    acts: [
      { t: "resist", say: "Kimdir sizga nohaq, qattiq gapirdi. Ichingizda olov yondi. Hozir javob qaytarmang: olov o'zi pasaysin." },
      { t: "dua", sid: "gazabni-yutish", say: "Endi panoh so'rang." },
      {
        t: "spots",
        say: "O'tiring, so'ng tahorat oling: olov butunlay so'nsin.",
        early: "Tik turgan bo'lsangiz, avval o'tiring.",
        things: [
          { id: "otir", at: { x: 0.24, y: 0.82 }, label: "O'tirish", fx: "step" },
          { id: "suv", at: { x: 0.655, y: 0.86 }, label: "Suvga qo'l solish", after: "otir", fx: "lamp", re: "Olov so'ndi." },
        ],
      },
    ],
    link: () => "Javob qaytarmadingiz. Oraga tushishi mumkin bo'lgan sovuqlik tushmadi.",
  },
  {
    id: "nihol",
    title: "Danakdan daraxt",
    k: "daraxt-ekish",
    sid: "daraxt-ekish",
    amb: ["garden", "asr"],
    clock: (t) => t.maghrib - 45,
    acts: [
      { t: "drag", say: "Nonushtadagi xurmo danagi hali qo'lingizda. Uni nihol yonidagi yerga qo'ying.", item: "danak", w: 74, to: { x: 0.35, y: 0.87 }, label: "Yumshoq yer", fx: "dust", re: "Danak tuproqda." },
      { t: "pour", say: "Endi sug'oring.", at: { x: 0.35, y: 0.87 }, need: 0.8 },
    ],
    link: () => "Tonggi xurmoning danagi yerga tushdi. Undan qush yeydimi, inson yeydimi, sizga sadaqa bo'ladi.",
  },
  {
    id: "uyga",
    title: "Uyga qaytish",
    k: "uyga-kirish",
    sid: "uyga-kirish",
    amb: ["home", "maghrib"],
    clock: (t) => t.maghrib + 25,
    acts: [
      {
        t: "choice",
        say: "Shom o'qildi, uyga yetdingiz. Eshikdan qanday kirasiz?",
        opts: [
          { say: "«Bismillah» deb, uydagilarga salom berib", ok: true, re: "Uyga xotirjamlik kirdi." },
          { say: "Charchadim, indamay kiraman", ok: false, re: "Bir so'z yetadi: «Bismillah, assalomu alaykum»." },
        ],
      },
      { t: "walk", say: "Ichkariga qadam qo'ying.", n: 3, label: "Uyga" },
    ],
  },
  {
    id: "osh",
    title: "Sho'rvaning suvi",
    k: "qoshni-haqqi#1",
    sid: "qoshni-haqqi",
    h: 1,
    amb: ["meal", "maghrib"],
    clock: (t) => t.maghrib + 45,
    acts: ({ bag }) => [
      {
        t: "pour",
        say: bag.halol
          ? "Peshindagi xaridor rostgo'yligingizni aytib, sherigini boshlab kelibdi. Bugun qozon kattaroq. Suvini ko'proq qiling: qo'shniga ham yetsin."
          : "Sho'rva qaynayapti. Suvini ko'proq qiling: qo'shniga ham yetsin.",
        at: { x: 0.497, y: 0.55 },
        need: 0.9,
      },
    ],
  },
  {
    id: "qoshni",
    title: "Qo'shni haqqi",
    k: "qoshni-haqqi",
    sid: "qoshni-haqqi",
    amb: ["home", "maghrib"],
    grade: [0.92, 0.66, 0.56],
    clock: (t) => t.maghrib + 65,
    holes: [{ at: [0.5, 0.725], r: [0.125, 0.1], by: [0.505, 0.62, 0.34], gone: true }],
    acts: [{ t: "carry", say: "Bir kosa sho'rvani qo'shniga olib boring. Kosa to'la: sekin yuring, to'kilmasin.", item: "kosa", w: 210, n: 8, to: { x: 0.497, y: 0.7 }, puts: 0, re: "Kosa devor ustida. Qo'shni ochiq yuz bilan duo qildi." }],
    link: () => "Bir kosa ortiqcha suv ikki xonadonni to'ydirdi.",
  },
  {
    id: "hisob",
    title: "Kun hisobi",
    k: "vitr",
    sid: "vitr",
    amb: ["night"],
    clock: (t) => t.isha + 30,
    acts: [
      {
        t: "choice",
        say: "Xufton o'qildi, atrof sokin. Bugun sizga qattiq gapirgan kishini esladingiz.",
        opts: [
          { say: "Kechirdim. Unga g'oyibona duo qilaman", ok: true, re: "Farishta deydi: «Senga ham shunday bo'lsin» (Muslim, 2732)." },
          { say: "Ertaga javobini beraman", ok: false, re: "Bu yukni uyquga olib kirmang. Kechirgan yengil uxlaydi." },
        ],
      },
      { t: "namoz", p: "isha", say: "Kechaning so'nggi namozi vitr. Uni ham o'zingiz, haqiqatda o'qiysiz.", also: "Tahajjudga turishga ishonchingiz bo'lsa, vitrni tun oxiriga qoldirsangiz ham bo'ladi." },
    ],
  },
  {
    id: "kecha",
    title: "Eshik, idish, chiroq",
    k: "eshik-idishlarni-yopish",
    sid: "eshik-idishlarni-yopish",
    amb: ["sleep"],
    clock: (_t, _w, s) => s - 15,
    acts: [
      {
        t: "spots",
        say: "Hamma yotdi. «Bismillah» deb, uyni tunga tayyorlang. Tartibini o'zingiz o'ylang.",
        things: [
          { id: "eshik", at: { x: 0.24, y: 0.36 }, label: "Eshikni zanjirlash", fx: "tok" },
          { id: "mesh", at: { x: 0.51, y: 0.82 }, label: "Mesh og'zini bog'lash", fx: "tok" },
          { id: "koza", at: { x: 0.636, y: 0.38 }, label: "Ko'zani yopish", fx: "tok" },
          { id: "chiroq", at: { x: 0.85, y: 0.49 }, label: "Chiroqni o'chirish", fx: "lamp" },
        ],
      },
    ],
    link: ({ bag }) => (bag.erta ? "Chiroqni erta o'chirib, qolganini paypaslab topdingiz. Ertaga uni eng oxiriga qoldirasiz." : "Chiroqni eng oxirida o'chirdingiz: hamma ish yorug'da bitdi."),
  },
  {
    id: "toshak",
    title: "To'shakni qoqish",
    k: "toshakni-qoqish",
    dark: true,
    sid: "toshakni-qoqish",
    amb: ["sleep"],
    clock: (_t, _w, s) => s - 6,
    acts: [
      { t: "stroke", say: "Yotishdan oldin to'shakni mato bilan uch marta qoqing.", item: "mato", w: 170, n: 6, fx: "dust", at: { x: 0.52, y: 0.72 } },
      { t: "dua", sid: "toshakni-qoqish", say: "Yonboshingizni Robbingiz nomi bilan qo'ying." },
    ],
  },
  {
    id: "yotish",
    title: "Uyqu",
    k: "yotish-sunnati",
    dark: true,
    sid: "yotish-sunnati",
    amb: ["sleep"],
    clock: (_t, _w, s) => s,
    acts: [
      { t: "lie", say: "Telefonni o'ng yonga og'diring: siz ham o'ng yonboshga yotasiz." },
      { t: "dua", sid: "yotish-sunnati", say: "Bularni bugungi so'nggi so'zingiz qiling." },
      { t: "lids", open: false, say: "Ko'zingizni yuming: qovog'ingizni pastga tushiring." },
    ],
    link: () => "Kun Allohning nomi bilan boshlangan edi, Uning nomi bilan tugadi.",
  },
];

export const route = (c: Ctx) => STEPS.filter((s) => !s.when || s.when(c));

/** Keraksizni tark etish sahnasi: xayolga kelgan narsalar */
export const THOUGHTS: [string, boolean, string][] = [
  ["Qo'shnim oyiga qancha topadi?", false, "O'ziga aloqasi yo'q narsani tark qilish: Islomning go'zalligidan."],
  ["Bugungi darsdan bitta qoidani yozib olish", true, "Bu sizniki: ilmga yozish kerak."],
  ["Tekshirilmagan xabarni hammaga yuborish", false, "Avval aniqlanadi, tekshiriladi."],
  ["Savolimni ustozdan so'rash", true, "Ustoz shuning uchun bor. Stolga."],
  ["Do'stimning yozishmasini o'qib ko'rish", false, "Birovning siri. Sandiqqa."],
];

/** Tahorat tartibi: a'zo va kerakli suv ulushi */
export const LIMBS: [string, number][] = [
  ["Qo'llar, bilakkacha", 0.09],
  ["Og'iz va burun", 0.08],
  ["Yuz", 0.09],
  ["O'ng qo'l, tirsak bilan", 0.08],
  ["Chap qo'l, tirsak bilan", 0.08],
  ["Boshga mash", 0.03],
  ["O'ng oyoq, to'piq bilan", 0.09],
  ["Chap oyoq, to'piq bilan", 0.09],
];
