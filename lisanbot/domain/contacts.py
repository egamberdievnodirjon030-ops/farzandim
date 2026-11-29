"""Yozishmada kontakt almashinuvini aniqlash va yashirish.

Yolg'on signal (false positive) manbalari: vaqt (18:30), sana (29.11.2026),
narx ($12), dars raqamlari. Ular avval olib tashlanadi, keyin telefon izlanadi.
Telefon: kamida 9 ta raqam (AQSh 10, O'zbekiston 9/12) — 8 raqamli sana o'tmaydi.
So'z bilan yozilgan raqamlar ("nine one seven...") uchun AI tekshiruvi
(``services.ai.check_contact_text``) ixtiyoriy ravishda chaqiriladi.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_DATE = re.compile(r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b")
_TIME = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_MONEY = re.compile(r"[$€£]\s?\d[\d,.]*|\d[\d,.]*\s?(?:\$|usd|dollar|so'm|som|sum|сум)\b", re.I)

_PHONE = re.compile(r"(?<![\w])\+?\d[\d\s().\-]{7,}\d(?![\w])")
_USERNAME = re.compile(r"(?<![\w@])@[A-Za-z][A-Za-z0-9_]{3,31}\b")
_LINKS = re.compile(
    r"(?:https?://)?(?:www\.)?(?:t\.me|telegram\.me|telegram\.dog|wa\.me|api\.whatsapp\.com|"
    r"instagram\.com|instagr\.am|facebook\.com|fb\.me|m\.me|vk\.com|ok\.ru|imo\.im|"
    r"signal\.me|discord\.gg|linkedin\.com/in)/?\S*",
    re.I,
)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_KEYWORDS = re.compile(
    r"\b(whats\s?app|ватсап|вацап|telegram|телеграм|instagram|инстаграм|insta|imo|viber|вайбер|"
    r"signal|nomerim|raqamim|номер\s+телефона|my\s+number|call\s+me|qo'ng'iroq\s+qiling|"
    r"lichkaga|лс|личку|direct)\b",
    re.I,
)


@dataclass(frozen=True)
class ContactHit:
    kind: str  # phone | username | link | email | keyword
    value: str
    strong: bool  # True — aniq kontakt; False — shubhali (AI tekshiradi)


def _neutralize(text: str) -> str:
    def blank(m: re.Match) -> str:
        return " " * len(m.group(0))

    for rx in (_DATE, _TIME, _MONEY):
        text = rx.sub(blank, text)
    return text


def find_contacts(text: str, allowlist: list[str] | None = None) -> list[ContactHit]:
    allow = {a.lower() for a in (allowlist or [])}
    hits: list[ContactHit] = []
    clean = _neutralize(text)
    for m in _EMAIL.finditer(text):
        hits.append(ContactHit("email", m.group(0), True))
    emails = {h.value for h in hits}
    for m in _PHONE.finditer(clean):
        digits = re.sub(r"\D", "", m.group(0))
        if len(digits) >= 9:
            hits.append(ContactHit("phone", m.group(0).strip(), True))
    for m in _USERNAME.finditer(text):
        v = m.group(0)
        if v.lower() in allow or any(v[1:] in e for e in emails):
            continue
        hits.append(ContactHit("username", v, True))
    for m in _LINKS.finditer(text):
        hits.append(ContactHit("link", m.group(0), True))
    for m in _KEYWORDS.finditer(text):
        hits.append(ContactHit("keyword", m.group(0), False))
    return hits


def mask_contacts(text: str, hits: list[ContactHit], placeholder: str = "[🔒 kontakt yashirildi]") -> str:
    out = text
    for h in sorted((h for h in hits if h.strong), key=lambda h: -len(h.value)):
        out = out.replace(h.value, placeholder)
    return out


def has_strong(hits: list[ContactHit]) -> bool:
    return any(h.strong for h in hits)


REFUND_PATTERNS = re.compile(
    r"(pul(im)?ni?\s+qaytar|qaytarib\s+bering|to'xtataman|to‘xtataman|tashlayman|o'qimayman|"
    r"верните\s+деньги|возврат|бросаю|ухожу|прекращаю|refund|money\s+back|cancel\s+(my\s+)?(subscription|course)|"
    r"i\s+(want\s+to\s+)?quit|stop\s+(the\s+)?(course|classes|lessons))",
    re.I,
)


def is_churn_signal(text: str) -> bool:
    """"To'xtataman / pulni qaytaring" — qizil xabar va yuqori xavf."""
    return bool(REFUND_PATTERNS.search(text))
