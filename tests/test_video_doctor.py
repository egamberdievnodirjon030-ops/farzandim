"""Video aloqa tekshiruvi (doctor): TURN so'rovi va oxirgi darslar jurnali bo'yicha xulosa."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import struct
from dataclasses import replace

import pytest

from lisanbot import doctor
from lisanbot.models import Lesson, RoomEvent
from lisanbot.services import turn
from lisanbot.services.turn import _attr, _parse, probe

from .test_room import lesson

USER, SECRET, REALM_, RELAY = "99:7", "parol", b"x.uz", "203.0.113.9"


class FakeTurn(asyncio.DatagramProtocol):
    """Kichik TURN: avval 401 (realm, nonce), keyin imzoni tekshirib manzil beradi."""
    def connection_made(self, transport):
        self.t = transport

    def datagram_received(self, data, addr):
        kind, a = _parse(data)
        if turn.INTEGRITY not in a:
            body = _attr(turn.ERROR, b"\0\0\x04\x01") + _attr(turn.REALM, REALM_) + _attr(turn.NONCE, b"n1")
        else:
            key = hashlib.md5(b":".join((a[turn.USERNAME], REALM_, SECRET.encode()))).digest()
            if hmac.new(key, data[:-24], hashlib.sha1).digest() == a[turn.INTEGRITY]:
                ip = struct.unpack("!I", bytes(int(x) for x in RELAY.split(".")))[0] ^ turn.COOKIE
                body = _attr(turn.RELAYED, struct.pack("!BBHI", 0, 1, 50000, ip))
            else:
                body = _attr(turn.ERROR, b"\0\0\x04\x01")
        self.t.sendto(struct.pack("!HHI", kind | 0x100, len(body), turn.COOKIE) + data[8:20] + body, addr)


@pytest.fixture
async def turn_url():
    transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(FakeTurn, local_addr=("127.0.0.1", 0))
    yield f"turn:127.0.0.1:{transport.get_extra_info('sockname')[1]}?transport=udp"
    transport.close()


async def test_probe(turn_url):
    assert await probe(turn_url, USER, SECRET) == RELAY
    with pytest.raises(RuntimeError, match="TURN_SECRET"):
        await probe(turn_url, USER, "boshqa")
    with pytest.raises(RuntimeError):
        await probe("turn:127.0.0.1:1?transport=tcp", USER, SECRET, timeout=1)


async def report(ctx, capsys, **cfg) -> tuple[str, bool]:
    r = doctor.Report()
    await doctor.check_video(r, replace(ctx.config, **cfg), sm=ctx.sessionmaker)
    return capsys.readouterr().out, r.failed


async def test_doctor_names_closed_ports(ctx, team, capsys, turn_url):
    out, _ = await report(ctx, capsys)
    assert "TURN server yo'q" in out and "oxirgi" not in out
    ok = {"turn_urls": [turn_url], "turn_username": USER, "turn_password": SECRET}
    out, failed = await report(ctx, capsys, **ok)
    assert "TURN server ishlayapti" in out and not failed

    lid, sid = await lesson(ctx, team)
    async with ctx.sessionmaker() as s:
        s.add_all([RoomEvent(lesson_id=lid, user_id=u, kind="media_ok") for u in (sid, team["teacher"])])
        await s.commit()
    out, failed = await report(ctx, capsys, **ok)
    assert "2 ta kirishdan 2 tasida video ulandi" in out and "portlar yopiq" not in out

    async with ctx.sessionmaker() as s:  # keyingi darsda ikkalasi ham ulana olmadi va TURN'ga yetmadi
        les = await s.get(Lesson, lid)
        two = Lesson(student_id=sid, teacher_id=team["teacher"], kind="regular", starts_at=les.starts_at)
        s.add(two)
        await s.flush()
        s.add_all([RoomEvent(lesson_id=two.id, user_id=u, kind=k) for u in (sid, team["teacher"]) for k in ("media_fail", "no_relay")])
        await s.commit()
    out, failed = await report(ctx, capsys, **ok)
    assert "4 ta kirishdan 2 tasida" in out and failed and "3478" in out and "Hetzner" in out
