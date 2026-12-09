"""Obuna: ota-ona tarifni tanlaydi, kartaga o'tkazadi va chek rasmini yuklaydi → administrator tasdiqlaydi →
farzandning obunasi uzayadi (Lisan Academy'dagi «so'm — chek orqali» oqimi asosida)."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Payment, Role, User
from ..timeutil import utcnow
from . import grading as G
from . import settings as SET
from .errors import AppError

MONTH_DAYS = 30


async def plan(session: AsyncSession, key: str) -> dict:
    for p in await SET.get(session, "plans") or []:
        if p.get("key") == key:
            return p
    raise AppError("Tarif topilmadi")


def extend(child: User, days: int) -> None:
    now = utcnow()
    base = child.access_until if child.access_until and child.access_until > now else now
    child.access_until = base + timedelta(days=days)


async def create_payment(session: AsyncSession, parent: User, child: User, plan_key: str, receipt_id: int | None,
                         note: str = "") -> Payment:
    if child.parent_id != parent.id:
        raise AppError("Farzand topilmadi", 404)
    if not receipt_id:
        raise AppError("Chek rasmini yuklang")
    p = await plan(session, plan_key)
    pending = await session.scalar(select(Payment.id).where(Payment.child_id == child.id, Payment.status == "pending"))
    if pending:
        raise AppError("Oldingi chek hali tekshirilmoqda — administrator tasdiqlashini kuting", 409)
    pay = Payment(parent_id=parent.id, child_id=child.id, plan=p["key"], months=int(p["months"]), amount=int(p["price"]),
                  status="pending", receipt_id=receipt_id, note=G.clean_str(note, 500) or None)
    session.add(pay)
    await session.flush()
    return pay


async def decide(session: AsyncSession, admin: User, pay: Payment, approve: bool, note: str = "") -> Payment:
    if admin.role != Role.ADMIN:
        raise AppError("To'lovni administrator tasdiqlaydi", 403)
    if pay.status != "pending":
        raise AppError("Bu to'lov allaqachon ko'rib chiqilgan", 409)
    pay.status = "approved" if approve else "rejected"
    pay.decided_at, pay.decided_by = utcnow(), admin.id
    pay.admin_note = G.clean_str(note, 500) or None
    if approve:
        child = await session.get(User, pay.child_id)
        if child is None:
            raise AppError("Farzand topilmadi", 404)
        extend(child, pay.months * MONTH_DAYS)
    await session.flush()
    return pay


async def grant(session: AsyncSession, admin: User, child: User, days) -> User:
    """Administrator qo'lda obuna beradi (masalan, naqd to'lov yoki aksiya). Manfiy — qisqartirish."""
    if admin.role != Role.ADMIN:
        raise AppError("Faqat administrator", 403)
    d = G.clamp_int(days, -3650, 3650, 0)
    if not d:
        raise AppError("Kunlar sonini kiriting")
    if d > 0:
        extend(child, d)
    elif child.access_until:
        child.access_until = child.access_until + timedelta(days=d)
    return child


def payment_json(p: Payment, child: User | None = None, parent: User | None = None, receipt: dict | None = None) -> dict:
    from ..security import pretty_phone
    from ..timeutil import iso

    return {"id": p.id, "plan": p.plan, "months": p.months, "amount": p.amount, "status": p.status,
            "note": p.note or "", "admin_note": p.admin_note or "", "created_at": iso(p.created_at),
            "decided_at": iso(p.decided_at), "child": {"id": child.id, "name": child.full_name, "grade": child.grade}
            if child else None, "parent": {"id": parent.id, "name": parent.full_name, "phone": pretty_phone(parent.phone)}
            if parent else None, "receipt": receipt}
