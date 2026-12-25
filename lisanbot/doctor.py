"""Ishga tushirishdan keyingi tekshiruv:  python -m lisanbot.doctor

Har bir qatorda ✅ / ⚠️ / ❌ va nima qilish kerakligi. Biror ❌ bo'lsa chiqish kodi 1.
"""
from __future__ import annotations

import asyncio
import sys

import aiohttp
from sqlalchemy import func, select, text

from .config import Config
from .db import create_all, make_engine, make_sessionmaker

OK, WARN, FAIL = "✅", "⚠️ ", "❌"
NO, NOT_SET, ON_TXT, OFF_TXT = "yo'q", "o'rnatilmagan", "yoqilgan", "o'chiq"


class Report:
    def __init__(self) -> None:
        self.failed = False

    def line(self, status: str, title: str, hint: str = "") -> None:
        if status == FAIL:
            self.failed = True
        print(f"{status} {title}" + (f"\n     → {hint}" if hint else ""), flush=True)


async def run() -> int:
    r = Report()
    print("Lisan Academy — tekshiruv\n", flush=True)
    try:
        cfg = Config.from_env()
    except RuntimeError as e:
        r.line(FAIL, "Sozlamalar", str(e))
        return 1
    r.line(OK, "BOT_TOKEN berilgan")
    owners = [str(x) for x in cfg.owner_tg_ids] + ["@" + x for x in cfg.owner_usernames]
    r.line(OK if cfg.owner_tg_ids else (WARN if owners else FAIL),
           f"Egasi (super admin): {', '.join(owners) or NO}"
           + (f"  ← .env dagi {', '.join(cfg.owner_keys)}" if cfg.owner_keys else ""),
           "" if cfg.owner_tg_ids else
           ("@username ishlaydi, lekin raqamli ID ishonchliroq: OWNER_TG_IDS=123456789" if owners else
            "Telegram ID ingizni .env ga yozing: OWNER_TG_IDS=123456789 (ID ni bilmasangiz — botni ishga "
            "tushirib /start bosing, bot uni o'zi ko'rsatadi)"))
    r.line(OK if cfg.developer_tg_ids else WARN, f"Dasturchi (DEVELOPER_TG_IDS): {cfg.developer_tg_ids or NO}",
           "" if cfg.developer_tg_ids else "Xatolar va backup kimga borishi uchun Nodir ID sini yozing")

    # ---- baza
    engine = make_engine(cfg.database_url)
    try:
        await create_all(engine)
        sm = make_sessionmaker(engine)
        async with sm() as s:
            await s.execute(text("SELECT 1"))
            from .models import Role, User

            users = await s.scalar(select(func.count(User.id)))
            owners = await s.scalar(select(func.count(User.id)).where(User.role == Role.OWNER, User.tg_id.is_not(None)))
        kind = "PostgreSQL" if cfg.database_url.startswith("postgresql") else "SQLite"
        r.line(OK, f"Baza ({kind}) ulanadi — foydalanuvchilar: {users}")
        r.line(OK if owners else WARN, "Egasi botga kirgan" if owners else "Egasi hali botga kirmagan",
               "" if owners else "Axmadali botga /start yozsin — avtomatik egasi bo'ladi")
        if kind == "SQLite":
            r.line(WARN, "SQLite faqat sinov uchun", "Serverda docker compose (PostgreSQL) bilan ishga tushiring")
    except Exception as e:  # noqa: BLE001
        r.line(FAIL, "Bazaga ulanib bo'lmadi", f"{type(e).__name__}: {str(e)[:200]}")
    finally:
        await engine.dispose()

    # ---- Telegram
    from aiogram import Bot

    bot = Bot(cfg.bot_token)
    try:
        me = await bot.get_me()
        r.line(OK, f"Telegram: @{me.username} ({me.first_name})")
        sec = bool(getattr(me, "can_connect_to_business", False))
        r.line(OK if sec else WARN, f"Telegram biznes (Secretary Mode): {ON_TXT if sec else OFF_TXT}",
               "" if sec else f"@BotFather → /mybots → @{me.username} → Bot Settings → Secretary Mode → Turn on")
        wh = await bot.get_webhook_info()
        if cfg.telegram_webhook:
            r.line(OK if wh.url else WARN, f"Webhook: {wh.url or NOT_SET}")
        elif wh.url:
            r.line(WARN, f"Webhook o'rnatilgan ({wh.url}), lekin bot polling rejimida",
                   "Bot ishga tushganda webhookni o'zi o'chiradi — bot ishlayotganini tekshiring")
        for name, chat_id in [("Ish guruhi", cfg.work_group_chat_id), ("Ogohlantirish guruhi", cfg.alerts_chat_id),
                              ("Yordam guruhi", cfg.support_chat_id)]:
            if chat_id:
                try:
                    chat = await bot.get_chat(chat_id)
                    r.line(OK, f"{name}: {chat.title}")
                except Exception as e:  # noqa: BLE001
                    r.line(FAIL, f"{name} ({chat_id}) topilmadi", f"Botni guruhga qo'shing va admin qiling. {str(e)[:120]}")
    except Exception as e:  # noqa: BLE001
        r.line(FAIL, "Telegram'ga ulanib bo'lmadi", f"Token to'g'rimi? Server internetga chiqadimi? {str(e)[:160]}")
    finally:
        await bot.session.close()

    # ---- HTTPS, Mini App, panel
    base = (cfg.public_base_url or "").rstrip("/")
    if cfg.tunnel_wanted:
        from .tunnel import find_binary

        b = find_binary()
        r.line(OK, "Kompyuter rejimi: telefon ilovasi uchun https tunnel bot ishga tushganda o'zi ochiladi (Cloudflare)",
               ("cloudflared: " + str(b)) if b else "cloudflared birinchi ishga tushishda tools/ papkasiga yuklab olinadi")
        r.line(OK, f"Kompyuter paneli: http://localhost:{cfg.web_port}/panel/")
    elif not base:
        r.line(WARN, f"Kompyuter paneli faqat shu kompyuterda — http://localhost:{cfg.web_port}/panel/",
               "TUNNEL=off — telefon ilovasi o'chiq. Yoqish uchun .env da TUNNEL=auto qiling")
    elif not base.startswith("https://"):
        r.line(FAIL, f"PUBLIC_BASE_URL https emas: {base}", "Telegram Mini App faqat https bilan ochiladi")
    else:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
                async with http.get(base + "/health") as resp:
                    r.line(OK if resp.status == 200 else FAIL, f"{base}/health → {resp.status}")
                async with http.get(base + "/panel/") as resp:
                    r.line(OK if resp.status == 200 else FAIL, f"Kompyuter paneli: {base}/panel/ → {resp.status}")
        except Exception as e:  # noqa: BLE001
            r.line(FAIL, f"{base} ga ulanib bo'lmadi",
                   f"DNS server IP ga qaraganmi? 80/443 portlar ochiqmi? (docker compose logs caddy) {str(e)[:120]}")

    # ---- disk va Storage Box
    from .services import storage

    try:
        free = storage.free_bytes(cfg.recordings_dir) / storage.GB
        r.line(OK if free >= cfg.disk_min_free_gb * 1.5 else WARN, f"Diskda bo'sh joy: {free:.1f} GB",
               "" if free >= cfg.disk_min_free_gb * 1.5 else
               f"Kam! {cfg.disk_min_free_gb} GB dan kamaysa eski dars yozuvlari o'chiriladi — Storage Box ulang")
    except OSError:
        pass
    state = storage.archive_state(cfg)
    if state == "ok":
        free = storage.free_bytes(storage.archive_root(cfg)) / storage.GB
        r.line(OK, f"Storage Box ulangan ({cfg.archive_dir}) — {free:.0f} GB bo'sh")
    elif state == "missing":
        r.line(FAIL, f"Storage Box ulanmagan: {cfg.archive_dir} ichida {storage.ARCHIVE_MARKER} yo'q",
               "Serverda: sudo mount -a && sudo bash deploy/storagebox.sh")
    elif cfg.public_base_url and cfg.public_base_url.startswith("https://") and not cfg.tunnel_wanted:
        r.line(WARN, "Storage Box ulanmagan — dars yozuvlari faqat server diskida",
               "Ko'p yozuv uchun: sudo bash deploy/storagebox.sh (ISHGA_TUSHIRISH.md, «Storage Box»)")

    # ---- integratsiyalar
    print(flush=True)
    for name, on, hint in [
        ("Stripe (karta to'lovi)", cfg.stripe_enabled, "STRIPE_SECRET_KEY va STRIPE_WEBHOOK_SECRET"),
        ("Zoom (yozuv va kechikish)", cfg.zoom_enabled, "ZOOM_WEBHOOK_SECRET"),
        ("RingCentral (IP telefoniya: qo'ng'iroqlar tarixi)", cfg.ringcentral_enabled,
         "RINGCENTRAL_CLIENT_ID, RINGCENTRAL_CLIENT_SECRET, RINGCENTRAL_JWT"),
        ("RingCentral (paneldagi telefon oynasi)", bool(cfg.ringcentral_widget_client_id), "RINGCENTRAL_WIDGET_CLIENT_ID"),
        ("Quo (IP telefoniya: qo'ng'iroqlar)", bool(cfg.quo_webhook_secret), "QUO_WEBHOOK_SECRET (va QUO_API_KEY)"),
        ("Twilio (panel ichidan qo'ng'iroq)", cfg.twilio_enabled,
         "TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_API_KEY, TWILIO_API_SECRET, TWILIO_NUMBER"),
        ("Claude (sinov darsi tahlili)", cfg.ai_enabled, "ANTHROPIC_API_KEY"),
        ("AI suhbat tahlili (qo'ng'iroqlar)", cfg.callai_enabled, "ELEVENLABS_API_KEY va ANTHROPIC_API_KEY"),
        ("Tashqi monitoring", bool(cfg.healthcheck_url), "HEALTHCHECK_URL (healthchecks.io)"),
    ]:
        r.line(OK if on else WARN, f"{name}: {ON_TXT if on else OFF_TXT}", "" if on else f"Yoqish uchun: {hint}")

    if cfg.quo_webhook_secret and not cfg.quo_api_key:
        r.line(WARN, "Quo: QUO_API_KEY yo'q — qo'ng'iroqlar yoziladi, lekin xodimlar ro'yxati va qisqa xabarlar tafsiloti olinmaydi")
    if cfg.quo_api_key and not cfg.quo_webhook_secret:
        r.line(WARN, "Quo: QUO_WEBHOOK_SECRET yo'q — qo'ng'iroqlar botga kelmaydi",
               "Quo → Settings → Webhooks → https://<domen>/webhooks/quo → «Signing secret» ni .env ga yozing")

    tw_keys = (cfg.twilio_account_sid, cfg.twilio_auth_token, cfg.twilio_api_key, cfg.twilio_api_secret, cfg.twilio_number)
    if any(tw_keys) and not cfg.twilio_enabled:
        r.line(WARN, "Twilio: kalitlarning bir qismi yozilmagan — qo'ng'iroqlar ishlamaydi",
               "Beshtasi kerak: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_API_KEY, TWILIO_API_SECRET, TWILIO_NUMBER")
    if cfg.twilio_enabled and not (cfg.public_base_url or "").startswith("https://"):
        r.line(WARN, "Twilio: PUBLIC_BASE_URL https:// emas — Twilio webhooklari kelmaydi")

    await check_video(r, cfg)
    await check_ringcentral(r, cfg)
    await check_callai(r, cfg)
    await check_voiceagent(r, cfg)
    await check_instagram(r, cfg)
    await check_meta(r, cfg)
    await check_meta_ads(r, cfg)

    print("\n" + ("❌ Muammolar bor — yuqoridagi ❌ qatorlarni tuzating." if r.failed else "✅ Asosiy tekshiruvlar o'tdi."),
          flush=True)
    return 1 if r.failed else 0


