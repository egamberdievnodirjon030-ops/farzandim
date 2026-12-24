# ruff: noqa: F811 — client — pytest fixture
"""Rahbar dashboardi: 5 ta ko'rsatkich. Sonlar qo'lda hisoblangan — Excel shablonlaridagi formulalar bilan solishtiriladi."""
from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from lisanbot.domain import finance as F
from lisanbot.domain import kpi as K
from lisanbot.models import (
    AdSpend,
    CoinEntry,
    Course,
    CrmLead,
    Enrollment,
    Lesson,
    MetaAdAccount,
    MetaAdDay,
    Payment,
    Payout,
    Role,
    StudentStatus,
    User,
)
from lisanbot.services import crm as C
from lisanbot.services import exec_dash as X
from lisanbot.services import payments, people, reports
from lisanbot.services.core import put_setting

from .conftest import make_staff
from .test_webapp import call, client  # noqa: F401 — fixture

NOW = datetime(2026, 11, 10, 12, 0)  # Toshkentda 10-noyabr 17:00 → 10 kun o'tdi, oyda 30 kun
OWNER, SALES = 1001, 2002


# ================================================================ formulalar (Excel namunasidagi sonlar)
def test_excel_formulas():
    # «XODIMLARNING OYLIK ISH HAQINI H»: oylik 2 mln, KPI1 0.65 → 0.66, KPI2 200 000 → 150 000, savdo 300 mln → 215 mln
    c1, b1 = K.kpi_bonus(10_000_000, K.index(0.65, 0.66))
    c2, b2 = K.kpi_bonus(6_000_000, K.index(200_000, 150_000))
    pct, own = K.sales_bonus(300_000_000, 215_000_000)
    assert (c1, round(b1, 2), c2, b2, pct, round(own)) == (1.5, 15_230_769.23, 0.5, 2_250_000, 2.3, 4_945_000)
    # koeffitsient chegaralari: 0.6 → 0, 0.85 → 0.5, 1.0 → 1, undan yuqori → 1.5
    assert [K.step(x, K.COEFS) for x in (0, 0.6, 0.601, 0.85, 0.86, 1.0, 1.01)] == [0, 0, 0.5, 0.5, 1, 1, 1.5]
    assert [K.step(x, K.TIERS) for x in (60, 70, 80, 90, 100, 110, 120, 150, 400)] == [0, 1.5, 2.3, 2.6, 4, 4.5, 5, 5.4, 5.4]
    assert K.index(1000, 500, lower=True) == 2 and K.index(None, 5) is None and K.index(0, 5) is None
    # «Reja Fakt»: Prognoz = Fakt / O'tgan kun * Umumiy kun
    assert K.forecast(210, 21, 27) == 270 and K.forecast(5, 0, 30) is None
    assert K.pct(5, 0) is None and K.kpi_bonus(100, None) == (0.0, 0.0) and K.sales_bonus(None, 50) == (None, 0.0)


def test_month_and_parts():
    m = X.Month("2026-11", "Asia/Tashkent", NOW)
    assert (m.passed, m.total, m.current, len(m.days())) == (10, 30, True, 10)
    assert m.day(m.prev_start) == "2026-10-01" and m.day(m.prev_end - timedelta(seconds=1)) == "2026-10-10"
    old, new = X.Month("2026-10", "Asia/Tashkent", NOW), X.Month("2026-12", "Asia/Tashkent", NOW)
    assert (old.passed, old.current, old.forecast(70)) == (31, False, 70) and (new.passed, new.forecast(7)) == (0, None)
    assert X.guess_part("OUTCOME_AWARENESS", "Brend") == "aware" and X.guess_part("OUTCOME_TRAFFIC", "x") == "value"
    assert X.guess_part("OUTCOME_LEADS", "Truck") == "sales" and X.guess_part("OUTCOME_LEADS", "Retarget truck") == "resale"


# ================================================================ sinov bazasi
async def pay(s, ctx, st, teacher, sales, cents, when, *, first=True, method="stripe", audited=True, status="confirmed"):
    course = await s.scalar(select(Course).where(Course.code == "truck"))
    enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
    await s.refresh(enr, ["course", "student", "teacher"])
    p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", None, now=when)
    p.method = method
    p.amount_cents, p.is_first, p.status, p.confirmed_at, p.created_at = cents, first, status, when, when
    p.audited_at = when if audited else None
    await s.flush()
    return p


