"""Disk boshqaruvi: dars yozuvlari serverda to'lib qolmasligi uchun.

- Yangi yozuv serverda turadi (tez ochiladi), ``recordings_local_days`` kundan keyin Storage Box'ga ko'chadi.
- ``Policy.video_keep_days`` kundan eski yozuv o'chiriladi (0 — muddatsiz).
- Serverda joy ``disk_min_free_gb`` dan kamaysa: avval eski yozuvlar Storage Box'ga ko'chadi, u ham bo'lmasa
  eng eski yozuvlar o'chadi (oxirgi 24 soatdagilar hech qachon), rahbar va dasturchiga xabar boradi.
- Kunlik backup nusxasi ham Storage Box'ga ko'chiriladi (server buzilsa ham baza saqlanib qoladi).

Storage Box ``ARCHIVE_DIR`` papkasiga ulanadi (deploy/storagebox.sh). Ulanish uzilsa papka bo'sh qoladi —
shuning uchun ichida ``.lisan-archive`` belgisi bo'lmasa arxiv ishlatilmaydi (aks holda yozuvlar
serverning o'z diskiga, ko'rinmas joyga tushib, uni to'ldirardi).
"""
from __future__ import annotations

import asyncio
import logging
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select

from ..domain.timeutil import utcnow
from ..models import Recording, Role
from .core import Ctx, get_policy, notify_developers, notify_roles

log = logging.getLogger(__name__)

ARCHIVE_MARKER = ".lisan-archive"
GB = 1024 ** 3
UPLOAD_WINDOW = timedelta(hours=7)  # yozuv bo'laklari dars tugagach 6 soatgacha kelishi mumkin (token muddati)
PRESSURE_MIN_AGE = timedelta(hours=24)  # joy tugasa ham oxirgi sutkadagi yozuvlarga tegilmaydi
ARCHIVE_BACKUPS_KEEP = 60
BATCH = 200


def free_bytes(path: Path) -> int:
    """Papka joylashgan diskdagi bo'sh joy (testlarda almashtiriladi)."""
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free


def total_bytes(path: Path) -> int:
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).total


def archive_root(cfg) -> Path | None:
    """Ulangan Storage Box papkasi yoki None (sozlanmagan yoki hozir ulanmagan)."""
    if not cfg.archive_dir:
        return None
    root = Path(cfg.archive_dir)
    try:
        return root if (root / ARCHIVE_MARKER).is_file() else None
    except OSError:  # tarmoq diski javob bermayapti
        return None


def archive_state(cfg) -> str:
    """off — sozlanmagan | ok — ulangan | missing — sozlangan, lekin ulanmagan."""
    if not cfg.archive_dir:
        return "off"
    return "ok" if archive_root(cfg) else "missing"


def _local(cfg, rec: Recording) -> Path:
    return Path(cfg.recordings_dir) / rec.path


def _archived(root: Path, rec: Recording) -> Path:
    return root / "recordings" / rec.path


def rec_file(cfg, rec: Recording) -> Path | None:
    """Yozuv fayli qayerda bo'lsa o'sha (server yoki Storage Box); o'chirilgan/topilmasa None."""
    if rec.storage == "gone":
        return None
    root = archive_root(cfg)
    places = [_local(cfg, rec)]
    if root is not None:
        places.insert(0 if rec.storage == "archive" else 1, _archived(root, rec))
    for p in places:
        try:
            if p.is_file():
                return p
        except OSError:
            continue
    return None


def _unlink(*paths: Path) -> None:
    for p in paths:
        try:
            p.unlink(missing_ok=True)
        except OSError:
            log.warning("o'chirib bo'lmadi: %s", p)


def _remove_files(cfg, rec: Recording) -> None:
    local = _local(cfg, rec)
    paths = [local, local.with_suffix(local.suffix + ".seq")]
    root = archive_root(cfg)
    if root is not None:
        paths.append(_archived(root, rec))
    _unlink(*paths)


