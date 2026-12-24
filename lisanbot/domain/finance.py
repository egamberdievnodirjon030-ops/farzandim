"""Moliya boshqaruvi hisobi — sof funksiyalar (rahbar bergan «Moliya paneli» mantig'i bo'yicha).

* Og'ish = (natija − reja) ÷ |reja|. Yomon tomonga 5% gacha — «Yaxshi», 15% gacha — «Ehtiyot», undan ortiq — «Xavf».
* Xarajat va qarzda kam bo'lgani yaxshi: u yerda rejadan oshish yomon tomon hisoblanadi.
* Kurs holati: muddati o'tgan qarz tushumga teng yoki undan ko'p — «Xavf»; marja past va qarz bor — «Xavf»; bittasi — «Ehtiyot».
* Kutilgan naf = to'liq naf × ehtimol.

Oy tugamagan bo'lsa, rejaga FAKT emas, PROGNOZ (fakt ÷ o'tgan kun × oydagi kun) solishtiriladi: 10 kunlik natijani
butun oylik reja bilan solishtirish hamma ko'rsatkichni yolg'ondan «Xavf»ga tushiradi.
"""
from __future__ import annotations

OK, WARN, RISK = "ok", "warn", "bad"
# foizlar; p — har chora bo'yicha pul haqiqatan tushish ehtimoli
RULES: dict = {"ok": 5, "warn": 15, "low": 20, "good": 35,
               "p": {"held": 95, "awaiting": 55, "debt": 75, "old": 70, "cost": 95}}


def deviation(value: float | None, base: float | None) -> float | None:
    """Asosga (reja yoki o'tgan oy) nisbatan og'ish, foizda. Asos yo'q yoki 0 bo'lsa — None."""
    if value is None or not base:
        return None
    return (value - base) / abs(base) * 100


def status(value: float | None, plan: float | None, up: bool = True, rules: dict = RULES) -> str | None:
    d = deviation(value, plan)
    if d is None:
        return None
    bad = round(-d if up else d, 9)  # yomon tomonga necha foiz
    return OK if bad <= rules["ok"] else WARN if bad <= rules["warn"] else RISK


def unit_status(revenue: int, margin: float | None, debt: int, rules: dict = RULES) -> str | None:
    """Kurs (panelda — mijoz) holati."""
    if not revenue and not debt:
        return None
    low = margin is not None and margin < rules["low"]
    if debt and (debt >= revenue or low):
        return RISK
    return WARN if low or debt else OK


def expected(full: int, probability: float) -> int:
    return round(full * probability / 100)
