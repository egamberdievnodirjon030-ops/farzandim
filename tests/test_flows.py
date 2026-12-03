"""Servislar oqimi: lid -> sinov -> to'lov -> jadval -> darslar -> coin -> no-show -> qarz -> freeze -> oylik."""
from __future__ import annotations

import hashlib
import hmac
from datetime import timedelta

from sqlalchemy import func, select

from lisanbot.domain.timeutil import month_key, utcnow
from lisanbot.models import (
    CoinEntry, Course, Lesson, Outbox, Payout, RescheduleRequest, Role, StudentStatus, Task, User,
)
from lisanbot.services import billing, coins, integrations, lessons, payments, people, reports, student_ops
from lisanbot.services.core import get_policy, set_policy_value
from lisanbot.services.tasks import admin_kpi, check_breaches, complete_task, create_task


async def _student(s, sales_id, name="Ali Valiyev", state="NY"):
    course = await s.scalar(select(Course).where(Course.code == "truck"))
    st, inv = await people.create_person(s, Role.STUDENT, name, None, state=state, tz="America/New_York",
                                         course_id=course.id, goal="CDL", phone="+19175550000", sales_id=sales_id)
    st.status = StudentStatus.AGREED  # sinovdan keyin rozi bo'lgan (botga shundan keyin kiradi)
    await people.redeem_invite(s, inv.token, 9000 + st.id, "ali")
    st.consent_at = utcnow()
    return st, course


async def _outbox_texts(s, chat_id=None):
    q = select(Outbox)
    if chat_id:
        q = q.where(Outbox.chat_id == chat_id)
    return [o.text for o in await s.scalars(q)]


