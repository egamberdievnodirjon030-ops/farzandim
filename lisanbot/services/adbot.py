"""Reklama → Telegram bot: Instagram/Facebook reklamasidagi tugma to'g'ridan-to'g'ri botga olib keladi.

Yo'l: reklama tugmasi → ``/go/<kod>`` (bosish hisoblanadi, Meta kampaniya/reklama nomlari yoziladi) →
``t.me/<bot>?start=g_<token>`` → botda «Raqamni yuborish» (bitta bosish) → anketa savollari tugmalar bilan →
lid (manbasi Instagram, kampaniyasi bilan) → sotuv menejeriga vazifa va xabar.

Telegram raqamni foydalanuvchi o'zi tugmani bosmasa bermaydi (maxfiylik qoidasi) — bu bitta bosish.
Ism, username, til va qaysi reklamadan kelgani esa o'zi olinadi.
"""
from __future__ import annotations

import re
import secrets
import string
from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import STATE_TZ, tz_for_state, utcnow
from ..models import AdLink, BotVisit, Course, Role, StudentStatus, User
from ..textutil import esc
from . import phones
from .core import Ctx, audit, get_setting, notify, put_setting, users_with_role

FORM_KEY = "bot_form"
# Meta {{site_source_name}}: ig — Instagram, fb — Facebook, msg — Messenger, an — Audience Network
PLATFORMS = {"ig": "Instagram", "instagram": "Instagram", "fb": "Facebook", "facebook": "Facebook",
             "msg": "Messenger", "messenger": "Messenger", "an": "Audience Network", "th": "Threads", "threads": "Threads"}
META = {"Instagram", "Facebook", "Meta", "Messenger", "Threads"}
FIELDS = {"": "—", "course": "Kurs", "state": "Shtat", "level": "Daraja", "goal": "Maqsad"}
TYPES = ("choice", "text", "course")
DEFAULT_FORM = [
    {"text": "Qaysi kurs sizni qiziqtiradi?", "type": "course", "field": "course"},
    {"text": "Qaysi shtatda yashaysiz? (masalan: New York yoki NY)", "type": "text", "field": "state"},
    {"text": "Ingliz tilini qay darajada bilasiz?", "type": "choice", "field": "level",
     "options": ["Umuman bilmayman", "Boshlang'ich", "O'rta", "Yaxshi"]},
    {"text": "Qachon o'qishni boshlamoqchisiz?", "type": "choice", "field": "goal",
     "options": ["Hoziroq", "1–2 hafta ichida", "Bir oydan keyin"]},
]
FINISH_AFTER = timedelta(minutes=10)  # raqam berib anketani tugatmasa — shuncha vaqtdan keyin baribir sotuvga
REMIND_AFTER = timedelta(minutes=20)  # botga kirib raqam bermasa — bitta eslatma
STATE_NAMES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "newhampshire": "NH", "newjersey": "NJ", "newmexico": "NM", "newyork": "NY", "northcarolina": "NC",
    "northdakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhodeisland": "RI", "southcarolina": "SC", "southdakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "westvirginia": "WV",
    "wisconsin": "WI", "wyoming": "WY", "districtofcolumbia": "DC",
    # o'zbekcha yozilishi
    "nyuyork": "NY", "nyujersi": "NJ", "kaliforniya": "CA", "pensilvaniya": "PA", "illinoys": "IL",
    "vashington": "WA", "ogayo": "OH", "jorjiya": "GA", "virjiniya": "VA", "tehas": "TX", "texasshtati": "TX",
}


def _cut(v: object, n: int) -> str | None:
    s = re.sub(r"\s+", " ", str(v or "")).strip()
    if not s or "{{" in s:  # Meta makrosi to'ldirilmagan (oldindan ko'rish) — yo'q deb hisoblaymiz
        return None
    return s[:n]


def us_state(text: str | None) -> str | None:
    """«New York», «nyu-york», «NY» → 'NY'. Topilmasa None."""
    raw = (text or "").strip()
    if len(raw) == 2 and raw.upper() in STATE_TZ:
        return raw.upper()
    key = re.sub(r"[^a-z]", "", raw.lower())
    if key in STATE_NAMES:
        return STATE_NAMES[key]
    for word in re.findall(r"\b[A-Z]{2}\b", raw):  # «Brooklyn, NY» (katta harf bilan yozilgan qisqartma)
        if word in STATE_TZ:
            return word
    return None


