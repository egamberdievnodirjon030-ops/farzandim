"""Ruxsatlar (permissions): har bir imkoniyat alohida kalit bilan.

* Har rolning asosiy ruxsatlari o'zgarmaydi — ular shu yerdagi ``roles`` ustunida turadi.
* Rahbar istalgan xodimga rolidan TASHQARI ruxsat qo'shib beradi (``User.extra_perms``) — faqat qo'shimcha,
  rolning o'zidagi huquq olib tashlanmaydi.
* Tekshiruv bitta joyda: ``can(user, "kalit")``. API yo'nalishlari ham shu kalitlarni ko'rsatadi (``allowed``).

Berilmaydigan narsalar: ruxsat berishning o'zi va «boshqa rol sifatida kirish» — ular doim faqat Rahbarda.
Ruxsat orqali (rol orqali emas) xodim boshqaradigan odam rahbar, moliya va dasturchining hisobiga tega olmaydi:
aks holda qo'shimcha ruxsat bilan o'zidan yuqori hisobni egallab olish mumkin bo'lardi (``can_control``).
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Role, User
from .core import REAL_ACTOR, audit

O, F, S, A, T, D, M, E = (Role.OWNER, Role.FINANCE, Role.SALES, Role.ADMIN, Role.TEACHER, Role.DEVELOPER,
                          Role.MARKETING, Role.EXPERT)
OFFICE = (O, F, S, A, D)
MANAGE = (O, F, A)
LEAD = (O, F)
EDIT = (O, F, A, D)
SELL = (O, F, S, A)
TOP_ROLES = (O, F, D)  # hisobini faqat roli bo'yicha haqli odam boshqaradi
GRANTABLE = (F, S, A, T, D, M, E)  # kimga qo'shimcha ruxsat berish mumkin


@dataclass(frozen=True)
class Perm:
    key: str
    title: str
    hint: str = ""
    roles: tuple[str, ...] = ()  # shu rollarda allaqachon bor
    needs: tuple[str, ...] = ()  # bularsiz ishlamaydi — berilganda birga qo'shiladi
    sensitive: bool = False  # pul, baza yoki hisoblarga ta'sir qiladi — ilovada ogohlantirish bilan
    only: tuple[str, ...] = ()  # faqat shu rollar uchun ma'noli (masalan, «faqat o'ziniki» cheklovi borlarga)


_sv = ("students.view",)
_cv = ("courses.view",)
_crm = ("crm.view",)
_staff = ("staff.view",)
_tk = ("tasks.view",)
_la = ("lessons.all",)

# Tartib menyudagidek: Ta'lim → Jamoa → CRM → Moliya → Tizim
CATALOG: list[tuple[str, str, list[Perm]]] = [
    ("students", "O'quvchilar", [
        Perm("students.view", "O'quvchilar ro'yxati va kartasi", "Holati, darslari, qarzi. O'qituvchi ham hamma o'quvchini ko'radi", OFFICE),
        Perm("leads.all", "Boshqa menejerlarning lid va o'quvchilari", "Bo'lmasa sotuv menejeri faqat o'zinikini ko'radi", (O, F, A, D), only=(S,)),
        Perm("students.contacts", "Telefon va Telegram raqamini ko'rish", "O'quvchi kartasi va ro'yxatida", SELL, _sv),
        Perm("students.add", "O'quvchi qo'shish", "Bitta o'quvchini qo'lda kiritish", MANAGE, _sv),
        Perm("students.import", "O'quvchilarni jadvaldan ko'chirish", "Bir vaqtda ko'p o'quvchi, to'lov va o'qituvchi yaratadi", MANAGE, sensitive=True),
        Perm("students.edit", "O'quvchi ma'lumotini tahrirlash", "Ism, telefon, maqsad, daraja, manba", (O, A, S), _sv),
        Perm("students.course", "Kursi va vaqt zonasini o'zgartirish", "O'qiyotgan o'quvchining narxi ham kursga qarab o'zgaradi", (O, A), ("students.view", "students.edit")),
        Perm("students.level", "Darajasini belgilash", "A1–C2. O'qituvchi o'z o'quvchilariga belgilaydi", (O, A, T), _sv),
        Perm("students.teacher", "O'qituvchi biriktirish", "Hali o'qituvchisi yo'q o'quvchiga", MANAGE, _sv),
        Perm("students.teacher_change", "O'qituvchisini almashtirish", "Kelgusi darslari ham yangi o'qituvchiga o'tadi", LEAD, ("students.view", "students.teacher")),
        Perm("students.status", "«Rozi bo'ldi», «Yo'qotildi», qaytarish", "Sinovdan keyingi qaror va lidni yopish", SELL, _sv),
        Perm("students.invite", "Botga kirish havolasini berish", "Yangi havola eski Telegram akkauntni uzadi", OFFICE, _sv),
        Perm("students.unlink", "O'quvchini botdan uzish", "", (O, A, D), _sv),
        Perm("students.freeze", "Freeze so'rovini hal qilish", "So'rovlar «Vazifalar»da chiqadi", MANAGE, _tk),
        Perm("tickets.answer", "Murojaatlarga javob berish", "O'quvchi yozgan savol «Vazifalar»da chiqadi", OFFICE, _tk),
        Perm("students.result", "O'qituvchiga natija bonusi yozish", "", LEAD, _sv, True),
        Perm("students.installment_request", "Bo'lib to'lashni so'rash", "So'rov rahbarga boradi", SELL, _sv),
        Perm("students.installment", "Bo'lib to'lashga ruxsat berish", "So'rovsiz, o'zi ochadi", (O,), _sv, True),
        Perm("students.discount", "Shaxsiy chegirma berish", "Umumiy qoidadagi eng yuqori foizgacha", (O,), _sv, True),
        Perm("students.deactivate", "O'quvchini o'chirish va qaytarish", "Kelgusi darslari bekor bo'ladi", LEAD, _sv, True),
    ]),
    ("lessons", "Darslar", [
        Perm("lessons.all", "Hamma o'qituvchining dars jadvali", "Kalendar: kun va hafta", (O, A)),
        Perm("lessons.manage", "Darsni boshlash, yakunlash, bekor qilish", "Kelmagan o'quvchi yoki o'qituvchini belgilash ham", (O, A), ("lessons.all",)),
        Perm("lessons.verify", "O'tgan darslarni tekshirish", "Tasdiqlangan dars o'qituvchi oyligiga yoziladi", (O, A)),
        Perm("lessons.schedule", "Jadval tuzish va ko'chirish so'rovlari", "", (O, A), _sv),
        Perm("lessons.substitute", "O'rinbosar o'qituvchi qo'yish", "", MANAGE, _la),
        Perm("lessons.availability", "O'qituvchining bo'sh vaqtini tasdiqlash", "", MANAGE),
        Perm("lessons.join", "Video darsga kuzatuvchi bo'lib kirish", "", MANAGE, _la),
        Perm("lessons.recordings", "Dars yozuvlarini ko'rish", "Hamma o'qituvchining darslari", MANAGE, _la),
        Perm("lessons.rec_share", "Yozuvni o'quvchiga ochish", "", MANAGE, ("lessons.all", "lessons.recordings")),
    ]),
    ("courses", "Kurslar va materiallar", [
        Perm("courses.view", "Kurslarni ko'rish", "Darslar, bloklar va amaliyot (o'zgartirmasdan)", EDIT + (T,)),
        Perm("courses.edit", "Hamma kursning darslarini tahrirlash", "Dars, blok, video, amaliyot. Ekspertda bo'lmasa — faqat o'z kurslari", EDIT, _cv + ("library.view", "library.add")),
        Perm("courses.manage", "Kurs ochish, sozlash va o'chirish", "", EDIT, ("courses.edit",), True),
        Perm("courses.enroll", "Kursga o'quvchi qo'shish, guruhlar", "", EDIT, _cv),
        Perm("courses.experts", "Kurs ekspertini biriktirish", "", EDIT, _cv + _staff),
        Perm("courses.import", "Kurslarni fayldan ko'chirish (Exode)", "", EDIT, _cv + ("courses.manage",)),
        Perm("courses.review", "Amaliyotni tekshirish va baho qo'yish", "", EDIT + (T,), _cv),
        Perm("courses.review_all", "Hamma o'quvchining amaliyoti va statistikasi", "Bo'lmasa o'qituvchi faqat o'z o'quvchilarinikini ko'radi", EDIT, ("courses.review", "courses.view"), only=(T,)),
        Perm("courses.stats", "Kurs statistikasi va reyting", "", EDIT + (T,), _cv),
        Perm("library.view", "Kutubxonani ko'rish", "", EDIT + (T, E)),
        Perm("library.add", "Kutubxonaga fayl qo'shish", "", EDIT + (E,), ("library.view",)),
        Perm("library.manage", "Kutubxona faylini o'zgartirish va o'chirish", "O'quvchilarga ochish ham", EDIT, ("library.view", "library.add")),
        Perm("materials.view", "O'quvchilarga berilgan materiallar", "Hamma o'qituvchiniki", MANAGE, _cv),
        Perm("exercises.view", "Mashqlar va topshirilgan ishlar", "Hamma o'qituvchiniki", EDIT, _cv),
        Perm("materials.add", "Material yuklash", "", (O, A, T), ("materials.view",)),
        Perm("exercises.edit", "Mashq tuzish va tekshirish", "", (O, A, T), ("exercises.view",)),
        Perm("materials.manage", "Boshqalarning materiali va mashqini o'zgartirish", "O'chirish ham", (O, A), ("materials.view", "exercises.view", "materials.add", "exercises.edit")),
        Perm("materials.anytime", "Materiallarni darsdan tashqari ham ochish", "Bo'lmasa o'qituvchida faqat dars vaqtida ochiladi", (O, F, S, A, D, M, E), only=(T,)),
        Perm("protect.journal", "Materiallar himoyasi jurnali", "Kim, qachon, nimani ko'rgani", EDIT),
        Perm("materials.download", "Materiallarni yuklab olish", "Hozir faqat rahbarda. Yuklab olingan fayl nazoratdan chiqadi", (O,), sensitive=True),
    ]),
    ("team", "Jamoa", [
        Perm("tasks.view", "Vazifalar", "O'ziga va roliga berilgan vazifalar", OFFICE + (T,)),
        Perm("tasks.create", "Vazifa berish", "", SELL, ("tasks.view",)),
        Perm("tasks.all", "Hamma xodimning vazifalari", "Ko'rish va yopish", (O, F, D), ("tasks.view",)),
        Perm("staff.view", "Xodimlar ro'yxati", "Kontaktlari va ish vaqti bilan", OFFICE),
        Perm("teachers.edit", "O'qituvchi ma'lumotini tahrirlash", "Ism, telefon", (O, A, S), _staff),
        Perm("teachers.invite", "O'qituvchiga kirish havolasini berish", "Yangi havola eski Telegram akkauntni uzadi", OFFICE, _staff),
        Perm("teachers.unlink", "O'qituvchini botdan uzish", "", (O, A, D), _staff),
        Perm("staff.maxday", "O'qituvchining kunlik dars chegarasi", "", LEAD, _staff),
        Perm("staff.zoom", "Zoom havolasi va vaqt zonasi", "", (O, A), _staff),
        Perm("staff.shift", "Ish smenasi", "", (O, F, D), _staff),
        Perm("staff.target", "Sotuv maqsadini qo'yish", "", (O,), _staff),
        Perm("staff.profile_edit", "Xodim profilini to'ldirish", "", (O, A), _staff),
        Perm("staff.docs", "Xodim hujjatlarini ko'rish", "Pasport, shartnoma va boshqa fayllar", MANAGE, _staff, True),
        Perm("staff.edit", "Boshqa xodimlar ma'lumotini tahrirlash", "Sotuv, administrator, targetolog, ekspert", (O,), _staff, True),
        Perm("staff.invite", "Yangi xodim qo'shish", "Rahbar, moliya va dasturchini faqat rahbar qo'shadi", (O, D), _staff, True),
        Perm("staff.access", "Xodimga yangi havola berish, botdan uzish", "Havola kimda bo'lsa — hisobga o'sha kiradi", (O, D), _staff, True),
        Perm("staff.deactivate", "Xodimni o'chirish va qaytarish", "", (O,), _staff, True),
        Perm("winback.edit", "Qaytarish xabarlarini yozish", "Ketgan o'quvchilarga boradigan matn", MANAGE),
        Perm("winback.approve", "Qaytarish xabarlarini tasdiqlash", "", LEAD, ("winback.edit",)),
        Perm("complaints", "Shikoyatlar", "Ko'rish va yopish", LEAD),
        Perm("convos", "Yozishmalarni o'qish", "O'quvchi, o'qituvchi va administrator suhbati", LEAD, sensitive=True),
    ]),
    ("crm", "CRM va qo'ng'iroqlar", [
        Perm("crm.view", "Voronka va lid kartasi", "Lidning telefoni ham ko'rinadi", OFFICE),
        Perm("crm.create", "Lid qo'shish", "", OFFICE, _crm),
        Perm("crm.edit", "Lidni tahrirlash", "Maydonlar, izoh, vazifa, platformaga ulash", OFFICE, _crm),
        Perm("crm.move", "Bosqichini o'zgartirish, qabul qilish", "Saralanmagan lidni qabul qilish yoki rad etish ham", OFFICE, _crm),
        Perm("crm.chats", "Chatlar: o'qish va javob yozish", "Telegram, Instagram, Messenger", OFFICE, _crm),
        Perm("crm.contacts", "Kontaktlar", "", OFFICE, _crm),
        Perm("sales.attempt", "Aloqa natijasini yozish", "Gaplashildi, ko'tarmadi, keyinroq", SELL, _crm),
        Perm("sales.trial", "Sinov darsiga yozish", "", SELL, _crm),
        Perm("sales.enroll", "To'lovga o'tkazish", "O'quvchiga botda to'lov taklifi boradi", SELL, _crm),
        Perm("leads.transfer", "Lidni boshqa menejerga topshirish", "Bosqichini orqaga qaytarish ham", LEAD, _crm),
        Perm("crm.hr", "O'qituvchi nomzodlari voronkasi", "", (O, F, A, D), _crm),
        Perm("crm.delete", "Lidni o'chirish", "", (O, F, D), _crm, True),
        Perm("crm.report", "Sotuv hisoboti", "", OFFICE + (M,)),
        Perm("crm.settings", "CRM sozlamalari", "Voronka, bosqich, maydon va ulanishlar", (O, F, D), _crm, True),
        Perm("calls.view", "Qo'ng'iroqlar va suhbat tahlili", "Yozuv, AI bahosi, bog'lanish darajasi. Sotuv menejeri faqat o'zinikini ko'radi", (O, F, S, D)),
        Perm("calls.use", "Paneldan qo'ng'iroq qilish", "IP telefon oynasi", SELL),
        Perm("calls.map", "Telefon raqamini xodimga biriktirish", "", LEAD, ("settings.view", "calls.settings")),
        Perm("calls.settings", "IP telefoniya sozlamalari", "Ulanish holati va tekshirish", (O, F, D), ("settings.view",)),
    ]),
    ("marketing", "Marketing", [
        Perm("marketing.view", "Marketing statistikasi", "Manbalar, reklama havolalari, bot voronkasi", (O, F, D, M)),
        Perm("marketing.ads", "Reklama kabineti (Meta)", "Balans, xarajat, kampaniyalar", (O, F, D, M)),
        Perm("marketing.feeds", "Lid manbalarini ulash", "Google jadval, reklama havolasi, bot anketasi", (O, F, M), ("marketing.view",)),
        Perm("marketing.spend", "Reklama xarajati va ROAS", "Xarajat kiritish va o'chirish", (O, F, M)),
    ]),
    ("money", "Moliya", [
        Perm("payments.view", "To'lovlar ro'yxati", "Tasdiq kutayotgan to'lovlar va cheklar", OFFICE),
        Perm("payments.confirm", "To'lovni tasdiqlash va rad etish", "", SELL, ("payments.view",), True),
        Perm("payments.all", "Hamma to'lovlar (faqat birinchisi emas)", "Bo'lmasa sotuv menejeri faqat birinchi to'lovni ko'radi", (O, F, A, D), ("payments.view",), only=(S,)),
        Perm("payments.audit", "To'lovlarni qayta tekshirish (audit)", "", (O,), ("payments.view",), True),
        Perm("finance.view", "Moliya: tushum va xarajat", "Bosh sahifada pul ko'rsatkichlari ham chiqadi", LEAD, sensitive=True),
        Perm("payroll.view", "Oyliklarni ko'rish", "Hamma xodimning oyligi", LEAD, sensitive=True),
        Perm("payroll.manage", "Oylikni yopish, tasdiqlash, to'landi deyish", "", (F,), ("payroll.view",), True),
        Perm("analytics.ltv", "LTV hisoboti", "O'quvchi qancha pul olib keladi", LEAD),
        Perm("settings.fx", "Dollar kursini kiritish", "", MANAGE, ("settings.view",)),
    ]),
    ("system", "Tizim", [
        Perm("dashboard.view", "Bosh sahifa", "Ko'rsatkichlar boshqa ruxsatlariga qarab to'ladi", OFFICE),
        Perm("dashboard.school", "Bosh sahifada o'quv bo'limi sonlari", "Faol o'quvchi, davomat, qarzdor, xavf", (O, F, A, D), ("dashboard.view",)),
        Perm("exec.view", "Rahbar dashboardi", "Sotuv, Marketing, KPI, Moliya va Ta'lim — hamma pul va oyliklar bilan", (O,), sensitive=True),
        Perm("exec.edit", "Dashboardda reja va KPI shartini kiritish", "", (O,), ("exec.view",), True),
        Perm("report.view", "Kunlik hisobot", "", (O, F, D)),
        Perm("texts.edit", "Bot xabarlari matnini o'zgartirish", "Rahbar tasdiqlagach kuchga kiradi", LEAD),
        Perm("texts.approve", "Matnlarni tasdiqlash", "Narx va chegirma matnlari ham, o'zgartirsa darhol kuchga kiradi", (O,), ("texts.edit",), True),
        Perm("settings.view", "Sozlamalarni ko'rish", "", OFFICE),
        Perm("settings.courses", "Yangi kurs qo'shish, katalog matni", "", (O,), ("settings.view",)),
        Perm("settings.price", "Kurs narxini o'zgartirish", "", (O,), ("settings.view",), True),
        Perm("settings.policy", "Umumiy qoidalarni o'zgartirish", "Chegirma, muddat, oylik va himoya qoidalari", (O,), ("settings.view",), True),
        Perm("settings.health", "Server holati", "", (O, D), ("settings.view",)),
        Perm("export", "Bazani Excel'ga yuklab olish", "Hozir faqat rahbarda. O'quvchilar ro'yxati telefonlari bilan", (O,), ("settings.view",), True),
    ]),
]
PERMS: dict[str, Perm] = {p.key: p for _, _, items in CATALOG for p in items}


# ================================================================ tekshiruv
def is_base(role: str, key: str) -> bool:
    """Bu ruxsat rolning o'zida bormi."""
    return role in PERMS[key].roles


