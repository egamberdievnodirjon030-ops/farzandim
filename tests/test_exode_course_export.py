"""Exode kurs eksporti (``exode-course-export``) → Ta'lim bo'limi.

Namuna Exode'ning haqiqiy kurs eksporti shaklida: tuzilma tekis ``items`` ro'yxatida (``parentId``), dars kontenti
``lessons`` lug'atida, mashqlar ``practices`` lug'atida (variantlar → ``{"order", "task"}`` o'ramlari).
Tekshiriladi: modul va darslar Exode tartibida, modulning o'z kontenti uning birinchi darsi bo'lishi, ichma-ich va
egasiz darslar, biriktirilgan fayllar, yulduzlar, faqat faol variant, barcha savol turlari (Single, Multiple, Boolean,
Short, FillSpaces, Arrange, Mapping, Detailed, Audio), izohlar va savol ichidagi rasm.
"""
from __future__ import annotations

import copy

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from sqlalchemy import select

from lisanbot.models import LmsCourse, LmsModule, Material
from lisanbot.services import exode as X
from lisanbot.services import lms as L
from lisanbot.services import lms_grading as G

from .test_exode import FakeFetch, _lesson, _owner


def ej(*texts: str) -> dict:
    return {"time": 0, "version": "2.30", "blocks": [{"type": "paragraph", "data": {"text": t}} for t in texts]}


def wrap(order: int, task: dict) -> dict:
    return {"order": order, "task": task}


SKIP1, SKIP2, SKIP3 = "|_[skip:aaa-1]_|", "|_[skip:bbb-2]_|", "|_[skip:ccc-3]_|"

TASKS = [
    wrap(3, {"answerType": "Boolean", "title": "The Constitution is the supreme law", "maxPoint": 1,
             "question": {"variants": [{"text": "True", "correct": True}, {"text": "False", "correct": False}]}}),
    wrap(1, {"answerType": "Single", "title": "Who has the power to print money", "maxPoint": 1,
             "question": {"variants": [{"text": "The states", "correct": False},
                                       {"text": "Only the U.S. government", "correct": False}]}}),
    wrap(2, {"answerType": "Multiple", "title": "Name two branches", "maxPoint": 2,
             "explanationBlocks": [{"type": "EditorJsBlock", "content": ej("Legislative, executive, judicial")}],
             "question": {"variants": [{"text": "Legislative", "correct": True}, {"text": "Army", "correct": False},
                                       {"text": "Judicial", "correct": True}]}}),
    wrap(4, {"answerType": "Boolean", "title": "Who was the first President?",
             "question": {"variants": [{"text": "George Washington", "correct": True},
                                       {"text": "Abraham Lincoln", "correct": False}]}}),
    wrap(5, {"answerType": "Short", "title": "What is the capital?",
             "question": {"checking": {"caseSensitive": True, "correctAnyUserAnswer": False},
                          "variants": [{"text": "Washington, D.C.", "correct": True}, {"text": "DC", "correct": True}]}}),
    wrap(6, {"answerType": "Short", "title": "Write your name",
             "question": {"checking": {"caseSensitive": False, "correctAnyUserAnswer": True},
                          "variants": [{"text": "John", "correct": True}]}}),
    wrap(7, {"answerType": "FillSpaces", "title": "Fill in the blanks",
             "question": {"textWithSkips": f"We elect a U.S. Senator for {SKIP1} years [six].",
                          "skips": [{"uuid": SKIP1, "text": "six", "type": "input",
                                     "words": [{"text": "six", "correct": True}, {"text": "6", "correct": True}]}]}}),
    wrap(8, {"answerType": "FillSpaces", "title": "Choose the word",
             "question": {"textWithSkips": f"The President lives in the {SKIP2}.",
                          "skips": [{"uuid": SKIP2, "type": "select",
                                     "words": [{"text": "White House", "correct": True},
                                               {"text": "Capitol", "correct": False}]}]}}),
    wrap(9, {"answerType": "Arrange", "title": "Put the words in place",
             "question": {"textWithSkips": f"{SKIP1} people {SKIP3}",
                          "skips": [{"uuid": SKIP1, "text": "We the"}, {"uuid": SKIP3, "text": "of the United States"}],
                          "fakeSkips": [{"text": "King"}]}}),
    wrap(10, {"answerType": "Mapping", "title": "Match",
              "question": {"variants": [{"first": {"text": "Speaker"}, "second": {"text": "House"}},
                                        {"first": {"text": "Chief Justice"}, "second": {"text": "Supreme Court"}},
                                        {"first": {"text": ""}, "second": {"text": "Senate"}}]}}),
    wrap(11, {"answerType": "Detailed", "title": "Why do you want to be a citizen?", "contentTypes": ["Text", "Image"],
              "blocks": [{"type": "EditorJsBlock", "order": 1, "content": {"blocks": [
                  {"type": "paragraph", "data": {"text": "Look at the flag"}},
                  {"type": "image", "data": {"file": {"location": "https://cdn.exode.biz/u/flag photo.png",
                                                      "meta": {"originalName": "flag.png"}}}}]}}]}),
    wrap(12, {"answerType": "Audio", "title": "Read aloud"}),
]

