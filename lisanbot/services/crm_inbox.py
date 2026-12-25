"""CRM'ga lidlar va ma'lumotlar qayerdan keladi (amoCRM'ga qayerdan kelgan bo'lsa — endi shu yerga).

1. **Platforma** — Telegram bot (/start + raqam), reklama havolalari (/go → bot anketasi), Google jadval
   (Meta lid formalari), panelda qo'lda qo'shilgan lid: hammasi avtomatik voronkaga tushadi. Platformadagi
   holat o'zgarsa (sinov belgilandi / o'tdi / rozi bo'ldi / to'ladi / yo'qotildi) — lid ham shu bosqichga suriladi.
   Ilovadagi kurs sahifasida «Menejerdan so'rash» bosgan odam ham — lid (yordam murojaati emas).
2. **IP telefoniya** (RingCentral, Quo, Twilio) — qo'ng'iroq lid tarixiga yoziladi; bazada yo'q raqam bilan
   suhbat — yangi lid, qabul qilingach «IP telefoniya» ustuniga o'tadi.
3. **Sayt formasi / Tilda / Make / Zapier** — ``POST /webhooks/crm/form/<kalit>`` (JSON yoki oddiy forma).
4. **Telegram biznes akkaunt** (Whatcrm o'rniga) — akkauntga yozgan yangi mijoz «Saralanmagan»ga tushadi,
   yozishma lid kartasida; javob panelning o'zidan yuboriladi (Telegram Premium → Biznes → Chat-botlar).
   Lid **bo'lmaydi**: xodim va o'qituvchilar (platformadagi Telegram'i bo'yicha), o'qiyotgan o'quvchilar,
   botga ulangan akkauntlarning o'zi, «Shaxsiy chat» deb belgilanganlar. «Reklama so'zlari» yozilgan bo'lsa —
   yangi suhbat faqat shu so'zlardan biri bilan boshlansa lid bo'ladi (Instagram reklamasidagi tayyor matn).
5. **Instagram Direct** — bitta token bilan to'g'ridan-to'g'ri (``services/instagram.py``); **Messenger va
   Facebook/Instagram lid formalari** — sahifa tokeni bilan. Ikkalasining webhooki bitta: ``/webhooks/meta``
   (Meta ilovasi kerak — ISHGA_TUSHIRISH.md, 5m).

Qayerdan kelsa ham har bir yangi lid avval **«Saralanmagan»**ga tushadi; xodim qabul qilgach manbasiga mos
ustunga o'tadi (Instagram, Telegram, IP telefoniya, Yangi lead) yoki rad etiladi.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
import time
from datetime import datetime, timedelta
from typing import Any

import aiohttp
from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..i18n import t
from ..models import (
    ContactAttempt,
    CrmContact,
    CrmLead,
    CrmMessage,
    CrmNote,
    CrmPipeline,
    CrmTask,
    Enrollment,
    Lesson,
    PhoneCall,
    RelayMessage,
    Role,
    StudentStatus,
    Ticket,
    TrialForm,
    User,
)
from ..textutil import esc
from . import crm as C
from . import instagram, phones
from .core import Ctx, get_setting, notify, notify_roles, put_setting
from .perms import own_leads

log = logging.getLogger(__name__)

SINCE_KEY = "crm_platform_since"
CALLS_KEY = "crm_calls_last"
FORM_KEY = "crm_form_secret"
META_VERIFY_KEY = "crm_meta_verify"
META_CONN_KEY = "crm_meta_connect"  # oxirgi «Avtomatik ulash» natijasi
TG_BIZ_KEY = "crm_tg_business"
TG_BIZ_ALL = "crm_tg_business_all"  # {ulanish id: akkaunt} — bitta botga bir nechta Telegram akkaunt
TG_KEYWORDS_KEY = "crm_tg_keywords"  # ["Instagramdan yozyapman", …] — bo'sh bo'lsa har bir yangi suhbat murojaat
ASK_ADOPT_KEY = "crm_course_tickets"  # ilovadagi kurs so'rovlari murojaatdan lidga bir marta o'tkazilgan
SELF_BOOKED_KEY = "crm_self_booked_back"  # o'zi yozilib, qabul qilinmay o'tib ketgan lidlar bir marta qaytarilgan
ARRIVED_KEY = "crm_arrived_at"  # avval ochilgan kartalarga lid haqiqatda kelgan sana bir marta yozilgan
PER_CYCLE = 50
STUDENTS_SYNC_KEY = "crm_students_sync"  # «O'qiyotgan o'quvchilar» voronkasi oxirgi yangilangan vaqt
STUDENTS_SYNC_EVERY = timedelta(minutes=5)
RENEW_LESSONS = 2  # shuncha yoki kamroq to'langan dars qolsa — «Paket tugayapti»
LIVE = (StudentStatus.ACTIVE, StudentStatus.FROZEN, StudentStatus.SUSPENDED)  # o'qiyotganlar (karta ochiladi)
# o'quvchi kartasiga sotuv lididan ko'chiriladigan maydonlar
STUDENT_COPY = ("gender", "age", "address", "job", "source", "course", "level", "teacher", "start_date", "weekdays",
                "lesson_time")

# platformadagi holat → voronka bosqichi (kod bo'yicha). Faqat oldinga suriladi.
STATUS_STAGE = {StudentStatus.TRIAL: "trial_set", StudentStatus.TRIAL_DONE: "trial_done",
                StudentStatus.AGREED: "wait_pay", StudentStatus.ACTIVE: "won", StudentStatus.LOST: "lost"}
STATUS_TEXT = {StudentStatus.LEAD: "lid", StudentStatus.TRIAL: "sinov darsi belgilandi",
               StudentStatus.TRIAL_DONE: "sinov darsi o'tdi", StudentStatus.AGREED: "darslarga rozi bo'ldi",
               StudentStatus.ACTIVE: "to'lov qildi — faol o'quvchi", StudentStatus.LOST: "yo'qotildi",
               StudentStatus.FROZEN: "muzlatildi", StudentStatus.SUSPENDED: "to'lov kutilmoqda (to'xtatilgan)",
               StudentStatus.ENDED: "kursni tugatdi"}


def secret_ok(given: str, expected: str | None) -> bool:
    return bool(expected) and secrets.compare_digest((given or "").encode(), str(expected).encode())


async def secret(session: AsyncSession, key: str, rotate: bool = False) -> str:
    """Webhook kaliti — bazada saqlanadi (panelda ko'rinadi, «Yangilash» bilan almashtiriladi)."""
    v = await get_setting(session, key)
    if not v or rotate:
        v = secrets.token_urlsafe(18)
        try:
            async with session.begin_nested():
                await put_setting(session, key, v)
        except IntegrityError:  # sahifa ikki oynada birdan ochildi — kalitni ikkinchisi yozib ulgurgan
            v = await get_setting(session, key)
    return v


# ================================================================ umumiy kirish nuqtasi
async def notify_lead(session: AsyncSession, sc: C.Schema, lead: CrmLead, text: str, dedup: str) -> None:
    if lead.responsible_id and lead.responsible_id in sc.people:
        await notify(session, sc.people[lead.responsible_id], text, dedup=dedup)
    else:
        await notify_roles(session, [Role.SALES], text, dedup=dedup)


async def intake(session: AsyncSession, ctx: Ctx, *, name: str | None = None, phone: str | None = None,
                 email: str | None = None, telegram: str | None = None, tg_id: int | None = None,
                 ig_id: str | None = None, source: str | None = None, course: str | None = None,
                 channel: str = "form", utm: dict | None = None, answers: dict | None = None, note: str | None = None,
                 lang: str | None = None, user: User | None = None, sales_only: bool = False,
                 responsible_id: int | None = None, sc: C.Schema | None = None) -> tuple[CrmLead, bool]:
    """Tashqaridan kelgan murojaat → kontakt + lid («Saralanmagan»da). Shu odamning ochiq lidi bo'lsa — yangisi
    ochilmaydi, mavjudiga izoh yoziladi (amoCRM'dagi dublikat tozalagich o'rniga). (lid, yangi_yaratildimi).
    ``sales_only`` — o'qiyotgan o'quvchining kartasi hisobga olinmaydi (boshqa kurs so'radi — bu yangi savdo)."""
    sc = sc or await C.load_schema(session, ctx.tz)
    c = await C.upsert_contact(session, name=name, phone=phone, telegram=telegram, email=email, tg_id=tg_id,
                               ig_id=ig_id, user_id=user.id if user else None)
    lines = [f"{k}: {v}" for k, v in (answers or {}).items() if v not in (None, "")]
    if note:
        lines.insert(0, note)
    old = await C.open_lead_of(session, c.id, sales_only=sales_only)
    if old is not None:
        if user and not old.user_id:
            old.user_id = user.id
            old.platform_status = user.status
        if utm and not old.utm:
            old.utm = utm
        vals = dict(old.fields or {})
        C.put_text(sc, vals, "source", source)
        C.put_text(sc, vals, "course", course)
        old.fields = vals
        await C.add_note(session, None, old, "Takroriy murojaat · " + C.CHANNELS.get(channel, channel)
                         + ("\n" + "\n".join(lines) if lines else ""))
        return old, False
    vals: dict[str, Any] = {}
    C.put_text(sc, vals, "source", source)
    C.put_text(sc, vals, "course", course)
    p = C.target_pipeline(sc, lang)
    if p is None:
        raise C.CrmError("Voronka yo'q")
    lead = await C.create_lead(session, sc, None, name=name or c.name or phone or "Murojaat", contact=c, pipeline_id=p.id,
                               values=vals, channel=channel, utm=utm or None,
                               user_id=user.id if user else None, note="\n".join(lines) or None, unsorted=True,
                               responsible_id=responsible_id if responsible_id in sc.people else None)
    if user:
        lead.platform_status = user.status
    await session.flush()
    return lead, True


# ================================================================ 1. platforma lidlari va holati
def _channel_of(u: User, origin: list[dict]) -> str:
    if origin and not origin[0].get("via") and origin[0].get("form") is not None:
        return "sheet"
    return "bot" if u.tg_id else ("sheet" if origin else "platform")


def _arrived(u: User, origin: list[dict]) -> datetime:
    """Lid qachon kelgan: anketani to'ldirgan yoki botga yozilgan vaqti (karta keyinroq ochilgan bo'lsa ham). Sotuv va marketing
    hisobotlari lidni shu kunga yozadi."""
    ats = [datetime.fromisoformat(o["at"].removesuffix("Z")) for o in origin if o.get("at")]
    return min([u.created_at, *ats])


async def fix_arrival(session: AsyncSession, sc: C.Schema) -> int:
    """Bir marta: platformadan ochilgan eski kartalar sanasi — lid haqiqatda kelgan kun (jadval keyin ulangan bo'lsa,
    hamma lid ulangan kunga yozilib qolgan edi). Kartadagi boshqa hech narsa o'zgarmaydi."""
    from . import leadfeed

    if await get_setting(session, ARRIVED_KEY):
        return 0
    await put_setting(session, ARRIVED_KEY, 1)
    seen, n = set(), 0
    for lead, u in (await session.execute(select(CrmLead, User).join(User, User.id == CrmLead.user_id).where(
            CrmLead.pipeline_id.in_([p.id for p in sc.sales()] or [0]), User.role == Role.STUDENT).order_by(CrmLead.id))).all():
        first = u.id not in seen  # keyingi kartalar — qayta murojaat, o'z sanasida qoladi
        seen.add(u.id)
        if not first or lead.deleted or lead.channel not in ("bot", "sheet", "platform") or u.source == "import":
            continue
        at = _arrived(u, await leadfeed.lead_origin(session, u.id))
        if at < lead.created_at - timedelta(hours=1):
            lead.created_at = at
            n += 1
    return n


async def push_platform(session: AsyncSession, ctx: Ctx, sc: C.Schema) -> int:
    """Platformadagi voronka lidlari (bot, reklama, jadval, qo'lda) CRM'da ham bo'lsin."""
    from . import leadfeed

    coded = select(CrmPipeline.id).where(CrmPipeline.code.is_not(None))
    linked = exists().where(CrmLead.user_id == User.id, CrmLead.deleted.is_(False), CrmLead.pipeline_id.not_in(coded))
    rows = list(await session.scalars(select(User).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.status.in_(StudentStatus.PIPELINE), ~linked)
        .order_by(User.id).limit(PER_CYCLE)))
    n = 0
    for u in rows:
        try:
            org = await leadfeed.lead_origin(session, u.id)
        except Exception:  # noqa: BLE001 — anketa ma'lumotisiz ham lid ochilsin
            org = []
        o = org[0] if org else {}
        utm = {k: v for k, v in (("campaign", o.get("campaign")), ("adset", o.get("adset")), ("ad", o.get("ad")),
                                  ("form", o.get("form")), ("platform", o.get("platform"))) if v}
        course = u.course.name if u.course else None
        lead, made = await intake(session, ctx, name=u.full_name, phone=u.phone, telegram=u.tg_username,
                                  tg_id=None, source=u.source, course=course, channel=_channel_of(u, org), utm=utm,
                                  answers=o.get("answers") or None, lang=u.lang if u.lang == "ru" else None, user=u,
                                  note=f"Platformadan · manba: {u.source or '—'}", responsible_id=u.sales_id, sc=sc)
        vals = dict(lead.fields or {})
        C.put_text(sc, vals, "level", u.level)
        if u.state:
            C.put_text(sc, vals, "address", u.state)
        C.put_text(sc, vals, "job", u.profession)
        lead.fields = vals
        if made:
            lead.created_at = min(lead.created_at, _arrived(u, org))
        if made and not lead.responsible_id and u.sales_id in sc.people:
            lead.responsible_id = u.sales_id
        n += int(made)
    return n


