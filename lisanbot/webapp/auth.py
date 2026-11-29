"""Telegram Mini App ``initData`` imzosini tekshirish.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
secret_key = HMAC_SHA256(key="WebAppData", msg=bot_token)
hash       = HMAC_SHA256(key=secret_key, msg=data_check_string)
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

MAX_AGE_SECONDS = 24 * 3600


class InitDataError(ValueError):
    pass


def _secret(bot_token: str) -> bytes:
    return hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()


def sign(fields: dict[str, str], bot_token: str) -> str:
    """Testlar va lokal ishlab chiqish uchun: imzolangan initData satrini yasash."""
    from urllib.parse import urlencode

    dcs = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    h = hmac.new(_secret(bot_token), dcs.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": h})


def validate(init_data: str, bot_token: str, max_age: int = MAX_AGE_SECONDS, now: float | None = None) -> dict:
    """Imzo to'g'ri bo'lsa ``user`` lug'atini qaytaradi, aks holda ``InitDataError``."""
    if not init_data:
        raise InitDataError("initData bo'sh")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=False))
    received = pairs.pop("hash", None)
    if not received:
        raise InitDataError("hash yo'q")
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    expected = hmac.new(_secret(bot_token), dcs.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        raise InitDataError("imzo noto'g'ri")
    try:
        auth_date = int(pairs.get("auth_date", "0"))
    except ValueError as e:
        raise InitDataError("auth_date noto'g'ri") from e
    if max_age and (now or time.time()) - auth_date > max_age:
        raise InitDataError("initData eskirgan")
    try:
        user = json.loads(pairs.get("user", "{}"))
    except json.JSONDecodeError as e:
        raise InitDataError("user noto'g'ri") from e
    if not isinstance(user, dict) or not isinstance(user.get("id"), int):
        raise InitDataError("user id yo'q")
    return user