# ================================================================ anketa (savollar)
def _norm_q(q: dict) -> dict | None:
    text = _cut(q.get("text"), 300)
    kind = q.get("type") if q.get("type") in TYPES else "text"
    field = q.get("field") if q.get("field") in FIELDS else ""
    if not text:
        return None
    out = {"text": text, "type": kind, "field": "course" if kind == "course" else field}
    if kind == "choice":
        opts = [o for o in (_cut(x, 40) for x in (q.get("options") or [])) if o][:8]
        if len(opts) < 2:
            raise ValueError(f"«{text[:40]}» — kamida 2 ta javob varianti kerak")
        out["options"] = list(dict.fromkeys(opts))
    return out


async def get_form(session: AsyncSession) -> list[dict]:
    saved = await get_setting(session, FORM_KEY)
    if not isinstance(saved, dict) or not isinstance(saved.get("questions"), list):
        return [dict(q) for q in DEFAULT_FORM]
    out = []
    for q in saved["questions"]:
        try:
            n = _norm_q(q) if isinstance(q, dict) else None
        except ValueError:
            n = None
        if n:
            out.append(n)
    return out


async def save_form(session: AsyncSession, actor: User, questions: list) -> list[dict]:
    if not isinstance(questions, list) or len(questions) > 8:
        raise ValueError("Savollar 0 tadan 8 tagacha bo'ladi")
    out = [n for n in (_norm_q(q) for q in questions if isinstance(q, dict)) if n]
    await put_setting(session, FORM_KEY, {"questions": out})
    await audit(session, actor, "botform.save", "setting", None, {"n": len(out)})
    return out


async def course_options(session: AsyncSession) -> list[str]:
    return [c.name for c in await session.scalars(select(Course).where(Course.active.is_(True)).order_by(Course.id))]


async def question_options(session: AsyncSession, q: dict) -> list[str]:
    if q["type"] == "course":
        return await course_options(session)
    return list(q.get("options") or [])


# ================================================================ havolalar
def _code() -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(6))


def go_url(ctx: Ctx, link: AdLink) -> str | None:
    base = (ctx.config.public_base_url or "").rstrip("/")
    return f"{base}/go/{link.code}" if base.startswith("https://") else None


def tg_url(ctx: Ctx, link: AdLink) -> str:
    return f"https://t.me/{ctx.bot_username or 'bot'}?start=a_{link.code}"


URL_PARAMS = ("utm_source={{site_source_name}}&utm_campaign={{campaign.name}}"
              "&utm_term={{adset.name}}&utm_content={{ad.name}}")


async def link_save(session: AsyncSession, actor: User, body: dict, link: AdLink | None = None) -> AdLink:
    title = _cut(body.get("title"), 120)
    source = _cut(body.get("source"), 40) or "Instagram"
    if link is None:
        code = _code()
        while await session.scalar(select(AdLink.id).where(AdLink.code == code)):
            code = _code()
        link = AdLink(code=code, title=title or f"{source} reklamasi", source=source, created_by_id=actor.id)
        session.add(link)
    else:
        link.title, link.source = title or link.title, source
    for f in ("campaign", "adset", "ad"):
        if f in body:
            setattr(link, f, _cut(body.get(f), 200))
    if "active" in body:
        link.active = bool(body["active"])
    await session.flush()
    await audit(session, actor, "adlink.save", "ad_link", link.id, {"title": link.title})
    return link


def _attrib(link: AdLink | None, query: dict | None = None) -> dict:
    """Manba va kampaniya: Meta URL parametrlaridan (bo'lsa), bo'lmasa havolada yozilganidan."""
    q = {k.lower(): v for k, v in (query or {}).items()}
    plat_raw = (_cut(q.get("utm_source") or q.get("platform") or q.get("site_source_name"), 20) or "").lower()
    platform = plat_raw if plat_raw in PLATFORMS else None
    source = link.source if link else "Instagram"
    if platform and source in META:
        source = PLATFORMS[platform]  # bitta havola Instagram va Facebook'da — qayerdan bosilgani aniq
    return {"source": source, "platform": platform,
            "campaign": _cut(q.get("utm_campaign") or q.get("campaign"), 200) or (link.campaign if link else None),
            "adset": _cut(q.get("utm_term") or q.get("adset"), 200) or (link.adset if link else None),
            "ad": _cut(q.get("utm_content") or q.get("ad"), 200) or (link.ad if link else None)}


def is_crawler(user_agent: str | None) -> bool:
    ua = (user_agent or "").lower()
    return any(x in ua for x in ("facebookexternalhit", "facebot", "meta-externalagent", "bot/", "crawler", "spider",
                                 "preview", "telegrambot", "whatsapp"))


