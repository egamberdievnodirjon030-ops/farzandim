"""Materialni ochish: turi (video/rasm/PDF/Word/havola), shu material bo'yicha mashqlar va boshqa materiallar."""
from __future__ import annotations

from dataclasses import replace

import aiohttp

from lisanbot.bot.telegram import make_bot

from . import test_bot_e2e as e2e
from . import test_webapp as wa
from .test_exercises import QUIZ
from .test_materials import student_of_teacher
from .test_webapp import call, init_for

client = wa.client
TEACHER = 2004


async def upload(client, name: str, data: bytes, mime: str, title: str, student_id: int = 0) -> int:
    form = aiohttp.FormData()
    form.add_field("student_id", str(student_id))
    form.add_field("title", title)
    form.add_field("file", data, filename=name, content_type=mime)
    r = await client.post("/app/api/materials", data=form, headers={"Authorization": "tma " + init_for(TEACHER)})
    assert r.status == 200, await r.text()
    return (await r.json())["id"]


def setup(ctx, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    ctx.bot = make_bot("123456:TEST", session=e2e.FakeTelegram())


async def test_material_types_and_exercises_under_material(client, ctx, team, tmp_path):  # noqa: F811
    setup(ctx, tmp_path)
    await student_of_teacher(ctx, team, 7951)
    vid = await upload(client, "lesson-5.mp4", b"\x00\x00\x00\x18ftypmp42" + b"v" * 4000, "video/mp4", "5-dars videosi")
    pdf = await upload(client, "grammar.pdf", b"%PDF-1.4\n" + b"x" * 500, "application/pdf", "Grammatika")
    doc = await upload(client, "words.docx", b"PK\x03\x04" + b"d" * 300,
                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "So'zlar")
    img = await upload(client, "board.jpg", b"\xff\xd8\xff" + b"i" * 300, "image/jpeg", "Doska")
    status, _ = await call(client, TEACHER, "materials", {"student_id": 0, "url": "https://youtu.be/dQw4w9WgXcQ", "title": "YouTube"})
    assert status == 200

    status, lst = await call(client, TEACHER, "materials")
    by = {m["title"]: m for m in lst["materials"]}
    assert {t: by[t]["type"] for t in by} == {"5-dars videosi": "video", "Grammatika": "pdf", "So'zlar": "doc",
                                              "Doska": "image", "YouTube": "link"}
    assert by["So'zlar"]["ext"] == "DOCX" and by["5-dars videosi"]["local"] and by["YouTube"]["exercises"] == 0
    # havola soat davomida bir xil — brauzer ko'rinishlarni keshdan oladi
    status, again = await call(client, TEACHER, "materials")
    assert again["materials"][0]["file_url"] == lst["materials"][0]["file_url"]
    r = await client.get(by["Doska"]["file_url"])
    assert r.status == 200 and "max-age" in r.headers["Cache-Control"] and r.headers["Content-Disposition"].startswith("inline")

    # o'qituvchi: video bo'yicha e'lon qilingan mashq va qoralama
    status, r = await call(client, TEACHER, "exercises", {"title": "Videodan keyin", "publish": True, "material_id": vid,
                                                          "questions": QUIZ[:2]})
    eid = r["id"]
    status, _ = await call(client, TEACHER, "exercises", {"title": "Qoralama", "material_id": vid, "questions": QUIZ[:1]})

    # o'quvchi: ro'yxatda «1 ta bajarilmagan», material ochilganda — ostida mashq
    status, lst = await call(client, 7951, "materials")
    m = next(x for x in lst["materials"] if x["id"] == vid)
    assert m["exercises"] == 1 and m["ex_todo"] == 1 and not m["can_delete"]
    status, d = await call(client, 7951, f"materials/{vid}")
    assert status == 200 and d["type"] == "video" and d["file_url"] and not d["can_add_exercise"]
    assert [x["title"] for x in d["exercises"]] == ["Videodan keyin"] and d["exercises"][0]["mine"] is None
    assert {x["id"] for x in d["related"]} == {pdf, doc, img, by["YouTube"]["id"]}
    # mashq ichida — material o'zi (video pleer uchun havola bilan)
    status, ex = await call(client, 7951, f"exercises/{eid}")
    assert ex["material"]["type"] == "video" and ex["material"]["file_url"].startswith(f"/app/m/{vid}?k=")
    status, lst_ex = await call(client, 7951, "exercises")
    assert lst_ex["exercises"][0]["material"]["type"] == "video"

    status, r = await call(client, 7951, f"exercises/{eid}/submit", {"answers": {"q1": 1, "q2": "had"}})
    assert r["status"] == "graded"
    status, d = await call(client, 7951, f"materials/{vid}")
    assert d["exercises"][0]["mine"]["status"] == "graded"
    status, lst = await call(client, 7951, "materials")
    assert next(x for x in lst["materials"] if x["id"] == vid)["ex_todo"] == 0

    # o'qituvchi: qoralama ham ko'rinadi, natijalar va «shu material bo'yicha topshiriq» tugmasi
    status, d = await call(client, TEACHER, f"materials/{vid}")
    assert d["can_add_exercise"] and d["can_delete"] and len(d["exercises"]) == 2
    assert d["exercises"][0]["stats"]["submitted"] == 1


async def test_student_opens_material_of_their_exercise(client, ctx, team, tmp_path):  # noqa: F811
    setup(ctx, tmp_path)
    sid = await student_of_teacher(ctx, team, 7961)
    other = await student_of_teacher(ctx, team, 7962, "Vali")
    pdf = await upload(client, "vali.pdf", b"%PDF-1.4\n" + b"y" * 200, "application/pdf", "Valiga", student_id=other)
    status, _ = await call(client, 7961, f"materials/{pdf}")
    assert status == 404  # boshqa o'quvchiniki
    status, r = await call(client, TEACHER, "exercises", {"title": "PDF bo'yicha", "student_id": sid, "material_id": pdf,
                                                          "questions": QUIZ[:1]})
    status, _ = await call(client, 7961, f"materials/{pdf}")
    assert status == 404  # qoralama — hali ko'rinmaydi
    status, _ = await call(client, TEACHER, f"exercises/{r['id']}/publish", {})
    status, d = await call(client, 7961, f"materials/{pdf}")
    assert status == 200 and [x["title"] for x in d["exercises"]] == ["PDF bo'yicha"]
    status, lst = await call(client, 7961, "materials")
    assert pdf in {m["id"] for m in lst["materials"]}
    r = await client.get(f"/app/api/materials/{pdf}/file", headers={"Authorization": "tma " + init_for(7961)})
    assert r.status == 403  # himoya: o'quvchi faqat ilovada ko'radi, yuklab olmaydi
    status, _ = await call(client, 9999, f"materials/{pdf}")
    assert status in (401, 403)
