"""CRM bo'limi — o'zimizning voronka (amoCRM o'rniga; u bilan hech qanday bog'liqlik yo'q).

Tuzilishi amoCRM'dagi Lisan akkauntidan olingan: «Call-Center (UZB)» va «Call-Center (RUSS)» voronkalari,
bosqichlar, kartadagi maydonlar, majburiy maydon qoidalari, vazifa turlari, rad etish sabablari.
Hammasi panelda o'zgartiriladi (CRM sozlamalari).

Lidlar qayerdan keladi — ``crm_inbox.py``: Telegram bot va reklama havolalari, Google jadval (Meta lid
formalari), sayt formasi (webhook), Telegram biznes akkaunt chatlari, Instagram/Messenger, Quo qo'ng'iroqlari.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import as_utc, utcnow
from ..models import (
    CrmContact,
    CrmField,
    CrmLead,
    CrmMessage,
    CrmNote,
    CrmPipeline,
    CrmStage,
    CrmTask,
    Role,
    User,
)
from . import phones
from .core import get_setting, put_setting

UNSORTED, OPEN, WON, LOST = "unsorted", "open", "won", "lost"
CLOSED = (WON, LOST)
KINDS = (UNSORTED, OPEN, WON, LOST)
FIELD_TYPES = ("text", "textarea", "number", "select", "multiselect", "date", "datetime", "url", "checkbox", "staff")
TASK_TYPES = {"follow": "Bog'lanish", "call": "Qo'ng'iroq", "meeting": "Uchrashuv", "trial": "Sinov darsi",
              "other": "Boshqa"}
CHANNELS = {"bot": "Telegram bot", "sheet": "Lid formasi (jadval)", "form": "Sayt formasi", "tg": "Telegram chat",
            "ig": "Instagram", "fb": "Facebook", "call": "Qo'ng'iroq", "manual": "Qo'lda", "platform": "Platforma"}
CALL_STAGE_KEY = "crm_call_stage"  # «IP telefoniya» ustuni bor bazaga bir marta qo'shilgan (o'chirilsa — qaytmaydi)
OWN_ONLY_KEY = "crm_own_only"  # sotuvchi faqat o'z lidlarini ko'radi (amoCRM'dagi «Menejer» roli kabi)
CLOSED_DAYS = 30  # voronkada yopilgan lidlar shuncha kun ko'rinadi
PALETTE = ("#99ccff", "#ffcc66", "#ff8f92", "#eb93ff", "#ccff66", "#ffce5a", "#98cbff", "#ffcccc", "#c1c1c1",
           "#d5d8db", "#fff000", "#87f2c0")


class CrmError(Exception):
    def __init__(self, message: str, missing: list[dict] | None = None):
        super().__init__(message)
        self.missing = missing or []


# ================================================================ standart tuzilma (amoCRM'dagidek)
def _opts(*values: str, keys: tuple[str, ...] = ()) -> list[dict]:
    return [{"id": i + 1, "value": v, **({"key": keys[i]} if i < len(keys) else {})} for i, v in enumerate(values)]


DEFAULT_PIPELINES = [
    ("Call-Center (UZB)", True, None, [
        ("Saralanmagan", "#c1c1c1", UNSORTED, None), ("Instagram", "#ff8f92", OPEN, "instagram"),
        ("Telegram", "#eb93ff", OPEN, "telegram"), ("IP telefoniya", "#87f2c0", OPEN, "call"),
        ("Yangi lead", "#99ccff", OPEN, "new"),
        ("Bog'lanib bo'lmadi", "#ff8f92", OPEN, "no_answer"), ("Ma'lumot berildi", "#ffcc66", OPEN, "informed"),
        ("Guruh linki yuborildi", "#99ccff", OPEN, "group_link"), ("Ustoz kerak", "#99ccff", OPEN, "need_teacher"),
        ("Sinov darsi belgilandi", "#ffcccc", OPEN, "trial_set"),
        ("Sinov darsi bo'ldi / O'ylayapti", "#eb93ff", OPEN, "trial_done"),
        ("To'lov kutilyapti", "#99ccff", OPEN, "wait_pay"), ("To'lov qildi", "#ccff66", WON, "won"),
        ("Rad etildi / Otkaz", "#d5d8db", LOST, "lost")]),
    ("Call-Center (RUSS)", False, "ru", [
        ("Неразобранное", "#c1c1c1", UNSORTED, None), ("Инстаграм", "#ff8f92", OPEN, "instagram"),
        ("Телеграм", "#ffce5a", OPEN, "telegram"), ("IP телефония", "#87f2c0", OPEN, "call"),
        ("Новый лид", "#98cbff", OPEN, "new"),
        ("Не удалось связаться", "#ff8f92", OPEN, "no_answer"),
        ("Информация предоставлена", "#eb93ff", OPEN, "informed"),
        ("Пробный урок назначен", "#fff000", OPEN, "trial_set"), ("Нужен преподаватель", "#ff8f92", OPEN, "need_teacher"),
        ("Пробный урок состоялся / Думает", "#ffce5a", OPEN, "trial_done"),
        ("Ссылка на группу отправлена", "#99ccff", OPEN, "group_link"),
        ("Полная оплата произведена", "#ccff66", WON, "won"), ("Отказ", "#d5d8db", LOST, "lost")]),
]
# (code, nomi, turi, bo'lim, variantlar, qo'shimcha)
DEFAULT_FIELDS: list[tuple[str, str, str, str, list | None, dict]] = [
    ("gender", "Jinsi", "select", "Call-Center", _opts("Erkak", "Ayol"), {}),
    ("age", "Yoshi", "number", "Call-Center", None, {}),
    ("address", "Yashash manzili", "text", "Call-Center", None, {}),
    ("job", "Kasbi", "text", "Call-Center", None, {}),
    ("source", "Manba", "select", "Call-Center",
     _opts("Instagram", "Telegram", "Target", "Tanish orqali", "Facebook", "Sayt", "Qo'ng'iroq"), {}),
    ("course", "Qiziqgan kursi", "select", "Call-Center",
     _opts("General English", "Sprint Speaking", "English for truck drivers", "English for U.S. Citizenship",
           "English for Nursing"), {}),
    ("level", "Hozirgi ingliz tili darajasi", "select", "Call-Center",
     _opts("Beginner", "Elementary", "Pre-intermediate", "Intermediate", "Upper-Intermediate+"), {}),
    ("trial_date", "Sinov darsi kuni", "datetime", "Sotuv bo'limi", None, {}),
    ("trial_status", "Sinov darsi holati", "select", "Sotuv bo'limi",
     _opts("Belgilandi", "O'tdi", "Qatnashmadi", keys=("scheduled", "done", "missed")), {}),
    ("teacher", "Biriktirilgan o'qituvchi", "staff", "Sotuv bo'limi", None, {"role": Role.TEACHER}),
    ("start_date", "Dars boshlanadigan sana", "date", "Sotuv bo'limi", None, {}),
    ("weekdays", "Hafta kunlari", "select", "Sotuv bo'limi",
     _opts("Toq kunlar", "Juft kunlar", "Dam olish kunlari", "Har kuni"), {}),
    ("lesson_time", "Dars vaqti (Toshkent)", "text", "Sotuv bo'limi", None, {}),
    ("end_date", "Dars tugaydigan sana", "date", "Sotuv bo'limi", None, {}),
    ("student_status", "O'quvchi statusi", "select", "Sotuv bo'limi",
     _opts("Aktiv", "Akademik ta'til", "Bitiruvchi", "Drop-out", keys=("active", "leave", "graduate", "dropout")), {}),
    ("lessons_total", "Umumiy darslar soni", "number", "Sotuv bo'limi", None, {}),
    ("group_link", "Guruh linki", "url", "Sotuv bo'limi", None, {"required": ("group_link",)}),
    ("loss_reason", "Rad etish sababi", "select", "Sotuv bo'limi",
     _opts("Narxi qimmatlik qildi", "Onlayn format ma'qul kelmadi", "Hozir moliyaviy imkoniyati yo'q",
           "Keyinroq o'qimoqchi", "Aloqaga chiqmay qo'ydi", "Ko'tarmadi", "Adashib tushdi"), {"required": ("lost",)}),
    ("paid_amount", "To'lagan summa, $", "number", "To'lov", None, {}),
    ("debt_amount", "Qarzdorlik summasi, $", "number", "To'lov", None, {}),
    ("pay_status", "To'lov holati", "select", "To'lov",
     _opts("To'liq to'langan", "Qisman", "Qarzdorlik bor", keys=("full", "partial", "debt")), {}),
    ("pay_method", "To'lov usuli", "select", "To'lov", _opts("Zelle", "Visa", "Mastercard"), {}),
]


# ---------------------------------------------------------------- maxsus voronkalar
STUDENTS, TEACHERS = "students", "teachers"
HR_ROLES = (Role.OWNER, Role.FINANCE, Role.ADMIN, Role.DEVELOPER)  # o'qituvchilar voronkasini ko'radiganlar
TEACHER_SECTION = "O'qituvchi nomzodi"
COURSE_NAMES = ("General English", "English for truck drivers", "English for U.S. Citizenship", "English for Nursing")
EXTRA_PIPELINES: dict[str, tuple[str, list[tuple[str, str, str, str]]]] = {
    # O'qiyotgan o'quvchilar — kartalar platformadan o'zi ochiladi va holatga qarab o'zi suriladi
    STUDENTS: ("O'qiyotgan o'quvchilar", [
        ("Yangi o'quvchi", "#99ccff", OPEN, "st_new"), ("O'qiyapti", "#ccff66", OPEN, "st_active"),
        ("Paket tugayapti", "#ffcc66", OPEN, "st_renew"), ("To'lov kutilmoqda", "#ff8f92", OPEN, "st_suspended"),
        ("Muzlatilgan", "#c1c1c1", OPEN, "st_frozen"), ("Kursni tugatdi", "#98cbff", WON, "st_ended"),
        ("Ketib qoldi", "#d5d8db", LOST, "st_left")]),
    # O'qituvchilar — ishga olish: nomzod → suhbat → namunaviy dars → hujjatlar → ishga olindi
    TEACHERS: ("O'qituvchilar", [
        ("Yangi nomzod", "#99ccff", OPEN, "t_new"), ("Suhbat belgilandi", "#ffcc66", OPEN, "t_interview"),
        ("Namunaviy dars", "#eb93ff", OPEN, "t_demo"), ("Hujjatlar va profil", "#ffcccc", OPEN, "t_docs"),
        ("Ishga olindi", "#ccff66", WON, "t_hired"), ("Rad etildi", "#d5d8db", LOST, "t_rejected")]),
}
TEACHER_FIELDS: list[tuple[str, str, str, str, list | None, dict]] = [
    ("cand_directions", "Yo'nalishlari", "multiselect", TEACHER_SECTION, _opts(*COURSE_NAMES), {}),
    ("cand_level", "Ingliz tili darajasi / sertifikat", "text", TEACHER_SECTION, None, {}),
    ("cand_exp", "Tajribasi, yil", "number", TEACHER_SECTION, None, {}),
    ("cand_langs", "Dars tillari", "multiselect", TEACHER_SECTION, _opts("O'zbekcha", "Ruscha", "Inglizcha"), {}),
    ("cand_interview", "Suhbat vaqti", "datetime", TEACHER_SECTION, None, {"required": ("t_interview",)}),
    ("cand_demo", "Namunaviy dars vaqti", "datetime", TEACHER_SECTION, None, {"required": ("t_demo",)}),
    ("cand_source", "Qayerdan topildi", "select", TEACHER_SECTION,
     _opts("Telegram kanal", "Instagram", "HeadHunter", "Tanish orqali", "O'zi yozdi"), {}),
    ("cand_resume", "Rezyume (havola)", "url", TEACHER_SECTION, None, {}),
    ("cand_reject", "Rad etish sababi", "select", TEACHER_SECTION,
     _opts("Darajasi yetarli emas", "Namunaviy dars o'tmadi", "Vaqti to'g'ri kelmadi", "Maosh kelishilmadi",
           "O'zi voz kechdi", "Aloqaga chiqmay qo'ydi"), {"required": ("t_rejected",)}),
]


async def ensure_extra_pipelines(session: AsyncSession) -> list[str]:
    """«O'qiyotgan o'quvchilar» va «O'qituvchilar» voronkalari (bor bazaga ham qo'shiladi). Arxivlangan bo'lsa —
    qayta yaratilmaydi. Yaratilganlar kodlari qaytadi."""
    have = set(await session.scalars(select(CrmPipeline.code).where(CrmPipeline.code.is_not(None))))
    made = []
    for code, (name, stages) in EXTRA_PIPELINES.items():
        if code in have:
            continue
        sort = int(await session.scalar(select(func.max(CrmPipeline.sort))) or 0) + 1
        p = CrmPipeline(name=name, sort=sort, is_main=False, code=code)
        session.add(p)
        await session.flush()
        ids: dict[str, int] = {}
        for j, (sname, color, kind, scode) in enumerate(stages):
            st = CrmStage(pipeline_id=p.id, name=sname, color=color, sort=j * 10, kind=kind, code=scode)
            session.add(st)
            await session.flush()
            ids[scode] = st.id
        if code == TEACHERS:
            known = set(await session.scalars(select(CrmField.code).where(CrmField.code.is_not(None))))
            base = int(await session.scalar(select(func.max(CrmField.sort))) or 0) + 10
            for i, (fcode, fname, ftype, section, options, extra) in enumerate(TEACHER_FIELDS):
                if fcode in known:
                    continue
                req = [ids[c] for c in extra.get("required", ()) if c in ids]
                session.add(CrmField(code=fcode, name=fname, type=ftype, section=section, sort=base + i * 10,
                                     options=options, role=extra.get("role"), required=req or None))
        made.append(code)
    await session.flush()
    return made


async def ensure_call_stage(session: AsyncSession) -> int:
    """«IP telefoniya» ustuni: sotuv voronkalariga Instagram/Telegram ustunlaridan keyin, bor bazaga bir marta
    qo'shiladi. Keyin nomi, rangi, o'rni «CRM sozlamalari»da o'zgartiriladi yoki o'chiriladi."""
    if await get_setting(session, CALL_STAGE_KEY):
        return 0
    n = 0
    for p in await session.scalars(select(CrmPipeline).where(CrmPipeline.code.is_(None), CrmPipeline.archived.is_(False))):
        rows = list(await session.scalars(select(CrmStage).where(CrmStage.pipeline_id == p.id)))
        if any(s.code == "call" for s in rows):
            continue
        after = [s.sort for s in rows if s.code in ("instagram", "telegram") and not s.archived] or \
                [s.sort for s in rows if s.kind == UNSORTED] or [0]
        at = max(after)
        for s in rows:
            if s.sort > at:
                s.sort += 10
        session.add(CrmStage(pipeline_id=p.id, name="IP телефония" if p.lang == "ru" else "IP telefoniya",
                             color="#87f2c0", sort=at + 10, kind=OPEN, code="call"))
        n += 1
    await put_setting(session, CALL_STAGE_KEY, 1)
    await session.flush()
    return n


async def ensure_layout(session: AsyncSession) -> bool:
    """Birinchi ishga tushishda standart voronkalar va maydonlar yaratiladi. True — yaratildi.
    Maxsus voronkalar (o'quvchilar, o'qituvchilar) bor bazaga ham qo'shiladi."""
    if await session.scalar(select(CrmPipeline.id).limit(1)):
        await ensure_extra_pipelines(session)
        await ensure_call_stage(session)
        return False
    codes: dict[str, list[int]] = defaultdict(list)
    for i, (name, main, lang, stages) in enumerate(DEFAULT_PIPELINES):
        p = CrmPipeline(name=name, sort=i, is_main=main, lang=lang)
        session.add(p)
        await session.flush()
        for j, (sname, color, kind, code) in enumerate(stages):
            st = CrmStage(pipeline_id=p.id, name=sname, color=color, sort=j * 10, kind=kind, code=code)
            session.add(st)
            await session.flush()
            if code:
                codes[code].append(st.id)
    for i, (code, name, ftype, section, options, extra) in enumerate(DEFAULT_FIELDS):
        req = [sid for c in extra.get("required", ()) for sid in codes[c]]
        session.add(CrmField(code=code, name=name, type=ftype, section=section, sort=i * 10, options=options,
                             role=extra.get("role"), required=req or None))
    await session.flush()
    await ensure_extra_pipelines(session)
    await ensure_call_stage(session)
    return True


