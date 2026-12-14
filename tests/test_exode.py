"""Exode'dan Ta'lim bo'limiga ko'chirish.

Namuna Exode hujjatidagi blok shakllaridan tuzilgan (EditorJsBlock, TaskQuestion, Checklist, Button, Checkpoint,
ChatMessage, Video, Audio, Iframe, NotionPage, SCORM) + amaliyot (variantlar, har xil savol turlari).
Tekshiriladi: bloklar tartibi va turi, matn HTML'i tozalanishi, fayllarni kutubxonaga yuklash va yuklanmasa
asl havola qolishi, mashqlar va to'g'ri javoblar, amaliyot sozlamalari, qayta ko'chirish (o'tkazib yuborish /
almashtirish), fayl yuklovchining himoyasi va panel API (ko'rib chiqish → ko'chirish → holat).
"""
from __future__ import annotations

import asyncio
import copy
import json

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.models import (
    LmsBlock,
    LmsCourse,
    LmsLesson,
    LmsModule,
    LmsTask,
    Material,
    User,
)
from lisanbot.services import exode as X
from lisanbot.services import lms as L
from lisanbot.web import build_app

from .conftest import OWNER_TG
from .test_webapp import call, init_for

TEACHER_TG = 2004

EDITOR_DOC = {"time": 0, "version": "2.29.1", "blocks": [
    {"id": "h", "type": "header", "data": {"text": "Present Simple", "level": 2}},
    {"id": "p", "type": "paragraph", "data": {"text": "Biz <b>har kuni</b> ishlatamiz.<script>alert(1)</script>"}},
    {"id": "l", "type": "list", "data": {"style": "ordered", "items": ["I work", {"content": "He works", "items": []}]}},
    {"id": "q", "type": "quote", "data": {"text": "Practice makes perfect.", "caption": "Maqol"}},
    {"id": "d", "type": "delimiter", "data": {}},
    {"id": "t", "type": "table", "data": {"withHeadings": True, "content": [["Shaxs", "Fe'l"], ["he", "works"]]}},
    {"id": "i", "type": "image", "data": {"file": {"url": "https://cdn.exode.test/img/rule.png"}, "caption": "Qoida"}},
    {"id": "p2", "type": "paragraph", "data": {"text": "Rasmdan keyingi matn"}},
    {"id": "a", "type": "attaches", "data": {"file": {"url": "https://cdn.exode.test/f/worksheet.pdf",
                                                      "name": "Worksheet.pdf"}, "title": "Ish varag'i"}},
    {"id": "e", "type": "embed", "data": {"service": "youtube", "source": "https://www.youtube.com/watch?v=abc",
                                          "caption": "Qo'shimcha video"}},
    {"id": "c", "type": "code", "data": {"code": "I am\nYou are"}},
    {"id": "w", "type": "warning", "data": {"title": "Diqqat", "message": "3-shaxsda -s qo'shiladi"}},
]}

