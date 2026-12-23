# ruff: noqa: F811 — client — pytest fixture
"""Dars kontentiga fayl biriktirish: faqat Ta'lim kutubxonasidagi material. O'qituvchi bitta o'quvchiga yuborgan
shaxsiy material id'si bilan uning nomi va havolasini olib bo'lmaydi; avvaldan turgan fayllar saqlanaveradi."""
from __future__ import annotations

import pytest

from lisanbot.domain.timeutil import utcnow
from lisanbot.models import LmsBlock, LmsLesson, LmsTask, Material, Role, User
from lisanbot.services import lms as L

from .conftest import OWNER_TG, make_staff
from .test_webapp import call, client  # noqa: F401 — fixture

EXPERT_TG = 2010
SECRET, SECRET_URL = "Alining shaxsiy fayli", "https://example.com/shaxsiy.mp4"


@pytest.fixture
async def files(ctx, team) -> dict[str, int]:
    """lib, lib2 — kutubxona; private — o'quvchiga shaxsiy yuborilgan; deleted — kutubxonadan o'chirilgan."""
    async with ctx.sessionmaker() as s:
        rows = {
            "lib": Material(author_id=team["owner"], library=True, kind="link", title="Umumiy", url="https://example.com/a"),
            "lib2": Material(author_id=team["owner"], library=True, kind="link", title="Umumiy 2", url="https://example.com/b"),
            "private": Material(author_id=team["teacher"], library=False, kind="link", title=SECRET, url=SECRET_URL),
            "deleted": Material(author_id=team["owner"], library=True, kind="link", title="Eski", deleted_at=utcnow()),
        }
        s.add_all(rows.values())
        await s.commit()
        return {k: m.id for k, m in rows.items()}


@pytest.fixture
async def lesson(ctx, team, client) -> int:
    """Ekspertga biriktirilgan kursdagi bo'sh dars."""
    async with ctx.sessionmaker() as s:
        eid = (await make_staff(s, Role.EXPERT, "Kurs Eksperti", EXPERT_TG)).id
        await s.commit()
    _, c = await call(client, OWNER_TG, "lms/courses", {"title": "Speaking"})
    assert (await call(client, OWNER_TG, "lms/experts", {"user_id": eid, "course_ids": [c["id"]]}))[0] == 200
    _, d = await call(client, OWNER_TG, f"lms/courses/{c['id']}")
    _, les = await call(client, OWNER_TG, f"lms/modules/{d['tree'][0]['id']}/lessons", {"title": "1.1"})
    return les["id"]


async def _block(client, lesson: int, btype: str) -> str:
    _, r = await call(client, EXPERT_TG, f"lms/lessons/{lesson}/blocks", {"type": btype})
    return f"lms/blocks/{r['block']['id']}"


async def _targets(client, lesson: int) -> dict:
    """Fayl biriktiriladigan hamma joy: nom → (manzil, id'lardan so'rov yasovchi)."""
    out = {t: (await _block(client, lesson, t), lambda *ids: {"data": {"title": "T", "material_id": ids[-1]}})
           for t in ("video", "audio", "image")}
    out["files"] = (await _block(client, lesson, "files"), lambda *ids: {"data": {"title": "T", "material_ids": list(ids)}})
    out["pinned"] = (f"lms/lessons/{lesson}", lambda *ids: {"title": "T", "pinned": list(ids)})
    _, r = await call(client, EXPERT_TG, f"lms/lessons/{lesson}/tasks", {"type": "single"})
    out["task"] = (f"lms/tasks/{r['task']['id']}", lambda *ids: {"title": "T", "media_id": ids[-1]})
    return out


def _attached(d: dict) -> dict:
    """Muharrir javobidan: qayerda qaysi fayllar turibdi."""
    out = {b["type"]: [m["id"] for m in b.get("files") or [b.get("media")] if m] for b in d["blocks"]}
    return dict(out, pinned=[m["id"] for m in d["pinned"]], task=[t["media"]["id"] for t in d["tasks"] if t["media"]])


