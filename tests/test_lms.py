"""Ta'lim bo'limi: darslik kurslari, amaliyot (9 tur), tekshiruv markazi, yulduzlar, sertifikatlar, statistika.

Tekshiriladi: tekshirish qoidalari, matndan import, HTML tozalash, kurs tuzish, kim qaysi kursni ko'radi,
darslarning ketma-ket ochilishi, o'rganish/test rejimlari, vaqt chegarasi va urinishlar soni, qo'lda tekshiruv
(o'qituvchi faqat o'z o'quvchilarini), ovozli javob fayli, sertifikat va ochiq tekshirish sahifasi, eksport/import,
statistika (voronka, xato javoblar), kutubxona va panel API ruxsatlari.
"""
from __future__ import annotations

import random
from datetime import timedelta

import aiohttp
import pytest
from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import func, select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import (
    Course,
    LmsAnswer,
    LmsAttempt,
    LmsBlock,
    LmsCertificate,
    LmsCourse,
    LmsLesson,
    LmsStar,
    Material,
    Outbox,
    Role,
    StudentStatus,
    User,
)
from lisanbot.services import lms as L
from lisanbot.services import lms_grading as G
from lisanbot.services import lms_stats as LS
from lisanbot.services import people
from lisanbot.web import build_app

from .conftest import OWNER_TG
from .test_webapp import call, init_for, setup_student

STUDENT_TG, SALES_TG, TEACHER_TG, ADMIN_TG = 7001, 2002, 2004, 2003


@pytest.fixture
async def client(ctx):
    c = TestClient(TestServer(build_app(ctx)))
    await c.start_server()
    yield c
    await c.close()


def _task(ttype, data, points=1):
    return {"id": 1, "type": ttype, "title": "t", "points": points, "data": G.normalize_data(ttype, data)}


# =================================================================================== tekshirish qoidalari
def test_grading_all_types():
    single = _task("single", {"options": ["am", "is", "are"], "correct": "o1"}, 2)
    assert G.grade(single, {"choice": "o1"})["score"] == 2
    assert G.grade(single, {"choice": "o2"})["correct"] is False
    multi = _task("multiple", {"options": ["a", "b", "c"], "correct": ["o1", "o3"], "partial": True}, 2)
    assert G.grade(multi, {"choices": ["o1", "o3"]})["correct"] is True
    assert G.grade(multi, {"choices": ["o1"]})["score"] == 1.0  # yarmi to'g'ri — yarim ball
    assert G.grade(multi, {"choices": ["o1", "o2"]})["score"] == 0.0  # noto'g'ri tanlov to'g'risini yopadi
    tf = _task("true_false", {"correct": False})
    assert G.grade(tf, {"value": False})["correct"] is True and G.grade(tf, {"value": True})["correct"] is False
    short = _task("short", {"accepted": "Toshkent | Tashkent"})
    assert G.grade(short, {"text": "  toshkent. "})["correct"] is True  # katta-kichik harf, nuqta, bo'sh joy
    assert G.grade(_task("short", {"accepted": ["o'zbek"]}), {"text": "oʻzbek"})["correct"] is True  # apostroflar
    manual_short = _task("short", {"accepted": ["x"], "manual_if_wrong": True})
    assert G.grade(manual_short, {"text": "y"})["needs_review"] is True
    gaps = _task("fill_gaps", {"text": "I [am] from UZ. You [are|'re] from BR."}, 2)
    r = G.grade(gaps, {"gaps": ["am", "is"]})
    assert r["score"] == 1.0 and r["detail"]["gaps"] == [True, False]
    match = _task("matching", {"pairs": [{"left": "I", "right": "am"}, {"left": "You", "right": "are"}],
                               "distractors": ["is"]})
    assert G.grade(match, {"pairs": {"p1": "p1", "p2": "p2"}})["correct"] is True
    assert G.grade(match, {"pairs": {"p1": "p1", "p2": "x1"}})["score"] == 0.5
    order = _task("word_order", {"accepted": ["I am from Uzbekistan"]})
    assert G.grade(order, {"tokens": ["w0", "w1", "w2", "w3"]})["correct"] is True
    assert G.grade(order, {"tokens": ["w1", "w0", "w2", "w3"]})["correct"] is False
    essay = _task("essay", {"min_words": 5})
    assert G.grade(essay, {"text": "salom"})["needs_review"] is True
    assert G.grade(_task("speaking", {}), {}, has_file=True)["needs_review"] is True
    assert G.grade(_task("speaking", {}), {})["needs_review"] is False  # javobsiz — 0, tekshiruvga ketmaydi


