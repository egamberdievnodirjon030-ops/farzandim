"""Meta reklama kabineti: balans, kunlik xarajat (kampaniya → to'plam → reklama), lidlar, AdSpend avtomatik.

Meta API'ga chiqilmaydi — ``meta_ads._get`` soxta javoblar bilan almashtiriladi.
"""
from __future__ import annotations

import dataclasses
from datetime import timedelta

import pytest
from sqlalchemy import func, select

from lisanbot.config import _ad_accounts
from lisanbot.domain.timeutil import local, utcnow
from lisanbot.models import (
    AdSpend,
    MetaAdAccount,
    MetaAdDay,
    MetaBalanceLog,
    Outbox,
    Role,
    User,
)
from lisanbot.services import adbot, crm_inbox, leadfeed, meta_ads

from .conftest import make_staff
from .test_webapp import call, client  # noqa: F401 — fixture

ACC = "act_555000111"


def test_parsing_helpers():
    assert _ad_accounts("act_11112222333344445, 123456789") == ["act_11112222333344445", "act_123456789"]
    assert _ad_accounts("https://adsmanager.facebook.com/adsmanager/manage/campaigns?act=987654321&business_id=1") == \
        ["act_987654321"]  # Ads Manager havolasini to'g'ridan-to'g'ri qo'ysa ham bo'ladi
    assert _ad_accounts("") == []
    assert meta_ads.money_from_text("Available balance ($1,234.56 USD)") == 123456
    assert meta_ads.money_from_text("Доступный баланс (1 234,50 €)") == 123450
    assert meta_ads.money_from_text("Available balance ($0.00 USD)") == 0
    assert meta_ads.prepaid_available({"display_string": "Visa *1234", "type": 1}) is None
    assert meta_ads.prepaid_available({"display_string": "Available balance ($50.25 USD)", "type": 20}) == 5025
    # hisob maydonlari Meta «minor unit»da: USD — sent, JPY — butun
    assert meta_ads.minor_to_cents("123456", "USD") == 123456
    assert meta_ads.minor_to_cents("5000", "JPY") == 500000
    assert meta_ads.minor_to_cents(None, "USD") is None
    assert meta_ads.decimal_to_cents("12.34") == 1234
    # «lead» = forma + sayt yig'indisi — ikki marta sanalmaydi
    acts = meta_ads.actions_map([{"action_type": "lead", "value": "5"},
                                 {"action_type": "onsite_conversion.lead_grouped", "value": "3"},
                                 {"action_type": "offsite_conversion.fb_pixel_lead", "value": "2"}])
    assert meta_ads.lead_count(acts) == 5
    assert meta_ads.lead_count({"onsite_conversion.lead_grouped": 3, "offsite_conversion.fb_pixel_lead": 2}) == 5


def test_errors_are_explained_without_token():
    assert "eskirgan" in meta_ads._explain({"code": 190, "message": "Error validating access token"}, 400)
    assert "ruxsat" in meta_ads._explain({"code": 200, "message": "Permissions error"}, 403)
    assert "chegara" in meta_ads._explain({"code": 17}, 400)
    assert meta_ads._clean("x access_token=SECRET123 y", "SECRET123") == "x access_token=*** y"


def test_topups_from_balance_history():
    from datetime import datetime

    t0 = datetime(2026, 12, 1, 10)
    L = [MetaBalanceLog(at=t0, available=10000, amount_spent=50000, balance_due=0),
         MetaBalanceLog(at=t0 + timedelta(hours=5), available=8000, amount_spent=52000, balance_due=0),  # 20$ sarflandi
         MetaBalanceLog(at=t0 + timedelta(hours=6), available=57000, amount_spent=53000, balance_due=0)]  # +500$, 10$ sarf
    tops = meta_ads.topups(L)
    assert [(t["kind"], t["amount"]) for t in tops] == [("topup", 50000)]
    # karta bilan to'lanadigan hisob: qarz kamaydi → kartadan yechildi
    P = [MetaBalanceLog(at=t0, available=None, amount_spent=100000, balance_due=24000),
         MetaBalanceLog(at=t0 + timedelta(hours=1), available=None, amount_spent=101000, balance_due=0)]
    assert [(t["kind"], t["amount"]) for t in meta_ads.topups(P)] == [("charge", 25000)]


