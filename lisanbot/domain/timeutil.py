"""Vaqt zonalari bilan ishlash.

Qoida: bazada hamma vaqt **UTC (naive)** saqlanadi. Ko'rsatishda har bir odamga o'z
zonasida ko'rsatiladi: o'quvchiga AQSh shtatidagi vaqt, xodimga Toshkent vaqti.
O'zbekistonda yozgi vaqt yo'q, AQShda bor — shuning uchun dars jadvali o'quvchi
zonasida saqlanadi va Toshkent vaqti yiliga 2 marta 1 soatga suriladi.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UTC = timezone.utc

# AQSh shtati -> asosiy IANA zona. Bir nechta zonali shtatlarda (TX, FL, TN, KY,
# IN, MI, ND, SD, NE, KS, OR, ID, AK) eng ko'p aholi yashaydigan zona olingan;
# administrator profilda aniq zonani qo'lda o'zgartira oladi.
STATE_TZ: dict[str, str] = {
    "AL": "America/Chicago", "AK": "America/Anchorage", "AZ": "America/Phoenix",
    "AR": "America/Chicago", "CA": "America/Los_Angeles", "CO": "America/Denver",
    "CT": "America/New_York", "DE": "America/New_York", "DC": "America/New_York",
    "FL": "America/New_York", "GA": "America/New_York", "HI": "Pacific/Honolulu",
    "ID": "America/Boise", "IL": "America/Chicago", "IN": "America/Indiana/Indianapolis",
    "IA": "America/Chicago", "KS": "America/Chicago", "KY": "America/New_York",
    "LA": "America/Chicago", "ME": "America/New_York", "MD": "America/New_York",
    "MA": "America/New_York", "MI": "America/Detroit", "MN": "America/Chicago",
    "MS": "America/Chicago", "MO": "America/Chicago", "MT": "America/Denver",
    "NE": "America/Chicago", "NV": "America/Los_Angeles", "NH": "America/New_York",
    "NJ": "America/New_York", "NM": "America/Denver", "NY": "America/New_York",
    "NC": "America/New_York", "ND": "America/Chicago", "OH": "America/New_York",
    "OK": "America/Chicago", "OR": "America/Los_Angeles", "PA": "America/New_York",
    "RI": "America/New_York", "SC": "America/New_York", "SD": "America/Chicago",
    "TN": "America/Chicago", "TX": "America/Chicago", "UT": "America/Denver",
    "VT": "America/New_York", "VA": "America/New_York", "WA": "America/Los_Angeles",
    "WV": "America/New_York", "WI": "America/Chicago", "WY": "America/Denver",
}

WEEKDAYS_UZ = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]


def tz_for_state(state: str | None, default: str = "America/New_York") -> str:
    if not state:
        return default
    return STATE_TZ.get(state.strip().upper()[:2], default)


def utcnow() -> datetime:
    """Joriy vaqt, UTC naive (bazaga yozish uchun)."""
    return datetime.now(UTC).replace(tzinfo=None)


def to_utc_naive(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        raise ValueError("naive datetime: zona noma'lum")
    return dt.astimezone(UTC).replace(tzinfo=None)


def as_utc(dt: datetime) -> datetime:
    """Bazadan kelgan naive UTC ni aware UTC ga aylantiradi."""
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def local(dt_utc_naive: datetime, tz: str) -> datetime:
    return as_utc(dt_utc_naive).astimezone(ZoneInfo(tz))


def local_to_utc(d: date, t: time, tz: str) -> datetime:
    """Mahalliy sana+vaqt -> UTC naive. DST o'tishidagi "yo'q" vaqtlar oldinga suriladi."""
    aware = datetime.combine(d, t, tzinfo=ZoneInfo(tz))
    # Mavjud bo'lmagan vaqt (bahorgi o'tish) ni normallashtirish
    normalized = aware.astimezone(UTC).astimezone(ZoneInfo(tz))
    return to_utc_naive(normalized)


def fmt_local(dt_utc_naive: datetime, tz: str, with_tz: bool = True) -> str:
    d = local(dt_utc_naive, tz)
    s = f"{d:%d.%m.%Y} ({WEEKDAYS_UZ[d.weekday()]}) {d:%H:%M}"
    return f"{s} {d.tzname()}" if with_tz else s


def parse_hhmm(s: str) -> time:
    h, m = s.strip().split(":")
    return time(int(h), int(m))


def in_window(t: time, start: time, end: time) -> bool:
    """[start, end) oynasi, tun yarmidan o'tishi mumkin (16:00-01:00)."""
    if start <= end:
        return start <= t < end
    return t >= start or t < end


