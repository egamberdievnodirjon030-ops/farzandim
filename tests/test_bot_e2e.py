"""Telegram orqali to'liq oqim: haqiqiy aiogram Dispatcher, soxta Telegram API (tarmoqsiz)."""
from __future__ import annotations

import itertools
from dataclasses import replace
import re
from datetime import datetime, timedelta

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import AnswerCallbackQuery, GetMe, SendDocument, SendMessage, SendPhoto
from aiogram.types import CallbackQuery, Chat, Message, Update
from aiogram.types import User as TgUser
from sqlalchemy import select

from lisanbot.bot.keyboards import AdmCb, LangCb, LessonCb, PayCb
from lisanbot.domain.timeutil import fmt_local, local, utcnow
from lisanbot.main import build_dispatcher
from lisanbot.models import Enrollment, Lesson, Payment, Role, User
from lisanbot.scheduler import Scheduler

from .conftest import OWNER_TG


class FakeTelegram(BaseSession):
    def __init__(self):
        super().__init__()
        self.calls: list = []
        self._ids = itertools.count(1000)

    async def make_request(self, bot, method, timeout=None):
        self.calls.append(method)
        if isinstance(method, GetMe):
            return TgUser(id=1, is_bot=True, first_name="Lisan", username="lisan_test_bot")
        if isinstance(method, (SendMessage, SendPhoto, SendDocument)):
            return Message(message_id=next(self._ids), date=datetime.now(),
                           chat=Chat(id=method.chat_id, type="private"),
                           text=getattr(method, "text", None), caption=getattr(method, "caption", None))
        return True

    async def stream_content(self, *a, **kw):  # pragma: no cover
        yield b""

    async def close(self):
        pass

    def texts(self, chat_id: int) -> list[str]:
        return [getattr(m, "text", None) or getattr(m, "caption", None) or "" for m in self.calls
                if isinstance(m, (SendMessage, SendPhoto, SendDocument)) and m.chat_id == chat_id]

    def last(self, chat_id: int) -> SendMessage:
        return [m for m in self.calls if isinstance(m, (SendMessage, SendPhoto)) and m.chat_id == chat_id][-1]

    def alerts(self) -> list[str]:
        return [m.text for m in self.calls if isinstance(m, AnswerCallbackQuery) and m.text]


class Harness:
    def __init__(self, ctx, bot, dp, tg: FakeTelegram):
        self.ctx, self.bot, self.dp, self.tg = ctx, bot, dp, tg
        self._u = itertools.count(1)
        self._m = itertools.count(1)

    def _user(self, tg_id: int, name="User", username: str | None = None) -> TgUser:
        return TgUser(id=tg_id, is_bot=False, first_name=name, username=username or f"u{tg_id}")

    async def send(self, tg_id: int, text: str | None = None, *, photo: bool = False, reply_to: int | None = None,
                   chat_id: int | None = None, username: str | None = None) -> None:
        chat = Chat(id=chat_id or tg_id, type="private" if not chat_id else "supergroup")
        kw = {}
        if photo:
            from aiogram.types import PhotoSize

            kw["photo"] = [PhotoSize(file_id="PHOTO_FILE", file_unique_id="u1", width=10, height=10)]
        if reply_to:
            kw["reply_to_message"] = Message(message_id=reply_to, date=datetime.now(), chat=chat)
        msg = Message(message_id=next(self._m), date=datetime.now(), chat=chat,
                      from_user=self._user(tg_id, username=username), text=text, **kw)
        await self.dp.feed_update(self.bot, Update(update_id=next(self._u), message=msg))

    async def press(self, tg_id: int, data: str) -> None:
        chat = Chat(id=tg_id, type="private")
        cb = CallbackQuery(id=str(next(self._u)), from_user=self._user(tg_id), chat_instance="ci", data=data,
                           message=Message(message_id=next(self._m), date=datetime.now(), chat=chat, text="x"))
        await self.dp.feed_update(self.bot, Update(update_id=next(self._u), callback_query=cb))

    async def flush(self) -> None:
        await Scheduler(self.ctx).flush_outbox(limit=500)

    def invite_token(self, chat_id: int) -> str:
        for text in reversed(self.tg.texts(chat_id)):
            m = re.search(r"start=i_([\w-]+)", text)
            if m:
                return m.group(1)
        raise AssertionError("invite link topilmadi")


@pytest.fixture
async def h(ctx):
    tg = FakeTelegram()
    bot = Bot("123456:TEST", session=tg)
    ctx.bot = bot
    dp = build_dispatcher(ctx)
    return Harness(ctx, bot, dp, tg)


