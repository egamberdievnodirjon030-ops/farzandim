"""Xodim profili (majburiy ma'lumotlar): ko'rish, saqlash, fayl yuklash.

Ruxsat: o'zi yoki rahbar/administrator tahrirlaydi; boshqa ofis xodimlari faqat ko'radi.
D guruhi (hujjatlar va to'lov) — faqat egasi va rahbar, administrator, moliya.
"""
from __future__ import annotations

from urllib.parse import quote

from aiohttp import web

from ..models import Role, User
from ..services import profile as P
from ..services.core import audit

VIEWERS = (Role.OWNER, Role.FINANCE, Role.SALES, Role.ADMIN, Role.DEVELOPER)
FILE_MAX = P.MAX_FILE


def _err():
    from .api import ApiError

    return ApiError


async def _target(session, user: User, request) -> User:
    ApiError = _err()
    raw = request.match_info["id"]
    if raw == "me":
        p = user
    else:
        from .api import _int

        p = await session.get(User, _int(raw, "id"))
    if p is None or p.role == Role.STUDENT:
        raise ApiError(404, "Topilmadi")
    if p.id != user.id and user.role not in VIEWERS:
        raise ApiError(403, "Ruxsat yo'q", "forbidden")
    return p


def _rights(user: User, p: User) -> tuple[bool, bool]:
    """(tahrirlay oladimi, hujjatlarni ko'radimi)."""
    own = p.id == user.id
    return own or user.role in P.EDITORS, own or user.role in P.DOC_VIEWERS


async def profile_get(session, ctx, user, request, body):
    p = await _target(session, user, request)
    can_edit, can_docs = _rights(user, p)
    out = P.to_json(p, can_docs=can_docs)
    out.update({"id": p.id, "name": p.full_name, "role": p.role, "can_edit": can_edit, "can_docs": can_docs,
                "required": await P.required(session) and p.role == Role.TEACHER})
    if p.role == Role.TEACHER:
        out["free_hours"] = await P.free_hours(session, p)
    return out


async def profile_save(session, ctx, user, request, body):
    ApiError = _err()
    p = await _target(session, user, request)
    can_edit, can_docs = _rights(user, p)
    if not can_edit:
        raise ApiError(403, "Faqat o'zi yoki rahbar/administrator tahrirlaydi", "forbidden")
    fields = body.get("fields") if isinstance(body.get("fields"), dict) else body
    changed = P.apply(p, fields, can_docs=can_docs)
    err = P.required_missing(p)
    if err:  # majburiy maydon bo'sh — hech narsa saqlanmaydi (endpoint xatoda rollback qiladi)
        raise ApiError(400, err, "required")
    if changed:  # qiymatlar jurnalga yozilmaydi (shaxsiy ma'lumot) — faqat qaysi maydon o'zgargani
        await audit(session, user, "profile.edit", "user", p.id, {"keys": changed})
    return {"ok": True, "changed": changed, **P.summary(p), "hours_text": P.hours_text(P.data(p).get("hours") or {})}


async def profile_file_upload(session, ctx, user, request, body):
    ApiError = _err()
    p = await _target(session, user, request)
    can_edit, can_docs = _rights(user, p)
    key = request.match_info["key"]
    f = P.BY_KEY.get(key)
    if not can_edit or f is None or f["type"] != "file" or f["g"] not in P.groups_for(p) or \
            (f["g"] == "D" and not can_docs):
        raise ApiError(403, "Ruxsat yo'q", "forbidden")
    if not request.content_type.startswith("multipart/"):
        raise ApiError(400, "Fayl kutilgan")
    reader = await request.multipart()
    data = b""
    name = mime = ""
    async for part in reader:
        if part.name != "file" or not part.filename:
            continue
        chunks, size = [], 0
        while chunk := await part.read_chunk(256 * 1024):
            size += len(chunk)
            if size > FILE_MAX:
                raise ApiError(413, "Fayl 10 MB gacha bo'lsin")
            chunks.append(chunk)
        data = b"".join(chunks)
        name, mime = part.filename[:200], (part.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        break
    if not data:
        raise ApiError(400, "Fayl kelmadi")
    P.save_file(ctx.config.materials_dir, p, key, data, name, mime)
    await audit(session, user, "profile.file", "user", p.id, {"key": key})
    return {"ok": True, **P.summary(p)}


async def profile_file_get(session, ctx, user, request, body):
    ApiError = _err()
    p = await _target(session, user, request)
    _, can_docs = _rights(user, p)
    key = request.match_info["key"]
    f = P.BY_KEY.get(key)
    if f is None or f["type"] != "file" or (f["g"] == "D" and not can_docs):
        raise ApiError(403, "Ruxsat yo'q", "forbidden")
    path = P.file_path(ctx.config.materials_dir, p, key)
    if path is None:
        raise ApiError(404, "Fayl yo'q")
    meta = P.data(p).get(key) or {}
    resp = web.FileResponse(path, headers={"Cache-Control": "private, no-store"})
    resp.headers["Content-Disposition"] = f"inline; filename*=UTF-8''{quote(meta.get('name') or path.name)}"
    if meta.get("mime"):
        resp.content_type = meta["mime"]
    return resp


def register(add) -> None:
    staff = Role.STAFF + (Role.TEACHER,)
    add("GET", "staff/{id}/profile", profile_get, staff)
    add("POST", "staff/{id}/profile", profile_save, staff)
    add("POST", "staff/{id}/profile/file/{key}", profile_file_upload, staff)
    add("GET", "staff/{id}/profile/file/{key}", profile_file_get, staff)