# ================================================================ sxema
@dataclass
class Schema:
    pipelines: list[CrmPipeline]
    stages: dict[int, CrmStage]
    fields: list[CrmField]
    people: dict[int, User]  # xodimlar (mas'ul, o'qituvchi maydoni)
    tz: str = "Asia/Tashkent"
    _by_code: dict[str, CrmField] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._by_code = {f.code: f for f in self.fields if f.code}

    def f(self, code: str) -> CrmField | None:
        return self._by_code.get(code)

    def field_by_id(self, fid: int | str) -> CrmField | None:
        try:
            i = int(fid)
        except (TypeError, ValueError):
            return None
        return next((x for x in self.fields if x.id == i), None)

    def stages_of(self, pipeline_id: int) -> list[CrmStage]:
        return sorted((s for s in self.stages.values() if s.pipeline_id == pipeline_id and not s.archived),
                      key=lambda s: (s.sort, s.id))

    def pipeline(self, pid: int | None) -> CrmPipeline | None:
        return next((p for p in self.pipelines if p.id == pid), None)

    def sales(self) -> list[CrmPipeline]:
        """Sotuv voronkalari — yangi lidlar faqat shularga tushadi."""
        return [p for p in self.pipelines if not p.code]

    def main(self) -> CrmPipeline | None:
        sales = self.sales()
        return next((p for p in sales if p.is_main), sales[0] if sales else None)

    def coded(self, code: str) -> CrmPipeline | None:
        return next((p for p in self.pipelines if p.code == code), None)

    def code_of(self, pipeline_id: int | None) -> str | None:
        p = self.pipeline(pipeline_id)
        return p.code if p else None

    def can_see(self, p: CrmPipeline | None, viewer: User | None) -> bool:
        return p is not None and (p.code != TEACHERS or viewer is None or viewer.role in HR_ROLES)

    def visible(self, viewer: User | None) -> list[CrmPipeline]:
        return [p for p in self.pipelines if self.can_see(p, viewer)]

    def stage_by_code(self, pipeline_id: int, code: str) -> CrmStage | None:
        return next((s for s in self.stages_of(pipeline_id) if s.code == code), None)

    def kind_stage(self, pipeline_id: int, kind: str) -> CrmStage | None:
        return next((s for s in self.stages_of(pipeline_id) if s.kind == kind), None)

    def first_open(self, pipeline_id: int) -> CrmStage | None:
        return self.kind_stage(pipeline_id, OPEN)

    def name_of(self, uid: int | None) -> str:
        u = self.people.get(uid or 0)
        return u.full_name if u else ""

    def staff_options(self, role: str | None = None) -> list[dict]:
        roles = (role,) if role else (Role.OWNER, Role.FINANCE, Role.SALES, Role.ADMIN, Role.DEVELOPER)
        return [{"id": u.id, "value": u.full_name} for u in sorted(self.people.values(), key=lambda u: u.full_name)
                if u.is_active and u.role in roles]

    def options(self, f: CrmField) -> list[dict]:
        return self.staff_options(f.role) if f.type == "staff" else list(f.options or [])

    def sections(self, pipeline_id: int | None = None) -> list[tuple[str, list[CrmField]]]:
        """Kartadagi bo'limlar. O'qituvchilar voronkasida — faqat nomzod bo'limi, boshqalarida — usiz."""
        teachers = pipeline_id is not None and self.code_of(pipeline_id) == TEACHERS
        out: dict[str, list[CrmField]] = {}
        for x in self.fields:
            if pipeline_id is not None and (x.section == TEACHER_SECTION) != teachers:
                continue
            out.setdefault(x.section or "Asosiy", []).append(x)
        return list(out.items())

    def required_for(self, stage_id: int) -> list[CrmField]:
        return [x for x in self.fields if stage_id in (x.required or [])]


