"""Coin kassa (17-bo'lim). 1 coin = $1; summalar sentda."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.pricing import coins as fmt_coins
from ..domain.timeutil import month_key, utcnow
from ..models import CoinEntry, User
from .core import Ctx, notify

KIND_LABEL = {
    "lesson": "o'tilgan dars",
    "no_show_pay": "o'quvchi kelmagan dars (kutish haqi)",
    "renewal": "o'quvchi keyingi oyga to'ladi",
    "result": "natija bonusi",
    "late_fine": "kechikish jarimasi",
    "cancel_fine": "kech bekor qilish jarimasi",
    "no_show_fine": "darsga kelmaslik jarimasi",
    "sales": "sotuv bonusi",
    "admin_kpi": "administrator KPI",
    "retention": "retention bonusi",
    "adjustment": "tuzatish",
}


async def add_coin(session: AsyncSession, ctx: Ctx, user: User | None, amount_cents: int, kind: str, ref: str,
                   *, status: str = "pending", when: datetime | None = None, note: str | None = None,
                   silent: bool = False) -> CoinEntry | None:
    """Idempotent: (user, kind, ref) bir marta yoziladi."""
    if user is None or amount_cents == 0:
        return None
    exists = await session.scalar(
        select(CoinEntry).where(CoinEntry.user_id == user.id, CoinEntry.kind == kind, CoinEntry.ref == ref)
    )
    if exists:
        return None
    when = when or utcnow()
    entry = CoinEntry(user_id=user.id, amount_cents=amount_cents, kind=kind, ref=ref, status=status,
                      period=month_key(when, ctx.tz), note=note,
                      confirmed_at=utcnow() if status == "confirmed" else None)
    session.add(entry)
    await session.flush()
    if not silent:
        conf, pend = await balance(session, user.id, entry.period)
        mark = "" if status == "confirmed" else " (kutilmoqda)"
        await notify(session, user,
                     f"{'🪙' if amount_cents > 0 else '🔻'} <b>{fmt_coins(amount_cents)} coin</b>{mark} — "
                     f"{KIND_LABEL.get(kind, kind)}\nKassa ({entry.period}): ✅ {conf / 100:g} · ⏳ {pend / 100:g}",
                     dedup=f"coin:{entry.id}")
    return entry


async def set_status(session: AsyncSession, user_id: int, kind: str, ref: str, status: str) -> CoinEntry | None:
    entry = await session.scalar(
        select(CoinEntry).where(CoinEntry.user_id == user_id, CoinEntry.kind == kind, CoinEntry.ref == ref)
    )
    if entry and entry.status != status:
        entry.status = status
        entry.confirmed_at = utcnow() if status == "confirmed" else None
    return entry


async def confirm_ref(session: AsyncSession, ref: str, kinds: tuple[str, ...] = ("lesson", "no_show_pay")) -> int:
    rows = await session.scalars(
        select(CoinEntry).where(CoinEntry.ref == ref, CoinEntry.kind.in_(kinds), CoinEntry.status == "pending")
    )
    n = 0
    for e in rows:
        e.status = "confirmed"
        e.confirmed_at = utcnow()
        n += 1
    return n


async def cancel_ref(session: AsyncSession, ref: str) -> None:
    for e in await session.scalars(select(CoinEntry).where(CoinEntry.ref == ref, CoinEntry.status != "cancelled")):
        e.status = "cancelled"


async def balance(session: AsyncSession, user_id: int, period: str) -> tuple[int, int]:
    """(tasdiqlangan, kutilmoqda) — sentda."""
    rows = await session.execute(
        select(CoinEntry.status, func.coalesce(func.sum(CoinEntry.amount_cents), 0))
        .where(CoinEntry.user_id == user_id, CoinEntry.period == period, CoinEntry.status != "cancelled")
        .group_by(CoinEntry.status)
    )
    d = {s: int(v) for s, v in rows}
    return d.get("confirmed", 0), d.get("pending", 0)


async def entries(session: AsyncSession, user_id: int, period: str) -> list[CoinEntry]:
    return list(await session.scalars(
        select(CoinEntry).where(CoinEntry.user_id == user_id, CoinEntry.period == period,
                                CoinEntry.status != "cancelled").order_by(CoinEntry.created_at)
    ))