EXPORT = {
    "format": "exode-course-export", "exportedAt": "2026-12-01T10:00:00Z",
    "course": {"id": 3380, "name": "ENGLISH FOR U.S CITIZENSHIP", "description": "Interview preparation"},
    "summary": {"modules": 3, "lessons": 4},
    "items": [
        # tartib aralash keladi — ``order`` bo'yicha saralanadi
        {"id": 20, "name": "Module 2: History", "order": 5, "parentId": None, "isPublished": True,
         "withContent": True, "withPractice": False},
        {"id": 11, "name": "Lesson 1.1: Principles", "order": 2, "parentId": 10, "isPublished": True,
         "withContent": True, "withPractice": True},
        {"id": 10, "name": "Module 1: Government", "order": 1, "parentId": None, "isPublished": True,
         "withContent": False, "withPractice": False},
        {"id": 12, "name": "Lesson 1.2: Draft", "order": 3, "parentId": 10, "isPublished": False,
         "withContent": True, "withPractice": False},
        {"id": 21, "name": "Lesson 2.1: Colonial period", "order": 6, "parentId": 20, "isPublished": True},
        {"id": 22, "name": "Lesson 2.1.a: Deep", "order": 7, "parentId": 21, "isPublished": True},
        # modul sahifasi Exode'da o'chirilgan (withContent: false) — ichidagi kontent o'quvchiga ko'rinmaydi
        {"id": 30, "name": "Module 3: Empty", "order": 8, "parentId": None, "isPublished": False,
         "withContent": False, "withPractice": False},
        {"id": 99, "name": "Lost lesson", "order": 9, "parentId": 777, "isPublished": True},
    ],
    "lessons": {
        "11": {"description": "Read and answer", "settings": {"starsForCompletion": 10},
               "medias": [{"name": "civics.pdf", "storage": {"location": "https://cdn.exode.biz/m/civics 100.pdf",
                                                            "meta": {"originalName": "100 civics.pdf",
                                                                     "mimeType": "application/pdf"}}},
                          {"name": "old.doc", "storage": {"location": "https://cdn.exode.biz/m/old.doc"}}],
               "blocks": [
                   {"type": "Divider", "order": 4, "id": 4, "title": "", "content": {}},
                   {"type": "EditorJsBlock", "order": 1, "id": 1, "title": "Principles",
                    "content": {"blocks": [{"type": "paragraph", "data": {"text": "The <b>Constitution</b>"}},
                                           {"type": "image", "data": {"file": {
                                               "location": "https://cdn.exode.biz/u/const.png",
                                               "meta": {"originalName": "constitution.png"}}}}]}},
                   {"type": "Audio", "order": 2, "id": 2, "title": "Listen",
                    "content": {"location": "https://cdn.exode.biz/a/q1.mp3", "meta": {"originalName": "Q1.mp3"}}},
                   {"type": "TaskQuestion", "order": 3, "id": 3, "title": "",
                    "content": {"task": TASKS[0]["task"], "messages": {"correct": "Yes!", "incorrect": "Read again"}}},
                   {"type": "Checklist", "order": 5, "id": 5, "title": "", "content": {"items": [{"text": ""}]}},
                   {"type": "Pdf", "order": 6, "id": 6, "title": "Handout",
                    "content": {"location": "https://cdn.exode.biz/f/handout.pdf"}},
               ]},
        "12": {"description": "", "settings": {"starsForCompletion": 10},
               "blocks": [{"type": "EditorJsBlock", "order": 1, "content": ej("Draft text")},
                          # sarlavhali blok rasm bilan boshlanadi — sarlavha rasmga o'tadi
                          {"type": "EditorJsBlock", "order": 2, "title": "Vocabulary", "content": {"blocks": [
                              {"type": "image", "data": {"file": {"url": "https://cdn.exode.biz/u/v.png"}}},
                              {"type": "paragraph", "data": {"text": "Words"}}]}},
                          # ichi bo'sh, faqat sarlavha — bo'lim ajratgich
                          {"type": "EditorJsBlock", "order": 3, "title": "Work zone",
                           "content": {"time": 0, "blocks": [], "version": "2.29.1"}},
                          {"type": "Audio", "order": 4, "title": "", "content": {}}]},
        "30": {"blocks": [{"type": "EditorJsBlock", "order": 1, "content": ej("Hidden")}]},
        "20": {"description": "", "settings": {"starsForCompletion": 5},
               "blocks": [{"type": "EditorJsBlock", "order": 1, "content": ej("History intro")}]},
        "21": {"description": "", "settings": {"starsForCompletion": 10},
               "blocks": [{"type": "EditorJsBlock", "order": 1, "content": ej("Colonists")}]},
        "22": {"blocks": [{"type": "EditorJsBlock", "order": 1, "content": ej("Deep")}]},
        "99": {"blocks": [{"type": "EditorJsBlock", "order": 1, "content": ej("Lost")}]},
    },
    "practices": {
        "12": {"questionMode": "List", "resultMode": "ShowCorrect", "variants": [{"active": True, "order": 1, "tasks": [
            wrap(1, {"answerType": "Single", "title": "Enter the question title",
                     "question": {"variants": [{"text": "", "correct": True}, {"text": "", "correct": False}]}})]}]},
        "11": {"questionMode": "List", "resultMode": "ShowCorrect", "description": "Answer all questions",
               "passThreshold": 80, "maxAttempts": None, "timeLimitInMinutes": None, "deadlineInDays": None,
               "starsPerTaskPoint": 2,
               "variants": [
                   {"active": False, "order": 0, "tasks": [wrap(1, {"answerType": "Single", "title": "OLD",
                                                                    "question": {"variants": []}})]},
                   {"active": True, "order": 1, "tasks": TASKS},
               ]},
    },
}