async def _invite(h: Harness, role_index: int, name: str, shift: str, tg_id: int) -> None:
    await h.send(OWNER_TG, "/invite")
    await h.press(OWNER_TG, AdmCb(action="inv", id=role_index).pack())
    await h.send(OWNER_TG, name)
    await h.send(OWNER_TG, shift)
    token = h.invite_token(OWNER_TG)
    await h.send(tg_id, f"/start i_{token}")


async def test_end_to_end_via_telegram(h: Harness, ctx):
    T, ADM, SAL, FIN, STU = 501, 502, 503, 504, 505
    # 1) Egasi botga kiradi (bootstrap) va xodimlarni taklif qiladi
    await h.send(OWNER_TG, "/start")
    assert "owner" in h.tg.texts(OWNER_TG)[-1]
    await _invite(h, 0, "Malika Teacher", "16:00-23:00", T)
    await _invite(h, 1, "Nozima", "-", ADM)
    await _invite(h, 2, "Durdona", "-", SAL)
    await _invite(h, 3, "Umida", "-", FIN)
    async with ctx.sessionmaker() as s:
        roles = {u.tg_id: u.role for u in await s.scalars(select(User))}
        teacher = await s.scalar(select(User).where(User.tg_id == T))
        teacher.zoom_link = "https://zoom.us/j/999"
        await s.commit()
    assert roles[T] == Role.TEACHER and roles[ADM] == Role.ADMIN and roles[SAL] == Role.SALES

    # 2) Sotuv menejeri lid yaratadi
    await h.send(SAL, "➕ Yangi lid")
    for answer in ("Ali Valiyev", "NY", "truck driver"):
        await h.send(SAL, answer)
    await h.press(SAL, AdmCb(action="lcourse", id=1).pack())
    for answer in ("CDL imtihoni", "+19175550000", "ali_v"):
        await h.send(SAL, answer)
    await h.press(SAL, AdmCb(action="llang", id=0).pack())
    assert "Lid #" in h.tg.texts(SAL)[-1]
    token = h.invite_token(SAL)
    sid = int(re.search(r"Lid #(\d+)", h.tg.texts(SAL)[-1]).group(1))

    # 3) O'quvchi botga kiradi: til -> rozilik -> menyu
    await h.send(STU, f"/start i_{token}")
    await h.press(STU, LangCb(code="uz").pack())
    assert "Roziman" in str(h.tg.last(STU).reply_markup)
    await h.press(STU, "consent")
    assert "Xush kelibsiz" in h.tg.texts(STU)[-1]

    # 4) Sinov darsi belgilash (o'quvchi vaqtida)
    async with ctx.sessionmaker() as s:
        teacher = await s.scalar(select(User).where(User.tg_id == T))
    await h.send(SAL, f"/trial {sid}")
    await h.press(SAL, AdmCb(action="tteach", id=teacher.id).pack())
    when = local(utcnow() + timedelta(days=1), "America/New_York")
    await h.send(SAL, f"{when:%d.%m} {when:%H}:00")
    assert "Sinov:" in h.tg.texts(SAL)[-1]
    await h.flush()
    assert any("Sinov darsingiz belgilandi" in x for x in h.tg.texts(STU))

    # Vaqt o'tdi deb hisoblaymiz: sinov darsi hozir boshlanadi
    async with ctx.sessionmaker() as s:
        trial = await s.scalar(select(Lesson).where(Lesson.kind == "trial"))
        trial.starts_at = utcnow() - timedelta(minutes=1)
        await s.commit()
        tid = trial.id
    await h.press(T, LessonCb(action="start", id=tid).pack())
    await h.press(T, LessonCb(action="finish", id=tid).pack())
    await h.flush()
    assert any("Sinov darsi tugadi" in x for x in h.tg.texts(SAL))

    # 5) To'lovga o'tkazish: haftasiga 3 kun
    await h.send(SAL, f"/pay {sid}")
    await h.press(SAL, AdmCb(action="pdays", id=3).pack())
    assert "1 oy: 12 dars — $129.60 (10% first)" in h.tg.texts(SAL)[-1]

    # 6) O'quvchi Zelle bilan to'laydi va chek yuboradi
    await h.send(STU, "💳 To'lov")
    await h.press(STU, PayCb(action="m", v="1").pack())
    assert "$129.60" in h.tg.texts(STU)[-1]
    await h.press(STU, PayCb(action="meth", v="zelle-1").pack())
    assert "Summa: <b>$129.60</b>" in h.tg.texts(STU)[-1]
    await h.send(STU, photo=True)
    assert "Chek qabul qilindi" in h.tg.texts(STU)[-1]
    assert any(isinstance(m, SendPhoto) and m.chat_id == SAL for m in h.tg.calls)  # sotuvchiga chek

    async with ctx.sessionmaker() as s:
        pid = (await s.scalar(select(Payment))).id
    await h.press(SAL, PayCb(action="confirm", id=pid).pack())
    await h.flush()
    assert any("To'lov tasdiqlandi" in x for x in h.tg.texts(STU))
    assert any("To'lov #" in x for x in h.tg.texts(OWNER_TG))  # Axmadali tekshiruvi
    assert any("sotuv bonusi" in x for x in h.tg.texts(SAL))  # +5 coin

    # 7) Administrator jadval tuzadi
    async with ctx.sessionmaker() as s:
        enr = await s.scalar(select(Enrollment))
    await h.send(ADM, f"/schedule {enr.id}")
    await h.send(ADM, "Du 19:00, Ch 19:00, Ju 19:00")
    assert "✅ Jadval" in h.tg.texts(ADM)[-1]
    await h.send(STU, "📅 Jadval")
    assert "Keyingi darslar" in h.tg.texts(STU)[-1]

    # 8) Yordam: o'quvchi yozadi -> administrator Reply qiladi -> o'quvchiga boradi
    await h.send(STU, "🆘 Yordam")
    await h.send(STU, "Zoom ishlamayapti")
    assert "Murojaat" in h.tg.texts(STU)[-1]
    relayed = [m for m in h.tg.calls if isinstance(m, SendMessage) and m.chat_id == ADM and "Murojaat №" in (m.text or "")]
    assert relayed
    # FakeTelegram ning message_id si — yuborilgan xabarlar ro'yxatidagi tartib raqami
    async with ctx.sessionmaker() as s:
        from lisanbot.models import RelayMessage

        rm = await s.scalar(select(RelayMessage).where(RelayMessage.recipient_chat_id == ADM))
    await h.send(ADM, "Qayta kirib ko'ring, havola yangilandi", reply_to=rm.recipient_message_id)
    assert any("Administrator:" in x for x in h.tg.texts(STU))

    # 9) O'quvchi o'qituvchiga kontakt yubormoqchi — yashiriladi
    await h.send(STU, "✉️ O'qituvchiga yozish")
    await h.send(STU, "menga +1 917 555 1234 ga qo'ng'iroq qiling")
    teacher_msgs = h.tg.texts(T)
    assert "555" not in teacher_msgs[-1] and "kontakt yashirildi" in teacher_msgs[-1]
    await h.flush()
    assert any("Kontakt almashinuvi" in x for x in h.tg.texts(OWNER_TG))  # qizil -> Axmadali

    # 10) Kassa, moliya, sozlamalar, vazifalar
    await h.send(T, "💰 Kassam")
    assert "Kassa" in h.tg.texts(T)[-1]
    await h.send(FIN, "📊 Moliya")
    assert "Tushum" in h.tg.texts(FIN)[-1]
    await h.send(SAL, "/finance")  # sotuvchi moliyani ko'rmaydi
    assert "Tushum" not in h.tg.texts(SAL)[-1]
    await h.send(OWNER_TG, "/set late_fine_cents 200")
    assert "late_fine_cents = 200" in h.tg.texts(OWNER_TG)[-1]
    await h.send(ADM, "/set late_fine_cents 0")  # administrator siyosatni o'zgartira olmaydi
    assert "late_fine_cents = 0" not in h.tg.texts(ADM)[-1]
    await h.send(ADM, "📋 Vazifalar")
    assert "vazifa" in h.tg.texts(ADM)[-1].lower()
    await h.send(OWNER_TG, "/health")
    assert "Holat" in h.tg.texts(OWNER_TG)[-1]
    # O'qituvchi o'quvchi telefonini ko'rmaydi, administrator ko'radi
    await h.send(ADM, f"/s {sid}")
    assert "+19175550000" in h.tg.texts(ADM)[-1]
    await h.send(T, f"/s {sid}")
    assert "+19175550000" not in " ".join(h.tg.texts(T))

    # Hech bir handler yashirin xato bermagan bo'lishi kerak
    await h.flush()
    everything = [getattr(m, "text", None) or getattr(m, "caption", None) or "" for m in h.tg.calls]
    assert not [x for x in everything if "Xatolik" in x or "xatosi" in x]