SAMPLE = {"format": "exode-export", "version": 1, "courses": [{
    "id": 77, "name": "Ingliz tili — Beginner", "description": "Noldan boshlovchilar uchun kurs",
    "modules": [
        {"id": 1, "name": "1-modul. Asoslar", "status": "Published", "lessons": [
            {"id": 11, "name": "Present Simple", "description": "Hozirgi oddiy zamon", "status": "Published",
             "blocks": [
                 {"type": "EditorJsBlock", "title": "Nazariya", "content": EDITOR_DOC},
                 {"type": "TaskQuestion", "title": "O'zingizni tekshiring", "content": {
                     "uuid": "u1", "task": {"title": "She ___ to school.", "answerType": "Single", "question": {
                         "variants": [{"uuid": "a", "text": "go", "correct": False},
                                      {"uuid": "b", "text": "goes", "correct": True}]}},
                     "messages": {"correct": "To'g'ri!", "incorrect": "3-shaxs: goes"}}},
                 {"type": "Checklist", "content": {"items": [{"uuid": "1", "text": "Videoni ko'rdim"},
                                                             {"uuid": "2", "text": "Mashqni bajardim"}]}},
                 {"type": "Button", "content": {"buttons": [{"uuid": "b", "text": "Telegram guruh",
                                                             "link": "https://t.me/lisan_group", "target": "_blank"}]}},
                 {"type": "Checkpoint", "content": {"uuid": "c", "text": "Tushundim, davom etamiz"}},
                 {"type": "ChatMessage", "content": {"senderName": "Malika ustoz", "messages": [
                     {"uuid": "m1", "text": "Salom! Bugun Present Simple."}, {"uuid": "m2", "text": "Boshladik"}]}},
                 {"type": "Video", "title": "Dars videosi", "content": {"type": "ThirdParty",
                                                                        "location": "https://youtu.be/xyz"}},
                 {"type": "Video", "title": "Yuklangan video", "content": {
                     "type": "Local", "location": "https://cdn.exode.test/v/lesson1.mp4"}},
                 {"type": "Audio", "title": "Dialog", "content": {
                     "location": "https://cdn.exode.test/a/d1.mp3", "description": "Tinglang",
                     "meta": {"originalName": "dialog-1.mp3"}}},
                 {"type": "Iframe", "content": {"src": "https://quizlet.com/embed/1"}},
                 {"type": "NotionPage", "content": {"notionUrl": "https://lisan.notion.site/Page-0123"}},
                 {"type": "Scorm", "title": "Interaktiv", "content": {"location": "x.zip"}},
             ],
             "practice": {"name": "Uy vazifasi", "description": "Hammasini bajaring", "resultMode": "ShowIncorrect",
                          "questionMode": "Sequence", "passThreshold": 70, "maxAttempts": 3,
                          "timeLimitInMinutes": 0, "deadlineInDays": 7, "variants": [
                              {"tasks": [
                                  {"answerType": "Single", "title": "I ___ a student.", "maxPoint": 2,
                                   "variants": [{"text": "am", "correct": True}, {"text": "is", "correct": False}]},
                                  {"answerType": "Multiple", "title": "To'g'ri gaplar", "variants": [
                                      {"text": "He works", "correct": True}, {"text": "He work", "correct": False},
                                      {"text": "They work", "correct": True}]},
                                  {"answerType": "Text", "title": "<p>O'zingiz haqingizda 5 gap yozing</p>"},
                                  {"answerType": "File", "title": "Ish varag'ini yuklang"},
                                  {"answerType": "Input", "title": "go → 3-shaxs?",
                                   "variants": [{"text": "goes", "correct": True}]},
                                  {"answerType": "Matching", "title": "Moslang", "pairs": [
                                      {"left": "I", "right": "am"}, {"left": "He", "right": "is"}]},
                                  {"answerType": "Hologram", "title": "Noma'lum tur", "variants": [
                                      {"text": "a", "correct": True}, {"text": "b"}]},
                              ]},
                              {"tasks": [{"answerType": "Single", "title": "You ___ a teacher.", "variants": [
                                  {"text": "are", "correct": True}, {"text": "am"}]}]},
                          ]}},
            {"id": 12, "name": "Qoralama dars", "status": "Draft", "blocks": [
                {"type": "Text", "content": {"text": "Oddiy matn\n\nIkkinchi paragraf"}}]},
        ]},
        {"id": 2, "name": "2-modul", "status": "Draft", "lessons": [
            {"id": 21, "name": "Bo'sh dars", "blocks": []}]},
    ]}]}


class FakeFetch:
    """Tarmoqsiz: .pdf va .png «yuklanadi», qolganlari yo'q."""

    def __init__(self, ok=(".pdf", ".png", ".mp3")):
        self.ok, self.calls = ok, []

    async def __call__(self, session, url, name, kind):
        self.calls.append((url, name, kind))
        if not url.endswith(self.ok):
            return None
        m = Material(author_id=1, library=True, folder="Exode", kind="photo" if kind == "image" else "document",
                     title=name, file_path=f"x/{name}", file_name=name, source=url)
        session.add(m)
        await session.flush()
        return m.id


async def _owner(s, team):
    return await s.get(User, team["owner"])


async def _lesson(s, title):
    return await s.scalar(select(LmsLesson).where(LmsLesson.title == title))