def extras(user: User | None) -> list[str]:
    """Rahbar qo'shib bergan ruxsatlar (rolida allaqachon bori va eskirgan kalitlar hisobga olinmaydi)."""
    if user is None or user.role not in GRANTABLE:
        return []
    raw = getattr(user, "extra_perms", None)
    if not isinstance(raw, list):
        return []
    return [k for k in raw if k in PERMS and not is_base(user.role, k)]


def _has(user: User, key: str) -> bool:
    return is_base(user.role, key) or key in extras(user)


def can(user: User | None, key: str) -> bool:
    if user is None or not _has(user, key):
        return False
    # Umida administrator o'rnida ishlayotganda: administratorga alohida berilgan nozik ruxsat unga o'tib ketmaydi
    real = REAL_ACTOR.get()
    if real is not None and real.id != user.id and real.role != O and PERMS[key].sensitive and not is_base(user.role, key):
        return _has(real, key)
    return True


def granted(user: User | None, key: str) -> bool:
    """Aynan qo'shimcha ruxsat orqali bormi (rolida yo'q edi)."""
    return user is not None and not is_base(user.role, key) and can(user, key)


def allowed(user: User, spec: str | Iterable[str]) -> bool:
    """Yo'nalish sharti: rol nomi yoki ruxsat kaliti (yoki ularning istalgan biri)."""
    for x in (spec,) if isinstance(spec, str) else spec:
        if can(user, x) if x in PERMS else user.role == x:
            return True
    return False