async def mirror_status(session: AsyncSession, ctx: Ctx, sc: C.Schema) -> int:
    """Platformadagi holat o'zgarsa — lid bosqichi ham suriladi (faqat oldinga) va tarixga yoziladi.
    Faqat sotuv voronkalarida: o'quvchilar va o'qituvchilar voronkasini ``sync_students`` / qo'lda yuritiladi."""
    coded = [p.id for p in sc.pipelines if p.code]
    rows = await session.execute(select(CrmLead, User).join(User, User.id == CrmLead.user_id).where(
        CrmLead.deleted.is_(False), CrmLead.user_id.is_not(None), CrmLead.pipeline_id.not_in(coded or [0]),
        (CrmLead.platform_status.is_(None)) | (CrmLead.platform_status != User.status)).limit(200))
    n = 0
    for lead, u in rows:
        if lead.platform_status == u.status:
            continue
        was, lead.platform_status = lead.platform_status, u.status
        await C.add_note(session, None, lead, f"Platformada: {STATUS_TEXT.get(u.status or '', u.status or '—')}")
        if was in (*LIVE, StudentStatus.ENDED):
            continue  # lid ochilganda allaqachon o'quvchi edi (boshqa kurs so'ragan) — bu holat eski kursiga tegishli
        code = STATUS_STAGE.get(u.status or "")
        cur = sc.stages.get(lead.stage_id)
        target = sc.stage_by_code(lead.pipeline_id, code) if code else None
        if not target or not cur or target.id == cur.id:
            continue
        if cur.kind == C.WON and target.kind != C.WON:
            continue  # to'lagan lid orqaga qaytmaydi
        if cur.kind == C.LOST and target.kind != C.WON:
            continue
        if target.kind == C.OPEN and cur.kind == C.OPEN and target.sort <= cur.sort:
            continue
        if target.kind == C.OPEN and cur.kind == C.UNSORTED and await self_booked(session, u.id):
            continue  # botda kursni tanlab, vaqtni o'zi belgiladi — xodim qabul qilguncha saralanmaganda turadi
        if target.kind == C.OPEN and cur.kind == C.UNSORTED and not lead.responsible_id:
            if u.sales_id not in sc.people:
                continue  # hali hech kim olmagan: saralanmaganda turadi, qabul qilinganda shu bosqichga o'tadi
            lead.responsible_id = u.sales_id
        reason = "platformadan"
        if target.kind == C.LOST and u.lost_reason:
            reason += f": {u.lost_reason}"
        await C.move(session, sc, None, lead, target.pipeline_id, target.id, system=True, reason=reason)
        n += 1
    return n


async def self_booked(session: AsyncSession, user_id: int) -> bool:
    """Sinov vaqtini xodim emas, odamning o'zi (bot yoki ilovada) tanlaganmi."""
    return bool(await session.scalar(select(TrialForm.id).where(
        TrialForm.user_id == user_id, TrialForm.lesson_id.is_not(None), TrialForm.booked_at.is_not(None)).limit(1)))


async def to_unsorted(session: AsyncSession, sc: C.Schema, lead: CrmLead, reason: str) -> bool:
    """Ochiq lidni «Saralanmagan»ga qaytarish. Qaysi ustundan kelgani tarixda qoladi — qabul qilinsa, o'sha yerga qaytadi."""
    cur, st = sc.stages.get(lead.stage_id), sc.kind_stage(lead.pipeline_id, C.UNSORTED)
    if st is None or cur is None or cur.kind != C.OPEN:
        return False
    return await C.move(session, sc, None, lead, st.pipeline_id, st.id, system=True, reason=reason)


async def return_self_booked(session: AsyncSession, sc: C.Schema) -> int:
    """Bir marta: botda kurs tanlab, sinovga o'zi yozilgan, lekin hech bir xodim ko'rmasdan «Sinov darsi belgilandi»ga o'tib
    ketgan lidlar «Saralanmagan»ga qaytadi. Xodim tekkan (mas'uli, izohi, vazifasi, javobi bor) lidlarga tegilmaydi."""
    if await get_setting(session, SELF_BOOKED_KEY):
        return 0
    await put_setting(session, SELF_BOOKED_KEY, 1)
    stages = [s.id for p in sc.sales() if (s := sc.stage_by_code(p.id, "trial_set"))]
    rows = list(await session.execute(select(CrmLead, User).join(User, User.id == CrmLead.user_id).where(
        CrmLead.deleted.is_(False), CrmLead.stage_id.in_(stages or [0]), CrmLead.responsible_id.is_(None),
        User.sales_id.is_(None), User.status == StudentStatus.TRIAL,
        ~exists().where(CrmNote.lead_id == CrmLead.id, CrmNote.author_id.is_not(None)),
        ~exists().where(CrmTask.lead_id == CrmLead.id),
        ~exists().where(CrmMessage.lead_id == CrmLead.id, CrmMessage.direction == "out"),
        ~exists().where(ContactAttempt.student_id == User.id))))
    n = 0
    for lead, u in rows:
        if await self_booked(session, u.id):
            u.claimed_at = None
            n += await to_unsorted(session, sc, lead, "o'zi yozilgan, hali qabul qilinmagan")
    return n


async def sync_trial_dates(session: AsyncSession, sc: C.Schema) -> int:
    """Platformadagi sinov darsi vaqti lid kartasidagi «Sinov darsi kuni»ga: belgilansa yoki ko'chirilsa — yoziladi,
    bekor bo'lsa — o'chadi. Shunda «Saralanmagan»dagi lidda ham sinov qachonligi ko'rinib turadi."""
    f = sc.f("trial_date")
    if not f:
        return 0
    opened = [s.id for p in sc.sales() for s in sc.stages_of(p.id) if s.kind not in C.CLOSED]
    rows = await session.execute(select(CrmLead, Lesson.starts_at, Lesson.status).join(
        Lesson, Lesson.student_id == CrmLead.user_id).where(
        CrmLead.deleted.is_(False), CrmLead.stage_id.in_(opened or [0]), Lesson.kind == "trial",
        Lesson.starts_at >= utcnow() - timedelta(days=1)).order_by(Lesson.id))
    leads: dict[int, tuple[CrmLead, list[tuple[str, str]]]] = {}
    for lead, at, status in rows:
        leads.setdefault(lead.id, (lead, []))[1].append((at.isoformat(timespec="minutes"), status))
    n = 0
    for lead, items in leads.values():
        have, live = C.get_val(sc, lead, "trial_date"), [at for at, status in items if status != "cancelled"]
        if live and have != live[-1]:
            C._apply_fields(sc, lead, {str(f.id): live[-1]}, None, session)
        elif not live and have in {at for at, _ in items}:
            C._apply_fields(sc, lead, {str(f.id): None}, None, session)
        else:
            continue
        n += 1
    return n


