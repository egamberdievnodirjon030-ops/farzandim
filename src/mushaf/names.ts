export const PAGES = 604;

/** Suralarning o'zbekcha nomlari */
export const SURA = [
  "Fotiha", "Baqara", "Oli Imron", "Niso", "Moida", "An'om", "A'rof", "Anfol", "Tavba", "Yunus", "Hud", "Yusuf", "Ra'd", "Ibrohim", "Hijr", "Nahl", "Isro", "Kahf", "Maryam", "Toha",
  "Anbiyo", "Haj", "Mu'minun", "Nur", "Furqon", "Shuaro", "Naml", "Qasas", "Ankabut", "Rum", "Luqmon", "Sajda", "Ahzob", "Saba'", "Fotir", "Yosin", "Soffat", "Sod", "Zumar", "G'ofir",
  "Fussilat", "Shuro", "Zuxruf", "Duxon", "Josiya", "Ahqof", "Muhammad", "Fath", "Hujurot", "Qof", "Zoriyot", "Tur", "Najm", "Qamar", "Rohman", "Voqea", "Hadid", "Mujodala", "Hashr", "Mumtahana",
  "Saff", "Juma", "Munofiqun", "Tag'obun", "Taloq", "Tahrim", "Mulk", "Qalam", "Haqqa", "Maorij", "Nuh", "Jin", "Muzzammil", "Muddassir", "Qiyomat", "Inson", "Mursalot", "Naba'", "Nozi'ot", "Abasa",
  "Takvir", "Infitor", "Mutoffifin", "Inshiqoq", "Buruj", "Toriq", "A'lo", "G'oshiya", "Fajr", "Balad", "Shams", "Layl", "Zuho", "Sharh", "Tin", "Alaq", "Qadr", "Bayyina", "Zalzala", "Odiyot",
  "Qori'a", "Takosur", "Asr", "Humaza", "Fil", "Quraysh", "Mo'un", "Kavsar", "Kofirun", "Nasr", "Masad", "Ixlos", "Falaq", "Nos",
];

/** Suralar boshlanadigan sahifalar */
const START = [1,2,50,77,106,128,151,177,187,208,221,235,249,255,262,267,282,293,305,312,322,332,342,350,359,367,377,385,396,404,411,415,418,428,434,440,446,453,458,467,477,483,489,496,499,502,507,511,515,518,520,523,526,528,531,534,537,542,545,549,551,553,554,556,558,560,562,564,566,568,570,572,574,575,577,578,580,582,583,585,586,587,587,589,590,591,591,592,593,594,595,595,596,596,597,597,598,598,599,599,600,600,601,601,601,602,602,602,603,603,603,604,604,604];

/** Sahifadagi sura raqami (1 dan): shu sahifada yangi sura boshlansa — o'sha */
export function suraAt(page: number) {
  const i = START.indexOf(page);
  if (i >= 0) return i + 1;
  let n = 0;
  while (n < START.length && START[n] < page) n++;
  return n;
}

export const plain = (s: string) => s.toLowerCase().replace(/[^a-z]/g, "");
const KEY = new Map(SURA.map((n, i) => [plain(n), i + 1]));

/** "Nur, 61" → mushafdagi o'sha oyat havolasi */
export function ayahLink(ref: string | number | undefined) {
  const m = String(ref ?? "").match(/^(.+?),\s*(\d+)/);
  const s = m && KEY.get(plain(m[1]));
  return s ? `#quron-${s}-${m![2]}` : null;
}

/** Qur'on o'qiladigan sunnatlar: mushaf qayerdan ochiladi */
export const SUNNAH_QURAN: Record<string, [string, string]> = {
  "quron-har-kuni": ["#quron", "Mushafni ochish"],
  "baqara-uyda": ["#quron-s2", "Baqara surasini ochish"],
  "baqara-oxiri": ["#quron-2-285", "Oxirgi ikki oyatni ochish"],
  "mulk-surasi": ["#quron-s67", "Mulk surasini ochish"],
  "kahf-surasi": ["#quron-s18", "Kahf surasini ochish"],
  "oyatal-kursi-uyqu": ["#quron-2-255", "Oyatal kursini mushafda ochish"],
  "oyatal-kursi-namozdan-keyin": ["#quron-2-255", "Oyatal kursini mushafda ochish"],
};