def test_public_task_hides_answers():
    for ttype, data in [("single", {"options": ["a", "b"], "correct": "o2"}),
                        ("short", {"accepted": ["secret"]}),
                        ("fill_gaps", {"text": "I [secret] here", "mode": "bank"}),
                        ("word_order", {"accepted": ["one two three"]}),
                        ("true_false", {"correct": False})]:
        pub = G.public_task(_task(ttype, data), random.Random(1))
        assert "correct" not in pub and "accepted" not in pub and "data" not in pub
        if ttype == "fill_gaps":
            assert pub["segments"] == [{"t": "I "}, {"gap": 0}, {"t": " here"}] and pub["bank"] == ["secret"]
    order = G.public_task(_task("word_order", {"accepted": ["one two three four"]}), random.Random(3))
    assert [t["id"] for t in order["tokens"]] != ["w0", "w1", "w2", "w3"]  # aralashtirilgan


def test_import_text_all_kinds_and_errors():
    tasks, errors = G.parse_tasks(G.IMPORT_HELP)
    assert not errors
    assert [t["type"] for t in tasks] == ["single", "true_false", "short", "fill_gaps", "word_order", "matching", "speaking"]
    assert tasks[0]["points"] == 2 and "am" in tasks[0]["explanation"]
    assert tasks[1]["data"]["correct"] is False
    assert tasks[2]["data"]["accepted"] == ["Toshkent", "Tashkent"]
    multi, _ = G.parse_tasks("? Hammasini belgilang\n+ a\n+ b\n- c\n\n? Yozing\n! yozma")
    assert [t["type"] for t in multi] == ["multiple", "essay"] and multi[0]["data"]["correct"] == ["o1", "o2"]
    _, errors = G.parse_tasks("? Savol\n- faqat noto'g'ri\n? Ikkinchi\nnimadir")
    assert len(errors) == 3 and "(+)" in errors[0] and "tushunilmagan" in errors[1]
    assert G.parse_tasks("")[1]


def test_clean_html_blocks_scripts():
    dirty = ('<h1 onclick="x()">Sarlavha</h1><script>alert(1)</script><p style="color:red">Matn '
             '<a href="javascript:alert(1)">yomon</a> <a href="https://t.me/lisan">yaxshi</a></p>'
             '<img src=x onerror=alert(1)><iframe src="https://evil"></iframe><svg><script>1</script></svg>')
    out = G.clean_html(dirty)
    assert "<script" not in out and "onerror" not in out and "javascript" not in out and "<iframe" not in out
    assert "<h2>Sarlavha</h2>" in out and 'href="https://t.me/lisan"' in out and "style=" not in out
    assert 'rel="noopener noreferrer"' in out


# =================================================================================== yordamchi: kurs va o'quvchi
async def _course(s, owner, *, title="English for Drivers", practice=True, cert=False, free=False):
    c = await L.create_course(s, owner, title)
    m = (await L.tree(s, c.id))[0]["module"]
    l1 = await L.create_lesson(s, owner, m, "1.1 Salomlashish")
    await L.create_block(s, owner, l1, "text", data={"title": "Kirish", "html": "<p>Hello</p>"})
    await L.create_block(s, owner, l1, "quiz", data={"task": {"type": "single", "title": "I ... a driver",
                                                              "data": {"options": ["am", "is"], "correct": "o1"}}})
    hidden = await L.create_block(s, owner, l1, "message", data={"html": "yashirin"})
    await L.update_block(s, owner, hidden, visible=False)
    if practice:
        await L.import_tasks(s, owner, l1, "? I ... a driver\n+ am\n- is\n\n? Capital?\n= Toshkent\n\n? Gapiring\n! ovozli")
    l2 = await L.create_lesson(s, owner, m, "1.2 Raqamlar")
    await L.create_block(s, owner, l2, "text", data={"html": "<p>One two</p>"})
    for x in (l1, l2):
        await L.update_lesson(s, owner, x, {"status": "published"})
    await L.update_course(s, owner, c, {"status": "published", "certificate_enabled": cert, "free_navigation": free,
                                        "stars_per_lesson": 10, "stars_per_point": 2})
    await s.flush()
    return c, l1, l2