async def take_claimed(session: AsyncSession, sc: C.Schema) -> int:
    """Xodim lidni platformada oldi («Olish», aloqa natijasi yoki qo'ng'iroq) — saralanmagandan ham o'zi chiqadi."""
    uns = [s.id for s in sc.stages.values() if s.kind == C.UNSORTED]
    rows = list(await session.execute(select(CrmLead, User).join(User, User.id == CrmLead.user_id).where(
        CrmLead.deleted.is_(False), CrmLead.stage_id.in_(uns or [0]), User.claimed_at.is_not(None),
        User.claimed_at > CrmLead.created_at, User.claimed_at >= CrmLead.stage_at).limit(100)))
    n = 0
    for lead, u in rows:
        if not lead.responsible_id and u.sales_id in sc.people:
            lead.responsible_id = u.sales_id
        try:
            await C.accept(session, sc, None, lead, await accept_stage(session, sc, lead), reason="xodim oldi")
        except C.CrmError:
            continue
        n += 1
    return n


async def sync_person(session: AsyncSession, u: User, name: str | None, phone: str | None, telegram: str | None) -> None:
    """Platformada odamning ismi, telefoni yoki Telegram'i tuzatildi — CRM kontakti va kartalari ham yangilanadi
    (CRM'da qo'lda boshqacha yozilgan qiymatga tegilmaydi: faqat eski platforma qiymati almashtiriladi)."""
    ids = set(await session.scalars(select(CrmLead.contact_id).where(CrmLead.user_id == u.id, CrmLead.contact_id.is_not(None))))
    for c in await session.scalars(select(CrmContact).where((CrmContact.user_id == u.id) | CrmContact.id.in_(ids or {0}))):
        if u.full_name != name and c.name in ("", name):
            c.name = u.full_name[:200]
        nums = list(c.phones or [])
        if u.phone and phones.tail(u.phone) != phones.tail(phone):
            old = phones.tail(phone)
            C.set_phones(c, [u.phone, *[x for x in nums if phones.tail(x) not in (old, phones.tail(u.phone))]])
        if u.tg_username and c.telegram in (None, C.tg_handle(telegram)):
            c.telegram = C.tg_handle(u.tg_username)
        c.updated_at = utcnow()
    if u.full_name != name:
        for x in await session.scalars(select(CrmLead).where(CrmLead.user_id == u.id, CrmLead.name == name)):
            x.name = u.full_name[:200]


async def accept_stage(session: AsyncSession, sc: C.Schema, lead: CrmLead) -> int | None:
    """Qabul qilingan lid qayerga: platformada sinov belgilab ulgurgan bo'lsa — o'sha bosqichga; saralanmaganga boshqa
    ustundan qaytgan bo'lsa — o'sha ustuniga (ikkalasidan oldinrog'iga), aks holda manbasiga qarab (None)."""
    code = STATUS_STAGE.get(lead.platform_status or "") if lead.user_id else None
    last = await session.scalar(select(CrmNote).where(CrmNote.lead_id == lead.id, CrmNote.kind == "stage")
                                .order_by(CrmNote.id.desc()).limit(1))
    meta = (last.meta or {}) if last else {}
    was = sc.stages.get(meta.get("from")) if meta.get("to") == lead.stage_id else None
    found = [st for st in (sc.stage_by_code(lead.pipeline_id, code) if code else None, was)
             if st and st.kind == C.OPEN and not st.archived and st.pipeline_id == lead.pipeline_id]
    return max(found, key=lambda st: st.sort).id if found else None


async def claim_platform(session: AsyncSession, ctx: Ctx, actor: User, lead: CrmLead) -> None:
    """Voronkada qabul qilingan lid platformada ham «olingan» bo'ladi (15 daqiqalik nazorat vazifasi yopiladi)."""
    from . import sales

    u = await session.get(User, lead.user_id) if lead.user_id else None
    if u is None or u.status not in StudentStatus.PIPELINE or (own_leads(actor) and u.sales_id not in (None, actor.id)):
        return
    await sales.claim(session, ctx, actor, u)


# ================================================================ 1a. ilovadan kurs haqida savol
async def _user_contact(session: AsyncSession, u: User) -> CrmContact:
    c = await session.scalar(select(CrmContact).where(CrmContact.user_id == u.id, CrmContact.deleted.is_(False))
                             .order_by(CrmContact.id.desc()).limit(1))
    if c is None:
        cid = await session.scalar(select(CrmLead.contact_id).where(CrmLead.user_id == u.id, CrmLead.deleted.is_(False),
                                                                    CrmLead.contact_id.is_not(None))
                                   .order_by(CrmLead.id.desc()).limit(1))
        c = await session.get(CrmContact, cid) if cid else None
    return c or await C.upsert_contact(session, name=u.full_name, phone=u.phone, telegram=u.tg_username, user_id=u.id)


async def course_interest(session: AsyncSession, ctx: Ctx, u: User, course: str | None, text: str,
                          at: datetime | None = None) -> tuple[CrmLead, bool]:
    """Ilovada kurs sahifasidan «Menejerdan so'rash»: yordam murojaati emas — sotuv lidi («Saralanmagan»da).
    Matn lid kartasidagi chatga tushadi, menejer javobi odamga bot orqali boradi. Odamning ochiq lidi boshqa ustunda
    (masalan, sinov darsi belgilangan) bo'lsa — ikkinchi lid ochilmaydi, o'sha lidning o'zi «Saralanmagan»ga qaytadi."""
    sc = await C.load_schema(session, ctx.tz)
    c = await _user_contact(session, u)
    lead = await C.open_lead_of(session, c.id, sales_only=True) or await session.scalar(
        select(CrmLead).where(CrmLead.user_id == u.id, CrmLead.deleted.is_(False),
                              CrmLead.pipeline_id.in_([p.id for p in sc.sales()] or [0]),
                              CrmLead.stage_id.in_([s.id for s in sc.stages.values() if s.kind not in C.CLOSED] or [0]))
        .order_by(CrmLead.id.desc()).limit(1))
    made = lead is None
    if lead is None:
        p = C.target_pipeline(sc, u.lang if u.lang == "ru" else None)
        if p is None:
            raise C.CrmError("Voronka yo'q")
        vals: dict[str, Any] = {}
        C.put_text(sc, vals, "source", "Telegram")
        C.put_text(sc, vals, "course", course)
        C.put_text(sc, vals, "level", u.level)
        lead = await C.create_lead(session, sc, None, name=u.full_name, contact=c, pipeline_id=p.id, values=vals,
                                   channel="bot", user_id=u.id, unsorted=True,
                                   responsible_id=u.sales_id if u.sales_id in sc.people else None)
        lead.platform_status = u.status
    else:
        await to_unsorted(session, sc, lead, "ilovadan kurs so'radi")
    student = f" · {STATUS_TEXT[u.status]}" if u.status in (*LIVE, StudentStatus.ENDED) else ""
    await C.add_note(session, None, lead, f"Ilovadan kurs so'radi: {course or '—'}{student}")
    await bot_message(session, sc, lead, u, text, at=at)
    head = "📥 Yangi lid (ilovadan kurs so'radi)" if made else "💬 Lid ilovadan kurs so'radi"
    now = utcnow()
    if at is None:
        await notify_lead(session, sc, lead, f"{head}: {lead.name}" + (f" — {course}" if course else "")
                          + f"\n«{text[:200]}»\nPanel → CRM → Voronka",
                          dedup=f"crmask:{lead.id}:{now:%Y%m%d%H}{now.minute // 15}")
    return lead, made


async def bot_message(session: AsyncSession, sc: C.Schema, lead: CrmLead, u: User, text: str, *,
                      ext_id: str | None = None, at: datetime | None = None) -> CrmMessage:
    m = CrmMessage(lead_id=lead.id, channel="bot", direction="in", text=text[:8000],
                   chat_id=str(u.tg_id) if u.tg_id else None, ext_id=ext_id, created_at=at or utcnow())
    session.add(m)
    lead.unread = (lead.unread or 0) + 1
    lead.last_msg_at = m.created_at
    lead.updated_at = utcnow()
    await session.flush()
    return m


async def bot_chat_reply(session: AsyncSession, ctx: Ctx, u: User, text: str, message_id: int,
                         reply_to: int | None = None) -> CrmLead | None:
    """Odam menejerning bot orqali kelgan xabariga javob yozdi — lid kartasidagi chatga qo'shiladi.
    Reply bo'lsa — aynan o'sha xabar; oddiy matn bo'lsa — menejer oxirgi 3 kunda yozgan bo'lsa."""
    q = select(CrmMessage).where(CrmMessage.channel == "bot", CrmMessage.direction == "out", CrmMessage.status == "ok",
                                 CrmMessage.chat_id == str(u.tg_id))
    if reply_to:
        q = q.where(CrmMessage.ext_id == f"{u.tg_id}:{reply_to}")
    else:
        q = q.where(CrmMessage.created_at >= utcnow() - timedelta(days=3))
    last = await session.scalar(q.order_by(CrmMessage.id.desc()).limit(1))
    lead = await session.get(CrmLead, last.lead_id) if last else None
    if lead is None or lead.deleted:
        return None
    sc = await C.load_schema(session, ctx.tz)
    await bot_message(session, sc, lead, u, text, ext_id=f"{u.tg_id}:{message_id}")
    now = utcnow()
    await notify_lead(session, sc, lead, f"💬 Yangi xabar (bot): {lead.name}\n«{text[:200]}»\nPanel → CRM → Chatlar",
                      dedup=f"crmmsg:{lead.id}:{now:%Y%m%d%H}{now.minute // 15}")
    return lead


# Ilova o'zi yozib beradigan tayyor matn (3 tilda) — shu matn bilan ochilgan eski murojaatlar ham lidga aylanadi
_ASK_RE = re.compile(r"^\s*(?:«(?P<uz>[^»]{2,80})» kursi haqida batafsil bilmoqchiman"
                     r"|Хочу узнать подробнее о курсе «(?P<ru>[^»]{2,80})»"
                     r"|I['’]d like to know more about the [“\"](?P<en>[^”\"]{2,80})[”\"] course)\s*[.!]?\s*$", re.IGNORECASE)