async def load_schema(session: AsyncSession, tz: str = "Asia/Tashkent") -> Schema:
    pipes = list(await session.scalars(select(CrmPipeline).where(CrmPipeline.archived.is_(False))
                                       .order_by(CrmPipeline.sort, CrmPipeline.id)))
    stages = {s.id: s for s in await session.scalars(select(CrmStage))}
    fields = list(await session.scalars(select(CrmField).where(CrmField.archived.is_(False))
                                        .order_by(CrmField.sort, CrmField.id)))
    people = {u.id: u for u in await session.scalars(select(User).where(User.role != Role.STUDENT))}
    return Schema(pipes, stages, fields, people, tz)


# ================================================================ qiymatlar
def _opt_text(options: list[dict], oid: Any) -> str:
    for o in options:
        if str(o.get("id")) == str(oid):
            return o.get("value") or ""
    return ""


def opt_key(sc: Schema, lead: CrmLead, code: str) -> str | None:
    f = sc.f(code)
    if not f:
        return None
    v = (lead.fields or {}).get(str(f.id))
    o = next((o for o in f.options or [] if str(o.get("id")) == str(v)), None)
    return (o or {}).get("key")


def enum_match(options: list[dict], text: str | None) -> int | None:
    """Matnni variantga moslaydi: aynan → boshlanishi → umumiy so'z (Truck Drivers ↔ English for truck drivers)."""
    t = (text or "").strip().casefold()
    if not t:
        return None
    items = [(o["id"], (o.get("value") or "").casefold()) for o in options]
    for oid, v in items:
        if v == t:
            return oid
    for oid, v in items:
        if v and (v.startswith(t) or t.startswith(v)):
            return oid
    stop = {"english", "for", "the", "u.s.", "us", "kurs", "course", "ingliz", "tili"}
    words = {w.strip(".,") for w in t.split()} - stop
    for oid, v in items:
        if words & ({w.strip(".,") for w in v.split()} - stop):
            return oid
    return None


def _num(raw: Any) -> int | float:
    s = str(raw).strip().replace(" ", "").replace(",", ".").replace("$", "")
    x = float(s)
    return int(x) if x.is_integer() else round(x, 2)


def parse_value(sc: Schema, f: CrmField, raw: Any) -> Any:
    """Formadan kelgan qiymat → bazadagi ko'rinish. Bo'sh — None. Noto'g'ri — CrmError."""
    if raw is None or (isinstance(raw, str) and not raw.strip()) or raw == []:
        return False if f.type == "checkbox" and raw is not None else None
    t = f.type
    try:
        if t == "multiselect":
            ids = [int(x) for x in (raw if isinstance(raw, list) else [raw]) if str(x).strip()]
            valid = {int(o["id"]) for o in f.options or []}
            return [i for i in ids if i in valid] or None
        if t in ("select", "staff"):
            opts = sc.options(f)
            i = int(raw) if str(raw).strip().isdigit() else enum_match(opts, str(raw))  # id yoki variant matni
            if i is None or not any(int(o["id"]) == i for o in opts):
                raise CrmError(f"«{f.name}»: noto'g'ri tanlov")
            return i
        if t == "number":
            return _num(raw)
        if t == "checkbox":
            return bool(raw) and str(raw).lower() not in ("0", "false", "off")
        if t == "date":
            return date.fromisoformat(str(raw).strip()[:10]).isoformat()
        if t == "datetime":
            s = str(raw).strip()
            if s.endswith("Z"):  # tashqaridan UTC ko'rinishida
                return datetime.fromisoformat(s[:-1]).replace(tzinfo=None).isoformat(timespec="minutes")
            loc = datetime.fromisoformat(s[:16]).replace(tzinfo=ZoneInfo(sc.tz))
            return loc.astimezone(ZoneInfo("UTC")).replace(tzinfo=None).isoformat(timespec="minutes")
    except CrmError:
        raise
    except (TypeError, ValueError):
        raise CrmError(f"«{f.name}»: noto'g'ri qiymat") from None
    s = str(raw).strip()[:2000]
    if t == "url" and s and not s.lower().startswith(("http://", "https://", "tg://")):
        s = "https://t.me/" + s[1:] if s.startswith("@") else ("https://" + s if "." in s else s)
    return s


def _utc(v: Any) -> datetime | None:
    try:
        return datetime.fromisoformat(str(v)) if v else None
    except ValueError:
        return None


def display(sc: Schema, f: CrmField, v: Any) -> str:
    if v in (None, "", []):
        return ""
    t = f.type
    if t == "select":
        return _opt_text(f.options or [], v)
    if t == "multiselect":
        return ", ".join(x for x in (_opt_text(f.options or [], i) for i in v) if x)
    if t == "staff":
        return sc.name_of(int(v)) if str(v).isdigit() else ""
    if t == "checkbox":
        return "Ha" if v else "Yo'q"
    if t == "datetime":
        d = _utc(v)
        return as_utc(d).astimezone(ZoneInfo(sc.tz)).strftime("%d.%m.%Y %H:%M") if d else ""
    if t == "date":
        try:
            return date.fromisoformat(str(v)).strftime("%d.%m.%Y")
        except ValueError:
            return str(v)
    return str(v)


def input_value(sc: Schema, f: CrmField, v: Any) -> Any:
    if v in (None, ""):
        return [] if f.type == "multiselect" else ("" if f.type != "checkbox" else False)
    if f.type == "datetime":
        d = _utc(v)
        return as_utc(d).astimezone(ZoneInfo(sc.tz)).strftime("%Y-%m-%dT%H:%M") if d else ""
    return v


def field_json(sc: Schema, f: CrmField, v: Any = None) -> dict:
    req = [{"pipeline_id": sc.stages[s].pipeline_id, "status_id": s} for s in f.required or [] if s in sc.stages]
    return {"id": f.id, "code": f.code, "name": f.name, "type": f.type, "section": f.section,
            "value": input_value(sc, f, v), "display": display(sc, f, v), "enums": sc.options(f),
            "readonly": False, "required": req, "role": f.role}


def get_val(sc: Schema, lead: CrmLead, code: str) -> Any:
    f = sc.f(code)
    return (lead.fields or {}).get(str(f.id)) if f else None