def _tasks_by_title(lesson: dict) -> dict:
    return {t["title"].split("\n")[0]: t for t in lesson["tasks"]}


# =================================================================================== o'girish
def test_course_export_structure_in_exode_order():
    [course] = X.courses_from_payload(copy.deepcopy(EXPORT))
    rep = X.Report()
    conv = X.convert_course(course, rep)
    assert conv["source"] == "exode:3380" and conv["title"] == "ENGLISH FOR U.S CITIZENSHIP"
    assert conv["stars"] == {"stars_per_lesson": 10, "stars_per_point": 2}
    outline = [(m["title"], m["status"], [(x["title"], x["status"]) for x in m["lessons"]]) for m in conv["modules"]]
    assert outline == [
        ("Module 1: Government", "published", [("Lesson 1.1: Principles", "published"),
                                               ("Lesson 1.2: Draft", "draft")]),
        # modulning o'z kontenti — birinchi dars; ichma-ich dars shu modulga
        ("Module 2: History", "published", [("Module 2: History", "published"),
                                            ("Lesson 2.1: Colonial period", "published"),
                                            ("Lesson 2.1.a: Deep", "published")]),
        ("Module 3: Empty", "draft", []),
        ("Boshqa darslar", "published", [("Lost lesson", "published")]),
    ]
    les = conv["modules"][0]["lessons"][0]
    # bloklar ``order`` bo'yicha; bo'sh chek-list tashlandi
    assert [b["type"] for b in les["blocks"]] == ["text", "text", "image", "audio", "quiz", "divider", "files"]
    assert les["blocks"][2]["fetch"]["name"] == "constitution.png"
    assert les["blocks"][3]["fetch"]["name"] == "Q1.mp3"
    quiz = les["blocks"][4]["data"]["task"]
    assert quiz["type"] == "true_false" and quiz["data"] == {"correct": True}
    assert quiz["explanation"] == "To'g'ri bo'lsa: Yes!\nNoto'g'ri bo'lsa: Read again"
    assert les["pinned"] == [
        {"url": "https://cdn.exode.biz/m/civics 100.pdf", "name": "100 civics.pdf", "kind": "document"},
        {"url": "https://cdn.exode.biz/m/old.doc", "name": "old.doc", "kind": "document"}]
    p = les["practice"]
    assert p["p_enabled"] and p["p_mode"] == "learning" and p["p_display"] == "list" and p["p_pass"] == 80
    assert p["p_description"] == "Answer all questions" and p["p_shuffle_options"] is False
    assert any("chek-list" in w for w in rep.warnings)
    assert any("Module 3: Empty" in w and "yashirilgan" in w for w in rep.warnings)
    draft = conv["modules"][0]["lessons"][1]
    assert [(b["type"], b["data"].get("title", "")) for b in draft["blocks"]] == [
        ("text", ""), ("image", "Vocabulary"), ("text", ""), ("divider", "Work zone")]
    # to'ldirilmagan savol (variantlari bo'sh) — o'tkazib yuborildi, amaliyot o'chiq
    assert draft["tasks"] == [] and draft["practice"]["p_enabled"] is False
    assert any("to'ldirilmagan" in w for w in rep.warnings) and any("audio bloki" in w for w in rep.warnings)