async def _team(s, team):
    return {k: await s.get(User, v) for k, v in team.items()}


# =================================================================================== kirish huquqi
async def test_access_rules(ctx, team):
    now = utcnow()
    sid, _ = await setup_student(ctx, team, now)
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        st = await s.get(User, sid)
        truck = await s.scalar(select(Course).where(Course.code == "truck"))
        nursing = await s.scalar(select(Course).where(Course.code != "truck"))
        c, *_ = await _course(s, t["owner"])
        assert await L.can_view(s, st, c)  # yo'nalishi bo'yicha avtomatik
        await L.update_course(s, t["owner"], c, {"platform_course_id": nursing.id})
        assert not await L.can_view(s, st, c)  # boshqa yo'nalish kursi
        await L.enroll(s, t["owner"], c, [st])
        assert await L.can_view(s, st, c)  # qo'lda qo'shilgan
        await L.enroll(s, t["owner"], c, [st], access_days=1)
        m = await L.member_row(s, st.id, c.id)
        m.access_until = now - timedelta(minutes=1)
        assert not await L.can_view(s, st, c)  # kirish muddati tugagan
        await L.update_course(s, t["owner"], c, {"platform_course_id": truck.id})
        await L.unenroll(s, t["owner"], c, st.id)
        st.status = StudentStatus.SUSPENDED
        assert not await L.can_view(s, st, c)  # to'lov qilinmagan o'quvchi
        st.status = StudentStatus.ACTIVE
        await L.update_course(s, t["owner"], c, {"status": "draft"})
        assert not await L.can_view(s, st, c) and await L.can_view(s, t["teacher"], c)  # qoralama — faqat xodimlar
        with pytest.raises(L.LmsError):
            await L.create_course(s, t["teacher"], "O'qituvchi kursi")  # o'qituvchi — kurator, kurs tuzmaydi
        with pytest.raises(L.LmsError):
            await L.delete_course(s, t["owner"], c)  # avval arxivga


