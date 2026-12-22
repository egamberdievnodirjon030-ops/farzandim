// hadith-api info.json'dan kitoblar va boblar indeksini yaratadi (src/data/hadith-index.json)
// Foydalanish: node scripts/build-hadith-index.mjs <info.json yo'li>
import fs from 'node:fs';
const info = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const UZ = {
  bukhari: `Vahiyning boshlanishi|Iymon|Ilm|Tahorat|G'usl|Hayz|Tayammum|Namoz|Namoz vaqtlari|Azon|Juma|Xavf namozi|Ikki hayit|Vitr|Istisqo — yomg'ir so'rash|Kusuf — quyosh tutilishi|Tilovat sajdasi|Namozni qasr qilish|Tahajjud|Makka va Madina masjidlarida namoz fazilati|Namoz ichidagi amallar|Namozdagi sahv|Janozalar|Zakot|Haj|Umra|Hajdan to'silgan (muhsar)|Ehromdagi ov jazosi|Madina fazilatlari|Ro'za|Taroveh|Qadr kechasi fazilati|E'tikof|Savdo-sotiq|Salam savdosi|Shuf'a|Ijara|Havola — qarzni o'tkazish|Kafolat|Vakolat|Dehqonchilik|Suvdan foydalanish|Qarz va bankrotlik|Da'volar|Luqta — topilma|Zulmlar|Sheriklik|Garov|Qul ozod qilish|Mukotab|Hadyalar|Guvohliklar|Yarashtirish|Shartlar|Vasiyatlar|Jihod|Xums|Jizya va sulh|Yaratilishning boshlanishi|Payg'ambarlar|Manoqib — Payg'ambar (s.a.v.) fazilatlari|Sahobalar fazilatlari|Ansorlar fazilatlari|G'azotlar|Tafsir|Qur'on fazilatlari|Nikoh|Taloq|Oila nafaqasi|Taomlar|Aqiqa|Ov va so'yish|Qurbonliklar|Ichimliklar|Bemorlar|Tibbiyot|Libos|Odob|Izn so'rash|Duolar|Riqoq — qalbni yumshatuvchi hadislar|Qadar|Qasam va nazrlar|Qasam kafforatlari|Faroiz — meros|Hadlar|Diyat|Murtadlar|Ikroh — majburlash|Hiylalar|Tush ta'biri|Fitnalar|Ahkom — hukmlar|Tamanni — orzular|Xabari vohid|Kitob va Sunnatni mahkam tutish|Tavhid`.split('|'),
  muslim: `Muqaddima|Iymon|Tahorat|Hayz|Namoz|Masjidlar va namoz joylari|Musofirlar namozi|Juma|Ikki hayit namozi|Istisqo|Kusuf|Janozalar|Zakot|Ro'za|E'tikof|Haj|Nikoh|Rizo' — emizish|Taloq|Li'on|Qul ozod qilish|Savdo-sotiq|Musoqot|Faroiz — meros|Hadyalar|Vasiyat|Nazr|Qasamlar|Qasama, qisos va diyat|Hadlar|Qozilik hukmlari|Luqta — topilma|Jihod va yurishlar|Imorat — boshqaruv|Ov, so'yish va yeyiladigan narsalar|Qurbonliklar|Ichimliklar|Libos va ziynat|Odob|Salom|Lafzlarni to'g'ri ishlatish|She'r|Tush|Fazoil — Payg'ambar (s.a.v.) fazilatlari|Sahobalar fazilatlari|Yaxshilik, silai rahm va odob|Qadar|Ilm|Zikr, duo, tavba va istig'for|Riqoq|Tavba|Munofiqlar sifatlari|Qiyomat, jannat va do'zax sifatlari|Jannat va uning ahli|Fitnalar va qiyomat alomatlari|Zuhd va raqoiq|Tafsir`.split('|'),
};
const ORDER = [
  ['bukhari', "Sahih al-Buxoriy", "Imom Buxoriy (810–870)", ['rus', 'eng']],
  ['muslim', "Sahih Muslim", "Imom Muslim (815–875)", ['rus', 'eng']],
  ['abudawud', "Sunani Abu Dovud", "Abu Dovud as-Sijistoniy", ['rus', 'eng']],
  ['tirmidhi', "Jome' at-Termiziy", "Imom Termiziy (824–892)", ['eng']],
  ['nasai', "Sunani Nasoiy", "Imom Nasoiy", ['eng']],
  ['ibnmajah', "Sunani Ibn Moja", "Ibn Moja al-Qazviniy", ['eng']],
  ['malik', "Muvatto", "Imom Molik", ['eng']],
  ['nawawi', "Arba'in an-Navaviy", "Imom Navaviy (1233–1277)", ['eng']],
  ['qudsi', "40 qudsiy hadis", "Qudsiy hadislar to'plami", ['eng']],
];
const out = ORDER.map(([id, name, author, langs]) => {
  const m = info[id].metadata;
  const uz = UZ[id];
  const secs = Object.entries(m.sections)
    .filter(([k, v]) => v || uz?.[+k] || (k !== '0'))
    .map(([k, v]) => {
      const d = m.section_details[k] || {};
      const first = d.hadithnumber_first, last = d.hadithnumber_last;
      if (!first && !last) return null;
      const off = id === 'muslim' ? 0 : 1; // Buxoriyda 1-bob = massivda 0
      const label = uz ? uz[+k - off] : v;
      return [+k, label || v || `Bob ${k}`, Math.floor(first), Math.floor(last), Math.floor(d.arabicnumber_first ?? first), Math.floor(d.arabicnumber_last ?? last)];
    })
    .filter(Boolean);
  return { id, name, author, langs, total: info[id].hadiths.length, sections: secs };
});
fs.writeFileSync('src/data/hadith-index.json', JSON.stringify(out));
console.log(out.map((b) => `${b.id}: ${b.sections.length} bob, ${b.total} hadis — ${b.sections.slice(0, 2).map((s) => s[1]).join(', ')}`).join('\n'));