@pytest.fixture
async def base(ctx, team):
    """Noyabr 2026: 2 ta sotuvchi, 6 ta o'quvchi, 6 ta lid, Meta va qo'lda kiritilgan reklama xarajati."""
    ctx.config = dataclasses.replace(ctx.config, meta_ads_token="T", meta_ad_account_ids=["act_1"])
    day = lambda d, h=8, mo=11: datetime(2026, mo, d, h, 0)
    async with ctx.sessionmaker() as s:
        sales, teacher = await s.get(User, team["sales"]), await s.get(User, team["teacher"])
        second = await make_staff(s, Role.SALES, "Ikkinchi Sotuvchi", 2050)
        st = {}
        for k, src, seller in (("a", "Instagram", sales), ("b", "Tavsiya", sales), ("c", "Facebook", second), ("d", "import", second),
                               ("e", "Instagram", sales), ("f", None, None)):
            u, _ = await people.create_person(s, Role.STUDENT, f"O'quvchi {k}", None, sales_id=seller.id if seller else None, source=src)
            u.created_at, u.status = day(1), StudentStatus.LEAD
            st[k] = u
        await pay(s, ctx, st["a"], teacher, sales, 10_000, day(3))
        await pay(s, ctx, st["b"], teacher, sales, 20_000, day(5), method="zelle")
        await pay(s, ctx, st["c"], teacher, second, 5_000, day(30, mo=10))  # bo'lib to'lash: 1-qism oktabrda
        await pay(s, ctx, st["c"], teacher, second, 5_000, day(4))
        await pay(s, ctx, st["d"], teacher, second, 8_000, day(6))  # ko'chirilgan baza — yangi sotuv emas
        await pay(s, ctx, st["e"], teacher, sales, 7_000, day(7), method="zelle", audited=False)  # tekshirilmagan — tushumga kirmaydi
        await pay(s, ctx, st["f"], teacher, None, 3_000, day(8))  # menejersiz, manbasi noma'lum
        for u in (st["a"], st["b"], st["f"]):
            u.status = StudentStatus.ACTIVE

        sc = await C.load_schema(s, ctx.tz)
        code = lambda c: sc.stage_by_code(sc.main().id, c).id
        leads = [("a", None, sales, {"campaign": "Truck lidlar", "ad": "Video 1"}, 2), ("b", None, sales, {}, 3),
                 (None, "trial_done", sales, {"campaign": "Truck lidlar", "ad": "Video 1"}, 3), (None, "informed", second, {}, 4),
                 (None, None, None, {"campaign": "Truck lidlar", "ad": "Video 2"}, 9), (None, "won", second, {}, 9)]
        for who, stage, seller, utm, d in leads:
            x = await C.create_lead(s, sc, None, name=f"Lid {d}", unsorted=not stage, responsible_id=seller.id if seller else None,
                                    user_id=st[who].id if who else None, utm=utm)
            x.created_at = day(d)
            if stage:
                x.stage_id = code(stage)
        gone = await C.create_lead(s, sc, None, name="O'chirilgan", unsorted=True)
        gone.created_at, gone.deleted = day(3), True

        s.add(MetaAdAccount(account_id="act_1", name="Asosiy", currency="USD", synced_at=NOW, campaigns=[
            {"id": "c1", "name": "Truck lidlar", "objective": "OUTCOME_LEADS"}, {"id": "c2", "name": "Brend", "objective": "OUTCOME_AWARENESS"}]))
        for d, cid, camp, ad, spend, views, clicks in (
                ("2026-11-02", "c1", "Truck lidlar", "Video 1", 4_000, 1000, 50), ("2026-11-03", "c1", "Truck lidlar", "Video 1", 2_000, 500, 20),
                ("2026-11-03", "c2", "Brend", "Rolik", 1_000, 9000, 5), ("2026-10-05", "c1", "Truck lidlar", "Video 1", 5_000, 100, 1)):
            s.add(MetaAdDay(account_id="act_1", day=d, campaign_id=cid, campaign=camp, ad_id=ad, ad=ad, spend=spend, impressions=views,
                            link_clicks=clicks, platform="instagram"))
        s.add_all([AdSpend(period="2026-11", source="YouTube", amount_cents=500, day="2026-11-03", part="value"),
                   AdSpend(period="2026-11", source="Google", amount_cents=300),  # eski usul — sanasiz
                   AdSpend(period="2026-11", source="Instagram", amount_cents=6_000, auto_key="meta:act_1:Instagram")])  # Meta — ikki marta sanalmasin
        await s.commit()
        return {"second": second.id, **{k: u.id for k, u in st.items()}}


async def build(ctx, period="2026-11", now=NOW):
    async with ctx.sessionmaker() as s:
        return await X.build(s, ctx, period, now)