async def _graph(http: aiohttp.ClientSession, base: str, path: str, **params: str) -> dict:
    async with http.get(f"{base}/{path}", params=params) as resp:
        data = await resp.json(content_type=None)
    return data if isinstance(data, dict) else {}


def _err(d: dict) -> str:
    return str((d.get("error") or {}).get("message") or "")[:160]


TURN_PORTS = "3478 (TCP va UDP) hamda 49160–65535 (UDP)"
FIREWALL = (f"Hetzner Cloud → Firewalls → serveringizga ulangan devor → Inbound qoidalariga {TURN_PORTS} portlarini qo'shing. "
            "Devor umuman ulanmagan bo'lsa — hech narsa qilish shart emas")


async def check_video(r: Report, cfg: Config, sm=None, days: int = 7) -> None:
    """Video darslar: TURN server ishlayaptimi va oxirgi darslarda video haqiqatan ulandimi."""
    from datetime import timedelta
    from types import SimpleNamespace

    from .domain.timeutil import utcnow
    from .models import RoomEvent
    from .services.turn import probe
    from .webapp.room import ice_servers

    servers = [x for x in await ice_servers(SimpleNamespace(config=cfg), 0) if x.get("username")]
    good, bad = [], []
    for x in servers:
        for url in [u for u in ([x["urls"]] if isinstance(x["urls"], str) else x["urls"]) if u.startswith("turn:")]:
            try:
                await probe(url, x["username"], x["credential"])
                good.append(url)
            except RuntimeError as e:
                bad.append(f"{url} — {e}")
    if not servers:
        r.line(WARN, "Video darslar: TURN server yo'q — mobil internetdagi ayrim o'quvchilarda video ulanmaydi",
               "Serverda: bash deploy/update.sh (TURN_SECRET ni o'zi qo'shadi)")
    elif good:
        r.line(OK, "Video darslar: TURN server ishlayapti")
    else:
        r.line(WARN, "Video darslar: TURN server javob bermadi: " + "; ".join(bad), "Tekshirish: docker compose logs --tail 30 turn")

    engine = None if sm else make_engine(cfg.database_url)
    try:
        async with (sm or make_sessionmaker(engine))() as s:
            rows = await s.execute(select(RoomEvent.kind, RoomEvent.lesson_id, RoomEvent.user_id).distinct().where(
                RoomEvent.at > utcnow() - timedelta(days=days), RoomEvent.kind.in_(("media_ok", "media_fail", "no_relay"))))
            seen: dict[str, set] = {"media_ok": set(), "media_fail": set(), "no_relay": set()}
            for kind, lesson, user in rows:
                seen[kind].add((lesson, user))
    except Exception as e:  # noqa: BLE001 — bazadagi muammo yuqorida alohida ko'rsatilgan
        r.line(WARN, f"Video darslar jurnali o'qilmadi: {type(e).__name__}")
        return
    finally:
        if engine is not None:
            await engine.dispose()
    failed = seen["media_fail"] - seen["media_ok"]
    total = len(seen["media_ok"] | failed)
    if total:
        r.line(WARN if failed else OK, f"Video darslar, oxirgi {days} kun: {total} ta kirishdan {total - len(failed)} tasida video ulandi")
    if servers and total and len(seen["no_relay"]) * 2 >= total:
        r.line(FAIL if failed else WARN, "Video darslar: ishtirokchilarning qurilmasi TURN serverga yeta olmayapti — portlar yopiq", FIREWALL)


