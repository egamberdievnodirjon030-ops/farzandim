"""Suhbatni o'zimizning serverda baholash: tashqi AI ham, API kaliti ham kerak emas.

Bu katta til modeli emas, ochiq qoidalar to'plami. Sotuv suhbatida bo'lishi kerak bo'lgan ishlar (salomlashish,
maqsadini so'rash, narxni aytish, e'tirozga javob, aniq kun va soat…) matndan qidiriladi, gapirish ulushi, tezligi va
ovoz jonliligi yozuvdan o'lchanadi. Har ball nimadan chiqqani «why» da yoziladi — shuning uchun uni tekshirsa bo'ladi.

Matn nutqdan avtomatik olingani uchun so'zlar xato yozilgan bo'lishi mumkin: solishtirish o'zak bo'yicha va bitta harf
farqiga chidamli. Natija ``callai.SCHEMA`` ko'rinishida — bot, panel va lid kartasi uchun Claude tahlili bilan bir xil.

O'rganish (``fit``): rahbar suhbatlarga o'z balini qo'yib borsa, mezonlar vazni shunga moslashadi.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from itertools import pairwise
from typing import Any

from ..textutil import norm

MIN_RATINGS = 10  # shuncha baho yig'ilguncha vaznlar o'zgarmaydi
SHRINK = 12.0  # odatdagi vaznlar nechta bahoga teng «ishonch» bilan turadi: kam baho natijani keskin burib yubormasin


# ================================================================ matndan qidirish
@lru_cache(maxsize=4096)
def _pat(p: str) -> tuple[tuple[str, bool], ...]:
    """«sinov dars» → [("sinov", False), ("dars", False)]; so'z oxirida $ — aynan shu so'z, qo'shimchasiz."""
    out = []
    for w in p.split():
        n = norm(w).replace(" ", "")
        if n:
            out.append((n, w.endswith("$")))
    return tuple(out)


def _near(a: str, b: str) -> bool:
    """Bitta harf almashgan, tushgan yoki qo'shilgan."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    i = 0
    while i < min(la, lb) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


@lru_cache(maxsize=65536)
def _word(tok: str, stem: str, exact: bool) -> bool:
    if exact:
        return tok == stem
    if tok.startswith(stem):
        return True
    n = len(stem)
    return n >= 7 and len(tok) >= n - 1 and any(_near(tok[:k], stem) for k in (n - 1, n, n + 1))


def find(tokens: list[str], pats: tuple[str, ...]) -> str | None:
    """Birinchi mos kelgan ibora (yoki None). Ibora so'zlari orasida bittagacha boshqa so'z bo'lishi mumkin."""
    for p in pats:
        stems = _pat(p)
        if not stems:
            continue
        for i, t in enumerate(tokens):
            if not _word(t, *stems[0]):
                continue
            j, ok = i, True
            for st in stems[1:]:
                k = next((k for k in (j + 1, j + 2) if k < len(tokens) and _word(tokens[k], *st)), None)
                if k is None:
                    ok = False
                    break
                j = k
            if ok:
                return p
    return None


Q_WORDS = ("nima", "qanday", "qancha", "necha", "qachon", "qayer", "kim$", "kimga", "nega$", "qaysi", "qanaqa", "qale", "как", "что$",
           "когда", "зачем", "сколько")


def is_question(raw: str, tokens: list[str]) -> bool:
    if "?" in raw:
        return True
    if any(_word(t, *_pat(q)[0]) for t in tokens for q in Q_WORDS):
        return True
    # «…mi» yuklamasi: «bormi», «qulaymi», «olasizmi», «bilasizmi»
    return any(len(t) >= 5 and t.endswith(("mi", "misiz", "mikan")) and t not in ("hami", "kami", "yarmi", "resmi", "rasmi") for t in tokens)


HELLO = ("assalom", "salom", "va alaykum", "здравств", "алло", "hello", "xayrli kun", "xayrli kech")
SCHOOL = ("lisan", "akademiya", "academy", "academi", "o'quv markaz", "maktab", "ingliz tili markaz")
NAME_SAY = ("ismim", "men ismim", "otim", "menejer")
CONVENIENT = ("qulay", "vaqtingiz bor", "bezovta qil", "gaplasha ol", "gaplashsa bo'l", "gaplashsak bo'l", "band emas", "bir daqiqa vaqt",
              "удобно")
ASK_NAME = ("ismingiz", "kim bilan gaplash")

