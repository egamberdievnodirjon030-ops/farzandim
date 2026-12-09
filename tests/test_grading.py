"""Topshiriqlarni tekshirish va matndan import: barcha namuna topshiriqlar to'g'ri javob bilan o'tishi kerak."""
from farzandim.services import grading as G
from farzandim.services.seed import correct_answer, wrong_answer
from farzandim.services.seed_content import COURSES


def _tasks():
    for c in COURSES:
        for m in c["modules"]:
            for x in m["lessons"]:
                if x.get("tasks"):
                    parsed, errors = G.parse_tasks(x["tasks"])
                    assert not errors, (c["title"], x["title"], errors)
                    yield c, x, parsed


def test_seed_content_parses_and_grades():
    total = 0
    for c, x, parsed in _tasks():
        assert len(parsed) >= 5, x["title"]
        for i, p in enumerate(parsed):
            td = {"id": i + 1, **p}
            assert G.grade(td, correct_answer(td))["correct"], (x["title"], p["title"])
            assert not G.grade(td, wrong_answer(td))["correct"], (x["title"], p["title"])
            G.public_task(td)  # bolaga ko'rinishi xatosiz quriladi
            assert G.describe_solution(td)
        total += len(parsed)
    assert total >= 150


def test_import_all_types_and_extras():
    text = """? 7 × 8 = ?
= 56
* 7 × 8 = 56
# 2
@ jadval

? Juft sonlar
+ 4
+ 8
- 5

? 3 × 3 = 9
= to'g'ri

? Bo'sh joylar
~ 9 × 7 = [63], 63 : 9 = [7]
! 56, 8

? Tartiblang
> I like green apples
! red

? Juftini toping
cat = mushuk
dog = it
! sigir
"""
    parsed, errors = G.parse_tasks(text)
    assert not errors
    assert [p["type"] for p in parsed] == ["short", "multiple", "true_false", "fill_gaps", "word_order", "matching"]
    assert parsed[0]["points"] == 2 and parsed[0]["tags"] == "jadval"
    assert parsed[3]["data"]["extra_words"] == ["56", "8"]
    assert parsed[4]["data"]["distractors"] == ["red"]
    assert parsed[5]["data"]["distractors"] == ["sigir"]
    pub = G.public_task({"id": 1, **parsed[3]})
    assert sorted(pub["bank"]) == sorted(["63", "7", "56", "8"])


def test_import_errors_are_reported():
    _, errors = G.parse_tasks("? Savol\n+ \n")
    assert errors
    _, errors = G.parse_tasks("hech narsa")
    assert errors


def test_numeric_answers_are_lenient():
    assert G.same_answer("0,5", "0.5")
    assert G.same_answer("20 500", "20500")
    assert G.same_answer(" Five ", "five")
    assert not G.same_answer("51", "15")


def test_html_is_sanitized():
    html = G.clean_html('<p onclick="x()">Salom<script>alert(1)</script><a href="javascript:alert(1)">a</a></p>')
    assert "script" not in html and "onclick" not in html and "javascript" not in html
    assert G.text_to_html("Bir\n\n- a\n- b") == "<p>Bir</p><ul><li>a</li><li>b</li></ul>"
