"""Kod bilan keladigan kurs paketlari (``lisanbot/data/packs``): General English 11–12-unitlari, Truck Level 0 va 1.

Tekshiriladi: haqiqiy paketlar butun (fayllar bor, bloklar va mashqlar platforma formatiga mos); «fill» paket faqat
bo'sh darslarni to'ldiradi, qoralama modullarni e'lon qiladi, kurs hali yo'q bo'lsa kutadi; «course» paket yangi kursni
bir marta, o'z yo'nalishiga ochiq qilib yaratadi; «upgrade» paket mavjud kursga audio va mashq qo'shadi, o'quvchi
natijasi va xodim tahririni saqlaydi; paket ikkinchi marta qo'llanmaydi.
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
    LmsProgress,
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
AUDIO0, LEVEL1 = P.PACK_DIR / "truck_level0_audio", P.PACK_DIR / "truck_level1"


def _lessons(pack):
    return [x for m in pack["modules"] for x in m["lessons"]]


def _check_pack(folder):
    pack = P.load(folder)
    for x in _lessons(pack):
        for b in x["blocks"]:
            L.normalize_block(b["type"], b["data"])  # noma'lum tur bo'lsa — xato
            if b.get("file"):
                assert (folder.parent / (b.get("pack") or folder.name) / b["file"]).is_file(), b["file"]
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
    assert [p.name for p in P.available()] == [GE.name, TRUCK.name, AUDIO0.name, LEVEL1.name]  # asosiy — oldin


def test_evolve_packs_are_complete():
    base = P.load(TRUCK)
    for folder, n_audio, per_lesson in ((AUDIO0, 156, 4), (LEVEL1, 192, 5)):
        pack = _check_pack(folder)
        assert len(pack["modules"]) == 12 and [len(m["lessons"]) for m in pack["modules"]] == [4] * 12
        assert [x["code"] for x in _lessons(pack)] == [f"{u}.{n}" for u in range(1, 13) for n in range(1, 5)]
        used = set()
        for x in _lessons(pack):
            audio = [b for b in x["blocks"] if b["type"] == "audio"]
            assert len(audio) == (1 if x["code"].endswith(".4") else per_lesson), x["code"]
            assert all(b["file"].endswith(".mp3") and b["name"] and b["data"]["title"] for b in audio)
            assert 3 <= len(x["tasks"]) <= 8 and all(t["type"] == "fill_gaps" for t in x["tasks"])
            for t in x["tasks"]:
                gaps = [s for s in G.gap_segments(t["data"]["text"]) if "gap" in s]
                assert gaps and all(s["alts"] for s in gaps) and "[" not in t["title"] and "___" in t["title"]
            text = str(x["blocks"])
            assert "[IMAGE" not in text and "AUDIO" not in str([b["data"] for b in x["blocks"]])
            used |= {b["file"] for b in x["blocks"] if b.get("file") and not b.get("pack")}
            assert any(b["type"] == "checklist" for b in x["blocks"]) or folder == AUDIO0
        assert used == {f"media/{p.name}" for p in (folder / "media").iterdir()}  # ortiqcha fayl yo'q
        assert sum(f.endswith(".mp3") for f in used) == n_audio
    up, l1 = P.load(AUDIO0), P.load(LEVEL1)
    assert up["kind"] == "upgrade" and up["base"] == TRUCK.name and up["target"] == {"source": base["source"]}
    assert [x["title"] for x in _lessons(up)] == [x["title"] for x in _lessons(base)]
    assert [m["title"] for m in up["modules"]] == [m["title"] for m in base["modules"]]
    assert l1["kind"] == "course" and l1["platform_course"] == "truck" and l1["source"] == "pack:truck_level1"
    assert l1["title"] == "English for Truck Drivers · Level 1" and l1["fields"]["level"] == "Level 1 (A1)"


def test_contractions_accept_the_full_form():
    task = next(t for x in _lessons(P.load(LEVEL1)) for t in x["tasks"] if "[isn’t" in t["data"]["text"])
    for answer, ok in (("isn’t", True), ("isn't", True), ("is not", True), ("is", False)):
        assert G.grade(task, {"gaps": [answer]})["correct"] is ok, answer


def _packs(tmp_path, *names):
    folder = tmp_path / "packs"
    folder.mkdir(exist_ok=True)
    for src in names:
        if not (folder / src.name).exists():
            (folder / src.name).symlink_to(src, target_is_directory=True)
    return folder


async def test_upgrade_adds_audio_and_keeps_progress_and_edits(ctx, team, tmp_path):
    """Level 0 serverda allaqachon turibdi: o'quvchi o'tgan, xodim bitta darsni tahrirlagan, birini o'chirgan."""
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    folder = _packs(tmp_path, AUDIO0)
    broken = tmp_path / "packs" / AUDIO0.name
    assert broken.exists() and await P.run(ctx, folder) == []  # asosiy kurs hali yo'q — kutadi
    folder = _packs(tmp_path, TRUCK)
    broken.unlink()
    assert await P.run(ctx, folder) == [TRUCK.name]

    async def lesson(s, code):
        x = await s.scalar(select(LmsLesson).where(LmsLesson.course_id == cid, LmsLesson.title.like(f"{code} %")))
        blocks = list(await s.scalars(select(LmsBlock).where(LmsBlock.lesson_id == x.id).order_by(LmsBlock.position)))
        tasks = list(await s.scalars(select(LmsTask).where(LmsTask.lesson_id == x.id).order_by(LmsTask.position)))
        return x, blocks, tasks

    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        cid = await s.scalar(select(LmsCourse.id).where(LmsCourse.source == "pack:truck_level0"))
        x11, _, old_tasks = await lesson(s, "1.1")
        s.add(LmsProgress(user_id=owner.id, lesson_id=x11.id, course_id=cid, completed_at=P.utcnow()))
        _, b12, _ = await lesson(s, "1.2")
        text = next(b for b in b12 if b.type == "text")
        await L.update_block(s, owner, text, {"title": "Ekspert yozgan", "html": "<p>o'zgartirildi</p>"})
        x13, _, _ = await lesson(s, "1.3")
        x13.status = "draft"
        x21, _, _ = await lesson(s, "2.1")
        await L.delete_lesson(s, owner, x21)
        await s.commit()
        id11, old_ids, n12 = x11.id, [t.id for t in old_tasks], len(b12)

    folder = _packs(tmp_path, AUDIO0, LEVEL1)
    assert await P.run(ctx, folder) == [AUDIO0.name, LEVEL1.name]
    async with ctx.sessionmaker() as s:
        assert len(list(await s.scalars(select(LmsCourse).where(LmsCourse.source.like("pack:truck%"))))) == 2
        x, blocks, tasks = await lesson(s, "1.1")
        assert x.id == id11 and await s.scalar(select(LmsProgress.completed_at).where(LmsProgress.lesson_id == id11))
        assert [t.id for t in tasks][:len(old_ids)] == old_ids and len(tasks) == len(old_ids) + 8
        assert blocks[0].data["title"] == "LESSON OBJECTIVE" and blocks[1].type == "message"
        audio = [b for b in blocks if b.type == "audio"]
        assert len(audio) == 4 and all(b.visible for b in audio)
        m = await s.get(Material, audio[0].data["material_id"])
        assert m.kind == "audio" and m.library and m.title == "Truck L0 · 1.1 · So'zlar" and m.mime == "audio/mpeg"
        assert (tmp_path / "mat" / m.file_path).stat().st_size == m.size > 10_000
        img = await s.get(Material, next(b for b in blocks if b.type == "image").data["material_id"])
        assert img.source == "pack:truck_level0/media/truck_u01.jpg"  # rasm ikkinchi marta ko'chirilmadi
        assert await s.scalar(select(func.count()).select_from(Material).where(Material.source == img.source)) == 1
        x, blocks, tasks = await lesson(s, "1.2")  # tahrirlangan: matn joyida, audio — oxirida
        assert len(blocks) == n12 + 5 and any(b.data.get("title") == "Ekspert yozgan" for b in blocks[:n12])
        assert [b.type for b in blocks[n12:]] == ["divider"] + ["audio"] * 4 and len(tasks) > 8
        x, blocks, _ = await lesson(s, "1.3")
        assert x.status == "draft" and any(b.type == "audio" for b in blocks)  # yashirilgan dars yashirin qoladi
        assert await s.scalar(select(LmsLesson.id).where(LmsLesson.course_id == cid,
                                                         LmsLesson.title.like("2.1 %"))) is None
        state = (await s.get(Setting, P.STATE_KEY)).value[AUDIO0.name]
        assert (state["counts"]["lessons"], state["counts"]["edited"], state["counts"]["removed"]) == (46, 1, 1)
        n = await s.scalar(select(func.count()).select_from(LmsBlock))
    assert await P.run(ctx, folder) == []
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(LmsBlock)) == n