async def click(session: AsyncSession, code: str, query: dict, now: datetime | None = None) -> BotVisit | None:
    """/go/<kod> bosildi: bosish yoziladi va botga kirish tokeni beriladi. Havola o'chirilgan bo'lsa — None."""
    link = await session.scalar(select(AdLink).where(AdLink.code == code[:24], AdLink.active.is_(True)))
    if link is None:
        return None
    token = secrets.token_urlsafe(8)[:11].replace("-", "x").replace("_", "y")
    v = BotVisit(link_id=link.id, token=token, state="click", clicked_at=now or utcnow(), **_attrib(link, query))
    session.add(v)
    await session.flush()
    return v


async def start(session: AsyncSession, payload: str, tg_id: int, now: datetime | None = None) -> BotVisit | None:
    """/start g_<token> (reklama → /go → bot) yoki a_<kod> (to'g'ridan-to'g'ri bot havolasi)."""
    now = now or utcnow()
    kind, _, val = payload.partition("_")
    if kind == "g":
        v = await session.scalar(select(BotVisit).where(BotVisit.token == val[:16]))
        if v is None:
            return None
        if v.tg_id and v.tg_id != tg_id:  # havolani boshqasiga yuborgan — u ham alohida tashrif
            v = BotVisit(link_id=v.link_id, state="start", source=v.source, platform=v.platform, campaign=v.campaign,
                         adset=v.adset, ad=v.ad, tg_id=tg_id, started_at=now)
            session.add(v)
        elif v.tg_id is None:
            v.tg_id, v.started_at, v.state = tg_id, now, "start"
        await session.flush()
        return v
    if kind == "a":
        link = await session.scalar(select(AdLink).where(AdLink.code == val[:24]))
        if link is None:
            return None
        v = await session.scalar(select(BotVisit).where(  # qayta /start — yangi tashrif emas
            BotVisit.link_id == link.id, BotVisit.tg_id == tg_id, BotVisit.started_at >= now - timedelta(days=1)))
        if v is None:
            v = BotVisit(link_id=link.id, state="start", tg_id=tg_id, started_at=now, **_attrib(link))
            session.add(v)
            await session.flush()
        return v
    return None


async def contact(session: AsyncSession, ctx: Ctx, v: BotVisit, *, phone: str, name: str, username: str | None,
                  lang: str, now: datetime | None = None) -> tuple[User | None, str]:
    """Raqam keldi. Qaytaradi (o'quvchi, holat): new — yangi lid | dup — bazada bor | staff — xodim raqami |
    inactive — o'chirilgan xodim akkaunti."""
    from .people import find_by_phone, tg_holder

    now = now or utcnow()
    v.contact_at = v.contact_at or now
    holder = await tg_holder(session, v.tg_id)
    if holder is not None:  # bu Telegram akkaunt bazada bor — ikkinchi profil ochilmaydi
        if not holder.is_active or holder.role != Role.STUDENT:
            v.state = "staff"
            return None, "staff" if holder.is_active else "inactive"
        if not holder.phone:
            holder.phone = phone[:40]
        v.state, v.student_id = "dup", holder.id
        await audit(session, holder, "user.join_ad", "user", holder.id, {"visit": v.id})
        return holder, "dup"
    found = await find_by_phone(session, phone)
    if found is not None and found.role != Role.STUDENT:
        v.state = "staff"
        return None, "staff"
    found = found or await phones.find_student(session, phone)
    if found is not None:
        if found.tg_id is None:
            found.tg_id, found.tg_username = v.tg_id, username or found.tg_username
        v.state, v.student_id = "dup", found.id
        await audit(session, found, "user.join_ad", "user", found.id, {"visit": v.id})
        return found, "dup"
    lead = User(role=Role.STUDENT, full_name=(name or "Anketa").strip()[:200], phone=phone[:40], tg_id=v.tg_id,
                tg_username=username, lang=lang if lang in ("uz", "ru", "en") else "uz", status=StudentStatus.LEAD,
                tz=ctx.tz, source=(v.source or "Instagram")[:40], created_at=now)
    session.add(lead)
    await session.flush()
    v.state, v.student_id = "contact", lead.id
    await audit(session, lead, "user.self_register", "user", lead.id, {"visit": v.id, "source": v.source})
    return lead, "new"


def wants_form(student: User | None) -> bool:
    """Anketa faqat yangi/voronkadagi lidga: faol o'quvchidan qayta so'ralmaydi."""
    return student is not None and student.status in (None, StudentStatus.LEAD, StudentStatus.LOST)


