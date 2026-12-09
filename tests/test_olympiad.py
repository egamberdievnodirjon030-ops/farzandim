"""Olimpiada masalalari: har bir javob ikkinchi, mustaqil usul bilan (to'liq saralash) qayta tekshiriladi.

``olympiad.py`` javobni o'z yechuvchisi bilan hisoblaydi; bu yerda esa (1) qo'lda yechilgan javoblar jadvali va
(2) boshqacha yozilgan saralash bilan solishtiriladi. Rasm (SVG) to'g'ri XML ekanligi, import formati, o'yinda
qiyinlik bo'yicha XP va «💡 Yordam» ham tekshiriladi.
"""
from __future__ import annotations

import itertools
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from farzandim.models import Course, Lesson, Media, Task
from farzandim.services import accounts as A
from farzandim.services import grading as G
from farzandim.services import olympiad as O
from farzandim.services.seed import correct_answer, wrong_answer

from .conftest import api
from .test_api import _course, _lesson_tasks, _new_family

# qo'lda (qog'ozda) yechilgan javoblar
EXPECTED = {
    "g2-shakllar": "uchburchak", "g2-piramida": 15, "g2-tosiq": 5, "g2-gildirak": O.CCW, "g2-tarozi": 4,
    "g2-raqamlar": 5, "g2-kvadratlar": 5, "g2-soat": "12:30", "g2-sakrash": 6, "g2-lenta": 3, "g2-gugurt": 16,
    "g2-zinapoya": 30,
    "g3-kopaytma": 3, "g3-kitob": 28, "g3-gildiraklar": ["1", "3", "5"], "g3-sudoku": 4, "g3-bayroq": 12,
    "g3-shilliqqurt": "9-kuni", "g3-kvadratlar": 8, "g3-avtobus": "3- va 4-bekat orasida",
    "g3-tarozi": "Quyon Mushuk Kuchuk Echki", "g3-daftar": "8 talik qadoqda", "g3-olmalar": 6, "g3-toshlar": "3 ta",
    "g3t-shakllar": "doira", "g3t-lenta": 15, "g3t-soat": "8:10", "g3t-raqamlar": 4, "g3t-sakrash": 10,
    "g3t-piramida": 7, "g3t-shisha": 15, "g3t-tarozi": 4, "g3t-tangalar": 6, "g3t-turnir": 10,
    "g4-burchak": 7, "g4-kalendar": "yakshanba", "g4-yuza": 14, "g4-kub": "4", "g4-kubiklar": 6, "g4-koprik": 17,
    "g4-avtobus": 10, "g4-gugurt": 22, "g4-piramida": 34, "g4-yollar": 20, "g4-rostgoy": "Faqat B", "g4-domino": 8,
    "g4t-burchak": 5, "g4t-raqamlar": 6, "g4t-varaq": 32, "g4t-lenta": 4, "g4t-qadoq": "6 talik qadoqda",
    "g4t-gildirak": O.CW, "g4t-sakrash": 12, "g4t-avtobus": "4- va 5-bekat orasida", "g4t-soat": "10:15",
    "g4t-kvadratlar": 14, "g4t-shilliqqurt": "6-kuni", "g4t-piramida": 4, "g4t-tarozi": 8, "g4t-idish": 31,
    "g4t-sudoku": 1, "g4t-qayiq": 9, "g4t-yongoq": 7, "g4t-toshlar": "2 ta", "g4t-domino": 13, "g4t-kubiklar": 17,
    "g5-ulush": "3/8", "g5-soat": "120°", "g5-yollar": 17, "g5-buklash": 8, "g5-rostgoy": "1", "g5-turnir": 7,
    "g5-gugurt": 21, "g5-kalendar": "dushanba", "g5-pullar": 12, "g5-fibonachchi": "1, 1, 2, 3, 5, 8, [13], [21], 34",
    "g5-kubiklar": 7, "g5-sehrli": 8,
    "g6-chegirma": "60 000 so'm", "g6-raqamlar": 6, "g6-soat": "105°", "g6-nisbat": 21, "g6-koprik": 19,
    "g6-oxirgi": "9", "g6-yuza": 24, "g6-ulush": 21, "g6-ortacha": 20, "g6-teskari": 36, "g6-tortburchak": 30,
    "g6-qator": "2, 3, 5, 9, 17, [33], [65]",
}


