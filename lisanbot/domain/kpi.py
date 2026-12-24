"""KPI, reja va prognoz hisobi — sof funksiyalar (rahbarning Excel shablonlaridagi formulalar bilan bir xil).

* KPI bonusi = mukofot × indeks (fakt ÷ reja) × koeffitsient; koeffitsient indeksga qarab: 0 / 0.5 / 1 / 1.5.
* Shaxsiy savdo = sotuv summasi × foiz; foiz rejaning necha foizi bajarilganiga qarab.
* Prognoz = fakt ÷ o'tgan kun × oydagi kun.
Nolga bo'linadigan joyda ``None`` qaytadi — ekranda «—» (Excel'dagi #DIV/0! o'rniga).
"""
from __future__ import annotations

from collections.abc import Sequence

# [shu qiymatgacha (shu ham kiradi), koeffitsient]; None — undan yuqorisi
COEFS: list[list[float | None]] = [[0.6, 0.0], [0.85, 0.5], [1.0, 1.0], [None, 1.5]]
# [rejaning necha foizigacha, sotuvdan necha foiz]; oxirgisi undan yuqorisiga ham tegishli
TIERS: list[list[float | None]] = [[60, 0.0], [70, 1.5], [80, 2.3], [90, 2.6], [100, 4.0], [110, 4.5], [120, 5.0], [150, 5.4]]


def ratio(a: float | None, b: float | None) -> float | None:
    """a ÷ b; bo'luvchi yo'q yoki 0 bo'lsa — None."""
    if a is None or not b:
        return None
    return a / b


def pct(a: float | None, b: float | None, digits: int = 1) -> float | None:
    r = ratio(a, b)
    return None if r is None else round(r * 100, digits)


def forecast(fact: float | None, passed: int, total: int) -> float | None:
    """Oy oxirigacha shu sur'atda qancha bo'ladi. Hali boshlanmagan oyda — None."""
    if fact is None or passed <= 0:
        return None
    return fact / passed * total


def step(value: float | None, table: Sequence[Sequence[float | None]]) -> float:
    """Pog'onali jadval: birinchi «value ≤ chegara» qatorining qiymati; hammasidan katta bo'lsa — oxirgisi."""
    if value is None or not table:
        return 0.0
    v = round(value, 6)
    for top, out in table:
        if top is None or v <= top:
            return float(out or 0)
    return float(table[-1][1] or 0)


def index(plan: float | None, fact: float | None, lower: bool = False) -> float | None:
    """Bajarilish indeksi. ``lower`` — kam bo'lgani yaxshi ko'rsatkich (masalan, lid narxi): reja ÷ fakt."""
    if plan is None or fact is None:
        return None
    return ratio(plan, fact) if lower else ratio(fact, plan)


def kpi_bonus(reward: float, idx: float | None, coefs: Sequence[Sequence[float | None]] = COEFS) -> tuple[float, float]:
    """(koeffitsient, bonus)."""
    if idx is None:
        return 0.0, 0.0
    c = step(idx, coefs)
    return c, reward * idx * c


def sales_bonus(plan: float | None, fact: float, tiers: Sequence[Sequence[float | None]] = TIERS) -> tuple[float | None, float]:
    """(foiz, bonus). Reja qo'yilmagan bo'lsa foiz noma'lum — bonus 0."""
    done = pct(fact, plan, 6)
    if done is None:
        return None, 0.0
    rate = step(done, tiers)
    return rate, fact * rate / 100
