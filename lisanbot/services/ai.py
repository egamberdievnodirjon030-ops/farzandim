"""Sinov darsi AI tahlili (11-bo'lim) va kontaktni AI bilan tekshirish — Claude API.

Muhim: Zoom avtomatik transkripti o'zbek tilini qo'llab-quvvatlamaydi. Dars aralash tilda
o'tsa, transkript bo'lmaydi yoki noto'g'ri bo'ladi — bunday holda administratorga qo'lda
tekshiruv vazifasi yaratiladi (REVIEW.md: o'zbek tilini taniydigan STT tavsiya qilingan).
"""
from __future__ import annotations

from lisanbot.textutil import esc

import json
import logging
import re
from dataclasses import dataclass

from ..domain.pricing import money
from .core import Ctx

log = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


# ================================================================ transkript
@dataclass
class Talk:
    seconds: dict[str, float]
    text: str

    def share(self, teacher_name: str | None) -> float | None:
        if not self.seconds:
            return None
        total = sum(self.seconds.values()) or 1
        teacher = _match_speaker(list(self.seconds), teacher_name) or next(iter(self.seconds))
        return round(100 * (total - self.seconds.get(teacher, 0)) / total, 1)


_TS = re.compile(r"(\d+):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d+):(\d{2}):(\d{2})[.,](\d{3})")


def _sec(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def parse_vtt(vtt: str) -> Talk:
    """Zoom VTT: har bir blokda vaqt va «Ism: matn». Har bir so'zlovchi necha soniya gapirgani."""
    seconds: dict[str, float] = {}
    lines_out: list[str] = []
    blocks = re.split(r"\n\s*\n", vtt.replace("\r", ""))
    for b in blocks:
        m = _TS.search(b)
        if not m:
            continue
        dur = _sec(*m.groups()[4:]) - _sec(*m.groups()[:4])
        text = b[m.end():].strip()
        if ":" in text.split("\n")[0]:
            spk, _, said = text.partition(":")
            spk = spk.strip()
        else:
            spk, said = "?", text
        seconds[spk] = seconds.get(spk, 0) + max(dur, 0)
        lines_out.append(f"{spk}: {said.strip()}")
    return Talk(seconds, "\n".join(lines_out))


def _match_speaker(speakers: list[str], name: str | None) -> str | None:
    if not name:
        return None
    tokens = {w.lower() for w in name.split() if len(w) > 2}
    best, score = None, 0
    for s in speakers:
        sc = len(tokens & {w.lower() for w in s.split()})
        if sc > score:
            best, score = s, sc
    return best


# ================================================================ Claude
REVIEW_SCHEMA = {
    "type": "object",
    "properties": {
        "contact_exchange": {
            "type": "object",
            "properties": {"detected": {"type": "boolean"}, "evidence": {"type": "string"}},
            "required": ["detected", "evidence"], "additionalProperties": False,
        },
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"step": {"type": "string"}, "done": {"type": "boolean"}, "evidence": {"type": "string"}},
                "required": ["step", "done", "evidence"], "additionalProperties": False,
            },
        },
        "price_stated": {"type": "string", "enum": ["correct", "incorrect", "not_mentioned"]},
        "discount_stated": {"type": "string", "enum": ["correct", "incorrect", "not_mentioned"]},
        "issues": {"type": "array", "items": {"type": "string"}},
        "summary_uz": {"type": "string"},
    },
    "required": ["contact_exchange", "steps", "price_stated", "discount_stated", "issues", "summary_uz"],
    "additionalProperties": False,
}

SYSTEM = """Siz Lisan Academy (AQShdagi o'zbeklar uchun onlayn ingliz tili maktabi) sifat nazoratchisisiz.
Sinov darsining transkriptini tahlil qilasiz. Transkript o'zbek, rus va ingliz tillari aralash bo'lishi mumkin.

Tekshiring:
1. Kontakt almashinuvi: o'qituvchi yoki o'quvchi telefon raqami, Telegram/WhatsApp/Instagram, email
   yoki "shaxsiy aloqa" taklif qildimi. So'z bilan aytilgan raqamlar ham hisoblanadi. Faqat haqiqiy
   aloqa ma'lumoti yoki aloqa taklifi uchun detected=true qiling; dars mavzusidagi raqamlar, vaqt,
   narx, "@" belgisi tushuntirilishi kontakt emas.
2. Har bir shablon bosqichi bajarildimi (dalil — qisqa iqtibos yoki "yo'q").
3. Narx va chegirma to'g'ri aytildimi (quyidagi rasmiy narxlar bilan solishtiring).
4. Boshqa jiddiy muammolar (qo'pollik, noto'g'ri va'da, o'quvchini bosim bilan sotish).

summary_uz — administrator uchun 3-5 jumlalik o'zbekcha xulosa."""


