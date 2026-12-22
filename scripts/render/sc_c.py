"""Zikr, Qur'on, taom va ichimlik"""
from sets import *


@scene("salovat")
def _():
    m = light("asr", key=0.22, sun=(28, -140, 7, "#ffdcab", 0.6))
    # Ravza ramzi: yashil gumbaz
    ground(70, 70, stone("#b9ab92", "#e2d7c2", 0.7), fn=lambda x, y: x * 0 - 0.1)
    box(30, 26, 0.1, tiles(), 0, (0, 8, -0.05))
    w = lime("#ecdfc6", 1.4, 0.3)
    box(9, 6, 3.2, w, 0.05, (0, 16, 1.6))
    for i in range(5):
        T(wallpiece(1.8, 3.4, w, [(0, 0, 1.05, 2.45, 0.42)], t=0.45, seed=i, n=22), (-3.6 + 1.8 * i, 12.6, 0))
    d = lathe(spline([(1.9, 0), (1.95, 0.35), (2.06, 1.0), (1.86, 1.9), (1.2, 2.75), (0.45, 3.2), (0.0, 3.55)], 10), plain("#1f7a55", 0.32, bump=0.25, bs=26, coat=0.6), 96)
    T(d, (0, 15.5, 4.1))
    T(lathe([(1.95, 0), (1.95, 0.95), (2.05, 1.0), (0, 1.0)], w, 64), (0, 15.5, 3.15))
    for i in range(12):
        a = i * math.pi / 6
        T(prism(archshape(0.34, 0.6, 0.1, 0.4), 0.1, plain("#3b2b1c", 0.8)), (math.sin(a) * 1.95, 15.5 - math.cos(a) * 1.95, 3.3), (0, 0, math.degrees(a)))
    g_ = gold(0.2)
    T(lathe(spline([(0, 0), (0.05, 0), (0.12, 0.16), (0.03, 0.3), (0.08, 0.42), (0.02, 0.55), (0.0, 0.7)], 6), g_, 32), (0, 15.5, 7.6))
    P(-5.4, 12.5, 7, 3, 3)
    P(5.6, 13.5, 6.4, 3, 6)
    area((0, 9, 9), (0, 14, 5), 3, 900, "#ffe6b0", "noor")
    camera((0.6, -3.2, 1.6), (0, 14, 4.2), 32, (0, 13, 3), 11)
    return merge(m, L=dict(noor=PULSE), fx=dict(wind=0.8, birds=[0.2, 8, 0.9], ring=[0.49, 0.36, 0.07, 3.8, [1, .87, .6]], spark=[[0.49, 0.42, 0.5, 18, "255,232,170", PULSE, 0.4]]))


@scene("istigfor-100")
def _():
    table("dark")
    T(beads(loop(0.12, 0.075, 11, 0.12, 6), 100, 0.0052, plain("#c9d6da", 0.06, coat=1.0, sss=0.2), split=(0, 33, 66), m2=metal("#c9c7c0", 0.2, 0.02, 0.1)), (0.02, 0.0, 0.0))
    puddle(0.07, 4).location = (-0.2, -0.05, 0.001)
    drops(46, lambda r: (r.gauss(-0.03, 0.2), r.gauss(-0.03, 0.09)), 0, 0.0014, 0.006)
    arabic("أَسْتَغْفِرُ اللهَ", 0, (0.02, 0.36, 0.13), width=0.4, depth=0.01, bev=0.001, m=metal("#e6d6ae", 0.34, 0.02, 0.1, "#8a7a56"))
    area((-0.1, -0.35, 0.75), (0.02, 0.36, 0.17), 0.5, 3.2, "#ffdcae")
    back_wall(0.366, lime("#8d94a2", 1.4, 0.5))
    gobo_sun(38, -52, 2.6, "#bcd2ff", tgt=(0.03, 0.0, 0), dist=1.1, g="moon")
    T(oil_lamp(power=2.6, s=0.9), (0.27, 0.12, 0), (0, 0, 205))
    world("#2c3b5e", 0.4)
    camera((0.0, -0.56, 0.35), (0, 0.08, 0.04), 46, (0, 0.0, 0.01), 5)
    return dict(fit="beads lamp", key=0.1, L=dict(moon=[0, 0.4, 0.4, 1, 0.8, 1, 1, 0.4], fire="f"), fx=dict(water=1, drop=[[0.3, 0.3, 0.72, 3.2, 5]], dust=0.4))


