"""Baza jadvallari. Hamma vaqtlar UTC (naive), pullar — so'mda (int).

Ta'lim qismi (kurs → modul → dars → bloklar + o'yin topshiriqlari, urinishlar, progress, sertifikat) Lisan Academy
loyihasidagi ``Lms*`` jadvallaridan olingan va bolalar uchun soddalashtirilgan: qo'lda tekshiriladigan topshiriqlar,
guruh/kurator va variantlar olib tashlangan; o'yin uchun yuraklar, combo, XP va 1–3 yulduz qo'shilgan.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base
from .timeutil import utcnow


class Role:
    ADMIN = "admin"  # hammasi: kontent, o'quvchilar, to'lovlar, sozlamalar
    TEACHER = "teacher"  # kurs va darslar, jonli darslar, statistika
    PARENT = "parent"  # ro'yxatdan o'tadi, farzandlarini qo'shadi, natijalarni ko'radi, to'laydi
    STUDENT = "student"  # bola (2–6-sinf): o'ynab o'qiydi

    STAFF = (ADMIN, TEACHER)
    ALL = (ADMIN, TEACHER, PARENT, STUDENT)


GRADES = (2, 3, 4, 5, 6)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(16), index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(20), unique=True)  # 998901234567 (bolada bo'sh)
    password_hash: Mapped[str | None] = mapped_column(String(200))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    # --- bola
    grade: Mapped[int | None] = mapped_column(Integer, index=True)
    avatar: Mapped[str] = mapped_column(String(16), default="lion")
    target: Mapped[str | None] = mapped_column(String(40))  # qaysi maktabga tayyorlanyapti
    access_until: Mapped[datetime | None] = mapped_column(DateTime)  # obuna muddati (to'liq kirish)
    daily_goal: Mapped[int] = mapped_column(Integer, default=50)  # kunlik XP maqsadi
    # ---
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)

    @property
    def is_staff(self) -> bool:
        return self.role in Role.STAFF


class WebSession(Base):
    """Brauzer sessiyasi (cookie). Ota-ona akkauntida ``child_id`` — hozir qaysi farzand o'qiyapti."""
    __tablename__ = "web_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    child_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    secret_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(200))


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict | list | str | int | None] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Media(Base):
    """Yuklangan fayl: video dars, rasm, audio, PDF ish varag'i yoki to'lov cheki (``MEDIA_DIR`` ichida)."""
    __tablename__ = "media"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    kind: Mapped[str] = mapped_column(String(10), default="file")  # video | image | audio | pdf | file
    file_path: Mapped[str] = mapped_column(String(255))
    file_name: Mapped[str] = mapped_column(String(200), default="")
    mime: Mapped[str] = mapped_column(String(100), default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    private: Mapped[bool] = mapped_column(Boolean, default=False)  # chek: faqat administrator ko'radi
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)


# ================================================================== Ta'lim: fanlar (kurslar), darslar, o'yinlar
class Course(Base):
    """Fan kursi, masalan «Matematika · 4-sinf». Mundarija: modul → dars."""
    __tablename__ = "courses"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    subject: Mapped[str] = mapped_column(String(20), default="math", index=True)
    grade: Mapped[int | None] = mapped_column(Integer, index=True)  # bo'sh — hamma sinflar uchun
    short: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)  # tozalangan HTML
    color: Mapped[str] = mapped_column(String(9), default="#6c4cf1")
    status: Mapped[str] = mapped_column(String(10), default="draft", index=True)  # draft | published | archived
    free_navigation: Mapped[bool] = mapped_column(Boolean, default=False)  # False — darslar ketma-ket ochiladi
    free_lessons: Mapped[int] = mapped_column(Integer, default=2)  # obunasiz ochiq darslar soni
    certificate_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Module(Base):
    __tablename__ = "modules"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="published")