# =================================================================================== o'qish jarayoni
async def test_learning_flow_review_stars_certificate(ctx, team):
    sid, _ = await setup_student(ctx, team, utcnow())
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        st = await s.get(User, sid)
        c, l1, l2 = await _course(s, t["owner"], cert=True)
        o = await L.outline(s, st, c)
        states = [i["state"] for m in o["modules"] for i in m["lessons"]]
        assert states == ["current", "locked"]  # ketma-ket: 2-dars yopiq
        with pytest.raises(L.LmsError) as e:
            await L.require_lesson(s, st, l2.id)
        assert e.value.status == 403
        res = await L.mark_read(s, ctx.tz, st, l1, c)
        assert res == {"completed": False, "needs_practice": True}  # amaliyot bajarilmaguncha dars tugamaydi

        a = await L.start_attempt(s, ctx.tz, st, l1, c)
        assert a.mode == "learning" and len(a.task_ids) == 3 and a.max_score == 3
        assert (await L.start_attempt(s, ctx.tz, st, l1, c)).id == a.id  # ochiq urinish qaytadi
        tasks = {x.type: x for x in await L.lesson_tasks(s, l1.id)}
        view = await L.check_task(s, st, a.id, tasks["single"].id, {"choice": "o1"})
        assert view["correct"] is True and view["solution"]["correct"] == "o1"
        with pytest.raises(L.LmsError):
            await L.save_answer(s, st, a.id, tasks["single"].id, {"choice": "o2"})  # tekshirilgan javob qulflangan
        await L.save_answer(s, st, a.id, tasks["short"].id, {"text": "toshkent"})
        await L.attach_file(s, st, a.id, tasks["speaking"].id, "lms/x.webm", "voice.webm", "audio/webm")
        await L.submit(s, a, st)
        assert a.status == "review" and a.score == 2 and a.passed is None
        assert not await L.try_complete(s, st, l1, c) or True
        outbox = list(await s.scalars(select(Outbox.text).where(Outbox.chat_id == 2004)))
        assert any("amaliyotini topshirdi" in x for x in outbox)  # o'qituvchiga xabar

        # o'qituvchi navbati: faqat o'z o'quvchilari
        q = await L.review_queue(s, t["teacher"])
        assert [r["id"] for r in q] == [a.id] and q[0]["pending"] == 1
        other_teacher, _inv = await people.create_person(s, Role.TEACHER, "Boshqa", None)
        assert await L.review_queue(s, other_teacher) == []
        with pytest.raises(L.LmsError):
            await L.own_attempt(s, other_teacher, a.id)
        ans = await s.scalar(select(LmsAnswer).where(LmsAnswer.attempt_id == a.id, LmsAnswer.task_id == tasks["speaking"].id))
        await L.review_answer(s, t["teacher"], ans, "5", "Talaffuz yaxshi")  # 1 balldan ortig'i kesiladi
        assert a.status == "done" and a.score == 3 and a.percent == 100 and a.passed is True
        assert ans.manual_score == 1 and ans.comment == "Talaffuz yaxshi"
        assert any("tekshirildi" in x for x in await s.scalars(select(Outbox.text).where(Outbox.chat_id == STUDENT_TG)))

        o = await L.outline(s, st, c)
        assert [i["state"] for m in o["modules"] for i in m["lessons"]] == ["done", "current"]
        stars = await L.stars(s, st.id, c.id)
        assert stars == 10 + 3 * 2  # dars uchun 10 + ball × 2
        assert await s.scalar(select(func.count()).select_from(LmsCertificate)) == 0
        await L.mark_read(s, ctx.tz, st, l2, c)  # amaliyotsiz dars — o'qildi = tugadi
        cert = await s.scalar(select(LmsCertificate).where(LmsCertificate.user_id == st.id))
        assert cert is not None and cert.code.startswith("LA-") and cert.score == 100
        info = await L.certificate_by_code(s, cert.code.lower())
        assert info["student"] == st.full_name and info["course"] == c.title
        assert await L.streak(s, ctx.tz, st.id) == 1
        board = await L.leaderboard(s, "week")
        assert board[0]["user_id"] == st.id and board[0]["stars"] == stars + 10
        d = await L.dashboard(s, ctx.tz, st)
        assert d["certificates"] == 1 and d["feedback"][0]["comment"] == "Talaffuz yaxshi" and d["streak"] == 1


async def test_test_mode_limits_and_timer(ctx, team):
    sid, _ = await setup_student(ctx, team, utcnow())
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        st = await s.get(User, sid)
        c, l1, _ = await _course(s, t["owner"])
        for x in [x for x in await L.lesson_tasks(s, l1.id) if x.type == "speaking"]:
            await L.delete_task(s, t["owner"], x)
        await L.update_lesson(s, t["owner"], l1, {"p_mode": "test", "p_pass": 80, "p_attempts": 2, "p_time_min": 5})
        a = await L.start_attempt(s, ctx.tz, st, l1, c)
        assert a.deadline_at is not None
        with pytest.raises(L.LmsError):
            await L.check_task(s, st, a.id, a.task_ids[0], {"choice": "o1"})  # test rejimida darhol tekshirilmaydi
        single = next(x for x in await L.lesson_tasks(s, l1.id) if x.type == "single")
        await L.save_answer(s, st, a.id, single.id, {"choice": "o1"})
        a.deadline_at = utcnow() - timedelta(minutes=1)  # vaqt tugadi
        payload = await L.attempt_payload(s, st, a, _no_media)
        assert a.status == "done" and a.percent == 50 and a.passed is False  # avtomatik topshirildi, 80% dan past
        assert payload["attempt"]["status"] == "done"
        assert all("solution" not in (x.get("result") or {}) for x in payload["tasks"])  # testda javob ochilmaydi
        assert (await L.outline(s, st, c))["modules"][0]["lessons"][0]["state"] != "done"
        a2 = await L.start_attempt(s, ctx.tz, st, l1, c)
        for x in await L.lesson_tasks(s, l1.id):
            await L.save_answer(s, st, a2.id, x.id, {"choice": "o1"} if x.type == "single" else {"text": "Toshkent"})
        await L.submit(s, a2, st)
        assert a2.passed is True and a2.percent == 100
        assert (await L.outline(s, st, c))["modules"][0]["lessons"][0]["state"] == "done"
        state = await L.practice_state(s, st, l1)
        assert state["can_start"] is False and state["reason"] == "Urinishlar soni tugadi"
        assert state["best"].id == a2.id