async def test_unknown_user_gets_registration_hint(h: Harness):
    await h.send(OWNER_TG, "salom")  # egasi bor — begona odamga ID ko'rsatilmaydi
    await h.send(77777, "/start")
    assert "Lisan Academy" in h.tg.texts(77777)[-1] and "77777" not in h.tg.texts(77777)[-1]
    await h.send(77777, "salom")
    assert "havola" in h.tg.texts(77777)[-1]


async def test_owner_is_recognised_on_any_first_message(h: Harness, ctx):
    from sqlalchemy import select

    from lisanbot.models import Role, User

    await h.send(OWNER_TG, "salom")  # /start shart emas
    await h.send(OWNER_TG, "/panel")
    assert "Panel" in h.tg.texts(OWNER_TG)[-1] or "panel" in h.tg.texts(OWNER_TG)[-1]
    async with ctx.sessionmaker() as s:
        u = await s.scalar(select(User).where(User.tg_id == OWNER_TG))
        assert u.role == Role.OWNER


async def test_bot_without_owner_shows_own_id_and_setup_hint(h: Harness, ctx, capsys):
    ctx.config = replace(ctx.config, owner_tg_ids=[999000111])  # .env da boshqa (xato) ID
    await h.send(55555, "/start")
    msg = h.tg.texts(55555)[-1]
    assert "<code>55555</code>" in msg and "OWNER_TG_IDS=55555" in msg and "99••••111" in msg
    out = capsys.readouterr().out  # start.bat oynasida ham
    assert "OWNER_TG_IDS=55555" in out and "999000111" in out