def test_course_export_task_types():
    [course] = X.courses_from_payload(copy.deepcopy(EXPORT))
    rep = X.Report()
    les = X.convert_course(course, rep)["modules"][0]["lessons"][0]
    # faqat faol variant, savollar ``order`` bo'yicha
    assert len(les["tasks"]) == 12 and {t["variant"] for t in les["tasks"]} == {1}
    assert [t["title"].split("\n")[0] for t in les["tasks"]][:3] == [
        "Who has the power to print money", "Name two branches", "The Constitution is the supreme law"]
    t = _tasks_by_title(les)
    money = t["Who has the power to print money"]
    assert money["type"] == "single" and money["data"]["correct"] == "o1"
    assert any("print money" in w and "belgilanmagan" in w for w in rep.warnings)
    branches = t["Name two branches"]
    assert branches["type"] == "multiple" and branches["data"]["correct"] == ["o1", "o3"] and branches["points"] == 2
    assert branches["explanation"] == "Legislative, executive, judicial"
    assert t["The Constitution is the supreme law"]["type"] == "true_false"
    # «Boolean», lekin variantlari to'g'ri/noto'g'ri emas — bitta javobli savol
    first = t["Who was the first President?"]
    assert first["type"] == "single" and first["data"]["correct"] == "o1"
    assert [o["text"] for o in first["data"]["options"]] == ["George Washington", "Abraham Lincoln"]
    cap = t["What is the capital?"]
    assert cap["type"] == "short" and cap["data"] == {"accepted": ["Washington, D.C.", "DC"],
                                                      "case_sensitive": True, "manual_if_wrong": False}
    name = t["Write your name"]
    assert name["data"]["manual_if_wrong"] is True and name["data"]["case_sensitive"] is False
    fill = t["Fill in the blanks"]
    assert fill["type"] == "fill_gaps"
    assert fill["data"] == {"text": "We elect a U.S. Senator for [six|6] years (six).", "mode": "input",
                            "extra_words": []}
    sel = t["Choose the word"]
    assert sel["data"] == {"text": "The President lives in the [White House].", "mode": "bank",
                           "extra_words": ["Capitol"]}
    arr = t["Put the words in place"]
    assert arr["type"] == "fill_gaps" and arr["data"] == {"text": "[We the] people [of the United States]",
                                                          "mode": "bank", "extra_words": ["King"]}
    match = t["Match"]
    assert match["type"] == "matching" and match["data"] == {
        "pairs": [{"left": "Speaker", "right": "House"}, {"left": "Chief Justice", "right": "Supreme Court"}],
        "distractors": ["Senate"]}
    essay = t["Why do you want to be a citizen?"]
    assert essay["type"] == "essay" and essay["data"] == {"allow_file": True}
    assert "Look at the flag" in essay["title"]
    assert essay["fetch"] == {"url": "https://cdn.exode.biz/u/flag photo.png", "name": "flag.png", "kind": "image"}
    assert t["Read aloud"]["type"] == "speaking"
    # bizning baholash bilan to'g'ri javob — to'g'ri (bo'sh joylar va muqobillar tanildi)

    def grade(k, ans):
        tt = t[k]
        return G.grade({"type": tt["type"], "data": G.normalize_data(tt["type"], tt["data"]), "points": 1}, ans)

    assert grade("Fill in the blanks", {"gaps": ["6"]})["correct"]
    assert grade("Choose the word", {"gaps": ["White House"]})["correct"]
    assert not grade("Choose the word", {"gaps": ["Capitol"]})["correct"]
    assert grade("Put the words in place", {"gaps": ["We the", "of the United States"]})["correct"]
    assert grade("What is the capital?", {"text": "DC"})["correct"]
    assert not grade("What is the capital?", {"text": "dc"})["correct"]  # katta-kichik harf farqlanadi


