# Video dars + yozma topshiriq (simulyator)

`index.html` ni brauzerda oching.

- **`video-gate.js`**: birinchi ko'rishda oldinga o'tkazish va tezlatish yopiq, boshqa oynaga o'tilsa video to'xtaydi. To'liq ko'rilgach video erkin boshqariladi, qayta ko'rilgan soniyalar, o'tkazishlar va ko'rilgan bo'laklar yozib boriladi (tuzilishi fayl boshida).
- **`typing-guard.js`**: javob faqat teriladi. Paste, drag-and-drop, nusxalash, kesish va bir harakatda 25 belgidan ko'p matn tushishi to'siladi.
- **`index.html`**: talaba va o'qituvchi ko'rinishi. Ma'lumot faqat shu brauzerning `localStorage` xotirasida saqlanadi.

## Haqiqiy tizimga ulashda

Brauzerdagi cheklovni texnik bilimli talaba chetlab o'tishi mumkin. Shuning uchun server:

1. ko'rilgan vaqtni o'zi hisoblasin (har 10-15 soniyada signal, o'tgan real vaqtdan ko'p progress qabul qilinmasin);
2. video tugamaguncha javobni qabul qilmasin;
3. yozish jarayonini (qoralama va ko'rsatkichlar) bosqichma-bosqich saqlab borsin.
