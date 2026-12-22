// hadith-api info.json'dan kitoblar va boblar indeksini yaratadi (src/data/hadith-index.json)
// Foydalanish: node scripts/build-hadith-index.mjs <info.json yo'li>
import fs from 'node:fs';
const info = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const UZ = {
  bukhari: `Vahiyning boshlanishi|Iymon|Ilm|Tahorat|G'usl|Hayz|Tayammum|Namoz|Namoz vaqtlari|Azon|Juma|Xavf namozi|Ikki hayit|Vitr|Istisqo — yomg'ir so'rash|Kusuf — quyosh tutilishi|Tilovat sajdasi|Namozni qasr qilish|Tahajjud|Makka va Madina masjidlarida namoz fazilati|Namoz ichidagi amallar|Namozdagi sahv|Janozalar|Zakot|Haj|Umra|Hajdan to'silgan (muhsar)|Ehromdagi ov jazosi|Madina fazilatlari|Ro'za|Taroveh|Qadr kechasi fazilati|E'tikof|Savdo-sotiq|Salam savdosi|Shuf'a|Ijara|Havola — qarzni o'tkazish|Kafolat|Vakolat|Dehqonchilik|Suvdan foydalanish|Qarz va bankrotlik|Da'volar|Luqta — topilma|Zulmlar|Sheriklik|Garov|Qul ozod qilish|Mukotab|Hadyalar|Guvohliklar|Yarashtirish|Shartlar|Vasiyatlar|Jihod|Xums|Jizya va sulh|Yaratilishning boshlanishi|Payg'ambarlar|Manoqib — Payg'ambar (s.a.v.) fazilatlari|Sahobalar fazilatlari|Ansorlar fazilatlari|G'azotlar|Tafsir|Qur'on fazilatlari|Nikoh|Taloq|Oila nafaqasi|Taomlar|Aqiqa|Ov va so'yish|Qurbonliklar|Ichimliklar|Bemorlar|Tibbiyot|Libos|Odob|Izn so'rash|Duolar|Riqoq — qalbni yumshatuvchi hadislar|Qadar|Qasam va nazrlar|Qasam kafforatlari|Faroiz — meros|Hadlar|Diyat|Murtadlar|Ikroh — majburlash|Hiylalar|Tush ta'biri|Fitnalar|Ahkom — hukmlar|Tamanni — orzular|Xabari vohid|Kitob va Sunnatni mahkam tutish|Tavhid`.split('|'),
  muslim: `Muqaddima|Iymon|Tahorat|Hayz|Namoz|Masjidlar va namoz joylari|Musofirlar namozi|Juma|Ikki hayit namozi|Istisqo|Kusuf|Janozalar|Zakot|Ro'za|E'tikof|Haj|Nikoh|Rizo' — emizish|Taloq|Li'on|Qul ozod qilish|Savdo-sotiq|Musoqot|Faroiz — meros|Hadyalar|Vasiyat|Nazr|Qasamlar|Qasama, qisos va diyat|Hadlar|Qozilik hukmlari|Luqta — topilma|Jihod va yurishlar|Imorat — boshqaruv|Ov, so'yish va yeyiladigan narsalar|Qurbonliklar|Ichimliklar|Libos va ziynat|Odob|Salom|Lafzlarni to'g'ri ishlatish|She'r|Tush|Fazoil — Payg'ambar (s.a.v.) fazilatlari|Sahobalar fazilatlari|Yaxshilik, silai rahm va odob|Qadar|Ilm|Zikr, duo, tavba va istig'for|Riqoq|Tavba|Munofiqlar sifatlari|Qiyomat, jannat va do'zax sifatlari|Jannat va uning ahli|Fitnalar va qiyomat alomatlari|Zuhd va raqoiq|Tafsir`.split('|'),
  abudawud: `Tahorat|Namoz|Istisqo — yomg'ir so'rash|Namoz: safarda|Namoz: nafl namozlar|Namoz: Ramazon oyida|Namoz: tilovat sajdalari|Namoz: vitr|Zakot|Luqta — topilma|Haj|Nikoh|Taloq|Ro'za|Jihod|Qurbonliklar|Ov|Vasiyatlar|Faroiz — meros|Xiroj, fay va boshqaruv|Janozalar|Qasam va nazrlar|Savdo-sotiq|Ijara|Qozilik|Ilm|Ichimliklar|Taomlar|Tibbiyot|Folbinlik va shumlanish|Qul ozod qilish|Qiroatlar|Hammom|Libos|Soch parvarishi|Uzuk|Fitnalar|Mahdiy|Malohim — katta janglar|Hadlar|Diyatlar|Sunnat|Odob`.split('|'),
  tirmidhi: `Tahorat|Namoz|Vitr|Juma|Ikki hayit|Safar|Zakot|Ro'za|Haj|Janozalar|Nikoh|Rizo' — emizish|Taloq va li'on|Savdo-sotiq|Hukmlar|Diyatlar|Hadlar|Ov|Qurbonliklar|Nazr va qasamlar|Yurishlar|Jihod fazilatlari|Jihod|Libos|Taomlar|Ichimliklar|Yaxshilik va silai rahm|Tibbiyot|Faroiz — meros|Vasiyatlar|Valo va hadya|Qadar|Fitnalar|Tushlar|Guvohliklar|Zuhd|Qiyomat, riqoq va taqvo|Jannat sifatlari|Do'zax sifatlari|Iymon|Ilm|Izn so'rash|Odob|Masallar|Qur'on fazilatlari|Qiroatlar|Tafsir|Duolar|Manoqib — fazilatlar`.split('|'),
  nasai: `Tahorat|Suvlar|Hayz va istihoza|G'usl va tayammum|Namoz|Namoz vaqtlari|Azon|Masjidlar|Qibla|Imomlik|Namozni boshlash|Ruku va sajda (tatbiq)|Namozdagi sahv|Juma|Safarda namozni qasr qilish|Kusuf — quyosh tutilishi|Istisqo — yomg'ir so'rash|Xavf namozi|Ikki hayit namozi|Tungi va kunduzgi nafl namozlar|Janozalar|Ro'za|Zakot|Haj|Jihod|Nikoh|Taloq|Otlar, poyga va otish|Vaqflar|Vasiyatlar|Atolar|Hadya|Ruqbo|Umro|Dehqonchilik|Ayollarga yaxshi muomala|Qon to'kish harom ekani|Fay taqsimoti|Bay'at|Aqiqa|Fara' va atira|Ov va so'yish|Qurbonliklar|Savdo-sotiq|Qasama, qasos va diyat|O'g'rilik jazosi|Iymon|Ziynat|Qozilar odobi|Panoh so'rash duolari|Ichimliklar`.split('|'),
  ibnmajah: `Muqaddima — Sunnat|Tahorat|Namoz|Azon|Masjidlar va jamoat|Namozni ado etish|Janozalar|Ro'za|Zakot|Nikoh|Taloq|Kafforatlar|Savdo-sotiq|Hukmlar|Hibalar|Sadaqalar|Garov|Shuf'a|Luqta — topilma|Qul ozod qilish|Hadlar|Diyatlar|Vasiyatlar|Faroiz — meros|Jihod|Haj|Qurbonliklar|So'yish|Ov|Taomlar|Ichimliklar|Tibbiyot|Libos|Odob|Duolar|Tush ta'biri|Fitnalar|Zuhd`.split('|'),
  malik: `Namoz vaqtlari|Tahorat|Namoz|Namozdagi sahv|Juma|Ramazon namozi|Tahajjud|Jamoat namozi|Namozni qasr qilish|Ikki hayit|Xavf namozi|Kusuf namozi|Istisqo — yomg'ir so'rash|Qibla|Qur'on|Janozalar|Zakot|Ro'za|E'tikof|Haj|Jihod|Nazr va qasamlar|Qurbonliklar|So'yish|Ov|Aqiqa|Faroiz — meros|Nikoh|Taloq|Rizo' — emizish|Savdo-sotiq|Qiroz — sarmoya sherikligi|Musoqot|Yer ijarasi|Shuf'a|Qozilik hukmlari|Vasiyatlar|Qul ozod qilish va valo|Mukotab|Mudabbar|Hadlar|Ichimliklar|Diyatlar|Qasama|Madina|Qadar|Husni xulq|Libos|Nabiy (s.a.v.) sifatlari|Ko'z tegishi|Soch|Tushlar|Salom|Turli mavzular|Bay'at|So'z odobi|Jahannam|Sadaqa|Ilm|Mazlumning duosi|Nabiy (s.a.v.) ismlari`.split('|'),
  nawawi: ['Qirq hadis'],
  qudsi: ['Qudsiy hadislar'],
};
const ORDER = [
  ['bukhari', "Sahih al-Buxoriy", "Imom Buxoriy (810–870)", ['rus', 'eng']],
  ['muslim', "Sahih Muslim", "Imom Muslim (815–875)", ['rus', 'eng']],
  ['abudawud', "Sunani Abu Dovud", "Abu Dovud Sijistoniy (817–889)", ['rus', 'eng']],
  ['tirmidhi', "Jome' at-Termiziy", "Imom Termiziy (824–892)", ['eng']],
  ['nasai', "Sunani Nasoiy", "Imom Nasoiy (829–915)", ['eng']],
  ['ibnmajah', "Sunani Ibn Moja", "Ibn Moja Qazviniy (824–887)", ['eng']],
  ['malik', "Muvatto", "Imom Molik (711–795)", ['eng']],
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
      const off = '0' in m.sections && uz?.length === Object.keys(m.sections).length ? 0 : 1; // «0» bobi (muqaddima) bor kitoblarda siljimaydi
      const label = uz ? uz[+k - off] : v;
      return [+k, label || v || `Bob ${k}`, Math.floor(first), Math.floor(last), Math.floor(d.arabicnumber_first ?? first), Math.floor(d.arabicnumber_last ?? last)];
    })
    .filter(Boolean);
  // manbadagi xato chegaralar: boblar ketma-ket, ustma-ust tushmasin
  for (const [lo, hi] of id === 'muslim' ? [[2, 3]] : [[2, 3], [4, 5]])
    secs.forEach((s, i) => {
      if (i && s[lo] <= secs[i - 1][lo]) s[lo] = secs[i - 1][hi] + 1;
      const next = secs[i + 1]?.[lo];
      if (next > s[lo] && s[hi] >= next) s[hi] = next - 1;
    });
  return { id, name, author, langs, total: info[id].hadiths.length, sections: secs };
});
// so'z oxiridagi tutuq belgisi (Jome’, Rizo’) — vite plagini faqat so'z ichini o'giradi
fs.writeFileSync('src/data/hadith-index.json', JSON.stringify(out).replace(/(\p{L})'(?=[\s,".)])/gu, '$1’'));
console.log(out.map((b) => `${b.id}: ${b.sections.length} bob, ${b.total} hadis — ${b.sections.slice(0, 2).map((s) => s[1]).join(', ')}`).join('\n'));