@scene("subhanallohi-va-bihamdihi")
def _():
    # dengiz ko'pigi: to'lqin qirg'oqda
    m = light("morning", sun=(17, 40, 6.5, "#ffd09a", 0.8), key=0.22)
    def f(x, y):
        y0 = y + 14.0
        w = np.sin(y0 * 0.55 + (fbm(x * 0.12, y * 0.12, 3, 3) - 0.5) * 6) * 0.16 * np.clip(y0 / 8, 0.12, 1)
        far = np.clip(1.15 - y0 / 34, 0.06, 1)  # ufqqa yaqin to'lqin tekislanadi
        return (w + (fbm(x * 0.5, y * 0.9, 5, 6, ridged=True) - 0.5) * 0.28 * np.clip(y0 / 6, 0.05, 1)) * far
    sea = T(grid(120, 90, 420, 420, f, seawater()), (0, 47, -0.04))
    sea.pass_index = 2
    shore = T(grid(30, 14, 300, 200, lambda x, y: -0.06 * (y + 0.1) + (fbm(x * 1.2, y * 1.2, 4, 3) - 0.5) * 0.04, sand("#94734a", "#cda975", 0.12, 1.6)), (0, 3.4, -0.02))
    # ko'pik: qirg'oqqa yoyilgan to'lqinning oq labi va ortidagi ko'pik to'ri
    r = random.Random(4)
    line = lambda x: 2.84 + 0.28 * np.sin(x * 0.9 + 0.5) + 0.15 * np.sin(x * 2.3) + 0.05 * np.sin(x * 6.1 + 1)
    for base, deep, lift, k in ((0.0, 1.9, 0.0, 1), (1.7, 1.5, 0.02, 2)):
        nx, ny = 520, 130
        X, Q = np.meshgrid(np.linspace(-5.5, 5.5, nx + 1), np.linspace(0, 1, ny + 1))
        Y = line(X * (1 if k == 1 else 0.8) + k) + base + (Q ** 1.6) * deep
        lip = np.exp(-(((Q - 0.08) / 0.038) ** 2))
        Z = np.maximum(-0.06 * (Y - 3.3) - 0.012, -0.03) + (lift + 0.012) * (1 - np.exp(-Q * 25)) + 0.001 + lip * (0.022 + 0.04 * (fbm(X * 5, Y * 5, 7 + k, 4) - 0.4))
        vs = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
        uv = np.stack([X.ravel() / 11 + 0.5, Q.ravel()], 1)
        a = (np.arange(ny)[:, None] * (nx + 1) + np.arange(nx)[None]).ravel()
        mesh("foam", vs.tolist(), np.stack([a, a + 1, a + nx + 2, a + nx + 1], 1).tolist(), foam(1.0 if k == 1 else 0.8), uvs=uv.tolist()).pass_index = 2  # suv bilan birga chayqaladi
    fm = plain("#fbfdfc", 0.35, sss=0.7, ssss=0.004)
    bub = [T(lathe([(0, 1), (0.5, 0.87), (0.87, 0.5), (1, 0), (0.87, -0.5), (0, -1)], fm, 14), (0, 0, -9)) for _ in range(1)]
    for i in range(2600):  # labdagi mayda pufakchalar
        x = r.uniform(-3.2, 3.2)
        y = float(line(np.float64(x + 1))) + 0.03 + abs(r.gauss(0, 0.05))
        dup(bub[0], (x, y, max(-0.02, -0.06 * (y - 3.3) - 0.012) + r.uniform(0.0, 0.03)), None, 0.0025 + 0.007 * r.random() ** 3)
    for i in range(16):
        x, y = r.uniform(-1.6, 1.6), r.uniform(1.4, 2.8)
        T(shell_(r.uniform(0.03, 0.06), i), (x, y, -0.06 * (y - 3.3) - 0.01), (r.uniform(-10, 10), 0, r.uniform(0, 360)))
    camera((0.0, -0.4, 1.35), (0, 6, 0.35), 32, (0, 3.2, 0.1), 7)
    return merge(m, fx=dict(water=1.5, birds=[0.22, 6, 0.9], hor=0.36))


@mat
def foam(k=1.0):
    """Shaffof plyonka ustidagi ko'pik: labda yaxlit oq, ortida to'rsimon siyraklashadi"""
    n = N("foam")
    v = n.obj()
    q = n.n("SeparateXYZ", {"Vector": n.co.outputs["UV"]}).outputs[1]
    wob = n.n("VectorMath", {0: v, 1: n.n("TexNoise", {"Vector": v, "Scale": 2.2, "Detail": 4}).outputs[1]}, operation="ADD").outputs[0]
    thin = n.ramp(q, [(0.0, 0.0), (0.02, 0.9), (0.1, 0.62), (0.35, 0.2), (0.75, 0.07), (1.0, 0.0)])
    al = None
    for sc, g in ((3.2, 1.0), (9.0, 0.62), (24.0, 0.42)):
        e = n.n("TexVoronoi", {"Vector": wob, "Scale": sc}, feature="DISTANCE_TO_EDGE").outputs[0]
        a = n.n("MapRange", {0: e, 1: 0.0, 2: n.math("ADD", n.math("MULTIPLY", thin, g), 0.002), 3: 1.0, 4: 0.0}).outputs[0]
        al = a if al is None else n.math("MAXIMUM", al, a)
    patch = n.ramp(n.noise(v, 1.1, 5, 0.6), [(0.36, 0.25), (0.6, 1.0)])
    al = n.math("MULTIPLY", n.math("MULTIPLY", al, n.math("MAXIMUM", patch, n.ramp(q, [(0.1, 1.0), (0.22, 0.0)]))), n.ramp(q, [(0.0, 0.0), (0.012, 1.0), (0.8, 0.9), (1.0, 0.0)]))
    h = n.math("ADD", al, n.math("MULTIPLY", n.noise(v, 60, 5, 0.6), 0.5))
    return n.done(n.bsdf("#f7fbfa", 0.5, n.bump(h, 0.6, 0.02), sss=0.4, ssss=0.02, alpha=n.math("MULTIPLY", al, k)))


@mat
def seawater():
    n = N("water")
    v = n.obj()
    h = n.math("ADD", n.noise(v, 1.6, 6, 0.6, 0.6), n.math("MULTIPLY", n.noise(v, 7, 4, 0.55), 0.3))
    fr = n.n("LayerWeight", {"Blend": 0.2}).outputs[1]
    col = n.mix(fr, "#0f6a72", "#7fc4bf")
    foam = n.ramp(n.noise(v, 0.8, 8, 0.7), [(0.6, 0.0), (0.72, 0.75)])
    col = n.mix(foam, col, "#f3f8f6")
    return n.done(n.bsdf(col, 0.09, n.bump(h, 0.35, 0.12), spec=0.6))


def shell_(r=0.04, seed=1):
    """Chig'anoq"""
    vs, uv = [], []
    n, k = 60, 14
    for i in range(n + 1):
        a = -1.25 + 2.5 * i / n
        for j in range(k + 1):
            t = j / k
            q = r * t * (1 + 0.05 * abs(math.sin(a * 9)) * t)
            vs.append((math.sin(a) * q, math.cos(a) * q, r * 0.34 * math.sin(t * math.pi * 0.92 + 0.1) * (1 - (a / 1.5) ** 2 * 0.6) + 0.0016 * math.cos(a * 18) * t))
            uv.append((i / n, t))
    fs = [(i * (k + 1) + j, i * (k + 1) + j + 1, (i + 1) * (k + 1) + j + 1, (i + 1) * (k + 1) + j) for i in range(n) for j in range(k)]
    c = ["#f3dfcb", "#e9c7ae", "#f7f0e4", "#dba98a"][seed % 4]
    o = mesh("shell", vs, fs, plain(c, 0.35, coat=0.4, sss=0.2, bump=0.2, bs=200))
    return solid(o, 0.002)


