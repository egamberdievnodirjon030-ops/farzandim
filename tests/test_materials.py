"""Dars materiallari: o'qituvchi yuklaydi (bot va ilova), o'quvchi oladi."""
from __future__ import annotations

from datetime import datetime

import aiohttp
from aiogram.methods import SendDocument, SendMessage
from aiogram.types import Chat, Document, Message, Update
from sqlalchemy import select

from lisanbot.bot.keyboards import MatCb
from lisanbot.models import Course, Material, Role, StudentStatus, User
from lisanbot.services import payments, people

from . import test_bot_e2e as e2e
from . import test_webapp as wa
from .test_bot_e2e import Harness
from .test_webapp import call, init_for

h = e2e.h
client = wa.client
TEACHER_TG, ADMIN_TG = 2004, 2003


async def student_of_teacher(ctx, team, tg_id: int, name="Ali Valiyev") -> int:
    async with ctx.sessionmaker() as s:
        course = await s.scalar(select(Course).where(Course.code == "truck"))
        st, inv = await people.create_person(s, Role.STUDENT, name, None, course_id=course.id, tz="America/New_York")
        st.status = StudentStatus.AGREED
        await people.redeem_invite(s, inv.token, tg_id, None)
        st.consent_at = datetime.utcnow()
        await payments.create_enrollment(s, ctx, st, course, 3, await s.get(User, team["teacher"]), st)
        await s.commit()
        return st.id


async def send_document(h: Harness, tg_id: int, name: str, caption: str | None = None) -> None:
    chat = Chat(id=tg_id, type="private")
    msg = Message(message_id=next(h._m), date=datetime.now(), chat=chat, from_user=h._user(tg_id), caption=caption,
                  document=Document(file_id="DOC_FILE_ID", file_unique_id="d1", file_name=name, file_size=12345,
                                    mime_type="application/pdf"))
    await h.dp.feed_update(h.bot, Update(update_id=next(h._u), message=msg))


async def test_teacher_uploads_in_bot_and_student_gets_it(h: Harness, ctx, team):
    sid = await student_of_teacher(ctx, team, 7401)
    other = await student_of_teacher(ctx, team, 7402, "Vali Aliyev")
    await h.send(TEACHER_TG, "📚 Materiallar")
    assert "faylni" in h.tg.texts(TEACHER_TG)[-1]
    await send_document(h, TEACHER_TG, "Lesson-5 words.pdf")
    assert "kimga yuboramiz" in h.tg.texts(TEACHER_TG)[-1] and "Lesson-5 words" in h.tg.texts(TEACHER_TG)[-1]
    await h.press(TEACHER_TG, MatCb(action="to", id=sid).pack())
    assert "Botda yetkazildi: 1/1" in h.tg.texts(TEACHER_TG)[-1]
    sent = [m for m in h.tg.calls if isinstance(m, SendDocument) and m.chat_id == 7401]
    assert sent and sent[0].document == "DOC_FILE_ID" and "Yangi material" in sent[0].caption
    # boshqa o'quvchi bu materialni ko'rmaydi
    await h.send(7402, "📚 Materiallar")
    assert "Hozircha material yo'q" in h.tg.texts(7402)[-1]
    # o'quvchi menyudan oladi
    await h.send(7401, "📚 Materiallar")
    mid = (await _materials(ctx))[0].id
    await h.press(7401, MatCb(action="get", id=mid).pack())
    assert len([m for m in h.tg.calls if isinstance(m, SendDocument) and m.chat_id == 7401]) == 2
    await h.press(7402, MatCb(action="get", id=mid).pack())
    assert any("Topilmadi" in x for x in h.tg.alerts())
    # havola — hammaga
    await send_link(h)
    assert any("https://youtu.be/abc" in (getattr(m, "text", "") or "") for m in h.tg.calls
               if isinstance(m, SendMessage) and m.chat_id == 7402)
    assert other


async def send_link(h: Harness) -> None:
    await h.send(TEACHER_TG, "📚 Materiallar")
    await h.send(TEACHER_TG, "Talaffuz videosi https://youtu.be/abc")
    await h.press(TEACHER_TG, MatCb(action="to", id=0).pack())


async def _materials(ctx) -> list[Material]:
    async with ctx.sessionmaker() as s:
        return list(await s.scalars(select(Material).order_by(Material.id)))