def effective(user: User) -> list[str]:
    return [k for k in PERMS if can(user, k)]


# ---------------------------------------------------------------- «faqat o'ziniki» cheklovlari
# Ruxsat qo'shib berilgan ishning so'rovlari «Vazifalar»da shu xodimga ham chiqadi (rol bo'yicha emas, qo'shimcha berilganda)
TASK_KINDS: dict[str, tuple[str, ...]] = {
    "students.freeze": ("freeze",), "tickets.answer": ("ticket",), "payments.confirm": ("payment_confirm",),
    "students.installment": ("installment_request",), "lessons.schedule": ("schedule", "reschedule", "makeup"),
    "lessons.substitute": ("substitute",), "lessons.availability": ("availability",), "lessons.rec_share": ("rec_share",),
}


def task_kinds(user: User) -> tuple[str, ...]:
    return tuple(k for key, kinds in TASK_KINDS.items() if granted(user, key) for k in kinds)


def own_leads(user: User | None) -> bool:
    """Sotuv menejeri faqat o'z lid va o'quvchilarini ko'radi (alohida ruxsat berilmagan bo'lsa)."""
    return user is not None and user.role == S and not can(user, "leads.all")


def first_payments(user: User) -> bool:
    return user.role == S and not can(user, "payments.all")