async def check_callai(r: Report, cfg: Config) -> None:
    """AI suhbat tahlili: ikkala kalit eng kichik haqiqiy so'rov bilan tekshiriladi (1 soniyalik jimlik — deyarli bepul)."""
    if cfg.speech_url:
        from .services import callai
        from .services.core import Ctx

        err = (await callai.probe(Ctx(config=cfg, sessionmaker=None), "local"))["stt"]  # type: ignore[arg-type]
        r.line(WARN if err else OK, "Suhbat tahlili (o'z serverimizda, kalitsiz): " + (err or "ishlayapti"),
               "Birinchi marta model yuklanadi (625 MB, bir necha daqiqa). Uzoq tursa: docker compose logs speech" if err else "")
    if not cfg.callai_cloud:
        if cfg.speech_url:
            return
        if cfg.elevenlabs_api_key:
            r.line(WARN, "AI suhbat tahlili: ANTHROPIC_API_KEY yo'q — matn bo'ladi, tahlil bo'lmaydi, shuning uchun o'chiq")
        return
    from .services import callai
    from .services.core import Ctx

    res = await callai.probe(Ctx(config=cfg, sessionmaker=None))  # type: ignore[arg-type]
    r.line(FAIL if res["stt"] else OK, "ElevenLabs (yozuvni matnga aylantirish): " + (res["stt"] or "ishlayapti"),
           "ElevenLabs → API Keys: kalitda «Speech to Text» ruxsati bo'lsin, hisobda mablag' bo'lsin" if res["stt"] else "")
    r.line(FAIL if res["ai"] else OK, "Claude (suhbat tahlili): " + (res["ai"] or "ishlayapti"))