@scene("ikki-yengil-kalima")
def _():
    table("wood")
    T(scales(-9), (0.0, 0.06, 0))
    for i, (tx, x) in enumerate((("سُبْحَانَ اللهِ وَبِحَمْدِهِ", -0.33), ("سُبْحَانَ اللهِ الْعَظِيمِ", 0.33))):
        arabic(tx, 0, (x, 0.53, 0.33), width=0.42, depth=0.012, bev=0.0012)
    back_wall(0.56, lime("#dccba9", 1.3, 0.5))
    area((-1.4, -0.4, 1.6), (0, 0.1, 0.2), 0.5, 42, "#ffe3b8")
    area((-0.3, 0.1, 1.0), (-0.21, 0.06, 0.2), 0.2, 9, "#ffe2a8", "noor")
    world("#b6bfc9", 0.34)
    camera((0.02, -1.15, 0.5), (0, 0.2, 0.25), 45, (0, 0.06, 0.2), 6)
    return dict(fit="scales", key=0.18, L=dict(noor=PULSE), fx=dict(dust=0.5, spark=[[0.31, 0.58, 0.1, 16, "255,226,150", PULSE, 0.42]]))


@scene("la-havla")
def _():
    T(grid(9, 9, 300, 300, lambda x, y: (fbm(x * 1.4, y * 1.4, 5, 3) - 0.5) * 0.08, sand("#8a6a48", "#bb9567", 0.1, 1.6)), (0, 2.6, 0.0))
    st = stone("#6d5f50", "#a3917b", 0.9)
    r = random.Random(4)
    T(grid(9, 5, 260, 160, lambda x, y: (fbm(x * 0.9, y * 0.9, 6, 7, ridged=True)) * 0.75, st), (0, 3.6, 1.6), (90, 0, 0))
    for i in range(16):
        s_ = r.choice([-1, 1])
        T(rock_like(r.uniform(0.18, 0.5), None, (0, 0, 0), i, st, 0.8), (s_ * r.uniform(0.95, 2.6), r.uniform(1.7, 3.1), 0.05))
    T(chest(0.62, 0.38, 0.27, open_=72, fill=True, lit="gold"), (0, 1.85, 0), (0, 0, -10))
    T(coins(16, 0.02, True, 0.2, 3), (0.42, 1.45, 0.0))
    T(coins(9, 0.02, True, 0.12, 5), (-0.44, 1.4, 0.0))
    area((0, 1.9, 0.75), (0, 1.85, 0.2), 0.3, 26, "#ffd98a", "gold")
    area((-1.4, 0.6, 2.3), (0, 2.2, 0.2), 0.8, 26, "#b8c8e6")
    T(lantern(0.3, power=11), (0.82, 1.95, 0))
    world("#4a5672", 0.3)
    camera((-0.15, -0.35, 0.92), (0.02, 1.95, 0.33), 38, (0, 1.85, 0.2), 5)
    return dict(fit="chest lantern", key=0.12, L=dict(gold=PULSE, fire="f"), fx=dict(spark=[[0.48, 0.55, 0.22, 22, "255,214,110", PULSE, 0.5]], dust=0.5))


@scene("quron-har-kuni")
def _():
    table("wood")
    T(mat_rug("mat4", 0.5, 0.8, 0.003), (0, 0.06, 0), (0, 0, 90))
    T(mushaf_on_rehal(1.15), (0, 0.08, 0.004), (0, 0, 0))
    T(beads(loop(0.05, 0.035)), (0.26, -0.06, 0.006), (0, 0, 20))
    T(petal_flower("#f7f3ff", "#d8a628", 8, 0.024, 0.01, 2, 0.35, 0.1), (-0.27, 0.0, 0.01), (62, 0, 50))
    back_wall(0.9, lime("#dccba9", 1.3, 0.5))
    gobo_sun(33, -48, 13, "#ffdba4", tgt=(0, 0.06, 0.1), dist=1.1, w=0.46, h=0.62, g="sun")
    world("#bfc8d0", 0.42)
    camera((0.0, -0.62, 0.52), (0, 0.1, 0.13), 46, (0, 0.05, 0.14), 4.5)
    return dict(fit="mushaf beads", key=0.19, L=dict(sun=[0, 0.5, 0.45, 1.1, 1, 0.5]), fx=dict(dust=1.0, spark=[[0.5, 0.45, 0.3, 10, "255,232,170", [0, 1], 0.4]]))


@scene("quron-har-kuni#1")
def _():
    table("lime", "#d9ccb2")
    back_wall(0.42, lime("#cdbb97", 1.4, 0.5))
    ls = ["ا", "ل", "م"]
    for i, x in enumerate((0.24, 0.0, -0.24)):
        o = calligraphy(ls[i], 0, 0.035, gold(0.2), bev=0.003, width=None if False else (0.045 if i == 0 else 0.12))
        T(o, (x, 0.14, 0.0), (90, 0, 0))
        bpy.context.view_layer.update()
        T(o, (x, 0.14, o["h"] / 2 + 0.003))
        spot((x, -0.25, 0.75), (x, 0.14, 0.08), 9.0, "#ffe2ac", 20, 0.8, 0.03, "h%d" % i)
        for k in range(10):
            a = k * math.pi / 5
            T(lathe([(0.0004, 0)] + [(0.0062 * math.sin(math.pi * j / 10), 0.0062 - 0.0062 * math.cos(math.pi * j / 10)) for j in range(1, 10)] + [(0.0004, 0.0124)], plain("#f3e3bd", 0.18, coat=0.9, sss=0.3), 24), (x + math.cos(a) * 0.088, 0.045 + math.sin(a) * 0.05, 0))
    area((-1.0, -0.2, 1.1), (0, 0.1, 0), 0.6, 4.0, "#cfe0ff")
    world("#6f81a3", 0.24)
    camera((0, -0.72, 0.34), (0, 0.12, 0.075), 46, (0, 0.12, 0.08), 6)
    return dict(key=0.13, T=12, L={"h%d" % i: seq(3, i, 1, 0.05) for i in range(3)}, fx=dict(dust=0.4))


@scene("baqara-uyda")
def _():
    m = light("isha", key=0.055)
    ground()
    village("win", 6)
    H(0.0, 8.6, 5.2, 4, 3.0, 0, 1, lit="noor", windows=2, open_=88)
    area((-1.1, 7.6, 1.4), (-1.1, 3.0, 0.0), 0.8, 60, "#ffd08a", "noor", sy=1.7)
    P(-4.2, 8.4, 6, 4, 3)
    P(4.3, 9.6, 5.2, 4, 6)
    camera((0.2, -1.6, 1.4), (0.0, 8, 1.85), 32, (0, 7, 1), 9)
    return merge(m, T=14, L=dict(win="f", noor=[0, 0.25, 0.35, 1, 0.85, 1, 1, 0.25]), fx=dict(wind=0.4, steam=[[0.9, 0.86, 0.5, 0.75, [0.012, 0.011, 0.02], [0, 1, 0.35, 1, 0.6, 0, 1, 0.4]], [0.12, 0.88, 0.45, 0.7, [0.012, 0.011, 0.02], [0, 1, 0.3, 1, 0.55, 0, 1, 0.4]]], spark=[[0.38, 0.72, 0.1, 10, "255,220,150", PULSE, 0.3]]))