async def adopt_course_tickets(session: AsyncSession, ctx: Ctx) -> int:
    """Bir marta: avval «Yozishmalar»ga yordam murojaati bo'lib tushgan kurs so'rovlari lidga o'tkaziladi.
    Faqat hali javob berilmagan va ichida boshqa savol yo'q murojaatlar."""
    from .tasks import close_by_ref

    if await get_setting(session, ASK_ADOPT_KEY):
        return 0
    await put_setting(session, ASK_ADOPT_KEY, 1)
    n = 0
    for tk in list(await session.scalars(select(Ticket).where(Ticket.status == "open", Ticket.first_response_at.is_(None)))):
        texts = list(dict.fromkeys(await session.scalars(select(RelayMessage.text).where(
            RelayMessage.kind == "ticket", RelayMessage.ticket_id == tk.id, RelayMessage.sender_id == tk.student_id)
            .order_by(RelayMessage.id))))
        hits = [_ASK_RE.match(x or "") for x in texts]
        u = await session.get(User, tk.student_id)
        if not texts or not all(hits) or u is None or u.role != Role.STUDENT or not u.is_active:
            continue
        for x, h in zip(texts, hits, strict=True):
            await course_interest(session, ctx, u, next(v for v in h.groups() if v), x, at=tk.opened_at)
        tk.status, tk.closed_at = "closed", utcnow()
        await close_by_ref(session, f"ticket:{tk.id}", None, "CRM'ga lid qilib o'tkazildi", kinds=("ticket",))
        n += 1
    return n


# ================================================================ 1b. o'qiyotgan o'quvchilar voronkasi
async def student_state(session: AsyncSession, u: User) -> str | None:
    """O'quvchining hozirgi holati → «O'qiyotgan o'quvchilar» bosqichi kodi (None — o'quvchi emas, tegilmaydi)."""
    from . import billing

    if not u.is_active:
        return "st_left"
    simple = {StudentStatus.FROZEN: "st_frozen", StudentStatus.SUSPENDED: "st_suspended",
              StudentStatus.ENDED: "st_ended", StudentStatus.LOST: "st_left"}
    if u.status in simple:
        return simple[u.status]
    if u.status != StudentStatus.ACTIVE:
        return None
    enr = await session.scalar(select(Enrollment).where(
        Enrollment.student_id == u.id, Enrollment.status.in_(("active", "pending_schedule")))
        .order_by(Enrollment.id.desc()).limit(1))
    if enr is None or enr.status != "active" or not await billing.charged_lessons(session, enr.id):
        return "st_new"  # hali birinchi darsi o'tmagan (yoki jadval tanlanmagan)
    if await billing.balance(session, enr.id) <= RENEW_LESSONS:
        return "st_renew"
    return "st_active"


async def _student_values(session: AsyncSession, sc: C.Schema, u: User) -> tuple[dict, CrmLead | None]:
    """Yangi o'quvchi kartasining maydonlari: sotuv lididan (kurs, ustoz, jadval…) + platformadagi kurs va ustoz."""
    sale = await session.scalar(select(CrmLead).where(
        CrmLead.user_id == u.id, CrmLead.deleted.is_(False),
        CrmLead.pipeline_id.in_([p.id for p in sc.sales()] or [0])).order_by(CrmLead.id.desc()).limit(1))
    vals: dict[str, Any] = {}
    for code in STUDENT_COPY:
        f = sc.f(code)
        if f and sale is not None and (sale.fields or {}).get(str(f.id)) not in (None, "", []):
            vals[str(f.id)] = sale.fields[str(f.id)]
    if u.course:
        C.put_text(sc, vals, "course", u.course.name)
    enr = await session.scalar(select(Enrollment).where(Enrollment.student_id == u.id)
                               .order_by(Enrollment.id.desc()).limit(1))
    tf = sc.f("teacher")
    if tf and enr is not None and enr.teacher_id in sc.people:
        vals[str(tf.id)] = enr.teacher_id
    sf = sc.f("start_date")
    if sf and enr is not None and enr.start_date and str(sf.id) not in vals:
        vals[str(sf.id)] = enr.start_date.isoformat()
    return vals, sale


async def sync_students(session: AsyncSession, ctx: Ctx, sc: C.Schema, now: datetime | None = None,
                        force: bool = False) -> dict:
    """«O'qiyotgan o'quvchilar» voronkasi: har bir o'qiyotgan o'quvchiga karta; holati o'zgarsa — karta o'zi
    tegishli bosqichga o'tadi (o'qiyapti / paket tugayapti / to'lov kutilmoqda / muzlatilgan / tugatdi / ketdi).
    Xodim kartani qo'lda boshqa bosqichga o'tkazsa — keyingi holat o'zgarishigacha shu yerda qoladi."""
    p = sc.coded(C.STUDENTS)
    if p is None:
        return {}
    now = now or utcnow()
    last = await get_setting(session, STUDENTS_SYNC_KEY)
    if not force and last:
        try:
            if now - datetime.fromisoformat(str(last)) < STUDENTS_SYNC_EVERY:
                return {}
        except ValueError:
            pass
    await put_setting(session, STUDENTS_SYNC_KEY, now.isoformat(timespec="seconds"))
    cards = {x.user_id: x for x in await session.scalars(select(CrmLead).where(
        CrmLead.pipeline_id == p.id, CrmLead.deleted.is_(False), CrmLead.user_id.is_not(None)))}
    users = list(await session.scalars(select(User).where(User.role == Role.STUDENT).where(
        ((User.is_active.is_(True)) & User.status.in_(LIVE)) | User.id.in_(list(cards) or [0])).order_by(User.id)))
    made = moved = 0
    for u in users:
        state = await student_state(session, u)
        if state is None:
            continue
        lead = cards.get(u.id)
        target = sc.stage_by_code(p.id, state)
        if lead is None:
            if target is None or target.kind in C.CLOSED:
                continue
            vals, sale = await _student_values(session, sc, u)
            c = await C.upsert_contact(session, name=u.full_name, phone=u.phone, telegram=u.tg_username, user_id=u.id)
            resp = (sale.responsible_id if sale is not None else None) or u.sales_id
            lead = await C.create_lead(session, sc, None, name=u.full_name, contact=c, pipeline_id=p.id,
                                       stage_id=target.id, values=vals, channel="platform", user_id=u.id,
                                       utm=sale.utm if sale is not None else None,
                                       responsible_id=resp if resp in sc.people else None,
                                       note=f"O'qiyotgan o'quvchi · {STATUS_TEXT.get(u.status or '', u.status or '')}")
            lead.platform_status = state
            made += 1
            continue
        if lead.platform_status == state:
            continue
        lead.platform_status = state
        if target is not None and target.id != lead.stage_id:
            await C.move(session, sc, None, lead, p.id, target.id, system=True, reason="platformadan")
            moved += 1
    return {"created": made, "moved": moved}


# ================================================================ 1c. o'qituvchi nomzodi → ishga olindi
async def hire_teacher(session: AsyncSession, ctx: Ctx, sc: C.Schema, actor: User | None, lead: CrmLead) -> dict:
    """Nomzod «Ishga olindi» bosqichiga o'tdi → platformada o'qituvchi profili (shu telefon bilan o'qituvchi bo'lsa —
    o'shanga bog'lanadi) va botga kirish havolasi. Yo'nalishlar, dars tillari va tajriba profilga yoziladi."""
    from . import people, phones
    from . import profile as P

    if lead.user_id:
        u = await session.get(User, lead.user_id)
        if u is not None and u.role == Role.TEACHER:
            return {"id": u.id, "name": u.full_name, "invite": None, "existing": True}
    c = await session.get(CrmContact, lead.contact_id) if lead.contact_id else None
    phone = (c.phones or [None])[0] if c else None
    tail = phones.tail(phone)
    u = None
    if tail:
        for t in await session.scalars(select(User).where(User.role == Role.TEACHER, User.phone.is_not(None))):
            if phones.tail(t.phone) == tail:
                u = t
                break
    inv = None
    if u is None:
        u, inv = await people.create_person(session, Role.TEACHER, (c.name if c and c.name else "") or lead.name, actor,
                                            tz=ctx.tz, phone=phone,
                                            tg_username=(c.telegram or "").lstrip("@") or None if c else None)
    prof = P.data(u)
    chosen = [s.casefold() for s in C.text_of(sc, lead, "cand_directions").split(", ") if s]
    dirs = [code for code, name in P.DIRECTIONS
            if any(code[:5] in x or name.casefold() in x for x in chosen)]
    langs = [code for code, name in P.LESSON_LANGS if name in C.text_of(sc, lead, "cand_langs")]
    exp = C.get_val(sc, lead, "cand_exp")
    if dirs and not prof.get("directions"):
        prof["directions"] = dirs
    if langs and not prof.get("lesson_langs"):
        prof["lesson_langs"] = langs
    if exp not in (None, "") and not prof.get("exp_years"):
        prof["exp_years"] = int(float(exp))
    u.profile = prof
    lead.user_id = u.id
    if c and not c.user_id:
        c.user_id = u.id
    link = people.invite_link(ctx, inv) if inv else None
    await C.add_note(session, actor, lead, f"Ishga olindi — o'qituvchi profili: {u.full_name} (#{u.id})."
                     + (f"\nBotga kirish havolasi (o'qituvchiga yuboring): {link}" if link else " Profil avvaldan bor edi.")
                     + "\nO'qituvchi botga kirib, profilining majburiy maydonlarini to'ldiradi.")
    return {"id": u.id, "name": u.full_name, "invite": link, "existing": inv is None}


# ================================================================ 2. IP telefoniya qo'ng'iroqlari
def telephony_on(ctx: Ctx) -> list[str]:
    """Ulangan telefoniyalar nomi (panelda ko'rsatish uchun)."""
    c = ctx.config
    return [n for n, on in (("RingCentral", c.ringcentral_enabled), ("Quo", c.quo_enabled), ("Twilio", c.twilio_enabled)) if on]


async def lead_for_call(session: AsyncSession, ctx: Ctx, sc: C.Schema, number: str, *, incoming: bool, talked: bool = True,
                        name: str = "", course: str | None = None, responsible_id: int | None = None) -> CrmLead | None:
    """Qo'ng'iroq raqami → lid: ochig'i, bo'lmasa oxirgisi, bo'lmasa yangisi («Saralanmagan»ga). None — lid kerak emas."""
    c = await C.find_contact(session, phone=number)
    if c is not None and c.ignored:
        return None
    lead = await C.open_lead_of(session, c.id) if c else None
    if lead is None and c is not None:
        lead = await session.scalar(select(CrmLead).where(CrmLead.contact_id == c.id, CrmLead.deleted.is_(False))
                                    .order_by(CrmLead.updated_at.desc()).limit(1))
        st = sc.stages.get(lead.stage_id) if lead else None
        if incoming and st and st.kind == C.LOST and not sc.code_of(lead.pipeline_id):
            lead = None  # rad etilgan mijoz o'zi qo'ng'iroq qildi — yangi lid
    if lead is None:
        if not incoming and not talked:
            return None  # biz tergan notanish raqam javob bermadi — lid ochilmaydi
        lead, _ = await intake(session, ctx, name=name or (c.name if c else "") or number, phone=number, channel="call",
                               source="Qo'ng'iroq", course=course, responsible_id=responsible_id, sc=sc)
    return lead


