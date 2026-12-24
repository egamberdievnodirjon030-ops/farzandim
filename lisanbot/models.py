"""Baza jadvallari. Hamma vaqtlar UTC (naive), pullar va coinlar SENT da (int)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .domain.timeutil import utcnow


class Role:
    OWNER = "owner"  # Axmadali
    FINANCE = "finance"  # Umida (asosiy menejer)
    SALES = "sales"  # Durdona, Zulfiniso
    ADMIN = "admin"  # Nozima
    TEACHER = "teacher"
    STUDENT = "student"
    DEVELOPER = "developer"  # Nodir
    MARKETING = "marketing"  # targetolog: reklama, lid jadvallari, marketing statistikasi (o'quvchi kontaktlarisiz)
    EXPERT = "expert"  # kurs eksperti (metodist): faqat o'ziga biriktirilgan kurslarning darslari va mashqlari

    STAFF = (OWNER, FINANCE, SALES, ADMIN, DEVELOPER, MARKETING, EXPERT)
    # O'quvchi telefoni/Telegrami ni ko'ra oladiganlar (3-bo'lim)
    CONTACT_VIEWERS = (OWNER, FINANCE, SALES, ADMIN)
    FINANCE_VIEWERS = (OWNER, FINANCE)
    TASK_CREATORS = (OWNER, FINANCE, SALES, ADMIN)


class StudentStatus:
    LEAD = "lead"
    TRIAL = "trial_scheduled"
    TRIAL_DONE = "trial_done"
    AGREED = "agreed"  # sinovdan keyin darslarga rozi bo'ldi — endi botga (ilovaga) qo'shiladi
    ACTIVE = "active"
    FROZEN = "frozen"
    SUSPENDED = "suspended"  # to'lov qilinmagan
    LOST = "lost"
    ENDED = "ended"

    RETAINED = (ACTIVE, FROZEN)
    PIPELINE = (LEAD, TRIAL, TRIAL_DONE, AGREED)  # hali to'lamagan lidlar
    # Botga/ilovaga faqat sinovdan keyin, rozi bo'lgach qo'shiladi; unga qadar o'quvchi faqat o'qituvchida
    CAN_JOIN = (AGREED, ACTIVE, FROZEN, SUSPENDED, ENDED)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    role: Mapped[str] = mapped_column(String(16), index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(40))
    tg_username: Mapped[str | None] = mapped_column(String(64))
    lang: Mapped[str] = mapped_column(String(2), default="uz")
    tz: Mapped[str] = mapped_column(String(64), default="Asia/Tashkent")
    shift: Mapped[str | None] = mapped_column(String(64))  # "16:00-23:00" yoki "04:00-10:00"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)

    # --- o'quvchi
    state: Mapped[str | None] = mapped_column(String(2))
    profession: Mapped[str | None] = mapped_column(String(120))
    goal: Mapped[str | None] = mapped_column(String(200))
    level: Mapped[str | None] = mapped_column(String(32))
    status: Mapped[str | None] = mapped_column(String(20), index=True)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))
    sales_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    personal_discount_pct: Mapped[int] = mapped_column(Integer, default=0)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime)
    trial_finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    risk_level: Mapped[str | None] = mapped_column(String(8))
    risk_reasons: Mapped[list | None] = mapped_column(JSON)
    churn_flag_at: Mapped[datetime | None] = mapped_column(DateTime)
    lost_reason: Mapped[str | None] = mapped_column(String(200))
    source: Mapped[str | None] = mapped_column(String(40))  # lid manbasi (reklama/kanal) — LTV va reklama hisoboti
    referred_by_id: Mapped[int | None] = mapped_column(Integer)  # tavsiya qilgan o'quvchi (referral)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)  # sotuvchi lidni «oldi» (15 daqiqa)
    contacted_at: Mapped[datetime | None] = mapped_column(DateTime)  # birinchi aloqa urinishi (30 daqiqa)
    reached_at: Mapped[datetime | None] = mapped_column(DateTime)  # o'quvchi bilan gaplashildi
    followup_at: Mapped[datetime | None] = mapped_column(DateTime)  # «Qayta murojaat» sanasi
    max_lessons_day: Mapped[int | None] = mapped_column(Integer)  # o'qituvchi: kunlik maksimum dars (Umida)
    legacy_lessons: Mapped[int | None] = mapped_column(Integer, default=0)  # jadvaldan ko'chirilganda: avval o'tilgan darslar
    note: Mapped[str | None] = mapped_column(Text)  # administrator izohi (o'quvchi kartasida)
    extra_perms: Mapped[list | None] = mapped_column(JSON)  # xodim: rahbar rolidan tashqari qo'shib bergan ruxsatlar (services/perms.py)

    # --- o'qituvchi
    courses_text: Mapped[str | None] = mapped_column(String(200))
    experience: Mapped[str | None] = mapped_column(String(200))
    payout_method: Mapped[str | None] = mapped_column(String(200))
    zoom_link: Mapped[str | None] = mapped_column(String(300))
    zoom_meeting_id: Mapped[str | None] = mapped_column(String(32), index=True)
    hired_at: Mapped[datetime | None] = mapped_column(DateTime)
    # xodim profili (services/profile.py): shaxsiy, malaka, dars sozlamalari (yo'nalish, til, ish vaqti), hujjatlar
    profile: Mapped[dict | None] = mapped_column(JSON)

    course: Mapped[Course | None] = relationship(foreign_keys=[course_id], lazy="joined")

    @property
    def is_staff(self) -> bool:
        return self.role in Role.STAFF


class Invite(Base):
    __tablename__ = "invites"
    id: Mapped[int] = mapped_column(primary_key=True)
    token: Mapped[str] = mapped_column(String(32), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)


class Course(Base):
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    price_cents: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Katalog sahifasi: {"uz": {tagline, about, for_whom, outcomes, program}, "ru": …, "en": …, "icon", "c1", "c2",
    # "hidden"} — bo'sh maydonlar standart matndan (catalog_texts) olinadi
    info: Mapped[dict | None] = mapped_column(JSON)


class Enrollment(Base):
    __tablename__ = "enrollments"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    days_per_week: Mapped[int] = mapped_column(Integer)
    schedule: Mapped[str | None] = mapped_column(String(200))  # "Du 19:00, Ch 19:00" (o'quvchi zonasida)
    tz: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending_schedule", index=True)
    teacher_rate_cents: Mapped[int] = mapped_column(Integer, default=400)
    start_date: Mapped[date | None] = mapped_column(Date)
    # Paket modeli: to'langan darslar tugaydigan birinchi (qoplanmagan) dars vaqti
    next_due_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    teacher: Mapped[User | None] = relationship(foreign_keys=[teacher_id], lazy="joined")
    course: Mapped[Course] = relationship(lazy="joined")


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("enrollment_id", "starts_at", name="uq_lesson_slot"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    enrollment_id: Mapped[int | None] = mapped_column(ForeignKey("enrollments.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10), default="regular")  # trial | regular | makeup
    starts_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    duration_min: Mapped[int] = mapped_column(Integer, default=60)
    # scheduled | in_progress | done | no_show_student | no_show_teacher | cancelled
    status: Mapped[str] = mapped_column(String(20), default="scheduled", index=True)
    charged: Mapped[bool] = mapped_column(Boolean, default=False)  # o'quvchi balansidan yechildimi
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    late_min: Mapped[int] = mapped_column(Integer, default=0)
    teacher_joined_at: Mapped[datetime | None] = mapped_column(DateTime)  # Zoom webhook
    rec_shared_at: Mapped[datetime | None] = mapped_column(DateTime)  # yozuv o'quvchiga ochildi (administrator)
    # none | pending | confirmed | missing | verified (admin tasdiqladi) | rejected
    recording: Mapped[str] = mapped_column(String(12), default="none")
    recording_url: Mapped[str | None] = mapped_column(String(500))
    teacher_pay_cents: Mapped[int] = mapped_column(Integer, default=0)
    makeup_of_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id"))
    free_makeup: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    teacher: Mapped[User] = relationship(foreign_keys=[teacher_id], lazy="joined")


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"), index=True)
    months: Mapped[int] = mapped_column(Integer, default=1)
    lessons: Mapped[int] = mapped_column(Integer)
    list_cents: Mapped[int] = mapped_column(Integer)
    discount_pct: Mapped[int] = mapped_column(Integer, default=0)
    discount_kind: Mapped[str] = mapped_column(String(12), default="none")
    amount_cents: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(10))  # stripe | zelle | uzs
    # created | awaiting | confirmed | rejected | expired | failed
    status: Mapped[str] = mapped_column(String(12), default="created", index=True)
    is_first: Mapped[bool] = mapped_column(Boolean, default=False)
    amount_uzs: Mapped[int | None] = mapped_column(BigInteger)
    fx_rate: Mapped[float | None] = mapped_column(Float)
    stripe_session_id: Mapped[str | None] = mapped_column(String(200), unique=True)
    stripe_url: Mapped[str | None] = mapped_column(String(1000))
    proof_file_id: Mapped[str | None] = mapped_column(String(300))
    installment_group: Mapped[str | None] = mapped_column(String(32), index=True)
    installment_no: Mapped[int | None] = mapped_column(Integer)
    installment_due: Mapped[datetime | None] = mapped_column(DateTime)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    received_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    audited_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    audited_at: Mapped[datetime | None] = mapped_column(DateTime)
    audit_note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    locked_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)  # chegirma qotgan vaqt
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")
    enrollment: Mapped[Enrollment] = relationship(lazy="joined")


class CoinEntry(Base):
    """Coin kassa: 1 coin = $1, summa sentda. ``pending`` — yozuv/tekshiruv kutilmoqda."""

    __tablename__ = "coin_entries"
    __table_args__ = (UniqueConstraint("user_id", "kind", "ref", name="uq_coin_ref"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    # lesson | no_show_pay | renewal | result | late_fine | cancel_fine | no_show_fine |
    # sales | admin_kpi | retention | adjustment
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|confirmed|cancelled
    period: Mapped[str] = mapped_column(String(7), index=True)  # 2026-11
    ref: Mapped[str] = mapped_column(String(64))
    note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Payout(Base):
    __tablename__ = "payouts"
    __table_args__ = (UniqueConstraint("user_id", "period", name="uq_payout"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    period: Mapped[str] = mapped_column(String(7))
    amount_cents: Mapped[int] = mapped_column(Integer)
    details: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | approved | paid
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")


class Task(Base):
    """Kunlik reja vazifasi ham, qizil/sariq xabar ham, SLA ham — bitta jadval."""

    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    body: Mapped[str | None] = mapped_column(Text)
    group: Mapped[str] = mapped_column(String(2))  # A | B | C | D | E | X (qo'shimcha)
    kind: Mapped[str] = mapped_column(String(32))
    severity: Mapped[str] = mapped_column(String(8), default="info")  # info | yellow | red
    assignee_role: Mapped[str | None] = mapped_column(String(16))
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    ref: Mapped[str | None] = mapped_column(String(64))
    dedup_key: Mapped[str | None] = mapped_column(String(120), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # open|done|cancelled
    weight: Mapped[int] = mapped_column(Integer, default=1)
    work_date: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    ack_at: Mapped[datetime | None] = mapped_column(DateTime)
    ack_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    done_at: Mapped[datetime | None] = mapped_column(DateTime)
    done_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    comment: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(8), default="auto")  # auto | manual
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    breach_notified: Mapped[bool] = mapped_column(Boolean, default=False)


class Ticket(Base):
    __tablename__ = "tickets"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | answered | closed
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    first_response_at: Mapped[datetime | None] = mapped_column(DateTime)
    first_response_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id"))


class RelayMessage(Base):
    """Bot orqali uzatilgan xabarlar (o'quvchi↔o'qituvchi, o'quvchi↔yordam)."""

    __tablename__ = "relay_messages"
    __table_args__ = (Index("ix_relay_target", "recipient_chat_id", "recipient_message_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(10))  # teacher | ticket
    ticket_id: Mapped[int | None] = mapped_column(ForeignKey("tickets.id"))
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    recipient_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    recipient_chat_id: Mapped[int | None] = mapped_column(BigInteger)
    recipient_message_id: Mapped[int | None] = mapped_column(BigInteger)
    text: Mapped[str] = mapped_column(Text)
    masked: Mapped[bool] = mapped_column(Boolean, default=False)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id"), unique=True)
    score: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Freeze(Base):
    __tablename__ = "freezes"
    id: Mapped[int] = mapped_column(primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(ForeignKey("enrollments.id"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="requested")  # requested|active|ended|rejected
    reason: Mapped[str | None] = mapped_column(String(300))
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RescheduleRequest(Base):
    __tablename__ = "reschedule_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    side: Mapped[str] = mapped_column(String(16))  # student | teacher | noshow | teacher_noshow
    wish: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | done | rejected
    fine_cents: Mapped[int] = mapped_column(Integer, default=0)
    new_lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id"))
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    lesson: Mapped[Lesson] = relationship(foreign_keys=[lesson_id], lazy="joined")


class TrialReview(Base):
    __tablename__ = "trial_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), unique=True)
    status: Mapped[str] = mapped_column(String(14), default="pending")  # pending|done|failed|no_transcript
    student_talk_pct: Mapped[float | None] = mapped_column(Float)
    result: Mapped[dict | None] = mapped_column(JSON)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Outbox(Base):
    """Rejalashtirilgan xabarlar. ``dedup_key`` — bir xil eslatma ikki marta ketmasligi uchun."""

    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger)
    text: Mapped[str] = mapped_column(Text)
    markup: Mapped[dict | None] = mapped_column(JSON)
    send_after: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))
    dedup_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64), index=True)
    entity: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    data: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class StatusChange(Base):
    __tablename__ = "status_changes"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    old: Mapped[str | None] = mapped_column(String(20))
    new: Mapped[str] = mapped_column(String(20))
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class JobRun(Base):
    __tablename__ = "job_runs"
    __table_args__ = (UniqueConstraint("name", "key", name="uq_job_run"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(40))
    key: Mapped[str] = mapped_column(String(40))
    ran_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LoginCode(Base):
    """Kompyuter paneliga kirish: QR kod (botda tasdiqlanadi) yoki /panel havolasi. Bir martalik, qisqa muddatli."""

    __tablename__ = "login_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    secret_hash: Mapped[str] = mapped_column(String(64))  # faqat so'ragan brauzer biladi
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(200))