def text_of(sc: Schema, lead: CrmLead, code: str) -> str:
    f = sc.f(code)
    return display(sc, f, (lead.fields or {}).get(str(f.id))) if f else ""


def put_text(sc: Schema, values: dict, code: str, text: Any) -> None:
    """Manbadan kelgan matnni maydonga yozadi (ro'yxat bo'lsa — mos variant). Bo'sh joyni to'ldiradi xolos."""
    f = sc.f(code)
    if not f or text in (None, "") or values.get(str(f.id)) not in (None, "", []):
        return
    if f.type == "select":
        oid = enum_match(f.options or [], str(text))
        if oid:
            values[str(f.id)] = oid
    elif f.type == "staff":
        if isinstance(text, int):
            values[str(f.id)] = text
    else:
        try:
            v = parse_value(sc, f, text)
        except CrmError:
            return
        if v not in (None, "", []):
            values[str(f.id)] = v


def stage_json(s: CrmStage) -> dict:
    return {"id": s.id, "name": s.name, "color": s.color, "kind": s.kind, "code": s.code,
            "type": 1 if s.kind == UNSORTED else 0, "closed": s.kind in CLOSED, "won": s.kind == WON}


def pipelines_json(sc: Schema, viewer: User | None = None) -> list[dict]:
    return [{"id": p.id, "name": p.name, "main": p.is_main, "lang": p.lang, "code": p.code,
             "statuses": [stage_json(s) for s in sc.stages_of(p.id)]} for p in sc.visible(viewer)]


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


# ================================================================ kontaktlar
async def find_contact(session: AsyncSession, *, phone: str | None = None, tg_id: int | None = None,
                       ig_id: str | None = None, telegram: str | None = None) -> CrmContact | None:
    conds = []
    t = phones.tail(phone)
    if t:
        conds.append(CrmContact.phone_tail == t)
    if tg_id:
        conds.append(CrmContact.tg_id == tg_id)
    if ig_id:
        conds.append(CrmContact.ig_id == str(ig_id))
    u = (telegram or "").strip().lstrip("@").casefold()
    if u:
        conds.append(func.lower(CrmContact.telegram) == "@" + u)
    if not conds:
        return None
    return await session.scalar(select(CrmContact).where(CrmContact.deleted.is_(False), or_(*conds))
                                .order_by(CrmContact.id.desc()).limit(1))


def set_phones(c: CrmContact, items: list[str]) -> None:
    clean = []
    for p in items:
        p2 = phones.clean(p) or (p or "").strip()
        if p2 and p2 not in clean:
            clean.append(p2[:40])
    c.phones = clean or None
    c.phone_tail = phones.tail(clean[0]) if clean else None


def tg_handle(v: str | None) -> str | None:
    s = (v or "").strip()
    if not s:
        return None
    s = s.removeprefix("https://t.me/").removeprefix("http://t.me/").removeprefix("t.me/").lstrip("@")
    return ("@" + s)[:64] if s else None


async def upsert_contact(session: AsyncSession, *, name: str | None = None, phone: str | None = None,
                         telegram: str | None = None, email: str | None = None, tg_id: int | None = None,
                         ig_id: str | None = None, user_id: int | None = None) -> CrmContact:
    c = await find_contact(session, phone=phone, tg_id=tg_id, ig_id=ig_id, telegram=telegram)
    if c is None:
        c = CrmContact(name=(name or "").strip()[:200])
        session.add(c)
    if name and not c.name:
        c.name = name.strip()[:200]
    if phone and phones.tail(phone) and phones.tail(phone) not in {phones.tail(p) for p in c.phones or []}:
        set_phones(c, [*(c.phones or []), phone])
    if telegram and not c.telegram:
        c.telegram = tg_handle(telegram)
    if email and not c.email:
        c.email = email.strip()[:200]
    if tg_id and not c.tg_id:
        c.tg_id = tg_id
    if ig_id and not c.ig_id:
        c.ig_id = str(ig_id)[:64]
    if user_id and not c.user_id:
        c.user_id = user_id
    c.updated_at = utcnow()
    await session.flush()
    return c


async def open_lead_of(session: AsyncSession, contact_id: int, *, sales_only: bool = False) -> CrmLead | None:
    """Kontaktning ochiq (yopilmagan) lidi — takroriy murojaat yangi lid ochmasin. ``sales_only`` — faqat sotuv
    voronkalaridan (o'qiyotgan o'quvchi yoki o'qituvchi nomzodi kartasi hisobga olinmaydi)."""
    closed = select(CrmStage.id).where(CrmStage.kind.in_(CLOSED))
    q = select(CrmLead).where(CrmLead.contact_id == contact_id, CrmLead.deleted.is_(False), CrmLead.stage_id.not_in(closed))
    if sales_only:
        q = q.where(CrmLead.pipeline_id.not_in(select(CrmPipeline.id).where(CrmPipeline.code.is_not(None))))
    return await session.scalar(q.order_by(CrmLead.updated_at.desc()).limit(1))


# ================================================================ lid amallari
def _note(session: AsyncSession, lead: CrmLead, text: str, kind: str = "system", author: User | None = None,
          meta: dict | None = None) -> CrmNote:
    n = CrmNote(lead_id=lead.id, kind=kind, text=text[:8000], author_id=author.id if author else None, meta=meta)
    session.add(n)
    return n


def _touch(lead: CrmLead) -> None:
    lead.updated_at = utcnow()


def target_pipeline(sc: Schema, lang: str | None) -> CrmPipeline | None:
    if lang:
        p = next((p for p in sc.sales() if p.lang == lang), None)
        if p:
            return p
    return sc.main()


def stage_for_source(sc: Schema, pipeline_id: int, source: str | None, channel: str | None = None) -> CrmStage | None:
    """Saralanmagandan qabul qilingan lid qaysi ustunga o'tadi: qo'ng'iroq → IP telefoniya, Instagram, Telegram, yangi."""
    s = (source or "").casefold()
    code = ("call" if channel == "call" or "ng'iroq" in s
            else "instagram" if ("instagram" in s or "facebook" in s or channel in ("ig", "fb", "sheet"))
            else "telegram" if ("telegram" in s or channel in ("tg", "bot")) else "new")
    return sc.stage_by_code(pipeline_id, code) or sc.stage_by_code(pipeline_id, "new") or sc.first_open(pipeline_id)


async def create_lead(session: AsyncSession, sc: Schema, actor: User | None, *, name: str = "",
                      contact: CrmContact | None = None, pipeline_id: int | None = None, stage_id: int | None = None,
                      price: Any = None, responsible_id: int | None = None, values: dict | None = None,
                      raw: dict | None = None, channel: str = "manual", utm: dict | None = None,
                      user_id: int | None = None, note: str | None = None, unsorted: bool = False) -> CrmLead:
    p = sc.pipeline(int(pipeline_id)) if pipeline_id else sc.main()
    if p is None:
        raise CrmError("Voronka topilmadi")
    if unsorted:
        st = sc.kind_stage(p.id, UNSORTED) or sc.first_open(p.id)
    elif stage_id:
        st = sc.stages.get(int(stage_id))
        if st is None or st.pipeline_id != p.id or st.archived:
            raise CrmError("Bosqich topilmadi")
    else:
        st = sc.first_open(p.id)
    if st is None:
        raise CrmError("Voronkada bosqich yo'q")
    vals = dict(values or {})
    for fid, rv in (raw or {}).items():
        f = sc.field_by_id(fid)
        if f:
            v = parse_value(sc, f, rv)
            if v not in (None, [], ""):
                vals[str(f.id)] = v
    if responsible_id and int(responsible_id) not in sc.people:
        raise CrmError("Bunday xodim yo'q")
    now = utcnow()
    lead = CrmLead(name=(name or (contact.name if contact else "") or "Lid").strip()[:200], pipeline_id=p.id,
                   stage_id=st.id, price=int(_num(price)) if str(price or "").strip() else 0,
                   responsible_id=int(responsible_id) if responsible_id else None,
                   contact_id=contact.id if contact else None, user_id=user_id, fields=vals, channel=channel,
                   utm=utm or None, stage_at=now, created_at=now, updated_at=now,
                   closed_at=now if st.kind in CLOSED else None)
    session.add(lead)
    await session.flush()
    who = actor.full_name if actor else CHANNELS.get(channel, channel)
    _note(session, lead, f"Lid yaratildi · {who}" + (f" · {CHANNELS[channel]}" if actor and channel in CHANNELS
                                                      and channel != "manual" else ""), author=actor)
    if note:
        _note(session, lead, note, kind="note")
    return lead


def _missing(sc: Schema, lead: CrmLead, stage_id: int, pending: dict) -> list[CrmField]:
    vals = {**(lead.fields or {}), **pending}
    return [f for f in sc.required_for(stage_id) if vals.get(str(f.id)) in (None, "", [], False)]