def test_every_answer_matches_hand_solution():
    qs = {q.key: q for q in O.all_questions()}
    assert set(qs) == set(EXPECTED)
    for key, want in EXPECTED.items():
        got = qs[key].answer
        assert (list(map(str, got)) if isinstance(got, list) else str(got)) == \
               (list(map(str, want)) if isinstance(want, list) else str(want)), key
    assert O.problems() == []


def test_structure_levels_and_tests():
    cs = {c["grade"]: c for c in O.courses()}
    assert sorted(cs) == [2, 3, 4, 5, 6]
    for c in cs.values():
        assert all(len(x["items"]) >= 6 for x in c["lessons"])
    # «Fikrlash testi»: 4-sinf — 10 oson + 5 o'rtacha + 5 qiyin, qiyinlik bo'yicha tartibda
    t4 = cs[4]["lessons"][-1]
    assert t4["mode"] == "exam" and [q.level for q in t4["items"]] == [1] * 10 + [2] * 5 + [3] * 5
    t3 = cs[3]["lessons"][-1]
    assert t3["mode"] == "exam" and [q.level for q in t3["items"]] == [1] * 5 + [2] * 3 + [3] * 2
    qs = O.all_questions()
    assert {q.kind for q in qs} == {"single", "multiple", "short", "order", "gaps"}
    assert sum(1 for q in qs if q.art) >= 70 and all(q.hint and q.explain for q in qs)


def test_import_text_round_trip_and_grading():
    for q in O.all_questions():
        tasks, errors = G.parse_tasks(q.text())
        assert not errors and len(tasks) == 1, q.key
        t = dict(tasks[0], id=1)
        assert t["level"] == q.level and t["hint"] == q.hint
        want = {"single": "single", "multiple": "multiple", "short": "short", "order": "word_order", "gaps": "fill_gaps"}
        assert t["type"] == want[q.kind], q.key
        assert G.grade(t, correct_answer(t))["correct"], q.key
        assert not G.grade(t, wrong_answer(t))["correct"], q.key
        pub = G.public_task(t)
        assert pub["level"] == q.level and pub["has_hint"] and "hint" not in pub
        if q.kind == "short":
            assert pub["numeric"], q.key  # o'yinda raqamli klaviatura chiqadi


def test_svg_pictures_are_valid():
    for q in O.all_questions():
        if not q.art:
            continue
        root = ET.fromstring(q.art)
        assert root.tag.endswith("svg") and int(root.get("width")) <= 700 and int(root.get("height")) <= 520, q.key
        assert "<script" not in q.art and "href" not in q.art, q.key


# ------------------------------------------------------------------ mustaqil saralash (boshqa usul)
def test_brute_force_cubes_magic_and_sudoku():
    seen = []  # (old ko'rinish, o'ng ko'rinish, kubiklar soni) — hamma 4^9 ta qurilma
    for flat in itertools.product(range(4), repeat=9):
        h = (flat[0:3], flat[3:6], flat[6:9])
        seen.append(([max(h[r][c] for r in range(3)) for c in range(3)], [max(row) for row in h], sum(flat)))
    for front, side, kind, want in (([2, 3, 1], [3, 1, 2], min, 6), ([3, 2, 2], [2, 3, 2], min, 7),
                                    ([2, 3, 3], [3, 1, 2], max, 17)):
        assert kind(n for f, sd, n in seen if f == front and sd == side) == want

    squares = [p for p in itertools.permutations(range(1, 10))
               if len({p[0] + p[1] + p[2], p[3] + p[4] + p[5], p[6] + p[7] + p[8], p[0] + p[3] + p[6], p[1] + p[4] + p[7],
                       p[2] + p[5] + p[8], p[0] + p[4] + p[8], p[2] + p[4] + p[6]}) == 1]
    assert len(squares) == 8 and sorted(map(list, squares)) == sorted(sum(m, []) for m in O.magic_squares())
    assert {p[8] for p in squares if p[1] == 7 and p[3] == 9} == {8}

    def latin(cells):
        rows = [p for p in itertools.permutations([1, 2, 3, 4])]
        out = []
        for grid in itertools.product(*[[r for r in rows if all(not isinstance(v, int) or v == r[i] for i, v in enumerate(row))]
                                        for row in cells]):
            if all(len({grid[r][c] for r in range(4)}) == 4 for c in range(4)) and \
               all(len({grid[r][c] for r in (br, br + 1) for c in (bc, bc + 1)}) == 4 for br in (0, 2) for bc in (0, 2)):
                out.append(grid)
        return out
    g3 = latin([[1, 2, "", 4], ["", "", 1, ""], ["", 1, "", ""], [4, "", "", 1]])
    g4 = latin([["", 4, "", ""], [1, "", "", 4], ["", "", 3, ""], [3, 2, "", ""]])
    assert len(g3) == 1 and g3[0][2][2] == 4
    assert len(g4) == 1 and g4[0][3][3] == 1