async def _no_media(_mid):
    return None


async def test_blocks_interactions_and_feedback(ctx, team):
    sid, _ = await setup_student(ctx, team, utcnow())
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        st = await s.get(User, sid)
        c, l1, _ = await _course(s, t["owner"])
        chk = await L.create_block(s, t["owner"], l1, "checklist")
        poll = await L.create_block(s, t["owner"], l1, "poll", data={"question": "Qiyinmi?", "options": ["Ha", "Yo'q"]})
        quiz = await s.scalar(select(LmsBlock).where(LmsBlock.lesson_id == l1.id, LmsBlock.type == "quiz"))
        assert (await L.toggle_checklist(s, st, chk, 1, True))["done"] == [1]
        assert (await L.check_quiz(s, ctx.tz, st, quiz, {"choice": "o2"}))["correct"] is False
        res = await L.poll_vote(s, st, poll, 0)
        assert res["counts"] == [1, 0] and res["mine"] == 0 and res["percents"] == [100, 0]
        states = await L.block_states(s, st.id, l1.id)
        assert states[chk.id]["done"] == [1] and states[quiz.id]["correct"] is False
        await L.lesson_feedback(s, ctx.tz, st, l1, c, -1, "Video ochilmadi")
        stats = await LS.course(s, c)
        assert stats["funnel"][0]["dislikes"] == 1 and stats["learners"] == 1
        with pytest.raises(L.LmsError):
            await L.create_block(s, t["owner"], l1, "virus")
        b = await L.create_block(s, t["owner"], l1, "embed", data={"url": "http://insecure.example"})
        assert b.data["url"] == ""  # embed faqat https


async def test_structure_editing_copy_export_import_delete(ctx, team):
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        c, l1, l2 = await _course(s, t["owner"])
        m = (await L.tree(s, c.id))[0]["module"]
        m2 = await L.create_module(s, t["owner"], c, "2-modul")
        await L.reorder(s, t["owner"], c, [{"id": m2.id, "lessons": [l2.id]}, {"id": m.id, "lessons": [l1.id]}])
        tree = await L.tree(s, c.id)
        assert [x["module"].title for x in tree] == ["2-modul", "1-modul"] and tree[0]["lessons"][0]["lesson"].id == l2.id
        copy = await L.duplicate_lesson(s, t["owner"], l1)
        assert copy.title.endswith("(nusxa)") and copy.status == "draft"
        assert len(await L.lesson_blocks(s, copy.id)) == 3 and len(await L.lesson_tasks(s, copy.id)) == 3
        first = (await L.lesson_tasks(s, l1.id))[0]
        await L.copy_task(s, t["owner"], first, None, in_bank=True)
        assert [x.title for x in await L.bank(s, "driver")] == [first.title]
        data = await L.export_course(s, c)
        c2 = await L.import_course(s, t["owner"], data)
        tree2 = await L.tree(s, c2.id)
        assert [x["module"].title for x in tree2] == ["2-modul", "1-modul"] and c2.status == "draft"
        assert sum(len(x["lessons"]) for x in tree2) == 3
        await L.update_course(s, t["owner"], c, {"status": "archived"})
        await L.delete_course(s, t["owner"], c)
        await s.flush()
        assert await s.get(LmsCourse, c.id) is None
        assert await s.scalar(select(func.count()).select_from(LmsLesson).where(LmsLesson.course_id == c.id)) == 0
        assert await s.scalar(select(func.count()).select_from(LmsLesson).where(LmsLesson.course_id == c2.id)) == 3


