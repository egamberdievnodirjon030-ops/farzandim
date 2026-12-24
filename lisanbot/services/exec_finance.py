"""Rahbar dashboardi, 4-ko'rsatkich — Moliya.

Zanjir: hozirgi holat → rejadan og'ish → oy yakuni prognozi (3 ssenariy) → zarur chora va uning kutilgan nafi.
Formulalar — domain/finance.py. Tushum va xarajat Moliya bo'limi bilan bitta hisobdan (``reports.finance_core``).
"""
from __future__ import annotations

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain import finance as F
from ..domain import kpi as K
from ..domain import pricing
from ..domain.timeutil import month_key
from ..models import CoinEntry, Course, Enrollment, Lesson, Payment, Payout, User
from . import billing, reports
from .core import Ctx, get_policy, get_setting
from .payments import quote_for

DIRECT = [("teacher", "O'qituvchilar"), ("fees", "To'lov komissiyasi (Stripe)")]  # tannarx: darsning o'ziga ketgani
OPEX = [("marketing", "Marketing"), ("system", "Tizim"), ("admin", "Administrator"), ("bonuses", "Bonuslar")]
ITEMS = DIRECT + OPEX
ITEM_KEYS = tuple(k for k, _ in ITEMS)
# rahbar kiritadigan rejalar: tushum va xarajat moddalari ($), to'lovlar soni, undirish (%), qarz chegarasi, kassa ($)
PLANS = [("gross", "Tushum", "$"), *((k, n, "$") for k, n in ITEMS), ("payments", "To'lovlar soni", "ta"),
         ("collect", "Undirish darajasi", "%"), ("debt", "Muddati o'tgan to'lovlar chegarasi", "$"),
         ("owed", "To'lanmagan oyliklar chegarasi", "$"), ("cash", "Oy oxiridagi kassa", "$"), ("cash_open", "Oy boshidagi kassa", "$")]
AGES = [(7, "7 kungacha"), (30, "8–30 kun"), (60, "31–60 kun"), (None, "60 kundan ko'p")]
P_NAMES = {"held": "Tekshirilmagan to'lovlarni tasdiqlash", "awaiting": "Boshlangan to'lovlarni yakunlatish",
           "debt": "Muddati o'tgan to'lovlarni undirish (30 kungacha)", "old": "30 kundan oshgan qarzni undirish",
           "cost": "Rejadan oshgan xarajatni to'xtatish"}


async def get_rules(session: AsyncSession) -> dict:
    raw = dict(await get_setting(session, "exec:fin_rules", {}) or {})
    return {**F.RULES, **{k: v for k, v in raw.items() if k in F.RULES and k != "p"}, "p": {**F.RULES["p"], **(raw.get("p") or {})}}


def _parts(c: dict) -> dict:
    direct, opex = sum(c[k] for k, _ in DIRECT), sum(c[k] for k, _ in OPEX)
    return {**{k: c[k] for k in ITEM_KEYS}, "gross": c["gross"], "direct": direct, "opex": opex, "margin1": c["gross"] - direct,
            "cost": direct + opex, "profit": c["gross"] - direct - opex, "payments": c["payments"]}


def _busy(c: dict) -> bool:
    """Shu oyda ish bo'lganmi (ochilishdan oldingi bo'sh oylar «zarar» bo'lib ko'rinmasin)."""
    return bool(c["gross"] or c["teacher"] or c["bonuses"])


async def _debts(session: AsyncSession, now) -> list[dict]:
    """Muddati o'tgan to'lovlar: qoldiq qism bo'lsa — o'sha summa, aks holda keyingi oy narxi (chegirmasi bilan)."""
    rest = {p.enrollment_id: p for p in await session.scalars(select(Payment).where(
        Payment.installment_no == 2, Payment.status.in_(("created", "awaiting")), Payment.installment_due.is_not(None)))}
    out = []
    for enr in await session.scalars(select(Enrollment).join(User, User.id == Enrollment.student_id).where(
            Enrollment.status.in_(("active", "suspended")), User.is_active.is_(True))):
        d = billing.overdue_days(enr, now)
        p = rest.get(enr.id)
        if p and p.installment_due <= now:
            d = max(d, (now - p.installment_due).days)
        if d < 0 and enr.status != "suspended":
            continue
        total = p.amount_cents if p else (await quote_for(session, enr.student, enr, 1, now)).total_cents
        out.append({"id": enr.student_id, "enr": enr.id, "course_id": enr.course_id, "name": enr.student.full_name,
                    "course": enr.course.name, "days": max(d, 0), "stopped": enr.status == "suspended", "sum": total})
    return sorted(out, key=lambda x: (-x["days"], -x["sum"]))


