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

## Safe Exam Browser bilan sinash (Windows yoki macOS)

1. [Safe Exam Browser](https://safeexambrowser.org) va Python'ni o'rnating.
2. `start.bat` ni ishga tushiring (macOS: `python3 server.py`). `http://localhost:8000` ochiladi.
3. Videoni ko'ring (yoki pastdagi sinov tugmasini bosing) va **Yozish maydonini ochish** ni bosing. Brauzer SEB'ni ochishga ruxsat so'raydi.
4. SEB ichida yozing, **Saqlab chiqish** ni bosing: SEB yopiladi. Qayta ochsangiz, qoralama joyida turadi.

Javob matnini server faqat SEB'dan, muddat ichida qabul qiladi; oddiy brauzerda yozish maydoni ochilmaydi. "Sozlama kaliti mos kelmadi" chiqsa, `start.bat --yumshoq` bilan sinang (bu rejim himoya bermaydi).

Bu sinov serveri: login yo'q, savol va muddatni ham shu brauzer o'zgartira oladi, sozlama fayli shifrlanmagan. Haqiqiy talabalarga bermang. Android'da SEB yo'q. `index.html` serversiz ochilsa, SEB o'rniga to'liq ekranli taqlid ishlaydi, u boshqa dasturlarni yopmaydi.
