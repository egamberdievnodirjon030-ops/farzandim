"""Muhit o'zgaruvchilaridan (env) sozlamalarni o'qish.

Narxlar (tariflar), karta raqami, kunlik maqsad kabi biznes sozlamalari bu yerda EMAS — ular bazadagi
``settings`` jadvalida turadi va administrator paneldan o'zgartiradi (``services/settings.py``).
"""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path: str | Path | None = None) -> Path | None:
    """``.env`` faylni o'qiydi: avval joriy papkadan, keyin loyiha papkasidan. Tizim o'zgaruvchilari ustun turadi."""
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        return None
    candidates = [Path(path)] if path else [d / n for n in (".env", ".env.txt") for d in (Path.cwd(), PROJECT_ROOT)]
    for p in candidates:
        if p.is_file():
            load_dotenv(p, override=False, encoding="utf-8-sig")
            return p
    return None


def _get(*names: str, default: str | None = None) -> str | None:
    for n in names:
        v = os.environ.get(n)
        if v is not None and v.strip() != "":
            return v.strip().strip('"').strip("'")
    return default


def _int(raw: str | None, default: int) -> int:
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Config:
    secret_key: str = "dev-secret-change-me"
    database_url: str = "sqlite+aiosqlite:///farzandim.db"
    tz: str = "Asia/Tashkent"
    web_host: str = "0.0.0.0"
    web_port: int = 8080
    public_base_url: str | None = None
    media_dir: str = "media"  # video darslar, rasmlar, PDF ish varaqlari, to'lov cheklari
    upload_max_mb: int = 2000  # bitta fayl (video) hajmi chegarasi
    # Birinchi ishga tushirishda shu telefon va parol bilan administrator yaratiladi (keyin paneldan o'zgartiriladi)
    admin_phone: str | None = None
    admin_password: str | None = None
    seed_demo: bool = False  # bo'sh bazaga namuna kurslar (2–6-sinflar) qo'shish
    trust_proxy: bool = False  # ilova Caddy/nginx ortida: mijoz IP manzili X-Forwarded-For'dan olinadi
    # Video darslar (WebRTC). TURN — o'quvchi va o'qituvchi to'g'ridan-to'g'ri ulana olmasa (mobil internet)
    turn_secret: str | None = None  # coturn --static-auth-secret (vaqtinchalik login yaratiladi)
    turn_urls: tuple[str, ...] = ()  # turn:server:3478?transport=udp ... (bo'sh — PUBLIC_BASE_URL dan)
    turn_username: str | None = None  # doimiy login/parol (boshqa TURN xizmati)
    turn_password: str | None = None
    room_max: int = 25  # bitta video darsdagi o'quvchilar soni (peer-to-peer: ko'proq bo'lsa sifat tushadi)

    @property
    def secure_cookies(self) -> bool:
        return (self.public_base_url or "").startswith("https://")

    @classmethod
    def from_env(cls, env_file: str | Path | None = None) -> Config:
        load_env_file(env_file)
        g = _get
        secret = g("SECRET_KEY")
        if not secret:
            # Kalit berilmasa — loyiha papkasida bir marta yaratib saqlanadi (sessiyalar qayta ishga tushganda ham saqlansin)
            key_file = PROJECT_ROOT / ".secret_key"
            if key_file.is_file():
                secret = key_file.read_text().strip()
            else:
                secret = secrets.token_urlsafe(32)
                try:
                    key_file.write_text(secret)
                except OSError:  # pragma: no cover - faqat o'qiladigan papka
                    pass
        return cls(
            secret_key=secret,
            database_url=g("DATABASE_URL", default="sqlite+aiosqlite:///farzandim.db"),
            tz=g("TZ_NAME", "COMPANY_TZ", default="Asia/Tashkent"),
            web_host=g("WEB_HOST", default="0.0.0.0"),
            web_port=_int(g("WEB_PORT", "PORT"), 8080),
            public_base_url=g("PUBLIC_BASE_URL"),
            media_dir=g("MEDIA_DIR", default=str(PROJECT_ROOT / "media")),
            upload_max_mb=_int(g("UPLOAD_MAX_MB"), 2000),
            admin_phone=g("ADMIN_PHONE"),
            admin_password=g("ADMIN_PASSWORD"),
            seed_demo=(g("SEED_DEMO", default="0") or "0").lower() in ("1", "true", "yes", "ha"),
            trust_proxy=(g("TRUST_PROXY", default="0") or "0").lower() in ("1", "true", "yes", "ha"),
            turn_secret=g("TURN_SECRET"),
            turn_urls=tuple(u.strip() for u in (g("TURN_URLS", default="") or "").split(",") if u.strip()),
            turn_username=g("TURN_USERNAME"),
            turn_password=g("TURN_PASSWORD"),
            room_max=max(2, _int(g("ROOM_MAX"), 25)),
        )
