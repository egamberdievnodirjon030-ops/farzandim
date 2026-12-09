"""Eski o'quvchilar jadvali (Excel) → panelning «O'quvchilarni jadvaldan ko'chirish» formati.

    python scripts/convert_old_roster.py eski.xlsx yangi.xlsx

Kutilgan ustunlar (1-qator sarlavha, tartib bo'yicha): o'quvchi | kurs nomi | summa $ | nechta darsga | h.nech kun |
dars kunlari | dars soati (O'zbekiston vaqti) | darajasi | to'lov sanasi | eslatma sanasi | tugash sanasi | teacher |
to'lov usuli.

- dars kunlari: «toq kunlar» = Du, Ch, Ju; «juft kunlar» = Se, Pa, Sh; «shanba yakshanba», «dush-jum gacha»,
  «har kuni», kun nomlari; «kelishiladi» — jadvalsiz (administrator keyin tuzadi);
- soat 00:00 — o'sha kunlarning tuni (ertasi kuni 00:00);
- o'qituvchi ismlarining turli yozilishi bitta («Durdona» → yagona «Durdona …»);
- tugash sanasi to'lovdan oldin bo'lsa — eslatma sanasi + 2 kun;
- izohdagi «7 ta darsi bor» → qolgan darslar; to'lov sanasi bo'lmasa — to'lovsiz.
Natija: 1-varaq — ko'chirish uchun, 2-varaq «Tekshiring» — nimalar taxmin qilingani, 3-varaq — o'qituvchilar.
"""
import itertools
import re
import sys
from collections import defaultdict
from datetime import date, datetime, time, timedelta

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

SRC, OUT = sys.argv[1], sys.argv[2]
DAYS = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]
PREF = [("dush", 0), ("sesh", 1), ("chor", 2), ("pay", 3), ("jum", 4), ("shan", 5), ("yak", 6)]


def fold(v):
    t = str(v or "").strip().lower()
    for a in ("‘", "’", "ʻ", "ʼ", "`", "´"):
        t = t.replace(a, "'")
    return " ".join(t.replace("ò", "o'").replace("ó", "o'").split())


def key(v):
    return frozenset(re.findall(r"\w+", fold(v).replace("'", "")))


def nice(v):
    return " ".join(w[:1].upper() + w[1:] for w in fold(v).split())


def parse_days(txt):
    f = fold(txt)
    if not f:
        return None
    if "toq" in f:
        return [0, 2, 4]
    if "juft" in f:
        return [1, 3, 5]
    if "har kuni" in f:
        return list(range(7))
    toks = re.findall(r"[a-z']+", f)
    hits = []
    for tk in toks:
        for p, d in PREF:
            if tk.startswith(p):
                hits.append(d)
                break
    if not hits:
        return None
    rng = "gacha" in f or "gacah" in f or "-" in f or "dan " in f
    if rng and len(hits) == 2:
        a, b = hits
        return list(range(a, b + 1)) if a <= b else None
    return sorted(set(hits))


def nums(v):
    """«12 ta», «3 kun», 32.0, «har kuni», «1 oyda 10 ta dars» → (darslar, kunlar)."""
    f = fold(v)
    if isinstance(v, (int, float)):
        return int(v), None
    if not f:
        return None, None
    if "har kuni" in f:
        return None, 7
    m = re.search(r"(\d+)\s*ta", f)
    if m:
        return int(m.group(1)), None
    m = re.search(r"(\d+)\s*kun", f)
    if m:
        return None, int(m.group(1))
    return None, None


def as_date(v):
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return None


wb = openpyxl.load_workbook(SRC, data_only=True)
ws = wb.worksheets[0]
raw = [list(r) for r in ws.iter_rows(min_row=2, values_only=True) if any(c not in (None, "") for c in r)]

# ---- o'qituvchilar: bir odamning turli yozilishi bitta
tnames = defaultdict(list)
for r in raw:
    if r[11]:
        tnames[key(r[11])].append(r[11])
canon = {}
for k, forms in tnames.items():
    canon[k] = nice(max(forms, key=lambda x: (len(key(x)), x)))  # «Islomova Nilufar» = «Nilufar Islomova»
merged = {}
for k in list(canon):
    if len(k) == 1:
        sup = [k2 for k2 in canon if len(k2) > 1 and k <= k2]
        if len(sup) == 1:
            merged[k] = sup[0]
teacher_of = {k: canon[merged.get(k, k)] for k in canon}

