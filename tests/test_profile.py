"""Xodim profili: 6 ta majburiy maydon (qolgani ixtiyoriy), ruxsatlar, fayllar va
«majburiy ma'lumot to'ldirilmaguncha saqlanmaydi va o'quvchi/sinov biriktirilmaydi»."""
from __future__ import annotations

from dataclasses import replace
from datetime import date

import aiohttp
from sqlalchemy import select

from lisanbot.models import Course, Role, User
from lisanbot.services import people
from lisanbot.services import profile as P
from lisanbot.services.core import set_policy_value

from . import test_webapp as wa
from .conftest import OWNER_TG
from .test_webapp import call

client = wa.client
FIN, SALES, ADMIN, TEACHER = 2001, 2002, 2003, 2004
PNG = b"\x89PNG\r\n\x1a\n" + b"p" * 200
PDF = b"%PDF-1.4\n" + b"c" * 300

TEXT = {"full_name": "Malika Karimova", "birth_date": "1998-04-12", "phone": "+998901112233",
        "lang_level": "C1", "cert_type": "IELTS", "cert_score": "7.5", "cert_date": "2025-06-01",
        "education": "UzSWLU, ingliz filologiyasi, 2020", "exp_years": "4", "exp_text": "Maktab va o'quv markazi",
        "results": "12 o'quvchi B2 oldi", "directions": ["general", "truck", "bogus"], "lesson_langs": ["uz", "ru"],
        "hours": {"0": "16:00-24:00, 04:00-10:00", "1": "16:00-24:00", "6": ""}, "max_trials": "3",
        "passport": "aa 1234567", "passport_by": "Toshkent sh. IIB", "passport_date": "2019-01-10",
        "jshshir": "12345678901234", "address": "Toshkent", "selfemp_no": "123", "selfemp_date": "2024-01-01",
        "payout": "Uzcard 8600…, Kapitalbank", "offer_date": "2024-02-01", "start_date": "2024-02-05"}


def fill(u: User) -> None:
    """Testlar uchun: o'qituvchi profilini to'liq qilish (fayllarsiz yo'llar bilan)."""
    P.apply(u, TEXT, can_docs=True)
    p = dict(u.profile or {})
    for k in ("photo", "cert_file", "selfemp_file", "offer_file"):
        p[k] = {"file": f"{k}.png", "name": f"{k}.png", "mime": "image/png"}
    u.profile = p
    u.tg_id = u.tg_id or 990000 + u.id


async def _upload(client, tg, uid, key, data, name, mime):
    form = aiohttp.FormData()
    form.add_field("file", data, filename=name, content_type=mime)
    r = await client.post(f"/app/api/staff/{uid}/profile/file/{key}", data=form,
                          headers={"Authorization": "tma " + wa.init_for(tg)})
    return r.status, await r.json()