def _ins(day, ad, platform, spend, leads=0, msgs=0, clicks=10, camp=("c1", "Truck CDL — dekabr"),
         adset=("s1", "Erkaklar 25-45")):
    acts = [{"action_type": "link_click", "value": str(clicks // 2)}]
    if leads:
        acts += [{"action_type": "lead", "value": str(leads)},
                 {"action_type": "onsite_conversion.lead_grouped", "value": str(leads)}]
    if msgs:
        acts.append({"action_type": meta_ads.MSG_TYPE, "value": str(msgs)})
    return {"date_start": day, "date_stop": day, "publisher_platform": platform, "campaign_id": camp[0],
            "campaign_name": camp[1], "adset_id": adset[0], "adset_name": adset[1], "ad_id": ad[0], "ad_name": ad[1],
            "spend": spend, "impressions": "1000", "clicks": str(clicks), "inline_link_clicks": str(clicks // 2),
            "actions": acts}


def fake_graph(days: list[str], available="Available balance ($400.00 USD)", fail: str | None = None):
    calls: list[tuple] = []

    async def _get(ctx, path, params=None):
        calls.append((path, dict(params or {})))
        if fail:
            raise meta_ads.MetaAdsError(fail)
        if path == ACC and "funding_source_details" in (params or {}).get("fields", ""):
            return {"funding_source_details": {"id": "1", "display_string": available, "type": 20}, "id": ACC}
        if path == ACC:
            return {"id": ACC, "name": "Lisan reklama", "currency": "USD", "timezone_name": "America/New_York",
                    "account_status": 1, "amount_spent": "250000", "balance": "0", "spend_cap": "0",
                    "is_prepay_account": True}
        if path.endswith("/campaigns"):
            return {"data": [{"id": "c1", "name": "Truck CDL — dekabr", "objective": "OUTCOME_LEADS",
                              "effective_status": "ACTIVE", "daily_budget": "2500"},
                             {"id": "c9", "name": "Yangi kampaniya", "objective": "OUTCOME_TRAFFIC",
                              "effective_status": "ACTIVE", "daily_budget": "1000"}]}
        if path.endswith("/adsets"):
            return {"data": [{"id": "s1", "name": "Erkaklar 25-45", "campaign_id": "c1", "effective_status": "ACTIVE"}]}
        if path.endswith("/insights"):
            rows = []
            for d in days:
                rows.append(_ins(d, ("a1", "Video: yo'l belgilari"), "instagram", "20.50", leads=2, clicks=40))
                rows.append(_ins(d, ("a1", "Video: yo'l belgilari"), "facebook", "5.25", leads=1, clicks=10))
                rows.append(_ins(d, ("a2", "Karusel"), "messenger", "1.00", msgs=1))
            # ikki sahifa: ``paging.next`` ga o'tiladi
            return {"data": rows[:2], "paging": {"next": "https://graph.facebook.com/next-page"}}
        if path == "https://graph.facebook.com/next-page":
            rows = []
            for d in days:
                rows.append(_ins(d, ("a1", "Video: yo'l belgilari"), "instagram", "20.50", leads=2, clicks=40))
                rows.append(_ins(d, ("a1", "Video: yo'l belgilari"), "facebook", "5.25", leads=1, clicks=10))
                rows.append(_ins(d, ("a2", "Karusel"), "messenger", "1.00", msgs=1))
            return {"data": rows[2:]}
        raise AssertionError(path)

    return _get, calls


@pytest.fixture
def meta_ctx(ctx):
    ctx.config = dataclasses.replace(ctx.config, meta_ads_token="TEST-TOKEN", meta_ad_account_ids=[ACC])
    return ctx


async def test_sync_writes_days_balance_and_adspend(meta_ctx, monkeypatch):
    ctx = meta_ctx
    now = utcnow()
    today = local(now, "America/New_York").date()
    days = [(today - timedelta(days=i)).isoformat() for i in (2, 1)]
    get, calls = fake_graph(days)
    monkeypatch.setattr(meta_ads, "_get", get)
    async with ctx.sessionmaker() as s:
        accs = await meta_ads.sync_all(s, ctx, now)
        await s.commit()
    acc = accs[0]
    assert acc.error is None and acc.name == "Lisan reklama" and acc.is_prepay is True
    assert acc.available == 40000 and acc.amount_spent == 250000 and acc.status == 1
    assert {c["id"]: c["daily"] for c in acc.campaigns} == {"c1": 2500, "c9": 1000}
    ins = next(p for path, p in calls if path.endswith("/insights"))
    assert ins["level"] == "ad" and ins["breakdowns"] == "publisher_platform" and ins["time_increment"] == 1
    assert '"since"' in ins["time_range"]  # birinchi marta — 90 kunlik tarix
    async with ctx.sessionmaker() as s:
        rows = list(await s.scalars(select(MetaAdDay)))
        assert len(rows) == 6 and sum(r.spend for r in rows) == 2 * (2050 + 525 + 100)
        assert sum(r.leads for r in rows) == 6 and sum(r.messages for r in rows) == 2  # lead ikki marta sanalmadi
        auto = {(a.period, a.source): a.amount_cents for a in await s.scalars(select(AdSpend))}
        assert sum(v for (_m, src), v in auto.items() if src == "Instagram") == 2 * 2050
        assert sum(v for (_m, src), v in auto.items() if src == "Facebook") == 2 * (525 + 100)  # messenger — Facebook
        assert all(a.auto_key and a.auto_key.startswith(f"meta:{ACC}:") for a in await s.scalars(select(AdSpend)))
        assert await s.scalar(select(func.count(MetaBalanceLog.id))) == 1

    # qayta sinxron: soat o'tmagan — so'ralmaydi; majburiy — qatorlar takrorlanmaydi
    n = len(calls)
    async with ctx.sessionmaker() as s:
        await meta_ads.sync_all(s, ctx, now + timedelta(minutes=10))
        assert len(calls) == n
        await meta_ads.sync_all(s, ctx, now + timedelta(minutes=10), force=True)
        await s.commit()
        assert len(calls) > n
        assert await s.scalar(select(func.count(MetaAdDay.id))) == 6
        assert await s.scalar(select(func.count(AdSpend.id))) == len(auto)
        ins2 = next(p for path, p in calls[n:] if path.endswith("/insights"))
        assert (today - timedelta(days=6)).isoformat() in ins2["time_range"]  # keyingi safar — oxirgi 7 kun


async def test_sync_error_is_saved_and_reported_once(meta_ctx, monkeypatch):
    ctx = meta_ctx
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.MARKETING, "Sardor Target", 2007)
        await s.commit()
    get, _ = fake_graph([], fail="Meta tokeni eskirgan yoki noto'g'ri — META_ADS_TOKEN ni yangilang")
    monkeypatch.setattr(meta_ads, "_get", get)
    now = utcnow()
    async with ctx.sessionmaker() as s:
        await meta_ads.sync_all(s, ctx, now)
        await meta_ads.sync_all(s, ctx, now + timedelta(hours=2))
        await s.commit()
        acc = await s.scalar(select(MetaAdAccount))
        assert "eskirgan" in acc.error and acc.synced_at is None
        msgs = [o.text for o in await s.scalars(select(Outbox)) if "Meta reklama kabineti" in (o.text or "")]
        assert len(msgs) == 1


async def test_cabinet_api_and_lead_matching(client, meta_ctx, team, monkeypatch):  # noqa: F811
    ctx = meta_ctx
    now = utcnow()
    today = local(now, ctx.tz).date()
    days = [(today - timedelta(days=i)).isoformat() for i in (3, 2, 1)]
    get, _ = fake_graph(days)
    monkeypatch.setattr(meta_ads, "_get", get)
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.MARKETING, "Sardor Target", 2007)
        owner = await s.get(User, team["owner"])
        lk = await adbot.link_save(s, owner, {"title": "IG", "source": "Instagram"})
        # reklamadan botga kelib raqam bergan 2 kishi — kampaniya nomi Meta'dagi bilan bir xil
        for i, tg in enumerate((7001, 7002)):
            at = now - timedelta(days=2, hours=i)
            v = await adbot.click(s, lk.code, {"utm_source": "ig", "utm_campaign": "Truck CDL — dekabr",
                                              "utm_term": "Erkaklar 25-45", "utm_content": "Video: yo'l belgilari"}, at)
            v = await adbot.start(s, f"g_{v.token}", tg, at)
            await adbot.contact(s, ctx, v, phone=f"+1917555{tg}", name=f"Lid {i}", username=None, lang="uz", now=at)
        await s.commit()
        await crm_inbox.job(s, ctx)
        await s.commit()

    # ulanmagan holat boshqa testda; bu yerda — «Yangilash» tugmasi va sahifa
    status, r = await call(client, 2007, "marketing/ads-cabinet/sync", {})
    assert status == 200 and r["ok"] is True
    status, d = await call(client, 2007, "marketing/ads-cabinet?period=7d")
    assert status == 200 and d["configured"] is True and d["currency"] == "USD"
    T = d["total"]
    assert T["spend"] == 3 * (2050 + 525 + 100) and T["leads"] == 9 and T["messages"] == 3
    assert T["cpl"] == T["spend"] // 9 and T["our_leads"] == 2 and T["our_cpl"] == T["spend"] // 2
    assert d["balance"]["kind"] == "prepaid" and d["balance"]["available"] == 40000
    assert d["balance"]["daily_budget"] == 3500 and d["balance"]["days_left"] is not None
    assert [p["key"] for p in d["platforms"]] == ["instagram", "facebook", "other"]
    assert d["daily_keys"] == ["instagram", "facebook", "other"] and len(d["daily"]) == 7
    c = d["campaigns"][0]
    assert c["name"] == "Truck CDL — dekabr" and c["status_label"] == "Faol" and c["objective"] == "Lidlar"
    assert c["our_leads"] == 2 and c["share"] == 100.0
    ad = c["adsets"][0]["ads"][0]
    assert ad["name"] == "Video: yo'l belgilari" and ad["our_leads"] == 2 and set(ad["platforms"]) == {"Instagram", "Facebook"}
    assert [x["name"] for x in d["idle"]] == ["Yangi kampaniya"]  # faol, lekin xarajati yo'q
    assert any(a["key"] == "link_click" for a in d["actions"])

    # marketing statistikasi: 7 kunlik davr uchun ham xarajat (Meta) va CPL bor
    async with ctx.sessionmaker() as s:
        st = await leadfeed.stats(s, ctx, "7d")
        assert st["spend_auto"] is True and st["spend"] == T["spend"] and st["cpl"] is not None
        st_ig = await leadfeed.stats(s, ctx, "7d", "Instagram")
        assert st_ig["spend"] == 3 * 2050

    # huquqlar: sotuvchi ko'rmaydi; avtomatik xarajatni o'chirib bo'lmaydi
    assert (await call(client, 2002, "marketing/ads-cabinet"))[0] == 403
    async with ctx.sessionmaker() as s:
        auto = await s.scalar(select(AdSpend).where(AdSpend.auto_key.is_not(None)))
    status, e = await call(client, 2007, f"analytics/ads/{auto.id}/delete", {})
    assert status == 400 and "avtomatik" in e["error"]
    status, rep = await call(client, 2007, f"analytics/ads?period={auto.period}")
    assert status == 200 and any(x["auto"] for x in rep["spend"])


async def test_cabinet_not_configured(client, ctx, team):  # noqa: F811
    async with ctx.sessionmaker() as s:
        await make_staff(s, Role.MARKETING, "Sardor Target", 2007)
        await s.commit()
    status, d = await call(client, 2007, "marketing/ads-cabinet")
    assert status == 200 and d["configured"] is False and d["accounts"] == [] and d["token"] is False
    status, e = await call(client, 2007, "marketing/ads-cabinet/sync", {})
    assert status == 400 and "META_ADS_TOKEN" in e["error"]
    async with ctx.sessionmaker() as s:
        assert (await leadfeed.stats(s, ctx, "30d"))["spend_auto"] is False


def test_two_permission_errors_are_told_apart():
    blocked = meta_ads._explain({"code": 200, "message": "API access blocked."}, 403)
    assert "cheklov" in blocked and "Sababini tekshirish" in blocked
    owner = meta_ads._explain({"code": 200, "message": "(#200) Ad account owner has NOT grant ads_management or ads_read "
                                                       "permission"}, 403)
    assert "biriktirilmagan" in owner and "Assign assets" in owner


async def test_diagnose_explains_each_account(client, meta_ctx, team, monkeypatch):  # noqa: F811
    ctx = meta_ctx
    blocked, foreign, good = "act_111", "act_222", "act_333"
    ctx.config = dataclasses.replace(ctx.config, meta_ad_account_ids=[blocked, foreign, good])

    def fail(msg):
        raise meta_ads.MetaAdsError(meta_ads._explain({"code": 200, "message": msg}, 403), 200, msg)

    async def get(_ctx, path, params=None):
        if path == "me":
            return {"id": "77", "name": "Lisan platforma"}
        if path == "app":
            return {"id": "88", "name": "Lisan platforma"}
        if path == "me/permissions":
            return {"data": [{"permission": "ads_read", "status": "granted"}]}
        if path == "me/adaccounts":
            return {"data": [{"account_id": "111", "name": "Lisan Academy | English", "account_status": 1},
                             {"account_id": "333", "name": "Asosiy", "account_status": 1}]}
        if path.startswith(blocked):
            fail("API access blocked.")
        if path.startswith(foreign):
            fail("(#200) Ad account owner has NOT grant ads_management or ads_read permission")
        if path == good:
            return {"name": "Asosiy", "account_status": 1}
        if path == f"{good}/insights":
            return {"data": [{"spend": "1.00"}]}
        raise AssertionError(path)

    monkeypatch.setattr(meta_ads, "_get", get)
    status, d = await call(client, 1001, "marketing/ads-cabinet/check")
    assert status == 200
    assert d["token"]["ok"] and d["token"]["name"] == "Lisan platforma" and d["perms"]["ads_read"]
    assert [v["id"] for v in d["visible"]] == [blocked, good]
    acc = {a["id"]: a for a in d["accounts"]}
    assert not acc[blocked]["ok"] and "API access blocked" in acc[blocked]["verdict"]
    assert any("Account Quality" in x for x in acc[blocked]["steps"])
    assert not acc[foreign]["ok"] and "biriktirilmagan" in acc[foreign]["verdict"]
    assert any("Request access" in x and "222" in x for x in acc[foreign]["steps"])
    assert acc[good]["ok"] and not acc[good]["steps"]
    assert "TEST-TOKEN" not in str(d)
    assert (await call(client, 2002, "marketing/ads-cabinet/check"))[0] == 403  # sotuvchiga yopiq


async def test_diagnose_blocked_token_gives_steps(client, meta_ctx, team, monkeypatch):  # noqa: F811
    """«API access blocked» tokenning o'zida (me so'rovida) — tekshiruv oynasi aniq qadamlarni beradi."""
    ctx = meta_ctx
    ctx.config = dataclasses.replace(ctx.config, meta_ad_account_ids=["act_111"])

    async def get(_ctx, path, params=None):
        msg = "API access blocked."
        raise meta_ads.MetaAdsError(meta_ads._explain({"code": 200, "message": msg}, 403), 200, msg)

    monkeypatch.setattr(meta_ads, "_get", get)
    status, d = await call(client, 1001, "marketing/ads-cabinet/check")
    assert status == 200 and not d["token"]["ok"]
    assert "butunlay bloklagan" in d["token"]["verdict"] and "Sababini tekshirish" not in d["token"]["verdict"]
    steps = " ".join(d["token"]["steps"])
    assert "Alerts" in steps and "Confirm account" in steps and "Account Quality" in steps
    assert "Create app" in d["token"]["steps"][-1]
    assert d["accounts"][0]["verdict"].startswith("Tokenning o'zi")
    assert "TEST-TOKEN" not in str(d)
