"""Olimpiada masalalari uchun rasmlar (SVG) — hammasi kod bilan chiziladi.

Rasm masala sonlaridan chiziladi (``olympiad.py``), shuning uchun shart, rasm va javob doim bir-biriga mos.
Har bir rasmda oq fon bor: o'yinda, admin panelda va video xonadagi (qorong'i) viktorinada ham aniq ko'rinadi.
Shriftlar <img> ichida yuklanmaydi — oddiy tizim shriftlari va emoji'siz shakllar ishlatiladi.
"""
from __future__ import annotations

import math
from html import escape

INK = "#2d2466"
MUTED = "#8a84ad"
LIGHT = "#efeaff"
PURPLE = "#6c4cf1"
ORANGE = "#ff8a3d"
GREEN = "#22b35e"
YELLOW = "#ffc93c"
TEAL = "#1fb5a8"
PINK = "#ef5da8"
RED = "#ef4d5a"
BLUE = "#3d8bfd"
WOOD = "#e8b26a"
FONT = "Nunito, 'Trebuchet MS', 'DejaVu Sans', Arial, sans-serif"
PALETTE = [PURPLE, ORANGE, TEAL, PINK, GREEN, BLUE, YELLOW, RED]
COLOR_NAMES = {"qizil": RED, "sariq": YELLOW, "ko'k": BLUE, "yashil": GREEN, "oq": "#ffffff",
               "qora": INK, "pushti": PINK, "to'q sariq": ORANGE, "binafsha": PURPLE}


def _n(v) -> str:
    return f"{round(v, 1):g}"


def svg(w: int, h: int, *parts: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family="{FONT}" font-weight="700">'
            f'<rect width="{w}" height="{h}" rx="18" fill="#ffffff"/>{"".join(parts)}</svg>')


def rect(x, y, w, h, fill="none", stroke=INK, sw=2, rx=0, extra="") -> str:
    return (f'<rect x="{_n(x)}" y="{_n(y)}" width="{_n(w)}" height="{_n(h)}" rx="{_n(rx)}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{_n(sw)}"{extra}/>')


def circle(cx, cy, r, fill="none", stroke=INK, sw=2, extra="") -> str:
    return (f'<circle cx="{_n(cx)}" cy="{_n(cy)}" r="{_n(r)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{_n(sw)}"{extra}/>')


def line(x1, y1, x2, y2, stroke=INK, sw=2, dash: str | None = None) -> str:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{_n(x1)}" y1="{_n(y1)}" x2="{_n(x2)}" y2="{_n(y2)}" stroke="{stroke}" '
            f'stroke-width="{_n(sw)}" stroke-linecap="round"{d}/>')


def text(x, y, s, size=18, fill=INK, anchor="middle", weight=800, extra="") -> str:
    return (f'<text x="{_n(x)}" y="{_n(y)}" font-size="{_n(size)}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" dominant-baseline="central"{extra}>{escape(str(s))}</text>')


def poly(points, fill="none", stroke=INK, sw=2, extra="") -> str:
    pts = " ".join(f"{_n(x)},{_n(y)}" for x, y in points)
    return (f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="{_n(sw)}" '
            f'stroke-linejoin="round"{extra}/>')


def path(d: str, fill="none", stroke=INK, sw=2, extra="") -> str:
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{_n(sw)}" stroke-linecap="round" '
            f'stroke-linejoin="round"{extra}/>')


def arrow_head(x, y, angle, size=9, fill=INK) -> str:
    a1, a2 = angle + math.radians(150), angle - math.radians(150)
    return poly([(x, y), (x + size * math.cos(a1), y + size * math.sin(a1)),
                 (x + size * math.cos(a2), y + size * math.sin(a2))], fill=fill, stroke=fill, sw=1)


def star_points(cx, cy, r, inner=0.45, n=5):
    pts = []
    for i in range(2 * n):
        rr = r if i % 2 == 0 else r * inner
        a = -math.pi / 2 + i * math.pi / n
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


# ------------------------------------------------------------------ shakllar
SHAPE_COLORS = {"doira": ORANGE, "kvadrat": PURPLE, "uchburchak": TEAL, "yulduz": YELLOW, "romb": PINK,
                "yurak": RED}


def shape(name: str, cx, cy, r=18) -> str:
    c = SHAPE_COLORS.get(name, PURPLE)
    if name == "doira":
        return circle(cx, cy, r, c)
    if name == "kvadrat":
        return rect(cx - r * .85, cy - r * .85, r * 1.7, r * 1.7, c, rx=3)
    if name == "uchburchak":
        return poly([(cx, cy - r), (cx + r * 1.05, cy + r * .8), (cx - r * 1.05, cy + r * .8)], c)
    if name == "yulduz":
        return poly(star_points(cx, cy, r * 1.15), c)
    if name == "romb":
        return poly([(cx, cy - r * 1.1), (cx + r * .8, cy), (cx, cy + r * 1.1), (cx - r * .8, cy)], c)
    if name == "yurak":
        return path(f"M{_n(cx)},{_n(cy + r)} C{_n(cx - r * 1.6)},{_n(cy - r * .2)} {_n(cx - r * .7)},{_n(cy - r * 1.3)} "
                    f"{_n(cx)},{_n(cy - r * .4)} C{_n(cx + r * .7)},{_n(cy - r * 1.3)} {_n(cx + r * 1.6)},{_n(cy - r * .2)} "
                    f"{_n(cx)},{_n(cy + r)} Z", fill=c)
    return text(cx, cy, name, 14)


