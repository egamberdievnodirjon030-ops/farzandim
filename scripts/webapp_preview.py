"""Mini App'ni Telegram'siz ko'rish: demo baza + server + har bir rol uchun imzolangan havola.

    python scripts/webapp_preview.py            # http://127.0.0.1:8090
    python scripts/webapp_preview.py --port 9000 --keep

Faqat lokal ko'rish uchun: soxta bot token bilan ishlaydi, haqiqiy botga ulanmaydi.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
import time
from datetime import UTC, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiohttp import web  # noqa: E402
from sqlalchemy import select  # noqa: E402

from lisanbot.config import Config  # noqa: E402
from lisanbot.db import create_all, make_engine, make_sessionmaker  # noqa: E402
from lisanbot.domain.timeutil import utcnow  # noqa: E402
from lisanbot.main import seed  # noqa: E402
from lisanbot.models import Course, Lesson, Outbox, Role, StudentStatus  # noqa: E402
from lisanbot.services import billing, coins, lessons, payments, people, student_ops  # noqa: E402
from lisanbot.services.core import Ctx, put_setting  # noqa: E402
from lisanbot.services.tasks import create_task  # noqa: E402
from lisanbot.webapp.auth import sign  # noqa: E402
from lisanbot.web import build_app  # noqa: E402

TOKEN = "123456:PREVIEW"
TG = {"owner": 1001, "finance": 1002, "sales": 1003, "admin": 1004, "teacher": 1005, "student": 1006, "marketing": 1007,
      "expert": 1008, "lead": 1009}


async def demo_data(ctx: Ctx) -> None:
    now = utcnow()
    async with ctx.sessionmaker() as s:
        await put_setting(s, "fx_usd_uzs", {"rate": 12845.5, "date": "demo"})
        from lisanbot.services.core import set_policy_value

        await set_policy_value(s, "teacher_profile_required", False, None)  # demo darslari uchun; oxirida yoqiladi
        mk = {}
        for role, name, extra in [
            (Role.OWNER, "Axmadali", {}), (Role.FINANCE, "Umida", {}), (Role.SALES, "Durdona", {}),
            (Role.ADMIN, "Nozima", {"shift": "16:00-23:00"}),
            (Role.TEACHER, "Malika Karimova", {"zoom_link": "https://zoom.us/j/1112223333", "zoom_meeting_id": "1112223333"}),
            (Role.MARKETING, "Sardor Rahimov", {}), (Role.EXPERT, "Kamola Ekspert", {}),
        ]:
            u, inv = await people.create_person(s, role, name, None, tz="Asia/Tashkent", **extra)
            await people.redeem_invite(s, inv.token, TG[role], None)
            mk[role] = u
        t2, _ = await people.create_person(s, Role.TEACHER, "Jasur Aliyev", None, tz="Asia/Tashkent")
        truck = await s.scalar(select(Course).where(Course.code == "truck"))
        nursing = await s.scalar(select(Course).where(Course.code == "nursing"))

        async def student(name, state, course, tg=None, level=None, goal=None):
            u, inv = await people.create_person(s, Role.STUDENT, name, mk[Role.SALES], state=state,
                                                tz={"NY": "America/New_York", "IL": "America/Chicago",
                                                    "CA": "America/Los_Angeles"}[state],
                                                course_id=course.id, goal=goal, level=level, phone="+1 917 555 0101",
                                                sales_id=mk[Role.SALES].id)
            if tg:
                u.status = StudentStatus.AGREED  # sinovdan keyin rozi bo'lgan
                await people.redeem_invite(s, inv.token, tg, None)
            u.consent_at = now
            return u

        ali = await student("Ali Valiyev", "NY", truck, TG["student"], "A2", "CDL imtihoni")
        enr = await payments.create_enrollment(s, ctx, ali, truck, 3, mk[Role.TEACHER], mk[Role.SALES])
        p = await payments.create_payment(s, ctx, ali, enr, 1, "zelle", ali, now=now - timedelta(days=12))
        await payments.confirm_payment(s, ctx, p, mk[Role.SALES], now=now - timedelta(days=12))
        await lessons.set_schedule(s, ctx, enr, "Du 19:00, Ch 19:00, Ju 19:00", mk[Role.ADMIN], now=now - timedelta(days=12))
        # o'tgan darslar
        for i, st in enumerate(["done", "done", "done", "no_show_student", "done", "done"]):
            s.add(Lesson(student_id=ali.id, teacher_id=mk[Role.TEACHER].id, enrollment_id=enr.id,
                         starts_at=now - timedelta(days=11 - i * 2, minutes=13), status=st,
                         charged=st != "cancelled", recording="missing" if i > 3 else "confirmed"))
        # 5 daqiqadan keyin dars — «Darsga kirish» (ilova ichidagi video) ochiq
        s.add(Lesson(student_id=ali.id, teacher_id=mk[Role.TEACHER].id, enrollment_id=enr.id,
                     starts_at=(now + timedelta(minutes=5)).replace(second=0, microsecond=0), status="scheduled"))
        await s.flush()
        await billing.recompute_due(s, enr, now)
        # baholash so'rovi yuborilgan dars (Mini App'da «Darsni baholang» banneri)
        last_done = await s.scalar(select(Lesson.id).where(Lesson.student_id == ali.id, Lesson.status == "done")
                                   .order_by(Lesson.id.desc()))
        s.add(Outbox(chat_id=TG["student"], text="fb", dedup_key=f"fb:{last_done}:u{ali.id}", sent_at=now))
        # boshqa o'quvchilar
        for i, (name, state, course, risk) in enumerate([("Dilnoza Rahimova", "IL", nursing, "high"), ("Bekzod Toshev", "CA", truck, "medium"),
                                                         ("Madina Yusupova", "NY", nursing, "low"), ("Sardor Qodirov", "NY", truck, "low")]):
            u = await student(name, state, course, level="B1")
            e = await payments.create_enrollment(s, ctx, u, course, 4, t2, mk[Role.SALES])
            pp = await payments.create_payment(s, ctx, u, e, 1, "zelle", u, now=now - timedelta(days=20))
            await payments.confirm_payment(s, ctx, pp, mk[Role.ADMIN], now=now - timedelta(days=20))
            hh = 8 + i * 2  # har o'quvchi boshqa soatda — o'qituvchi jadvali to'qnashmaydi
            await lessons.set_schedule(s, ctx, e, f"Se {hh:02d}:00, Pa {hh:02d}:00, Sh {hh:02d}:00, Ya {hh:02d}:00",
                                       mk[Role.ADMIN], now=now)
            u.risk_level = risk
            u.risk_reasons = ["feedback 3", "to'lov muddati o'tgan"] if risk == "high" else (["feedback 4"] if risk == "medium" else [])
        # lidlar
        lead1 = await student("Shahzod Ergashev", "NY", truck, level=None, goal="Ish uchun ingliz tili")
        lead1.status = "trial_done"
        lead1.trial_finished_at = now - timedelta(minutes=22)
        s.add(Lesson(student_id=lead1.id, teacher_id=mk[Role.TEACHER].id, kind="trial",
                     starts_at=now - timedelta(minutes=85), status="done"))
        lead2 = await student("Gulnora Saidova", "CA", nursing, goal="NCLEX")
        await lessons.book_trial(s, ctx, lead2, mk[Role.TEACHER], (now + timedelta(hours=5)).replace(minute=0, second=0, microsecond=0), mk[Role.SALES])
        await student("Otabek Nurmatov", "IL", truck)
        # tasdiq kutayotgan to'lov
        e2 = await payments.create_enrollment(s, ctx, lead1, truck, 3, mk[Role.TEACHER], mk[Role.SALES])
        p2 = await payments.create_payment(s, ctx, lead1, e2, 1, "zelle", lead1, now=now - timedelta(minutes=10))
        await payments.attach_proof(s, ctx, p2, "PREVIEW_FILE")
        # to'lagan, lekin jadvali hali tuzilmagan yangi o'quvchi
        nodir = await student("Kamola Ahmedova", "NY", truck, level="A1", goal="Fuqarolik intervyusi")
        e3 = await payments.create_enrollment(s, ctx, nodir, truck, 3, None, mk[Role.SALES])
        p3 = await payments.create_payment(s, ctx, nodir, e3, 1, "zelle", nodir, now=now - timedelta(hours=1))
        await payments.confirm_payment(s, ctx, p3, mk[Role.SALES], now=now - timedelta(minutes=8))
        # vazifalar
        await create_task(s, ctx, title="Qizil feedback (3/5): Dilnoza Rahimova", body="O'qituvchi: Jasur Aliyev. O'qituvchini almashtirish masalasini ko'ring.",
                          group="D", kind="feedback", severity="red", now=now - timedelta(minutes=20))
        await create_task(s, ctx, title="Ko'chirish so'rovi (O'quvchi): Bekzod Toshev", body="Istak: juma 18:00", group="B",
                          kind="reschedule", now=now - timedelta(minutes=4))
        await create_task(s, ctx, title="To'lov kechikdi: Dilnoza Rahimova", body="Bot eslatdi — shaxsan bog'laning.",
                          group="C", kind="payment_followup", now=now - timedelta(minutes=40))
        # coinlar
        for i in range(6):
            await coins.add_coin(s, ctx, mk[Role.TEACHER], 300, "lesson", f"lesson:demo{i}", status="confirmed" if i < 4 else "pending",
                                 when=now - timedelta(days=i), silent=True)
        await coins.add_coin(s, ctx, mk[Role.TEACHER], -100, "late_fine", "lesson:demo9", status="confirmed", silent=True)
        await coins.add_coin(s, ctx, mk[Role.TEACHER], 250, "renewal", "pay:demo", status="confirmed", silent=True)
        await student_ops.open_or_append_ticket(s, ctx, ali, "Zoom havolasi ochilmayapti")
        # dars materiallari
        from lisanbot.models import Material

        for title, kind, extra in [("5-dars: yo'l belgilari so'zlari", "document", {"file_name": "road-signs.pdf", "size": 845000, "tg_file_id": "PREVIEW"}),
                                   ("Talaffuz mashqi (video)", "link", {"url": "https://youtu.be/dQw4w9WgXcQ"}),
                                   ("Uyga vazifa", "text", {"text": "1) 20 ta yangi so'zni yodlang\n2) 3 ta gap tuzing"})]:
            s.add(Material(author_id=mk[Role.TEACHER].id, student_id=ali.id if kind != "link" else None, title=title,
                           kind=kind, created_at=now - timedelta(hours=len(title)), **extra))
        await s.commit()


async def demo_marketing(ctx: Ctx) -> None:
    """Marketing paneli uchun: 30 kunlik Instagram/Facebook anketalari jadvali, boshqa manbalar va Quo qo'ng'iroqlari."""
    import random

    from lisanbot.models import LeadFeed, PhoneCall, User
    from lisanbot.services import leadfeed

    rnd = random.Random(7)
    now = utcnow()
    first = ["Aziz", "Dilshod", "Nodira", "Sardor", "Madina", "Javohir", "Zarina", "Otabek", "Feruza", "Bekzod", "Laylo", "Rustam",
             "Shoira", "Ulug'bek", "Kamila", "Timur", "Sevara", "Anvar", "Mohira", "Islom"]
    last = ["Karimov", "Yusupova", "Rahimov", "Toshpo'latova", "Qodirov", "Saidova", "Nazarov", "Ismoilova", "Abdullayev", "Ergasheva"]
    camps = [("Truck CDL — dekabr", "Erkaklar 25-45", "Video: yo'l belgilari"), ("Truck CDL — dekabr", "Erkaklar 25-45", "Karusel: 3 oyda CDL"),
             ("Nursing NCLEX", "Ayollar 22-40", "Video: hamshira bo'lish"), ("Umumiy ingliz tili", "Barcha AQSh", "Rasm: bepul sinov")]
    lines = ["id\tcreated_time\tad_name\tadset_name\tcampaign_name\tform_name\tplatform\tfull_name\tphone_number\tqaysi_kurs_kerak?\tingliz_tili_darajangiz?"]
    n = 0
    for day in range(29, -1, -1):
        for _ in range(max(0, int(rnd.gauss(3.2 + (29 - day) * 0.06, 1.4)))):
            n += 1
            c, a_s, ad = rnd.choices(camps, weights=[5, 3, 3, 2])[0]
            at = now - timedelta(days=day, hours=rnd.randint(0, 20), minutes=rnd.randint(0, 59))
            lines.append("\t".join([f"l:{9000 + n}", at.strftime("%Y-%m-%dT%H:%M:%S+0000"), ad, a_s, c, "Bepul sinov darsi",
                                     rnd.choice(["ig", "ig", "ig", "fb"]), f"{rnd.choice(first)} {rnd.choice(last)}",
                                     f"p:+1{rnd.randint(2012000000, 9899999999)}", "CDL" if "Truck" in c else "NCLEX" if "Nursing" in c else "Umumiy",
                                     rnd.choice(["boshlang'ich", "o'rta", "yaxshi"])]))
    data = ("\n".join(lines)).encode("utf-16")
    async with ctx.sessionmaker() as s:
        owner = await s.scalar(select(User).where(User.role == Role.OWNER))
        sales = await s.scalar(select(User).where(User.role == Role.SALES))
        feed = LeadFeed(title="Instagram — dekabr kampaniyasi", url="https://docs.google.com/spreadsheets/d/1AbCdEfGhIjKlMnOpQrStUvWxYz/edit#gid=0",
                        source="Instagram", created_by_id=owner.id, import_existing=True)
        s.add(feed)
        await s.flush()
        await leadfeed.sync(s, ctx, feed, data=data)
        studs = list(await s.scalars(select(User).where(User.source == "Instagram")))
        for u in studs:
            u.created_at = u.created_at  # anketa vaqti LeadRow da
        from lisanbot.models import LeadRow

        rows = {r.student_id: r for r in await s.scalars(select(LeadRow).where(LeadRow.feed_id == feed.id))}
        for u in studs:
            r = rows.get(u.id)
            if r and r.submitted_at:
                u.created_at = r.submitted_at
            if rnd.random() < 0.86:
                u.sales_id, u.claimed_at = sales.id, u.created_at + timedelta(minutes=rnd.randint(1, 9))
                u.contacted_at = u.created_at + timedelta(minutes=rnd.choice([3, 6, 9, 12, 18, 25, 40, 95]))
                if rnd.random() < 0.62:
                    u.reached_at = u.contacted_at + timedelta(minutes=rnd.randint(0, 300))
                    if rnd.random() < 0.45:
                        u.status = rnd.choice([StudentStatus.TRIAL_DONE, StudentStatus.AGREED, StudentStatus.ACTIVE, StudentStatus.ACTIVE])
            for _ in range(rnd.choice([0, 1, 1, 2, 3])):
                at = u.created_at + timedelta(minutes=rnd.randint(2, 2000))
                if at > now:
                    continue
                missed = rnd.random() < 0.18
                out = not missed and rnd.random() < 0.8
                dur = 0 if missed else rnd.randint(25, 640)
                s.add(PhoneCall(quo_id=f"AC{u.id}{rnd.randint(1000, 9999)}", direction="outgoing" if out else "incoming",
                                status="no-answer" if missed else "completed", our_number="+12125550199", client_number=u.phone,
                                student_id=u.id, staff_id=None if missed else sales.id, started_at=at, duration_s=dur or None,
                                completed_at=at + timedelta(seconds=dur),
                                summary="Mijoz CDL imtihoniga 3 oyda tayyorlanmoqchi. Kechqurun 19:00 dan keyin qulay.\nKeyingi qadamlar: payshanba kuni sinov darsi"
                                if dur > 200 else None))
        for src, k in [("Telegram", 14), ("Tavsiya", 6), ("TikTok", 5)]:
            for _ in range(k):
                u, _inv = await people.create_person(s, Role.STUDENT, f"{rnd.choice(first)} {rnd.choice(last)}", sales, state="NY",
                                                     tz="America/New_York", source=src, phone=f"+1{rnd.randint(2012000000, 9899999999)}")
                u.created_at = now - timedelta(days=rnd.randint(0, 29), hours=rnd.randint(0, 20))
                u.sales_id, u.claimed_at = sales.id, u.created_at
                if rnd.random() < 0.8:
                    u.contacted_at = u.created_at + timedelta(minutes=rnd.randint(2, 60))
        from lisanbot.domain.timeutil import month_key
        from lisanbot.models import AdSpend

        mon = month_key(now, ctx.tz)
        for src, usd, note in [("Instagram", 640, "Truck CDL — dekabr"), ("Facebook", 180, None), ("TikTok", 90, "sinov kampaniya")]:
            s.add(AdSpend(period=mon, source=src, amount_cents=usd * 100, note=note))
        await s.commit()


async def demo_adbot(ctx: Ctx) -> None:
    """Reklama → Telegram bot: ikkita havola va 30 kunlik bosish → start → raqam → anketa voronkasi."""
    import random

    from lisanbot.models import User
    from lisanbot.services import adbot

    rnd = random.Random(11)
    now = utcnow()
    first = ["Jasur", "Nilufar", "Sherzod", "Gulnoza", "Akmal", "Dildora", "Bobur", "Malika", "Farrux", "Sitora"]
    last = ["Aliyev", "Karimova", "Usmonov", "Hasanova", "Tursunov", "Mirzayeva"]
    async with ctx.sessionmaker() as s:
        owner = await s.scalar(select(User).where(User.role == Role.OWNER))
        ig = await adbot.link_save(s, owner, {"title": "Instagram — CDL dekabr", "source": "Instagram"})
        st = await adbot.link_save(s, owner, {"title": "Stories — bepul sinov", "source": "Instagram", "campaign": "Stories dekabr"})
        form = await adbot.get_form(s)
        tg = 880000
        ads = [("Truck CDL — dekabr", "Erkaklar 25-45", "Video: 3 oyda CDL"), ("Nursing NCLEX", "Ayollar 22-40", "Reels: hamshira")]
        sales = await s.scalar(select(User).where(User.role == Role.SALES))
        for day in range(28, -1, -1):
            for lk, k in ((ig, 7), (st, 2)):
                for _ in range(max(0, int(rnd.gauss(k, 1.5)))):
                    at = now - timedelta(days=day, hours=rnd.randint(0, 20), minutes=rnd.randint(0, 59))
                    c, a_s, ad = rnd.choice(ads)
                    q = {"utm_source": rnd.choice(["ig", "ig", "ig", "fb"]), "utm_campaign": c, "utm_term": a_s, "utm_content": ad} if lk is ig else {}
                    v = await adbot.click(s, lk.code, q, at)
                    if rnd.random() > 0.72:
                        continue
                    tg += 1
                    v = await adbot.start(s, f"g_{v.token}", tg, at + timedelta(seconds=20))
                    if rnd.random() > 0.7:
                        continue
                    t = at + timedelta(minutes=1)
                    u, kind = await adbot.contact(s, ctx, v, phone=f"+1{rnd.randint(2012000000, 9899999999)}",
                                                  name=f"{rnd.choice(first)} {rnd.choice(last)}", username=None, lang="uz", now=t)
                    if kind == "new" and day and rnd.random() < 0.85:
                        u.sales_id, u.claimed_at = sales.id, t + timedelta(minutes=rnd.randint(1, 6))
                        u.contacted_at = t + timedelta(minutes=rnd.choice([2, 4, 7, 11, 16, 30]))
                        if rnd.random() < 0.6:
                            u.reached_at = u.contacted_at + timedelta(minutes=rnd.randint(0, 120))
                    if kind != "new" or rnd.random() > 0.85:
                        if kind == "new":
                            v.notified_at = t + timedelta(minutes=10)
                        continue
                    for qq in form:
                        opts = await adbot.question_options(s, qq)
                        await adbot.answer(s, v, qq, rnd.choice(opts) if opts else rnd.choice(["Brooklyn, NY", "Chicago IL", "Texas", "Philadelphia"]))
                    await adbot.finish(s, ctx, v, t + timedelta(minutes=2))
        await s.commit()


async def demo_booking(ctx: Ctx) -> None:
    """Botda anketa to'ldirib, sinov darsiga o'zi yozilgan yangi o'quvchi (ilovadagi bosh sahifa uchun)."""
    from lisanbot.models import User
    from lisanbot.services import booking
    from lisanbot.services import profile as P

    async with ctx.sessionmaker() as s:
        teacher = await s.scalar(select(User).where(User.tg_id == TG["teacher"]))
        P.apply(teacher, {"full_name": teacher.full_name, "birth_date": "1997-03-14", "phone": "+998901234567",
                          "lang_level": "C1", "cert_type": "IELTS", "cert_score": "7.5", "cert_date": "2025-05-01",
                          "education": "UzSWLU, ingliz filologiyasi", "exp_years": "5", "exp_text": "O'quv markazi",
                          "results": "15 o'quvchi B2 oldi", "directions": ["general", "truck", "nursing"],
                          "lesson_langs": ["uz", "ru"], "hours": {str(d): "00:00-24:00" for d in range(7)},
                          "max_trials": "3", "passport": "AA1234567", "passport_by": "IIB", "passport_date": "2018-01-01",
                          "jshshir": "12345678901234", "address": "Toshkent", "selfemp_no": "1", "selfemp_date": "2024-01-01",
                          "payout": "Uzcard", "offer_date": "2024-02-01", "start_date": "2024-02-05"}, can_docs=True)
        p = dict(teacher.profile or {})
        for k in ("photo", "cert_file", "selfemp_file", "offer_file"):
            p[k] = {"file": f"{k}.png", "name": f"{k}.png", "mime": "image/png"}
        teacher.profile = p
        from lisanbot.services.core import set_policy_value

        await set_policy_value(s, "teacher_profile_required", True, None)
        lead, _ = await people.create_person(s, Role.STUDENT, "Dilnoza Rahimova", None, invite=False, phone="+12145550123")
        lead.tg_id, lead.lang = TG["lead"], "uz"
        f = await booking.new_form(s, TG["lead"], user=lead)
        f.lang, f.course, f.level, f.state, f.tz = "uz", "general", "beginner", "TX", "America/Chicago"
        f.situation = "Ishda mijozlar bilan gaplashish va shifokor qabulida tushuntira olish uchun"
        booking.touch(f, "slots")
        slots = await booking.free_slots(s, f, utcnow())
        if slots:
            await booking.book(s, ctx, f, slots[min(2, len(slots) - 1)].start)
        await s.commit()


