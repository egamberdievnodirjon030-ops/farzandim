# ruff: noqa: F811 — client — pytest fixture
"""Ruxsatlar: har rolning avvalgi huquqi o'zgarmagan, rahbar xodimga bittalab qo'shimcha ruxsat bera oladi."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import lisanbot
from lisanbot.models import AuditLog, Course, LmsCourse, LmsExpert, Role, User
from lisanbot.services import lms, people, perms, protect
from lisanbot.services.core import REAL_ACTOR
from lisanbot.services.tasks import create_task
from lisanbot.webapp import admin_api, api

from .conftest import make_staff
from .test_webapp import call, client  # noqa: F401 — fixture

BEFORE = json.loads((Path(__file__).parent / "data" / "roles_before.json").read_text())  # ruxsatlar bo'lishidan oldingi holat
ROLES = (*perms.GRANTABLE, Role.OWNER, Role.STUDENT)
OWNER_TG, FIN_TG, SALES_TG, ADMIN_TG, TEACHER_TG = 1001, 2001, 2002, 2003, 2004
# Yo'nalishning o'zida ochiq, lekin ichida baribir rad etilardi — endi eshikning o'zida yopiq
REFUSED_INSIDE = {"POST tasks": {Role.DEVELOPER}}


def who(role: str, *extra: str, id: int = 1) -> SimpleNamespace:
    return SimpleNamespace(id=id, role=role, extra_perms=list(extra))


@pytest.fixture
def routes(monkeypatch) -> dict[str, tuple]:
    """Hamma API yo'nalishlari: «GET students» → (roles sharti, real_roles)."""
    out: dict[str, tuple] = {}

    class Any_:
        def __getattr__(self, _):
            return Any_()

        def __call__(self, *a, **k):
            return Any_()

    class Router(Any_):
        def add_route(self, method, path, spec):
            out[f"{method} {path.removeprefix('/app/api/')}"] = spec

    monkeypatch.setattr(api, "endpoint", lambda ctx, fn, roles=None, real_roles=None: (roles, real_roles))
    api.setup(SimpleNamespace(router=Router()), Any_())
    return out


# ================================================================ eski huquqlar joyida
def test_every_route_keeps_its_roles(routes):
    calls = {"GET calls": "calls.view", "GET calls/{id}": "calls.view", "POST calls/{id}/review": "calls.view",
             "GET callai": "calls.settings", "POST callai": "calls.settings", "POST callai/check": "calls.settings",
             "POST calls/{id}/manager": "calls.view", "POST calls/{id}/rate": "calls.settings", "POST callai/forget": "calls.settings",
             "POST ringcentral/ended": "calls.use",
             **{r: "calls.settings" for r in ("GET voice", "POST voice", "POST voice/setup", "GET voice/options", "POST voice/phone",
                                              "GET voice/test", "GET voice/test/{id}")},
             "GET exec": "exec.view", "GET kpi": "payroll.view", "GET study": "dashboard.school", **{f"POST exec/{x}": "exec.edit" for x in ("plan", "weeks", "parts", "kpi", "rules")}}
    new = {"GET people/{id}/perms", "POST people/{id}/perms", "POST crm/settings/instagram"} | set(calls)
    assert set(routes) == set(BEFORE["routes"]) | new
    for path, old in BEFORE["routes"].items():
        roles, real = routes[path]
        assert sorted(real) == old["real"] if real else old["real"] is None, path
        if old["roles"] is None:
            assert roles is None, path
            continue
        have = {r for r in ROLES if perms.allowed(who(r), roles)}
        assert have == set(old["roles"]) - REFUSED_INSIDE.get(path, set()), path
    for path in new:
        assert routes[path][0] == calls.get(path, "crm.settings" if path.endswith("settings/instagram") else (Role.OWNER,))


def test_actions_on_people_keep_their_roles():
    for pair, old in BEFORE["actions"].items():
        a, b = pair.split(">")
        target = who(a) if b == "self" else who(b, id=2)
        assert sorted(admin_api.allowed_actions(who(a), target)) == old, pair


