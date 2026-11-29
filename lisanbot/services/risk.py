"""Xavf darajasi (9-bo'lim) — har hodisada qayta hisoblanadi."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.rules import RiskInput, compute_risk
from ..domain.timeutil import utcnow
from ..models import Enrollment, Feedback, Lesson, RescheduleRequest, Role, User
from . import billing
from .core import Ctx, get_policy


async def recompute_risk(session: AsyncSession, ctx: Ctx, student: User, now: datetime | None = None) -> str:
    now = now or utcnow()
    policy = await get_policy(session)
    last_fb = await session.scalar(
        select(Feedback.score).where(Feedback.student_id == student.id).order_by(Feedback.created_at.desc()).limit(1)
    )
    recent = list(await session.scalars(
        select(Lesson.status).where(Lesson.student_id == student.id,
                                    Lesson.status.in_(("done", "no_show_student")), Lesson.kind != "trial")
        .order_by(Lesson.starts_at.desc()).limit(5)
    ))
    absences = 0
    for st in recent:
        if st != "no_show_student":
            break
        absences += 1
    enr = await session.scalar(select(Enrollment).where(Enrollment.student_id == student.id,
                                                        Enrollment.status.in_(("active", "suspended"))).limit(1))
    overdue = bool(enr and billing.overdue_days(enr, now) >= 0)
    t_ns = int(await session.scalar(select(func.count(Lesson.id)).where(
        Lesson.student_id == student.id, Lesson.status == "no_show_teacher",
        Lesson.starts_at > now - timedelta(days=30))) or 0)
    resched = 0
    if enr:
        pkg = await billing.package_start(session, enr.id)
        resched = int(await session.scalar(select(func.count(RescheduleRequest.id)).where(
            RescheduleRequest.student_id == student.id, RescheduleRequest.side == "student",
            RescheduleRequest.created_at >= pkg)) or 0)
    churn = bool(student.churn_flag_at and student.churn_flag_at > now - timedelta(days=30))
    risk = compute_risk(RiskInput(last_feedback=last_fb, consecutive_unexcused_absences=absences,
                                  payment_overdue=overdue, churn_signal=churn, teacher_no_shows_30d=t_ns,
                                  reschedules_in_package=resched), policy)
    prev = student.risk_level
    student.risk_level = risk.level
    student.risk_reasons = risk.reasons
    if risk.level == "high" and prev != "high" and student.status in ("active", "frozen", "suspended"):
        from .tasks import create_task

        await create_task(session, ctx, title=f"Xavf yuqori: {student.full_name}", body="; ".join(risk.reasons),
                          group="D", kind="risk", severity="yellow", assignee_role=Role.ADMIN, student_id=student.id,
                          dedup_key=f"risk:{student.id}:{now:%Y%m%d}", now=now)
    return risk.level