async def panel_links(ctx: Ctx, base: str) -> dict[str, str]:
    """Kompyuter paneli uchun bir martalik kirish havolalari (botdagi /panel bilan bir xil)."""
    from lisanbot.models import User
    from lisanbot.services.people import by_tg
    from lisanbot.webapp import panel_auth

    out = {}
    async with ctx.sessionmaker() as s:
        for role, tg_id in TG.items():
            user: User | None = await by_tg(s, tg_id)
            if user:
                row, secret = await panel_auth.new_code(s, user=user, approved=True, ttl_min=24 * 60)
                out[role] = f"{base}/app/auth/link?c={row.code}&s={secret}"
        await s.commit()
    return out


def links(base: str) -> dict[str, str]:
    from urllib.parse import quote

    out = {}
    for role, tg_id in TG.items():
        init = sign({"auth_date": str(int(time.time())), "query_id": "AAH",
                     "user": json.dumps({"id": tg_id, "first_name": role}, separators=(",", ":"))}, TOKEN)
        out[role] = f"{base}/app/#tgWebAppData={quote(init)}&tgWebAppVersion=8.0&tgWebAppPlatform=web"
    return out


class PreviewBot:
    """Ko'rish rejimi uchun soxta bot: xabar «yuboriladi», lekin hech qayerga ketmaydi."""

    async def send_message(self, chat_id, text, **kw):
        from types import SimpleNamespace

        return SimpleNamespace(message_id=int(time.time()))

    def __getattr__(self, name):
        async def noop(*a, **kw):
            return None

        return noop


