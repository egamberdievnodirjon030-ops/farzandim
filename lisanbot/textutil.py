"""Telegram HTML uchun xavfsiz matn (apostrof o'zbek tilida ko'p — uni escape qilmaymiz)."""
from __future__ import annotations

import html
import re


def esc(value: object) -> str:
    return html.escape("" if value is None else str(value), quote=False)


# Telegram HTML qo'llaydigan teglar. Qolgan hamma "<...>" (masalan "/zoom <id> <havola>") oddiy matn sifatida
# ko'rinishi uchun escape qilinadi — aks holda Telegram "can't parse entities" deb xabarni rad etadi.
_TAG = re.compile(r"</?(?:b|strong|i|em|u|ins|s|strike|del|span|tg-spoiler|a|tg-emoji|code|pre|blockquote)"
                  r"(?:\s[^<>]*)?>", re.IGNORECASE)
_ENTITY = re.compile(r"&(?:lt|gt|amp|quot|#\d{1,7}|#x[0-9a-fA-F]{1,6});")


def _esc_plain(seg: str) -> str:
    out, pos = [], 0
    for m in _ENTITY.finditer(seg):
        out.append(seg[pos:m.start()].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        out.append(m.group())
        pos = m.end()
    out.append(seg[pos:].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    return "".join(out)


def safe_html(text: str) -> str:
    """Telegram teglari (<b>, <code>, <a href> ...) saqlanadi, qolgan <, >, & — escape."""
    out, pos = [], 0
    for m in _TAG.finditer(text):
        out.append(_esc_plain(text[pos:m.start()]))
        out.append(m.group())
        pos = m.end()
    out.append(_esc_plain(text[pos:]))
    return "".join(out)


def html_to_plain(text: str) -> str:
    """Formatlash baribir buzilgan bo'lsa — teglarsiz oddiy matn."""
    return html.unescape(re.sub(r"</?[A-Za-z][\w-]*(?:\s[^<>]*)?>", "", text))


# Solishtirish uchun yozuv: kirill → lotin, apostrofsiz, qo'sh harf bitta, x=h, w=v
_CYR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяўқғҳ",
                ["a", "b", "v", "g", "d", "e", "yo", "j", "z", "i", "y", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "x",
                 "s", "ch", "sh", "sh", "", "i", "", "e", "yu", "ya", "o", "q", "g", "h"], strict=True))


def norm(text: str) -> str:
    """Qidiruv uchun bir xil ko'rinish: «Ўйлаб кўраман», «o‘ylab ko‘raman» → «oylab koraman»."""
    s = "".join(_CYR.get(ch, ch) for ch in (text or "").lower())
    s = re.sub(r"[ʻʼ‘’`´']", "", s).replace("x", "h").replace("w", "v")
    return re.sub(r"([a-z])\1+", r"\1", re.sub(r"[^a-z0-9]+", " ", s)).strip()