async def move(session: AsyncSession, sc: Schema, actor: User | None, lead: CrmLead, pipeline_id: int, stage_id: int,
               raw: dict | None = None, *, system: bool = False, reason: str | None = None) -> bool:
    """Bosqichni o'zgartirish. Majburiy maydonlar yetishmasa — CrmError(missing=...). True — o'zgardi."""
    st = sc.stages.get(int(stage_id or 0))
    if st is None or st.archived or st.pipeline_id != int(pipeline_id or st.pipeline_id):
        raise CrmError("Bunday bosqich yo'q")
    cur = sc.stages.get(lead.stage_id)
    if st.id == lead.stage_id and not raw:
        return False
    if st.kind == UNSORTED and not system:
        raise CrmError("Saralanmagan bosqichiga qo'lda o'tkazib bo'lmaydi")
    if st.pipeline_id != lead.pipeline_id and sc.code_of(st.pipeline_id) != sc.code_of(lead.pipeline_id) and not system:
        raise CrmError("Lidni bu voronkaga o'tkazib bo'lmaydi")
    pending: dict[str, Any] = {}
    for fid, rv in (raw or {}).items():
        f = sc.field_by_id(fid)
        if f:
            pending[str(f.id)] = parse_value(sc, f, rv)
    if not system:
        miss = _missing(sc, lead, st.id, pending)
        if miss:
            raise CrmError("Bu bosqichga o'tkazish uchun to'ldiring: " + ", ".join(f.name for f in miss),
                           missing=[field_json(sc, f, (lead.fields or {}).get(str(f.id))) for f in miss])
    if pending:
        _apply_fields(sc, lead, pending, actor, session)
    if st.id == lead.stage_id:
        return bool(pending)
    now = utcnow()
    old_name = cur.name if cur else "?"
    if st.pipeline_id != lead.pipeline_id:
        old_p = sc.pipeline(lead.pipeline_id)
        old_name = f"{old_p.name if old_p else '?'} · {old_name}"
    lead.pipeline_id, lead.stage_id, lead.stage_at = st.pipeline_id, st.id, now
    lead.closed_at = now if st.kind in CLOSED else None
    if cur and cur.kind == UNSORTED and not lead.responsible_id and actor and actor.id in sc.people:
        lead.responsible_id = actor.id  # saralanmagandan olgan xodim — mas'ul
    _touch(lead)
    _note(session, lead, f"Bosqich: {old_name} → {st.name}" + (f" ({reason})" if reason else ""), kind="stage",
          author=actor, meta={"from": cur.id if cur else None, "to": st.id})
    if st.kind in CLOSED:  # yopilgan lidning ochiq vazifalari ham yopiladi
        for t in await session.scalars(select(CrmTask).where(CrmTask.lead_id == lead.id, CrmTask.done.is_(False))):
            t.done, t.done_at, t.result = True, now, "Lid yopildi"
    return True


def _apply_fields(sc: Schema, lead: CrmLead, new: dict[str, Any], actor: User | None, session: AsyncSession) -> list[str]:
    old = dict(lead.fields or {})
    lines = []
    for fid, v in new.items():
        f = sc.field_by_id(fid)
        if not f:
            continue
        ov = old.get(fid)
        if (ov in (None, "", [], False)) and (v in (None, "", [], False)):
            continue
        if ov == v:
            continue
        lines.append(f"{f.name}: {display(sc, f, ov) or '—'} → {display(sc, f, v) or '—'}")
        if v in (None, "", []):
            old.pop(fid, None)
        else:
            old[fid] = v
    if lines:
        lead.fields = old
        _touch(lead)
        _note(session, lead, "\n".join(lines), author=actor)
    return lines


async def update(session: AsyncSession, sc: Schema, actor: User | None, lead: CrmLead, *, name: str | None = None,
                 price: Any = None, responsible_id: Any = None, raw: dict | None = None) -> bool:
    lines = []
    if name is not None and name.strip() and name.strip() != lead.name:
        lines.append(f"Nomi: {lead.name} → {name.strip()}")
        lead.name = name.strip()[:200]
    if price is not None and str(price).strip() != "":
        try:
            p = int(_num(price))
        except ValueError:
            raise CrmError("Byudjet raqam bo'lishi kerak") from None
        if p != lead.price:
            lines.append(f"Byudjet: ${lead.price} → ${p}")
            lead.price = p
    if responsible_id not in (None, ""):
        r = int(responsible_id)
        if r and r != (lead.responsible_id or 0):
            if r not in sc.people:
                raise CrmError("Bunday xodim yo'q")
            lines.append(f"Mas'ul: {sc.name_of(lead.responsible_id) or '—'} → {sc.name_of(r)}")
            lead.responsible_id = r
    pending: dict[str, Any] = {}
    for fid, rv in (raw or {}).items():
        f = sc.field_by_id(fid)
        if f:
            pending[str(f.id)] = parse_value(sc, f, rv)
    if lines:
        _touch(lead)
        _note(session, lead, "\n".join(lines), author=actor)
    changed = bool(_apply_fields(sc, lead, pending, actor, session)) if pending else False
    return bool(lines) or changed


async def accept(session: AsyncSession, sc: Schema, actor: User | None, lead: CrmLead, stage_id: int | None = None, *,
                 reason: str = "qabul qilindi") -> None:
    """Saralanmagan murojaatni qabul qilish: manbaga mos bosqichga o'tadi, qabul qilgan xodim — mas'ul."""
    cur = sc.stages.get(lead.stage_id)
    if not cur or cur.kind != UNSORTED:
        raise CrmError("Lid allaqachon qabul qilingan")
    st = sc.stages.get(int(stage_id)) if stage_id else stage_for_source(sc, lead.pipeline_id, text_of(sc, lead, "source"),
                                                                       lead.channel)
    if st is None or st.kind != OPEN:
        raise CrmError("Ochiq bosqichni tanlang")
    if not lead.responsible_id and actor is not None and actor.id in sc.people:
        lead.responsible_id = actor.id
    await move(session, sc, actor, lead, st.pipeline_id, st.id, system=True, reason=reason)


async def decline(session: AsyncSession, sc: Schema, actor: User, lead: CrmLead, personal: bool = False) -> None:
    """Keraksiz murojaatni rad etish. ``personal`` — bu shaxsiy chat (tanish, hamkasb): lid yashiriladi va
    shu odamning keyingi xabarlari CRM'ga umuman olinmaydi."""
    cur = sc.stages.get(lead.stage_id)
    if not cur or cur.kind != UNSORTED:
        raise CrmError("Faqat saralanmagan murojaatni rad etish mumkin")
    if personal:
        c = await session.get(CrmContact, lead.contact_id) if lead.contact_id else None
        if c is not None:
            c.ignored = True
        lead.deleted = True
        _note(session, lead, "Shaxsiy chat — CRM'dan olib tashlandi", author=actor)
        _touch(lead)
        return
    st = sc.kind_stage(lead.pipeline_id, LOST)
    if st is None:
        raise CrmError("Voronkada «Rad etildi» bosqichi yo'q")
    await move(session, sc, actor, lead, st.pipeline_id, st.id, system=True, reason="keraksiz murojaat")


async def add_note(session: AsyncSession, actor: User | None, lead: CrmLead, text: str, kind: str = "note",
                   meta: dict | None = None) -> CrmNote:
    text = (text or "").strip()
    if not text:
        raise CrmError("Izoh bo'sh")
    n = _note(session, lead, text, kind=kind, author=actor, meta=meta)
    _touch(lead)
    await session.flush()
    return n


async def add_task(session: AsyncSession, sc: Schema, actor: User | None, lead: CrmLead, *, text: str, due: Any,
                   type_: str = "follow", responsible_id: int | None = None) -> CrmTask:
    text = (text or "").strip()
    if not text:
        raise CrmError("Vazifa matnini yozing")
    if isinstance(due, datetime):
        due_at = due
    else:
        try:
            loc = datetime.fromisoformat(str(due or "").strip()[:16]).replace(tzinfo=ZoneInfo(sc.tz))
        except ValueError:
            raise CrmError("Muddatni kiriting") from None
        due_at = loc.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    resp = int(responsible_id) if responsible_id else (lead.responsible_id or (actor.id if actor else None))
    if resp and resp not in sc.people:
        raise CrmError("Bunday xodim yo'q")
    t = CrmTask(lead_id=lead.id, type=type_ if type_ in TASK_TYPES else "follow", text=text[:2000], due_at=due_at,
                responsible_id=resp, created_by_id=actor.id if actor else None)
    session.add(t)
    _touch(lead)
    await session.flush()
    return t


async def complete_task(session: AsyncSession, actor: User | None, task: CrmTask, result: str = "") -> None:
    if task.done:
        return
    task.done, task.done_at, task.result = True, utcnow(), (result or "").strip()[:2000] or None
    lead = await session.get(CrmLead, task.lead_id)
    if lead:
        _note(session, lead, f"Vazifa bajarildi: {task.text}" + (f"\nNatija: {task.result}" if task.result else ""),
              author=actor)
        _touch(lead)


