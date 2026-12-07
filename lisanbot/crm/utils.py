"""Sana/vaqt, pul va qiymatlar bilan ishlash uchun yordamchi funksiyalar."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_TZ: ZoneInfo | None = None


def set_timezone(name: str) -> None:
    global _TZ
    _TZ = ZoneInfo(name)


def tz() -> ZoneInfo:
    global _TZ
    if _TZ is None:
        _TZ = ZoneInfo("Asia/Tashkent")
    return _TZ


def now_ts() -> int:
    return int(time.time())


def ts_to_local(ts: int | None) -> datetime | None:
    if not ts:
        return None
    return datetime.fromtimestamp(int(ts), tz())


def fmt_dt(ts: int | None) -> str:
    d = ts_to_local(ts)
    return d.strftime("%d.%m.%Y %H:%M") if d else ""


def fmt_date(ts: int | None) -> str:
    d = ts_to_local(ts)
    return d.strftime("%d.%m.%Y") if d else ""


def to_input_dt(ts: int | None) -> str:
    d = ts_to_local(ts)
    return d.strftime("%Y-%m-%dT%H:%M") if d else ""


def to_input_date(ts: int | None) -> str:
    d = ts_to_local(ts)
    return d.strftime("%Y-%m-%d") if d else ""


def parse_local_dt(value: str) -> int | None:
    """'2026-12-07T15:30' (mahalliy vaqt) -> unix timestamp."""
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y %H:%M"):
        try:
            return int(datetime.strptime(value, fmt).replace(tzinfo=tz()).timestamp())
        except ValueError:
            continue
    raise ValueError(f"Sana-vaqt formati noto'g'ri: {value}")


def parse_local_date(value: str) -> int | None:
    value = (value or "").strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return int(datetime.strptime(value, fmt).replace(tzinfo=tz()).timestamp())
        except ValueError:
            continue
    raise ValueError(f"Sana formati noto'g'ri: {value}")


def day_bounds(date_str: str | None, end: bool = False) -> int | None:
    """'2026-12-01' -> shu kun boshi (yoki end=True bo'lsa oxiri) timestamp."""
    if not date_str:
        return None
    d = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=tz())
    if end:
        d = d + timedelta(days=1) - timedelta(seconds=1)
    return int(d.timestamp())


_MONEY_RE = re.compile(r"-?\d[\d\s.,]*")


def parse_money(value) -> float:
    """'180$', '$90', '1 200', '1,200.50' kabi matnli summalarni songa aylantiradi."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    m = _MONEY_RE.search(str(value))
    if not m:
        return 0.0
    raw = m.group(0).replace(" ", "")
    if raw.count(",") and raw.count("."):
        raw = raw.replace(",", "")
    elif raw.count(",") == 1 and len(raw.split(",")[1]) in (1, 2):
        raw = raw.replace(",", ".")
    else:
        raw = raw.replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return 0.0


def fmt_money(value: float, symbol: str = "$") -> str:
    if value is None:
        return ""
    if abs(value - round(value)) < 0.005:
        s = f"{round(value):,}".replace(",", " ")
    else:
        s = f"{value:,.2f}".replace(",", " ")
    return f"{s}{symbol}"


def jdump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def jload(s, default=None):
    if s is None or s == "":
        return default
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return default