async def log_calls(session: AsyncSession, ctx: Ctx, sc: C.Schema) -> int:
    last = int(await get_setting(session, CALLS_KEY, 0) or 0)
    if not last:  # birinchi marta: eski qo'ng'iroqlar tarixga yozilmaydi, faqat bundan keyingilari
        mx = await session.scalar(select(PhoneCall.id).order_by(PhoneCall.id.desc()).limit(1))
        await put_setting(session, CALLS_KEY, mx or -1)
        return 0
    calls = list(await session.scalars(select(PhoneCall).where(PhoneCall.id > last).order_by(PhoneCall.id).limit(100)))
    n = 0
    hold = utcnow() - timedelta(hours=2)
    from .ringcentral import history_before

    rc_since = await history_before(session)
    staff = {phones.tail(u.phone) for u in sc.people.values() if u.phone} - {None}
    for call in calls:
        if call.quo_id.startswith("tw:") and call.completed_at is None and call.started_at > hold:
            break  # Twilio qo'ng'iroq'i hali davom etyapti — tugagach yoziladi (natija va davomiyligi bilan)
        last = call.id
        if not call.client_number or call.quo_id.startswith("el:"):
            continue  # yordamchi javob bergani lidga o'z xulosasi bilan yozilgan (services/voiceagent.py)
        if call.quo_id.startswith("rc:") and rc_since and call.started_at < rc_since:
            continue  # RingCentral ulanishidan oldingi tarix: eski qo'ng'iroqlardan yangi lid ochilmaydi
        if phones.tail(call.client_number) in staff:
            continue  # xodim yoki o'qituvchining o'z raqami — mijoz emas
        incoming = call.direction == "incoming"
        talked = call.status == "completed" and bool(call.duration_s)
        lead = await lead_for_call(session, ctx, sc, call.client_number, incoming=incoming, talked=talked,
                                   responsible_id=call.staff_id if talked else None)
        if lead is None:
            continue
        dur = int(call.duration_s or 0)
        text = (f"{'Kiruvchi' if incoming else 'Chiquvchi'} qo'ng'iroq · {dur // 60}:{dur % 60:02d}"
                + (f" · {call.status}" if call.status != "completed" else "")
                + (f" · {sc.name_of(call.staff_id)}" if call.staff_id else ""))
        if call.summary:
            text += f"\nXulosa: {call.summary}"
        await C.add_note(session, None, lead, text, kind="call_in" if incoming else "call_out",
                         meta={"call_id": call.id, "recording": call.recording_url})
        call.lead_id = lead.id
        n += 1
    await put_setting(session, CALLS_KEY, last)
    return n


async def job(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> dict:
    """Fon ishi (har 20 soniyada): platforma lidlari, holat, qo'ng'iroqlar."""
    sc = await C.load_schema(session, ctx.tz)
    if not sc.pipelines:
        return {}
    if not await get_setting(session, SINCE_KEY):
        await put_setting(session, SINCE_KEY, utcnow().isoformat(timespec="seconds"))
    res = {"created": await push_platform(session, ctx, sc), "hidden": await purge_private_chats(session, sc)}
    res["dated"] = await fix_arrival(session, sc)
    await adopt_course_tickets(session, ctx)
    res["moved"] = await mirror_status(session, ctx, sc)
    res["returned"] = await return_self_booked(session, sc)
    res["trial_dates"] = await sync_trial_dates(session, sc)
    res["taken"] = await take_claimed(session, sc)
    res["students"] = await sync_students(session, ctx, sc)
    res["calls"] = await log_calls(session, ctx, sc)
    return res


# ================================================================ 3. sayt formasi / webhook
_KEYS = {
    "name": ("name", "ism", "fio", "full_name", "fullname", "first_name", "имя", "фио", "your-name", "client_name"),
    "phone": ("phone", "telefon", "tel", "phone_number", "mobile", "телефон", "номер", "your-phone", "raqam"),
    "email": ("email", "e-mail", "mail", "pochta", "почта"),
    "telegram": ("telegram", "tg", "username", "телеграм"),
    "course": ("course", "kurs", "курс", "product", "tarif"),
    "source": ("source", "manba", "источник", "istochnik"),
    "comment": ("comment", "izoh", "message", "xabar", "комментарий", "сообщение", "text"),
    "lang": ("lang", "language", "til", "язык"),
}
UTM = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "fbclid", "gclid", "referrer", "formname",
       "form", "page", "ad_name", "campaign_name", "adset_name")


def parse_form(data: dict) -> dict:
    flat = {str(k).strip().casefold(): ("" if v is None else str(v)).strip() for k, v in data.items()
            if not isinstance(v, (dict, list))}
    out: dict[str, Any] = {}
    used = set()
    for key, names in _KEYS.items():
        for n in names:
            if flat.get(n):
                out[key] = flat[n][:500]
                used.add(n)
                break
    utm = {k: flat[k][:300] for k in UTM if flat.get(k)}
    used |= set(utm)
    extra = {k: v[:500] for k, v in flat.items() if v and k not in used and k not in ("test", "tranid", "formid")}
    out["utm"] = utm
    out["answers"] = extra
    return out


async def handle_form(session: AsyncSession, ctx: Ctx, data: dict) -> dict:
    if set(data) == {"test"}:  # Tilda webhook tekshiruvi
        return {"ok": True, "test": True}
    f = parse_form(data)
    if not (f.get("phone") or f.get("email") or f.get("telegram")):
        return {"ok": False, "error": "telefon, email yoki telegram kerak"}
    src = f.get("source") or ("Instagram" if "instagram" in (f["utm"].get("utm_source") or "").casefold()
                              else "Target" if f["utm"] else "Sayt")
    lead, made = await intake(session, ctx, name=f.get("name"), phone=f.get("phone"), email=f.get("email"),
                              telegram=f.get("telegram"), source=src, course=f.get("course"), channel="form",
                              utm=f["utm"], answers={**({"Izoh": f["comment"]} if f.get("comment") else {}), **f["answers"]},
                              lang="ru" if (f.get("lang") or "").casefold().startswith("ru") else None)
    if made:
        sc = await C.load_schema(session, ctx.tz)
        await notify_lead(session, sc, lead, f"📥 Yangi lid (sayt formasi): {lead.name}\nPanel → CRM → Voronka",
                          dedup=f"crmnew:{lead.id}")
    return {"ok": True, "lead_id": lead.id, "new": made}


# ================================================================ 4–5. chatlar (Telegram biznes, Instagram, Messenger)
async def _lead_for_chat(session: AsyncSession, ctx: Ctx, sc: C.Schema, *, channel: str, name: str | None,
                         tg_id: int | None = None, ig_id: str | None = None, telegram: str | None = None,
                         lang: str | None = None) -> tuple[CrmLead, bool]:
    src = {"tg": "Telegram", "ig": "Instagram", "fb": "Facebook"}[channel]
    return await intake(session, ctx, name=name, tg_id=tg_id, ig_id=ig_id, telegram=telegram, source=src,
                        channel=channel, lang=lang, sc=sc)


def _norm(t: str) -> str:
    return " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in (t or "")).split())


def keyword_hit(text: str, words: list[str] | None) -> bool:
    """Reklama so'zlari bo'sh — hamma mos; aks holda xabarda shu so'zlardan biri bo'lsin (katta-kichik harf, tinish farqsiz)."""
    ws = [_norm(w) for w in (words or []) if _norm(w)]
    return not ws or any(w in _norm(text) for w in ws)


async def tg_skip_reason(session: AsyncSession, tg_id: int) -> str | None:
    """Telegram akkauntga yozgan odam mijoz emasmi: xodim/o'qituvchi, o'qiyotgan o'quvchi, ulangan akkaunt egasi."""
    u = await session.scalar(select(User).where(User.tg_id == tg_id).order_by(User.is_active.desc(), User.id.desc()))
    if u is not None and u.role != Role.STUDENT:
        return "xodim"
    if u is not None and u.is_active and u.status not in (*StudentStatus.PIPELINE, StudentStatus.LOST):
        return "o'quvchi"
    if any(v.get("user_id") == tg_id for v in (await biz_accounts(session)).values()):
        return "akkaunt"
    return None


async def purge_private_chats(session: AsyncSession, sc: C.Schema) -> int:
    """Avval Telegram'dan kelib qolgan xodim/o'quvchi chatlari: saralanmagan bo'lsa — yashiriladi."""
    uns = [s.id for s in sc.stages.values() if s.kind == C.UNSORTED]
    if not uns:
        return 0
    rows = await session.execute(select(CrmLead, CrmContact).join(CrmContact, CrmContact.id == CrmLead.contact_id).where(
        CrmLead.deleted.is_(False), CrmLead.stage_id.in_(uns), CrmLead.channel == "tg", CrmContact.tg_id.is_not(None),
        CrmLead.user_id.is_(None)).limit(200))
    n = 0
    for lead, c in rows:
        why = await tg_skip_reason(session, int(c.tg_id))
        if why or c.ignored:
            lead.deleted = True
            await C.add_note(session, None, lead, f"Mijoz emas ({why or 'shaxsiy chat'}) — CRM'dan olib tashlandi")
            n += 1
    return n


_sent: dict[tuple[str, str, str], float] = {}  # paneldan hozirgina yuborilgan javoblar (Meta ularni «echo» qilib qaytaradi)


def _sent_mark(channel: str, chat_id: str, text: str, on: bool = True) -> None:
    now = time.monotonic()
    for k in [k for k, v in _sent.items() if now - v > 180]:
        del _sent[k]
    if on:
        _sent[(channel, chat_id, text.strip())] = now
    else:
        _sent.pop((channel, chat_id, text.strip()), None)