async def _courses(session: AsyncSession, m, pays: list[Payment], debts: list[dict], cur: dict, rules: dict) -> list[dict]:
    """Kurslar kesimida: tushum − o'qituvchi haqi − Stripe komissiyasi. Kursga bog'lanmagan pul alohida qatorda."""
    policy = await get_policy(session)
    name = {c.id: c.name for c in await session.scalars(select(Course).order_by(Course.id))}
    rows: dict[int, dict] = defaultdict(lambda: {"n": 0, "revenue": 0, "direct": 0, "debt": 0})
    for p in pays:
        r = rows[p.enrollment.course_id if p.enrollment else 0]
        r["n"] += 1
        r["revenue"] += p.amount_cents
        if p.method == "stripe":
            r["direct"] += pricing.stripe_fee_cents(p.amount_cents, policy)
    coins = (await session.execute(select(CoinEntry.ref, CoinEntry.amount_cents).where(
        CoinEntry.period == m.key, CoinEntry.status != "cancelled",
        CoinEntry.kind.in_(("lesson", "no_show_pay", "late_fine", "cancel_fine", "no_show_fine"))))).all()
    ids = {int(ref[7:]) for ref, _ in coins if ref.startswith("lesson:") and ref[7:].isdigit()}
    of = dict((await session.execute(select(Lesson.id, Enrollment.course_id).join(Enrollment, Enrollment.id == Lesson.enrollment_id)
                                     .where(Lesson.id.in_(ids or {-1})))).all())
    for ref, cents in coins:
        rows[of.get(int(ref[7:]), 0) if ref.startswith("lesson:") and ref[7:].isdigit() else 0]["direct"] += cents
    for x in debts:
        rows[x["course_id"]]["debt"] += x["sum"]
    out = []
    for cid, r in rows.items():
        profit = r["revenue"] - r["direct"]
        margin = K.pct(profit, r["revenue"])
        if any(r.values()):
            out.append({"id": cid, "name": name.get(cid) or "Kursga bog'lanmagan", **r, "profit": profit, "margin": margin,
                        "share": K.pct(r["revenue"], cur["gross"]), "status": F.unit_status(r["revenue"], margin, r["debt"], rules) if cid else None})
    return sorted(out, key=lambda x: (not x["id"], -x["revenue"]))