class WebSession(Base):
    """Panel sessiyasi (cookie). Chiqish yoki xodim o'chirilsa — darhol bekor."""

    __tablename__ = "web_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    secret_hash: Mapped[str] = mapped_column(String(64))
    tg_id: Mapped[int | None] = mapped_column(BigInteger)  # /reinvite dan keyin eski sessiya ishlamaydi
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(200))


class Material(Base):
    """Dars materiali: fayl (Telegram file_id va/yoki diskdagi nusxa), havola yoki matn.

    student_id bo'sh — muallif o'qituvchining hamma joriy o'quvchilari uchun.
    """
    __tablename__ = "materials"
    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(10))  # document | photo | audio | video | voice | link | text
    tg_file_id: Mapped[str | None] = mapped_column(String(255))
    file_path: Mapped[str | None] = mapped_column(String(255))
    file_name: Mapped[str | None] = mapped_column(String(200))
    mime: Mapped[str | None] = mapped_column(String(100))
    size: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(String(1000))
    text: Mapped[str | None] = mapped_column(Text)
    # Ta'lim kutubxonasi (kurslar uchun umumiy fayllar): o'qituvchi-o'quvchi ro'yxatlariga chiqmaydi
    library: Mapped[bool] = mapped_column(Boolean, default=False)
    folder: Mapped[str | None] = mapped_column(String(120))
    public: Mapped[bool] = mapped_column(Boolean, default=False)  # kutubxonada o'quvchilarga ham ko'rinadi
    source: Mapped[str | None] = mapped_column(String(1000))  # tashqi manba (masalan, Exode fayli) — qayta yuklamaslik uchun
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)

    author: Mapped[User] = relationship(foreign_keys=[author_id], lazy="joined")
    student: Mapped[User | None] = relationship(foreign_keys=[student_id], lazy="joined")