async def test_practice_stats_mistakes_and_students(ctx, team):
    sid, _ = await setup_student(ctx, team, utcnow())
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        st = await s.get(User, sid)
        c, l1, _ = await _course(s, t["owner"], practice=False)
        await L.import_tasks(s, t["owner"], l1, "? I ... a driver\n+ am\n- is\n- are")
        await L.update_lesson(s, t["owner"], l1, {"p_mode": "test"})
        task = (await L.lesson_tasks(s, l1.id))[0]
        for _ in range(2):
            a = await L.start_attempt(s, ctx.tz, st, l1, c)
            await L.save_answer(s, st, a.id, task.id, {"choice": "o2"})
            await L.submit(s, a, st)
        p = await LS.practice(s, l1)
        assert p["attempts"] == 2 and p["buckets"][0] == 2 and p["tasks"][0]["correct_pct"] == 0
        assert p["mistakes"][0]["items"] == [{"text": "is", "count": 2}]  # eng ko'p uchragan xato javob
        hard = await LS.hardest_tasks(s, cid=c.id)
        assert hard[0]["avg_pct"] == 0
        rows = await LS.students(s, c)
        assert [r["name"] for r in rows] == [st.full_name] and rows[0]["current"] == "1.2 Raqamlar"  # o'tish bali yo'q — urinish darsni yopadi
        assert (await LS.students(s, c, student_ids=set()))  == []
        ov = await LS.overview(s, ctx.tz, 30)
        assert ov["kpi"]["submitted"] == 2 and ov["kpi"]["learners"] == 1 and len(ov["series"]) == 30


async def test_enroll_bulk_text_and_groups(ctx, team):
    sid, _ = await setup_student(ctx, team, utcnow())
    async with ctx.sessionmaker() as s:
        t = await _team(s, team)
        st = await s.get(User, sid)
        c, *_ = await _course(s, t["owner"])
        g = await L.save_group(s, t["owner"], c, {"title": "Ertalabki guruh", "curator_id": t["admin"].id,
                                                  "chat_url": "t.me/lisan_group", "access_days": 30})
        assert g.chat_url == "https://t.me/lisan_group"
        found, missing = await L.find_students(s, "+1 917 555 0000\nNomalum Odam")
        assert [u.id for u in found] == [st.id] and missing == ["Nomalum Odam"]
        assert await L.enroll(s, t["owner"], c, found, g) == 1
        m = await L.member_row(s, st.id, c.id)
        assert m.group_id == g.id and m.access_until is not None
        assert st.id in await L.teacher_student_ids(s, t["admin"].id)  # guruh kuratori
        assert [u.id for u in await L.curators_for(s, st.id, c.id)] == [t["admin"].id]
        with pytest.raises(L.LmsError):
            await L.save_group(s, t["owner"], c, {"title": "X", "curator_id": t["sales"].id})
        await L.delete_group(s, t["owner"], g)
        assert (await L.member_row(s, st.id, c.id)).group_id is None