async def _have_message(session: AsyncSession, *, channel: str, chat_id: str, direction: str, text: str,
                        ext_id: str | None, at: datetime | None) -> bool:
    """Shu xabar allaqachon yozilganmi: ID bo'yicha; Instagram'da esa vaqti va matni bo'yicha ham — webhook bilan
    suhbatlar ro'yxati bir xabarga turlicha ID berishi mumkin."""
    if ext_id and await session.scalar(select(CrmMessage.id).where(CrmMessage.channel == channel,
                                                                   CrmMessage.ext_id == ext_id)):
        return True
    if channel not in ("ig", "fb"):
        return False
    if direction == "out" and time.monotonic() - _sent.get((channel, chat_id, text.strip()), -1e9) < 180:
        return True
    if at is None:
        return False
    gap = timedelta(seconds=20 if direction == "out" else 1.5)
    near = await session.scalars(select(CrmMessage.text).where(
        CrmMessage.channel == channel, CrmMessage.chat_id == str(chat_id), CrmMessage.direction == direction,
        CrmMessage.status == "ok", CrmMessage.created_at >= at - gap, CrmMessage.created_at <= at + gap))
    return any(x.strip() == text[:8000].strip() or (x.startswith("📎") and text.startswith("📎")) for x in near)


async def incoming_message(session: AsyncSession, ctx: Ctx, *, channel: str, chat_id: str, text: str,
                           ext_id: str | None, name: str | None = None, telegram: str | None = None,
                           instagram: str | None = None, conn_id: str | None = None, lang: str | None = None,
                           at: datetime | None = None) -> CrmMessage | None:
    if await _have_message(session, channel=channel, chat_id=chat_id, direction="in", text=text, ext_id=ext_id, at=at):
        return None  # Meta/Telegram bir xabarni qayta yuborishi mumkin
    c = await C.find_contact(session, tg_id=int(chat_id) if channel == "tg" else None,
                             ig_id=chat_id if channel != "tg" else None)
    if c is not None and c.ignored:
        return None  # «Shaxsiy chat» deb belgilangan
    if channel == "tg":
        if await tg_skip_reason(session, int(chat_id)):
            return None  # xodim, o'qituvchi, o'quvchi yoki ulangan akkauntning o'zi — lid emas
        fresh = c is None or await C.open_lead_of(session, c.id) is None
        if fresh and not keyword_hit(text, await get_setting(session, TG_KEYWORDS_KEY)):
            return None  # reklama so'zlari bilan boshlanmagan yangi suhbat — shaxsiy yozishma deb hisoblanadi
    sc = await C.load_schema(session, ctx.tz)
    lead, made = await _lead_for_chat(session, ctx, sc, channel=channel, name=name, telegram=telegram, lang=lang,
                                      tg_id=int(chat_id) if channel == "tg" else None,
                                      ig_id=chat_id if channel != "tg" else None)
    if instagram and (c := await session.get(CrmContact, lead.contact_id)) is not None and not c.instagram:
        c.instagram = instagram[:64]
    m = CrmMessage(lead_id=lead.id, channel=channel, direction="in", text=text[:8000], chat_id=str(chat_id),
                   conn_id=conn_id, ext_id=ext_id, created_at=at or utcnow())
    session.add(m)
    lead.unread = (lead.unread or 0) + 1
    lead.last_msg_at = max(m.created_at, lead.last_msg_at or m.created_at)
    lead.updated_at = utcnow()
    await session.flush()
    who = {"tg": "Telegram", "ig": "Instagram", "fb": "Messenger"}[channel]
    now = utcnow()
    head = "📥 Yangi murojaat" if made else "💬 Yangi xabar"
    await notify_lead(session, sc, lead, f"{head} ({who}): {lead.name}\n«{text[:200]}»\nPanel → CRM → Chatlar",
                      dedup=f"crmmsg:{lead.id}:{now:%Y%m%d%H}{now.minute // 15}")
    return m


async def outgoing_echo(session: AsyncSession, ctx: Ctx, *, channel: str, chat_id: str, text: str,
                        ext_id: str | None, conn_id: str | None = None, at: datetime | None = None) -> CrmMessage | None:
    """Xodim telefondan (Telegram/Instagram ilovasidan) javob yozdi — yozishmaga qo'shiladi."""
    if await _have_message(session, channel=channel, chat_id=chat_id, direction="out", text=text, ext_id=ext_id, at=at):
        return None
    c = await C.find_contact(session, tg_id=int(chat_id) if channel == "tg" else None,
                             ig_id=chat_id if channel != "tg" else None)
    if c is None:
        return None
    lead = await C.open_lead_of(session, c.id) or await session.scalar(
        select(CrmLead).where(CrmLead.contact_id == c.id, CrmLead.deleted.is_(False)).order_by(CrmLead.updated_at.desc()))
    if lead is None:
        return None
    m = CrmMessage(lead_id=lead.id, channel=channel, direction="out", text=text[:8000], chat_id=str(chat_id),
                   conn_id=conn_id, ext_id=ext_id, created_at=at or utcnow())
    session.add(m)
    if lead.last_msg_at is None or m.created_at >= lead.last_msg_at:  # undan keyin mijoz yana yozmagan
        lead.unread = 0
        lead.last_msg_at = m.created_at
    await session.flush()
    return m


def _reply_target(msgs: list[CrmMessage]) -> CrmMessage | None:
    return next((m for m in reversed(msgs) if m.chat_id), None)


async def reply_info(session: AsyncSession, ctx: Ctx, lead: CrmLead) -> dict:
    """Lid kartasi: shu lidga qaysi kanal orqali javob yozish mumkin."""
    last = await session.scalar(select(CrmMessage).where(CrmMessage.lead_id == lead.id, CrmMessage.chat_id.is_not(None))
                                .order_by(CrmMessage.id.desc()).limit(1))
    if last is None:
        return {"can": False}
    if last.channel == "bot":
        return {"can": bool(ctx.bot), "channel": "bot", "why": None if ctx.bot else "Bot ishlamayapti"}
    if last.channel == "tg":
        conn, info = pick_conn(await biz_accounts(session), last.conn_id)
        off = info is not None and not info.get("enabled", True)
        ok = bool(ctx.bot) and bool(conn) and not off
        why = (f"Telegram akkaunt ({acc_label(info)}) botdan uzilgan — o'sha akkauntda Telegram Business → "
               "Chat-botlar'da qayta ulang") if off else None if ok else "Telegram biznes akkaunt ulanmagan"
        return {"can": ok, "channel": "tg", "why": why, "via": acc_label(info) if info else None}
    direct = last.channel == "ig" and instagram.on(ctx)
    if not direct and not ctx.config.meta_page_token:
        return {"can": False, "channel": last.channel,
                "why": "Instagram ulanmagan" if last.channel == "ig" else "META_PAGE_TOKEN sozlanmagan"}
    c = await session.get(CrmContact, lead.contact_id) if lead.contact_id and last.channel == "ig" else None
    info = {"can": True, "channel": last.channel, "why": None, "via": None,
            "open": f"https://ig.me/m/{c.instagram}" if c and c.instagram else None}
    if direct:
        st = await instagram.state(session, ctx)
        info["via"] = f"@{st['username']}" if st.get("username") else None
    seen = await session.scalar(select(func.max(CrmMessage.created_at)).where(
        CrmMessage.lead_id == lead.id, CrmMessage.channel == last.channel, CrmMessage.direction == "in"))
    if seen is None or utcnow() - seen > instagram.WINDOW:
        app = "Instagram" if last.channel == "ig" else "Messenger"
        info.update(can=False, late=True, why=f"Mijoz oxirgi marta 24 soatdan ko'proq oldin yozgan. {app} bunda paneldan "
                    f"javob yuborishga ruxsat bermaydi — {app} ilovasining o'zidan yozing yoki qo'ng'iroq qiling. "
                    "Mijoz yana yozsa, shu yerdan ham ochiladi.")
    return info


async def send_reply(session: AsyncSession, ctx: Ctx, actor: User, lead: CrmLead, text: str) -> CrmMessage:
    text = (text or "").strip()
    if not text:
        raise C.CrmError("Xabar bo'sh")
    last = await session.scalar(select(CrmMessage).where(CrmMessage.lead_id == lead.id, CrmMessage.chat_id.is_not(None))
                                .order_by(CrmMessage.id.desc()).limit(1))
    if last is None:
        raise C.CrmError("Bu lid bilan yozishma yo'q — javobni Telegram yoki telefon orqali bering")
    m = CrmMessage(lead_id=lead.id, channel=last.channel, direction="out", text=text[:4000], chat_id=last.chat_id,
                   conn_id=last.conn_id, author_id=actor.id)
    try:
        if last.channel == "tg":
            conn, info = pick_conn(await biz_accounts(session), last.conn_id)
            if info is not None and not info.get("enabled", True):
                raise C.CrmError(f"Telegram akkaunt ({acc_label(info)}) botdan uzilgan — qayta ulang "
                                 "(Telegram Business → Chat-botlar)")
            if not ctx.bot or not conn:
                raise C.CrmError("Telegram biznes akkaunt ulanmagan (CRM sozlamalari → Ulanishlar)")
            m.conn_id = conn
            sent = await ctx.bot.send_message(chat_id=int(last.chat_id), text=text[:4000], business_connection_id=conn)
            m.ext_id = f"{last.chat_id}:{getattr(sent, 'message_id', '')}"
        elif last.channel == "bot":
            if not ctx.bot:
                raise C.CrmError("Bot ishlamayapti")
            u = await session.scalar(select(User).where(User.tg_id == int(last.chat_id)))
            sent = await ctx.bot.send_message(int(last.chat_id), f"{t('crm_reply', u.lang if u else 'uz')}\n{esc(text[:3500])}")
            m.ext_id = f"{last.chat_id}:{getattr(sent, 'message_id', '')}"
        else:
            return await _send_meta(session, ctx, actor, lead, last, text[:4000])
    except C.CrmError:
        raise
    except Exception as e:  # noqa: BLE001 — xato matni chatda ko'rinadi, xodim qayta urinadi
        m.status, m.error = "failed", str(e)[:300]
    session.add(m)
    await _replied(session, actor, lead)
    return m


async def _replied(session: AsyncSession, actor: User, lead: CrmLead) -> None:
    lead.unread = 0
    lead.last_msg_at = utcnow()
    lead.updated_at = utcnow()
    if lead.responsible_id is None and actor.role != Role.STUDENT:
        lead.responsible_id = actor.id
    await session.flush()