# ================================================================ ko'rinish (panel)
def _visible(lead: CrmLead, sc: Schema, viewer: User | None, own_only: bool) -> bool:
    p = sc.pipeline(lead.pipeline_id)
    if p is not None and not sc.can_see(p, viewer):
        return False
    if p is not None and p.code == STUDENTS:
        return True  # o'qiyotgan o'quvchilar — hammaga (sotuvchiga ham)
    if not own_only or viewer is None or viewer.role != Role.SALES:
        return True
    st = sc.stages.get(lead.stage_id)
    return lead.responsible_id in (None, viewer.id) or (st is not None and st.kind == UNSORTED)


async def own_only(session: AsyncSession) -> bool:
    return bool(await get_setting(session, OWN_ONLY_KEY, True))


def _match_q(q: str, lead: CrmLead, c: CrmContact | None) -> bool:
    q = q.strip().casefold()
    if not q:
        return True
    if q.lstrip("#").isdigit() and int(q.lstrip("#")) == lead.id:
        return True
    hay = [lead.name, c.name if c else "", c.telegram if c else "", c.email if c else ""]
    if any(q in (h or "").casefold() for h in hay):
        return True
    d = phones.digits(q)
    return len(d) >= 3 and c is not None and any(d in phones.digits(p) for p in c.phones or [])


async def _contacts(session: AsyncSession, ids: set[int]) -> dict[int, CrmContact]:
    if not ids:
        return {}
    return {c.id: c for c in await session.scalars(select(CrmContact).where(CrmContact.id.in_(ids)))}


async def _open_tasks(session: AsyncSession, lead_ids: list[int] | None = None,
                      tz: str = "Asia/Tashkent") -> dict[int, dict]:
    now = utcnow()
    q = (select(CrmTask.lead_id, func.min(CrmTask.due_at), func.count()).where(CrmTask.done.is_(False))
         .group_by(CrmTask.lead_id))
    if lead_ids is not None:
        if not lead_ids:
            return {}
        q = q.where(CrmTask.lead_id.in_(lead_ids))
    day_end = datetime.combine(as_utc(now).astimezone(ZoneInfo(tz)).date() + timedelta(days=1), datetime.min.time(),
                               ZoneInfo(tz)).astimezone(ZoneInfo("UTC")).replace(tzinfo=None)
    return {lid: {"due": iso(due), "late": due < now, "today": now <= due < day_end, "n": n}
            for lid, due, n in await session.execute(q)}


def card_json(sc: Schema, lead: CrmLead, c: CrmContact | None, task: dict | None = None) -> dict:
    code = sc.code_of(lead.pipeline_id)
    if code == TEACHERS:
        badges = [x for x in (text_of(sc, lead, "cand_directions"),) if x]
        for fc, label in (("cand_interview", "Suhbat"), ("cand_demo", "Namunaviy dars")):
            v = get_val(sc, lead, fc)
            if v:
                badges.append(f"{label}: " + display(sc, sc.f(fc), v))
    else:
        badges = [x for x in (text_of(sc, lead, "course"),) if x]
        if code == STUDENTS:
            t = text_of(sc, lead, "teacher")
            if t:
                badges.append("Ustoz: " + t)
        td = get_val(sc, lead, "trial_date") if code is None else None
        if td:
            badges.append("Sinov: " + display(sc, sc.f("trial_date"), td))
    return {"id": lead.id, "name": lead.name, "price": lead.price, "badges": badges,
            "responsible": sc.name_of(lead.responsible_id), "responsible_id": lead.responsible_id,
            "contact": c.name if c else None, "phone": (c.phones or [None])[0] if c else None,
            "telegram": c.telegram if c else None, "channel": lead.channel, "unread": lead.unread,
            "updated_at": iso(lead.updated_at), "created_at": iso(lead.created_at), "task": task}


_FAR = datetime(2999, 1, 1)
BOARD_SORTS = ("updated", "new", "old", "price", "task", "name")


def _task_match(want: str, t: dict | None) -> bool:
    if want == "none":
        return t is None
    if want == "late":
        return bool(t and t["late"])
    if want == "today":
        return bool(t and t["today"])
    return True


def _board_sort(leads: list[CrmLead], sort: str, tasks: dict[int, dict]) -> list[CrmLead]:
    if sort == "new":
        return sorted(leads, key=lambda x: x.created_at, reverse=True)
    if sort == "old":
        return sorted(leads, key=lambda x: x.created_at)
    if sort == "price":
        return sorted(leads, key=lambda x: -(x.price or 0))
    if sort == "name":
        return sorted(leads, key=lambda x: (x.name or "").casefold())
    if sort == "task":  # muddati eng yaqin (kechikkan) vazifa tepada, vazifasizlar oxirida
        return sorted(leads, key=lambda x: tasks[x.id]["due"] if x.id in tasks else iso(_FAR))
    return leads  # oxirgi o'zgargani tepada


async def board(session: AsyncSession, sc: Schema, viewer: User, *, pipeline_id: int | None = None, q: str = "",
                responsible: int | None = None, course: str = "", source: str = "", per_column: int = 150,
                sort: str = "", channel: str = "", task: str = "", days: int | None = None,
                unread: bool = False) -> dict:
    p = sc.pipeline(pipeline_id) if pipeline_id else sc.main()
    if not sc.can_see(p, viewer):
        p = sc.main()
    if p is None:
        return {"pipeline_id": None, "pipelines": [], "columns": []}
    since = utcnow() - timedelta(days=CLOSED_DAYS)
    leads = list(await session.scalars(select(CrmLead).where(CrmLead.pipeline_id == p.id, CrmLead.deleted.is_(False),
                                                             or_(CrmLead.closed_at.is_(None), CrmLead.closed_at >= since))
                                       .order_by(CrmLead.updated_at.desc())))
    contacts = await _contacts(session, {x.contact_id for x in leads if x.contact_id})
    oo = await own_only(session)
    cf, sf = sc.f("course"), sc.f("source")
    out = []
    for x in leads:
        if not _visible(x, sc, viewer, oo):
            continue
        if responsible and x.responsible_id != responsible:
            continue
        if course and cf and str((x.fields or {}).get(str(cf.id))) != course:
            continue
        if source and sf and str((x.fields or {}).get(str(sf.id))) != source:
            continue
        if channel and x.channel != channel:
            continue
        if days and x.created_at < utcnow() - timedelta(days=days):
            continue
        if unread and not x.unread:
            continue
        if q and not _match_q(q, x, contacts.get(x.contact_id or 0)):
            continue
        out.append(x)
    tasks = await _open_tasks(session, [x.id for x in out], sc.tz)
    if task:
        out = [x for x in out if _task_match(task, tasks.get(x.id))]
    out = _board_sort(out, sort, tasks)
    by_stage: dict[int, list[CrmLead]] = defaultdict(list)
    for x in out:
        by_stage[x.stage_id].append(x)
    cols = []
    for s in sc.stages_of(p.id):
        items = by_stage.get(s.id, [])
        cols.append({**stage_json(s), "count": len(items), "sum": sum(i.price for i in items),
                     "more": max(0, len(items) - per_column),
                     "leads": [card_json(sc, i, contacts.get(i.contact_id or 0), tasks.get(i.id)) for i in items[:per_column]]})
    return {"pipeline_id": p.id, "code": p.code, "pipelines": pipelines_json(sc, viewer), "columns": cols,
            "managers": sc.staff_options(Role.SALES), "courses": list(cf.options or []) if cf else [],
            "sources": list(sf.options or []) if sf else [],
            "channels": [{"id": k, "value": CHANNELS.get(k, k)} for k in sorted({x.channel for x in leads if x.channel})],
            "fids": {"course": cf.id if cf else None, "source": sf.id if sf else None}, "own_only": oo}


def task_json(sc: Schema, t: CrmTask, lead_name: str | None = None) -> dict:
    now = utcnow()
    late = not t.done and t.due_at < now
    return {"id": t.id, "text": t.text, "type": TASK_TYPES.get(t.type, t.type), "type_code": t.type, "due": iso(t.due_at),
            "done": t.done, "result": t.result, "responsible": sc.name_of(t.responsible_id),
            "responsible_user_id": t.responsible_id, "late": late,
            "today": not t.done and not late and t.due_at < now + timedelta(days=1), "lead_id": t.lead_id,
            "lead": lead_name, "done_at": iso(t.done_at), "created_at": iso(t.created_at)}


def message_json(sc: Schema, m: CrmMessage) -> dict:
    return {"id": m.id, "dir": m.direction, "text": m.text, "channel": m.channel, "at": iso(m.created_at),
            "author": sc.name_of(m.author_id) if m.author_id else None, "status": m.status, "error": m.error}