# ================================================================ sotuv
async def test_sales_by_hand(ctx, team, base):
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await X.save_plan(s, owner, "sales", "2026-11", {"values": {
            str(team["sales"]): {"lead": 600, "ref": "300,5"}, str(base["second"]): {"old": 100}}})
        await s.commit()
    d = await build(ctx)
    sl = d["sales"]
    rows = {r["name"]: r for r in sl["sellers"]}
    a, b, none = rows["Durdona"], rows["Ikkinchi Sotuvchi"], rows["Menejer biriktirilmagan"]
    # reja / fakt / prognoz: 300 $ 10 kunda → 30 kunda 900 $; reja 900.50 $ → 0.50 $ yetmaydi
    assert (a["plan"], a["fact"], a["forecast"], a["gap"]) == (90_050, 30_000, 90_000, -50)
    assert a["ch"] == {"lead": {"plan": 60_000, "fact": 10_000}, "old": {"plan": None, "fact": 0},
                       "ref": {"plan": 30_050, "fact": 20_000}, "other": {"plan": None, "fact": 0}}
    assert (b["fact"], b["ch"]["lead"]["fact"], b["ch"]["old"]["fact"]) == (13_000, 5_000, 8_000)
    assert (none["fact"], none["ch"]["other"]["fact"]) == (3_000, 3_000)
    # jami = moliyadagi tushum; tekshirilmagan Zelle alohida
    async with ctx.sessionmaker() as s:
        fin = await reports.finance_numbers(s, ctx, "2026-11")
    t = sl["total"]
    assert t["fact"] == fin["gross"] == d["finance"]["gross"] == 46_000 == sum(sum(x["v"].values()) for x in sl["daily"])
    assert (t["plan"], t["forecast"], t["gap"]) == (100_050, 138_000, 37_950) and sl["held"] == {"n": 1, "sum": 7_000}
    # yangi sotuv: A, B va F. C ikkinchi qismini to'ladi (oktabrda boshlangan), D — eski baza
    assert (sl["new"], sl["new_revenue"], sl["avg"]) == (3, 38_000, 12_666)
    assert (a["new"], a["avg"], b["new"], b["avg"]) == (2, 15_000, 0, None)
    # voronka: har foiz lid sonidan (Excel'dagi =B5/$B$3)
    fn = {x["key"]: (x["n"], x["pct"]) for x in sl["funnel"]}
    assert fn == {"lead": (6, 100), "contact": (5, 83), "meeting": (4, 67), "offer": (3, 50), "sale": (2, 33)}
    assert (sl["won_unpaid"], sl["late_sales"]) == (1, 1)  # «To'lov qildi»ga surilgan, lekin to'lovi yo'q; F lidi bu oyda kelmagan
    assert a["funnel"] == {"lead": 3, "contact": 3, "meeting": 3, "offer": 2, "sale": 2} and a["conv"] == 66.7
    assert sl["prev"] == 0 and sl["delta"] is None  # 1–10 oktabrda to'lov yo'q (C 30-oktabrda to'lagan)


async def test_closed_month_has_no_guess(ctx, team, base):
    d = await build(ctx, "2026-10")
    t = d["sales"]["total"]
    assert (d["month"]["passed"], d["month"]["left"], t["fact"], t["forecast"]) == (31, 0, 5_000, 5_000)
    assert d["sales"]["new"] == 1  # C — sotuv birinchi qismi tushgan oyda
    d = await build(ctx, "2026-12")
    assert d["month"]["passed"] == 0 and d["sales"]["total"]["forecast"] is None and d["marketing"]["daily"] == []
    # hali boshlanmagan oy: «−100%» o'sish ham, xarajat ham, foyda ham yo'q
    f = d["finance"]
    assert d["sales"]["delta"] is None and d["marketing"]["delta_budget"] is None and d["study"]["lessons"]["delta"] is None
    assert (f["gross"], f["cost"], f["profit"]) == (0, 0, 0) and not any(r["status"] for r in f["pnl"])