def own_reviews(user: User) -> bool:
    return user.role == T and not can(user, "courses.review_all")


def can_control(actor: User, target: User, key: str) -> bool:
    """Hisobni boshqarish (havola, uzish, o'chirish, tahrirlash): ruxsat rolidan kelgan bo'lsa — avvalgidek;
    qo'shimcha berilgan bo'lsa — rahbar/moliya/dasturchiga va o'zida yo'q ruxsati bor odamga tegib bo'lmaydi."""
    if not can(actor, key):
        return False
    if is_base(actor.role, key):
        return True
    return target.role not in TOP_ROLES and all(can(actor, k) for k in extras(target))


# ================================================================ rahbar: ko'rish va berish
def with_needs(keys: Iterable[str]) -> set[str]:
    """Ruxsat ishlashi uchun kerak bo'lganlari bilan birga."""
    out: set[str] = set()
    todo = [k for k in keys if k in PERMS]
    while todo:
        k = todo.pop()
        if k not in out:
            out.add(k)
            todo.extend(PERMS[k].needs)
    return out


def view(person: User) -> dict:
    """Rahbar uchun ro'yxat: qaysi ruxsat rolida bor, qaysi biri qo'shib berilgan."""
    have = set(extras(person))
    groups = []
    for gid, name, items in CATALOG:
        rows = [{"key": p.key, "title": p.title, "hint": p.hint, "base": is_base(person.role, p.key), "on": p.key in have,
                 "sensitive": p.sensitive, "needs": [n for n in p.needs if not is_base(person.role, n)]}
                for p in items if not p.only or person.role in p.only or is_base(person.role, p.key)]
        rows = [r for r in rows if not (r["base"] and PERMS[r["key"]].only)]  # cheklov yo'q rolda «hammasini ko'radi» ortiqcha
        groups.append({"id": gid, "name": name, "items": rows})
    return {"groups": groups, "extra": sorted(have, key=list(PERMS).index)}


async def set_extras(session: AsyncSession, actor: User, person: User, keys: Iterable[str]) -> dict:
    """Qo'shimcha ruxsatlarni to'liq yangilaydi. Faqat Rahbar."""
    if actor.role != O:
        raise PermissionError("Ruxsatlarni faqat rahbar beradi")
    if person.role not in GRANTABLE:
        raise ValueError("Bu odamga qo'shimcha ruxsat berilmaydi")
    want = {str(k) for k in keys}
    if unknown := want - set(PERMS):
        raise ValueError("Noma'lum ruxsat: " + ", ".join(sorted(unknown))[:200])
    before = set(extras(person))
    after = {k for k in with_needs(want) if not is_base(person.role, k)
             and (not PERMS[k].only or person.role in PERMS[k].only)}
    person.extra_perms = [k for k in PERMS if k in after] or None  # JSON ustun: yangi ro'yxat, joyida o'zgartirilmaydi
    added, removed = sorted(after - before), sorted(before - after)
    if added or removed:
        await audit(session, actor, "user.perms", "user", person.id, {"added": added, "removed": removed})
    return {"added": added, "removed": removed, "extra": extras(person)}
