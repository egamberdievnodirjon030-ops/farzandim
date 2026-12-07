"""Ta'lim: amaliyot topshiriqlari (9 tur) — tozalash, o'quvchiga ko'rinishi, tekshirish, to'g'ri javob.

O'quvchiga to'g'ri javob hech qachon oldindan yuborilmaydi: ``public_task`` uni olib tashlaydi. To'g'ri javob
faqat tekshirilgandan keyin (o'rganish rejimida yoki natijada) ``solution`` orqali beriladi.

Javob formatlari (answer):
    single      {"choice": "o2"}
    multiple    {"choices": ["o1", "o3"]}
    true_false  {"value": true}
    short       {"text": "Toshkent"}
    fill_gaps   {"gaps": ["am", "are"]}
    matching    {"pairs": {"p1": "p1", "p2": "x1"}}   chap element id -> tanlangan o'ng element id
    word_order  {"tokens": ["w2", "w0", "w1"]}
    essay       {"text": "..."}  (+ ixtiyoriy fayl)
    speaking    {}  (ovoz yozuvi — LmsAnswer.file_path)
"""
from __future__ import annotations

import random
import re
import unicodedata
from html import escape
from html.parser import HTMLParser

TASK_TYPES = {
    "single": {"label": "Bitta javob", "auto": True},
    "multiple": {"label": "Bir nechta javob", "auto": True},
    "true_false": {"label": "To'g'ri / Noto'g'ri", "auto": True},
    "short": {"label": "Qisqa javob", "auto": True},
    "fill_gaps": {"label": "Bo'sh joyni to'ldirish", "auto": True},
    "matching": {"label": "Moslashtirish", "auto": True},
    "word_order": {"label": "So'zlarni tartiblash", "auto": True},
    "essay": {"label": "Yozma javob", "auto": False},
    "speaking": {"label": "Ovozli javob", "auto": False},
}
MANUAL_TYPES = {k for k, v in TASK_TYPES.items() if not v["auto"]}
QUIZ_TYPES = ("single", "multiple", "true_false", "short", "fill_gaps")  # dars ichidagi tezkor savol

_APOS = str.maketrans({"ʻ": "'", "ʼ": "'", "’": "'", "‘": "'", "`": "'", "´": "'", "‛": "'"})
GAP_RE = re.compile(r"\[([^\[\]]+)\]")


def norm(text, case_sensitive: bool = False) -> str:
    """Javoblarni solishtirish uchun: apostroflar bir xil, ortiqcha bo'sh joy va oxirgi tinish belgisi yo'q."""
    s = unicodedata.normalize("NFC", str(text or "")).translate(_APOS)
    s = re.sub(r"\s+", " ", s).strip().strip(" .!?,;:")
    return s if case_sensitive else s.casefold()


def clean_str(v, limit: int = 2000) -> str:
    return str(v if v is not None else "").strip()[:limit]


def clamp_int(v, lo: int | None = None, hi: int | None = None, default=None):
    try:
        n = int(float(str(v).strip()))
    except (TypeError, ValueError):
        return default
    if lo is not None and n < lo:
        return lo
    if hi is not None and n > hi:
        return hi
    return n


def safe_url(value, allow_other: bool = True) -> str:
    """Faqat http(s) (va havolalar uchun mailto/tel/tg) — javascript: va boshqalar o'chiriladi."""
    v = str(value or "").strip()[:1000]
    if not v:
        return ""
    low = v.lower()
    if low.startswith(("https://", "http://")) and " " not in v:
        return v
    if allow_other and low.startswith(("mailto:", "tel:", "tg://")):
        return v
    if re.match(r"^(www\.|t\.me/)\S+$", low):
        return "https://" + v
    return ""


