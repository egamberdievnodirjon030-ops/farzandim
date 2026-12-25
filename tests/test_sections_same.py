# ruff: noqa: F811 — base, client — pytest fixture
"""Bo'limlar (Sotuv, Marketing, KPI, Moliya, Ta'lim) rahbar bosh sahifasi bilan bitta hisobdan oladi: raqamlar aynan bir xil."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import CrmLead, LeadFeed, LeadRow, Payment, Role, User
from lisanbot.services import crm as C
from lisanbot.services import crm_inbox, dashboard, leadfeed, mgmt, people, sales_report
from lisanbot.services import exec_dash as X
from lisanbot.services.core import put_setting

from .conftest import make_staff
from .test_exec_dash import NOW, base, build  # noqa: F401 — fixture
from .test_webapp import call, client  # noqa: F401 — fixture

OWNER, FIN, SALES, ADMIN = 1001, 2001, 2002, 2003
TOTALS = ("leads", "cpl", "sales", "cac", "revenue", "roi")


async def test_every_section_shows_the_home_numbers(client, ctx, team, base):
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await X.save_plan(s, owner, "sales", "2026-11", {"values": {str(team["sales"]): {"lead": 500}, str(base["second"]): {"lead": 100}}})
        await X.save_plan(s, owner, "finance", "2026-11", {"values": {"gross": 900}})
        await X.save_plan(s, owner, "study", "2026-11", {"values": {"attendance": 95}})
        await X.save_kpi(s, owner, "2026-11", {"user_id": team["sales"], "fixed": 300, "reward": 100, "sales": True,
                                               "items": [{"metric": "conv", "share": 100, "plan": 50}]})
        await s.commit()
    get = lambda path, tg=OWNER: call(client, tg, f"{path}{'&' if '?' in path else '?'}period=2026-11")
    home = (await get("exec"))[1]
    assert home["sales"]["total"]["fact"] == 46_000 and home["sales"]["total"]["plan"] == 60_000  # sinov bazasi bo'sh emas
    for path, key in (("crm/report", "sales"), ("marketing", "marketing"), ("kpi", "kpi"), ("finance", "finance"), ("study", "study")):
        st, d = await get(path)
        assert st == 200 and d[key] == home[key] and d["month"] == home["month"] and d["can_edit"], path
        st, f = await get(path, FIN)  # Umida ham xuddi shu raqamlarni ko'radi, faqat rejani o'zgartira olmaydi
        assert st == 200 and f[key] == home[key] and not f["can_edit"], path
    assert not (await get(f"crm/report?responsible={team['sales']}"))[1]["can_edit"]  # reja butun jamoaga saqlanadi: filtrda tahrirlanmaydi
    # Moliya sahifasidagi qolgan kartalar ham shu tushumdan
    fin = (await get("finance"))[1]
    assert fin["profit"] == home["finance"]["profit"] and fin["gross"] == home["finance"]["gross"] == sum(sum(x["v"].values()) for x in fin["daily"]) and len(fin["daily"]) == 30
    # Reklama xarajati va reklama kabineti
    ads, mk = (await get("analytics/ads"))[1]["total"], home["marketing"]["total"]
    assert {k: ads[k] for k in TOTALS} == {k: mk[k] for k in TOTALS} and ads["spend"] == mk["budget"]
    # Oyliklar yonidagi KPI — «Xodimlar KPI»dagi umumiy ish haqi
    pay = (await get("payroll"))[1]
    assert [x["kpi"] for x in pay["only_kpi"]] == [home["kpi"]["rows"][0]["total"]]


async def test_same_in_running_month_and_breakdowns_add_up(ctx, team, base):
    home = await build(ctx)
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        rep = await sales_report.build(s, ctx, owner, now=NOW)
        st = await leadfeed.stats(s, ctx, "2026-11", now=NOW)
        assert rep["sales"] == home["sales"] and st["marketing"] == home["marketing"] and rep["month"]["current"]
        fn = {x["key"]: x["n"] for x in home["sales"]["funnel"]}
        assert (st["total"]["leads"], st["total"]["contacted"], st["total"]["trial"], st["total"]["paid"]) == \
            (fn["lead"], fn["contact"], fn["meeting"], fn["sale"])
        for rows in (*st["by"].values(), rep["sources"], rep["courses"]):  # har bir kesim yig'indisi — umumiy son
            assert sum(r["leads"] for r in rows) == fn["lead"] and sum(r["paid"] for r in rows) == fn["sale"]
            assert sum(r["buyers"] for r in rows) == home["sales"]["new"] and sum(r["new_revenue"] for r in rows) == home["sales"]["new_revenue"]
        assert sum(r["leads"] for r in st["managers"]) == fn["lead"] == sum(d["total"] for d in st["series"])
        src = {r["source"]: r for r in (await mgmt.ad_report(s, ctx, "2026-11"))["rows"]}
        assert src["Instagram"]["spend"] == 7_000 and src["YouTube"]["spend"] == 500 and src["Google"]["spend"] == 300
        # xodimning bosh sahifasi (moliya, administrator …) ham shu sonlar
        b = await dashboard.build(s, ctx, await s.get(User, team["finance"]))
        k = {x["id"]: x["value"] for x in b["kpis"]}
        now = await X.build(s, ctx)
        assert k["revenue"] == now["finance"]["gross"] and k["students"] == now["study"]["live"] == 3
        assert k["attendance"] == now["study"]["lessons"]["attendance"] and k["conv"] == now["sales"]["funnel"][4]["pct"]


async def test_filters_keep_the_formulas(ctx, team, base):
    home = await build(ctx)
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        rep = lambda **kw: sales_report.build(s, ctx, owner, now=NOW, period="2026-11", **kw)
        mine = next(r for r in home["sales"]["sellers"] if r["id"] == team["sales"])
        one = await rep(responsible=team["sales"])
        assert one["sales"]["sellers"] == [mine] and one["sales"]["total"]["fact"] == mine["fact"] and one["sales"]["funnel"][0]["n"] == mine["funnel"]["lead"]
        # manbalar bo'yicha bo'lib chiqilsa — tushum va lidlar jami bosh sahifadagi son
        parts = [await rep(source=n) for n in sorted({x["key"] for x in (await rep())["sources"]})]
        assert sum(p["sales"]["funnel"][0]["n"] for p in parts) == home["sales"]["funnel"][0]["n"]
        assert not any(p["sales"]["plans"] for p in parts) and all(p["sales"]["total"]["plan"] is None for p in parts)
        facts = await X.facts(s, ctx, X.window("2026-11", ctx.tz, NOW))
        every = {x.source for x in facts.payer.values()} | {x.source for x in facts.leads}
        assert sum([(await rep(source=n))["sales"]["total"]["fact"] for n in every]) == home["sales"]["total"]["fact"]
        # reklama xarajati faqat manba va kampaniya bo'yicha ma'lum
        ig = await leadfeed.stats(s, ctx, "2026-11", "Instagram", NOW)
        assert ig["spend"] == 7_000 and ig["marketing"]["weekly"] is None
        by_manager = await leadfeed.stats(s, ctx, "2026-11", now=NOW, manager=team["sales"])
        assert by_manager["spend"] is None and by_manager["cpl"] is None and by_manager["total"]["leads"] == mine["funnel"]["lead"]
        camp = await leadfeed.stats(s, ctx, "2026-11", now=NOW, campaign="Truck lidlar")
        assert camp["spend"] == 6_000 and camp["total"]["leads"] == 3


async def test_last_days_instead_of_month(ctx, team, base):
    m = X.window("7d", ctx.tz, NOW)
    assert (m.passed, m.total, len(m.days()), m.json()["monthly"], m.forecast(70)) == (7, 7, 7, False, 70)
    assert m.day(m.start) == "2026-11-04" and m.day(m.prev_start) == "2026-10-28" and m.prev_end == m.start
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        d = (await sales_report.build(s, ctx, owner, period="7d", now=NOW))["sales"]
        assert d["total"]["fact"] == 36_000 and d["total"]["forecast"] == 36_000 and not d["plans"] and d["prev"] == 15_000
        mk = (await leadfeed.stats(s, ctx, "7d", now=NOW))["marketing"]  # 4–10-noyabrda xarajat yo'q, sanasizi ham qo'shilmaydi
        assert mk["total"]["budget"] == 0 and mk["left_out"] == 300 and mk["total"]["cpl"] is None
        assert (await leadfeed.stats(s, ctx, "30d", now=NOW))["marketing"]["total"]["budget"] == 7_500
    for part in ("kpi", "finance", "study"):
        async with ctx.sessionmaker() as s:
            try:
                await X.build(s, ctx, "7d", NOW, parts=(part,))
                raise AssertionError(part)
            except ValueError:
                pass


async def test_who_sees_the_money(client, ctx, team, base):
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.MARKETING, "Target", 2007)
        await make_staff(s, Role.DEVELOPER, "Dasturchi", 2008)
        await s.commit()
    get = lambda path, tg: call(client, tg, f"{path}?period=2026-11")
    full = (await get("crm/report", OWNER))[1]["sales"]
    # sotuvchi: lid va konversiya — hammaniki, pul — faqat o'ziniki
    d = (await get("crm/report", SALES))[1]
    s_ = d["sales"]
    assert not s_["money"] and s_["funnel"] == full["funnel"] and s_["total"]["fact"] is None and s_["new_revenue"] is None and s_["daily"] == []
    own, other = [next(r for r in s_["sellers"] if r["id"] == i) for i in (team["sales"], base["second"])]
    assert own == next(r for r in full["sellers"] if r["id"] == team["sales"]) and own["fact"] > 0
    assert other["fact"] is None and other["ch"]["lead"]["fact"] is None and other["funnel"]["lead"] == 2
    assert all(r["new_revenue"] is None for r in d["sources"]) and not d["can_edit"]
    # targetolog reklama tushumini ko'radi, dasturchi — faqat lid, CPL va CAC
    home = (await get("exec", OWNER))[1]
    mk = (await get("marketing", 2007))[1]
    assert mk["money"] and mk["marketing"] == home["marketing"] and mk["marketing"]["total"]["revenue"] > 0 and (await get("crm/report", 2007))[1]["debtors"] is None
    dev = (await get("marketing", 2008))[1]
    t = dev["marketing"]["total"]
    assert not dev["money"] and t["revenue"] is None and t["roi"] is None and dev["marketing"]["weekly"] is None and t["cpl"] and t["cac"]
    for path, allowed in (("kpi", {OWNER, FIN}), ("study", {OWNER, FIN, ADMIN, 2008}), ("finance", {OWNER, FIN})):
        for tg in (OWNER, FIN, SALES, ADMIN, 2004, 2007, 2008):
            assert ((await get(path, tg))[0] == 200) == (tg in allowed), (path, tg)
    for path in ("crm/report", "marketing", "finance", "payroll"):
        assert (await call(client, OWNER, f"{path}?period=2026-13"))[0] == 400, path
    assert (await call(client, OWNER, "finance?period=7d"))[0] == 400


async def test_debtors_are_the_finance_list(client, ctx, team, base):
    from lisanbot.models import Enrollment

    async with ctx.sessionmaker() as s:
        for enr in await s.scalars(select(Enrollment)):
            enr.status, enr.next_due_at = "active", utcnow() - timedelta(days=9)
        await s.commit()
    fin = (await call(client, OWNER, "finance"))[1]["finance"]
    rep = (await call(client, OWNER, "crm/report"))[1]
    assert fin["debt_n"] > 3 and [(x["id"], x["sum"], x["days"]) for x in rep["debtors"]] == [(x["id"], x["sum"], x["days"]) for x in fin["debtors"]]
    mine = (await call(client, SALES, "crm/report"))[1]["debtors"]
    assert mine and {x["manager"] for x in mine} == {"Durdona"} and len(mine) < len(rep["debtors"])
    board = (await call(client, FIN, "dashboard"))[1]
    assert next(a["count"] for a in board["alerts"] if a["id"] == "debtors") == fin["debt_n"]


async def test_lead_is_counted_on_the_day_it_came(ctx, team):
    """Jadval bugun ulandi, lid esa o'tgan hafta anketa to'ldirgan: hisobotda o'sha kunda turadi. Eski kartalar bir marta to'g'rilanadi."""
    now = utcnow()
    came = (now - timedelta(days=9)).replace(microsecond=0)
    async with ctx.sessionmaker() as s:
        await crm_inbox.job(s, ctx)  # bir martalik tuzatish bo'sh bazada o'tib ketdi
        feed = LeadFeed(title="IG", url="https://docs.google.com/x", source="Instagram")
        s.add(feed)
        await s.flush()
        u, _ = await people.create_person(s, Role.STUDENT, "Jadvaldan", None, invite=False, source="Instagram")
        s.add(LeadRow(feed_id=feed.id, key="1", name="Jadvaldan", submitted_at=came, state="new", student_id=u.id, campaign="Truck"))
        await s.commit()
        await crm_inbox.job(s, ctx)
        lead = await s.scalar(select(CrmLead).where(CrmLead.user_id == u.id))
        assert lead.created_at == came and lead.updated_at > now - timedelta(minutes=5)
        # ilgari ochilgan karta: sana — jadval ulangan kun edi; qayta murojaat kartasiga tegilmaydi
        lead.created_at = now
        sc = await C.load_schema(s, ctx.tz)
        again = await C.create_lead(s, sc, None, name="Qayta", unsorted=True, user_id=u.id, channel="bot")
        manual = await C.create_lead(s, sc, None, name="Qo'lda", unsorted=True, channel="manual")
        await put_setting(s, crm_inbox.ARRIVED_KEY, None)
        await s.commit()
        assert (await crm_inbox.job(s, ctx))["dated"] == 1 and (await crm_inbox.job(s, ctx))["dated"] == 0
        assert lead.created_at == came and again.created_at >= now and manual.created_at >= now


async def test_unverified_zelle_is_not_a_sale_anywhere(ctx, team, base):
    async with ctx.sessionmaker() as s:
        before = (await leadfeed.stats(s, ctx, "2026-11", now=NOW))["marketing"]["total"]["sales"]
        p = await s.scalar(select(Payment).where(Payment.audited_at.is_(None), Payment.status == "confirmed"))
        p.audited_at = datetime(2026, 11, 8)
        await s.commit()
        st = await leadfeed.stats(s, ctx, "2026-11", now=NOW)
        rep = await sales_report.build(s, ctx, await s.get(User, team["owner"]), period="2026-11", now=NOW)
        assert st["marketing"]["total"]["sales"] == rep["sales"]["new"] == before + 1 and rep["sales"]["held"]["n"] == 0
