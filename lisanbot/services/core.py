"""Umumiy servislar: kontekst, siyosat, bildirishnomalar navbati (outbox), audit."""
from __future__ import annotations

import asyncio
import logging
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Iterable

from aiogram.types import InlineKeyboardMarkup
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..config import Config
from ..domain.policy import Policy
from ..domain.timeutil import utcnow
from ..models import AuditLog, Outbox, Role, Setting, StatusChange, User

log = logging.getLogger(__name__)


@dataclass
class Ctx:
    """Servislar uchun umumiy kontekst (handlerlarga middleware orqali beriladi)."""

    config: Config
    sessionmaker: async_sessionmaker[AsyncSession]
    bot: Any = None  # aiogram.Bot (testlarda soxta)
    bot_username: str = "lisan_bot"
    extra: dict[str, Any] = field(default_factory=dict)
    meta_lock: asyncio.Lock = field(default_factory=asyncio.Lock)  # Instagram/Messenger xabarlari navbat bilan yoziladi

    @property
    def tz(self) -> str:
        return self.config.company_tz


def wake(ctx: Ctx, name: str) -> asyncio.Event:
    """Fon ishini navbatini kutmasdan uyg'otish: ``wake(ctx, "callai").set()`` (scheduler shu nom bilan kutadi)."""
    return ctx.extra.setdefault("wake", {}).setdefault(name, asyncio.Event())


# ------------------------------------------------------------------ siyosat
POLICY_KEY = "policy"


async def get_policy(session: AsyncSession) -> Policy:
    row = await session.get(Setting, POLICY_KEY)
    return Policy.from_overrides(row.value if row and isinstance(row.value, dict) else {})


async def set_policy_value(session: AsyncSession, key: str, value: Any, actor: User | None) -> Policy:
    row = await session.get(Setting, POLICY_KEY)
    data = dict(row.value) if row and isinstance(row.value, dict) else {}
    old = data.get(key)
    data[key] = value
    if row is None:
        session.add(Setting(key=POLICY_KEY, value=data, updated_by_id=actor.id if actor else None))
    else:
        row.value = data
        row.updated_by_id = actor.id if actor else None
        row.updated_at = utcnow()
    await audit(session, actor, "policy.set", "settings", None, {"key": key, "old": old, "new": value})
    return Policy.from_overrides(data)


async def get_setting(session: AsyncSession, key: str, default: Any = None) -> Any:
    row = await session.get(Setting, key)
    return row.value if row else default


async def put_setting(session: AsyncSession, key: str, value: Any, actor: User | None = None) -> None:
    row = await session.get(Setting, key)
    if row is None:
        session.add(Setting(key=key, value=value, updated_by_id=actor.id if actor else None))
    else:
        row.value = value
        row.updated_at = utcnow()


# ------------------------------------------------------------------ audit
# Rahbar boshqa odam (rol) sifatida ishlayotganda — haqiqiy rahbar. Faqat shu holatda o'rnatiladi.
REAL_ACTOR: ContextVar[User | None] = ContextVar("REAL_ACTOR", default=None)


async def audit(session: AsyncSession, actor: User | None, action: str, entity: str,
                entity_id: int | None, data: dict | None = None) -> None:
    real = REAL_ACTOR.get()
    if real is not None and (actor is None or actor.id != real.id):
        data = {**(data or {}), "by_owner": real.id}  # kim aslida bajargani jurnalda qoladi
    session.add(AuditLog(actor_id=actor.id if actor else None, action=action, entity=entity,
                         entity_id=entity_id, data=data))


async def set_student_status(session: AsyncSession, student: User, new: str) -> None:
    if student.status == new:
        return
    session.add(StatusChange(student_id=student.id, old=student.status, new=new))
    student.status = new


# ------------------------------------------------------------------ outbox
def _markup_json(markup: InlineKeyboardMarkup | None) -> dict | None:
    return markup.model_dump(exclude_none=True) if markup is not None else None


async def enqueue(session: AsyncSession, chat_id: int | None, text: str, *,
                  markup: InlineKeyboardMarkup | None = None, dedup: str | None = None,
                  send_after: datetime | None = None) -> bool:
    """Xabarni navbatga qo'yish. ``dedup`` bo'yicha takrorlanmaydi. True — qo'shildi."""
    if not chat_id:
        return False
    if dedup:
        exists = await session.scalar(select(Outbox.id).where(Outbox.dedup_key == dedup))
        if exists:
            return False
    session.add(Outbox(chat_id=chat_id, text=text, markup=_markup_json(markup), dedup_key=dedup,
                       send_after=send_after or utcnow()))
    await session.flush()
    return True


async def notify(session: AsyncSession, user: User | None, text: str, **kw: Any) -> bool:
    if user is None or not user.tg_id or not user.is_active:
        return False
    if kw.get("dedup"):
        kw["dedup"] = f"{kw['dedup']}:u{user.id}"
    return await enqueue(session, user.tg_id, text, **kw)


async def users_with_role(session: AsyncSession, *roles: str) -> list[User]:
    rows = await session.scalars(select(User).where(User.role.in_(roles), User.is_active.is_(True)))
    return list(rows)


async def notify_roles(session: AsyncSession, roles: Iterable[str], text: str, **kw: Any) -> int:
    n = 0
    for u in await users_with_role(session, *roles):
        n += await notify(session, u, text, **kw)
    return n


async def notify_developers(session: AsyncSession, ctx: Ctx, text: str, **kw: Any) -> None:
    for tg in ctx.config.developer_tg_ids:
        await enqueue(session, tg, text, **kw)
    await notify_roles(session, [Role.DEVELOPER], text, **kw)


async def cancel_outbox(session: AsyncSession, dedup_prefix: str) -> None:
    """Hali yuborilmagan eslatmalarni bekor qilish (masalan, o'quvchi to'lagach)."""
    await session.execute(
        delete(Outbox).where(Outbox.dedup_key.like(f"{dedup_prefix}%"), Outbox.sent_at.is_(None))
    )


async def get_user(session: AsyncSession, user_id: int | None) -> User | None:
    return await session.get(User, user_id) if user_id else None
