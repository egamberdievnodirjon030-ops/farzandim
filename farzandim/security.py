"""Parollar (scrypt), imzolangan havolalar (video va fayllar uchun) va telefon raqamini tozalash."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import time

_N, _R, _P = 2 ** 14, 8, 1


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return "scrypt${}${}${}${}${}".format(_N, _R, _P, base64.b64encode(salt).decode(), base64.b64encode(dk).decode())


def check_password(password: str, stored: str | None) -> bool:
    if not stored or not stored.startswith("scrypt$"):
        return False
    try:
        _, n, r, p, salt, dk = stored.split("$")
        got = hashlib.scrypt((password or "").encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p),
                             dklen=len(base64.b64decode(dk)))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(got, base64.b64decode(dk))


def password_problem(password: str) -> str | None:
    if len(password or "") < 6:
        return "Parol kamida 6 belgidan iborat bo'lsin"
    if len(password) > 128:
        return "Parol juda uzun"
    return None


def normalize_phone(raw: str | None) -> str | None:
    """+998 90 123-45-67 · 90 123 45 67 · 8 90 1234567 → 998901234567. Noto'g'ri bo'lsa — None."""
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 9:
        digits = "998" + digits
    elif len(digits) == 10 and digits.startswith("8"):
        digits = "998" + digits[1:]
    if re.fullmatch(r"998\d{9}", digits):
        return digits
    if re.fullmatch(r"\d{10,15}", digits):  # chet el raqami (ota-ona chet elda bo'lsa)
        return digits
    return None


def pretty_phone(p: str | None) -> str:
    if p and re.fullmatch(r"998\d{9}", p):
        return f"+998 {p[3:5]} {p[5:8]}-{p[8:10]}-{p[10:]}"
    return f"+{p}" if p else ""


# ---------------------------------------------------------------- imzolangan havolalar (Lisan: webapp/room.py)
def _key(secret: str, purpose: str) -> bytes:
    return hashlib.sha256(f"farzandim-{purpose}:{secret}".encode()).digest()


def sign(secret: str, purpose: str, payload: str, ttl: int = 6 * 3600, now: float | None = None) -> str:
    exp = int((now if now is not None else time.time()) + ttl)
    msg = f"{payload}.{exp}"
    sig = hmac.new(_key(secret, purpose), msg.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{msg}.{sig}"


def verify(secret: str, purpose: str, token: str, now: float | None = None) -> list[str] | None:
    parts = (token or "").split(".")
    if len(parts) < 3:
        return None
    msg, sig = ".".join(parts[:-1]), parts[-1]
    good = hmac.new(_key(secret, purpose), msg.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(good, sig):
        return None
    try:
        if int(parts[-2]) < (now if now is not None else time.time()):
            return None
    except ValueError:
        return None
    return parts[:-2]


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