async def test_teacher_fills_own_profile(client, ctx, team, tmp_path):
    ctx.config = replace(ctx.config, materials_dir=str(tmp_path / "mat"))
    st, d = await call(client, TEACHER, "staff/me/profile")
    assert st == 200 and d["can_edit"] and d["can_docs"] and set(d["groups"]) == {"A", "B", "C", "D"}
    # majburiy: F.I.Sh, tug'ilgan sana, telefon, Telegram, sertifikat nusxasi, rasm — qolgani ixtiyoriy
    assert d["required_keys"] == list(P.REQUIRED)
    assert not d["complete"] and d["total"] == 6 and d["filled"] == 2  # F.I.Sh va Telegram (botga ulangan)
    assert d["optional_total"] == 24
    req = {f["key"] for f in d["fields"] if f["req"]}
    assert req == set(P.REQUIRED)
    tg = next(f for f in d["fields"] if f["key"] == "telegram")
    assert tg["linked"] and tg["filled"]

    # noto'g'ri qiymatlar — tushunarli xato, hech narsa saqlanmaydi
    for bad, msg in [({"jshshir": "123"}, "JShShIR"), ({"cert_type": "TOEFL"}, "variantdan"),
                     ({"hours": {"0": "25:00-26:00"}}, "Vaqt"), ({"birth_date": "12.04.1998"}, "Sana"),
                     ({"full_name": "A"}, "F.I.Sh")]:
        st, r = await call(client, TEACHER, f"staff/{team['teacher']}/profile", {"fields": bad})
        assert st == 400 and msg in r["error"], (bad, r)

    # rasm va sertifikat nusxasi hali yuklanmagan — saqlanmaydi, nima yetishmasligi aytiladi
    st, r = await call(client, TEACHER, f"staff/{team['teacher']}/profile", {"fields": TEXT})
    assert st == 400 and r.get("code") == "required", r
    assert "Majburiy" in r["error"] and "Profil rasmi" in r["error"] and "Sertifikat" in r["error"]
    async with ctx.sessionmaker() as s:
        u = await s.get(User, team["teacher"])
        assert u.phone is None and not (u.profile or {}).get("passport")  # hech narsa yozilmadi
    st, r = await _upload(client, TEACHER, team["teacher"], "photo", PDF, "a.pdf", "application/pdf")
    assert st == 400 and "rasm" in r["error"]  # profil rasmi — faqat rasm
    for key in ("photo", "cert_file"):
        st, r = await _upload(client, TEACHER, team["teacher"], key, PNG, "a.png", "image/png")
        assert st == 200, r
    # majburiy maydonni bo'shatib bo'lmaydi
    st, r = await call(client, TEACHER, f"staff/{team['teacher']}/profile", {"fields": {**TEXT, "phone": ""}})
    assert st == 400 and "Telefon" in r["error"]
    st, r = await call(client, TEACHER, f"staff/{team['teacher']}/profile", {"fields": TEXT})
    assert st == 200 and r["complete"] and r["filled"] == r["total"] == 6
    assert r["optional_filled"] < r["optional_total"]  # ixtiyoriylar (oferta, YaTT fayli) bo'sh — muammo emas
    assert r["hours_text"] == "Du 16:00–24:00, 04:00–10:00 · Se 16:00–24:00"
    st, r = await _upload(client, TEACHER, team["teacher"], "offer_file", PDF, "oferta.pdf", "application/pdf")
    assert st == 200 and r["complete"]

    async with ctx.sessionmaker() as s:
        u = await s.get(User, team["teacher"])
        assert u.full_name == "Malika Karimova" and u.profile["passport"] == "AA1234567"
        assert u.profile["directions"] == ["general", "truck"]  # noma'lum kod tashlanadi
        assert u.shift == "16:00-00:00,04:00-10:00"  # eski «smena» ustuni SLA/navbatchilik uchun o'qiladigan formatda
        # ish oraliqlari: Du 16:00–24:00 Toshkent = 11:00–19:00 UTC; yarim tundan o'tadigani ertasiga
        mon = date(2026, 12, 14)
        w = P.windows(u, mon)
        assert [(a.hour, b.hour) for a, b in w] == [(11, 19), (23, 5)] and w[0][1].day == 14
        assert P.windows(u, date(2026, 12, 20)) == []  # yakshanba — dam

    # fayl: o'zi va rahbar ko'radi; sotuvchi hujjatni (D) ko'rmaydi, rasmni ko'radi
    r = await client.get(f"/app/api/staff/{team['teacher']}/profile/file/offer_file",
                         headers={"Authorization": "tma " + wa.init_for(OWNER_TG)})
    assert r.status == 200 and await r.read() == PDF and r.headers["Cache-Control"] == "private, no-store"
    r = await client.get(f"/app/api/staff/{team['teacher']}/profile/file/offer_file",
                         headers={"Authorization": "tma " + wa.init_for(SALES)})
    assert r.status == 403
    r = await client.get(f"/app/api/staff/{team['teacher']}/profile/file/photo",
                         headers={"Authorization": "tma " + wa.init_for(SALES)})
    assert r.status == 200


async def test_profile_permissions(client, ctx, team):
    # sotuvchi: ko'radi, lekin hujjatlar (D) yashirin va tahrirlay olmaydi
    st, d = await call(client, SALES, f"staff/{team['teacher']}/profile")
    assert st == 200 and not d["can_edit"] and not d["can_docs"] and "D" not in d["groups"]
    assert not any(f["group"] == "D" for f in d["fields"])
    st, _ = await call(client, SALES, f"staff/{team['teacher']}/profile", {"fields": {"exp_years": 3}})
    assert st == 403
    # moliya hujjatlarni ko'radi, lekin tahrirlamaydi; administrator tahrirlaydi
    st, d = await call(client, FIN, f"staff/{team['teacher']}/profile")
    assert d["can_docs"] and not d["can_edit"]
    # majburiylari bo'sh profilga faqat ixtiyoriy maydon yozib bo'lmaydi
    st, r = await call(client, ADMIN, f"staff/{team['teacher']}/profile", {"fields": {"exp_years": 3}})
    assert st == 400 and r.get("code") == "required"
    async with ctx.sessionmaker() as s:
        u = await s.get(User, team["teacher"])
        u.profile = {**(u.profile or {}), "photo": {"file": "p.png", "name": "p.png", "mime": "image/png"},
                     "cert_file": {"file": "c.png", "name": "c.png", "mime": "image/png"}}
        await s.commit()
    st, r = await call(client, ADMIN, f"staff/{team['teacher']}/profile",
                       {"fields": {"birth_date": "1998-04-12", "phone": "+998901112233", "exp_years": 3,
                                   "jshshir": "12345678901234"}})
    assert st == 200 and r["changed"] == ["birth_date", "phone", "exp_years", "jshshir"] and r["complete"]
    # o'qituvchi boshqa xodim profilini ochmaydi; o'quvchining profili yo'q
    st, _ = await call(client, TEACHER, f"staff/{team['sales']}/profile")
    assert st == 403
    # boshqa xodimlarda faqat A va D guruhlari
    st, d = await call(client, SALES, "staff/me/profile")
    # boshqa xodimlarda sertifikat yo'q — majburiy 5 ta
    assert set(d["groups"]) == {"A", "D"} and d["total"] == 5 and not d["required"]
    assert d["required_keys"] == ["full_name", "birth_date", "phone", "telegram", "photo"]
    # «me» — ekran tepasidagi eslatma uchun
    _, me = await call(client, SALES, "me")
    assert me["profile"]["required"] is False and me["profile"]["complete"] is False  # testlarda siyosat o'chiq
    _, lst = await call(client, OWNER_TG, "people")
    row = next(p for p in lst["people"] if p["id"] == team["teacher"])
    assert row["profile"]["total"] == 6 and row["hours"] == "16:00-23:00"  # eski smena — ish vaqti kiritilmaguncha