@scene("doimiy-amal")
def _():
    # tomchi toshni teshadi
    m = light("morning", key=0.17, sun=(26, 74, 6, "#ffd9a0", 0.6))
    st = stone("#5f584b", "#978c78", 1.8)
    base = T(grid(3, 3, 280, 280, lambda x, y: (fbm(x * 2, y * 2, 5, 3) - 0.5) * 0.12 + 0.12 * np.exp(-((x * x + y * y) / 0.16) ** 2) - 0.06 * np.exp(-((x * x * 0.86 + y * y * 1.1) / 0.0125) ** 2), stone("#6b6457", "#aea38e", 2.6)), (0, 0.4, 0.05))
    T(grid(0.36, 0.36, 160, 160, lambda x, y: 0.0016 * np.sin(np.hypot(x, y) * 150) * np.exp(-np.hypot(x, y) * 14), water("#a9cdc8", 0.0, 10)), (0, 0.4, 0.148)).pass_index = 2
    meadow(y0=0.75, y1=3, x=2.2, n=9000, h=0.09, flowers=22)
    bush(0.35, (0.75, 1.1, 0.1), 3)
    bush(0.3, (-0.8, 1.2, 0.1), 5)
    r = random.Random(3)
    for i in range(1500):
        x, y = r.gauss(-0.45, 0.24), r.gauss(0.75, 0.16)
        if i < 60:
            T(petal_flower("#6f8f3a", "#8aa84a", 5, 0.012, 0.006, stem=0.01, seed=i, leaves=False), (x, y, 0.09))
    camera((-0.05, -0.5, 0.5), (0, 0.45, 0.16), 40, (0, 0.38, 0.13), 3.5)
    return merge(m, fx=dict(water=1.2, wind=0.6, cloud=None, drop=[[0.5, 0.0, 0.57, 2.0, 8]], dust=0.5))


# ── taom ─────────────────────────────────────────────────────────
def sufra(c="#efe2c8", w=1.1, h=0.75, y=0.05, rug="rug1"):
    """Yerga yozilgan dasturxon"""
    table("mat", sz=5)
    T(mat_rug(rug, 2.0, 1.5, 0.004), (0, y + 0.1, 0.002))
    T(cloth_drape(w, h, fabric(c, None, 200), 0.004, 4), (0, y, 0.012))


def daylight(kp=26, az=-46, el=34, **k):
    gobo_sun(el, az, kp * 0.45, "#ffdca6", tgt=(0, 0.05, 0), dist=1.4, w=0.6, h=0.8, **k)
    world("#c2cad2", 0.42)


@scene("bismillah-ong-qol")
def _():
    sufra()
    T(plate(0.16, 0.03, "white"), (0.0, 0.06, 0.018))
    T(ricemeat(0.1), (0.0, 0.06, 0.024))
    T(bread(0.1, 2), (-0.26, 0.13, 0.016), (0, 0, 30))
    T(cup(fill="water", kind="buff"), (0.24, 0.13, 0.016))
    T(plate(0.075, 0.018, "red"), (0.22, -0.05, 0.016))
    T(dates(6, 0.04, 2, layers=2), (0.22, -0.05, 0.02))
    daylight()
    camera((0.02, -0.68, 0.5), (0, 0.055, 0.02), 45, (0, 0.03, 0.03), 5)
    return dict(fit="plate bread cup", key=0.2, fx=dict(steam=[[0.5, 0.52, 0.38, 0.34, [0.8, 0.76, 0.7]]], dust=0.4))


def ricemeat(r=0.1, seed=1):
    """Sarid: non va go'sht uyumi, ko'katlar"""
    rn = random.Random(seed)
    o = [T(grid(r * 2, r * 2, 90, 90, lambda x, y: np.maximum(0, 1 - (np.hypot(x, y) / r) ** 2.2) * r * 0.34 + (fbm(x * 60, y * 60, 3, 2) - 0.5) * 0.004, plain("#c99a55", 0.7, bump=0.8, bs=240, sss=0.1)), (0, 0, 0.0))]
    gr = lathe([(0.0002, -0.0034), (0.0009, -0.0024), (0.00115, 0), (0.0009, 0.0024), (0.0002, 0.0034)], plain("#f0dcae", 0.45, sss=0.3), 8)
    for i in range(1500):
        a, q = rn.uniform(0, 6.28), r * 0.95 * math.sqrt(rn.random())
        z = max(0, 1 - (q / r) ** 2.2) * r * 0.34
        o.append(dup(gr, (math.cos(a) * q, math.sin(a) * q, z + 0.001), (rn.uniform(60, 120), 0, rn.uniform(0, 360))))
    bpy.data.objects.remove(gr)
    mt = plain("#6b3216", 0.38, bump=0.9, bs=70, coat=0.4)
    for i in range(7):
        a = i * 1.05 + 0.3
        q = r * (0.0 if i == 6 else 0.42) * rn.uniform(0.8, 1.1)
        z = max(0, 1 - (q / r) ** 2.2) * r * 0.34
        o.append(T(rock_like(r * rn.uniform(0.17, 0.24), None, (0, 0, 0), i, mt, 0.8), (math.cos(a) * q, math.sin(a) * q, z + r * 0.05), (rn.uniform(-20, 20), 0, rn.uniform(0, 360))))
    gm = leaf("#3f7a2c", "#7fae4a")
    vs, fs, uv = [], [], []
    for i in range(60):
        a, q = rn.uniform(0, 6.28), r * 0.85 * math.sqrt(rn.random())
        z = max(0, 1 - (q / r) ** 2.2) * r * 0.34 + 0.004
        p = V((math.cos(a) * q, math.sin(a) * q, z))
        d = V((rn.gauss(0, 1), rn.gauss(0, 1), 0.3)).normalized()
        from flora import _blade
        _blade(vs, fs, uv, p, d, V((0, 0, 1)), 0.011, 0.0035, 0.2, 0.3, 2)
    o.append(mesh("herb", vs, fs, gm, uvs=uv))
    return group("sarid", o)