# ---------------------------------------------------------------------------- tozalash (o'qituvchi saqlaganda)
def normalize_data(task_type: str, data: dict | None) -> dict:
    data = dict(data or {})
    if task_type in ("single", "multiple"):
        options, seen = [], set()
        for i, opt in enumerate(data.get("options") or []):
            if isinstance(opt, str):
                opt = {"text": opt}
            if not isinstance(opt, dict):
                continue
            text = clean_str(opt.get("text"), 1000)
            oid = clean_str(opt.get("id"), 20) or f"o{i + 1}"
            n = i
            while oid in seen:
                n += 1
                oid = f"o{n + 1}"
            seen.add(oid)
            options.append({"id": oid, "text": text})
        if not options:
            options = [{"id": "o1", "text": ""}, {"id": "o2", "text": ""}]
        valid = [o["id"] for o in options]
        if task_type == "single":
            correct = data.get("correct")
            if isinstance(correct, list):
                correct = correct[0] if correct else None
            return {"options": options, "correct": correct if correct in valid else valid[0]}
        correct = [c for c in (data.get("correct") or []) if c in valid]
        return {"options": options, "correct": list(dict.fromkeys(correct)), "partial": bool(data.get("partial"))}

    if task_type == "true_false":
        return {"correct": bool(data.get("correct", True))}

    if task_type == "short":
        accepted = data.get("accepted") or []
        if isinstance(accepted, str):
            accepted = re.split(r"[|\n]", accepted)
        return {"accepted": [clean_str(a, 300) for a in accepted if clean_str(a)][:30],
                "case_sensitive": bool(data.get("case_sensitive")),
                "manual_if_wrong": bool(data.get("manual_if_wrong")),
                "placeholder": clean_str(data.get("placeholder"), 120)}

    if task_type == "fill_gaps":
        extra = data.get("extra_words") or []
        if isinstance(extra, str):
            extra = re.split(r"[,\n]", extra)
        return {"text": clean_str(data.get("text"), 10000), "mode": "bank" if data.get("mode") == "bank" else "input",
                "extra_words": [clean_str(w, 100) for w in extra if clean_str(w)][:30]}

    if task_type == "matching":
        pairs = []
        for p in data.get("pairs") or []:
            if not isinstance(p, dict):
                continue
            left, right = clean_str(p.get("left"), 500), clean_str(p.get("right"), 500)
            if left or right:
                pairs.append({"id": f"p{len(pairs) + 1}", "left": left, "right": right})
        distractors = data.get("distractors") or []
        if isinstance(distractors, str):
            distractors = distractors.split("\n")
        return {"pairs": pairs[:30], "distractors": [clean_str(d, 500) for d in distractors if clean_str(d)][:20]}

    if task_type == "word_order":
        accepted = data.get("accepted") or []
        if isinstance(accepted, str):
            accepted = accepted.split("\n")
        accepted = [" ".join(clean_str(a, 1000).split()) for a in accepted if clean_str(a)]
        distractors = data.get("distractors") or []
        if isinstance(distractors, str):
            distractors = re.split(r"[,\s]+", distractors)
        return {"accepted": accepted[:10], "distractors": [clean_str(d, 100) for d in distractors if clean_str(d)][:20]}

    if task_type == "essay":
        return {"min_words": clamp_int(data.get("min_words"), 0, 5000, 0) or 0,
                "allow_file": bool(data.get("allow_file")),
                "placeholder": clean_str(data.get("placeholder"), 200)}

    if task_type == "speaking":
        return {"max_seconds": clamp_int(data.get("max_seconds"), 10, 600, 120),
                "sample_text": clean_str(data.get("sample_text"), 2000)}

    raise ValueError(f"Noma'lum topshiriq turi: {task_type}")


def default_task(task_type: str) -> tuple[str, dict]:
    title = {
        "single": "Savol matnini kiriting", "multiple": "Barcha to'g'ri javoblarni belgilang",
        "true_false": "Gap to'g'rimi?", "short": "Javobni yozing", "fill_gaps": "Bo'sh joylarni to'ldiring",
        "matching": "Mos juftliklarni toping", "word_order": "So'zlarni to'g'ri tartibda joylashtiring",
        "essay": "Fikringizni yozing", "speaking": "Javobingizni ovozli yozib yuboring",
    }[task_type]
    sample = {
        "single": {"options": ["", "", ""], "correct": "o1"},
        "multiple": {"options": ["", "", ""], "correct": ["o1"]},
        "true_false": {"correct": True},
        "short": {"accepted": []},
        "fill_gaps": {"text": "I [am] from Uzbekistan. You [are] from Brazil."},
        "matching": {"pairs": [{"left": "I", "right": "am"}, {"left": "You", "right": "are"}, {"left": "She", "right": "is"}]},
        "word_order": {"accepted": ["I am from Uzbekistan"]},
        "essay": {"min_words": 0},
        "speaking": {"max_seconds": 90},
    }[task_type]
    return title, normalize_data(task_type, sample)