def test_catalog_has_no_dead_or_unknown_keys(routes):
    """Har kalit kodda haqiqatan tekshiriladi va kodda yozilgan har kalit ro'yxatda bor."""
    src = "\n".join(p.read_text() for p in Path(lisanbot.__file__).parent.rglob("*.py") if p.name != "perms.py")
    aliases = {"leads.all": "own_leads(", "payments.all": "first_payments(", "courses.review_all": "own_reviews("}
    for key, p in perms.PERMS.items():
        assert f'"{key}"' in src or aliases.get(key, "\0") in src, key
        assert set(p.needs) <= set(perms.PERMS), key
        assert Role.STUDENT not in p.roles, key
    known = set(perms.PERMS) | set(ROLES)
    for path, (roles, _) in routes.items():
        for x in (roles,) if isinstance(roles, str) else roles or ():
            assert x in known, (path, x)


# ================================================================ rahbar ruxsat beradi
async def test_owner_grants_and_takes_back(client, ctx, team):
    st, d = await call(client, TEACHER_TG, "payments")
    assert st == 403
    st, d = await call(client, OWNER_TG, f"people/{team['teacher']}/perms")
    items = {i["key"]: i for g in d["groups"] for i in g["items"]}
    assert st == 200 and d["person"]["role"] == "teacher" and d["extra"] == []
    assert items["courses.view"]["base"] and not items["payments.view"]["base"] and items["export"]["sensitive"]
    assert "leads.all" not in items  # sotuv menejeri uchungina ma'noli

    # to'lovni tasdiqlash ro'yxatni ko'rmasdan ishlamaydi — kerakli ruxsat birga qo'shiladi
    st, d = await call(client, OWNER_TG, f"people/{team['teacher']}/perms", {"keys": ["payments.confirm", "courses.view"]})
    assert st == 200 and d["extra"] == ["payments.view", "payments.confirm"], d  # rolida bori takror yozilmaydi
    st, me = await call(client, TEACHER_TG, "me")
    assert me["extra"] == ["payments.view", "payments.confirm"] and "courses.view" in me["perms"]
    st, d = await call(client, TEACHER_TG, "payments")
    assert st == 200 and d["can_confirm"] and not d["can_audit"]
    assert (await call(client, TEACHER_TG, "finance"))[0] == 403
    # ro'yxatda belgi: faqat rahbarga
    st, d = await call(client, OWNER_TG, "people")
    assert next(p for p in d["people"] if p["id"] == team["teacher"])["extra_perms"] == 2 and d["can_perms"]
    st, d = await call(client, ADMIN_TG, "people")
    assert "extra_perms" not in d["people"][0] and not d["can_perms"]

    st, d = await call(client, OWNER_TG, f"people/{team['teacher']}/perms", {"keys": []})
    assert st == 200 and d["removed"] == ["payments.confirm", "payments.view"]
    assert (await call(client, TEACHER_TG, "payments"))[0] == 403
    async with ctx.sessionmaker() as s:
        log = list(await s.scalars(select(AuditLog).where(AuditLog.action == "user.perms").order_by(AuditLog.id)))
        assert [x.data["added"] for x in log] == [["payments.confirm", "payments.view"], []] and log[0].actor_id == team["owner"]


