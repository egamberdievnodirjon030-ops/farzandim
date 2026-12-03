from datetime import date, datetime, time, timedelta

import pytest

from lisanbot.domain import contacts, pricing, rules
from lisanbot.domain.policy import Policy
from lisanbot.domain.timeutil import (
    business_deadline, local, local_to_utc, parse_shifts, tz_for_state, work_date,
)

P = Policy()
T0 = datetime(2026, 11, 29, 12, 0)


# ------------------------------------------------------------------ narx va chegirma
def ctx(**kw):
    base = dict(paid_months_before=0, months=1, trial_finished_at=T0, locked_at=T0 + timedelta(minutes=30))
    base.update(kw)
    return pricing.DiscountContext(**base)


def test_first_payment_within_hour_gets_10pct():
    d = pricing.choose_discount(ctx(), P)
    assert (d.pct, d.kind) == (10, "first")


def test_first_payment_after_hour_falls_back_to_loyalty_5():
    d = pricing.choose_discount(ctx(locked_at=T0 + timedelta(minutes=61)), P)
    assert (d.pct, d.kind) == (5, "loyalty")


def test_discounts_do_not_stack():
    # 1-to'lov 10% + sodiqlik 5% = 15% emas, 10%
    d = pricing.choose_discount(ctx(), P)
    assert d.pct == 10 and set(d.candidates) == {"first", "loyalty"}


def test_prepay_replaces_loyalty():
    d = pricing.choose_discount(ctx(paid_months_before=8, months=3), P)
    assert (d.pct, d.kind) == (20, "prepay") and "loyalty" not in d.candidates


@pytest.mark.parametrize("paid,expected", [(0, 5), (2, 5), (3, 10), (5, 10), (6, 15), (20, 15)])
def test_loyalty_tiers(paid, expected):
    d = pricing.choose_discount(ctx(paid_months_before=paid, trial_finished_at=None), P)
    assert d.pct == expected


def test_personal_discount_capped():
    d = pricing.choose_discount(ctx(paid_months_before=1, personal_pct=50), P)
    assert d.pct == P.max_discount_pct == 25  # Axmadali: umumiy chegara 25%


def test_referral_adds_on_top_up_to_30():
    d = pricing.choose_discount(ctx(paid_months_before=0, months=3, referral=True), P)
    assert d.pct == 30 and d.kind == "prepay+referral"  # 3 oy 20% + referral 10%
    d = pricing.choose_discount(ctx(paid_months_before=0, months=1, referral=True, trial_finished_at=None), P)
    assert d.pct == 15 and d.kind == "loyalty+referral"  # sodiqlik 5% + referral 10%
    d = pricing.choose_discount(ctx(paid_months_before=0, months=1, referral=True), P)
    assert d.pct == 20 and d.kind == "first+referral"  # 1 soat ichidagi 10% + referral 10%
    d = pricing.choose_discount(ctx(paid_months_before=2, months=1, referral=True), P)
    assert "referral" not in d.kind  # faqat birinchi to'lovda


def test_monthly_amounts_match_spec_table():
    # 16-bo'lim jadvali (chegirmasiz)
    for price, days, total in [(1200, 3, 14400), (1200, 5, 24000), (1600, 4, 25600), (1800, 5, 36000)]:
        assert pricing.package_lessons(days, 1, P) * price == total


def test_quote_with_discount():
    q = pricing.quote(1200, 3, 1, ctx(), P)
    assert (q.lessons, q.list_cents, q.total_cents) == (12, 14400, 12960)


def test_installments_split_lessons_proportionally():
    parts = pricing.split_installments(19200, 9600, 16)
    assert parts == [(9600, 8), (9600, 8)]
    with pytest.raises(ValueError):
        pricing.split_installments(19200, 5000, 16)


def test_uzs_rounding():
    assert pricing.usd_to_uzs(14400, 12845.5, 1000) == 1_850_000


def test_spec_pocket_table():
    # 12-bo'lim: $12, o'qituvchi $4 -> qoldiq $5.00 (komissiyasiz)
    pk = pricing.lesson_pockets(1200, 0, 400, P, method="zelle")
    assert (pk.marketing, pk.system, pk.remainder) == (240, 60, 500)
    pk = pricing.lesson_pockets(1200, 20, 400, P, method="zelle")
    assert pk.remainder == 320
    pk = pricing.lesson_pockets(1600, 0, 400, P, method="zelle")
    assert pk.remainder == 800
    # Stripe komissiyasi qoldiqni kamaytiradi
    assert pricing.lesson_pockets(1200, 20, 400, P, method="stripe").remainder < 320


# ------------------------------------------------------------------ kontaktlar
@pytest.mark.parametrize("text", [
    "mening raqamim +1 (917) 555-12-34", "998901234567 ga yozing", "@johnny_92 ga yozing",
    "t.me/someone", "wa.me/19175551234", "email: a.b@gmail.com", "instagram.com/teacher_x",
])
def test_contacts_detected(text):
    assert contacts.has_strong(contacts.find_contacts(text))


@pytest.mark.parametrize("text", [
    "Dars 18:30 da", "29.11.2026 kuni 19:00", "narx $12, 12 ta dars", "2026-11-29 18:00 dars",
    "Unit 3, page 45, exercise 12", "@lisanacademy kanalimiz",
])
def test_no_false_positives(text):
    assert not contacts.has_strong(contacts.find_contacts(text, ["@lisanacademy"]))


def test_mask():
    text = "yoz +1 917 555 1234 yoki @john_doe"
    hits = contacts.find_contacts(text)
    masked = contacts.mask_contacts(text, hits)
    assert "555" not in masked and "@john_doe" not in masked


