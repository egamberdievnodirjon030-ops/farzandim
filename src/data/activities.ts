import type { SceneId } from "./types";

/**
 * Kunlik reja faoliyatlari. Har bir faoliyatga mos sunnatlar shu yerda bog'lanadi —
 * foydalanuvchi rejaga faoliyat qo'shsa, ilova unga tegishli sunnatlarni avtomatik taklif qiladi.
 */
export interface Activity {
  id: string;
  title: string;
  icon: string;
  scene: SceneId;
  group: "kun" | "ibodat" | "taom" | "ish" | "oila" | "yol" | "holat";
  time?: string;
  sunnahs: string[];
}

export const ACTIVITIES: Activity[] = [
  // Kun tartibi
  { id: "uygonish", title: "Uyg'onish", icon: "sunrise", scene: "dawn", group: "kun", time: "05:00",
    sunnahs: ["uygonish-duosi", "uygonish-poklik", "miswak", "niyat"] },
  { id: "tahorat", title: "Tahorat", icon: "drop", scene: "water", group: "kun",
    sunnahs: ["sunnatga-muvofiq-tahorat", "miswak", "suvni-tejash", "tahorat-duosi", "tahiyyatul-vuzu"] },
  { id: "kiyinish", title: "Kiyinish", icon: "shirt", scene: "clothing", group: "kun", time: "07:00",
    sunnahs: ["ongdan-boshlash", "chiroyli-korinish", "xushboylik", "oq-kiyim"] },
  { id: "uydan-chiqish", title: "Uydan chiqish", icon: "door", scene: "road", group: "kun", time: "07:30",
    sunnahs: ["uydan-chiqish-duosi", "bismillahillaziy", "salomni-yoyish", "yoldan-ozor-olish"] },
  { id: "uyga-qaytish", title: "Uyga qaytish", icon: "home", scene: "home", group: "kun", time: "18:00",
    sunnahs: ["uyga-kirish", "uyga-kirib-miswak", "salomni-yoyish", "oilaga-yaxshilik"] },
  { id: "qaylula", title: "Tushki dam (qaylula)", icon: "sun", scene: "day", group: "kun", time: "13:30",
    sunnahs: ["qaylula"] },
  { id: "uyqu", title: "Uyquga yotish", icon: "moon", scene: "sleep", group: "kun", time: "22:00",
    sunnahs: ["yotish-sunnati", "toshakni-qoqish", "muavvizat-puflash", "oyatal-kursi-uyqu", "fotima-tasbehi", "baqara-oxiri", "mulk-surasi", "eshik-idishlarni-yopish", "vitr"] },
  { id: "bosh-vaqt", title: "Bo'sh vaqt", icon: "hourglass", scene: "garden", group: "kun",
    sunnahs: ["bosh-vaqt", "subhanallohi-va-bihamdihi", "ikki-yengil-kalima", "quron-har-kuni"] },

  // Ibodat
  { id: "tahajjud", title: "Tahajjud", icon: "stars", scene: "night", group: "ibodat", time: "04:30",
    sunnahs: ["tahajjud", "istigfor-100", "vitr"] },
  { id: "masjid", title: "Masjidga borish", icon: "mosque", scene: "masjid", group: "ibodat",
    sunnahs: ["masjidga-piyoda", "namozga-xotirjam", "masjidga-kirish", "tahiyyatul-masjid", "azon-iqoma-orasi"] },
  { id: "quron", title: "Qur'on o'qish", icon: "quran", scene: "quran", group: "ibodat",
    sunnahs: ["quron-har-kuni", "baqara-uyda"] },
  { id: "zikr", title: "Zikr vaqti", icon: "beads", scene: "garden", group: "ibodat",
    sunnahs: ["tahlil-100", "subhanallohi-va-bihamdihi", "istigfor-100", "salovat", "la-havla"] },
  { id: "roza", title: "Ro'za", icon: "crescent", scene: "dusk", group: "ibodat",
    sunnahs: ["saharlik", "iftorni-tezlatish", "iftor-berish"] },
  { id: "sadaqa", title: "Sadaqa / xayriya", icon: "gift", scene: "market", group: "ibodat",
    sunnahs: ["kunlik-sadaqa", "hayvonlarga-mehr", "daraxt-ekish"] },

  // Taom
  { id: "nonushta", title: "Nonushta", icon: "bowl", scene: "meal", group: "taom", time: "06:30",
    sunnahs: ["bismillah-ong-qol", "xurmo", "luqma-va-barmoq", "taomdan-keyin-hamd"] },
  { id: "tushlik", title: "Tushlik", icon: "bowl", scene: "meal", group: "taom", time: "12:30",
    sunnahs: ["bismillah-ong-qol", "birga-ovqatlanish", "taomni-aybsitmaslik", "uchdan-bir", "taomdan-keyin-hamd"] },
  { id: "kechki-ovqat", title: "Kechki ovqat", icon: "bowl", scene: "meal", group: "taom", time: "19:00",
    sunnahs: ["bismillah-ong-qol", "birga-ovqatlanish", "suyanmasdan-yeyish", "luqma-va-barmoq", "taomdan-keyin-hamd"] },
  { id: "choy", title: "Choy / suv ichish", icon: "cup", scene: "drink", group: "taom",
    sunnahs: ["ichish-odobi", "soqiy-oxirida"] },

  // Ish va ilm
  { id: "ish", title: "Ish", icon: "briefcase", scene: "market", group: "ish", time: "09:00",
    sunnahs: ["niyat", "qol-mehnati", "erta-boshlash", "zuho-namozi", "ishchi-haqqi"] },
  { id: "oqish", title: "O'qish / dars", icon: "book", scene: "study", group: "ish", time: "09:00",
    sunnahs: ["ilm-duosi", "ilm-yoli", "majlis-kafforati", "zuho-namozi"] },
  { id: "yigilish", title: "Yig'ilish / uchrashuv", icon: "users", scene: "study", group: "ish",
    sunnahs: ["salomni-yoyish", "musofaha", "tabassum", "shivirlashmaslik", "majlis-kafforati"] },
  { id: "savdo", title: "Bozor / xarid", icon: "basket", scene: "market", group: "ish",
    sunnahs: ["savdoda-halollik", "savdoda-yumshoqlik", "rahmat-aytish", "baland-past-zikr"] },
  { id: "qaror", title: "Muhim qaror", icon: "compass", scene: "night", group: "ish",
    sunnahs: ["istixora"] },
  { id: "telefon", title: "Ijtimoiy tarmoq", icon: "phone", scene: "study", group: "ish",
    sunnahs: ["keraksizni-tark", "yaxshi-soz", "bosh-vaqt"] },
  { id: "sport", title: "Sport / yurish", icon: "run", scene: "sport", group: "ish",
    sunnahs: ["kuchli-mumin", "baland-past-zikr"] },

  // Oila
  { id: "oila", title: "Oila bilan vaqt", icon: "heart-home", scene: "family", group: "oila", time: "20:00",
    sunnahs: ["oilaga-yaxshilik", "bolalarga-mehr", "uy-yumushiga-yordam", "sunnatni-uyda"] },
  { id: "ota-ona", title: "Ota-onani ziyorat", icon: "heart", scene: "family", group: "oila",
    sunnahs: ["ota-onaga-yaxshilik", "silai-rahm", "hadya"] },
  { id: "mehmonga", title: "Mehmonga borish", icon: "door", scene: "home", group: "oila",
    sunnahs: ["salomni-yoyish", "hadya", "musofaha", "bismillah-ong-qol"] },
  { id: "mehmon-kutish", title: "Mehmon kutish", icon: "users", scene: "meal", group: "oila",
    sunnahs: ["soqiy-oxirida", "birga-ovqatlanish", "tabassum", "qoshni-haqqi"] },
  { id: "bemor", title: "Bemor ziyorati", icon: "leaf", scene: "health", group: "oila",
    sunnahs: ["bemor-ziyorati", "gaybona-duo"] },
  { id: "uy-ishlari", title: "Uy yumushlari", icon: "home", scene: "family", group: "oila",
    sunnahs: ["uy-yumushiga-yordam", "oilaga-nafaqa"] },

  // Yo'l
  { id: "transport", title: "Mashina / transport", icon: "car", scene: "journey", group: "yol",
    sunnahs: ["ulovga-minish-duosi", "tahlil-100", "baland-past-zikr", "yol-haqqi"] },
  { id: "safar", title: "Safar", icon: "camel", scene: "journey", group: "yol",
    sunnahs: ["safar-duosi", "ulovga-minish-duosi", "payshanba-safar", "manzilga-tushish", "safardan-qaytish"] },
];

