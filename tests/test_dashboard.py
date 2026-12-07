"""«Bosh sahifa»: rollar bo'yicha ko'rsatkichlar, pul faqat rahbar/moliyaga, sotuvchi — o'z lidlari."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Lesson, Payment, User
from lisanbot.services import crm as C
from lisanbot.services.dashboard import Clock

from .test_webapp import call, client, setup_student  # noqa: F401 — fixture

TG = {"owner": 1001, "finance": 2001, "sales": 2002, "admin": 2003, "teacher": 2004}


def test_clock_month_to_date_is_fair():
    c = Clock("Asia/Tashkent", now=datetime(2026, 3, 31, 10, 0))  # 31-mart, fevralda 28 kun
    assert c.month0.isoformat() == "2026-03-01" and c.prev_month0.isoformat() == "2026-02-01"
    assert c.prev_mtd_end.isoformat() == "2026-03-01"  # fevral to'liq — oshib ketmaydi
    c = Clock("Asia/Tashkent", now=datetime(2026, 12, 7, 10, 0))
    assert c.prev_mtd_end.isoformat() == "2026-11-08"  # 1–7 noyabr (8-noyabr 00:00 gacha)
    assert c.week0.weekday() == 0 and len(c.weeks()) == 12 and c.weeks()[-1] == c.week0
    assert c.days()[-1] == c.today and len(c.days()) == 14


async def test_dashboard_roles(client, ctx, team):  # noqa: F811
    now = utcnow()
    await setup_student(ctx, team, now)
    async with ctx.sessionmaker() as s:
        les = await s.scalar(select(Lesson).where(Lesson.status == "scheduled").order_by(Lesson.starts_at))
        les.starts_at, les.status = now - timedelta(hours=3), "done"
        pay = await s.scalar(select(Payment))
        pay.audited_at = now  # Zelle tushumga rahbar tekshirgach kiradi (moliya bo'limidagidek)
        sc = await C.load_schema(s, ctx.tz)
        sales = await s.get(User, team["sales"])
        await C.create_lead(s, sc, sales, name="Mening lidim", responsible_id=sales.id)
        await C.create_lead(s, sc, sales, name="Boshqasiniki", responsible_id=team["owner"])
        await C.create_lead(s, sc, None, name="Saralanmagan", unsorted=True)
        await s.commit()

    status, d = await call(client, TG["owner"], "dashboard")
    assert status == 200 and d["role"] == "owner"
    k = {x["id"]: x for x in d["kpis"]}
    assert k["revenue"]["fmt"] == "money" and k["revenue"]["value"] > 0 and len(k["revenue"]["spark"]) == 12
    assert k["students"]["value"] == 1 and k["leads"]["value"] == 3
    assert sum(d["charts"]["revenue"]["values"]) >= k["revenue"]["value"]
    assert sum(d["charts"]["lessons"]["done"]) == 1 and len(d["charts"]["lessons"]["labels"]) == 14
    funnel = {f["name"]: f["count"] for f in d["charts"]["funnel"]}
    assert funnel["Kelgan lidlar"] == 3 and funnel["Jarayonda"] == 3 and len(d["week_dates"]) == 12
    assert any(a["id"] == "unsorted" and a["tab"] == "crm" for a in d["alerts"])
    tones = [a["tone"] for a in d["alerts"]]
    assert tones == sorted(tones, key=["bad", "warn", "info"].index)  # eng muhimi tepada
    assert d["agenda"] is not None and d["students"]["active"] == 1

    # moliya sahifasi: kunlik tushum grafigi umumiy tushum bilan bir xil
    status, f = await call(client, TG["owner"], "finance")
    assert status == 200 and 28 <= len(f["daily"]) <= 31 and "prev_gross" in f
    assert sum(sum(x["v"].values()) for x in f["daily"]) == f["gross"] > 0

    # administrator — pul yo'q, lekin darslar va tekshiruv bor
    status, d = await call(client, TG["admin"], "dashboard")
    ids = [x["id"] for x in d["kpis"]]
    assert status == 200 and "revenue" not in ids and "revenue" not in d["charts"] and "money" not in d
    assert ids[0] == "today" and "unverified" in ids and "lessons" in d["charts"]

    # sotuvchi — faqat o'z lidlari (oy boshidan), pul yo'q
    status, d = await call(client, TG["sales"], "dashboard")
    k = {x["id"]: x for x in d["kpis"]}
    assert status == 200 and k["leads"]["value"] == 1 and "revenue" not in k and "lessons" not in d["charts"]
    assert "open" in k and "crm_tasks" in k and d["agenda"] is None

    # o'qituvchi — o'z ekranlari bor, bosh sahifa xodimlar uchun
    status, _ = await call(client, TG["teacher"], "dashboard")
    assert status == 403