class Lesson(Base):
    """Dars: bloklar (video, matn, rasm…) + o'yin sozlamalari (p_*). O'yin topshiriqlari — Task."""
    __tablename__ = "lessons"
    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    position: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="draft")  # draft | published
    p_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    p_mode: Mapped[str] = mapped_column(String(10), default="game")  # game | exam
    p_description: Mapped[str | None] = mapped_column(Text)
    p_pass: Mapped[int] = mapped_column(Integer, default=60)  # darsni tugatish uchun kerakli foiz
    p_hearts: Mapped[int] = mapped_column(Integer, default=3)  # o'yinda yuraklar soni, 0 — cheksiz
    p_time_min: Mapped[int | None] = mapped_column(Integer)  # imtihon vaqti (daqiqa)
    p_attempts: Mapped[int | None] = mapped_column(Integer)  # imtihon urinishlari soni (bo'sh — cheksiz)
    p_shuffle_tasks: Mapped[bool] = mapped_column(Boolean, default=False)
    p_shuffle_options: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Block(Base):
    """Dars bloki: video | text | image | audio | files | message | divider."""
    __tablename__ = "blocks"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(12))
    position: Mapped[int] = mapped_column(Integer, default=0)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Task(Base):
    """O'yin topshirig'i (7 tur, hammasi avtomatik tekshiriladi)."""
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(12))
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    points: Mapped[float] = mapped_column(Float, default=1.0)
    explanation: Mapped[str | None] = mapped_column(Text)
    media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id", ondelete="SET NULL"))
    tags: Mapped[str | None] = mapped_column(String(300))  # mavzu: «kasrlar», «perimetr» — zaif joylar tahlili uchun
    level: Mapped[int | None] = mapped_column(Integer)  # qiyinlik: 1 oson · 2 o'rtacha · 3 qiyin (XP shunga qarab)
    hint: Mapped[str | None] = mapped_column(Text)  # «💡 Yordam» — o'yinda so'ralsa ko'rsatiladi, XP yarmi beriladi
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Attempt(Base):
    """O'yin yoki imtihon urinishi. status: in_progress | done. ended: finished | no_hearts | timeout."""
    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(10), default="game")
    status: Mapped[str] = mapped_column(String(12), default="in_progress", index=True)
    ended: Mapped[str | None] = mapped_column(String(12))
    task_ids: Mapped[list] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    max_score: Mapped[float] = mapped_column(Float, default=0.0)
    percent: Mapped[float] = mapped_column(Float, default=0.0)
    correct: Mapped[int] = mapped_column(Integer, default=0)
    passed: Mapped[bool | None] = mapped_column(Boolean)
    hearts_left: Mapped[int | None] = mapped_column(Integer)  # bo'sh — cheksiz
    combo: Mapped[int] = mapped_column(Integer, default=0)
    best_combo: Mapped[int] = mapped_column(Integer, default=0)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    stars: Mapped[int] = mapped_column(Integer, default=0)


class Answer(Base):
    __tablename__ = "answers"
    __table_args__ = (UniqueConstraint("attempt_id", "task_id", name="uq_answer"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("attempts.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    answer: Mapped[dict] = mapped_column(JSON, default=dict)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    hinted: Mapped[bool] = mapped_column(Boolean, default=False)  # yordam olingan — XP yarmi
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Progress(Base):
    """Bolaning darsdagi holati: ochdi, videoni ko'rdi, tugatdi, eng yaxshi natija va yulduzlar."""
    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_id", name="uq_progress"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    best_percent: Mapped[float] = mapped_column(Float, default=0.0)
    stars: Mapped[int] = mapped_column(Integer, default=0)


class XpEntry(Base):
    """Tajriba ballari (XP): o'yindagi to'g'ri javoblar, combo, dars tugatish, imtihon."""
    __tablename__ = "xp_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id", ondelete="SET NULL"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(10))  # game | exam | lesson | bonus | live (video darsdagi viktorina)
    ref_id: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Activity(Base):
    """Bola shu kuni o'qidi (ketma-ket kunlar — «olov» hisobi uchun; kun Toshkent vaqtida)."""
    __tablename__ = "activity"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_activity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)


class Certificate(Base):
    __tablename__ = "certificates"
    __table_args__ = (UniqueConstraint("user_id", "course_id", name="uq_certificate"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ================================================================== obuna va to'lovlar
class Payment(Base):
    """Ota-ona chek yuklaydi → administrator tasdiqlaydi → farzandning obunasi uzayadi."""
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    plan: Mapped[str] = mapped_column(String(20))
    months: Mapped[int] = mapped_column(Integer, default=1)
    amount: Mapped[int] = mapped_column(Integer, default=0)  # so'm
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)  # pending | approved | rejected
    receipt_id: Mapped[int | None] = mapped_column(ForeignKey("media.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(String(500))
    admin_note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


# ================================================================== jonli darslar
class LiveLesson(Base):
    """Jonli dars: ilova ichidagi video xona (``url`` bo'sh) yoki tashqi havola (Zoom / Meet); keyin yozuvi."""
    __tablename__ = "live_lessons"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    grade: Mapped[int | None] = mapped_column(Integer, index=True)  # bo'sh — hamma sinflar
    subject: Mapped[str | None] = mapped_column(String(20))
    teacher: Mapped[str | None] = mapped_column(String(120))
    starts_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    duration_min: Mapped[int] = mapped_column(Integer, default=45)
    url: Mapped[str | None] = mapped_column(String(500))
    recording_url: Mapped[str | None] = mapped_column(String(500))
    is_free: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # Ilova ichidagi video xona (``url`` bo'sh bo'lsa): o'qituvchi boshlagan / yakunlagan vaqt va dars yozuvi
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    recording_media_id: Mapped[int | None] = mapped_column(ForeignKey("media.id", ondelete="SET NULL"))


class LiveChat(Base):
    """Video dars chati — jurnal (administrator keyin ko'ra oladi: bolalar xavfsizligi)."""
    __tablename__ = "live_chat"
    id: Mapped[int] = mapped_column(primary_key=True)
    live_id: Mapped[int] = mapped_column(ForeignKey("live_lessons.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    name: Mapped[str] = mapped_column(String(120), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