async def check_voiceagent(r: Report, cfg: Config) -> None:
    """Telefonga javob beradigan ovozli yordamchi: kalit va ruxsatlar (hech narsa yaratilmaydi, pul yechilmaydi)."""
    title = "Ovozli yordamchi (telefonga o'zi javob beradi)"
    if not cfg.elevenlabs_api_key:
        r.line(WARN, f"{title}: {OFF_TXT}", "Yoqish uchun: ELEVENLABS_API_KEY (ISHGA_TUSHIRISH.md, 5u)")
        return
    from .services import voiceagent
    from .services.core import Ctx

    err = await voiceagent.probe(Ctx(config=cfg, sessionmaker=None))  # type: ignore[arg-type]
    r.line(FAIL if err else OK, f"{title}: " + (err or "kalit ishlayapti"),
           "ElevenLabs → Developers → API Keys: cheklovsiz kalit oching (cheklovli bo'lsa, agentlar va ovozlarga yozish ruxsati kerak)" if err else "")


async def check_instagram(r: Report, cfg: Config, sm=None) -> None:
    """Instagram Direct (INSTAGRAM_TOKEN): token ishlaydimi, xabarlarga ruxsat bormi. Token bazada uzaytirilgan
    bo'lishi mumkin — tekshiruv bot ishlatadigan nusxani oladi va natijani CRM sozlamalariga ham yozadi."""
    from .services import instagram
    from .services.core import Ctx

    title = "Instagram Direct"
    if not cfg.instagram_token:
        r.line(WARN, f"{title}: {OFF_TXT}", "Yoqish uchun: INSTAGRAM_TOKEN va INSTAGRAM_APP_SECRET (ISHGA_TUSHIRISH.md, 5m, 2-band)")
        return
    engine = None if sm else make_engine(cfg.database_url)
    try:
        ctx = Ctx(config=cfg, sessionmaker=sm or make_sessionmaker(engine))
        async with ctx.sessionmaker() as s:
            res = await instagram.connect(s, ctx)
            await s.commit()
            inf = await instagram.info(s, ctx)
    except Exception as e:  # noqa: BLE001
        r.line(WARN, f"{title}: tekshirib bo'lmadi", type(e).__name__)
        return
    finally:
        if engine is not None:
            await engine.dispose()
    bad = next((x for x in res["steps"] if not x["ok"]), None)
    if bad:
        r.line(FAIL, f"{title}: {bad['title']} — {bad['error']}", f"Meta: {bad['raw']}" if bad["raw"] else "")
        return
    r.line(OK, f"{title}: @{res['username']} ulandi, token {inf['expires'][:10]} gacha (server o'zi uzaytirib turadi)")
    if inf["hook_bad"]:
        r.line(WARN, f"{title}: webhook imzosi mos kelmadi", "INSTAGRAM_APP_SECRET noto'g'ri — o'sha sahifadagi "
               "«Instagram app secret» ni yozing (xabarlar baribir keladi, ~1 daqiqa kechikib)")
    elif not inf["live"]:
        r.line(WARN, f"{title}: webhook hali kelmagan — xabarlar ~1 daqiqa kechikib keladi",
               "Darhol kelishi uchun Meta ilovasida «Configure webhooks» (manzil va so'z — CRM sozlamalari → Lid manbalari)")


