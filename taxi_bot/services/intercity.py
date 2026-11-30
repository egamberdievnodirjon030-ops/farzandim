"""🛣 Shaharlararo (city to city): viloyatlar, tumanlar va shaharlar orasida oldindan buyurtma.

Oqim (Yandex Go «Shaharlararo» kabi):
1. Yo'lovchi «Qayerdan» va «Qayerga» (viloyat → tuman/shahar), jo'nash vaqti, o'rinlar soni yoki butun mashinani
   tanlaydi. Narx tuman/shahar markazlari orasidagi yo'l bo'yicha taklif qilinadi, yo'lovchi uni o'zgartira oladi.
2. So'rov haydovchilar ro'yxatiga chiqadi (shu hududni tanlagan haydovchilarga botda xabar ham keladi).
3. Haydovchi qabul qiladi — bir yo'nalishdagi bir nechta yo'lovchini (mashinadagi o'rinlar sonigacha) olishi mumkin.
4. «🚀 Yo'lga chiqdik» → «🏁 Yetib keldik» (faqat manzil hududida). Yakunda xizmat haqi balansdan yechiladi.

Raqamlar hech qaysi tomonga ko'rsatilmaydi: aloqa kompaniya raqami + kod, xabarlar bot orqali.
"""

from __future__ import annotations

import asyncio
import logging
import math
import time
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import func, or_, select, update

from ..db.models import (
    IC_ACTIVE,
    IC_DRIVER_ACTIVE,
    Driver,
    DriverStatus,
    IntercityStatus,
    IntercityTrip,
    Passenger,
    Transaction,
    utcnow,
)
from ..ui.kit import View, btn, h, inline
from ..ui.messenger import Role
from .geo import Point, format_distance, format_duration, haversine_m
from .places import Place, uz_places
from .pricing import money
from .privacy import mask_contacts
from .telephony import CallInfo, normalize_phone

if TYPE_CHECKING:
    from .taxi import TaxiService

log = logging.getLogger(__name__)

IC_SPEED_KMH = 70.0  # marshrut serveri ishlamasa — shaharlararo o'rtacha tezlik
IC_ROUTE_POINTS = 400  # xaritada chiziq uchun nuqtalar (uzun yo'lda minglab nuqta bo'ladi)
IC_MAX_ACTIVE = 3  # yo'lovchida bir vaqtda (masalan borish va qaytish)
IC_COMBINE_WINDOW = timedelta(hours=3)  # bir mashinada birlashtiriladigan so'rovlarning vaqt farqi
IC_EXPIRE_AFTER = timedelta(hours=1)  # jo'nash vaqtidan keyin haydovchisiz so'rov eskiradi
IC_ACCEPTED_TIMEOUT = timedelta(hours=12)  # qabul qilingan, lekin boshlanmagan safar
IC_NOW_SLACK = timedelta(minutes=10)
PRICE_MIN_FACTOR = 0.8
PRICE_MAX_FACTOR = 3.0
WEEKDAYS = ("Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya")

def _upd(model):
    return update(model).execution_options(synchronize_session=False)


def _iso(dt: datetime | None) -> str | None:
    return dt.replace(tzinfo=UTC).isoformat() if dt else None


def _thin(coords: list[list[float]], limit: int = IC_ROUTE_POINTS) -> list[list[float]]:
    if len(coords) <= limit:
        return coords
    step = (len(coords) - 1) / (limit - 1)
    return [coords[round(i * step)] for i in range(limit)]


def _place_json(p: Place | None) -> dict | None:
    if p is None:
        return None
    return {"id": p.id, "name": p.name, "label": p.label, "region": p.region_id, "lat": p.lat, "lon": p.lon}


def parse_depart(value: object, now: datetime) -> datetime:
    """Ilovadan: ISO vaqt (`2026-12-01T03:00:00.000Z`) yoki "now" → UTC (timezone'siz)."""
    if value in (None, "", "now"):
        return now
    try:
        dt = datetime.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError("Jo'nash vaqti noto'g'ri") from exc
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt


