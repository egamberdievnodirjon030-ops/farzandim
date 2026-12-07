"""Lisan Academy amoCRM akkauntiga xos identifikatorlar.

Bu ID'lar amoCRM'dagi haqiqiy maydon va bosqichlardan olingan (2026-12-07).
Agar amoCRM'da maydon nomi o'zgarsa, ID o'zgarmaydi — kod ishlashda davom etadi.
Yangi maydon qo'shilsa, u lid kartasida avtomatik chiqadi (sxema amoCRM'dan o'qiladi);
faqat hisobotlarda ishlatish kerak bo'lsa, shu yerga ID'sini qo'shing.
"""

PIPELINE_UZB = 11370426      # Call-Center (UZB) — asosiy voronka
PIPELINE_RUS = 11391478      # Call-Center (RUSS)

STATUS_WON = 142             # "To'lov qildi" / "Полная оплата произведена"
STATUS_LOST = 143            # "Rad etildi / Otkaz" / "Отказ"

# Sinov darsi bilan bog'liq bosqichlar (voronka bo'yicha)
TRIAL_STAGES = {
    PIPELINE_UZB: {89097582, 89137554},          # Sinov darsi belgilandi; Sinov darsi bo'ldi / O'ylayabti
    PIPELINE_RUS: {89368282, 89368290},          # Пробный урок назначен; Пробный урок состоялся / Думает
}


class F:
    """Lid maydonlari ID'lari."""
    PAID_AMOUNT = 1442951        # To'lagan summa (matn, masalan "180$")
    DEBT_AMOUNT = 1442971        # Qarzdorlik summasi (matn)
    PAY_STATUS = 1442931         # To'lov holati
    PAY_METHOD = 1442973         # To'lov usuli
    TELEGRAM = 1442661           # Telegram username
    GENDER = 1442663             # Jinsi
    AGE = 1442665                # Yoshi
    ADDRESS = 1442667            # Yashash manzili
    JOB = 1442683                # Kasbi
    SOURCE = 1442687             # Istochnik
    COURSE = 1442695             # Qiziqgan kursi
    LEVEL = 1442699              # Hozirgi ingliz tili darajasi
    SALES_MANAGER = 1442837      # Sotuv menejeri
    TRIAL_DATE = 1442841         # Sinov darsi kuni
    TRIAL_STATUS = 1442845       # Sinov darsi holati
    TEACHER = 1442857            # Biriktirilgan o'qituvchi
    START_DATE = 1442859         # Dars boshlanadigan sana
    WEEKDAYS = 1442861           # Hafta kunlari
    LESSON_TIME = 1442867        # Dars vaqti (Tashkent Time)
    END_DATE = 1442869           # Dars tugaydigan sana
    STUDENT_STATUS = 1442881     # O'quvchi statusi
    LESSONS_TOTAL = 1443023      # Umumiy darslar soni
    GROUP_LINK = 1568095         # Guruh linki
    LOSS_REASON = 1442855        # Otkaz sababi


class E:
    """Ro'yxat (select) qiymatlari ID'lari."""
    TRIAL_SCHEDULED = 962467     # Belgilandi
    TRIAL_DONE = 962469          # O'tdi
    TRIAL_MISSED = 962471        # Qatnashmadi
    STUDENT_ACTIVE = 962509      # Aktiv
    PAY_FULL = 962535            # To'liq to'langan
    PAY_PARTIAL = 962537         # Qisman
    PAY_DEBT = 962539            # Qarzdorlik bor


# Lid kartasida birinchi bo'lim nomi (amoCRM'da "*Call-Center*" sarlavhasidan oldingi maydonlar)
FIRST_SECTION_TITLE = "To'lov"

# Ro'yxatlarda (kanban kartochkasi) ko'rsatiladigan qisqa ma'lumot
CARD_BADGE_FIELDS = [F.COURSE, F.SALES_MANAGER, F.TRIAL_DATE]