@scene("bismillah-ong-qol#1")
def _():
    sufra("#e9dcc1", rug="rug2")
    T(plate(0.15, 0.03, "red"), (0.0, 0.05, 0.018))
    T(bread(0.11, 4, torn=True), (0.0, 0.05, 0.024), (0, 0, 20))
    T(bowl(0.06, 0.045, "white"), (0.22, 0.12, 0.016))
    T(liquid(0.052, 0.03, "honey"), (0.22, 0.12, 0.016))
    arabic("بِسْمِ اللهِ أَوَّلَهُ وَآخِرَهُ", 0, (0.0, 0.62, 0.17), width=0.72, depth=0.012, bev=0.0012, m=metal("#f2c873", 0.34, 0.04, 0.12, "#a9742c"))
    back_wall(0.63, lime("#dccba9", 1.3, 0.5))
    area((-1.2, -0.3, 1.3), (0, 0, 0), 0.4, 16, "#ffe3b8")
    area((0.0, -0.25, 0.7), (0, 0.62, 0.22), 0.6, 13, "#ffe6bd")
    noor((0.05, 0.1, 1.25), (0, 0.05, 0.02), 9, 0.2, "#ffe0a0", "noor", 40)
    world("#b0b9c4", 0.32)
    camera((0.0, -0.8, 0.52), (0, 0.13, 0.08), 45, (0, 0.05, 0.03), 5.6)
    return dict(fit="plate bowl", key=0.21, L=dict(noor=[0, 0, 0.45, 0, 0.6, 1, 0.9, 1, 1, 0]), T=12, fx=dict(steam=[[0.2, 0.75, 0.55, 0.75, [0.02, 0.018, 0.02], [0, 1, 0.42, 1, 0.6, 0, 1, 0]]], spark=[[0.5, 0.6, 0.3, 14, "255,226,150", [0, 0, 0.5, 0, 0.65, 1, 0.9, 1, 1, 0], 0.4]]))


@scene("birga-ovqatlanish")
def _():
    sufra("#f1e6cf", 1.7, 1.3, 0.3)
    T(plate(0.3, 0.05, "white"), (0, 0.32, 0.018))
    T(ricemeat(0.21), (0, 0.32, 0.028))
    for i in range(8):
        a = i * math.pi / 4 + 0.39
        x, y = math.cos(a) * 0.56, 0.32 + math.sin(a) * 0.43
        T(bread(0.075, i + 1), (x, y, 0.016), (0, 0, i * 50))
        if i % 2:
            T(cup(fill="water" if i % 4 == 1 else "milk", kind="buff"), (x * 1.24, 0.32 + (y - 0.32) * 1.16, 0.016))
    for i in range(6):
        a = i * math.pi / 3 + 0.2
        T(pillow(0.42, 0.42, 0.11, fabric(["#2f6650", "#7c3527", "#c39b4f"][i % 3])), (math.cos(a) * 1.05, 0.32 + math.sin(a) * 0.92, 0.0), (0, 0, math.degrees(a)))
    daylight(30, 50, 42)
    camera((0.0, -1.15, 1.15), (0, 0.3, 0.0), 40, (0, 0.25, 0.03), 8)
    return dict(fit="plate bread cup", key=0.2, fx=dict(steam=[[0.5, 0.5, 0.4, 0.36, [0.8, 0.76, 0.7]]]))


@scene("birga-ovqatlanish#1")
def _():
    room(4.2, 3.2, 2.6, m=lime("#ead8b6", 1, 0.5), back=[(-1.0, 0.9, 0.7, 1.05, 0.38)])
    window(-1.0, 0.9, 3.2, 0.7, 1.05)
    T(mat_rug("rug1", 2.7, 2.0, 0.006), (0.1, 1.6, 0.005))
    T(cloth_drape(1.5, 1.0, fabric("#f1e6cf", None, 160), 0.005, 4), (0.1, 1.6, 0.016))
    T(plate(0.22, 0.04, "red"), (0.1, 1.6, 0.022))
    T(ricemeat(0.15), (0.1, 1.6, 0.03))
    for i in range(7):
        a = i * 0.898 + 0.3
        T(pillow(0.5, 0.42, 0.13, fabric(["#2f6650", "#7c3527", "#c39b4f"][i % 3])), (0.1 + math.cos(a) * 1.12, 1.6 + math.sin(a) * 0.86, 0.01), (0, 0, math.degrees(a) + 90))
        T(bread(0.09, i), (0.1 + math.cos(a) * 0.5, 1.6 + math.sin(a) * 0.34, 0.02), (0, 0, i * 40))
    T(mosque_lamp("fire", 0.9, 26), (0.1, 1.7, 1.45))
    sun(20, -22, 6, "#ffbf80", 0.7)
    world("#5f79aa", 0.35)
    camera((0.1, -1.0, 1.5), (0.1, 2.0, 0.55), 29, (0.1, 1.6, 0.1), 8)
    return dict(fit="plate pillow", key=0.16, L=dict(fire="f"), fx=dict(steam=[[0.5, 0.68, 0.22, 0.3, [0.8, 0.76, 0.7]]], dust=0.7))


@scene("taomni-aybsitmaslik")
def _():
    table("wood")
    T(bowl(0.1, 0.055, "buff"), (-0.05, 0.02, 0))
    T(liquid(0.088, 0.036, "soup"), (-0.05, 0.02, 0))
    r = random.Random(3)
    hm = leaf("#3f7a2c", "#7fae4a")
    for i in range(26):
        T(petal_flower("#4f8a34", "#4f8a34", 4, 0.008, 0.004, stem=0.0, seed=i, leaves=False), (-0.05 + r.gauss(0, 0.034), 0.02 + r.gauss(0, 0.034), 0.0375))
    T(bread(0.095, 5, torn=True), (0.17, 0.07, 0.0), (0, 0, 40))
    T(spoon(), (0.08, -0.1, 0.004), (0, 0, 28))
    T(cloth_drape(0.3, 0.22, fabric("#d8c49c", "#a63d2a", 60), 0.007, 6), (-0.26, -0.03, 0), (0, 0, 24))
    back_wall(0.8, mudplaster())
    gobo_sun(33, 54, 12, "#ffdca6", tgt=(0, 0.03, 0), dist=1.1, w=0.42, h=0.55)
    world("#c2cad2", 0.42)
    camera((0.0, -0.5, 0.36), (0.02, 0.03, 0.02), 46, (-0.03, 0.0, 0.035), 4.5)
    return dict(fit="bowl bread", key=0.2, fx=dict(steam=[[0.4, 0.5, 0.46, 0.5, [0.85, 0.82, 0.78]]], water=0.3))