/** Kun davomida, vaqtga bog'liq bo'lmagan sunnatlar */
export const ALL_DAY = ["tabassum", "salomni-yoyish", "salovat", "istigfor-100", "subhanallohi-va-bihamdihi", "yaxshi-soz", "doimiy-amal"];

/** Namoz vaqtlariga bog'liq sunnatlar */
export const PRAYER_SUNNAHS: Record<string, string[]> = {
  fajr: ["bomdod-sunnati", "azonga-javob", "jamoat-bomdod-xufton", "namozdan-keyingi-zikr", "tong-zikrlari"],
  sunrise: ["zuho-namozi", "tahlil-100"],
  dhuhr: ["sunnat-ratiba", "azonga-javob", "namozdan-keyingi-zikr", "oyatal-kursi-namozdan-keyin"],
  asr: ["azonga-javob", "namozdan-keyingi-zikr", "tong-zikrlari"],
  maghrib: ["azonga-javob", "sunnat-ratiba", "namozdan-keyingi-zikr", "sayyidul-istigfor"],
  isha: ["azonga-javob", "jamoat-bomdod-xufton", "sunnat-ratiba", "vitr"],
};

/** "Hozir nima bo'lyapti?" — kutilmagan vaziyatlar uchun tezkor sunnatlar */
export const SITUATIONS: { title: string; icon: string; id: string }[] = [
  { title: "Yomg'ir yog'yapti", icon: "rain", id: "yomgir-duosi" },
  { title: "Kuchli shamol", icon: "wind", id: "shamol-duosi" },
  { title: "Aksirdim", icon: "sparkle", id: "aksirish-odobi" },
  { title: "Esnayapman", icon: "moon", id: "esnash-odobi" },
  { title: "G'azablandim", icon: "flame", id: "gazabni-yutish" },
  { title: "Tashvishdaman", icon: "cloud", id: "gam-tashvish-duosi" },
  { title: "Qiyin holat", icon: "mountain", id: "qiyinchilik-duosi" },
  { title: "Musibat yetdi", icon: "heart", id: "musibat-duosi" },
  { title: "Xushxabar oldim", icon: "star", id: "shukr-sajdasi" },
  { title: "Og'riq bor", icon: "leaf", id: "ogriqqa-ruqya" },
  { title: "Tush ko'rdim", icon: "stars", id: "tush-odobi" },
  { title: "Yangi kiyim", icon: "shirt", id: "yangi-kiyim-duosi" },
  { title: "Zinadan chiqyapman", icon: "stairs", id: "baland-past-zikr" },
  { title: "Hilol ko'rindi", icon: "crescent", id: "hilol-duosi" },
  { title: "Yangi joyga keldim", icon: "pin", id: "manzilga-tushish" },
  { title: "Hojatxona", icon: "drop", id: "hojatxona-odobi" },
];

export const GROUPS: Record<Activity["group"], string> = {
  kun: "Kun tartibi",
  ibodat: "Ibodat",
  taom: "Taom",
  ish: "Ish va ilm",
  oila: "Oila va jamiyat",
  yol: "Yo'l",
  holat: "Holatlar",
};

export const actById = Object.fromEntries(ACTIVITIES.map((a) => [a.id, a])) as Record<string, Activity>;
