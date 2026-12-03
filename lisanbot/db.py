from __future__ import annotations

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def make_engine(url: str) -> AsyncEngine:
    kw = {}
    if url.startswith("postgresql"):
        kw = {"pool_size": 10, "max_overflow": 10, "pool_pre_ping": True}
    engine = create_async_engine(url, **kw)
    if url.startswith("sqlite"):
        @event.listens_for(engine.sync_engine, "connect")
        def _fk(dbapi_conn, _):  # pragma: no cover - sqlite only
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    return engine


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def create_all(engine: AsyncEngine) -> None:
    from . import models  # noqa: F401  (jadvallarni ro'yxatdan o'tkazish)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(add_missing_columns)


def add_missing_columns(conn) -> list[str]:
    """Yangi versiyada qo'shilgan ustunlarni mavjud bazaga qo'shadi (eski ma'lumot o'zgarmaydi).

    ``create_all`` faqat yangi jadvallarni yaratadi; mavjud jadvalga ustun qo'shmaydi. Shu yerda har ishga tushishda
    modeldagi, lekin bazada yo'q ustunlar ``ALTER TABLE ... ADD COLUMN`` bilan qo'shiladi (SQLite va PostgreSQL).
    """
    from sqlalchemy import Boolean, inspect

    insp = inspect(conn)
    added = []
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        have = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name in have:
                continue
            ddl = f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {col.type.compile(dialect=conn.dialect)}'
            default = getattr(col.default, "arg", None)
            if default is not None and not callable(default):
                if isinstance(col.type, Boolean):
                    lit = ("TRUE" if default else "FALSE") if conn.dialect.name == "postgresql" else str(int(bool(default)))
                elif isinstance(default, (int, float)):
                    lit = str(default)
                else:
                    lit = "'" + str(default).replace("'", "''") + "'"
                ddl += f" DEFAULT {lit}"
                if not col.nullable:
                    ddl += " NOT NULL"
            conn.exec_driver_sql(ddl)
            added.append(f"{table.name}.{col.name}")
    if added:
        import logging

        logging.getLogger(__name__).warning("Bazaga yangi ustunlar qo'shildi: %s", ", ".join(added))
    return added