def shape_row(seq: list[str], ask: int) -> str:
    """Takrorlanuvchi shakllar qatori: avval ``len(seq)`` ta, keyin «…» va so'ralgan o'rin «?»."""
    step, x0, y = 56, 40, 70
    parts = []
    for i, name in enumerate(seq):
        x = x0 + i * step
        parts += [shape(name, x, y), text(x, y + 38, i + 1, 13, MUTED)]
    xd = x0 + len(seq) * step
    parts.append(text(xd + 6, y, "…", 30, MUTED))
    xq = xd + 70
    parts += [rect(xq - 24, y - 24, 48, 48, YELLOW + "55", ORANGE, 3, 10), text(xq, y, "?", 28, ORANGE),
              text(xq, y + 38, ask, 13, ORANGE)]
    return svg(max(560, int(xq + 50)), 130, *parts)


# ------------------------------------------------------------------ son o'qi va sakrashlar
def number_line(end: int, jumpers: list[tuple[int, str, str]], shown: int = 3, unit: int = 0) -> str:
    """Son o'qi 0..end; har bir hayvon ``(qadam, rang, nomi)`` — dastlabki ``shown`` sakrashi yoy bilan."""
    w = 600
    left, right, y = 30, w - 30, 120
    unit = unit or (right - left) / end
    parts = [line(left, y, right, y, INK, 3), arrow_head(right + 8, y, 0, 10)]
    for k in range(end + 1):
        x = left + k * unit
        parts.append(line(x, y - 6, x, y + 6, INK, 2))
        if end <= 30 or k % 2 == 0:
            parts.append(text(x, y + 20, k, 12 if end > 20 else 14, MUTED))
    for idx, (step, color, name) in enumerate(jumpers):
        up = idx % 2 == 0
        for j in range(shown):
            a, b = left + j * step * unit, left + (j + 1) * step * unit
            if b > right:
                break
            hgt = min(70, 18 + step * unit * .35)
            cy = y - hgt if up else y + hgt + 24
            parts.append(path(f"M{_n(a)},{_n(y if up else y + 8)} Q{_n((a + b) / 2)},{_n(cy)} {_n(b)},{_n(y if up else y + 8)}",
                              stroke=color, sw=3, extra=' stroke-dasharray="1 0"'))
            parts.append(circle(b, y, 5, color, color))
        lx = 70 + idx * 200
        ly = 24 if up else 220
        parts += [circle(lx, ly, 9, color), text(lx + 16, ly, f"{name}: {step} tadan", 15, color, "start")]
    return svg(w, 240, *parts)


# ------------------------------------------------------------------ sonlar piramidasi
def pyramid(rows: list[list], ask: tuple[int, int] | None = None) -> str:
    """rows — yuqoridan pastga; qiymat: son, "" (bo'sh) yoki "?"."""
    bw, bh = 66, 42
    n = len(rows)
    w = max(360, n * bw + 60)
    h = n * bh + 40
    parts = []
    for r, row in enumerate(rows):
        width = len(row) * bw
        x0 = (w - width) / 2
        for c, v in enumerate(row):
            hit = ask == (r, c) or v == "?"
            fill = YELLOW if hit else ("#f6f3ff" if v in ("", None) else LIGHT)
            parts.append(rect(x0 + c * bw, 20 + r * bh, bw, bh, fill, INK, 2.5, 6))
            if v not in ("", None):
                parts.append(text(x0 + c * bw + bw / 2, 20 + r * bh + bh / 2, v, 20, INK))
    return svg(int(w), int(h), *parts)


# ------------------------------------------------------------------ tishli g'ildiraklar
def _gear(cx, cy, r, teeth, fill, rot=0.0) -> str:
    pts = []
    step = 2 * math.pi / teeth
    for k in range(teeth):
        a = rot + k * step
        for f, rr in ((0, r - 7), (.18, r), (.46, r), (.64, r - 7)):
            pts.append((cx + rr * math.cos(a + f * step), cy + rr * math.sin(a + f * step)))
    return poly(pts, fill, INK, 2) + circle(cx, cy, r * .42, "#ffffff", INK, 2)


def gears(n: int, ring: bool = False) -> str:
    """``n`` ta g'ildirak qatorda (yoki ``ring`` — aylana bo'ylab), 1-sida soat mili bo'yicha strelka."""
    r = 34
    parts = []
    centers = []
    if ring:
        R = (2 * r - 5) / (2 * math.sin(math.pi / n))
        w, h = int(2 * R + 2 * r + 80), int(2 * R + 2 * r + 70)
        for i in range(n):
            a = -math.pi / 2 + 2 * math.pi * i / n
            centers.append((w / 2 + R * math.cos(a), h / 2 + 8 + R * math.sin(a)))
    else:
        d = 2 * r - 5
        dy = 12
        dx = math.sqrt(d * d - (2 * dy) ** 2)
        w = int(max(560, (n - 1) * dx + 2 * r + 80))
        h = 170
        x0 = (w - (n - 1) * dx) / 2
        centers = [(x0 + i * dx, 96 + (dy if i % 2 else -dy)) for i in range(n)]
    for i, (cx, cy) in enumerate(centers):
        parts.append(_gear(cx, cy, r, 10, PALETTE[i % len(PALETTE)], rot=(i % 2) * math.pi / 10))
        parts.append(text(cx, cy, i + 1, 17))
    cx, cy = centers[0]
    R2 = r + 12
    a1, a2 = math.radians(200), math.radians(300)
    x1, y1 = cx + R2 * math.cos(a1), cy + R2 * math.sin(a1)
    x2, y2 = cx + R2 * math.cos(a2), cy + R2 * math.sin(a2)
    parts.append(path(f"M{_n(x1)},{_n(y1)} A{R2},{R2} 0 0 1 {_n(x2)},{_n(y2)}", stroke=RED, sw=4))
    parts.append(arrow_head(x2, y2, a2 + math.pi / 2, 12, RED))
    return svg(w, h, *parts)