async def demo_crm(ctx: Ctx) -> None:
    """CRM bo'limi: o'zimizning voronka — to'qima lidlar, kontaktlar, vazifalar, izohlar va chatlar."""
    import random

    from sqlalchemy import update

    from lisanbot.models import CrmMessage, CrmNote, CrmTask
    from lisanbot.services import crm as C
    from lisanbot.services import crm_inbox as I

    rnd = random.Random(11)
    now = utcnow()
    first = ["Aziz", "Bekzod", "Dilnoza", "Gulnora", "Jasur", "Kamola", "Laziz", "Madina", "Nodira", "Otabek", "Rustam",
             "Sardor", "Shahnoza", "Umid", "Feruza", "Zilola", "Islom", "Mohira", "Javlon", "Nigora", "Akmal", "Sevara"]
    last = ["Karimov", "Aliyev", "Rahimov", "Tursunov", "Yusupov", "Saidov", "Ergashev", "Nazarov", "Qodirov", "Mirzayev"]
    async with ctx.sessionmaker() as s:
        await I.job(s, ctx)  # platformadagi lidlar (bot, reklama, jadval) — voronkaga
        sc = await C.load_schema(s, ctx.tz)
        sales = [u for u in sc.people.values() if u.role == Role.SALES]
        sales += [u for u in sc.people.values() if u.role == Role.FINANCE]
        teachers = sc.staff_options(Role.TEACHER)
        main = sc.main()
        ru = next(p for p in sc.pipelines if p.lang == "ru")
        fid = {code: str(sc.f(code).id) for code in ("source", "course", "level", "trial_date", "trial_status", "teacher",
                                                      "start_date", "end_date", "paid_amount", "debt_amount", "pay_status",
                                                      "pay_method", "loss_reason", "age", "address", "weekdays", "lesson_time")}

        def opt(code, i=None):
            o = sc.f(code).options
            return int((o[i] if i is not None else rnd.choice(o))["id"])

        def key_opt(code, key):
            return next(int(o["id"]) for o in sc.f(code).options if o.get("key") == key)

        ch_by_src = {0: "ig", 1: "tg", 2: "sheet", 4: "fb", 5: "form", 6: "call"}
        texts_in = ["Assalomu alaykum, kurs narxi qancha?", "Sinov darsi bepulmi?", "Qaysi kunlari dars bo'ladi?",
                    "Men truck driver, menga qaysi kurs to'g'ri keladi?", "Rahmat, o'ylab ko'raman",
                    "Ertaga soat 8 da bo'shman", "To'lovni Zelle orqali qilsam bo'ladimi?"]
        texts_out = ["Va alaykum assalom! Oyiga $120, sinov darsi bepul 🙂", "Darslar haftada 3 marta, kechqurun",
                     "Ertaga 8:00 ga sinov darsini belgilab qo'ydim", "Ha, Zelle bo'ladi — rekvizitlarni yuboraman"]
        for i in range(132):
            p = ru if i % 7 == 6 else main
            stages = [x for x in sc.stages_of(p.id) if x.kind != C.UNSORTED]
            weights = [1.2 if x.kind == C.LOST else 1.5 if x.kind == C.WON else 2.4 for x in stages]
            st = rnd.choices(stages, weights=weights)[0]
            name = f"{rnd.choice(first)} {rnd.choice(last)}"
            src = rnd.choices(range(7), weights=[5, 3, 3, 1, 1, 1, 1])[0]
            channel = ch_by_src.get(src, "manual")
            c = await C.upsert_contact(s, name=name, phone=f"+1 {rnd.choice(['917', '646', '718', '347', '929'])} 555 {1000 + i:04d}",
                                       telegram=f"@{name.split()[0].lower()}_{i}" if rnd.random() < .45 else None)
            age_d = rnd.randint(0, 58)
            created = now - timedelta(days=age_d, hours=rnd.randint(0, 20))
            vals = {fid["source"]: opt("source", src), fid["course"]: opt("course"), fid["level"]: opt("level"),
                    fid["age"]: rnd.randint(22, 55)}
            if rnd.random() < .6:
                vals[fid["address"]] = rnd.choice(["New York, NY", "Chicago, IL", "Philadelphia, PA", "Brooklyn, NY", "Houston, TX"])
            idx = [x.id for x in stages].index(st.id)
            code = st.code or ""
            trial_at = created + timedelta(days=rnd.randint(1, 4), hours=rnd.randint(0, 6))
            if code in ("trial_set", "trial_done", "wait_pay", "won") or st.kind == C.WON:
                if code == "trial_set":
                    trial_at = now + timedelta(days=rnd.randint(0, 6), hours=rnd.randint(1, 10))
                vals[fid["trial_date"]] = trial_at.replace(minute=0).isoformat(timespec="minutes")
                vals[fid["trial_status"]] = key_opt("trial_status", "scheduled" if code == "trial_set" else "done")
            if st.kind == C.WON:
                start = (created + timedelta(days=rnd.randint(3, 8))).date()
                paid = rnd.choice([120, 240, 360, 480])
                debt = rnd.choice([0, 0, 0, 60, 120])
                vals.update({fid["teacher"]: rnd.choice(teachers)["id"] if teachers else None,
                             fid["start_date"]: start.isoformat(), fid["paid_amount"]: paid,
                             fid["end_date"]: (start + timedelta(days=rnd.choice([12, 30, 60, 90]))).isoformat(),
                             fid["pay_status"]: key_opt("pay_status", "debt" if debt else "full"),
                             fid["pay_method"]: opt("pay_method"), fid["weekdays"]: opt("weekdays"),
                             fid["lesson_time"]: rnd.choice(["19:00", "20:30", "21:00"])})
                if debt:
                    vals[fid["debt_amount"]] = debt
            if st.kind == C.LOST:
                vals[fid["loss_reason"]] = opt("loss_reason")
            vals = {k: v for k, v in vals.items() if v is not None}
            price = vals.get(fid["paid_amount"]) or rnd.choice([0, 120, 120, 240, 360])
            lead = await C.create_lead(s, sc, None, name=name, contact=c, pipeline_id=p.id, stage_id=st.id, price=price,
                                       responsible_id=rnd.choice(sales).id if sales else None, values=vals, channel=channel,
                                       utm={"campaign": rnd.choice(["Dekabr — truck", "Nursing lead form", "Bio link"]),
                                            "ad": f"Video {rnd.randint(1, 6)}"} if channel in ("ig", "fb", "sheet") else None)
            moved = created + timedelta(days=rnd.randint(0, max(0, min(age_d, 2 + idx))), hours=rnd.randint(0, 5))
            lead.created_at, lead.stage_at, lead.updated_at = created, moved, moved
            lead.closed_at = moved if st.kind in C.CLOSED else None
            await s.flush()
            await s.execute(update(CrmNote).where(CrmNote.lead_id == lead.id).values(created_at=created))
            if idx:
                s.add(CrmNote(lead_id=lead.id, kind="stage", text=f"Bosqich: {stages[0].name} → {st.name}",
                              author_id=lead.responsible_id, created_at=moved))
            if rnd.random() < .5:
                s.add(CrmNote(lead_id=lead.id, kind="call_out", author_id=lead.responsible_id,
                              text=f"Chiquvchi qo'ng'iroq · {rnd.randint(1, 9)}:{rnd.randint(0, 59):02d} · {sc.name_of(lead.responsible_id)}\n"
                                   "Xulosa: kurs haqida ma'lumot berildi, sinov darsiga qiziqdi",
                              created_at=created + timedelta(hours=2)))
            if rnd.random() < .35:
                s.add(CrmNote(lead_id=lead.id, kind="note", author_id=lead.responsible_id, created_at=moved,
                              text=rnd.choice(["Kechqurun 7 dan keyin qo'ng'iroq qilish kerak", "Eri bilan maslahatlashadi",
                                               "Ishdan keyin bo'sh — dam olish kunlari ma'qul", "CDL imtihoniga tayyorlanyapti"])))
            if st.kind == C.OPEN and rnd.random() < .82:
                due = now + timedelta(hours=rnd.randint(-70, 120))
                s.add(CrmTask(lead_id=lead.id, type=rnd.choice(["follow", "call", "call", "trial"]), due_at=due,
                              text=rnd.choice(["Qayta qo'ng'iroq qilish", "Sinov darsi vaqtini kelishish",
                                               "To'lov haqida eslatish", "Guruh linkini yuborish"]),
                              responsible_id=lead.responsible_id, created_by_id=lead.responsible_id, created_at=created))
            if channel in ("tg", "ig") and c.telegram is None:
                c.tg_id = 700000 + i if channel == "tg" else None
                c.ig_id = f"IG{9000 + i}" if channel == "ig" else None
            if channel in ("tg", "ig") and rnd.random() < .7:
                t = created
                for k in range(rnd.randint(2, 5)):
                    t = min(t + timedelta(minutes=rnd.randint(3, 300)), now - timedelta(minutes=40 - k))
                    out = k % 2 == 1
                    s.add(CrmMessage(lead_id=lead.id, channel=channel, direction="out" if out else "in",
                                     text=rnd.choice(texts_out if out else texts_in), chat_id=str(c.tg_id or c.ig_id or 700000 + i),
                                     conn_id="demo" if channel == "tg" else None, author_id=lead.responsible_id if out else None,
                                     created_at=t))
                lead.last_msg_at = t
        # yangi (saralanmagan) murojaatlar — Telegram biznes akkaunt va Instagram'dan
        await put_setting(s, I.TG_BIZ_KEY, {"id": "demo", "enabled": True, "can_reply": True, "name": "Lisan Academy",
                                            "username": "lisan_academy", "at": now.isoformat(timespec="seconds")})
        await put_setting(s, I.TG_BIZ_ALL, {
            "demo": {"id": "demo", "enabled": True, "can_reply": True, "name": "Lisan Academy", "user_id": 1,
                     "username": "lisan_academy", "at": now.isoformat(timespec="seconds")},
            "demo2": {"id": "demo2", "enabled": True, "can_reply": True, "name": "Lisan Support", "user_id": 2,
                      "username": "lisan_support", "at": now.isoformat(timespec="seconds")}})
        await put_setting(s, I.META_CONN_KEY, {"at": now.isoformat(timespec="seconds"), "page": "Lisan Academy",
                                               "instagram": "lisan.academy", "app": "Lisan Platforma", "ok": True})
        if ctx.config.instagram_token:  # Instagram Direct ulangan holat (namuna)
            from lisanbot.services import instagram as IG

            at = now.isoformat(timespec="seconds")
            await put_setting(s, IG.STATE_KEY, {"src": IG._src(ctx), "first_at": at, "user_id": "1", "username": "lisan.academy",
                                                "subscribed": True, "checked_at": at})
            await put_setting(s, IG.POLL_KEY, {"account": "1", "since": at, "at": at})
            await put_setting(s, IG.HOOK_KEY, {"at": at})
        for j, (ch, nm, txt) in enumerate([("tg", "Muxlisa Ergasheva", "Assalomu alaykum! Nursing kursi bormi?"),
                                           ("ig", "dilshod.ny", "Salom, narxlar qanday?"),
                                           ("tg", "Bobur Xolmatov", "Truck driverlar uchun kurs haqida bilmoqchi edim"),
                                           ("tg", "Сабина", "Здравствуйте, есть курсы на русском?"),
                                           ("ig", "nilufar_usa", "Sinov darsiga yozilsam bo'ladimi?")]):
            await I.incoming_message(s, ctx, channel=ch, chat_id=str(880000 + j) if ch == "tg" else f"IGNEW{j}", text=txt,
                                     ext_id=f"demo{j}", name=nm, conn_id="demo" if ch == "tg" else None,
                                     lang="ru" if nm == "Сабина" else None, at=now - timedelta(minutes=7 + 23 * j))
        await s.commit()


