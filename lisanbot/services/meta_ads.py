"""Meta reklama kabineti (Ads Manager) → platforma: balans, xarajat, kampaniyalar, lidlar.

Xarajat qo'lda kiritilmaydi: har soatda Meta Marketing API'dan (faqat o'qish, ``ads_read``) olinadi.

* hisob: nomi, valyuta, holati, umumiy sarflangan, to'lanadigan summa, limit, oldindan to'langan qoldiq;
* kampaniyalar va reklama to'plamlari: holati, maqsadi, kunlik/umumiy byudjeti;
* har bir reklamaning har kungi natijasi (Instagram / Facebook kesimida): xarajat, ko'rish, bosish, lid, yozishma.

Oylik xarajat «Reklama hisoboti» (CPL, CAC, ROAS) uchun ``AdSpend`` ga o'zi yoziladi (``auto_key``).
Pul hammasi «sent» (×100) ko'rinishida saqlanadi — hisob valyutasida.
"""
from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from itertools import pairwise
from types import SimpleNamespace

import aiohttp
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.timeutil import local, utcnow
from ..models import AdSpend, MetaAdAccount, MetaAdDay, MetaBalanceLog
from .core import Ctx

log = logging.getLogger(__name__)

GRAPH = "https://graph.facebook.com"
FIRST_DAYS = 90  # birinchi ulanishda shuncha kunlik tarix olinadi
RESYNC_DAYS = 7  # keyin har safar oxirgi 7 kun qayta olinadi (Meta lidlarni kechikib hisoblaydi)
SYNC_EVERY = timedelta(minutes=55)
MANUAL_GAP = timedelta(seconds=60)

ACCOUNT_FIELDS = ("name,currency,timezone_name,account_status,disable_reason,amount_spent,balance,spend_cap,"
                  "is_prepay_account")
CAMPAIGN_FIELDS = "id,name,objective,effective_status,daily_budget,lifetime_budget,budget_remaining,start_time,stop_time"
ADSET_FIELDS = "id,name,campaign_id,effective_status,daily_budget,lifetime_budget,budget_remaining"
INSIGHT_FIELDS = ("campaign_id,campaign_name,adset_id,adset_name,ad_id,ad_name,spend,impressions,clicks,"
                  "inline_link_clicks,actions")

# Meta «minor unit»: ko'p valyutada 1/100, bular butun son bilan (offset 1)
ZERO_DECIMAL = {"CLP", "COP", "CRC", "HUF", "ISK", "IDR", "JPY", "KRW", "PYG", "TWD", "VND"}

LEAD_TYPES = ("onsite_conversion.lead_grouped", "offsite_conversion.fb_pixel_lead")
MSG_TYPE = "onsite_conversion.messaging_conversation_started_7d"
# «Boshqa natijalar» kartasida ko'rsatiladigan harakatlar
ACTION_NAMES = {
    "link_click": "Havola bosildi",
    "landing_page_view": "Sahifa ochildi",
    "lead": "Lid (forma yoki sayt)",
    MSG_TYPE: "Yozishma boshlandi",
    "onsite_conversion.messaging_first_reply": "Yozishmada birinchi javob",
    "onsite_conversion.total_messaging_connection": "Yozishma (jami)",
    "omni_complete_registration": "Ro'yxatdan o'tdi",
    "complete_registration": "Ro'yxatdan o'tdi",
    "video_view": "Video ko'rildi (3 soniya)",
    "post_engagement": "Post bilan muloqot",
    "page_engagement": "Sahifa bilan muloqot",
    "post_reaction": "Reaksiya",
    "comment": "Izoh",
    "onsite_conversion.post_save": "Saqlab qo'yildi",
    "post": "Ulashildi",
    "like": "Sahifaga obuna",
    "follow": "Obuna bo'ldi",
}
PLATFORMS = {"instagram": "Instagram", "facebook": "Facebook", "messenger": "Messenger",
             "audience_network": "Audience Network", "threads": "Threads", "whatsapp": "WhatsApp"}
# «Reklama hisoboti» (AdSpend) manbasi: Instagram alohida, qolgan Meta joylari — Facebook
PLATFORM_SOURCE = {"instagram": "Instagram"}
META_SOURCES = ("Instagram", "Facebook", "Messenger")

ACCOUNT_STATUS = {1: ("Faol", "ok"), 2: ("O'chirilgan", "bad"), 3: ("Qarzdor — to'lov kerak", "bad"),
                  7: ("Meta tekshiruvida", "warn"), 8: ("To'lov kutilmoqda", "warn"), 9: ("Imtiyozli davr", "warn"),
                  100: ("Yopilmoqda", "bad"), 101: ("Yopilgan", "bad")}
STATUS = {"ACTIVE": ("Faol", "ok"), "PAUSED": ("To'xtatilgan", "grey"), "CAMPAIGN_PAUSED": ("Kampaniya to'xtagan", "grey"),
          "ADSET_PAUSED": ("To'plam to'xtagan", "grey"), "DELETED": ("O'chirilgan", "grey"), "ARCHIVED": ("Arxivda", "grey"),
          "IN_PROCESS": ("Ishga tushmoqda", "warn"), "WITH_ISSUES": ("Muammo bor", "bad"),
          "PENDING_REVIEW": ("Tekshiruvda", "warn"), "DISAPPROVED": ("Rad etildi", "bad"), "PREAPPROVED": ("Tasdiqlangan", "ok"),
          "PENDING_BILLING_INFO": ("To'lov ma'lumoti kerak", "bad")}
OBJECTIVES = {"OUTCOME_LEADS": "Lidlar", "OUTCOME_TRAFFIC": "Trafik", "OUTCOME_ENGAGEMENT": "Faollik",
              "OUTCOME_AWARENESS": "Tanilish", "OUTCOME_SALES": "Sotuv", "OUTCOME_APP_PROMOTION": "Ilova",
              "LEAD_GENERATION": "Lidlar", "MESSAGES": "Xabarlar", "LINK_CLICKS": "Trafik", "CONVERSIONS": "Konversiya",
              "REACH": "Qamrov", "POST_ENGAGEMENT": "Faollik", "VIDEO_VIEWS": "Video", "BRAND_AWARENESS": "Tanilish"}


class MetaAdsError(RuntimeError):
    """Meta xatosi: matn — tushuntirish (o'zbekcha); ``code`` va ``meta_msg`` — Meta'ning o'zi aytgani (tekshiruv uchun)."""

    def __init__(self, text: str, code: int | None = None, meta_msg: str = ""):
        super().__init__(text)
        self.code, self.meta_msg = code, meta_msg