# ---------------------------------------------------------------------------- bo'sh joyli matn, so'zlar
def gap_segments(text: str) -> list[dict]:
    segments, pos = [], 0
    for idx, m in enumerate(GAP_RE.finditer(text or "")):
        if m.start() > pos:
            segments.append({"t": text[pos:m.start()]})
        segments.append({"gap": idx, "alts": [a.strip() for a in m.group(1).split("|") if a.strip()]})
        pos = m.end()
    if pos < len(text or ""):
        segments.append({"t": text[pos:]})
    return segments


def word_tokens(data: dict) -> list[dict]:
    words = ((data.get("accepted") or [""])[0] or "").split()
    return ([{"id": f"w{i}", "text": w} for i, w in enumerate(words)]
            + [{"id": f"d{i}", "text": w} for i, w in enumerate(data.get("distractors") or [])])


# ---------------------------------------------------------------------------- o'quvchiga ko'rinishi (javobsiz)
def public_task(task: dict, rng: random.Random | None = None, shuffle_options: bool = True) -> dict:
    """task: {"id", "type", "title", "data", "points", "media"?}"""
    rng = rng or random.Random()
    t, data = task["type"], task["data"]
    out = {"id": task["id"], "type": t, "title": task.get("title") or "", "points": task.get("points", 1),
           "media": task.get("media"), "label": TASK_TYPES[t]["label"]}

    def shuffled(items):
        items = list(items)
        if shuffle_options:
            rng.shuffle(items)
        return items

    if t in ("single", "multiple"):
        out["options"] = shuffled([{"id": o["id"], "text": o["text"]} for o in data["options"]])
    elif t == "short":
        out["placeholder"] = data.get("placeholder") or "Javobingiz"
    elif t == "fill_gaps":
        segs = gap_segments(data["text"])
        out["segments"] = [{"t": s["t"]} if "t" in s else {"gap": s["gap"]} for s in segs]
        out["mode"] = data.get("mode", "input")
        if out["mode"] == "bank":
            bank = [s["alts"][0] for s in segs if "gap" in s and s["alts"]] + list(data.get("extra_words") or [])
            rng.shuffle(bank)
            out["bank"] = bank
    elif t == "matching":
        out["lefts"] = [{"id": p["id"], "text": p["left"]} for p in data["pairs"]]
        rights = [{"id": p["id"], "text": p["right"]} for p in data["pairs"]]
        rights += [{"id": f"x{i + 1}", "text": d} for i, d in enumerate(data.get("distractors") or [])]
        rng.shuffle(rights)
        out["rights"] = rights
    elif t == "word_order":
        tokens = word_tokens(data)
        original = [tk["id"] for tk in tokens]
        for _ in range(6):  # aralashtirilgan tartib asl gap bilan bir xil chiqmasin
            rng.shuffle(tokens)
            if len(tokens) < 2 or [tk["id"] for tk in tokens] != original:
                break
        out["tokens"] = tokens
    elif t == "essay":
        out.update(min_words=data.get("min_words", 0), allow_file=data.get("allow_file", False),
                   placeholder=data.get("placeholder") or "Javobingizni shu yerga yozing…")
    elif t == "speaking":
        out.update(max_seconds=data.get("max_seconds", 120), sample_text=data.get("sample_text", ""))
    return out


def solution(task: dict) -> dict:
    t, data = task["type"], task["data"]
    sol: dict = {"explanation": task.get("explanation") or ""}
    if t in ("single", "multiple", "true_false"):
        sol["correct"] = data["correct"]
    elif t == "short":
        sol["accepted"] = data["accepted"]
    elif t == "fill_gaps":
        sol["gaps"] = [s["alts"][0] if s["alts"] else "" for s in gap_segments(data["text"]) if "gap" in s]
    elif t == "matching":
        sol["pairs"] = {p["id"]: p["id"] for p in data["pairs"]}
    elif t == "word_order":
        sol["sentence"] = (data.get("accepted") or [""])[0]
    return sol


