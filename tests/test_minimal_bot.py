"""Minimal bot: faqat /start va kontakt; qolgan hamma narsa ilovada."""
from __future__ import annotations

from datetime import datetime

import pytest
from aiogram.methods import SendMessage
from aiogram.types import Chat, Contact, Message, Update
from sqlalchemy import select

from lisanbot.bot import keyboards
from lisanbot.models import Course, Role, StudentStatus, Task, User
from lisanbot.services import people
from lisanbot.services.tasks import create_task

from . import test_bot_e2e as e2e
from .conftest import OWNER_TG
from .test_bot_e2e import Harness

h = e2e.h
SALES_TG = 2002


@pytest.fixture(autouse=True)
def https_app(monkeypatch):
    monkeypatch.setattr(keyboards, "WEBAPP_URL", "https://lisan.example/app/")


async def send_contact(h: Harness, tg_id: int, phone: str, owner_id: int | None = None) -> None:
    chat = Chat(id=tg_id, type="private")
    msg = Message(message_id=next(h._m), date=datetime.now(), chat=chat, from_user=h._user(tg_id, "Jamshid"),
                  contact=Contact(phone_number=phone, first_name="Jamshid", user_id=owner_id or tg_id))
    await h.dp.feed_update(h.bot, Update(update_id=next(h._u), message=msg))


def markup_of(h: Harness, chat_id: int, i: int = -1):
    return [m for m in h.tg.calls if isinstance(m, SendMessage) and m.chat_id == chat_id][i].reply_markup


async def test_new_person_shares_contact_and_becomes_lead(h: Harness, ctx, team):
    await h.send(7701, "/start")
    kb = markup_of(h, 7701)
    assert kb.keyboard[0][0].request_contact is True  # yagona tugma — kontakt
    await send_contact(h, 7701, "+998 90 123 45 67", owner_id=9999)  # birovning kontakti
    assert "o'zingizning" in h.tg.texts(7701)[-1]
    await send_contact(h, 7701, "998901234567")
    async with ctx.sessionmaker() as s:
        lead = await s.scalar(select(User).where(User.tg_id == 7701))
        assert lead.role == Role.STUDENT and lead.status == StudentStatus.LEAD and lead.phone == "+998901234567"
        assert await s.scalar(select(Task).where(Task.kind == "new_lead", Task.student_id == lead.id))
    assert "Sinov darsingiz ilova ichida" in h.tg.texts(7701)[-2]
    app_btn = markup_of(h, 7701).inline_keyboard[0][0]
    assert app_btn.web_app and app_btn.web_app.url.startswith("https://lisan.example/app/")
    await h.flush()
    assert any("Yangi lid botdan" in x for x in h.tg.texts(SALES_TG))
    # botga yozilgan matn — yordam murojaati, javob ostida ilova tugmasi
    await h.send(7701, "salom, sinov qachon?")
    assert "№" in h.tg.texts(7701)[-1] and markup_of(h, 7701).inline_keyboard[0][0].web_app


async def test_contact_matches_lead_created_by_sales(h: Harness, ctx, team):
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, _ = await people.create_person(s, Role.STUDENT, "Ali Valiyev", None, course_id=course.id,
                                           phone="+1 (917) 555-0000", tz="America/New_York")
        await s.commit()
        sid = st.id
    await h.send(7702, "/start")
    await send_contact(h, 7702, "19175550000")
    async with ctx.sessionmaker() as s:
        assert (await s.get(User, sid)).tg_id == 7702
        assert await s.scalar(select(User).where(User.full_name == "Jamshid")) is None  # yangi lid ochilmadi
    # xodim raqami — havolasiz bog'lanmaydi
    async with ctx.sessionmaker() as s:
        t2, _ = await people.create_person(s, Role.TEACHER, "Zarina", None, phone="+998 91 000 11 22")
        await s.commit()
    await send_contact(h, 7703, "+998910001122")
    assert "xodimga tegishli" in h.tg.texts(7703)[-1]


async def test_staff_start_shows_only_app_and_notifications_open_app(h: Harness, ctx, team):
    await h.send(OWNER_TG, "/start")
    texts = h.tg.texts(OWNER_TG)
    assert "Hamma ish ilovada" in texts[-2]
    assert markup_of(h, OWNER_TG, -2).remove_keyboard is True  # eski menyu tugmalari olib tashlanadi
    assert markup_of(h, OWNER_TG).inline_keyboard[0][0].web_app
    async with ctx.sessionmaker() as s:
        await create_task(s, ctx, title="Sinov vazifa", group="A", kind="manual", assignee_role=Role.ADMIN)
        await s.commit()
    await h.flush()
    btn = markup_of(h, 2003).inline_keyboard[0][0]  # «Qabul qildim/Bajarildi» o'rniga — ilovaning bo'limi
    assert btn.web_app and "tab=tasks" in btn.web_app.url and btn.callback_data is None