def test_churn():
    assert contacts.is_churn_signal("Pulimni qaytaring iltimos")
    assert contacts.is_churn_signal("я хочу возврат")
    assert not contacts.is_churn_signal("rahmat, dars yaxshi")


# ------------------------------------------------------------------ dars qoidalari
def test_no_show_policies():
    assert rules.student_no_show(0, P) == rules.NoShowDecision(False, True, 0)
    assert rules.student_no_show(1, P) == rules.NoShowDecision(True, False, 50)
    spec = Policy(student_no_show_policy="makeup")
    assert rules.student_no_show(5, spec).makeup


def test_reschedule_rules():
    start = T0 + timedelta(hours=7)
    assert rules.student_reschedule(T0, start, 0, P).ok
    assert rules.student_reschedule(T0, T0 + timedelta(hours=5), 0, P).reason == "too_late"
    assert rules.student_reschedule(T0, start, 3, P).reason == "limit"
    assert rules.teacher_reschedule_fine(T0, T0 + timedelta(hours=13), P) == 0
    assert rules.teacher_reschedule_fine(T0, T0 + timedelta(hours=2), P) == 200


def test_lateness():
    assert not rules.is_late(T0, T0 + timedelta(minutes=3), P)
    assert rules.is_late(T0, T0 + timedelta(minutes=4), P)


def test_teacher_rate_modes():
    assert rules.teacher_rate_cents(is_first_student=True, teacher_lessons_done=100, policy=P) == 300
    assert rules.teacher_rate_cents(is_first_student=False, teacher_lessons_done=0, policy=P) == 400
    prob = Policy(teacher_rate_mode="probation")
    assert rules.teacher_rate_cents(is_first_student=True, teacher_lessons_done=30, policy=prob) == 400
    assert rules.teacher_rate_cents(is_first_student=False, teacher_lessons_done=3, policy=prob) == 300


def test_freeze_rules():
    d = date(2026, 12, 1)
    assert rules.freeze_allowed(d, 30, [], P)[0]
    assert not rules.freeze_allowed(d, 31, [], P)[0]
    assert not rules.freeze_allowed(d, 5, [date(2026, 2, 1), date(2026, 5, 1), date(2026, 9, 1)], P)[0]
    assert rules.freeze_allowed(d, 5, [date(2025, 2, 1), date(2026, 5, 1), date(2026, 9, 1)], P)[0]


def test_schedule_parse_and_occurrences():
    slots = rules.parse_schedule("Du 19:00, Ch 19:00, Ju 18:30")
    assert rules.schedule_to_str(slots) == "Du 19:00, Ch 19:00, Ju 18:30"
    occ = rules.occurrences(slots, date(2026, 11, 30), date(2026, 12, 6))  # Du..Ya
    assert [d.weekday() for d, _ in occ] == [0, 2, 4]
    with pytest.raises(ValueError):
        rules.parse_schedule("Xx 19:00")


def test_risk():
    assert rules.compute_risk(rules.RiskInput(last_feedback=3), P).level == "high"
    assert rules.compute_risk(rules.RiskInput(last_feedback=4), P).level == "medium"
    assert rules.compute_risk(rules.RiskInput(consecutive_unexcused_absences=2), P).level == "high"
    assert rules.compute_risk(rules.RiskInput(last_feedback=5), P).level == "low"


def test_feedback_schedule():
    assert [n for n in range(1, 30) if rules.feedback_due(n, P)] == [3, 11, 19, 27]


def test_kpi_points():
    due = T0
    assert rules.task_points(2, T0 - timedelta(minutes=1), due) == 2
    assert rules.task_points(2, T0 + timedelta(minutes=1), due) == 1
    assert rules.task_points(2, None, due) == 0
    assert rules.admin_payout_cents(15, 20, P) == 7500
    assert rules.retention_pct({1, 2, 3, 4}, {1, 2, 3, 9}) == 75.0


# ------------------------------------------------------------------ vaqt
def test_state_tz():
    assert tz_for_state("ny") == "America/New_York"
    assert tz_for_state("AZ") == "America/Phoenix"


def test_dst_shifts_tashkent_time():
    # 19:00 New York: yozda Toshkentda 04:00, qishda 05:00
    summer = local(local_to_utc(date(2026, 7, 1), time(19, 0), "America/New_York"), "Asia/Tashkent")
    winter = local(local_to_utc(date(2026, 12, 1), time(19, 0), "America/New_York"), "Asia/Tashkent")
    assert (summer.hour, winter.hour) == (4, 5)


def test_work_date():
    tz = "Asia/Tashkent"
    # 29-noyabr 17:00 Toshkent = 12:00 UTC
    assert work_date(datetime(2026, 11, 29, 12, 0), tz) == date(2026, 11, 29)
    # 30-noyabr 03:00 Toshkent = 29-noyabr 22:00 UTC -> hali 29-noyabr ish kuni
    assert work_date(datetime(2026, 11, 29, 22, 0), tz) == date(2026, 11, 29)


def test_business_deadline_counts_only_shift_minutes():
    tz = "Asia/Tashkent"
    shifts = parse_shifts("16:00-23:00")
    # 22:55 Toshkent (17:55 UTC) + 15 daqiqa -> 5 daq bugun, 10 daq ertaga 16:00 dan
    start = datetime(2026, 11, 29, 17, 55)
    end = business_deadline(start, 15, shifts, tz)
    assert local(end, tz).strftime("%d %H:%M") == "30 16:10"
    assert business_deadline(start, 15, None, tz) == start + timedelta(minutes=15)
