"""Telefon raqamlari: tozalash va bazadagi o'quvchi/lid bilan solishtirish (Quo qo'ng'iroqlari, lid jadvali)."""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Role, StudentStatus, User

TAIL = 9  # oxirgi 9 raqam: +1 917 555 0101 va 9175550101 bir xil odam


def digits(raw: str | None) -> str:
    return "".join(ch for ch in str(raw or "") if ch.isdigit())


def clean(raw: str | None) -> str | None:
    """'p:+1 (917) 555-0101' (Meta eksporti) → '+19175550101'. Raqam juda qisqa bo'lsa — None."""
    s = re.sub(r"^\s*(p|tel|phone)\s*:\s*", "", str(raw or ""), flags=re.IGNORECASE).strip()
    d = digits(s)
    if len(d) < 7:
        return None
    if s.startswith("00"):  # 00998... — xalqaro prefiks
        return "+" + d[2:] if len(d) >= 9 else None
    return ("+" + d) if s.startswith("+") or len(d) >= 11 else d


def tail(raw: str | None) -> str | None:
    d = digits(raw)
    return d[-TAIL:] if len(d) >= 7 else None


# faol o'quvchi va voronkadagi lid — avval shular (eski, yo'qotilgan yozuvdan oldin)
_RANK = {s: 0 for s in StudentStatus.RETAINED + StudentStatus.PIPELINE + (StudentStatus.SUSPENDED,)}


async def student_index(session: AsyncSession) -> dict[str, int]:
    """Oxirgi 9 raqam → o'quvchi ID si. Bir raqam bir nechta yozuvda bo'lsa: faol/voronkadagi, keyin eng yangisi."""
    best: dict[str, tuple[int, int]] = {}
    rows = await session.execute(select(User.id, User.phone, User.status).where(
        User.role == Role.STUDENT, User.is_active.is_(True), User.phone.is_not(None)))
    for uid, phone, status in rows:
        t = tail(phone)
        if not t:
            continue
        rank = (_RANK.get(status, 1), -uid)
        if t not in best or rank < best[t]:
            best[t] = rank
    return {t: -r[1] for t, r in best.items()}


async def find_student(session: AsyncSession, phone: str | None) -> User | None:
    t = tail(phone)
    if not t:
        return None
    sid = (await student_index(session)).get(t)
    return await session.get(User, sid) if sid else None