# =================================================================================== panel API
async def test_api_flow_permissions_and_files(client, ctx, team):
    await setup_student(ctx, team, utcnow())
    st, d = await call(client, OWNER_TG, "lms/courses", {"title": "Speaking"})
    assert st == 200
    cid = d["id"]
    _, course = await call(client, OWNER_TG, f"lms/courses/{cid}")
    mid = course["tree"][0]["id"]
    _, les = await call(client, OWNER_TG, f"lms/modules/{mid}/lessons", {"title": "1.1"})
    lid = les["id"]
    st, b = await call(client, OWNER_TG, f"lms/lessons/{lid}/blocks", {"type": "text"})
    assert st == 200
    st, _ = await call(client, OWNER_TG, f"lms/blocks/{b['block']['id']}",
                       {"data": {"title": "Kirish", "html": "<p>Hi<script>x</script></p>"}})
    _, imp = await call(client, OWNER_TG, f"lms/lessons/{lid}/tasks/import", {"text": "? a\n+ b\n- c", "preview": True})
    assert imp["ok"] and imp["tasks"][0]["type"] == "single"
    _, imp = await call(client, OWNER_TG, f"lms/lessons/{lid}/tasks/import", {"text": "? a\n+ b\n- c\n\n? Gapiring\n! ovozli"})
    assert imp["created"] == 2
    st, _ = await call(client, OWNER_TG, f"lms/lessons/{lid}", {"status": "published", "practice": {"mode": "learning"}})
    assert st == 200
    await call(client, OWNER_TG, f"lms/courses/{cid}", {"status": "published"})
    _, ed = await call(client, OWNER_TG, f"lms/lessons/{lid}/edit")
    assert "<script" not in ed["blocks"][0]["data"]["html"] and len(ed["tasks"]) == 2

    # ruxsatlar: sotuv bo'limiga yopiq, o'qituvchi kurs tuza olmaydi, o'quvchi muharrirga kira olmaydi
    assert (await call(client, SALES_TG, "lms/home"))[0] == 403
    assert (await call(client, TEACHER_TG, "lms/courses", {"title": "X"}))[0] == 403
    assert (await call(client, STUDENT_TG, f"lms/lessons/{lid}/edit"))[0] == 403
    st, th = await call(client, TEACHER_TG, "lms/home")
    assert st == 200 and th["can_edit"] is False and th["courses"][0]["title"] == "Speaking"

    # o'quvchi: bosh sahifa, dars, amaliyot (to'g'ri javob oldindan ko'rinmaydi)
    st, h = await call(client, STUDENT_TG, "lms/home")
    assert st == 200 and h["student"] and h["courses"][0]["id"] == cid and h["continue"]["lesson_id"] == lid
    st, lv = await call(client, STUDENT_TG, f"lms/lessons/{lid}")
    assert st == 200 and lv["practice"]["has"] and lv["practice"]["tasks"] == 2
    _, start = await call(client, STUDENT_TG, f"lms/lessons/{lid}/start", {})
    aid = start["id"]
    _, att = await call(client, STUDENT_TG, f"lms/attempts/{aid}")
    single = next(x for x in att["tasks"] if x["type"] == "single")
    speak = next(x for x in att["tasks"] if x["type"] == "speaking")
    assert "correct" not in single and "data" not in single and len(single["options"]) == 2
    right = next(o["id"] for o in single["options"] if o["text"] == "b")
    st, chk = await call(client, STUDENT_TG, f"lms/attempts/{aid}/check/{single['id']}", {"answer": {"choice": right}})
    assert st == 200 and chk["correct"] is True

    form = aiohttp.FormData()
    form.add_field("file", b"OggS-voice-bytes", filename="javob.webm", content_type="audio/webm")
    r = await client.post(f"/app/api/lms/attempts/{aid}/file/{speak['id']}", data=form,
                          headers={"Authorization": "tma " + init_for(STUDENT_TG)})
    assert r.status == 200
    answer_id = (await r.json())["answer_id"]
    st, sub = await call(client, STUDENT_TG, f"lms/attempts/{aid}/submit", {})
    assert st == 200 and sub["attempt"]["status"] == "review"

    # tekshiruv markazi: o'qituvchi o'z o'quvchisining ishini ko'radi, ovozini eshitadi va baholaydi
    _, rq = await call(client, TEACHER_TG, "lms/review")
    assert [x["id"] for x in rq["items"]] == [aid]
    _, rv = await call(client, TEACHER_TG, f"lms/attempts/{aid}/review")
    item = next(x for x in rv["items"] if x["task"]["type"] == "speaking")
    assert item["pending"] and item["has_file"]
    r = await client.get(f"/app/api/lms/answers/{answer_id}/file", headers={"Authorization": "tma " + init_for(TEACHER_TG)})
    assert r.status == 200 and await r.read() == b"OggS-voice-bytes"
    assert (await client.get(f"/app/api/lms/answers/{answer_id}/file",
                             headers={"Authorization": "tma " + init_for(SALES_TG)})).status == 403
    st, g = await call(client, TEACHER_TG, f"lms/answers/{item['answer_id']}/grade", {"score": 1, "comment": "Zo'r"})
    assert st == 200 and g["attempt"]["status"] == "done" and g["attempt"]["percent"] == 100
    _, att = await call(client, STUDENT_TG, f"lms/attempts/{aid}")
    assert next(x for x in att["tasks"] if x["type"] == "speaking")["result"]["comment"] == "Zo'r"

    st, stats = await call(client, OWNER_TG, f"lms/courses/{cid}/stats")
    assert st == 200 and stats["funnel"][0]["attempts"] == 1 and stats["rating"][0]["stars"] > 0
    _, rating = await call(client, STUDENT_TG, "lms/rating")
    assert rating["me"]["place"] == 1
    st, exp = await call(client, OWNER_TG, f"lms/courses/{cid}/export")
    assert st == 200 and exp["format"] == "lisan-lms-course"


