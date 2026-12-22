import type { CategoryId, SceneId } from "./types";

export interface Category {
  id: CategoryId;
  name: string;
  icon: string;
  desc: string;
  /** bo'lim surati (hadis lavhasi kaliti) */
  art: string;
}

export const CATEGORIES: Category[] = [
  { id: "tong", name: "Tong", icon: "sunrise", desc: "Kunni sunnat bilan boshlash", art: "uygonish-duosi" },
  { id: "poklik", name: "Poklik va tahorat", icon: "drop", desc: "Tahorat, fitrat, gigiyena", art: "sunnatga-muvofiq-tahorat" },
  { id: "namoz", name: "Namoz", icon: "mosque", desc: "Sunnat namozlar, masjid odobi", art: "tahiyyatul-masjid" },
  { id: "zikr", name: "Zikr va duo", icon: "beads", desc: "Tasbeh, salovat, Qur'on", art: "namozdan-keyingi-zikr" },
  { id: "taom", name: "Taom va ichimlik", icon: "bowl", desc: "Dasturxon odobi", art: "xurmo" },
  { id: "kiyim", name: "Kiyinish va ziynat", icon: "shirt", desc: "Ozodalik, xushbo'ylik", art: "oq-kiyim" },
  { id: "uy", name: "Uy odobi", icon: "home", desc: "Kirish, chiqish, xavfsizlik", art: "uyga-kirish" },
  { id: "uyqu", name: "Uyqu", icon: "moon", desc: "Yotish va uyg'onish", art: "yotish-sunnati" },
  { id: "muomala", name: "Muomala", icon: "hands", desc: "Salom, tabassum, qo'shni", art: "salomni-yoyish" },
  { id: "oila", name: "Oila", icon: "heart-home", desc: "Ahl, farzand, ota-ona", art: "oilaga-yaxshilik" },
  { id: "safar", name: "Yo'l va safar", icon: "camel", desc: "Ulov, safar duolari", art: "payshanba-safar" },
  { id: "ish", name: "Ish va ilm", icon: "book", desc: "Halol kasb, ilm, qaror", art: "ilm-yoli" },
  { id: "juma", name: "Juma", icon: "star", desc: "Haftaning sayyidi", art: "kahf-surasi" },
  { id: "roza", name: "Ro'za", icon: "crescent", desc: "Nafl ro'zalar", art: "iftorni-tezlatish" },
  { id: "sadaqa", name: "Sadaqa va ehson", icon: "gift", desc: "Kunlik ezgulik", art: "kunlik-sadaqa" },
  { id: "salomatlik", name: "Salomatlik", icon: "leaf", desc: "Sunnat tabobati, sport", art: "asal" },
  { id: "tabiat", name: "Tabiat hodisalari", icon: "cloud", desc: "Yomg'ir, shamol, hilol", art: "yomgir-duosi#1" },
  { id: "qalb", name: "Qalb holatlari", icon: "heart", desc: "Niyat, sabr, shukr", art: "niyat" },
];

export const catById = Object.fromEntries(CATEGORIES.map((c) => [c.id, c])) as Record<CategoryId, Category>;

/** Sahna nomi va Payg'ambar (s.a.v.) davridan izoh */
export interface SceneMeta {
  name: string;
  era: string;
}