# ================================================================ marketing
async def test_marketing_by_hand(ctx, team, base):
    d = await build(ctx)
    mk = d["marketing"]
    day = {r["day"][-2:]: r for r in mk["daily"]}
    assert len(mk["daily"]) == 10
    # 3-noyabr: Meta 20 + 10 $, YouTube 5 $ — jami 4 qismning yig'indisi
    assert day["03"]["parts"] == {"aware": 1_000, "value": 500, "sales": 2_000, "resale": 0} and day["03"]["budget"] == 3_500
    assert (day["03"]["leads"], day["03"]["sales"], day["03"]["cpl"], day["03"]["cac"]) == (2, 1, 1_750, 3_500)
    assert (day["02"]["leads"], day["02"]["cpl"], day["02"]["sales"], day["02"]["cac"]) == (1, 4_000, 0, None)
    assert day["10"]["budget"] == 0 and day["10"]["cpl"] is None  # Excel'dagi #DIV/0! o'rniga bo'sh
    t = mk["total"]
    assert t["parts"] == {"aware": 1_000, "value": 500, "sales": 6_300, "resale": 0} and mk["undated"]["budget"] == 300
    assert (t["budget"], t["leads"], t["cpl"], t["sales"], t["cac"], t["revenue"], t["roi"]) == (7_800, 6, 1_300, 3, 2_600, 38_000, 387)
    assert mk["prev"]["budget"] == 5_000 and mk["delta_budget"] == 56.0
    # kontent: Video 1 — 2 lid, 1 sotuv (100 $), xarajat 60 $ → ROI 67%
    c = {x["name"]: x for x in mk["content"]}
    v = c["Video 1"]
    assert (v["views"], v["clicks"], v["budget"], v["leads"], v["sales"], v["cac"], v["roi"]) == (1_500, 70, 6_000, 2, 1, 6_000, 67)
    assert v["part"] == "sales" and c["Rolik"]["part"] == "aware" and c["Rolik"]["roi"] == -100 and c["Video 2"]["leads"] == 1
    assert sum(x["leads"] for x in mk["content"]) == 6 and sum(x["sales"] for x in mk["content"]) == 2 and mk["content"][-1]["unknown"]


async def test_weekly_roi_plan(ctx, team, base):
    d = await build(ctx)
    w = d["marketing"]["weekly"]
    assert not w["planned"] and len(w["rows"]) == 15 and w["rows"][-1]["from"] == "2026-11-09" and w["due"] is None
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        with pytest.raises(ValueError, match="15 haftalik"):
            await X.save_weeks(s, owner, {"start": "2026-10-26", "plan": [1, 2]})
        await X.save_weeks(s, owner, {"start": "2026-10-28", "plan": [0, 200, 100] + [50] * 12})  # chorshanba → dushanba
        await X.save_parts(s, owner, {"values": {"c1": "resale", "c2": ""}})
        await s.commit()
    d = await build(ctx)
    w = d["marketing"]["weekly"]
    r = w["rows"]
    assert w["start"] == "2026-10-26" and [x["started"] for x in r].count(True) == 3 and r[2]["now"]
    # 2–8 noyabr: byudjet 40+20+10+5 = 75 $, yangi sotuvlar 100+200+50+30 = 380 $
    assert (r[1]["budget"], r[1]["sales"], r[1]["revenue"], r[1]["roi"], r[1]["plan"], r[1]["gap"]) == (7_500, 3, 38_000, 407, 20_000, 18_000)
    assert (r[0]["revenue"], r[0]["sales"], r[3]["gap"]) == (5_000, 1, None)
    assert (w["total"]["plan"], w["due"], w["total"]["revenue"], w["due_gap"]) == (90_000, 30_000, 43_000, 13_000) and w["undated"] == 300
    assert d["marketing"]["total"]["parts"]["resale"] == 6_000  # rahbar kampaniya qismini o'zgartirdi