class IntercityMixin:
    _ic_routes: dict[tuple[str, str], tuple[int, int, bool, list[list[float]]]]
    _ic_locks: dict[int, asyncio.Lock]

    # ================================================================== umumiy
    @property
    def ic_places(self: TaxiService):
        return uz_places()

    def ic_commission_percent(self: TaxiService) -> float:
        pct = self.settings.intercity_commission_percent
        return self.settings.commission_percent if pct is None else pct

    def ic_when(self: TaxiService, dt: datetime) -> str:
        """«bugun, 08:00» / «ertaga, 08:00» / «02.12 (Se), 08:00» — Toshkent vaqti bilan."""
        local = dt.replace(tzinfo=UTC).astimezone(self.tz)
        today = datetime.now(self.tz).date()
        days = (local.date() - today).days
        if days == 0:
            day = "bugun"
        elif days == 1:
            day = "ertaga"
        elif days == -1:
            day = "kecha"
        else:
            day = f"{local:%d.%m} ({WEEKDAYS[local.weekday()]})"
        return f"{day}, {local:%H:%M}"

    def ic_route_title(self: TaxiService, t: IntercityTrip) -> str:
        P = self.ic_places
        a, b = P.get(t.from_place), P.get(t.to_place)
        return f"{a.label if a else t.from_place} → {b.label if b else t.to_place}"

    def ic_price(self: TaxiService, distance_m: float, seats: int, whole_car: bool) -> int:
        s = self.settings
        rnd = max(1, s.intercity_price_round)
        km = distance_m / 1000
        if whole_car:
            raw = max(s.intercity_min_car, km * s.intercity_car_per_km)
            return int(math.ceil(raw / rnd) * rnd)
        per_seat = int(math.ceil(max(s.intercity_min_seat, km * s.intercity_seat_per_km) / rnd) * rnd)
        return per_seat * max(1, seats)

    def ic_price_bounds(self: TaxiService, suggested: int) -> tuple[int, int]:
        rnd = max(1, self.settings.intercity_price_round)
        low = int(math.ceil(suggested * PRICE_MIN_FACTOR / rnd) * rnd)
        return low, int(suggested * PRICE_MAX_FACTOR)

    async def ic_route(self: TaxiService, a: Place, b: Place) -> tuple[int, int, bool, list[list[float]]]:
        """Markazlar orasidagi yo'l: (masofa m, vaqt s, aniqmi, chiziq) — keshlanadi."""
        cache = self.__dict__.setdefault("_ic_routes", {})
        key = (a.id, b.id)
        if key in cache:
            return cache[key]
        est, coords = await self.routing.route_geometry(Point(a.lat, a.lon), Point(b.lat, b.lon))
        if est.precise:
            result = (int(est.distance_m), int(est.duration_s), True, _thin(coords))
            if len(cache) > 2000:
                cache.clear()
            cache[key] = result
            return result
        dist = haversine_m(a.lat, a.lon, b.lat, b.lon) * self.settings.intercity_road_factor
        return int(dist), int(dist / (IC_SPEED_KMH / 3.6)), False, [[a.lat, a.lon], [b.lat, b.lon]]

    async def ic_quote(self: TaxiService, from_id: str, to_id: str, seats: int = 1, whole_car: bool = False) -> dict:
        P = self.ic_places
        a, b = P.get(from_id), P.get(to_id)
        if a is None or b is None:
            raise ValueError("Yo'nalishni tanlang")
        if a.id == b.id:
            raise ValueError("Qayerdan va Qayerga bir xil")
        seats = max(1, min(int(seats), self.settings.intercity_seats))
        dist, dur, precise, route = await self.ic_route(a, b)
        price = self.ic_price(dist, seats, whole_car)
        low, high = self.ic_price_bounds(price)
        return {
            "from": _place_json(a), "to": _place_json(b),
            "distance_m": dist, "duration_s": dur, "precise": precise, "route": route,
            "seats": seats, "whole_car": whole_car,
            "price": price, "seat_price": self.ic_price(dist, 1, False), "car_price": self.ic_price(dist, 1, True),
            "min_price": low, "max_price": high,
        }

    def ic_config(self: TaxiService) -> dict:
        s = self.settings
        return {
            "enabled": s.intercity_enabled,
            "seats": s.intercity_seats,
            "max_days": s.intercity_max_days,
            "finish_radius_km": s.intercity_finish_radius_km,
            "price_step": max(1000, s.intercity_price_round * 5),
            "commission_percent": self.ic_commission_percent(),
        }

    def _ic_lock(self: TaxiService, key: int) -> asyncio.Lock:
        locks = self.__dict__.setdefault("_ic_locks", {})
        lock = locks.get(key)
        if lock is None:
            lock = locks[key] = asyncio.Lock()
        return lock

    def _ic_background(self: TaxiService, coro) -> None:
        """Fon vazifasi (havola saqlanadi — tugamasdan yo'qolib ketmaydi)."""
        tasks = self.__dict__.setdefault("_ic_tasks", set())
        task = asyncio.create_task(coro)
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    def _ic_app_url(self: TaxiService, role: Role) -> str | None:
        if not self.webapp_url:
            return None
        return f"{self.webapp_url}/?app={role.value}&view=intercity"

    def _ic_button(self: TaxiService, role: Role, text: str):
        url = self._ic_app_url(role)
        return inline(btn(text, web_app=url, style="success")) if url else None

    async def _ic_notify(self: TaxiService, role: Role, tg_id: int, text: str, button: str | None = None) -> None:
        markup = self._ic_button(role, button) if button else None
        await self.msg.send(role, tg_id, View.plain(text, markup))

    # ================================================================== ko'rinishlar (JSON)
    def _ic_public(self: TaxiService, t: IntercityTrip, driver: Driver | None = None, *, viewer: str = "passenger") -> dict:
        P = self.ic_places
        exact = viewer == "passenger" or t.status in IC_DRIVER_ACTIVE  # aniq nuqta faqat qabul qilgan haydovchiga
        data: dict = {
            "id": t.id,
            "status": t.status,
            "from": _place_json(P.get(t.from_place)),
            "to": _place_json(P.get(t.to_place)),
            "pickup": {"lat": t.pickup_lat, "lon": t.pickup_lon} if exact and t.pickup_lat is not None else None,
            "pickup_text": t.pickup_text,
            "dest_text": t.dest_text,
            "depart_at": _iso(t.depart_at),
            "when": self.ic_when(t.depart_at),
            "seats": t.seats,
            "whole_car": t.whole_car,
            "price": t.price,
            "suggested_price": t.suggested_price,
            "distance_m": t.distance_m,
            "duration_s": t.duration_s,
            "comment": t.comment,
            "rating": t.rating,
            "cancelled_by": t.cancelled_by,
            "created_at": _iso(t.created_at),
            "accepted_at": _iso(t.accepted_at),
            "started_at": _iso(t.started_at),
            "completed_at": _iso(t.completed_at),
            "driver": None,
        }
        if driver is not None and viewer == "passenger":
            fresh = self._driver_location_fresh(driver) and t.status in IC_DRIVER_ACTIVE
            data["driver"] = {
                "car": f"{driver.car_color} {driver.car_model}".strip(),
                "plate": driver.car_plate,
                "rating": driver.rating,
                "lat": driver.lat if fresh else None,
                "lon": driver.lon if fresh else None,
                "heading": driver.loc_heading,
            }
        return data

    # ================================================================== yo'lovchi
    async def ic_passenger_state(self: TaxiService, tg_id: int) -> dict:
        p = await self.get_passenger_by_tg(tg_id)
        state: dict = {"config": self.ic_config(), "trips": [], "history": [], "rate_trip": None}
        if p is None:
            return state
        async with self.db.session() as s:
            active = (
                await s.scalars(
                    select(IntercityTrip)
                    .where(IntercityTrip.passenger_id == p.id, IntercityTrip.status.in_(IC_ACTIVE))
                    .order_by(IntercityTrip.depart_at)
                )
            ).all()
            history = (
                await s.scalars(
                    select(IntercityTrip)
                    .where(IntercityTrip.passenger_id == p.id, IntercityTrip.status.not_in(IC_ACTIVE))
                    .order_by(IntercityTrip.id.desc())
                    .limit(6)
                )
            ).all()
            driver_ids = {t.driver_id for t in [*active, *history] if t.driver_id}
            drivers = {
                d.id: d for d in (await s.scalars(select(Driver).where(Driver.id.in_(driver_ids)))).all()
            } if driver_ids else {}
        state["trips"] = [self._ic_public(t, drivers.get(t.driver_id or 0)) for t in active]
        state["history"] = [self._ic_public(t) for t in history]
        now = utcnow()
        for t in history:
            if (
                t.status == IntercityStatus.COMPLETED
                and t.rating is None
                and t.completed_at
                and now - t.completed_at < timedelta(hours=24)
            ):
                state["rate_trip"] = self._ic_public(t, drivers.get(t.driver_id or 0))
                break
        return state

    async def ic_create(self: TaxiService, tg_id: int, body: dict) -> tuple[IntercityTrip | None, str]:
        s_ = self.settings
        if not s_.intercity_enabled:
            return None, "Shaharlararo xizmat hozircha o'chirilgan"
        p = await self.get_passenger_by_tg(tg_id)
        if p is None or not p.phone:
            return None, "Avval telefon raqamingizni ulashing"
        if p.is_blocked:
            return None, "Hisobingiz cheklangan. Operatorga murojaat qiling"
        P = self.ic_places
        a, b = P.get(str(body.get("from") or "")), P.get(str(body.get("to") or ""))
        if a is None or b is None:
            return None, "Qayerdan va Qayerga — tuman yoki shaharni tanlang"
        if a.id == b.id:
            return None, "Qayerdan va Qayerga bir xil bo'lmasligi kerak"
        whole_car = bool(body.get("whole_car"))
        try:
            seats = int(body.get("seats") or 1)
        except (TypeError, ValueError):
            return None, "O'rinlar soni noto'g'ri"
        if whole_car:
            seats = max(1, min(seats, s_.intercity_seats))
        elif not 1 <= seats <= s_.intercity_seats:
            return None, f"O'rinlar soni 1 dan {s_.intercity_seats} gacha"
        now = utcnow()
        depart = parse_depart(body.get("depart_at"), now)
        if depart < now - IC_NOW_SLACK:
            return None, "Jo'nash vaqti o'tib ketgan — boshqa vaqtni tanlang"
        if depart > now + timedelta(days=s_.intercity_max_days):
            return None, f"Ko'pi bilan {s_.intercity_max_days} kun oldin buyurtma berish mumkin"
        depart = max(depart, now)
        dist, dur, _precise, _route = await self.ic_route(a, b)
        suggested = self.ic_price(dist, seats, whole_car)
        low, high = self.ic_price_bounds(suggested)
        try:
            price = int(body.get("price") or suggested)
        except (TypeError, ValueError):
            return None, "Narx noto'g'ri"
        if not low <= price <= high:
            return None, f"Narx {money(low, s_.currency)} dan {money(high, s_.currency)} gacha bo'lishi mumkin"
        pickup = body.get("pickup") if isinstance(body.get("pickup"), dict) else None
        plat = plon = None
        if pickup and pickup.get("lat") is not None and pickup.get("lon") is not None:
            plat, plon = float(pickup["lat"]), float(pickup["lon"])
            if not (-90 <= plat <= 90 and -180 <= plon <= 180):
                plat = plon = None

        def text(key: str, limit: int) -> str | None:
            value = mask_contacts(str(body.get(key) or "").strip()[:limit])[0]
            return value or None

        async with self._passenger_lock(tg_id):
            async with self.db.session() as s:
                count = await s.scalar(
                    select(func.count(IntercityTrip.id)).where(
                        IntercityTrip.passenger_id == p.id, IntercityTrip.status.in_(IC_ACTIVE)
                    )
                )
                if (count or 0) >= IC_MAX_ACTIVE:
                    return None, f"Bir vaqtda ko'pi bilan {IC_MAX_ACTIVE} ta shaharlararo buyurtma"
                trip = IntercityTrip(
                    passenger_id=p.id,
                    from_place=a.id, to_place=b.id, from_region=a.region_id, to_region=b.region_id,
                    pickup_lat=plat, pickup_lon=plon,
                    pickup_text=text("pickup_text", 160), dest_text=text("dest_text", 160),
                    depart_at=depart, seats=seats, whole_car=whole_car,
                    price=price, suggested_price=suggested, distance_m=dist, duration_s=dur,
                    comment=text("comment", 300),
                )
                s.add(trip)
                await s.flush()
                trip_id = trip.id
        trip = await self.ic_get(trip_id)
        assert trip is not None
        self._ic_background(self._ic_alert_drivers(trip))  # fon: haydovchilarga xabar
        return trip, ""

    async def ic_get(self: TaxiService, trip_id: int) -> IntercityTrip | None:
        async with self.db.session() as s:
            return await s.get(IntercityTrip, trip_id)

    async def _ic_alert_drivers(self: TaxiService, t: IntercityTrip) -> None:
        """Shu hududni tanlagan (bo'sh o'rni bor) haydovchilarga: «🛣 Yangi so'rov»."""
        try:
            async with self.db.session() as s:
                drivers = (
                    await s.scalars(
                        select(Driver)
                        .where(
                            Driver.status == DriverStatus.APPROVED,
                            Driver.ic_region.in_([t.from_region, t.to_region]),
                            Driver.balance >= self.settings.min_driver_balance,
                        )
                        .order_by(Driver.rating.desc())
                        .limit(self.settings.intercity_alert_limit)
                    )
                ).all()
            if not drivers:
                return
            seats = "butun mashina" if t.whole_car else f"{t.seats} o'rin"
            text = (
                "🛣 <b>Yangi shaharlararo so'rov</b>\n"
                f"{h(self.ic_route_title(t))}\n"
                f"🕒 {h(self.ic_when(t.depart_at))} · 👥 {seats} · 💰 <b>{h(money(t.price, self.settings.currency))}</b>"
            )
            for d in drivers:
                await self._ic_notify(Role.DRIVER, d.tg_id, text, "🛣 So'rovlarni ko'rish")
        except Exception:  # fon vazifasi: xato buyurtmani buzmasin
            log.exception("Shaharlararo xabarnoma xatosi")

    async def _ic_passenger_trip(self: TaxiService, tg_id: int, trip_id: int) -> tuple[IntercityTrip, Passenger] | None:
        async with self.db.session() as s:
            p = await s.scalar(select(Passenger).where(Passenger.tg_id == tg_id))
            t = await s.get(IntercityTrip, trip_id)
        if p is None or t is None or t.passenger_id != p.id:
            return None
        return t, p

    async def ic_passenger_cancel(self: TaxiService, tg_id: int, trip_id: int) -> str:
        """Natija: ok | too_late | not_found. Yo'lga chiqilgandan keyin bekor qilib bo'lmaydi."""
        pair = await self._ic_passenger_trip(tg_id, trip_id)
        if pair is None:
            return "not_found"
        t, _p = pair
        if t.status == IntercityStatus.IN_PROGRESS:
            return "too_late"
        async with self._ic_lock(trip_id), self.db.session() as s:
            res = await s.execute(
                _upd(IntercityTrip)
                .where(
                    IntercityTrip.id == trip_id,
                    IntercityTrip.status.in_([IntercityStatus.OPEN, IntercityStatus.ACCEPTED]),
                )
                .values(status=IntercityStatus.CANCELLED, cancelled_by="passenger", cancelled_at=utcnow())
            )
            if res.rowcount != 1:
                return "not_found"
            driver = await s.get(Driver, t.driver_id) if t.driver_id else None
        if driver is not None:
            await self._ic_notify(
                Role.DRIVER, driver.tg_id,
                f"❌ <b>Yo'lovchi shaharlararo safarni bekor qildi</b> (#{t.id})\n{h(self.ic_route_title(t))}\n"
                f"🕒 {h(self.ic_when(t.depart_at))}",
                "🛣 Boshqa so'rovlar",
            )
        return "ok"

    async def ic_rate(self: TaxiService, tg_id: int, trip_id: int, stars: int) -> bool:
        from .matching import bayesian_rating

        stars = max(1, min(5, int(stars)))
        pair = await self._ic_passenger_trip(tg_id, trip_id)
        if pair is None:
            return False
        async with self.db.session() as s:
            res = await s.execute(
                _upd(IntercityTrip)
                .where(
                    IntercityTrip.id == trip_id,
                    IntercityTrip.status == IntercityStatus.COMPLETED,
                    IntercityTrip.rating.is_(None),
                )
                .values(rating=stars)
            )
            if res.rowcount != 1:
                return False
            t = await s.get(IntercityTrip, trip_id, populate_existing=True)
            await s.execute(
                _upd(Driver)
                .where(Driver.id == t.driver_id)
                .values(rating_sum=Driver.rating_sum + stars, rating_count=Driver.rating_count + 1)
            )
            d = await s.get(Driver, t.driver_id, populate_existing=True)
            d.rating = bayesian_rating(
                d.rating_sum, d.rating_count, self.settings.rating_prior, self.settings.rating_prior_weight
            )
        return True

    # ================================================================== haydovchi
    async def ic_driver_state(self: TaxiService, tg_id: int, region: str | None = None) -> dict:
        d = await self.get_driver_by_tg(tg_id)
        state: dict = {"config": self.ic_config(), "region": None, "trips": [], "requests": [], "seats_left": 0}
        if d is None:
            return state
        state["region"] = d.ic_region
        now = utcnow()
        async with self.db.session() as s:
            mine = (
                await s.scalars(
                    select(IntercityTrip)
                    .where(IntercityTrip.driver_id == d.id, IntercityTrip.status.in_(IC_DRIVER_ACTIVE))
                    .order_by(IntercityTrip.depart_at)
                )
            ).all()
            q = (
                select(IntercityTrip)
                .where(
                    IntercityTrip.status == IntercityStatus.OPEN,
                    IntercityTrip.depart_at >= now - IC_EXPIRE_AFTER,
                )
                .order_by(IntercityTrip.depart_at)
                .limit(80)
            )
            region = region if region and self.ic_places.region(region) else None
            if region:
                q = q.where(or_(IntercityTrip.from_region == region, IntercityTrip.to_region == region))
            requests = (await s.scalars(q)).all()
        used = sum(t.seats for t in mine)
        full = any(t.whole_car for t in mine)
        state["seats_left"] = 0 if full else max(0, self.settings.intercity_seats - used)
        state["trips"] = [self._ic_driver_view(t, d) for t in mine]
        state["requests"] = [
            {**self._ic_public(t, viewer="driver"), "fits": self._ic_fits(mine, t) is None} for t in requests
        ]
        return state

    def _ic_driver_view(self: TaxiService, t: IntercityTrip, d: Driver) -> dict:
        data = self._ic_public(t, viewer="driver")
        to = self.ic_places.get(t.to_place)
        if to is not None and self._driver_location_fresh(d):
            data["to_gap_m"] = int(haversine_m(d.lat, d.lon, to.lat, to.lon))  # type: ignore[arg-type]
        data["finish_radius_m"] = int(self.settings.intercity_finish_radius_km * 1000)
        return data

    def _ic_fits(self: TaxiService, mine: list[IntercityTrip], t: IntercityTrip) -> str | None:
        """Haydovchi yana shu so'rovni ola oladimi: None — ha, aks holda sabab."""
        if not mine:
            return None if t.seats <= self.settings.intercity_seats else "full"
        if t.whole_car or any(m.whole_car for m in mine):
            return "full"
        if any(m.from_region != t.from_region or m.to_region != t.to_region for m in mine):
            return "direction"
        if any(abs(m.depart_at - t.depart_at) > IC_COMBINE_WINDOW for m in mine):
            return "time"
        if sum(m.seats for m in mine) + t.seats > self.settings.intercity_seats:
            return "full"
        return None

    async def ic_set_region(self: TaxiService, tg_id: int, region: str | None) -> bool:
        """«🔔 Xabarlar»: shu hududdan / shu hududga yangi so'rov chiqsa botda xabar keladi."""
        if region and self.ic_places.region(region) is None:
            raise ValueError("Hudud topilmadi")
        async with self.db.session() as s:
            res = await s.execute(_upd(Driver).where(Driver.tg_id == tg_id).values(ic_region=region or None))
        return res.rowcount == 1

    async def _ic_driver_trip(self: TaxiService, tg_id: int, trip_id: int) -> tuple[IntercityTrip, Driver, Passenger] | None:
        async with self.db.session() as s:
            d = await s.scalar(select(Driver).where(Driver.tg_id == tg_id))
            t = await s.get(IntercityTrip, trip_id)
            if d is None or t is None or t.driver_id != d.id:
                return None
            p = await s.get(Passenger, t.passenger_id)
        return t, d, p  # type: ignore[return-value]

    async def ic_accept(self: TaxiService, tg_id: int, trip_id: int) -> str:
        """Natija: ok | taken | full | direction | time | low_balance | not_driver | own."""
        d = await self.get_driver_by_tg(tg_id)
        if d is None or d.status != DriverStatus.APPROVED:
            return "not_driver"
        if d.balance < self.settings.min_driver_balance:
            return "low_balance"
        async with self._ic_lock(-d.id):  # bir haydovchining parallel bosishlari (o'rinlar soni oshib ketmasin)
            async with self.db.session() as s:
                t = await s.get(IntercityTrip, trip_id)
                if t is None or t.status != IntercityStatus.OPEN:
                    return "taken"
                p = await s.get(Passenger, t.passenger_id)
                if p is not None and p.tg_id == tg_id:
                    return "own"
                mine = (
                    await s.scalars(
                        select(IntercityTrip).where(
                            IntercityTrip.driver_id == d.id, IntercityTrip.status.in_(IC_DRIVER_ACTIVE)
                        )
                    )
                ).all()
                reason = self._ic_fits(list(mine), t)
                if reason:
                    return reason
                res = await s.execute(
                    _upd(IntercityTrip)
                    .where(IntercityTrip.id == trip_id, IntercityTrip.status == IntercityStatus.OPEN)
                    .values(status=IntercityStatus.ACCEPTED, driver_id=d.id, accepted_at=utcnow())
                )
                if res.rowcount != 1:
                    return "taken"
        if p is not None:
            car = f"{d.car_color} {d.car_model}".strip()
            await self._ic_notify(
                Role.PASSENGER, p.tg_id,
                "✅ <b>Shaharlararo: haydovchi topildi!</b>\n"
                f"🛣 {h(self.ic_route_title(t))}\n"
                f"🕒 Jo'nash: <b>{h(self.ic_when(t.depart_at))}</b>\n"
                f"🚗 {h(car)} · <b>{h(d.car_plate)}</b> · ⭐ {d.rating:.2f}\n"
                f"💰 {h(money(t.price, self.settings.currency))}\n\n"
                "📞 Aloqa — ilovada (raqamlar yashirin). Shu yerga yozgan xabaringiz haydovchiga yetkaziladi.",
                "🛣 Safarni ochish",
            )
        return "ok"

    async def ic_driver_cancel(self: TaxiService, tg_id: int, trip_id: int) -> str:
        """Haydovchi voz kechadi (yo'lga chiqishdan oldin) — so'rov yana ro'yxatga qaytadi."""
        trio = await self._ic_driver_trip(tg_id, trip_id)
        if trio is None:
            return "not_found"
        t, d, p = trio
        if t.status == IntercityStatus.IN_PROGRESS:
            return "too_late"
        async with self._ic_lock(trip_id), self.db.session() as s:
            res = await s.execute(
                _upd(IntercityTrip)
                .where(IntercityTrip.id == trip_id, IntercityTrip.status == IntercityStatus.ACCEPTED,
                       IntercityTrip.driver_id == d.id)
                .values(status=IntercityStatus.OPEN, driver_id=None, accepted_at=None,
                        call_code_p=None, call_code_d=None)
            )
            if res.rowcount != 1:
                return "not_found"
            await s.execute(_upd(Driver).where(Driver.id == d.id).values(cancel_count=Driver.cancel_count + 1))
        await self._ic_notify(
            Role.PASSENGER, p.tg_id,
            f"⚠️ <b>Haydovchi safardan voz kechdi</b> (#{t.id}).\n{h(self.ic_route_title(t))}\n\n"
            "So'rovingiz yana haydovchilarga ko'rsatilmoqda — yangi haydovchi topilsa xabar beramiz.",
            "🛣 Safarni ochish",
        )
        t = await self.ic_get(trip_id)
        if t is not None:
            self._ic_background(self._ic_alert_drivers(t))
        return "ok"

    async def ic_start(self: TaxiService, tg_id: int, trip_id: int) -> str:
        """«🚀 Yo'lga chiqdik» — yo'lovchi mashinada. Natija: ok | busy_city | not_found."""
        trio = await self._ic_driver_trip(tg_id, trip_id)
        if trio is None:
            return "not_found"
        t, d, p = trio
        if t.status != IntercityStatus.ACCEPTED:
            return "not_found"
        if d.current_order_id is not None:
            return "busy_city"
        async with self.db.session() as s:
            res = await s.execute(
                _upd(IntercityTrip)
                .where(IntercityTrip.id == trip_id, IntercityTrip.status == IntercityStatus.ACCEPTED)
                .values(status=IntercityStatus.IN_PROGRESS, started_at=utcnow())
            )
            if res.rowcount != 1:
                return "not_found"
        if d.is_online:  # shaharlararo yo'lda — shahar buyurtmalari kelmasin
            await self.driver_offline(tg_id)
        await self._ic_notify(
            Role.PASSENGER, p.tg_id,
            f"🚀 <b>Yo'lga chiqdingiz!</b> (#{t.id})\n{h(self.ic_route_title(t))}\n"
            f"📏 ~{h(format_distance(t.distance_m or 0))} · ⏱ ~{h(format_duration(t.duration_s or 0))}\n"
            "Oq yo'l! 🙂",
        )
        return "ok"

    def ic_finish_gap_m(self: TaxiService, t: IntercityTrip, d: Driver) -> float | None:
        to = self.ic_places.get(t.to_place)
        if to is None or not self._driver_location_fresh(d):
            return None
        return haversine_m(d.lat, d.lon, to.lat, to.lon)  # type: ignore[arg-type]

    async def ic_finish(self: TaxiService, tg_id: int, trip_id: int) -> str:
        """«🏁 Yetib keldik» — faqat manzil hududida. Natija: ok | far | no_location | not_found."""
        trio = await self._ic_driver_trip(tg_id, trip_id)
        if trio is None:
            return "not_found"
        t, d, p = trio
        if t.status != IntercityStatus.IN_PROGRESS:
            return "not_found"
        gap = self.ic_finish_gap_m(t, d)
        if gap is None:
            return "no_location"
        if gap > self.settings.intercity_finish_radius_km * 1000:
            return "far"
        return "ok" if await self._ic_complete(t, d, p) else "not_found"

    async def ic_finish_message(self: TaxiService, tg_id: int, trip_id: int, result: str) -> str:
        if result == "ok":
            t = await self.ic_get(trip_id)
            fee = money(t.commission, self.settings.currency) if t else "—"
            return f"✅ Safar yakunlandi. Yo'lovchidan {money(t.price if t else 0, self.settings.currency)} oling. Xizmat haqi: {fee}"
        if result == "no_location":
            return "📍 Joylashuvingiz aniqlanmadi — ilovada joylashuvga ruxsat bering va biroz kuting"
        if result == "far":
            trio = await self._ic_driver_trip(tg_id, trip_id)
            gap = self.ic_finish_gap_m(trio[0], trio[1]) if trio else None
            left = f" (yana ~{format_distance(gap - self.settings.intercity_finish_radius_km * 1000)})" if gap else ""
            return f"🏁 Safarni faqat manzil hududiga yetib kelganda yakunlash mumkin{left}"
        return "Holat o'zgargan"

    async def _ic_complete(self: TaxiService, t: IntercityTrip, d: Driver, p: Passenger) -> bool:
        commission = int(round(t.price * self.ic_commission_percent() / 100))
        async with self._ic_lock(t.id), self.db.session() as s:
            res = await s.execute(
                _upd(IntercityTrip)
                .where(IntercityTrip.id == t.id, IntercityTrip.status == IntercityStatus.IN_PROGRESS)
                .values(status=IntercityStatus.COMPLETED, completed_at=utcnow(), commission=commission)
            )
            if res.rowcount != 1:
                return False
            await s.execute(
                _upd(Driver)
                .where(Driver.id == d.id)
                .values(balance=Driver.balance - commission, trips_count=Driver.trips_count + 1)
            )
            balance = await s.scalar(select(Driver.balance).where(Driver.id == d.id))
            s.add(
                Transaction(
                    driver_id=d.id, amount=-commission, balance_after=balance, kind="commission",
                    note=f"Shaharlararo #{t.id}: {self.ic_commission_percent():g}% xizmat haqi",
                )
            )
            await s.execute(_upd(Passenger).where(Passenger.id == p.id).values(trips_count=Passenger.trips_count + 1))
        await self._ic_notify(
            Role.PASSENGER, p.tg_id,
            f"🏁 <b>Manzilga yetib keldingiz!</b> (#{t.id})\n{h(self.ic_route_title(t))}\n"
            f"💰 To'lov: <b>{h(money(t.price, self.settings.currency))}</b> (haydovchiga naqd)\n\n"
            "⭐ Haydovchini baholang — ilovada.",
            "⭐ Baholash",
        )
        if (balance or 0) < self.settings.min_driver_balance:
            await self.msg.send(
                Role.DRIVER, d.tg_id,
                View.plain("⚠️ <b>Balansingiz yetarli emas.</b> Yangi buyurtmalar uchun balansni to'ldiring: 💰 Balans."),
            )
        return True

    # ================================================================== aloqa (raqamlar yashirin)
    async def ic_request_call(self: TaxiService, tg_id: int, trip_id: int, side: Role) -> CallInfo:
        async with self.db.session() as s:
            t = await s.get(IntercityTrip, trip_id)
            p = await s.get(Passenger, t.passenger_id) if t else None
            d = await s.get(Driver, t.driver_id) if t and t.driver_id else None
        if t is None or p is None or d is None or t.status not in IC_DRIVER_ACTIVE:
            return CallInfo(False, "❌ Safar faol emas.")
        if (side == Role.DRIVER and d.tg_id != tg_id) or (side == Role.PASSENGER and p.tg_id != tg_id):
            return CallInfo(False, "❌ Safar topilmadi.")
        other = "yo'lovchi" if side == Role.DRIVER else "haydovchi"
        provider = self.settings.call_provider
        if provider in ("zadarma", "webhook") and p.phone and d.phone:
            key = (-trip_id, side.value)  # shahar buyurtmalari bilan to'qnashmasin
            now = time.monotonic()
            if now - self._call_at.get(key, 0.0) >= self.settings.call_cooldown_sec:
                self._call_at[key] = now
                first, second = (d.phone, p.phone) if side == Role.DRIVER else (p.phone, d.phone)
                result = await self.telephony.connect(first, second, trip_id, kind="intercity")
                if result.ok:
                    return CallInfo(
                        True,
                        f"📞 Hozir kompaniya raqamidan sizga qo'ng'iroq keladi — javob bering, so'ng {other} bilan "
                        "ulanasiz. Ikkala tomonning raqami ham yashirin.",
                        mode="callback",
                    )
        if provider == "none" or not self.settings.company_phone:
            return CallInfo(False, "💬 Qo'ng'iroq hozircha yo'q. Ilovadan xabar yozing — yetkaziladi.")
        codes = await self._ic_call_codes(trip_id)
        code = codes[0] if side == Role.PASSENGER else codes[1]
        phone = normalize_phone(self.settings.company_phone) or self.settings.company_phone
        if provider == "operator":
            who = "Haydovchi" if side == Role.DRIVER else "Yo'lovchi"
            await self.msg.notify_admins(
                View.plain(
                    f"📞 <b>Aloqa so'rovi — shaharlararo #{trip_id}</b>\n{who} {other} bilan bog'lanmoqchi, "
                    f"kod: <b>{code}</b>. Raqamlar: admin panel → Shaharlararo."
                )
            )
        return CallInfo(
            True,
            f"📞 Kompaniya raqami: {phone}, kod: {code}. Qo'ng'iroq qiling va kodni kiriting — sizni {other} bilan "
            "ulaymiz. Ikkala tomonning raqami ham yashirin.",
            mode="masked", phone=phone, code=code, other=other,
        )

    async def _ic_call_codes(self: TaxiService, trip_id: int) -> tuple[str, str]:
        t = await self.ic_get(trip_id)
        assert t is not None
        if t.call_code_p and t.call_code_d:
            return t.call_code_p, t.call_code_d
        async with self.db.session() as s:
            codes = self.new_call_codes(await self.used_call_codes(s))
            res = await s.execute(
                _upd(IntercityTrip)
                .where(IntercityTrip.id == trip_id, IntercityTrip.call_code_p.is_(None))
                .values(call_code_p=codes[0], call_code_d=codes[1])
            )
        if res.rowcount != 1:
            t = await self.ic_get(trip_id)
            return t.call_code_p, t.call_code_d  # type: ignore[union-attr,return-value]
        return codes

    async def ic_pbx_route(self: TaxiService, s, code: str, caller_n: str | None) -> dict | None:
        """ATS uchun: kod (yoki qo'ng'iroq qilgan raqam) bo'yicha shaharlararo safar."""
        t = None
        to_driver = True
        if code:
            t = await s.scalar(
                select(IntercityTrip).where(IntercityTrip.status.in_(IC_DRIVER_ACTIVE), IntercityTrip.call_code_p == code)
            )
            if t is None:
                t = await s.scalar(
                    select(IntercityTrip).where(
                        IntercityTrip.status.in_(IC_DRIVER_ACTIVE), IntercityTrip.call_code_d == code
                    )
                )
                to_driver = False
        if t is None and caller_n:
            p = await s.scalar(select(Passenger).where(Passenger.phone == caller_n))
            if p is not None:
                t = await s.scalar(
                    select(IntercityTrip)
                    .where(IntercityTrip.passenger_id == p.id, IntercityTrip.status.in_(IC_DRIVER_ACTIVE))
                    .order_by(IntercityTrip.depart_at)
                )
                to_driver = True
            if t is None:
                d = await s.scalar(select(Driver).where(Driver.phone == caller_n))
                if d is not None:
                    mine = (
                        await s.scalars(
                            select(IntercityTrip).where(
                                IntercityTrip.driver_id == d.id, IntercityTrip.status.in_(IC_DRIVER_ACTIVE)
                            )
                        )
                    ).all()
                    if len(mine) == 1:  # bir nechta yo'lovchi bo'lsa — faqat kod bilan
                        t, to_driver = mine[0], False
        if t is None or t.driver_id is None:
            return None
        if to_driver:
            target = await s.scalar(select(Driver.phone).where(Driver.id == t.driver_id))
        else:
            target = await s.scalar(select(Passenger.phone).where(Passenger.id == t.passenger_id))
        if not target:
            return None
        return {"to": target, "intercity_id": t.id, "side": "driver" if to_driver else "passenger"}

    # ================================================================== xabarlar (bot orqali, anonim)
    async def ic_message(self: TaxiService, tg_id: int, trip_id: int, side: Role, text: str) -> bool:
        async with self.db.session() as s:
            t = await s.get(IntercityTrip, trip_id)
            p = await s.get(Passenger, t.passenger_id) if t else None
            d = await s.get(Driver, t.driver_id) if t and t.driver_id else None
        if t is None or p is None or d is None or t.status not in IC_DRIVER_ACTIVE:
            return False
        if (side == Role.DRIVER and d.tg_id != tg_id) or (side == Role.PASSENGER and p.tg_id != tg_id):
            return False
        safe, _ = mask_contacts(text.strip()[:1000])
        if not safe:
            return False
        if side == Role.DRIVER:
            target_role, target, prefix = Role.PASSENGER, p.tg_id, "🚕 Haydovchi"
        else:
            target_role, target, prefix = Role.DRIVER, d.tg_id, "🙋 Yo'lovchi"
        sent = await self.msg.send(
            target_role, target, View.plain(f"💬 <b>{prefix}</b> (🛣 #{t.id}):\n{h(safe)}")
        )
        return sent is not None

    async def ic_relay_text(self: TaxiService, role: Role, tg_id: int, text: str) -> bool:
        """Botga yozilgan xabar: shahar ichidagi safar bo'lmasa — shaharlararo suhbatdoshga (bittasi bo'lsa)."""
        async with self.db.session() as s:
            if role == Role.DRIVER:
                d = await s.scalar(select(Driver).where(Driver.tg_id == tg_id))
                trips = (
                    await s.scalars(
                        select(IntercityTrip).where(
                            IntercityTrip.driver_id == d.id, IntercityTrip.status.in_(IC_DRIVER_ACTIVE)
                        )
                    )
                ).all() if d else []
                if len(trips) != 1:
                    return False
            else:
                p = await s.scalar(select(Passenger).where(Passenger.tg_id == tg_id))
                trips = (
                    await s.scalars(
                        select(IntercityTrip)
                        .where(IntercityTrip.passenger_id == p.id, IntercityTrip.status.in_(IC_DRIVER_ACTIVE))
                        .order_by(IntercityTrip.status.desc(), IntercityTrip.depart_at)
                    )
                ).all() if p else []
                if not trips:
                    return False
        return await self.ic_message(tg_id, trips[0].id, role, text)

    async def ic_driver_busy(self: TaxiService, driver_id: int) -> bool:
        """Haydovchi shaharlararo yo'ldami (shahar ichidagi liniyaga chiqmaydi)."""
        async with self.db.session() as s:
            n = await s.scalar(
                select(func.count(IntercityTrip.id)).where(
                    IntercityTrip.driver_id == driver_id, IntercityTrip.status == IntercityStatus.IN_PROGRESS
                )
            )
        return bool(n)

    # ================================================================== bot menyusi
    async def ic_bot_card(self: TaxiService, role: Role, tg_id: int) -> View:
        """«🛣 Shaharlararo» tugmasi: qisqa ma'lumot, faol safarlar va ilovani ochish tugmasi."""
        cur = self.settings.currency
        lines = ["🛣 <b>Shaharlararo taksi</b>"]
        if not self.settings.intercity_enabled:
            return View.plain("🛣 Shaharlararo xizmat hozircha o'chirilgan.")
        if role == Role.PASSENGER:
            state = await self.ic_passenger_state(tg_id)
            lines.append(
                "12 viloyat, Qoraqalpog'iston va Toshkent shahri — barcha tuman va shaharlar o'rtasida.\n\n"
                "1️⃣ <b>Qayerdan → Qayerga</b> (viloyat, tuman yoki shahar)\n"
                "2️⃣ Jo'nash vaqti, o'rinlar soni yoki butun mashina\n"
                "3️⃣ Narxni ko'ring (xohlasangiz o'zgartiring) — haydovchilar taklifingizni ko'radi\n\n"
                "🔒 Raqamingiz haydovchiga ko'rinmaydi."
            )
            trips = state["trips"]
            button = "🛣 Shaharlararo buyurtma"
        else:
            state = await self.ic_driver_state(tg_id)
            d = await self.get_driver_by_tg(tg_id)
            if d is None or d.status != DriverStatus.APPROVED:
                return View.plain("🛣 Shaharlararo so'rovlar faqat tasdiqlangan haydovchilarga ko'rinadi.")
            region = self.ic_places.region(state["region"])
            lines.append(
                f"Ochiq so'rovlar: <b>{len(state['requests'])}</b> ta · bo'sh o'rin: <b>{state['seats_left']}</b>\n"
                + (f"🔔 Xabarlar: <b>{h(region.name)}</b>" if region else "🔔 Xabar olish uchun ilovada hududingizni tanlang")
                + f"\nXizmat haqi: {self.ic_commission_percent():g}% (safar yakunida balansdan)."
            )
            trips = state["trips"]
            button = "🛣 So'rovlar va safarlarim"
        status = {"open": "🔎 haydovchi kutilmoqda", "accepted": "✅ haydovchi bor", "in_progress": "🚀 yo'lda"}
        if trips:
            lines.append("\n<b>Safarlaringiz:</b>")
            for t in trips:
                lines.append(
                    f"• #{t['id']} {h(t['from']['label'])} → {h(t['to']['label'])}\n"
                    f"   🕒 {h(t['when'])} · {status.get(t['status'], t['status'])} · {h(money(t['price'], cur))}"
                )
        url = self._ic_app_url(role)
        if url is None:
            lines.append("\n⏳ Ilova hozircha ishga tushmagan — birozdan so'ng qayta bosing.")
            return View.plain("\n".join(lines))
        return View.plain("\n".join(lines), inline(btn(button, web_app=url, style="success")))

    # ================================================================== xizmat (har 30 s)
    async def ic_maintenance(self: TaxiService) -> None:
        now = utcnow()
        async with self.db.session() as s:
            expired = (
                await s.scalars(
                    select(IntercityTrip).where(
                        IntercityTrip.status == IntercityStatus.OPEN, IntercityTrip.depart_at < now - IC_EXPIRE_AFTER
                    )
                )
            ).all()
            stale = (
                await s.scalars(
                    select(IntercityTrip).where(
                        IntercityTrip.status == IntercityStatus.ACCEPTED,
                        IntercityTrip.depart_at < now - IC_ACCEPTED_TIMEOUT,
                    )
                )
            ).all()
        for t in expired:
            async with self.db.session() as s:
                res = await s.execute(
                    _upd(IntercityTrip)
                    .where(IntercityTrip.id == t.id, IntercityTrip.status == IntercityStatus.OPEN)
                    .values(status=IntercityStatus.EXPIRED, cancelled_at=now, cancelled_by="system")
                )
                p = await s.get(Passenger, t.passenger_id) if res.rowcount == 1 else None
            if p is not None:
                await self._ic_notify(
                    Role.PASSENGER, p.tg_id,
                    f"😔 <b>Shaharlararo: haydovchi topilmadi</b> (#{t.id})\n{h(self.ic_route_title(t))}\n"
                    "Boshqa vaqt yoki narx bilan qayta buyurtma bering.",
                    "🛣 Qayta buyurtma",
                )
        for t in stale:
            async with self.db.session() as s:
                await s.execute(
                    _upd(IntercityTrip)
                    .where(IntercityTrip.id == t.id, IntercityTrip.status == IntercityStatus.ACCEPTED)
                    .values(status=IntercityStatus.CANCELLED, cancelled_at=now, cancelled_by="system",
                            cancel_reason="not_started")
                )

    # ================================================================== admin
    async def admin_intercity(self: TaxiService, scope: str = "active", limit: int = 200) -> list[dict]:
        async with self.db.session() as s:
            q = select(IntercityTrip).order_by(IntercityTrip.id.desc()).limit(min(max(limit, 1), 1000))
            if scope == "active":
                q = q.where(IntercityTrip.status.in_(IC_ACTIVE))
            trips = (await s.scalars(q)).all()
            pids = {t.passenger_id for t in trips}
            dids = {t.driver_id for t in trips if t.driver_id}
            passengers = {p.id: p for p in (await s.scalars(select(Passenger).where(Passenger.id.in_(pids)))).all()}
            drivers = {d.id: d for d in (await s.scalars(select(Driver).where(Driver.id.in_(dids)))).all()}
        out = []
        for t in trips:
            p, d = passengers.get(t.passenger_id), drivers.get(t.driver_id or 0)
            row = self._ic_public(t, viewer="admin")
            row["pickup"] = {"lat": t.pickup_lat, "lon": t.pickup_lon} if t.pickup_lat is not None else None
            row["route_title"] = self.ic_route_title(t)
            row["commission"] = t.commission
            row["passenger"] = {"id": p.id, "name": p.first_name, "phone": p.phone} if p else None
            row["driver"] = (
                {"id": d.id, "name": d.full_name, "phone": d.phone, "plate": d.car_plate} if d else None
            )
            row["call_codes"] = [t.call_code_p, t.call_code_d] if t.call_code_p else None
            out.append(row)
        return out

    async def admin_ic_cancel(self: TaxiService, trip_id: int) -> bool:
        """Operator safarni bekor qiladi (xizmat haqi yechilmaydi), ikkala tomonga xabar."""
        async with self._ic_lock(trip_id), self.db.session() as s:
            t = await s.get(IntercityTrip, trip_id)
            if t is None or t.status not in IC_ACTIVE:
                return False
            res = await s.execute(
                _upd(IntercityTrip)
                .where(IntercityTrip.id == trip_id, IntercityTrip.status.in_(IC_ACTIVE))
                .values(status=IntercityStatus.CANCELLED, cancelled_by="admin", cancelled_at=utcnow())
            )
            if res.rowcount != 1:
                return False
            p = await s.get(Passenger, t.passenger_id)
            d = await s.get(Driver, t.driver_id) if t.driver_id else None
        text = f"❌ <b>Shaharlararo safar #{t.id} operator tomonidan bekor qilindi.</b>\n{h(self.ic_route_title(t))}"
        if p is not None:
            await self._ic_notify(Role.PASSENGER, p.tg_id, text)
        if d is not None:
            await self._ic_notify(Role.DRIVER, d.tg_id, text)
        return True


__all__ = ["IntercityMixin", "parse_depart"]