class ContentView(Base):
    """Himoyalangan materialni kim, qachon ochgani (yoki skrinshotga urinish): rahbar jurnali uchun.

    in_lesson — o'sha paytda shu odamning platformada darsi bormidi (darsdan tashqari ko'rish — e'tibor uchun)."""
    __tablename__ = "content_views"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id"), index=True)
    lms_lesson_id: Mapped[int | None] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    event: Mapped[str] = mapped_column(String(12), default="view")  # view | shot | print
    in_lesson: Mapped[bool] = mapped_column(Boolean, default=False)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    user: Mapped[User] = relationship(lazy="joined")


class Exercise(Base):
    """Mashq: o'qituvchi materiallar bo'yicha yaratadi. Savollar: choice/short (avtomatik), text/audio/file (qo'lda).

    student_id bo'sh — muallif o'qituvchining hamma joriy o'quvchilari uchun.
    """
    __tablename__ = "exercises"
    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    material_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id"))
    title: Mapped[str] = mapped_column(String(200))
    instructions: Mapped[str | None] = mapped_column(Text)
    questions: Mapped[list] = mapped_column(JSON, default=list)
    max_score: Mapped[int] = mapped_column(Integer, default=0)
    due_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True)  # draft | published | closed
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)

    author: Mapped[User] = relationship(foreign_keys=[author_id], lazy="joined")
    student: Mapped[User | None] = relationship(foreign_keys=[student_id], lazy="joined")
    material: Mapped[Material | None] = relationship(lazy="joined")