# =================================================================================== o'girish
def test_convert_blocks_and_practice():
    rep = X.Report()
    conv = X.convert_course(SAMPLE["courses"][0], rep)
    assert conv["source"] == "exode:77" and conv["title"] == "Ingliz tili — Beginner"
    assert [m["title"] for m in conv["modules"]] == ["1-modul. Asoslar", "2-modul"]
    assert [m["status"] for m in conv["modules"]] == ["published", "draft"]
    les = conv["modules"][0]["lessons"][0]
    types = [b["type"] for b in les["blocks"]]
    assert types == ["text",  # dars tavsifi
                     "text", "image", "text", "files", "video", "code", "message",  # EditorJS (bo'laklarga)
                     "quiz", "checklist", "button", "divider", "message", "video", "video", "audio",
                     "embed", "embed", "message"]
    theory = les["blocks"][1]["data"]
    assert theory["title"] == "Nazariya"
    for part in ("<h2>Present Simple</h2>", "<b>har kuni</b>", "<ol><li>I work</li><li>He works</li></ol>",
                 "<blockquote>", "<hr>", "<thead><tr><th>Shaxs</th>"):
        assert part in theory["html"]
    assert les["blocks"][2]["fetch"]["url"].endswith("rule.png") and les["blocks"][2]["data"]["caption"] == "Qoida"
    assert les["blocks"][3]["data"]["title"] == "" and "Rasmdan keyingi" in les["blocks"][3]["data"]["html"]
    assert les["blocks"][4]["fetch"]["name"] == "Worksheet.pdf" and les["blocks"][4]["fallback"]["type"] == "button"
    assert les["blocks"][5]["data"]["url"] == "https://www.youtube.com/watch?v=abc" and "fetch" not in les["blocks"][5]
    quiz = les["blocks"][8]["data"]["task"]
    assert quiz["type"] == "single" and quiz["data"]["correct"] == "o2" and "3-shaxs" in quiz["explanation"]
    assert les["blocks"][12]["data"]["author"] == "Malika ustoz" and "Boshladik" in les["blocks"][12]["data"]["html"]
    assert "fetch" not in les["blocks"][13] and les["blocks"][14]["fetch"]["kind"] == "video"
    assert les["blocks"][15]["fetch"]["name"] == "dialog-1.mp3"
    assert les["blocks"][17]["data"]["url"].startswith("https://lisan.notion.site")
    # amaliyot: sozlamalar va 2 variant
    p = les["practice"]
    assert p == {"p_enabled": True, "p_mode": "test", "p_display": "sequential",
                 "p_description": "Uy vazifasi\n\nHammasini bajaring", "p_pass": 70, "p_attempts": 3,
                 "p_time_min": None, "p_deadline_days": 7, "p_shuffle_tasks": False,
                 "p_shuffle_options": False}
    tasks = les["tasks"]
    assert [(t["type"], t["variant"]) for t in tasks] == [
        ("single", 1), ("multiple", 1), ("essay", 1), ("essay", 1), ("short", 1), ("matching", 1), ("single", 1),
        ("single", 2)]
    assert tasks[0]["data"]["correct"] == "o1" and tasks[0]["points"] == 2
    assert tasks[1]["data"]["correct"] == ["o1", "o3"]
    assert tasks[2]["title"] == "O'zingiz haqingizda 5 gap yozing" and tasks[3]["data"] == {"allow_file": True}
    assert tasks[4]["data"]["accepted"] == ["goes"]
    assert tasks[5]["data"]["pairs"][1] == {"left": "He", "right": "is"}
    assert any("Hologram" in w for w in rep.warnings) and any("SCORM" in w for w in rep.warnings)
    draft = conv["modules"][0]["lessons"][1]
    assert draft["status"] == "draft" and draft["practice"] == {"p_enabled": False}
    assert draft["blocks"][0]["data"]["html"] == "<p>Oddiy matn</p><p>Ikkinchi paragraf</p>"


def test_payload_shapes_and_summary():
    one = {"course": {"id": 5, "name": "Bitta"}, "modules": [{"name": "M", "lessons": [{"name": "D"}]}]}
    assert [c["name"] for c in X.courses_from_payload(one)] == ["Bitta"]
    assert len(X.courses_from_payload(json.dumps(SAMPLE["courses"]))) == 1
    with pytest.raises(L.LmsError):
        X.courses_from_payload({"foo": 1})
    s = X.summary(X.courses_from_payload(SAMPLE))[0]
    assert s == {"source": "exode:77", "title": "Ingliz tili — Beginner", "modules": 2, "lessons": 3, "blocks": 20,
                 "tasks": 8, "media": 4, "warnings": 2}
    # kalit nomlari boshqacha bo'lsa ham o'qiladi (title/contentElements/order)
    alt = {"courses": [{"courseId": 9, "title": "Alt", "modules": [{"title": "M", "lessons": [
        {"title": "B", "order": 2, "contentElements": [{"type": "EditorJsBlock", "content": json.dumps(
            {"blocks": [{"type": "paragraph", "data": {"text": "ikki"}}]})}]},
        {"title": "A", "order": 1}]}]}]}
    conv = X.convert_course(X.courses_from_payload(alt)[0], X.Report())
    assert [x["title"] for x in conv["modules"][0]["lessons"]] == ["A", "B"]
    assert conv["modules"][0]["lessons"][1]["blocks"][0]["data"]["html"] == "<p>ikki</p>"


