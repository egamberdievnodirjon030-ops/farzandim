"""Muhit o'zgaruvchilaridan (env) sozlamalarni o'qish.

Biznes siyosatlari (narxlar, chegirmalar, jarimalar) bu yerda EMAS — ular bazadagi
``settings`` jadvalida turadi va Axmadali bot orqali o'zgartira oladi
(qarang: ``lisanbot.domain.policy``).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_env_file(path: str | Path | None = None) -> Path | None:
    """``.env`` faylni o'qiydi: avval joriy papkadan, keyin loyiha papkasidan.

    Kompyuterda ``start.bat`` bilan ishga tushirganda token va ID lar shu fayldan olinadi.
    Tizimda allaqachon o'rnatilgan o'zgaruvchilar (Docker, server) ustun turadi.
    """
    from dotenv import load_dotenv

    candidates = [Path(path)] if path else [Path.cwd() / ".env", PROJECT_ROOT / ".env"]
    for p in candidates:
        if p.is_file():
            load_dotenv(p, override=False, encoding="utf-8-sig")  # Notepad BOM qo'shsa ham o'qiydi
            return p
    return None


def _get(*names: str, default: str | None = None) -> str | None:
    """Bir nechta nomdan birinchi bo'sh bo'lmaganini oladi (eski .env nomlari ham ishlaydi)."""
    for n in names:
        v = os.environ.get(n)
        if v is not None and v.strip() != "":
            return v.strip().strip('"').strip("'")
    return default


def _ids(raw: str | None) -> list[int]:
    """'123, 456' · '123;456' · '[123, 456]' · '123 456' — hammasi ishlaydi."""
    if not raw:
        return []
    return [int(x) for x in re.findall(r"-?\d{3,}", raw)]


def _int(raw: str | None) -> int | None:
    m = re.search(r"-?\d+", raw or "")
    return int(m.group(0)) if m else None


@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str = "sqlite+aiosqlite:///lisan.db"
    company_tz: str = "Asia/Tashkent"

    # Bootstrap: bu Telegram ID lar birinchi /start da avtomatik rol oladi.
    owner_tg_ids: list[int] = field(default_factory=list)  # Axmadali
    developer_tg_ids: list[int] = field(default_factory=list)  # Nodir (xatolar, backup)

    # Guruhlar (ixtiyoriy). Bo'lmasa xabarlar shaxsiy chatga ketadi.
    work_group_chat_id: int | None = None  # kunlik hisobot
    alerts_chat_id: int | None = None  # qizil/sariq xabarlar nusxasi
    support_chat_id: int | None = None  # yordam murojaatlari (ticket)

    # Webhook / web-server
    web_host: str = "0.0.0.0"
    web_port: int = 8080
    public_base_url: str | None = None  # https://bot.example.com (Stripe success URL uchun)
    telegram_webhook: bool = False  # True bo'lsa polling o'rniga webhook

    # Integratsiyalar (bo'sh bo'lsa o'chiq)
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    zoom_webhook_secret: str | None = None
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    healthcheck_url: str | None = None  # healthchecks.io "dead man's switch"
    # Kompyuterda https: auto — PUBLIC_BASE_URL https bo'lmasa cloudflared tunnel o'zi ochiladi; off — o'chiq
    tunnel: str = "auto"
    cloudflare_tunnel_token: str | None = None  # doimiy manzil uchun (Cloudflare Zero Trust → Tunnels)
    tunnel_protocol: str = "auto"  # auto (avval http2, keyin quic) | http2 | quic
    backup_dir: str = "backups"

    @property
    def tunnel_wanted(self) -> bool:
        if self.tunnel == "off":
            return False
        if self.cloudflare_tunnel_token:
            return True
        return not (self.public_base_url or "").startswith("https://")

    @property
    def webapp_url(self) -> str | None:
        """Mini App manzili. Telegram faqat HTTPS manzilni qabul qiladi."""
        if self.public_base_url and self.public_base_url.startswith("https://"):
            return self.public_base_url.rstrip("/") + "/app/"
        return None

    @property
    def stripe_enabled(self) -> bool:
        return bool(self.stripe_secret_key)

    @property
    def zoom_enabled(self) -> bool:
        return bool(self.zoom_webhook_secret)

    @property
    def ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @classmethod
    def from_env(cls, env_file: str | Path | None = None) -> "Config":
        load_env_file(env_file)
        g = _get
        token = g("BOT_TOKEN", "TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_TOKEN", "API_TOKEN")
        if not token:
            raise RuntimeError(
                ".env faylida BOT_TOKEN yo'q. .env ni oching va BOT_TOKEN=123456:ABC... qatorini yozing "
                "(token @BotFather dan olinadi)."
            )
        if not re.fullmatch(r"\d+:[\w-]{20,}", token):
            raise RuntimeError("BOT_TOKEN noto'g'ri ko'rinishda. To'g'ri namuna: 123456789:AAH... (@BotFather dan nusxa oling)")
        return cls(
            bot_token=token,
            database_url=g("DATABASE_URL", default="sqlite+aiosqlite:///lisan.db"),
            company_tz=g("COMPANY_TZ", default="Asia/Tashkent"),
            # Eski .env lardagi ADMINS / ADMIN_IDS ham egasi (to'liq huquq) sifatida olinadi
            owner_tg_ids=_ids(g("OWNER_TG_IDS", "OWNER_IDS", "ADMINS", "ADMIN_IDS", "ADMIN_ID", "ADMIN")),
            developer_tg_ids=_ids(g("DEVELOPER_TG_IDS", "DEVELOPER_IDS", "DEV_IDS", "DEVELOPER_ID")),
            work_group_chat_id=_int(g("WORK_GROUP_CHAT_ID")),
            alerts_chat_id=_int(g("ALERTS_CHAT_ID")),
            support_chat_id=_int(g("SUPPORT_CHAT_ID")),
            web_host=g("WEB_HOST", default="0.0.0.0" if g("PUBLIC_BASE_URL") else "127.0.0.1"),
            web_port=_int(g("WEB_PORT")) or 8080,
            public_base_url=g("PUBLIC_BASE_URL"),
            telegram_webhook=(g("TELEGRAM_WEBHOOK", default="0") or "0").lower() in ("1", "true", "yes"),
            stripe_secret_key=g("STRIPE_SECRET_KEY"),
            stripe_webhook_secret=g("STRIPE_WEBHOOK_SECRET"),
            zoom_webhook_secret=g("ZOOM_WEBHOOK_SECRET"),
            anthropic_api_key=g("ANTHROPIC_API_KEY"),
            anthropic_model=g("ANTHROPIC_MODEL", default="claude-opus-5-5"),
            healthcheck_url=g("HEALTHCHECK_URL"),
            tunnel=(g("TUNNEL", default="auto") or "auto").lower(),
            cloudflare_tunnel_token=g("CLOUDFLARE_TUNNEL_TOKEN"),
            tunnel_protocol=(g("TUNNEL_PROTOCOL", default="auto") or "auto").lower(),
            backup_dir=g("BACKUP_DIR", default="backups"),
        )