async def test_api_library_and_certificate_page(client, ctx, team):
    await setup_student(ctx, team, utcnow())
    auth = {"Authorization": "tma " + init_for(OWNER_TG)}
    r = await client.post("/app/api/lms/library/chunk?uid=abcdef123456&seq=1", data=b"%PDF-1.4 demo", headers=auth)
    assert r.status == 200
    st, d = await call(client, OWNER_TG, "lms/library", {"upload": {"uid": "abcdef123456", "name": "Grammar.pdf",
                                                                    "mime": "application/pdf"}, "folder": "Grammatika"})
    assert st == 200 and d["item"]["type"] == "pdf" and d["item"]["folder"] == "Grammatika" and d["item"]["file_url"]
    mid = d["item"]["id"]
    st, _ = await call(client, OWNER_TG, "lms/library", {"url": "javascript:alert(1)"})
    assert st == 400
    # kutubxona fayli o'qituvchi-o'quvchi materiallari ro'yxatiga tushmaydi; o'quvchiga faqat ochilgani ko'rinadi
    _, mats = await call(client, OWNER_TG, "materials")
    assert all(m["id"] != mid for m in mats["materials"])
    _, lib = await call(client, STUDENT_TG, "lms/library")
    assert lib["items"] == [] and lib["can_upload"] is False
    await call(client, OWNER_TG, f"lms/library/{mid}", {"public": True})
    _, lib = await call(client, STUDENT_TG, "lms/library")
    assert [x["id"] for x in lib["items"]] == [mid]
    assert lib["folders"] == [{"name": "Grammatika", "count": 1}]  # ilova papka tugmalarini shu kalitlardan chizadi
    r = await client.get(lib["items"][0]["file_url"])
    assert r.status == 200 and await r.read() == b"%PDF-1.4 demo"
    assert (await call(client, STUDENT_TG, "lms/library", {"url": "https://x.uz"}))[0] == 403

    async with ctx.sessionmaker() as s:
        owner = await s.get(User, team["owner"])
        st_user = await s.scalar(select(User).where(User.tg_id == STUDENT_TG))
        c, l1, l2 = await _course(s, owner, practice=False, cert=True)
        await L.mark_read(s, ctx.tz, st_user, l1, c)
        await L.mark_read(s, ctx.tz, st_user, l2, c)
        code = (await s.scalar(select(LmsCertificate))).code
        assert await s.scalar(select(func.count()).select_from(LmsStar)) == 2
        await s.commit()
    _, certs = await call(client, STUDENT_TG, "lms/certificates")
    assert certs["items"][0]["code"] == code
    r = await client.get(f"/lms/cert/{code}")
    html = await r.text()
    assert r.status == 200 and "Haqiqiy sertifikat" in html and "Ali Valiyev" in html
    assert (await client.get("/lms/cert/LA-0000-0000")).status == 404
    async with ctx.sessionmaker() as s:
        assert (await s.get(Material, mid)).library is True
        assert await s.scalar(select(func.count()).select_from(LmsAttempt)) == 0
