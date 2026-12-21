"""Yuborilgan kurs materiallari → ``lisanbot/data/packs/<nom>/`` paketi (``pack.json`` + ``media/``).

    python -I scripts/build_course_packs.py ge <unit_papka>... --out lisanbot/data/packs/general_units_11_12 \
        --module-publish "Get ready" --skip 11.1,11.2
    python -I scripts/build_course_packs.py truck <lisan-miniapp papka> --out lisanbot/data/packs/truck_level0

ge — General English unitlari: ``lesson_11_3/LESSON_11_3_messages_for_Exode_AI.txt`` + ``images/``. Matndagi
bloklar (Tahrirchi → matn, Xabar → xabar, Bo'lish belgisi → ajratgich), ``[IMAGE k: fayl]`` → rasm bloki,
``[AUDIO 2.46]`` → o'quvchilarga yashirin bo'sh audio blok (audio fayl hali yo'q: muharrir faylni tanlab,
«O'quvchilarga ko'rinadi»ni yoqadi), MESSAGE 2 dagi ``1. I [was] in the yard.`` → «bo'sh joyni to'ldiring» mashqi.
Darslar «Boshlang'ich Speaking» kursining (``exode:3354``) bo'sh darslariga yoziladi.

truck — «English for Truck Drivers · Level 0» mini-ilovasi (``course.json`` + ``img/``): 12 unit → 12 modul, har
unitda 3 dars + takrorlash. Dars: so'zlar, iboralar, dialog, maslahat, savol-javob, rol o'yini; mashq — ilovadagi
test kabi bitta to'g'ri javobli savollar (o'zbekcha ↔ inglizcha).

Rasmlar: Pillow bo'lsa — JPEG ga siqiladi (eni 1600px gacha, sifat 85); bo'lmasa — o'zi ko'chiriladi.
Kirish fayllari ishonchsiz: faqat o'qiladi, hech narsa ishga tushirilmaydi, papkadan tashqariga yo'l rad etiladi.
"""
from __future__ import annotations

import argparse
import html
import json
import random
import re
import shutil
import sys
from pathlib import Path

PRACTICE = {"p_enabled": True, "p_mode": "learning", "p_display": "list"}
MAX_SIDE, QUALITY = 1600, 85


# =================================================================================== umumiy
def inside(root: Path, rel: str) -> Path:
    p = (root / rel).resolve()
    if root.resolve() not in p.parents:
        raise SystemExit(f"papkadan tashqaridagi fayl rad etildi: {rel}")
    return p


