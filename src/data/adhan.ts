/**
 * Azon: muazzinlar ro'yxati, azon kalimalari va unga javob (Muslim, 385), azondan keyingi duo (Buxoriy, 614; Muslim, 384).
 *
 * Yozuvlar ilova ichiga joylanmagan: ochiq GitHub to'plamidan (abodehq/Athan-MP3) eshittirish yo'li bilan olinadi
 * va bir marta eshitilgach qurilmada (IndexedDB) saqlanadi. Muazzin ismlari fayl nomlari va ID3 teglaridan olingan.
 */

export interface Muezzin {
  id: string;
  name: string;
  note?: string;
  file: string;
  /** ovoz balandligini tenglashtirish koeffitsienti (0–1) */
  gain: number;
  /** bomdod azoni («As-solatu xoyrum minan-navm» bilan) */
  fajr?: boolean;
}

export const ADHAN_SOURCE = "github.com/abodehq/Athan-MP3";

// Tartib: avval yuqori sifatli yozuvlar, so'ng tarixiy (past sifatli) Qohira yozuvlari.
// `gain` — ovoz balandligini tenglashtirish (EBU R128 bo'yicha −14 LUFS atrofida o'lchab chiqilgan).
export const MUEZZINS: Muezzin[] = [
  { id: "alafasy", name: "Mishoriy Roshid al-Afosiy", note: "Kuvayt", file: "Athan Mishary Alafasi.mp3", gain: 0.68 },
  { id: "makkah", name: "Makka azoni", note: "Masjidul Harom", file: "Athan Makkah.mp3", gain: 0.76 },
  { id: "qatami", name: "Nosir al-Qatomiy", note: "Ar-Riyod", file: "Athan Nasser Alqatami.mp3", gain: 1 },
  { id: "zahrani", name: "Mansur az-Zahroniy", note: "Saudiya", file: "Athan Mansoor Az-Zahrani.mp3", gain: 1 },
  { id: "malki", name: "Hamdon al-Molikiy", note: "Najron, Malik Fahd masjidi", file: "Athan Hamdan Almalki.mp3", gain: 0.44 },
  { id: "hamathani", name: "Mojid al-Hamazoniy", file: "Athan Majed Al-hamathani.mp3", gain: 1 },
  { id: "arkani", name: "Ibrohim al-Arkoniy", file: "Athan Ibrahim Al-Arkani.mp3", gain: 0.91 },
  { id: "daghriri", name: "Hamad Dag'ririy", file: "Athan Hamad Deghreri.mp3", gain: 0.6 },
  { id: "hani", name: "Suhayb Honiy", note: "Falastin", file: "Athan Suhaib Khatba.mp3", gain: 0.52 },
  { id: "abdulbasit", name: "Abdulbosit Abdussomad", note: "Qohira · tarixiy yozuv", file: "Athan Abed Albase6.mp3", gain: 0.7 },
  { id: "minshawi", name: "Muhammad Siddiq al-Minshoviy", note: "Misr · tarixiy yozuv", file: "Athan Mohammad Almenshawy.mp3", gain: 1 },
  { id: "refaat", name: "Muhammad Rif'at", note: "Qohira · tarixiy yozuv", file: "Athan Mohammad Ref3at.mp3", gain: 0.84 },
  { id: "nuayna", name: "Ahmad Nuayna", note: "Qohira · tarixiy yozuv", file: "Athan Ahmad Nuyne3.mp3", gain: 0.82 },
  { id: "fajr-chebae", name: "Molik Shayba al-Hamad", note: "Bomdod azoni", file: "Athan Al-fajer - Malek chebae.mp3", gain: 1, fajr: true },
];

/** Foydalanuvchining o'z fayli */
export const CUSTOM_ID = "custom";

export const muezzinById: Record<string, Muezzin> = Object.fromEntries(MUEZZINS.map((m) => [m.id, m]));