async def _send_meta(session: AsyncSession, ctx: Ctx, actor: User, lead: CrmLead, last: CrmMessage, text: str) -> CrmMessage:
    """Instagram / Messenger javobi. Uzun matn bo'laklarga bo'linadi — har biri alohida xabar bo'lib yoziladi."""
    direct = last.channel == "ig" and instagram.on(ctx)
    if not direct and not ctx.config.meta_page_token:
        raise C.CrmError("Instagram ulanmagan (CRM sozlamalari → Lid manbalari)" if last.channel == "ig"
                         else "META_PAGE_TOKEN sozlanmagan")
    chat, out = last.chat_id or "", []
    tok = await instagram.token(session, ctx) if direct else ""
    for part in instagram.chunks(text, instagram.MAX_BYTES if last.channel == "ig" else 1900):
        m = CrmMessage(lead_id=lead.id, channel=last.channel, direction="out", text=part, chat_id=chat, author_id=actor.id,
                       status="ok", created_at=utcnow())
        _sent_mark(last.channel, chat, part)
        try:
            m.ext_id = await (instagram.send(ctx, tok, chat, part) if direct else meta_send(ctx, chat, part))
        except instagram.IgError as e:
            m.status, m.error = "failed", e.text[:300]
        except C.CrmError as e:
            m.status, m.error = "failed", str(e)[:300]
        except Exception as e:  # noqa: BLE001 — manzilida token bor, shuning uchun faqat xato turi yoziladi
            m.status, m.error = "failed", f"Meta'ga ulanib bo'lmadi ({type(e).__name__})"
        out.append(m)
        if m.status != "ok":
            _sent_mark(last.channel, chat, part, on=False)
            break
    session.add_all(out)  # hammasi yuborilgach: Meta'ni kutayotganda baza band qilinmaydi
    await _replied(session, actor, lead)
    return out[-1]


# ---------------------------------------------------------------- Telegram biznes akkaunt
async def biz_accounts(session: AsyncSession) -> dict[str, dict]:
    """Botga ulangan Telegram akkauntlar: {ulanish id: {...}} (eski bitta-akkaunt sozlamasi ham o'qiladi)."""
    allv = await get_setting(session, TG_BIZ_ALL)
    if isinstance(allv, dict) and allv:
        return allv
    one = await get_setting(session, TG_BIZ_KEY) or {}
    return {one["id"]: one} if one.get("id") else {}


def pick_conn(accounts: dict[str, dict], conn_id: str | None) -> tuple[str | None, dict | None]:
    """Javob qaysi ulanish orqali ketadi: xabar kelgan ulanish (akkaunt qayta ulangan bo'lsa — yangisi),
    noma'lum bo'lsa — birinchi faol akkaunt."""
    if conn_id:
        for _ in range(5):
            info = accounts.get(conn_id)
            if not info or not info.get("replaced_by"):
                return conn_id, info
            conn_id = info["replaced_by"]
        return conn_id, accounts.get(conn_id)
    return next(((k, v) for k, v in accounts.items() if v.get("enabled") and not v.get("replaced_by")), (None, None))


def acc_label(info: dict | None) -> str:
    if not info:
        return ""
    return f"@{info['username']}" if info.get("username") else (info.get("name") or "akkaunt")


async def tg_connection(session: AsyncSession, conn: Any) -> None:
    """Akkaunt egasi botni ulab qo'ydi / uzdi (Telegram → Biznes → Chat-botlar). Akkauntlar bir nechta bo'lishi mumkin."""
    user = getattr(conn, "user", None)
    rights = getattr(conn, "rights", None)
    can_reply = bool(getattr(rights, "can_reply", None) if rights is not None else getattr(conn, "can_reply", False))
    info = {"id": conn.id, "enabled": bool(conn.is_enabled), "can_reply": can_reply,
            "user_id": getattr(user, "id", None), "name": getattr(user, "full_name", None),
            "username": getattr(user, "username", None), "at": utcnow().isoformat(timespec="seconds")}
    accounts = {k: dict(v) for k, v in (await biz_accounts(session)).items()}
    if info["user_id"] is not None and info["enabled"]:
        for k, v in accounts.items():  # o'sha akkaunt qayta ulandi — eski ulanishdagi chatlar yangisi orqali ketadi
            if k != conn.id and v.get("user_id") == info["user_id"]:
                v.update(enabled=False, replaced_by=conn.id)
    accounts[conn.id] = info
    await put_setting(session, TG_BIZ_ALL, accounts)
    await put_setting(session, TG_BIZ_KEY, info)  # oxirgi ulanish (eski ko'rinish uchun)


def message_text(msg: Any) -> str:
    t = getattr(msg, "text", None) or getattr(msg, "caption", None)
    if t:
        return t
    for attr, label in (("photo", "🖼 Rasm"), ("voice", "🎤 Ovozli xabar"), ("video", "🎬 Video"),
                        ("video_note", "🎬 Video xabar"), ("document", "📎 Fayl"), ("sticker", "Stiker"),
                        ("contact", "📇 Kontakt"), ("location", "📍 Joylashuv"), ("audio", "🎵 Audio")):
        if getattr(msg, attr, None):
            if attr == "contact":
                return f"📇 Kontakt: {msg.contact.phone_number}"
            return label
    return "[xabar]"


async def tg_business_message(session: AsyncSession, ctx: Ctx, msg: Any) -> CrmMessage | None:
    chat = msg.chat
    if getattr(chat, "type", "private") != "private":
        return None
    frm = msg.from_user
    text = message_text(msg)
    ext = f"{chat.id}:{msg.message_id}"
    if frm is not None and frm.id != chat.id:  # akkaunt egasi (xodim) telefondan javob yozdi
        return await outgoing_echo(session, ctx, channel="tg", chat_id=str(chat.id), text=text, ext_id=ext,
                                   conn_id=msg.business_connection_id)
    m = await incoming_message(session, ctx, channel="tg", chat_id=str(chat.id), text=text, ext_id=ext,
                               name=getattr(chat, "full_name", None) or (frm.full_name if frm else None),
                               telegram=getattr(chat, "username", None), conn_id=msg.business_connection_id,
                               lang="ru" if (getattr(frm, "language_code", "") or "").startswith("ru") else None)
    if m is not None and getattr(msg, "contact", None):
        lead = await session.get(CrmLead, m.lead_id)
        c = await session.get(CrmContact, lead.contact_id) if lead and lead.contact_id else None
        if c is not None and msg.contact.phone_number:
            C.set_phones(c, [*(c.phones or []), msg.contact.phone_number])
    return m


# ---------------------------------------------------------------- Meta (Instagram, Messenger, lid formalari)
def meta_signature_ok(body: bytes, header: str | None, app_secret: str | None) -> bool:
    if not app_secret:
        return False
    h = (header or "").removeprefix("sha256=")
    want = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return bool(h) and hmac.compare_digest(h, want)


async def _graph(ctx: Ctx, method: str, path: str, *, params: dict | None = None, json: dict | None = None) -> dict:
    token = ctx.config.meta_page_token
    if not token:
        raise C.CrmError("META_PAGE_TOKEN sozlanmagan")
    url = f"https://graph.facebook.com/{ctx.config.meta_graph_version}/{path.lstrip('/')}"
    q = {**(params or {}), "access_token": token}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as s, \
            s.request(method, url, params=q, json=json) as r:
        data = await r.json(content_type=None)
        if r.status >= 400 or (isinstance(data, dict) and data.get("error")):
            err = (data or {}).get("error", {}) if isinstance(data, dict) else {}
            raise C.CrmError(f"Meta: {err.get('message') or r.status}")
        return data if isinstance(data, dict) else {}


async def meta_send(ctx: Ctx, recipient: str, text: str) -> str | None:
    data = await _graph(ctx, "POST", "me/messages", json={"recipient": {"id": recipient}, "message": {"text": text},
                                                           "messaging_type": "RESPONSE"})
    return data.get("message_id")


async def _profile_name(ctx: Ctx, uid: str) -> str | None:
    if not ctx.config.meta_page_token:
        return None
    try:
        d = await _graph(ctx, "GET", uid, params={"fields": "name,username"})
    except Exception:  # noqa: BLE001 — ismsiz ham murojaat yoziladi
        return None
    return d.get("name") or (("@" + d["username"]) if d.get("username") else None)


async def _leadgen(session: AsyncSession, ctx: Ctx, value: dict, page_obj: str) -> dict:
    lid = str(value.get("leadgen_id") or "")
    if not lid:
        return {"skip": "no id"}
    d = await _graph(ctx, "GET", lid, params={"fields": "created_time,field_data,ad_name,adset_name,campaign_name,"
                                                         "form_id,platform"})
    fd = {str(x.get("name") or ""): ", ".join(x.get("values") or []) for x in d.get("field_data") or []}
    f = parse_form(fd)
    plat = (d.get("platform") or "").casefold()
    channel = "ig" if plat in ("ig", "instagram") else "fb"
    utm = {k: v for k, v in (("campaign", d.get("campaign_name")), ("adset", d.get("adset_name")),
                             ("ad", d.get("ad_name")), ("form", d.get("form_id") or value.get("form_id")),
                             ("platform", plat or page_obj)) if v}
    lead, made = await intake(session, ctx, name=f.get("name"), phone=f.get("phone"), email=f.get("email"),
                              telegram=f.get("telegram"), source="Instagram" if channel == "ig" else "Facebook",
                              course=f.get("course"), channel=channel, utm=utm, answers=f["answers"],
                              note="Meta lid formasi")
    if made:
        sc = await C.load_schema(session, ctx.tz)
        await notify_lead(session, sc, lead, f"📥 Yangi lid (Meta forma): {lead.name}\nPanel → CRM → Voronka",
                          dedup=f"crmnew:{lead.id}")
    return {"lead_id": lead.id, "new": made}


ATTACH = {"image": "Rasm", "video": "Video", "audio": "Ovozli xabar", "file": "Fayl", "share": "Post", "reel": "Reels",
          "ig_reel": "Reels", "ig_post": "Post", "story_mention": "Hikoyasida akademiyani belgiladi", "location": "Joylashuv",
          "template": "Tugmali xabar", "fallback": "Havola"}