def put_image(src: Path, out: Path, name: str) -> str:
    """Rasmni paketning ``media/`` papkasiga qo'yadi. Qaytaradi: paket ichidagi yo'l."""
    media = out / "media"
    media.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^\w.-]+", "_", Path(name).stem)[:80] or "rasm"
    try:
        from PIL import Image
    except ImportError:
        dest = media / f"{stem}{src.suffix.lower()}"
        shutil.copyfile(src, dest)
        return f"media/{dest.name}"
    with Image.open(src) as im:
        im.load()
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.getchannel("A"))
            im = bg
        else:
            im = im.convert("RGB")
        if max(im.size) > MAX_SIDE:
            im.thumbnail((MAX_SIDE, MAX_SIDE))
        dest = media / f"{stem}.jpg"
        if src.suffix.lower() in (".jpg", ".jpeg") and src.stat().st_size < 200_000:
            shutil.copyfile(src, dest)  # allaqachon siqilgan
        else:
            im.save(dest, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return f"media/{dest.name}"


def paras(lines: list[str]) -> str:
    return "".join(f"<p>{html.escape(x, quote=False)}</p>" for x in lines if x.strip())


def esc(x: str) -> str:
    return html.escape(str(x or ""), quote=False)


# =================================================================================== General English
HEAD_RE = re.compile(r"^LESSON\s+(\d+)\.(\d+)\s+(.+?)\s+\(Module\s+\d+:\s*(.+?)\)\s*$")
BLOCK_RE = re.compile(r"^BLOCK\s+\d+\s+\(([^)]*)\)\s*(?:(?:title|text):\s*(.*))?$")
IMG_RE = re.compile(r"^\[IMAGE\s+\d+:\s*([^\]]+?)\s*\]$")
AUD_RE = re.compile(r"^\[AUDIO\s+([\d.]+)\s*\]$")
ITEM_RE = re.compile(r"^\s*\d+\.\s+(.*\[[^\]]+\].*)$")
SECTION_RE = re.compile(r"^=+\s*(.+?)\s*=+$")


def _sections(text: str) -> dict[str, list[str]]:
    out, cur = {"head": []}, "head"
    for line in text.splitlines():
        m = SECTION_RE.match(line.strip())
        if m:
            cur = m.group(1).split("(")[0].strip().lower()
            out[cur] = []
            continue
        out[cur].append(line.rstrip())
    return out


def _ge_blocks(lines: list[str], images: Path, out: Path, missing: list[str]) -> list[dict]:
    raw, cur = [], None
    for line in lines:
        m = BLOCK_RE.match(line.strip())
        if m:
            cur = {"kind": m.group(1).lower(), "title": (m.group(2) or "").strip(), "body": []}
            raw.append(cur)
        elif cur is not None and line.strip():
            cur["body"].append(line.strip())
    blocks: list[dict] = []
    for b in raw:
        if "bo'lish" in b["kind"] or "bo‘lish" in b["kind"] or "divider" in b["kind"]:
            blocks.append({"type": "divider", "data": {"title": b["title"] or " ".join(b["body"])}})
        elif "xabar" in b["kind"] or "message" in b["kind"]:
            m = re.search(r"sender\s+(.+)$", b["kind"])
            author = "Lisan Academy" if not m or "lisan" in m.group(1) else m.group(1).strip().title()
            blocks.append({"type": "message", "data": {"author": author, "html": paras(b["body"]), "tone": "info"}})
        else:  # Tahrirchi: matn; rasm va audio — o'z o'rnida alohida blok
            title, text = b["title"], []

            def flush() -> None:
                nonlocal title, text
                if text:
                    blocks.append({"type": "text", "data": {"title": title, "html": paras(text)}})
                    title, text = "", []

            for line in b["body"]:
                mi, ma = IMG_RE.match(line), AUD_RE.match(line)
                if mi:
                    flush()
                    src = inside(images, mi.group(1))
                    if not src.is_file():
                        raise SystemExit(f"rasm topilmadi: {src}")
                    blocks.append({"type": "image", "data": {"title": title, "caption": ""},
                                   "file": put_image(src, out, src.name)})
                    title = ""
                elif ma:
                    flush()
                    if title:
                        blocks.append({"type": "text", "data": {"title": title, "html": ""}})
                        title = ""
                    blocks.append({"type": "audio", "data": {"title": f"Audio {ma.group(1)}", "description": ""},
                                   "visible": False, "audio": ma.group(1)})
                    missing.append(ma.group(1))
                else:
                    text.append(line)
            flush()
            if title:
                blocks.append({"type": "text", "data": {"title": title, "html": ""}})
    return blocks


def ge_lesson(path: Path, out: Path) -> dict:
    secs = _sections(path.read_text("utf-8-sig"))
    head = next((x for x in secs["head"] if x.strip()), "")
    m = HEAD_RE.match(head.strip())
    if not m:
        raise SystemExit(f"sarlavha tushunilmadi ({path.name}): {head[:80]}")
    unit, n, title, module = int(m.group(1)), int(m.group(2)), m.group(3).strip(), m.group(4).strip()
    msg1 = next((v for k, v in secs.items() if k.startswith("message 1")), [])
    msg2 = next((v for k, v in secs.items() if k.startswith("message 2")), [])
    missing: list[str] = []
    blocks = _ge_blocks(msg1, path.parent / "images", out, missing)
    qm = re.search(r'named\s+"([^"]+)"', " ".join(msg2))
    qname = qm.group(1).strip() if qm else "Complete the sentences"
    tasks = []
    for line in msg2:
        im = ITEM_RE.match(line)
        if im:
            item = im.group(1).strip()
            tasks.append({"type": "fill_gaps", "title": f"{qname}: {re.sub(r'\[[^\]]+\]', '___', item)}",
                          "data": {"text": item, "mode": "input", "extra_words": []}, "points": 1})
    return {"code": f"{unit}.{n}", "unit": unit, "n": n, "module": module, "title": title,
            "practice": dict(PRACTICE), "blocks": blocks, "tasks": tasks, "missing_audio": missing}


def build_ge(dirs: list[Path], out: Path, skip: set[str], publish: list[str], target: str) -> dict:
    files = sorted({p for d in dirs for p in d.rglob("LESSON_*_messages_for_Exode_AI.txt")},
                   key=lambda p: [int(x) for x in re.findall(r"\d+", p.name)[:2]])
    modules: dict[str, dict] = {}
    for f in files:
        if ".".join(re.findall(r"\d+", f.name)[:2]) in skip:  # LESSON_11_1_… → 11.1
            continue
        ld = ge_lesson(f, out)
        md = modules.setdefault(ld["module"], {"title": ld["module"], "unit": ld["unit"], "lessons": []})
        md["lessons"].append({k: v for k, v in ld.items() if k not in ("module", "unit")})
    mods = sorted(modules.values(), key=lambda m: m["unit"])
    return {"format": "lisan-pack", "version": 1, "kind": "fill", "target": {"source": target},
            "title": "General English: " + ", ".join(f"Unit {m['unit']}" for m in mods),
            "publish_modules": list(dict.fromkeys(publish + [m["title"] for m in mods])), "modules": mods}


# =================================================================================== Truck
def _table(head: list[str], rows: list[list[str]]) -> str:
    th = "".join(f"<th>{esc(h)}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>"


def _roles(r: list[list[str]], a: str = "USTOZ", b: str = "SIZ — HAYDOVCHI") -> str:
    left, right = (r + [[], []])[:2]
    n = max(len(left), len(right))
    return _table([a, b], [[left[i] if i < len(left) else "", right[i] if i < len(right) else ""] for i in range(n)])


def _speakers(who: str) -> tuple[str, str]:
    parts = [x.strip() for x in re.split(r"\s*&\s*", who or "") if x.strip()]
    if len(parts) >= 2:
        return parts[0], parts[-1]
    return (parts[0] if parts else "Ofitser"), "Haydovchi"


def _choice_tasks(pool: list[tuple[str, str, str]], seed: str, limit: int, mixed: bool = True) -> list[dict]:
    """Ilovadagi test kabi: o'zbekcha → inglizchasini tanlang / inglizcha → tarjimasini tanlang.

    ``pool`` — (inglizcha, o'zbekcha, tur: so'z | ibora); noto'g'ri variantlar iloji boricha shu turdan olinadi."""
    pool = [(en.strip(), uz.strip(), kind) for en, uz, kind in pool if en.strip() and uz.strip()]
    pool = list({en.lower(): (en, uz, kind) for en, uz, kind in pool}.values())
    if len(pool) < 4:
        return []
    rnd = random.Random(seed)
    items = rnd.sample(pool, min(limit, len(pool)))
    tasks = []
    for i, (en, uz, kind) in enumerate(items):
        to_en = i % 2 == 0 or not mixed
        ans = en if to_en else uz
        others = [p for p in pool if (p[0] if to_en else p[1]).lower() != ans.lower()]
        same = [p for p in others if p[2] == kind]
        picks = rnd.sample(same, 3) if len(same) >= 3 else same + rnd.sample([p for p in others if p not in same],
                                                                              3 - len(same))
        opts = [ans] + [p[0] if to_en else p[1] for p in picks]
        rnd.shuffle(opts)
        options = [{"id": f"o{k + 1}", "text": t} for k, t in enumerate(opts)]
        correct = next(o["id"] for o in options if o["text"] == ans)
        title = f"«{uz}» — inglizchasini tanlang" if to_en else f"«{en}» — tarjimasini tanlang"
        tasks.append({"type": "single", "title": title, "data": {"options": options, "correct": correct},
                      "points": 1})
    return tasks


def _norm(x: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", str(x or "").replace("‘", "'").replace("’", "'")).lower().split())


def truck_lesson(l: dict, u: dict, root: Path, out: Path, first: bool) -> dict:
    blocks: list[dict] = []
    if first:
        if u.get("img"):
            src = inside(root, u["img"])
            if src.is_file():
                blocks.append({"type": "image", "data": {"title": "", "caption": ""},
                               "file": put_image(src, out, f"truck_{src.name}")})
        objs = "".join(f"<li>{esc(x)}</li>" for x in u.get("obj") or [])
        blocks.append({"type": "text", "data": {"title": f"Unit {u['n']} · {u['title']}", "html":
                       f"<p><b>{esc(u.get('uz'))}</b></p><p>Bu unitda siz:</p><ul>{objs}</ul>"
                       + (f"<p><b>Nega bu muhim?</b> {esc(u['why'])}</p>" if u.get("why") else "")}})
    blocks.append({"type": "text", "data": {"title": "DARS MAQSADI", "html": paras([l.get("obj", "")])}})
    blocks.append({"type": "divider", "data": {"title": "So'zlar"}})
    if l.get("signs"):
        items = "".join(f"<li><b>{esc(t)}</b>{'' if _norm(lab) == _norm(t) else ' — ' + esc(lab)}</li>"
                        for _k, t, lab in l["signs"])
        blocks.append({"type": "text", "data": {"title": "Yo'l belgilari", "html": f"<ul>{items}</ul>"}})
    for src_rel, en, uz in l.get("pics") or []:
        src = inside(root, src_rel)
        if src.is_file():
            blocks.append({"type": "image", "data": {"title": "", "caption": f"{en} · {uz}"},
                           "file": put_image(src, out, f"truck_{src.name}")})
    blocks.append({"type": "text", "data": {"title": "So'zlar (Vocabulary)", "html": _table(
        ["English", "Talaffuz", "O'zbekcha"], [[en, p, uz] for en, p, uz in l.get("vocab") or []])}})
    blocks.append({"type": "divider", "data": {"title": "Iboralar"}})
    blocks.append({"type": "text", "data": {"title": "Iboralar (Phrases)", "html": _table(
        ["English", "O'zbekcha"], [[en, uz] for en, uz in l.get("phr") or []])}})
    if l.get("chat"):
        o, d = _speakers(l.get("who", ""))
        lines = "".join(f"<p><b>{esc(d if s == 'd' else o)}:</b> {esc(t)}</p>" for s, t in l["chat"])
        where = " · ".join(x for x in (l.get("place"), l.get("who")) if x)
        blocks.append({"type": "divider", "data": {"title": "Dialog"}})
        blocks.append({"type": "text", "data": {"title": l.get("q") or "Dialog",
                                                "html": (f"<p><i>{esc(where)}</i></p>" if where else "") + lines}})
    if l.get("tip"):
        blocks.append({"type": "message", "data": {"author": l["tip"][0].capitalize(), "html": l["tip"][1],
                                                   "tone": "tip"}})
    if l.get("speak") or l.get("roles"):
        blocks.append({"type": "divider", "data": {"title": "Gapirish"}})
    if l.get("speak"):
        qa = "".join(f"<p><b>{esc(q)}</b><br>→ {esc(a)}</p>" for q, a in l["speak"])
        blocks.append({"type": "text", "data": {
            "title": "Savolga ovoz chiqarib javob bering",
            "html": "<p>Savolni o'qing, ovoz chiqarib javob bering, keyin javobni tekshiring.</p>" + qa}})
    if l.get("roles"):
        blocks.append({"type": "text", "data": {"title": "Rol o'yini · ustoz bilan", "html": _roles(l["roles"])}})
    if l.get("road"):
        blocks.append({"type": "message", "data": {"author": "Yo'lda takrorlang", "html": paras([l["road"]]),
                                                   "tone": "info"}})
    pool = ([(en, uz, "word") for en, _p, uz in l.get("vocab") or [] if uz]
            + [(en, uz, "phrase") for en, uz in l.get("phr") or []])
    return {"code": l["id"], "title": f"{l['id']} {l['t']}", "practice": dict(PRACTICE), "blocks": blocks,
            "tasks": _choice_tasks(pool, f"truck:{l['id']}", 6)}


def truck_review(r: dict, u: dict) -> dict:
    blocks = [
        {"type": "text", "data": {"title": "So'zlar", "html": "<p>Ustoz o'zbekcha aytadi — siz inglizcha ayting. "
                                  "Tez!</p><p>" + " · ".join(f"<b>{esc(w)}</b>" for w in r.get("words") or [])
                                  + "</p>" + (f"<p><i>Ovoz chiqarib:</i> {esc(r['say'])}</p>" if r.get("say")
                                              else "")}},
        {"type": "text", "data": {"title": "Tezkor savollar", "html": "<p>Savolni o'qing — 3 soniyada javob "
                                  "bering.</p><ul>" + "".join(f"<li>{esc(q)}</li>" for q in r.get("quick") or [])
                                  + "</ul>"}},
        {"type": "text", "data": {"title": "Rol o'yini", "html": "<p>To'liq tekshiruvni ustoz bilan 3 marta "
                                  "o'ynang: sekin → oddiy → tez.</p>" + _roles(r.get("roles") or [[], []])}},
        {"type": "checklist", "data": {"title": "O'zingizni baholang: nimani qila olasiz?",
                                       "items": list(r.get("cando") or [])}},
    ]
    if r.get("road"):
        blocks.append({"type": "message", "data": {"author": "Yo'lda takrorlang", "html": paras([r["road"]]),
                                                   "tone": "info"}})
    vocab = {}
    for lsn in u.get("lessons_data") or []:
        for en, _p, uz in lsn.get("vocab") or []:
            if uz:
                vocab.setdefault(_norm(uz), (en, uz, "word"))
        for en, uz in lsn.get("phr") or []:
            vocab.setdefault(_norm(uz), (en, uz, "phrase"))
    pool = [vocab[_norm(w)] for w in r.get("words") or [] if _norm(w) in vocab]
    tasks = _choice_tasks(pool, f"truck:{r['id']}", 8, mixed=False)
    return {"code": r["id"], "title": f"{r['id']} {r['t']}", "practice": dict(PRACTICE), "blocks": blocks,
            "tasks": tasks}


def build_truck(root: Path, out: Path) -> dict:
    data = json.loads(inside(root, "course.json").read_text("utf-8-sig"))
    lessons_by_unit: dict[int, list] = {}
    for u in data["units"]:  # course.json: darslar unit ichida yoki alohida ro'yxatda
        if isinstance(u.get("lessons"), list):
            lessons_by_unit[u["n"]] = u["lessons"]
    flat = data.get("lessons") if isinstance(data.get("lessons"), list) else []
    for lsn in flat:
        lessons_by_unit.setdefault(int(str(lsn["id"]).split(".")[0]), []).append(lsn)
    modules = []
    for u in data["units"]:
        ls = sorted(lessons_by_unit.get(u["n"], []), key=lambda x: [int(p) for p in str(x["id"]).split(".")])
        u = dict(u, lessons_data=ls)
        lessons = [truck_lesson(lsn, u, root, out, i == 0) for i, lsn in enumerate(ls)]
        if u.get("review"):
            lessons.append(truck_review(u["review"], u))
        modules.append({"title": f"Unit {u['n']} · {u['title']} ({u.get('uz', '')})".replace(" ()", ""),
                        "lessons": lessons})
    units = "".join(f"<li><b>Unit {u['n']}.</b> {esc(u['title'])} — {esc(u.get('uz'))}</li>" for u in data["units"])
    return {"format": "lisan-pack", "version": 1, "kind": "course", "source": "pack:truck_level0",
            "title": data.get("title") or "English for Truck Drivers · Level 0", "platform_course": "truck",
            "fields": {"level": "Level 0", "color": "#c2410c",
                       "short": "AQShdagi trak haydovchilari uchun noldan ingliz tili: ofitser bilan suhbat, "
                                "yo'l belgilari, yuk ortish-tushirish, yo'lda va favqulodda vaziyatlarda.",
                       "description": f"<p>12 unit, har birida 3 dars va takrorlash.</p><ul>{units}</ul>"},
            "modules": modules}


# =================================================================================== main
def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("kind", choices=("ge", "truck"))
    ap.add_argument("src", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--skip", default="", help="ge: o'tkazib yuboriladigan darslar, masalan 11.1,11.2")
    ap.add_argument("--module-publish", action="append", default=[], help="ge: yana e'lon qilinadigan modul")
    ap.add_argument("--target", default="exode:3354", help="ge: to'ldiriladigan kurs (LmsCourse.source)")
    a = ap.parse_args(argv)
    if a.out.exists():
        shutil.rmtree(a.out)
    a.out.mkdir(parents=True)
    if a.kind == "ge":
        pack = build_ge(a.src, a.out, {x.strip() for x in a.skip.split(",") if x.strip()}, a.module_publish,
                        a.target)
    else:
        pack = build_truck(a.src[0], a.out)
    (a.out / "pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=1) + "\n", "utf-8")
    lessons = [x for m in pack["modules"] for x in m["lessons"]]
    print(f"{pack['title']}: {len(pack['modules'])} modul, {len(lessons)} dars, "
          f"{sum(len(x['blocks']) for x in lessons)} blok, {sum(len(x['tasks']) for x in lessons)} mashq, "
          f"{len(list((a.out / 'media').glob('*'))) if (a.out / 'media').is_dir() else 0} rasm")
    miss = [c for x in lessons for c in x.get("missing_audio") or []]
    if miss:
        print("Audio fayli yo'q:", ", ".join(miss))


if __name__ == "__main__":
    main(sys.argv[1:])