NEEDS: dict[str, tuple[str, tuple[str, ...]]] = {
    "goal": ("maqsadini", ("maqsad", "nima uchun", "nega", "nimaga kerak", "nima sabab", "qayerda ishlat", "nimaga o'rgan")),
    "level": ("darajasini", ("daraja", "bilasiz", "o'qigan", "gapira ol", "tushuna ol", "tushunasiz", "o'rganganmi", "avval ingliz",
                             "level", "урoвень")),
    "time": ("bo'sh vaqtini", ("qaysi vaqt", "qaysi kun", "qachon bo'sh", "soat necha", "qaysi payt", "vaqtingiz qachon", "haftada necha",
                               "kechqurun", "ertalab")),
    "life": ("ish joyini", ("ishla", "kasb", "qaysi shtat", "yasha", "qachon kel", "necha yil", "farzand", "bola")),
    "when": ("muddatini", ("qachongacha", "imtihon qachon", "qachon topshir", "qachon boshla", "tezroq kerak", "intervyu", "muddat")),
}
NEED_ASK = {
    "goal": ("Avval mijozga til nima uchun kerakligini so'rang", "Ingliz tili sizga birinchi navbatda nima uchun kerak?"),
    "level": ("Hozirgi darajasini so'rang", "Hozir inglizcha gaplashsa tushunasizmi, oldin o'qiganmisiz?"),
    "time": ("Qaysi vaqtlari bo'shligini so'rang", "Haftaning qaysi kunlari va soat nechalarda bo'shsiz?"),
    "life": ("Ishi va hayoti haqida so'rang: taklifni shunga bog'laysiz", "Hozir qayerda ishlaysiz, u yerda ingliz tili ko'p kerak bo'ladimi?"),
    "when": ("Qachongacha kerakligini so'rang", "Imtihon yoki ish uchun qachongacha gapira olishingiz kerak?"),
}
TOPICS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("truck", "haydovchilik va CDL uchun ingliz tili", ("cdl", "haydovchi", "truck", "trak", "inspektor", "yuk mashina", "дальнобой")),
    ("citizen", "fuqarolik imtihoni uchun ingliz tili", ("fuqaro", "sitizen", "citizen", "pasport imtihon", "grajdan")),
    ("nursing", "tibbiyot va hamshiralik uchun ingliz tili", ("hamshira", "nurse", "nursing", "shifokor", "tibbiyot", "cna")),
    ("kids", "farzandi uchun ingliz tili", ("farzandim", "bolam", "o'g'lim", "qizim", "bolalarim")),
    ("work", "ish uchun ingliz tili", ("ishim", "ishda", "ishxona", "ish topish", "biznes", "mijozlar")),
    ("study", "o'qish uchun ingliz tili", ("universitet", "kolej", "college", "ielts", "toefl", "o'qishga kir")),
    ("life", "kundalik hayot uchun ingliz tili", ("kundalik", "gaplashish", "gapirish", "do'kon", "do'xtir", "muloqot")),
)
COURSE = ("kurs", "dastur", "dars", "o'qituvchi", "ustoz")
PRICE = ("dollar", "narx", "to'lov", "summa", "chegirma", "доллар")
MONEY = ("dollar", "доллар", "so'm$", "ming so'm")
FORMAT = ("onlayn", "online", "yakka", "individual", "haftasiga", "haftada", "daqiqa", "guruh", "zoom", "platforma")
BENEFIT = ("shuning uchun sizga", "sizga mos", "aynan sizga", "aynan shu", "maqsadingiz", "sizning holat")
TRIAL = ("sinov dars", "sinab ko'r", "bepul dars", "trial", "birinchi dars", "пробн")
PAY = ("to'layman", "to'lov qil", "to'lab qo'y", "karta raqam", "zelle", "to'lasam", "to'lavoray", "pul o'tkaz")
CALLBACK = ("qayta qo'ng'iroq", "qayta aloqa", "keyin tel", "telefon qilaman", "tel qilaman", "qo'ng'iroq qilaman", "aloqaga chiq", "bog'lanaman",
            "qayta bog'lan", "keyinroq gaplash")
YES = ("ha$", "mayli", "bo'ladi", "xo'p", "albatta", "kelishdik", "yaxshi", "zo'r", "roziman", "ok$", "okey", "хорошо", "давайте")
NO = ("kerak emas", "qiziqmayman", "istamayman", "xohlamayman", "yo'q rahmat", "boshqa tel qilmang", "o'chirib tashlang", "не надо")
SEND = ("yubora", "havola", "link", "yozib qo'y", "yozdim", "belgilab qo'y", "telegram", "eslatib")
DATE = ("ertaga", "indin", "bugun", "dushanba", "seshanba", "chorshanba", "payshanba", "juma$", "jumada", "juma kun", "shanba", "yakshanba",
        "kelasi hafta", "завтра")