def spoon(L=0.16, m=None):
    m = m or wood("#6b4324", "#a87445", 6, "X", 0.45, 0.2)
    b = lathe(shell(spline([(0, 0), (0.008, 0.001), (0.0165, 0.006), (0.019, 0.011)], 6), 0.0018), m, 40)
    T(b, None, None, (1.35, 1, 1))
    h = tube([(0.022, 0, 0.0102), (0.05, 0, 0.0085), (L, 0, 0.004)], 0.0036, m, radii=[0.9, 0.8, 1.35], res=6)
    return group("spoon", [b, h])


@scene("luqma-va-barmoq")
def _():
    table("mat", sz=3)
    T(cloth_drape(0.62, 0.42, fabric("#f1e7d2", None, 210), 0.005, 4), (0, 0.06, 0.004))
    T(plate(0.12, 0.024, "white"), (-0.13, 0.1, 0.01))
    T(dates(5, 0.05, 3, layers=1), (-0.13, 0.1, 0.017))
    T(date_mesh(2), (0.12, -0.045, 0.0155), (90, 0, 35), 1.15)
    noor((0.18, -0.12, 0.9), (0.12, -0.045, 0.0), 2.2, 0.1, "#ffe6ae", "noor", 24)
    T(bread(0.08, 6, torn=True), (0.23, 0.15, 0.01), (0, 0, 10))
    back_wall(0.9, mudplaster())
    gobo_sun(30, -56, 8, "#ffdca6", tgt=(-0.05, 0.08, 0), dist=1.1)
    world("#b6bfc9", 0.34)
    camera((0.06, -0.46, 0.3), (0.02, 0.04, 0.0), 48, (0.12, -0.045, 0.01), 3.5)
    return dict(fit="plate dateg", key=0.17, L=dict(noor=PULSE), fx=dict(spark=[[0.7, 0.66, 0.08, 9, "255,226,150", PULSE, 0.35]]))


@scene("luqma-va-barmoq#1")
def _():
    table("wood")
    T(plate(0.14, 0.028, "buff"), (-0.03, 0.03, 0))
    r = random.Random(2)
    cm = plain("#d9b277", 0.7, bump=0.7, bs=200, sss=0.1)
    for i in range(46):
        a, q = r.uniform(0, 6.28), 0.085 * math.sqrt(r.random())
        T(rock_like(r.uniform(0.0016, 0.0048), None, (0, 0, 0), i, cm, 0.8), (-0.03 + math.cos(a) * q, 0.03 + math.sin(a) * q, 0.0075))
    T(folded(0.16, 0.11, 2, fabric("#f7f2e6"), 0.011), (0.2, 0.08, 0), (0, 0, 14))
    spot((0.05, -0.2, 0.7), (-0.03, 0.03, 0), 8, "#ffe3ab", 18, 0.8, 0.03, "noor")
    back_wall(0.8, lime("#d5c19a", 1.4, 0.5))
    gobo_sun(33, -54, 7, "#ffdca6", tgt=(0, 0.03, 0), dist=1.1)
    world("#b6bfc9", 0.32)
    camera((0.02, -0.46, 0.34), (0.03, 0.035, 0.0), 47, (-0.03, 0.02, 0.01), 4.5)
    return dict(fit="plate folded", key=0.17, L=dict(noor=PULSE), fx=dict(spark=[[0.42, 0.55, 0.3, 14, "255,226,150", PULSE, 0.4]]))


@scene("uchdan-bir")
def _():
    table("wood")
    box(0.86, 0.3, 0.022, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.006, (0, 0.05, 0.011))
    g_ = glass("#f6fffb", 0.0)
    for i, x in enumerate((-0.25, 0.0, 0.25)):
        b = lathe(shell(spline([(0, 0), (0.05, 0), (0.07, 0.012), (0.083, 0.045), (0.082, 0.08), (0.075, 0.1)], 8), 0.0026), g_, 72, "bowl")
        T(b, (x, 0.05, 0.022))
        spot((x + 0.02, -0.12, 0.7), (x, 0.05, 0.05), 5.5, ["#ffdca0", "#d5efff", "#fff3da"][i], 17, 0.8, 0.03, "u%d" % i)
    T(dates(16, 0.052, 3, layers=3), (-0.25, 0.05, 0.027))
    T(lathe([(0, 0), (0.05, 0.0), (0.069, 0.012), (0.079, 0.043), (0.0785, 0.068), (0, 0.068)], water("#cfeef2", 0.01, 20, 3), 64), (0.0, 0.05, 0.0255))
    back_wall(0.62, lime("#d9c6a0", 1.4, 0.5))
    area((-1.1, 0.0, 1.0), (0, 0, 0), 0.6, 10, "#ffe7c4")
    world("#b6bfc9", 0.36)
    camera((0.0, -0.66, 0.3), (0.0, 0.05, 0.055), 47, (0, 0.03, 0.06), 5.6)
    return dict(fit="bowl", key=0.17, T=12, L={"u%d" % i: seq(3, i, 1, 0.1) for i in range(3)}, fx=dict(water=0.4, steam=[[0.79, 0.52, 0.42, 0.22, [0.9, 0.92, 0.95], [0, 0, 0.55, 0, 0.7, 1, 0.95, 1, 1, 0]]]))


@scene("suyanmasdan-yeyish")
def _():
    room(3.8, 3.0, 2.6, m=lime("#ead8b6", 1, 0.5), left=[(1.4, 0.95, 0.7, 1.1, 0.38)])
    T(mat_rug("rug2", 2.0, 1.4, 0.006), (0.1, 1.6, 0.005))
    T(cloth_drape(0.9, 0.62, fabric("#f1e6cf", None, 160), 0.005, 4), (0.05, 1.35, 0.016))
    T(plate(0.16, 0.03, "white"), (0.05, 1.35, 0.022))
    T(dates(16, 0.08, 3, layers=2), (0.05, 1.35, 0.029))
    T(cup(0.045, 0.095, fill="water", kind="buff"), (0.34, 1.42, 0.022))
    for i in range(3):
        T(pillow(0.62, 0.4, 0.17, fabric(["#7c3527", "#2f6650", "#c39b4f"][i])), (1.35 + 0.02 * i, 2.5, 0.0 + i * 0.145), (0, 0, 6 - i * 7))
    T(mat_rug("kilim1", 0.7, 0.62, 0.006), (0.02, 0.62, 0.012), (0, 0, 2))
    sun(30, -84, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.4)
    camera((-0.2, -0.95, 1.2), (0.25, 1.9, 0.35), 31, (0.1, 1.4, 0.1), 7)
    return dict(fit="plate pillow cup", key=0.18, fx=dict(dust=1.0, ray=[0.0, 0.1, 0.2, 1.3, [1, .85, .6]]))