async def test_expert_cannot_attach_private_or_deleted_material(client, files, lesson):
    targets = await _targets(client, lesson)
    for name, (path, body) in targets.items():
        status, _ = await call(client, EXPERT_TG, path, body(files["lib"]))
        assert status == 200, name
        for bad in (files["private"], files["deleted"], 999999):
            # kutubxona fayli bilan birga yuborilsa ham o'tmaydi
            status, r = await call(client, EXPERT_TG, path, body(files["lib"], bad))
            assert (status, r["error"]) == (404, "Fayl topilmadi"), (name, bad)
            assert SECRET not in str(r) and SECRET_URL not in str(r)
    # rahbariyat uchun ham shu qoida: kontent hamma o'quvchiga ko'rinadi
    path, body = targets["video"]
    assert (await call(client, OWNER_TG, path, body(files["private"])))[0] == 404

    _, d = await call(client, EXPERT_TG, f"lms/lessons/{lesson}/edit")
    assert _attached(d) == {k: [files["lib"]] for k in targets}  # rad etilgan so'rov hech narsani o'zgartirmadi
    assert SECRET not in str(d) and SECRET_URL not in str(d)


async def test_existing_attachments_still_save_and_copy(ctx, client, files, lesson):
    """Eski kontentda kutubxonada yo'q (yoki keyin o'chirilgan) fayl bo'lsa — tahrirlash va nusxalash to'xtamaydi."""
    old = files["private"]
    targets = await _targets(client, lesson)
    async with ctx.sessionmaker() as s:
        for t in ("video", "audio", "image"):
            b = await s.get(LmsBlock, int(targets[t][0].rsplit("/", 1)[-1]))
            b.data = dict(b.data, material_id=old)
        fb = await s.get(LmsBlock, int(targets["files"][0].rsplit("/", 1)[-1]))
        fb.data = dict(fb.data, material_ids=[old, files["deleted"]])
        (await s.get(LmsLesson, lesson)).pinned = [old, files["deleted"]]
        tid = int(targets["task"][0].rsplit("/", 1)[-1])
        (await s.get(LmsTask, tid)).media_id = old
        await s.commit()

    many = (old, files["deleted"], files["lib"])  # eskilari qoladi, yoniga kutubxonadan yangisi qo'shiladi
    for name, (path, body) in targets.items():
        status, r = await call(client, EXPERT_TG, path, body(*many) if name in ("files", "pinned") else body(old))
        assert status == 200, (name, r)
    _, d = await call(client, EXPERT_TG, f"lms/lessons/{lesson}/edit")
    kept = {k: [old, files["lib"]] if k in ("files", "pinned") else [old] for k in targets}
    assert _attached(d) == kept and d["lesson"]["pinned"] == list(many)

    for name, (path, _) in targets.items():  # nusxa olish
        status, r = await call(client, EXPERT_TG, path + "/copy", {})
        assert status == 200, (name, r)
        copied = r.get("block") or r.get("task")
        if copied:
            assert [m["id"] for m in copied.get("files") or [copied["media"]] if m] == kept[name]

    # bir marta almashtirilgach eski shaxsiy faylni qaytarib qo'yib bo'lmaydi; bo'shatish esa mumkin
    path, body = targets["video"]
    assert (await call(client, EXPERT_TG, path, body(files["lib2"])))[0] == 200
    assert (await call(client, EXPERT_TG, path, body(old)))[0] == 404
    status, r = await call(client, EXPERT_TG, path, body(None))
    assert status == 200 and r["block"]["data"]["material_id"] is None


async def test_course_import_drops_unknown_materials(ctx, team, files):
    """Eksport faylidagi kutubxonada yo'q id'lar tashlab ketiladi, kursning qolgani to'liq yoziladi."""
    blocks = [{"type": "video", "data": {"title": "Shaxsiy", "material_id": files["private"]}},
              {"type": "image", "data": {"title": "Umumiy", "material_id": files["lib"]}},
              {"type": "files", "data": {"title": "Fayllar", "material_ids": [files["private"], files["lib2"], 999999]}},
              {"type": "text", "data": {"title": "Matn", "html": "<p>A &amp; B</p>"}}]
    payload = {"format": "lisan-lms-course", "course": {"title": "Import"},
               "modules": [{"title": "M", "lessons": [{"title": "1.1", "blocks": blocks}]}]}
    async with ctx.sessionmaker() as s:
        c = await L.import_course(s, await s.get(User, team["owner"]), payload)
        x = (await L.tree(s, c.id))[0]["lessons"][0]["lesson"]
        video, image, fb, text = await L.lesson_blocks(s, x.id)
        assert video.data["title"] == "Shaxsiy" and video.data["material_id"] is None
        assert image.data["material_id"] == files["lib"] and fb.data["material_ids"] == [files["lib2"]]
        assert text.data["html"] == "<p>A &amp; B</p>"
