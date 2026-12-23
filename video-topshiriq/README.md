# Video dars + yozma topshiriq

`index.html` ni Chrome yoki Edge'da oching (uchala fayl yonida tursin). O'rnatiladigan dastur yo'q.

- **`index.html`**: "Yozma topshiriq" simulyatori (muharrir, yozish tarixi, biometriya, manbalar, Word eksport) va unga qo'shilgan video bosqichi, muddat, "Videoga qaytish" tahlili.
- **`video-gate.js`**: birinchi ko'rishda oldinga o'tkazish va tezlatish yopiq; keyin video erkin, qayta ko'rishlar yozib boriladi.
- **`himoya.js`**: himoyali rejim. To'liq ekran, bitta tab, ikkinchi monitor taqiqi, xizmat tugmalari yopiq. Boshqa oynaga o'tilsa yoki klaviaturani dastur boshqarayotgani sezilsa, maydon yopiladi.

## Chegaralar

Sahifa boshqa dasturlarni yopa olmaydi, ikkinchi telefonni ko'rmaydi. Tugmani odamdek bosib turadigan dasturni aniqlay olmaydi: bunda biometrik moslik va yozish tarixi faqat signal beradi.

Yozish hisoboti faqat o'qituvchi oynasida. Serverda `api/me` ham hisobot ma'lumotini talabaga qaytarmasligi kerak.

Lokal rejimda ma'lumot shu brauzerda turadi. `server.js` bilan ishlatish uchun serverga `video`, `vpos`, `him`, `dueAt` maydonlarini saqlash, muddat va video tugaganini tekshirish qo'shilishi kerak.