async def check_meta(r: Report, cfg: Config) -> None:
    """Messenger va lid formalari kalitlari: sahifa tokeni haqiqiy, sahifaniki, muddatsiz va App secret shu ilovaniki.
    Instagram o'z tokeni bilan ulangan bo'lsa — bu kalitlar ixtiyoriy."""
    direct = bool(cfg.instagram_token)
    title = "Messenger va lid formalari" if direct else "Instagram/Messenger chatlari"
    bad = WARN if direct else FAIL
    if not cfg.meta_page_token and (direct or not cfg.meta_app_secret):
        r.line(WARN, f"{title}: {OFF_TXT}", "Messenger kerak bo'lsa: META_APP_SECRET va META_PAGE_TOKEN (ISHGA_TUSHIRISH.md, 5m)")
        return
    if not (cfg.meta_app_secret and cfg.meta_page_token):
        r.line(bad, f"{title}: kalitlardan biri yo'q",
               f"META_APP_SECRET {'bor' if cfg.meta_app_secret else NO}, META_PAGE_TOKEN {'bor' if cfg.meta_page_token else NO}"
               " — ikkalasi ham .env da bo'lsin")
        return
    base = f"https://graph.facebook.com/{cfg.meta_graph_version}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http:
            app = await _graph(http, base, "app", access_token=cfg.meta_page_token)
            if not app.get("id"):
                if "expired" in _err(app):
                    r.line(bad, "META_PAGE_TOKEN muddati tugagan — Instagram/Facebook xabarlari CRM chatlariga kelmayapti",
                           "Muddatsiz sahifa tokenini oling (ISHGA_TUSHIRISH.md, 5m, «Sahifa tokeni (muddatsiz)»). "
                           f"Meta: {_err(app)}")
                elif "blocked" in _err(app).lower():
                    r.line(bad, "Meta ilovani bloklagan (API access blocked) — Instagram/Facebook chatlari ishlamaydi",
                           "developers.facebook.com → ilova → tepadagi ogohlantirishlar (Alerts) va Confirm account")
                else:
                    r.line(bad, "META_PAGE_TOKEN ishlamayapti",
                           f"Tokenni qayta oling (Graph API Explorer → me/accounts). Meta: {_err(app)}")
                return
            dbg = await _graph(http, base, "debug_token", input_token=cfg.meta_page_token,
                               access_token=f"{app['id']}|{cfg.meta_app_secret}")
            me = await _graph(http, base, "me", fields="name", access_token=cfg.meta_page_token)
    except (aiohttp.ClientError, TimeoutError) as e:
        r.line(WARN, f"{title}: Meta'ga ulanib bo'lmadi", f"{type(e).__name__}: {str(e)[:120]}")
        return
    if "error" in dbg:
        r.line(bad, f"META_APP_SECRET noto'g'ri (yoki boshqa ilovaniki — token «{app.get('name')}» ilovasidan)",
               f"Meta for Developers → {app.get('name')} → App settings → Basic → App secret → Show. Meta: {_err(dbg)}")
        return
    d = dbg.get("data") or {}
    if not d.get("is_valid"):
        r.line(bad, "META_PAGE_TOKEN yaroqsiz", "Tokenni qayta oling (Graph API Explorer → me/accounts)")
    elif str(d.get("type", "")).upper() != "PAGE":
        r.line(bad, f"META_PAGE_TOKEN sahifa tokeni emas ({d.get('type')})",
               "Graph API Explorer → me/accounts?fields=name,access_token → sahifa yonidagi access_token ni oling")
    elif d.get("expires_at"):
        r.line(WARN, f"{title}: sahifa «{me.get('name')}» — lekin token muddatli",
               "Avval Debugger'da Extend Access Token, keyin me/accounts orqali sahifa tokenini qayta oling")
    else:
        r.line(OK, f"{title}: sahifa «{me.get('name')}», ilova «{app.get('name')}» — kalitlar to'g'ri")