# =================================================================================== bazaga yozish
async def test_write_course_media_fallbacks_and_reimport(ctx, team):
    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        fetch = FakeFetch()
        rep = await X.import_payload(s, owner, SAMPLE, fetch=fetch)
        assert rep.counts == {"courses": 1, "modules": 2, "lessons": 3, "blocks": 20, "tasks": 8,
                              "media_ok": 3, "media_failed": 1}
        c = await s.scalar(select(LmsCourse).where(LmsCourse.source == "exode:77"))
        assert c.status == "draft" and c.short == "Noldan boshlovchilar uchun kurs"
        mods = list(await s.scalars(select(LmsModule).where(LmsModule.course_id == c.id).order_by(LmsModule.position)))
        assert [m.title for m in mods] == ["1-modul. Asoslar", "2-modul"]  # «1-modul» bo'sh moduli qolmaydi
        les = await _lesson(s, "Present Simple")
        assert les.status == "published" and les.p_mode == "test" and les.p_pass == 70 and les.p_attempts == 3
        blocks = await L.lesson_blocks(s, les.id)
        types = [b.type for b in blocks]
        assert types[:8] == ["text", "text", "image", "text", "files", "video", "code", "message"]
        img, files, local_video, audio = blocks[2], blocks[4], blocks[14], blocks[15]
        assert img.data["material_id"] and img.data["url"] == ""
        assert len(files.data["material_ids"]) == 1
        # .mp4 yuklanmadi — asl havola qoldi (video bloki o'zgarmadi), audio yuklandi
        assert local_video.type == "video" and local_video.data["url"].endswith("lesson1.mp4")
        assert not local_video.data["material_id"]
        assert audio.data["material_id"] and audio.data["description"] == "Tinglang"
        assert "<script>" not in blocks[1].data["html"] and "alert" not in blocks[1].data["html"]
        tasks = await L.lesson_tasks(s, les.id)
        assert len(tasks) == 8 and {t.variant for t in tasks} == {1, 2}
        assert tasks[0].points == 2
        assert (await _lesson(s, "Bo'sh dars")).p_enabled is False
        await s.commit()

    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        # ikkinchi marta — o'tkazib yuboriladi
        rep = await X.import_payload(s, owner, SAMPLE, fetch=FakeFetch())
        assert rep.counts["courses"] == 0 and rep.skipped[0]["reason"] == "avval ko'chirilgan"
        # almashtirish — eskisi o'chadi, yangisi yoziladi; fayllar ikkinchi marta yuklanmaydi (FakeFetch o'z keshida
        # emas, lekin haqiqiy MediaFetcher Material.source bo'yicha topadi — pastdagi testda)
        new = copy.deepcopy(SAMPLE)
        new["courses"][0]["name"] = "Ingliz tili — yangilangan"
        rep = await X.import_payload(s, owner, new, fetch=None, replace=True, publish=True)
        assert rep.counts["courses"] == 1 and rep.counts["media_ok"] == 0
        rows = list(await s.scalars(select(LmsCourse).where(LmsCourse.source == "exode:77")))
        assert [(r.title, r.status) for r in rows] == [("Ingliz tili — yangilangan", "published")]
        les = await _lesson(s, "Present Simple")
        blocks = await L.lesson_blocks(s, les.id)
        # fayl yuklanmasa: rasm/video/audio havola bilan qoladi, fayl — havola tugmasi bo'ladi
        assert [b.type for b in blocks][2:5] == ["image", "text", "button"]
        assert blocks[2].data["url"].endswith("rule.png") and blocks[4].data["url"].endswith("worksheet.pdf")
        assert await s.scalar(select(func.count()).select_from(LmsLesson)) == 3


# =================================================================================== fayl yuklovchi
@pytest.fixture
async def files_server():
    async def handler(request):
        name = request.match_info["name"]
        if name == "page.html":
            return web.Response(text="<html>login</html>", content_type="text/html")
        if name == "missing.png":
            return web.Response(status=404)
        body = b"\x89PNG demo" if name.endswith(".png") else b"ID3 audio"
        return web.Response(body=body, content_type="image/png" if name.endswith(".png") else "audio/mpeg")

    app = web.Application()
    app.router.add_get("/f/{name}", handler)
    srv = TestServer(app)
    await srv.start_server()
    yield str(srv.make_url("/"))
    await srv.close()


