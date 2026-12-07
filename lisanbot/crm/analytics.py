"""Dashboard uchun ko'rsatkichlar. Hammasi mahalliy bazadan hisoblanadi (amoCRM'ga so'rov yo'q)."""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from . import lisan_layout as L
from .db import Database, lead_from_row
from .schema import Schema, display_value, enum_ids, first_value
from .utils import now_ts, parse_money


def _enum(lead: dict, fid: int) -> int | None:
    ids = enum_ids(lead["cf"].get(str(fid)))
    return ids[0] if ids else None


def _text(schema: Schema, lead: dict, fid: int) -> str:
    return display_value(schema.field(fid), lead["cf"].get(str(fid)))


def _ts(lead: dict, fid: int) -> int | None:
    v = first_value(lead["cf"].get(str(fid)))
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _pct(a: float, b: float) -> float:
    return round(100.0 * a / b, 1) if b else 0.0


def dashboard(db: Database, schema: Schema, *, pipeline_id: int | None, date_from: int | None,
              date_to: int | None) -> dict[str, Any]:
    sql = "SELECT * FROM leads WHERE is_deleted=0"
    params: list[Any] = []
    if pipeline_id:
        sql += " AND pipeline_id=?"
        params.append(pipeline_id)
    all_leads = [lead_from_row(r) for r in db.all(sql, params)]

    def in_period(lead):
        c = lead["created_at"] or 0
        return (not date_from or c >= date_from) and (not date_to or c <= date_to)

    period = [x for x in all_leads if in_period(x)]
    won = [x for x in period if x["status_id"] == L.STATUS_WON]
    lost = [x for x in period if x["status_id"] == L.STATUS_LOST]

    def had_trial(x):
        return (_enum(x, L.F.TRIAL_STATUS) in (L.E.TRIAL_SCHEDULED, L.E.TRIAL_DONE, L.E.TRIAL_MISSED)
                or bool(_ts(x, L.F.TRIAL_DATE))
                or x["status_id"] in L.TRIAL_STAGES.get(x["pipeline_id"], set()))

    def trial_done(x):
        return _enum(x, L.F.TRIAL_STATUS) == L.E.TRIAL_DONE or (
            x["status_id"] == L.STATUS_WON and had_trial(x))

    trials = [x for x in period if had_trial(x)]
    trials_done = [x for x in period if trial_done(x)]
    revenue = sum(parse_money(first_value(x["cf"].get(str(L.F.PAID_AMOUNT)))) for x in period)
    debt = sum(parse_money(first_value(x["cf"].get(str(L.F.DEBT_AMOUNT)))) for x in period)
    avg_check = (sum(int(x["price"] or 0) for x in won) / len(won)) if won else 0

    kpi = {
        "leads": len(period), "trials": len(trials), "trials_done": len(trials_done),
        "won": len(won), "lost": len(lost),
        "conv_lead_won": _pct(len(won), len(period)),
        "conv_trial_won": _pct(len([x for x in won if had_trial(x)]), len(trials_done) or len(trials)),
        "revenue": revenue, "debt": debt, "avg_check": avg_check,
        "open": len([x for x in all_leads if x["status_id"] not in (L.STATUS_WON, L.STATUS_LOST)]),
    }

    # ------------------------------------------------ voronka (hozirgi holat)
    funnel = []
    pipelines = [schema.pipeline(pipeline_id)] if pipeline_id else schema.pipelines()
    for p in pipelines:
        if not p:
            continue
        for s in p["statuses"]:
            items = [x for x in all_leads if x["pipeline_id"] == p["id"] and x["status_id"] == s["id"]]
            if s["id"] in (L.STATUS_WON, L.STATUS_LOST):
                items = [x for x in items if in_period(x)]
            funnel.append({"name": s["name"], "pipeline": p["name"], "color": s["color"], "count": len(items),
                           "sum": sum(int(x["price"] or 0) for x in items), "closed": s["id"] in (142, 143)})

    # ------------------------------------------------ menejerlar
    managers: dict[str, dict] = defaultdict(lambda: {"leads": 0, "trials": 0, "won": 0, "lost": 0, "revenue": 0.0})
    for x in period:
        name = _text(schema, x, L.F.SALES_MANAGER) or schema.user_name(x["responsible_user_id"]) or "—"
        m = managers[name]
        m["leads"] += 1
        m["trials"] += int(had_trial(x))
        m["won"] += int(x["status_id"] == L.STATUS_WON)
        m["lost"] += int(x["status_id"] == L.STATUS_LOST)
        m["revenue"] += parse_money(first_value(x["cf"].get(str(L.F.PAID_AMOUNT))))
    manager_rows = sorted(({"name": k, **v, "conv": _pct(v["won"], v["leads"])} for k, v in managers.items()),
                          key=lambda r: -r["leads"])

    # ------------------------------------------------ kurslar va manbalar
    def group_by(fid: int, fallback: str = "Ko'rsatilmagan"):
        g: dict[str, dict] = defaultdict(lambda: {"leads": 0, "won": 0})
        for x in period:
            k = _text(schema, x, fid) or fallback
            g[k]["leads"] += 1
            g[k]["won"] += int(x["status_id"] == L.STATUS_WON)
        return sorted(({"name": k, **v, "conv": _pct(v["won"], v["leads"])} for k, v in g.items()),
                      key=lambda r: -r["leads"])

    courses = group_by(L.F.COURSE)
    sources = _sources(schema, period)
    loss_reasons = Counter(_text(schema, x, L.F.LOSS_REASON) or "Sabab ko'rsatilmagan" for x in lost).most_common()

    # ------------------------------------------------ o'qituvchilar yuklamasi (hozirgi)
    teachers: Counter = Counter()
    for x in all_leads:
        if x["status_id"] == L.STATUS_WON and _enum(x, L.F.STUDENT_STATUS) in (None, L.E.STUDENT_ACTIVE):
            t = _text(schema, x, L.F.TEACHER)
            if t:
                teachers[t] += 1

    # ------------------------------------------------ e'tibor talab qiladiganlar
    now = now_ts()
    upcoming_trials = sorted(
        ({"id": x["id"], "name": x["name"], "when": _ts(x, L.F.TRIAL_DATE),
          "manager": _text(schema, x, L.F.SALES_MANAGER), "course": _text(schema, x, L.F.COURSE)}
         for x in all_leads
         if (_ts(x, L.F.TRIAL_DATE) or 0) >= now - 3600 and (_ts(x, L.F.TRIAL_DATE) or 0) <= now + 7 * 86400
         and x["status_id"] not in (L.STATUS_LOST,)),
        key=lambda r: r["when"])
    ending = sorted(
        ({"id": x["id"], "name": x["name"], "end": _ts(x, L.F.END_DATE), "teacher": _text(schema, x, L.F.TEACHER),
          "course": _text(schema, x, L.F.COURSE)}
         for x in all_leads
         if x["status_id"] == L.STATUS_WON and _enum(x, L.F.STUDENT_STATUS) in (None, L.E.STUDENT_ACTIVE)
         and now - 86400 <= (_ts(x, L.F.END_DATE) or 0) <= now + 14 * 86400),
        key=lambda r: r["end"])
    debtors = sorted(
        ({"id": x["id"], "name": x["name"], "debt": parse_money(first_value(x["cf"].get(str(L.F.DEBT_AMOUNT)))),
          "paid": parse_money(first_value(x["cf"].get(str(L.F.PAID_AMOUNT)))),
          "status": _text(schema, x, L.F.PAY_STATUS)}
         for x in all_leads
         if parse_money(first_value(x["cf"].get(str(L.F.DEBT_AMOUNT)))) > 0
         or _enum(x, L.F.PAY_STATUS) in (L.E.PAY_PARTIAL, L.E.PAY_DEBT)),
        key=lambda r: -r["debt"])
    stale = sorted(
        ({"id": x["id"], "name": x["name"], "status": schema.status_name(x["pipeline_id"], x["status_id"]),
          "days": int((now - (x["updated_at"] or now)) / 86400), "manager": _text(schema, x, L.F.SALES_MANAGER)}
         for x in all_leads
         if x["status_id"] not in (L.STATUS_WON, L.STATUS_LOST)
         and (schema.status(x["pipeline_id"], x["status_id"]) or {}).get("type") != 1
         and now - (x["updated_at"] or now) > 3 * 86400),
        key=lambda r: -r["days"])

    return {
        "kpi": kpi, "funnel": funnel, "managers": manager_rows, "courses": courses, "sources": sources,
        "loss_reasons": loss_reasons, "teachers": teachers.most_common(), "upcoming_trials": upcoming_trials,
        "ending": ending, "debtors": debtors[:50], "stale": stale[:50], "stale_total": len(stale),
    }


def _sources(schema: Schema, leads: list[dict]) -> list[dict]:
    """Manba: avval 'Istochnik' maydoni, bo'lmasa utm_source, bo'lmasa — noma'lum."""
    utm = next((f for f in schema.fields("leads") if (f.get("code") or "") == "UTM_SOURCE"), None)
    g: dict[str, dict] = defaultdict(lambda: {"leads": 0, "won": 0})
    for x in leads:
        k = _text(schema, x, L.F.SOURCE)
        if not k and utm:
            k = display_value(utm, x["cf"].get(str(utm["id"])))
        k = k or "Noma'lum"
        g[k]["leads"] += 1
        g[k]["won"] += int(x["status_id"] == L.STATUS_WON)
    return sorted(({"name": k, **v, "conv": _pct(v["won"], v["leads"])} for k, v in g.items()),
                  key=lambda r: -r["leads"])