def test_course_export_summary():
    [s] = X.summary(X.courses_from_payload(copy.deepcopy(EXPORT)))
    assert (s["modules"], s["lessons"], s["tasks"]) == (4, 6, 12)
    # 2 rasm + audio + pdf blok + 2 biriktirilgan + savoldagi rasm
    assert s["media"] == 7


# =================================================================================== yozish
async def test_course_export_import_writes_course(ctx, team):
    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        fetch = FakeFetch()
        rep = await X.import_payload(s, owner, copy.deepcopy(EXPORT), fetch=fetch, publish=True)
        assert rep.counts["courses"] == 1 and rep.counts["modules"] == 4 and rep.counts["lessons"] == 6
        assert rep.counts["tasks"] == 12
        c = await s.scalar(select(LmsCourse).where(LmsCourse.source == "exode:3380"))
        assert c.status == "published" and c.gamification and c.stars_per_lesson == 10 and c.stars_per_point == 2
        mods = list(await s.scalars(select(LmsModule).where(LmsModule.course_id == c.id).order_by(LmsModule.position)))
        assert [m.title for m in mods] == ["Module 1: Government", "Module 2: History", "Module 3: Empty",
                                           "Boshqa darslar"]
        assert mods[2].status == "draft"
        les = await _lesson(s, "Lesson 1.1: Principles")
        assert les.p_enabled and les.p_display == "list" and les.p_pass == 80
        # .pdf yuklandi → «Biriktirilgan fayllar»; .doc yuklanmadi → dars oxirida havola tugmasi
        assert len(les.pinned) == 1
        pinned = await s.get(Material, les.pinned[0])
        assert pinned.file_name == "100 civics.pdf"
        blocks = await L.lesson_blocks(s, les.id)
        assert blocks[-1].type == "button" and blocks[-1].data["url"].endswith("/m/old.doc")
        assert (await _lesson(s, "Lesson 1.2: Draft")).status == "draft"
        tasks = await L.lesson_tasks(s, les.id)
        assert [t.type for t in tasks] == ["single", "multiple", "true_false", "single", "short", "short",
                                           "fill_gaps", "fill_gaps", "fill_gaps", "matching", "essay", "speaking"]
        essay = tasks[10]
        assert essay.media_id and (await s.get(Material, essay.media_id)).file_name == "flag.png"
        assert ("https://cdn.exode.biz/u/flag photo.png", "flag.png", "image") in fetch.calls


# =================================================================================== fayl yuklovchi
@pytest.fixture
async def flaky_server():
    hits: dict[str, int] = {}

    async def handler(request):
        name = request.match_info["name"]
        hits[name] = hits.get(name, 0) + 1
        if name.startswith("flaky") and hits[name] == 1:
            return web.Response(status=503)
        return web.Response(body=b"%PDF-1.4 demo", content_type="application/pdf")

    app = web.Application()
    app.router.add_get("/f/{name}", handler)
    srv = TestServer(app)
    await srv.start_server()
    yield str(srv.make_url("/")), hits
    await srv.close()


async def test_fetcher_spaces_and_retry(ctx, team, flaky_server):
    base, hits = flaky_server
    async with ctx.sessionmaker() as s:
        owner = await _owner(s, team)
        f = X.MediaFetcher(ctx, owner, allow_private=True)
        f.backoff = 0.01
        try:
            # nomida bo'sh joy bor — to'g'ri kodlanadi; birinchi urinishda 503 — qayta urinib yuklanadi
            mid = await f(s, base + "f/flaky civics 100.pdf", "100 civics.pdf", "document")
            assert mid and hits["flaky civics 100.pdf"] == 2
            assert (await s.get(Material, mid)).file_name == "100 civics.pdf"
        finally:
            await f.close()