def test_brute_force_games_paths_and_crossings():
    # tosh o'yini: yutqazadigan holatlar ro'yxati orqali
    def losing(n, k, misere):
        lose = []
        for m in range(n + 1):
            if m == 0:
                lose.append(not misere)
            else:
                lose.append(all(not lose[m - t] for t in range(1, min(k, m) + 1)))
        return lose
    lo = losing(11, 3, False)
    assert [t for t in (1, 2, 3) if lo[11 - t]] == [3]
    lo = losing(15, 3, True)
    assert [t for t in (1, 2, 3) if lo[15 - t]] == [2]

    # domino: haqiqiy qoplashlarni sanash
    def tile(n):
        def go(filled):
            if len(filled) == 2 * n:
                return 1
            cell = min({(r, c) for r in range(2) for c in range(n)} - filled, key=lambda x: (x[1], x[0]))
            r, c = cell
            total = 0
            for other in ((r + 1, c), (r, c + 1)):
                if other[0] < 2 and other[1] < n and other not in filled:
                    total += go(filled | {cell, other})
            return total
        return go(frozenset())
    assert tile(5) == 8 and tile(6) == 13

    # yo'llar: hamma «o'ng/yuqori» ketma-ketliklarini sanash
    def paths(cols, rows, blocked=()):
        n = 0
        for moves in set(itertools.permutations("R" * cols + "U" * rows)):
            x = y = 0
            ok = True
            for m in moves:
                x, y = (x + 1, y) if m == "R" else (x, y + 1)
                ok &= (x, y) not in blocked
            n += ok
        return n
    assert paths(3, 3) == 20 and paths(4, 3, {(2, 1)}) == 17

    # ko'prik: hamma strategiyalarni chuqurlik bo'yicha qidirish
    def bridge(times):
        best = [10 ** 9]

        def go(left, t, depth):
            if t >= best[0] or depth > 9:
                return
            if not left:
                best[0] = t
                return
            for a, b in itertools.combinations(sorted(left), 2):
                rest = left - {a, b}
                if not rest:
                    go(rest, t + max(a, b), depth + 1)
                for back in sorted(set(times) - rest):
                    go(rest | {back}, t + max(a, b) + back, depth + 1)
        go(frozenset(times), 0, 0)
        return best[0]
    assert bridge([1, 3, 4, 8]) == 17 and bridge([2, 3, 5, 8]) == 19

    # qayiq: «d ta suzishda yetib borish mumkinmi?» — xotirali chuqur qidirish
    from functools import lru_cache

    def boat(weights, limit):
        people = frozenset(range(len(weights)))

        @lru_cache(None)
        def can(left, side, d):
            if not left and side == 1:
                return True
            if d == 0:
                return False
            here = left if side == 0 else people - left
            return any(can(frozenset(left - set(g) if side == 0 else left | set(g)), 1 - side, d - 1)
                       for k in range(1, len(here) + 1) for g in itertools.combinations(sorted(here), k)
                       if sum(weights[i] for i in g) <= limit)
        return next(d for d in range(1, 20) if can(people, 0, d))
    assert boat([80, 80, 40, 40], 80) == 9