@scene("taomdan-keyin-hamd")
def _():
    table("wood")
    T(plate(0.13, 0.026, "white"), (0.0, 0.02, 0))
    T(cup(kind="buff", fill="water", lv=0.35), (0.18, 0.07, 0))
    r = random.Random(4)
    for i in range(3):
        T(lathe([(0.0003, -0.0095), (0.002, -0.006), (0.0027, 0), (0.002, 0.006), (0.0003, 0.0095)], plain("#8a5a34", 0.6, bump=0.8, bs=300), 16), (-0.02 + i * 0.022, 0.01 + r.uniform(-0.01, 0.01), 0.0095), (90, 0, r.uniform(0, 360)))
    arabic("الْحَمْدُ لِلَّهِ", 0, (0.0, 0.42, 0.18), width=0.5, depth=0.016, bev=0.0016, m=gold(0.2))
    back_wall(0.45, lime("#dccba9", 1.4, 0.5))
    gobo_sun(30, -52, 8, "#ffdca6", tgt=(0, 0.2, 0.05), dist=1.2, w=0.5, h=0.7)
    noor((0.0, 0.1, 0.9), (0, 0.42, 0.16), 10, 0.3, "#ffe4ac", "noor", 60)
    world("#b6bfc9", 0.36)
    camera((0.0, -0.66, 0.4), (0.0, 0.13, 0.08), 45, (0, 0.05, 0.03), 5.6)
    return dict(fit="plate cup", key=0.18, L=dict(noor=PULSE), fx=dict(dust=0.5, water=0.3))


@scene("taomdan-keyin-hamd#1")
def _():
    table("dark")
    T(plate(0.12, 0.024, "red"), (0.0, 0.0, 0))
    T(cloth_drape(0.62, 0.4, fabric("#e9dcc1", None, 210), 0.005, 4), (0.0, 0.02, -0.002))
    T(cup(kind="white"), (0.17, 0.06, 0.008))
    arabic("غُفِرَ لَهُ مَا تَقَدَّمَ مِنْ ذَنْبِهِ", 0, (0.0, 0.42, 0.18), width=0.66, depth=0.012, bev=0.0012)
    back_wall(0.45, lime("#cdb98f", 1.4, 0.5))
    T(bread(0.07, 3), (-0.2, 0.08, 0.008), (0, 0, 20))
    T(dates(4, 0.03, 3, layers=1), (0.0, 0.0, 0.006))
    for i, x in enumerate((-0.3, 0.0, 0.3)):
        spot((x * 0.8, -0.1, 0.62), (-x, 0.42, 0.17), 13, "#ffdca0", 24, 0.9, 0.03, "y%d" % i)
    spot((0, -0.2, 0.7), (0, 0, 0), 5, "#ffe6b8", 26, 0.9, 0.04)
    world("#6f81a3", 0.28)
    camera((0.0, -0.72, 0.36), (0.0, 0.16, 0.09), 45, (0, 0.2, 0.08), 6)
    return dict(fit="plate", key=0.12, T=12, L={"y%d" % i: seq(3, i, 1, 0.05) for i in range(3)}, fx=dict(dust=0.6))


@scene("ichish-odobi")
def _():
    table("stone")
    T(cup(0.044, 0.078, "buff", fill="water", lv=0.93), (0.0, 0.0, 0))
    T(jug(0.23, "red"), (-0.2, 0.15, 0), (0, 0, 16))
    drops(40, lambda r: (r.gauss(0.04, 0.12), r.gauss(-0.05, 0.05)), 0, 0.0012, 0.0045)
    T(dates(3, 0.026, 2, layers=1), (0.14, 0.02, 0))
    back_wall(0.7, lime("#dac9a5", 1.4, 0.5))
    gobo_sun(30, 58, 12, "#ffdca6", tgt=(0, 0.02, 0.02), dist=1.1)
    world("#c2cad2", 0.42)
    camera((0.02, -0.49, 0.31), (-0.02, 0.05, 0.075), 50, (0, -0.03, 0.06), 4)
    return dict(fit="cup jug", key=0.2, T=9, fx=dict(water=1.2, steam=[[0.53, 0.5, 0.3, 0.12, [0.95, 0.97, 1.0], [0, 0, 0.1, 1, 0.22, 0, 0.36, 0, 0.45, 1, 0.56, 0, 0.7, 0, 0.8, 1, 0.92, 0, 1, 0]]]))


@scene("ichish-odobi#1")
def _():
    table("wood")
    g_ = glass("#f4fffb", 0.0)
    b = lathe(shell(spline([(0, 0), (0.03, 0), (0.036, 0.012), (0.041, 0.06), (0.043, 0.1)], 8), 0.0024), g_, 72, "cup")
    T(b, (0, 0, 0))
    T(lathe([(0, 0), (0.028, 0.0), (0.0333, 0.01), (0.0384, 0.055), (0.0395, 0.075), (0, 0.075)], water("#cfeef2", 0.005, 20, 3), 64), (0, 0, 0.004))
    T(cloth_drape(0.26, 0.2, fabric("#f1e7d2", None, 220), 0.005, 4), (0.17, 0.1, 0), (0, 0, 14))
    T(jug(0.22, m=glass("#eafff6", 0.02)), (0.18, 0.14, 0.008), (0, 0, 150))
    back_wall(0.7, mudplaster())
    gobo_sun(26, -60, 12, "#ffdca6", tgt=(0, 0.02, 0.03), dist=1.1, w=0.4, h=0.5)
    world("#c2cad2", 0.42)
    camera((0.02, -0.46, 0.2), (0.04, 0.04, 0.075), 50, (0, 0.0, 0.07), 4)
    return dict(fit="cup jug", key=0.2, T=8, fx=dict(water=0.8, steam=[[0.16, 0.62, 0.42, 0.3, [0.95, 0.97, 1.0], [0, 0, 0.2, 0, 0.35, 1, 0.8, 1, 1, 0]]]))