export const SCENES: Record<SceneId, SceneMeta> = {
  dawn: {
    name: "Madinada tong",
    era: "Madina ufqida Uhud tog'i ko'rinib turadi. Rasululloh (s.a.v.) u haqda: «Bu tog' bizni yaxshi ko'radi, biz ham uni yaxshi ko'ramiz» deganlar (Buxoriy, Muslim).",
  },
  day: {
    name: "Madina kunduzi",
    era: "Madina — xurmozorlar orasidagi vohada joylashgan shahar. Hijratdan so'ng u «Madinatun-Nabiy» — Payg'ambar shahri deb ataldi.",
  },
  dusk: {
    name: "Shom chog'i",
    era: "Quyosh botishi bilan shom kiradi va hijriy kun shu paytdan boshlanadi. Ro'zadorlar shu onda iftor qiladi.",
  },
  night: {
    name: "Madina kechasi",
    era: "Rasululloh (s.a.v.) tunda tahajjudga turganlarida osmonga qarab Oli Imron surasining oxirgi oyatlarini o'qirdilar: «Albatta, osmonlar va yerning yaratilishida... oyatlar bor» (Buxoriy, Muslim).",
  },
  water: {
    name: "Quduq boshida",
    era: "Madinada suv quduqlardan olinardi. Usmon (r.a.) Ruma qudug'ini sotib olib, musulmonlarga vaqf qilgan. Rasululloh (s.a.v.) bir mudd — taxminan 0,6 litr suv bilan tahorat qilardilar.",
  },
  masjid: {
    name: "Masjidi Nabaviy",
    era: "Masjidi Nabaviy ilk qurilganda devorlari loy g'ishtdan, ustunlari xurmo tanasidan, tomi xurmo shoxlaridan edi (Buxoriy, 446). Uning qurilishida Rasululloh (s.a.v.) o'zlari g'isht tashiganlar.",
  },
  meal: {
    name: "Dasturxon atrofida",
    era: "Rasululloh (s.a.v.) yerga yozilgan dasturxonda, kamtarlik bilan o'tirib ovqatlanardilar. Ba'zan oylab uylarida o'choq yoqilmasdi — xurmo va suv bilan kifoyalanardilar (Buxoriy, Muslim).",
  },
  drink: {
    name: "Sopol qadah",
    era: "Rasululloh (s.a.v.)ning qadahlari bo'lgan; Anas (r.a.) aytadi: «Men bu qadahda Rasululloh (s.a.v.)ga suv, asal, sut va nabiz ichirganman» (Muslim).",
  },
  miswak: {
    name: "Arok daraxti",
    era: "Miswak arok (Salvadora persica) daraxti shoxidan tayyorlanadi. Rasululloh (s.a.v.) dunyodan o'tishlari oldidan ham miswak qilganlar (Buxoriy).",
  },
  clothing: {
    name: "Oq va yashil",
    era: "Rasululloh (s.a.v.) oq kiyimni maqtaganlar va ustilarida ikki yashil burd bilan ko'rilganlar (Abu Dovud, Termiziy). Ilovamizning ranglari shundan ilhomlangan.",
  },
  home: {
    name: "Hujra eshigi",
    era: "Rasululloh (s.a.v.)ning hujralari Masjidi Nabaviyga tutash, loy g'ishtdan qurilgan, tomi xurmo shoxlaridan edi. Hasan Basriy aytadilar: «Bolaligimda ularning tomiga qo'lim yetardi».",
  },
  journey: {
    name: "Karvon yo'li",
    era: "Hijrat yo'lida Rasululloh (s.a.v.) va Abu Bakr (r.a.) Savr g'orida uch kun qolib, so'ng sohil yo'li bilan Madinaga yetib kelganlar.",
  },
  market: {
    name: "Madina bozori",
    era: "Rasululloh (s.a.v.) bozorni aylanib, sotuvchilarning halolligini kuzatardilar. G'alla uyumi ichi nam ekanini ko'rib: «Kim aldasa, u mendan emas» dedilar (Muslim).",
  },
  rain: {
    name: "Yomg'ir rahmati",
    era: "Bir juma kuni a'robiy qurg'oqchilikdan shikoyat qildi. Rasululloh (s.a.v.) minbarda qo'l ko'tarib duo qildilar — bir hafta yomg'ir yog'di (Buxoriy, Muslim).",
  },
  garden: {
    name: "Xurmozor",
    era: "Madina xurmozorlari bilan mashhur edi. Rasululloh (s.a.v.) ko'chat ekishni ham sadaqa deb atadilar (Buxoriy, Muslim).",
  },
  quran: {
    name: "Mushaf va chiroq",
    era: "Jabroil (a.s.) har yili Ramazonda Rasululloh (s.a.v.) bilan Qur'onni takrorlab chiqardi, vafotlari yili esa ikki marta (Buxoriy).",
  },
  family: {
    name: "Oila davrasi",
    era: "Oisha (r.a.) aytadilar: «Rasululloh (s.a.v.) uyda ahllarining xizmatida bo'lardilar» (Buxoriy, 676).",
  },
  health: {
    name: "Sunnat tabobati",
    era: "Rasululloh (s.a.v.) asal, qora sedana va xurmoni maqtaganlar va «Har dardning davosi bor» deb davolanishga undaganlar (Muslim).",
  },
  study: {
    name: "Suffa ahli",
    era: "Suffa — Masjidi Nabaviy yonidagi soyabon. U yerda yashab, ilm o'rgangan sahobalar orasida Abu Hurayra (r.a.) ham bor edi.",
  },
  road: {
    name: "Madina ko'chasi",
    era: "Rasululloh (s.a.v.) yo'lda kim bilan uchrashsalar, birinchi bo'lib salom berardilar va bolalarga ham salom berardilar (Buxoriy).",
  },
  moon: {
    name: "Yangi hilol",
    era: "Hijriy taqvim oyning harakatiga asoslanadi. Umar (r.a.) davrida hijrat yili taqvim boshi qilib belgilangan.",
  },
  friday: {
    name: "Juma kuni",
    era: "Rasululloh (s.a.v.) Juma xutbasini avval xurmo tanasiga suyanib o'qirdilar; minbar yasalgach, u tana go'dakdek ingradi (Buxoriy).",
  },
  sleep: {
    name: "Tun osoyishtaligi",
    era: "Rasululloh (s.a.v.)ning to'shaklari ichiga xurmo po'stlog'i to'ldirilgan teridan edi (Buxoriy, 6456).",
  },
  sport: {
    name: "Kamon maydoni",
    era: "Rasululloh (s.a.v.) kamondan otish bilan mashg'ul sahobalar yoniga kelib: «Otinglar, men sizlar bilanman» deganlar (Buxoriy).",
  },
  animals: {
    name: "Rahm-shafqat",
    era: "Rasululloh (s.a.v.) hayvonlarga ozor berishdan qaytarganlar va ularni och qoldirgan kishini qattiq ogohlantirganlar (Buxoriy, Muslim).",
  },
};