# Meta'ning ikki xil «ruxsat yo'q» javobi — sababi va yechimi har xil
NOT_ASSIGNED = ("not grant ads_management or ads_read", "does not have permission", "not authorized",
                "ad account owner has not")
BLOCKED = ("api access blocked",)


def _has(msg: str, words: tuple[str, ...]) -> bool:
    m = (msg or "").lower()
    return any(w in m for w in words)


# ================================================================ pul va matn
def offset(currency: str | None) -> int:
    return 1 if (currency or "").upper() in ZERO_DECIMAL else 100


def minor_to_cents(raw, currency: str | None) -> int | None:
    """Hisob maydonlari (amount_spent, balance, spend_cap, byudjet) Meta «minor unit»da keladi → sent (×100)."""
    if raw in (None, ""):
        return None
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    return round(v * 100 / offset(currency))


def decimal_to_cents(raw) -> int:
    """Statistikadagi ``spend`` — oddiy son matni («12.34») → 1234."""
    try:
        return round(float(raw or 0) * 100)
    except (TypeError, ValueError):
        return 0


def money_from_text(text: str | None) -> int | None:
    """«Available balance ($1,234.56 USD)» → 123456. Topilmasa None."""
    if not text:
        return None
    m = re.search(r"(-?\d[\d\s.,  ]*)", text.replace("−", "-"))
    if not m:
        return None
    s = re.sub(r"[\s  ]", "", m.group(1)).strip(".,")
    if not s or s == "-":
        return None
    last = max(s.rfind("."), s.rfind(","))
    if last != -1 and len(s) - last - 1 in (1, 2):  # oxirgi ajratkichdan keyin 1–2 raqam — kasr qismi
        whole, frac = re.sub(r"[.,]", "", s[:last]), s[last + 1:]
        s = f"{whole or '0'}.{frac}"
    else:
        s = re.sub(r"[.,]", "", s)
    try:
        return round(float(s) * 100)
    except ValueError:
        return None


def _int(x) -> int:
    try:
        return int(float(x or 0))
    except (TypeError, ValueError):
        return 0


def actions_map(actions) -> dict[str, int]:
    out: dict[str, int] = {}
    for a in actions or []:
        if isinstance(a, dict) and a.get("action_type"):
            out[a["action_type"]] = out.get(a["action_type"], 0) + _int(a.get("value"))
    return out


def lead_count(acts: dict[str, int]) -> int:
    """Meta «lead» = forma lidlari + saytdagi lidlar yig'indisi; bo'lmasa ikkalasini qo'shamiz (ikki marta sanamaslik uchun)."""
    if "lead" in acts:
        return acts["lead"]
    return sum(acts.get(k, 0) for k in LEAD_TYPES)


def parse_insight(row: dict) -> dict:
    acts = actions_map(row.get("actions"))
    return {"day": str(row.get("date_start") or "")[:10], "platform": str(row.get("publisher_platform") or ""),
            "campaign_id": row.get("campaign_id"), "campaign": (row.get("campaign_name") or "")[:200] or None,
            "adset_id": row.get("adset_id"), "adset": (row.get("adset_name") or "")[:200] or None,
            "ad_id": str(row.get("ad_id") or ""), "ad": (row.get("ad_name") or "")[:200] or None,
            "spend": decimal_to_cents(row.get("spend")), "impressions": _int(row.get("impressions")),
            "clicks": _int(row.get("clicks")), "link_clicks": _int(row.get("inline_link_clicks")),
            "leads": lead_count(acts), "messages": acts.get(MSG_TYPE, 0), "actions": acts or None}


def _status(code: str | None) -> dict:
    label, tone = STATUS.get(code or "", (code or "—", "grey"))
    return {"status": code, "status_label": label, "tone": tone}


# ================================================================ Graph API
def _clean(text: str, token: str | None) -> str:
    return text.replace(token, "***") if token else text


def _explain(err: dict, status: int) -> str:
    code = err.get("code")
    msg = str(err.get("error_user_msg") or err.get("message") or status)
    if code == 190:
        return "Meta tokeni eskirgan yoki noto'g'ri — META_ADS_TOKEN ni yangilang"
    if _has(msg, BLOCKED):
        return ("Meta API kirishini yopib qo'ygan (ruxsat emas — cheklov): reklama hisobi, biznes yoki ilova cheklangan "
                f"bo'lishi mumkin. Panelda «Sababini tekshirish» ni bosing: {msg}")
    if _has(msg, NOT_ASSIGNED):
        return ("Bu reklama hisobi tokenning System user'iga biriktirilmagan (yoki hisob boshqa biznesniki): "
                f"Business settings → System users → Assign assets → Ad accounts. {msg}")
    if code in (10, 200, 270, 278, 294) or (isinstance(code, int) and 200 <= code < 300):
        return f"Tokenga bu reklama hisobiga ruxsat berilmagan (ads_read va hisobni System user'ga biriktiring): {msg}"
    if code in (4, 17, 32, 613, 80000, 80004):
        return "Meta so'rovlar chegarasiga yetildi — bir soatdan keyin o'zi qayta uriniladi"
    if code == 100 and ("exist" in msg or "Unsupported" in msg):
        return f"Reklama hisobi topilmadi yoki ruxsat yo'q — raqamni tekshiring: {msg}"
    return f"Meta: {msg}"


async def _get(ctx: Ctx, path_or_url: str, params: dict | None = None) -> dict:
    token = ctx.config.meta_ads_token
    if not token:
        raise MetaAdsError("META_ADS_TOKEN sozlanmagan")
    if path_or_url.startswith("https://"):
        url, q = path_or_url, None  # sahifalash havolasi (token ichida)
    else:
        url = f"{GRAPH}/{ctx.config.meta_graph_version}/{path_or_url.lstrip('/')}"
        q = {**(params or {}), "access_token": token}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as s, s.get(url, params=q) as r:
            data = await r.json(content_type=None)
            status = r.status
    except (aiohttp.ClientError, TimeoutError, ValueError) as e:
        raise MetaAdsError(_clean(f"Meta bilan aloqa yo'q: {type(e).__name__} {e}", token)[:300]) from None
    if status >= 400 or (isinstance(data, dict) and data.get("error")):
        err = data.get("error", {}) if isinstance(data, dict) else {}
        err = err if isinstance(err, dict) else {}
        raise MetaAdsError(_clean(_explain(err, status), token)[:380], err.get("code") if isinstance(err.get("code"), int) else None,
                           _clean(str(err.get("error_user_msg") or err.get("message") or ""), token)[:300])
    return data if isinstance(data, dict) else {}


