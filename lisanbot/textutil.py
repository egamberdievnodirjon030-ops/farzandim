"""Telegram HTML uchun xavfsiz matn (apostrof o'zbek tilida ko'p — uni escape qilmaymiz)."""
from __future__ import annotations

import html


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=False)