OBJ: dict[str, tuple[str, tuple[str, ...]]] = {
    "price": ("Qimmat", ("qimmat", "pulim yo'q", "pul yo'q", "arzon", "imkonim yo'q", "дорого")),
    "think": ("O'ylab ko'raman, maslahatlashaman", ("o'ylab ko'r", "o'ylab ol", "maslahat", "erim bilan", "xotinim bilan", "подумаю")),
    "time": ("Vaqtim yo'q", ("vaqtim yo'q", "vaqt yo'q", "bandman", "band edim", "ulgurmayman", "vaqt topolma", "нет времени")),
    "trust": ("Foyda berishiga ishonmayapti", ("ishonma", "kafolat", "aldash", "boshqa joyda o'qi", "foydasi yo'q", "natija bo'lma")),
    "later": ("Hozir emas, keyinroq", ("keyinroq", "hozircha yo'q", "hozir emas", "keyin ko'ra", "потом")),
}
OBJ_SAY = {
    "price": "Tushunaman. Solishtirib ko'ring: darslar yakkama-yakka, vaqtini o'zingiz tanlaysiz. Avval bepul sinov darsida ko'ring, keyin qaror qilasiz.",
    "think": "Albatta o'ylab ko'ring. Aytingchi, nimasi ko'proq o'ylantiryapti: narximi, vaqtimi yoki foyda berishimi?",
    "time": "Tushunaman, ko'p o'quvchimiz ishlaydi. Dars vaqtini o'zingiz tanlaysiz va ko'chira olasiz. Haftada ikki marta kechqurun bo'lsa-chi?",
    "trust": "To'g'ri so'rayapsiz. Shuning uchun birinchi dars bepul: ustozni va darsni o'zingiz ko'rib, keyin qaror qilasiz.",
    "later": "Xo'p bo'ladi. Qachon qulay bo'ladi? O'sha kuni o'zim qo'ng'iroq qilaman.",
}
ARGUE = ("bepul", "sinov", "chegirma", "bo'lib to'la", "o'zingiz tanla", "natija", "o'quvchimiz", "o'quvchilarimiz", "kafolat", "foyda", "tushunaman",
         "to'g'ri aytasiz", "haqsiz")
POLITE = ("rahmat", "iltimos", "marhamat", "albatta", "bemalol", "xursand", "kechiras", "uzr", "sog' bo'ling", "omad")
RUDE = ("ahmoq", "jinni", "nima deyapsan", "eshitmayapsanmi", "tushunmaysan", "bezor", "jahlim", "tentak")
SEN = ("sen$", "senga$", "sening$", "seni$", "sanga$", "san$")
FILLER = ("e$", "ee$", "em$", "mm$", "haligi", "anaqa", "anavi", "xullas", "nu$", "tak$", "koroche", "shunaqa", "tipa")
VOICEMAIL = ("voicemail", "voice mail", "leave a message", "leave your message", "after the tone", "not available", "is unavailable", "автоответчик",
             "abonent", "oставьте")
SERVICE = ("darsim", "ustozim", "o'qituvchim", "jadvalim", "darsimni", "to'lovim", "keyingi darsim")


class Side:
    """Bir tomonning gaplari: qatorlar, so'zlar va qidirish."""

    def __init__(self, rows: list[dict]):
        self.rows = rows
        self.tok = [x["k"] for x in rows]
        self.all = [t for x in self.tok for t in x]

    def has(self, pats: tuple[str, ...], rows: list[int] | None = None) -> bool:
        return self.where(pats, rows) is not None

    def where(self, pats: tuple[str, ...], rows: list[int] | None = None) -> dict | None:
        """Ibora aytilgan qator."""
        for i in range(len(self.rows)) if rows is None else rows:
            if find(self.tok[i], pats):
                return self.rows[i]
        return None

    def count(self, pats: tuple[str, ...]) -> int:
        return sum(any(_word(t, *_pat(p)[0]) for p in pats) for t in self.all)