async def check_ringcentral(r: Report, cfg: Config) -> None:
    """RingCentral: kalitlar to'liqmi va qo'ng'iroqlar jurnaliga ruxsat bormi."""
    from .services import ringcentral as rc
    from .services.core import Ctx

    keys = (cfg.ringcentral_client_id, cfg.ringcentral_client_secret, cfg.ringcentral_jwt)
    if any(keys) and not cfg.ringcentral_enabled:
        r.line(WARN, "RingCentral: kalitlarning bir qismi yozilmagan — qo'ng'iroqlar olinmaydi",
               "Uchtasi kerak: RINGCENTRAL_CLIENT_ID, RINGCENTRAL_CLIENT_SECRET, RINGCENTRAL_JWT")
    if not cfg.ringcentral_enabled:
        return
    try:
        n = await rc.probe(Ctx(config=cfg, sessionmaker=None))
    except (rc.RcError, aiohttp.ClientError, TimeoutError) as e:
        r.line(FAIL, "RingCentral: ulanib bo'lmadi", str(e)[:300] or type(e).__name__)
    else:
        r.line(OK, f"RingCentral: ulandi, {n} ta foydalanuvchi, qo'ng'iroqlar jurnali ochiq")


async def check_meta_ads(r: Report, cfg: Config) -> None:
    """Reklama kabineti: META_ADS_TOKEN Meta'da ishlaydimi (to'liq tahlil — panelda «Sababini tekshirish»)."""
    title = "Reklama kabineti (Meta Ads)"
    if not cfg.meta_ads_token:
        r.line(WARN, f"{title}: {OFF_TXT}", "Yoqish uchun: META_ADS_TOKEN va META_AD_ACCOUNT_IDS (ISHGA_TUSHIRISH.md, 5o)")
        return
    if not cfg.meta_ad_account_ids:
        r.line(FAIL, f"{title}: META_AD_ACCOUNT_IDS yo'q", "Ads Manager havolasidagi act=... raqamlarini vergul bilan yozing")
        return
    base = f"https://graph.facebook.com/{cfg.meta_graph_version}"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http:
            me = await _graph(http, base, "me", fields="name", access_token=cfg.meta_ads_token)
    except (aiohttp.ClientError, TimeoutError) as e:
        r.line(WARN, f"{title}: Meta'ga ulanib bo'lmadi", f"{type(e).__name__}: {str(e)[:120]}")
        return
    if me.get("name") or me.get("id"):
        r.line(OK, f"{title}: token «{me.get('name') or me.get('id')}», hisoblar: {len(cfg.meta_ad_account_ids)}",
               "Hisoblar bo'yicha tekshiruv — panel → Reklama kabineti → «Sababini tekshirish»")
    elif "blocked" in _err(me).lower():
        r.line(FAIL, f"{title}: Meta ilovani bloklagan (API access blocked) — yangi token yordam bermaydi",
               "developers.facebook.com → ilova → tepadagi ogohlantirishlar (Alerts) va Confirm account; "
               "panel → Reklama kabineti → «Sababini tekshirish»")
    else:
        r.line(FAIL, f"{title}: META_ADS_TOKEN ishlamayapti", f"Meta: {_err(me)}")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(asyncio.run(run()))


if __name__ == "__main__":
    main()