class Submission(Base):
    """O'quvchining mashq javobi. Bitta mashqqa bitta topshiriq (qaytarilsa — qayta topshiradi)."""
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("exercise_id", "student_id", name="uq_submission"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    answers: Mapped[dict] = mapped_column(JSON, default=dict)  # {qid: javob | {"file": yo'l, "name", "mime", "size"}}
    auto_score: Mapped[int] = mapped_column(Integer, default=0)
    manual: Mapped[dict] = mapped_column(JSON, default=dict)  # {qid: ball} — o'qituvchi qo'ygan
    score: Mapped[int | None] = mapped_column(Integer)
    max_score: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="submitted", index=True)  # submitted | graded | returned
    comment: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    graded_at: Mapped[datetime | None] = mapped_column(DateTime)
    graded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    exercise: Mapped[Exercise] = relationship(lazy="joined")
    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")


class RoomEvent(Base):
    """Video dars xonasiga kirish/chiqish (davomat va nizolar uchun)."""
    __tablename__ = "room_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # join | leave
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Recording(Base):
    """Ilova ichidagi video dars yozuvi (o'qituvchi brauzerida yoziladi, bo'lak-bo'lak yuklanadi)."""
    __tablename__ = "recordings"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), index=True)
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    rid: Mapped[str] = mapped_column(String(32), unique=True)
    path: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str | None] = mapped_column(String(60))
    size: Mapped[int] = mapped_column(Integer, default=0)
    duration_s: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # local — serverda | archive — Storage Box'da | gone — saqlash muddati tugab o'chirilgan
    storage: Mapped[str] = mapped_column(String(8), default="local")
    removed_at: Mapped[datetime | None] = mapped_column(DateTime)


class ContactAttempt(Base):
    """Sotuvchining lid bilan aloqa urinishlari (yozilmaguncha lidni yopib bo'lmaydi)."""
    __tablename__ = "contact_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    outcome: Mapped[str] = mapped_column(String(12))  # reached | no_answer | later | refused
    note: Mapped[str | None] = mapped_column(Text)
    followup_at: Mapped[datetime | None] = mapped_column(DateTime)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Availability(Base):
    """O'qituvchining haftalik bo'sh vaqti (o'z smenasi ichida); administrator tasdiqlaydi."""
    __tablename__ = "availability"
    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    weekday: Mapped[int] = mapped_column(Integer)  # 0 = dushanba
    start: Mapped[str] = mapped_column(String(5))  # "16:00" (Toshkent)
    end: Mapped[str] = mapped_column(String(5))
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | approved | rejected
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AdSpend(Base):
    """Reklama xarajati (oy va manba bo'yicha) — reklama hisoboti va LTV uchun."""
    __tablename__ = "ad_spend"
    id: Mapped[int] = mapped_column(primary_key=True)
    period: Mapped[str] = mapped_column(String(7), index=True)  # YYYY-MM
    source: Mapped[str] = mapped_column(String(40))
    amount_cents: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(String(200))
    # Meta reklama kabinetidan avtomatik yozilgan qator: "meta:act_123:Instagram" (qo'lda o'chirilmaydi, har soatda yangilanadi)
    auto_key: Mapped[str | None] = mapped_column(String(80), index=True)
    day: Mapped[str | None] = mapped_column(String(10))  # YYYY-MM-DD — kunlik jadval uchun (eski yozuvlarda bo'sh)
    part: Mapped[str | None] = mapped_column(String(10))  # byudjet qismi: aware | value | sales | resale
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class MetaAdAccount(Base):
    """Meta reklama hisobi (Ads Manager): balans, umumiy xarajat, kampaniyalar byudjeti — har soatda yangilanadi."""
    __tablename__ = "meta_ad_accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), unique=True)  # act_123...
    name: Mapped[str | None] = mapped_column(String(200))
    currency: Mapped[str | None] = mapped_column(String(8))
    timezone: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[int | None] = mapped_column(Integer)  # 1 faol, 2 o'chirilgan, 3 qarzdor ...
    disable_reason: Mapped[int | None] = mapped_column(Integer)
    is_prepay: Mapped[bool | None] = mapped_column(Boolean)
    # pul — hisob valyutasida, sent (×100) ko'rinishida
    amount_spent: Mapped[int | None] = mapped_column(BigInteger)  # umumiy sarflangan (limitga nisbatan)
    balance_due: Mapped[int | None] = mapped_column(BigInteger)  # to'lanishi kerak bo'lgan summa (Meta «balance»)
    spend_cap: Mapped[int | None] = mapped_column(BigInteger)  # hisob limiti (0 — yo'q)
    available: Mapped[int | None] = mapped_column(BigInteger)  # oldindan to'langan qoldiq (prepaid balans)
    funding_text: Mapped[str | None] = mapped_column(String(200))  # «Available balance ($120.00 USD)» yoki karta
    campaigns: Mapped[list | None] = mapped_column(JSON)  # [{id, name, status, objective, daily, lifetime, ...}]
    synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    insights_from: Mapped[str | None] = mapped_column(String(10))  # qaysi kundan beri statistika bor
    error: Mapped[str | None] = mapped_column(String(400))
    error_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class MetaAdDay(Base):
    """Bitta reklamaning bitta kundagi natijasi (platforma kesimida): xarajat, ko'rish, bosish, lid, yozishma."""
    __tablename__ = "meta_ad_days"
    __table_args__ = (UniqueConstraint("account_id", "day", "ad_id", "platform", name="uq_meta_ad_day"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), index=True)
    day: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD (hisob vaqt zonasida)
    platform: Mapped[str] = mapped_column(String(20), default="")  # instagram | facebook | messenger | ...
    campaign_id: Mapped[str | None] = mapped_column(String(32), index=True)
    campaign: Mapped[str | None] = mapped_column(String(200))
    adset_id: Mapped[str | None] = mapped_column(String(32))
    adset: Mapped[str | None] = mapped_column(String(200))
    ad_id: Mapped[str] = mapped_column(String(32), default="")
    ad: Mapped[str | None] = mapped_column(String(200))
    spend: Mapped[int] = mapped_column(BigInteger, default=0)  # sent (hisob valyutasida)
    impressions: Mapped[int] = mapped_column(Integer, default=0)
    clicks: Mapped[int] = mapped_column(Integer, default=0)
    link_clicks: Mapped[int] = mapped_column(Integer, default=0)
    leads: Mapped[int] = mapped_column(Integer, default=0)  # Meta hisoblagan lidlar (forma + sayt)
    messages: Mapped[int] = mapped_column(Integer, default=0)  # boshlangan yozishmalar
    actions: Mapped[dict | None] = mapped_column(JSON)  # boshqa harakatlar: {action_type: soni}


