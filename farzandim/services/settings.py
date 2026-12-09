"""Administrator paneldan o'zgartiriladigan sozlamalar (tariflar, to'lov kartasi, aloqa, kunlik maqsad)."""
from __future__ import annotations

import copy

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Setting
from ..timeutil import utcnow
from . import grading as G
from .errors import AppError

DEFAULTS: dict = {
    # Narxlar — namuna. Administrator «Sozlamalar» bo'limida o'zgartiradi.
    "plans": [
        {"key": "m1", "title": "1 oy", "months": 1, "price": 149000, "note": ""},
        {"key": "m3", "title": "3 oy", "months": 3, "price": 399000, "note": "Tejamkor"},
        {"key": "m9", "title": "O'quv yili (9 oy)", "months": 9, "price": 990000, "note": "Eng foydali"},
    ],
    "payment_card": "",
    "payment_holder": "",
    "payment_note": "Click, Payme yoki bank ilovasi orqali kartaga o'tkazing va chek rasmini yuklang. "
                    "Administrator tekshirgach, obuna darhol yoqiladi.",
    "support_phone": "",
    "support_telegram": "",
    "trial_days": 3,  # yangi qo'shilgan farzandga hamma darslar shuncha kun bepul
    "daily_goal": 50,  # kunlik XP maqsadi (standart)
    "school_name": "Farzandim",
}

LABELS = {
    "plans": "Tariflar", "payment_card": "Karta raqami", "payment_holder": "Karta egasi",
    "payment_note": "To'lov bo'yicha izoh", "support_phone": "Aloqa telefoni", "support_telegram": "Telegram",
    "trial_days": "Sinov muddati (kun)", "daily_goal": "Kunlik maqsad (XP)", "school_name": "Platforma nomi",
}


async def get(session: AsyncSession, key: str):
    row = await session.get(Setting, key)
    if row is None or row.value is None:
        return copy.deepcopy(DEFAULTS.get(key))
    return row.value


async def all_settings(session: AsyncSession) -> dict:
    return {k: await get(session, k) for k in DEFAULTS}


def _clean_plans(value) -> list[dict]:
    plans, seen = [], set()
    for i, p in enumerate(value if isinstance(value, list) else []):
        if not isinstance(p, dict):
            continue
        title = G.clean_str(p.get("title"), 60)
        months = G.clamp_int(p.get("months"), 1, 24, 0)
        price = G.clamp_int(str(p.get("price", "")).replace(" ", ""), 0, 100_000_000, None)
        if not title or not months or price is None:
            continue
        key = G.clean_str(p.get("key"), 20) or f"p{i + 1}"
        while key in seen:
            key += "x"
        seen.add(key)
        plans.append({"key": key, "title": title, "months": months, "price": price,
                      "note": G.clean_str(p.get("note"), 60)})
    if not plans:
        raise AppError("Kamida bitta tarif kiriting (nomi, oylar soni va narxi bilan)")
    return plans[:8]


async def update(session: AsyncSession, values: dict) -> dict:
    for key, value in (values or {}).items():
        if key not in DEFAULTS:
            continue
        if key == "plans":
            value = _clean_plans(value)
        elif key in ("trial_days",):
            value = G.clamp_int(value, 0, 60, 0)
        elif key == "daily_goal":
            value = G.clamp_int(value, 10, 500, 50)
        else:
            value = G.clean_str(value, 500)
        row = await session.get(Setting, key)
        if row is None:
            session.add(Setting(key=key, value=value, updated_at=utcnow()))
        else:
            row.value, row.updated_at = value, utcnow()
    await session.flush()
    return await all_settings(session)