def test_brute_force_small_facts():
    assert [d for d in range(10, 100) if (d // 10) * (d % 10) == 16] == [28, 44, 82]
    assert len([d for d in range(100, 1000) if sum(map(int, str(d))) == 3]) == 6
    # kalendar: 1-sanasi seshanba bo'lgan haqiqiy oy
    day1 = next(date(2026, m, 1) for m in range(1, 13) if date(2026, m, 1).weekday() == 1)
    assert O.WEEKDAYS[(day1 + timedelta(days=19)).weekday()] == "yakshanba"
    assert O.WEEKDAYS[date(2027, 2, 1).weekday()] == "dushanba"
    t = datetime(2026, 1, 1, 8, 40) + timedelta(minutes=95)
    assert (t.hour % 12, t.minute) == (10, 15)
    # kub yoyilmasi: «Z» qoidasi — 4 katakli zinaning chetlari qarama-qarshi
    net = [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2), (3, 2)]
    faces = O.cube_faces(net)
    for a, b in ((0, 3), (1, 4), (2, 5)):
        assert O.OPP[faces[net[a]]] == faces[net[b]]
    # tangalar: hamma kombinatsiyalarni sanash
    assert sum(1 for a in range(8) for b in range(4) for c in range(2) if a + 2 * b + 5 * c == 7) == 6
    assert sum(1 for a in range(11) for b in range(6) for c in range(3) if a + 2 * b + 4 * c == 10) == 12
    # rostgo'y-yolg'onchi: 4-sinf masalasi yagona yechimli
    sols = [t for t in itertools.product((1, 0), repeat=3)
            if (t[0] == (not t[1])) and (t[1] == (not t[2])) and (t[2] == (not t[0] and not t[1]))]
    assert sols == [(0, 1, 0)]
    assert pow(3, 2026, 10) == 9 and [3 ** k % 10 for k in range(1, 5)] == [3, 9, 7, 1]


# ------------------------------------------------------------------ baza, rasm fayllari va o'yin
async def test_seed_with_pictures(ctx, cfg, tmp_path):
    async with ctx.sessionmaker() as s:
        await A.create_staff(s, "teacher", "O'qituvchi", "900000077", "parol123")
        added = await O.seed_olympiad(s, cfg)
        await s.commit()
    assert added == len(O.all_questions())
    async with ctx.sessionmaker() as s:
        assert await O.seed_olympiad(s, cfg) == 0  # ikkinchi marta qo'shilmaydi
        grades = sorted(await s.scalars(select(Course.grade).where(Course.title.like("Olimpiada masalalari%"))))
        assert grades == [2, 3, 4, 5, 6]
        with_pic = list(await s.scalars(select(Task).where(Task.media_id.is_not(None))))
        assert len(with_pic) == sum(1 for q in O.all_questions() if q.art)
        m = await s.get(Media, with_pic[0].media_id)
        assert m.kind == "image" and (tmp_path / "media" / m.file_path).read_text().startswith("<svg")
        assert await s.scalar(select(func.count()).select_from(Task).where(Task.level.is_(None))) == 0
        exam = await s.scalar(select(Lesson).where(Lesson.title == "Fikrlash testi · 4-sinf"))
        assert exam.p_mode == "exam" and exam.p_time_min == 40 and not exam.p_shuffle_tasks


async def test_game_level_xp_and_hint(seeded, make_client):
    c, _ = await _new_family(make_client, grade=4)
    course = await _course(seeded, "Olimpiada masalalari · 4-sinf")
    o = await api(c, "GET", f"courses/{course.id}")
    first = o["modules"][0]["lessons"][0]["id"]
    tasks = await _lesson_tasks(seeded, first)
    aid = (await api(c, "POST", f"lessons/{first}/start"))["id"]
    game = await api(c, "GET", f"attempts/{aid}")
    assert [t["level"] for t in game["tasks"]] == [1, 1, 2, 2, 3, 3]
    assert all(t["has_hint"] and "hint" not in t for t in game["tasks"])

    hinted = game["tasks"][4]  # qiyin savol: 20 XP o'rniga 10
    h = await api(c, "POST", f"attempts/{aid}/hint/{hinted['id']}")
    assert h["hint"] == tasks[hinted["id"]]["hint"] and h["xp"] == 10
    again = await api(c, "GET", f"attempts/{aid}")
    assert again["tasks"][4]["hint"] == h["hint"]  # qayta ochilganda ham ko'rinadi

    gains = []
    for t in game["tasks"]:
        out = await api(c, "POST", f"attempts/{aid}/check/{t['id']}", json={"answer": correct_answer(tasks[t["id"]])})
        assert out["result"]["correct"], t["title"]
        gains.append(out["xp_gain"])
    # 10, 10, 15 (+5 combo), 15 (+5), 20 → yordam bilan 10 (+5), 20 (+5)
    assert gains == [10, 10, 20, 20, 15, 25]
    await api(c, "POST", f"attempts/{aid}/hint/{hinted['id']}", status=409)  # javob berilgan savol

    # imtihonda yordam yo'q
    ex = await _course(seeded, "Prezident maktabiga tayyorgarlik · 4-sinf")
    intro, exam = (await api(c, "GET", f"courses/{ex.id}"))["modules"][0]["lessons"]
    await api(c, "POST", f"lessons/{intro['id']}/read")
    eid = (await api(c, "POST", f"lessons/{exam['id']}/start"))["id"]
    et = (await api(c, "GET", f"attempts/{eid}"))["tasks"][0]
    await api(c, "POST", f"attempts/{eid}/hint/{et['id']}", status=400)