# ------------------------------------------------------------------ jadval
def table(header: list, rows: list[list], col_w: list[int] | None = None, title: str = "") -> str:
    cols = len(header)
    col_w = col_w or [140] * cols
    rh = 40
    w = max(360, sum(col_w) + 40)
    top = 46 if title else 16
    h = top + rh * (len(rows) + 1) + 16
    x0 = (w - sum(col_w)) / 2
    parts = [text(w / 2, 24, title, 17, PURPLE)] if title else []
    for r, row in enumerate([header] + rows):
        x = x0
        for c, v in enumerate(row):
            fill = LIGHT if r == 0 else ("#ffffff" if r % 2 else "#faf8ff")
            parts.append(rect(x, top + r * rh, col_w[c], rh, fill, "#c9c1ef", 1.5))
            parts.append(text(x + col_w[c] / 2, top + r * rh + rh / 2, v, 16 if r else 15, PURPLE if r == 0 else INK))
            x += col_w[c]
    return svg(int(w), int(h), *parts)


# ------------------------------------------------------------------ katakli jadval (sudoku, sehrli kvadrat)
def grid(cells: list[list], box: tuple[int, int] | None = None, star: tuple[int, int] | None = None,
         cell: int = 54) -> str:
    """cells — qatorlar; "" bo'sh katak. ``box`` = (balandlik, kenglik) qalin chiziqli bloklar."""
    rows, cols = len(cells), len(cells[0])
    w, h = cols * cell + 60, rows * cell + 40
    x0, y0 = (w - cols * cell) / 2, 20
    parts = []
    for r in range(rows):
        for c in range(cols):
            x, y = x0 + c * cell, y0 + r * cell
            hit = star == (r, c)
            parts.append(rect(x, y, cell, cell, YELLOW + "66" if hit else "#ffffff", "#b9b2d8", 1.5))
            if hit:
                parts.append(poly(star_points(x + cell / 2, y + cell / 2, cell * .3), ORANGE, ORANGE, 1))
            elif cells[r][c] not in ("", None, 0):
                parts.append(text(x + cell / 2, y + cell / 2, cells[r][c], 24, INK))
    if box:
        bh, bw = box
        for r in range(0, rows + 1, bh):
            parts.append(line(x0, y0 + r * cell, x0 + cols * cell, y0 + r * cell, INK, 4))
        for c in range(0, cols + 1, bw):
            parts.append(line(x0 + c * cell, y0, x0 + c * cell, y0 + rows * cell, INK, 4))
    else:
        parts.append(rect(x0, y0, cols * cell, rows * cell, "none", INK, 3))
    return svg(int(max(w, 300)), int(h), *parts)


# ------------------------------------------------------------------ tarozilar
def _item(name: str, cx, cy) -> tuple[str, float]:
    if name in SHAPE_COLORS:
        return shape(name, cx, cy, 13), 32
    if name.endswith("kg"):
        w = 14 + 7 * len(name)
        return (poly([(cx - w / 2, cy + 14), (cx + w / 2, cy + 14), (cx + w / 2 - 6, cy - 12), (cx - w / 2 + 6, cy - 12)],
                     "#9aa3b5", INK, 2) + text(cx, cy + 2, name, 13, "#ffffff"), w + 4)
    w = 16 + 9 * len(name)
    return rect(cx - w / 2, cy - 14, w, 28, LIGHT, PURPLE, 2, 14) + text(cx, cy, name, 14, PURPLE), w + 4


def _scale(cx, base_y, left: list[str], right: list[str], tilt: int) -> str:
    """tilt: -1 chap og'ir (pastda), 0 muvozanat, 1 o'ng og'ir."""
    arm = 92
    ang = math.radians(10) * tilt
    top = base_y - 92
    parts = [poly([(cx - 26, base_y), (cx + 26, base_y), (cx, top + 6)], "#d9d3f5", INK, 2),
             circle(cx, top, 5, INK, INK)]
    lx, ly = cx - arm * math.cos(ang), top - arm * math.sin(ang)
    rx, ry = cx + arm * math.cos(ang), top + arm * math.sin(ang)
    parts.append(line(lx, ly, rx, ry, INK, 4))
    for (px, py), items in (((lx, ly), left), ((rx, ry), right)):
        pan_y = py + 34
        drawn = [_item(it, 0, 0) for it in items]
        total = sum(wd for _, wd in drawn)
        half = max(40, total / 2 + 6)
        parts += [line(px, py, px - half * .75, pan_y, MUTED, 1.5), line(px, py, px + half * .75, pan_y, MUTED, 1.5),
                  path(f"M{_n(px - half)},{_n(pan_y)} Q{_n(px)},{_n(pan_y + 16)} {_n(px + half)},{_n(pan_y)} Z", fill="#c9c1ef")]
        x = px - total / 2
        for it, (_, wd) in zip(items, drawn):
            parts.append(_item(it, x + wd / 2, pan_y - 15)[0])
            x += wd
    return "".join(parts)


def scales(items: list[tuple[list[str], list[str], int]]) -> str:
    """Bir nechta pallali tarozi: har biri (chap pallada, o'ng pallada, og'ish)."""
    per_row = 2
    rows = math.ceil(len(items) / per_row)
    w, rowh = 640, 165
    parts = []
    for i, (left, right, tilt) in enumerate(items):
        r, c = divmod(i, per_row)
        count = min(per_row, len(items) - r * per_row)
        cx = w / 2 if count == 1 else 170 + c * 300
        parts.append(_scale(cx, 145 + r * rowh, left, right, tilt))
        parts.append(text(cx, 159 + r * rowh, f"{i + 1}-tarozi", 13, MUTED))
    return svg(w, rows * rowh + 10, *parts)