async def lead_card(session: AsyncSession, sc: Schema, lead: CrmLead) -> dict:
    vals = lead.fields or {}
    sections = [{"title": title, "readonly": False, "items": [field_json(sc, f, vals.get(str(f.id))) for f in fs]}
                for title, fs in sc.sections(lead.pipeline_id)]
    st = sc.stages.get(lead.stage_id)
    c = await session.get(CrmContact, lead.contact_id) if lead.contact_id else None
    notes = list(await session.scalars(select(CrmNote).where(CrmNote.lead_id == lead.id)
                                       .order_by(CrmNote.created_at.desc(), CrmNote.id.desc()).limit(300)))
    tasks = list(await session.scalars(select(CrmTask).where(CrmTask.lead_id == lead.id)
                                       .order_by(CrmTask.done, CrmTask.due_at)))
    msgs = list(await session.scalars(select(CrmMessage).where(CrmMessage.lead_id == lead.id)
                                      .order_by(CrmMessage.created_at.desc(), CrmMessage.id.desc()).limit(200)))
    msgs.reverse()
    others = []
    if c:
        others = [{"id": x.id, "name": x.name, "status": sc.stages[x.stage_id].name if x.stage_id in sc.stages else "",
                   "updated_at": iso(x.updated_at)}
                  for x in await session.scalars(select(CrmLead).where(CrmLead.contact_id == c.id, CrmLead.id != lead.id,
                                                                       CrmLead.deleted.is_(False))
                                                 .order_by(CrmLead.created_at.desc()).limit(10))]
    utm = [[k, str(v)] for k, v in (lead.utm or {}).items() if v not in (None, "")]
    return {"id": lead.id, "name": lead.name, "price": lead.price, "pipeline_id": lead.pipeline_id,
            "code": sc.code_of(lead.pipeline_id), "user_id": lead.user_id,
            "status": stage_json(st) if st else {"id": lead.stage_id, "name": "?", "kind": OPEN, "closed": False},
            "responsible_user_id": lead.responsible_id, "responsible": sc.name_of(lead.responsible_id),
            "created_at": iso(lead.created_at), "updated_at": iso(lead.updated_at), "closed_at": iso(lead.closed_at),
            "stage_at": iso(lead.stage_at), "channel": lead.channel, "channel_name": CHANNELS.get(lead.channel or "", ""),
            "sections": sections, "utm": utm, "other_leads": others,
            "contact": contact_json(c) if c else None,
            "notes": [{"id": n.id, "text": n.text, "type": n.kind, "author": sc.name_of(n.author_id) or None,
                       "at": iso(n.created_at)} for n in notes],
            "tasks": [task_json(sc, t) for t in tasks], "messages": [message_json(sc, m) for m in msgs],
            "task_types": [{"id": k, "name": v} for k, v in TASK_TYPES.items()]}


def contact_json(c: CrmContact) -> dict:
    return {"id": c.id, "name": c.name, "phones": list(c.phones or []), "telegram": c.telegram, "email": c.email,
            "emails": [c.email] if c.email else [], "tg": bool(c.tg_id), "ig": bool(c.ig_id), "user_id": c.user_id,
            "updated_at": iso(c.updated_at)}


async def tasks_list(session: AsyncSession, sc: Schema, *, done: bool = False, responsible: int | None = None,
                     viewer: User | None = None) -> list[dict]:
    q = select(CrmTask, CrmLead.name).join(CrmLead, CrmLead.id == CrmTask.lead_id).where(CrmLead.deleted.is_(False))
    hidden = [p.id for p in sc.pipelines if not sc.can_see(p, viewer)]
    if hidden:  # o'qituvchi nomzodlari vazifalari — faqat rahbariyat va administratorga
        q = q.where(CrmLead.pipeline_id.not_in(hidden))
    if not done:
        q = q.where(CrmTask.done.is_(False))
    else:
        q = q.where(or_(CrmTask.done.is_(False), CrmTask.done_at >= utcnow() - timedelta(days=14)))
    if responsible:
        q = q.where(CrmTask.responsible_id == responsible)
    rows = await session.execute(q.order_by(CrmTask.done, CrmTask.due_at).limit(1000))
    return [task_json(sc, t, name) for t, name in rows]


CONTACT_SORTS = ("updated", "new", "name", "leads")


async def contacts_list(session: AsyncSession, q: str = "", limit: int = 300, *, sort: str = "", has: str = "") -> list[dict]:
    stmt = select(CrmContact).where(CrmContact.deleted.is_(False))
    n_leads = (select(func.count(CrmLead.id)).where(CrmLead.contact_id == CrmContact.id, CrmLead.deleted.is_(False))
               .correlate(CrmContact).scalar_subquery())
    if has in ("lead", "nolead"):
        stmt = stmt.where(n_leads > 0 if has == "lead" else n_leads == 0)
    elif has == "tg":
        stmt = stmt.where(or_(CrmContact.tg_id.is_not(None), CrmContact.telegram.is_not(None)))
    elif has == "ig":
        stmt = stmt.where(CrmContact.ig_id.is_not(None))
    elif has == "nophone":
        stmt = stmt.where(CrmContact.phone_tail.is_(None))
    order = {"name": (func.lower(CrmContact.name), CrmContact.id), "new": (CrmContact.created_at.desc(), CrmContact.id.desc()),
             "leads": (n_leads.desc(), CrmContact.updated_at.desc())}.get(sort, (CrmContact.updated_at.desc(),))
    s = (q or "").strip()
    if s:
        like = f"%{s.casefold()}%"
        d = phones.digits(s)
        conds = [func.lower(CrmContact.name).like(like), func.lower(CrmContact.telegram).like(like),
                 func.lower(CrmContact.email).like(like)]
        if len(d) >= 3:
            conds.append(CrmContact.phone_tail.like(f"%{d[-9:]}%"))
        stmt = stmt.where(or_(*conds))
    rows = list(await session.scalars(stmt.order_by(*order).limit(limit)))
    counts = dict((await session.execute(select(CrmLead.contact_id, func.count()).where(
        CrmLead.contact_id.in_([c.id for c in rows]), CrmLead.deleted.is_(False)).group_by(CrmLead.contact_id))).all()) \
        if rows else {}
    return [{**contact_json(c), "leads": counts.get(c.id, 0)} for c in rows]


async def contact_card(session: AsyncSession, sc: Schema, c: CrmContact) -> dict:
    leads = list(await session.scalars(select(CrmLead).where(CrmLead.contact_id == c.id, CrmLead.deleted.is_(False))
                                       .order_by(CrmLead.updated_at.desc())))
    return {**contact_json(c), "leads": [{"id": x.id, "name": x.name, "price": x.price, "updated_at": iso(x.updated_at),
                                          "status": sc.stages[x.stage_id].name if x.stage_id in sc.stages else ""}
                                         for x in leads]}


async def update_contact(session: AsyncSession, actor: User | None, c: CrmContact, *, name: str | None = None,
                         phones_text: str | None = None, telegram: str | None = None, email: str | None = None) -> bool:
    changed = False
    if name is not None and name.strip() and name.strip() != c.name:
        c.name, changed = name.strip()[:200], True
    if phones_text is not None:
        items = [x.strip() for x in str(phones_text).replace(",", "\n").splitlines() if x.strip()]
        before = list(c.phones or [])
        set_phones(c, items)
        changed = changed or before != list(c.phones or [])
    if telegram is not None and tg_handle(telegram) != c.telegram:
        c.telegram, changed = tg_handle(telegram), True
    if email is not None and (email.strip() or None) != c.email:
        c.email, changed = email.strip()[:200] or None, True
    if changed:
        c.updated_at = utcnow()
    return changed


async def chats(session: AsyncSession, sc: Schema, viewer: User, *, unread_only: bool = False) -> list[dict]:
    """Chatlar: oxirgi yozishmasi bor lidlar (yangilari tepada)."""
    q = select(CrmLead).where(CrmLead.deleted.is_(False), CrmLead.last_msg_at.is_not(None))
    if unread_only:
        q = q.where(CrmLead.unread > 0)
    leads = list(await session.scalars(q.order_by(CrmLead.last_msg_at.desc()).limit(300)))
    oo = await own_only(session)
    leads = [x for x in leads if _visible(x, sc, viewer, oo)]
    contacts = await _contacts(session, {x.contact_id for x in leads if x.contact_id})
    last: dict[int, CrmMessage] = {}
    if leads:
        sub = (select(CrmMessage.lead_id, func.max(CrmMessage.id).label("mid"))
               .where(CrmMessage.lead_id.in_([x.id for x in leads])).group_by(CrmMessage.lead_id).subquery())
        for m in await session.scalars(select(CrmMessage).join(sub, CrmMessage.id == sub.c.mid)):
            last[m.lead_id] = m
    out = []
    for x in leads:
        m = last.get(x.id)
        st = sc.stages.get(x.stage_id)
        c = contacts.get(x.contact_id or 0)
        out.append({"lead_id": x.id, "name": (c.name if c else "") or x.name, "unread": x.unread, "channel": m.channel if m else x.channel,
                    "text": (m.text if m else "")[:160], "dir": m.direction if m else None, "at": iso(x.last_msg_at),
                    "stage": st.name if st else "", "stage_color": st.color if st else None,
                    "unsorted": bool(st and st.kind == UNSORTED), "responsible": sc.name_of(x.responsible_id),
                    "channel_name": CHANNELS.get((m.channel if m else x.channel) or "", "")})
    return out


