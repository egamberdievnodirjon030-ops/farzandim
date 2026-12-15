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


@pytest.mark.parametrize(("graph_out", "want", "text"), [
    ({"error": {"message": "Error validating access token: Session has expired on Wednesday"}}, doctor.FAIL, "muddati tugagan"),
    ({"error": {"message": "API access blocked."}}, doctor.FAIL, "ilovani bloklagan"),
])
async def test_check_meta_page_token_errors(monkeypatch, capsys, graph_out, want, text):
    async def graph(_http, _base, path, **q):
        return graph_out
    monkeypatch.setattr(doctor, "_graph", graph)
    cfg = dataclasses.replace(Config(bot_token="123456:TEST"), meta_app_secret="s", meta_page_token="PAGE")
    r = doctor.Report()
    await doctor.check_meta(r, cfg)
    out = capsys.readouterr().out
    assert out.startswith(want) and text in out and r.failed


@pytest.mark.parametrize(("token", "ids", "graph_out", "want", "text"), [
    ("SECRET-TOK", ["act_1"], {"id": "5", "name": "Lisan Platforma"}, doctor.OK, "Lisan Platforma"),
    ("SECRET-TOK", ["act_1"], {"error": {"message": "API access blocked."}}, doctor.FAIL, "ilovani bloklagan"),
    ("SECRET-TOK", ["act_1"], {"error": {"message": "Invalid OAuth access token"}}, doctor.FAIL, "ishlamayapti"),
    ("SECRET-TOK", [], {}, doctor.FAIL, "META_AD_ACCOUNT_IDS yo'q"),
    ("", [], {}, doctor.WARN, "o'chiq"),
])
async def test_check_meta_ads(monkeypatch, capsys, token, ids, graph_out, want, text):
    async def graph(_http, _base, path, **q):
        assert path == "me" and q["access_token"] == "SECRET-TOK"
        return graph_out
    monkeypatch.setattr(doctor, "_graph", graph)
    cfg = dataclasses.replace(Config(bot_token="123456:TEST"), meta_ads_token=token, meta_ad_account_ids=ids)
    r = doctor.Report()
    await doctor.check_meta_ads(r, cfg)
    out = capsys.readouterr().out
    assert out.startswith(want) and text in out
    assert "SECRET-TOK" not in out  # token ekranga chiqmaydi
    assert r.failed == (want == doctor.FAIL)
