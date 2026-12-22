"""Gilam va joynamoz naqshlari (PIL) → tex/*.png"""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex")
os.makedirs(D, exist_ok=True)


def star(d, cx, cy, r, n=8, k=0.7, fill=None, rot=0, outline=None, w=1):
    p = []
    for i in range(n * 2):
        a = rot + math.pi * i / n
        q = r if i % 2 == 0 else r * k
        p.append((cx + math.cos(a) * q, cy + math.sin(a) * q))
    d.polygon(p, fill=fill, outline=outline, width=w)


def flower(d, cx, cy, r, c1, c2, n=6):
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = cx + math.cos(a) * r * 0.62, cy + math.sin(a) * r * 0.62
        d.ellipse((x - r * 0.36, y - r * 0.36, x + r * 0.36, y + r * 0.36), fill=c1)
    d.ellipse((cx - r * 0.34, cy - r * 0.34, cx + r * 0.34, cy + r * 0.34), fill=c2)


def border(d, W, H, ins, w, bg, fg, fg2, kind):
    d.rectangle((ins, ins, W - ins, H - ins), fill=bg)
    sides = [((ins, ins), (W - ins, ins)), ((W - ins, ins), (W - ins, H - ins)), ((W - ins, H - ins), (ins, H - ins)), ((ins, H - ins), (ins, ins))]
    mid = ins + w / 2
    L = [(mid, mid, W - mid, mid), (W - mid, mid, W - mid, H - mid), (W - mid, H - mid, mid, H - mid), (mid, H - mid, mid, mid)]
    for x0, y0, x1, y1 in L:
        n = max(1, round(math.hypot(x1 - x0, y1 - y0) / (w * (1.3 if kind != "tri" else 0.8))))
        for i in range(n):
            t = i / n
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            if kind == "flower":
                flower(d, x, y, w * 0.4, fg, fg2)
                tx, ty = x + (x1 - x0) / n / 2, y + (y1 - y0) / n / 2
                star(d, tx, ty, w * 0.2, 4, 0.4, fg2)
            elif kind == "star":
                star(d, x, y, w * 0.44, 8, 0.62, fg)
                star(d, x, y, w * 0.2, 8, 0.62, fg2)
            elif kind == "tri":
                star(d, x, y, w * 0.42, 4, 0.36, fg if i % 2 else fg2)


def mihrab(W, H, ins, k=0.62):
    """Mehrob ravog'i nuqtalari"""
    x0, x1, yb = ins, W - ins, H - ins
    top, sh = ins + (H - 2 * ins) * 0.07, ins + (H - 2 * ins) * 0.27
    p = [(x0, yb), (x0, sh)]
    n = 26
    for i in range(n + 1):
        t = i / n
        x = x0 + (W / 2 - x0) * t
        y = sh - (sh - top) * (0.55 * math.sin(t * math.pi / 2) ** 0.8 + 0.45 * t**2.6)
        y += math.sin(t * math.pi * 5) * 5
        p.append((x, y))
    p += [(W - x, y) for x, y in p[::-1]]
    return p