def _client(ctx: Ctx):
    from anthropic import AsyncAnthropic

    return AsyncAnthropic(api_key=ctx.config.anthropic_api_key, max_retries=3, timeout=120)


async def _structured_call(ctx: Ctx, system: str, user: str, schema: dict, effort: str, max_tokens: int) -> dict | None:
    import anthropic

    kw = dict(model=ctx.config.anthropic_model, max_tokens=max_tokens, system=system,
              messages=[{"role": "user", "content": user}],
              output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}})
    async with _client(ctx) as client:  # ulanish ishdan keyin yopiladi
        try:
            resp = await client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **kw)
        except anthropic.BadRequestError:
            # Fallback parametri qabul qilinmasa (masalan boshqa platforma) — oddiy so'rov
            resp = await client.messages.create(**kw)
    if resp.stop_reason == "refusal":
        log.warning("AI refusal: %s", getattr(resp, "stop_details", None))
        return None
    if resp.stop_reason in ("max_tokens", "schema_enforcement_failed"):
        log.warning("AI javobi yaroqsiz: %s", resp.stop_reason)
        return None
    text = next((b.text for b in reversed(resp.content) if b.type == "text"), None)
    return json.loads(text) if text else None


async def review_trial(ctx: Ctx, transcript: str, prices: dict[str, int], policy) -> dict | None:
    if not ctx.config.ai_enabled:
        return None
    price_lines = "\n".join(f"- {name}: {money(c)} / dars" for name, c in prices.items())
    user = (f"Rasmiy narxlar:\n{price_lines}\n"
            f"Birinchi to'lov chegirmasi: {policy.first_payment_discount_pct}% (sinovdan keyin "
            f"{policy.first_payment_window_min} daqiqa ichida to'lansa).\n"
            f"Oldindan to'lov: 2 oy {policy.prepay_discounts.get('2')}%, 3 oy {policy.prepay_discounts.get('3')}%.\n\n"
            "Sinov darsi shabloni (bosqichlar):\n" + "\n".join(policy.trial_template_steps) +
            f"\n\n<transcript>\n{transcript[:150_000]}\n</transcript>")
    try:
        return await _structured_call(ctx, SYSTEM, user, REVIEW_SCHEMA, "medium", 8000)
    except Exception:  # noqa: BLE001
        log.exception("trial AI review failed")
        return None


CONTACT_SCHEMA = {
    "type": "object",
    "properties": {"contains_contact": {"type": "boolean"}},
    "required": ["contains_contact"], "additionalProperties": False,
}


async def check_contact_text(ctx: Ctx, text: str) -> bool:
    """Regex shubhali deb topgan xabarni AI bilan tekshirish (yolg'on signalni kamaytirish)."""
    try:
        res = await _structured_call(
            ctx,
            "Xabarda shaxsiy aloqa ma'lumoti (telefon — so'z bilan yozilgan bo'lsa ham, messenjer username, "
            "email, ijtimoiy tarmoq) yoki bot tashqarisida bog'lanish taklifi bormi? Faqat JSON qaytaring.",
            f"<message>\n{text[:4000]}\n</message>", CONTACT_SCHEMA, "low", 1024,
        )
        return bool(res and res.get("contains_contact"))
    except Exception:  # noqa: BLE001
        log.exception("contact AI check failed")
        return False


def format_review(res: dict, talk_pct: float | None) -> str:

    steps_done = sum(1 for s in res.get("steps", []) if s.get("done"))
    total = len(res.get("steps", []))
    ce = res.get("contact_exchange", {})
    mark = {"correct": "✅", "incorrect": "❌", "not_mentioned": "➖"}
    lines = [
        "🤖 <b>Sinov darsi AI tahlili</b>",
        "Kontakt almashinuvi: " + ("🔴 HA — " + esc(ce.get("evidence", "")) if ce.get("detected") else "🟢 yo'q"),
        f"Shablon: {steps_done}/{total} bosqich",
        f"O'quvchi gapirish ulushi: {talk_pct if talk_pct is not None else '—'}%",
        f"Narx: {mark.get(res.get('price_stated'), '?')} · Chegirma: {mark.get(res.get('discount_stated'), '?')}",
    ]
    missed = [s["step"] for s in res.get("steps", []) if not s.get("done")]
    if missed:
        lines.append("O'tkazib yuborilgan: " + esc("; ".join(missed)))
    if res.get("issues"):
        lines.append("Muammolar: " + esc("; ".join(res["issues"])))
    lines.append("\n" + esc(res.get("summary_uz", "")))
    return "\n".join(lines)
