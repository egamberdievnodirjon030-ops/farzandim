"""Narx, paket va chegirma hisobi. Hamma summa SENT da (int) — float yo'q."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from .policy import Policy


@dataclass(frozen=True)
class DiscountContext:
    paid_months_before: int  # shu paytgacha to'langan oylar soni (prepay 3 oy = 3)
    months: int  # hozir necha oyga to'layapti (1/2/3)
    trial_finished_at: datetime | None  # sinov "Tugadi" vaqti (UTC)
    locked_at: datetime  # to'lov boshlangan vaqt (Stripe havola yaratilgan / chek yuborilgan)
    personal_pct: int = 0  # Axmadali bergan shaxsiy chegirma
    referral: bool = False  # o'quvchini boshqa o'quvchi tavsiya qilgan (birinchi to'lovda qo'shimcha chegirma)


@dataclass(frozen=True)
class Discount:
    pct: int
    kind: str  # none | first | loyalty | prepay | personal
    candidates: dict[str, int]


def loyalty_pct(month_index: int, policy: Policy) -> int:
    """month_index: nechanchi oy uchun to'lanyapti (1 dan boshlab)."""
    for lo, hi, pct in policy.loyalty_tiers:
        if month_index >= lo and (hi is None or month_index <= hi):
            return int(pct)
    return 0


def first_payment_deadline(trial_finished_at: datetime | None, policy: Policy) -> datetime | None:
    if trial_finished_at is None:
        return None
    return trial_finished_at + timedelta(minutes=policy.first_payment_window_min)


def choose_discount(ctx: DiscountContext, policy: Policy) -> Discount:
    """Bitta chegirma: nomzodlar ichidan eng kattasi, ``max_discount_pct`` bilan cheklangan.

    Spec da chegirmalar qo'shiladimi-yo'qmi aytilmagan edi (1-to'lov 10% + sodiqlik 5% = 15%?).
    Bu yerda qo'shilmaydi. Prepay qo'llansa sodiqlik o'chadi (spec) — max qoidasi buni
    avtomatik bajaradi.
    """
    c: dict[str, int] = {}
    if ctx.paid_months_before == 0:
        deadline = first_payment_deadline(ctx.trial_finished_at, policy)
        if deadline is not None and ctx.locked_at <= deadline:
            c["first"] = policy.first_payment_discount_pct
    prepay = policy.prepay_discounts.get(str(ctx.months), 0)
    if prepay:
        c["prepay"] = int(prepay)
    else:
        c["loyalty"] = loyalty_pct(ctx.paid_months_before + 1, policy)
    if ctx.personal_pct:
        c["personal"] = int(ctx.personal_pct)
    c = {k: v for k, v in c.items() if v > 0}
    ref = policy.referral_pct if ctx.referral and ctx.paid_months_before == 0 else 0
    if not c and not ref:
        return Discount(0, "none", {})
    kind = max(c, key=lambda k: c[k]) if c else "none"
    best = min(c.get(kind, 0), policy.max_discount_pct)
    if ref:
        # Referral eng katta chegirma ustiga qo'shiladi, umumiy chegara — referral_max_pct (masalan 3 oy 20% + 10% = 30%)
        c["referral"] = ref
        return Discount(min(best + ref, policy.referral_max_pct), (kind + "+referral") if best else "referral", c)
    return Discount(best, kind, c)


def package_lessons(days_per_week: int, months: int, policy: Policy) -> int:
    return days_per_week * policy.weeks_per_package * months


def apply_pct(amount_cents: int, pct: int) -> int:
    """Chegirmani qo'llash; yarim sent o'quvchi foydasiga yaxlitlanadi."""
    return amount_cents - (amount_cents * pct + 99) // 100 if pct else amount_cents


@dataclass(frozen=True)
class Quote:
    lessons: int
    list_cents: int
    discount: Discount
    total_cents: int


def quote(lesson_price_cents: int, days_per_week: int, months: int, ctx: DiscountContext, policy: Policy) -> Quote:
    lessons = package_lessons(days_per_week, months, policy)
    list_cents = lessons * lesson_price_cents
    d = choose_discount(ctx, policy)
    return Quote(lessons, list_cents, d, apply_pct(list_cents, d.pct))


def split_installments(total_cents: int, first_cents: int, lessons: int) -> list[tuple[int, int]]:
    """Ikki qismga bo'lish: [(summa, darslar), ...]. Darslar to'langan ulushga mutanosib.

    Birinchi qism kamida 50% bo'lishi shart (aks holda ValueError).
    """
    if not (total_cents // 2 <= first_cents < total_cents):
        raise ValueError("Birinchi qism umumiy summaning kamida 50% i va undan kam bo'lishi kerak")
    first_lessons = lessons * first_cents // total_cents
    return [(first_cents, first_lessons), (total_cents - first_cents, lessons - first_lessons)]


def usd_to_uzs(cents: int, rate_uzs_per_usd: float, round_to: int = 1000) -> int:
    """So'mdagi summa (CBU kursi), yuqoriga ``round_to`` gacha yaxlitlanadi."""
    raw = cents * rate_uzs_per_usd / 100
    return int(-(-raw // round_to) * round_to)


def stripe_fee_cents(amount_cents: int, policy: Policy) -> int:
    return (amount_cents * policy.stripe_fee_pct_x100 + 9999) // 10000 + policy.stripe_fee_fixed_cents


@dataclass(frozen=True)
class Pockets:
    gross: int
    processing_fee: int
    marketing: int
    system: int
    teacher: int
    remainder: int  # bonuslar, administrator fiksi va foyda shu yerdan


def lesson_pockets(lesson_price_cents: int, discount_pct: int, teacher_rate_cents: int,
                   policy: Policy, method: str = "stripe") -> Pockets:
    """Bitta darsdan cho'ntaklarga taqsimot (12-bo'lim jadvali + Stripe komissiyasi)."""
    gross = apply_pct(lesson_price_cents, discount_pct)
    fee = 0
    if method == "stripe":
        # Stripe ning 30c qat'iy qismi to'lov boshiga olinadi — 12 darslik paketga bo'lamiz
        fee = (gross * policy.stripe_fee_pct_x100 + 9999) // 10000 + policy.stripe_fee_fixed_cents // 12
    marketing = gross * policy.marketing_pct // 100
    system = gross * policy.system_pct // 100
    rem = gross - fee - marketing - system - teacher_rate_cents
    return Pockets(gross, fee, marketing, system, teacher_rate_cents, rem)


def payment_pockets(amount_cents: int, teacher_cost_cents: int, method: str, policy: Policy) -> Pockets:
    """Har bir to'lov tushganda: marketing 20%, tizim 5%, o'qituvchi (darslar soni × stavka)."""
    fee = stripe_fee_cents(amount_cents, policy) if method == "stripe" else 0
    marketing = amount_cents * policy.marketing_pct // 100
    system = amount_cents * policy.system_pct // 100
    rem = amount_cents - fee - marketing - system - teacher_cost_cents
    return Pockets(amount_cents, fee, marketing, system, teacher_cost_cents, rem)


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def coins(cents: int) -> str:
    v = cents / 100
    return f"{v:+g}" if cents else "0"
