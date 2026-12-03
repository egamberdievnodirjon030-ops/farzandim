"""Kompyuterda ishlagan botning bazasini serverga ko'chirish (SQLite → PostgreSQL).

Serverda:  sudo bash deploy/import_pc.sh /root/kochirish.zip
    ichida:  python -m lisanbot.transfer /app/import/lisan.db --yes

Serverdagi baza TOZALANIB, kompyuterdagisi yoziladi (xodimlar, o'quvchilar, to'lovlar, darslar — hammasi).
``lisan.db-wal`` fayli yonida bo'lsa, undagi oxirgi yozuvlar ham olinadi (bot oynasi to'satdan yopilgan bo'lsa).
Kompyuterdagi baza eskiroq versiyada bo'lsa, avval uning nusxasiga yangi ustunlar qo'shiladi.
Biror jadval to'liq yozilmasa — hammasi bekor qilinadi, serverdagi baza o'zgarmaydi.
"""
from __future__ import annotations

import argparse
import asyncio
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

from sqlalchemy import Integer, String, func, select, text

from .config import Config
from .db import Base, create_all, make_engine

CHUNK = 500
LABELS = [("users", "foydalanuvchi"), ("enrollments", "kurs yozilishi"), ("payments", "to'lov"), ("lessons", "dars"),
          ("materials", "material"), ("recordings", "video yozuv"), ("tasks", "vazifa")]


def snapshot(src: Path, dst: Path) -> None:
    """Bir butun nusxa: SQLite WAL dagi yozuvlarni ham qo'shib oladi, asl fayl o'zgarmaydi."""
    a, b = sqlite3.connect(str(src)), sqlite3.connect(str(dst))
    try:
        a.backup(b)
    finally:
        a.close()
        b.close()


def summary(counts: dict[str, int]) -> str:
    return ", ".join(f"{counts.get(t, 0)} {name}" for t, name in LABELS)


def _fit(table, row: dict) -> dict:
    """SQLite matn uzunligini tekshirmaydi, PostgreSQL esa uzun matnni qabul qilmaydi — chegaraga qisqartiriladi."""
    for col in table.columns:
        v = row.get(col.name)
        if isinstance(v, str) and isinstance(col.type, String) and col.type.length and len(v) > col.type.length:
            row[col.name] = v[: col.type.length]
    return row


async def import_db(cfg: Config, src: Path) -> dict[str, int]:
    """Serverdagi bazani tozalab, ``src`` (kompyuterdagi lisan.db) dagi hamma ma'lumotni yozadi."""
    if not src.is_file():
        raise SystemExit(f"Fayl topilmadi: {src}")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "src.db"
        snapshot(src, work)
        src_engine = make_engine(f"sqlite+aiosqlite:///{work}")
        dst_engine = make_engine(cfg.database_url)
        try:
            await create_all(src_engine)  # eski versiya bazasi bo'lsa — nusxasiga yangi ustunlar
            await create_all(dst_engine)
            tables = Base.metadata.sorted_tables
            pg = dst_engine.dialect.name == "postgresql"
            copied: dict[str, int] = {}
            async with src_engine.connect() as s, dst_engine.connect() as d:
                if not pg:  # SQLite (sinov): tashqi kalitlar tranzaksiyadan tashqarida o'chiriladi
                    await d.exec_driver_sql("PRAGMA foreign_keys=OFF")
                    await d.commit()
                async with d.begin():
                    if pg:
                        # yuklash davomida tashqi kalitlar tekshirilmaydi: jadvallar tartibi va o'ziga havolalar muammo emas
                        await d.exec_driver_sql("SET LOCAL session_replication_role = replica")
                        await d.exec_driver_sql(
                            "TRUNCATE " + ", ".join(f'"{t.name}"' for t in tables) + " RESTART IDENTITY CASCADE")
                    else:
                        for t in reversed(tables):
                            await d.execute(t.delete())
                    for t in tables:
                        rows = [_fit(t, dict(r)) for r in (await s.execute(select(t))).mappings()]
                        for i in range(0, len(rows), CHUNK):
                            await d.execute(t.insert(), rows[i:i + CHUNK])
                        copied[t.name] = len(rows)
                        pk = list(t.primary_key.columns)
                        if pg and len(pk) == 1 and isinstance(pk[0].type, Integer):  # keyingi id lar to'qnashmasin
                            await d.execute(text(
                                f"SELECT setval(pg_get_serial_sequence('\"{t.name}\"', '{pk[0].name}'), "
                                f"COALESCE((SELECT MAX(\"{pk[0].name}\") FROM \"{t.name}\"), 0) + 1, false)"))
                    for t in tables:  # tekshiruv: har jadvalda qatorlar soni teng, bo'lmasa hammasi bekor
                        n = await d.scalar(select(func.count()).select_from(t))
                        if n != copied[t.name]:
                            raise RuntimeError(f"{t.name}: {copied[t.name]} ta o'rniga {n} ta yozildi")
            return copied
        finally:
            await src_engine.dispose()
            await dst_engine.dispose()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m lisanbot.transfer",
                                 description="Kompyuterdagi lisan.db ni serverdagi bazaga ko'chirish")
    ap.add_argument("db", help="kompyuterdan olingan lisan.db fayli")
    ap.add_argument("--yes", action="store_true", help="serverdagi hozirgi ma'lumotlar o'chishiga roziman")
    args = ap.parse_args(argv)
    if not args.yes:
        print("Serverdagi hozirgi ma'lumotlar o'chiriladi. Rozi bo'lsangiz --yes qo'shing.")
        return 2
    cfg = Config.from_env()
    started = time.monotonic()
    copied = asyncio.run(import_db(cfg, Path(args.db)))
    print(f"✔ Ko'chirildi ({time.monotonic() - started:.0f} s): {summary(copied)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
