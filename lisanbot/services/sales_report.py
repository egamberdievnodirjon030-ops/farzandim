"""Sotuv hisoboti (CRM → Sotuv hisoboti).

Tushum, reja, prognoz, voronka va menejerlar — rahbar bosh sahifasidagi «Sotuv» bilan bitta hisob (``exec_dash``). Shu yerda unga
voronkaning hozirgi holati va kundalik ish ro'yxatlari qo'shiladi: rad etish sabablari, yaqin sinovlar, qotib qolgan lidlar, qarzdorlar.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import replace
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import utcnow
from ..models import CrmLead, Role, User
from . import crm as C
from . import exec_dash as X
from . import exec_finance
from .core import Ctx
from .perms import can, first_payments


def _when(sc: C.Schema, x: CrmLead, code: str) -> datetime | None:
    v = C.get_val(sc, x, code)
    if not v:
        return None
    try:
        return datetime.fromisoformat(str(v)) if "T" in str(v) else datetime.combine(date.fromisoformat(str(v)), datetime.min.time())
    except ValueError:
        return None


async def build(session: AsyncSession, ctx: Ctx, user: User, *, period: str | None = None, now: datetime | None = None,
                pipeline: int | None = None, responsible: int | None = None, source: str = "", course: str = "") -> dict:
    now = now or utcnow()
    sc = await C.load_schema(session, ctx.tz)
    m = X.window(period, ctx.tz, now)
    options = {code: list(f.options or []) if (f := sc.f(code)) else [] for code in ("source", "course")}
    # filtrda variant raqami yoki (ro'yxatda yo'q manba bo'lsa) nomining o'zi keladi
    named = lambda code, v: next((o["value"] for o in options[code] if str(o["id"]) == v), v) or None
    only = X.Only(seller=responsible, source=named("source", source), course=named("course", course),
                  pipeline=pipeline if pipeline in {p.id for p in sc.sales()} else None)
    f = await X.facts(session, ctx, m, only)
    sales = (await X.blocks(session, ctx, f, ("sales",)))["sales"]
    own = first_payments(user) and not can(user, "finance.view")  # sotuvchi: pul — faqat o'ziniki, lid va konversiya — hammaniki
    groups = {"sources": X.cut(f, "source"), "courses": X.cut(f, "course")}
    if own:
        sales = X.own_money(sales, user.id)
        groups = {k: [{**r, "revenue": None, "new_revenue": None} for r in rows] for k, rows in groups.items()}

    pids = [only.pipeline] if only.pipeline else [p.id for p in sc.sales()]
    leads = [x for x, u in (await session.execute(select(CrmLead, User).outerjoin(User, User.id == CrmLead.user_id).where(
        CrmLead.deleted.is_(False), CrmLead.pipeline_id.in_(pids or [-1])))).all() if only.fits(X.tag(sc, f.users, x, u))]

    def kind(x: CrmLead) -> str:
        s = sc.stages.get(x.stage_id)
        return s.kind if s else C.OPEN

    closed = lambda x: m.start <= (x.closed_at or x.updated_at) < m.end
    lost = [x for x in leads if kind(x) == C.LOST and closed(x)]
    funnel = []
    for pid in pids:
        for s in sc.stages_of(pid):
            items = [x for x in leads if x.stage_id == s.id and (s.kind not in C.CLOSED or closed(x))]
            funnel.append({"name": s.name, "pipeline": sc.pipeline(pid).name, "color": s.color, "count": len(items),
                           "sum": sum(x.price for x in items), "closed": s.kind in C.CLOSED, "kind": s.kind})

    studying = lambda x: kind(x) == C.WON and C.opt_key(sc, x, "student_status") in (None, "active")
    text = lambda x, code: C.text_of(sc, x, code)
    teachers = Counter(t for x in leads if studying(x) and (t := text(x, "teacher")))
    upcoming = sorted(({"id": x.id, "name": x.name, "when": C.iso(at), "manager": sc.name_of(x.responsible_id), "course": text(x, "course")}
                       for x in leads if kind(x) != C.LOST and (at := _when(sc, x, "trial_date"))
                       and now - timedelta(hours=1) <= at <= now + timedelta(days=7)), key=lambda r: r["when"])
    ending = sorted(({"id": x.id, "name": x.name, "end": C.iso(at), "teacher": text(x, "teacher"), "course": text(x, "course")}
                     for x in leads if studying(x) and (at := _when(sc, x, "end_date"))
                     and now - timedelta(days=1) <= at <= now + timedelta(days=14)), key=lambda r: r["end"])
    stale = sorted(({"id": x.id, "name": x.name, "status": sc.stages[x.stage_id].name if x.stage_id in sc.stages else "",
                     "days": (now - x.updated_at).days, "manager": sc.name_of(x.responsible_id)}
                    for x in leads if kind(x) == C.OPEN and now - x.updated_at > timedelta(days=3)), key=lambda r: -r["days"])

    names = {code: [o["value"] for o in options[code]] for code in options}
    extra = lambda code: sorted({getattr(x, code) for x in f.all_leads} - set(names[code]) - {X.NONE})
    n = {x["key"]: x["n"] for x in sales["funnel"]}
    return {"month": m.json(), "sales": sales, "filtered": bool(only),
            "kpi": {"leads": n["lead"], "trials": n["meeting"], "won": n["sale"], "lost": len(lost),
                    "open": sum(kind(x) in (C.OPEN, C.UNSORTED) for x in leads), "unsorted": sum(kind(x) == C.UNSORTED for x in leads)},
            "funnel": funnel, **groups,
            "loss_reasons": [{"name": k, "count": c} for k, c in Counter(text(x, "loss_reason") or "Sabab ko'rsatilmagan" for x in lost).most_common()],
            "teachers": [{"name": k, "count": c} for k, c in teachers.most_common()],
            "upcoming_trials": upcoming, "ending": ending, "stale": stale[:50], "stale_total": len(stale),
            "debtors": await _debtors(session, sc, f, user.id if own else None, now) if can(user, "students.view") else None,
            "pipelines": [x for x in C.pipelines_json(sc) if not x["code"]],
            "opts": {"managers": sc.staff_options(Role.SALES),
                     **{k: [*options[code], *({"id": v, "value": v} for v in extra(code))] for k, code in (("courses", "course"), ("sources", "source"))}}}


async def _debtors(session: AsyncSession, sc: C.Schema, f: X.Facts, seller: int | None, now: datetime) -> list[dict]:
    """Qarzdorlar — Moliya bo'limidagi ro'yxatning o'zi, tanlangan filtr bo'yicha."""
    debts = await exec_finance.debts(session, now)
    studs = {u.id: u for u in await session.scalars(select(User).where(User.id.in_({d["id"] for d in debts} or {-1})))}
    tags = await X.tags(session, sc, f.users, studs)
    out = []
    for d in debts:
        sid = studs[d["id"]].sales_id or 0
        x = replace(tags[d["id"]], seller=sid if sid in f.users else 0, course=X.course_name(sc, d["course"]))
        if f.only.fits(x) and (seller is None or x.seller == seller):
            out.append({k: d[k] for k in ("id", "name", "course", "days", "stopped", "sum")} | {"manager": sc.name_of(sid)})
    return out