async def _paged(ctx: Ctx, path: str, params: dict, max_pages: int = 60) -> list[dict]:
    out: list[dict] = []
    data = await _get(ctx, path, params)
    for _ in range(max_pages):
        out.extend(x for x in data.get("data") or [] if isinstance(x, dict))
        nxt = (data.get("paging") or {}).get("next")
        if not nxt:
            break
        data = await _get(ctx, nxt)
    return out


# ================================================================ sinxron
def _today(tz: str | None, now: datetime, fallback: str) -> date:
    try:
        return local(now, tz or fallback).date()
    except Exception:  # noqa: BLE001 — noma'lum vaqt zonasi
        return local(now, fallback).date()


def _campaign_tree(camps: list[dict], adsets: list[dict], cur: str | None) -> list[dict]:
    per: dict[str, list[dict]] = defaultdict(list)
    for a in adsets:
        per[str(a.get("campaign_id"))].append({
            "id": str(a.get("id")), "name": a.get("name"), **_status(a.get("effective_status")),
            "daily": minor_to_cents(a.get("daily_budget"), cur), "lifetime": minor_to_cents(a.get("lifetime_budget"), cur),
            "remaining": minor_to_cents(a.get("budget_remaining"), cur)})
    out = []
    for c in camps:
        cid = str(c.get("id"))
        out.append({"id": cid, "name": c.get("name"), **_status(c.get("effective_status")),
                    "objective": c.get("objective"), "objective_label": OBJECTIVES.get(c.get("objective") or "", c.get("objective")),
                    "daily": minor_to_cents(c.get("daily_budget"), cur), "lifetime": minor_to_cents(c.get("lifetime_budget"), cur),
                    "remaining": minor_to_cents(c.get("budget_remaining"), cur),
                    "start": (c.get("start_time") or "")[:10] or None, "stop": (c.get("stop_time") or "")[:10] or None,
                    "adsets": per.get(cid, [])})
    return out


def prepaid_available(fsd: dict | None) -> int | None:
    """Oldindan to'langan qoldiq: funding_source_details (type 20 = STORED_BALANCE) matnidan."""
    if not isinstance(fsd, dict):
        return None
    text = str(fsd.get("display_string") or "")
    if fsd.get("type") in (20, "20") or "balance" in text.lower() or "баланс" in text.lower():
        return money_from_text(text)
    return None


async def sync_account(session: AsyncSession, ctx: Ctx, acc_id: str, now: datetime | None = None,
                       full: bool = False) -> MetaAdAccount:
    now = now or utcnow()
    acc = await session.scalar(select(MetaAdAccount).where(MetaAdAccount.account_id == acc_id))
    if acc is None:
        acc = MetaAdAccount(account_id=acc_id)
        session.add(acc)
        await session.flush()
    try:
        info = await _get(ctx, acc_id, {"fields": ACCOUNT_FIELDS})
        cur = (info.get("currency") or acc.currency or "USD").upper()
        acc.name = (info.get("name") or acc.name or "")[:200] or None
        acc.currency = cur
        acc.timezone = info.get("timezone_name") or acc.timezone
        acc.status = _int(info.get("account_status")) or None
        acc.disable_reason = _int(info.get("disable_reason")) or None
        acc.is_prepay = bool(info.get("is_prepay_account")) if "is_prepay_account" in info else acc.is_prepay
        acc.amount_spent = minor_to_cents(info.get("amount_spent"), cur)
        acc.balance_due = minor_to_cents(info.get("balance"), cur)
        acc.spend_cap = minor_to_cents(info.get("spend_cap"), cur)
        # oldindan to'langan qoldiq — to'liq (MANAGE) ruxsat kerak; bo'lmasa qolgan ma'lumotlar baribir olinadi
        try:
            fsd = (await _get(ctx, acc_id, {"fields": "funding_source_details"})).get("funding_source_details")
        except MetaAdsError as e:
            log.info("funding_source_details %s: %s", acc_id, e)
            fsd = None
        acc.funding_text = (str(fsd.get("display_string"))[:200] if isinstance(fsd, dict) and fsd.get("display_string")
                            else None)
        acc.available = prepaid_available(fsd)

        camps = await _paged(ctx, f"{acc_id}/campaigns", {"fields": CAMPAIGN_FIELDS, "limit": 200}, max_pages=10)
        adsets = await _paged(ctx, f"{acc_id}/adsets", {"fields": ADSET_FIELDS, "limit": 500}, max_pages=10)
        acc.campaigns = _campaign_tree(camps, adsets, cur)

        today = _today(acc.timezone, now, ctx.tz)
        first = full or not acc.insights_from
        since = today - timedelta(days=(FIRST_DAYS if first else RESYNC_DAYS) - 1)
        rows = await _paged(ctx, f"{acc_id}/insights", {
            "level": "ad", "time_increment": 1, "breakdowns": "publisher_platform", "fields": INSIGHT_FIELDS,
            "time_range": json.dumps({"since": since.isoformat(), "until": today.isoformat()}), "limit": 500})
        await session.execute(delete(MetaAdDay).where(MetaAdDay.account_id == acc_id, MetaAdDay.day >= since.isoformat(),
                                                      MetaAdDay.day <= today.isoformat()))
        seen: set[tuple] = set()
        for raw in rows:
            x = parse_insight(raw)
            key = (x["day"], x["ad_id"], x["platform"])
            if not x["day"] or key in seen:
                continue
            seen.add(key)
            session.add(MetaAdDay(account_id=acc_id, **x))
        if first and (not acc.insights_from or since.isoformat() < acc.insights_from):
            acc.insights_from = since.isoformat()
        await session.flush()
        await _log_balance(session, acc, now)
        await feed_adspend(session, ctx, acc, {since.isoformat()[:7], today.isoformat()[:7]})
        acc.synced_at = now
        acc.error = None
        acc.error_at = None
    except MetaAdsError as e:
        first_err = not acc.error
        acc.error = str(e)[:400]
        acc.error_at = now
        log.warning("meta ads %s: %s", acc_id, e)
        if first_err:  # bir marta xabar: targetolog va dasturchiga (keyingi soatlarda takrorlanmaydi)
            from ..models import Role
            from .core import notify_roles

            await notify_roles(session, [Role.MARKETING, Role.DEVELOPER],
                               f"⚠️ <b>Meta reklama kabineti</b> ({acc.name or acc_id}) yangilanmadi:\n{acc.error}",
                               dedup=f"metaads:{acc_id}:{now:%Y%m%d}")
    return acc