# ------------------------------------------------------------------ lentalar
def ribbons(lengths: list[int], total: int, unit_name: str = "sm") -> str:
    """Bir xil uzunlikdagi ustma-ust qismlar bilan yopishtirilgan lentalar."""
    n = len(lengths)
    overlap = (sum(lengths) - total) / (n - 1)
    w = 600
    scale = (w - 80) / total
    x = 40.0
    parts = []
    colors = [ORANGE, TEAL, PINK, PURPLE]
    for i, ln in enumerate(lengths):
        y = 50 + (i % 2) * 14
        parts.append(rect(x, y, ln * scale, 26, colors[i % 4], INK, 2, 4, ' fill-opacity="0.85"'))
        ty = 36 if i % 2 == 0 else 110
        parts.append(text(x + ln * scale / 2, ty, f"{ln} {unit_name}", 16, colors[i % 4]))
        if i < n - 1:
            ox = x + (ln - overlap) * scale
            parts.append(rect(ox, 44, overlap * scale, 52, "none", RED, 2.5, 4, ' stroke-dasharray="5 4"'))
            parts.append(text(ox + overlap * scale / 2, 104 if i % 2 == 0 else 32, "?", 18, RED))
        x += (ln - overlap) * scale
    yb = 140
    parts += [line(40, yb, w - 40, yb, INK, 2), line(40, yb - 7, 40, yb + 7, INK, 2), line(w - 40, yb - 7, w - 40, yb + 7, INK, 2),
              rect(w / 2 - 50, yb - 14, 100, 28, "#ffffff", "#ffffff", 0), text(w / 2, yb, f"{total} {unit_name}", 18)]
    return svg(w, 170, *parts)


# ------------------------------------------------------------------ kubiklar: old va yon ko'rinish
def views(front: list[int], side: list[int]) -> str:
    cell = 30
    parts = []
    for k, (title, cols, color) in enumerate((("Old tomondan", front, ORANGE), ("O'ng tomondan", side, TEAL))):
        x0 = 70 + k * 280
        base = 40 + max(max(front), max(side)) * cell + 20
        for c, hgt in enumerate(cols):
            for j in range(hgt):
                parts.append(rect(x0 + c * cell, base - (j + 1) * cell, cell, cell, color, INK, 2, 2))
        parts.append(line(x0 - 14, base, x0 + len(cols) * cell + 14, base, INK, 3))
        parts.append(text(x0 + len(cols) * cell / 2, base + 22, title, 15, color))
    h = 40 + max(max(front), max(side)) * cell + 70
    return svg(560, h, *parts)


# ------------------------------------------------------------------ katakli qog'oz, figuralar
def grid_lines(cols: int, rows: int, cell: int = 60) -> str:
    w, h = cols * cell + 60, rows * cell + 40
    x0, y0 = 30, 20
    parts = [rect(x0, y0, cols * cell, rows * cell, "#f6f3ff", INK, 3)]
    for c in range(1, cols):
        parts.append(line(x0 + c * cell, y0, x0 + c * cell, y0 + rows * cell, INK, 3))
    for r in range(1, rows):
        parts.append(line(x0, y0 + r * cell, x0 + cols * cell, y0 + r * cell, INK, 3))
    return svg(max(w, 300), h, *parts)


def polygon_on_grid(cols: int, rows: int, pts: list[tuple[int, int]], cell: int = 40, note: str = "") -> str:
    """Katakli qog'ozdagi ko'pburchak; pts — tugunlar (x o'ngga, y yuqoriga)."""
    w, h = cols * cell + 40, rows * cell + (60 if note else 40)
    x0, y0 = 20, 20

    def p(x, y):
        return x0 + x * cell, y0 + (rows - y) * cell
    parts = []
    for c in range(cols + 1):
        parts.append(line(x0 + c * cell, y0, x0 + c * cell, y0 + rows * cell, "#cfc8ee", 1))
    for r in range(rows + 1):
        parts.append(line(x0, y0 + r * cell, x0 + cols * cell, y0 + r * cell, "#cfc8ee", 1))
    parts.append(poly([p(x, y) for x, y in pts], TEAL + "88", INK, 3))
    if note:
        parts.append(text(w / 2, h - 18, note, 14, MUTED))
    return svg(max(w, 300), h, *parts)


# ------------------------------------------------------------------ soat
def clock(hh: int, mm: int, size: int = 200) -> str:
    cx = cy = size / 2 + 10
    r = size / 2
    parts = [circle(cx, cy, r, "#fffdf5", INK, 5)]
    for k in range(60):
        a = math.radians(k * 6 - 90)
        r1 = r - (12 if k % 5 == 0 else 6)
        parts.append(line(cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + (r - 3) * math.cos(a),
                          cy + (r - 3) * math.sin(a), INK, 3 if k % 5 == 0 else 1))
    for k in range(1, 13):
        a = math.radians(k * 30 - 90)
        parts.append(text(cx + (r - 30) * math.cos(a), cy + (r - 30) * math.sin(a), k, 18))
    ha = math.radians(((hh % 12) + mm / 60) * 30 - 90)
    ma = math.radians(mm * 6 - 90)
    parts += [line(cx, cy, cx + r * .5 * math.cos(ha), cy + r * .5 * math.sin(ha), INK, 8),
              line(cx, cy, cx + r * .78 * math.cos(ma), cy + r * .78 * math.sin(ma), PURPLE, 5),
              circle(cx, cy, 7, INK, INK)]
    return svg(int(size + 20), int(size + 20), *parts)


# ------------------------------------------------------------------ gugurt cho'plari
SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
            "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def _stick(x1, y1, x2, y2) -> str:
    return line(x1, y1, x2, y2, WOOD, 7) + circle(x2, y2, 5, RED, RED, 1)


def _digit(ch: str, x, y, s=40) -> str:
    seg = {"a": (x, y, x + s, y), "b": (x + s, y, x + s, y + s), "c": (x + s, y + s, x + s, y + 2 * s),
           "d": (x, y + 2 * s, x + s, y + 2 * s), "e": (x, y + s, x, y + 2 * s), "f": (x, y, x, y + s),
           "g": (x, y + s, x + s, y + s)}
    return "".join(_stick(*seg[k]) for k in SEGMENTS[ch])