# ================================================================ hisobot
def _pct(a: float, b: float) -> float:
    return round(100.0 * a / b, 1) if b else 0.0


def _money(v: Any) -> float:
    try:
        return float(_num(v)) if v not in (None, "") else 0.0
    except ValueError:
        return 0.0


async def report(session: AsyncSession, sc: Schema, *, pipeline_id: int | None, start: datetime | None,
                 end: datetime | None, responsible: int | None = None, source: str = "", course: str = "") -> dict:
    sales_ids = [p.id for p in sc.sales()]  # hisobot — sotuv voronkalari bo'yicha (o'quvchilar/o'qituvchilarsiz)
    if pipeline_id not in sales_ids:
        pipeline_id = None
    q = select(CrmLead).where(CrmLead.deleted.is_(False),
                              CrmLead.pipeline_id == pipeline_id if pipeline_id else CrmLead.pipeline_id.in_(sales_ids))
    if responsible is not None:  # 0 — mas'uli yo'q lidlar
        q = q.where(CrmLead.responsible_id == responsible if responsible else CrmLead.responsible_id.is_(None))
    all_leads = list(await session.scalars(q))
    cf, sf = sc.f("course"), sc.f("source")
    for f, want in ((cf, course), (sf, source)):
        if f and want:
            all_leads = [x for x in all_leads if str((x.fields or {}).get(str(f.id))) == want]
    now = utcnow()

    def kind(x: CrmLead) -> str:
        s = sc.stages.get(x.stage_id)
        return s.kind if s else OPEN

    def in_period(x: CrmLead) -> bool:
        return (not start or x.created_at >= start) and (not end or x.created_at < end)

    def closed_in_period(x: CrmLead) -> bool:
        ref = x.closed_at or x.updated_at
        return (not start or ref >= start) and (not end or ref < end)

    trial_codes = {"trial_set", "trial_done"}

    def had_trial(x: CrmLead) -> bool:
        s = sc.stages.get(x.stage_id)
        return (opt_key(sc, x, "trial_status") in ("scheduled", "done", "missed") or bool(get_val(sc, x, "trial_date"))
                or bool(s and s.code in trial_codes))

    def trial_done(x: CrmLead) -> bool:
        return opt_key(sc, x, "trial_status") == "done" or (kind(x) == WON and had_trial(x))

    period = [x for x in all_leads if in_period(x)]
    won = [x for x in all_leads if kind(x) == WON and closed_in_period(x)]
    lost = [x for x in all_leads if kind(x) == LOST and closed_in_period(x)]
    trials = [x for x in period if had_trial(x)]
    paid = lambda x: _money(get_val(sc, x, "paid_amount"))
    debt = lambda x: _money(get_val(sc, x, "debt_amount"))
    revenue = sum(paid(x) for x in won)
    avg = (sum(x.price or paid(x) for x in won) / len(won)) if won else 0
    kpi = {"leads": len(period), "trials": len(trials), "trials_done": len([x for x in period if trial_done(x)]),
           "won": len(won), "lost": len(lost), "conv_lead_won": _pct(len([x for x in period if kind(x) == WON]), len(period)),
           "conv_trial_won": _pct(len([x for x in trials if kind(x) == WON]), len(trials)),
           "revenue": revenue, "debt": sum(debt(x) for x in all_leads if kind(x) == WON), "avg_check": avg,
           "open": len([x for x in all_leads if kind(x) in (OPEN, UNSORTED)]),
           "unsorted": len([x for x in all_leads if kind(x) == UNSORTED])}

    funnel = []
    for p in ([sc.pipeline(pipeline_id)] if pipeline_id else sc.sales()):
        if not p:
            continue
        for s in sc.stages_of(p.id):
            items = [x for x in all_leads if x.stage_id == s.id and (s.kind not in CLOSED or closed_in_period(x))]
            funnel.append({"name": s.name, "pipeline": p.name, "color": s.color, "count": len(items),
                           "sum": sum(x.price for x in items), "closed": s.kind in CLOSED, "kind": s.kind})

    mgr: dict[str, dict] = defaultdict(lambda: {"leads": 0, "trials": 0, "won": 0, "lost": 0, "revenue": 0.0})
    for x in period:
        m = mgr[sc.name_of(x.responsible_id) or "Biriktirilmagan"]
        m["leads"] += 1
        m["trials"] += int(had_trial(x))
    for x in won:
        m = mgr[sc.name_of(x.responsible_id) or "Biriktirilmagan"]
        m["won"] += 1
        m["revenue"] += paid(x)
    for x in lost:
        mgr[sc.name_of(x.responsible_id) or "Biriktirilmagan"]["lost"] += 1
    managers = sorted(({"name": k, **v, "conv": _pct(v["won"], v["leads"])} for k, v in mgr.items()), key=lambda r: -r["leads"])

    def group(code: str, fallback: str = "Ko'rsatilmagan") -> list[dict]:
        g: dict[str, dict] = defaultdict(lambda: {"leads": 0, "won": 0})
        for x in period:
            k = text_of(sc, x, code) or (CHANNELS.get(x.channel or "", "") if code == "source" else "") or fallback
            g[k]["leads"] += 1
            g[k]["won"] += int(kind(x) == WON)
        return sorted(({"name": k, **v, "conv": _pct(v["won"], v["leads"])} for k, v in g.items()), key=lambda r: -r["leads"])

    loss = Counter(text_of(sc, x, "loss_reason") or "Sabab ko'rsatilmagan" for x in lost).most_common()
    teachers: Counter = Counter()
    for x in all_leads:
        if kind(x) == WON and opt_key(sc, x, "student_status") in (None, "active"):
            t = text_of(sc, x, "teacher")
            if t:
                teachers[t] += 1

    def ts(x: CrmLead, code: str) -> datetime | None:
        v = get_val(sc, x, code)
        if not v:
            return None
        try:
            return datetime.fromisoformat(str(v)) if "T" in str(v) else datetime.combine(date.fromisoformat(str(v)), datetime.min.time())
        except ValueError:
            return None

    upcoming = sorted(({"id": x.id, "name": x.name, "when": iso(ts(x, "trial_date")), "manager": sc.name_of(x.responsible_id),
                        "course": text_of(sc, x, "course")}
                       for x in all_leads if kind(x) != LOST and ts(x, "trial_date")
                       and now - timedelta(hours=1) <= ts(x, "trial_date") <= now + timedelta(days=7)), key=lambda r: r["when"])
    ending = sorted(({"id": x.id, "name": x.name, "end": iso(ts(x, "end_date")), "teacher": text_of(sc, x, "teacher"),
                      "course": text_of(sc, x, "course")}
                     for x in all_leads if kind(x) == WON and opt_key(sc, x, "student_status") in (None, "active")
                     and ts(x, "end_date") and now - timedelta(days=1) <= ts(x, "end_date") <= now + timedelta(days=14)),
                    key=lambda r: r["end"])
    debtors = sorted(({"id": x.id, "name": x.name, "debt": debt(x), "paid": paid(x), "status": text_of(sc, x, "pay_status")}
                      for x in all_leads if debt(x) > 0 or opt_key(sc, x, "pay_status") in ("partial", "debt")),
                     key=lambda r: -r["debt"])
    stale = sorted(({"id": x.id, "name": x.name, "status": sc.stages[x.stage_id].name if x.stage_id in sc.stages else "",
                     "days": (now - x.updated_at).days, "manager": sc.name_of(x.responsible_id)}
                    for x in all_leads if kind(x) == OPEN and now - x.updated_at > timedelta(days=3)),
                   key=lambda r: -r["days"])
    return {"kpi": kpi, "funnel": funnel, "managers": managers, "courses": group("course"), "sources": group("source"),
            "loss_reasons": [{"name": n, "count": c} for n, c in loss],
            "teachers": [{"name": n, "count": c} for n, c in teachers.most_common()],
            "upcoming_trials": upcoming, "ending": ending, "debtors": debtors[:50], "stale": stale[:50],
            "stale_total": len(stale), "pipelines": [x for x in pipelines_json(sc) if not x["code"]],
            "opts": {"managers": sc.staff_options(Role.SALES), "courses": list(cf.options or []) if cf else [],
                     "sources": list(sf.options or []) if sf else []}}


def platform_view(u: User | None) -> dict | None:
    if u is None:
        return None
    return {"id": u.id, "name": u.full_name, "status": u.status, "phone": u.phone, "source": u.source, "tg": bool(u.tg_id)}
