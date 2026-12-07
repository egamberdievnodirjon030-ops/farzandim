"""Mini App'ni Telegram'siz ko'rish: demo baza + server + har bir rol uchun imzolangan havola.

    python scripts/webapp_preview.py            # http://127.0.0.1:8090
    python scripts/webapp_preview.py --port 9000 --keep

Faqat lokal ko'rish uchun: soxta bot token bilan ishlaydi, haqiqiy botga ulanmaydi.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import tempfile
import time
from datetime import timedelta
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
TG = {"owner": 1001, "finance": 1002, "sales": 1003, "admin": 1004, "teacher": 1005, "student": 1006, "marketing": 1007}


async def demo_data(ctx: Ctx) -> None:
    now = utcnow()
    async with ctx.sessionmaker() as s:
        await put_setting(s, "fx_usd_uzs", {"rate": 12845.5, "date": "demo"})
        mk = {}
        for role, name, extra in [
            (Role.OWNER, "Axmadali", {}), (Role.FINANCE, "Umida", {}), (Role.SALES, "Durdona", {}),
            (Role.ADMIN, "Nozima", {"shift": "16:00-23:00"}),
            (Role.TEACHER, "Malika Karimova", {"zoom_link": "https://zoom.us/j/1112223333", "zoom_meeting_id": "1112223333"}),
            (Role.MARKETING, "Sardor Rahimov", {}),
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


async def demo_crm(ctx: Ctx, folder: Path) -> None:
    """CRM bo'limi: soxta amoCRM (haqiqiy sxema — Lisan voronkalari va maydonlari, lidlar to'qima)."""
    from lisanbot.crm.demo import FakeAmoClient
    from lisanbot.services import crm

    c = crm.setup(ctx, FakeAmoClient(seed=11, n_leads=140), demo=True, db_path=str(folder / "crm.sqlite3"))
    async with ctx.sessionmaker() as s:
        await crm.cycle(s, ctx, c, utcnow())
        await s.commit()


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--db", default=None)
    ap.add_argument("--links-json", default=None, help="havolalarni faylga yozish")
    ap.add_argument("--no-crm", action="store_true", help="amoCRM ulanmagan holatni ko'rish")
    ap.add_argument("--local-panel", action="store_true",
                    help="bot kompyuterda tunnel bilan ishlayotgandek: panelda «Shu kompyuterda ochish» tugmasi")
    args = ap.parse_args()
    db = args.db or str(Path(tempfile.mkdtemp()) / "preview.db")
    cfg = Config(bot_token=TOKEN, database_url=f"sqlite+aiosqlite:///{db}", public_base_url="https://lisan.example.com")
    engine = make_engine(cfg.database_url)
    await create_all(engine)
    ctx = Ctx(config=cfg, sessionmaker=make_sessionmaker(engine), bot_username="lisan_preview_bot")
    if args.local_panel:
        ctx.extra["local_panel"] = f"http://localhost:{args.port}"
    await seed(ctx)
    await demo_data(ctx)
    await demo_marketing(ctx)
    await demo_adbot(ctx)
    if not args.no_crm:
        await demo_crm(ctx, Path(db).parent)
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
