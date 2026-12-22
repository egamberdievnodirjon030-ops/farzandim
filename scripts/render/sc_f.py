"""Safar, juma, ro'za, tabiat, sabr va shukr"""
import bmesh
from props import *
from sc_d import lid, rose, petal, censer
from sc_e import path_scene, striped2


def desert(tod, seed=6, **k):
    m = light(tod, **k)
    dunes(260, 260, 620, 9, seed, (0, 126, -5.5))
    T(grid(26, 20, 420, 360, lambda x, y: (fbm(x * 0.25, y * 0.25, 4, 3) - 0.5) * 0.5 + 0.014 * np.sin((y + (fbm(x * 0.8, y * 0.8, 3, 5) - 0.5) * 2.6) * 26) * np.clip(1.3 - np.abs(y) / 11, 0, 1), sand("#b98d5d", "#e0bd90", 0.0, 1.6)), (0, 7, -0.12))
    return m


@scene("ulovga-minish-duosi")
def _():
    m = desert("morning", key=0.2, sun=(22, 118, 6.6, "#ffd9a2", 0.6))
    T(saddle(1.0), (0.1, 2.9, 0.02), (0, 0, 62))
    T(waterskin(), (-0.85, 2.5, 0.0), (0, 0, -20))
    T(folded(0.4, 0.3, 2, fabric("#c9a874", None, 160), 0.03), (0.95, 2.4, 0.0), (0, 0, 14))
    T(staff(1.3), (0.72, 3.35, 0.0), (-8, 12, 0))
    P(-3.0, 8, 5.4, 5, 3)
    camera((0.0, -0.4, 1.15), (0.05, 4, 0.85), 34, (0.1, 2.9, 0.8), 6)
    return merge(m, fit="saddle waterskin", fx=dict(wind=0.8, dust=0.6, birds=[0.14, 5, 0.7]))


def footprints(path, m=None, r=0.13, gz_=None):
    """Tuya izlari: qum yuzasidagi haqiqiy botiqlar (yo'l bo'ylab mayda to'rli yer parchasi)"""
    m = m or sand("#b98d5d", "#e0bd90", 0.0, 1.6)
    base = gz_ or (lambda x, y: (fbm(x * 0.25, (y - 7) * 0.25, 4, 3) - 0.5) * 0.5 + 0.014 * np.sin(((y - 7) + (fbm(x * 0.8, (y - 7) * 0.8, 3, 5) - 0.5) * 2.6) * 26) * np.clip(1.3 - np.abs(y - 7) / 11, 0, 1) - 0.12)
    P_ = np.array(path)
    xs, ys = P_[:, 0], P_[:, 1]
    y0, y1 = ys[0] - 0.3, ys[-1] + 0.5
    ny, nx, W = 950, 116, 0.6
    Y = np.linspace(0, 1, ny + 1) ** 1.35 * (y1 - y0) + y0
    U = np.linspace(-W, W, nx + 1)
    cx = np.interp(Y, ys, xs)
    X = cx[:, None] + U[None]
    YY = np.repeat(Y[:, None], nx + 1, 1)
    Z = base(X, YY)
    e = np.clip((W - np.abs(U)) / 0.12, 0, 1)[None] * np.clip((Y - y0) / 0.15, 0, 1)[:, None] * np.clip((y1 - Y) / 0.4, 0, 1)[:, None]
    Z = Z + 0.003 * e - 0.02 * (1 - e)
    dn_ = np.zeros_like(Z)
    rn = random.Random(4)
    for i in range(1, len(path)):
        (ax, ay), (bx, by) = path[i - 1], path[i]
        L = math.hypot(bx - ax, by - ay) or 1
        tx, ty = (bx - ax) / L, (by - ay) / L
        s = 1 if i % 2 else -1
        ox, oy = bx - ty * 0.2 * s + rn.uniform(-0.03, 0.03), by + tx * 0.2 * s + rn.uniform(-0.05, 0.05)
        j0, j1 = np.searchsorted(Y, [oy - 0.4, oy + 0.4])
        dx, dy = X[j0:j1] - ox, YY[j0:j1] - oy
        a, b = dx * ty - dy * tx, dx * tx + dy * ty  # ko'ndalang, bo'ylama
        k = r * 0.62
        q = np.minimum(np.hypot((a - k * 0.62) / k, b / (k * 1.5)), np.hypot((a + k * 0.62) / k, b / (k * 1.5)))
        w = q + (fbm(X[j0:j1] * 9, YY[j0:j1] * 9, 3, 2) - 0.5) * 0.16
        dn_[j0:j1] += -0.028 * np.clip((1.05 - w) / 0.35, 0, 1) + 0.007 * np.exp(-(((w - 1.2) / 0.15) ** 2))
    Z = Z + dn_
    vs = np.stack([X.ravel(), YY.ravel(), Z.ravel()], 1)
    a = (np.arange(ny)[:, None] * (nx + 1) + np.arange(nx)[None]).ravel()
    return mesh("ground", vs.tolist(), np.stack([a, a + 1, a + nx + 2, a + nx + 1], 1).tolist(), m)


@scene("safar-duosi")
def _():
    m = desert("maghrib", key=0.13)
    T(tent((0, 0, 0), 0, 1.0, lit="fire"), (-2.6, 9.0, 0.0), (0, 0, 24)) if False else tent((-2.7, 9.0, -0.05), 24, 1.0, lit="fire")
    r = random.Random(2)
    pth = [(0.5 + 0.9 * math.sin(i * 0.24) + i * 0.09, 2.0 + i * 0.75) for i in range(22)]
    footprints(pth)
    T(lantern(0.34, power=14), (0.95, 2.6, 0.02))
    T(waterskin(), (1.3, 2.9, 0.0), (0, 0, 20))
    T(folded(0.4, 0.3, 2, fabric("#7c3527", None, 160), 0.035), (1.45, 2.5, 0.0), (0, 0, -8))
    T(staff(1.2), (1.45, 2.55, 0.09), (0, 84, 24))
    P(3.6, 12, 5.6, 5, 5)
    camera((0.1, -0.8, 1.4), (0.2, 8, 1.65), 31, (0.8, 2.8, 0.2), 8)
    return merge(m, fit="lantern waterskin", L=dict(fire="f"), fx=dict(wind=0.6, stars=0.5, hor=0.5, dust=0.4))


@scene("payshanba-safar")
def _():
    m = desert("fajr", 9, key=0.13)
    pth = [(-0.3 - 0.8 * math.sin(i * 0.2) + i * 0.02, 1.7 + i * 0.75) for i in range(26)]
    footprints(pth)
    r = random.Random(4)
    # yetti kun — yetti tosh ustuncha, beshinchisi yorug'
    for i in range(7):
        x, y = 1.0 + i * 0.36, 2.9 + i * 1.05
        for k in range(4):
            T(rock_like(0.17 * (1 - k * 0.19), None, (0, 0, 0), i * 4 + k, stone("#8a7a66", "#c2b094", 3), 0.55), (x, y, 0.06 + k * 0.125), (0, 0, r.uniform(0, 90)))
        if i == 4:
            T(lantern(0.42, power=46), (x, y, 0.5))
    P(-3.6, 8, 5.6, 5, 5)
    P(-4.6, 10, 6.2, 4, 8)
    camera((0.1, -0.9, 1.45), (0.5, 7, 1.3), 31, (1, 5, 0.4), 8)
    return merge(m, L=dict(fire="f"), fx=dict(wind=0.6, dust=0.5, birds=[0.2, 5, 0.6]))


@scene("manzilga-tushish")
def _():
    m = desert("isha", 6, key=0.065)
    tent((-1.75, 6.2, 0.0), 20, 1.0, lit="in")
    T(campfire(1.15, power=95, flames=4), (0.75, 3.2, 0.02))
    T(jug(0.34, "red"), (1.4, 3.3, 0.02))
    T(folded(0.5, 0.36, 2, fabric("#7c3527", None, 160), 0.035), (0.0, 2.7, 0.0), (0, 0, 14))
    T(waterskin(), (1.55, 2.7, 0.0), (0, 0, -30))
    P(3.4, 9.5, 5.4, 5, 5)
    camera((0.0, -1.0, 1.25), (0.0, 5, 1.55), 31, (0.5, 3.5, 0.4), 7)
    return merge(m, fit="campfire jug waterskin", L={"fire": "f", "in": "f"}, fx=dict(ember=[0.651, 0.77, 18], wind=0.5, steam=[[0.651, 0.72, 0.45, 0.4, [0.05, 0.04, 0.04]]]))


@scene("safardan-qaytish")
def _():
    m = desert("asr", 6, key=0.2)
    # tepadan Madina ko'rinadi
    r = random.Random(3)
    for i in range(9):
        house(4.6, 4, 3.0, (-9 + i * 2.5 + r.uniform(-0.6, 0.6), 27 + (i % 3) * 5, -0.6), r.uniform(-18, 18), i, windows=1, n=20)
    masjid((0.5, 24, -0.5), 0, 5, s=0.9, detail=False)
    for i in range(12):
        palm(5.6 + r.uniform(-0.6, 1.2), 22, (r.uniform(-13, 13), r.uniform(21, 40), -0.7), 5, 1.0, seed=i)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    T(saddlebag(), (0.95, 4.15, 0.05), (0, 0, -16))
    T(staff(1.3), (0.42, 4.5, 0.0), (0, 9, 30))
    T(waterskin(), (1.62, 4.0, 0.0), (0, 0, 34))
    pth = [(-0.6 + 0.5 * math.sin(i * 0.3), 1.6 + i * 0.75) for i in range(22)]
    footprints(pth)
    camera((0.0, -0.9, 1.9), (0.1, 10, 1.05), 30, (0.7, 4.3, 0.5), 9)
    return merge(m, fx=dict(wind=0.8, birds=[0.12, 7, 0.8], ray=[0.05, 0.0, 0.16, 1.2, [1, .85, .58]]))


def saddlebag():
    """Xurjun"""
    m = image_cloth(TEX + "/kilim1.png") if False else striped2("#7c3527", "#efe0bf", 7)
    o = []
    for s in (-1, 1):
        p = pillow(0.42, 0.42, 0.26, m)
        T(p, (s * 0.24, 0, 0.17), (72, 0, 0))
        o.append(p)
    st = cloth_drape(0.42, 0.24, m, 0.004, 3)
    T(st, (0, 0.03, 0.36))
    o.append(st)
    return group("bag", o)