def test_lesson_question_moves_to_practice_and_review_rule():
    """Dars ichidagi moslashtirish savoli amaliyotning har bir varianti oxiriga o'tadi; turi yo'q savol tashlanadi."""
    mapping = {"answerType": "Mapping", "title": "Match the words", "question": {"variants": [
        {"first": {"text": "cat"}, "second": {"text": "mushuk"}},
        {"first": {"text": "dog"}, "second": {"text": "it"}}, {"second": {"text": "ot"}}]}}
    lesson = {"name": "Texting on the run", "blocks": [
        {"type": "TaskQuestion", "order": 1, "title": "", "content": {"task": mapping,
                                                                      "messages": {"correct": "Barakalla"}}},
        {"type": "TaskQuestion", "order": 2, "title": "Savol", "content": {"task": {"title": "", "question": {}}}},
        {"type": "ChatMessage", "order": 3, "content": {"senderName": "Lisan Academy",
                                                        "messages": [{"text": "Salom!"}]}},
    ], "practice": {"questionMode": "List", "variants": [
        {"active": True, "order": 1, "tasks": [wrap(1, {"answerType": "Detailed", "title": "Write a text",
                                                        "reviewInstruction": "Kamida 5 gap, xatosiz",
                                                        "contentTypes": ["Text"]})]},
        {"active": True, "order": 2, "tasks": [wrap(1, {"answerType": "Detailed", "title": "Write a story"})]}]}}
    rep = X.Report()
    les = X.convert_lesson(lesson, rep)
    assert [(b["type"], b["data"]["tone"]) for b in les["blocks"]] == [("message", "info")]
    assert [(t["variant"], t["type"], t["title"]) for t in les["tasks"]] == [
        (1, "essay", "Write a text"), (2, "essay", "Write a story"),
        (1, "matching", "Match the words"), (2, "matching", "Match the words")]
    essay, _, moved, _ = les["tasks"]
    assert essay["explanation"] == "Baholash mezoni: Kamida 5 gap, xatosiz"
    assert moved["data"]["distractors"] == ["ot"] and moved["explanation"] == "Barakalla"
    norm = G.normalize_data("matching", moved["data"])
    assert G.grade({"type": "matching", "data": norm, "points": 1}, {"pairs": {"p1": "p1", "p2": "p2"}})["correct"]
    assert any("amaliyot oxiriga" in w for w in rep.warnings)
    assert any("bo'sh savol bloki «Savol»" in w for w in rep.warnings)

    # amaliyoti yo'q dars — savol uchun amaliyot ochiladi
    rep = X.Report()
    les = X.convert_lesson({"name": "Dars", "blocks": lesson["blocks"][:1]}, rep)
    assert les["blocks"] == [] and les["practice"]["p_enabled"] is True and les["practice"]["p_display"] == "list"
    assert [(t["variant"], t["type"]) for t in les["tasks"]] == [(1, "matching")]


def test_broken_element_does_not_stop_import(monkeypatch):
    """Bitta g'alati element, blok yoki savol butun importni to'xtatmaydi (ogohlantirish bilan)."""
    ej_html, conv_task, conv_block = X._ej_html, X.convert_task, X.convert_block

    def bad_html(t, d):
        if t == "weird":
            raise ValueError("buzuq")
        return ej_html(t, d)

    def bad_task(t, report):
        if "Broken" in str(t):
            raise KeyError("question")
        return conv_task(t, report)

    def bad_block(b, report):
        if b.get("type") == "Strange":
            raise TypeError("buzuq blok")
        return conv_block(b, report)

    monkeypatch.setattr(X, "_ej_html", bad_html)
    monkeypatch.setattr(X, "convert_task", bad_task)
    monkeypatch.setattr(X, "convert_block", bad_block)
    doc = {"blocks": [{"type": "paragraph", "data": {"text": "Salom"}}, {"type": "weird", "data": {}},
                      {"type": "paragraph", "data": {"text": "Xayr"}}]}
    lesson = {"name": "Dars", "blocks": [{"type": "EditorJsBlock", "order": 1, "content": doc},
                                         {"type": "Strange", "order": 2, "content": {}}],
              "practice": {"variants": [{"order": 1, "tasks": [
                  wrap(1, {"answerType": "Single", "title": "Broken one", "question": {}}),
                  wrap(2, {"answerType": "Short", "title": "Fine", "question": {"variants": [{"text": "ok"}]}})]}]}}
    rep = X.Report()
    les = X.convert_lesson(lesson, rep)
    assert [b["type"] for b in les["blocks"]] == ["text"] and "Xayr" in les["blocks"][0]["data"]["html"]
    assert [(t["type"], t["title"]) for t in les["tasks"]] == [("essay", "Broken one"), ("short", "Fine")]
    assert sum("o'qilmadi" in w for w in rep.warnings) == 3