# ---------------------------------------------------------------------------- tekshirish
def is_answered(task: dict, answer: dict | None, has_file: bool = False) -> bool:
    a = answer if isinstance(answer, dict) else {}
    t = task["type"]
    if t == "single":
        return bool(a.get("choice"))
    if t == "multiple":
        return bool(a.get("choices"))
    if t == "true_false":
        return isinstance(a.get("value"), bool)
    if t == "short":
        return bool(str(a.get("text") or "").strip())
    if t == "fill_gaps":
        return any(str(g or "").strip() for g in (a.get("gaps") or []))
    if t == "matching":
        return bool(a.get("pairs"))
    if t == "word_order":
        return bool(a.get("tokens"))
    if t == "essay":
        return bool(str(a.get("text") or "").strip()) or has_file
    if t == "speaking":
        return has_file
    return False


def grade(task: dict, answer: dict | None, has_file: bool = False) -> dict:
    """Natija: score, max, correct (True/False/None — qo'lda tekshiriladi), needs_review, detail."""
    t, data, pts = task["type"], task["data"], float(task.get("points") or 1)
    a = answer if isinstance(answer, dict) else {}
    res = {"score": 0.0, "max": pts, "correct": False, "needs_review": False, "detail": {}}
    if not is_answered(task, a, has_file):
        return res

    if t == "single":
        ok = a.get("choice") == data["correct"]
        res.update(score=pts if ok else 0.0, correct=ok)
    elif t == "multiple":
        chosen, right = set(a.get("choices") or []), set(data["correct"])
        if data.get("partial") and right:
            ratio = max(0.0, (len(chosen & right) - len(chosen - right)) / len(right))
            res.update(score=round(pts * ratio, 2), correct=chosen == right)
        else:
            res.update(score=pts if chosen == right else 0.0, correct=chosen == right)
        res["detail"] = {"right": sorted(chosen & right), "wrong": sorted(chosen - right)}
    elif t == "true_false":
        ok = a.get("value") is data["correct"]
        res.update(score=pts if ok else 0.0, correct=ok)
    elif t == "short":
        cs = data.get("case_sensitive", False)
        given = norm(a.get("text"), cs)
        if any(given == norm(x, cs) for x in data.get("accepted") or []):
            res.update(score=pts, correct=True)
        elif data.get("manual_if_wrong"):
            res.update(correct=None, needs_review=True)
    elif t == "fill_gaps":
        gaps = [s for s in gap_segments(data["text"]) if "gap" in s]
        given = list(a.get("gaps") or [])
        flags = []
        for i, g in enumerate(gaps):
            val = norm(given[i] if i < len(given) else "")
            flags.append(bool(val) and any(val == norm(alt) for alt in g["alts"]))
        good = sum(flags)
        res.update(score=round(pts * good / (len(gaps) or 1), 2), correct=bool(gaps) and good == len(gaps))
        res["detail"] = {"gaps": flags}
    elif t == "matching":
        pairs, chosen = data["pairs"], a.get("pairs") or {}
        flags = {p["id"]: chosen.get(p["id"]) == p["id"] for p in pairs}
        good = sum(flags.values())
        res.update(score=round(pts * good / (len(pairs) or 1), 2), correct=bool(pairs) and good == len(pairs))
        res["detail"] = {"pairs": flags}
    elif t == "word_order":
        tokens = {tk["id"]: tk["text"] for tk in word_tokens(data)}
        sentence = " ".join(tokens.get(str(tid), "") for tid in (a.get("tokens") or []))
        ok = any(norm(sentence) == norm(acc) for acc in data.get("accepted") or [])
        res.update(score=pts if ok else 0.0, correct=ok)
    elif t in MANUAL_TYPES:
        res.update(correct=None, needs_review=True)
    return res


def describe_answer(task: dict, ans: dict | None) -> str:
    """Javobni o'qituvchi va statistika uchun oddiy matnga aylantirish."""
    a = ans if isinstance(ans, dict) else {}
    t, d = task["type"], task["data"]
    if t == "single":
        return next((o["text"] for o in d["options"] if o["id"] == a.get("choice")), "—")
    if t == "multiple":
        chosen = set(a.get("choices") or [])
        return ", ".join(o["text"] for o in d["options"] if o["id"] in chosen) or "—"
    if t == "true_false":
        return {True: "To'g'ri", False: "Noto'g'ri"}.get(a.get("value"), "—")
    if t in ("short", "essay"):
        return (a.get("text") or "").strip() or "—"
    if t == "fill_gaps":
        return " | ".join(str(g or "—") for g in (a.get("gaps") or [])) or "—"
    if t == "matching":
        lefts = {p["id"]: p["left"] for p in d["pairs"]}
        rights = {p["id"]: p["right"] for p in d["pairs"]}
        rights.update({f"x{i + 1}": x for i, x in enumerate(d.get("distractors") or [])})
        return "; ".join(f"{lefts.get(k, '?')} → {rights.get(v, '?')}" for k, v in (a.get("pairs") or {}).items()) or "—"
    if t == "word_order":
        tokens = {tk["id"]: tk["text"] for tk in word_tokens(d)}
        return " ".join(tokens.get(str(x), "") for x in (a.get("tokens") or [])) or "—"
    if t == "speaking":
        return "Ovozli javob"
    return "—"


