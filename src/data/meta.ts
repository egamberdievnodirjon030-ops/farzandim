import type { CategoryId, SceneId } from "./types";

export interface Category {
  id: CategoryId;
  name: string;
  icon: string;
  desc: string;
}

export const CATEGORIES: Category[] = [
  { id: "tong", name: "Tong", icon: "sunrise", desc: "Kunni sunnat bilan boshlash" },
  { id: "poklik", name: "Poklik va tahorat", icon: "drop", desc: "Tahorat, fitrat, gigiyena" },
  { id: "namoz", name: "Namoz", icon: "mosque", desc: "Sunnat namozlar, masjid odobi" },
  { id: "zikr", name: "Zikr va duo", icon: "beads", desc: "Tasbeh, salovat, Qur'on" },
  { id: "taom", name: "Taom va ichimlik", icon: "bowl", desc: "Dasturxon odobi" },
  { id: "kiyim", name: "Kiyinish va ziynat", icon: "shirt", desc: "Ozodalik, xushbo'ylik" },
  { id: "uy", name: "Uy odobi", icon: "home", desc: "Kirish, chiqish, xavfsizlik" },
  { id: "uyqu", name: "Uyqu", icon: "moon", desc: "Yotish va uyg'onish" },
  { id: "muomala", name: "Muomala", icon: "hands", desc: "Salom, tabassum, qo'shni" },
  { id: "oila", name: "Oila", icon: "heart-home", desc: "Ahl, farzand, ota-ona" },
  { id: "safar", name: "Yo'l va safar", icon: "camel", desc: "Ulov, safar duolari" },
  { id: "ish", name: "Ish va ilm", icon: "book", desc: "Halol kasb, ilm, qaror" },
  { id: "juma", name: "Juma", icon: "star", desc: "Haftaning sayyidi" },
  { id: "roza", name: "Ro'za", icon: "crescent", desc: "Nafl ro'zalar" },
  { id: "sadaqa", name: "Sadaqa va ehson", icon: "gift", desc: "Kunlik ezgulik" },
  { id: "salomatlik", name: "Salomatlik", icon: "leaf", desc: "Sunnat tabobati, sport" },
  { id: "tabiat", name: "Tabiat hodisalari", icon: "cloud", desc: "Yomg'ir, shamol, hilol" },
  { id: "qalb", name: "Qalb holatlari", icon: "heart", desc: "Niyat, sabr, shukr" },
];

export const catById = Object.fromEntries(CATEGORIES.map((c) => [c.id, c])) as Record<CategoryId, Category>;

/** Sahna: osmon ranglari, qorong'i/yorug'ligi va Payg'ambar (s.a.v.) davridan lavha */
export interface SceneMeta {
  name: string;
  /** sahna qorong'i bo'lsa — matn oq bo'ladi */
  dark: boolean;
  sky: [string, string];
  era: string;
}