# ================================================================ KPI
async def test_kpi_pay_and_history(ctx, team, base):
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await put_setting(s, "fx_usd_uzs", {"rate": 12_000})
        await X.save_plan(s, owner, "sales", "2026-11", {"values": {str(team["sales"]): {"lead": 400}}})
        items = [{"metric": "conv", "plan": 50, "share": 50}, {"metric": "avg_check", "plan": 200, "share": 30},
                 {"metric": "manual", "name": "9:00 da ishga kelish", "plan": 26, "share": 20}]
        body = {"user_id": team["sales"], "fixed": "2 000 000", "reward": 10_000_000, "items": items, "sales": True, "facts": {"2": 26}}
        with pytest.raises(ValueError, match="100%"):
            await X.save_kpi(s, owner, "2026-11", {**body, "items": items[:2]})
        with pytest.raises(ValueError, match="rejani"):
            await X.save_kpi(s, owner, "2026-11", {**body, "items": [{"metric": "conv", "share": 100}]})
        await X.save_kpi(s, owner, "2026-11", body)
        await s.commit()
    k = (await build(ctx))["kpi"]
    r = k["rows"][0]
    a, b, c = r["items"]
    # konversiya 66.7% / 50% = 1.334 → 1.5; o'rtacha chek 150 / 200 = 0.75 → 0.5; davomat 26 / 26 = 1 → 1
    assert (a["fact"], a["coef"], a["bonus"]) == (66.7, 1.5, 10_005_000) and (b["fact"], b["coef"], b["bonus"]) == (150, 0.5, 1_125_000)
    assert (c["fact"], c["coef"], c["bonus"], c["name"]) == (26, 1, 2_000_000, "9:00 da ishga kelish")
    assert r["score"] == k["avg"] == 109.2  # (133.4 × 50 + 75 × 30 + 100 × 20) ÷ 100
    # shaxsiy savdo: 300 $ / 400 $ = 75% → 2.3% = 6.90 $ × 12 000 so'm
    assert (r["own"]["done"], r["own"]["pct"], r["own"]["bonus"]) == (75, 2.3, 82_800)
    assert r["total"] == 2_000_000 + 10_005_000 + 1_125_000 + 2_000_000 + 82_800 == k["total"]["all"] and k["cur"] == "uzs"
    assert "Umida" in {x["name"] for x in k["none"]} and "Axmadali" not in {x["name"] for x in k["none"]}
    # shart keyingi oylarga o'tadi (qo'lda kiritilgan fakt — yo'q), oldingi oyga ta'sir qilmaydi
    k = (await build(ctx, "2026-12"))["kpi"]
    assert k["rows"][0]["items"][2]["fact"] is None and k["missing"] >= 1 and k["rows"][0]["total"] == 2_000_000
    assert k["rows"][0]["score"] is None  # fakt umuman yo'q — 0 ball emas, «—»
    assert (await build(ctx, "2026-10"))["kpi"]["rows"] == []
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await X.save_kpi(s, owner, "2026-12", {"user_id": team["sales"], "off": True})
        with pytest.raises(ValueError, match="o'sib borishi"):
            await X.save_rules(s, owner, {"cur": "usd", "coefs": [[1, 0], [0.5, 1]], "tiers": K.TIERS})
        await X.save_rules(s, owner, {"cur": "usd", "coefs": K.COEFS, "tiers": K.TIERS})
        await s.commit()
    assert (await build(ctx, "2026-12"))["kpi"]["rows"] == []
    k = (await build(ctx))["kpi"]
    assert k["cur"] == "usd" and k["rows"][0]["own"]["bonus"] == 6.9


# ================================================================ moliya va ta'lim
async def test_finance_and_study(ctx, team, base):
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await X.save_plan(s, owner, "finance", "2026-11", {"values": {"gross": 1000, "teacher": 400}})
        await X.save_plan(s, owner, "study", "2026-11", {"values": {"students": 10, "attendance": 90}})
        for i, st in enumerate(("done", "done", "done", "no_show_student", "no_show_teacher", "cancelled", "scheduled")):
            s.add(Lesson(student_id=base["a"], teacher_id=team["teacher"], starts_at=datetime(2026, 11, 2 + i if st != "scheduled" else 20, 9, 0),
                         status=st, late_min=10 if i == 0 else 0))
        await s.commit()
    d = await build(ctx)
    f = d["finance"]
    row = {x["key"]: x for x in f["pnl"]}
    assert (row["gross"]["plan"], row["gross"]["fact"], row["gross"]["done"], row["gross"]["forecast"]) == (100_000, 46_000, 46.0, 138_000)
    # foyda-zarar zanjiri: tushum − tannarx = yalpi foyda; − OPEX = sof foyda
    assert row["gross"]["fact"] - row["teacher"]["fact"] - row["fees"]["fact"] == row["margin1"]["fact"]
    assert f["gross"] - f["cost"] == f["profit"] == row["profit"]["fact"] and sum(x["sum"] for x in f["methods"]) == f["gross"]
    assert f["cost"] == sum(x["fact"] for x in f["pnl"] if x["kind"] == "item")
    # reja: marketing 20% va tizim 5% — tushum rejasidan o'zi; foyda rejasi hamma modda ma'lum bo'lgani uchun chiqadi
    assert (row["teacher"]["plan"], row["marketing"]["plan"], row["marketing"]["auto"], row["system"]["plan"]) == (40_000, 20_000, True, 5_000)
    assert row["profit"]["plan"] == 100_000 - sum(x["plan"] for x in f["pnl"] if x["kind"] == "item")
    # administrator oyligi oylik — prognozda 3 barobar bo'lib ketmaydi
    admin = row["admin"]["fact"]
    assert admin and row["admin"]["forecast"] == admin and f["cost_forecast"] == (f["cost"] - admin) * 3 + admin
    # holat fakt bilan emas, prognoz bilan: 10 kunda reja 46% bajarilgan, lekin sur'at rejadan 38% oldinda
    assert (row["gross"]["dev"], row["gross"]["status"]) == (38.0, "ok")
    assert f["ads"]["spent"] == 7_800 and f["months"][-1] == {"m": "2026-11", "sum": 46_000} and f["months"][-2]["sum"] == 5_000
    assert [x["m"] for x in f["trend"]] == ["2026-10", "2026-11"] and f["trend"][1]["growth"] == 820.0
    st = d["study"]
    ls = st["lessons"]
    assert (ls["planned"], ls["done"], ls["ns"], ls["nt"], ls["left"], ls["cancelled"], ls["attendance"]) == (6, 3, 1, 1, 1, 1, 75)
    tab = {x["key"]: x for x in st["table"]}
    assert (tab["students"]["fact"], tab["students"]["pct"]) == (3, 30) and tab["attendance"]["plan"] == 90
    assert (tab["lessons"]["plan"], tab["lessons"]["auto"], tab["lessons"]["forecast"]) == (6, True, 9)
    t = next(x for x in st["teachers"] if x["id"] == team["teacher"])
    assert (t["done"], t["late"], t["ontime"], t["attendance"]) == (3, 1, 50, 75)
    assert sum(sum(x["v"].values()) for x in st["daily"]) == 5
    # tushum rejasi alohida qo'yilmasa — sotuvchilar rejasining yig'indisi
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await X.save_plan(s, owner, "finance", "2026-11", {"values": {}})
        await X.save_plan(s, owner, "sales", "2026-11", {"values": {str(team["sales"]): {"lead": 500}}})
        await s.commit()
    f = (await build(ctx))["finance"]
    row = {x["key"]: x for x in f["pnl"]}
    assert row["gross"]["auto"] and row["gross"]["plan"] == 50_000 and row["profit"]["plan"] is None  # o'qituvchi haqi rejasi yozilmagan