async def _log_balance(session: AsyncSession, acc: MetaAdAccount, now: datetime) -> None:
    last = await session.scalar(select(MetaBalanceLog).where(MetaBalanceLog.account_id == acc.account_id)
                                .order_by(MetaBalanceLog.at.desc(), MetaBalanceLog.id.desc()).limit(1))
    vals = (acc.available, acc.amount_spent, acc.balance_due)
    if last is None or (last.available, last.amount_spent, last.balance_due) != vals:
        session.add(MetaBalanceLog(account_id=acc.account_id, at=now, available=acc.available,
                                   amount_spent=acc.amount_spent, balance_due=acc.balance_due))


async def to_usd_factor(session: AsyncSession, currency: str | None) -> float | None:
    """Hisob valyutasi → USD (sent → sent). UZS — Markaziy bank kursi bilan; boshqasi — None (aylantirilmaydi)."""
    cur = (currency or "USD").upper()
    if cur == "USD":
        return 1.0
    if cur == "UZS":
        from .payments import fx_rate

        rate = await fx_rate(session)
        return 1 / rate if rate else None
    return None


async def feed_adspend(session: AsyncSession, ctx: Ctx, acc: MetaAdAccount, months: set[str]) -> None:
    """Oylik xarajatni «Reklama hisoboti» uchun AdSpend ga yozadi (Instagram / Facebook alohida, USD da)."""
    factor = await to_usd_factor(session, acc.currency)
    prefix = f"meta:{acc.account_id}:"
    for month in sorted(m for m in months if m):
        await session.execute(delete(AdSpend).where(AdSpend.period == month, AdSpend.auto_key.like(prefix + "%")))
        if factor is None:
            continue
        per: dict[str, int] = defaultdict(int)
        for platform, spend in (await session.execute(select(MetaAdDay.platform, MetaAdDay.spend).where(
                MetaAdDay.account_id == acc.account_id, MetaAdDay.day.like(month + "-%")))).all():
            per[PLATFORM_SOURCE.get(platform, "Facebook")] += spend or 0
        for src, cents in sorted(per.items()):
            usd = round(cents * factor)
            if usd > 0:
                session.add(AdSpend(period=month, source=src, amount_cents=usd, auto_key=prefix + src,
                                    note=f"Meta Ads · {acc.name or acc.account_id} (avtomatik)"[:200]))
    await session.flush()


async def sync_all(session: AsyncSession, ctx: Ctx, now: datetime | None = None, force: bool = False,
                   full: bool = False) -> list[MetaAdAccount]:
    """Fon ishi (har soat) va «Yangilash» tugmasi."""
    if not ctx.config.meta_ads_enabled:
        return []
    now = now or utcnow()
    out = []
    for acc_id in ctx.config.meta_ad_account_ids:
        acc = await session.scalar(select(MetaAdAccount).where(MetaAdAccount.account_id == acc_id))
        last = max([t for t in ((acc.synced_at, acc.error_at) if acc else ()) if t], default=None)
        gap = MANUAL_GAP if force else SYNC_EVERY
        if last and now - last < gap:
            out.append(acc)
            continue
        out.append(await sync_account(session, ctx, acc_id, now, full=full))
        await session.commit()
    return out


# ================================================================ «Sababini tekshirish»
DISABLE_REASON = {1: "reklama qoidalari buzilgan (Ads Integrity)", 2: "intellektual mulk tekshiruvi", 3: "to'lov xavfi",
                  4: "hisob yopilgan (gray account)", 5: "AFC tekshiruvi", 6: "biznes tekshiruvi (Business Integrity)",
                  7: "butunlay yopilgan", 8: "ishlatilmagan (reseller)", 9: "uzoq ishlatilmagan", 11: "Business Manager qoidalari",
                  12: "hisob ma'lumotlari noto'g'ri", 15: "hisob buzilgan (xakerlik shubhasi)"}
STEPS_ASSIGN = [
    "business.facebook.com/settings → Users → System users → «{who}» ni tanlang",
    "«Assign assets» → Ad accounts → «{acc}» ni belgilang → «View performance» (balans ham kerak bo'lsa — «Manage ad account») → Save",
    ("Agar hisob ro'yxatda yo'q bo'lsa — u boshqa biznesga (yoki targetologning shaxsiy profiliga) tegishli. "
    "Accounts → Ad accounts → «Add» → «Request access to an ad account» → ID: {num} → hisob egasi o'z biznesida tasdiqlaydi → "
    "so'ng yuqoridagi 2-qadam"),
    "Token qayta yaratilmaydi — 1–2 daqiqadan keyin Reklama kabinetida «Yangilash»",
]
STEPS_BLOCKED = [
    ("business.facebook.com → «Account Quality» (Hisob sifati): reklama hisobi, biznes portfeli yoki sizning profilingizda "
    "cheklov bormi — bo'lsa, o'sha yerdan «Request review» (shikoyat) qilinadi"),
    ("developers.facebook.com/apps → ilova «{app}» → Dashboard: qizil ogohlantirish (Data Use Checkup, tasdiqlash, "
    "ilova cheklangan) bo'lsa — ko'rsatilgan amalni bajaring"),
    "Ads Manager'da shu hisobni oching: reklama ishlayaptimi, «Account restricted / disabled» yozuvi yo'qmi",
    ("Hisob boshqa biznesniki bo'lsa (masalan, targetolog o'z biznesida ochgan) — o'sha biznesda ilova va System user yaratish kerak "
    "yoki hisobni o'z biznesingizga ulash (Request access)"),
]

STEPS_TOKEN_NEW = ("Yangi token: business.facebook.com/settings → System users → «{who}» → «Generate new token» → "
                   "ilova «{app}», muddati «Never», ruxsatlar ads_read, ads_management, business_management → tokenni "
                   "serverdagi .env ga META_ADS_TOKEN= qatoriga yozing → bash deploy/update.sh")