@scene("baland-past-zikr")
def _():
    m = light("morning", key=0.2, sun=(24, -58, 6.5, "#ffd9a2", 0.6))
    # yo'l balandga ko'tarilib, pastga tushadi
    f = lambda x, y: 2.1 * np.exp(-(((x + 1.0) / 4.2) ** 2 + ((y - 10) / 3.6) ** 2)) + (fbm(x * 0.7, y * 0.7, 5, 4) - 0.5) * 0.26
    rx = lambda y: 1.5 * np.sin((y - 1.5) * 0.36)
    pf = lambda x, y: np.exp(-((x - rx(y)) / 0.5) ** 4)
    T(grid(26, 22, 460, 420, lambda x, y: f(x, y + 10) - 0.05 * pf(x, y + 10) + (1 - pf(x, y + 10)) * (fbm(x * 4, y * 4, 4, 5) - 0.5) * 0.09, sand("#a57f50", "#d8b581", 0.06, 1.3)), (0, 10, 0))
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.5)
    fz = lambda x, y: float(f(np.array([x]), np.array([y]))[0])
    st = stone("#8a7a66", "#cbb99c", 3)
    for i in range(24):
        y = 1.8 + i * 0.4
        for s in (-1, 1):
            x = float(rx(y)) + s * 0.62
            T(rock_like(0.085, None, (0, 0, 0), i * 2 + s, st, 0.75), (x, y, fz(x, y) + 0.02))
    r = random.Random(5)
    rocks(150, lambda q: (q.uniform(-6, 6), q.uniform(1.5, 14)), 0.03, 0.13, st, 4, fz)
    bush(0.35, (-1.9, 3.0, fz(-1.9, 3.0) + 0.12), 3)
    bush(0.4, (2.6, 4.6, fz(2.6, 4.6) + 0.12), 5)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.1, -1.4, 1.6), (0.0, 9, 1.65), 31, (0, 7, 1), 9)
    return merge(m, fx=dict(wind=0.8, birds=[0.16, 6, 0.8], ray=[0.05, 0.0, 0.16, 1.2, [1, .88, .62]]))


@scene("yol-haqqi")
def _():
    m = light("asr", key=0.2)
    ground()
    T(grid(3.0, 26, 160, 500, lambda x, y: (fbm(x * 4, y * 4, 4, 5) - 0.5) * 0.04 + 0.05, sand("#a57f50", "#d3ae7b", 0.1, 1.5)), (0, 11, 0))
    H(-4.1, 5.0, 5.2, 4.4, 2.9, 88, 1, windows=1)
    H(4.1, 5.6, 5.4, 4.4, 2.9, -88, 4, windows=1)
    H(-4.3, 11, 5.0, 4.4, 3.2, 86, 6, windows=1)
    H(4.3, 12, 5.0, 4.4, 2.8, -86, 7, windows=1)
    # yo'l chetidagi tosh o'rindiqlar bo'sh
    for s, y in ((-1, 2.9), (1, 3.6)):
        T(rough_box(0.46, 1.5, 0.42, lime("#cbb78f", 2, 0.5), amp=0.02, seed=3, n=20, cr=0.03, taper=0.01), (s * 1.42, y, 0.0))
    T(pillow(0.42, 0.4, 0.12, fabric("#7c3527")), (-1.42, 2.7, 0.42), (0, 0, 88))
    T(jug(0.4, "red"), (1.42, 3.2, 0.42))
    aw = hanging("rido", striped2("#7c3527", "#efe0bf"), 2.4, 1.2, 3, 0.03)
    T(aw, (-1.72, 5.0, 2.45), (-60, 0, 90))
    P(0.5, 18, 6, 4, 3)
    camera((0.0, -1.0, 1.5), (0.0, 7, 1.4), 30, (0, 4, 0.8), 8)
    return merge(m, fx=dict(wind=0.7, dust=0.5, birds=[0.16, 5, 0.7]))


# ── juma ─────────────────────────────────────────────────────────
@scene("juma-tayyorgarlik")
def _():
    niche_wall([(0.0, 0.5, 1.25, 1.3, 0.42)], 9, 4, lime("#e6d8bb", 1.2, 0.5), y=0.8)
    T(turban(None, 0.12), (-0.36, 0.98, 0.5)) if False else None
    T(folded(0.34, 0.24, 4, fabric("#fbf8f0"), 0.026), (-0.3, 0.95, 0.5), (0, 0, 6))
    T(turban(None, 0.105), (-0.3, 0.95, 0.605))
    T(jug(0.3, "brown", m=None) if False else jug(0.3, "red"), (0.14, 1.02, 0.5))
    T(attar(0.12), (0.36, 0.92, 0.5), None, 1.2)
    T(miswak(0.17, 0.0068, 2), (0.02, 0.86, 0.505), (0, 0, 12))
    T(mosque_lamp("fire", 0.55, 8), (0.0, 0.98, 1.42))
    sp = spot((-0.6, -0.8, 2.2), (0, 0.95, 0.7), 60, "#ffe0b0", 34, 0.8, 0.08)
    world("#7f8da3", 0.36)
    camera((0.0, -1.0, 1.05), (0, 0.85, 1.0), 40, (0, 0.95, 0.7), 6)
    return dict(fit="folded turban jug attar", key=0.17, L=dict(fire="f"), fx=dict(dust=0.6, steam=[[0.707, 0.82, 0.26, 0.2, [0.5, 0.48, 0.45]]]))


@scene("juma-tayyorgarlik#1")
def _():
    hall(3, 5, carpet="rug2", lit="fire", lamp_power=22)
    m = {}
    world("#b9c2cc", 0.4)
    # minbar
    wd = wood("#4a2613", "#8c5530", 1.4, "X", 0.4, 0.2)
    o = []
    for i in range(4):
        o.append(box(0.62, 0.34, 0.24 * (i + 1), wd, 0.012, (0, i * 0.34, 0.12 * (i + 1))))
    for s in (-1, 1):
        o.append(tube([(s * 0.33, -0.1, 0.0), (s * 0.33, -0.1, 0.72)], 0.028, wd, res=6, smooth_pts=False))
        o.append(tube([(s * 0.33, 1.15, 0.9), (s * 0.33, 1.15, 1.75)], 0.028, wd, res=6, smooth_pts=False))
        o.append(tube([(s * 0.33, -0.1, 0.72), (s * 0.33, 1.15, 1.6)], 0.022, wd, res=6, smooth_pts=False))
        for k in range(8):
            t = (k + 0.5) / 8
            o.append(tube([(s * 0.33, -0.1 + 1.25 * t, 0.1 + 0.9 * t), (s * 0.33, -0.1 + 1.25 * t, 0.72 + 0.88 * t)], 0.012, wd, res=5, smooth_pts=False))
        o.append(T(lathe([(0, 0), (0.035, 0.01), (0.03, 0.04), (0, 0.07)], gold(0.25), 24), (s * 0.33, -0.1, 0.72)))
        o.append(T(lathe([(0, 0), (0.035, 0.01), (0.03, 0.04), (0, 0.07)], gold(0.25), 24), (s * 0.33, 1.15, 1.75)))
    T(group("minbar", o), (0.55, 4.6, 0.0), (0, 0, 0))
    area((-3.2, 4.2, 2.2), (0.5, 4.8, 0.6), 1.0, 90, "#ffe2b0")
    camera((-0.25, 0.35, 1.25), (0.1, 6, 1.02), 30, (0.5, 4.6, 0.8), 8)
    return merge(m, fit="minbar", key=0.17, L=dict(fire="f"), fx=dict(dust=0.9, ray=[0.0, 0.1, 0.2, 1.3, [1, .86, .6]]))


@scene("kahf-surasi")
def _():
    # g'or ichidan: kun nuri va ochiq mushaf
    m = light("morning", key=0.125, sun=(30, 24, 6, "#ffd9a0", 0.6), sung="sun")
    st = stone("#6a5a49", "#a08b72", 0.9)
    T(grid(9, 9, 300, 300, lambda x, y: (fbm(x * 1.4, y * 1.4, 5, 3) - 0.5) * 0.1, sand("#8a6a48", "#c39c6c", 0.1, 1.6)), (0, 2.6, 0.0))
    cave(st)
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.6)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    T(rock_like(0.42, None, (0, 0, 0), 4, st, 0.5), (0.0, 1.75, 0.08))
    T(mushaf_on_rehal(1.5, TEX + "/kahf.png", TEX + "/kahf.png"), (0.0, 1.62, 0.24), (0, 0, 4))
    spot((0.0, 1.5, 2.0), (0, 1.62, 0.5), 9, "#ffe6b8", 30, 1.0, 0.1)
    camera((0.0, -0.75, 1.0), (0.0, 3, 0.95), 33, (0, 1.6, 0.5), 6)
    return merge(m, fit="mushaf", L=dict(sun=[0, 0.5, 0.45, 1.1, 1, 0.5]), fx=dict(dust=1.4, ray=[0.55, 0.12, 0.28, 1.4, [1, .87, .62], "sun"], cloud=None))


def cave(st, r=1.35, y=3.2, h=1.75, seed=4):
    """G'or og'zi: chetlari notekis tosh halqa"""
    nu, nv = 150, 90
    vs, uv = [], []
    for j in range(nv + 1):
        t = j / nv
        for i in range(nu + 1):
            a = -0.25 + (math.pi + 0.5) * i / nu
            yy = y - 5.0 * t
            q = (r + (2.6 - r) * min(1, t * 3.2) ** 0.7)
            ca, sa = math.cos(a), math.sin(a)
            n1 = float(fbm(np.array([ca * 1.6 + 7 + seed]), np.array([sa * 1.6 + yy * 0.7]), 6, seed, ridged=True)[0]) - 0.5
            q2 = q * (1 + 0.26 * n1)
            vs.append((ca * q2 * 1.05, yy, max(-0.3, sa * q2 * (h / r) * 0.92)))
            uv.append((i / nu, t))
    fs = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    o = mesh("cave", vs, fs, st, uvs=uv)
    r_ = random.Random(seed)
    for i in range(9):
        s = r_.choice([-1, 1])
        T(rock_like(r_.uniform(0.16, 0.42), None, (0, 0, 0), i, st, 0.8), (s * r_.uniform(0.95, 1.7), r_.uniform(1.8, 3.2), 0.05))
    return o


