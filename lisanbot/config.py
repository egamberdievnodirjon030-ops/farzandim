"""Muhit o'zgaruvchilaridan (env) sozlamalarni o'qish.

Biznes siyosatlari (narxlar, chegirmalar, jarimalar) bu yerda EMAS — ular bazadagi
``settings`` jadvalida turadi va Axmadali bot orqali o'zgartira oladi
(qarang: ``lisanbot.domain.policy``).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _ids(raw: str | None) -> list[int]:
    if not raw:
        return []
    return [int(x) for x in raw.replace(";", ",").split(",") if x.strip()]


def _int(raw: str | None) -> int | None:
    return int(raw) if raw and raw.strip() else None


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
    backup_dir: str = "backups"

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
    def from_env(cls) -> "Config":
        e = os.environ.get
        token = e("BOT_TOKEN")
        if not token:
            raise RuntimeError("BOT_TOKEN muhit o'zgaruvchisi berilmagan (.env.example ga qarang)")
        return cls(
            bot_token=token,
            database_url=e("DATABASE_URL", "sqlite+aiosqlite:///lisan.db"),
            company_tz=e("COMPANY_TZ", "Asia/Tashkent"),
            owner_tg_ids=_ids(e("OWNER_TG_IDS")),
            developer_tg_ids=_ids(e("DEVELOPER_TG_IDS")),
            work_group_chat_id=_int(e("WORK_GROUP_CHAT_ID")),
            alerts_chat_id=_int(e("ALERTS_CHAT_ID")),
            support_chat_id=_int(e("SUPPORT_CHAT_ID")),
            web_host=e("WEB_HOST", "0.0.0.0"),
            web_port=int(e("WEB_PORT", "8080")),
            public_base_url=e("PUBLIC_BASE_URL"),
            telegram_webhook=e("TELEGRAM_WEBHOOK", "0") in ("1", "true", "yes"),
            stripe_secret_key=e("STRIPE_SECRET_KEY"),
            stripe_webhook_secret=e("STRIPE_WEBHOOK_SECRET"),
            zoom_webhook_secret=e("ZOOM_WEBHOOK_SECRET"),
            anthropic_api_key=e("ANTHROPIC_API_KEY"),
            anthropic_model=e("ANTHROPIC_MODEL", "claude-opus-5-5"),
            healthcheck_url=e("HEALTHCHECK_URL"),
            backup_dir=e("BACKUP_DIR", "backups"),
        )