async def test_full_sales_to_lessons_flow(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales = await s.get(User, team["sales"])
        teacher = await s.get(User, team["teacher"])
        admin = await s.get(User, team["admin"])
        st, course = await _student(s, sales.id)

        # --- sinov darsi
        trial = await lessons.book_trial(s, ctx, st, teacher, now - timedelta(minutes=2), sales)
        assert isinstance(trial, Lesson) and st.status == StudentStatus.TRIAL
        assert await lessons.start_lesson(s, ctx, trial, now) == "ok"
        assert trial.late_min == 2  # chegaradan oshmagan — jarima yo'q
        t_end = now + timedelta(minutes=55)
        assert await lessons.finish_lesson(s, ctx, trial, t_end) == "ok"
        assert st.status == StudentStatus.TRIAL_DONE and st.trial_finished_at == t_end
        assert any((o.dedup_key or "").startswith(f"sales:{st.id}:now") for o in await s.scalars(select(Outbox)))
        assert any((o.dedup_key or "").startswith(f"sales:{st.id}:f72") for o in await s.scalars(select(Outbox)))
        assert not trial.charged  # sinov uchun to'lanmaydi

        # --- to'lovga o'tkazish (sotuv) va to'lov (o'quvchi, 30 daqiqadan keyin)
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        assert enr.teacher_rate_cents == 300  # o'qituvchining birinchi o'quvchisi
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=t_end + timedelta(minutes=30))
        assert (p.discount_pct, p.discount_kind, p.amount_cents, p.lessons) == (10, "first", 12960, 12)
        await payments.attach_proof(s, ctx, p, "FILE_ID")
        task = await s.scalar(select(Task).where(Task.kind == "payment_confirm"))
        assert task.assignee_id == sales.id  # yangi o'quvchi to'lovini sotuv menejeri qabul qiladi

        # tasdiqlash chegirma muddatidan keyin bo'lsa ham chegirma saqlanadi (locked_at)
        assert await payments.confirm_payment(s, ctx, p, sales, now=t_end + timedelta(hours=3))
        assert not await payments.confirm_payment(s, ctx, p, sales)  # idempotent
        assert st.status == StudentStatus.ACTIVE and p.amount_cents == 12960
        assert not any((o.dedup_key or "").startswith(f"sales:{st.id}:f") and o.sent_at is None
                       for o in await s.scalars(select(Outbox)))  # sotuv eslatmalari bekor
        sales_coin = await s.scalar(select(CoinEntry).where(CoinEntry.user_id == sales.id, CoinEntry.kind == "sales"))
        # Zelle — Axmadali tekshirmaguncha bonus kutilmoqda va tushum hisoblanmaydi
        assert sales_coin.amount_cents == 500 and sales_coin.status == "pending"
        period = month_key(p.confirmed_at, ctx.tz)
        fin = await reports.finance_numbers(s, ctx, period)
        assert fin["gross"] == 0 and fin["held"] == 12960
        owner = await s.get(User, team["owner"])
        await payments.audit_payment(s, ctx, p, owner, False, "chek aniq emas")
        assert sales_coin.status == "pending" and p.audited_at is None
        assert await s.scalar(select(Task).where(Task.kind == "payment_issue", Task.status == "open"))
        await payments.audit_payment(s, ctx, p, owner, True)
        assert sales_coin.status == "confirmed" and p.audited_at is not None
        assert (await reports.finance_numbers(s, ctx, period))["gross"] == 12960
        assert await s.scalar(select(Task).where(Task.kind == "payment_issue", Task.status == "open")) is None
        assert await s.scalar(select(Task).where(Task.kind == "schedule", Task.status == "open"))

        # --- jadval (administrator)
        clash = await lessons.set_schedule(s, ctx, enr, "Du 19:00, Ch 19:00, Ju 19:00", admin, now=now)
        assert clash == [] and enr.status == "active"
        assert await s.scalar(select(Task).where(Task.kind == "schedule", Task.status == "open")) is None
        regular = list(await s.scalars(select(Lesson).where(Lesson.enrollment_id == enr.id).order_by(Lesson.starts_at)))
        assert 5 <= len(regular) <= 7
        assert await billing.balance(s, enr.id) == 12
        times = await billing.upcoming_lesson_times(s, enr, now, 13)
        assert enr.next_due_at == times[12]

        # jadval to'qnashuvi: boshqa o'quvchini shu vaqtga qo'yib bo'lmaydi
        st2, _ = await _student(s, sales.id, "Vali Aliyev")
        enr2 = await payments.create_enrollment(s, ctx, st2, course, 3, teacher, sales)
        assert enr2.teacher_rate_cents == 300 or enr2.teacher_rate_cents == 400
        clash = await lessons.set_schedule(s, ctx, enr2, "Du 19:30, Ch 10:00, Ju 10:00", admin, now=now)
        assert clash and all(x.enrollment_id == enr.id for x in clash)

        # --- 1-dars: 5 daqiqa kechikish -> -1 coin, tugadi -> +3 coin (kutilmoqda)
        l1, l2, l3 = regular[0], regular[1], regular[2]
        assert await lessons.start_lesson(s, ctx, l1, l1.starts_at + timedelta(minutes=5)) == "ok"
        assert await lessons.finish_lesson(s, ctx, l1, l1.starts_at + timedelta(minutes=62)) == "ok"
        assert l1.charged and await billing.balance(s, enr.id) == 11
        conf, pend = await coins.balance(s, teacher.id, month_key(l1.starts_at, ctx.tz))
        assert pend == 300 and conf <= -100
        await lessons.recording_confirmed(s, ctx, l1, "https://zoom/rec", None)
        conf2, pend2 = await coins.balance(s, teacher.id, month_key(l1.starts_at, ctx.tz))
        assert pend2 == 0 and conf2 == conf + 300

        # --- 2-dars: o'quvchi kelmadi (paketda 1-marta) -> bepul qayta dars
        assert await lessons.report_student_no_show(s, ctx, l2, l2.starts_at + timedelta(minutes=5)) == "too_early"
        assert await lessons.report_student_no_show(s, ctx, l2, l2.starts_at + timedelta(minutes=16)) == "ok"
        assert not l2.charged and l2.free_makeup
        req = await s.scalar(select(RescheduleRequest).where(RescheduleRequest.lesson_id == l2.id))
        assert req.side == "noshow"
        new = await lessons.move_lesson(s, ctx, req, l2.starts_at + timedelta(days=1, hours=2), admin,
                                        now=l2.starts_at + timedelta(minutes=30))
        assert isinstance(new, Lesson) and new.kind == "makeup" and req.status == "done"

        # --- 3-dars: yana kelmadi -> dars kuyadi, o'qituvchiga 50%
        assert await lessons.report_student_no_show(s, ctx, l3, l3.starts_at + timedelta(minutes=20)) == "ok"
        assert l3.charged and l3.teacher_pay_cents == 150
        noshow_task = await s.scalar(select(Task).where(Task.kind == "noshow", Task.ref == f"lesson:{l3.id}"))
        await complete_task(s, noshow_task, admin, "qo'ng'iroq qilindi")
        await lessons.on_task_done(s, ctx, noshow_task)
        e = await s.scalar(select(CoinEntry).where(CoinEntry.kind == "no_show_pay", CoinEntry.ref == f"lesson:{l3.id}"))
        assert e.status == "confirmed"
        await s.commit()