STEPS_TOKEN_BLOCKED = [
    ("developers.facebook.com → ilovani yaratgan (admin) profil bilan kiring → My Apps → «{app}» → tepadagi qizil yoki "
     "sariq yozuv va qo'ng'iroqcha (Alerts): «Confirm account», «App restricted», «Data Use Checkup», «Verification» — "
     "ko'rsatilgan amalni bajaring"),
    ("O'sha profilda dasturchi hisobini tasdiqlash (Confirm account — telefon yoki karta) so'ralsa — bajaring: "
     "boshqa dasturchilar «API access blocked» (subcode 5258005) sababi sifatida shuni ham ko'rsatgan"),
    ("business.facebook.com → «Account Quality» (Качество аккаунта): biznes portfeli, ilova yoki profilingizda cheklov "
     "bo'lsa — «Request review». Reklama hisobini tasdiqlash (verification) so'ralgan bo'lsa — uni ham bajaring"),
    "Bajarilgach bir necha soat kuting va «Sababini tekshirish» ni qayta bosing. Yangi token kerak emas — blok ilovada",
    ("1–2 kunda ochilmasa: yangi ilova — developers.facebook.com → Create app → turi «Business» → portfel «Lisan Online "
     "Academy» → Business settings → Apps: reklama hisoblarini ulang → System users: «{who}» ga ilovani biriktiring → "
     "shu ilova bilan yangi token → .env dagi META_ADS_TOKEN → bash deploy/update.sh"),
]


def _token_verdict(err: MetaAdsError, who: str, app: str) -> tuple[str, list[str]]:
    """Tokenning o'zi ishlamasa (me so'rovi xato): sababi va nima qilish kerak — tekshiruv oynasi uchun."""
    fmt = {"who": who, "app": app}
    if _has(err.meta_msg, BLOCKED):
        text = (f"Meta «{app}» ilovasini butunlay bloklagan («API access blocked»): ilova orqali birorta so'rov o'tmayapti, "
                "hatto tokenning o'zini tekshirish ham. Bu reklama hisobi ham, token ham emas — yangi token yordam bermaydi; "
                "ilovaning egasi (dasturchi hisobi) yoki biznes Meta talabini bajarishi kerak.")
        return text, [x.format(**fmt) for x in STEPS_TOKEN_BLOCKED]
    if err.code == 190:
        return ("Token eskirgan, bekor qilingan yoki noto'g'ri nusxalangan (bo'sh joy, qo'shtirnoq).",
                [STEPS_TOKEN_NEW.format(**fmt)])
    return ("Meta tokenni qabul qilmadi.", [STEPS_TOKEN_BLOCKED[0].format(**fmt), STEPS_TOKEN_NEW.format(**fmt)])


async def _try(ctx: Ctx, path: str, params: dict | None = None) -> tuple[dict | None, MetaAdsError | None]:
    try:
        return await _get(ctx, path, params), None
    except MetaAdsError as e:
        return None, e


def _err_json(e: MetaAdsError | None) -> dict | None:
    return {"text": str(e), "meta": e.meta_msg, "code": e.code} if e else None


async def diagnose(ctx: Ctx) -> dict:
    """Token kimniki, qaysi ruxsatlar bor, qaysi reklama hisoblarini ko'radi va har bir sozlangan hisob bo'yicha
    xulosa + nima qilish kerak. Hech narsa o'zgartirilmaydi (faqat o'qish)."""
    out: dict = {"token": None, "app": None, "perms": None, "visible": None, "accounts": []}
    me, err = await _try(ctx, "me", {"fields": "id,name"})
    out["token"] = {"ok": err is None, "name": (me or {}).get("name"), "id": (me or {}).get("id"), "error": _err_json(err)}
    app, _e = await _try(ctx, "app", {"fields": "id,name"})
    out["app"] = {"id": app.get("id"), "name": app.get("name")} if app else None
    who = (me or {}).get("name") or "Lisan platforma"
    app_name = (app or {}).get("name") or "Lisan platforma"
    if err is not None:
        out["token"]["verdict"], out["token"]["steps"] = _token_verdict(err, who, app_name)
    if err is None:
        perms, perr = await _try(ctx, "me/permissions")
        if perms is not None:
            granted = sorted(str(p.get("permission")) for p in perms.get("data") or []
                             if isinstance(p, dict) and p.get("status") == "granted")
            out["perms"] = {"granted": granted, "ads_read": bool({"ads_read", "ads_management"} & set(granted))}
        else:
            out["perms"] = {"error": _err_json(perr)}
        fields = {"fields": "account_id,name,account_status,disable_reason,business{name}", "limit": 100}
        try:
            rows = await _paged(ctx, "me/adaccounts", fields, max_pages=5)
        except MetaAdsError:
            try:
                rows = await _paged(ctx, "me/assigned_ad_accounts", fields, max_pages=5)
            except MetaAdsError as e:
                rows, out["visible_error"] = None, _err_json(e)
        if rows is not None:
            out["visible"] = [{"id": "act_" + str(r.get("account_id") or r.get("id") or "").removeprefix("act_"),
                               "name": r.get("name"), "status": _int(r.get("account_status")),
                               "status_label": ACCOUNT_STATUS.get(_int(r.get("account_status")) or 0, ("—", "grey"))[0],
                               "disable_reason": DISABLE_REASON.get(_int(r.get("disable_reason")) or 0),
                               "business": (r.get("business") or {}).get("name") if isinstance(r.get("business"), dict) else None}
                              for r in rows if isinstance(r, dict)]
    seen = {v["id"]: v for v in out["visible"] or []}
    for acc_id in ctx.config.meta_ad_account_ids:
        item: dict = {"id": acc_id, "ok": False, "name": None, "verdict": "", "steps": []}
        info = None
        ierr = serr = None
        if out["token"]["ok"]:
            info, ierr = await _try(ctx, acc_id, {"fields": "name,account_status,disable_reason,business{name}"})
            _ins, serr = await _try(ctx, f"{acc_id}/insights", {"date_preset": "last_7d", "fields": "spend"})
        v = seen.get(acc_id)
        item["name"] = (info or {}).get("name") or (v or {}).get("name")
        item["info_error"], item["insights_error"] = _err_json(ierr), _err_json(serr)
        status = _int((info or {}).get("account_status")) or (v or {}).get("status") or None
        reason = DISABLE_REASON.get(_int((info or {}).get("disable_reason")) or 0) or (v or {}).get("disable_reason")
        item["status_label"] = ACCOUNT_STATUS.get(status or 0, ("—", "grey"))[0] if status else None
        fmt = {"who": who, "acc": item["name"] or acc_id, "num": acc_id.removeprefix("act_"), "app": app_name}
        errs = [e for e in (ierr, serr) if e]
        if not out["token"]["ok"]:
            item["verdict"] = "Tokenning o'zi ishlamayapti — avval tokenni tuzating (yuqorida)."
        elif out["perms"] and out["perms"].get("granted") and not out["perms"]["ads_read"]:
            item["verdict"] = "Tokenda ads_read ruxsati yo'q."
            item["steps"] = [(f"business.facebook.com/settings → System users → «{who}» → «Generate token» → ilova «{app_name}» → "
                             "muddati «Never» → ruxsat ads_read → yangi tokenni .env dagi META_ADS_TOKEN ga yozing → "
                             "docker compose up -d")]
        elif not errs and status in (None, 1):
            item["ok"], item["verdict"] = True, "Hammasi joyida — token bu hisobni o'qiy oladi."
        elif status and status != 1:
            item["verdict"] = (f"Reklama hisobining holati: {item['status_label']}" + (f" — sababi: {reason}" if reason else "")
                               + ". Meta hisobni cheklagan, shuning uchun API ham yopiq.")
            item["steps"] = [s.format(**fmt) for s in STEPS_BLOCKED[:1] + STEPS_BLOCKED[2:3]]
        elif any(_has(e.meta_msg, BLOCKED) for e in errs):
            item["verdict"] = ("Meta bu hisob uchun API kirishini yopgan («API access blocked»). Bu ruxsat masalasi emas — "
                               "hisob, biznes portfeli yoki ilovada cheklov bor.")
            item["steps"] = [s.format(**fmt) for s in STEPS_BLOCKED]
        elif any(_has(e.meta_msg, NOT_ASSIGNED) for e in errs) or (out["visible"] is not None and acc_id not in seen):
            item["verdict"] = (f"Token egasi «{who}» bu hisobga biriktirilmagan" +
                               (" (token ko'radigan hisoblar ro'yxatida yo'q)." if out["visible"] is not None and acc_id not in seen
                                else "."))
            item["steps"] = [s.format(**fmt) for s in STEPS_ASSIGN]
        else:
            item["verdict"] = "Meta xato qaytardi: " + "; ".join(e.meta_msg or str(e) for e in errs)
        out["accounts"].append(item)
    return out


