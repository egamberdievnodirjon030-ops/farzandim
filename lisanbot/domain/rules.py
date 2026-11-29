"""Dars, oylik, ko'chirish, freeze va xavf qoidalari — sof funksiyalar (I/O yo'q)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .policy import Policy


# ---------------------------------------------------------------- stavka
def teacher_rate_cents(*, is_first_student: bool, teacher_lessons_done: int, policy: Policy) -> int:
    """O'qituvchi stavkasi.

    first_student (spec): ishga kirgandan beri birinchi berilgan o'quvchi darslari $3, qolgani $4.
    probation (tavsiya): o'qituvchining dastlabki N ta darsi $3, keyin barcha darslar $4.
    """
    if policy.teacher_rate_mode == "probation":
        if teacher_lessons_done < policy.probation_lessons:
            return policy.teacher_rate_first_student_cents
        return policy.teacher_rate_cents
    return policy.teacher_rate_first_student_cents if is_first_student else policy.teacher_rate_cents


# ---------------------------------------------------------------- kechikish
def late_minutes(scheduled_start: datetime, actual_start: datetime) -> int:
    return max(0, int((actual_start - scheduled_start).total_seconds() // 60))


def is_late(scheduled_start: datetime, actual_start: datetime, policy: Policy) -> bool:
    return late_minutes(scheduled_start, actual_start) > policy.late_grace_min


# ---------------------------------------------------------------- no-show
@dataclass(frozen=True)
class NoShowDecision:
    burn_lesson: bool  # dars o'quvchi balansidan yechiladimi
    makeup: bool  # qayta dars belgilanadimi
    teacher_pay_pct: int  # o'qituvchiga stavkaning necha foizi


def student_no_show(free_makeups_used_in_package: int, policy: Policy) -> NoShowDecision:
    """O'quvchi sababsiz kelmadi.

    Spec: o'qituvchiga to'lanmaydi, dars 24 soat ichida qayta belgilanadi. Muammo: kech
    ko'chirish so'rasa dars kuyadi, umuman kelmasa — bepul qayta dars (teskari rag'bat).
    """
    mode = policy.student_no_show_policy
    if mode == "makeup" or (mode == "first_free" and free_makeups_used_in_package == 0):
        return NoShowDecision(burn_lesson=False, makeup=True, teacher_pay_pct=0)
    return NoShowDecision(burn_lesson=True, makeup=False, teacher_pay_pct=policy.no_show_teacher_pay_pct)


# ---------------------------------------------------------------- ko'chirish
@dataclass(frozen=True)
class RescheduleCheck:
    ok: bool
    reason: str  # ok | too_late | limit | past
    burns: bool = False  # kech so'ralsa dars kuyadi


def student_reschedule(now: datetime, lesson_start: datetime, used_in_package: int, policy: Policy) -> RescheduleCheck:
    if lesson_start <= now:
        return RescheduleCheck(False, "past")
    if used_in_package >= policy.student_reschedules_per_package:
        return RescheduleCheck(False, "limit")
    if lesson_start - now < timedelta(hours=policy.student_reschedule_min_hours):
        return RescheduleCheck(False, "too_late", burns=True)
    return RescheduleCheck(True, "ok")


def teacher_reschedule_fine(now: datetime, lesson_start: datetime, policy: Policy) -> int:
    """12 soatdan oldin — jarimasiz (spec). Kechroq — ``teacher_late_cancel_fine_cents``."""
    if lesson_start - now >= timedelta(hours=policy.teacher_reschedule_min_hours):
        return 0
    return policy.teacher_late_cancel_fine_cents


# ---------------------------------------------------------------- freeze
def freeze_allowed(start: date, days: int, past_freeze_starts: list[date], policy: Policy) -> tuple[bool, str]:
    if days < 1 or days > policy.freeze_max_days:
        return False, f"1–{policy.freeze_max_days} kun oralig'ida bo'lishi kerak"
    recent = [d for d in past_freeze_starts if start - d < timedelta(days=365)]
    if len(recent) >= policy.freeze_max_per_year:
        return False, f"oxirgi 12 oyda {policy.freeze_max_per_year} marta freeze ishlatilgan"
    return True, "ok"


# ---------------------------------------------------------------- jadval
@dataclass(frozen=True)
class Slot:
    weekday: int  # 0=Du ... 6=Ya (o'quvchi zonasida)
    at: time


def parse_schedule(spec: str) -> list[Slot]:
    """'Du 19:00, Ch 19:00, Ju 18:30' yoki 'mon 19:00, wed 19:00'."""
    names = {
        "du": 0, "se": 1, "ch": 2, "pa": 3, "ju": 4, "sh": 5, "ya": 6,
        "mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6,
        "пн": 0, "вт": 1, "ср": 2, "чт": 3, "пт": 4, "сб": 5, "вс": 6,
    }
    out: list[Slot] = []
    for part in spec.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        day, hhmm = part.split()
        key = day.lower()[:3] if day.lower()[:3] in names else day.lower()[:2]
        if key not in names:
            raise ValueError(f"Hafta kuni noto'g'ri: {day}")
        h, m = hhmm.split(":")
        out.append(Slot(names[key], time(int(h), int(m))))
    if len({s.weekday for s in out}) != len(out):
        raise ValueError("Bir kunda ikki dars — alohida kiriting")
    return sorted(out, key=lambda s: (s.weekday, s.at))


def schedule_to_str(slots: list[Slot]) -> str:
    names = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
    return ", ".join(f"{names[s.weekday]} {s.at:%H:%M}" for s in slots)


def occurrences(slots: list[Slot], start: date, end: date) -> list[tuple[date, time]]:
    """[start, end] oralig'idagi barcha dars sanalari (o'quvchi zonasida)."""
    out = []
    d = start
    while d <= end:
        for s in slots:
            if s.weekday == d.weekday():
                out.append((d, s.at))
        d += timedelta(days=1)
    return out


def overlaps(a_start: datetime, a_min: int, b_start: datetime, b_min: int) -> bool:
    return a_start < b_start + timedelta(minutes=b_min) and b_start < a_start + timedelta(minutes=a_min)


# ---------------------------------------------------------------- xavf
@dataclass
class RiskInput:
    last_feedback: int | None = None
    consecutive_unexcused_absences: int = 0
    payment_overdue: bool = False
    churn_signal: bool = False  # "to'xtataman / pulni qaytaring"
    teacher_no_shows_30d: int = 0
    reschedules_in_package: int = 0


@dataclass
class Risk:
    level: str  # high | medium | low
    reasons: list[str] = field(default_factory=list)


def compute_risk(r: RiskInput, policy: Policy) -> Risk:
    high, med = [], []
    if r.last_feedback is not None and r.last_feedback <= policy.red_feedback_max:
        high.append(f"feedback {r.last_feedback}")
    if r.consecutive_unexcused_absences >= 2:
        high.append(f"ketma-ket {r.consecutive_unexcused_absences} dars sababsiz qoldirildi")
    if r.payment_overdue:
        high.append("to'lov muddati o'tgan")
    if r.churn_signal:
        high.append("to'xtatish / pul qaytarish so'radi")
    if r.last_feedback == policy.yellow_feedback:
        med.append("feedback 4")
    # FIX: qo'shimcha erta signallar (spec da yo'q)
    if r.teacher_no_shows_30d >= 1:
        med.append("o'qituvchi darsga kelmagan")
    if r.consecutive_unexcused_absences == 1:
        med.append("1 dars sababsiz qoldirildi")
    if r.reschedules_in_package >= policy.student_reschedules_per_package:
        med.append("ko'chirish limiti tugagan")
    if high:
        return Risk("high", high + med)
    if med:
        return Risk("medium", med)
    return Risk("low", [])


def feedback_due(lessons_done: int, policy: Policy) -> bool:
    """3-darsdan keyin, keyin har ``feedback_every_lessons`` darsda."""
    first = policy.feedback_first_after_lessons
    if lessons_done == first:
        return True
    every = policy.feedback_every_lessons
    return bool(every) and lessons_done > first and (lessons_done - first) % every == 0


def feedback_color(score: int, policy: Policy) -> str:
    if score <= policy.red_feedback_max:
        return "red"
    if score == policy.yellow_feedback:
        return "yellow"
    return "green"


# ---------------------------------------------------------------- KPI
def task_points(weight: int, done_at: datetime | None, due_at: datetime | None) -> float:
    """Muddatida — to'liq, kech — yarmi, bajarilmasa — 0 (spec, 17-bo'lim)."""
    if done_at is None:
        return 0.0
    if due_at is None or done_at <= due_at:
        return float(weight)
    return weight / 2


def admin_payout_cents(earned_points: float, possible_points: float, policy: Policy) -> int:
    """Fiks 100 coin vazifalar bo'yicha: payout = 100 × (yig'ilgan / mumkin bo'lgan)."""
    if possible_points <= 0:
        return policy.admin_fixed_cents
    return int(round(policy.admin_fixed_cents * min(1.0, earned_points / possible_points)))


def retention_pct(active_at_start: set[int], active_at_end: set[int]) -> float | None:
    """Retention = oy boshida faol bo'lib, oy oxirida ham faol (yoki freeze) qolganlar ulushi."""
    if not active_at_start:
        return None
    kept = len(active_at_start & active_at_end)
    return round(100 * kept / len(active_at_start), 1)
