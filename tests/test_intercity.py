"""🛣 Shaharlararo: hududlar ma'lumoti, narx, to'liq oqim (ilova API), o'rinlar, bekor qilish, maxfiylik."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from taxi_bot.db.models import Driver, IntercityStatus, IntercityTrip
from taxi_bot.services.geo import haversine_m
from taxi_bot.services.places import normalize, uz_places
from taxi_bot.ui.messenger import Role

from .test_flow import add_driver, add_passenger
from .test_miniapp import D_TOKEN, DRIVER, P_TOKEN, PASSENGER, TWO_BOTS, AppClient, start

ASAKA, TASHKENT, CHILONZOR = "andijon/asaka", "toshkent-sh/toshkent-sh", "toshkent-sh/chilonzor"
SAMARQAND = "samarqand/samarqand-sh"


def soon(hours: float = 3) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


# ---------------------------------------------------------------------------- hududlar
def test_places_cover_all_regions_districts_and_cities():
    P = uz_places()
    names = {r.name for r in P.regions}
    assert len(P.regions) == 14 and len(P) == 210
    assert sum(r.name.endswith("viloyati") for r in P.regions) == 12  # 12 ta viloyat
    assert {"Qoraqalpog'iston Respublikasi", "Toshkent shahri"} <= names
    for r in P.regions:
        assert P.get(r.capital) is not None and P.get(r.capital).region_id == r.id
        assert len({p.id for p in r.places}) == len(r.places) >= 11  # Navoiy: 8 tuman + 3 shahar
        for p in r.places:
            assert p.kind in ("tuman", "shahar") and p.id.startswith(r.id + "/")
            assert 37.1 < p.lat < 45.6 and 55.9 < p.lon < 73.2, p  # O'zbekiston hududida
    # Har bir viloyat markazi o'z viloyatidagi joylarga yaqin (koordinatalar adashib ketmagan)
    for r in P.regions:
        cap = P.get(r.capital)
        assert max(haversine_m(cap.lat, cap.lon, p.lat, p.lon) for p in r.places) < 420_000, r.id


def test_place_search_and_nearest():
    P = uz_places()
    assert normalize("Qo‘qon") == normalize("Qo'qon") == normalize("Qoʻqon") == "qoqon"
    assert P.search("qo'qon")[0].id == "fargona/qoqon-sh"
    assert P.search("Ibrat")[0].id == "fargona/buvayda"  # tuman markazi nomi bilan ham topiladi
    assert P.search("Sirg'ali")[0].id == "toshkent-sh/sergeli"
    assert any(p.id == "andijon/asaka" for p in P.search("asaka"))
    assert P.nearest(40.385, 71.784).id == "fargona/fargona-sh"
    assert P.get(ASAKA).label == "Asaka tumani, Andijon" and P.get(TASHKENT).label == "Toshkent shahri"


async def test_price_by_road_between_centers(make_service):
    svc, _ = await make_service()
    q = await svc.ic_quote(ASAKA, TASHKENT, seats=2)
    assert 300_000 < q["distance_m"] < 360_000 and not q["precise"]  # marshrut serverisiz — taxminiy
    assert q["seat_price"] % 1000 == 0 and q["price"] == 2 * q["seat_price"]
    assert q["seat_price"] == svc.ic_price(q["distance_m"], 1, False) > 100_000
    assert q["car_price"] > 3 * q["seat_price"]
    assert q["min_price"] < q["price"] < q["max_price"]
    short = await svc.ic_quote("andijon/andijon-sh", "andijon/asaka")
    assert short["seat_price"] == svc.settings.intercity_min_seat  # yaqin masofaga eng kam narx
    whole = await svc.ic_quote(ASAKA, TASHKENT, seats=1, whole_car=True)
    assert whole["price"] == whole["car_price"]


# ---------------------------------------------------------------------------- to'liq oqim
async def test_full_intercity_trip_through_the_app(make_service):
    svc, fake = await make_service(company_phone="+998712000000", call_provider="masked")
    svc.webapp_url = "https://app.example"
    client = await start(svc, TWO_BOTS)
    p = AppClient(client, P_TOKEN, PASSENGER, "passenger", "Jasur")
    d = AppClient(client, D_TOKEN, DRIVER, "driver", "Bekzod")
    asaka, tashkent = uz_places().get(ASAKA), uz_places().get(TASHKENT)
    try:
        await p.get("/api/me")
        await add_passenger(svc, PASSENGER)
        driver = await add_driver(svc, DRIVER, asaka.lat, asaka.lon, rating=4.9)
        await d.post("/api/ic/d/region", {"region": "andijon"})  # 🔔 Andijon so'rovlari haqida xabar

        places = await (await client.get("/places.json")).json()
        assert len(places["regions"]) == 14
        quote = await p.post("/api/ic/quote", {"from": ASAKA, "to": TASHKENT, "seats": 2})
        assert quote["price"] == 2 * quote["seat_price"] and len(quote["route"]) >= 2

        price = quote["price"] + 10_000  # yo'lovchi narxni ko'tardi
        res = await p.post("/api/ic/p/create", {
            "from": ASAKA, "to": TASHKENT, "seats": 2, "depart_at": soon(), "price": price,
            "pickup": {"lat": asaka.lat + 0.001, "lon": asaka.lon}, "pickup_text": "Bozor oldi",
            "dest_text": "Chilonzor metro", "comment": "Yukim bor, tel 90 123 45 67",
        })
        trip_id = res["trip_id"]
        ps = await p.get("/api/ic/p/state")
        assert ps["trips"][0]["status"] == "open" and ps["trips"][0]["price"] == price
        assert "123 45 67" not in ps["trips"][0]["comment"]  # raqamlar izohdan olib tashlanadi

        # 🔔 Haydovchiga botda xabar (ilovani ochish tugmasi bilan)
        async def alerted():
            return any("Yangi shaharlararo" in t for t in fake.texts(Role.DRIVER, DRIVER))
        from .test_flow import wait_for
        assert await wait_for(alerted)
        alert = next(m for m in fake.to(Role.DRIVER, DRIVER) if "Yangi shaharlararo" in m.view.text)
        assert "view=intercity" in alert.view.markup.inline_keyboard[0][0].web_app.url

        # 🚖 Haydovchi ro'yxati: aniq olish nuqtasi qabul qilinmaguncha ko'rinmaydi
        ds = await d.get("/api/ic/d/state?region=andijon")
        req = ds["requests"][0]
        assert req["id"] == trip_id and req["fits"] and req["pickup"] is None and req["pickup_text"] == "Bozor oldi"
        assert (await d.get("/api/ic/d/state?region=xorazm"))["requests"] == []  # boshqa hudud
        await d.post(f"/api/ic/d/{trip_id}/accept")
        await d.post(f"/api/ic/d/{trip_id}/accept", status=409)
        ds = await d.get("/api/ic/d/state")
        assert ds["trips"][0]["pickup"]["lat"] == asaka.lat + 0.001 and ds["seats_left"] == 2
        assert any("haydovchi topildi" in t for t in fake.texts(Role.PASSENGER, PASSENGER))

        ps = (await p.get("/api/ic/p/state"))["trips"][0]
        assert ps["status"] == "accepted" and ps["driver"]["plate"] == f"01A{DRIVER}"

        # 📞 Aloqa: faqat kompaniya raqami + kod; ATS kod bo'yicha haydovchiga ulaydi
        call = await p.post(f"/api/ic/p/{trip_id}/call")
        assert call["phone"] == "+998712000000" and call["tel"].endswith(call["code"])
        route = await svc.pbx_route(call["code"])
        assert route == {"to": "+998901234567", "intercity_id": trip_id, "side": "driver"}
        dcall = await d.post(f"/api/ic/d/{trip_id}/call")
        assert (await svc.pbx_route(dcall["code"]))["to"] == "+998935556677"
        # kod ustun: qo'ng'iroq qilgan raqam bo'yicha boshqa safar topilsa ham kod qaysi safarniki bo'lsa — o'sha
        assert (await svc.pbx_route(call["code"], caller="+998901234567"))["intercity_id"] == trip_id
        assert (await svc.pbx_route("0000")) is None

        # 💬 Xabar bot orqali (raqamlar yashiriladi); botga yozilgani ham yetadi
        await p.post(f"/api/ic/p/{trip_id}/message", {"text": "Soat 8 da tayyorman, 99 888 77 66"})
        got = fake.texts(Role.DRIVER, DRIVER)[-1]
        assert "Soat 8 da" in got and "888 77 66" not in got
        assert await svc.relay_text(Role.DRIVER, DRIVER, "Yo'ldaman")
        assert "Yo'ldaman" in fake.texts(Role.PASSENGER, PASSENGER)[-1]

        # 🚀 Yo'lga chiqdik — shahar buyurtmalari kelmaydi
        await d.post(f"/api/ic/d/{trip_id}/start")
        assert not (await svc.get_driver(driver.id)).is_online
        assert await svc.driver_go_online(DRIVER) == "intercity"
        res = await svc.update_driver_location(DRIVER, asaka.lat, asaka.lon + 0.3, accuracy=5, is_live=True)
        assert not res.went_online and not (await svc.get_driver(driver.id)).is_online
        await p.post(f"/api/ic/p/{trip_id}/cancel", status=409)  # yo'lda — bekor qilib bo'lmaydi

        # 🏁 Faqat manzil hududida yakunlanadi
        far = await d.post(f"/api/ic/d/{trip_id}/finish", status=409)
        assert "manzil hududiga" in far["error"]
        await d.post("/api/d/location", {"lat": tashkent.lat + 0.05, "lon": tashkent.lon, "accuracy": 8})
        done = await d.post(f"/api/ic/d/{trip_id}/finish")
        assert "yakunlandi" in done["message"]
        t = await svc.ic_get(trip_id)
        assert t.status == IntercityStatus.COMPLETED and t.commission == round(price * 0.1)
        assert (await svc.get_driver(driver.id)).balance == 50_000 - t.commission
        assert (await d.get("/api/ic/d/state"))["trips"] == []

        # ⭐ Baholash
        ps = await p.get("/api/ic/p/state")
        assert ps["rate_trip"]["id"] == trip_id and ps["trips"] == []
        await p.post(f"/api/ic/p/{trip_id}/rate", {"stars": 4})
        await p.post(f"/api/ic/p/{trip_id}/rate", {"stars": 4}, status=409)
        assert (await p.get("/api/ic/p/state"))["rate_trip"] is None

        # 🔒 Maxfiylik va moliya
        assert "+99890" not in json.dumps(await p.get("/api/ic/p/state"))
        assert "998935556677" not in json.dumps(await d.get("/api/ic/d/state")) and "Jasur" not in json.dumps(ds)
        finance = await svc.admin_finance(days=1)
        assert finance["totals"]["ic_trips"] == 1 and finance["totals"]["commission"] == t.commission
    finally:
        await client.close()


async def test_driver_combines_seats_in_one_direction(make_service):
    svc, _ = await make_service()
    asaka = uz_places().get(ASAKA)
    driver = await add_driver(svc, DRIVER, asaka.lat, asaka.lon)
    ids = []
    for tg, seats in ((501, 2), (502, 2), (503, 1)):
        await add_passenger(svc, tg)
        trip, err = await svc.ic_create(tg, {"from": ASAKA, "to": CHILONZOR, "seats": seats, "depart_at": soon()})
        assert trip, err
        ids.append(trip.id)
    assert await svc.ic_accept(DRIVER, ids[0]) == "ok"
    assert await svc.ic_accept(DRIVER, ids[1]) == "ok"  # bir yo'nalish — 4 o'ringacha
    assert await svc.ic_accept(DRIVER, ids[2]) == "full"
    state = await svc.ic_driver_state(DRIVER)
    assert state["seats_left"] == 0 and len(state["trips"]) == 2
    assert next(r for r in state["requests"] if r["id"] == ids[2])["fits"] is False
    # Boshqa yo'nalish va butun mashina birlashtirilmaydi
    await add_passenger(svc, 504)
    other, _ = await svc.ic_create(504, {"from": ASAKA, "to": SAMARQAND, "seats": 1, "depart_at": soon()})
    await svc.ic_driver_cancel(DRIVER, ids[1])
    assert await svc.ic_accept(DRIVER, other.id) == "direction"
    await add_passenger(svc, 505)
    whole, _ = await svc.ic_create(505, {"from": ASAKA, "to": CHILONZOR, "whole_car": True, "depart_at": soon()})
    assert await svc.ic_accept(DRIVER, whole.id) == "full"
    late, _ = await svc.ic_create(505, {"from": ASAKA, "to": CHILONZOR, "seats": 1, "depart_at": soon(10)})
    assert await svc.ic_accept(DRIVER, late.id) == "time"
    assert (await svc.get_driver(driver.id)).cancel_count == 1


async def test_cancel_rules_and_driver_withdrawal(make_service):
    svc, fake = await make_service()
    asaka = uz_places().get(ASAKA)
    await add_driver(svc, DRIVER, asaka.lat, asaka.lon)
    await add_passenger(svc, PASSENGER)
    trip, _ = await svc.ic_create(PASSENGER, {"from": ASAKA, "to": TASHKENT, "depart_at": soon()})
    assert await svc.ic_accept(DRIVER, trip.id) == "ok"
    # Haydovchi voz kechsa — so'rov yana ochiq, yo'lovchiga xabar
    assert await svc.ic_driver_cancel(DRIVER, trip.id) == "ok"
    t = await svc.ic_get(trip.id)
    assert t.status == IntercityStatus.OPEN and t.driver_id is None
    assert any("voz kechdi" in x for x in fake.texts(Role.PASSENGER, PASSENGER))
    # Yo'lovchi bekor qilsa — haydovchiga xabar
    assert await svc.ic_accept(DRIVER, trip.id) == "ok"
    assert await svc.ic_passenger_cancel(PASSENGER, trip.id) == "ok"
    assert (await svc.ic_get(trip.id)).status == IntercityStatus.CANCELLED
    assert any("bekor qildi" in x for x in fake.texts(Role.DRIVER, DRIVER))
    assert await svc.ic_passenger_cancel(PASSENGER, trip.id) == "not_found"
    assert await svc.ic_passenger_cancel(777, trip.id) == "not_found"  # begona yo'lovchi


async def test_create_validation(make_service):
    svc, _ = await make_service()
    await add_passenger(svc, PASSENGER)

    async def create(**body):
        return (await svc.ic_create(PASSENGER, {"from": ASAKA, "to": TASHKENT, "depart_at": soon(), **body}))[1]

    assert "bir xil" in await create(to=ASAKA)
    assert "tanlang" in await create(to="mavjud/emas")
    assert "o'tib ketgan" in await create(depart_at=(datetime.now(UTC) - timedelta(hours=2)).isoformat())
    assert "kun oldin" in await create(depart_at=(datetime.now(UTC) + timedelta(days=30)).isoformat())
    assert "1 dan 4 gacha" in await create(seats=5)
    q = await svc.ic_quote(ASAKA, TASHKENT)
    assert "Narx" in await create(price=q["min_price"] - 1000)
    assert "Narx" in await create(price=q["max_price"] + 1000)
    for _ in range(3):
        assert await create(depart_at="now") == ""
    assert "ko'pi bilan 3" in await create()
    assert "telefon" in (await svc.ic_create(12345, {"from": ASAKA, "to": TASHKENT}))[1]


async def test_open_requests_expire_after_departure(make_service):
    svc, fake = await make_service()
    await add_passenger(svc, PASSENGER)
    trip, _ = await svc.ic_create(PASSENGER, {"from": ASAKA, "to": TASHKENT, "depart_at": "now"})
    async with svc.db.session() as s:
        row = await s.get(IntercityTrip, trip.id)
        row.depart_at = row.depart_at - timedelta(hours=2)
    await svc.maintenance_tick()
    assert (await svc.ic_get(trip.id)).status == IntercityStatus.EXPIRED
    assert any("haydovchi topilmadi" in x for x in fake.texts(Role.PASSENGER, PASSENGER))


async def test_bot_menu_card_and_admin_controls(make_service):
    svc, fake = await make_service()
    await add_passenger(svc, PASSENGER)
    asaka = uz_places().get(ASAKA)
    await add_driver(svc, DRIVER, asaka.lat, asaka.lon)
    card = await svc.ic_bot_card(Role.PASSENGER, PASSENGER)
    assert "Shaharlararo" in card.text and card.markup is None  # ilova hali ochilmagan
    svc.webapp_url = "https://app.example"
    trip, _ = await svc.ic_create(PASSENGER, {"from": ASAKA, "to": TASHKENT, "seats": 3, "depart_at": soon()})
    card = await svc.ic_bot_card(Role.PASSENGER, PASSENGER)
    assert f"#{trip.id}" in card.text and "view=intercity" in card.markup.inline_keyboard[0][0].web_app.url
    dcard = await svc.ic_bot_card(Role.DRIVER, DRIVER)
    assert "Ochiq so'rovlar: <b>1</b>" in dcard.text
    assert "🛣 Shaharlararo" in json.dumps(svc.views.passenger_menu().model_dump(), ensure_ascii=False)
    assert "🛣 Shaharlararo" in json.dumps(svc.views.driver_menu(False).model_dump(), ensure_ascii=False)

    await svc.ic_accept(DRIVER, trip.id)
    rows = await svc.admin_intercity()
    assert rows[0]["id"] == trip.id and rows[0]["passenger"]["phone"] == "+998935556677"
    assert rows[0]["driver"]["plate"] == f"01A{DRIVER}" and rows[0]["route_title"].startswith("Asaka tumani")
    assert (await svc.admin_summary())["intercity_active"] == {"accepted": 1}
    assert await svc.admin_ic_cancel(trip.id)
    assert not await svc.admin_ic_cancel(trip.id)
    assert any("operator tomonidan" in x for x in fake.texts(Role.DRIVER, DRIVER))
    async with svc.db.session() as s:
        assert (await s.get(Driver, (await svc.get_driver_by_tg(DRIVER)).id)).balance == 50_000