def describe_solution(task: dict) -> str:
    t, d = task["type"], task["data"]
    if t == "single":
        return next((o["text"] for o in d["options"] if o["id"] == d["correct"]), "")
    if t == "multiple":
        return ", ".join(o["text"] for o in d["options"] if o["id"] in d["correct"])
    if t == "true_false":
        return "To'g'ri" if d["correct"] else "Noto'g'ri"
    if t == "short":
        return " / ".join(d.get("accepted") or [])
    if t == "fill_gaps":
        return " | ".join(solution(task).get("gaps") or [])
    if t == "matching":
        return "; ".join(f"{p['left']} → {p['right']}" for p in d["pairs"])
    if t == "word_order":
        return (d.get("accepted") or [""])[0]
    return ""


# ---------------------------------------------------------------------------- matndan import
TRUE_WORDS = {"to'g'ri", "togri", "ha", "true", "yes", "верно", "да", "1"}
FALSE_WORDS = {"noto'g'ri", "notogri", "yo'q", "yoq", "false", "no", "неверно", "нет", "0"}

IMPORT_HELP = """? Men ... o'qituvchiman.
+ am
- is
- are
* "I" bilan doim "am" ishlatiladi.
# 2

? Braziliya poytaxti — São Paulo.
= noto'g'ri

? O'zbekiston poytaxti qaysi shahar?
= Toshkent | Tashkent

? Bo'sh joylarni to'ldiring
~ I [am] from Uzbekistan. You [are|'re] from Brazil.

? So'zlarni tartiblang
> I am from Uzbekistan

? Juftliklarni toping
I = am
You = are

? O'zingiz haqingizda gapirib bering
! ovozli"""


def _split_blocks(text: str) -> list[list[str]]:
    blocks, cur = [], []
    for raw in (text or "").replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if line.startswith("?"):
            if cur:
                blocks.append(cur)
            cur = [line]
        elif line and cur:
            cur.append(line)
    if cur:
        blocks.append(cur)
    return blocks