async def test_owner_by_username_and_promotion_by_id(h: Harness, ctx):
    from sqlalchemy import select

    from lisanbot.models import Role, User

    ctx.config = replace(ctx.config, owner_tg_ids=[], owner_usernames=["boss_user"])
    await h.send(42424242, "/start", username="Boss_User")
    async with ctx.sessionmaker() as s:
        assert (await s.scalar(select(User).where(User.tg_id == 42424242))).role == Role.OWNER
    # oldin o'qituvchi sifatida ulangan odam .env ga ID si yozilgach egasi bo'ladi
    async with ctx.sessionmaker() as s:
        s.add(User(tg_id=31313131, role=Role.TEACHER, full_name="Ustoz", tz="Asia/Tashkent"))
        await s.commit()
    ctx.config = replace(ctx.config, owner_tg_ids=[31313131])
    await h.send(31313131, "salom")
    async with ctx.sessionmaker() as s:
        assert (await s.scalar(select(User).where(User.tg_id == 31313131))).role == Role.OWNER


async def test_trial_time_is_shown_in_both_zones(h: Harness, ctx):
    # parse_local_dt: o'quvchi zonasi va "T" — Toshkent
    from lisanbot.bot.handlers.staff import parse_local_dt

    now = utcnow()
    a = parse_local_dt("01.12 19:00", "America/New_York", now)
    b = parse_local_dt("02.12 05:00 T", "America/New_York", now)
    assert a == b
    assert "19:00" in fmt_local(a, "America/New_York")



async def test_panel_login_via_bot(h: Harness, ctx):
    """Kompyuterda QR → botda /start login_<kod> → «Kirish» → kod tasdiqlanadi; /panel — havola."""
    from lisanbot.bot.keyboards import LoginCb
    from lisanbot.models import LoginCode
    from lisanbot.webapp import panel_auth

    ctx.config = ctx.config.__class__(**{**ctx.config.__dict__, "public_base_url": "https://bot.example.com"})
    await h.send(OWNER_TG, "/start")
    async with ctx.sessionmaker() as s:
        row, _ = await panel_auth.new_code(s)
        await s.commit()
    await h.send(OWNER_TG, f"/start login_{row.code}")
    assert "Kompyuterda panelga kirish" in h.tg.texts(OWNER_TG)[-1]
    await h.press(OWNER_TG, LoginCb(action="ok", id=row.id).pack())
    async with ctx.sessionmaker() as s:
        fresh = await s.get(LoginCode, row.id)
        assert fresh.approved_at is not None and fresh.user_id is not None
    # notanish odam kod bilan kira olmaydi
    await h.send(424242, f"/start login_{row.code}")
    assert "havola" in h.tg.texts(424242)[-1]
    await h.send(OWNER_TG, "/panel")
    msg = h.tg.last(OWNER_TG)
    url = msg.reply_markup.inline_keyboard[0][0].url
    assert url.startswith("https://bot.example.com/app/auth/link?c=")