def work_date(dt_utc_naive: datetime, tz: str, report_hour: int = 9) -> date:
    """Ish kuni 16:00 da boshlanadi va ertasi 09:00 dagi hisobot bilan yopiladi.

    work_date = (mahalliy vaqt - report_hour soat).date(). Masalan Toshkent:
    29-noyabr 17:00 -> 29-noyabr; 30-noyabr 03:00 -> 29-noyabr; 30-noyabr 10:00 -> 30-noyabr.
    """
    d = local(dt_utc_naive, tz) - timedelta(hours=report_hour)
    return d.date()


def month_key(dt_utc_naive: datetime, tz: str) -> str:
    """Oylik hisob davri (Toshkent vaqti bo'yicha), masalan '2026-11'."""
    return f"{local(dt_utc_naive, tz):%Y-%m}"


def business_deadline(
    start_utc: datetime,
    minutes: int,
    shifts: list[tuple[time, time]] | None,
    tz: str,
) -> datetime:
    """SLA muddati: soat faqat mas'ulning smenasi ichida yuradi.

    ``shifts`` bo'sh bo'lsa — oddiy kalendar vaqt. Aks holda daqiqama-daqiqa yurib,
    faqat smena ichidagi daqiqalarni sanaydi (14 kunlik chegara bilan).
    """
    if not shifts:
        return start_utc + timedelta(minutes=minutes)
    remaining = minutes
    cur = start_utc.replace(second=0, microsecond=0)
    if cur < start_utc:
        cur += timedelta(minutes=1)
    limit = start_utc + timedelta(days=14)
    zone = ZoneInfo(tz)
    while remaining > 0 and cur < limit:
        lt = as_utc(cur).astimezone(zone).time()
        if any(in_window(lt, a, b) for a, b in shifts):
            remaining -= 1
        cur += timedelta(minutes=1)
    return cur


def is_on_shift(now_utc: datetime, shifts: list[tuple[time, time]] | None, tz: str) -> bool:
    if not shifts:
        return True
    lt = local(now_utc, tz).time()
    return any(in_window(lt, a, b) for a, b in shifts)


def parse_shifts(raw: str | None) -> list[tuple[time, time]] | None:
    """'16:00-23:00,04:00-10:00' -> [(16:00, 23:00), (04:00, 10:00)]. Bo'sh/'any' -> None."""
    if not raw or raw.strip().lower() in ("any", "*", "24/7"):
        return None
    out = []
    for part in raw.split(","):
        a, b = part.strip().split("-")
        out.append((parse_hhmm(a), parse_hhmm(b)))
    return out


# Mijozga qo'ng'iroq qilish mumkin bo'lgan mahalliy vaqt (mijoz zonasida). Lisan mijozlari — AQShda.
CALL_START, CALL_END = time(9, 0), time(21, 0)
US_EDGES = ("America/New_York", "America/Los_Angeles")  # shtati noma'lum AQSh raqami: ikkala chekkada ham kunduz


def client_zones(state: str | None, tz: str | None, phone: str | None, office_tz: str = "Asia/Tashkent") -> tuple[str, ...]:
    """Mijoz qaysi zonada: shtat → uning zonasi; profilda aniq zona → o'sha; +998 → Toshkent;
    aks holda (AQSh raqami yoki noma'lum) — AQShning sharqi va g'arbi birga (ikkalasida ham kunduz bo'lgan vaqt)."""
    if state and state.strip().upper()[:2] in STATE_TZ:
        return (STATE_TZ[state.strip().upper()[:2]],)
    if tz and tz != office_tz:
        return (tz,)
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    if digits.startswith("998") and len(digits) == 12:
        return ("Asia/Tashkent",)
    return US_EDGES


def call_time(at_utc: datetime, zones: tuple[str, ...] | list[str], *, shifts: list[tuple[time, time]] | None = None,
              staff_tz: str = "Asia/Tashkent", window: tuple[time, time] = (CALL_START, CALL_END)) -> datetime:
    """Qayta qo'ng'iroq vaqti: ``at_utc`` dan keyingi eng yaqin payt, qachonki mijozning hamma zonalarida
    ``window`` (9:00–21:00) ichida bo'lsa. Mas'ulning smenasi berilsa — imkon bo'lsa uning ichiga ham tushiriladi
    (smena bilan kesishmasa — faqat mijozning kunduzi). 5 daqiqalik qadam, 8 kun chegara. UTC naive qaytadi."""
    zs = tuple(zones) or US_EDGES

    def client_ok(t: datetime) -> bool:
        return all(in_window(local(t, z).time(), *window) for z in zs)

    def staff_ok(t: datetime) -> bool:
        return not shifts or any(in_window(local(t, staff_tz).time(), a, b) for a, b in shifts)

    if client_ok(at_utc) and staff_ok(at_utc):
        return at_utc
    t = at_utc.replace(second=0, microsecond=0) + timedelta(minutes=5 - at_utc.minute % 5)
    first = None
    for _ in range(8 * 24 * 12):
        if client_ok(t):
            first = first or t
            if staff_ok(t):
                return t
        t += timedelta(minutes=5)
    return first or at_utc