def test_finance_rules():
    # panel hujjatidagi misollar: 847 000 / 1 000 000 → −15,3% «Xavf»; 34 / 40 → aynan −15% «Ehtiyot»; OPEX +8,8% «Ehtiyot»
    assert round(F.deviation(847_000, 1_000_000), 1) == -15.3 and F.status(847_000, 1_000_000) == F.RISK
    assert F.status(34, 40) == F.WARN and F.status(261_040, 240_000, up=False) == F.WARN and F.status(0.42, 0.42) == F.OK
    assert F.status(950, 1000) == F.OK and F.status(1050, 1000, up=False) == F.OK and F.status(1_247_000, 900_000, up=False) == F.RISK
    assert round(F.deviation(-42_000, 150_000)) == -128 and F.status(5, None) is None and F.deviation(5, 0) is None
    # mijozlar: Metalworks (qarz = daromad), UzPharm (marja past, qarz bor), BuildCorp (faqat qarz), AgroTech
    got = [F.unit_status(*x) for x in ((112_000, 16.1, 112_000), (58_000, 13.8, 5_000), (142_000, 33.8, 65_000), (50_000, 15, 0), (185_000, 44.3, 0), (0, None, 0))]
    assert got == [F.RISK, F.RISK, F.WARN, F.WARN, F.OK, None]
    assert F.expected(77_000, 70) == 53_900 and F.expected(35_000, 75) == 26_250


