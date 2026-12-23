"""Fon ishlari: xabarlar navbati, eslatmalar, nazorat, kunlik reja/hisobot, backup.

Hamma ish bazaga asoslangan va idempotent — bot qayta ishga tushsa ham hech narsa ikki marta
yuborilmaydi va o'tkazib yuborilmaydi (``Outbox.dedup_key``, ``JobRun``).
"""
from __future__ import annotations

import asyncio
import logging
import traceback
from datetime import datetime, timedelta
from typing import Awaitable, Callable

from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import FSInputFile, InlineKeyboardMarkup
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from .domain.timeutil import local, month_key, utcnow, work_date
from .bot import keyboards
from .models import JobRun, Outbox, Role, User
from .services import integrations, leadfeed, lessons, payments, reports, storage, student_ops
from .services.core import Ctx, enqueue, get_policy, notify_developers, notify_roles, wake
from .services.tasks import check_breaches

log = logging.getLogger(__name__)

Job = Callable[[AsyncSession, Ctx, datetime], Awaitable[object]]


async def _once(session: AsyncSession, name: str, key: str) -> bool:
    """Kunlik ish bir marta: True — hozir bajarish kerak."""
    exists = await session.scalar(select(JobRun.id).where(JobRun.name == name, JobRun.key == key))
    if exists:
        return False
    session.add(JobRun(name=name, key=key))
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        return False
    return True


