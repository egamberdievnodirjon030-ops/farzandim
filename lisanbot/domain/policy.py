"""Biznes siyosatlari: hammasi bir joyda, standart qiymatlari bilan.

Qiymatlar bazadagi ``settings`` jadvalida saqlanadi; Axmadali ``/settings`` orqali
o'zgartiradi. Kod hech qayerda raqamni "qattiq" yozmaydi — shu yerdan oladi.

``# SPEC`` — v1.1 hujjatdagi qaror o'zgarishsiz.
``# FIX``  — hujjatdagi kamchilik tuzatilgan (sababi REVIEW.md da). Spetsifikatsiyadagi
            variantga qaytish uchun qiymatni o'zgartirish kifoya.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any


@dataclass
class Policy:
    # ---- Narxlar (sent) ---------------------------------------------------
    weeks_per_package: int = 4  # SPEC: oy = 4 hafta (28 kun)
    lesson_minutes: int = 60  # SPEC: 1 dars = 1 soat

    # ---- Chegirmalar (foiz) -----------------------------------------------
    first_payment_discount_pct: int = 10  # SPEC
    first_payment_window_min: int = 60  # SPEC: sinov "Tugadi" dan keyin 1 soat
    # SPEC: 1–3 oy 5%, 4–6 oy 10%, 7+ 15%. [dan_oy, gacha_oy (None=cheksiz), foiz]
    loyalty_tiers: list[list[Any]] = field(
        default_factory=lambda: [[1, 3, 5], [4, 6, 10], [7, None, 15]]
    )
    prepay_discounts: dict[str, int] = field(default_factory=lambda: {"2": 15, "3": 20})  # SPEC
    # FIX: chegirmalar qo'shilmaydi (stack emas) — eng kattasi olinadi va shu chegaradan oshmaydi.
    max_discount_pct: int = 25  # Axmadali: umumiy chegara 25%
    referral_pct: int = 10  # [TAXMIN] tavsiya bilan kelgan o'quvchining birinchi to'loviga qo'shimcha chegirma
    referral_max_pct: int = 30  # 3 oylik to'lov + referral birga — 30% gacha

    # ---- To'lov muddati ----------------------------------------------------
    payment_reminder_days: list[int] = field(default_factory=lambda: [3, 1])  # SPEC
    admin_payment_notice_days: int = 7  # administratorga to'lov muddatidan 7 kun oldin xabar (Nozima hujjati)
    grace_days: int = 3  # SPEC: muddat o'tgach 3 kun, 4-kuni to'xtatiladi
    # FIX: grace paytida qarzga o'tiladigan darslar soni cheklangan (0 = umuman yo'q)
    max_credit_lessons: int = 1
    installment_max_parts: int = 2  # SPEC
    installment_close_days: int = 7  # SPEC (istisno 14 — egasi qo'lda)

    # ---- Freeze ------------------------------------------------------------
    freeze_max_days: int = 30  # SPEC
    freeze_max_per_year: int = 3  # SPEC (oxirgi 365 kun ichida)

    # ---- Ko'chirish ----------------------------------------------------------
    student_reschedule_min_hours: int = 6  # SPEC
    student_reschedules_per_package: int = 3  # SPEC ("oyiga" = 1 to'lov paketi)
    teacher_reschedule_min_hours: int = 12  # SPEC
    # FIX: 12 soatdan kech bekor qilsa (spec da yo'q edi)
    teacher_late_cancel_fine_cents: int = 200
    makeup_within_hours: int = 24  # SPEC

    # ---- Dars nazorati -----------------------------------------------------
    late_grace_min: int = 3  # FIX: "kechikish" ta'rifi yo'q edi — 3 daqiqadan keyin kechikish
    late_fine_cents: int = 100  # SPEC: $1
    no_show_wait_min: int = 15  # SPEC: o'qituvchi 15 daqiqa kutadi
    teacher_no_show_after_min: int = 10  # FIX: o'quvchi "O'qituvchi kelmadi" bosa oladi
    teacher_no_show_fine_cents: int = 400  # FIX: spec da o'qituvchi kelmasa holati yo'q edi
    min_lesson_minutes: int = 50  # FIX: "Tugadi" juda erta bosilsa tekshiruvga
    # FIX: o'quvchi sababsiz kelmasa: "first_free" = paketda 1-marta bepul qayta dars,
    # keyingilari kuyadi; "makeup" = spec (har doim qayta dars); "burn" = doim kuyadi.
    student_no_show_policy: str = "first_free"
    # FIX: dars kuysa o'qituvchiga stavkaning necha foizi (u 15 daqiqa kutgan)
    no_show_teacher_pay_pct: int = 50

    # ---- O'qituvchi oyligi (sent) -----------------------------------------
    teacher_rate_first_student_cents: int = 300  # SPEC
    teacher_rate_cents: int = 400  # SPEC
    # FIX: "first_student" = spec (birinchi o'quvchi doim $3);
    # "probation" = dastlabki N ta dars $3, keyin hammasi $4 (tavsiya).
    teacher_rate_mode: str = "first_student"
    probation_lessons: int = 24
    renewal_bonus_cents: int = 250  # SPEC: har yangilangan to'lov uchun
    result_bonus_cents: int = 1000  # SPEC: qo'lda
    payout_day: int = 10  # SPEC: keyingi oyning 10-sanasi

    # ---- Sotuv / administrator ---------------------------------------------
    sales_bonus_cents: int = 500  # SPEC: bir marta
    sales_followup_hours: list[int] = field(default_factory=lambda: [24, 72, 168])  # 24 soat, 72 soat, 7 kun
    # Sotuv muddatlari (daqiqa): buzilsa Axmadali va Umidaga xabar
    sla_lead_take_min: int = 15  # yangi lidni olish
    sla_contact_min: int = 30  # aloqa o'rnatish (olingandan keyin)
    sla_trial_assign_min: int = 60  # gaplashilgach sinov uchun o'qituvchi tanlash
    sla_trial_payment_min: int = 60  # sinovdan keyin to'lov
    lead_sources: list[str] = field(default_factory=lambda: [
        "Instagram", "Facebook", "Telegram", "YouTube", "Google", "Tavsiya", "Boshqa"])
    teacher_max_lessons_day: int = 8  # o'qituvchining kunlik maksimum darsi (Umida o'zgartiradi, alohida ham)
    ltv_target_cents: int = 0  # LTV maqsadi: 0 — hali belgilanmagan (bot 2–3 oy o'lchaydi)
    sales_discount_warning_min: int = 10  # SPEC
    admin_fixed_cents: int = 10000  # SPEC: 100 coin (vazifalar bo'yicha)
    retention_bonus_cents: int = 5000  # SPEC
    retention_threshold_pct: int = 85  # SPEC

    # ---- Moliya (cho'ntaklar) ----------------------------------------------
    marketing_pct: int = 20  # SPEC
    system_pct: int = 5  # SPEC
    # FIX: Stripe komissiyasi hisobga olinmagan edi (2.9% + 30c, xalqaro karta +1.5%)
    stripe_fee_pct_x100: int = 440  # 4.40% (xalqaro karta bilan, ehtiyot uchun)
    stripe_fee_fixed_cents: int = 30

    # ---- Feedback va xavf --------------------------------------------------
    feedback_first_after_lessons: int = 3  # SPEC
    # FIX: bitta feedback kam — har N darsda takror (0 = o'chiq)
    feedback_every_lessons: int = 8
    red_feedback_max: int = 3  # SPEC: 3 va past = qizil
    yellow_feedback: int = 4  # SPEC

    # ---- Kontaktlar ---------------------------------------------------------
    # FIX: "pass" = spec (xabar o'tadi + qizil xabar); "mask" = kontakt yashiriladi + qizil xabar
    contact_policy: str = "mask"
    contact_allowlist: list[str] = field(default_factory=lambda: ["@lisanacademy"])

    # ---- Ish kuni va SLA ----------------------------------------------------
    workday_start: str = "16:00"  # SPEC
    report_time: str = "09:00"  # SPEC
    day_end_tasks_before_min: int = 20  # SPEC: kun tugashidan 20 daqiqa oldin
    # Daqiqalar: guruh -> SLA
    sla_minutes: dict[str, int] = field(
        default_factory=lambda: {
            "A": 5, "B": 15, "C": 180, "D_yellow": 120, "D_red": 15,
            "D_reschedule": 120, "D_makeup": 24 * 60, "E": 0,
        }
    )
    # Vazifa og'irliklari (administrator KPI)
    task_weights: dict[str, int] = field(
        default_factory=lambda: {"A": 2, "B": 2, "C": 1, "D": 3, "E": 1, "payment": 3}
    )

    # ---- Sinov darsi AI --------------------------------------------------
    # 8 bosqich matni hujjatda yo'q — Nodir shu yerga haqiqiy shablonni yozadi.
    trial_template_steps: list[str] = field(
        default_factory=lambda: [
            "1. Salomlashish va tanishuv",
            "2. O'quvchining maqsadini aniqlash",
            "3. Darajani tekshirish (speaking)",
            "4. Kichik mini-dars",
            "5. Natija va kamchiliklarni aytish",
            "6. Kurs dasturini tushuntirish",
            "7. Narx va chegirmani aytish",
            "8. Keyingi qadam (to'lov) ga taklif",
        ]
    )

    # ---- To'lov rekvizitlari (o'quvchiga ko'rsatiladi) -----------------------
    zelle_details: str = "Zelle: (kiritilmagan — panel → Sozlamalar)"
    uzs_details: str = "Karta (so'm): (kiritilmagan — panel → Sozlamalar)"
    uzs_round_to: int = 1000

    # ---- Video dars (ilova ichida) ---------------------------------------------
    video_platform: str = "app"  # app — ilova ichidagi video xona | zoom — eski tartib (o'qituvchi Zoom havolasi)
    video_auto_record: bool = True  # dars boshlanganda yozuv o'zi yoqiladi (tekshiruv uchun)
    video_waiting_room: bool = False  # o'quvchi o'qituvchi qabul qilguncha kutish zalida turadi
    video_join_before_min: int = 15  # darsga necha daqiqa oldin kirish mumkin
    video_keep_days: int = 90  # dars yozuvi necha kun saqlanadi (0 — muddatsiz), eskisi o'chiriladi

    # ---- Materiallar himoyasi ------------------------------------------------------
    # O'qituvchi (o'zi yuklamagan material) va o'quvchi: faqat ko'radi — yuklab olish, nusxalash, chop etish yo'q,
    # ekranda ism va ID belgisi (suv belgisi), botda — himoyalangan xabar; ko'rishlar jurnalga yoziladi
    protect_materials: bool = True
    # O'qituvchi kurs va kutubxona materiallarini faqat dars vaqtida (darsdan 20 daqiqa oldin va dars davomida) ochadi
    teacher_materials_lesson_only: bool = True

    # ---- Xodim profili ---------------------------------------------------------------
    # Profil (majburiy maydonlar) to'liq bo'lmaguncha o'qituvchiga yangi o'quvchi va sinov darsi biriktirilmaydi
    teacher_profile_required: bool = True

    # ---- Botda sinov darsiga o'zi yozilish -------------------------------------------
    bot_self_booking: bool = True  # /start → til → raqam → kurs → daraja → shtat → vaqt (menejersiz)
    trial_minutes: int = 30  # sinov darsi davomiyligi
    trial_gap_min: int = 10  # darslar orasidagi tanaffus
    trial_min_lead_hours: int = 3  # eng erta: hozirdan necha soat keyin
    trial_max_days: int = 3  # eng kech: necha kun oldinga
    trial_local_from: int = 7  # o'quvchi vaqti bilan — dan (soat)
    trial_local_to: int = 22  # o'quvchi vaqti bilan — gacha (soat; dars shu vaqtgacha tugaydi)

    # ---- O'quvchi darslarini o'zi belgilaydi (ilovada, menejersiz) ---------------------
    # Haftalik jadvalni o'qituvchining bo'sh vaqtidan o'zi tanlaydi va darsni o'zi ko'chiradi (darhol, so'rovsiz)
    student_self_schedule: bool = True
    self_move_days: int = 7  # darsni necha kun oldinga ko'chirish mumkin
    schedule_pick_hours: int = 24  # to'lovdan keyin jadval tanlanmasa — shuncha soatdan keyin administratorga vazifa
    lesson_local_from: int = 6  # o'quvchi vaqti bilan — dan (soat)
    lesson_local_to: int = 23  # o'quvchi vaqti bilan — gacha (soat; dars shu vaqtgacha tugaydi)

    @classmethod
    def from_overrides(cls, overrides: dict[str, Any]) -> "Policy":
        p = cls()
        names = {f.name for f in fields(cls)}
        for k, v in overrides.items():
            if k in names:
                setattr(p, k, v)
        return p

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


POLICY_DESCRIPTIONS: dict[str, str] = {
    "referral_pct": "Tavsiya (referral) chegirmasi — birinchi to'lovga (%)",
    "referral_max_pct": "Referral bilan umumiy chegirma chegarasi (%)",
    "sla_lead_take_min": "Yangi lidni olish muddati (daqiqa)",
    "sla_contact_min": "Lid bilan aloqa o'rnatish muddati (daqiqa)",
    "sla_trial_assign_min": "Sinov uchun o'qituvchi tanlash muddati (daqiqa)",
    "sla_trial_payment_min": "Sinovdan keyin to'lov muddati (daqiqa)",
    "lead_sources": "Lid manbalari (reklama kanallari)",
    "teacher_max_lessons_day": "O'qituvchining kunlik maksimum darsi",
    "admin_payment_notice_days": "To'lov muddatidan necha kun oldin administratorga xabar",
    "ltv_target_cents": "LTV maqsadi (sentda, 0 — belgilanmagan)",
    "video_platform": "Dars qayerda: app — ilova ichidagi video, zoom — Zoom havolasi",
    "video_auto_record": "Video darsni avtomatik yozib olish (tekshiruv uchun)",
    "video_waiting_room": "Kutish zali: o'quvchini o'qituvchi qabul qiladi",
    "video_join_before_min": "Video darsga necha daqiqa oldin kirish mumkin",
    "video_keep_days": "Dars yozuvlarini necha kun saqlash (0 — muddatsiz; eskisi o'chiriladi)",
    "protect_materials": "Materiallar himoyasi: yuklab olish faqat Rahbarda, qolganlar faqat ko'radi (ekranda ism-ID belgisi)",
    "teacher_materials_lesson_only": "O'qituvchi kurs va kutubxona materiallarini faqat dars vaqtida ochadi",
    "teacher_profile_required": "O'qituvchi profili to'liq bo'lmaguncha unga o'quvchi va sinov darsi biriktirilmaydi",
    "bot_self_booking": "Botda o'quvchi sinov darsiga o'zi yoziladi (til, kurs, daraja, shtat, vaqt)",
    "trial_minutes": "Sinov darsi davomiyligi (daqiqa)",
    "trial_gap_min": "Darslar orasidagi tanaffus (daqiqa)",
    "trial_min_lead_hours": "Sinov darsi eng erta — hozirdan necha soat keyin",
    "trial_max_days": "Sinov darsi eng kech — necha kun oldinga",
    "trial_local_from": "Sinov vaqti o'quvchi vaqti bilan — soat nechadan",
    "trial_local_to": "Sinov vaqti o'quvchi vaqti bilan — soat nechagacha",
    "student_self_schedule": "O'quvchi haftalik jadvalini o'zi tanlaydi va darsni o'zi ko'chiradi (menejersiz)",
    "self_move_days": "O'quvchi darsni necha kun oldinga ko'chira oladi",
    "schedule_pick_hours": "To'lovdan keyin jadval tanlanmasa — necha soatdan keyin administratorga vazifa",
    "lesson_local_from": "Darslar o'quvchi vaqti bilan — soat nechadan",
    "lesson_local_to": "Darslar o'quvchi vaqti bilan — soat nechagacha",
    "first_payment_discount_pct": "Birinchi to'lov chegirmasi (%)",
    "first_payment_window_min": "Birinchi to'lov chegirma oynasi (daqiqa)",
    "max_discount_pct": "Maksimal umumiy chegirma (%)",
    "grace_days": "To'lov muddatidan keyin kutish (kun)",
    "max_credit_lessons": "Qarzga o'tiladigan maks. dars",
    "late_grace_min": "Kechikish hisoblanadigan chegara (daqiqa)",
    "late_fine_cents": "Kechikish jarimasi (sent)",
    "student_no_show_policy": "O'quvchi kelmasa: first_free | makeup | burn",
    "no_show_teacher_pay_pct": "Dars kuysa o'qituvchiga (%)",
    "teacher_rate_mode": "Stavka rejimi: first_student | probation",
    "contact_policy": "Kontakt: mask | pass",
    "feedback_every_lessons": "Feedback har N darsda (0=o'chiq)",
    "zelle_details": "Zelle rekvizitlari",
    "uzs_details": "So'm karta rekvizitlari",
    "uzs_round_to": "So'mdagi summani yaxlitlash (masalan 1000 — minggacha)",
    "weeks_per_package": "Bir paket necha hafta",
    "lesson_minutes": "Bir dars davomiyligi (daqiqa)",
    "loyalty_tiers": "Sodiqlik chegirmasi: [dan oy, gacha oy, %]",
    "prepay_discounts": "Oldindan to'lov chegirmasi: {oylar soni: %}",
    "payment_reminder_days": "To'lov eslatmasi — muddatdan necha kun oldin",
    "installment_max_parts": "Bo'lib to'lash — eng ko'pi necha qism",
    "installment_close_days": "Bo'lib to'lashni yopish muddati (kun)",
    "freeze_max_days": "Muzlatish — eng ko'pi necha kun",
    "freeze_max_per_year": "Muzlatish — yiliga necha marta",
    "student_reschedule_min_hours": "O'quvchi darsni necha soat oldin ko'chira oladi",
    "student_reschedules_per_package": "O'quvchi bir paketda necha marta ko'chira oladi",
    "teacher_reschedule_min_hours": "O'qituvchi darsni necha soat oldin ko'chira oladi",
    "teacher_late_cancel_fine_cents": "O'qituvchi kech bekor qilsa jarima (sent)",
    "makeup_within_hours": "Qayta dars necha soat ichida belgilanadi",
    "no_show_wait_min": "O'qituvchi o'quvchini necha daqiqa kutadi",
    "teacher_no_show_after_min": "O'qituvchi kelmasa — necha daqiqadan keyin belgilash mumkin",
    "teacher_no_show_fine_cents": "O'qituvchi darsga kelmasa jarima (sent)",
    "min_lesson_minutes": "Darsning eng qisqa davomiyligi (daqiqa) — undan qisqasi tekshiruvga",
    "teacher_rate_first_student_cents": "O'qituvchi stavkasi — birinchi o'quvchi (sent/dars)",
    "teacher_rate_cents": "O'qituvchi stavkasi — oddiy (sent/dars)",
    "probation_lessons": "Sinov muddati — necha dars (probation rejimida)",
    "renewal_bonus_cents": "O'quvchi to'lovni yangilasa o'qituvchiga bonus (sent)",
    "result_bonus_cents": "Natija uchun bonus (sent)",
    "payout_day": "Oylik to'lanadigan kun (keyingi oyning sanasi)",
    "sales_bonus_cents": "Sotuvchiga yangi o'quvchi uchun bonus (sent)",
    "sales_followup_hours": "Lidga qayta qo'ng'iroq — necha soatdan keyin",
    "sales_discount_warning_min": "Chegirma tugashidan necha daqiqa oldin ogohlantirish",
    "admin_fixed_cents": "Administrator — qat'iy qism (sent)",
    "retention_bonus_cents": "O'quvchilarni ushlab qolish bonusi (sent)",
    "retention_threshold_pct": "Ushlab qolish bonusi chegarasi (%)",
    "marketing_pct": "Tushumdan marketingga (%)",
    "system_pct": "Tushumdan tizim xarajatlariga (%)",
    "stripe_fee_pct_x100": "Stripe komissiyasi (foiz × 100, masalan 440 = 4.40%)",
    "stripe_fee_fixed_cents": "Stripe qat'iy komissiyasi (sent)",
    "feedback_first_after_lessons": "Birinchi feedback — necha darsdan keyin",
    "red_feedback_max": "Qizil feedback chegarasi (shu va past)",
    "yellow_feedback": "Sariq feedback bahosi",
    "contact_allowlist": "Yozishmalarda ruxsat etilgan kontaktlar",
    "workday_start": "Ish kuni boshlanishi (Toshkent vaqti)",
    "report_time": "Kunlik hisobot vaqti (Toshkent vaqti)",
    "day_end_tasks_before_min": "Kun tugashidan necha daqiqa oldin vazifalar eslatmasi",
    "sla_minutes": "Vazifa guruhlari muddati (daqiqa)",
    "task_weights": "Vazifa og'irliklari (administrator KPI)",
    "trial_template_steps": "Sinov darsi bosqichlari",
}