@scene("ichish-odobi#2")
def _():
    room(3.6, 2.8, 2.6, m=lime("#ead8b6", 1, 0.5), right=[(1.3, 0.95, 0.7, 1.1, 0.38)])
    T(mat_rug("rug1", 1.8, 1.3, 0.006), (0.0, 1.45, 0.005))
    T(pillow(0.56, 0.5, 0.15, fabric("#2f6650")), (-0.45, 1.75, 0.012), (0, 0, 8))
    box(0.42, 0.3, 0.13, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.008, (0.32, 1.45, 0.075))
    T(cup(0.045, 0.095, "white", fill="water"), (0.25, 1.42, 0.14))
    T(jug(0.27, "red"), (0.42, 1.5, 0.14), (0, 0, 40))
    sun(28, 82, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.4)
    camera((0.1, -0.45, 0.95), (0.0, 1.6, 0.25), 36, (0.2, 1.45, 0.2), 5)
    return dict(fit="cup jug pillow", key=0.18, fx=dict(dust=1.0, water=0.6, ray=[1.0, 0.05, 0.2, 1.3, [1, .85, .6]]))


@scene("soqiy-oxirida")
def _():
    sufra("#f1e6cf", 1.4, 0.8, 0.1)
    T(jug(0.27, "red"), (-0.33, 0.26, 0.016), (0, 0, 10))
    for i in range(6):
        x = -0.36 + i * 0.145 + 0.02
        y = -0.03 + 0.1 * math.sin(i / 5 * math.pi) - 0.02
        T(cup(0.036, 0.075, "buff" if i < 5 else "red", fill="water" if i < 5 else None), (x + 0.0, y, 0.016))
        if i == 5:
            spot((x + 0.05, y - 0.15, 0.6), (x, y, 0.05), 6, "#ffe2a4", 13, 0.8, 0.02, "noor")
    daylight(26, -50, 34)
    camera((0.02, -0.85, 0.45), (0, 0.06, 0.05), 45, (0, 0.0, 0.05), 5.6)
    return dict(fit="jug cup", key=0.18, L=dict(noor=PULSE), fx=dict(water=1))


@scene("soqiy-oxirida#1")
def _():
    sufra("#e9dcc1", 1.5, 1.05, 0.2, "rug2")
    T(jug(0.26, "buff"), (0, 0.2, 0.016), (0, 0, -90))
    for i in range(6):
        a = math.radians(-90 + i * 60)
        x, y = math.cos(a) * 0.38, 0.2 + math.sin(a) * 0.3
        T(cup(0.038, 0.08, "red", fill="milk"), (x, y, 0.016))
        spot((x, y - 0.12, 0.75), (x, y, 0.04), 5.2, "#ffdca0", 13, 0.8, 0.03, "c%d" % i)
    area((-1.2, 0.2, 1.3), (0, 0.1, 0), 0.6, 9, "#ffe7c4")
    world("#6f81a3", 0.26)
    camera((0.0, -0.85, 0.85), (0, 0.18, 0.02), 43, (0, 0.15, 0.05), 7)
    return dict(fit="jug cup", key=0.13, T=15, L={"c%d" % i: seq(6, i, 1, 0.06) for i in range(6)})


@scene("xurmo")
def _():
    table("wood")
    T(plate(0.13, 0.026, "white"), (0.0, 0.03, 0))
    r = random.Random(6)
    for i in range(7):
        a = i * 0.9 if i else 0
        q = 0.05 if i else 0
        o = T(date_mesh(i % 4, "#24100a", 0.2), (math.cos(a) * q, 0.03 + math.sin(a) * q, 0.0165), (90, 0, math.degrees(a) + 90 + r.uniform(-10, 10)), 1.25)
    T(palm_twig(), (-0.24, 0.12, 0.0), (0, 0, 20))
    T(cup(kind="buff", fill="water"), (0.2, 0.11, 0))
    back_wall(0.7, lime("#dccba9", 1.4, 0.5))
    gobo_sun(24, 60, 12, "#ffcf96", tgt=(0, 0.03, 0), dist=1.1, g="sun")
    world("#c2cad2", 0.42)
    camera((0.0, -0.44, 0.3), (0, 0.035, 0.015), 47, (0, 0.0, 0.02), 4)
    return dict(fit="plate cup", key=0.19, L=dict(sun=[0, 0.3, 0.45, 1, 0.85, 1, 1, 0.3]), fx=dict(dust=0.7))


def palm_twig(n=16, seed=2):
    """Xurmo shingili"""
    r = random.Random(seed)
    m = plain("#c08a3e", 0.6, bump=0.4, bs=90)
    o = [tube([(0, 0, 0.008), (0.08, 0.01, 0.012), (0.17, 0.0, 0.01)], 0.004, m, radii=[1.4, 1, 0.6])]
    base = [date_mesh(k, c, 0.2) for k, c in enumerate(("#6a2a12", "#8a3e16", "#4d1d0d"))]
    for i in range(n):
        x = 0.05 + 0.115 * i / n
        s = 1 if i % 2 else -1
        y = s * r.uniform(0.022, 0.034)
        o.append(tube([(x, 0, 0.01), (x + 0.008, y * 0.6, 0.014), (x + 0.012, y, 0.011)], 0.0011, m, res=2))
        o.append(dup(base[i % 3], (x + 0.018, y * 1.55, 0.0095), (90, 0, s * 90 + 180 + r.uniform(-25, 25)), r.uniform(0.9, 1.05)))
    for b in base:
        for c in list(b.children):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(b)
    return group("shingil", o)


@scene("xurmo#1")
def _():
    m = light("maghrib")
    ground()
    village("win", 8)
    H(-2.2, 7.6, 4.6, 4, 2.9, 8, 1, lit="win", windows=2)
    P(1.9, 6.0, 4.6, 5, 2, 30)
    P(5.0, 9, 6, 4, 6)
    put(basket(0.34, 0.24), 0.62, 2.75)
    put(dates(150, 0.28, 3, layers=4), 0.62, 2.75, 0.2)
    put(basket(0.22, 0.16), 1.2, 3.15)
    put(dates(70, 0.17, 4, layers=3), 1.2, 3.15, 0.13)
    stones(60, -7, 7, 1, 8)
    camera((0.2, -1.2, 1.2), (0, 7, 1.55), 32, (0.62, 2.9, 0.25), 7)
    return merge(m, fit="basket", L=dict(win="f"), fx=dict(wind=0.8))
