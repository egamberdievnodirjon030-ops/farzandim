from __future__ import annotations

from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, WebAppInfo,
)

from ..i18n import LANGS, t
from ..models import Role


class TaskCb(CallbackData, prefix="tk"):
    action: str  # ack | done
    id: int


class LessonCb(CallbackData, prefix="ls"):
    action: str  # start | finish | noshow | absent | skip | resched | tresched | relay
    id: int


class PayCb(CallbackData, prefix="py"):
    action: str  # m (oy tanlash) | meth | confirm | reject | audit_ok | audit_bad | mine
    id: int = 0
    v: str = ""


class FbCb(CallbackData, prefix="fb"):
    lesson_id: int
    score: int


class AdmCb(CallbackData, prefix="ad"):
    action: str
    id: int = 0


class LangCb(CallbackData, prefix="lg"):
    code: str


class LoginCb(CallbackData, prefix="plg"):
    action: str  # ok | no
    id: int


def ikb(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=txt, callback_data=cb) for txt, cb in row] for row in rows]
    )


# main.py ishga tushganda o'rnatadi (PUBLIC_BASE_URL https bo'lsa)
WEBAPP_URL: str | None = None
WEBAPP_LABEL = {"uz": "📱 Ilovani ochish", "ru": "📱 Открыть приложение", "en": "📱 Open the app"}


def webapp_kb(lang: str = "uz", tab: str | None = None) -> InlineKeyboardMarkup | None:
    """Mini App tugmasi. Inline tugma (klaviatura tugmasi emas) — chunki faqat shunda initData keladi."""
    if not WEBAPP_URL:
        return None
    url = WEBAPP_URL + (f"?tab={tab}" if tab else "")  # hash Telegram'ning o'zi uchun band
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(
        text=WEBAPP_LABEL.get(lang, WEBAPP_LABEL["uz"]), web_app=WebAppInfo(url=url))]])


def lang_kb() -> InlineKeyboardMarkup:
    return ikb([[(name, LangCb(code=code).pack())] for code, name in LANGS.items()])


def task_kb(task_id: int, ackable: bool) -> InlineKeyboardMarkup:
    row = []
    if ackable:
        row.append(("👀 Qabul qildim", TaskCb(action="ack", id=task_id).pack()))
    row.append(("✅ Bajarildi", TaskCb(action="done", id=task_id).pack()))
    return ikb([row])


def lesson_teacher_kb(lesson_id: int, status: str) -> InlineKeyboardMarkup:
    if status == "scheduled":
        return ikb([
            [("▶️ Dars boshlandi", LessonCb(action="start", id=lesson_id).pack())],
            [("🚫 O'quvchi kelmadi", LessonCb(action="noshow", id=lesson_id).pack())],
            [("🔁 Ko'chirish so'rash", LessonCb(action="tresched", id=lesson_id).pack())],
        ])
    if status == "in_progress":
        return ikb([[("⏹ Tugadi", LessonCb(action="finish", id=lesson_id).pack())]])
    return ikb([])


def student_menu(lang: str) -> ReplyKeyboardMarkup:
    k = lambda key: KeyboardButton(text=t(key, lang))  # noqa: E731
    return ReplyKeyboardMarkup(
        keyboard=[
            [k("m_schedule"), k("m_payment")],
            [k("m_reschedule"), k("m_results")],
            [k("m_teacher"), k("m_help")],
            [k("m_freeze"), k("m_lang")],
        ],
        resize_keyboard=True,
    )


STAFF_BUTTONS = {
    "today": "📅 Bugungi darslar",
    "coins": "💰 Kassam",
    "tasks": "📋 Vazifalar",
    "addtask": "➕ Vazifa qo'shish",
    "leads": "🧲 Lidlar",
    "newlead": "➕ Yangi lid",
    "students": "👥 O'quvchilar",
    "payments": "💳 To'lovlar",
    "finance": "📊 Moliya",
    "payroll": "🧾 Oyliklar",
    "staff": "👤 Xodimlar",
    "settings": "⚙️ Sozlamalar",
    "report": "📈 Hisobot",
}


def staff_menu(role: str) -> ReplyKeyboardMarkup:
    b = STAFF_BUTTONS
    layout: dict[str, list[list[str]]] = {
        Role.TEACHER: [["today", "coins"]],
        Role.ADMIN: [["tasks", "addtask"], ["students", "today"], ["payments", "coins"]],
        Role.SALES: [["newlead", "leads"], ["payments", "tasks"], ["coins", "addtask"]],
        Role.FINANCE: [["finance", "payroll"], ["payments", "tasks"], ["students", "addtask"], ["report"]],
        Role.OWNER: [["finance", "payroll"], ["payments", "students"], ["staff", "settings"],
                     ["tasks", "addtask"], ["report"]],
        Role.DEVELOPER: [["staff", "report"], ["tasks", "settings"]],
    }
    rows = layout.get(role, [["tasks"]])
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=b[k]) for k in row] for row in rows], resize_keyboard=True
    )
