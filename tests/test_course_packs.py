"""Kod bilan keladigan kurs paketlari (``lisanbot/data/packs``): General English 11–12-unitlari va Truck Level 0.

Tekshiriladi: haqiqiy paketlar butun (fayllar bor, bloklar va mashqlar platforma formatiga mos); «fill» paket faqat
bo'sh darslarni to'ldiradi, qoralama modullarni e'lon qiladi, kurs hali yo'q bo'lsa kutadi; «course» paket yangi kursni
bir marta, o'z yo'nalishiga ochiq qilib yaratadi; paket ikkinchi marta qo'llanmaydi.
"""
from __future__ import annotations

import re
from dataclasses import replace

from sqlalchemy import func, select

from lisanbot.models import (
    Course,
    LmsBlock,
    LmsCourse,
    LmsLesson,
    LmsModule,
    LmsTask,
    Material,
    Setting,
)
from lisanbot.services import course_packs as P
from lisanbot.services import exode_bundle as B
from lisanbot.services import lms as L
from lisanbot.services import lms_grading as G

from .test_exode import _owner

GE, TRUCK = P.PACK_DIR / "general_units_11_12", P.PACK_DIR / "truck_level0"


def _lessons(pack):
    return [x for m in pack["modules"] for x in m["lessons"]]


def _check_pack(folder):
    pack = P.load(folder)
    for x in _lessons(pack):
        for b in x["blocks"]:
            L.normalize_block(b["type"], b["data"])  # noma'lum tur bo'lsa — xato
            if b.get("file"):
                assert (folder / b["file"]).is_file(), b["file"]
        for t in x["tasks"]:
            assert t["type"] in G.TASK_TYPES and t["title"]
            assert G.normalize_data(t["type"], t["data"]) == t["data"] or t["type"] == "fill_gaps"
    return pack


def test_general_pack_is_complete():
    pack = _check_pack(GE)
    assert pack["kind"] == "fill" and pack["target"] == {"source": "exode:3354"}
    assert [m["title"] for m in pack["modules"]] == ["Colorful memories", "Stop, eat, go"]
    assert [x["code"] for x in _lessons(pack)] == ["11.3", "11.4", "11.5", "12.1", "12.2", "12.3", "12.4", "12.5"]
    assert pack["publish_modules"] == ["Get ready", "Colorful memories", "Stop, eat, go"]
    for x in _lessons(pack):
        assert len(x["tasks"]) == 8 and all(t["type"] == "fill_gaps" and t["points"] == 1 for t in x["tasks"])
        assert all(re.search(r"\[[^\]]+\]", t["data"]["text"]) and "___" in t["title"] for t in x["tasks"])
        assert x["blocks"][0]["data"]["title"] == "LESSON OBJECTIVE"
    audio = [b for x in _lessons(pack) for b in x["blocks"] if b["type"] == "audio"]
    assert len(audio) == 18 and all(b["visible"] is False for b in audio)  # audio fayllari hali yo'q
    assert sum(b["type"] == "image" for x in _lessons(pack) for b in x["blocks"]) == 39
    assert len(list((GE / "media").iterdir())) == 39


def test_truck_pack_is_complete():
    pack = _check_pack(TRUCK)
    assert pack["kind"] == "course" and pack["platform_course"] == "truck" and pack["source"] == "pack:truck_level0"
    assert len(pack["modules"]) == 12 and len(_lessons(pack)) == 48
    assert pack["modules"][0]["title"] == "Unit 1 · First contact (Birinchi uchrashuv)"
    first = pack["modules"][0]["lessons"][0]
    assert first["title"] == "1.1 Good morning, officer!" and first["blocks"][0]["type"] == "image"
    single = [t for x in _lessons(pack) for t in x["tasks"]]
    assert len(single) > 200 and all(t["type"] == "single" for t in single)
    for t in single:
        texts = [o["text"] for o in t["data"]["options"]]
        assert len(texts) == 4 == len(set(texts)) and t["data"]["correct"] in {o["id"] for o in t["data"]["options"]}
    review = pack["modules"][0]["lessons"][3]
    assert review["title"].startswith("1.4 Review") and any(b["type"] == "checklist" for b in review["blocks"])