# ================================================================ boshqa sahifalar uchun
async def spend_usd(session: AsyncSession, ctx: Ctx, day_from: str, day_to: str, source: str | None = None) -> int | None:
    """Marketing statistikasi uchun: shu kunlardagi Meta xarajati (USD sent). Meta ulanmagan bo'lsa None."""
    ids = ctx.config.meta_ad_account_ids
    if not ids:
        return None
    accs = list(await session.scalars(select(MetaAdAccount).where(MetaAdAccount.account_id.in_(ids),
                                                                  MetaAdAccount.synced_at.is_not(None))))
    if not accs:
        return None
    if source and source not in META_SOURCES:
        return 0
    total = 0
    for acc in accs:
        factor = await to_usd_factor(session, acc.currency)
        if factor is None:
            continue
        q = select(MetaAdDay.platform, MetaAdDay.spend).where(MetaAdDay.account_id == acc.account_id,
                                                              MetaAdDay.day >= day_from, MetaAdDay.day <= day_to)
        for platform, spend in (await session.execute(q)).all():
            if source and PLATFORM_SOURCE.get(platform, "Facebook") != source:
                continue
            total += round((spend or 0) * factor)
    return total


# ================================================================ «Reklama kabineti» sahifasi
def _plain(r: MetaAdDay, f: float | None) -> SimpleNamespace:
    return SimpleNamespace(account_id=r.account_id, day=r.day, platform=r.platform, campaign_id=r.campaign_id,
                           campaign=r.campaign, adset_id=r.adset_id, adset=r.adset, ad_id=r.ad_id, ad=r.ad,
                           spend=round((r.spend or 0) * f) if f is not None else 0, impressions=r.impressions,
                           clicks=r.clicks, link_clicks=r.link_clicks, leads=r.leads, messages=r.messages,
                           actions=r.actions)


def _blank() -> dict:
    return {"spend": 0, "impressions": 0, "clicks": 0, "link_clicks": 0, "leads": 0, "messages": 0}


def _add(t: dict, r) -> None:
    t["spend"] += r.spend or 0
    t["impressions"] += r.impressions or 0
    t["clicks"] += r.clicks or 0
    t["link_clicks"] += r.link_clicks or 0
    t["leads"] += r.leads or 0
    t["messages"] += r.messages or 0