def _cut(s: str, n: int = 90) -> str:
    s = s.strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def who_is_manager(lines: list[dict], metrics: dict, outgoing: bool, manager: str = "") -> tuple[str | None, float]:
    """Matnga qarab menejerni topadi: (so'zlovchi, ishonch 0–1). Maktabni aytgan, kurs, narx va sinovni taklif qilgan odam."""
    by = metrics.get("by") or {}
    if len(by) < 2:
        return None, 0.0
    names = [t for t in norm(manager).split() if len(t) >= 3]
    pts: dict[str, float] = {}
    for s in by:
        side = Side([{**x, "k": norm(x["x"]).split()} for x in lines if x["s"] == s])
        early = [i for i, x in enumerate(side.rows) if x["t"] <= 60]
        p = 3.0 * side.has(SCHOOL, early) + 1.5 * side.has(CONVENIENT, early) + 2.0 * side.has(TRIAL) + 1.0 * side.has(FORMAT)
        p += 1.5 * side.has(("darslarimiz", "kursimiz", "ustozlarimiz", "bizda", "o'quvchilarimiz")) + 1.0 * side.has(SEND)
        p += 3.0 * any(_word(t, n, False) for i in early for t in side.tok[i] for n in names)
        p += min(2.0, 0.4 * sum(is_question(x["x"], x["k"]) for x in side.rows))
        p -= 2.0 * side.has(PAY) + 1.5 * any(side.has(v[1]) for v in OBJ.values())
        p -= 1.0 * side.has(("qancha turadi", "narxi qancha", "qancha bo'ladi", "o'rganmoqchi", "o'qimoqchi"))
        p += 0.5 * (by[s].get("pct", 0) > 50)
        pts[s] = p
    if lines and outgoing is False:
        pts[lines[0]["s"]] = pts.get(lines[0]["s"], 0) + 0.5  # kiruvchida trubkani menejer ko'taradi va birinchi gapiradi
    best, second = sorted(pts, key=lambda s: -pts[s])[:2]
    gap = pts[best] - pts[second]
    return (best if gap >= 1 else None), round(min(1.0, max(0.0, gap / 6)), 2)


def _up(s: str) -> str:
    return s[:1].upper() + s[1:]


