# Video dars + yozma topshiriq

## Ishga tushirish

- **Windows**: `ishga-tushir.bat` ni oching. **Linux server**: `pip install -r requirements.txt`, llama.cpp ni o'rnating, `python server.py`.
- Sahifa: http://localhost:8080. Birinchi safar modellar yuklanadi (jami 8 GB atrofida), keyin internet kerak emas.
- `index.html` ni serversiz ochsa ham simulyator ishlaydi, faqat yangi video va javoblar tahlil qilinmaydi.

## Bitta faylli nusxa

`video-topshiriq.html`: hammasi (skriptlar, muharrir, namuna video) bitta faylda, serversiz va internetsiz ochiladi. `index.html` yoki skriptlar o'zgarsa, `python yig.py` uni qayta yig'adi. Nutq va javob tahlili modellari unga kirmaydi: tahlil faqat `server.py` orqali ishlaydi.

## Modellar (hammasi ochiq, kalit va tokensiz, shu serverda ishlaydi)

| Vazifa | Model |
|---|---|
| Videodagi nutqni matnga aylantirish | GigaAM-Multilingual-v2 (MIT), 0,8 GB |
| Ekrandagi yozuvni o'qish, javobni solishtirish | Gemma 4 12B, 7,3 GB. Kuchsiz kompyuterda `TAHLIL_MODEL=kichik`: Gemma 4 E4B, 6 GB |

12B uchun 16 GB xotira kerak. Videokartasiz bitta javob bir necha daqiqa tekshiriladi.