class Scheduler:
    def __init__(self, ctx: Ctx, tick_seconds: int = 20, outbox_seconds: float = 3):
        self.ctx = ctx
        self.tick_seconds = tick_seconds
        self.outbox_seconds = outbox_seconds
        self.storage_seconds = 600
        self.feeds_seconds = 300  # lidlar jadvali (Google Sheets) har 5 daqiqada o'qiladi
        self.voice_seconds = 30  # ovozli yordamchi (ElevenLabs): tugagan suhbatlar lidga
        self.callai_seconds = 30  # qo'ng'iroq suhbatlarining AI tahlili: navbat har 30 soniyada, yangi yozuv kelsa — darhol
        self.instagram_seconds = 40  # Instagram Direct: yangi xabarlar (webhook ishlab tursa — har 3 daqiqada)
        self.meta_ads_seconds = 600  # Meta reklama kabineti: tekshiruv har 10 daqiqada, so'rov — soatiga bir marta
        self._last_slow: datetime | None = None
        self._stop = asyncio.Event()

    # ------------------------------------------------------------ yordamchi
    async def _run(self, name: str, fn: Job, now: datetime) -> None:
        try:
            async with self.ctx.sessionmaker() as session:
                await fn(session, self.ctx, now)
                await session.commit()
        except Exception as e:  # noqa: BLE001
            log.exception("job %s failed", name)
            try:
                async with self.ctx.sessionmaker() as session:
                    await notify_developers(session, self.ctx,
                                            f"🐞 <b>Fon ishi xatosi</b>: {name}\n<code>{type(e).__name__}: {str(e)[:300]}</code>",
                                            dedup=f"err:{name}:{now:%Y%m%d%H}")
                    await session.commit()
            except Exception:  # noqa: BLE001
                log.error("developer notify failed: %s", traceback.format_exc())

    # ------------------------------------------------------------ outbox
    async def flush_outbox(self, limit: int = 30) -> int:
        bot = self.ctx.bot
        if bot is None:
            return 0
        now = utcnow()
        async with self.ctx.sessionmaker() as session:
            rows = list(await session.scalars(select(Outbox).where(Outbox.sent_at.is_(None), Outbox.send_after <= now)
                                              .order_by(Outbox.id).limit(limit)))
            sent = 0
            for m in rows:
                try:
                    markup = InlineKeyboardMarkup.model_validate(m.markup) if m.markup else None
                    if markup is not None and keyboards.WEBAPP_URL:
                        # bot faqat start va kontakt: amal tugmalari o'rniga — ilovaning tegishli bo'limi
                        who = await session.scalar(select(User).where(User.tg_id == m.chat_id))
                        markup = keyboards.to_app_markup(markup, who.lang if who and who.role == Role.STUDENT else "uz")
                    await bot.send_message(m.chat_id, m.text, reply_markup=markup)
                    m.sent_at = utcnow()
                    sent += 1
                except TelegramRetryAfter as e:
                    m.send_after = utcnow() + timedelta(seconds=e.retry_after + 1)
                    break
                except TelegramForbiddenError as e:  # foydalanuvchi botni bloklagan
                    m.sent_at = utcnow()
                    m.last_error = f"forbidden: {e.message}"[:500]
                except TelegramBadRequest as e:
                    m.attempts += 1
                    m.last_error = str(e)[:500]
                    if "parse" in str(e).lower() and m.attempts == 1:
                        m.text = m.text.replace("<", "‹").replace(">", "›")
                    if m.attempts >= 3:
                        m.sent_at = utcnow()
                except Exception as e:  # noqa: BLE001
                    m.attempts += 1
                    m.last_error = str(e)[:500]
                    m.send_after = utcnow() + timedelta(seconds=30 * m.attempts)
                    if m.attempts >= 6:
                        m.sent_at = utcnow()
                await asyncio.sleep(0.04)  # Telegram limiti ~30 xabar/soniya
            await session.commit()
            return sent

    # ------------------------------------------------------------ ishlar
    async def tick(self, now: datetime | None = None) -> None:
        now = now or utcnow()
        await self._run("reminders", lessons.send_reminders, now)
        await self._run("watchdog", lessons.watchdog, now)
        await self._run("sla", check_breaches, now)
        from .services import sales as sales_svc

        await self._run("sales_sla", sales_svc.sla_check, now)
        from .services import adbot

        await self._run("adbot", adbot.flush, now)  # reklama → bot: anketani tugatmaganlar, eslatma
        from .services import booking

        await self._run("booking", booking.tick, now)  # botda yozilgan sinovlar: eslatmalar, o'qituvchi javobi
        from .services import selfsched

        await self._run("selfsched", selfsched.tick, now)  # o'quvchi jadval tanlamasa — administratorga vazifa
        if self._last_slow is None or now - self._last_slow >= timedelta(minutes=10):
            self._last_slow = now
            await self._run("generate", lessons.generate_all, now)
            await self._run("payments", payments.payment_due_job, now)
            await self._run("freeze", student_ops.end_freezes, now)
            await self._run("recordings", lessons.check_missing_recordings, now)
            await self._run("trial_reviews", integrations.pending_trial_reviews, now)
            await self._run("heartbeat", lambda s, c, n: integrations.heartbeat(c), now)
            from .webapp import panel_auth

            await self._run("auth_cleanup", panel_auth.cleanup, now)
        await self._run("daily", self.daily_jobs, now)

    async def daily_jobs(self, session: AsyncSession, ctx: Ctx, now: datetime) -> None:
        policy = await get_policy(session)
        lt = local(now, ctx.tz)
        sh, sm = map(int, policy.workday_start.split(":"))
        rh, rm = map(int, policy.report_time.split(":"))
        today = lt.date()
        if (lt.hour, lt.minute) >= (sh, sm) and await _once(session, "daily_plan", str(today)):
            await reports.create_daily_plan(session, ctx, work_date(now, ctx.tz, rh), now)
        if (lt.hour, lt.minute) >= (rh, rm) and await _once(session, "daily_report", str(today)):
            wd = today - timedelta(days=1)
            text = await reports.daily_report(session, ctx, wd)
            if ctx.config.work_group_chat_id:
                await enqueue(session, ctx.config.work_group_chat_id, text, dedup=f"report:{wd}")
            else:
                await notify_roles(session, [Role.OWNER, Role.FINANCE, Role.ADMIN], text, dedup=f"report:{wd}")
        if (lt.hour, lt.minute) >= (rh, rm) and await _once(session, "calls_daily", str(today)):
            from .services import callai

            await callai.daily(session, ctx, today - timedelta(days=1))  # menejerga o'ziniki, rahbarga jamoa
        if lt.hour >= 11 and await _once(session, "winback", str(today)):
            from .services.ops import winback_job

            await winback_job(session, ctx, now)
        if lt.hour >= 9 and await _once(session, "marketing_digest", str(today)):
            from .services.core import users_with_role

            if await users_with_role(session, Role.MARKETING):  # targetologga ertalabki qisqa hisobot
                await notify_roles(session, [Role.MARKETING], await leadfeed.digest(session, ctx, now),
                                   dedup=f"mkdigest:{today}")
        if lt.hour >= 8 and await _once(session, "fx", str(today)):
            await integrations.update_fx(session)
        if lt.hour >= 3 and await _once(session, "backup", str(today)):
            await session.commit()
            path = await integrations.make_backup(ctx)
            integrations.prune_backups(ctx)
            if path and ctx.bot and path.stat().st_size < 45 * 1024 * 1024:
                for tg in ctx.config.developer_tg_ids:
                    try:
                        await ctx.bot.send_document(tg, FSInputFile(path), caption=f"🗄 Backup {path.name}")
                    except Exception:  # noqa: BLE001
                        log.exception("backup send failed")
            elif not path:
                await notify_developers(session, ctx, "⚠️ Kunlik backup olinmadi — tekshiring.", dedup=f"nobackup:{today}")
        if lt.day == 1 and lt.hour >= 10 and await _once(session, "payroll_close", f"{lt:%Y-%m}"):
            period = reports.prev_period(month_key(now, ctx.tz))
            await reports.close_period(session, ctx, period)
            await notify_roles(session, [Role.FINANCE, Role.OWNER],
                               await reports.payroll_text(session, ctx, period) +
                               f"\n\nTekshirib tasdiqlang: /payroll {period}", dedup=f"payroll:{period}")
        if lt.day == policy.payout_day and lt.hour >= 10 and await _once(session, "payout_reminder", f"{lt:%Y-%m}"):
            await notify_roles(session, [Role.FINANCE], "💸 Bugun oylik to'lash kuni. /payroll",
                               dedup=f"payday:{lt:%Y-%m}")

    async def run(self) -> None:
        async def outbox_loop():
            while not self._stop.is_set():
                try:
                    await self.flush_outbox()
                except Exception:  # noqa: BLE001
                    log.exception("outbox loop")
                await asyncio.sleep(self.outbox_seconds)

        async def storage_loop():
            # disk: eski yozuvlarni Storage Box'ga ko'chirish/o'chirish — fayl ko'chirish uzoq davom etishi mumkin,
            # shuning uchun alohida: eslatmalar va xabarlar kutib qolmaydi
            while not self._stop.is_set():
                await self._run("storage", lambda s, c, n: storage.maintain(c, n), utcnow())
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.storage_seconds)
                except asyncio.TimeoutError:
                    pass

        async def feeds_loop():
            # lidlar jadvali: tashqi saytdan yuklab olish sekin bo'lishi mumkin — alohida, eslatmalarni to'smaydi
            while not self._stop.is_set():
                await self._run("lead_feeds", leadfeed.sync_all, utcnow())
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.feeds_seconds)
                except asyncio.TimeoutError:
                    pass

        async def crm_loop():
            # CRM: platforma lidlari (bot, jadval, reklama) voronkaga, platformadagi holat → bosqich, Quo qo'ng'iroqlari
            from .services import crm_inbox

            while not self._stop.is_set():
                await self._run("crm", crm_inbox.job, utcnow())
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=20)
                except asyncio.TimeoutError:
                    pass

        async def meta_ads_loop():
            # Meta reklama kabineti: balans, xarajat, kampaniyalar — har soatda (o'zi 55 daqiqadan tez so'ramaydi)
            from .services import meta_ads

            while not self._stop.is_set():
                if self.ctx.config.meta_ads_enabled:
                    await self._run("meta_ads", meta_ads.sync_all, utcnow())
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.meta_ads_seconds)
                except TimeoutError:
                    pass

        async def instagram_loop():
            # Instagram Direct: ulanish, token muddati va webhook yetkazmagan xabarlar (token yozilmagan bo'lsa — jim)
            from .services import instagram

            while not self._stop.is_set():
                if self.ctx.config.instagram_token:
                    await self._run("instagram", instagram.job, utcnow())
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.instagram_seconds)
                except TimeoutError:
                    pass

        async def ringcentral_loop():
            # IP telefoniya: tugagan qo'ng'iroqlar lid kartasi va statistikaga (kalit yozilmagan bo'lsa — hech narsa qilmaydi)
            from .services import ringcentral

            while not self._stop.is_set():
                if self.ctx.config.ringcentral_enabled:
                    await self._run("ringcentral", ringcentral.job, utcnow())
                await self._nap("ringcentral", ringcentral.every(self.ctx))

        async def callai_loop():
            # Tugagan suhbatlar: yozuv → matn → AI tahlil. Bitta suhbat bir necha daqiqa olishi mumkin — alohida
            from .services import callai

            while not self._stop.is_set():
                if self.ctx.config.callai_enabled:
                    await self._run("callai", lambda s, c, n: callai.run(c, n), utcnow())
                await self._nap("callai", self.callai_seconds)

        async def voice_loop():
            # Telefonga javob beradigan ovozli yordamchi: tugagan suhbat → lid va vazifa (kalit yozilmagan bo'lsa — jim)
            from .services import voiceagent

            while not self._stop.is_set():
                if self.ctx.config.elevenlabs_api_key:
                    await self._run("voiceagent", voiceagent.job, utcnow())
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.voice_seconds)
                except TimeoutError:
                    pass

        tasks = [asyncio.create_task(outbox_loop()), asyncio.create_task(storage_loop()),
                 asyncio.create_task(feeds_loop()), asyncio.create_task(crm_loop()),
                 asyncio.create_task(meta_ads_loop()), asyncio.create_task(ringcentral_loop()),
                 asyncio.create_task(instagram_loop()), asyncio.create_task(callai_loop()),
                 asyncio.create_task(voice_loop())]
        try:
            while not self._stop.is_set():
                await self.tick()
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.tick_seconds)
                except asyncio.TimeoutError:
                    pass
        finally:
            for task in tasks:
                task.cancel()

    async def _nap(self, name: str, seconds: float) -> None:
        """Keyingi aylanishgacha kutadi; ``wake(ctx, name).set()`` bo'lsa — darhol davom etadi."""
        ev = wake(self.ctx, name)
        try:
            await asyncio.wait_for(ev.wait(), timeout=seconds)
        except TimeoutError:
            pass
        ev.clear()

    def stop(self) -> None:
        self._stop.set()