async def test_only_owner_can_grant(client, ctx, team):
    async with ctx.sessionmaker() as s:
        # hatto hamma ruxsati bor xodim ham ruxsat bera olmaydi
        (await s.get(User, team["finance"])).extra_perms = list(perms.PERMS)
        await s.commit()
    for tg in (FIN_TG, SALES_TG, ADMIN_TG, TEACHER_TG):
        assert (await call(client, tg, f"people/{team['admin']}/perms"))[0] == 403
        assert (await call(client, tg, f"people/{team['admin']}/perms", {"keys": ["export"]}))[0] == 403
    st, d = await call(client, OWNER_TG, f"people/{team['admin']}/perms", {"keys": ["people.perms"]})
    assert st == 400 and "Noma'lum" in d["error"]
    assert (await call(client, OWNER_TG, f"people/{team['admin']}/perms", {"keys": "export"}))[0] == 400
    assert (await call(client, OWNER_TG, f"people/{team['owner']}/perms", {"keys": ["export"]}))[0] == 404
    async with ctx.sessionmaker() as s:
        st_, _ = await people.create_person(s, Role.STUDENT, "Ali", None)
        st_.extra_perms = ["export"]  # bazada bo'lsa ham o'quvchiga ta'sir qilmaydi
        await s.commit()
        assert perms.extras(st_) == [] and not perms.can(st_, "export")
        with pytest.raises(PermissionError):
            await perms.set_extras(s, await s.get(User, team["admin"]), await s.get(User, team["sales"]), ["export"])
    assert (await call(client, OWNER_TG, f"people/{st_.id}/perms"))[0] == 404


@pytest.mark.parametrize("role", [Role.TEACHER, Role.MARKETING, Role.EXPERT, Role.SALES])
async def test_everything_granted_opens_every_section(client, ctx, team, routes, role):
    """Hamma ruxsat berilsa: ruxsat bilan ochiladigan har bo'lim ishlaydi (403 ham, server xatosi ham yo'q)."""
    async with ctx.sessionmaker() as s:
        u = await make_staff(s, role, "Sinov Xodim", 5005)
        await perms.set_extras(s, await s.get(User, team["owner"]), u, perms.PERMS)
        await s.commit()
        assert set(perms.effective(u)) >= {k for k, p in perms.PERMS.items() if not p.only}
    query = {"ringcentral/lookup": "?phone=5550100", "lms/experts": None, "settings/course/{id}/info": None}
    for path, (roles, _) in routes.items():
        method, url = path.split(" ", 1)
        if method != "GET" or "{" in url or roles is None or not perms.allowed(who(Role.MARKETING, *perms.PERMS), roles):
            continue
        if query.get(url, "") is None:
            continue
        r = await client.request("GET", f"/app/api/{url}{query.get(url, '')}", headers=_auth(5005))
        assert r.status < 500 and r.status != 403, (role, url, r.status, (await r.read())[:200])


def _auth(tg: int) -> dict:
    from .test_webapp import init_for

    return {"Authorization": "tma " + init_for(tg)}


# ================================================================ «faqat o'ziniki» cheklovlari
async def test_sales_sees_other_managers_leads_only_with_permission(client, ctx, team):
    async with ctx.sessionmaker() as s:
        other = await make_staff(s, Role.SALES, "Zulfiniso", 5006)
        st, _ = await people.create_person(s, Role.STUDENT, "Boshqa lid", other, sales_id=other.id, phone="+15550101234")
        await s.commit()
        sid = st.id
    assert (await call(client, SALES_TG, f"students/{sid}"))[0] == 404
    assert (await call(client, SALES_TG, f"sales/leads/{sid}"))[0] == 403
    await call(client, OWNER_TG, f"people/{team['sales']}/perms", {"keys": ["leads.all"]})
    st_, d = await call(client, SALES_TG, f"students/{sid}")
    assert st_ == 200 and d["phone"] == "+15550101234"
    assert (await call(client, SALES_TG, f"sales/leads/{sid}"))[0] == 200
    st_, d = await call(client, SALES_TG, "students")
    assert sid in [x["id"] for x in d["students"]]


async def test_contacts_need_their_own_permission(client, ctx, team):
    """O'qituvchiga o'quvchilar ro'yxati ochilsa ham, telefon raqamlari alohida ruxsatsiz ko'rinmaydi."""
    async with ctx.sessionmaker() as s:
        st, _ = await people.create_person(s, Role.STUDENT, "Ali Valiyev", None, phone="+15550107777")
        await s.commit()
        sid = st.id
    url = f"people/{team['teacher']}/perms"
    await call(client, OWNER_TG, url, {"keys": ["students.view"]})
    st_, d = await call(client, TEACHER_TG, "students")
    row = next(x for x in d["students"] if x["id"] == sid)
    assert st_ == 200 and "phone" not in row and not d["can_add"]
    assert (await call(client, TEACHER_TG, f"people/{sid}"))[1]["phone"] is None
    await call(client, OWNER_TG, url, {"keys": ["students.contacts"]})
    assert next(x for x in (await call(client, TEACHER_TG, "students"))[1]["students"] if x["id"] == sid)["phone"] == "+15550107777"