def parse_tasks(text: str) -> tuple[list[dict], list[str]]:
    """Matndagi topshiriqlar → [{"type","title","data","points","explanation"}], xatolar ro'yxati."""
    tasks, errors = [], []
    for n, lines in enumerate(_split_blocks(text), start=1):
        title = lines[0].lstrip("?").strip()
        plus, minus, eq, tilde, order, pairs, explain = [], [], [], [], [], [], []
        special, points = None, 1.0
        for line in lines[1:]:
            tag, body = line[:1], line[1:].strip()
            if tag == "+":
                plus.append(body)
            elif tag == "-":
                minus.append(body)
            elif tag == "=":
                eq.append(body)
            elif tag == "~":
                tilde.append(body)
            elif tag == ">":
                order.append(body)
            elif tag == "*":
                explain.append(body)
            elif tag == "!":
                special = body.lower()
            elif tag == "#":
                try:
                    points = min(100.0, max(0.5, float(body.replace(",", ".").split()[0])))
                except (ValueError, IndexError):
                    errors.append(f"{n}-topshiriq: ball noto'g'ri yozilgan: {line}")
            elif " = " in line:
                left, right = line.split(" = ", 1)
                pairs.append({"left": left.strip(), "right": right.strip()})
            else:
                errors.append(f"{n}-topshiriq: tushunilmagan qator: {line}")
        if not title:
            errors.append(f"{n}-topshiriq: savol matni yo'q")
            continue
        task = {"title": title, "points": points, "explanation": " ".join(explain)}
        if special:
            kind = "speaking" if special.startswith(("ovoz", "speak", "audio", "gapir")) else "essay"
            task.update(type=kind, data=normalize_data(kind, {}))
        elif plus or minus:
            if not plus:
                errors.append(f"{n}-topshiriq: to'g'ri javob (+) belgilanmagan")
                continue
            options = [{"id": f"o{i + 1}", "text": t} for i, t in enumerate(plus + minus)]
            correct = [o["id"] for o in options[:len(plus)]]
            kind = "single" if len(plus) == 1 else "multiple"
            task.update(type=kind, data=normalize_data(kind, {"options": options,
                                                              "correct": correct[0] if kind == "single" else correct}))
        elif eq:
            value = eq[0].strip().lower().translate(_APOS)
            if len(eq) == 1 and "|" not in value and value in TRUE_WORDS | FALSE_WORDS:
                task.update(type="true_false", data={"correct": value in TRUE_WORDS})
            else:
                accepted = [a.strip() for e in eq for a in e.split("|") if a.strip()]
                task.update(type="short", data=normalize_data("short", {"accepted": accepted}))
        elif tilde or GAP_RE.search(title):
            gap_text = "\n".join(tilde) if tilde else title
            if not GAP_RE.search(gap_text):
                errors.append(f"{n}-topshiriq: bo'sh joylar [kvadrat qavs] ichida yozilmagan")
                continue
            if not tilde:
                task["title"] = "Bo'sh joylarni to'ldiring"
            task.update(type="fill_gaps", data=normalize_data("fill_gaps", {"text": gap_text}))
        elif order:
            task.update(type="word_order", data=normalize_data("word_order", {"accepted": order}))
        elif pairs:
            if len(pairs) < 2:
                errors.append(f"{n}-topshiriq: moslashtirish uchun kamida 2 juftlik kerak")
                continue
            task.update(type="matching", data=normalize_data("matching", {"pairs": pairs}))
        else:
            errors.append(f"{n}-topshiriq «{title[:40]}»: javob qatorlari yo'q (+, -, =, ~, > yoki A = B)")
            continue
        tasks.append(task)
    if not tasks and not errors:
        errors.append("Matnda birorta ham topshiriq topilmadi. Har bir savol «?» bilan boshlanishi kerak.")
    return tasks, errors


# ---------------------------------------------------------------------------- matn bloklaridagi HTML (XSS himoyasi)
ALLOWED_TAGS = {"p", "br", "b", "strong", "i", "em", "u", "s", "h2", "h3", "h4", "ul", "ol", "li", "blockquote",
                "a", "code", "pre", "table", "thead", "tbody", "tr", "th", "td", "mark", "span", "div", "hr",
                "sub", "sup"}
ALLOWED_ATTRS = {"a": {"href"}, "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan"}}
VOID_TAGS = {"br", "hr"}
DROP_WITH_CONTENT = {"script", "style", "iframe", "object", "embed", "noscript", "template", "svg", "math", "head",
                     "title", "textarea", "select", "button", "form", "frameset", "frame", "applet", "base", "link",
                     "meta"}
RENAME = {"strike": "s", "font": "span", "h1": "h2", "h5": "h4", "h6": "h4"}


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        tag = RENAME.get(tag, tag)
        if tag in DROP_WITH_CONTENT:
            self.skip += 1
            return
        if self.skip or tag not in ALLOWED_TAGS:
            return
        parts = []
        for key, value in attrs:
            if key not in ALLOWED_ATTRS.get(tag, set()) or value is None:
                continue
            if key == "href":
                value = safe_url(value)
                if not value:
                    continue
            if key in ("colspan", "rowspan") and not (value.isdigit() and int(value) <= 50):
                continue
            parts.append(f' {key}="{escape(value, quote=True)}"')
        if tag == "a":
            parts.append(' target="_blank" rel="noopener noreferrer"')
        self.out.append(f"<{tag}{''.join(parts)}>")
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        tag = RENAME.get(tag, tag)
        if tag in DROP_WITH_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in ALLOWED_TAGS or tag in VOID_TAGS or tag not in self.stack:
            return
        while self.stack:
            top = self.stack.pop()
            self.out.append(f"</{top}>")
            if top == tag:
                break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(escape(data, quote=False))

    def result(self) -> str:
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def clean_html(html: str | None, max_len: int = 200_000) -> str:
    if not html:
        return ""
    p = _Sanitizer()
    p.feed(str(html)[:max_len])
    p.close()
    return p.result().strip()
