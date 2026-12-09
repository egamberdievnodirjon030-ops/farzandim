"""Fayllar: video darslar, rasmlar, audio, PDF ish varaqlari, to'lov cheklari.

Lisan Academy'dan: katta fayl bo'laklab yuklanadi (uzilsa shu bo'lak qayta yuboriladi), brauzerga imzolangan havola
beriladi — video xotiraga olinmay, Range bilan bo'lib-bo'lib uzatiladi (oldinga/orqaga o'tkazish ishlaydi).
"""
from __future__ import annotations

import mimetypes
import re
import secrets
import time
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Media, User
from ..security import sign
from ..timeutil import utcnow
from .errors import AppError

CHUNK_MAX = 16 * 1024 * 1024
KINDS = {
    "video": ("mp4", "webm", "mov", "m4v", "mkv"),
    "image": ("png", "jpg", "jpeg", "gif", "webp", "svg"),
    "audio": ("mp3", "m4a", "ogg", "oga", "wav", "aac", "opus"),
    "pdf": ("pdf",),
}


def root(cfg) -> Path:
    return Path(cfg.media_dir)


def max_bytes(cfg) -> int:
    return int(cfg.upload_max_mb) * 1024 * 1024


def kind_of(name: str, mime: str = "") -> str:
    ext = (name or "").rsplit(".", 1)[-1].lower() if "." in (name or "") else ""
    for kind, exts in KINDS.items():
        if ext in exts:
            return kind
    m = (mime or "").split("/")[0]
    return m if m in ("video", "image", "audio") else ("pdf" if mime == "application/pdf" else "file")


def new_disk_name(original: str | None) -> str:
    ext = (original or "").rsplit(".", 1)[-1].lower() if "." in (original or "") else ""
    ext = ext if re.fullmatch(r"[a-z0-9]{1,6}", ext) else "bin"
    return f"{time.strftime('%Y/%m')}/{secrets.token_hex(10)}.{ext}"


def part_path(cfg, user_id: int, uid: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12,32}", uid or ""):
        raise AppError("Yuklash identifikatori noto'g'ri")
    return root(cfg) / "tmp" / f"{user_id}-{uid}.part"


def disk_path(cfg, m: Media) -> Path | None:
    p = root(cfg) / m.file_path
    try:
        p.resolve().relative_to(root(cfg).resolve())
    except ValueError:
        return None
    return p if p.is_file() else None


async def register(session: AsyncSession, author: User | None, rel: str, name: str, mime: str, size: int,
                   title: str = "", private: bool = False) -> Media:
    mime = mime or mimetypes.guess_type(name)[0] or "application/octet-stream"
    m = Media(title=(title or name)[:200], kind=kind_of(name, mime), file_path=rel, file_name=name[:200],
              mime=mime[:100], size=size, private=private, created_by=author.id if author else None)
    session.add(m)
    await session.flush()
    return m


def link(cfg, m: Media, ttl: int = 6 * 3600) -> str:
    """Imzolangan havola. Soat davomida o'zgarmaydi — brauzer rasm va videoni keshdan oladi."""
    hour = int(time.time()) // 3600 * 3600
    return f"/m/{m.id}?k=" + sign(cfg.secret_key, "media", str(m.id), ttl + 3600, now=hour)


def describe(cfg, m: Media | None) -> dict | None:
    if m is None or m.deleted_at:
        return None
    ext = (m.file_name or "").rsplit(".", 1)[-1].upper()[:5] if "." in (m.file_name or "") else ""
    return {"id": m.id, "title": m.title, "kind": m.kind, "name": m.file_name, "size": m.size, "ext": ext,
            "mime": m.mime, "url": link(cfg, m)}


async def get_media(session: AsyncSession, mid) -> Media | None:
    try:
        mid = int(mid)
    except (TypeError, ValueError):
        return None
    m = await session.get(Media, mid)
    return None if m is None or m.deleted_at else m


async def remove(session: AsyncSession, cfg, m: Media) -> None:
    m.deleted_at = utcnow()
    p = disk_path(cfg, m)
    if p is not None:
        p.unlink(missing_ok=True)