async def demo_lms(ctx: Ctx) -> None:
    """Ta'lim (kurslar): modul → dars → bloklar va amaliyot, guruh, kutubxona, tekshiruvdagi ishlar."""
    from lisanbot.models import LmsAttempt, Material, User
    from lisanbot.services import lms as L

    now = utcnow()
    async with ctx.sessionmaker() as s:
        owner = await s.scalar(select(User).where(User.role == Role.OWNER))
        teacher = await s.scalar(select(User).where(User.tg_id == TG["teacher"]))
        ali = await s.scalar(select(User).where(User.tg_id == TG["student"]))
        studs = list(await s.scalars(select(User).where(User.role == Role.STUDENT, User.id != ali.id).limit(6)))

        lib = []
        for title, folder, url in (
            ("Present Simple — jadval", "Grammatika", "https://example.com/present-simple.pdf"),
            ("100 ta kundalik fe'l", "Lug'at", "https://example.com/verbs.pdf"),
            ("Speaking savollari (A1)", "Speaking", "https://example.com/speaking-a1.pdf"),
        ):
            m = Material(author_id=owner.id, title=title, kind="link", url=url, library=True, folder=folder, public=True)
            s.add(m)
            lib.append(m)
        s.add(Material(author_id=owner.id, title="Dars rejasi shabloni", kind="text", library=True, folder="O'qituvchilar",
                       text="1. Salomlashish\n2. Yangi mavzu\n3. Amaliyot\n4. Uyga vazifa"))
        await s.flush()

        c = await L.create_course(s, owner, "Ingliz tili — Boshlang'ich (A1)", {
            "short": "Noldan boshlovchilar uchun: grammatika, lug'at va speaking",
            "description": "<p>Har bir darsda video, matn va amaliyot. Darslar ketma-ket ochiladi.</p>",
            "level": "A1", "status": "published", "gamification": True, "stars_per_lesson": 10, "stars_per_point": 2,
            "certificate_enabled": True, "certificate_min_score": 60, "chat_url": "https://t.me/lisan_a1_group"})
        mod1 = (await L.tree(s, c.id))[0]["module"]
        await L.update_module(s, owner, mod1, {"title": "1-modul. Tanishuv", "status": "published"})
        mod2 = await L.create_module(s, owner, c, "2-modul. Kundalik hayot")
        await L.update_module(s, owner, mod2, {"status": "published"})

        l1 = await L.create_lesson(s, owner, mod1, "1.1 Salomlashish va tanishuv")
        await L.update_lesson(s, owner, l1, {"status": "published", "pinned": [lib[2].id]})
        for btype, data in (
            ("text", {"title": "Bugungi dars", "html": "<p>Bugun o'zingizni tanishtirishni o'rganamiz:</p>"
                      "<ul><li><b>Hello!</b> — Salom!</li><li><b>My name is ...</b> — Mening ismim ...</li>"
                      "<li><b>I am from ...</b> — Men ...danman</li></ul>"}),
            ("video", {"title": "Video dars", "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                       "description": "Videoni oxirigacha ko'ring, keyin savolga javob bering."}),
            ("message", {"author": "Malika Karimova", "tone": "tip",
                         "html": "<p>Har bir iborani ovoz chiqarib 3 marta takrorlang — talaffuz tez o'rnashadi.</p>"}),
            ("quiz", {"task": {"type": "single", "title": "«Men O'zbekistondanman» inglizchada qanday?",
                               "data": {"options": ["I am from Uzbekistan", "I from Uzbekistan", "Me is Uzbekistan"],
                                        "correct": "o1"}, "explanation": "I bilan doim am ishlatiladi."}}),
            ("files", {"title": "Qo'shimcha materiallar", "material_ids": [lib[0].id, lib[1].id]}),
            ("divider", {"title": "Mustahkamlash"}),
            ("checklist", {"title": "Darsdan keyin", "items": ["Videoni ko'rdim", "Iboralarni 3 marta takrorladim",
                                                               "Tezkor savolga javob berdim"]}),
            ("poll", {"question": "Dars qanchalik tushunarli bo'ldi?", "options": ["Juda oson", "Normal", "Qiyin"]}),
            ("button", {"text": "Guruh chatiga o'tish", "url": "https://t.me/lisan_a1_group", "style": "telegram",
                        "note": "Savollaringizni guruhda bering"}),
        ):
            await L.create_block(s, owner, l1, btype, data=data)

        l2 = await L.create_lesson(s, owner, mod1, "1.2 To be: am / is / are")
        await L.update_lesson(s, owner, l2, {"status": "published", "p_enabled": True, "p_mode": "test", "p_pass": 70,
                                             "p_attempts": 3, "p_description": "Avtomatik tekshiriladi, 70% dan o'tasiz."})
        await L.create_block(s, owner, l2, "text", data={"title": "Qoida", "html": "<p><b>I</b> am, <b>you/we/they</b> are, "
                                                         "<b>he/she/it</b> is.</p>"})
        await L.create_block(s, owner, l2, "audio", data={"title": "Talaffuz", "url": "https://example.com/to-be.mp3"})
        await L.create_block(s, owner, l2, "code", data={"language": "", "code": "I am\nYou are\nHe is\nShe is\nIt is"})
        await L.import_tasks(s, owner, l2, (
            "? Men ... o'qituvchiman.\n+ am\n- is\n- are\n* I bilan doim am ishlatiladi.\n\n"
            "? She ... a student. «is» to'g'ri.\n= to'g'ri\n\n"
            "? Bo'sh joylarni to'ldiring\n~ I [am] from Uzbekistan. You [are|'re] from Brazil.\n\n"
            "? So'zlarni tartiblang\n> She is my sister\n\n"
            "? Juftliklarni toping\nI = am\nYou = are\nHe = is"))
        await L.create_task(s, owner, l2, "multiple", title="Qaysilari to'g'ri?",
                            data={"options": ["We are friends", "He are tall", "They are here"], "correct": ["o1", "o3"]})

        l3 = await L.create_lesson(s, owner, mod1, "1.3 O'zim haqimda (yozma va og'zaki)")
        await L.update_lesson(s, owner, l3, {"status": "published", "p_enabled": True, "p_mode": "learning",
                                             "p_description": "O'qituvchi tekshiradi va izoh qoldiradi."})
        await L.create_block(s, owner, l3, "text", data={"title": "Namuna", "html": "<p>Hello! My name is Aziz. "
                                                         "I am 20. I am from Tashkent.</p>"})
        await L.create_task(s, owner, l3, "essay", title="O'zingiz haqingizda 5 ta gap yozing", data={"min_words": 15})
        await L.create_task(s, owner, l3, "speaking", title="O'zingizni ovozli tanishtiring",
                            data={"max_seconds": 60, "sample_text": "Hello! My name is ... I am from ..."})
        await L.create_task(s, owner, l3, "short", title="«Salom» inglizchada", data={"accepted": ["Hello", "Hi"]})

        l4 = await L.create_lesson(s, owner, mod2, "2.1 Kun tartibi")
        await L.update_lesson(s, owner, l4, {"status": "published", "p_enabled": True, "p_mode": "exam", "p_pass": 60,
                                             "p_attempts": 1, "p_time_min": 15, "p_display": "sequential"})
        await L.create_block(s, owner, l4, "embed", data={"title": "Quizlet: kundalik fe'llar",
                                                          "url": "https://quizlet.com/embed/example", "height": 420})
        await L.create_task(s, owner, l4, "true_false", title="«I get up at 7» — «Men 7 da turaman»", data={"correct": True})
        await L.create_task(s, owner, l4, "short", title="«nonushta» inglizchada", data={"accepted": ["breakfast"]})
        l5 = await L.create_lesson(s, owner, mod2, "2.2 Ovqatlanish (tayyorlanmoqda)")
        await L.create_block(s, owner, l5, "text", data={"title": "Qoralama", "html": "<p>Tez orada.</p>"})

        c2 = await L.create_course(s, owner, "IELTS Speaking intensiv", {"short": "Part 1-2-3 bo'yicha mashg'ulotlar",
                                                                         "level": "B2", "status": "draft"})
        await L.create_lesson(s, owner, (await L.tree(s, c2.id))[0]["module"], "Part 1: savollar turlari")

        g = await L.save_group(s, owner, c, {"title": "A1 — ertalabki guruh", "curator_id": teacher.id,
                                             "chat_url": "https://t.me/lisan_a1_group", "access_days": 180})
        await L.enroll(s, owner, c, [ali, *studs], group=g)
        await s.flush()

        # Ali: 1.1 o'qildi, 1.2 test topshirildi, 1.3 yozma/og'zaki — tekshiruvda
        await L.mark_read(s, ctx.tz, ali, l1, c)
        b_quiz = next(b for b in await L.lesson_blocks(s, l1.id) if b.type == "quiz")
        await L.check_quiz(s, ctx.tz, ali, b_quiz, {"choice": "o1"})
        await L.lesson_feedback(s, ctx.tz, ali, l1, c, 1, "Juda tushunarli!")
        a = await L.start_attempt(s, ctx.tz, ali, l2, c)
        answers = {"single": {"choice": "o1"}, "true_false": {"value": True}, "fill_gaps": {"gaps": ["am", "are"]},
                   "word_order": {"tokens": ["w0", "w1", "w2", "w3"]}, "multiple": {"choices": ["o1", "o3"]},
                   "matching": {"pairs": {"p1": "p1", "p2": "p2", "p3": "p3"}}}
        for t in await L.lesson_tasks(s, l2.id):
            if t.type in answers:
                await L.save_answer(s, ali, a.id, t.id, answers[t.type])
        await L.submit(s, a, ali)
        await L.mark_read(s, ctx.tz, ali, l2, c)
        a3 = await L.start_attempt(s, ctx.tz, ali, l3, c)
        for t in await L.lesson_tasks(s, l3.id):
            if t.type == "essay":
                await L.save_answer(s, ali, a3.id, t.id, {"text": "Hello! My name is Ali. I am 19 years old. I am from "
                                                                   "New York. I am a student. I like football."})
            elif t.type == "short":
                await L.save_answer(s, ali, a3.id, t.id, {"text": "Hello"})
        await L.submit(s, a3, ali)
        await L.mark_read(s, ctx.tz, ali, l3, c)

        # boshqa o'quvchilar: kimdir 1.1 da to'xtagan, kimdir yozma ishini kecha topshirgan (24 soatdan oshgan)
        for i, st in enumerate(studs[:4]):
            await L.mark_read(s, ctx.tz, st, l1, c)
            if i % 2 == 0:
                at = await L.start_attempt(s, ctx.tz, st, l2, c)
                for t in await L.lesson_tasks(s, l2.id):
                    wrong = {"single": {"choice": "o2"}, "true_false": {"value": False}, "fill_gaps": {"gaps": ["is", "are"]},
                             "word_order": {"tokens": ["w1", "w0", "w2", "w3"]}, "multiple": {"choices": ["o1", "o2"]},
                             "matching": {"pairs": {"p1": "p2", "p2": "p1", "p3": "p3"}}}
                    await L.save_answer(s, st, at.id, t.id, (answers if i == 0 else wrong)[t.type])
                await L.submit(s, at, st)
            if i == 1:
                at = await L.start_attempt(s, ctx.tz, st, l3, c)
                for t in await L.lesson_tasks(s, l3.id):
                    if t.type == "essay":
                        await L.save_answer(s, st, at.id, t.id, {"text": f"My name is {st.full_name.split()[0]}. I am from "
                                                                        "Samarkand. I have a cat. I like tea."})
                await L.submit(s, at, st)
                at.submitted_at = now - timedelta(hours=30)
        for at in await s.scalars(select(LmsAttempt).where(LmsAttempt.status == "done")):
            at.submitted_at = at.submitted_at or now
        # kurs eksperti — birinchi kursga biriktirilgan
        expert = await s.scalar(select(User).where(User.tg_id == TG["expert"]))
        first = (await L.list_courses(s, include_archived=True))[0]["course"]
        await L.set_expert_courses(s, owner, expert, [first.id])
        await s.commit()


async def demo_history(ctx: Ctx) -> None:
    """«Bosh sahifa» grafiklari uchun 3 oylik tarix: o'sib borayotgan tushum, kunlik darslar, bugungi jadval."""
    import random

    from lisanbot.models import Payment, User

    rnd = random.Random(7)
    now = utcnow()
    async with ctx.sessionmaker() as s:
        teachers = list(await s.scalars(select(User).where(User.role == Role.TEACHER).order_by(User.id)))
        sales = await s.scalar(select(User).where(User.role == Role.SALES))
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        names = ["Aziz Karimov", "Nilufar Usmonova", "Jahongir Rasulov", "Malika Tursunova", "Rustam Ismoilov", "Zarina Qosimova",
                 "Behruz Sobirov", "Lola Hamidova", "Farrux Nazarov", "Sevara Aliyeva", "Ulug'bek Jo'rayev", "Mohira Raxmonova",
                 "Doniyor Xolmatov", "Shaxnoza Ergasheva", "Islom Mirzayev", "Kamila Yo'ldosheva"]
        rows = []
        for i, name in enumerate(names):
            u, _ = await people.create_person(s, Role.STUDENT, name, sales, state="NY", tz="America/New_York",
                                              course_id=course.id, phone=f"+1 917 555 2{i:03d}", sales_id=sales.id)
            u.status, u.consent_at = StudentStatus.ACTIVE, now
            u.risk_level = "medium" if i % 7 == 3 else "low"
            enr = await payments.create_enrollment(s, ctx, u, course, 3, teachers[i % len(teachers)], sales)
            enr.status = "active"
            enr.next_due_at = now + timedelta(days=rnd.randint(3, 26))
            rows.append((u, enr))
        await s.flush()
        # to'lovlar: har kim taxminan 4 haftada bir; yangi o'quvchilar sekin qo'shilib boradi → tushum o'sadi
        for i, (u, enr) in enumerate(rows):
            day = 118 - i * 6 - rnd.randint(0, 5)
            first = True
            while day >= 0:
                amt = rnd.choice([24000, 36000, 36000, 48000])
                at = now - timedelta(days=day, hours=rnd.randint(0, 9))
                s.add(Payment(student_id=u.id, enrollment_id=enr.id, months=1, lessons=12, list_cents=amt, amount_cents=amt,
                              method="stripe", status="confirmed", is_first=first, confirmed_at=at, created_at=at))
                first = False
                day -= rnd.randint(26, 31)
        # so'nggi 15 kundagi darslar (o'tgan / qoldirilgan) va bugungi jadval
        for d in range(15, 0, -1):
            day0 = (now - timedelta(days=d)).replace(hour=13, minute=0, second=0, microsecond=0)
            for j, (u, enr) in enumerate(rnd.sample(rows, rnd.randint(4, 9))):
                st = rnd.choices(["done", "no_show_student", "no_show_teacher", "cancelled"], weights=[86, 8, 2, 4])[0]
                s.add(Lesson(student_id=u.id, teacher_id=enr.teacher_id, enrollment_id=enr.id, starts_at=day0 + timedelta(hours=j),
                             status=st, charged=st != "cancelled", recording="confirmed"))
        today = now.replace(minute=0, second=0, microsecond=0)
        for j, (u, enr) in enumerate(rows[:6]):
            at = today + timedelta(hours=j - 3)
            s.add(Lesson(student_id=u.id, teacher_id=enr.teacher_id, enrollment_id=enr.id, starts_at=at,
                         status="done" if at + timedelta(hours=1) < now else "scheduled", recording="confirmed"))
        await s.commit()


async def demo_meta_ads(ctx: Ctx) -> None:
    """«Reklama kabineti»: Meta reklama hisobining 75 kunlik namunaviy ma'lumoti (tarmoqqa chiqmaydi)."""
    import random

    from sqlalchemy import delete

    from lisanbot.domain.timeutil import local
    from lisanbot.models import AdSpend, MetaAdAccount, MetaAdDay, MetaBalanceLog
    from lisanbot.services import meta_ads

    rnd = random.Random(5)
    now = utcnow()
    acc_id = ctx.config.meta_ad_account_ids[0]
    # kampaniya → to'plam → reklamalar (nomlar lid formasi va bot havolalaridagi bilan bir xil — «bizga kelgan» moslanadi)
    plan = [("c1", "Truck CDL — dekabr", "OUTCOME_LEADS", "ACTIVE", 2500, [("s1", "Erkaklar 25-45", [
                ("a1", "Video: yo'l belgilari", 9.0), ("a2", "Karusel: 3 oyda CDL", 6.0), ("a3", "Video: 3 oyda CDL", 7.0)])]),
            ("c2", "Nursing NCLEX", "OUTCOME_LEADS", "ACTIVE", 1200, [("s2", "Ayollar 22-40", [
                ("a4", "Video: hamshira bo'lish", 6.5), ("a5", "Reels: hamshira", 3.5)])]),
            ("c3", "Stories dekabr", "OUTCOME_ENGAGEMENT", "ACTIVE", None, [("s3", "Stories — bepul sinov", [
                ("a6", "Stories: bepul sinov", 4.0)])]),
            ("c4", "Umumiy ingliz tili", "OUTCOME_TRAFFIC", "PAUSED", None, [("s4", "Barcha AQSh", [("a7", "Rasm: bepul sinov", 5.0)])])]
    today = local(now, ctx.tz).date()
    async with ctx.sessionmaker() as s:
        spent_by_day: dict[str, int] = {}
        for back in range(74, -1, -1):
            day = (today - timedelta(days=back)).isoformat()
            total = 0
            for cid, cname, _obj, status, _b, sets in plan:
                if cid == "c4" and back < 20:  # 20 kun oldin to'xtatilgan
                    continue
                if cid == "c3" and back > 40:
                    continue
                for sid, sname, ads in sets:
                    for aid, aname, base in ads:
                        usd = max(0.0, rnd.gauss(base * (0.55 if back == 0 else 1), base * 0.18))
                        for plat, share in (("instagram", 0.68), ("facebook", 0.27), ("messenger", 0.05)):
                            cents = round(usd * share * 100)
                            if cents <= 0:
                                continue
                            imp = int(cents / 100 / rnd.uniform(6.5, 11) * 1000)
                            clicks = int(imp * rnd.uniform(0.009, 0.017))
                            links = int(clicks * rnd.uniform(0.6, 0.8))
                            cpl = 7.5 if cid != "c4" else 22.0
                            leads = sum(rnd.random() < (cents / 100) / cpl for _ in range(1)) + int((cents / 100) // (cpl * 1.6))
                            msgs = int(rnd.random() < 0.35) if cid == "c3" else 0
                            acts = {"link_click": links, "landing_page_view": int(links * 0.7), "post_engagement": int(clicks * 1.6),
                                    "video_view": int(imp * 0.22) if "Video" in aname or "Reels" in aname else 0}
                            if cid == "c3":
                                leads = 0  # yozishma kampaniyasi: lid emas, yozishma
                            if leads:
                                acts["lead"] = leads
                            if msgs:
                                acts[meta_ads.MSG_TYPE] = msgs
                            s.add(MetaAdDay(account_id=acc_id, day=day, platform=plat, campaign_id=cid, campaign=cname,
                                            adset_id=sid, adset=sname, ad_id=aid, ad=aname, spend=cents, impressions=imp,
                                            clicks=clicks, link_clicks=links, leads=leads, messages=msgs,
                                            actions={k: v for k, v in acts.items() if v}))
                            total += cents
            spent_by_day[day] = total
        # balans: oldindan to'langan hisob, qoldiq kamayganda 500$ / 1000$ to'ldiriladi
        avail, lifetime = 62000, 318000
        for back in range(74, -1, -1):
            day = (today - timedelta(days=back)).isoformat()
            at = now - timedelta(days=back, hours=2)
            if avail < 16000:
                avail += 100000 if back % 2 else 50000
                s.add(MetaBalanceLog(account_id=acc_id, at=at - timedelta(hours=6), available=avail, amount_spent=lifetime, balance_due=0))
            avail -= spent_by_day[day]
            lifetime += spent_by_day[day]
            s.add(MetaBalanceLog(account_id=acc_id, at=at, available=avail, amount_spent=lifetime, balance_due=0))
        camps = [{"id": cid, "name": cname, **meta_ads._status(status), "objective": obj,
                  "objective_label": meta_ads.OBJECTIVES.get(obj), "daily": b, "lifetime": None, "remaining": None,
                  "start": None, "stop": None,
                  "adsets": [{"id": sid, "name": sname, **meta_ads._status(status), "daily": None if b else 900, "lifetime": None,
                              "remaining": None} for sid, sname, _ads in sets]}
                 for cid, cname, obj, status, b, sets in plan]
        camps.append({"id": "c5", "name": "Yanvar — yangi guruh", **meta_ads._status("PENDING_REVIEW"), "objective": "OUTCOME_LEADS",
                      "objective_label": "Lidlar", "daily": 1500, "lifetime": None, "remaining": None, "start": None, "stop": None,
                      "adsets": []})
        acc = MetaAdAccount(account_id=acc_id, name="Lisan Academy — reklama", currency="USD", timezone="America/New_York",
                            status=1, is_prepay=True, amount_spent=lifetime, balance_due=0, spend_cap=0, available=avail,
                            funding_text=f"Available balance (${avail / 100:,.2f} USD)", campaigns=camps,
                            synced_at=now - timedelta(minutes=12), insights_from=(today - timedelta(days=74)).isoformat())
        s.add(acc)
        await s.flush()
        # qo'lda kiritilgan Instagram/Facebook xarajati endi Meta'dan avtomatik keladi
        await s.execute(delete(AdSpend).where(AdSpend.source.in_(("Instagram", "Facebook")), AdSpend.auto_key.is_(None)))
        await meta_ads.feed_adspend(s, ctx, acc, {d[:7] for d in spent_by_day})
        await s.commit()


def _demo_pdf(lines: list[str]) -> bytes:
    """Namunaviy PDF (kutubxonasiz): himoya ko'rinishini sinash uchun bitta bet matn."""
    ops = ["BT /F1 26 Tf 60 770 Td (" + lines[0] + ") Tj ET"]
    ops += [f"BT /F1 15 Tf 60 {720 - i * 30} Td ({x}) Tj ET" for i, x in enumerate(lines[1:])]
    ops += ["0.15 0.39 0.92 rg 60 300 475 6 re f"]
    stream = "\n".join(ops).encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out, offs = bytearray(b"%PDF-1.4\n"), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{x:010d} 00000 n \n".encode() for x in offs)
    out += f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


async def demo_protect(ctx: Ctx) -> None:
    """Materiallar himoyasi: diskdagi PDF/video (o'quvchi faqat ko'radi) va rahbar jurnali uchun yozuvlar."""
    import shutil

    from lisanbot.models import ContentView, Material, User

    root = Path(ctx.config.materials_dir)
    root.mkdir(parents=True, exist_ok=True)
    (root / "lesson5.pdf").write_bytes(_demo_pdf(["Lesson 5: Road signs", "1. STOP - to'xtang", "2. YIELD - yo'l bering",
                                                   "3. ONE WAY - bir tomonlama", "4. NO PARKING - to'xtash taqiqlangan",
                                                   "Homework: 10 ta gap tuzing"]))
    has_video = False
    if shutil.which("ffmpeg"):  # namunaviy video (bo'lmasa — faqat PDF)
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=4",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(root / "intro.mp4"))
        has_video = await proc.wait() == 0
    async with ctx.sessionmaker() as s:
        teacher = await s.scalar(select(User).where(User.role == Role.TEACHER).order_by(User.id))
        owner = await s.scalar(select(User).where(User.role == Role.OWNER))
        ali = await s.scalar(select(User).where(User.tg_id == TG[Role.STUDENT]))
        now = utcnow()
        pdf = Material(author_id=teacher.id, student_id=None, title="5-dars: yo'l belgilari (PDF)", kind="document",
                       file_path="lesson5.pdf", file_name="lesson5.pdf", mime="application/pdf",
                       size=(root / "lesson5.pdf").stat().st_size, created_at=now - timedelta(minutes=5))
        s.add(pdf)
        if has_video:
            s.add(Material(author_id=teacher.id, title="Kirish videosi", kind="video", file_path="intro.mp4",
                           file_name="intro.mp4", mime="video/mp4", size=(root / "intro.mp4").stat().st_size,
                           created_at=now - timedelta(minutes=3)))
        lib = Material(author_id=owner.id, title="Grammar Book (kurs kitobi)", kind="document", file_path="lesson5.pdf",
                       file_name="grammar-book.pdf", mime="application/pdf", size=(root / "lesson5.pdf").stat().st_size,
                       library=True, folder="Kitoblar", public=True)
        s.add(lib)
        await s.flush()
        for uid, mat, ev, inl, ago in [(teacher.id, lib, "view", False, 35), (teacher.id, lib, "view", False, 180),
                                       (teacher.id, lib, "shot", False, 178), (teacher.id, pdf, "view", True, 1500),
                                       (ali.id, pdf, "view", True, 60), (ali.id, pdf, "shot", True, 58)]:
            s.add(ContentView(user_id=uid, material_id=mat.id, title=mat.title, event=ev, in_lesson=inl,
                              at=now - timedelta(minutes=ago)))
        await s.commit()


async def demo_calls(ctx: Ctx) -> None:
    """«Qo'ng'iroqlar»: ikki menejerning suhbatlari va AI tahlili — hammasi to'qima, hech qaysi xizmatga so'rov ketmaydi."""
    import random

    from lisanbot.models import CallReview, CrmLead, CrmNote, PhoneCall, User
    from lisanbot.services import callai
    from lisanbot.services.core import put_setting

    rnd = random.Random(5)
    now = utcnow()
    intro = "Assalomu alaykum! Men Durdona, Lisan Academy'dan. Ariza qoldirgan ekansiz, hozir gaplashishga qulaymi?"
    talks = [
        [("A", intro), ("B", "Va alaykum assalom. Ha, qulay, mashinada turibman."), ("A", "Zo'r. Ingliz tilini nima maqsadda o'rganmoqchisiz?"),
         ("B", "CDL olmoqchiman. Inspektor bilan gaplashganda qiynalib qolaman, belgilarni ham yaxshi o'qiyolmayman."),
         ("A", ("Tushunarli. Bizda haydovchilar uchun alohida kurs bor: yo'l belgilari, inspektor bilan muloqot, imtihon savollari. "
                "Darslar yakkama-yakka, vaqtini o'zingiz tanlaysiz, ustoz ham o'zbekcha tushuntiradi. Haftasiga uch marta o'tilsa, "
                "uch oyda imtihonga tayyor bo'lasiz.")),
         ("B", "Narxi qancha bo'ladi? Menga qimmatlik qilsa kerak."),
         ("A", "Avval bepul sinov darsi bor, darajangizni ko'ramiz. Keyin dasturga qarab narxini aniq aytaman."),
         ("B", "Mayli, sinab ko'rsak bo'ladi. Payshanba kechqurun bo'shman."),
         ("A", "Yaxshi, payshanba soat yettiga yozdim. Botga havola yuboraman, o'sha yerdan kirasiz. Rahmat sizga!")],
        [("A", "Alo, kurs bo'yicha yozgan ekansiz."), ("B", "Ha, qancha turadi?"),
         ("A", ("Darsi yigirma dollar, haftada uch marta o'tamiz, hammasi onlayn, platformamiz bor, ustozlarimiz tajribali, ko'p odam "
                "o'qiyapti, natijasi ham yaxshi, sizga ham albatta foydasi tegadi deb o'ylayman.")),
         ("B", "Qimmat ekan. O'ylab ko'raman, erim bilan maslahatlashaman."), ("A", "Xo'p, mayli."), ("B", "Xayr.")],
        [("A", intro), ("B", "Hozir ishdaman, gaplasholmayman. Kechqurun telefon qiling."),
         ("A", "Tushunarli, uzr so'rayman. Ertaga soat sakkizda qo'ng'iroq qilsam bo'ladimi?"), ("B", "Ha, bo'ladi."), ("A", "Xo'p, rahmat, ertaga gaplashamiz.")],
        [("A", intro), ("B", "Ha, eshitaman."), ("A", "Ingliz tili sizga birinchi navbatda nima uchun kerak?"),
         ("B", "Ishxonada mijozlar bilan gaplashishim kerak, tushunaman, lekin gapirolmayman."),
         ("A", "Hozir darajangiz qanday, oldin o'qiganmisiz?"), ("B", "Maktabda o'qiganman, keyin kursga borganman."),
         ("A", "Qaysi kunlari vaqtingiz bo'sh?"), ("B", "Dushanba va chorshanba ishdan keyin."),
         ("A", ("Unda sizga mos General English kursimiz bor, darslar onlayn, yakkama-yakka, aynan ish joyidagi suhbatlarni mashq qilasiz. "
                "Bir dars o'n besh dollar, avval bepul sinov darsi bo'ladi.")),
         ("B", "Yaxshi, bugun Zelle orqali to'layman."), ("A", "Zo'r! Dushanba soat yettidan boshlaymiz, to'lov havolasini botga yuboraman. Rahmat sizga!")],
    ]
    async with ctx.sessionmaker() as s:
        one = await s.scalar(select(User).where(User.role == Role.SALES))
        two, _ = await people.create_person(s, Role.SALES, "Zarina Umarova", None, phone="+998901110022")
        await s.flush()
        calls = list(await s.scalars(select(PhoneCall).where(PhoneCall.started_at >= now - timedelta(days=7)).order_by(PhoneCall.started_at.desc())))
        leads = [x for x in await s.scalars(select(CrmLead).order_by(CrmLead.id.desc()).limit(40)) if x.name]
        for i in range(16):  # bugungi ish kuni ham bo'sh turmasin
            no = i % 5 == 3
            c = PhoneCall(quo_id=f"demo:{i}", direction="incoming" if i % 6 == 4 else "outgoing", status="no-answer" if no else "completed",
                          our_number="+12125550199", client_number=f"+1917555{1000 + i}", staff_id=(two if i % 3 == 2 else one).id,
                          started_at=now - timedelta(minutes=25 + i * 47), duration_s=0 if no else rnd.randint(70, 900),
                          completed_at=now - timedelta(minutes=20 + i * 47), lead_id=leads[i].id if i < len(leads) else None)
            s.add(c)
            calls.append(c)
        await s.flush()
        for n, c in enumerate(x for x in calls if x.status == "completed" and (x.duration_s or 0) >= 45 and x.staff_id):
            c.recording_url = "/demo-rec.wav"
            pick = (1, 2, 1, 0)[n % 4] if c.staff_id == two.id else (0, 3, 2, 0)[n % 4]
            t, words, pace = 0.0, [], rnd.uniform(0.34, 0.46)
            for who, text in talks[pick]:
                for w in text.replace("Durdona", "Zarina" if c.staff_id == two.id else "Durdona").split():
                    words += [{"type": "word", "text": w, "start": t, "end": t + pace * 0.9, "speaker_id": who, "logprob": -0.12}]
                    t += pace
                t += 0.8
            lines, metrics = callai.build({"words": words, "audio_duration_secs": t, "language_code": "uz", "speakers": {
                "A": {"lively": round(rnd.uniform(1.4, 3.4), 2), "cuts": rnd.randint(0, 2)}, "B": {"lively": 2.2, "cuts": 0}}})
            metrics.pop("ids")
            metrics["mgr"] = {"who": "A", "how": "voice" if n else "text", "learned": True}
            score, res = callai.evaluate(await callai._score_local(s, c, lines, metrics), metrics)
            s.add(CallReview(call_id=c.id, status="done", attempts=0, lines=lines, metrics=metrics, result=res, score=score,
                             audio_s=c.duration_s, created_at=c.started_at, done_at=c.started_at + timedelta(minutes=15)))
        newest = next(c for c in sorted(calls, key=lambda x: x.started_at, reverse=True) if c.recording_url)
        rv = await s.scalar(select(CallReview).where(CallReview.call_id == newest.id))
        rv.status, rv.result, rv.score, rv.lines, rv.metrics = "queued", None, None, None, None
        third = sorted((c for c in calls if c.recording_url and c is not newest), key=lambda x: x.started_at, reverse=True)[1]
        rv = await s.scalar(select(CallReview).where(CallReview.call_id == third.id))  # ovozi ham, gapi ham yordam bermagan holat
        rv.metrics = {**rv.metrics, "mgr": {"who": None, "how": None}}
        rv.score, rv.result = callai.evaluate(await callai._score_local(s, third, rv.lines, rv.metrics), rv.metrics)
        await put_setting(s, callai.VOICE_KEY, {str(one.id): {"v": [0.1] * 8, "n": 14}, str(two.id): {"v": [0.2] * 8, "n": 9}})
        rated = [r for r in await s.scalars(select(CallReview).where(CallReview.score.is_not(None)).order_by(CallReview.id).limit(7))]
        for r in rated:
            r.human = max(0, min(100, round(r.score) + rnd.randint(-12, 8)))
        await s.flush()
        await callai.relearn(s)
        for c in calls:
            if c.lead_id:
                s.add(CrmNote(lead_id=c.lead_id, kind="call_in" if c.direction == "incoming" else "call_out", author_id=c.staff_id,
                              text=f"{'Kiruvchi' if c.direction == 'incoming' else 'Chiquvchi'} qo'ng'iroq" + (
                                  f", {c.duration_s // 60}:{c.duration_s % 60:02d}" if c.duration_s else ": javob yo'q"), created_at=c.started_at, meta={"call_id": c.id}))
        await s.commit()


async def demo_voice(ctx: Ctx) -> None:
    """Telefonga o'zi javob beradigan yordamchi: tayyor holat va bitta suhbat (to'qima)."""
    from lisanbot.services import voiceagent as va
    from lisanbot.services.core import put_setting

    now = utcnow()
    said = [("agent", va.greeting(va.DEFAULT)), ("user", "Assalomu alaykum. Truck kursi qancha turadi?"),
            ("agent", "Bir dars o'n ikki dollar, birinchi sinov darsi bepul. Sizga DOT tekshiruvi uchun kerakmi yoki CDL uchunmi?"),
            ("user", "DOT uchun. Inspektor gapirsa, tushunmay qolaman."),
            ("agent", "Tushunarli, kursda aynan shu suhbatlar mashq qilinadi. Ismingiz nima?"), ("user", "Jasur. Ohayodaman, ertaga kechqurun telefon qilinglar."),
            ("agent", "Yozib qo'ydim, Jasur. Xodimimiz qo'ng'iroq qilib, bepul sinov darsini belgilab beradi. Sog' bo'ling!")]
    got = {"name": "Jasur", "course": "English for Truck Drivers", "state": "OH", "callback": "ertaga kechqurun", "topic": "kurs", "human": False,
           "need": "DOT tekshiruvida inspektorni tushunish uchun ingliz tili kerak."}
    conv = {"agent_id": "demo", "status": "done", "has_audio": False,
            "metadata": {"start_time_unix_secs": int(now.replace(tzinfo=UTC).timestamp()) - 900, "call_duration_secs": 74,
                         "phone_call": {"type": "twilio", "external_number": "+16145550142", "agent_number": "+16145550100"}},
            "transcript": [{"role": r, "message": m, "time_in_call_secs": i * 11} for i, (r, m) in enumerate(said)],
            "analysis": {"transcript_summary": "Jasur haydovchilar kursi narxini so'radi. DOT tekshiruvi uchun kerak ekan, ertaga kechqurun qo'ng'iroq kutadi.",
                         "data_collection_results": {k: {"value": v} for k, v in got.items()}}}
    async with ctx.sessionmaker() as s:
        await put_setting(s, va.CONF_KEY, {**va.DEFAULT, "voice_id": "demo", "voice_name": "Malika"})
        await put_setting(s, va.STATE_KEY, {"agent_id": "demo", "phone": "+16145550100", "synced_at": now.isoformat(timespec="seconds")})
        await va.record(s, ctx, "demo", conv, now)
        await s.commit()


async def demo_exec(ctx: Ctx) -> None:
    """Rahbar dashboardi: rejalar, KPI shartlari, haftalik ROI rejasi, qarzdor va kutilayotgan to'lovlar (hammasi o'ylab topilgan)."""
    from lisanbot.domain.timeutil import local, month_key
    from lisanbot.models import (
        CoinEntry,
        CrmLead,
        Enrollment,
        Payment,
        Payout,
        StatusChange,
        User,
    )
    from lisanbot.services import exec_dash, reports

    now = utcnow()
    period = month_key(now, ctx.tz)
    prev = reports.prev_period(period)
    async with ctx.sessionmaker() as s:
        by = lambda role: select(User).where(User.role == role, User.is_active.is_(True)).order_by(User.id)
        owner = await s.scalar(by(Role.OWNER))
        sellers, teachers = list(await s.scalars(by(Role.SALES))), list(await s.scalars(by(Role.TEACHER)))
        for p, k in ((prev, 0.9), (period, 1)):
            await exec_dash.save_plan(s, owner, "sales", p, {"values": {
                str(u.id): {"lead": 3000 * k, "old": 4000 * k, "ref": 900 * k, "other": 300 * k} for u in sellers}})
            await exec_dash.save_plan(s, owner, "finance", p, {"values": {
                "teacher": 1200, "bonuses": 150, "payments": 24, "collect": 90, "debt": 1000, "owed": 800, "cash_open": 5200, "cash": 9000}})
            await exec_dash.save_plan(s, owner, "study", p, {"values": {"students": 30, "new": 8, "attendance": 90, "retention": 85, "practice": 80}})
        today = local(now, ctx.tz).date()
        await exec_dash.save_weeks(s, owner, {"start": (today - timedelta(weeks=9)).isoformat(),
                                              "plan": [0, 0, 500, 600, 750, 900, 1000, 1200, 1200, 1100, 1000, 900, 750, 600, 500]})
        for u in sellers:
            await exec_dash.save_kpi(s, owner, period, {"user_id": u.id, "fixed": 2_000_000, "reward": 10_000_000, "sales": True, "items": [
                {"metric": "conv", "plan": 25, "share": 50}, {"metric": "avg_check", "plan": 350, "share": 30},
                {"metric": "manual", "name": "9:00 da ishga kelish", "plan": 24, "share": 20}], "facts": {"2": 19}})
        for u in teachers[:2]:
            await exec_dash.save_kpi(s, owner, period, {"user_id": u.id, "fixed": 3_000_000, "reward": 4_000_000, "items": [
                {"metric": "ontime_lessons", "plan": 95, "share": 50}, {"metric": "attendance", "plan": 90, "share": 30},
                {"metric": "rating", "plan": 4.7, "share": 20}]})
        for role, items, facts in (
                (Role.ADMIN, [{"metric": "manual", "name": "Mijozga 15 daqiqada javob", "plan": 95, "share": 60},
                              {"metric": "manual", "name": "9:00 da ishga kelish", "plan": 24, "share": 40}], {"0": 91, "1": 23}),
                (Role.MARKETING, [{"metric": "leads", "plan": 120, "share": 50}, {"metric": "cpl", "plan": 9, "share": 50}], {})):
            for u in await s.scalars(by(role)):
                await exec_dash.save_kpi(s, owner, period, {"user_id": u.id, "fixed": 3_500_000, "reward": 3_000_000, "items": items, "facts": facts})
        # muddati o'tgan va boshlangan to'lovlar
        enrs = list(await s.scalars(select(Enrollment).where(Enrollment.status == "active").order_by(Enrollment.id.desc()).limit(6)))
        for e, d in zip(enrs, (2, 5, 12, 26, 41, 75), strict=False):
            e.next_due_at = now - timedelta(days=d)
        s.add(Payment(student_id=enrs[1].student_id, enrollment_id=enrs[1].id, months=1, lessons=12, list_cents=36000, amount_cents=36000,
                      method="zelle", status="awaiting"))
        # o'quvchi qachon faol bo'lgani: birinchi to'lovidan
        for u in await s.scalars(select(User).where(User.role == Role.STUDENT, User.status == StudentStatus.ACTIVE)):
            at = await s.scalar(select(Payment.confirmed_at).where(Payment.student_id == u.id, Payment.status == "confirmed").order_by(Payment.confirmed_at))
            if not await s.scalar(select(StatusChange.id).where(StatusChange.student_id == u.id)):
                s.add(StatusChange(student_id=u.id, old="lead", new="active", at=at or now - timedelta(days=60)))
        # shu oydagi yangi mijozlar: «To'lov qildi» bosqichidagi lidlar
        fresh = await s.scalars(select(CrmLead).where(CrmLead.user_id.is_(None), CrmLead.deleted.is_(False),
                                                      CrmLead.created_at >= now - timedelta(days=22)).order_by(CrmLead.id).limit(5))
        course = await s.scalar(select(Course).where(Course.code == "general"))
        for i, lead in enumerate(list(fresh)):
            u, _ = await people.create_person(s, Role.STUDENT, lead.name, None, sales_id=lead.responsible_id or sellers[0].id,
                                              source="Tavsiya" if i == 3 else "Instagram")
            u.status, u.created_at, lead.user_id = StudentStatus.ACTIVE, lead.created_at, u.id
            s.add(StatusChange(student_id=u.id, old="lead", new="active", at=lead.created_at + timedelta(hours=5)))
            enr = await payments.create_enrollment(s, ctx, u, course, 3, teachers[0], sellers[0])
            enr.status, enr.next_due_at = "active", now + timedelta(days=20)
            amt, at = (36000, 48000, 24000)[i % 3], lead.created_at + timedelta(hours=5)
            s.add(Payment(student_id=u.id, enrollment_id=enr.id, months=1, lessons=12, list_cents=amt, amount_cents=amt, method="stripe",
                          status="confirmed", is_first=True, confirmed_at=at, created_at=at))
        # o'qituvchi haqi: o'tilgan darslardan
        for les in await s.scalars(select(Lesson).where(Lesson.status == "done", Lesson.starts_at >= now - timedelta(days=16))):
            ref, p = f"lesson:{les.id}", month_key(les.starts_at, ctx.tz)
            if les.teacher_id and not await s.scalar(select(CoinEntry.id).where(CoinEntry.user_id == les.teacher_id, CoinEntry.ref == ref)):
                s.add(CoinEntry(user_id=les.teacher_id, amount_cents=1000, kind="lesson", status="confirmed", period=p, ref=ref))
        for u, st in ((teachers[0], "paid"), (teachers[1], "approved")):
            if not await s.scalar(select(Payout.id).where(Payout.user_id == u.id, Payout.period == prev)):
                s.add(Payout(user_id=u.id, period=prev, amount_cents=42000, status=st, paid_at=now - timedelta(days=10) if st == "paid" else None))
        await s.commit()


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--db", default=None)
    ap.add_argument("--links-json", default=None, help="havolalarni faylga yozish")
    ap.add_argument("--no-crm", action="store_true", help="CRM'ni bo'sh holatda ko'rish (demo lidlarsiz)")
    ap.add_argument("--no-lms", action="store_true", help="Ta'lim kurslarini bo'sh holatda ko'rish")
    ap.add_argument("--no-meta", action="store_true", help="Reklama kabinetini ulanmagan holatda ko'rish")
    ap.add_argument("--local-panel", action="store_true",
                    help="bot kompyuterda tunnel bilan ishlayotgandek: panelda «Shu kompyuterda ochish» tugmasi")
    args = ap.parse_args()
    db = args.db or str(Path(tempfile.mkdtemp()) / "preview.db")
    cfg = Config(bot_token=TOKEN, database_url=f"sqlite+aiosqlite:///{db}", public_base_url="https://lisan.example.com",
                 # namunaviy reklama hisobi (haqiqiy emas; preview tarmoqqa chiqmaydi)
                 meta_ads_token=None if args.no_meta else "demo", meta_ad_account_ids=[] if args.no_meta else ["act_1000000001"],
                 meta_app_secret=None if args.no_meta else "demo", meta_page_token=None if args.no_meta else "demo",
                 instagram_token=None if args.no_meta else "demo", instagram_app_secret=None if args.no_meta else "demo",
                 instagram_graph_url="http://127.0.0.1:9",  # preview tarmoqqa chiqmaydi
                 elevenlabs_api_key=None if args.no_meta else "demo", elevenlabs_api_url="http://127.0.0.1:9",
                 anthropic_api_key=None if args.no_meta else "demo", speech_url=None if args.no_meta else "http://127.0.0.1:9",
                 materials_dir=str(Path(db).parent / "materials"))
    from lisanbot.services import callai

    async def demo_health(_):  # nutq xizmati preview'da ishga tushirilmaydi
        return {"ready": True, "state": "ready", "model": "demo", "speed": 1.5}

    callai.speech_health = demo_health
    os.environ["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:9"  # demo kalit bilan ham tashqariga so'rov ketmaydi
    engine = make_engine(cfg.database_url)
    await create_all(engine)
    ctx = Ctx(config=cfg, sessionmaker=make_sessionmaker(engine), bot=PreviewBot(), bot_username="lisan_preview_bot")
    if args.local_panel:
        ctx.extra["local_panel"] = f"http://localhost:{args.port}"
    await seed(ctx)
    await demo_data(ctx)
    await demo_history(ctx)
    await demo_marketing(ctx)
    await demo_adbot(ctx)
    if not args.no_meta:
        await demo_meta_ads(ctx)
    if not args.no_crm:
        await demo_crm(ctx)
    if not args.no_lms:
        await demo_lms(ctx)
    await demo_protect(ctx)
    await demo_booking(ctx)
    if not args.no_crm:
        await demo_calls(ctx)
        if not args.no_meta:
            await demo_voice(ctx)
    await demo_exec(ctx)
    runner = web.AppRunner(build_app(ctx))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", args.port).start()
    base = f"http://127.0.0.1:{args.port}"
    ls = links(base)
    pl = await panel_links(ctx, base)
    if args.links_json:
        Path(args.links_json).write_text(json.dumps({**ls, **{f"panel_{k}": v for k, v in pl.items()}}))
    print("Mini App (telefon ko'rinishi):", base, flush=True)
    for role, url in ls.items():
        print(f"  {role:8s} {url}", flush=True)
    print(f"\nKompyuter paneli: {base}/panel/  (QR orqali kirish botsiz ishlamaydi — quyidagi havolalardan foydalaning)")
    for role, url in pl.items():
        print(f"  {role:8s} {url}", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