def _rates(t: dict) -> dict:
    s, im, lc = t["spend"], t["impressions"], t["link_clicks"]
    res = t["leads"] + t["messages"]
    return {**t, "ctr": round(100 * t["clicks"] / im, 2) if im else None,
            "cpm": round(s * 1000 / im) if im else None, "cpc": s // lc if lc else None,
            "cpl": s // t["leads"] if t["leads"] else None,
            "cpr": s // res if res else None}  # natija (lid yoki yozishma) narxi


def _norm(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def topups(logs: list[MetaBalanceLog]) -> list[dict]:
    """Balans tarixidan to'ldirish (prepaid) va kartadan yechilgan to'lovlarni topadi."""
    out = []
    for a, b in pairwise(logs):
        if a.amount_spent is not None and b.amount_spent is not None and b.amount_spent >= a.amount_spent:
            spent = b.amount_spent - a.amount_spent
        else:
            spent = 0  # limit qayta boshlangan — oraliq xarajat noma'lum
        if a.available is not None and b.available is not None:
            amt = b.available - a.available + spent
            if amt >= 100:
                out.append({"at": b.at.isoformat() + "Z", "amount": amt, "kind": "topup"})
        elif a.balance_due is not None and b.balance_due is not None:
            amt = a.balance_due + spent - b.balance_due
            if amt >= 100:
                out.append({"at": b.at.isoformat() + "Z", "amount": amt, "kind": "charge"})
    return out[::-1]


def _acc_json(acc: MetaAdAccount, now: datetime) -> dict:
    label, tone = ACCOUNT_STATUS.get(acc.status or 0, ("Noma'lum" if acc.status else "—", "grey"))
    cap_left = (acc.spend_cap - (acc.amount_spent or 0)) if acc.spend_cap else None
    camps = acc.campaigns or []
    active = [c for c in camps if c.get("status") == "ACTIVE"]
    daily = 0
    for c in active:
        if c.get("daily"):
            daily += c["daily"]
        else:
            daily += sum(a.get("daily") or 0 for a in c.get("adsets") or [] if a.get("status") == "ACTIVE")
    return {"id": acc.account_id, "name": acc.name, "currency": acc.currency, "timezone": acc.timezone,
            "status": acc.status, "status_label": label, "tone": tone, "prepay": acc.is_prepay,
            "available": acc.available, "balance_due": acc.balance_due, "spend_cap": acc.spend_cap or None,
            "cap_left": cap_left, "amount_spent": acc.amount_spent, "funding": acc.funding_text,
            "active_campaigns": len(active), "campaigns_total": len(camps), "daily_budget": daily or None,
            "synced_at": acc.synced_at.isoformat() + "Z" if acc.synced_at else None,
            "stale": bool(acc.synced_at and now - acc.synced_at > timedelta(hours=3)),
            "error": acc.error, "error_at": acc.error_at.isoformat() + "Z" if acc.error_at else None,
            "insights_from": acc.insights_from}


async def cabinet(session: AsyncSession, ctx: Ctx, period: str = "30d", now: datetime | None = None) -> dict:
    """Targetolog sahifasi: balans, xarajat (nimaga va qancha), lidlar (Meta va bizdagi), kampaniyalar daraxti."""
    from . import leadfeed

    now = now or utcnow()
    cfg = ctx.config
    base = {"configured": cfg.meta_ads_enabled, "token": bool(cfg.meta_ads_token), "account_ids": cfg.meta_ad_account_ids,
            "period": period, "graph_version": cfg.meta_graph_version}
    if not cfg.meta_ad_account_ids:
        return {**base, "accounts": []}
    accs = list(await session.scalars(select(MetaAdAccount).where(MetaAdAccount.account_id.in_(cfg.meta_ad_account_ids))))
    accs.sort(key=lambda a: cfg.meta_ad_account_ids.index(a.account_id))
    start, end, label = leadfeed.period_range(period, ctx.tz, now)
    d0 = local(start, ctx.tz).date()
    d1 = min(local(end - timedelta(seconds=1), ctx.tz).date(), local(now, ctx.tz).date())
    n = max(1, (d1 - d0).days + 1)
    days = [(d0 + timedelta(days=i)).isoformat() for i in range(min(n, 400))]
    p0 = d0 - timedelta(days=n)
    currencies = sorted({a.currency or "USD" for a in accs})
    cur = currencies[0] if len(currencies) == 1 else "USD"
    factor: dict[str, float | None] = {}
    for a in accs:
        factor[a.account_id] = 1.0 if (a.currency or "USD") == cur else await to_usd_factor(session, a.currency)
    unconverted = [a.account_id for a in accs if factor[a.account_id] is None]

    # bitta valyutaga keltirilgan nusxa (ORM obyektlari o'zgartirilmaydi — bazaga qaytib yozilmasin)
    rows = [_plain(r, factor.get(r.account_id)) for r in await session.scalars(select(MetaAdDay).where(
        MetaAdDay.account_id.in_([a.account_id for a in accs] or ["-"]),
        MetaAdDay.day >= p0.isoformat(), MetaAdDay.day <= d1.isoformat()))]
    cur_rows = [r for r in rows if r.day >= d0.isoformat()]
    prev_rows = [r for r in rows if r.day < d0.isoformat()]

    total, prev = _blank(), _blank()
    for r in cur_rows:
        _add(total, r)
    for r in prev_rows:
        _add(prev, r)

    # ---- kunlik xarajat (platforma kesimida)
    plat_t: dict[str, dict] = defaultdict(_blank)
    by_day: dict[str, dict[str, int]] = {d: defaultdict(int) for d in days}
    day_leads: dict[str, int] = defaultdict(int)
    for r in cur_rows:
        key = r.platform if r.platform in ("instagram", "facebook") else "other"
        _add(plat_t[key], r)
        if r.day in by_day:
            by_day[r.day][key] += r.spend or 0
            day_leads[r.day] += (r.leads or 0)
    pkeys = [k for k in ("instagram", "facebook", "other") if plat_t.get(k, {}).get("spend")] or ["instagram"]
    daily = [{"day": d, "v": {k: by_day[d].get(k, 0) for k in pkeys}, "leads": day_leads.get(d, 0)} for d in days]
    other_names = sorted({PLATFORMS.get(r.platform, r.platform or "—") for r in cur_rows
                          if r.platform not in ("instagram", "facebook")})
    platforms = [{"key": k, "name": {"instagram": "Instagram", "facebook": "Facebook"}.get(k, "Boshqa joylar"),
                  "detail": ", ".join(other_names) if k == "other" else None, **_rates(plat_t[k])}
                 for k in ("instagram", "facebook", "other") if k in plat_t]

    # ---- bizdagi lidlar (CRM / bot / forma) — kampaniya, to'plam va reklama nomi bo'yicha
    st = await leadfeed.stats(session, ctx, period, None, now)
    ours = {dim: {_norm(x["key"]): x for x in st["by"].get(dim, []) if x["key"] != "—"} for dim in ("campaign", "adset", "ad")}
    src_rows = [x for x in st["by"]["source"] if x["key"] in META_SOURCES]
    crm = {"leads": sum(x["leads"] for x in src_rows), "unique": sum(x["unique"] for x in src_rows),
           "trial": sum(x["trial"] for x in src_rows), "paid": sum(x["paid"] for x in src_rows),
           "sources": [x["key"] for x in src_rows]}

    def our(dim: str, name: str | None) -> dict:
        x = ours[dim].get(_norm(name))
        return {"our_leads": x["leads"], "our_paid": x["paid"], "our_trial": x["trial"]} if x else \
            {"our_leads": 0, "our_paid": 0, "our_trial": 0}

    # ---- nimaga sarflandi: kampaniya → reklama to'plami → reklama
    meta_c = {c["id"]: c for a in accs for c in (a.campaigns or [])}
    meta_s = {s["id"]: s for c in meta_c.values() for s in c.get("adsets") or []}
    tree: dict[str, dict] = {}
    for r in cur_rows:
        cid = r.campaign_id or "—"
        c = tree.setdefault(cid, {"id": cid, "name": r.campaign, "t": _blank(), "sets": {}})
        _add(c["t"], r)
        sid = r.adset_id or "—"
        s = c["sets"].setdefault(sid, {"id": sid, "name": r.adset, "t": _blank(), "ads": {}})
        _add(s["t"], r)
        a = s["ads"].setdefault(r.ad_id or "—", {"id": r.ad_id, "name": r.ad, "t": _blank(), "plat": defaultdict(int)})
        _add(a["t"], r)
        a["plat"][PLATFORMS.get(r.platform, r.platform or "—")] += r.spend or 0
    spent = total["spend"] or 0

    def pack(node: dict, dim: str, extra: dict) -> dict:
        t = _rates(node["t"])
        o = our(dim, node["name"])
        return {"id": node["id"], "name": node["name"] or "—", **t, **o,
                "share": round(100 * t["spend"] / spent, 1) if spent else None,
                "our_cpl": t["spend"] // o["our_leads"] if o["our_leads"] and t["spend"] else None,
                "cac": t["spend"] // o["our_paid"] if o["our_paid"] and t["spend"] else None, **extra}

    campaigns = []
    for c in sorted(tree.values(), key=lambda x: -x["t"]["spend"]):
        mc = meta_c.get(c["id"], {})
        sets = []
        for s in sorted(c["sets"].values(), key=lambda x: -x["t"]["spend"]):
            ms = meta_s.get(s["id"], {})
            ads = [pack(a, "ad", {"platforms": dict(sorted(a["plat"].items(), key=lambda kv: -kv[1]))})
                   for a in sorted(s["ads"].values(), key=lambda x: -x["t"]["spend"])]
            sets.append(pack(s, "adset", {"status": ms.get("status"), "status_label": ms.get("status_label"),
                                          "tone": ms.get("tone"), "daily": ms.get("daily"), "lifetime": ms.get("lifetime"),
                                          "ads": ads}))
        campaigns.append(pack(c, "campaign", {
            "status": mc.get("status"), "status_label": mc.get("status_label"), "tone": mc.get("tone"),
            "objective": mc.get("objective_label"), "daily": mc.get("daily"), "lifetime": mc.get("lifetime"),
            "adsets": sets}))
    # davrda xarajati bo'lmagan, lekin hozir faol kampaniyalar ham ko'rinsin
    shown = {c["id"] for c in campaigns}
    idle = [{"id": c["id"], "name": c["name"], "status": c["status"], "status_label": c["status_label"], "tone": c["tone"],
             "objective": c.get("objective_label"), "daily": c.get("daily"), "lifetime": c.get("lifetime")}
            for c in meta_c.values() if c["id"] not in shown and c.get("status") in ("ACTIVE", "IN_PROCESS", "PENDING_REVIEW",
                                                                                         "WITH_ISSUES")]

    # ---- boshqa natijalar (Meta harakatlari)
    acts: dict[str, int] = defaultdict(int)
    for r in cur_rows:
        for k, v in (r.actions or {}).items():
            acts[k] += v
    actions = sorted(({"key": k, "name": ACTION_NAMES[k], "count": v,
                       "cost": spent // v if v and spent else None} for k, v in acts.items() if k in ACTION_NAMES and v),
                     key=lambda x: -x["count"])[:10]

    # ---- balans: hisob bo'yicha va jami (bitta valyutada)
    accounts = [_acc_json(a, now) for a in accs]

    def fsum(key: str) -> int | None:
        vals = [(x[key], factor[x["id"]]) for x in accounts if x[key] is not None and factor[x["id"]] is not None]
        return sum(round(v * f) for v, f in vals) if vals else None

    last7_from = (local(now, ctx.tz).date() - timedelta(days=7)).isoformat()
    last7_to = (local(now, ctx.tz).date() - timedelta(days=1)).isoformat()
    avg7 = 0
    for a in accs:
        f = factor[a.account_id]
        if f is None:
            continue
        s7 = sum(sp or 0 for (sp,) in (await session.execute(select(MetaAdDay.spend).where(
            MetaAdDay.account_id == a.account_id, MetaAdDay.day >= last7_from, MetaAdDay.day <= last7_to))).all())
        avg7 += round(s7 * f)
    avg7 //= 7
    available = fsum("available")
    cap_left = fsum("cap_left")
    left = available if available is not None else cap_left
    logs = list(await session.scalars(select(MetaBalanceLog).where(
        MetaBalanceLog.account_id.in_([a.account_id for a in accs] or ["-"]),
        MetaBalanceLog.at >= now - timedelta(days=120)).order_by(MetaBalanceLog.account_id, MetaBalanceLog.at)))
    tops: list[dict] = []
    for a in accs:
        f = factor[a.account_id]
        for t in topups([x for x in logs if x.account_id == a.account_id]):
            if f is not None:
                tops.append({**t, "amount": round(t["amount"] * f), "account": a.name or a.account_id})
    tops.sort(key=lambda x: x["at"], reverse=True)
    tops_period = sum(t["amount"] for t in tops if t["at"][:10] >= d0.isoformat())
    balance = {"available": available, "cap_left": cap_left, "left": left,
               "kind": "prepaid" if available is not None else ("cap" if cap_left is not None else "postpaid"),
               "due": fsum("balance_due"), "lifetime_spent": fsum("amount_spent"), "daily_budget": fsum("daily_budget"),
               "avg7": avg7 or None, "days_left": round(left / avg7, 1) if left is not None and avg7 else None,
               "topups": tops[:12], "topups_period": tops_period or None}

    synced = [a.synced_at for a in accs if a.synced_at]
    our_cpl = spent // crm["leads"] if crm["leads"] and spent else None
    return {**base, "label": label, "currency": cur, "currencies": currencies, "unconverted": unconverted,
            "accounts": accounts, "balance": balance,
            "start_day": d0.isoformat(), "end_day": d1.isoformat(),
            "synced_at": max(synced).isoformat() + "Z" if synced else None,
            "total": {**_rates(total), "our_leads": crm["leads"], "our_unique": crm["unique"], "our_trial": crm["trial"],
                      "our_paid": crm["paid"], "our_cpl": our_cpl,
                      "cac": spent // crm["paid"] if crm["paid"] and spent else None},
            "prev": _rates(prev), "crm_sources": crm["sources"],
            "daily": daily, "daily_keys": pkeys, "platforms": platforms, "campaigns": campaigns, "idle": idle,
            "actions": actions}