def _meta_text(msg: dict) -> str:
    text = (msg.get("text") or "").strip()
    files = [ATTACH.get(a.get("type") or "", "Fayl") for a in msg.get("attachments") or []]
    if files and not text:
        text = "📎 " + ", ".join(files) + " (Instagram'da oching)"
    if not text:
        return "📎 Xabar turini Instagram dasturga bermadi (Instagram'da oching)"
    return ("Hikoyangizga javob: " if (msg.get("reply_to") or {}).get("story") else "") + text


async def _meta_message(session: AsyncSession, ctx: Ctx, channel: str, own: set[str], ev: dict) -> CrmMessage | None:
    msg = ev.get("message") or {}
    sender, recipient = str((ev.get("sender") or {}).get("id") or ""), str((ev.get("recipient") or {}).get("id") or "")
    text, at = _meta_text(msg), instagram.parse_time(ev.get("timestamp"))
    if at is not None and at > utcnow() + timedelta(minutes=5):
        at = None
    if msg.get("is_echo") or sender in own:
        return await outgoing_echo(session, ctx, channel=channel, chat_id=recipient, text=text, ext_id=msg.get("mid"), at=at)
    username = None
    if channel == "ig" and instagram.on(ctx):
        name, username = await instagram.person(session, ctx, sender)
    else:
        name = None if await C.find_contact(session, ig_id=sender) else await _profile_name(ctx, sender)
    m = await incoming_message(session, ctx, channel=channel, chat_id=sender, text=text, ext_id=msg.get("mid"), name=name,
                               instagram=username, at=at)
    ref = ev.get("referral") or msg.get("referral") or {}
    ad = (ref.get("ads_context_data") or {}).get("ad_title") or ref.get("ad_id")
    if m is not None and ad:  # Instagram reklamasidagi «Xabar yozish» tugmasidan kelgan
        lead = await session.get(CrmLead, m.lead_id)
        if lead is not None and not lead.utm:
            lead.utm = {"ad": str(ad)[:200], "platform": channel}
    return m


async def handle_meta(session: AsyncSession, ctx: Ctx, payload: dict) -> list[dict]:
    obj = payload.get("object")
    channel = "ig" if obj == "instagram" else "fb"
    direct = channel == "ig" and instagram.on(ctx)
    mine = instagram.own_ids(await instagram.state(session, ctx)) if direct else set()
    out: list[dict] = []
    for entry in payload.get("entry") or []:
        own = mine | {str(entry.get("id") or "")}
        events = list(entry.get("messaging") or [])
        # Instagram Login ba'zi hodisalarni «changes» ko'rinishida yuboradi (Meta sahifasidagi «Test» tugmasi ham)
        events += [ch.get("value") or {} for ch in entry.get("changes") or [] if ch.get("field") == "messages"]
        for ev in events:
            msg = ev.get("message") or {}
            if str(msg.get("mid") or "").startswith("random_mid"):
                await instagram.hook_seen(session, test=True)  # «Test» tugmasi: ulanish ishlayapti, lekin bu mijoz emas
                out.append({"test": True})
                continue
            if direct:
                await instagram.hook_seen(session)
            if not msg or msg.get("is_deleted") or msg.get("is_self"):
                continue
            m = await _meta_message(session, ctx, channel, own, ev)
            out.append({"message": m.id if m else None})
        for ch in entry.get("changes") or []:
            if ch.get("field") == "leadgen":
                try:
                    out.append(await _leadgen(session, ctx, ch.get("value") or {}, obj or ""))
                except C.CrmError as e:
                    log.warning("Meta lid formasi o'qilmadi: %s", e)
                    out.append({"error": str(e)})
    return out


# ---------------------------------------------------------------- Meta webhookni avtomatik ulash (panel tugmasi)
async def _graph_raw(ctx: Ctx, method: str, path: str, token: str, **params: str) -> dict:
    """Graph API so'rovi; xato bo'lsa {"error": {...}} qaytaradi (istisno emas)."""
    url = f"https://graph.facebook.com/{ctx.config.meta_graph_version}/{path.lstrip('/')}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as s, \
                s.request(method, url, params={**params, "access_token": token}) as r:
            data = await r.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError) as e:
        return {"error": {"message": f"Meta'ga ulanib bo'lmadi: {type(e).__name__}"}}
    return data if isinstance(data, dict) else {"data": data}


def _gerr(d: dict) -> str:
    return str((d.get("error") or {}).get("message") or "")[:200]


async def meta_connect(session: AsyncSession, ctx: Ctx) -> dict:
    """Meta ilovasiga webhook manzilini yozadi va sahifani ilovaga obuna qiladi — Meta sahifalarida qo'lda
    «Configure webhooks / Add subscriptions» qilish shart emas. Kalitlar serverdagi .env dan olinadi."""
    cfg = ctx.config
    base = (cfg.public_base_url or "").rstrip("/")
    if not (cfg.meta_app_secret and cfg.meta_page_token):
        raise C.CrmError("Avval serverdagi .env ga META_APP_SECRET va META_PAGE_TOKEN yozing")
    if not base.startswith("https://"):
        raise C.CrmError("Server https manzilga ega bo'lishi kerak (DOMAIN)")
    token = cfg.meta_page_token
    app = await _graph_raw(ctx, "GET", "app", token)
    if not app.get("id"):
        raise C.CrmError(f"META_PAGE_TOKEN ishlamayapti: {_gerr(app)}")
    page = await _graph_raw(ctx, "GET", "me", token, fields="id,name,instagram_business_account{username}")
    if not page.get("id"):
        raise C.CrmError(f"Sahifa topilmadi: {_gerr(page)}")
    verify = await secret(session, META_VERIFY_KEY)
    await session.commit()  # Meta manzilni tekshirganda (GET /webhooks/meta) shu so'z bazada bo'lishi kerak
    app_token, callback = f"{app['id']}|{cfg.meta_app_secret}", f"{base}/webhooks/meta"
    ig = ((page.get("instagram_business_account") or {}).get("username"))
    steps = []
    subs = [("Messenger (sahifa xabarlari)", "page", "messages,message_echoes"),
            ("Instagram xabarlari", "instagram", "messages")]
    for title, obj, fields in subs[:1] if instagram.on(ctx) else subs:  # Instagram o'z tokeni bilan alohida ulangan
        r = await _graph_raw(ctx, "POST", f"{app['id']}/subscriptions", app_token, object=obj, callback_url=callback,
                             verify_token=verify, fields=fields, include_values="true")
        steps.append({"title": f"Webhook: {title}", "ok": bool(r.get("success")), "error": _gerr(r)})
    r = await _graph_raw(ctx, "POST", "me/subscribed_apps", token, subscribed_fields="messages,message_echoes")
    steps.append({"title": f"Sahifa «{page.get('name')}» ilovaga obuna", "ok": bool(r.get("success")), "error": _gerr(r)})
    if not ig and not instagram.on(ctx):
        steps.append({"title": "Instagram akkaunt", "ok": False,
                      "error": "Sahifaga Instagram (Professional) akkaunt ulanmagan yoki token olishda belgilanmagan"})
    await put_setting(session, META_CONN_KEY, {"at": utcnow().isoformat(timespec="seconds"), "page": page.get("name"),
                                               "instagram": ig, "app": app.get("name"),
                                               "ok": all(x["ok"] for x in steps)})
    return {"ok": all(x["ok"] for x in steps), "app": app.get("name"), "page": page.get("name"), "instagram": ig,
            "steps": steps}


# ================================================================ ulanishlar holati (sozlamalar sahifasi)
async def bot_secretary_mode(ctx: Ctx) -> bool | None:
    """@BotFather → Secretary Mode yoqilganmi (Telegram getMe → can_connect_to_business). None — bilib bo'lmadi."""
    if ctx.bot is None:
        return None
    try:
        me = await ctx.bot.get_me()
    except Exception as e:  # noqa: BLE001
        log.warning("getMe: %s", e)
        return None
    v = getattr(me, "can_connect_to_business", None)
    return None if v is None else bool(v)


async def integrations(session: AsyncSession, ctx: Ctx) -> dict:
    from ..models import LeadFeed

    base = (ctx.config.public_base_url or "").rstrip("/")
    form_key = await secret(session, FORM_KEY)
    verify = await secret(session, META_VERIFY_KEY)
    accs = [v for v in (await biz_accounts(session)).values() if not v.get("replaced_by")]
    live = [v for v in accs if v.get("enabled")]
    feeds = list(await session.scalars(select(LeadFeed).where(LeadFeed.enabled.is_(True))))
    last_msg = {ch: await session.scalar(select(CrmMessage.created_at).where(CrmMessage.channel == ch)
                                         .order_by(CrmMessage.id.desc()).limit(1)) for ch in ("tg", "ig", "fb")}
    counts = {}
    for ch in ("bot", "sheet", "form", "tg", "ig", "fb", "call", "manual", "platform"):
        counts[ch] = await session.scalar(select(func.count()).select_from(CrmLead).where(
            CrmLead.channel == ch, CrmLead.deleted.is_(False))) or 0
    return {
        "base": base, "https": base.startswith("https://"), "bot": ctx.bot_username,
        "form_url": f"{base}/webhooks/crm/form/{form_key}" if base else None, "form_key": form_key,
        "meta_url": f"{base}/webhooks/meta" if base else None, "meta_verify": verify,
        "meta_secret": bool(ctx.config.meta_app_secret), "meta_token": bool(ctx.config.meta_page_token),
        "meta_conn": await get_setting(session, META_CONN_KEY), "instagram": await instagram.info(session, ctx),
        "tg_business": {"connected": bool(live), "name": ", ".join(acc_label(v) for v in live) or None,
                        "can_reply": all(v.get("can_reply") for v in live) if live else None,
                        "accounts": [{"name": v.get("name"), "username": v.get("username"), "enabled": bool(v.get("enabled")),
                                      "can_reply": v.get("can_reply"), "at": v.get("at")} for v in accs],
                        "secretary": await bot_secretary_mode(ctx),
                        "keywords": await get_setting(session, TG_KEYWORDS_KEY) or []},
        "feeds": [{"id": f.id, "title": f.title, "source": f.source, "ok": f.last_ok_at is not None and not f.last_error,
                   "error": f.last_error} for f in feeds],
        "quo": ctx.config.quo_enabled, "telephony": telephony_on(ctx), "counts": counts,
        "last_msg": {k: C.iso(v) for k, v in last_msg.items()},
    }