def _join(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " va " + xs[-1] if xs else ""


def _steps(items: list[tuple[int, Any, str, str]]) -> tuple[int, str]:
    """[(ball, bajarildimi, qilingani, qilinmagani)] → (jami, izoh)."""
    s = sum(p for p, ok, _, _ in items if ok)
    done, miss = [d for _, ok, d, _ in items if ok and d], [m for _, ok, _, m in items if not ok and m]
    text = (_up(_join(done)) + "." if done else "") + (" " if done and miss else "") + (_up(_join(miss)) + "." if miss else "")
    return s, text


def score(lines: list[dict], metrics: dict, manager: str | None, *, outgoing: bool = True, manager_name: str = "", client: str = "",
          studying: bool = False) -> dict:
    """Suhbat → natija (callai.SCHEMA ko'rinishida). ``manager`` — menejer bo'lgan so'zlovchi («A»/«B») yoki None."""
    rows = [{**x, "k": norm(x["x"]).split()} for x in lines]
    by, voice = metrics.get("by") or {}, metrics.get("voice") or {}
    everyone = Side(rows)
    total = max((x["e"] for x in rows), default=0) or 1
    empty = {"kind": "not_conversation", "manager": manager or "unknown", "outcome": "none", "criteria": {}, "client_need": "", "objections": [],
             "next_step": "", "strengths": [], "advice": [], "wrong_facts": [], "engine": "local"}
    if len(everyone.all) < 15 or (len(everyone.all) < 60 and everyone.has(VOICEMAIL)):
        return {**empty, "summary_uz": "Avtojavob yoki deyarli gap bo'lmagan yozuv."}
    if len(by) < 2:
        return {**empty, "summary_uz": "Yozuvda faqat bitta odam gapirgan, suhbat bo'lmagan."}
    if manager not in by:
        return {**empty, "kind": "sales", "outcome": _outcome(everyone, everyone, rows, total)[0], "manager": "unknown", "summary_uz":
                "Yozuvda qaysi ovoz menejerniki ekani aniqlanmadi. Suhbat oynasida «Menejer kim?» ni belgilang, shunda ball chiqadi."}
    me, cl = Side([x for x in rows if x["s"] == manager]), Side([x for x in rows if x["s"] != manager])
    kind = "service" if studying or cl.has(SERVICE) else "sales"
    crit: dict[str, dict] = {}
    todo: list[tuple[int, str, str]] = []  # (yo'qotilgan ball × vazn, tavsiya, tayyor gap)
    good: list[tuple[str, str]] = []  # (qisqa nomi, menejerning o'ziga gap)

    # — tanishuv: birinchi daqiqa
    first = [i for i, x in enumerate(me.rows) if x["t"] <= max(60, total * 0.15)] or [0]
    names = [t for t in norm(manager_name).split() if len(t) >= 3]
    cname = [t for t in norm(client).split() if len(t) >= 3 and not t.isdigit()]
    said_me = me.has(NAME_SAY, first) or any(_word(t, n, False) for i in first for t in me.tok[i] for n in names)
    said_cl = any(_word(t, n, False) for t in me.all for n in cname[:1]) or me.has(ASK_NAME)
    hello, school, ok_now = me.has(HELLO, first), me.has(SCHOOL, first), me.has(CONVENIENT, first) or not outgoing
    s, why = _steps([(25, hello, "salomlashdi", "salomlashmadi"), (25, school, "maktabni aytdi", "maktab nomini aytmadi"),
                     (15, said_me, "o'zini tanitdi", "ismini aytmadi"),
                     (20, ok_now, "gaplashishga qulaymi deb so'radi" if outgoing else "", "gaplashishga qulaymi deb so'ramadi"),
                     (15, said_cl, "mijozga ismi bilan murojaat qildi", "mijozning ismini ishlatmadi")])
    crit["contact"] = {"score": s, "why": why}
    if s >= 80:
        good.append(("Suhbatni to'g'ri boshladi", "Suhbatni to'g'ri boshladingiz"))
    elif not (school and said_me):
        todo.append(((100 - s) * 10, "Boshida ismingiz va maktab nomini ayting",
                     f"Assalomu alaykum, men {manager_name.split()[0] if manager_name else '…'}, Lisan Academy'dan. Hozir gaplashishga qulaymi?"))
    elif not ok_now:
        todo.append(((100 - s) * 10, "Gaplashishga qulaymi deb so'rang", "Hozir 3–4 daqiqa gaplashishga vaqtingiz bormi?"))

    # — ehtiyoj: menejerning savollari qaysi mavzularda
    asks = [i for i, x in enumerate(me.rows) if is_question(x["x"], x["k"]) and not find(x["k"], CONVENIENT)]
    got = [k for k, (_, p) in NEEDS.items() if me.has(p, asks)]
    told = [t for t, _, p in TOPICS if cl.has(p)]
    nq = len(asks)
    s = min(100, 19 * len(got) + round(min(nq, 6) / 6 * 24)) if (got or nq) else 0
    crit["needs"] = {"score": s, "why": (f"{nq} ta savol berdi. " if nq else "Savol bermadi. ")
                     + (f"{_join([NEEDS[k][0] for k in got]).capitalize()} so'radi. " if got else "")
                     + (f"{_join([NEEDS[k][0] for k in NEEDS if k not in got][:3]).capitalize()} so'ramadi." if len(got) < 4 else "")}
    if s >= 75:
        good.append(("Ehtiyojni savollar bilan aniqladi", "Mijoz ehtiyojini savollar bilan aniqladingiz"))
    else:
        k = next((k for k in ("goal", "level", "time", "when", "life") if k not in got), "goal")
        todo.append(((100 - s) * 20, *NEED_ASK[k]))

    # — taklif
    topic = next(((t, n, p) for t, n, p in TOPICS if t in told), None)
    linked = bool(topic and me.has(topic[2])) or me.has(BENEFIT)
    price = any(find(x["k"], MONEY) or "$" in x["x"] or (find(x["k"], ("narx", "to'lov")) and any(t.isdigit() for t in x["k"])) for x in me.rows)
    course, trial, fmt = me.has(COURSE), me.has(TRIAL), me.has(FORMAT)
    if kind == "service" and not (price or trial):
        crit["offer"] = {"score": None, "why": ""}
    else:
        s, why = _steps([(15, course, "kursni aytdi", "kurs haqida aytmadi"), (20, price, "narxni aytdi", "narxni aniq aytmadi"),
                         (20, fmt, "darslar qanday o'tishini aytdi", "darslar qanday o'tishini aytmadi"),
                         (25, linked, "taklifni mijozning maqsadiga bog'ladi", "taklifni mijozning maqsadiga bog'lamadi"),
                         (20, trial, "sinov darsini taklif qildi", "sinov darsini taklif qilmadi")])
        crit["offer"] = {"score": s, "why": why}
        if s >= 80:
            good.append(("Kursni to'liq tushuntirdi", "Kursni to'liq tushuntirdingiz"))
        elif not trial:
            todo.append(((100 - s) * 15, "Bepul sinov darsini taklif qiling",
                         "Avval bepul sinov darsida ko'ring: ustoz darajangizni aniqlab beradi. Qaysi kuni qulay?"))
        elif not linked:
            goal = topic[1] if topic else "ish va kundalik hayot uchun ingliz tili"
            todo.append(((100 - s) * 15, "Taklifni mijozning maqsadiga bog'lang", f"Sizga {goal} kerak ekan, darslar aynan shunga qarab tuziladi."))
        elif not price:
            todo.append(((100 - s) * 15, "Narxni o'zingiz ayting, so'rashini kutmang", "Dars narxi va chegirmani hozir aytib qo'yay, solishtirib olasiz."))

    # — e'tirozlar: mijoz gapi → menejerning keyingi gaplari
    objections, pts, last = [], [], ""
    for i, x in enumerate(rows):
        if x["s"] == manager:
            continue
        k = next((k for k, (_, p) in OBJ.items() if find(x["k"], p)), None)
        if not k or k == last:
            continue
        last = k
        reply: list[dict] = []
        for y in rows[i + 1:i + 6]:
            if y["s"] == manager:
                reply.append(y)
            elif any(find(y["k"], p) for _, p in OBJ.values()):
                break
        n = sum(len(y["k"]) for y in reply)
        asked, argued = any(is_question(y["x"], y["k"]) for y in reply), any(find(y["k"], ARGUE) for y in reply)
        v = 10 if n < 5 else 40 + 30 * asked + 30 * argued
        pts.append(v)
        objections.append({"text": _cut(x["x"]), "handled": v >= 70, "k": k})
    if pts:
        s, bad = round(sum(pts) / len(pts)), [o for o in objections if not o["handled"]]
        crit["objections"] = {"score": s, "why": f"{len(pts)} ta e'tiroz bo'ldi, "
                              + ("hammasiga" if not bad else "hech biriga" if len(bad) == len(pts) else f"{len(pts) - len(bad)} tasiga")
                              + (" savol yoki dalil bilan javob bermadi." if len(bad) == len(pts) else " savol yoki dalil bilan javob berdi.")}
        if bad:
            todo.append(((100 - s) * 15, f"«{OBJ[bad[0]['k']][0]}» deganda sababini so'rang va dalil keltiring", OBJ_SAY[bad[0]["k"]]))
        else:
            good.append(("E'tirozlarga dalil bilan javob berdi", "E'tirozlarga dalil bilan javob berdingiz"))
    else:
        crit["objections"] = {"score": None, "why": ""}

    # — keyingi qadam: suhbatning oxirgi qismi
    outcome, plan = _outcome(me, cl, rows, total)
    tail = [i for i, x in enumerate(me.rows) if x["e"] >= total * 0.55]
    ctail = [i for i, x in enumerate(cl.rows) if x["e"] >= total * 0.55]
    step = me.has(TRIAL + CALLBACK + PAY, tail) or cl.has(TRIAL + CALLBACK + PAY, ctail)
    when = _when(me, tail) or _when(cl, ctail)
    s, why = _steps([(40, step, "keyingi qadamni aytdi", "keyingi qadam kelishilmadi"),
                     (35, bool(when), "kun yoki soat kelishildi", "kun va soat aytilmadi"),
                     (25, me.has(SEND, tail), "havola yoki eslatma va'da qildi", "")])
    if outcome == "refused":
        crit["next_step"] = {"score": None, "why": ""}
    else:
        crit["next_step"] = {"score": s, "why": why}
        if s >= 75:
            good.append(("Suhbatni aniq kelishuv bilan tugatdi", "Suhbatni aniq kelishuv bilan tugatdingiz"))
        else:
            todo.append(((100 - s) * 10, "Suhbatni aniq kun va soat bilan tugating", "Payshanba soat 19:00 qulaymi? Yozib qo'yaman va botga havola yuboraman."
                         if not when else "Demak, kelishdik. Hozir botga havola yuboraman, o'sha yerdan kirasiz."))

    # — ohang: so'zlar va ovozning o'zi
    v = voice.get(manager) or {}
    s, notes = 70, []
    p = me.count(POLITE)
    s += min(18, 6 * p)
    notes.append("xushmuomala so'zlar ishlatdi" if p >= 2 else "xushmuomala so'zlar kam")
    if me.has(RUDE):
        s -= 40
        notes.append("qo'pol gap bor")
    if me.count(SEN) >= 3:
        s -= 15
        notes.append("mijozga «sen» deb gapirdi")
    lively = v.get("lively")  # ovoz balandligi o'zgarishi, yarim tonda
    if lively is not None:
        s += 12 if lively >= 2.6 else 4 if lively >= 1.8 else -10
        notes.append("ovozi jonli" if lively >= 2.6 else "ovozi o'rtacha jonli" if lively >= 1.8 else "ovozi bir xil, sustroq")
    if (n := v.get("cuts") or 0) >= 4:
        s -= min(20, 4 * (n - 3))
        notes.append(f"mijozning gapini {n} marta bo'ldi")
    crit["tone"] = {"score": max(0, min(100, s)), "why": _up(_join(notes)) + "."}
    if s < 60:
        todo.append(((100 - s) * 10, "Jonliroq va iliqroq gapiring", "Qo'ng'irog'imizga javob berganingiz uchun rahmat! Sizga qanday yordam bera olaman?"))

    # — nutq: tezlik, uzun monolog, ortiqcha so'zlar
    x, notes, s = by[manager], [], 100
    wpm, long = x.get("wpm"), x.get("longest") or 0
    if wpm:
        if wpm > 175:
            s -= min(35, round((wpm - 175) * 0.8))
            notes.append(f"tez gapirdi ({wpm} so'z/daqiqa)")
        elif wpm < 85:
            s -= min(25, round((85 - wpm) * 0.8))
            notes.append(f"sekin gapirdi ({wpm} so'z/daqiqa)")
        else:
            notes.append("tezligi me'yorda")
    if long > 45:
        s -= min(30, round((long - 45) / 2))
        notes.append(f"{int(long)} soniya to'xtamay gapirdi")
        todo.append(((100 - s) * 10 + 200, "Uzun gapni bo'lib, orasida savol bering", "Shu joyigacha tushunarlimi, savolingiz bormi?"))
    fill = 100 * me.count(FILLER) / max(1, len(me.all))
    if fill > 3:
        s -= min(20, round((fill - 3) * 4))
        notes.append("ortiqcha so'zlar ko'p («haligi», «anaqa»)")
    crit["clarity"] = {"score": max(0, s), "why": _up(_join(notes)) + "." if notes else ""}

    todo.sort(key=lambda t: -t[0])
    need = _up(topic[1]) if topic else ""
    if topic and (q := cl.where(topic[2])):
        need += f": «{_cut(q['x'], 110)}»"
    summ = []
    if topic:
        summ.append(f"Mijozga {topic[1]} kerak.")
    if good:
        summ.append(_cut(" ".join(g + "." for _, g in good[:2]), 300))
    if todo and todo[0][0] >= 300:
        summ.append(f"Birinchi navbatda: {todo[0][1][0].lower()}{todo[0][1][1:]}.")
    return {"kind": kind, "manager": manager, "outcome": outcome, "criteria": crit, "client_need": need,
            "objections": [{"text": o["text"], "handled": o["handled"]} for o in objections[:6]], "next_step": plan if outcome != "refused" else "",
            "strengths": [g for g, _ in good[:3]], "advice": [{"what": w, "phrase": f} for _, w, f in todo[:3]], "wrong_facts": [],
            "summary_uz": " ".join(summ) or "Suhbat baholandi.", "engine": "local"}


_NUM = ("bir", "iki", "uch", "tort", "besh", "olti", "yeti", "sakiz", "toqiz", "on")


def _when(side: Side, rows: list[int]) -> dict | None:
    """Kun yoki soat aytilgan qator: «payshanba», «ertaga», «soat yettiga», «19:00»."""
    for i in rows:
        t, raw = side.tok[i], side.rows[i]["x"]
        hour = any(a.startswith("soat") and (b[0].isdigit() or b.startswith(_NUM)) for a, b in pairwise(t))
        if find(t, DATE) or hour or re.search(r"\b\d{1,2}[:.]\d\d\b", raw):
            return side.rows[i]
    return None


def _outcome(me: Side, cl: Side, rows: list[dict], total: float) -> tuple[str, str]:
    """Suhbat nima bilan tugadi va kelishilgan qadam (iqtibos)."""
    late = lambda side, frac=0.5: [i for i, x in enumerate(side.rows) if x["e"] >= total * frac]
    yes = cl.has(YES, late(cl))
    when = _when(me, late(me)) or _when(cl, late(cl))
    plan = _cut(when["x"], 120) if when else ""
    if cl.has(NO, late(cl)):
        return "refused", ""
    if cl.has(PAY, late(cl)) and yes:
        return "payment_agreed", plan
    if (me.has(TRIAL, late(me)) or cl.has(TRIAL, late(cl))) and when and yes:
        return "trial_booked", plan
    if cl.has(OBJ["think"][1], late(cl, 0.4)):
        return "thinking", plan
    if me.has(CALLBACK, late(me)) or cl.has(CALLBACK, late(cl)):
        return "callback", plan
    if me.has(PRICE) or me.has(COURSE):
        return "info_given", plan
    return "none", ""


# ================================================================ rahbar bahosidan o'rganish
def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [[*row, b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (m[i][n] - sum(m[i][k] * x[k] for k in range(i + 1, n))) / m[i][i]
    return x


def vector(parts: dict[str, int | None], base: dict[str, float]) -> list[float] | None:
    """Mezonlar bali → to'liq vektor. Suhbatda bo'lmagan mezon o'rniga qolganlarining vaznli o'rtachasi (jami o'zgarmaydi)."""
    got = {k: parts[k] for k in base if parts.get(k) is not None}
    w = sum(base[k] for k in got)
    if not w:
        return None
    avg = sum(base[k] * v for k, v in got.items()) / w
    return [float(got.get(k, avg)) for k in base]


def _ridge(xs: list[list[float]], ys: list[float], w0: list[float]) -> tuple[list[float], float]:
    """Odatdagi vaznlarga tortilgan chiziqli regressiya: ball = Σ w·mezon + b."""
    n = len(w0) + 1
    # 100 ballik shkala: qo'shimcha had (b) ham vaznlar bilan bir xil tartibda bo'lsin
    rows = [[v / 100 for v in x] + [0.1] for x in xs]
    err = [y / 100 - sum(a * w for a, w in zip(r, w0, strict=False)) for r, y in zip(rows, ys, strict=True)]
    lam = SHRINK * 0.05
    a = [[sum(r[i] * r[j] for r in rows) + (lam if i == j else 0) for j in range(n)] for i in range(n)]
    d = _solve(a, [sum(r[i] * e for r, e in zip(rows, err, strict=True)) for i in range(n)])
    return [max(0.0, w + x) for w, x in zip(w0, d, strict=False)], d[-1] * 10


def predict(model: dict, x: list[float]) -> float:
    return max(0.0, min(100.0, sum(w * v for w, v in zip(model["w"], x, strict=True)) + model["b"]))


def fit(samples: list[tuple[dict[str, int | None], float]], base: dict[str, float]) -> dict:
    """Rahbar baholari → {"n", "w", "b", "was", "now", "on"}.

    ``was``/``now`` — rahbar bahosidan o'rtacha farq (ball): odatdagi vaznlar bilan va o'rgangandan keyin. ``now`` har
    bahoni o'zi qatnashmagan modelda tekshirib olinadi (bittasi chiqarib tashlanadi) — yodlab olgani hisobga o'tmaydi.
    O'rgangani odatdagidan yaxshi chiqmasa, ishlatilmaydi (on=False).
    """
    tot = sum(base.values())
    w0 = [v / tot for v in base.values()]
    data = [(x, y) for p, y in samples if (x := vector(p, base)) is not None]
    out: dict = {"n": len(data), "w": w0, "b": 0.0, "was": None, "now": None, "on": False}
    if not data:
        return out
    out["was"] = round(sum(abs(sum(a * b for a, b in zip(w0, x, strict=True)) - y) for x, y in data) / len(data), 1)
    if len(data) < MIN_RATINGS:
        return out
    miss = 0.0
    for i, (x, y) in enumerate(data):
        rest = data[:i] + data[i + 1:]
        w, b = _ridge([r[0] for r in rest], [r[1] for r in rest], w0)
        miss += abs(predict({"w": w, "b": b}, x) - y)
    out["now"] = round(miss / len(data), 1)
    if out["now"] < out["was"]:
        w, b = _ridge([r[0] for r in data], [r[1] for r in data], w0)
        out.update(w=[round(v, 4) for v in w], b=round(b, 2), on=True)
    return out


# ================================================================ menejer ovozini tanish
def cosine(a: list[float], b: list[float]) -> float:
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b, strict=False)) / (na * nb) if na and nb and len(a) == len(b) else 0.0


def same_voice(profile: dict | None, voices: dict[str, list[float]]) -> str | None:
    """Menejerning yodlangan ovozi qaysi so'zlovchiga o'xshaydi. Farqi aniq bo'lmasa — None (matnga qarab topiladi)."""
    if not profile or not profile.get("v") or len(voices) < 2:
        return None
    sims = sorted(((cosine(profile["v"], v), s) for s, v in voices.items()), reverse=True)
    # telefon sifatidagi sinov suhbatlarida: o'sha odam 0.82–0.95, boshqasi 0.10–0.76
    return sims[0][1] if sims[0][0] >= 0.55 and sims[0][0] - sims[1][0] >= 0.08 else None


def learn_voice(profile: dict | None, v: list[float]) -> dict:
    """Ovoz namunasi — oxirgi suhbatlarning silliq o'rtachasi."""
    n = math.sqrt(sum(x * x for x in v)) or 1
    v = [x / n for x in v]
    if not profile or len(profile.get("v") or []) != len(v):
        return {"v": [round(x, 4) for x in v], "n": 1}
    k = max(0.1, 1 / (profile["n"] + 1))
    return {"v": [round(a * (1 - k) + b * k, 4) for a, b in zip(profile["v"], v, strict=True)], "n": profile["n"] + 1}