async def test_expert_with_permission_edits_every_course(client, ctx, team):
    async with ctx.sessionmaker() as s:
        ex = await make_staff(s, Role.EXPERT, "Metodist", 5007)
        owner = await s.get(User, team["owner"])
        mine, other = await lms.create_course(s, owner, "Meniki"), await lms.create_course(s, owner, "Boshqaniki")
        s.add(LmsExpert(course_id=mine.id, user_id=ex.id))
        await s.commit()
        ids, exid = (mine.id, other.id), ex.id
    assert (await call(client, 5007, f"lms/courses/{ids[0]}/modules", {"title": "M"}))[0] == 200
    assert (await call(client, 5007, f"lms/courses/{ids[1]}/modules", {"title": "M"}))[0] == 403
    await call(client, OWNER_TG, f"people/{exid}/perms", {"keys": ["courses.edit"]})
    assert (await call(client, 5007, f"lms/courses/{ids[1]}/modules", {"title": "M"}))[0] == 200
    _, d = await call(client, 5007, f"lms/courses/{ids[1]}")
    assert d["can_edit"] and not d["can_manage"] and not d["can_enroll"]
    assert (await call(client, 5007, f"lms/courses/{ids[1]}/delete", {}))[0] == 403  # kursning o'zini o'chirish — alohida
    async with ctx.sessionmaker() as s:
        assert await s.get(LmsCourse, ids[1]) is not None


async def test_downloads_open_only_for_the_chosen_person(ctx, team):
    async with ctx.sessionmaker() as s:
        t, a = await s.get(User, team["teacher"]), await s.get(User, team["admin"])
        assert await protect.downloads_closed(s, t) and await protect.enabled_for(s, t) and await protect.teacher_locked(s, t, t)
        await perms.set_extras(s, await s.get(User, team["owner"]), t, ["materials.download", "materials.anytime"])
        assert not await protect.downloads_closed(s, t) and not await protect.enabled_for(s, t)
        assert not await protect.teacher_locked(s, t, t)
        assert await protect.downloads_closed(s, a)  # administratorga berilmagan


# ================================================================ ruxsat orqali yuqoriga chiqib bo'lmaydi
async def test_granted_staff_access_cannot_take_over_top_accounts(client, ctx, team):
    async with ctx.sessionmaker() as s:
        dev = await make_staff(s, Role.DEVELOPER, "Nodir", 5008)
        mkt = await make_staff(s, Role.MARKETING, "Targetolog", 5009)
        await s.commit()
        dev_id, mkt_id = dev.id, mkt.id
    await call(client, OWNER_TG, f"people/{team['admin']}/perms",
               {"keys": ["staff.access", "staff.deactivate", "staff.edit", "staff.invite"]})
    for target in ("owner", "finance"):
        for act in ("reinvite", "unlink", "deactivate", "edit"):
            st, _ = await call(client, ADMIN_TG, f"people/{team[target]}/{act}", {"full_name": "X Y"})
            assert st == 403, (target, act)
    assert (await call(client, ADMIN_TG, f"people/{dev_id}/reinvite", {}))[0] == 403
    assert (await call(client, ADMIN_TG, f"people/{mkt_id}/reinvite", {}))[0] == 200
    # o'zida yo'q ruxsati bor odamning havolasini ham ololmaydi
    await call(client, OWNER_TG, f"people/{mkt_id}/perms", {"keys": ["export"]})
    assert (await call(client, ADMIN_TG, f"people/{mkt_id}/reinvite", {}))[0] == 403
    # yangi xodim: rahbar, dasturchi va moliya — yo'q
    st, d = await call(client, ADMIN_TG, "people")
    assert d["can_invite"] and not {"owner", "developer", "finance"} & {r["role"] for r in d["roles"]}
    for role, code in (("owner", 403), ("developer", 403), ("finance", 403), ("sales", 200)):
        assert (await call(client, ADMIN_TG, "people", {"role": role, "name": "Yangi Odam"}))[0] == code, role