async def _ge_course(s, owner, *, filled: bool):
    c = await L.create_course(s, owner, "Boshlang'ich Speaking", {"status": "published"})
    c.source = "exode:3354"
    [m1] = list(await s.scalars(select(LmsModule).where(LmsModule.course_id == c.id)))
    m1.title = "Get ready"
    m1.status = "draft"
    m2 = await L.create_module(s, owner, c, "Colorful memories")
    m2.status = "draft"
    for title in ("Flashback Friday", "Our old phone was white", "I have no idea", "Things we keep",
                  "Time to speak: Tv memories"):
        x = await L.create_lesson(s, owner, m2, title)
        x.status = "published"
        if title == "Flashback Friday" or (filled and title == "Things we keep"):
            await L.create_block(s, owner, x, "text", data={"title": "", "html": "<p>bor</p>"})
    return c


async def test_fill_pack_fills_only_empty_lessons(ctx, team, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    folder = tmp_path / "packs"
    folder.mkdir()
    (folder / GE.name).symlink_to(GE, target_is_directory=True)
    assert await P.run(ctx, folder) == []  # kurs hali ko'chirilmagan — kutadi
    async with ctx.sessionmaker() as s:
        assert await s.get(Setting, P.STATE_KEY) is None
        c = await _ge_course(s, await _owner(s, team), filled=True)
        await s.commit()
    assert await P.run(ctx, folder) == [GE.name]
    async with ctx.sessionmaker() as s:
        mods = {m.title: m for m in await s.scalars(select(LmsModule).where(LmsModule.course_id == c.id))}
        assert set(mods) == {"Get ready", "Colorful memories", "Stop, eat, go"}
        assert all(m.status == "published" for m in mods.values())

        async def lesson(title):
            x = await s.scalar(select(LmsLesson).where(LmsLesson.course_id == c.id, LmsLesson.title == title))
            blocks = list(await s.scalars(select(LmsBlock).where(LmsBlock.lesson_id == x.id)
                                          .order_by(LmsBlock.position)))
            tasks = await s.scalar(select(func.count()).select_from(LmsTask).where(LmsTask.lesson_id == x.id))
            return x, blocks, tasks

        _, blocks, tasks = await lesson("Flashback Friday")
        assert len(blocks) == 1 and tasks == 0  # paket bu darsni o'z ichiga olmaydi — tegilmagan
        _, blocks, tasks = await lesson("Things we keep")
        assert len(blocks) == 1 and tasks == 0  # kimdir to'ldirgan — tegilmagan
        x, blocks, tasks = await lesson("I have no idea")
        assert x.status == "published" and x.p_enabled and tasks == 8
        assert blocks[0].type == "text" and blocks[0].data["title"] == "LESSON OBJECTIVE"
        img = next(b for b in blocks if b.type == "image")
        m = await s.get(Material, img.data["material_id"])
        assert m.library and m.kind == "photo" and m.source.startswith(f"pack:{GE.name}/media/")
        assert (tmp_path / "mat" / m.file_path).is_file()
        hidden = [b for b in blocks if not b.visible]
        assert [b.data["title"] for b in hidden] == [f"Audio 2.{n}" for n in range(46, 52)]
        assert all(b.type == "audio" and not b.data.get("material_id") for b in hidden)
        x, blocks, tasks = await lesson("Time to speak: Tv memories")  # nomi «TV» bilan — baribir topiladi
        assert blocks and tasks == 8
        assert await s.scalar(select(func.count()).select_from(LmsLesson)
                              .where(LmsLesson.module_id == mods["Stop, eat, go"].id)) == 5
        state = (await s.get(Setting, P.STATE_KEY)).value[GE.name]
        assert state["course_id"] == c.id and state["counts"]["kept"] == 1
        assert state["missing_audio"][:2] == ["2.46", "2.47"]
        n_mat = await s.scalar(select(func.count()).select_from(Material))
    assert await P.run(ctx, folder) == []  # bir marta
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(Material)) == n_mat