async def test_truck_packs_on_a_fresh_server(ctx, team, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    folder = _packs(tmp_path, TRUCK, AUDIO0, LEVEL1)
    assert await P.run(ctx, folder) == [TRUCK.name, AUDIO0.name, LEVEL1.name]
    async with ctx.sessionmaker() as s:
        pc = await s.scalar(select(Course.id).where(Course.code == "truck"))
        for source, level, n_audio in (("pack:truck_level0", "Level 0", 156), ("pack:truck_level1", "Level 1 (A1)", 192)):
            c = await s.scalar(select(LmsCourse).where(LmsCourse.source == source))
            assert c.status == "published" and c.auto_access and c.platform_course_id == pc and c.level == level
            tree = await L.tree(s, c.id, True)
            assert len(tree) == 12 and sum(len(m["lessons"]) for m in tree) == 48
            blocks = list(await s.scalars(select(LmsBlock).join(LmsLesson, LmsLesson.id == LmsBlock.lesson_id)
                                          .where(LmsLesson.course_id == c.id, LmsBlock.type == "audio")))
            assert len(blocks) == n_audio and all(b.data["material_id"] for b in blocks)
        state = (await s.get(Setting, P.STATE_KEY)).value
        assert state[AUDIO0.name]["counts"]["lessons"] == 48 and state[AUDIO0.name]["counts"]["edited"] == 0


async def test_upgrade_does_not_bring_back_a_deleted_course(ctx, team, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    assert await P.run(ctx, _packs(tmp_path, TRUCK)) == [TRUCK.name]
    async with ctx.sessionmaker() as s:
        await s.delete(await s.scalar(select(LmsCourse).where(LmsCourse.source == "pack:truck_level0")))
        await s.commit()
    folder = _packs(tmp_path, AUDIO0)
    assert await P.run(ctx, folder) == [AUDIO0.name]
    assert await P.run(ctx, folder) == []
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(func.count()).select_from(LmsCourse)) == 0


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


EVOLVE_TXT = """LESSON 3.2  On the Scale   (English for Truck Drivers · Level 1 (A1) · Unit 3: Weigh Station)
Audio files: AUDIO1_words.mp3

==================== MESSAGE 1 (paste this) ====================

BLOCK 1 (Tahrirchi) title: LESSON OBJECTIVE
tarozi

BLOCK 2 (Bo‘lish belgisi) text: Vocabulary

BLOCK 3 (Tahrirchi) title: Vocabulary. Listen and repeat the words.
[IMAGE 1: WEIGH STATION — tarozi punkti]
scale [skeyl] — tarozi
axle · axles [eksl] · [ekslz] — o‘q · o‘qlar

BLOCK 4 (Audio) description: Listen and repeat the words. (AUDIO1_words.mp3)

BLOCK 5 (Tahrirchi) title: DIQQAT!
Sekin yuring.

BLOCK 6 (Tahrirchi) title: Now I can
☐ taroziga kiraman

==================== MESSAGE 2 (quiz) ====================

At the end of this lesson add one Kviz-topshiriq block named "Complete the
sentences".

1. It [isn’t] heavy. (emas)
2. Stop on the [scale] .

==================== PICTURES AND AUDIO ====================
IMAGE1_WEIGH_STATION.png -> BLOCK 3
AUDIO1_words.mp3 -> BLOCK 4
"""


def test_build_script_converts_evolve_lesson(tmp_path, monkeypatch):
    import importlib.util
    from pathlib import Path

    import pytest

    spec = importlib.util.spec_from_file_location(
        "build_course_packs", Path(__file__).resolve().parent.parent / "scripts" / "build_course_packs.py")
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    monkeypatch.setattr(S.shutil, "which", lambda name: None)  # ffmpeg yo'q — fayl o'zi ko'chiriladi
    src = tmp_path / "unit_3" / "lesson_3_2"
    src.mkdir(parents=True)
    (src / "IMAGE1_WEIGH_STATION.png").write_bytes(PNG_1PX)
    (src / "AUDIO1_words.mp3").write_bytes(b"ID3 test")
    txt = src / "LESSON_3_2_messages_for_Exode_AI.txt"
    txt.write_text(EVOLVE_TXT, "utf-8")
    out = tmp_path / "pack"
    S.main(["evolve", str(tmp_path / "unit_3"), "--out", str(out)])
    pack = _check_pack(out)
    assert (pack["kind"], pack["source"], pack["title"]) == ("course", "pack:truck_level1",
                                                              "English for Truck Drivers · Level 1")
    [x] = _lessons(pack)
    assert x["title"] == "3.2 On the Scale" and pack["modules"][0]["title"] == "Unit 3 · Weigh Station"
    kinds = [b["type"] for b in x["blocks"]]
    assert kinds == ["text", "divider", "image", "text", "audio", "message", "checklist"]
    assert x["blocks"][2]["data"]["caption"] == "WEIGH STATION — tarozi punkti"
    assert "<td>axle · axles</td><td>[eksl] · [ekslz]</td><td>o‘q · o‘qlar</td>" in x["blocks"][3]["data"]["html"]
    assert (out / x["blocks"][4]["file"]).read_bytes() == b"ID3 test"
    assert x["blocks"][5]["data"]["tone"] == "warning" and x["blocks"][6]["data"]["items"] == ["taroziga kiraman"]
    assert [t["data"]["text"] for t in x["tasks"]] == ["It [isn’t|is not] heavy. (emas)", "Stop on the [scale]."]
    # tushunilmagan qator yoki yo'q fayl — jim o'tib ketmaydi
    txt.write_text(EVOLVE_TXT.replace("scale [skeyl] — tarozi", "scale tarozi"), "utf-8")
    with pytest.raises(SystemExit, match="tushunilmadi"):
        S.main(["evolve", str(tmp_path / "unit_3"), "--out", str(tmp_path / "p2")])
    txt.write_text(EVOLVE_TXT, "utf-8")
    (src / "AUDIO1_words.mp3").unlink()
    with pytest.raises(SystemExit, match="fayl topilmadi"):
        S.main(["evolve", str(tmp_path / "unit_3"), "--out", str(tmp_path / "p2")])
