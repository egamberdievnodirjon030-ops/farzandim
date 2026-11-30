"""Kompyuterda .env bilan ishga tushirish: fayl o'qiladi, eski nomlar ham tushuniladi."""
from __future__ import annotations

import pytest

from lisanbot.config import Config

KEYS = ["BOT_TOKEN", "TOKEN", "OWNER_TG_IDS", "ADMINS", "ADMIN_IDS", "DEVELOPER_TG_IDS", "DATABASE_URL",
        "PUBLIC_BASE_URL", "WEB_HOST", "WEB_PORT", "TELEGRAM_WEBHOOK"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)


def test_env_file_with_legacy_names(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    # Notepad BOM, qo'shtirnoq, izoh, eski nomlar (TOKEN, ADMINS), bo'sh qiymatlar
    env.write_text('﻿TOKEN="123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"\n'
                   "ADMINS=111111111, 222222222  # adminlar\n"
                   "DATABASE_URL=\nWEB_PORT=\nPUBLIC_BASE_URL=\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    cfg = Config.from_env()
    assert cfg.bot_token == "123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw"
    assert cfg.owner_tg_ids == [111111111, 222222222]
    assert cfg.database_url == "sqlite+aiosqlite:///lisan.db"  # bo'sh qiymat — standart
    assert cfg.web_port == 8080 and cfg.web_host == "127.0.0.1"  # lokal: faqat shu kompyuter
    assert cfg.webapp_url is None


def test_ids_formats(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("BOT_TOKEN=123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw\n"
                                   "OWNER_TG_IDS=[111111111; 222222222 333333333]\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert Config.from_env().owner_tg_ids == [111111111, 222222222, 333333333]


def test_missing_or_bad_token_gives_clear_message(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("BOT_TOKEN=\nOWNER_TG_IDS=1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(RuntimeError, match="BOT_TOKEN yo'q"):
        Config.from_env(env_file=tmp_path / ".env")
    monkeypatch.setenv("BOT_TOKEN", "token-without-colon")
    with pytest.raises(RuntimeError, match="noto'g'ri"):
        Config.from_env(env_file=tmp_path / ".env")


def test_system_env_wins_over_file(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("BOT_TOKEN=123456789:AAHdqTcvCH1vGWJxfSeofSAs0K5PALDsaw\n"
                                   "PUBLIC_BASE_URL=https://from-file.example\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://bot.example.com")  # Docker/server qiymati ustun
    cfg = Config.from_env()
    assert cfg.webapp_url == "https://bot.example.com/app/" and cfg.web_host == "0.0.0.0"