async def test_course_pack_creates_truck_course_once(ctx, team, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    folder = tmp_path / "packs"
    folder.mkdir()
    (folder / TRUCK.name).symlink_to(TRUCK, target_is_directory=True)
    assert await P.run(ctx, folder) == [TRUCK.name]
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(LmsCourse).where(LmsCourse.source == "pack:truck_level0"))
        pc = await s.scalar(select(Course.id).where(Course.code == "truck"))
        assert c.title == "English for Truck Drivers · Level 0" and c.status == "published"
        assert c.auto_access and c.platform_course_id == pc and c.level == "Level 0"
        mods = list(await s.scalars(select(LmsModule).where(LmsModule.course_id == c.id)
                                    .order_by(LmsModule.position)))
        assert len(mods) == 12 and mods[0].title.startswith("Unit 1 ·")
        lessons = list(await s.scalars(select(LmsLesson).where(LmsLesson.course_id == c.id)))
        assert len(lessons) == 48 and all(x.status == "published" for x in lessons)
        assert await s.scalar(select(func.count()).select_from(LmsTask).where(LmsTask.lesson_id.in_([x.id for x in lessons]))) > 200
        tree = await L.tree(s, c.id, True)
        assert sum(len(m["lessons"]) for m in tree) == 48
        await s.delete(c)  # rahbar kursni o'chirsa ham — qaytadan qo'shilmaydi
        await s.commit()
    assert await P.run(ctx, folder) == []


async def test_bundle_job_runs_packs_after_exode(ctx, team, tmp_path, monkeypatch):
    calls = []

    async def fake_bundles(c):
        calls.append("exode")

    async def fake_packs(c):
        calls.append("packs")

    monkeypatch.setattr(B, "run", fake_bundles)
    monkeypatch.setattr(P, "safe_run", fake_packs)
    await B._safe_run(ctx)
    assert calls == ["exode", "packs"]
    assert {p.name for p in P.available()} == {GE.name, TRUCK.name}


PNG_1PX = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                        "1f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")
LESSON_TXT = """LESSON 7.3  A test lesson   (Module 7: Test module)
Audio needed: 9.01

==================== MESSAGE 1 (paste this) ====================

Create these blocks in this lesson.

BLOCK 1 (Tahrirchi) title: LESSON OBJECTIVE
Say hello

BLOCK 2 (Xabar, sender Lisan Academy)
Salom! 👋

BLOCK 3 (Bo'lish belgisi) text: Grammar

BLOCK 4 (Tahrirchi) title: Listen and read
[IMAGE 1: 7_3_img1.png]
[AUDIO 9.01]
hello — salom

==================== MESSAGE 2 (quiz) ====================

At the end of this lesson add one Kviz-topshiriq block named "Complete the
sentences". Use blank-filling.

1. I [am] here.
2. She [is] there.

==================== PICTURES ====================
IMAGE 1 (7_3_img1.png) -> BLOCK 4
"""


def test_build_script_converts_lesson_text(tmp_path):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "build_course_packs", Path(__file__).resolve().parent.parent / "scripts" / "build_course_packs.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    src = tmp_path / "unit_7" / "lesson_7_3"
    (src / "images").mkdir(parents=True)
    (src / "images" / "7_3_img1.png").write_bytes(PNG_1PX)
    (src / "LESSON_7_3_messages_for_Exode_AI.txt").write_text(LESSON_TXT, "utf-8")
    out = tmp_path / "pack"
    S.main(["ge", str(tmp_path / "unit_7"), "--out", str(out), "--target", "exode:1"])
    pack = _check_pack(out)
    assert pack["target"] == {"source": "exode:1"} and pack["publish_modules"] == ["Test module"]
    [x] = _lessons(pack)
    assert (x["code"], x["title"], x["n"]) == ("7.3", "A test lesson", 3)
    assert [b["type"] for b in x["blocks"]] == ["text", "message", "divider", "image", "audio", "text"]
    assert x["blocks"][3]["data"]["title"] == "Listen and read" and x["blocks"][4]["visible"] is False
    assert x["blocks"][1]["data"] == {"author": "Lisan Academy", "html": "<p>Salom! 👋</p>", "tone": "info"}
    assert [t["title"] for t in x["tasks"]] == ["Complete the sentences: I ___ here.",
                                                "Complete the sentences: She ___ there."]
    assert x["missing_audio"] == ["9.01"]