@scene("kahf-surasi#1")
def _():
    table("dark", sz=6)
    T(openbook(texl=TEX + "/kahf.png", texr=TEX + "/kahf.png"), (0.0, 0.0, 0.0), (0, 0, 0), 1.2)
    # o'nta chiroq — o'n oyat
    for i in range(10):
        a = math.radians(196 - i * 212 / 9)
        T(oil_lamp(power=2.4, s=0.62, lit="k%d" % (i // 2)), (math.cos(a) * 0.36, 0.05 + math.sin(a) * 0.235, 0), (0, 0, math.degrees(a) + 180))
    area((0.0, -0.2, 1.3), (0, 0, 0), 0.4, 3.6, "#b4c8ee")
    world("#26334d", 0.35)
    back_wall(1.0, mudplaster("#7d6147", "#a98863"))
    camera((0.0, -0.54, 0.6), (0, 0.045, 0.0), 45, (0, 0.0, 0.02), 6)
    return dict(fit="book lamp", key=0.1, T=14, L={"k%d" % i: dict(k=seq(5, i, 1, 0.0), f=0.7) for i in range(5)}, fx=dict(dust=0.4))


@scene("juma-salovat")
def _():
    niche_wall([(0.0, 0.5, 0.95, 1.35, 0.42)], 9, 4, lime("#e6dcc4", 1.2, 0.5), y=0.8)
    arabic("اللَّهُمَّ صَلِّ عَلَى مُحَمَّدٍ", 0, (0.0, 1.12, 1.12), width=0.74, depth=0.018, bev=0.0018, m=gold(0.2))
    T(vase_roses(), (0.0, 0.98, 0.5))
    T(censer(0.09), (0.3, 0.92, 0.5), None, 1.3)
    T(beads(loop(0.07, 0.05), 66, 0.0048), (-0.27, 0.88, 0.5))
    noor((0.0, 0.5, 2.0), (0, 1.1, 1.0), 16, 0.2, "#ffe6b8", "noor", 46)
    spot((-0.6, -0.8, 2.2), (0, 0.95, 0.75), 46, "#ffe0b0", 34, 0.8, 0.08)
    world("#8d9bb0", 0.36)
    camera((0.0, -0.9, 1.05), (0, 0.85, 0.95), 42, (0, 0.95, 0.8), 6)
    return dict(fit="vase censer beads", key=0.18, L=dict(noor=PULSE, fire="f"), fx=dict(steam=[[0.69, 0.8, 0.42, 0.3, [0.72, 0.71, 0.7]]], spark=[[0.5, 0.42, 0.4, 16, "255,226,160", PULSE, 0.4]], leaf=[4, "rgba(214,110,135,.9)"], dust=0.5))


def vase_roses(n=9):
    r = random.Random(5)
    o = [jug(0.17, "white", handle=False, spout=False)]
    for i in range(n):
        a = i * 2.4
        q = 0.015 + 0.028 * math.sqrt(i)
        f = rose(["#c8476c", "#e98aa0", "#f6d9cf"][i % 3], 0.027)
        T(f, (math.cos(a) * q, math.sin(a) * q, 0.25 - q * 0.5 + r.uniform(0, 0.02)), (math.sin(a) * -q * 520, math.cos(a) * q * 520, 0))
        o.append(f)
    gm = leaf("#2f5a24", "#5f8a38")
    for i in range(16):
        a = i * 0.9
        l = petal(0.02, gm)
        T(l, (math.cos(a) * 0.06, math.sin(a) * 0.06, 0.19 + r.uniform(0, 0.03)), (r.uniform(-40, 40), r.uniform(-40, 40), math.degrees(a) - 90), (0.7, 1.4, 1))
        o.append(l)
    return group("vase", o)


@scene("juma-ijobat-soati")
def _():
    # asrdan keyingi soat: shu'la mehrobga siljiydi
    hall(3, 5, carpet="rug1", lit="fire", lamp_power=8)
    m = {}
    world("#8d9bb0", 0.34)
    T(mat_rug("mat3", 1.25, 0.75, 0.01), (0.0, 3.4, 0.02), (0, 0, 90)) if False else T(mat_rug("mat3", 0.75, 1.25, 0.01), (0.0, 3.4, 0.02))
    T(hourglass(0.42, 0.25), (0.72, 3.5, 0.02))
    spot((-2.6, 1.0, 2.7), (0.0, 3.4, 0), 700, "#ffcb80", 15, 0.5, 0.05, "sun")
    spot((-0.6, 4.2, 2.4), (0.0, 3.4, 0.0), 60, "#ffe6b0", 26, 0.9, 0.06, "noor")
    camera((-0.1, 0.4, 1.35), (0.05, 5, 0.85), 30, (0, 3.4, 0.2), 8)
    return merge(m, fit="rug hourglass", key=0.13, T=14, L=dict(fire="f", sun=[0, 0.7, 0.5, 1, 1, 0.7], noor=[0, 0, 0.4, 0, 0.6, 1, 0.9, 1, 1, 0]), fx=dict(dust=1.0, ray=[0.1, 0.0, 0.18, 1.4, [1, .8, .5], "sun"], spark=[[0.5, 0.78, 0.24, 16, "255,226,160", [0, 0, 0.4, 0, 0.62, 1, 0.9, 1, 1, 0], 0.5]]))


@scene("juma-ijobat-soati#1")
def _():
    m = light("asr", key=0.15, sun=(17, 112, 6.4, "#ffbe7a", 0.7), warm=(14, "#ffbe74", 0.8, 5, 5))
    # o'n ikki soat: soya soati
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    box(4, 4, 0.12, tiles(k=0.9), 0.02, (0, 2.4, -0.06))
    b = [lathe([(0, 0), (0.62, 0), (0.62, 0.05), (0.56, 0.09), (0, 0.09)], stone("#a99a83", "#d9ccb5", 2), 72)]
    for i in range(12):
        a = math.radians(i * 30)
        b.append(box(0.022, 0.1 if i % 3 else 0.17, 0.012, gold(0.25), 0.002, (math.sin(a) * 0.46, math.cos(a) * 0.46, 0.092), (0, 0, -i * 30)))
    g = mesh("gnomon", [(-0.008, -0.12, 0.09), (0.008, -0.12, 0.09), (0.008, 0.2, 0.09), (-0.008, 0.2, 0.09), (-0.008, 0.2, 0.4), (0.008, 0.2, 0.4)], [(0, 1, 5, 4), (0, 4, 3), (1, 2, 5), (3, 4, 5, 2), (0, 3, 2, 1)], gold(0.25), smooth=False)
    b.append(g)
    T(group("dial", b), (0.0, 2.4, 0.0), (0, 0, -8), 1.15)
    P(-2.7, 6.5, 5.4, 5, 3)
    P(2.9, 8.2, 5.8, 4, 7)
    masjid((0.3, 16, -0.4), 0, 5, s=0.9, detail=False)
    camera((0.0, -0.6, 1.55), (0.0, 5, 0.52), 28, (0, 2.4, 0.15), 6)
    return merge(m, fx=dict(wind=0.6, ray=[0.6, 0.3, 0.26, 1.4, [1, .78, .46]], birds=[0.2, 6, 0.7]))


# ── ro'za ────────────────────────────────────────────────────────
@scene("dushanba-payshanba")
def _():
    # hafta: yetti tokcha, ikkitasi yorug'
    cuts = [(-1.74 + i * 0.58, 0.55, 0.42, 0.78, 0.4) for i in range(7)]
    niche_wall(cuts, 9, 4, lime("#d9c8a4", 1.2, 0.5), y=0.9)
    for i in range(7):
        x = -1.74 + i * 0.58
        if i in (0, 3):
            T(lantern(0.27, power=12, lit="d%d" % (0 if i == 0 else 1)), (x, 1.05, 0.55))
            T(plate(0.05, 0.012, "white"), (x - 0.09, 0.95, 0.55))
            T(dates(3, 0.022, 2, layers=1), (x - 0.09, 0.95, 0.555))
        else:
            T(cup(0.04, 0.075, "buff"), (x, 1.02, 0.55))
    box(12, 6, 0.1, lime("#cbb78f", 1.2, 0.5), 0, (0, -2.1, 0.0))
    area((-1.8, -1.0, 2.4), (0, 0.8, 0.9), 1.0, 20, "#9db7ee")
    world("#33456b", 0.35)
    camera((0.0, -2.0, 1.05), (0, 0.8, 0.92), 37, (0, 0.9, 0.8), 8)
    return dict(fit="lantern cup", key=0.095, T=11, L=dict(d0=dict(k=[0, 0, 0.15, 1.1, 0.9, 1.1, 1, 0], f=0.6), d1=dict(k=[0, 0, 0.35, 0, 0.5, 1.1, 0.9, 1.1, 1, 0], f=0.6)), fx=dict(dust=0.4))


@scene("dushanba-payshanba#1")
def _():
    # amallar taqdim etiladi: varaqlar nur tomon
    m = light("maghrib", key=0.11)
    ground()
    dunes(300, 300, 300, 9, 2, (0, 170, -7))
    r = random.Random(6)
    pm = plain("#efe2c0", 0.8, bump=0.3, bs=60, sss=0.3)
    for i in range(15):
        t = i / 14
        a = t * 5.2
        x, y, z = math.sin(a) * (1.35 - 0.8 * t), 5.2 + math.cos(a) * 0.9, 0.75 + t * 3.3
        g = grid(0.34, 0.46, 16, 20, lambda u, v: 0.05 * np.sin(v * 9 + i) + 0.7 * u * u, pm, "sheet")
        T(g, (x, y, z), (r.uniform(40, 100), r.uniform(-30, 30), r.uniform(0, 360)), 1.0 - 0.45 * t)
    T(chest(0.6, 0.4, 0.3, open_=75, fill=False), (0.0, 4.6, gzv(0, 4.6)), (0, 0, 8))
    area((0, 4.55, 0.45), (0, 4.6, 2), 0.3, 40, "#ffdf9a", "noor")
    spot((0, 5.4, 8), (0, 5, 0), 700, "#ffe6b8", 26, 1.0, 0.3, "noor")
    P(-3.2, 8, 5.4, 5, 3)
    P(3.6, 9, 5.8, 4, 7)
    camera((0.0, -1.4, 1.5), (0.0, 6, 2.05), 31, (0, 5, 1.8), 8)
    return merge(m, fit="chest", L=dict(noor=PULSE), fx=dict(stars=0.6, hor=0.6, wind=0.6, ray=[0.5, -0.1, 0.3, 1.2, [1, .9, .66], "noor"], spark=[[0.5, 0.45, 0.24, 26, "255,230,160", PULSE, 0.9]]))


@scene("oq-kunlar")
def _():
    m = light("isha", key=0.075)
    # uch to'lin oy kechasi: suvda aks
    T(grid(120, 90, 400, 400, lambda x, y: (fbm(x * 0.4, y * 0.9, 5, 6) - 0.5) * 0.05, nightsea()), (0, 48, -0.1)).pass_index = 2
    T(grid(12, 6, 300, 200, lambda x, y: (fbm(x * 1.2, y * 1.2, 4, 3) - 0.5) * 0.12 + 0.1 - 0.05 * np.clip(y, 0, 3), sand("#a98453", "#d9b684", 0.2, 2)), (0, 1.0, 0.0))
    moonball((0.6, 74, 21.5), 3.2, (0.05, -1.0, 0.05), 9)
    moonpath()
    for i in range(3):
        T(lantern(0.36, power=17, lit="o%d" % i), (-0.85 + i * 0.85, 3.0 + 0.12 * (i % 2), 0.03))
    P(-3.6, 5.5, 5.4, 5, 3)
    P(4.0, 6.5, 5.8, 4, 7)
    camera((0.0, -1.2, 1.4), (0.0, 9, 1.86), 29, (0, 3, 1), 9)
    return merge(m, T=13, L={"o%d" % i: seq(3, i, 1, 0.12) for i in range(3)}, fx=dict(water=1.4, wind=0.5))


def moonpath(p=0.55):
    """Suvdagi oy yo'li: mayda to'lqin qirralarida ufqdan qirg'oqqacha cho'zilgan yaltirash"""
    spot((0.6, 74, 21.5), (0.25, 22, -0.1), 15000 * p, "#cfdcff", 70, 1.0, 1.4)


@mat
def nightsea():
    n = N("water")
    v = n.obj((0.34, 1, 1))  # to'lqinlar qirg'oqqa parallel cho'zilgan
    h = n.math("ADD", n.noise(v, 1.6, 6, 0.6, 0.6), n.math("MULTIPLY", n.noise(v, 7, 4, 0.55), 0.3))
    return n.done(n.bsdf("#0c2436", 0.2, n.bump(h, 0.75, 0.3), spec=0.7))


@scene("oq-kunlar#1")
def _():
    win_wall(wx=0.0, wz=0.62, ww=0.95, wh=1.2, y=1.0, m=lime("#a89a7f", 1, 0.5), lat=False)
    box(5, 1.6, 0.08, wood("#3d2413", "#75492a", 1.0, "X", 0.45), 0.006, (0, 0.5, 0.42))
    moonball((1.0, 60, 13.4), 2.5, (0.05, -1.0, 0.05), 8, "moon")
    sun(18, 4, 1.7, "#bfd2ff", 0.5, "moon")
    starsky(0.45)
    T(plate(0.12, 0.03, "white"), (-0.12, 0.3, 0.46))
    T(dates(10, 0.075, 4, layers=2), (-0.12, 0.3, 0.47))
    T(cup(0.045, 0.095, "white", fill="milk"), (0.15, 0.34, 0.46))
    area((-1.4, -0.7, 1.7), (0, 0.4, 0.5), 0.5, 5, "#ffd9a8")
    camera((0.0, -1.38, 1.02), (0.0, 0.7, 1.0), 33, (0, 0.35, 0.5), 5)
    return dict(key=0.085, L=dict(moon=PULSE), T=13, fx=dict(stars=1, hor=0.8, dust=0.5))


@scene("saharlik")
def _():
    win_wall(wx=0.0, wz=0.66, ww=0.85, wh=1.1, y=1.05, m=lime("#a89a7f", 1, 0.5))
    m = light("fajr", key=0.1)
    box(5, 1.8, 0.08, wood("#3d2413", "#75492a", 1.0, "X", 0.45), 0.006, (0, 0.45, 0.42))
    T(cloth_drape(0.9, 0.42, fabric("#e9dcc1", None, 200), 0.004, 4), (0, 0.25, 0.462))
    T(plate(0.12, 0.028, "red"), (-0.02, 0.24, 0.466))
    T(dates(9, 0.072, 4, layers=2), (-0.02, 0.24, 0.474))
    T(bread(0.085, 3), (-0.27, 0.28, 0.468), (0, 0, 20))
    T(cup(0.042, 0.09, "white", fill="milk"), (0.18, 0.3, 0.466))
    T(jug(0.24, "red"), (0.32, 0.45, 0.46), (0, 0, 20))
    T(lantern(0.27, power=8), (-0.42, 0.45, 0.46))
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    P(-1.0, 9, 5.2, 5, 4)
    H(3.0, 14, 4.4, 4, 2.8, -10, 3)
    camera((0.02, -0.72, 1.0), (0.0, 0.6, 0.72), 40, (0, 0.27, 0.5), 5)
    return merge(m, fit="plate bread cup jug lantern", L=dict(fire="f"), fx=dict(dust=0.5, steam=[[0.672, 0.668, 0.2, 0.13, [0.4, 0.38, 0.36]]]))


@scene("iftorni-tezlatish")
def _():
    m = light("maghrib", key=0.13, sun=(2.4, 3, 2.6, "#ff9450", 1.1))
    T(rough_box(9, 0.75, 1.0, lime("#cbb78f", 2, 0.5), amp=0.012, seed=3, n=40, cr=0.03, taper=0.0), (0, 1.8, -0.1))
    T(plate(0.13, 0.03, "white"), (-0.06, 1.7, 0.9))
    T(dates(9, 0.075, 4, layers=2), (-0.06, 1.7, 0.91))
    T(cup(0.046, 0.1, "buff", fill="water", lv=0.85), (0.2, 1.72, 0.9))
    T(jug(0.3, "red"), (0.44, 1.85, 0.9), (0, 0, 24))
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.3)
    dunes(300, 300, 300, 10, 6, (0, 180, -7))
    P(-3.2, 9, 5.6, 5, 3)
    P(3.6, 11, 6.0, 4, 7)
    H(-6.8, 16, 4.6, 4, 2.9, 16, 4, windows=1, lit="win")
    T(lantern(0.3, power=9), (-0.42, 1.85, 0.9))
    camera((0.02, 0.3, 1.36), (0.05, 5, 1.12), 35, (0, 1.72, 0.95), 5)
    return merge(m, L=dict(win="f", fire="f"), fx=dict(wind=0.5, water=0.5, birds=[0.2, 6, 0.8]))


@scene("iftorni-tezlatish#1")
def _():
    table("wood")
    for i in range(3):
        x = -0.21 + i * 0.21
        T(plate(0.075, 0.018, "white"), (x, 0.03, 0))
        spot((x, -0.2, 0.62), (x, 0.03, 0.02), 6, "#ffdca4", 16, 0.9, 0.03, "q%d" % i)
    T(dates(5, 0.04, 4, layers=2, m=None) if False else dates(5, 0.04, 4, layers=2), (-0.21, 0.03, 0.006))
    T(dates(4, 0.04, 7, layers=1), (0.0, 0.03, 0.006))
    T(cup(0.036, 0.075, "red", fill="water", lv=0.85), (0.21, 0.03, 0.005))
    T(palm_twig_(), (-0.33, 0.18, 0.0), (0, 0, -20))
    T(jug(0.2, "red"), (0.32, 0.19, 0), (0, 0, 30))
    back_wall(0.7, lime("#cdb98f", 1.4, 0.5))
    area((-1.0, 0.2, 1.0), (0, 0, 0), 0.6, 7, "#ffd0a0")
    world("#7f8da3", 0.32)
    camera((0.0, -0.56, 0.36), (0, 0.05, 0.02), 46, (0, 0.03, 0.03), 5)
    return dict(fit="plate cup", key=0.15, T=12, L={"q%d" % i: seq(3, i, 1, 0.1) for i in range(3)}, fx=dict(dust=0.4))


def palm_twig_():
    from sc_c import palm_twig
    return palm_twig()


@scene("iftor-berish")
def _():
    m = light("maghrib", key=0.12)
    yard(grass_=False)
    T(mat_rug("rug1", 5.4, 1.7, 0.008), (0.0, 4.6, 0.02), (0, 0, 90)) if False else T(mat_rug("rug1", 2.0, 6.0, 0.008), (0, 4.6, 0.03))
    T(cloth_drape(0.8, 5.2, fabric("#f1e6cf", None, 160), 0.005, 4), (0.0, 4.5, 0.045))
    r = random.Random(3)
    for i in range(6):
        y = 2.3 + i * 0.85
        T(plate(0.15, 0.03, "red" if i % 2 else "white"), (0.0, y, 0.05))
        if i % 2:
            T(dates(8, 0.085, i, layers=2), (0.0, y, 0.058))
        else:
            T(bread(0.12, i), (0.0, y, 0.062), (0, 0, i * 30))
        for s in (-1, 1):
            T(cup(0.042, 0.08, "buff", fill="milk" if i % 2 else "water"), (s * 0.27, y + 0.2, 0.05))
            T(pillow(0.5, 0.45, 0.13, fabric(["#7c3527", "#2f6650", "#c39b4f"][(i + (s > 0)) % 3])), (s * 0.72, y + 0.1, 0.035), (0, 0, 90))
        if i in (1, 3, 5):
            T(lantern(0.27, power=10), (0.0, y + 0.42, 0.05))
    for s in (-1, 1):
        for y in (3.0, 6.0):
            tube([(s * 1.5, y, 0), (s * 1.5, y, 2.1)], 0.05, wood("#3d2616", "#7a5230", 1, "Z", 0.7, 0.5), res=5, smooth_pts=False)
            T(lantern(0.36, power=30), (s * 1.28, y, 1.55))
    H(-4.6, 9.8, 5.0, 3.6, 2.9, 10, 1, windows=1, lit="win")
    H(4.6, 10, 5.0, 3.6, 2.7, -10, 4, windows=1, lit="win")
    P(0.5, 13, 5.8, 4, 7)
    camera((0.0, 0.0, 1.55), (0.0, 5, 0.75), 30, (0, 3.4, 0.2), 7)
    return merge(m, fit="plate", L=dict(fire="f", win="f"), fx=dict(wind=0.4))


@scene("mavsumiy-rozalar")
def _():
    # Arafa: Arafot tog'i tongda
    m = light("morning", key=0.19, sun=(15, -62, 6.6, "#ffd293", 0.8))
    f = lambda x, y: 5.2 * np.exp(-((x / 9.0) ** 2 + ((y - 34) / 8.0) ** 2) ** 1.0) * (0.72 + 0.75 * fbm(x * 0.22, y * 0.22, 6, 4, ridged=True)) + (fbm(x * 0.5, y * 0.5, 4, 3) - 0.5) * 0.25
    T(grid(90, 70, 620, 520, lambda x, y: f(x, y + 34), stone("#8f7a62", "#cdb795", 0.35)), (0, 34, -0.2))
    ground(120, 130, sand("#b98d5d", "#e0bd90", 0.25, 0.8), fn=lambda x, y: gz(x, y) * 0.4)
    rocks(230, lambda q: (q.gauss(0, 9), q.uniform(5, 32)), 0.08, 0.5, stone("#8f7a62", "#cdb795", 2), 4, lambda x, y: float(f(np.array([x]), np.array([y]))[0]) - 0.2)
    T(rough_box(0.7, 0.7, 2.6, lime("#f2ece0", 1, 0.2), amp=0.02, seed=2, n=10, taper=0.05), (0.0, 34, 5.9)) if False else None
    for i in range(7):
        tent((-7.5 + i * 2.5 + (0.6 if i % 2 else 0), 15 + (i % 3) * 2.4, 0.0), -12 + i * 5, 0.42, c="#efe7d6")
    camera((0.0, -1.2, 1.75), (0.0, 20, 2.65), 30, (0, 20, 2), 10)
    return merge(m, fx=dict(birds=[0.16, 6, 0.8], dust=0.6, ray=[0.05, 0.0, 0.18, 1.2, [1, .87, .6]], heat=0.3))


@scene("mavsumiy-rozalar#1")
def _():
    # Shavvolning olti kuni: olti xurmo va hilol
    win_wall(wx=0.0, wz=0.62, ww=1.0, wh=1.2, y=1.0, m=lime("#a89a7f", 1, 0.5), lat=False)
    m = light("maghrib", key=0.1)
    box(5, 1.6, 0.08, wood("#3d2413", "#75492a", 1.0, "X", 0.45), 0.006, (0, 0.5, 0.42))
    moonball((-6.5, 70, 16.5), 2.0, (0.78, 0.5, 0.36), 10)
    for i in range(6):
        x = -0.375 + i * 0.15
        T(plate(0.055, 0.014, "white"), (x, 0.27, 0.46))
        T(date_mesh(i), (x, 0.27, 0.476), (90, 0, 20 + i * 24), 1.2)
        spot((x, 0.0, 0.95), (x, 0.27, 0.47), 2.6, "#ffdca4", 14, 0.9, 0.03, "h%d" % (i // 2))
    P(1.0, 9, 5.4, 5, 4)
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    area((-1.4, -0.7, 1.7), (0, 0.3, 0.5), 0.5, 4, "#ffd9a8")
    camera((0.0, -1.38, 1.02), (0.0, 0.7, 1.0), 33, (0, 0.27, 0.5), 5)
    return merge(m, T=12, L={"h%d" % i: seq(3, i, 1, 0.1) for i in range(3)}, fx=dict(wind=0.4, dust=0.4))


# ── sadaqa, tabiat, shifo ────────────────────────────────────────
@scene("kunlik-sadaqa")
def _():
    m = light("morning", key=0.2)
    yard()
    T(wallpiece(8, 2.8, mudplaster("#b89164", "#dcbf94"), [(0.0, 0.62, 0.62, 0.9, 0.38)], n=50), (0, 2.6, 0))
    niche_fill(0.0, 0.62, 2.6, 0.62, 0.9)
    box(1.7, 0.42, 0.62, stone("#8d8070", "#c4b7a1", 1.2), 0.02, (0, 2.42, 0.3))
    T(bowl(0.17, 0.1, m=metal("#b9853c", 0.28, 0.2, 0.4)), (0.0, 2.36, 0.61))
    T(coins(26, 0.02, True, 0.09, 5, stack=2), (0.0, 2.36, 0.65))
    T(bread(0.13, 3), (-0.45, 2.36, 0.61), (0, 0, 20))
    T(bread(0.12, 5), (-0.42, 2.38, 0.65), (0, 0, 70))
    T(jug(0.32, "white"), (0.48, 2.4, 0.61))
    area((0.3, 1.6, 2.2), (0, 2.4, 0.7), 0.3, 16, "#ffe2a4", "noor", spread=40)
    bush(0.4, (1.5, 2.1, 0.2), 4)
    P(-2.4, 2.4, 4.4, 6, 5)
    camera((0.0, 0.0, 1.12), (0.0, 2.6, 0.85), 38, (0, 2.36, 0.7), 5)
    return merge(m, fit="bowl bread jug", L=dict(noor=PULSE), fx=dict(cloud=None, wind=0.8, dust=0.6, spark=[[0.5, 0.52, 0.2, 14, "255,224,140", PULSE, 0.4]]))


@scene("kunlik-sadaqa#1")
def _():
    # yetti yuz barobar: bug'doy dalasi
    m = light("asr", key=0.2, sun=(20, -48, 6.6, "#ffd18f", 0.7))
    ground(120, 130, sand("#a07a4c", "#d0ab78", 0.1, 0.8), fn=lambda x, y: gz(x, y) * 0.3 - 0.1)
    wheat(5200)
    P(-4.4, 12, 5.8, 4, 3)
    P(5.0, 14, 6.2, 4, 7)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.0, -0.7, 1.3), (0.0, 7, 1.2), 33, (0, 2.0, 0.95), 2.2)
    return merge(m, fx=dict(wind=1.5, spark=[[0.5, 0.6, 0.7, 16, "255,224,140", [0, 1], 0.5]], ray=[0.05, 0.0, 0.18, 1.2, [1, .84, .54]], birds=[0.14, 6, 0.7]))


def wheat(n=5200):
    """Bug'doy: poya, boshoq, qiltiq"""
    r = random.Random(3)
    sm = leaf("#a98a3c", "#dcc06e", 0.6, 0.4)
    gm = plain("#d8ab4e", 0.55, sss=0.2)
    vs = []
    fs = []
    uv = []
    from flora import _blade
    ear = []
    b = lathe([(0.0001, -0.011), (0.0042, -0.005), (0.005, 0.001), (0.003, 0.008), (0.0001, 0.012)], gm, 6)
    for k in range(11):
        z = k * 0.0095
        for s in (-1, 1):
            ear.append(dup(b, (s * 0.0055 * (1 - k * 0.04), 0, z), (0, s * 24, k * 40)))
    aw = []
    for k in range(16):
        a = r.uniform(0, 6.28)
        z = r.uniform(0.02, 0.1)
        aw.append(tube([(0, 0, z), (math.cos(a) * 0.02, math.sin(a) * 0.02, z + 0.09)], 0.0005, gm, res=1))
    from core import join
    e = join([o for o in ear + aw])
    bpy.data.objects.remove(b)
    for i in range(n):
        y = 1.0 + 15 * r.random() ** 1.7
        x = r.uniform(-1, 1) * (0.9 + y * 0.62)
        h = r.uniform(0.82, 1.06)
        l = V((r.gauss(0.09, 0.05), r.gauss(0, 0.05), 0))
        p = V((x, y, 0))
        d = V((l.x * 0.6, l.y * 0.6, 1)).normalized()
        _blade(vs, fs, uv, p, d, V((1, 0, 0)) if i % 2 else V((0, 1, 0)), h, 0.0028, 0.1, 0.05, 3)
        if i % 3 == 0:
            _blade(vs, fs, uv, p + d * h * r.uniform(0.3, 0.6), V((r.gauss(0, 0.6), r.gauss(0, 0.6), 0.7)).normalized(), V((0, 0, 1)), 0.26, 0.0055, 0.9, 0.2, 5)
        t = p + d * h
        dup(e, tuple(t), (math.degrees(-l.y * 3), math.degrees(l.x * 3) + 10, r.uniform(-60, 60)), r.uniform(0.9, 1.2))
    m_ = mesh("leaves", vs, fs, sm, uvs=uv)
    e.location = (0, -50, 0)
    return m_


@scene("hayvonlarga-mehr")
def _():
    m = light("asr", key=0.2)
    yard()
    well((-0.95, 4.0, 0.0), 0.95)
    st = stone("#8d8070", "#c4b7a1", 1.6)
    t = box(1.15, 0.46, 0.26, st, 0.03, (0.72, 2.55, 0.12))
    c = box(0.95, 0.3, 0.24, st, 0.02, (0.72, 2.55, 0.2))
    b = t.modifiers.new("b", "BOOLEAN")
    b.object = c
    b.operation = "DIFFERENCE"
    b.solver = "EXACT"
    c.hide_render = True
    box(0.96, 0.31, 0.01, water("#a9d5cd", 0.06, 14, 1), 0, (0.72, 2.55, 0.205))
    r = random.Random(3)
    dm = sand("#7d5a36", "#a47e50", 0.0, 5)
    for i in range(16):
        x, y = 0.0 + i * 0.09 + r.gauss(0, 0.02), 1.95 - 0.02 * i + (0.09 if i % 2 else 0)
        for k, (dx, dy, q) in enumerate(((0, 0, 0.02), (-0.018, 0.026, 0.0085), (0, 0.032, 0.0085), (0.018, 0.026, 0.0085))):
            T(lathe([(0, 0.0006), (q * 0.8, 0.0012), (q * 1.1, 0.005), (q * 1.4, 0.0)], dm, 14), (x + dy, y - dx, 0.012))
    T(bowl(0.13, 0.05, "red"), (-0.35, 2.3, 0.0))
    T(liquid(0.115, 0.034, "water"), (-0.35, 2.3, 0.0))
    P(2.6, 6.2, 4.8, 5, 3)
    H(-3.8, 10.5, 4.6, 4, 2.8, 14, 4)
    camera((0.0, -0.2, 1.3), (0.05, 3.6, 0.72), 34, (0.3, 2.6, 0.2), 6)
    return merge(m, fit="bowl", fx=dict(wind=0.8, water=1.2, birds=[0.12, 5, 0.6]))


@scene("daraxt-ekish")
def _():
    m = light("morning", key=0.2)
    f = lambda x, y: (fbm(x * 1.0, y * 1.0, 4, 3) - 0.5) * 0.09
    T(grid(14, 14, 420, 420, lambda x, y: f(x, y + 5) + 0.09 * np.exp(-((np.hypot(x, y + 5 - 2.6) - 0.36) / 0.12) ** 2) - 0.05 * np.exp(-((x * x + (y + 5 - 2.6) ** 2) / 0.07)), sand("#5d4329", "#93704a", 0.05, 3)), (0, 5, 0))
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    sm = plain("#6d7a35", 0.6)
    tube([(0, 2.6, -0.05), (0.02, 2.6, 0.28), (0.0, 2.61, 0.56)], 0.011, sm, radii=[1.2, 0.9, 0.5])
    lm = leaf("#4c7a2c", "#9cc255", 0.4, 0.5)
    r = random.Random(2)
    for i in range(13):
        z = 0.2 + i * 0.029
        a = i * 137.5
        l = grid(0.075, 0.17, 10, 16, lambda x, y: -4 * y * y * 0.6 + x * x * 9, lm, "leaves")
        for v in l.data.vertices:
            t = v.co.y / 0.085
            v.co.x *= max(0.03, max(0, 1 - t * t) ** 0.7)
            v.co.y += 0.085
        T(l, (0.01, 2.605, z), (r.uniform(20, 52), 0, a), 1.0 - i * 0.03)
    T(spade(1.1), (0.62, 2.95, 0.0), (-10, 10, -14))
    T(jug(0.36, "red"), (-0.62, 2.55, 0.05), (0, 0, 180))
    T(basket(0.17, 0.12), (-0.95, 3.1, 0.02))
    drops(60, lambda q: (q.gauss(0, 0.16), q.gauss(2.5, 0.12)), 0.03, 0.002, 0.006)
    for i in range(4):
        P(-4.5 + i * 3, 11 + (i % 2) * 2, 5.6, 4, i)
    camera((0.0, 0.1, 0.85), (0.02, 3, 0.45), 37, (0, 2.6, 0.3), 3.5)
    return merge(m, fit="spade jug", fx=dict(wind=1.2, birds=[0.14, 5, 0.7], dust=0.4))


@scene("ogriqqa-ruqya")
def _():
    table("lime", "#cdbf9f")
    T(bowl(0.11, 0.055, m=glass("#e8fff8", 0.0) if False else metal("#b9853c", 0.25, 0.2, 0.4)), (0.0, 0.04, 0))
    T(liquid(0.1, 0.042, "water"), (0.0, 0.04, 0))
    arabic("بِسْمِ اللهِ", 0, (0.0, 0.36, 0.17), width=0.42, depth=0.018, bev=0.0018, m=gold(0.2))
    T(book(tex=TEX + "/cover2.png"), (-0.29, 0.14, 0), (0, 0, 14))
    T(folded(0.18, 0.13, 3, fabric("#f7f2e6"), 0.015), (0.27, 0.12, 0), (0, 0, -10))
    back_wall(0.4, lime("#c4b189", 1.4, 0.5))
    noor((0.0, -0.05, 0.9), (0, 0.06, 0.04), 8, 0.08, "#ffe6b8", "noor", 34)
    area((-1.2, -0.2, 1.1), (0, 0.2, 0.1), 0.4, 13, "#ffe3b8")
    world("#7f8da3", 0.32)
    camera((0.0, -0.62, 0.34), (0, 0.14, 0.08), 46, (0, 0.06, 0.05), 5)
    return dict(fit="bowl book folded", key=0.16, T=14, L=dict(noor=PULSE), fx=dict(water=0.8, ring=[0.5, 0.62, 0.05, 7, [1, .86, .55]], spark=[[0.5, 0.55, 0.16, 18, "255,226,160", PULSE, 0.45]]))


@scene("davolanish")
def _():
    table("wood")
    T(mortar(0.1), (0.0, 0.05, 0))
    T(herbs(), (-0.27, 0.05, 0.0), (0, 0, 24))
    T(herbs(24, 0.12, ("#5d6f3a", "#a9b36a"), "#f0d774", 5), (-0.25, 0.16, 0.0), (0, 0, 8))
    T(attar(0.11, "#7f8f2f"), (0.17, 0.1, 0))
    T(attar(0.09, "#8a3a1a"), (0.25, 0.06, 0))
    T(bowl(0.05, 0.03, "white"), (0.15, -0.035, 0))
    T(heap(0.042, 0.02, "#2b2520", 2, 260), (0.15, -0.035, 0.012))
    r = random.Random(3)
    T(seeds(60, 0.035, "#c9a35f") if False else heap(0.03, 0.012, "#c98a3c", 4, 160, 0.002), (-0.08, -0.05, 0))
    back_wall(0.8, lime("#d6c6a4", 1.4, 0.5))
    gobo_sun(30, -54, 12, "#ffdca6", tgt=(0, 0.05, 0.03), dist=1.1, w=0.42, h=0.55)
    world("#c2cad2", 0.42)
    camera((0.0, -0.52, 0.33), (0.0, 0.05, 0.045), 46, (0, 0.03, 0.05), 5)
    return dict(fit="mortar herbs attar bowl", key=0.19, fx=dict(dust=0.8))


@scene("sedana")
def _():
    table("wood")
    T(heap(0.1, 0.042, "#1d1a18", 2, 2600, 0.0034), (0.03, 0.03, 0))
    T(jar(0.12, 0.042, "#5a3b10", 0.7), (-0.17, 0.12, 0))
    T(spoon_(), (0.17, -0.02, 0.006), (0, 0, 118))
    f = petal_flower("#a9bdf2", "#4c6b3a", 8, 0.026, 0.011, 2, 0.3, 0.1)
    T(f, (0.22, 0.11, 0.02), (66, 0, -40))
    T(petal_flower("#dfe6ff", "#4c6b3a", 8, 0.022, 0.01, 2, 0.3, 0.1), (0.27, 0.06, 0.02), (64, 0, -20))
    r = random.Random(4)
    sm = plain("#1d1a18", 0.5)
    b = lathe([(0.0001, -0.005), (0.002, -0.003), (0.0026, 0), (0.002, 0.003), (0.0001, 0.005)], sm, 8)
    for i in range(120):
        dup(b, (r.gauss(0.03, 0.14), r.gauss(-0.03, 0.07), 0.0022), (90, 0, r.uniform(0, 360)), 0.65)
    bpy.data.objects.remove(b)
    back_wall(0.8, lime("#d6c6a4", 1.4, 0.5))
    gobo_sun(30, 56, 12, "#ffdca6", tgt=(0, 0.05, 0.03), dist=1.1, w=0.42, h=0.55)
    world("#c2cad2", 0.42)
    camera((0.02, -0.42, 0.29), (0.02, 0.05, 0.03), 48, (0.03, 0.02, 0.03), 4)
    return dict(fit="heap jar spoon", key=0.19, fx=dict(dust=0.8))


def spoon_():
    from sc_c import spoon
    return spoon()


@scene("asal")
def _():
    table("wood")
    T(jar(0.14, 0.05), (-0.08, 0.07, 0))
    T(plate(0.085, 0.02, "white"), (0.13, 0.02, 0))
    T(honeycomb(), (0.13, 0.02, 0.012), (0, 0, 20))
    d = dipper()
    T(d, (0.13, 0.02, 0.2), (150, 0, 30)) if False else None
    T(d, (-0.085, 0.07, 0.075), (0, 24, 200))
    hm = plain("#c9780f", 0.02, coat=1.0, sss=0.3)
    T(lathe([(0, 0.0035), (0.02, 0.003), (0.034, 0.0)], hm, 40, wob=0.12), (0.02, -0.065, 0.0))
    for i in range(3):
        T(petal_flower(["#f7f3ff", "#ffe79a", "#e98aa0"][i], "#d8a628", 9, 0.018, 0.007, 2, 0.4, 0.08), (-0.22 + 0.03 * i, 0.0 - 0.02 * i, 0.012), (62, 0, 40 + 20 * i))
    back_wall(0.8, lime("#dccba9", 1.4, 0.5))
    gobo_sun(28, 48, 13, "#ffdca6", tgt=(0, 0.05, 0.05), dist=1.1, w=0.46, h=0.6)
    area((-0.35, 0.5, 0.3), (-0.08, 0.07, 0.06), 0.12, 2.6, "#ffd08a")
    world("#c2cad2", 0.45)
    camera((0.02, -0.44, 0.24), (0.02, 0.05, 0.05), 48, (0, 0.04, 0.05), 4)
    return dict(fit="jar plate", key=0.2, fx=dict(dust=0.7))


@scene("asal#1")
def _():
    m = light("morning", key=0.21)
    meadow(y0=0.9, y1=13, x=6, n=17000, flowers=170, h=0.16)
    # loy asalari uyalari
    cm = mudplaster("#a67c52", "#cfa97a", True, 2)
    for j in range(2):
        for i in range(4 - j):
            h = lathe([(0.0, 0), (0.17, 0), (0.18, 0.02), (0.185, 0.6), (0.17, 0.62), (0.0, 0.62)], cm, 40, wob=0.02)
            T(h, (0.05 + i * 0.4 + j * 0.2, 3.3, 0.42 + j * 0.34), (90, 0, 0))
            T(lathe([(0, 0), (0.035, 0)], plain("#17110c", 0.9), 24), (0.05 + i * 0.4 + j * 0.2, 2.676, 0.4 + j * 0.34), (90, 0, 0))
    box(1.9, 0.8, 0.2, stone("#8d8070", "#c4b7a1", 1.6), 0.03, (0.62, 3.05, 0.12))
    tree(3.0, (-1.8, 5.2, 0), 1.0, 6, blossom=("#f6dfe2", 420, 1.6))
    T(jar(0.3, 0.1), (-0.55, 2.2, 0.08)) if False else None
    camera((0.0, -0.4, 1.2), (0.05, 4, 1.05), 34, (0.4, 2.9, 0.5), 5)
    return merge(m, fx=dict(wind=1.1, spark=[[0.68, 0.54, 0.34, 26, "255,196,70", [0, 1], 0.12]], birds=[0.12, 4, 0.6], leaf=[4, "rgba(248,222,228,.9)"]))


@scene("yomgir-duosi")
def _():
    rainlight()
    T(grid(14, 16, 460, 520, lambda x, y: (fbm(x * 0.9, y * 0.9, 5, 3) - 0.5) * 0.24, sand("#4d3825", "#7b5e40", 0.05, 2)), (0, 7, 0.0))
    ground(120, 130, sand("#5d462f", "#8a6b4a", 0.1, 0.8), fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    w = box(14, 16, 0.02, water("#8fa9a4", 0.08, 9, 0), 0, (0, 7, -0.035))
    H(-3.4, 7.8, 4.6, 4, 2.9, 14, 1, lit="win", windows=1)
    P(2.6, 6.4, 5.4, 6, 3)
    P(4.6, 11, 6.0, 5, 8)
    r = random.Random(3)
    gm = leaf("#3f7a2a", "#8fc255", 0.35, 0.5)
    grass(lambda q: (q.gauss(0.9, 0.5), q.gauss(2.6, 0.4)), 1300, 0.13, gm, w=0.005)
    bush(0.4, (-1.5, 3.2, 0.2), 4)
    camera((0.0, -0.8, 1.25), (0.1, 6, 1.35), 32, (0, 4, 0.5), 7)
    return dict(key=0.13, haze=("#95a2ae", 120, 0.6, False, 1.0), fit="leaves", L=dict(win="f"), fx=dict(rain=1.0, water=2.2, wind=1.3, mist=[0.45, 0.35, [0.6, 0.65, 0.7]], drop=[[0.44, 0.875, 0.875, 1.1, 2.4], [0.52, 0.895, 0.895, 1.4, 2.4], [0.4, 0.93, 0.93, 0.9, 2.6], [0.26, 0.945, 0.945, 1.7, 2.6], [0.33, 0.97, 0.97, 1.3, 2.8]]))


def rainlight():
    world("#8d9aa8", 1.0)
    gradsky([(0.0, "#aeb8bf"), (0.22, "#84919d"), (1.0, "#59656f")], 1.0)
    area((-6, 2, 9), (0, 6, 0), 6, 900, "#cfdbe6")


@scene("yomgir-duosi#1")
def _():
    m = light("asr", key=0.2, sun=(24, -128, 6.6, "#ffdcab", 0.6))
    meadow(y0=1.0, y1=14, x=7, n=17000, flowers=80, h=0.16)
    box(3, 3, 0.01, water("#9fc8c0", 0.05, 8, 0), 0, (0.9, 2.6, -0.02)) if False else None
    P(-2.6, 6.4, 5.2, 5, 3)
    H(3.6, 9.8, 4.6, 4, 2.8, -14, 4)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    lm = leaf("#3f7a2a", "#8fc255", 0.3, 0.5)
    tw = spline([(-0.5, 1.7, 0.2), (0.1, 1.72, 0.78), (0.72, 1.7, 0.95)], 24)
    tube(tw, 0.007, plain("#5d6f3a", 0.6), radii=[1.3, 1, 0.5])
    r = random.Random(3)
    wm = water("#ffffff", 0.0, 10)
    for i in range(6):
        t = 0.3 + i * 0.13
        p = V(tw[min(len(tw) - 1, round(t * (len(tw) - 1)))])
        l = grid(0.13, 0.3, 14, 22, lambda x, y: -1.6 * y * y + 3 * x * x, lm, "leaves")
        for v in l.data.vertices:
            q = v.co.y / 0.15
            v.co.x *= max(0.03, max(0, 1 - q * q) ** 0.65)
            v.co.y += 0.15
            v.co.z += 0.036  # bargning bandi novdaga tegib turadi
        T(l, tuple(p), (r.uniform(-34, -14), 0, (-60 if i % 2 else 120) + r.uniform(-24, 24)))
        for k in range(5):
            d = lathe([(0.0001, 0)] + [(0.0085 * math.sin(math.pi * j / 12), 0.0065 * (1 - math.cos(math.pi * j / 12))) for j in range(1, 12)] + [(0.0001, 0.013)], wm, 18)
            a = math.radians(r.uniform(0, 360))
            d.parent = l
            dy = r.uniform(0.05, 0.22)
            d.location = (r.gauss(0, 0.02), dy, 0.036 - 1.6 * (dy - 0.15) ** 2)
            d.scale = (r.uniform(0.5, 1.2),) * 3
    camera((0.05, -0.2, 0.95), (0.05, 5, 1.05), 36, (0.1, 1.71, 0.75), 2.4)
    return merge(m, fx=dict(wind=1.0, rain=0.25, rainbow=0.6, birds=[0.14, 5, 0.7], drop=[[0.616, 0.772, 0.95, 2.6, 3, 0], [0.934, 0.615, 0.9, 4.3, 2.6, 0]], ray=[0.0, 0.0, 0.18, 1.2, [1, .88, .62]]))


@scene("shamol-duosi")
def _():
    m = desert("asr", 6, key=0.18, sun=(17, -52, 6, "#ffc98a", 0.8))
    P(-1.3, 5.4, 5.2, 26, 3)
    P(1.2, 7.0, 5.6, 26, 7)
    P(3.6, 9.4, 5.4, 26, 5)
    bush(0.35, (0.9, 3.0, 0.16), 4)
    tube([(-0.75, 3.0, -0.1), (-0.72, 3.0, 2.0)], 0.035, wood("#4b2e18", "#8a5f37", 1, "Z", 0.7, 0.5), res=5, smooth_pts=False)
    fl = grid(1.35, 0.6, 90, 40, lambda x, y: 0.13 * np.sin(x * 7 + y * 2) * (x + 0.72) * 0.9 + 0.03 * np.sin(x * 15 + y * 6), fabric("#f3ead6", None, 160, thin=True), "cloth")
    T(fl, (-0.03, 3.0, 1.62), (90, 4, 0))
    group("garment", [fl])
    camera((0.0, -0.8, 1.35), (0.1, 6, 1.7), 32, (0, 4, 1.4), 7)
    return merge(m, fit="garment", fx=dict(wind=4.0, dust=3.0, leaf=[8, "rgba(190,150,90,.9)"], mist=[0.55, 0.22, [0.92, 0.76, 0.56]]))


@scene("hilol-duosi")
def _():
    m = light("maghrib", key=0.1)
    ground()
    village("win", 3)
    H(-3.6, 8.6, 4.6, 4, 2.9, 14, 1, windows=1, lit="win", stairs=True)
    H(4.6, 12, 4.6, 4, 2.7, -12, 4, windows=2, lit="win")
    P(1.7, 7.2, 5.4, 5, 3)
    moonball((-9.5, 70, 25.0), 3.0, (0.78, 0.5, 0.36), 12, "moon")
    stones(60, -8, 8, 1, 9)
    camera((0.1, -1.6, 1.45), (0.1, 9, 2.85), 29, (0, 9, 2), 9)
    return merge(m, T=13, L=dict(win="f", moon=[0, 0.35, 0.4, 1, 0.85, 1, 1, 0.35]), fx=dict(wind=0.5, stars=0.6, hor=0.42))


# ── sabr va shukr ────────────────────────────────────────────────
@scene("gam-tashvish-duosi")
def _():
    # yomg'irdan keyin bulut yorilib, nur tushadi
    m = light("maghrib", key=0.11)
    T(grid(120, 90, 420, 420, lambda x, y: (fbm(x * 0.3, y * 0.6, 5, 6, ridged=True) - 0.5) * 0.3 * np.clip((y + 45) / 14, 0.1, 1), nightsea()), (0, 48, -0.12)).pass_index = 2
    T(grid(12, 7, 300, 200, lambda x, y: (fbm(x * 1.2, y * 1.2, 5, 3) - 0.5) * 0.16 + 0.16 - 0.1 * np.clip(y - 0.4, 0, 3), stone("#4d463d", "#877b6a", 1.4)), (0, 0.8, 0.0))
    rocks(60, lambda q: (q.uniform(-4, 4), q.uniform(0.8, 4.4)), 0.06, 0.3, stone("#4d463d", "#877b6a", 2), 4, lambda x, y: 0.02)
    T(lantern(0.34, power=16), (0.5, 1.9, 0.18))
    T(mat_rug("mat3", 0.72, 1.15, 0.01), (-0.35, 1.95, 0.24), (0, 0, 10))
    spot((1.2, 40, 26), (0.8, 16, 0), 26000, "#ffe3b0", 34, 1.0, 1.0, "noor")
    camera((0.0, -0.8, 1.45), (0.0, 8, 1.75), 31, (0, 2, 0.3), 7)
    return merge(m, fit="lantern rug", T=14, L=dict(fire="f", noor=[0, 0, 0.35, 0.2, 0.65, 1, 0.9, 1, 1, 0]), fx=dict(water=2.0, cloud=[0.62, 0.72, 0.5, 1.6, 1.0, [0.26, 0.27, 0.34], [0.95, 0.68, 0.5]], ray=[0.58, -0.05, 0.3, 1.3, [1, .86, .6], "noor"], birds=[0.28, 5, 0.7]))


@scene("qiyinchilik-duosi")
def _():
    m = path_scene("fajr", 0.12)
    rk = stone("#6a5d4e", "#a6947b", 1.6)
    # yo'lni to'sgan qoya, orqasidan tong yorug'i
    for i, (x, y, s) in enumerate(((-0.35, 4.6, 0.95), (0.95, 5.0, 0.8), (0.3, 5.4, 1.15), (-1.5, 5.4, 0.8), (2.0, 5.6, 0.75))):
        T(rock_like(s, None, (0, 0, 0), i + 2, rk, 0.95), (x, y, s * 0.55), (0, 0, i * 40))
    area((0.3, 7.6, 1.3), (0.2, 2, 0.6), 1.6, 700, "#ffd08a", "noor", sy=1.4)
    T(lantern(0.36, power=22), (0.0, 2.7, 0.05))
    T(staff(1.25), (0.42, 2.9, 0.05), (0, 74, 12))
    P(-3.4, 7.6, 5.2, 5, 3)
    camera((0.0, -0.8, 1.25), (0.1, 6, 1.3), 32, (0, 4, 0.7), 7)
    return merge(m, fit="lantern", T=13, L=dict(fire="f", noor=[0, 0.1, 0.4, 0.5, 0.7, 1, 0.9, 1, 1, 0.1]), fx=dict(wind=0.6, dust=0.8, ray=[0.52, 0.42, 0.34, 1.5, [1, .82, .5], "noor"]))


@scene("yunus-duosi")
def _():
    # dengiz qa'ri: kit silueti va yuqoridan tushgan nur
    gradsky([(0, "#052a36"), (0.5, "#0a4a58"), (0.62, "#13707c"), (0.8, "#43aeb4"), (1, "#c4f5ee")], 0.85)
    T(grid(70, 60, 300, 300, lambda x, y: (fbm(x * 0.14, y * 0.14, 5, 3) - 0.5) * 3.6 - 3.4, sand("#1f4a4c", "#3f6f69", 0.2, 0.8)), (0, 22, 0))
    w = whale(13.5)
    T(w, (0.2, 13.0, 3.3), (-16, 9, 42))
    spot((0, 12, 16), (0.4, 12.5, 0), 17000, "#9fe6e0", 34, 1.0, 1.2, "noor")
    area((0, 14, 15), (0, 12, 0), 12, 1900, "#4fb3b8")
    area((-5, 1, -1.5), (0, 12, 3), 5, 420, "#58b9bd")
    r = random.Random(3)
    rocks(60, lambda q: (q.uniform(-9, 9), q.uniform(3, 18)), 0.15, 0.8, stone("#1f3c40", "#43686a", 1.6), 4, lambda x, y: -3.4 + 3.6 * (float(fbm(np.array([x * 0.14]), np.array([(y - 22) * 0.14]), 5, 3)[0]) - 0.5))
    km = leaf("#1f5a3a", "#5a9a5c", 0.4, 0.5)
    for i in range(17):  # dengiz o'tlari: bir ildizdan chiqqan, uchi ingichka, cheti jimjimador tasmalar
        x, y = r.choice([-1, 1]) * r.uniform(1.9, 6.5), r.uniform(4, 13)
        z = -3.4 + 3.6 * (float(fbm(np.array([x * 0.14]), np.array([(y - 22) * 0.14]), 5, 3)[0]) - 0.5)
        L0, lean = r.uniform(0.9, 2.3), r.uniform(-0.25, 0.25)
        for k in range(r.randint(5, 9)):
            L, W, p1, p2, sp = L0 * r.uniform(0.45, 1.0), r.uniform(0.05, 0.1), r.uniform(0, 6.3), r.uniform(0, 6.3), r.uniform(-0.35, 0.35)
            q = grid(1, 1, 7, 46, lambda u, v: u * 0, km, "leaves")
            for v in q.data.vertices:
                u, t = v.co.x * 2, v.co.y + 0.5
                w = W * (0.35 + 0.65 * math.sin(math.pi * min(1, t * 1.6 + 0.06) / 2)) * (1 - t ** 3.2)
                v.co = V((u * w + (lean + sp) * L * t ** 1.5 + 0.09 * L * t * math.sin(t * 5.5 + p1), 0.05 * abs(u) * math.sin(t * 34 + p2 + (2 if u > 0 else 0)) + 0.10 * L * t * math.sin(t * 4 + p2), t * L * (1 - 0.12 * abs(lean + sp))))
            T(q, (x + r.uniform(-0.08, 0.08), y + r.uniform(-0.08, 0.08), z - 0.05), (0, 0, r.uniform(-55, 55)))
    camera((0.0, -1.5, -1.6), (0.2, 12, 1.7), 27, (0, 13, 1), 11)
    return dict(key=0.1, haze=("#17707c", 34, 0.9, False, 0.36), T=15, L=dict(noor=PULSE), fx=dict(water=0, wind=0.7, ray=[0.5, -0.12, 0.34, 1.6, [.62, .95, .92], "noor"], bubble=[0.36, 0.8, 14], caustic=0.6, dust=1.4))


@scene("musibat-duosi")
def _():
    # singan ko'za yonidan unib chiqqan nihol, tong nuri
    table("stone", sz=6)
    T(jug_broken(), (-0.12, 0.08, 0))
    r = random.Random(4)
    cm = plain("#b0603c", 0.8, bump=0.4, bs=60)
    T(lathe([(0, 0.05), (0.05, 0.045), (0.1, 0.02), (0.14, 0.0)], sand("#4d3825", "#7b5e40", 0.0, 9), 60, wob=0.1), (0.05, 0.05, 0.0))
    lm = leaf("#4c8a2c", "#a5cc55", 0.35, 0.55)
    tube([(0.05, 0.05, 0.03), (0.055, 0.05, 0.1), (0.05, 0.048, 0.16)], 0.0035, plain("#7f9a45", 0.5), radii=[1.2, 1, 0.6])
    for i, (z, a, s) in enumerate(((0.09, 20, 1), (0.1, 205, 1), (0.13, 100, 0.8), (0.135, 285, 0.8), (0.16, 40, 0.55), (0.16, 220, 0.55))):
        l = grid(0.035, 0.075, 12, 18, lambda x, y: -7 * y * y + 12 * x * x, lm, "leaves")
        for v in l.data.vertices:
            q = v.co.y / 0.0375
            v.co.x *= max(0.03, max(0, 1 - q * q) ** 0.65)
            v.co.y += 0.0375
        T(l, (0.052, 0.05, z), (30, 0, a), s)
    spot((0.5, -0.1, 0.8), (0.05, 0.05, 0.1), 16, "#ffe0a0", 22, 0.9, 0.05, "noor")
    back_wall(0.9, lime("#a99a80", 1.4, 0.5))
    gobo_sun(26, 56, 6, "#ffcf94", tgt=(0, 0.05, 0.05), dist=1.1, g="sun")
    world("#7f8da3", 0.32)
    camera((0.02, -0.48, 0.24), (0.0, 0.06, 0.085), 48, (0.05, 0.04, 0.09), 3.5)
    return dict(fit="jug", key=0.14, T=13, L=dict(noor=[0, 0.1, 0.45, 0.6, 0.7, 1, 0.9, 1, 1, 0.1], sun=[0, 0.35, 0.6, 1, 0.9, 1, 1, 0.35]), fx=dict(dust=1.0, wind=0.6, spark=[[0.54, 0.45, 0.1, 10, "255,232,170", [0, 0, 0.4, 0, 0.7, 1, 0.9, 1, 1, 0], 0.4]]))


def jug_broken(h=0.24):
    """Singan ko'za: pastki yarmi, singan qirrasi va yerda yotgan parchalari"""
    m = plain("#b0603c", 0.8, bump=0.4, bs=60)
    r = random.Random(5)
    p = spline([(0.0, 0), (0.05, 0), (0.056, 0.006), (0.092, 0.075), (0.096, 0.12), (0.07, 0.18)], 12)
    s = np.concatenate([[0], np.cumsum([math.dist(p[i], p[i + 1]) for i in range(len(p) - 1)])])
    pr, pz = np.array([q[0] for q in p]), np.array([q[1] for q in p])
    # singan qirra: to'g'ri bo'laklardan iborat notekis chiziq
    kn = sorted(r.uniform(0, 1) for _ in range(15))
    kv = [r.uniform(0.1, 0.165) for _ in kn]
    lim = lambda q: float(np.interp(q, [kn[-1] - 1] + kn + [kn[0] + 1], [kv[-1]] + kv + [kv[0]]))
    S, J = 300, 50
    vs, fs = [], []
    zs = np.interp(np.linspace(0, 1, 200) * s[-1], s, pz)
    for i in range(S):
        top = float(np.interp(lim(i / S), zs, np.linspace(0, 1, 200) * s[-1]))
        a = 2 * math.pi * i / S
        for j in range(J + 1):
            d = top * j / J
            q = float(np.interp(d, s, pr))
            vs.append((q * math.cos(a), q * math.sin(a), float(np.interp(d, s, pz))))
    for i in range(S):
        for j in range(J):
            a, b = i * (J + 1) + j, ((i + 1) % S) * (J + 1) + j
            fs.append((a, b, b + 1, a + 1))
    o = [solid(mesh("jugb", vs, fs, m), 0.006, -1)]
    # parchalar: egri, qirrali bo'laklar — do'ng tomoni tepada
    for i, (x, y, w, up) in enumerate(((-0.17, -0.035, 0.045, 0), (-0.235, 0.035, 0.034, 1), (-0.115, -0.105, 0.026, 0), (0.215, -0.02, 0.04, 0), (-0.29, -0.05, 0.02, 0), (0.165, -0.085, 0.017, 0), (-0.2, -0.1, 0.014, 0))):
        n = r.randint(5, 7)
        an = sorted((k + r.uniform(-0.32, 0.32)) * 2 * math.pi / n for k in range(n))
        pt = [(math.cos(a) * w * r.uniform(0.75, 1.2), math.sin(a) * w * r.uniform(0.6, 1.0)) for a in an]
        ring = []
        for k in range(n):
            (ax, ay), (bx, by) = pt[k], pt[(k + 1) % n]
            ring += [(ax + (bx - ax) * t / 8, ay + (by - ay) * t / 8) for t in range(8)]
        R0, K = 0.095, 9
        f = lambda X, Y: math.sqrt(R0 * R0 - X * X) - R0 - 1.2 * Y * Y
        v2, f2 = [(0, 0, f(0, 0))], []
        for q in range(1, K + 1):
            v2 += [(X * q / K, Y * q / K, f(X * q / K, Y * q / K)) for X, Y in ring]
        L = len(ring)
        for k in range(L):
            f2.append((0, 1 + k, 1 + (k + 1) % L))
            for q in range(K - 1):
                a, b = 1 + q * L + k, 1 + q * L + (k + 1) % L
                f2.append((a, a + L, b + L, b))
        z = min(v[2] for v in v2)
        g = solid(mesh("shard", [(X, Y, Z - z) for X, Y, Z in v2], f2, m), 0.0055, 0)
        if up:
            T(g, (0, 0, 0.012), (180, 0, 0))
        o.append(T(group("sh", [g]), (x, y, 0.003), (r.uniform(-5, 5), r.uniform(-5, 5), r.uniform(0, 360))))
    return group("jug", o)


@scene("shukr-sajdasi")
def _():
    m = light("morning", key=0.19, sun=(13, 6, 6.4, "#ffcf8e", 0.8), warm=(4, "#ffd59a", 1.6, 7, 6))
    meadow(y0=0.6, y1=13, x=6, n=16000, flowers=70, h=0.13, flat=(0, 2.3, 2.6), keep=lambda a, b: not (abs(a) < 0.485 and 1.69 < b < 3.21))
    T(mat_rug("mat2", 0.95, 1.5, 0.012), (0.0, 2.45, 0.012))
    T(beads(loop(0.07, 0.05), 66, 0.0062), (0.22, 1.98, 0.032))
    dunes(300, 300, 300, 9, 6, (0, 180, -7))
    P(-3.0, 7.0, 5.4, 5, 3)
    P(3.4, 9.0, 5.8, 4, 7)
    camera((0.0, -0.6, 1.35), (0.0, 5, 0.95), 32, (0, 2.5, 0.2), 6)
    return merge(m, fit="rug", fx=dict(wind=1.0, ray=[0.52, 0.28, 0.3, 1.5, [1, .85, .56]], birds=[0.14, 6, 0.8], spark=[[0.5, 0.7, 0.5, 12, "255,232,170", [0, 1], 0.4]]))