class MetaBalanceLog(Base):
    """Balans tarixi: o'zgargan har safar bitta qator — to'ldirishlarni ko'rsatish uchun."""
    __tablename__ = "meta_balance_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(String(32), index=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    available: Mapped[int | None] = mapped_column(BigInteger)
    amount_spent: Mapped[int | None] = mapped_column(BigInteger)
    balance_due: Mapped[int | None] = mapped_column(BigInteger)


class TextOverride(Base):
    """Bot/ilova xabar matnini tahrirlash: Umida yozadi, Axmadali tasdiqlaydi (narx matnlarini faqat Axmadali)."""
    __tablename__ = "text_overrides"
    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(64), index=True)
    lang: Mapped[str] = mapped_column(String(2))
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending | active | rejected | old
    edited_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class WinbackMessage(Base):
    """Yo'qotilgan o'quvchilarga oyiga bitta foydali xabar (6 oy): administrator yozadi, Umida tasdiqlaydi."""
    __tablename__ = "winback_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    month_no: Mapped[int] = mapped_column(Integer, unique=True)  # 1..6 — yo'qotilganidan keyin nechanchi oy
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | approved
    prepared_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    approved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TrialStep(Base):
    """Sinov darsi 8 qadamli shablonida o'qituvchi «Bajarildi» deb belgilagan qadamlar."""
    __tablename__ = "trial_steps"
    __table_args__ = (UniqueConstraint("lesson_id", "step", name="uq_trial_step"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), index=True)
    step: Mapped[int] = mapped_column(Integer)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    done_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Complaint(Base):
    """Shikoyat — faqat Axmadali va Umida ko'radi."""
    __tablename__ = "complaints"
    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | resolved
    note: Mapped[str | None] = mapped_column(Text)
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)

    student: Mapped[User] = relationship(foreign_keys=[student_id], lazy="joined")


class RoomChat(Base):
    """Video dars chatidagi xabarlar (yozishmalar jurnali — Axmadali va Umida ko'radi)."""
    __tablename__ = "room_chat"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text, default="")
    file: Mapped[dict | None] = mapped_column(JSON)
    masked: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PhoneCall(Base):
    """IP telefoniya qo'ng'iroqlari (RingCentral, Quo, Twilio) — raqam bo'yicha lid/o'quvchiga bog'lanadi."""
    __tablename__ = "phone_calls"
    id: Mapped[int] = mapped_column(primary_key=True)
    quo_id: Mapped[str] = mapped_column(String(64), unique=True)  # qo'ng'iroq ID si: Quo — AC..., rc:..., tw:...
    direction: Mapped[str] = mapped_column(String(10), default="outgoing")  # incoming | outgoing
    status: Mapped[str] = mapped_column(String(20), default="completed")  # completed | missed | no-answer | ...
    our_number: Mapped[str | None] = mapped_column(String(40))
    client_number: Mapped[str | None] = mapped_column(String(40), index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)  # Quo foydalanuvchisiga mos xodim
    quo_user_id: Mapped[str | None] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    duration_s: Mapped[int] = mapped_column(Integer, default=0)
    recording_url: Mapped[str | None] = mapped_column(String(1000))
    summary: Mapped[str | None] = mapped_column(Text)
    transcript: Mapped[str | None] = mapped_column(Text)
    lead_id: Mapped[int | None] = mapped_column(Integer)  # voronkadagi lid (crm_leads.id) — qo'ng'iroq kartaga yozilganda
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CallReview(Base):
    """Qo'ng'iroq suhbatining AI tahlili (services/callai.py): matn, o'lchovlar va baho."""
    __tablename__ = "call_reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    call_id: Mapped[int] = mapped_column(ForeignKey("phone_calls.id"), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="queued", index=True)  # queued | done | failed | skipped
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    error: Mapped[str | None] = mapped_column(String(300))
    lines: Mapped[list | None] = mapped_column(JSON)  # suhbat matni: [{"s": "A", "t": 12.4, "e": 15.0, "x": "..."}]
    metrics: Mapped[dict | None] = mapped_column(JSON)  # yozuvdan o'lchangani: kim qancha gapirgan, savollar, aniqlik
    result: Mapped[dict | None] = mapped_column(JSON)  # tahlil (callai.SCHEMA ko'rinishida): Claude yoki callscore
    score: Mapped[float | None] = mapped_column(Float)  # umumiy ball, 0–100
    human: Mapped[float | None] = mapped_column(Float)  # rahbar qo'ygan ball — baholash shundan o'rganadi (callscore.fit)
    human_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    audio_s: Mapped[int] = mapped_column(Integer, default=0)  # matnga aylantirilgan soniyalar (oylik limit uchun)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime)