async def test_telegram_manual_for_unlinked(client, ctx, team):
    """Botga hali kirmagan xodim: Telegram qo'lda (@username); kirgan bo'lsa — o'zi yoziladi, o'zgartirilmaydi."""
    async with ctx.sessionmaker() as s:
        u = (await people.create_person(s, Role.TEACHER, "Yangi Ustoz", None))[0]
        await s.commit()
        uid = u.id
    _, d = await call(client, OWNER_TG, f"staff/{uid}/profile")
    tg = next(f for f in d["fields"] if f["key"] == "telegram")
    assert not tg["linked"] and not tg["filled"] and tg["req"] and d["filled"] == 1  # faqat F.I.Sh
    async with ctx.sessionmaker() as s:
        u = await s.get(User, uid)
        for bad in ("salom dunyo", "@ab", "https://example.com/x"):
            try:
                P.apply(u, {"telegram": bad}, can_docs=True)
                raise AssertionError(bad)
            except ValueError as e:
                assert "@username" in str(e)
        P.apply(u, {"telegram": "https://t.me/yangi_ustoz"}, can_docs=True)
        assert u.profile["telegram"] == "@yangi_ustoz" and P.value(u, "telegram") == "@yangi_ustoz"
        assert "telegram" not in P.missing(u)
        # botga ulangan bo'lsa qo'lda yozilgani e'tiborsiz — Telegram ID asosiy
        u.tg_id = 777001
        P.apply(u, {"telegram": "@boshqa"}, can_docs=True)
        assert u.profile["telegram"] == "@yangi_ustoz"


async def test_incomplete_teacher_gets_no_students(client, ctx, team):
    async with ctx.sessionmaker() as s:
        await set_policy_value(s, "teacher_profile_required", True, None)
        sales = await s.get(User, team["sales"])
        course = await s.scalar(select(Course).where(Course.code == "general"))
        st, _ = await people.create_person(s, Role.STUDENT, "Yangi O'quvchi", sales, course_id=course.id)
        await s.commit()
        sid = st.id
    _, me = await call(client, TEACHER, "me")
    assert me["profile"]["required"] is True
    _, d = await call(client, OWNER_TG, f"students/{sid}")
    assert d["teachers"][0]["ready"] is False and "load" in d["teachers"][0]
    st, r = await call(client, OWNER_TG, f"students/{sid}/teacher", {"teacher_id": team["teacher"], "days": 3})
    assert st == 400 and "profil to'liq emas" in r["error"] and "Xodimlar" in r["error"]
    assert "majburiy 2/6" in r["error"] and "Profil rasmi" in r["error"]

    # faqat 6 ta majburiy maydon yetarli — ixtiyoriylar (yo'nalish, pasport, oferta…) bo'sh bo'lsa ham biriktiriladi
    async with ctx.sessionmaker() as s:
        u = await s.get(User, team["teacher"])
        u.profile = {"birth_date": "1998-04-12", "photo": {"file": "p.png", "name": "p.png", "mime": "image/png"}}
        u.phone = "+998901112233"
        await s.commit()
    st, r = await call(client, OWNER_TG, f"students/{sid}/teacher", {"teacher_id": team["teacher"], "days": 3})
    assert st == 400 and "Sertifikat nusxasi" in r["error"] and "majburiy 5/6" in r["error"]

    async with ctx.sessionmaker() as s:
        fill(await s.get(User, team["teacher"]))
        await s.commit()
    _, d = await call(client, OWNER_TG, f"students/{sid}")
    assert d["teachers"][0]["ready"] is True
    st, r = await call(client, OWNER_TG, f"students/{sid}/teacher", {"teacher_id": team["teacher"], "days": 3})
    assert st == 200, r

    # rahbar o'tish davrida talabni vaqtincha o'chira oladi
    async with ctx.sessionmaker() as s:
        u = await s.get(User, team["teacher"])
        u.profile = {}
        await set_policy_value(s, "teacher_profile_required", False, None)
        assert await P.assign_error(s, u) is None