def match_digits(digits: str = "0123456789") -> str:
    s, gap = 32, 22
    w = len(digits) * (s + gap) + 40
    parts = [_digit(ch, 30 + i * (s + gap), 26, s) for i, ch in enumerate(digits)]
    return svg(max(560, w), 2 * s + 60, *parts)


def match_row(kind: str, n: int) -> str:
    """Gugurt cho'plaridan qatorda kvadratlar yoki uchburchaklar."""
    s = 64
    parts = []
    x0, y0 = 40, 30
    if kind == "kvadrat":
        for i in range(n):
            x = x0 + i * s
            parts += [_stick(x, y0, x + s, y0), _stick(x, y0 + s, x + s, y0 + s)]
            parts.append(_stick(x, y0 + s, x, y0))
        parts.append(_stick(x0 + n * s, y0 + s, x0 + n * s, y0))
        w, h = x0 * 2 + n * s, s + 60
    else:
        hgt = s * math.sqrt(3) / 2
        for i in range(n):
            x = x0 + i * s / 2
            if i % 2 == 0:
                parts += [_stick(x, y0 + hgt, x + s / 2, y0), _stick(x + s / 2, y0, x + s, y0 + hgt)]
                parts.append(_stick(x, y0 + hgt, x + s, y0 + hgt))
            else:
                parts.append(_stick(x, y0, x + s, y0))
        w, h = x0 * 2 + (n + 1) * s / 2, hgt + 60
    return svg(int(max(w, 360)), int(h), *parts)


# ------------------------------------------------------------------ yo'llar to'ri
def lattice(cols: int, rows: int, blocked: list[tuple[int, int]] = (), cell: int = 64) -> str:
    """Ko'chalar to'ri: A (chap-past) dan B (o'ng-yuqori) ga faqat o'ngga va yuqoriga. blocked — yopiq chorrahalar."""
    w, h = cols * cell + 100, rows * cell + 70
    x0, y0 = 50, 30

    def p(x, y):
        return x0 + x * cell, y0 + (rows - y) * cell
    parts = []
    for y in range(rows + 1):
        parts.append(line(*p(0, y), *p(cols, y), "#b9b2d8", 7))
    for x in range(cols + 1):
        parts.append(line(*p(x, 0), *p(x, rows), "#b9b2d8", 7))
    for bx, by in blocked:
        px, py = p(bx, by)
        parts += [circle(px, py, 15, RED, RED), line(px - 7, py - 7, px + 7, py + 7, "#fff", 4),
                  line(px - 7, py + 7, px + 7, py - 7, "#fff", 4)]
    ax, ay = p(0, 0)
    bx_, by_ = p(cols, rows)
    parts += [circle(ax, ay, 16, GREEN, INK), text(ax, ay, "A", 16, "#fff"),
              circle(bx_, by_, 16, ORANGE, INK), text(bx_, by_, "B", 16, "#fff"),
              text(w / 2, h - 16, "faqat o'ngga → va yuqoriga ↑", 14, MUTED)]
    return svg(max(w, 320), h, *parts)


# ------------------------------------------------------------------ domino taxtasi
def domino_board(cols: int, tiling: list[tuple[int, int, str]], cell: int = 56) -> str:
    """2 × cols taxta; tiling — (qator, ustun, "h"|"v") bitta namuna joylashuv."""
    w, h = cols * cell + 60, 2 * cell + 50
    x0, y0 = 30, 20
    parts = []
    for r in range(2):
        for c in range(cols):
            parts.append(rect(x0 + c * cell, y0 + r * cell, cell, cell, "#f6f3ff", "#cfc8ee", 1.5))
    for i, (r, c, d) in enumerate(tiling):
        ww, hh = (2 * cell, cell) if d == "h" else (cell, 2 * cell)
        x, y = x0 + c * cell + 5, y0 + r * cell + 5
        parts.append(rect(x, y, ww - 10, hh - 10, PALETTE[i % len(PALETTE)], INK, 2, 10, ' fill-opacity="0.8"'))
        if d == "h":
            parts.append(line(x + ww / 2 - 5, y + 6, x + ww / 2 - 5, y + hh - 16, "#ffffff", 2))
        else:
            parts.append(line(x + 6, y + hh / 2 - 5, x + ww - 16, y + hh / 2 - 5, "#ffffff", 2))
    parts.append(rect(x0, y0, cols * cell, 2 * cell, "none", INK, 3))
    parts.append(text(w / 2, h - 14, "bitta usul", 14, MUTED))
    return svg(max(w, 320), h, *parts)