async def test_finance_debts_scenarios_and_actions(client, ctx, team, base):
    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        await X.save_plan(s, owner, "finance", "2026-11", {"values": {
            "gross": 1500, "teacher": 0, "marketing": 100, "system": 0, "admin": 0, "bonuses": 0, "payments": 20, "debt": 10, "cash_open": 1000, "cash": 2000}})
        e = {u: await s.scalar(select(Enrollment).where(Enrollment.student_id == base[u]).order_by(Enrollment.id)) for u in "abc"}
        for x in await s.scalars(select(Enrollment)):
            x.next_due_at, x.status = NOW + timedelta(days=9), "active"
        e["a"].next_due_at = NOW - timedelta(days=3)
        e["b"].next_due_at = NOW - timedelta(days=45)
        e["c"].next_due_at = NOW - timedelta(days=5)  # to'lovi boshlangan — choralarda ikki marta sanalmaydi
        teacher = await s.get(User, team["teacher"])
        les = Lesson(student_id=base["a"], teacher_id=teacher.id, enrollment_id=e["a"].id, starts_at=datetime(2026, 11, 5, 9, 0), status="done")
        s.add(les)
        await s.flush()
        s.add_all([CoinEntry(user_id=teacher.id, amount_cents=900, kind="lesson", period="2026-11", ref=f"lesson:{les.id}", status="confirmed"),
                   CoinEntry(user_id=teacher.id, amount_cents=-100, kind="cancel_fine", period="2026-11", ref="resched:1", status="confirmed"),
                   Payout(user_id=teacher.id, period="2026-10", amount_cents=4_000, status="approved"),
                   Payout(user_id=team["admin"], period="2026-10", amount_cents=2_000, status="paid", paid_at=datetime(2026, 11, 2)),
                   Payout(user_id=team["admin"], period="2026-09", amount_cents=9_999, status="paid", paid_at=datetime(2026, 10, 2))])
        w = Payment(student_id=base["c"], enrollment_id=e["c"].id, months=1, lessons=12, list_cents=6_000, amount_cents=6_000, method="zelle", status="awaiting")
        s.add(w)
        await s.commit()
        price = {u: (await payments.quote_for(s, x.student, x, 1, NOW)).total_cents for u, x in e.items()}
    f = (await build(ctx))["finance"]
    debt = sum(price.values())
    main = {x["key"]: x for x in f["main"]}
    assert (f["debt"], f["debt_n"], main["debt"]["fact"], main["debt"]["status"]) == (debt, 3, debt, "bad")
    assert [(x["n"], x["sum"]) for x in f["ages"]] == [(2, price["a"] + price["c"]), (0, 0), (1, price["b"]), (0, 0)]
    assert [x["days"] for x in f["debtors"]] == [45, 5, 3]
    assert main["collect"]["fact"] == round(46_000 * 100 / (46_000 + debt), 1)
    assert main["owed"]["fact"] == 4_000 + 800 and main["net"]["fact"] == debt - 4_800  # oktabr oyligi + shu oyda hisoblangan dars haqi
    fees = next(x["fact"] for x in f["pnl"] if x["key"] == "fees")
    assert main["flow"]["fact"] == 46_000 - fees - 2_000 - 7_800 and main["cash"]["fact"] == 100_000 + main["flow"]["fact"]
    assert main["flow"]["plan"] == 100_000 and main["flow"]["forecast"] == 138_000 - fees * 3 - 2_000 - 4_000 - 23_400
    assert (main["payments"]["fact"], main["payments"]["forecast"], main["payments"]["status"]) == (5, 15, "bad")  # 15 / 20 → −25%
    # choralar: tekshirilmagan 70 $, boshlangan 60 $, qarz (c siz), 30 kundan oshgani, xarajat oshgani — turlari qo'shib yuborilmaydi
    act = {x["key"]: x for x in f["actions"]}
    assert {k: (v["n"], v["full"]) for k, v in act.items() if k != "cost"} == {
        "held": (1, 7_000), "awaiting": (1, 6_000), "debt": (1, price["a"]), "old": (1, price["b"])}
    opex = main["opex"]
    assert opex["plan"] == 10_000 and act["cost"]["full"] == opex["forecast"] - 10_000 and act["cost"]["kind"] == "profit"
    assert act["held"]["expected"] == 6_650 and act["awaiting"]["expected"] == 3_300
    sc = f["scenarios"]
    assert sc["low"]["gross"] == 138_000 and sc["high"]["gross"] == 138_000 + 13_000 + price["a"] + price["b"]
    assert sc["low"]["gross"] < sc["base"]["gross"] < sc["high"]["gross"] and sc["enough"] and sc["plan"]["gross"] == 150_000
    assert sc["low"]["profit"] == next(x for x in f["pnl"] if x["key"] == "profit")["forecast"]
    # kurslar yig'indisi umumiy tushum va tannarxga teng, bog'lanmagan jarima alohida qatorda
    c = {x["name"]: x for x in f["courses"]}
    assert sum(x["revenue"] for x in f["courses"]) == 46_000 and sum(x["debt"] for x in f["courses"]) == debt
    assert sum(x["direct"] for x in f["courses"]) == fees + 800 and c["Kursga bog'lanmagan"]["direct"] == -100
    # yopilgan oyda qarz va kassa «hozirgi» sonlar bilan to'ldirilmaydi, taxmin ham yo'q
    old = (await build(ctx, "2026-10"))["finance"]
    m = {x["key"]: x for x in old["main"]}
    assert m["debt"]["fact"] is None and old["scenarios"] is None and old["actions"] == [] and old["debt_n"] == 0
    assert m["flow"]["fact"] == 5_000 - next(x["fact"] for x in old["pnl"] if x["key"] == "fees") - 9_999 - 5_000
    assert (await build(ctx, "2026-12"))["finance"]["scenarios"] is None
    # qoidani rahbar o'zgartiradi
    good = {"section": "finance", "ok": 10, "warn": 30, "low": 20, "good": 35, "p": {"held": 100, "debt": "50,5"}}
    st, d = await call(client, OWNER, "exec/rules", good)
    assert st == 200 and d["finance"]["rules"]["warn"] == 30 and d["finance"]["rules"]["p"] == {"held": 100, "awaiting": 55, "debt": 50.5, "old": 70, "cost": 95}
    for bad in ({"ok": 40}, {"ok": ""}, {"low": 50}, {"p": {"held": 120}}, {"p": None}):
        assert (await call(client, OWNER, "exec/rules", {**good, **bad}))[0] == 400, bad