def _copy(src: Path, dst: Path) -> bool:
    """Xavfsiz nusxa: vaqtinchalik nomga yoziladi, hajmi tekshiriladi, keyin nomi almashtiriladi."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    try:
        shutil.copyfile(src, tmp)
        if tmp.stat().st_size != src.stat().st_size:
            tmp.unlink(missing_ok=True)
            return False
        tmp.replace(dst)
        return True
    except OSError:
        log.exception("Storage Box'ga nusxa olinmadi: %s", src)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return False


# ------------------------------------------------------------------ ishlar
async def _expire(ctx: Ctx, cutoff: datetime, now: datetime) -> int:
    """Saqlash muddati o'tgan yozuvlarni o'chiradi (bazada qator qoladi: «o'chirilgan» deb ko'rinadi)."""
    n = 0
    while True:
        async with ctx.sessionmaker() as s:
            rows = list(await s.scalars(select(Recording).where(Recording.storage != "gone",
                                                                Recording.created_at < cutoff)
                                        .order_by(Recording.id).limit(BATCH)))
            for rec in rows:
                await asyncio.to_thread(_remove_files, ctx.config, rec)
                rec.storage, rec.removed_at = "gone", now
            await s.commit()
        n += len(rows)
        if len(rows) < BATCH:
            return n


async def _archive_one(ctx: Ctx, root: Path, rec_id: int) -> int:
    """Bitta yozuvni Storage Box'ga ko'chiradi; bo'shagan baytlar soni (0 — ko'chmadi)."""
    async with ctx.sessionmaker() as s:  # nusxa olinayotganda baza ulanishi band turmasin
        rec = await s.get(Recording, rec_id)
        if rec is None or rec.storage != "local":
            return 0
        src, dst = _local(ctx.config, rec), _archived(root, rec)
    if src.is_file():
        size = src.stat().st_size
        if not await asyncio.to_thread(_copy, src, dst):
            return 0
    elif dst.is_file():  # oldingi safar ko'chgan, baza yangilanmay qolgan
        size = 0
    else:
        return 0
    async with ctx.sessionmaker() as s:
        rec = await s.get(Recording, rec_id)
        if rec is None or rec.storage != "local":
            return 0
        rec.storage = "archive"
        await s.commit()
    await asyncio.to_thread(_unlink, src, src.with_suffix(src.suffix + ".seq"))
    return size or 1


async def _archive_older(ctx: Ctx, root: Path, cutoff: datetime, deadline: float) -> int:
    n = 0
    async with ctx.sessionmaker() as s:
        ids = list(await s.scalars(select(Recording.id).where(Recording.storage == "local",
                                                              Recording.created_at < cutoff)
                                   .order_by(Recording.id).limit(BATCH * 5)))
    for rid in ids:
        if time.monotonic() > deadline:
            break
        if await _archive_one(ctx, root, rid):
            n += 1
    return n


async def _finished_local(ctx: Ctx, now: datetime, min_age: timedelta, limit: int = BATCH) -> list[int]:
    """Serverdagi tugagan yozuvlar, eng eskisi birinchi."""
    async with ctx.sessionmaker() as s:
        return list(await s.scalars(select(Recording.id).where(
            Recording.storage == "local", Recording.created_at < now - min_age,
            (Recording.done.is_(True)) | (Recording.created_at < now - UPLOAD_WINDOW))
            .order_by(Recording.created_at, Recording.id).limit(limit)))


async def _drop(ctx: Ctx, rec_id: int, now: datetime) -> None:
    async with ctx.sessionmaker() as s:
        rec = await s.get(Recording, rec_id)
        if rec is None or rec.storage == "gone":
            return
        await asyncio.to_thread(_remove_files, ctx.config, rec)
        rec.storage, rec.removed_at = "gone", now
        await s.commit()


async def _relieve_local(ctx: Ctx, root: Path | None, now: datetime, deadline: float, stats: dict) -> None:
    """Serverda joy kam: eski yozuvlarni Storage Box'ga ko'chiradi, bo'lmasa — eng eskilarini o'chiradi."""
    local = Path(ctx.config.recordings_dir)
    need = ctx.config.disk_min_free_gb * GB
    target = need + need // 2  # biroz zaxira bilan — har 10 daqiqada qayta-qayta ishlamasligi uchun
    if free_bytes(local) >= need:
        return
    stats["low_local"] = True
    if root is not None:
        for rid in await _finished_local(ctx, now, UPLOAD_WINDOW, limit=BATCH * 5):
            if free_bytes(local) >= target or time.monotonic() > deadline:
                break
            if await _archive_one(ctx, root, rid):
                stats["moved"] += 1
    if free_bytes(local) >= need:
        return
    for rid in await _finished_local(ctx, now, PRESSURE_MIN_AGE, limit=BATCH * 5):
        if free_bytes(local) >= target:
            break
        await _drop(ctx, rid, now)
        stats["dropped"] += 1


async def _relieve_archive(ctx: Ctx, root: Path, now: datetime, stats: dict) -> None:
    need = ctx.config.disk_min_free_gb * GB
    if free_bytes(root) >= need:
        return
    stats["low_archive"] = True
    target = need + need // 2
    async with ctx.sessionmaker() as s:
        ids = list(await s.scalars(select(Recording.id).where(Recording.storage == "archive")
                                   .order_by(Recording.created_at, Recording.id).limit(BATCH * 5)))
    for rid in ids:
        if free_bytes(root) >= target:
            break
        await _drop(ctx, rid, now)
        stats["dropped_archive"] += 1


def _sync_backups(cfg, root: Path) -> int:
    """Kunlik backup fayllarini Storage Box'ga nusxalaydi (serverning o'zi buzilsa ham baza qoladi)."""
    src_dir, dst_dir = Path(cfg.backup_dir), root / "backups"
    n = 0
    for f in sorted(src_dir.glob("lisan_*")):
        dst = dst_dir / f.name
        try:
            if dst.is_file() and dst.stat().st_size == f.stat().st_size:
                continue
        except OSError:
            continue
        if _copy(f, dst):
            n += 1
    try:
        for old in sorted(dst_dir.glob("lisan_*"))[:-ARCHIVE_BACKUPS_KEEP]:
            old.unlink(missing_ok=True)
    except OSError:
        pass
    return n


def _drop_stale_parts(cfg, max_age_s: float = 48 * 3600) -> int:
    """Oxiriga yetmagan yuklashlar (ilova yopilgan, bekor qilingan): 2 kundan keyin diskdan o'chadi."""
    n = 0
    for p in (Path(cfg.materials_dir) / "tmp").glob("*"):
        try:
            if p.suffix in (".part", ".seq") and time.time() - p.stat().st_mtime > max_age_s:
                p.unlink(missing_ok=True)
                n += p.suffix == ".part"
        except OSError:
            continue
    return n