async def test_app_upload_list_download_delete(client, ctx, team, tmp_path):
    from dataclasses import replace

    from lisanbot.bot.telegram import make_bot

    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    tg = e2e.FakeTelegram()
    ctx.bot = make_bot("123456:TEST", session=tg)
    sid = await student_of_teacher(ctx, team, 7501)
    big = b"%PDF-1.4\n" + b"x" * (3 * 1024 * 1024)  # 3 MB — oddiy so'rov chegarasidan katta
    form = aiohttp.FormData()
    form.add_field("student_id", str(sid))
    form.add_field("title", "Grammar")
    form.add_field("file", big, filename="grammar.pdf", content_type="application/pdf")
    r = await client.post("/app/api/materials", data=form, headers={"Authorization": "tma " + init_for(TEACHER_TG)})
    body = await r.json()
    assert r.status == 200 and body["total"] == 1 and body["delivered"] == 1, body
    # o'quvchiga botda himoyalangan xabar (saqlab/uzatib bo'lmaydi)
    assert any(isinstance(m, SendDocument) and m.chat_id == 7501 and m.protect_content for m in tg.calls)
    status, lst = await call(client, 7501, "materials")
    assert lst["materials"][0]["title"] == "Grammar" and lst["materials"][0]["size"] == len(big)
    assert lst["materials"][0]["view_only"] is True
    mid = lst["materials"][0]["id"]
    # himoya: yuklab olish faqat Rahbarda — o'quvchi ham, muallif o'qituvchi ham ololmaydi
    r = await client.get(f"/app/api/materials/{mid}/file", headers={"Authorization": "tma " + init_for(7501)})
    assert r.status == 403
    r = await client.get(f"/app/api/materials/{mid}/file", headers={"Authorization": "tma " + init_for(TEACHER_TG)})
    assert r.status == 403
    r = await client.get(f"/app/api/materials/{mid}/file", headers={"Authorization": "tma " + init_for(1001)})
    assert r.status == 200 and (await r.read()) == big and "grammar.pdf" in r.headers["Content-Disposition"]
    status, sent = await call(client, 7501, f"materials/{mid}/send", {})
    assert status == 200 and sent["protected"] is True
    # havola va ruxsatlar
    status, x = await call(client, TEACHER_TG, "materials", {"student_id": 0, "url": "https://drive.google.com/x",
                                                             "title": "Kitob"})
    assert status == 200
    status, bad = await call(client, TEACHER_TG, "materials", {"student_id": 0, "url": "javascript:alert(1)"})
    assert status == 400
    status, _ = await call(client, 7501, "materials", {"student_id": 0, "url": "https://x.y"})  # o'quvchi yuklamaydi
    assert status == 403
    status, _ = await call(client, 7501, f"materials/{mid}/delete", {})
    assert status == 403
    status, _ = await call(client, TEACHER_TG, f"materials/{mid}/delete", {})
    assert status == 200
    status, lst = await call(client, 7501, "materials")
    assert [m["title"] for m in lst["materials"]] == ["Kitob"]
    assert not list((tmp_path / "mat").rglob("*.pdf"))  # fayl ham o'chdi


async def test_chunked_big_upload_signed_download_and_big_delivery(client, ctx, team, tmp_path, monkeypatch):
    from dataclasses import replace

    from aiogram.methods import SendMessage

    from lisanbot.bot import keyboards
    from lisanbot.bot.telegram import make_bot
    from lisanbot.services import materials as mats

    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"), upload_max_mb=3)
    tg = e2e.FakeTelegram()
    ctx.bot = make_bot("123456:TEST", session=tg)
    monkeypatch.setattr(mats, "BOT_SEND_LIMIT", 1024 * 1024)  # sinov uchun: 1 MB dan kattasi «ilovada oching»
    monkeypatch.setattr(keyboards, "WEBAPP_URL", "https://lisan.example/app/")
    sid = await student_of_teacher(ctx, team, 7521)
    auth = {"Authorization": "tma " + init_for(TEACHER_TG)}
    uid = "0123456789abcdef0123"
    parts = [b"a" * 1_000_000, b"b" * 1_000_000, b"c" * 500_000]
    for seq, data in enumerate(parts, 1):
        r = await client.post(f"/app/api/materials/chunk?uid={uid}&seq={seq}", data=data,
                              headers={**auth, "Content-Type": "application/octet-stream"})
        assert r.status == 200, await r.text()
    r = await client.post(f"/app/api/materials/chunk?uid={uid}&seq=2", data=b"zzz",
                          headers={**auth, "Content-Type": "application/octet-stream"})
    assert (await r.json())["dup"]  # qayta yuborilgan bo'lak qo'shilmaydi
    r = await client.post(f"/app/api/materials/chunk?uid={uid}&seq=5", data=b"z",
                          headers={**auth, "Content-Type": "application/octet-stream"})
    assert r.status == 409
    status, res = await call(client, TEACHER_TG, "materials", {"student_id": sid, "title": "Dars videosi",
                                                               "upload": {"uid": uid, "name": "lesson.mp4", "mime": "video/mp4"}})
    assert status == 200 and res["delivered"] == 1, res
    # 1 MB dan katta — bot fayl emas, ilova tugmasini yuboradi
    sent = [m for m in tg.calls if isinstance(m, SendMessage) and m.chat_id == 7521]
    assert sent and "ilovada oching" in sent[-1].text and sent[-1].reply_markup.inline_keyboard[0][0].web_app
    status, lst = await call(client, 7521, "materials")
    m = lst["materials"][0]
    assert m["size"] == 2_500_000 and m["kind"] == "video" and not m["bot_ok"] and m["file_url"].startswith(f"/app/m/{m['id']}?k=")
    r = await client.get(m["file_url"])
    assert r.status == 200 and len(await r.read()) == 2_500_000 and r.headers["Content-Disposition"].startswith("inline")
    r = await client.get(m["file_url"], headers={"Range": "bytes=0-99"})
    assert r.status == 206 and await r.read() == b"a" * 100  # video o'ynatgich uchun bo'lib-bo'lib
    r = await client.get(f"/app/m/{m['id']}?k=bad")
    assert r.status == 403
    # chegara: 3 MB
    uid2 = "fedcba9876543210fedc"
    r = await client.post(f"/app/api/materials/chunk?uid={uid2}&seq=1", data=b"x" * 2_000_000,
                          headers={**auth, "Content-Type": "application/octet-stream"})
    r = await client.post(f"/app/api/materials/chunk?uid={uid2}&seq=2", data=b"x" * 2_000_000,
                          headers={**auth, "Content-Type": "application/octet-stream"})
    assert r.status == 413 and "3 MB" in (await r.json())["error"]
    r = await client.post(f"/app/api/materials/chunk?uid={uid2}&seq=1", data=b"x",
                          headers={"Authorization": "tma " + init_for(7521), "Content-Type": "application/octet-stream"})
    assert r.status == 403  # o'quvchi material yuklamaydi