rows, review, clash_slots = [], [], defaultdict(list)
for i, r in enumerate(raw, 2):
    name, course_raw, amount, c3, c4, days_txt, tm, level, c8, c9, c10, teacher, method = (list(r) + [None] * 13)[:13]
    note, flags = [], []
    name = " ".join(str(name or "").split())
    tg = None
    if len(name) < 2:
        flags.append(f"ismi «{name}» — juda qisqa, «{name} ({str(course_raw).strip()})» deb yozildi")
        name = f"{name} ({str(course_raw).strip()})"
    m = re.search(r"t\.me/([\w\d_]+)", name) or re.match(r"@([\w\d_]+)", name)
    if m:
        tg = m.group(1)
        name = tg
        flags.append(f"ismi yo'q, Telegram: @{tg}")
    # kurs
    cf = fold(course_raw)
    if "citiz" in cf:
        course = "citizenship"
    elif "medical" in cf or "nurs" in cf or re.search(r"\brn\b", cf):
        course = "nursing"
    elif "truck" in cf:
        course = "truck"
    elif "speaking" in cf:
        course = "speaking"
    else:
        course = "general"
    if cf not in ("citizinship", "citizenship", "citizin", "general", "genera", "genersl", "genearl", "truck"):
        note.append(f"kurs jadvalda: {str(course_raw).strip()}")
        flags.append(f"kurs «{str(course_raw).strip()}» → {course}")
    # darslar soni va haftasiga kun
    lessons, per_week = None, None
    for v in (c3, c4):
        a, b = nums(v)
        lessons = lessons or a
        per_week = per_week or b
    if "2soat" in fold(c4).replace(" ", "") or "2soat" in fold(c3).replace(" ", ""):
        note.append("darsi 2 soat")
        flags.append("darsi 2 soat — platformada 1 soatlik dars, tekshiring")
    if "cherez den" in fold(c3) or "cherez den" in fold(c4):
        note.append("kun ora")
    if "oyda" in fold(c3):
        note.append(str(c3).strip())
    # kunlar va soat
    dl = parse_days(days_txt)
    t = tm.strftime("%H:%M") if isinstance(tm, time) else None
    if not isinstance(tm, time) and tm:
        note.append(f"soati: {str(tm).strip()}")
    if dl is None and days_txt:
        note.append(f"kunlari: {str(days_txt).strip()}")
    if dl and t == "00:00":  # «juft kunlar, 00:00» — o'sha kunlarning tuni, ya'ni ertasi kuni 00:00
        orig = ", ".join(DAYS[d] for d in dl)
        dl = sorted((d + 1) % 7 for d in dl)
        flags.append(f"soat 00:00: «{str(days_txt).strip()}» ({orig}) tuni deb olindi → "
                     + ", ".join(DAYS[d] for d in dl) + " 00:00 (Toshkent)")
    schedule = ", ".join(f"{DAYS[d]} {t}" for d in dl) if dl and t else ""
    if dl and not t:
        note.append("kunlari: " + ", ".join(DAYS[d] for d in dl) + " (soati yo'q)")
    if t and not dl:
        note.append(f"soati {t} (Toshkent)")
    if dl and per_week and per_week != len(dl) and schedule:
        flags.append(f"haftasiga {per_week} kun deyilgan, kunlari «{str(days_txt).strip()}» ({len(dl)} kun) — kunlari olindi")
    days = len(dl) if schedule else (per_week or (len(dl) if dl else None))
    if dl and len(dl) == 7:
        flags.append("har kuni (7 kun) deb olindi")
    # to'lov
    paid = as_date(c8)
    texts = [str(v).strip() for v in (c8, c9, c10) if isinstance(v, str) and v.strip()]
    for s in texts:
        mm = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s*(t[o']*'?l?adi|tòladi|to'ladi)", fold(s))
        if mm and paid is None:
            paid = date(int(mm.group(3)), int(mm.group(2)), int(mm.group(1)))
    remind, end = as_date(c9), as_date(c10)
    nxt = None
    if end and paid and end > paid:
        nxt = end
        if remind and remind > end and (remind + timedelta(days=2)).day == end.day:
            nxt = remind + timedelta(days=2)
            flags.append(f"tugash sanasi {end:%d.%m} deb yozilgan, eslatma {remind:%d.%m} — {nxt:%d.%m} deb olindi")
        elif remind and remind > end:
            flags.append(f"eslatma {remind:%d.%m} tugash sanasi {end:%d.%m} dan keyin — tugash sanasi olindi")
    elif paid and remind and remind > paid:
        nxt = remind + timedelta(days=2)
        flags.append(f"tugash sanasi noto'g'ri ({c10:%d.%m.%Y}) — eslatma+2 kun = {nxt:%d.%m} olindi" if as_date(c10)
                     else f"tugash sanasi yo'q/noto'g'ri — eslatma+2 kun = {nxt:%d.%m} olindi")
    elif paid and end and end <= paid:
        flags.append(f"tugash sanasi {end:%d.%m.%Y} to'lovdan oldin — qolgan darslar to'langan darslardan hisoblanadi")
    for s in texts:
        if not re.fullmatch(r"[\d.\s]+", s):
            note.append(s)
    left = None
    mm = re.search(r"(\d+)\s*ta\s*dars(?:i|lari)?\s*(?:bor|qolgan)", fold(" ".join(texts)))
    if mm:
        left = int(mm.group(1))
    amt = float(amount) if isinstance(amount, (int, float)) else None
    if paid is None:
        if amt:
            note.append(f"narxi ${amt:g}" + (f" / {lessons} dars" if lessons else "") + " — to'lov yozilmadi")
        flags.append("to'lov sanasi yo'q (hali to'lamagan?) — to'lovsiz ko'chiriladi")
        amt = None
    if paid and nxt is None and left is None and not lessons:
        flags.append("qolgan darsni hisoblab bo'lmadi")
    tk = key(teacher) if teacher else None
    tname = teacher_of.get(tk) if tk else ""
    if tk in merged:
        flags.append(f"o'qituvchi «{str(teacher).strip()}» → {tname}")
    if "group" in fold(name):
        flags.append("guruh — bitta o'quvchi sifatida ko'chiriladi")
    row = {"FIO": name, "Telegram": tg or "", "Kurs": course, "Daraja": str(level or "").strip(), "O'qituvchi": tname,
           "Haftasiga": days or "", "Jadval": schedule, "Jadval zonasi": "Toshkent",
           "To'lov summasi ($)": amt if amt else "", "To'lov sanasi": paid.isoformat() if paid else "",
           "To'lov usuli": "zelle" if amt and fold(method).startswith("zel") else (str(method or "").strip() if amt else ""),
           "To'langan darslar": lessons if paid and lessons else "", "Qolgan darslar": left if left is not None else "",
           "Keyingi to'lov": nxt.isoformat() if nxt else "", "Izoh": "; ".join(dict.fromkeys(n for n in note if n))}
    rows.append(row)
    if flags:
        review.append((i, name, tname, "; ".join(flags)))
    if schedule:
        for d in dl:
            clash_slots[(tname, d)].append((t, name, i))

# ---- bir o'qituvchida bir vaqtga ikki dars
for (tn, d), items in clash_slots.items():
    items.sort()
    for a, b in itertools.pairwise(items):
        ta = datetime.combine(date(2026, 1, 1), time.fromisoformat(a[0]))
        tb = datetime.combine(date(2026, 1, 1), time.fromisoformat(b[0]))
        if tb - ta < timedelta(minutes=60):
            review.append((b[2], b[1], tn, f"{DAYS[d]} {b[0]} da {a[1]} ({a[2]}-qator) bilan bir vaqtda — to'qnashuv"))

out = openpyxl.Workbook()
o = out.active
o.title = "O'quvchilar"
hdr = list(rows[0].keys())
o.append(hdr)
for r in rows:
    o.append([r[h] for h in hdr])
bold = Font(bold=True)
for c in o[1]:
    c.font = bold
    c.fill = PatternFill("solid", fgColor="E8EEF9")
widths = {"FIO": 26, "Izoh": 70, "Jadval": 30, "O'qituvchi": 22}
for idx, h in enumerate(hdr, 1):
    o.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = widths.get(h, 14)
o.freeze_panes = "B2"
rv = out.create_sheet("Tekshiring")
rv.append(["Asl jadvalda qator", "O'quvchi", "O'qituvchi", "Nima qilindi / tekshiring"])
for c in rv[1]:
    c.font = bold
for x in sorted(review):
    rv.append(list(x))
rv.column_dimensions["B"].width = 26
rv.column_dimensions["C"].width = 22
rv.column_dimensions["D"].width = 100
for row in rv.iter_rows(min_row=2):
    row[3].alignment = Alignment(wrap_text=True)
tv = out.create_sheet("O'qituvchilar")
tv.append(["O'qituvchi", "O'quvchilari soni", "Jadvalda qanday yozilgan"])
for c in tv[1]:
    c.font = bold
cnt = defaultdict(int)
for r in rows:
    cnt[r["O'qituvchi"]] += 1
forms_of = defaultdict(set)
for k, forms in tnames.items():
    for f in forms:
        forms_of[teacher_of[k]].add(str(f).strip())
for tn in sorted(cnt, key=lambda x: (-cnt[x], x)):
    tv.append([tn, cnt[tn], ", ".join(sorted(forms_of[tn]))])
tv.column_dimensions["A"].width = 24
tv.column_dimensions["C"].width = 50
out.save(OUT)
print(f"{len(rows)} o'quvchi, {len(cnt)} o'qituvchi, {len(review)} ta tekshirish")
for tn in sorted(cnt, key=lambda x: (-cnt[x], x)):
    print(f"  {tn}: {cnt[tn]}  ← {', '.join(sorted(forms_of[tn]))}")