async def test_media_fetcher_downloads_dedupes_and_guards(ctx, team, files_server):
    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        f = X.MediaFetcher(ctx, owner, folder="Exode / Test", base_url=files_server, allow_private=True)
        try:
            mid = await f(s, files_server + "f/rule.png?sig=1", "", "image")
            m = await s.get(Material, mid)
            assert m.library and m.folder == "Exode / Test" and m.kind == "photo" and m.file_name == "rule.png"
            assert m.size == len(b"\x89PNG demo") and m.source.endswith("/f/rule.png")
            # boshqa imzo bilan ham o'sha fayl — qayta yuklanmaydi (yangi yuklovchi ham bazadan topadi)
            f2 = X.MediaFetcher(ctx, owner, base_url=files_server, allow_private=True)
            assert await f2(s, files_server + "f/rule.png?sig=2", "", "image") == mid
            await f2.close()
            # nisbiy manzil — media_base bilan; nom berilsa shu nom
            aid = await f(s, "/f/a.bin", "dialog-1.mp3", "audio")
            assert (await s.get(Material, aid)).file_name == "dialog-1.mp3"
            assert (await s.get(Material, aid)).kind == "audio"
            # HTML sahifa va 404 — fayl emas
            assert await f(s, files_server + "f/page.html", "", "document") is None
            assert await f(s, files_server + "f/missing.png", "", "image") is None
            assert await f(s, "javascript:alert(1)", "", "image") is None
        finally:
            await f.close()
        # ichki tarmoq manzili (localhost) — himoya yoqilganda rad etiladi
        g = X.MediaFetcher(ctx, owner)
        try:
            assert await g(s, files_server + "f/other.png", "", "image") is None
        finally:
            await g.close()


# =================================================================================== panel API
@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


async def _wait(client, tries=100):
    for _ in range(tries):
        st, d = await call(client, OWNER_TG, "lms/exode/status")
        assert st == 200
        if not d["running"] and d["state"] and d["state"]["status"] != "running":
            return d["state"]
        await asyncio.sleep(0.05)
    raise AssertionError("ko'chirish tugamadi")


async def test_api_preview_import_status(client, ctx, team):
    auth = {"Authorization": "tma " + init_for(OWNER_TG)}
    raw = json.dumps(SAMPLE).encode()
    r = await client.post("/app/api/lms/library/chunk?uid=abcdef654321&seq=1", data=raw, headers=auth)
    assert r.status == 200
    st, d = await call(client, OWNER_TG, "lms/exode/preview", {"upload": {"uid": "abcdef654321"}})
    assert st == 200 and d["courses"][0]["lessons"] == 3 and d["courses"][0]["exists"] is False
    # o'qituvchi ko'chira olmaydi
    st, _ = await call(client, TEACHER_TG, "lms/exode/import", {"payload": SAMPLE})
    assert st == 403
    st, _ = await call(client, OWNER_TG, "lms/exode/import", {"upload": {"uid": "abcdef654321"}, "only": []})
    assert st == 400
    st, d = await call(client, OWNER_TG, "lms/exode/import", {"upload": {"uid": "abcdef654321"}, "media": False,
                                                               "only": ["exode:77"]})
    assert st == 200
    state = await _wait(client)
    assert state["status"] == "done" and state["done"] == 1 and state["counts"]["lessons"] == 3
    assert state["created"][0]["title"] == "Ingliz tili — Beginner"
    # yuklangan vaqtinchalik fayl o'chirildi; endi ko'rib chiqishda «avval ko'chirilgan»
    st, _ = await call(client, OWNER_TG, "lms/exode/preview", {"upload": {"uid": "abcdef654321"}})
    assert st == 400
    st, d = await call(client, OWNER_TG, "lms/exode/preview", {"payload": SAMPLE})
    assert d["courses"][0]["exists"] is True
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(LmsTask)) == 8
        assert await s.scalar(select(func.count()).select_from(LmsBlock)) > 15
    # yangi blok turi — «Rasm» — darsda ko'rinadi
    async with ctx.sessionmaker() as s:
        les = await _lesson(s, "Present Simple")
    st, d = await call(client, OWNER_TG, f"lms/lessons/{les.id}/edit")
    assert st == 200 and any(b["type"] == "image" for b in d["blocks"])
    assert any(x["id"] == "image" for x in d["meta"]["block_types"])


def test_cli_preview(tmp_path, capsys):
    path = tmp_path / "exode.json"
    path.write_text(json.dumps(SAMPLE, ensure_ascii=False), encoding="utf-8")
    assert X.main([str(path), "--preview"]) == 0
    out = capsys.readouterr().out
    assert "Ingliz tili — Beginner: 2 modul, 3 dars, 20 blok, 8 mashq, 4 fayl, 2 ogohlantirish" in out
