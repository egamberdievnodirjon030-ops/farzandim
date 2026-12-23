"""Kurslar katalogi: o'quvchi ilovasida ro'yxat va kurs sahifasi; panelda (Sozlamalar → Kurslar) matnni tahrirlash."""
from __future__ import annotations

from ..models import Course, Role
from ..services import catalog as C


def _err():
    from .api import ApiError

    return ApiError


async def _course(session, request) -> Course:
    from .api import _int

    c = await session.get(Course, _int(request.match_info["id"], "id"))
    if c is None:
        raise _err()(404, "Kurs topilmadi")
    return c


def _lang(user, request) -> str:
    q = request.query.get("lang")
    return q if q in C.LANGS else (user.lang if user.lang in C.LANGS else "uz")


async def catalog_list(session, ctx, user, request, body):
    return {"courses": await C.cards(session, _lang(user, request), user.course_id)}


async def catalog_page(session, ctx, user, request, body):
    c = await _course(session, request)
    if (not c.active or (c.info or {}).get("hidden")) and user.role == Role.STUDENT and c.id != user.course_id:
        raise _err()(404, "Kurs topilmadi")
    return await C.page(session, c, _lang(user, request), user.course_id)


async def course_ask(session, ctx, user, request, body):
    """«Menejerdan so'rash» → sotuv lidi («Saralanmagan»), yordam murojaati emas."""
    from ..services.crm import CrmError
    from ..services.crm_inbox import course_interest
    from .api import _text

    c = await _course(session, request)
    try:
        await course_interest(session, ctx, user, c.name, _text(body.get("text"), "Xabar", 2000))
    except CrmError as e:
        raise _err()(400, str(e)) from None
    return {"ok": True, "course": c.name}


async def catalog_editor(session, ctx, user, request, body):
    return C.editor(await _course(session, request))


async def catalog_save(session, ctx, user, request, body):
    c = await _course(session, request)
    await C.save(session, c, body or {}, user)
    return C.editor(c)


def register(add) -> None:
    add("GET", "catalog", catalog_list)
    add("GET", "catalog/{id}", catalog_page)
    add("POST", "catalog/{id}/ask", course_ask, (Role.STUDENT,))
    add("GET", "settings/course/{id}/info", catalog_editor, ("settings.courses", Role.ADMIN, Role.FINANCE))
    add("POST", "settings/course/{id}/info", catalog_save, "settings.courses")