def save(im, name, seed=1):
    a = np.asarray(im).astype(np.float32)
    rn = np.random.default_rng(seed)
    H, W = a.shape[:2]
    # tolalar: gorizontal qatorlar, rang o'zgarishi (abrash)
    row = np.repeat(rn.normal(0, 1, (H // 5 + 1, 1, 1)), 5, 0)[:H]
    band = np.interp(np.arange(H), np.linspace(0, H, 14), rn.normal(0, 1, 14))[:, None, None]
    px = rn.normal(0, 1, (H // 3 + 1, W // 3 + 1, 1)).repeat(3, 0).repeat(3, 1)[:H, :W]
    a = a * (1 + 0.035 * row + 0.05 * band + 0.06 * px)
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)).save(f"{D}/{name}.png")


def prayer(name, P, seed=1):
    W, H = 1000, 1600
    bg, field, fg, fg2, br1, br2, line = P
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    d.rectangle((14, 14, W - 14, H - 14), fill=line)
    border(d, W, H, 24, 38, br2, fg2, line, "tri")
    border(d, W, H, 66, 100, br1, fg, fg2, "flower")
    border(d, W, H, 170, 30, br2, line, fg, "tri")
    ins = 206
    d.rectangle((ins, ins, W - ins, H - ins), fill=br1)
    # mehrob burchaklari naqshi
    for sx in (-1, 1):
        # islimiy novda: spiral va barglar
        ox = W / 2 + sx * (W / 2 - ins - 78)
        oy = 292
        pts = []
        for i in range(70):
            t = i / 69
            an = math.pi * 0.5 + t * math.pi * 2.6
            q = 62 * (1 - t * 0.82)
            pts.append((ox + sx * math.cos(an) * q, oy + math.sin(an) * q))
        tail = [(ox - sx * t * 150 + sx * math.sin(t * 3) * 10, oy + 62 + math.sin(t * math.pi) * 26 - t * 96) for t in (i / 20 for i in range(21))]
        d.line(tail[::-1] + pts, fill=fg2, width=8, joint="curve")
        down = [(ox + sx * 52 * math.sin(t * 2.2), oy + 62 + t * 190) for t in (i / 20 for i in range(21))]
        d.line(down, fill=fg2, width=7, joint="curve")
        star(d, pts[-1][0], pts[-1][1], 24, 8, 0.6, fg)
        star(d, pts[-1][0], pts[-1][1], 11, 8, 0.6, line)

        def lf(x, y, an, L):
            c, s2 = math.cos(an), math.sin(an)
            pp = [(0, 0), (L * 0.3, -L * 0.2), (L * 0.7, -L * 0.16), (L, 0), (L * 0.7, L * 0.16), (L * 0.3, L * 0.2)]
            d.polygon([(x + a * c - b * s2, y + a * s2 + b * c) for a, b in pp], fill=fg)

        for k, (x, y) in enumerate(tail[3::4]):
            lf(x, y, (-1.9 if k % 2 else 1.3) if sx > 0 else (-1.2 if k % 2 else 1.8), 34)
        for k, (x, y) in enumerate(down[4::4]):
            lf(x, y, 0.5 if k % 2 else 2.6, 32)
        for k in range(8, 60, 9):
            x, y = pts[k]
            lf(x, y, math.atan2(y - oy, x - ox) + 0.5 * sx, 26 * (1 - k / 110))
    p = mihrab(W, H, ins + 4)
    for g, c in ((0, line), (10, fg2), (18, field)):
        q = [(W / 2 + (x - W / 2) * (1 - g / 300), H / 2 + (y - H / 2) * (1 - g / 640) + g * 0.2) for x, y in p]
        d.polygon(q, fill=c)
    # osma chiroq
    cx, cy = W / 2, 610
    d.line((cx, 345, cx, cy - 95), fill=fg2, width=5)
    for i in range(7):
        d.ellipse((cx - 6, 360 + i * 26, cx + 6, 372 + i * 26), fill=fg)
    d.polygon([(cx - 34, cy - 95), (cx + 34, cy - 95), (cx + 20, cy - 60), (cx + 62, cy), (cx + 26, cy + 60), (cx + 40, cy + 86), (cx - 40, cy + 86), (cx - 26, cy + 60), (cx - 62, cy), (cx - 20, cy - 60)], fill=fg2)
    flower(d, cx, cy, 30, fg, line, 6)
    # pastki daraxt/gulshox
    for s in range(-3, 4):
        x1 = cx + s * 62
        y1 = 1020 + abs(s) * 46
        d.line([(cx, 1330), (cx + s * 26, 1200), (x1, y1)], fill=fg2, width=6, joint="curve")
        flower(d, x1, y1, 32 - abs(s) * 2, fg if s % 2 else line, fg2, 6)
        for t in (0.35, 0.65):
            star(d, cx + s * 26 * 2 * t * 0.8, 1330 - (1330 - y1) * t, 13, 4, 0.45, fg)
    d.polygon([(cx - 64, 1330), (cx + 64, 1330), (cx + 40, 1385), (cx - 40, 1385)], fill=fg2)
    for x in range(ins + 60, W - ins - 40, 74):
        for y in range(700, 1380, 84):
            if abs(x - cx) > 230:
                star(d, x, y, 10, 4, 0.4, fg2)
    save(im, name, seed)


def bukhara(name, W, H, P, seed=2, cols=4):
    """Buxoro gilami: sakkizburchak gullar"""
    bg, g1, g2, ivory, dark, acc = P
    im = Image.new("RGB", (W, H), dark)
    d = ImageDraw.Draw(im)
    border(d, W, H, 12, 44, dark, ivory, acc, "tri")
    border(d, W, H, 60, 92, g1, ivory, acc, "star")
    border(d, W, H, 156, 34, dark, acc, ivory, "tri")
    ins = 194
    d.rectangle((ins, ins, W - ins, H - ins), fill=bg)
    cw = (W - 2 * ins) / cols
    rows = max(1, round((H - 2 * ins) / (cw * 0.78)))
    ch = (H - 2 * ins) / rows
    for j in range(rows):
        for i in range(cols):
            cx, cy = ins + (i + 0.5) * cw, ins + (j + 0.5) * ch
            a, b = cw * 0.4, ch * 0.4
            o = lambda s: [(cx - a * s, cy - b * 0.45 * s), (cx - a * 0.5 * s, cy - b * s), (cx + a * 0.5 * s, cy - b * s), (cx + a * s, cy - b * 0.45 * s), (cx + a * s, cy + b * 0.45 * s), (cx + a * 0.5 * s, cy + b * s), (cx - a * 0.5 * s, cy + b * s), (cx - a * s, cy + b * 0.45 * s)]
            d.polygon(o(1.0), fill=dark)
            d.polygon(o(0.93), fill=ivory)
            d.polygon(o(0.8), fill=g2)
            d.pieslice((cx - a * 0.72, cy - b * 0.8, cx + a * 0.72, cy + b * 0.8), 0, 90, fill=g1)
            d.pieslice((cx - a * 0.72, cy - b * 0.8, cx + a * 0.72, cy + b * 0.8), 180, 270, fill=g1)
            star(d, cx, cy, b * 0.52, 8, 0.6, dark)
            star(d, cx, cy, b * 0.4, 8, 0.6, ivory)
            star(d, cx, cy, b * 0.2, 4, 0.5, acc)
            if i < cols - 1 and j < rows - 1:
                x, y = cx + cw / 2, cy + ch / 2
                star(d, x, y, ch * 0.2, 4, 0.42, dark)
                star(d, x, y, ch * 0.13, 4, 0.42, acc)
    save(im, name, seed)


def stripes(name, W, H, cols, seed=3):
    im = Image.new("RGB", (W, H), cols[0])
    d = ImageDraw.Draw(im)
    rn = random.Random(seed)
    y = 0
    i = 0
    while y < H:
        h = rn.choice([18, 26, 40, 64, 90])
        c = cols[i % len(cols)]
        d.rectangle((0, y, W, y + h), fill=c)
        if h >= 40:
            c2 = cols[(i + 2) % len(cols)]
            for x in range(0, W + 60, int(h * 1.1)):
                star(d, x + h * 0.5, y + h / 2, h * 0.38, 4, 0.42, c2)
        y += h
        i += 1
    save(im, name, seed)


prayer("mat1", ("#0d3b2d", "#12493a", "#e9ddbf", "#c59b48", "#0f4133", "#e4d6b4", "#0a2a20"), 1)
prayer("mat2", ("#5b1a1c", "#6d2022", "#ecdcbd", "#c9944a", "#4a1517", "#e2cfa9", "#26100f"), 2)
prayer("mat3", ("#1b2f4a", "#24406a", "#e8dcc4", "#bf9550", "#182a45", "#dccba6", "#0e1a2c"), 3)
prayer("mat4", ("#cdb990", "#e6d8b8", "#8c3b2c", "#2f5a4a", "#d9c79f", "#8c3b2c", "#3c2c1c"), 4)
bukhara("rug1", 1600, 1200, ("#7c1f1d", "#8f2a22", "#16293b", "#e6d6b4", "#1c1413", "#c98a3a"), 5, 5)
bukhara("rug2", 1600, 1200, ("#214e40", "#2d6452", "#7a2a24", "#e8dcbf", "#10231c", "#c89a48"), 6, 5)
stripes("kilim1", 1200, 1200, ["#e5d7b8", "#8c3b2c", "#e5d7b8", "#2f5a4a", "#c08a42", "#e5d7b8", "#33291f"], 7)
stripes("kilim2", 1200, 1200, ["#ded0b0", "#6d5136", "#ded0b0", "#a67b45", "#ded0b0", "#3a2c1f"], 8)
print("rugs ok")
