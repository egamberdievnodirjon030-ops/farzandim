"""Kod bilan kelgan Exode kursi: bot ishga tushganda bir marta ko'chiriladi.

Tekshiriladi: haqiqiy fayl (ENGLISH FOR U.S CITIZENSHIP) butun va tuzatma qo'llangan; kurs bir marta qo'shiladi,
o'chirilsa qaytmaydi, qo'lda ko'chirilgan bo'lsa ikkinchi nusxa yaratilmaydi; faqat «citizenship» yo'nalishiga
bog'lanadi; rahbar yo'q bo'lsa kutadi.
"""
from __future__ import annotations

import copy
import gzip
import json

from sqlalchemy import select

from lisanbot.models import Course, LmsCourse, Setting
from lisanbot.services import exode as X
from lisanbot.services import exode_bundle as B
from lisanbot.services import lms as L

from .test_exode import _owner
from .test_exode_course_export import EXPORT

NAME = "english_for_us_citizenship.json.gz"


def _bundle(tmp_path, payload=None, name=NAME):
    d = tmp_path / "bundle"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(gzip.compress(json.dumps(payload or copy.deepcopy(EXPORT)).encode()))
    return d


def test_real_bundle_is_complete_and_fixed():
    payload = B.load(B.BUNDLE_DIR / NAME)
    assert payload["format"] == "exode-course-export" and payload["course"]["id"] == 3380
    [s] = X.summary(X.courses_from_payload(payload))
    assert (s["modules"], s["lessons"], s["tasks"]) == (13, 35, 606)
    [course] = X.courses_from_payload(payload)
    rep = X.Report()
    conv = X.convert_course(course, rep)
    money = [t for m in conv["modules"] for x in m["lessons"] for t in x["tasks"]
             if t["title"].startswith("Who has the power to print money")]
    assert len(money) == 1
    opts = {o["id"]: o["text"] for o in money[0]["data"]["options"]}
    assert opts[money[0]["data"]["correct"]] == "Only the U.S. government"
    assert not any("print money" in w for w in rep.warnings)


def test_real_speaking_bundle():
    payload = B.load(B.BUNDLE_DIR / "boshlangich_speaking.json.gz")
    assert payload["course"]["id"] == 3354 and payload["course"]["name"] == "Boshlang'ich Speaking"
    [course] = X.courses_from_payload(payload)
    rep = X.Report()
    conv = X.convert_course(course, rep)
    lessons = [x for m in conv["modules"] for x in m["lessons"]]
    tasks = [t for x in lessons for t in x["tasks"]]
    # 12 modul, 60 dars (1-modulning bo'sh sahifasi dars bo'lmaydi), 456 mashq + 2 ta dars ichidagi moslashtirish
    assert (len(conv["modules"]), len(lessons), len(tasks)) == (12, 60, 458)
    assert [m["title"] for m in conv["modules"]][:3] == ["I am...", "Great people", "Come in"]
    assert [m["status"] for m in conv["modules"]][-3:] == ["draft"] * 3  # Exode'da e'lon qilinmagan
    [dest] = [t for t in tasks if t["title"] == "Information question about destination"]
    opts = {o["id"]: o["text"] for o in dest["data"]["options"]}
    assert opts[dest["data"]["correct"]] == "Where are you going?"
    assert sum(t["type"] == "matching" for t in tasks) == 12 and all(t["title"] for t in tasks)
    assert len(rep.warnings) == 5


def test_bundles_match_files():
    assert set(B.BUNDLES) == {p.name for p in B.BUNDLE_DIR.glob("*.json.gz")}


async def test_bundle_imports_once(ctx, team, tmp_path):
    folder = _bundle(tmp_path)
    async with ctx.sessionmaker() as s:
        pc = await s.scalar(select(Course.id).where(Course.code == "citizenship"))
    assert pc
    assert await B.run(ctx, folder, media=False) == ["ENGLISH FOR U.S CITIZENSHIP"]
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(LmsCourse).where(LmsCourse.source == "exode:3380"))
        assert c.status == "published" and c.auto_access and c.platform_course_id == pc
        state = (await s.get(Setting, B.STATE_KEY)).value
        assert state[NAME]["course_ids"] == [c.id]
        # o'chirilsa — qayta qo'shilmaydi
        await L._delete_course_rows(s, c.id)
        await s.commit()
    assert await B.run(ctx, folder, media=False) == []
    async with ctx.sessionmaker() as s:
        assert await s.scalar(select(LmsCourse.id).where(LmsCourse.source == "exode:3380")) is None


async def test_bundle_skips_manual_copy_and_hides_without_direction(ctx, team, tmp_path, monkeypatch):
    folder = _bundle(tmp_path)
    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        await X.import_payload(s, owner, copy.deepcopy(EXPORT))  # avval qo'lda ko'chirilgan
        await s.commit()
    assert await B.run(ctx, folder, media=False) == []
    async with ctx.sessionmaker() as s:
        assert len(list(await s.scalars(select(LmsCourse).where(LmsCourse.source == "exode:3380")))) == 1
        assert (await s.get(Setting, B.STATE_KEY)).value[NAME]["skipped"] is True

    # yo'nalish bazada topilmasa — kurs hech kimga avtomatik ochilmaydi
    monkeypatch.setitem(B.BUNDLES, "other.json.gz", {"platform_course": "no-such-direction"})
    other = _bundle(tmp_path / "x", dict(copy.deepcopy(EXPORT), course=dict(EXPORT["course"], id=4000)),
                    name="other.json.gz")
    assert await B.run(ctx, other, media=False) == ["ENGLISH FOR U.S CITIZENSHIP"]
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(LmsCourse).where(LmsCourse.source == "exode:4000"))
        assert c.auto_access is False and c.platform_course_id is None


async def test_bundle_waits_for_owner(ctx, tmp_path):
    folder = _bundle(tmp_path)
    assert await B.run(ctx, folder, media=False) == []
    async with ctx.sessionmaker() as s:
        assert await s.get(Setting, B.STATE_KEY) is None


def test_known_fix_marks_destination_answer():
    def task(*texts):
        return {"answerType": "Single", "title": "Information question about destination?",
                "question": {"variants": [{"text": t, "correct": False} for t in texts]}}

    payload = {"practices": {"1": {"variants": [{"tasks": [{"order": 1, "task": task("Where you go?",
                                                                                      "Where are you going?")}]}]}},
               "lessons": {"1": {"blocks": [{"type": "TaskQuestion", "content": {"task": task("Go where", "Who")}}]}}}
    B.apply_fixes(payload)
    fixed = payload["practices"]["1"]["variants"][0]["tasks"][0]["task"]["question"]["variants"]
    assert [v["correct"] for v in fixed] == [False, True]
    untouched = payload["lessons"]["1"]["blocks"][0]["content"]["task"]["question"]["variants"]
    assert [v["correct"] for v in untouched] == [False, False]  # to'g'ri variant topilmadi — tegilmaydi