async def answer(session: AsyncSession, v: BotVisit, q: dict, value: str) -> None:
    value = (value or "").strip()[:300]
    v.answers = {**(v.answers or {}), q["text"][:120]: value}
    st = await session.get(User, v.student_id) if v.student_id else None
    if st is None or not value:
        return
    field = q.get("field") or ""
    if field == "course":
        c = await session.scalar(select(Course).where(Course.name == value))
        if c is not None:
            st.course_id = c.id
    elif field == "state":
        code = us_state(value)
        if code:
            st.state, st.tz = code, tz_for_state(code, st.tz)
    elif field == "level":
        st.level = value[:32]
    elif field == "goal":
        st.goal = value[:200]


async def finish(session: AsyncSession, ctx: Ctx, v: BotVisit, now: datetime | None = None) -> None:
    now = now or utcnow()
    v.done_at = v.done_at or now
    if v.state == "contact":
        v.state = "done"
    await announce(session, ctx, v, now, complete=True)


def origin_line(v: BotVisit) -> str:
    bits = [v.source or "Reklama"]
    bits += [x for x in (v.campaign, v.adset, v.ad) if x]
    return " · ".join(bits)


async def announce(session: AsyncSession, ctx: Ctx, v: BotVisit, now: datetime, complete: bool) -> None:
    """Sotuvga: yangi lid vazifasi va xabar (anketa javoblari bilan). Bir tashrif uchun bir marta."""
    from .tasks import create_task

    if v.notified_at or not v.student_id:
        return
    st = await session.get(User, v.student_id)
    if st is None:
        return
    v.notified_at = now
    answers = "\n".join(f"• {k}: {val}" for k, val in (v.answers or {}).items())
    tail = "" if complete else "(anketani oxirigacha to'ldirmadi)"
    body = "\n".join(x for x in (f"Telefon: {st.phone}", f"Reklama: {origin_line(v)}", answers, tail) if x)
    if v.state in ("contact", "done"):
        await create_task(session, ctx, title=f"Yangi lid ({v.source or 'Reklama'} · bot): {st.full_name}", body=body,
                          group="B", kind="new_lead", assignee_role=Role.SALES, student_id=st.id,
                          ref=f"lead:{st.id}:new", dedup_key=f"adlead:{st.id}", notify_now=False, now=now)
        text = (f"🧲 <b>Yangi lid — {esc(v.source or 'Reklama')} → bot</b>: {esc(st.full_name)}"
                + (f" (@{esc(st.tg_username)})" if st.tg_username else "") + f"\n📞 {esc(st.phone)}\n"
                f"📣 {esc(origin_line(v))}\n" + (esc(answers) + "\n" if answers else "") + (esc(tail) + "\n" if tail else "")
                + "Ilova → Lidlar: «Olish» bosing va 30 daqiqada qo'ng'iroq qiling.")
        for u in await users_with_role(session, Role.SALES):
            await notify(session, u, text, dedup=f"adnew:{v.id}")
        return
    if v.state == "dup" and st.status in (StudentStatus.LEAD, StudentStatus.LOST):
        who = await session.get(User, st.sales_id) if st.sales_id else None
        lost = st.status == StudentStatus.LOST
        await create_task(session, ctx, title=f"{'Qaytdi' if lost else 'Yana yozildi'} (reklama → bot): {st.full_name}",
                          body=body + ("\nAvval «yo'qotilgan» deb yopilgan edi. Qayta gaplashing." if lost else ""),
                          group="B", kind="lead_back", assignee=who, assignee_role=None if who else Role.SALES,
                          student_id=st.id, dedup_key=f"leadback:{st.id}:{now:%Y%m%d}", now=now)


async def flush(session: AsyncSession, ctx: Ctx, now: datetime | None = None) -> dict:
    """Har daqiqada: anketani tugatmaganlar sotuvga baribir ketadi; raqam bermaganga bitta eslatma."""
    from ..bot.keyboards import ikb
    from ..i18n import t

    now = now or utcnow()
    late = list(await session.scalars(select(BotVisit).where(
        BotVisit.notified_at.is_(None), BotVisit.state.in_(("contact", "dup")),
        BotVisit.contact_at <= now - FINISH_AFTER, BotVisit.contact_at >= now - timedelta(days=3))))
    for v in late:
        await announce(session, ctx, v, now, complete=False)
    stuck = list(await session.scalars(select(BotVisit).where(
        BotVisit.state == "start", BotVisit.reminded_at.is_(None), BotVisit.tg_id.is_not(None),
        BotVisit.started_at <= now - REMIND_AFTER, BotVisit.started_at >= now - timedelta(days=1))))
    from .core import enqueue
    from .people import by_tg

    sent = 0
    for v in stuck:
        v.reminded_at = now
        if await by_tg(session, v.tg_id):  # boshqa yo'l bilan ro'yxatdan o'tib bo'lgan
            continue
        lang = "uz"
        sent += await enqueue(session, v.tg_id, t("adbot_remind", lang),
                              markup=ikb([[(t("adbot_continue", lang), f"adr:{v.id}")]]), dedup=f"adremind:{v.id}")
    return {"late": len(late), "reminded": sent}