class LeadFeed(Base):
    """Lidlar jadvali havolasi (targetolog bergan Google Sheets yoki CSV) — vaqti-vaqti bilan o'qiladi."""
    __tablename__ = "lead_feeds"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(String(1000))
    source: Mapped[str] = mapped_column(String(40), default="Instagram")  # lidning manbasi (User.source)
    mapping: Mapped[dict | None] = mapped_column(JSON)  # qo'lda tanlangan ustunlar: {"phone": "Telefon", ...}
    columns: Mapped[list | None] = mapped_column(JSON)  # jadvaldagi ustun nomlari (oxirgi o'qishda)
    # Google jadvalning varaqlari (hammasi o'qiladi): [{"title", "rows", "first_seen", "ok", "columns"}]
    tabs: Mapped[list | None] = mapped_column(JSON)
    import_existing: Mapped[bool] = mapped_column(Boolean, default=False)  # birinchi o'qishda eski qatorlar ham lid
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(String(300))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LeadRow(Base):
    """Jadvaldagi bitta anketa (qator). Statistika shu yerdan: kampaniya, reklama, forma, sana."""
    __tablename__ = "lead_rows"
    __table_args__ = (UniqueConstraint("feed_id", "key", name="uq_lead_row"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    feed_id: Mapped[int] = mapped_column(ForeignKey("lead_feeds.id"), index=True)
    key: Mapped[str] = mapped_column(String(64))
    # new — yangi lid yaratildi | duplicate — bu raqam bazada bor | history — ulashdan oldingi eski qator
    # no_phone — telefon yo'q (lid yaratilmadi)
    state: Mapped[str] = mapped_column(String(12), default="new")
    name: Mapped[str | None] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(40))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    campaign: Mapped[str | None] = mapped_column(String(200))
    adset: Mapped[str | None] = mapped_column(String(200))
    ad: Mapped[str | None] = mapped_column(String(200))
    form: Mapped[str | None] = mapped_column(String(200))
    platform: Mapped[str | None] = mapped_column(String(20))
    answers: Mapped[dict | None] = mapped_column(JSON)  # anketadagi boshqa savollar va javoblar
    student_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AdLink(Base):
    """Reklama havolasi: Instagram/Facebook reklamasidagi tugma → /go/<code> → Telegram bot (anketa botda)."""
    __tablename__ = "ad_links"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(40), default="Instagram")  # lid manbasi (User.source)
    campaign: Mapped[str | None] = mapped_column(String(200))
    adset: Mapped[str | None] = mapped_column(String(200))
    ad: Mapped[str | None] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TrialForm(Base):
    """Botdagi sinov anketasi: til → raqam → kurs → daraja → shtat → vaqt (o'quvchi o'zi yoziladi)."""
    __tablename__ = "trial_forms"
    id: Mapped[int] = mapped_column(primary_key=True)
    tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    visit_id: Mapped[int | None] = mapped_column(Integer)  # reklamadan kelgan bo'lsa — BotVisit
    lang: Mapped[str] = mapped_column(String(2), default="uz")
    # lang | contact | course | level | state | state_text | slots | situation | done | manager
    step: Mapped[str] = mapped_column(String(12), default="lang", index=True)
    course: Mapped[str | None] = mapped_column(String(16))
    level: Mapped[str | None] = mapped_column(String(16))
    state: Mapped[str | None] = mapped_column(String(40))  # shtat kodi yoki tugma guruhi (east/central/…)
    tz: Mapped[str | None] = mapped_column(String(64))
    situation: Mapped[str | None] = mapped_column(Text)  # «ingliz tili qaysi vaziyatda kerak»
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lessons.id"), index=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    manager_reason: Mapped[str | None] = mapped_column(String(40))  # other_time | no_slot | other_state | teacher_no
    booked_at: Mapped[datetime | None] = mapped_column(DateTime)
    teacher_ack_at: Mapped[datetime | None] = mapped_column(DateTime)
    teacher_no_at: Mapped[datetime | None] = mapped_column(DateTime)
    teacher_nudged_at: Mapped[datetime | None] = mapped_column(DateTime)
    rem24_at: Mapped[datetime | None] = mapped_column(DateTime)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)  # «Ha, kelaman»
    rem24_task_at: Mapped[datetime | None] = mapped_column(DateTime)
    rem1_at: Mapped[datetime | None] = mapped_column(DateTime)
    stalled_at: Mapped[datetime | None] = mapped_column(DateTime)  # anketani tugatmadi — sotuvga vazifa ketdi
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class BotVisit(Base):
    """Reklamadan botga kelgan bitta odam: bosdi → botga kirdi → raqam berdi → anketani to'ldirdi."""
    __tablename__ = "bot_visits"
    id: Mapped[int] = mapped_column(primary_key=True)
    link_id: Mapped[int | None] = mapped_column(ForeignKey("ad_links.id"), index=True)
    token: Mapped[str | None] = mapped_column(String(16), unique=True)  # /go orqali bosilganda: start=g_<token>
    # click — havola bosildi | start — botga kirdi | contact — raqam berdi (lid) | done — anketa to'ldirildi
    # dup — raqami bazada bor edi (takror) | staff — xodim raqami
    state: Mapped[str] = mapped_column(String(10), default="click", index=True)
    source: Mapped[str | None] = mapped_column(String(40))
    campaign: Mapped[str | None] = mapped_column(String(200))
    adset: Mapped[str | None] = mapped_column(String(200))
    ad: Mapped[str | None] = mapped_column(String(200))
    platform: Mapped[str | None] = mapped_column(String(20))  # ig | fb | msg | an (Meta {{site_source_name}})
    tg_id: Mapped[int | None] = mapped_column(BigInteger, index=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    answers: Mapped[dict | None] = mapped_column(JSON)
    clicked_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    contact_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime)  # sotuvga vazifa ketdi
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime)  # raqam bermaganga bitta eslatma
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ================================================================== CRM (o'zimizning voronka — amoCRM o'rniga)
class CrmPipeline(Base):
    """Voronka: «Call-Center (UZB)», «Call-Center (RUSS)», «O'qiyotgan o'quvchilar», «O'qituvchilar»."""
    __tablename__ = "crm_pipelines"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    sort: Mapped[int] = mapped_column(Integer, default=0)
    is_main: Mapped[bool] = mapped_column(Boolean, default=False)
    lang: Mapped[str | None] = mapped_column(String(2))  # ru — rus tilidagi lidlar shu voronkaga tushadi
    # maxsus voronka: students (o'qiyotgan o'quvchilar) | teachers (o'qituvchi nomzodlari); None — sotuv voronkasi
    code: Mapped[str | None] = mapped_column(String(24))
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CrmStage(Base):
    """Voronka bosqichi. kind: unsorted (saralanmagan murojaatlar) | open | won | lost."""
    __tablename__ = "crm_stages"
    id: Mapped[int] = mapped_column(primary_key=True)
    pipeline_id: Mapped[int] = mapped_column(ForeignKey("crm_pipelines.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    color: Mapped[str] = mapped_column(String(16), default="#99ccff")
    sort: Mapped[int] = mapped_column(Integer, default=0)
    kind: Mapped[str] = mapped_column(String(10), default="open")
    code: Mapped[str | None] = mapped_column(String(24))  # instagram | telegram | new | trial_set | ... (avtomatika uchun)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)


class CrmField(Base):
    """Lid kartasidagi maydon. type: text | textarea | number | select | multiselect | date | datetime | url |
    checkbox | staff (xodim: role bo'yicha). options: [{"id": 1, "value": "Instagram"}]. required: [stage_id, ...]."""
    __tablename__ = "crm_fields"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(32), unique=True)  # hisobot/avtomatika ishlatadigan maydonlar
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str] = mapped_column(String(16), default="text")
    section: Mapped[str] = mapped_column(String(60), default="Asosiy")
    sort: Mapped[int] = mapped_column(Integer, default=0)
    options: Mapped[list | None] = mapped_column(JSON)
    role: Mapped[str | None] = mapped_column(String(16))  # staff turi uchun: teacher | sales ...
    required: Mapped[list | None] = mapped_column(JSON)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)