async def maintain(ctx: Ctx, now: datetime | None = None, budget_s: float = 300) -> dict:
    """Har 10 daqiqada (scheduler): muddati o'tganini o'chirish, arxivga ko'chirish, joyni nazorat qilish."""
    now = now or utcnow()
    cfg = ctx.config
    deadline = time.monotonic() + budget_s
    stats = {"expired": 0, "archived": 0, "moved": 0, "dropped": 0, "dropped_archive": 0, "backups": 0,
             "low_local": False, "low_archive": False}
    async with ctx.sessionmaker() as s:
        keep = (await get_policy(s)).video_keep_days
    if keep and keep > 0:
        stats["expired"] = await _expire(ctx, now - timedelta(days=keep), now)
    await asyncio.to_thread(_drop_stale_parts, cfg)
    root = archive_root(cfg)
    if root is not None:
        stats["archived"] = await _archive_older(ctx, root, now - timedelta(days=max(cfg.recordings_local_days, 1)),
                                                 deadline)
        stats["backups"] = await asyncio.to_thread(_sync_backups, cfg, root)
        await _relieve_archive(ctx, root, now, stats)
    await _relieve_local(ctx, root, now, deadline, stats)
    await _report(ctx, now, root, stats)
    return stats


async def _report(ctx: Ctx, now: datetime, root: Path | None, stats: dict) -> None:
    cfg = ctx.config
    day = f"{now:%Y-%m-%d}"
    async with ctx.sessionmaker() as s:
        if cfg.archive_dir and root is None:
            await notify_developers(
                s, ctx, f"⚠️ Storage Box ulanmagan: <code>{cfg.archive_dir}</code> da «{ARCHIVE_MARKER}» yo'q.\n"
                "Eski yozuvlar va backup ko'chirilmayapti. Serverda: <code>mount -a</code> va "
                "<code>sudo bash deploy/storagebox.sh</code>.", dedup=f"archive_missing:{day}")
        if stats["low_local"] or stats["low_archive"]:
            free = free_bytes(Path(cfg.recordings_dir)) / GB
            lines = [f"⚠️ <b>Diskda joy kam</b> — serverda {free:.1f} GB bo'sh (chegara {cfg.disk_min_free_gb} GB)."]
            if stats["moved"]:
                lines.append(f"• {stats['moved']} ta yozuv muddatidan oldin Storage Box'ga ko'chirildi.")
            if stats["dropped"] or stats["dropped_archive"]:
                lines.append(f"• Joy bo'shatish uchun {stats['dropped'] + stats['dropped_archive']} ta eng eski "
                             "dars yozuvi o'chirildi.")
            if stats["low_archive"]:
                lines.append(f"• Storage Box ham to'lmoqda: {free_bytes(root) / GB:.1f} GB bo'sh.")
            lines.append("Yechim: Storage Box ulang yoki kattaroq tarifga o'ting, yoki Sozlamalarda "
                         "«video_keep_days» ni kamaytiring.")
            text = "\n".join(lines)
            await notify_developers(s, ctx, text, dedup=f"disk_low:{day}")
            await notify_roles(s, [Role.OWNER], text, dedup=f"disk_low:{day}")
        await s.commit()


async def status(session, ctx: Ctx) -> dict:
    """Panel «Tizim holati» uchun: disk, Storage Box, yozuvlar hajmi."""
    cfg = ctx.config
    local = Path(cfg.recordings_dir)
    out: dict = {"disk": None, "archive": {"state": archive_state(cfg)}, "min_free_gb": cfg.disk_min_free_gb,
                 "local_days": cfg.recordings_local_days,
                 "keep_days": (await get_policy(session)).video_keep_days}
    try:
        out["disk"] = {"free_gb": round(free_bytes(local) / GB, 1), "total_gb": round(total_bytes(local) / GB, 1)}
    except OSError:
        pass
    root = archive_root(cfg)
    if root is not None:
        try:
            out["archive"].update(free_gb=round(free_bytes(root) / GB, 1), total_gb=round(total_bytes(root) / GB, 1))
        except OSError:
            pass
    rows = await session.execute(select(Recording.storage, func.count(Recording.id), func.sum(Recording.size))
                                 .group_by(Recording.storage))
    out["recordings"] = {k: {"count": int(c or 0), "gb": round(int(b or 0) / GB, 1)} for k, c, b in rows}
    return out