async def build(session: AsyncSession, ctx: Ctx, f, sales: dict, mk: dict) -> dict:
    m = f.m
    policy, rules = await get_policy(session), await get_rules(session)
    plan = dict(await get_setting(session, f"exec:finance:{m.key}", {}) or {})
    keys, k = [], m.key
    for _ in range(12):
        keys.append(k)
        k = reports.prev_period(k)
    core = {k: await reports.finance_core(session, ctx, k) for k in keys[:6]}
    cur, prv = core[keys[0]], core[keys[1]]
    admin = cur["admin"]  # belgilangan oylik — rejaga; hali boshlanmagan oyning xarajati emas
    if not m.passed:
        cur = {**cur, "admin": 0, "profit": cur["profit"] + admin}
        core[keys[0]] = cur
    now, prev = _parts(cur), _parts(prv) if _busy(prv) else {}
    gross = now["gross"]

    # ---- prognoz: administrator oyligi butun oy uchun, marketing va tizim esa tushumdan foiz
    fc: dict = {}
    if m.passed:
        fc = {k: m.forecast(now[k]) for k in ("gross", "payments", *ITEM_KEYS)}
        fc["admin"] = now["admin"]
        fc = _parts(fc)

    # ---- reja: kiritilmagan moddalardan foizlisi tushum rejasidan o'zi chiqadi; o'qituvchi haqi yozilmasa foyda rejasi yo'q
    pg = plan.get("gross") or sales["total"]["plan"]
    pl, auto = {k: plan[k] for k in ITEM_KEYS if k in plan}, set()
    if pg:
        fee_base = cur if gross else prv
        guess = {"marketing": pg * policy.marketing_pct // 100, "system": pg * policy.system_pct // 100, "admin": admin, "bonuses": 0,
                 "fees": round(pg * fee_base["fees"] / fee_base["gross"]) if fee_base["gross"] else 0}
        for k, v in guess.items():
            if k not in pl:
                pl[k] = v
                auto.add(k)
        if not plan.get("gross"):
            auto.add("gross")
    full = all(k in pl for k in ITEM_KEYS)
    pp = _parts({**pl, "gross": pg, "payments": plan.get("payments") or 0}) if pg and full else {}
    opex_plan = sum(pl[k] for k, _ in OPEX) if all(k in pl for k, _ in OPEX) else None
    pp = {**{k: pl.get(k) for k in ITEM_KEYS}, "opex": opex_plan, **pp, "gross": pg or None, "payments": plan.get("payments") or None}

    def row(key: str, name: str, unit: str, good: str, fact, p=None, prev_=None, forecast=None, **extra) -> dict:
        v = forecast if forecast is not None else fact
        d, mom = F.deviation(v, p), F.deviation(v, prev_)
        return {"key": key, "name": name, "unit": unit, "good": good, "fact": fact, "plan": p, "forecast": forecast, "prev": prev_,
                "done": K.pct(fact, p), "dev": None if d is None else round(d, 1), "mom": None if mom is None else round(mom, 1),
                "status": F.status(v, p, good == "up", rules) if m.passed else None, **extra}

    def line(key: str, name: str, good: str, kind: str) -> dict:
        return row(key, name, "$", good, now[key], pp.get(key), prev.get(key), fc.get(key), share=K.pct(now[key], gross), kind=kind, auto=key in auto)

    names = dict(ITEMS) | {k: f"{n} ({cur[k + '_pct']}%)" for k, n in OPEX if k in ("marketing", "system")}
    pnl = [line("gross", "Tushum", "up", "sum"), *(line(k, names[k], "down", "item") for k, _ in DIRECT),
           line("margin1", "Yalpi foyda", "up", "sum"), *(line(k, names[k], "down", "item") for k, _ in OPEX),
           line("profit", "Sof foyda", "up", "sum")]

    # ---- qarz va kassa: faqat hozirgi holati ma'lum, shuning uchun yopilgan oyda ko'rsatilmaydi
    debts = await _debts(session, m.now) if m.current else []
    debt = sum(x["sum"] for x in debts)
    pay = (await session.execute(select(func.count(Payout.id), func.coalesce(func.sum(Payout.amount_cents), 0)).where(Payout.status != "paid"))).one()
    closed = await session.scalar(select(func.count(Payout.id)).where(Payout.period == m.key))
    accrued = 0 if closed or not m.current else now["teacher"] + now["bonuses"]
    owed = int(pay[1]) + accrued
    paid_out = int(await session.scalar(select(func.coalesce(func.sum(Payout.amount_cents), 0)).where(
        Payout.status == "paid", Payout.paid_at >= m.start, Payout.paid_at < m.end)) or 0)
    ads = mk["total"]["budget"]
    flow = gross - now["fees"] - paid_out - ads
    flow_fc = None
    if fc:  # qolgan kunlarda: yana tushadigan pul − to'lanmagan oyliklar − reklama
        flow_fc = flow if not m.current else fc["gross"] - fc["fees"] - paid_out - int(pay[1]) - (m.forecast(ads) or 0)
    opened, cash_plan = plan.get("cash_open"), plan.get("cash")
    cash = opened + flow if opened is not None else None
    snap = m.current
    pct = lambda d, a, b: K.pct(d.get(a), d.get(b)) if d.get(b) else None
    avg = lambda d: d["gross"] // d["payments"] if d.get("gross") and d.get("payments") else None
    main = [
        row("margin1_pct", "Yalpi marja", "%", "up", pct(now, "margin1", "gross"), pct(pp, "margin1", "gross"), pct(prev, "margin1", "gross"), pct(fc, "margin1", "gross")),
        row("margin", "Sof marja", "%", "up", pct(now, "profit", "gross"), pct(pp, "profit", "gross"), pct(prev, "profit", "gross"), pct(fc, "profit", "gross")),
        row("opex", "Operatsion xarajat (OPEX)", "$", "down", now["opex"], pp.get("opex"), prev.get("opex"), fc.get("opex")),
        row("opex_pct", "OPEX ÷ tushum", "%", "down", pct(now, "opex", "gross"), pct(pp, "opex", "gross"), pct(prev, "opex", "gross"), pct(fc, "opex", "gross")),
        row("payments", "To'lovlar soni", "ta", "up", now["payments"], pp.get("payments"), prev.get("payments"), fc.get("payments")),
        row("avg", "O'rtacha to'lov", "$", "up", avg(now), avg(pp), avg(prev)),
        row("debt", "Muddati o'tgan to'lovlar (debitorlik)", "$", "down", debt if snap else None, plan.get("debt"), snap=True),
        row("collect", "Undirish darajasi", "%", "up", K.pct(gross, gross + debt) if snap else None, plan.get("collect"), snap=True),
        row("owed", "To'lanmagan oyliklar (kreditorlik)", "$", "down", owed if snap else None, plan.get("owed"), snap=True),
        row("net", "Sof bo'shliq (debitorlik − kreditorlik)", "$", "", debt - owed if snap else None, snap=True),
        row("flow", "Kassa oqimi", "$", "up", flow, cash_plan - opened if cash_plan is not None and opened is not None else None, None, flow_fc),
        row("cash", "Kassa qoldig'i", "$", "up", cash, cash_plan, None, opened + flow_fc if opened is not None and flow_fc is not None else None),
    ]

    # ---- choralar va 3 ssenariy (faqat joriy oy)
    waiting = list(await session.scalars(select(Payment).where(Payment.status == "awaiting")))
    busy = {p.enrollment_id for p in waiting}  # to'lovi boshlangan qarz ikki marta sanalmasin
    due = [x for x in debts if x["enr"] not in busy]
    over = max(0, fc["opex"] - pp["opex"]) if fc and pp.get("opex") is not None else 0
    fulls = {"held": (cur["held_count"], cur["held"]), "awaiting": (len(waiting), sum(p.amount_cents for p in waiting)),
             "debt": (sum(x["days"] <= 30 for x in due), sum(x["sum"] for x in due if x["days"] <= 30)),
             "old": (sum(x["days"] > 30 for x in due), sum(x["sum"] for x in due if x["days"] > 30)), "cost": (None, over)}
    actions = [{"key": k, "name": P_NAMES[k], "kind": "profit" if k == "cost" else "gross", "n": n, "full": v, "p": rules["p"][k],
                "expected": F.expected(v, rules["p"][k])} for k, (n, v) in fulls.items() if v > 0] if m.current else []
    scenarios = None
    if m.current and fc:
        keep = 100 - policy.marketing_pct - policy.system_pct  # qo'shimcha tushumdan qancha qoladi

        def scen(field: str | None) -> dict:
            add = sum(a[field] for a in actions if a["kind"] == "gross") if field else 0
            save = sum(a[field] for a in actions if a["kind"] == "profit") if field else 0
            g, p = fc["gross"] + add, fc["profit"] + add * keep // 100 + save
            return {"gross": g, "profit": p, "margin": K.pct(p, g), "flow": flow_fc + add + save}

        base = scen("expected")
        scenarios = {"low": scen(None), "base": base, "high": scen("full"),
                     "plan": {"gross": pp.get("gross"), "profit": pp.get("profit"), "margin": pct(pp, "profit", "gross"), "flow": main[10]["plan"]},
                     "enough": base["gross"] >= 0.9 * pg if pg else None}

    ages, lo = [], -1
    for top, name in AGES:
        xs = [x for x in debts if x["days"] > lo and (top is None or x["days"] <= top)]
        ages.append({"name": name, "n": len(xs), "sum": sum(x["sum"] for x in xs), "share": K.pct(sum(x["sum"] for x in xs), debt)})
        lo = top if top is not None else lo

    months = dict.fromkeys(reversed(keys), 0)
    start, _ = reports.period_bounds(keys[-1], m.tz)
    for p in await session.scalars(select(Payment).where(Payment.status == "confirmed", Payment.confirmed_at >= start, Payment.confirmed_at < m.end)):
        if reports.counted(p) and (k := month_key(p.confirmed_at, m.tz)) in months:
            months[k] += p.amount_cents
    trend = []
    for k in reversed(keys[:6]):
        c = _parts(core[k])
        if _busy(core[k]) or trend or k == m.key:
            before = trend[-1]["gross"] if trend else None
            trend.append({"m": k, "gross": c["gross"], "margin1": c["margin1"], "profit": c["profit"], "margin": K.pct(c["profit"], c["gross"]),
                          "growth": K.pct(c["gross"] - before, before) if before else None})
    return {"gross": gross, "cost": now["cost"], "profit": now["profit"], "margin": K.pct(now["profit"], gross),
            "pnl": pnl, "main": main, "snap": snap, "cash_known": opened is not None, "accrued": accrued,
            "cost_plan": pp.get("cost"), "cost_forecast": fc.get("cost"),
            "actions": actions, "scenarios": scenarios, "ages": ages, "debt": debt, "debt_n": len(debts),
            "debtors": [{k: v for k, v in x.items() if k not in ("enr", "course_id")} for x in debts[:30]],
            "courses": await _courses(session, m, f.pays, debts, cur, rules), "trend": trend, "months": [{"m": k, "sum": v} for k, v in months.items()],
            "methods": [{"key": k, "sum": v, "share": K.pct(v, gross)} for k, v in sorted(cur["by_method"].items(), key=lambda x: -x[1])],
            "ads": {"spent": ads, "pocket": now["marketing"], "left": now["marketing"] - ads}, "payouts": {"n": pay[0], "sum": int(pay[1])},
            "held": {"n": cur["held_count"], "sum": cur["held"]}, "awaiting": {"n": len(waiting), "sum": sum(p.amount_cents for p in waiting)},
            "rules": rules, "p_names": P_NAMES,
            "plans": [{"key": k, "name": n, "unit": u, "value": plan.get(k),
                       "auto": pg if k == "gross" else pl.get(k) if k in auto else None} for k, n, u in PLANS]}