async def test_finance_in_admins_place_does_not_get_sensitive_extras(client, ctx, team):
    async with ctx.sessionmaker() as s:
        admin = await s.get(User, team["admin"])
        await perms.set_extras(s, await s.get(User, team["owner"]), admin, ["export", "complaints", "crm.report"])
        await people.set_acting(s, await s.get(User, team["finance"]), admin)
        await s.commit()
    _, me = await call(client, FIN_TG, "me")
    assert me["acting"]["id"] == team["admin"] and "complaints" in me["extra"] and "export" not in me["extra"]
    assert (await call(client, FIN_TG, "export"))[0] == 403
    r = await client.get("/app/api/export", headers=_auth(ADMIN_TG))
    assert r.status == 200
    assert REAL_ACTOR.get() is None


async def test_text_and_course_permissions(client, ctx, team):
    """Tasdiqlash ruxsati bor xodim matnni darhol o'zgartiradi; narx ruxsati kurs qo'shishga ta'sir qilmaydi."""
    await call(client, OWNER_TG, f"people/{team['admin']}/perms", {"keys": ["texts.edit", "settings.price"]})
    st, d = await call(client, ADMIN_TG, "texts")
    item = next(i for i in d["items"] if i["can_edit"] and not i["price"])
    assert not d["can_approve"]
    st, d = await call(client, ADMIN_TG, "texts", {"key": item["key"], "lang": item["lang"], "text": item["default"] + "!"})
    assert st == 200 and d["status"] == "pending"
    async with ctx.sessionmaker() as s:
        c = await s.scalar(select(Course).where(Course.code == "truck"))
    assert (await call(client, ADMIN_TG, "settings/price", {"course_id": c.id, "usd": 21}))[0] == 200
    assert (await call(client, ADMIN_TG, "settings/course", {"code": "x1", "name": "X", "usd": 5}))[0] == 403
    st, d = await call(client, ADMIN_TG, "settings")
    assert d["can_price"] and not d["can_edit"] and not d["can_courses"] and "health" not in d
    await call(client, OWNER_TG, f"people/{team['admin']}/perms", {"keys": ["texts.approve"]})
    st, d = await call(client, ADMIN_TG, "texts", {"key": item["key"], "lang": item["lang"], "text": item["default"] + "?"})
    assert d["status"] == "active"
    st, d = await call(client, ADMIN_TG, "texts", {"key": item["key"], "lang": item["lang"], "text": ""})
    assert st == 200


async def test_related_tasks_reach_the_person(client, ctx, team):
    """Murojaatga javob berish ruxsati bo'lsa — murojaat vazifasi shu xodimning «Vazifalar»ida ham chiqadi va u bajara oladi."""
    async with ctx.sessionmaker() as s:
        t = await create_task(s, ctx, title="Murojaat: dars vaqti", group="S", kind="ticket", assignee_role=Role.ADMIN)
        other = await create_task(s, ctx, title="Boshqa ish", group="A", kind="manual", assignee_role=Role.ADMIN)
        await s.commit()
        tid, oid = t.id, other.id

    async def mine():
        st, d = await call(client, TEACHER_TG, "tasks")
        assert st == 200
        return {x["id"] for x in d["tasks"]}

    assert not {tid, oid} & await mine()
    assert (await call(client, TEACHER_TG, f"tasks/{tid}/done", {}))[0] == 403
    assert (await call(client, OWNER_TG, f"people/{team['teacher']}/perms", {"keys": ["tickets.answer"]}))[0] == 200
    assert {tid, oid} & await mine() == {tid}
    assert (await call(client, TEACHER_TG, f"tasks/{oid}/done", {}))[0] == 403
    assert (await call(client, TEACHER_TG, f"tasks/{tid}/done", {}))[0] == 200