# ================================================================ API va ruxsat
async def test_api_only_for_owner_or_granted(client, ctx, team):
    for tg in (2001, 2002, 2003, 2004):
        assert (await call(client, tg, "exec"))[0] == 403
        assert (await call(client, tg, "exec/plan", {"section": "study", "values": {}}))[0] == 403
    st, d = await call(client, OWNER, "exec")  # bo'sh bazada ham ochiladi
    assert st == 200 and set(d) == {"month", "sales", "marketing", "kpi", "finance", "study", "can_edit"} and d["can_edit"]
    assert d["sales"]["total"]["fact"] == 0 and d["sales"]["funnel"][4]["pct"] is None and d["marketing"]["total"]["cpl"] is None
    assert (await call(client, OWNER, "exec?period=2026-13"))[0] == 400
    st, d = await call(client, OWNER, "exec/plan", {"section": "sales", "period": "2026-11", "values": {str(team["sales"]): {"lead": 250}}})
    assert st == 200 and d["sales"]["total"]["plan"] == 25_000
    for bad in ({"section": "sales", "values": {"999": {"lead": 1}}}, {"section": "x", "values": {}}, {"section": "sales"},
                {"section": "finance", "values": {"gross": "abc"}}, {"section": "study", "values": {"attendance": 120}},
                {"section": "finance", "values": {"gross": "nan"}}):
        assert (await call(client, OWNER, "exec/plan", bad))[0] == 400, bad
    assert (await call(client, OWNER, "exec/kpi", {"user_id": team["owner"], "fixed": 1}))[0] == 400
    # rahbar ruxsat bersa — moliya xodimi ko'radi, lekin rejani o'zgartira olmaydi
    st, _ = await call(client, OWNER, f"people/{team['finance']}/perms", {"keys": ["exec.view"]})
    assert st == 200
    async with ctx.sessionmaker() as s:
        (await s.get(User, team["sales"])).profile = {"photo": {"file": "photo-1.png", "mime": "image/png"}}
        await s.commit()
    photo = lambda d: next(x["photo"] for x in d["kpi"]["rows"] if x["id"] == team["sales"])
    st, d = await call(client, OWNER, "exec/kpi", {"user_id": team["sales"], "fixed": 100})
    assert st == 200 and photo(d) == "photo-1.png"
    st, d = await call(client, 2001, "exec")
    assert st == 200 and not d["can_edit"] and (await call(client, 2001, "exec/weeks", {}))[0] == 403
    assert photo(d) == "photo-1.png"
    # xodimlar bo'limi yopiq odamga rasm berilmaydi (rasm fayli ham unga ochilmaydi)
    assert (await call(client, OWNER, f"people/{team['teacher']}/perms", {"keys": ["exec.view"]}))[0] == 200
    st, d = await call(client, 2004, "exec")
    assert st == 200 and photo(d) is None


async def test_dated_ad_spend(client, ctx, team):
    body = {"source": "YouTube", "usd": "12.5", "day": "2026-11-03", "part": "value", "note": "blogger"}
    st, _ = await call(client, 2001, "analytics/ads", body)
    assert st == 200
    async with ctx.sessionmaker() as s:
        a = await s.scalar(select(AdSpend))
        assert (a.period, a.day, a.part, a.amount_cents) == ("2026-11", "2026-11-03", "value", 1250)
        assert await s.scalar(select(CrmLead)) is None and await s.scalar(select(Payment)) is None
    assert (await call(client, 2001, "analytics/ads", {**body, "part": "x"}))[0] == 400
    assert (await call(client, 2001, "analytics/ads", {**body, "day": "3-noyabr"}))[0] == 400
    st, d = await call(client, 2001, "analytics/ads?period=2026-11")
    assert d["spend"][0]["day"] == "2026-11-03"