export interface AdhanLine {
  ar: string;
  tr: string;
  uz: string;
  n: number;
  /** javob (bo'lmasa — muazzin aytganining o'zi takrorlanadi) */
  reply?: { ar: string; tr: string; uz: string };
  fajr?: boolean;
}

const HAWQALA = {
  ar: "لَا حَوْلَ وَلَا قُوَّةَ إِلَّا بِاللَّهِ",
  tr: "Laa havla va laa quvvata illaa billah",
  uz: "Hech bir harakat va quvvat yo'q, magar Alloh bilan",
};

export const ADHAN_LINES: AdhanLine[] = [
  { ar: "اللَّهُ أَكْبَرُ، اللَّهُ أَكْبَرُ", tr: "Allohu akbar, Allohu akbar", uz: "Alloh buyukdir, Alloh buyukdir", n: 2 },
  { ar: "أَشْهَدُ أَنْ لَا إِلَهَ إِلَّا اللَّهُ", tr: "Ashhadu an laa ilaaha illalloh", uz: "Allohdan o'zga iloh yo'q ekaniga guvohlik beraman", n: 2 },
  { ar: "أَشْهَدُ أَنَّ مُحَمَّدًا رَسُولُ اللَّهِ", tr: "Ashhadu anna Muhammadar-Rosululloh", uz: "Muhammad Allohning Rasuli ekaniga guvohlik beraman", n: 2 },
  { ar: "حَيَّ عَلَى الصَّلَاةِ", tr: "Hayya 'alas-solah", uz: "Namozga keling", n: 2, reply: HAWQALA },
  { ar: "حَيَّ عَلَى الْفَلَاحِ", tr: "Hayya 'alal-falah", uz: "Najotga keling", n: 2, reply: HAWQALA },
  { ar: "الصَّلَاةُ خَيْرٌ مِنَ النَّوْمِ", tr: "As-solatu xoyrum minan-navm", uz: "Namoz uyqudan yaxshiroqdir", n: 2, fajr: true },
  { ar: "اللَّهُ أَكْبَرُ، اللَّهُ أَكْبَرُ", tr: "Allohu akbar, Allohu akbar", uz: "Alloh buyukdir, Alloh buyukdir", n: 1 },
  { ar: "لَا إِلَهَ إِلَّا اللَّهُ", tr: "Laa ilaaha illalloh", uz: "Allohdan o'zga iloh yo'q", n: 1 },
];

export const AFTER_ADHAN = [
  {
    title: "Salovat",
    ar: "اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ وَعَلَى آلِ مُحَمَّدٍ",
    tr: "Allohumma solli 'alaa Muhammadin va 'alaa aali Muhammad",
    uz: "Allohim, Muhammadga va Muhammadning oilasiga salovot yo'lla",
    ref: "«Muazzinni eshitsangiz, u aytganidek aytinglar, so'ng menga salovat aytinglar... so'ng Allohdan men uchun vasila so'ranglar» — Muslim, 384",
  },
  {
    title: "Vasila duosi",
    ar: "اللَّهُمَّ رَبَّ هَذِهِ الدَّعْوَةِ التَّامَّةِ، وَالصَّلَاةِ الْقَائِمَةِ، آتِ مُحَمَّدًا الْوَسِيلَةَ وَالْفَضِيلَةَ، وَابْعَثْهُ مَقَامًا مَحْمُودًا الَّذِي وَعَدْتَهُ",
    tr: "Allohumma Robba haazihid-da'vatit-taammah, vas-solaatil-qoo'imah, aati Muhammadanil-vasiylata val-faziylah, vab'ashu maqoomam mahmuudanil-laziy va'adtah",
    uz: "Ey ushbu mukammal da'vat va qoim bo'ladigan namozning Robbi! Muhammad (s.a.v.)ga vasila va fazilatni ato et va Ul zotni O'zing va'da qilgan Maqomi Mahmudga yetkaz",
    ref: "«...qiyomat kuni unga mening shafoatim halol bo'ladi» — Buxoriy, 614",
  },
];