# ================================================================ statistika
async def visits_between(session: AsyncSession, start: datetime, end: datetime,
                         source: str | None = None) -> list[BotVisit]:
    q = select(BotVisit).where(or_(
        BotVisit.clicked_at.between(start, end), BotVisit.started_at.between(start, end),
        BotVisit.contact_at.between(start, end)))
    rows = list(await session.scalars(q))
    return [v for v in rows if not source or v.source == source]


def _in(dt: datetime | None, start: datetime, end: datetime) -> bool:
    return dt is not None and start <= dt < end


async def funnel(session: AsyncSession, start: datetime, end: datetime, source: str | None = None,
                 visits: list[BotVisit] | None = None) -> dict:
    """Reklama → bot voronkasi: bosdi → botga kirdi → raqam berdi → anketani to'ldirdi (havolalar kesimida)."""
    visits = visits if visits is not None else await visits_between(session, start, end, source)
    links = {lk.id: lk for lk in await session.scalars(select(AdLink))}
    per: dict[int | None, dict] = {}

    def row(lid: int | None) -> dict:
        if lid not in per:
            lk = links.get(lid)
            per[lid] = {"id": lid, "title": lk.title if lk else "Havolasiz", "code": lk.code if lk else None,
                        "source": lk.source if lk else None, "clicks": 0, "started": 0, "contact": 0, "done": 0,
                        "dup": 0, "leads": 0}
        return per[lid]

    for v in visits:
        r = row(v.link_id)
        r["clicks"] += _in(v.clicked_at, start, end)
        r["started"] += _in(v.started_at, start, end)
        if _in(v.contact_at, start, end) and v.state != "staff":
            r["contact"] += 1
            r["dup"] += v.state == "dup"
            r["leads"] += v.state in ("contact", "done")
            r["done"] += v.done_at is not None
    rows = sorted(per.values(), key=lambda r: (-r["contact"], -r["clicks"]))
    tot = {k: sum(r[k] for r in rows) for k in ("clicks", "started", "contact", "done", "dup", "leads")}
    return {"total": tot, "links": rows}


def lead_events(visits: list[BotVisit], start: datetime, end: datetime) -> list[dict]:
    """Marketing statistikasi uchun: botda raqam bergan har bir odam — lid (bazada bor bo'lsa — takror)."""
    out = []
    for v in visits:
        if not _in(v.contact_at, start, end) or v.state not in ("contact", "done", "dup") or not v.student_id:
            continue
        out.append({"at": v.contact_at, "source": v.source or "—", "campaign": v.campaign, "adset": v.adset,
                    "ad": v.ad, "form": "Telegram bot", "sid": v.student_id, "dup": v.state == "dup", "bad": False})
    return out


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


async def origin(session: AsyncSession, student_id: int) -> list[dict]:
    rows = await session.scalars(select(BotVisit).where(BotVisit.student_id == student_id,
                                                        BotVisit.state.in_(("contact", "done", "dup")))
                                 .order_by(BotVisit.id.desc()).limit(5))
    return [{"source": v.source, "campaign": v.campaign, "adset": v.adset, "ad": v.ad, "form": "Telegram bot",
             "platform": PLATFORMS.get(v.platform or "", v.platform), "at": _iso(v.contact_at),
             "state": "duplicate" if v.state == "dup" else "new", "answers": v.answers or {}} for v in rows]


async def links_json(session: AsyncSession, ctx: Ctx, start: datetime, end: datetime) -> list[dict]:
    fn = await funnel(session, start, end)
    stats = {r["id"]: r for r in fn["links"]}
    out = []
    for lk in await session.scalars(select(AdLink).order_by(AdLink.active.desc(), AdLink.id.desc())):
        s = stats.get(lk.id, {})
        out.append({"id": lk.id, "code": lk.code, "title": lk.title, "source": lk.source, "campaign": lk.campaign,
                    "adset": lk.adset, "ad": lk.ad, "active": lk.active, "go_url": go_url(ctx, lk),
                    "tg_url": tg_url(ctx, lk), "created_at": _iso(lk.created_at),
                    **{k: s.get(k, 0) for k in ("clicks", "started", "contact", "done", "dup", "leads")}})
    return out