class CrmContact(Base):
    __tablename__ = "crm_contacts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    phones: Mapped[list | None] = mapped_column(JSON)
    phone_tail: Mapped[str | None] = mapped_column(String(12), index=True)  # birinchi raqamning oxirgi 9 raqami
    email: Mapped[str | None] = mapped_column(String(200))
    telegram: Mapped[str | None] = mapped_column(String(64))  # @username
    tg_id: Mapped[int | None] = mapped_column(BigInteger, index=True)  # Telegram chat (biznes akkaunt / bot)
    ig_id: Mapped[str | None] = mapped_column(String(64), index=True)  # Instagram / Messenger foydalanuvchisi
    instagram: Mapped[str | None] = mapped_column(String(64))  # Instagram username (@ siz)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)  # platformadagi o'quvchi
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    # «Shaxsiy chat»: Telegram/Instagram akkauntga yozgan, lekin mijoz emas (tanish, hamkasb) — xabarlari CRM'ga olinmaydi
    ignored: Mapped[bool | None] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CrmLead(Base):
    __tablename__ = "crm_leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default="")
    pipeline_id: Mapped[int] = mapped_column(ForeignKey("crm_pipelines.id"), index=True)
    stage_id: Mapped[int] = mapped_column(ForeignKey("crm_stages.id"), index=True)
    price: Mapped[int] = mapped_column(Integer, default=0)  # byudjet, $
    responsible_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    contact_id: Mapped[int | None] = mapped_column(ForeignKey("crm_contacts.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)  # platformadagi o'quvchi/lid
    fields: Mapped[dict | None] = mapped_column(JSON)  # {"<field_id>": qiymat}
    channel: Mapped[str | None] = mapped_column(String(16))  # bot | sheet | form | tg | ig | fb | call | manual
    utm: Mapped[dict | None] = mapped_column(JSON)  # reklama: utm_*, kampaniya, forma
    platform_status: Mapped[str | None] = mapped_column(String(20))  # platformadagi holat (oxirgi ko'rilgan)
    unread: Mapped[int] = mapped_column(Integer, default=0)
    last_msg_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    stage_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class CrmNote(Base):
    """Izoh va tarix. kind: note | system | stage | call_in | call_out."""
    __tablename__ = "crm_notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("crm_leads.id"), index=True)
    kind: Mapped[str] = mapped_column(String(12), default="note")
    text: Mapped[str] = mapped_column(Text, default="")
    meta: Mapped[dict | None] = mapped_column(JSON)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class CrmTask(Base):
    __tablename__ = "crm_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("crm_leads.id"), index=True)
    type: Mapped[str] = mapped_column(String(12), default="follow")  # follow | call | meeting | trial | other
    text: Mapped[str] = mapped_column(Text, default="")
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    responsible_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    done_at: Mapped[datetime | None] = mapped_column(DateTime)
    result: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CrmMessage(Base):
    """Chat xabari (Telegram biznes akkaunt, Instagram, Messenger): mijoz yozdi (in) yoki biz javob berdik (out)."""
    __tablename__ = "crm_messages"
    __table_args__ = (Index("ix_crm_msg_ext", "channel", "ext_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("crm_leads.id"), index=True)
    channel: Mapped[str] = mapped_column(String(8))  # tg | ig | fb
    direction: Mapped[str] = mapped_column(String(3), default="in")  # in | out
    text: Mapped[str] = mapped_column(Text, default="")
    chat_id: Mapped[str | None] = mapped_column(String(64))  # Telegram chat / Instagram foydalanuvchi ID si
    conn_id: Mapped[str | None] = mapped_column(String(80))  # Telegram business_connection_id
    ext_id: Mapped[str | None] = mapped_column(String(120))  # xabar ID si (takror kelmasin)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(8), default="ok")  # ok | failed
    error: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


# ================================================================== Ta'lim: kurslar (darslik), amaliyot, tekshiruv
class LmsCourse(Base):
    """Darslik kursi: modul → dars → bloklar + amaliyot. Kim ko'radi: platform_course_id (yo'nalish) o'quvchilari
    (auto_access) va qo'lda qo'shilganlar (LmsMember)."""
    __tablename__ = "lms_courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    short: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)  # tozalangan HTML
    level: Mapped[str | None] = mapped_column(String(40))
    color: Mapped[str] = mapped_column(String(9), default="#2563eb")
    platform_course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))
    auto_access: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True)  # draft | published | archived
    free_navigation: Mapped[bool] = mapped_column(Boolean, default=False)  # False — darslar ketma-ket ochiladi
    protect_copy: Mapped[bool] = mapped_column(Boolean, default=False)
    gamification: Mapped[bool] = mapped_column(Boolean, default=True)
    stars_per_lesson: Mapped[int] = mapped_column(Integer, default=10)
    stars_per_point: Mapped[int] = mapped_column(Integer, default=1)
    certificate_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    certificate_min_score: Mapped[int] = mapped_column(Integer, default=0)
    chat_url: Mapped[str | None] = mapped_column(String(300))  # kurs Telegram guruhi
    position: Mapped[int] = mapped_column(Integer, default=0)
    author_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    source: Mapped[str | None] = mapped_column(String(80))  # "exode:<id>" — tashqi platformadan ko'chirilgan kurs
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsGroup(Base):
    """Kurs guruhi: kurator (o'qituvchi) faqat o'z guruhi ishlarini tekshiradi."""
    __tablename__ = "lms_groups"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    curator_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    chat_url: Mapped[str | None] = mapped_column(String(300))
    access_days: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsExpert(Base):
    """Kurs eksperti qaysi kursga biriktirilgan: o'sha kursning modul, dars, blok va amaliyotlarini yaratadi va
    tahrirlaydi (kurs sozlamalari, o'quvchilar va o'chirish — rahbariyatda)."""
    __tablename__ = "lms_experts"
    __table_args__ = (UniqueConstraint("course_id", "user_id", name="uq_lms_expert"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsMember(Base):
    """Kursga yozilgan o'quvchi. source: admin (qo'lda) | auto (yo'nalish bo'yicha, birinchi ochganda)."""
    __tablename__ = "lms_members"
    __table_args__ = (UniqueConstraint("course_id", "user_id", name="uq_lms_member"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("lms_groups.id", ondelete="SET NULL"), index=True)
    access_until: Mapped[datetime | None] = mapped_column(DateTime)
    source: Mapped[str] = mapped_column(String(8), default="admin")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsModule(Base):
    __tablename__ = "lms_modules"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="published")  # draft | published


class LmsLesson(Base):
    """Dars: bloklar (nazariya) + amaliyot sozlamalari (p_*). Amaliyot topshiriqlari — LmsTask."""
    __tablename__ = "lms_lessons"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("lms_modules.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | published
    pinned: Mapped[list | None] = mapped_column(JSON)  # biriktirilgan fayllar (Material id)
    p_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    p_mode: Mapped[str] = mapped_column(String(10), default="learning")  # learning | test | exam
    p_description: Mapped[str | None] = mapped_column(Text)
    p_pass: Mapped[int | None] = mapped_column(Integer)  # o'tish bali, %
    p_attempts: Mapped[int | None] = mapped_column(Integer)
    p_time_min: Mapped[int | None] = mapped_column(Integer)
    p_deadline_days: Mapped[int | None] = mapped_column(Integer)
    p_display: Mapped[str] = mapped_column(String(10), default="list")  # list | sequential
    p_shuffle_tasks: Mapped[bool] = mapped_column(Boolean, default=False)
    p_shuffle_options: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsBlock(Base):
    """Dars bloki: text | image | video | audio | files | message | quiz | checklist | poll | button | divider | embed | code."""
    __tablename__ = "lms_blocks"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lms_lessons.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(12))
    position: Mapped[int] = mapped_column(Integer, default=0)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsTask(Base):
    """Amaliyot topshirig'i (9 tur). lesson_id bo'sh va in_bank — topshiriqlar bazasida."""
    __tablename__ = "lms_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int | None] = mapped_column(ForeignKey("lms_lessons.id", ondelete="CASCADE"), index=True)
    in_bank: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    variant: Mapped[int] = mapped_column(Integer, default=1)
    type: Mapped[str] = mapped_column(String(12))
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    points: Mapped[float] = mapped_column(Float, default=1.0)
    explanation: Mapped[str | None] = mapped_column(Text)
    media_id: Mapped[int | None] = mapped_column(ForeignKey("materials.id"))
    tags: Mapped[str | None] = mapped_column(String(300))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsAttempt(Base):
    """Amaliyot urinishi. status: in_progress | review (qo'lda tekshiruv kutilmoqda) | done."""
    __tablename__ = "lms_attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lms_lessons.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    variant: Mapped[int] = mapped_column(Integer, default=1)
    mode: Mapped[str] = mapped_column(String(10), default="learning")
    status: Mapped[str] = mapped_column(String(12), default="in_progress", index=True)
    task_ids: Mapped[list] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    max_score: Mapped[float] = mapped_column(Float, default=0.0)
    percent: Mapped[float] = mapped_column(Float, default=0.0)
    passed: Mapped[bool | None] = mapped_column(Boolean)


class LmsAnswer(Base):
    __tablename__ = "lms_answers"
    __table_args__ = (UniqueConstraint("attempt_id", "task_id", name="uq_lms_answer"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("lms_attempts.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    answer: Mapped[dict] = mapped_column(JSON, default=dict)
    file_path: Mapped[str | None] = mapped_column(String(255))  # ovozli/yozma javob fayli (MATERIALS_DIR ichida)
    file_name: Mapped[str | None] = mapped_column(String(200))
    mime: Mapped[str | None] = mapped_column(String(100))
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_score: Mapped[float] = mapped_column(Float, default=0.0)
    manual_score: Mapped[float | None] = mapped_column(Float)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    comment: Mapped[str | None] = mapped_column(Text)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsProgress(Base):
    """O'quvchining darsdagi holati + darsga baho (👍/👎)."""
    __tablename__ = "lms_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_lms_progress"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lms_lessons.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    practice_opened_at: Mapped[datetime | None] = mapped_column(DateTime)  # muddat shundan hisoblanadi
    feedback: Mapped[int | None] = mapped_column(Integer)  # 1 | -1
    feedback_text: Mapped[str | None] = mapped_column(Text)


class LmsBlockState(Base):
    """Dars ichidagi interaktiv blok holati: chek-list belgilari, tezkor savol javobi, so'rovnoma ovozi."""
    __tablename__ = "lms_block_states"
    __table_args__ = (UniqueConstraint("user_id", "block_id", name="uq_lms_block_state"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    block_id: Mapped[int] = mapped_column(ForeignKey("lms_blocks.id", ondelete="CASCADE"), index=True)
    state: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LmsStar(Base):
    """Yulduzlar: dars tugatilgani (lesson) va amaliyot ballari (practice) uchun."""
    __tablename__ = "lms_stars"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(10))
    ref_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class LmsActivity(Base):
    """O'quvchi shu kuni o'qidi (ketma-ket kunlar hisobi uchun; kun — kompaniya vaqt zonasida)."""
    __tablename__ = "lms_activity"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_lms_activity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)


class LmsCertificate(Base):
    __tablename__ = "lms_certificates"
    __table_args__ = (UniqueConstraint("user_id", "course_id", name="uq_lms_certificate"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("lms_courses.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
