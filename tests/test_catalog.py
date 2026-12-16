"""Kurslar katalogi: o'quvchi ilovasida ro'yxat va kurs sahifasi, panelda matnni o'zgartirish."""
from __future__ import annotations

from sqlalchemy import select

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import Course, LmsCourse, LmsLesson, LmsModule, User
from lisanbot.services import profile as P

from . import test_webapp as wa
from .test_webapp import call

client = wa.client
STU = 7001  # wa.setup_student — Truck English o'quvchisi
OWNER, ADMIN, TEACHER = 1001, 2003, 2004


async def _ids(ctx) -> dict[str, int]:
    async with ctx.sessionmaker() as s:
        return {c.code: c.id for c in await s.scalars(select(Course))}


async def test_catalog_cards_and_full_page(client, ctx, team):
    await wa.setup_student(ctx, team, utcnow())
    ids = await _ids(ctx)
    async with ctx.sessionmaker() as s:  # o'qituvchi Truck yo'nalishida; kursga darslik ulangan
        P.apply(await s.get(User, team["teacher"]), {"directions": ["truck", "general"]}, can_docs=True)
        lc = LmsCourse(title="Truck darsligi", platform_course_id=ids["truck"], status="published")
        s.add(lc)
        await s.flush()
        m1, m2 = LmsModule(course_id=lc.id, title="DOT inspection", position=1), LmsModule(course_id=lc.id, title="Road talk", position=2)
        s.add_all([m1, m2])
        await s.flush()
        s.add_all([LmsLesson(course_id=lc.id, module_id=m1.id, title="a", status="published"),
                   LmsLesson(course_id=lc.id, module_id=m1.id, title="b", status="published"),
                   LmsLesson(course_id=lc.id, module_id=m2.id, title="c", status="published"),
                   LmsLesson(course_id=lc.id, module_id=m2.id, title="qoralama")])  # e'lon qilinmagan — sanalmaydi
        await s.commit()

    code, d = await call(client, STU, "catalog")
    assert code == 200
    codes = [c["code"] for c in d["courses"]]
    assert codes[0] == "truck" and d["courses"][0]["mine"] is True  # o'z kursi birinchi
    assert {"general", "nursing", "citizenship", "speaking"} <= set(codes) and "ged" not in codes
    truck = d["courses"][0]
    assert truck["theme"]["icon"] == "truck" and truck["theme"]["c1"].startswith("#")
    assert truck["tagline"] and truck["price"] > 0

    code, pg = await call(client, STU, f"catalog/{ids['truck']}")
    assert code == 200 and pg["about"] and pg["for_whom"] and pg["outcomes"]
    assert pg["program"] == [{"title": "DOT inspection", "lessons": 2}, {"title": "Road talk", "lessons": 1}]
    assert pg["lms"]["modules"] == 2 and pg["lms"]["lessons"] == 3 and pg["teachers"] == 1
    assert any("2 modul" in f["text"] for f in pg["format"])
    # darslik ulanmagan kurs — dastur standart matndan
    code, gen = await call(client, STU, f"catalog/{ids['general']}?lang=ru")
    assert code == 200 and gen["lms"] is None and gen["program"] and gen["tagline"].startswith("Английский")


async def test_panel_edits_texts_and_hides_course(client, ctx, team):
    await wa.setup_student(ctx, team, utcnow())
    ids = await _ids(ctx)
    path = f"settings/course/{ids['truck']}/info"

    code, ed = await call(client, ADMIN, path)  # administrator ko'radi, lekin o'zgartirmaydi
    assert code == 200 and ed["langs"]["uz"]["tagline"] and ed["langs"]["ru"]["changed"] == []
    assert (await call(client, ADMIN, path, {"lang": "uz", "tagline": "x"}))[0] == 403
    assert (await call(client, TEACHER, path))[0] == 403

    std_about = ed["langs"]["ru"]["about"]
    code, ed = await call(client, OWNER, path, {
        "lang": "ru", "tagline": "Английский для дальнобойщиков", "about": std_about, "for_whom": "Водители\n\nДиспетчеры\n",
        "icon": "star", "c1": "#123456", "c2": "red", "hidden": False})
    assert code == 200
    assert sorted(ed["langs"]["ru"]["changed"]) == ["for_whom", "tagline"]  # standartga teng matn saqlanmaydi
    assert ed["langs"]["ru"]["for_whom"] == ["Водители", "Диспетчеры"]
    assert ed["theme"]["icon"] == "star" and ed["theme"]["c1"] == "#123456"
    assert ed["theme"]["c2"] != "red"  # noto'g'ri rang — e'tiborsiz

    code, pg = await call(client, STU, f"catalog/{ids['truck']}?lang=ru")
    assert pg["tagline"] == "Английский для дальнобойщиков" and pg["for_whom"] == ["Водители", "Диспетчеры"]
    assert pg["about"] == std_about
    code, pg = await call(client, STU, f"catalog/{ids['truck']}?lang=uz")  # boshqa til — o'zgarmagan
    assert pg["tagline"] != "Английский для дальнобойщиков"

    # nomni o'zgartirish — botdagi tugma ham shu nom bilan
    code, ed = await call(client, OWNER, path, {"name": "English for Truck Drivers PRO"})
    assert ed["name"] == "English for Truck Drivers PRO"
    async with ctx.sessionmaker() as s:
        from lisanbot.services import booking as B

        assert ("truck", "English for Truck Drivers PRO") in await B.course_choices(s)

    # bo'sh qoldirilsa — yana standart matn
    code, ed = await call(client, OWNER, path, {"lang": "ru", "tagline": "", "for_whom": ""})
    assert ed["langs"]["ru"]["changed"] == []

    # yashirilgan kurs ro'yxatda yo'q va sahifasi ochilmaydi (o'z kursi bo'lmasa)
    await call(client, OWNER, f"settings/course/{ids['nursing']}/info", {"hidden": True})
    code, d = await call(client, STU, "catalog")
    assert "nursing" not in [c["code"] for c in d["courses"]]
    assert (await call(client, STU, f"catalog/{ids['nursing']}"))[0] == 404
    assert (await call(client, STU, "catalog/99999"))[0] == 404


async def test_seed_renames_old_default_names(ctx):
    """Serverdagi eski standart nomlar («Truck Drivers») bot va ilovada bir xil yangi nomga o'tadi; rahbar
    o'zgartirgan nom tegilmaydi."""
    from lisanbot.main import seed

    async with ctx.sessionmaker() as s:
        rows = {c.code: c for c in await s.scalars(select(Course))}
        rows["truck"].name, rows["citizenship"].name = "Truck Drivers", "Bizning fuqarolik kursi"
        await s.commit()
    await seed(ctx)
    async with ctx.sessionmaker() as s:
        rows = {c.code: c.name for c in await s.scalars(select(Course))}
    assert rows["truck"] == "English for Truck Drivers" and rows["citizenship"] == "Bizning fuqarolik kursi"