# ------------------------------------------------------------------ quduq, toshlar, ko'prik, to'siq, uy
def well(depth: int, up: int, down: int) -> str:
    w, h = 560, 300
    top, bottom = 40, 260
    x0, x1 = 210, 330
    parts = [rect(x0, top, x1 - x0, bottom - top, "#dfeaff", INK, 3),
             rect(x0 - 24, top - 12, 24, bottom - top + 12, "#c9b79c", INK, 2),
             rect(x1, top - 12, 24, bottom - top + 12, "#c9b79c", INK, 2)]
    for k in range(depth + 1):
        y = bottom - k * (bottom - top) / depth
        parts.append(line(x1 - 12, y, x1, y, INK, 1.5))
        if k % max(1, depth // 6) == 0 or k == depth:
            parts.append(text(x1 + 44, y, f"{k} m", 12, MUTED))
    sx, sy = (x0 + x1) / 2, bottom - 14
    parts += [path(f"M{sx - 22},{sy + 10} L{sx + 24},{sy + 10} Q{sx + 30},{sy - 6} {sx + 22},{sy - 8}", stroke=INK, fill=YELLOW),
              circle(sx - 2, sy - 6, 14, ORANGE, INK), path(f"M{sx - 2},{sy - 6} m-6,0 a6,6 0 1 1 6,6", stroke=INK),
              line(sx + 22, sy - 8, sx + 28, sy - 20, INK, 2), circle(sx + 28, sy - 21, 2.5, INK, INK)]
    parts += [text(110, 100, f"kunduzi: +{up} m", 17, GREEN), arrow_head(110, 70, -math.pi / 2, 14, GREEN),
              line(110, 78, 110, 86, GREEN, 4),
              text(110, 170, f"kechasi: −{down} m", 17, RED), arrow_head(110, 206, math.pi / 2, 14, RED),
              line(110, 190, 110, 198, RED, 4),
              text(450, 60, f"chuqurligi {depth} m", 16, PURPLE)]
    return svg(w, h, *parts)


def stones(n: int) -> str:
    step = 44 if n <= 12 else 38
    w = max(420, n * step + 50)
    parts = []
    for i in range(n):
        x = 36 + i * step
        parts.append(f'<ellipse cx="{x}" cy="64" rx="{step / 2 - 3:g}" ry="15" fill="{["#9aa3b5", "#b4bccb", "#8a93a6"][i % 3]}" '
                     f'stroke="{INK}" stroke-width="2"/>')
        parts.append(text(x, 98, i + 1, 12, MUTED))
    return svg(w, 120, *parts)


def _person(cx, base, color, label="") -> str:
    parts = [circle(cx, base - 58, 11, "#ffd9b3", INK), rect(cx - 13, base - 45, 26, 30, color, INK, 2, 8),
             line(cx - 7, base - 15, cx - 8, base, INK, 4), line(cx + 7, base - 15, cx + 8, base, INK, 4)]
    if label:
        parts.append(text(cx, base + 16, label, 14, color))
    return "".join(parts)


def bridge(times: list[int]) -> str:
    w, h = 600, 230
    parts = [rect(0, 150, w, 60, "#cfe3ff", "none", 0), rect(262, 128, 236, 14, WOOD, INK, 2, 3)]
    for k in range(7):
        parts.append(line(272 + k * 36, 142, 272 + k * 36, 168, INK, 3))
    for i, t in enumerate(times):
        parts.append(_person(30 + i * 52, 140, PALETTE[i % len(PALETTE)], f"{t} min"))
    lx = 30 + len(times) * 52 - 8
    parts += [rect(lx - 7, 104, 14, 20, YELLOW, INK, 2, 3), line(lx, 98, lx, 104, INK, 2),
              circle(lx, 114, 13, YELLOW + "44", "none", 0), text(w - 50, 104, "narigi", 15, MUTED),
              text(w - 50, 122, "qirg'oq", 15, MUTED), text(w / 2, 30, "Ko'prik bir vaqtda 2 kishini ko'taradi", 16, PURPLE),
              text(w / 2, 56, "Qorong'i: fonar bilan o'tish kerak", 15, MUTED)]
    return svg(w, h, *parts)


def boat_people(people: list[tuple[str, int]], limit: int) -> str:
    w, h = 600, 230
    parts = [rect(250, 0, 200, h, "#cfe3ff", "none", 0)]
    for i, (name, kg) in enumerate(people):
        parts.append(_person(32 + i * 56, 150, PALETTE[i % len(PALETTE)], f"{kg} kg"))
        parts.append(text(32 + i * 56, 68, name, 13, MUTED))
    parts += [path("M290,168 Q350,200 410,168 Z", fill=WOOD), line(350, 168, 350, 120, INK, 3),
              poly([(352, 122), (390, 150), (352, 150)], "#ffffff", INK, 2),
              text(350, 214, f"qayiq: ko'pi bilan {limit} kg", 15, PURPLE), text(530, 120, "narigi", 15, MUTED),
              text(530, 138, "qirg'oq", 15, MUTED)]
    return svg(w, h, *parts)


def fence(total: int, gap: int, unit: str = "m") -> str:
    w, h = 600, 170
    x0, x1, y = 40, 560, 110
    scale = (x1 - x0) / total
    parts = [line(20, y, 580, y, "#9b7b4f", 3)]
    xa, xb = x0, x0 + gap * scale
    parts += [rect(xa - 6, y - 60, 12, 60, WOOD, INK, 2, 2), rect(xb - 6, y - 60, 12, 60, WOOD, INK, 2, 2),
              line(xa, y - 44, xb, y - 44, "#b98b4f", 5), line(xa, y - 20, xb, y - 20, "#b98b4f", 5),
              line(xb, y - 44, x1, y - 44, "#b98b4f", 4, "8 8"), line(xb, y - 20, x1, y - 20, "#b98b4f", 4, "8 8"),
              rect(x1 - 6, y - 60, 12, 60, WOOD, INK, 2, 2),
              text((xa + xb) / 2, y - 74, f"{gap} {unit}", 15, ORANGE),
              line(x0, y + 26, x1, y + 26, INK, 2), line(x0, y + 18, x0, y + 34, INK, 2), line(x1, y + 18, x1, y + 34, INK, 2),
              rect((x0 + x1) / 2 - 40, y + 14, 80, 24, "#ffffff", "#ffffff", 0), text((x0 + x1) / 2, y + 26, f"{total} {unit}", 17)]
    return svg(w, h, *parts)


def building(floors: int, steps: int) -> str:
    fh = 54
    w, h = 460, floors * fh + 60
    x0, base = 150, floors * fh + 30
    parts = [poly([(x0 - 12, base - floors * fh), (x0 + 80, base - floors * fh - 26), (x0 + 172, base - floors * fh)], RED + "cc", INK, 2),
             rect(x0, base - floors * fh, 160, floors * fh, "#fff4e0", INK, 3)]
    for f in range(floors):
        y = base - (f + 1) * fh
        parts += [line(x0, y + fh, x0 + 160, y + fh, INK, 2), rect(x0 + 104, y + 12, 36, 26, "#cfe3ff", INK, 2, 3),
                  text(x0 - 30, y + fh / 2, f"{f + 1}-qavat", 13, MUTED, "end")]
    for k in range(8):
        sx, sy = x0 + 12 + k * 10, base - k * fh / 8
        parts.append(line(sx, sy, sx + 10, sy, ORANGE, 3))
        parts.append(line(sx + 10, sy, sx + 10, sy - fh / 8, ORANGE, 3))
    parts.append(text(x0 + 178, base - fh / 2, f"1 → 2: {steps} ta zinapoya", 15, ORANGE, "start"))
    return svg(w + 60, h, *parts)


# ------------------------------------------------------------------ kub yoyilmasi, ulush, kitob, bayroq, kalendar
def cube_net(labels: dict[tuple[int, int], str], cell: int = 60) -> str:
    w, h = 4 * cell + 80, 3 * cell + 40
    x0, y0 = 40, 20
    parts = []
    for (c, r), v in labels.items():
        parts += [rect(x0 + c * cell, y0 + r * cell, cell, cell, LIGHT, INK, 3), text(x0 + c * cell + cell / 2, y0 + r * cell + cell / 2, v, 26)]
    return svg(max(w, 320), h, *parts)


def pie(n: int, shaded: set[int], r: int = 90) -> str:
    cx, cy = r + 20, r + 20
    parts = []
    for k in range(n):
        a1, a2 = 2 * math.pi * k / n - math.pi / 2, 2 * math.pi * (k + 1) / n - math.pi / 2
        x1, y1, x2, y2 = cx + r * math.cos(a1), cy + r * math.sin(a1), cx + r * math.cos(a2), cy + r * math.sin(a2)
        parts.append(path(f"M{cx},{cy} L{_n(x1)},{_n(y1)} A{r},{r} 0 0 1 {_n(x2)},{_n(y2)} Z",
                          fill=ORANGE if k in shaded else "#fff7ea", sw=2.5))
    return svg(2 * r + 40, 2 * r + 40, *parts)


def book(left: str, right: str, note: str) -> str:
    w, h = 480, 220
    parts = [path("M40,40 Q140,20 238,46 L238,180 Q140,156 40,176 Z", fill="#ffffff", sw=3),
             path("M440,40 Q340,20 242,46 L242,180 Q340,156 440,176 Z", fill="#ffffff", sw=3),
             line(240, 44, 240, 182, INK, 3)]
    for k in range(5):
        parts.append(line(70, 70 + k * 18, 210, 70 + k * 18, "#d9d3f5", 3))
        parts.append(line(270, 70 + k * 18, 410, 70 + k * 18, "#d9d3f5", 3))
    parts += [circle(90, 154, 17, YELLOW, ORANGE, 2), text(90, 154, left, 16),
              circle(390, 154, 17, YELLOW, ORANGE, 2), text(390, 154, right, 16), text(240, 206, note, 16, PURPLE)]
    return svg(w, h + 10, *parts)


def leaf(note: str) -> str:
    w, h = 460, 200
    parts = [rect(40, 30, 150, 130, "#ffffff", INK, 3, 4), rect(270, 30, 150, 130, "#ffffff", INK, 3, 4),
             text(115, 180, "old tomoni", 14, MUTED), text(345, 180, "orqa tomoni", 14, MUTED),
             path("M205,95 C225,70 245,70 255,95", stroke=PURPLE, sw=3), arrow_head(255, 95, math.radians(70), 10, PURPLE)]
    for k in range(4):
        parts += [line(60, 54 + k * 18, 170, 54 + k * 18, "#d9d3f5", 3), line(290, 54 + k * 18, 400, 54 + k * 18, "#d9d3f5", 3)]
    parts += [circle(160, 138, 14, YELLOW, ORANGE, 2), text(160, 138, "?", 15), circle(300, 138, 14, YELLOW, ORANGE, 2),
              text(300, 138, "?", 15), text(w / 2, 14 + 0, note, 15, PURPLE)]
    return svg(w, h + 10, *parts)


def flag(stripes: int, colors: list[str], vertical: bool = False) -> str:
    w, h = 560, 200
    fx, fy, fw, fh = 60, 30, 210, 140
    parts = [line(fx, fy - 6, fx, fy + fh + 26, INK, 4)]
    for k in range(stripes):
        if vertical:
            parts.append(rect(fx + k * fw / stripes, fy, fw / stripes, fh, "#ffffff", INK, 2.5))
        else:
            parts.append(rect(fx, fy + k * fh / stripes, fw, fh / stripes, "#ffffff", INK, 2.5))
    for i, name in enumerate(colors):
        y = 40 + i * 38
        parts += [circle(340, y, 14, COLOR_NAMES.get(name, MUTED), INK, 2), text(364, y, name, 16, INK, "start")]
    return svg(w, h + 10, *parts)


WEEK = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"]


def calendar(title: str, first_dow: int, filled: int, ask_day: int | None = None, days: int = 31) -> str:
    cell = 52
    w = 7 * cell + 60
    x0, y0 = 30, 50
    parts = [text(w / 2, 24, title, 18, PURPLE)]
    for i, d in enumerate(WEEK):
        parts.append(text(x0 + i * cell + cell / 2, y0 + 12, d, 14, RED if i >= 5 else MUTED))
    for day in range(1, days + 1):
        idx = first_dow + day - 1
        r, c = divmod(idx, 7)
        x, y = x0 + c * cell, y0 + 28 + r * cell
        if day == ask_day:
            parts += [rect(x + 3, y + 3, cell - 6, cell - 6, YELLOW, ORANGE, 2.5, 8), text(x + cell / 2, y + cell / 2, day, 18)]
        elif day <= filled:
            parts += [rect(x + 3, y + 3, cell - 6, cell - 6, LIGHT, "#c9c1ef", 1.5, 8), text(x + cell / 2, y + cell / 2, day, 17)]
        else:
            parts.append(rect(x + 3, y + 3, cell - 6, cell - 6, "#ffffff", "#e6e1f7", 1.5, 8))
    rows = (first_dow + days + 6) // 7
    return svg(w, y0 + 28 + rows * cell + 14, *parts)


# ------------------------------------------------------------------ odamlar gapiradi, turnir, tangalar, narx
def speakers(lines: list[tuple[str, str]]) -> str:
    """[(ism, gap)] — har biri o'z pufagida (gap qisqa bo'lsin)."""
    w = 600
    rowh = 64
    parts = []
    for i, (name, said) in enumerate(lines):
        y = 20 + i * rowh
        color = PALETTE[i % len(PALETTE)]
        parts += [circle(46, y + 26, 22, color, INK), text(46, y + 26, name, 16, "#ffffff"),
                  rect(86, y + 4, w - 110, 44, "#ffffff", color, 2.5, 18),
                  poly([(86, y + 20), (76, y + 30), (88, y + 32)], "#ffffff", color, 2.5),
                  rect(86.5, y + 18, 4, 16, "#ffffff", "#ffffff", 0),
                  text(104, y + 26, f"«{said}»", 17, INK, "start")]
    return svg(w, 30 + len(lines) * rowh, *parts)


def round_robin(n: int, edges: bool = True, note: str = "") -> str:
    """n ta jamoa (nuqta) va (``edges``) hamma juftliklar — «har biri har biri bilan bir marta»."""
    w, h = 300, 260
    cx, cy, r = 150, 128, 96
    pts = [(cx + r * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + r * math.sin(-math.pi / 2 + 2 * math.pi * i / n))
           for i in range(n)]
    parts = [line(*pts[i], *pts[j], "#b9b2d8", 2.5) for i in range(n) for j in range(i + 1, n)] if edges else []
    for i, (x, y) in enumerate(pts):
        parts += [circle(x, y, 17, PALETTE[i % len(PALETTE)], INK), text(x, y, i + 1, 15, "#ffffff")]
    if note:
        parts.append(text(w / 2, h - 10, note, 14, MUTED))
    return svg(w, h + (10 if note else 0), *parts)


def cut_corners(kind: str, cuts: list[int]) -> str:
    """Qog'oz (``kind``: to'rtburchak | uchburchak) va qaychi bilan qirqiladigan burchaklar (uzuq chiziq)."""
    if kind == "uchburchak":
        pts = [(280, 24), (480, 196), (80, 196)]
    else:
        pts = [(110, 30), (450, 30), (450, 190), (110, 190)]
    parts = [poly(pts, "#fff7ea", INK, 3)]
    n = len(pts)
    for i in cuts:
        x, y = pts[i]
        (ax, ay), (bx, by) = pts[i - 1], pts[(i + 1) % n]
        t = 0.24 if kind == "uchburchak" else 0.2
        p1 = (x + (ax - x) * t, y + (ay - y) * t)
        p2 = (x + (bx - x) * t, y + (by - y) * t)
        parts.append(poly([(x, y), p1, p2], "#ffe1e4", "none", 0))
        parts.append(line(*p1, *p2, RED, 3, "7 6"))
        mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
        parts += [circle(mx - 6, my - 6, 5, "none", RED, 2), circle(mx + 6, my - 6, 5, "none", RED, 2),
                  line(mx - 3, my - 2, mx + 9, my + 12, RED, 2), line(mx + 3, my - 2, mx - 9, my + 12, RED, 2)]
    return svg(560, 220, *parts)


def coins(values: list[int]) -> str:
    w = 600
    parts = []
    for i, v in enumerate(values):
        x = 80 + i * 150
        r = 30 + i * 6
        fill = ["#d8dde6", "#f3d27a", "#e8b26a", "#c9e7d6"][i % 4]
        parts += [circle(x, 80, r, fill, INK, 3), circle(x, 80, r - 7, "none", MUTED, 1.5),
                  text(x, 76, v, 18), text(x, 96, "so'm", 11, MUTED)]
    return svg(w, 160, *parts)


def price_tag(price: str, badge: str) -> str:
    w, h = 460, 200
    parts = [poly([(80, 40), (330, 40), (380, 100), (330, 160), (80, 160)], "#fff4e0", INK, 3),
             circle(345, 100, 9, "#ffffff", INK, 2), text(200, 88, price, 30, INK), text(200, 128, "so'm", 18, MUTED),
             circle(110, 46, 38, RED, INK, 2), text(110, 46, badge, 20, "#ffffff")]
    return svg(w, h, *parts)


def paper_folds(folds: int) -> str:
    w, h = 600, 180
    parts = []
    size = 110
    x = 30
    for k in range(folds + 1):
        fw = size / (2 ** ((k + 1) // 2))
        fh = size / (2 ** (k // 2))
        parts.append(rect(x, 30 + (size - fh), fw, fh, "#fff7ea", INK, 2.5, 3))
        if k == folds:
            parts.append(circle(x + fw / 2, 30 + size - fh / 2, 8, INK, INK))
            parts.append(text(x + fw / 2, 158, "teshik", 14, MUTED))
        else:
            parts.append(text(x + fw + 22, 30 + size / 2 + 20, "→", 26, PURPLE))
        x += fw + 52
    return svg(w, h, *parts)


def boxes_nested(big: int, mid: int, small: int) -> str:
    w, h = 600, 200
    parts = []
    for i in range(big):
        bx = 30 + i * 190
        parts.append(rect(bx, 30, 170, 140, "#fff4e0", ORANGE, 3, 8))
        for j in range(mid):
            mx = bx + 12 + j * 80
            parts.append(rect(mx, 60, 68, 96, "#e8f7f1", TEAL, 2.5, 6))
            for k in range(small):
                parts.append(rect(mx + 8 + (k % 2) * 28, 72 + (k // 2) * 28, 22, 22, LIGHT, PURPLE, 2, 4))
    return svg(w, h, *parts)