async def test_teacher_absent_and_reschedule_fine(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        await payments.confirm_payment(s, ctx, p, admin, now=now)
        await lessons.set_schedule(s, ctx, enr, "Du 07:00, Ch 07:00, Ju 07:00", admin, now=now)
        les = await s.scalar(select(Lesson).where(Lesson.enrollment_id == enr.id).order_by(Lesson.starts_at))
        assert await lessons.report_teacher_absent(s, ctx, les, les.starts_at + timedelta(minutes=5)) == "too_early"
        assert await lessons.report_teacher_absent(s, ctx, les, les.starts_at + timedelta(minutes=11)) == "ok"
        red = await s.scalar(select(Task).where(Task.kind == "teacher_absent"))
        assert red.severity == "red"
        owner_msgs = await _outbox_texts(s, (await s.get(User, team["owner"])).tg_id)
        assert any("darsga kelmadi" in m for m in owner_msgs)  # qizil -> Axmadali ham
        assert await lessons.confirm_teacher_no_show(s, ctx, les, admin) == "ok"
        assert not les.charged and red.status == "done"
        fine = await s.scalar(select(CoinEntry).where(CoinEntry.kind == "no_show_fine"))
        assert fine.amount_cents == -400
        assert await s.scalar(select(Task).where(Task.kind == "makeup", Task.assignee_id == teacher.id))

        # o'qituvchi 12 soatdan kam qolganda ko'chirsa -> jarima
        nxt = list(await s.scalars(select(Lesson).where(Lesson.enrollment_id == enr.id, Lesson.status == "scheduled")
                                   .order_by(Lesson.starts_at)))[0]
        req = await lessons.request_reschedule(s, ctx, nxt, teacher, "teacher", "kasalman",
                                               now=nxt.starts_at - timedelta(hours=2))
        assert req.fine_cents == 200
        res = await lessons.move_lesson(s, ctx, req, nxt.starts_at + timedelta(hours=26), admin,
                                        now=nxt.starts_at - timedelta(hours=1))
        assert isinstance(res, Lesson)
        assert await s.scalar(select(CoinEntry).where(CoinEntry.kind == "cancel_fine")) is not None


async def test_student_reschedule_limits(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        enr = await payments.create_enrollment(s, ctx, st, course, 5, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        await payments.confirm_payment(s, ctx, p, admin, now=now)
        await lessons.set_schedule(s, ctx, enr, "Du 08:00, Se 08:00, Ch 08:00, Pa 08:00, Ju 08:00", admin, now=now)
        ls = list(await s.scalars(select(Lesson).where(Lesson.enrollment_id == enr.id, Lesson.starts_at > now + timedelta(hours=7))
                                  .order_by(Lesson.starts_at)))
        for les in ls[:3]:
            chk = await lessons.student_reschedule_check(s, les)
            assert chk.ok
            await lessons.request_reschedule(s, ctx, les, st, "student", "boshqa kun")
        chk = await lessons.student_reschedule_check(s, ls[3])
        assert chk.reason == "limit"


async def test_overdue_suspension_and_reactivation(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        start = now - timedelta(days=20)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=start)
        await payments.confirm_payment(s, ctx, p, admin, now=start)
        await lessons.set_schedule(s, ctx, enr, "Du 19:00, Ch 19:00, Ju 19:00", admin, now=now)
        # 12 ta darsni o'tilgan deb belgilaymiz (paket tugadi)
        for i in range(12):
            s.add(Lesson(student_id=st.id, teacher_id=teacher.id, enrollment_id=enr.id, kind="regular",
                         starts_at=start + timedelta(days=i, minutes=7), status="done", charged=True))
        await s.flush()
        assert await billing.balance(s, enr.id) == 0
        due = await billing.recompute_due(s, enr, now)
        assert due is not None and due > now

        # 3 kun / 1 kun oldin eslatma
        await payments.payment_due_job(s, ctx, now)
        texts = await _outbox_texts(s, st.tg_id)
        assert any("To'lovga" in x for x in texts)
        # muddat o'tdi -> ogohlantirish, 3 kundan keyin to'xtatish
        await payments.payment_due_job(s, ctx, due + timedelta(hours=1))
        assert enr.status == "active" and enr.next_due_at == due
        await payments.payment_due_job(s, ctx, due + timedelta(days=3, hours=1))
        assert enr.status == "suspended" and st.status == StudentStatus.SUSPENDED
        assert not list(await s.scalars(select(Lesson).where(Lesson.enrollment_id == enr.id,
                                                             Lesson.status == "scheduled",
                                                             Lesson.starts_at > due + timedelta(days=3, hours=1))))
        # to'lov -> qayta faollashadi, sodiqlik chegirmasi 5% (2-oy)
        later = due + timedelta(days=4)
        p2 = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=later)
        assert (p2.discount_kind, p2.discount_pct) == ("loyalty", 5)
        await payments.confirm_payment(s, ctx, p2, admin, now=later)
        assert enr.status == "active" and st.status == StudentStatus.ACTIVE
        renewal = await s.scalar(select(CoinEntry).where(CoinEntry.kind == "renewal"))
        assert renewal.amount_cents == 250 and renewal.user_id == teacher.id


async def test_freeze_cycle(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        await payments.confirm_payment(s, ctx, p, admin, now=now)
        await lessons.set_schedule(s, ctx, enr, "Du 19:00, Ch 19:00, Ju 19:00", admin, now=now)
        due_before = enr.next_due_at
        fz, why = await student_ops.request_freeze(s, ctx, st, enr, 10, "safar", now=now)
        assert fz and why == "ok"
        await student_ops.decide_freeze(s, ctx, fz, admin, True, now=now)
        assert enr.status == "frozen" and st.status == StudentStatus.FROZEN
        assert enr.next_due_at > due_before  # freeze vaqtida to'lov sanasi suriladi
        n = await student_ops.end_freezes(s, ctx, now + timedelta(days=12))
        assert n == 1 and enr.status == "active" and st.status == StudentStatus.ACTIVE
        too_long, why = await student_ops.request_freeze(s, ctx, st, enr, 45, "x", now=now)
        assert too_long is None


async def test_feedback_contacts_and_tickets(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        await payments.confirm_payment(s, ctx, p, admin, now=now)
        les = Lesson(student_id=st.id, teacher_id=teacher.id, enrollment_id=enr.id, starts_at=now - timedelta(hours=2),
                     status="done", charged=True)
        s.add(les)
        await s.flush()
        fb = await student_ops.save_feedback(s, ctx, st, les, 3)
        assert fb and st.risk_level == "high"
        assert await s.scalar(select(Task).where(Task.kind == "feedback", Task.severity == "red"))

        ok, masked = await student_ops.relay_to_teacher(s, ctx, st, "menga +1 917 555 1234 ga yozing")
        assert ok and masked
        assert await s.scalar(select(Task).where(Task.kind == "contact", Task.severity == "red"))

        await set_policy_value(s, "contact_policy", "pass", None)
        ok, masked = await student_ops.relay_to_teacher(s, ctx, st, "@my_handle ga yozing")
        assert ok and not masked  # spec rejimi: xabar o'tadi, lekin qizil xabar baribir

        t = await student_ops.open_or_append_ticket(s, ctx, st, "Pulimni qaytaring, to'xtataman")
        assert await s.scalar(select(Task).where(Task.kind == "churn"))
        assert await s.scalar(select(Task).where(Task.kind == "ticket", Task.ref == f"ticket:{t.id}"))
        await student_ops.answer_ticket(s, ctx, t, admin, "Freeze taklif qilamiz")
        assert t.first_response_at is not None
        assert (await s.scalar(select(Task).where(Task.kind == "ticket"))).status == "done"


async def test_sla_breach_and_kpi(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        admin = await s.get(User, team["admin"])
        t1 = await create_task(s, ctx, title="A vazifa", group="A", kind="x", now=now - timedelta(minutes=30))
        t2 = await create_task(s, ctx, title="B vazifa", group="B", kind="x", now=now - timedelta(minutes=30))
        await create_task(s, ctx, title="C vazifa", group="C", kind="x", now=now)
        await complete_task(s, t1, admin, "ok", now=now - timedelta(minutes=28))  # muddatida
        await complete_task(s, t2, admin, "kech", now=now)  # kech
        n = await check_breaches(s, ctx, now)
        assert n == 0  # yopilganlar buzilish emas, C hali muddatida
        t4 = await create_task(s, ctx, title="A2", group="A", kind="x", now=now - timedelta(minutes=10))
        assert await check_breaches(s, ctx, now) == 1 and t4.breach_notified
        fin_msgs = await _outbox_texts(s, (await s.get(User, team["finance"])).tg_id)
        assert any("SLA buzildi" in m for m in fin_msgs)  # Umida ga
        stats = await admin_kpi(s, ctx, now - timedelta(days=1), now + timedelta(days=1), now=now)
        st = stats[admin.id]
        assert st["earned"] == 2 + 1 and st["missed"] == 1


async def test_payroll_close(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        teacher = await s.get(User, team["teacher"])
        await coins.add_coin(s, ctx, teacher, 400, "lesson", "lesson:1", status="confirmed", when=now)
        await coins.add_coin(s, ctx, teacher, 400, "lesson", "lesson:2", status="pending", when=now)
        await coins.add_coin(s, ctx, teacher, 400, "lesson", "lesson:1", status="confirmed", when=now)  # takror
        period = month_key(now, ctx.tz)
        rows = await reports.close_period(s, ctx, period)
        po_t = next(r for r in rows if r.user_id == teacher.id)
        assert po_t.amount_cents == 400 and po_t.details["pending"] == 400
        po_a = await s.scalar(select(Payout).where(Payout.user_id == team["admin"]))
        assert po_a.amount_cents == 10000  # vazifa bo'lmasa — to'liq fiks
        text = await reports.payroll_text(s, ctx, period)
        assert "Malika Teacher" in text
        dash = await reports.finance_dashboard(s, ctx, period)
        assert "Moliya" in dash
        data = await reports.export_xlsx(s, ctx, period, finance=True)
        assert data[:2] == b"PK"


async def test_daily_plan_and_report(ctx, team):
    from lisanbot.domain.timeutil import work_date

    now = utcnow()
    async with ctx.sessionmaker() as s:
        wd = work_date(now, ctx.tz)
        assert await reports.create_daily_plan(s, ctx, wd, now) == 3
        assert await reports.create_daily_plan(s, ctx, wd, now) == 0  # idempotent
        text = await reports.daily_report(s, ctx, wd)
        assert "0%" in text and "Kunlik hisobot" in text


async def test_stripe_event_confirms(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        enr = await payments.create_enrollment(s, ctx, st, course, 3, teacher, sales)
        p = await payments.create_payment(s, ctx, st, enr, 1, "zelle", st, now=now)
        ev = {"type": "checkout.session.completed",
              "data": {"object": {"payment_status": "paid", "metadata": {"payment_id": str(p.id)}}}}
        assert await payments.handle_stripe_event(s, ctx, ev) == "confirmed"
        assert p.status == "confirmed" and p.confirmed_by_id is None
        ev2 = {"type": "charge.dispute.created", "data": {"object": {"id": "dp_1", "amount": 100}}}
        assert await payments.handle_stripe_event(s, ctx, ev2) == "dispute"


async def test_zoom_webhook(ctx, team):
    now = utcnow()
    secret = "zsecret"
    body = b'{"event":"x"}'
    ts = str(int(now.timestamp()) + 0)
    import time as _t

    ts = str(int(_t.time()))
    sig = "v0=" + hmac.new(secret.encode(), f"v0:{ts}:{body.decode()}".encode(), hashlib.sha256).hexdigest()
    assert integrations.zoom_signature_ok(secret, ts, body, sig)
    assert not integrations.zoom_signature_ok(secret, ts, body, "v0=bad")
    v = integrations.zoom_url_validation(secret, "abc")
    assert v["encryptedToken"] == hmac.new(b"zsecret", b"abc", hashlib.sha256).hexdigest()

    async with ctx.sessionmaker() as s:
        sales, teacher, admin = [await s.get(User, team[k]) for k in ("sales", "teacher", "admin")]
        st, course = await _student(s, sales.id)
        les = Lesson(student_id=st.id, teacher_id=teacher.id, kind="regular", starts_at=now - timedelta(minutes=70),
                     status="done", recording="pending", ended_at=now - timedelta(minutes=10))
        s.add(les)
        await s.flush()
        await coins.add_coin(s, ctx, teacher, 400, "lesson", f"lesson:{les.id}", status="pending")
        joined = {"event": "meeting.participant_joined", "payload": {"object": {
            "id": "1112223333", "host_id": "H1",
            "participant": {"id": "H1", "join_time": (les.starts_at + timedelta(minutes=1)).isoformat() + "Z"}}}}
        assert await integrations.handle_zoom_event(s, ctx, joined) == "teacher_joined"
        rec = {"event": "recording.completed", "payload": {"object": {
            "id": 1112223333, "start_time": (les.starts_at + timedelta(minutes=1)).isoformat() + "Z",
            "share_url": "https://zoom/share", "recording_files": [{"file_type": "MP4"}]}}}
        assert await integrations.handle_zoom_event(s, ctx, rec) == "recording"
        assert les.recording == "confirmed"
        e = await s.scalar(select(CoinEntry).where(CoinEntry.ref == f"lesson:{les.id}"))
        assert e.status == "confirmed"


async def test_vtt_talk_share():
    from lisanbot.services.ai import parse_vtt

    vtt = ("WEBVTT\n\n1\n00:00:00.000 --> 00:00:30.000\nMalika Teacher: Hello, tell me about you\n\n"
           "2\n00:00:30.000 --> 00:01:40.000\nAli Valiyev: I am truck driver in New York\n")
    talk = parse_vtt(vtt)
    assert talk.share("Malika Teacher") == 70.0
    assert "Ali Valiyev: I am truck" in talk.text


async def test_reminders_and_watchdog(ctx, team):
    now = utcnow()
    async with ctx.sessionmaker() as s:
        sales, teacher = await s.get(User, team["sales"]), await s.get(User, team["teacher"])
        st, course = await _student(s, sales.id)
        soon = Lesson(student_id=st.id, teacher_id=teacher.id, kind="trial", starts_at=now + timedelta(minutes=50))
        late = Lesson(student_id=st.id, teacher_id=teacher.id, kind="trial", starts_at=now - timedelta(minutes=12))
        s.add_all([soon, late])
        await s.flush()
        await lessons.send_reminders(s, ctx, now)
        await lessons.send_reminders(s, ctx, now)  # takror yubormaydi
        texts = await _outbox_texts(s, st.tg_id)
        assert sum("1 soatdan keyin" in x or "1 hour" in x for x in texts) == 1
        await lessons.watchdog(s, ctx, now)
        assert await s.scalar(select(Task).where(Task.kind == "not_started", Task.ref == f"lesson:{late.id}"))
        assert await s.scalar(select(func.count(Outbox.id)).where(Outbox.dedup_key.like(f"nostart:{late.id}%"))) == 1


async def test_policy_override_roundtrip(ctx):
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "late_fine_cents", 200, None)
        await s.commit()
    async with ctx.sessionmaker() as s:
        assert (await get_policy(s)).late_fine_cents == 200
        assert (await get_policy(s)).grace_days == 3
