"""Telefonga javob beradigan ovozli yordamchi: sozlash, ovoz va raqam tanlash, brauzerda sinash (services/voiceagent.py)."""
from __future__ import annotations

from collections.abc import Awaitable

from ..services import voiceagent as va


async def _ok(job: Awaitable):
    from .api import ApiError

    try:
        return await job
    except (va.VoiceError, ValueError) as e:
        raise ApiError(400, str(e)) from None


async def status(session, ctx, user, request, body):
    return await va.status(session, ctx)


async def save(session, ctx, user, request, body):
    await _ok(va.save(session, ctx, user, body))
    return await va.status(session, ctx)


async def setup(session, ctx, user, request, body):
    await _ok(va.setup(session, ctx, user))
    return await va.status(session, ctx)


async def options(session, ctx, user, request, body):
    """Tanlash uchun: ovozlar va ElevenLabs hisobidagi telefon raqamlar."""
    st = await va._state(session)
    return {"voices": await _ok(va.voices(ctx)), "numbers": await _ok(va.numbers(ctx, st.get("agent_id")))}


async def phone(session, ctx, user, request, body):
    await _ok(va.assign(session, ctx, user, str(body.get("id") or "")))
    return await va.status(session, ctx)


async def test_start(session, ctx, user, request, body):
    return {"url": await _ok(va.test_url(session, ctx))}


async def test_result(session, ctx, user, request, body):
    return await _ok(va.test_result(session, ctx, request.match_info["id"]))


def register(add) -> None:
    add("GET", "voice", status, "calls.settings")
    add("POST", "voice", save, "calls.settings")
    add("POST", "voice/setup", setup, "calls.settings")
    add("GET", "voice/options", options, "calls.settings")
    add("POST", "voice/phone", phone, "calls.settings")
    add("GET", "voice/test", test_start, "calls.settings")
    add("GET", "voice/test/{id}", test_result, "calls.settings")
