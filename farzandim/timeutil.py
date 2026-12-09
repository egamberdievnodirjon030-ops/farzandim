"""Vaqt: bazada hamma vaqt UTC (naive). Kun hisobi (streak, kunlik maqsad) — Toshkent vaqtida."""
from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def local(dt: datetime, tz: str) -> datetime:
    return dt.replace(tzinfo=UTC).astimezone(ZoneInfo(tz))


def local_day(tz: str, when: datetime | None = None) -> date:
    return local(when or utcnow(), tz).date()


def from_local(naive_local: datetime, tz: str) -> datetime:
    """Toshkent vaqtida kiritilgan sana-vaqt → UTC (naive)."""
    return naive_local.replace(tzinfo=ZoneInfo(tz)).astimezone(UTC).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None