export const SCENES: Record<SceneId, SceneMeta> = {
  dawn: {
    name: "Madinada tong",
    dark: false,
    sky: ["#f7e3c3", "#fdf8ef"],
    era: "Madina ufqida Uhud tog'i ko'rinib turadi. Rasululloh (s.a.v.) u haqda: «Bu tog' bizni yaxshi ko'radi, biz ham uni yaxshi ko'ramiz» deganlar (Buxoriy, Muslim).",
  },
  day: {
    name: "Madina kunduzi",
    dark: false,
    sky: ["#dff0e8", "#ffffff"],
    era: "Madina — xurmozorlar orasidagi vohada joylashgan shahar. Hijratdan so'ng u «Madinatun-Nabiy» — Payg'ambar shahri deb ataldi.",
  },
  dusk: {
    name: "Shom chog'i",
    dark: false,
    sky: ["#f2c79b", "#f8eadb"],
    era: "Quyosh botishi bilan shom kiradi va hijriy kun shu paytdan boshlanadi. Ro'zadorlar shu onda iftor qiladi.",
  },
  night: {
    name: "Madina kechasi",
    dark: true,
    sky: ["#04231b", "#0d4434"],
    era: "Rasululloh (s.a.v.) tunda tahajjudga turganlarida osmonga qarab Oli Imron surasining oxirgi oyatlarini o'qirdilar: «Albatta, osmonlar va yerning yaratilishida... oyatlar bor» (Buxoriy, Muslim).",
  },
  water: {
    name: "Quduq boshida",
    dark: false,
    sky: ["#e3f1ec", "#ffffff"],
    era: "Madinada suv quduqlardan olinardi. Usmon (r.a.) Ruma qudug'ini sotib olib, musulmonlarga vaqf qilgan. Rasululloh (s.a.v.) bir mudd — taxminan 0,6 litr suv bilan tahorat qilardilar.",
  },
  masjid: {
    name: "Masjidi Nabaviy",
    dark: false,
    sky: ["#e6f2ec", "#fbfdfb"],
    era: "Masjidi Nabaviy ilk qurilganda devorlari loy g'ishtdan, ustunlari xurmo tanasidan, tomi xurmo shoxlaridan edi (Buxoriy, 446). Uning qurilishida Rasululloh (s.a.v.) o'zlari g'isht tashiganlar.",
  },
  meal: {
    name: "Dasturxon atrofida",
    dark: false,
    sky: ["#f5ead8", "#fffaf2"],
    era: "Rasululloh (s.a.v.) yerga yozilgan dasturxonda, kamtarlik bilan o'tirib ovqatlanardilar. Ba'zan oylab uylarida o'choq yoqilmasdi — xurmo va suv bilan kifoyalanardilar (Buxoriy, Muslim).",
  },
  drink: {
    name: "Sopol qadah",
    dark: false,
    sky: ["#e8f2ee", "#ffffff"],
    era: "Rasululloh (s.a.v.)ning qadahlari bo'lgan; Anas (r.a.) aytadi: «Men bu qadahda Rasululloh (s.a.v.)ga suv, asal, sut va nabiz ichirganman» (Muslim).",
  },
  miswak: {
    name: "Arok daraxti",
    dark: false,
    sky: ["#e5f2ea", "#ffffff"],
    era: "Miswak arok (Salvadora persica) daraxti shoxidan tayyorlanadi. Rasululloh (s.a.v.) dunyodan o'tishlari oldidan ham miswak qilganlar (Buxoriy).",
  },
  clothing: {
    name: "Oq va yashil",
    dark: false,
    sky: ["#eef5f1", "#ffffff"],
    era: "Rasululloh (s.a.v.) oq kiyimni maqtaganlar va ustilarida ikki yashil burd bilan ko'rilganlar (Abu Dovud, Termiziy). Ilovamizning ranglari shundan ilhomlangan.",
  },
  home: {
    name: "Hujra eshigi",
    dark: false,
    sky: ["#f3ebdc", "#fffaf3"],
    era: "Rasululloh (s.a.v.)ning hujralari Masjidi Nabaviyga tutash, loy g'ishtdan qurilgan, tomi xurmo shoxlaridan edi. Hasan Basriy aytadilar: «Bolaligimda ularning tomiga qo'lim yetardi».",
  },
  journey: {
    name: "Karvon yo'li",
    dark: false,
    sky: ["#f6dfbd", "#fcf4e6"],
    era: "Hijrat yo'lida Rasululloh (s.a.v.) va Abu Bakr (r.a.) Savr g'orida uch kun qolib, so'ng sohil yo'li bilan Madinaga yetib kelganlar.",
  },
  market: {
    name: "Madina bozori",
    dark: false,
    sky: ["#f4e8d4", "#fffaf2"],
    era: "Rasululloh (s.a.v.) bozorni aylanib, sotuvchilarning halolligini kuzatardilar. G'alla uyumi ichi nam ekanini ko'rib: «Kim aldasa, u mendan emas» dedilar (Muslim).",
  },
  rain: {
    name: "Yomg'ir rahmati",
    dark: false,
    sky: ["#cfdfdb", "#eef4f2"],
    era: "Bir juma kuni a'robiy qurg'oqchilikdan shikoyat qildi. Rasululloh (s.a.v.) minbarda qo'l ko'tarib duo qildilar — bir hafta yomg'ir yog'di (Buxoriy, Muslim).",
  },
  garden: {
    name: "Xurmozor",
    dark: false,
    sky: ["#e2f1e6", "#fbfefb"],
    era: "Madina xurmozorlari bilan mashhur edi. Rasululloh (s.a.v.) ko'chat ekishni ham sadaqa deb atadilar (Buxoriy, Muslim).",
  },
  quran: {
    name: "Mushaf va chiroq",
    dark: true,
    sky: ["#0a2e24", "#14533f"],
    era: "Jabroil (a.s.) har yili Ramazonda Rasululloh (s.a.v.) bilan Qur'onni takrorlab chiqardi, vafotlari yili esa ikki marta (Buxoriy).",
  },
  family: {
    name: "Oila davrasi",
    dark: false,
    sky: ["#f5ece0", "#fffbf5"],
    era: "Oisha (r.a.) aytadilar: «Rasululloh (s.a.v.) uyda ahllarining xizmatida bo'lardilar» (Buxoriy, 676).",
  },
  health: {
    name: "Sunnat tabobati",
    dark: false,
    sky: ["#f3ecd6", "#fffcf2"],
    era: "Rasululloh (s.a.v.) asal, qora sedana va xurmoni maqtaganlar va «Har dardning davosi bor» deb davolanishga undaganlar (Muslim).",
  },
  study: {
    name: "Suffa ahli",
    dark: false,
    sky: ["#ebf2ee", "#ffffff"],
    era: "Suffa — Masjidi Nabaviy yonidagi soyabon. U yerda yashab, ilm o'rgangan sahobalar orasida Abu Hurayra (r.a.) ham bor edi.",
  },
  road: {
    name: "Madina ko'chasi",
    dark: false,
    sky: ["#e9f3ee", "#ffffff"],
    era: "Rasululloh (s.a.v.) yo'lda kim bilan uchrashsalar, birinchi bo'lib salom berardilar va bolalarga ham salom berardilar (Buxoriy).",
  },
  moon: {
    name: "Yangi hilol",
    dark: true,
    sky: ["#062a20", "#1a5a45"],
    era: "Hijriy taqvim oyning harakatiga asoslanadi. Umar (r.a.) davrida hijrat yili taqvim boshi qilib belgilangan.",
  },
  friday: {
    name: "Juma kuni",
    dark: false,
    sky: ["#e1f0e8", "#ffffff"],
    era: "Rasululloh (s.a.v.) Juma xutbasini avval xurmo tanasiga suyanib o'qirdilar; minbar yasalgach, u tana go'dakdek ingradi (Buxoriy).",
  },
  sleep: {
    name: "Tun osoyishtaligi",
    dark: true,
    sky: ["#031d16", "#0b3b2e"],
    era: "Rasululloh (s.a.v.)ning to'shaklari ichiga xurmo po'stlog'i to'ldirilgan teridan edi (Buxoriy, 6456).",
  },
  sport: {
    name: "Kamon maydoni",
    dark: false,
    sky: ["#f3e5c9", "#fffaf0"],
    era: "Rasululloh (s.a.v.) kamondan otish bilan mashg'ul sahobalar yoniga kelib: «Otinglar, men sizlar bilanman» deganlar (Buxoriy).",
  },
  animals: {
    name: "Rahm-shafqat",
    dark: false,
    sky: ["#e6f1e9", "#ffffff"],
    era: "Rasululloh (s.a.v.) hayvonlarga ozor berishdan qaytarganlar va ularni och qoldirgan kishini qattiq ogohlantirganlar (Buxoriy, Muslim).",
  },
};
