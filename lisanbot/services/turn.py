"""TURN server tirikmi va siri to'g'rimi — haqiqiy «Allocate» so'rovi bilan tekshiradi (RFC 5766). `doctor` ishlatadi.

Video odatda to'g'ridan-to'g'ri yuradi; bunga yo'l bermaydigan tarmoqda (mobil internet, ish joyi) faqat TURN orqali.
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import ipaddress
import os
import re
import struct

COOKIE = 0x2112A442
ALLOCATE, REFRESH = 0x0003, 0x0004
USERNAME, INTEGRITY, ERROR, LIFETIME, REALM, NONCE, RELAYED, TRANSPORT = 6, 8, 9, 0x0D, 0x14, 0x15, 0x16, 0x19


def _attr(kind: int, value: bytes) -> bytes:
    return struct.pack("!HH", kind, len(value)) + value + b"\0" * (-len(value) % 4)


def _message(kind: int, attrs: bytes, key: bytes | None = None) -> bytes:
    tid = os.urandom(12)
    if key is None:
        return struct.pack("!HHI", kind, len(attrs), COOKIE) + tid + attrs
    head = struct.pack("!HHI", kind, len(attrs) + 24, COOKIE) + tid  # imzo (24 bayt) ham uzunlikka kiradi
    return head + attrs + _attr(INTEGRITY, hmac.new(key, head + attrs, hashlib.sha1).digest())


def _parse(data: bytes) -> tuple[int, dict[int, bytes]]:
    if len(data) < 20:
        raise RuntimeError("tushunarsiz javob")
    kind, size = struct.unpack("!HH", data[:4])
    out, i = {}, 20
    while i + 4 <= min(len(data), 20 + size):
        k, n = struct.unpack("!HH", data[i:i + 4])
        out.setdefault(k, data[i + 4:i + 4 + n])
        i += 4 + n + (-n % 4)
    return kind, out


class _Udp(asyncio.DatagramProtocol):
    def __init__(self) -> None:
        self.box: asyncio.Queue = asyncio.Queue()

    def datagram_received(self, data: bytes, addr) -> None:
        self.box.put_nowait(data)

    def error_received(self, exc: Exception) -> None:
        self.box.put_nowait(exc)


async def probe(url: str, username: str, password: str, timeout: float = 4) -> str:
    """`turn:host:port?transport=udp|tcp` — ajratilgan (relay) IP manzil. Ishlamasa — RuntimeError (sababi bilan)."""
    m = re.fullmatch(r"turn:([^:?]+)(?::(\d+))?(?:\?transport=(udp|tcp))?", url)
    if not m:
        raise RuntimeError("havola noto'g'ri")
    host, port, proto = m[1], int(m[2] or 3478), m[3] or "udp"
    try:
        async with asyncio.timeout(timeout):
            return await _allocate(host, port, proto, username, password)
    except TimeoutError:
        raise RuntimeError("javob yo'q") from None
    except OSError as e:
        raise RuntimeError(f"ulanib bo'lmadi ({e.strerror or e})") from None


async def _allocate(host: str, port: int, proto: str, username: str, password: str) -> str:
    if proto == "tcp":
        reader, writer = await asyncio.open_connection(host, port)

        async def ask(msg: bytes) -> bytes:
            writer.write(msg)
            await writer.drain()
            head = await reader.readexactly(20)
            return head + await reader.readexactly(struct.unpack("!H", head[2:4])[0])
        close = writer.close
    else:
        transport, udp = await asyncio.get_running_loop().create_datagram_endpoint(_Udp, remote_addr=(host, port))

        async def ask(msg: bytes) -> bytes:
            while True:  # UDP yo'qolishi mumkin — har soniyada qayta so'raladi
                transport.sendto(msg)
                try:
                    got = await asyncio.wait_for(udp.box.get(), 1)
                except TimeoutError:
                    continue
                if isinstance(got, Exception):
                    raise got
                return got
        close = transport.close
    try:
        want = _attr(TRANSPORT, struct.pack("!I", 17 << 24))  # UDP
        _, a = _parse(await ask(_message(ALLOCATE, want)))
        if REALM not in a or NONCE not in a:
            raise RuntimeError("TURN emas yoki kirish so'ramadi")
        key = hashlib.md5(b":".join((username.encode(), a[REALM], password.encode()))).digest()
        who = _attr(USERNAME, username.encode()) + _attr(REALM, a[REALM]) + _attr(NONCE, a[NONCE])
        _, b = _parse(await ask(_message(ALLOCATE, want + who, key)))
        if RELAYED not in b:
            e = b.get(ERROR, b"\0\0\0\0")
            code = e[2] * 100 + e[3]
            raise RuntimeError("sir (TURN_SECRET) mos emas" if code == 401 else f"rad etdi ({code})")
        raw = b[RELAYED]
        ip = ipaddress.ip_address(struct.unpack("!I", raw[4:8])[0] ^ COOKIE) if raw[1] == 1 else "ipv6"
        await ask(_message(REFRESH, _attr(LIFETIME, struct.pack("!I", 0)) + who, key))  # portni darrov bo'shatamiz
        return str(ip)
    finally:
        close()