- **`index.html`**: "Yozma topshiriq" simulyatori (muharrir, yozish tarixi, biometriya, manbalar, Word eksport) va unga qo'shilgan video bosqichi, muddat, "Videoga qaytish" tahlili.
- **`video-gate.js`**: birinchi ko'rishda oldinga o'tkazish va tezlatish yopiq; keyin video erkin, qayta ko'rishlar yozib boriladi.
- **`moslik.js`**, **`server.py`**: videoning ovozi va ekrani o'qilib, asosiy fikrlar ajratiladi (o'qituvchi tuzatishi mumkin). Javobning har bir gapi shu fikrlar bilan solishtiriladi. Foiz = (mos gaplar + qisman mos gaplarning yarmi) / ma'lumot beradigan gaplar.
- **`himoya.js`**: himoyali rejim. To'liq ekran, bitta tab, ikkinchi monitor taqiqi, xizmat tugmalari yopiq. Boshqa oynaga o'tilsa yoki klaviaturani dastur boshqarayotgani sezilsa, maydon yopiladi. Brauzerni boshqaradigan AI yordamchi (masalan, Claude kengaytmasi) harakatidan bilinadi: tugmasiz kelgan matn, juda tez yoki bir xil bosishlar, tugmaga "sakrab" bosish, sahifaga qo'shilgan oyna.
- **`kod-himoya.js`**: sahifa kodini ochish (F12, Inspect, Ctrl+U) yopiq. Dasturchi oynasi ochilsa, o'qituvchiga signal ketadi, 5 soniyada yopilmasa talaba chiqariladi. Oyna ochiq paytda sahifa, muharrir va brauzer xotirasiga kiritilgan o'zgarishlar darhol qaytariladi.
- **`ekran-kuzat.js`**: talaba butun ekranini ulashadi, sahifa unda begona dastur belgisini (Skydive va shunga o'xshash) qidiradi.

## Vazifa qo'yish

O'qituvchi oynasi → "Yangi vazifa qo'yish": video tanlanadi (MP4 yoki WebM), sarlavha, muddat va talablar yoziladi. Har bir vazifaning videosi, talaba matni, bahosi va tahlili alohida turadi. "Fikrlarni videodan olish" tugamasdan vazifa qo'yilsa ham, natija o'sha vazifaga yoziladi (sahifa ochiq tursa).

## Ekran kuzatuvi (Skydive)

Vazifada "Yozish paytida ekran kuzatilsin" belgisi yoqilgan bo'lsa (yangi vazifada yoqilgan turadi), "Yozish maydonini ochish" bosilganda brauzer butun ekranni ulashishni so'raydi, keyin maydon ochiladi. "Saqlab chiqish", "Topshirish" yoki o'qituvchi oynasiga o'tish ulashishni to'xtatadi. Maydon majburan yopilsa (boshqa oyna, begona dastur), ulashish qoladi va qayta kirishda so'ralmaydi. Sahifa soniyasiga 5 marta tekshiradi:

- ekran tepasidagi yo'lakda begona narsa bormi (qimirlamasa ham);
- qolgan joyda sahifaga aloqasi yo'q, 3-4 soniya uzluksiz qimirlab turgan narsa bormi.

Topilsa, yozish maydoni ochilmaydi. Yozish paytida chiqsa, maydon yopiladi, shu paytda kiritilgan matn o'chadi, o'qituvchi hisobotiga yoziladi. Bir marta chiqib turgan oddiy xabarnoma (tepadan tashqarida) yopmaydi. Rasm saqlanmaydi va kompyuterdan chiqmaydi.

Ko'rmaydi: o'zini ekran yozuvidan yashiradigan dasturni, telefonni va ikkinchi qurilmani. Haqiqiy Skydive bilan hali sinalmagan. Chrome va Edge uchun; claude.ai havolasida ekran ulashishga ruxsat yo'q.

## Sahifa kodini ochish (F12)

Talaba oynasida doim ishlaydi: yozishdan oldin, yozish paytida va **topshirilgandan keyin ham**. F12 tugmasi yopiq; oyna brauzer menyusidan ochilsa, 5 soniyada yopilmasa talaba tizimdan chiqariladi, kiritilgan o'zgarishlar qaytariladi. To'xtash nuqtalari o'chirilsa ham oyna ochiqligi konsol tezligidan bilinadi. O'qituvchi oynasida ishlamaydi.

## Brauzer yordamchisi (Claude, Gemini, Copilot) yozib qo'yishidan himoya

Yordamchiga buyruq oldindan berilib, maydon keyin ochilsa ham ishlaydi. `himoya.js` buni sahifa butun ekranni egallamaganidan biladi:

- **Yon panel** sahifani toraytiradi. Panel ochiq bo'lsa yozish maydoni ochilmaydi.
- **"Claude brauzerni boshqaryapti" chizig'i** sahifani pasaytiradi. Kengaytma yozish uchun ulanganda Chrome uni o'zi chiqaradi. Maydon 0,3 soniyada yopiladi, oxirgi 1,5 soniyada kiritilgan matn o'chiriladi, o'qituvchi hisobotida qizil belgi chiqadi. Talaba chiziqni × yoki "Отмена" bilan yopsa, Chrome kengaytmani ham uzadi.
- **Skript qo'shgan matn** (tugma bosilmagan) bir harf bo'lsa ham qaytariladi, 6 belgidan keyin maydon yopiladi.
- **Sakrab bosilgan sichqoncha** maydonni yopadi.
- **Butun kompyuterni boshqaradigan AI** (OpenAI Skydive kabi) panel ham, chiziq ham chiqarmaydi, faqat yozishidan bilinadi: juda tez yoki bir tekis bosish, tugma kodi yo'q harflar (Windows), hamma harfda bir xil tugma (Mac), buferdan qo'yish, sakrab bosish. Odamdek notekis va to'g'ri tugmalar bilan yozsa, o'tib ketadi. Skydive'ning o'zi bilan sinalmagan. Ishonchli yo'l: universitet kompyuterida Safe Exam Browser.

Telefonda va Safari'da o'lcham tekshirilmaydi. Boshqa xabar chizig'i (masalan, "asosiy brauzer qiling") turgan bo'lsa ham maydon ochilmaydi, uni × bilan yopish kerak. To'xtatmaydi: Chrome'ni chiziqni yashiradigan maxsus sozlama bilan ochgan va odamdek notekis yozadigan dastur, alohida qurilmadan ko'chirib yozish.

## Telefon

**O'zini telefon qilib ko'rsatgan kompyuter.** Brauzer nomiga ishonilmaydi: tizimi va videokartasi sahifada va fon ishchisida (worker) tekshiriladi. Kompyuter belgisi topilsa, hamma tekshiruv kompyuterdagidek ishlaydi, ekran ulashish ham so'raladi. O'qituvchiga "Kompyuter o'zini telefon qilib ko'rsatgan" deb chiqadi.

**Ekran klaviaturasi.** Telefonda matn faqat ekran klaviaturasi ochiq turganda qabul qilinadi (sahifaning ko'rinadigan qismi kamida 20% qisqaradi). Klaviaturasiz kelgan matn o'chiriladi, maydon yopiladi va hisobotga yoziladi. Ulangan klaviatura qabul qilinadi va belgilanadi, yonida sichqoncha ham bo'lsa qabul qilinmaydi.

- Suzib yuradigan (kichraytirilgan) klaviatura sezilmaydi, uni oddiy holatga qaytarish kerak.
- Klaviatura ochiq turganda yozadigan dasturni bu ushlamaydi.
- To'liq ekran telefonda ishlatilmaydi: ba'zi brauzerlar unda klaviatura ochilganini bildirmaydi.
- claude.ai havolasida klaviatura tekshirilmaydi.
- Haqiqiy telefonda hali sinalmagan.

## Kengaytmalarsiz ishlash (Windows)

- **Himoyali brauzer**: vazifa formasida "Faqat himoyali brauzerda bajarilsin" belgilansa, oddiy brauzerda video ham, yozish ham yopiq turadi. Talaba sahifadan `himoyali-brauzer.bat` ni yuklab ochadi: Chrome yoki Edge alohida profil bilan, `--disable-extensions` rejimida ochiladi. Oddiy brauzeri o'zgarmaydi. Sahifa bu oynani brauzer nomidagi `YozmaTopshiriq/1` belgisidan taniydi: texnikani biladigan odam uni qo'lda qo'ya oladi.
- **Universitet kompyuterlari**: o'qituvchi oynasi pastidagi fayl (`kengaytma-taqiq.bat`) Chrome va Edge uchun `ExtensionInstallBlocklist` = `*` siyosatini qo'yadi (1) yoki olib tashlaydi (2). Administrator ruxsati kerak, butun kompyuterga ta'sir qiladi. Tekshirish: `chrome://policy`.

## Chegaralar

Vazifalar, videolar va javoblar hozircha shu brauzerning o'zida saqlanadi (IndexedDB va localStorage). Boshqa kompyuterdagi talaba ularni ko'rmaydi: buning uchun kirish (login), video va javoblarni serverda saqlash kerak.

Moslik foizi taxminiy. Sinovda (8 javob, 40 gap, bitta odam qo'ygan baho bilan) foiz o'rtacha 17 punkt farq qildi; aniq xato faktlar topildi, umumiy yozilgan gaplarda model qattiqroq baholadi. Bahoni foizga emas, ostidagi gapma-gap ro'yxatga qarab qo'ying.

Brauzerga yuborilgan kodni butunlay yashirib bo'lmaydi: breakpoint'larni o'chirib qo'yish yoki internet trafigini boshqa dasturda ko'rish mumkin. Shuning uchun baho va muddatni server tekshirishi kerak.

AI yordamchi tugmalarni odamdek har xil vaqtda bossa, sahifa buni sezmaydi (sinovda shunday yozilgan matn o'tdi). Kengaytmalar pastdagi "Kengaytmalarsiz ishlash" bilan yopiladi; muhim ishlar uchun Safe Exam Browser ishonchliroq.

Sahifa boshqa dasturlarni yopa olmaydi, ikkinchi telefonni ko'rmaydi. Tugmani odamdek bosib turadigan dasturni aniqlay olmaydi: bunda biometrik moslik va yozish tarixi faqat signal beradi.

Yozish hisoboti faqat o'qituvchi oynasida. Serverda `api/me` ham hisobot ma'lumotini talabaga qaytarmasligi kerak.

Lokal rejimda ma'lumot shu brauzerda turadi. `server.js` bilan ishlatish uchun serverga `video`, `vpos`, `him`, `kod`, `dueAt` maydonlarini saqlash, muddat va video tugaganini tekshirish qo'shilishi kerak.

`server.py` faqat o'z kompyuteridan ochiladi. Umumiy serverga qo'yilganda `ai/` manzillari faqat o'qituvchiga ochiq bo'lsin, aks holda talaba shu model bilan javob yozdirib oladi. `fakt` va `nutq` maydonlarini ham talabaga yubormang.
