"""Server tekshiruvi (doctor): Instagram/Messenger kalitlarini Meta'dan sinash."""
from __future__ import annotations

import dataclasses

import pytest

from lisanbot import doctor
from lisanbot.config import Config


def _fake_graph(page_type="PAGE", expires=0):
    async def graph(_http, _base, path, **q):
        if path == "app":
            return {"id": "111", "name": "Lisan Platforma"} if q["access_token"] == "PAGE" else {
                "error": {"message": "Invalid OAuth access token"}}
        if path == "debug_token":
            if q["access_token"] != "111|good":
                return {"error": {"message": "Error validating client secret."}}
            return {"data": {"is_valid": True, "type": page_type, "expires_at": expires}}
        return {"name": "Lisan Academy", "id": "9"}
    return graph


@pytest.mark.parametrize(("secret", "token", "kind", "exp", "want", "text"), [
    ("good", "PAGE", "PAGE", 0, doctor.OK, "kalitlar to'g'ri"),
    ("bad", "PAGE", "PAGE", 0, doctor.FAIL, "META_APP_SECRET noto'g'ri"),
    ("good", "WRONG", "PAGE", 0, doctor.FAIL, "META_PAGE_TOKEN ishlamayapti"),
    ("good", "PAGE", "USER", 0, doctor.FAIL, "sahifa tokeni emas"),
    ("good", "PAGE", "PAGE", 1800000000, doctor.WARN, "muddatli"),
    ("good", "", "PAGE", 0, doctor.FAIL, "kalitlardan biri yo'q"),
    ("", "", "PAGE", 0, doctor.WARN, "o'chiq"),
])
async def test_check_meta(monkeypatch, capsys, secret, token, kind, exp, want, text):
    monkeypatch.setattr(doctor, "_graph", _fake_graph(kind, exp))
    cfg = dataclasses.replace(Config(bot_token="123456:TEST"), meta_app_secret=secret, meta_page_token=token)
    r = doctor.Report()
    await doctor.check_meta(r, cfg)
    out = capsys.readouterr().out
    assert out.startswith(want) and text in out
    assert "PAGE" not in out.replace("PAGE_TOKEN", "")  # token hech qachon ekranga chiqmaydi
    assert r.failed == (want == doctor.FAIL)
