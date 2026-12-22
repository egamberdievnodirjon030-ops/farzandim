"""Muomala, oila, qo'shnichilik, savdo, ilm"""
from props import *
from sc_d import bouquet, lid, rose, petal, giftbox, vase_flowers, cloth_heap, striped


@scene("tabassum")
def _():
    win_wall(wx=0.12, wz=0.62, ww=0.95, wh=1.15, y=1.0, lat=False)
    box(5, 1.5, 0.08, lime("#e2d3b4", 2, 0.4), 0.01, (0, 0.55, 0.42))
    T(jug(0.17, "white", handle=False, spout=False), (0.0, 0.42, 0.46))
    hd = [("#dd5674", 0.032, (0.0, 0.405, 0.748)), ("#f0a2ae", 0.027, (-0.068, 0.395, 0.712)), ("#f8e3d8", 0.027, (0.07, 0.4, 0.708)), ("#f0a2ae", 0.022, (0.045, 0.46, 0.762)), ("#f8e3d8", 0.022, (-0.045, 0.465, 0.768))]
    bouquet((0.0, 0.42, 0.628), [(rose(c, q), p) for c, q, p in hd])
    area((-0.7, -0.45, 1.35), (0, 0.42, 0.7), 0.5, 7, "#fff0dc")
    m = light("morning", sun=(24, 128, 6, "#ffd59b", 0.6), sung="sun", key=0.2)
    P(-1.2, 7, 4.6, 4, 4)
    P(2.0, 10, 5.4, 4, 7)
    ground(40, 40, fn=lambda x, y: x * 0 - 0.4)
    camera((-0.02, -0.35, 0.78), (0.03, 0.5, 0.68), 46, (0, 0.38, 0.72), 3.2)
    return merge(m, fit="rose jug", L=dict(sun=[0, 0.25, 0.4, 1, 0.85, 1, 1, 0.25]), fx=dict(wind=0.5, dust=0.8, spark=[[0.5, 0.28, 0.24, 10, "255,232,190", [0, 1], 0.3]]))


@scene("tabassum#1")
def _():
    table("wood")
    T(giftbox(0.19, 0.13, 0.075), (0.02, 0.06, 0), (0, 0, -8))
    T(coins(14, 0.0125, True, 0.05, 3, stack=3), (0.02, 0.055, 0.045))
    T(rose("#f0a2ae", 0.03), (-0.15, 0.0, 0.03), (32, -40, 0))
    T(coins(1, 0.0125, True, 0.0, 2), (0.02, 0.04, 0.19), (74, 12, 20))
    noor((0.05, -0.1, 0.9), (0.02, 0.05, 0.08), 8, 0.1, "#ffe2a8", "noor", 30)
    back_wall(0.7, lime("#dccba9", 1.4, 0.5))
    gobo_sun(30, 56, 9, "#ffdca6", tgt=(0, 0.05, 0.02), dist=1.1)
    world("#c2cad2", 0.36)
    camera((0.0, -0.5, 0.32), (0.0, 0.05, 0.07), 47, (0, 0.03, 0.08), 4.5)
    return dict(fit="giftbox rose coins", key=0.18, L=dict(noor=PULSE), fx=dict(spark=[[0.52, 0.5, 0.18, 18, "255,220,130", PULSE, 0.4]]))


@scene("salomni-yoyish")
def _():
    m = light("maghrib", key=0.12)
    ground()
    village("win", 5)
    for i, (x, y, r_, s) in enumerate(((-3.7, 5.6, 82, 1), (-3.9, 11, 84, 3), (3.8, 6.4, -82, 4), (4.0, 12, -84, 7))):
        H(x - (0.6 if x < 0 else -0.6), y, 4.6, 3.4, 2.8 + 0.3 * (i % 2), r_, s, windows=1, lit="win")
    for i in range(5):
        x = (-1 if i % 2 == 0 else 1) * 1.72
        y = 4.2 + i * 1.7
        z = gzv(x, y)
        tube([(x, y, z - 0.1), (x, y, z + 1.7), (x * 0.9, y, z + 1.9)], 0.035, wood("#3d2616", "#7a5230", 1, "Z", 0.7, 0.5), res=5)
        T(lantern(0.32, power=26, lit="s%d" % i), (x * 0.9, y, z + 1.52))
    P(0.6, 20, 6, 4, 3)
    camera((0.0, -0.9, 1.6), (0.0, 9, 1.55), 30, (0, 6, 1.4), 8)
    return merge(m, T=14, L={"win": "f", **{"s%d" % i: dict(k=seq(5, i, 1, 0.0), f=0.5) for i in range(5)}}, fx=dict(wind=0.4))


@scene("salomni-yoyish#1")
def _():
    table("dark")
    T(cloth_drape(0.82, 0.42, fabric("#24503f", None, 210), 0.005, 4), (0, 0.05, 0))
    for i, (x, n) in enumerate(((0.24, 10), (0.0, 20), (-0.24, 30))):
        k = n // 10
        for j in range(k):
            T(coins(10, 0.021, True, 0, i * 7 + j, stack=10), (x + (j - (k - 1) / 2) * 0.05, 0.03 + (0.018 if j == 1 and k == 3 else 0), 0.008))
        spot((x, -0.2, 0.62), (x, 0.03, 0.02), 4.6 + 1.0 * i, "#ffdca4", 21 + 3 * i, 0.9, 0.03, "t%d" % i)
    arabic("السَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللهِ وَبَرَكَاتُهُ", 0, (0.0, 0.4, 0.15), width=0.8, depth=0.01, bev=0.001)
    back_wall(0.42, lime("#cdb98f", 1.4, 0.5))
    area((-1.0, 0.0, 1.0), (0, 0.1, 0), 0.6, 5.5, "#ffe7c4")
    world("#6f81a3", 0.26)
    camera((0.0, -0.68, 0.35), (0, 0.14, 0.07), 46, (0, 0.05, 0.03), 7)
    return dict(fit="coins", key=0.13, T=12, L={"t%d" % i: seq(3, i, 1, 0.05) for i in range(3)}, fx=dict(dust=0.4))


@scene("musofaha")
def _():
    m = light("asr", key=0.2)
    meadow(y0=1.5, y1=12, x=6, n=15000, flowers=40)
    lm = leaf("#a8702a", "#e0a848", 0.45, 0.45)
    tree(4.2, (-1.75, 6.2, 0), 1.0, 4, leaves=8, leafm=lm)
    tree(4.2, (1.75, 6.4, 0), 1.0, 9, leaves=8, leafm=lm)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    r = random.Random(4)
    pm = [plain(c, 0.7) for c in ("#c98a32", "#a8602a", "#e0b04c")]
    for i in range(170):
        T(petal(0.035, pm[i % 3]), (r.uniform(-3.4, 3.4), r.uniform(2.0, 7), 0.05), (r.uniform(-30, 30), r.uniform(-30, 30), r.uniform(0, 360)), (0.8, 1.3, 1))
    camera((0.0, -1.2, 1.4), (0.0, 6, 1.95), 32, (0, 6, 1.6), 9)
    return merge(m, fx=dict(wind=1.1, leaf=[22, "rgba(206,142,54,.92)"], ray=[0.0, 0.05, 0.16, 1.2, [1, .85, .58]]))


@scene("yaxshi-soz")
def _():
    # yaxshi so'z — ildizi mustahkam, shoxi osmonda bo'lgan daraxt kabi
    m = light("morning", key=0.21, sun=(26, -120, 6.6, "#ffdcab", 0.6))
    meadow(y0=1.2, y1=16, x=8, n=20000, flowers=70)
    T(grid(9, 9, 160, 160, lambda x, y: 1.0 * np.exp(-(x * x + y * y) / 6.5) + (fbm(x * 1.2, y * 1.2, 4, 3) - 0.5) * 0.1, sand("#4f5f2c", "#7a8a45", 0.0, 1.5)), (0, 9, -0.1))
    grass(lambda q: (q.gauss(0, 1.7), 9 + q.gauss(-0.6, 1.5)), 9000, 0.2, leaf("#3f6a22", "#8fae48", 0.5, 0.45), w=0.005, zfn=lambda x, y: math.exp(-(x * x + (y - 9) ** 2) / 6.5) - 0.12)
    tree(5.6, (0, 9, 0.8), 1.1, 12, depth=6, leaves=20, spread=36, fruit=plain("#d9861e", 0.4, sss=0.3), nfruit=60)
    r = random.Random(2)
    bk = plain("#5c4835", 0.95, bump=0.9, bs=24, spec=0.1)
    for i in range(9):
        a = i * 0.7 + 0.2
        tube([(0, 8.95, 1.05), (math.cos(a) * 0.45, 9 + math.sin(a) * 0.45, 0.96), (math.cos(a) * 1.0, 9 + math.sin(a) * 1.0, 0.72), (math.cos(a) * 1.5, 9 + math.sin(a) * 1.5, 0.42)], 0.1, bk, radii=[1.3, 0.9, 0.6, 0.2], res=5)
    camera((0.2, -1.2, 1.3), (0.0, 9, 3.1), 33, (0, 9, 2.4), 10)
    return merge(m, fx=dict(wind=1.0, birds=[0.2, 6, 0.8], ray=[0.05, 0.0, 0.16, 1.1, [1, .88, .62]]))


@scene("yaxshi-soz#1")
def _():
    table("lime", "#ddcdb0")
    arabic("الْكَلِمَةُ الطَّيِّبَةُ صَدَقَةٌ", 0, (0.0, 0.34, 0.16), width=0.66, depth=0.012, bev=0.0012)
    T(bowl(0.085, 0.045, m=metal("#b9853c", 0.28, 0.2, 0.4)), (0.0, 0.04, 0))
    T(coins(20, 0.0125, True, 0.05, 5, stack=2), (0.0, 0.04, 0.022))
    b = blossom_branch()
    T(b, (-0.36, 0.14, 0.02), (0, 0, -16))
    back_wall(0.36, lime("#d6c6a4", 1.4, 0.5))
    noor((0.0, -0.05, 0.9), (0, 0.04, 0.02), 7, 0.1, "#ffe2a8", "noor", 34)
    area((-1.2, -0.2, 1.1), (0, 0.1, 0.05), 0.4, 18, "#ffe3b8")
    world("#b0b9c4", 0.34)
    camera((0.0, -0.64, 0.33), (0, 0.13, 0.07), 46, (0, 0.05, 0.04), 6)
    return dict(fit="bowl", key=0.18, L=dict(noor=PULSE), fx=dict(leaf=[5, "rgba(250,220,224,.95)"], spark=[[0.5, 0.6, 0.2, 14, "255,220,130", PULSE, 0.4]]))


def blossom_branch(L=0.34, seed=3, c="#f7dfe3"):
    r = random.Random(seed)
    bk = plain("#4e3a2a", 0.9, bump=0.8, bs=90)
    o = []
    main = [(L * i / 9, r.gauss(0, 0.006), 0.012 + 0.018 * math.sin(i * 0.5) + 0.006 * i) for i in range(10)]
    o.append(tube(main, 0.0042, bk, radii=[1.2 - 0.09 * i for i in range(10)], res=4))
    fm = plain(c, 0.55, sss=0.45, ssss=0.01)
    ce = plain("#d8a23c", 0.7)
    gm = leaf("#5d8a34", "#a3bf5a")
    for i in range(1, 10):
        for s in (-1, 1):
            p = V(main[i])
            e = p + V((r.uniform(0.01, 0.035), s * r.uniform(0.02, 0.055), r.uniform(0.005, 0.03)))
            o.append(tube([tuple(p), tuple(e)], 0.0016, bk, res=2))
            for _ in range(2):
                q = e + V((r.gauss(0, 0.009), r.gauss(0, 0.009), r.gauss(0.004, 0.005)))
                f = petal_flower(c, "#d8a23c", 5, 0.0125, 0.0098, stem=0.0, cup=0.35, seed=r.randint(0, 99), leaves=False)
                T(f, tuple(q), (r.gauss(0, 35), r.gauss(0, 35), r.uniform(0, 360)))
                o.append(f)
            l = petal(0.009, gm)
            T(l, tuple(e), (r.gauss(0, 30), r.gauss(0, 30), r.uniform(0, 360)), (0.6, 1.4, 1))
            o.append(l)
    return group("branch", o)


@scene("keraksizni-tark")
def _():
    room(3.4, 2.4, 2.6, m=lime("#e6d8bb", 1, 0.5), left=[(1.2, 0.95, 0.7, 1.1, 0.38)])
    box(1.3, 0.6, 0.05, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.008, (-0.1, 1.9, 0.62))
    for x in (-0.65, 0.45):
        box(0.07, 0.5, 0.6, wood("#5c391d", "#a3713f", 1.4, "Z", 0.4), 0.008, (x, 1.9, 0.3))
    T(openbook(texl=TEX + "/quran_l.png", texr=TEX + "/quran_r.png"), (-0.12, 1.83, 0.646), (0, 0, 4), 1.2)
    T(cup(0.04, 0.085, "white", fill="water"), (0.28, 1.95, 0.645))
    T(chest(0.66, 0.42, 0.3, open_=0, fill=False), (1.05, 1.95, 0), (0, 0, -14))
    T(key(0.13), (1.02, 1.8, 0.44), (0, 0, 40))
    T(scroll_roll(), (0.92, 2.0, 0.44), (0, 0, 20))
    sun(30, -80, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.42)
    camera((0.15, -0.6, 1.35), (0.15, 2.1, 0.72), 37, (0, 1.9, 0.65), 6)
    return dict(fit="book cup chest", key=0.19, fx=dict(dust=1.0, ray=[0.0, 0.0, 0.2, 1.3, [1, .85, .6]]))


def scroll_roll(L=0.26, r=0.018, seal=True):
    m = plain("#e6d3a8", 0.8, bump=0.4, bs=90, sss=0.1)
    sp = [(math.cos(a) * r * (0.25 + 0.75 * a / 18.8), math.sin(a) * r * (0.25 + 0.75 * a / 18.8)) for a in np.linspace(0, 18.8, 110)]
    vs = [(x, y, z) for y in (-L / 2, L / 2) for x, z in sp]
    n = len(sp)
    p = mesh("roll", vs, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], m)
    solid(p, 0.0007)
    o = [T(p, (0, 0, r))]
    if seal:
        o.append(tube([(math.cos(a) * (r + 0.0012), 0.0, r + math.sin(a) * (r + 0.0012)) for a in np.linspace(0, 6.283, 30, endpoint=False)], 0.0016, plain("#8a2a22", 0.8), cyclic=True, smooth_pts=False))
        o.append(T(lathe(spline([(0, 0.004), (0.008, 0.004), (0.0125, 0.0015), (0.013, 0)], 5), plain("#8f1f1a", 0.25, coat=0.5, bump=0.4, bs=200), 32, wob=0.06), (0, 0, 2 * r + 0.0005)))
    return group("roll", o)


@scene("keraksizni-tark#1")
def _():
    table("dark")
    T(scroll(0.24, 0.34, TEX + "/letter.png" if False else None), (0.0, 0.02, 0.0), (0, 0, 6))
    T(scroll_roll(0.2), (-0.24, 0.1, 0), (0, 0, 24))
    T(scroll_roll(0.2), (-0.27, 0.05, 0), (0, 0, 40))
    T(inkset(), (0.24, 0.12, 0))
    lens = [T(lathe([(0.0, 0.0), (0.03, 0.001), (0.05, 0.004), (0.05, 0.005), (0.03, 0.008), (0, 0.009)], glass("#f4fffb"), 64), (0, 0, 0)), lathe([(0.049, -0.002), (0.056, -0.002), (0.056, 0.011), (0.049, 0.011)], brass(), 64), tube([(0.055, 0, 0.0045), (0.15, 0, 0.0045)], 0.0062, wood("#4a2613", "#8c5530", 5, "X", 0.4), res=6, smooth_pts=False, radii=[0.8, 1.15])]
    T(group("lens", lens), (0.05, -0.03, 0.035), (0, 8, -34))
    for i, x in enumerate((-0.12, 0.0, 0.12)):
        spot((x * 0.6, -0.15, 0.6), (x, 0.03, 0.0), 6, "#ffdca4", 16, 0.9, 0.03, "e%d" % i)
    T(oil_lamp(power=5, s=1.0), (0.13, 0.26, 0), (0, 0, 250))
    back_wall(0.8, mudplaster())
    night_amb(0.3, 4)
    camera((0.02, -0.46, 0.44), (0, 0.045, 0.0), 46, (0, 0.0, 0.02), 5)
    return dict(fit="lens inkset", key=0.12, T=11, L={"fire": "f", **{"e%d" % i: seq(3, i, 1, 0.12) for i in range(3)}}, fx=dict(dust=0.4))


def path_scene(tod="morning", key=0.21, **k):
    m = light(tod, key=key, **k)
    f = lambda x, y: gz(x, y) * 0.5 + 0.09 * np.clip((np.abs(x + 0.35 * np.sin(y * 0.35)) - 0.85) / 0.5, 0, 1)
    T(grid(16, 18, 420, 460, lambda x, y: f(x, y + 8) + (fbm(x * 5, y * 5, 4, 5) - 0.5) * 0.03, sand("#a57f50", "#d3ae7b", 0.12, 1.5)), (0, 8, 0))
    ground(120, 130, sand("#b08a59", "#d8b584", 0.2, 0.8), fn=lambda x, y: gz(x, y) * 0.5 - 0.14)
    r = random.Random(4)
    gm = leaf("#6d7a35", "#a9a45a", 0.6, 0.3)
    cs = [((1 if i % 2 else -1) * r.uniform(1.4, 3.2), r.uniform(1.6, 10)) for i in range(16)]
    grass(lambda q: (lambda c: (c[0] + q.gauss(0, 0.13), c[1] + q.gauss(0, 0.12)))(q.choice(cs)), 3200, 0.2, gm, w=0.004, zfn=lambda x, y: float(f(np.array([x]), np.array([y]))[0]) - 0.02)
    rocks(130, lambda q: (q.choice([-1, 1]) * q.uniform(0.95, 4), q.uniform(0.6, 11)), 0.015, 0.09, None, 4, lambda x, y: float(f(np.array([x]), np.array([y]))[0]))
    return m


@scene("yoldan-ozor-olish")
def _():
    m = path_scene()
    village(None, 7)
    T(thorn_branch(1.0), (1.05, 2.9, 0.06), (0, 0, 62))
    T(rock_like(0.17, None, (0, 0, 0), 4, stone("#7f7363", "#b7a992", 3), 0.75), (1.35, 2.35, 0.12))
    dm = sand("#8a6640", "#a98254", 0.1, 5)
    T(lathe([(0, 0.004), (0.12, 0.005), (0.19, 0.02), (0.23, 0.0)], dm, 40, wob=0.08), (0.1, 2.5, 0.02), None, (1, 0.8, 1))
    for i in range(7):
        T(lathe([(0, 0.004), (0.03, 0.003), (0.045, 0.012), (0.055, 0.0)], dm, 24), (0.36 + i * 0.1, 2.5 - 0.02 * i, 0.03), (0, 0, 90), (0.8, 1.7, 1))
    P(-2.7, 6.6, 5.4, 4, 3)
    H(3.9, 10, 4.4, 4, 2.8, -14, 5)
    camera((0.0, -0.5, 1.4), (0.1, 5, 0.9), 32, (0.5, 2.7, 0.2), 7)
    return merge(m, fit="thorn", fx=dict(wind=0.9, birds=[0.18, 5, 0.8]))


@scene("yoldan-ozor-olish#1")
def _():
    m = path_scene("asr", sun=(20, -40, 6, "#ffcf8e", 0.7), warm=(-12, "#ffd08a", 1.1, 7, 7), key=0.19)
    T(thorn_branch(1.3, 6), (-1.15, 2.6, 0.08), (0, 0, 104))
    for s in (-1, 1):
        for i in range(5):
            P(s * (2.1 + 0.2 * i), 5.5 + i * 2.6, 5.2 + 0.3 * i, 4, i + 3 + s, 24)
    T(wallpiece(3.4, 3.0, mudplaster(), [(0, 0, 1.5, 2.4, 0.42)], t=0.5), (0.0, 18, 0))
    area((0, 17.0, 1.6), (0, 8, 0.0), 1.4, 420, "#ffe2a4", "noor", sy=2.2)
    camera((0.15, -0.6, 1.35), (0.0, 6, 1.15), 31, (-0.8, 2.7, 0.2), 7)
    return merge(m, fit="thorn", L=dict(noor=PULSE), fx=dict(wind=0.9, ray=[0.5, 0.38, 0.32, 1.5, [1, .86, .56]], spark=[[0.5, 0.62, 0.16, 14, "255,230,160", PULSE, 0.35]]))


@scene("bemor-ziyorati")
def _():
    # jannat mevazori: xurmozor yo'lagi
    m = light("morning", key=0.2, sun=(34, -130, 6.6, "#ffe0b0", 0.6))
    meadow(y0=0.8, y1=14, x=7, n=20000, flowers=60, keep=lambda a, b: abs(a) > 0.7)
    T(grid(1.7, 26, 60, 300, lambda x, y: (fbm(x * 3, y * 3, 4, 3) - 0.5) * 0.05 + 0.05, sand("#a57f50", "#d3ae7b", 0.1, 1.5)), (0, 11, 0))
    for i in range(6):
        for s in (-1, 1):
            P(s * 2.0, 3.6 + i * 2.8, 3.6 + 0.35 * (i % 3), 3, i * 2 + (s > 0), 26)
    for i in range(5):
        for s in (-1, 1):
            tree(1.7, (s * 1.35, 2.6 + i * 2.8, 0), 0.8, i * 3 + s + 5, fruit=plain(["#d9861e", "#a8322a"][i % 2], 0.35, sss=0.3), nfruit=22)
    T(basket(0.24, 0.2), (0.6, 1.9, 0.08))
    for i in range(12):
        a = i * 2.4
        T(apple(*(("#a8322a", "#d96a4a") if i % 2 else ("#7fa82e", "#c9d46a")), r=0.05), (0.6 + math.cos(a) * 0.045 * math.sqrt(i), 1.9 + math.sin(a) * 0.045 * math.sqrt(i), 0.2 + (0.06 if i < 5 else 0)))
    camera((0.0, -0.7, 1.45), (0.0, 7, 1.35), 31, (0.2, 3, 0.8), 7)
    return merge(m, fit="basket", fx=dict(wind=1.0, birds=[0.12, 4, 0.7], ray=[0.35, -0.05, 0.22, 1.1, [1, .9, .66]], spark=[[0.5, 0.7, 0.7, 12, "255,244,200", [0, 1], 0.3]]))


@scene("bemor-ziyorati#1")
def _():
    room(3.4, 2.6, 2.6, m=lime("#e6d8bb", 1, 0.5), left=[(1.5, 0.95, 0.7, 1.1, 0.38)])
    T(bed(1.0, 1.95, c2="#7f9f94"), (-0.15, 1.75, 0.01), (0, 0, 84))
    box(0.42, 0.36, 0.3, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.01, (1.2, 1.95, 0.15))
    T(bowl(0.1, 0.06, "white"), (1.22, 1.95, 0.3))
    T(liquid(0.09, 0.042, "honey"), (1.22, 1.95, 0.3))
    for i in range(7):
        a = math.pi * (0.08 + 0.84 * i / 6)
        x, y = 0.2 - math.cos(a) * 1.25, 1.0 - math.sin(a) * 0.42
        T(oil_lamp(power=5, s=1.15, lit="d%d" % i), (x, y, 0.01), (0, 0, 90))
    sun(28, -78, 5, "#ffd39a", 0.6)
    world("#7f8da3", 0.32)
    camera((0.15, -1.25, 1.35), (0.15, 1.8, 0.42), 33, (0, 1.4, 0.2), 7)
    return dict(fit="bed lamp bowl", key=0.13, T=15, L={"d%d" % i: dict(k=seq(7, i, 1, 0.0), f=0.6) for i in range(6)} | {"d6": dict(k=seq(7, 6, 1, 0.0), f=0.6)}, fx=dict(dust=0.8))


@scene("aksirish-odobi")
def _():
    win_wall(wx=0.0, wz=0.62, ww=0.95, wh=1.15, y=1.0, lat=False)
    m = light("morning", sun=(26, 24, 7, "#ffd9a2", 0.6), key=0.225)
    box(5, 1.5, 0.08, lime("#e2d3b4", 2, 0.4), 0.01, (0, 0.55, 0.42))
    cu = hanging("rido", fabric("#fbf4e4", None, 160, thin=True), 0.62, 1.5, 3, 0.22)
    T(cu, (-0.55, 0.9, 1.9))
    cu2 = hanging("rido", fabric("#fbf4e4", None, 160, thin=True), 0.62, 1.5, 7, 0.16)
    T(cu2, (0.6, 0.9, 1.9))
    arabic("الْحَمْدُ لِلَّهِ", 0, (0.0, 0.5, 0.56), width=0.5, depth=0.03, bev=0.003, m=gold(0.2))
    P(1.0, 17, 5.6, 5, 4)
    P(-2.2, 24, 6.4, 5, 7)
    ground(90, 90, fn=lambda x, y: x * 0 - 0.02)
    area((-1.2, -1.1, 1.9), (0, 0.6, 0.7), 0.7, 52, "#ffdcae")
    camera((0.0, -0.75, 0.95), (0, 0.7, 0.85), 40, (0, 0.5, 0.6), 4.5)
    return merge(m, fx=dict(wind=2.4, dust=1.4, ray=[0.55, 0.0, 0.2, 1.4, [1, .87, .6]]))


@scene("esnash-odobi")
def _():
    niche_wall([(0, 0.55, 0.95, 1.25, 0.38)], 9, 4, lime("#d9c8a4", 1.2, 0.5), y=0.9, back=False)
    wd = wood("#4a2d18", "#7f5733", 1, "Z", 0.55, 0.4)
    for s in (-1, 1):
        d = plank_door(0.46, 1.2, wd, planks=4)
        T(d, (s * 0.46, 1.0, 0.56), (0, 0, 13 if s < 0 else 167))
    T(jug(0.3, "red", spout=False), (-0.23, 0.62, 0.0)) if False else None
    box(5, 1.0, 0.5, lime("#d9c8a4", 1.2, 0.5), 0.02, (0, 0.55, 0.0))
    T(jug(0.26, "red", spout=False), (0.62, 0.5, 0.25))
    T(lid(0.06), (0.62, 0.5, 0.52))
    T(lantern(0.27, power=11), (-0.62, 0.5, 0.25))
    area((0, 1.7, 1.1), (0, 0.9, 1.1), 0.7, 14, "#6f8fd0", "cold", sy=1.0)
    night_amb(0.3, 6)
    camera((0.0, -1.2, 0.95), (0, 0.8, 0.85), 40, (0, 0.7, 0.7), 6)
    return dict(fit="jug lantern lid", key=0.09, T=12, L=dict(fire="f", cold=[0, 1, 0.35, 1, 0.6, 0.0, 0.9, 0, 1, 1]), fx=dict(steam=[[0.5, 0.74, 0.62, 0.8, [0.012, 0.012, 0.02], [0, 1, 0.35, 1, 0.55, 0, 0.92, 0, 1, 1]]], dust=0.4))


@scene("hadya")
def _():
    table("wood")
    T(giftwrap(), (0.0, 0.05, 0), (0, 0, 14))
    T(petal_flower("#f7f3ff", "#d8a628", 9, 0.02, 0.008, 2, 0.4, 0.09), (-0.16, 0.0, 0.012), (60, 0, 70))
    T(plate(0.07, 0.018, "white"), (0.2, 0.06, 0))
    T(dates(8, 0.042, 4, layers=2), (0.2, 0.06, 0.005))
    T(attar(0.08), (-0.17, 0.12, 0))
    back_wall(0.7, lime("#dccba9", 1.4, 0.5))
    gobo_sun(30, -56, 12, "#ffdca6", tgt=(0, 0.05, 0.03), dist=1.1, w=0.42, h=0.55)
    world("#c2cad2", 0.42)
    camera((0.02, -0.5, 0.32), (0.0, 0.05, 0.05), 47, (0, 0.0, 0.06), 4.5)
    return dict(fit="gift plate attar", key=0.2, fx=dict(dust=0.7, spark=[[0.48, 0.45, 0.25, 10, "255,226,170", [0, 1], 0.35]]))


def giftwrap(w=0.17, d=0.13, h=0.075, c="#1f5a43", rib="#d9b25c"):
    """Matoga o'ralgan sovg'a, lenta va gul tugun"""
    m = fabric(c, None, 420, 0.35, 0.8)
    b = box(w, d, h, m, 0.012, (0, 0, h / 2), seg=5)
    rm = fabric(rib, None, 700, 0.25, 1.0, 0.5)
    o = [b, box(0.02, d + 0.003, h + 0.003, rm, 0.012, (0, 0, h / 2), seg=5), box(w + 0.003, 0.02, h + 0.003, rm, 0.012, (0, 0, h / 2), seg=5)]
    for k, (a, s) in enumerate(((20, 1), (160, 1), (-28, 0.0), (208, 0.0))):
        a = math.radians(a)
        dr = V((math.cos(a), math.sin(a), 0))
        nr = V((-dr.y, dr.x, 0))
        n = 24
        vs = []
        for i in range(n + 1):
            t = i / n
            if s:
                q = math.sin(math.pi * t)
                ctr = dr * (0.048 * q * (0.5 + 0.5 * math.sin(math.pi * t))) + V((0, 0, h + 0.004 + 0.034 * math.sin(2 * math.pi * t) * 0.5 + 0.02 * q))
            else:
                ctr = dr * (0.075 * t) + V((0, 0, h + 0.006 + 0.01 * math.sin(t * 5) * (1 - t)))
            wd = 0.0095 * (0.45 + 0.55 * math.sin(math.pi * min(1, t * 1.2 if s else 0.5 + t * 0.4)))
            vs += [tuple(ctr - nr * wd), tuple(ctr + nr * wd)]
        r_ = mesh("rib", vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], rm)
        solid(r_, 0.0008)
        o.append(r_)
    o.append(T(rock_like(0.0085, None, (0, 0, 0), 2, rm, 0.8), (0, 0, h + 0.008)))
    return group("gift", o)


@scene("hadya#1")
def _():
    table("wood")
    T(basket(0.1, 0.07), (-0.19, 0.05, 0))
    for i in range(5):
        a = i * 1.26
        T(apple(*(("#a8322a", "#d96a4a") if i % 2 else ("#7fa82e", "#c9d46a")), r=0.03), (-0.19 + math.cos(a) * 0.042, 0.05 + math.sin(a) * 0.042, 0.036))
    T(giftwrap(0.14, 0.11, 0.065, "#7d2f3a", "#e3c98f"), (0.19, 0.05, 0), (0, 0, -14))
    T(rose("#f0a2ae", 0.02), (0.19, 0.0, 0.085), (50, 20, 0))
    T(cup(0.034, 0.06, "white", fill="milk"), (0.0, 0.1, 0))
    T(plate(0.055, 0.014, "white"), (0.0, -0.02, 0))
    T(dates(5, 0.032, 3, layers=2), (0.0, -0.02, 0.005))
    for i, x in enumerate((-0.19, 0.19)):
        spot((x * 0.7, -0.2, 0.7), (x, 0.05, 0.03), 8.5, "#ffdca4", 20, 0.9, 0.03, "g%d" % i)
    back_wall(0.7, lime("#d6c49c", 1.4, 0.5))
    area((-1.0, 0.2, 1.0), (0, 0, 0), 0.6, 9, "#ffe7c4")
    world("#9aa6b6", 0.34)
    camera((0.0, -0.56, 0.32), (0, 0.055, 0.03), 46, (0, 0.03, 0.05), 5)
    return dict(fit="basket gift", key=0.15, T=10, L=dict(g0=[0, 1, 0.3, 1, 0.5, 0.15, 0.85, 0.15, 1, 1], g1=[0, 0.15, 0.3, 0.15, 0.5, 1, 0.85, 1, 1, 0.15]), fx=dict(dust=0.5))


@scene("qoshni-haqqi")
def _():
    m = light("asr", key=0.2)
    yard()
    T(wallpiece(0.42, 1.25, mudplaster("#b08a5c", "#d6b586"), [], t=5, seed=3, n=30), (0.0, 1.6, 0))
    H(-3.6, 8.0, 5.4, 3.6, 2.9, 4, 1, windows=1)
    H(3.6, 8.2, 5.4, 3.6, 2.7, -4, 4, windows=1)
    T(plate(0.17, 0.03, "white"), (0.0, 1.9, 1.24))
    T(bowl(0.12, 0.075, "red"), (0.0, 1.9, 1.246))
    T(liquid(0.108, 0.052, "soup"), (0.0, 1.9, 1.246))
    T(bread(0.1, 3), (0.0, 2.2, 1.25), (0, 0, 20))
    P(-1.9, 6.4, 4.8, 5, 3)
    P(2.3, 9.8, 5.6, 4, 7)
    T(jug(0.44, "buff"), (-1.0, 3.4, 0))
    T(jug(0.4, "red"), (1.1, 3.8, 0))
    camera((0.0, 0.45, 1.62), (0.0, 6, 1.32), 32, (0, 1.9, 1.3), 5)
    return merge(m, fit="bowl plate", fx=dict(wind=0.9, steam=[[0.5, 0.715, 0.36, 0.3, [0.92, 0.88, 0.82]]]))


@scene("qoshni-haqqi#1")
def _():
    m = light("maghrib", key=0.12)
    yard(grass_=False)
    T(campfire(1.25, power=90, flames=3), (0, 2.2, 0.0))
    st = stone("#6f6458", "#a19482", 3)
    for a in (90, 210, 330):
        T(rock_like(0.13, None, (0, 0, 0), a, st, 1.2), (math.cos(math.radians(a)) * 0.3, 2.2 + math.sin(math.radians(a)) * 0.3, 0.13))
    T(pot(0.27, 0.27, metal("#7a4a2c", 0.42, 0.4, 0.6, "#1a1410")), (0, 2.2, 0.27))
    T(jug(0.4, "red"), (0.78, 2.45, 0.0), (0, 0, 200))
    T(basket(0.2, 0.15), (-0.82, 2.35, 0))
    for i, (x, y) in enumerate(((0.62, 1.86), (0.95, 1.98), (-0.62, 1.82))):
        T(bowl(0.115, 0.07, "buff"), (x, y, 0.004))
        T(liquid(0.1, 0.05, "soup"), (x, y, 0.004))
    H(-3.6, 8.0, 5.0, 3.6, 2.9, 8, 1, windows=1, lit="win")
    H(3.8, 9, 5.0, 3.6, 2.7, -8, 4, windows=2, lit="win")
    P(-0.6, 11, 5.6, 4, 7)
    camera((0.0, -0.5, 1.15), (0.0, 3.4, 0.72), 33, (0, 2.2, 0.45), 5)
    return merge(m, fit="pot jug basket bowl", L=dict(fire="f", win="f"), fx=dict(steam=[[0.5, 0.555, 0.42, 0.4, [0.6, 0.48, 0.4]]], ember=[0.5, 0.7, 14], wind=0.5))


@scene("gazabni-yutish")
def _():
    m = light("maghrib", key=0.1, sun=(3, -84, 1.2, "#ff9c55", 1.2))
    yard(grass_=False)
    dunes(300, 300, 300, 9, 2, (0, 170, -6))
    T(campfire(1.4, power=150, flames=4), (0.0, 2.4, 0.0))
    T(jug(0.5, "red"), (0.78, 2.3, 0.0), (0, 0, 150))
    T(bowl(0.2, 0.12, "buff"), (0.45, 1.75, 0.0))
    T(liquid(0.18, 0.09, "water"), (0.45, 1.75, 0.0))
    camera((0.0, -0.5, 0.95), (0.1, 3, 0.55), 33, (0, 2.3, 0.3), 5)
    return merge(m, fit="campfire jug bowl", T=13, L=dict(fire=dict(k=[0, 1.25, 0.25, 1.25, 0.6, 0.12, 0.88, 0.12, 1, 1.25], f=1)), fx=dict(ember=[0.474, 0.68, 16], water=1, steam=[[0.46, 0.6, 0.5, 0.55, [0.4, 0.38, 0.4], [0, 0, 0.35, 0, 0.55, 1, 0.8, 0.4, 1, 0]]]))


@scene("gazabni-yutish#1")
def _():
    m = light("isha", key=0.06)
    yard(grass_=False)
    # uch pog'ona: tik — o'tirgan — yonboshlagan
    for i, (x, h, s, pw) in enumerate(((-1.15, 0.62, 1.25, 60), (0.0, 0.32, 0.9, 32), (1.15, 0.08, 0.55, 14))):
        box(0.8, 0.8, h, lime("#cbb78f", 2, 0.5), 0.02, (x, 2.6, h / 2))
        b = T(bowl(0.2 * s ** 0.5, 0.12, m=metal("#8a5a30", 0.35, 0.3, 0.5)), (x, 2.6, h))
        for k in range(4):
            q = (1.0, 0.7, 0.62, 0.45)[k]
            tongue((x + (0, -0.075, 0.07, 0.02)[k] * s, 2.6 + (0, 0.03, 0.02, -0.05)[k] * s, h + 0.05), 0.36 * s * q, 0.06 * s * (0.6 + 0.4 * q), i * 5 + k, "f%d" % i)
        point((x, 2.55, h + 0.24 * s), pw, "#ffa050", 0.06, "f%d" % i)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.0, -1.0, 1.15), (0.0, 3, 0.78), 34, (0, 2.6, 0.5), 7)
    return merge(m, fit="bowl", T=12, L={"f%d" % i: dict(k=seq(3, i, 1.15, 0.12, end=True), f=0.8) for i in range(3)}, fx=dict(wind=0.2))


@scene("gaybona-duo")
def _():
    m = light("isha", key=0.05)
    ground()
    dunes(300, 300, 300, 10, 6, (0, 180, -7))
    H(-3.9, 8.5, 4.2, 3.8, 2.7, 14, 1, lit="a", windows=1)
    H(4.6, 14.5, 4.2, 3.8, 2.7, -14, 4, lit="b", windows=2)
    P(-1.4, 9.5, 5.4, 5, 3)
    P(6.6, 13, 6, 4, 8)
    spot((3.6, 11, 13), (3.4, 12.0, 0), 2400, "#e6ecff", 26, 1.0, 0.5, "noor")
    stones(70, -8, 8, 1, 10)
    camera((0.2, -2.0, 1.45), (0.4, 9, 2.6), 28, (0, 9, 1.5), 9)
    return merge(m, T=13, L=dict(a=[0, 0.5, 0.2, 1.1, 0.5, 0.6, 1, 0.5], b=[0, 0.3, 0.45, 0.3, 0.65, 1.2, 0.9, 1, 1, 0.3], noor=[0, 0, 0.4, 0, 0.62, 1, 0.88, 0.8, 1, 0]), fx=dict(wind=0.4, ray=[0.74, -0.2, 0.3, 0.9, [.8, .88, 1], "noor"], spark=[[0.248, 0.6, 0.05, 12, "255,220,150", [0, 1, 0.35, 1, 0.5, 0, 0.95, 0, 1, 1], 0.5], [0.735, 0.605, 0.05, 12, "255,220,150", [0, 0, 0.5, 0, 0.65, 1, 0.9, 1, 1, 0], 0.5]]))


@scene("rahmat-aytish")
def _():
    m = light("morning", key=0.2)
    yard()
    T(wallpiece(8, 2.8, mudplaster("#b89164", "#dcbf94"), [(-0.35, 0.14, 0.95, 1.95, 0.3)], n=50), (0, 2.9, 0))
    T(plank_door(0.93, 1.92), (-0.81, 3.08, 0.14))
    box(1.7, 0.6, 0.15, stone("#8d8070", "#c4b7a1", 1.2), 0.02, (-0.2, 2.62, 0.06))
    T(basket(0.24, 0.18), (0.12, 2.5, 0.14))
    for i in range(11):
        a = i * 2.4
        T(apple(*(("#a8322a", "#d96a4a") if i % 3 else ("#d9a63c", "#f0cf7a")), r=0.05), (0.12 + math.cos(a) * 0.05 * math.sqrt(i), 2.5 + math.sin(a) * 0.05 * math.sqrt(i), 0.25 + (0.06 if i < 4 else 0)))
    T(rose("#f0a2ae", 0.045), (0.0, 2.28, 0.3), (50, -10, 0), 1.1)
    T(bread(0.13, 4), (-0.42, 2.45, 0.15), (0, 0, 20))
    T(jug(0.36, "red"), (0.66, 2.6, 0.0))
    bush(0.4, (1.6, 2.4, 0.2), 4)
    camera((0.05, 0.2, 1.0), (0.05, 2.7, 0.62), 38, (0.1, 2.5, 0.3), 5)
    return merge(m, fit="basket jug bread rose", fx=dict(wind=0.8, cloud=None, dust=0.5))


@scene("rahmat-aytish#1")
def _():
    table("dark")
    T(cloth_drape(0.9, 0.46, fabric("#24503f", None, 210), 0.005, 4), (0, 0.05, 0))
    arabic("جَزَاكَ اللهُ خَيْرًا", 0, (0.0, 0.3, 0.16), width=0.62, depth=0.03, bev=0.003, m=gold(0.2))
    for i, (x, h) in enumerate(((-0.24, 0.02), (0.0, 0.05), (0.24, 0.02))):
        box(0.17, 0.12, h, lime("#efe4cc", 4, 0.3), 0.004, (x, 0.04, h / 2 + 0.005))
    T(rose("#d9566f", 0.024), (-0.24, 0.04, 0.06), (26, 0, 0))
    T(rose("#f6d9cf", 0.028), (0.0, 0.04, 0.095), (24, 0, 0))
    T(rose("#f0a2ae", 0.024), (0.24, 0.04, 0.06), (26, 0, 0))
    back_wall(0.55, lime("#c9b68e", 1.4, 0.5))
    noor((0.1, -0.2, 0.9), (0, 0.25, 0.12), 14, 0.2, "#ffe2a8", "noor", 60)
    area((-1.1, -0.2, 1.1), (0, 0.1, 0.1), 0.4, 14, "#ffe3b8")
    world("#8d9bb0", 0.32)
    camera((0.0, -0.66, 0.33), (0, 0.12, 0.09), 46, (0, 0.15, 0.1), 7)
    return dict(fit="rose", key=0.16, L=dict(noor=PULSE), fx=dict(dust=0.6, leaf=[4, "rgba(226,120,140,.9)"], spark=[[0.5, 0.6, 0.5, 16, "255,224,150", PULSE, 0.45]]))


@scene("kattaga-hurmat")
def _():
    room(3.6, 2.8, 2.6, m=lime("#ead8b6", 1, 0.5), right=[(1.4, 0.95, 0.7, 1.1, 0.38)])
    T(mat_rug("rug1", 2.2, 1.6, 0.006), (0.0, 1.7, 0.005))
    T(pillow(0.85, 0.7, 0.2, fabric("#7c3527")), (-0.35, 2.0, 0.012), (0, 0, 4))
    T(pillow(0.7, 0.4, 0.2, fabric("#c39b4f")), (-0.35, 2.45, 0.2), (52, 0, 2))
    T(turban(None, 0.12), (-0.38, 1.95, 0.2))
    T(staff(1.3), (0.28, 2.62, 0.0), (0, 5, 60))
    T(sandal(), (0.55, 1.3, 0.01), (0, 0, 184), 1.2)
    T(sandal(right=False), (0.7, 1.31, 0.01), (0, 0, 178), 1.2)
    T(sandal(), (0.93, 1.32, 0.01), (0, 0, 182), 0.66)
    T(sandal(right=False), (1.02, 1.33, 0.01), (0, 0, 177), 0.66)
    T(cup(0.045, 0.09, "white", fill="milk"), (0.2, 1.95, 0.01))
    sun(30, 82, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.42)
    camera((0.1, -0.75, 1.2), (0.05, 2.1, 0.45), 36, (0, 1.8, 0.2), 6)
    return dict(fit="pillow turban staff sandal cup", key=0.19, fx=dict(dust=1.0, ray=[1.0, 0.02, 0.2, 1.3, [1, .85, .6]]))


@scene("majlis-kafforati")
def _():
    room(4.4, 3.4, 2.7, m=lime("#d9c8a4", 1, 0.5), back=[(0.0, 0.95, 0.8, 1.15, 0.38)])
    window(0.0, 0.95, 3.4, 0.8, 1.15)
    T(mat_rug("rug2", 2.9, 2.1, 0.006), (0.0, 1.7, 0.005))
    for i in range(8):
        a = i * math.pi / 4 + 0.39
        T(pillow(0.52, 0.44, 0.13, fabric(["#7c3527", "#2f6650", "#c39b4f", "#e4d3ae"][i % 4])), (math.cos(a) * 1.2, 1.7 + math.sin(a) * 0.86, 0.01), (0, 0, math.degrees(a) + 90))
        if i % 2:
            T(cup(0.04, 0.05, "white"), (math.cos(a) * 0.7, 1.7 + math.sin(a) * 0.5, 0.012))
    T(lantern(0.36, power=26), (0, 1.7, 0.012))
    spot((0, 1.6, 2.5), (0, 1.7, 0), 90, "#ffe3b0", 60, 1.0, 0.2, "noor")
    starsky(0.5)
    camera((0.0, -1.1, 1.75), (0, 1.9, 0.35), 30, (0, 1.5, 0.2), 8)
    return dict(fit="pillow lantern", key=0.09, L=dict(fire="f", noor=[0, 0, 0.45, 0, 0.65, 1, 0.9, 1, 1, 0]), T=13, fx=dict(stars=1, hor=0.95, dust=0.6, spark=[[0.5, 0.6, 0.6, 18, "255,226,150", [0, 0, 0.5, 0, 0.7, 1, 0.9, 1, 1, 0], 0.5]]))


@scene("shivirlashmaslik")
def _():
    table("wood")
    T(cloth_drape(0.7, 0.4, fabric("#efe4cb", None, 210), 0.005, 4), (0, 0.04, 0))
    for i, (x, y) in enumerate(((-0.17, 0.02), (-0.075, 0.055), (0.2, 0.03))):
        T(cup(0.034, 0.055, "red" if i < 2 else "buff", fill="milk"), (x, y, 0.008))
    T(jug(0.2, "red"), (0.02, 0.2, 0.008), (0, 0, 30))
    spot((-0.12, -0.2, 0.65), (-0.12, 0.035, 0.02), 6, "#ffdca4", 17, 0.9, 0.03, "a")
    spot((0.2, -0.2, 0.65), (0.2, 0.03, 0.02), 6, "#ffdca4", 13, 0.9, 0.03, "b")
    spot((0.02, -0.1, 0.8), (0.02, 0.04, 0.02), 13, "#ffdca4", 33, 0.9, 0.04, "c")
    back_wall(0.8, mudplaster())
    area((-1.0, 0.2, 1.0), (0, 0, 0), 0.6, 4.5, "#ffe7c4")
    world("#6f81a3", 0.3)
    camera((0.0, -0.52, 0.33), (0.02, 0.05, 0.035), 46, (0, 0.03, 0.04), 5)
    return dict(fit="cup jug", key=0.12, T=12, L=dict(a=[0, 0, 0.12, 1, 0.4, 1, 0.52, 0, 1, 0], b=[0, 0.0, 0.3, 0.05, 1, 0.0], c=[0, 0, 0.45, 0, 0.62, 1, 0.92, 1, 1, 0]), fx=dict(dust=0.4))


@scene("oilaga-yaxshilik")
def _():
    room(4.0, 3.2, 2.6, m=lime("#ead8b6", 1, 0.5), back=[(-1.0, 0.95, 0.7, 1.05, 0.38), (1.05, 0.9, 0.5, 0.75, 0.4)])
    niche_fill(1.05, 0.9, 3.2, 0.5, 0.75)
    window(-1.0, 0.95, 3.2, 0.7, 1.05)
    T(mat_rug("rug1", 2.4, 1.7, 0.006), (0.0, 1.8, 0.005))
    T(cloth_drape(1.0, 0.7, fabric("#f1e6cf", None, 160), 0.005, 4), (0.0, 1.65, 0.016))
    T(plate(0.17, 0.03, "red"), (0.0, 1.65, 0.022))
    T(ricemeat_(), (0.0, 1.65, 0.03))
    for i, (x, y, k) in enumerate(((-0.36, 1.62, 1.0), (0.36, 1.64, 1.0), (0.1, 1.38, 0.7))):
        T(cup(0.042 * k, 0.085 * k, "buff", fill="milk"), (x, y, 0.022))
    for i, (x, y, k) in enumerate(((-0.95, 1.75, 1), (0.95, 1.75, 1), (0.0, 2.45, 0.7))):
        T(pillow(0.62 * k, 0.5 * k, 0.15, fabric(["#7c3527", "#2f6650", "#c39b4f"][i])), (x, y, 0.012), (0, 0, 90 if i < 2 else 0))
    T(vase_flowers_(), (1.05, 3.34, 0.9), None, 0.85)
    T(lantern(0.36, power=30), (-0.0, 2.95, 0.0)) if False else T(mosque_lamp("fire", 0.9, 26), (0.0, 1.8, 1.42))
    T(wood_blocks(), (-0.62, 1.08, 0.012), None, 1.5)
    sun(18, -20, 5, "#ffbf80", 0.8)
    world("#5f79aa", 0.35)
    camera((0.05, -0.95, 1.3), (0.0, 2.1, 0.55), 31, (0, 1.6, 0.1), 7)
    return dict(fit="plate cup pillow vase toys", key=0.15, L=dict(fire="f"), fx=dict(steam=[[0.5, 0.655, 0.24, 0.18, [0.8, 0.76, 0.7]]], dust=0.7))


def ricemeat_():
    from sc_c import ricemeat
    return ricemeat(0.11)


def vase_flowers_():
    from sc_d import vase_flowers
    return vase_flowers()


@scene("oilaga-nafaqa")
def _():
    m = light("asr", key=0.19)
    room(3.4, 2.4, 2.6, m=lime("#e6d8bb", 1, 0.5), left=[(1.2, 0.95, 0.7, 1.1, 0.38)])
    box(1.5, 0.62, 0.05, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.008, (0.0, 1.9, 0.62))
    for x in (-0.66, 0.66):
        box(0.07, 0.52, 0.6, wood("#5c391d", "#a3713f", 1.4, "Z", 0.4), 0.008, (x, 1.9, 0.3))
    T(basket(0.19, 0.16), (-0.3, 1.92, 0.645))
    for i in range(4):
        T(bread(0.1, i + 1), (-0.36 + i * 0.045, 1.92 + 0.02 * i, 0.77 + 0.012 * i), (58, 0, 20 + 12 * i))
    T(jug(0.27, "white"), (0.08, 1.98, 0.645))
    for i in range(5):
        T(apple(*(("#a8322a", "#d96a4a") if i % 2 else ("#7fa82e", "#c9d46a")), r=0.036), (0.3 + (i % 3) * 0.072, 1.88 + (i // 3) * 0.066, 0.645))
    T(pouch(0.042), (0.0, 1.76, 0.645))
    T(coins(7, 0.0135, True, 0.05, 4), (0.12, 1.74, 0.645))
    T(folded(0.26, 0.18, 3, fabric("#8fb7a2"), 0.02), (0.56, 1.98, 0.645))
    sun(30, -80, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.4)
    camera((0.05, -0.15, 1.2), (0.05, 2.0, 0.76), 40, (0, 1.88, 0.7), 5)
    return dict(fit="basket jug apple pouch folded", key=0.19, fx=dict(dust=1.0, ray=[0.0, 0.0, 0.2, 1.3, [1, .85, .6]]))


@scene("oilaga-nafaqa#1")
def _():
    table("wood")
    T(plate(0.085, 0.02, "white"), (0.0, 0.03, 0))
    T(date_mesh(1), (0.0, 0.03, 0.0165), (90, 0, 32), 1.3)
    noor((0.05, -0.08, 0.8), (0, 0.03, 0.01), 2.2, 0.06, "#ffd48a", "noor", 24)
    T(cup(0.034, 0.055, "buff", fill="milk"), (-0.16, 0.1, 0))
    T(cup(0.034, 0.055, "buff", fill="milk"), (0.17, 0.11, 0))
    T(petal_flower("#f7f3ff", "#d8a628", 9, 0.018, 0.007, 2, 0.4, 0.08), (0.13, -0.03, 0.01), (62, 0, -50))
    back_wall(0.7, lime("#dac9a5", 1.4, 0.5))
    gobo_sun(30, -56, 8, "#ffdca6", tgt=(0, 0.04, 0.0), dist=1.1)
    world("#b6bfc9", 0.36)
    camera((0.0, -0.38, 0.25), (0, 0.04, 0.02), 48, (0, 0.03, 0.02), 3.5)
    return dict(fit="plate cup", key=0.18, L=dict(noor=PULSE), fx=dict(dust=0.5, spark=[[0.5, 0.58, 0.12, 14, "255,226,150", PULSE, 0.4]]))


@scene("bolalarga-mehr")
def _():
    room(3.4, 2.6, 2.6, m=lime("#efe0c2", 1, 0.5), left=[(1.4, 0.95, 0.75, 1.1, 0.38)])
    T(mat_rug("rug2", 1.9, 1.35, 0.006), (0.05, 1.6, 0.005))
    T(cradle(), (-0.1, 1.75, 0.012), (0, 0, 66))
    T(wood_blocks(), (0.62, 1.3, 0.012), None, 1.35)
    T(hanging("shirt", fabric("#cfe0d3", None, 150), 0.34, 0.42, 3, 0.03), (0.95, 2.55, 1.28))
    tube([(0.7, 2.58, 1.3), (1.2, 2.58, 1.3)], 0.012, wood(), smooth_pts=False)
    sun(28, -80, 13, "#ffdca6", 0.6)
    world("#a4adba", 0.45)
    camera((0.1, -0.55, 1.15), (0.1, 1.9, 0.48), 37, (0, 1.6, 0.35), 5)
    return dict(fit="cradle toys garment", key=0.2, fx=dict(dust=1.0, wind=0.4, ray=[0.0, 0.0, 0.2, 1.3, [1, .85, .6]]))


@scene("bolalarga-salom")
def _():
    m = light("morning", key=0.21)
    yard()
    T(wallpiece(9, 2.7, mudplaster("#b89164", "#dcbf94"), [(1.3, 0.1, 0.95, 1.9, 0.3)], n=50), (0, 4.2, 0))
    T(plank_door(0.93, 1.87, plain("#2f6650", 0.7, bump=0.4, bs=30)), (0.84, 4.36, 0.1))
    box(1.5, 0.6, 0.12, stone("#8d8070", "#c4b7a1", 1.2), 0.02, (1.3, 3.95, 0.05))
    for i in range(4):
        k = 0.62 + 0.06 * i
        x = -0.95 + i * 0.42
        T(sandal(), (x + 0.055, 2.75 + 0.03 * (i % 2), 0.0), (0, 0, 180 + 4 * (i - 1)), k)
        T(sandal(right=False), (x - 0.055, 2.76, 0.0), (0, 0, 180 - 3), k)
    T(wood_blocks(), (0.35, 1.95, 0.0), None, 1.9)
    T(hoop(), (-0.55, 3.98, 0.42), (76, 0, 8))
    P(-3.0, 3.4, 4.6, 5, 3)
    camera((0.0, -0.1, 1.15), (0.0, 3.2, 0.62), 35, (0, 2.5, 0.2), 6)
    return merge(m, fit="sandal toys", fx=dict(wind=0.9, cloud=None, dust=0.5))


def hoop(R0=0.42):
    return tube([(math.cos(a) * R0, math.sin(a) * R0, 0) for a in np.linspace(0, 6.283, 60, endpoint=False)], 0.013, wood("#7a4f2b", "#b98450", 2, "X", 0.5), cyclic=True, smooth_pts=False, res=6)


@scene("ota-onaga-yaxshilik")
def _():
    room(3.6, 2.8, 2.6, m=lime("#ead8b6", 1, 0.5), back=[(0.95, 0.95, 0.65, 1.0, 0.38)])
    window(0.95, 0.95, 2.8, 0.65, 1.0)
    T(mat_rug("rug1", 2.2, 1.6, 0.006), (0.0, 1.6, 0.005))
    for i, (x, c) in enumerate(((-0.62, "#7c3527"), (0.18, "#2f6650"))):
        T(pillow(0.68, 0.6, 0.18, fabric(c)), (x, 1.95, 0.012), (0, 0, 2))
        T(pillow(0.62, 0.36, 0.18, fabric("#e4d3ae")), (x, 2.42, 0.2), (56, 0, 0))
    T(folded(0.4, 0.3, 3, fabric("#d8d3bd", None, 90), 0.032), (0.18, 1.88, 0.185), (0, 0, 8))
    T(staff(1.25), (-1.18, 2.6, 0.0), (0, 8, 40))
    box(0.52, 0.32, 0.16, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.01, (-0.2, 1.4, 0.09))
    T(cup(0.036, 0.055, "white", fill="milk"), (-0.3, 1.38, 0.17))
    T(cup(0.036, 0.055, "white", fill="milk"), (-0.1, 1.4, 0.17))
    T(plate(0.06, 0.016, "red"), (-0.2, 1.48, 0.17))
    T(dates(5, 0.034, 3, layers=2), (-0.2, 1.48, 0.175))
    sun(22, 26, 9, "#ffc98a", 0.7)
    world("#9aa6b6", 0.4)
    camera((0.0, -0.75, 1.15), (0.0, 2.0, 0.5), 35, (0, 1.7, 0.2), 6)
    return dict(fit="pillow staff cup", key=0.18, fx=dict(dust=1.0, steam=[[0.371, 0.768, 0.2, 0.13, [0.9, 0.86, 0.8]], [0.456, 0.768, 0.2, 0.13, [0.9, 0.86, 0.8]]], ray=[0.85, 0.1, 0.16, 1.4, [1, .82, .55]]))


def cloth_heap_():
    from sc_d import cloth_heap
    return cloth_heap(0.24, fabric("#c9d8c9", "#2f6650", 30))


@scene("ota-onaga-yaxshilik#1")
def _():
    niche_wall([(-1.2, 0.45, 0.62, 1.0, 0.4), (-0.4, 0.45, 0.62, 1.0, 0.4), (0.4, 0.45, 0.62, 1.0, 0.4), (1.2, 0.45, 0.62, 1.0, 0.4)], 9, 4, lime("#dccba6", 1.2, 0.5), y=0.8)
    for i, x in enumerate((1.2, 0.4, -0.4, -1.2)):
        T(lantern(0.3, power=11, lit="l%d" % i), (x, 0.95, 0.45))
        arabic("أُمُّكَ" if i < 3 else "أَبُوكَ", 0, (x, 0.775, 0.22), width=0.3, depth=0.012, bev=0.0012)
    box(12, 6, 0.1, lime("#cbb78f", 1.2, 0.5), 0, (0, -2.2, 0.0))
    area((-1.8, -1.0, 2.2), (0, 0.8, 0.8), 1.0, 18, "#b4c8ee")
    world("#54688f", 0.3)
    camera((0.0, -1.9, 1.0), (0, 0.8, 0.82), 38, (0, 0.8, 0.7), 8)
    return dict(fit="lantern", key=0.11, T=14, L={"l%d" % i: dict(k=seq(4, i, 1, 0.0), f=0.6) for i in range(4)}, fx=dict(dust=0.4))


@scene("silai-rahm")
def _():
    # uzilgan arqonni qayta bog'lagan mustahkam tugun
    table("wood")
    T(cloth_drape(0.7, 0.42, fabric("#efe4cb", None, 210), 0.006, 4), (0, 0.05, 0))
    m = rope_mat()
    T(rope_knot(m, 0.052), (0.0, 0.045, 0.026), None, 0.36)
    for s in (-1, 1):
        p = [(s * 0.214, 0.045 + (0.0043 if s < 0 else -0.0043), 0.026), (s * 0.3, 0.05, 0.024), (s * 0.42, 0.1, 0.022), (s * 0.6, 0.13, 0.02), (s * 0.8, 0.1, 0.02)]
        tube(p, 0.0187, m, res=8)
    T(petal_flower("#f7f3ff", "#d8a628", 9, 0.02, 0.008, 2, 0.4, 0.09), (-0.14, 0.15, 0.02), (60, 0, 60))
    T(jug(0.2, "red"), (0.27, 0.26, 0.006))
    back_wall(0.8, lime("#dccba9", 1.4, 0.5))
    gobo_sun(26, -56, 12, "#ffdca6", tgt=(0, 0.05, 0.03), dist=1.1, w=0.46, h=0.6, g="sun")
    world("#c2cad2", 0.4)
    camera((0.0, -0.5, 0.33), (0, 0.06, 0.03), 47, (0, 0.03, 0.04), 4.5)
    return dict(fit="knot jug", key=0.19, L=dict(sun=[0, 0.5, 0.45, 1.1, 1, 0.5]), fx=dict(dust=0.9))


# ── savdo va mehnat ──────────────────────────────────────────────
@scene("qol-mehnati")
def _():
    room(3.6, 2.6, 2.6, m=mudplaster("#8a6846", "#b58f64"), left=[(1.2, 1.1, 0.6, 0.85, 0.3)], floor="clay")
    T(anvil(1.35), (0.05, 1.55, 0))
    gl = box(0.3, 0.03, 0.018, emit("#ff6a22", 9), 0.004, (0.0, 1.55, 0.378), (0, 0, 8))
    setlg(gl, "fire")
    point((0.0, 1.45, 0.48), 5, "#ff8a3c", 0.05, "fire")
    T(hammer(), (0.17, 1.55, 0.38), (0, 0, 40))
    box(0.8, 0.5, 0.5, stone("#5f564b", "#8f8270", 1.6), 0.03, (-0.95, 2.1, 0.25))
    T(campfire(0.62, power=46, flames=3), (-0.95, 2.05, 0.5))
    ch = metal("#8d8a86", 0.3, 0.1, 0.3, "#3a3835")
    r = random.Random(3)
    ring = tube([(math.cos(a) * 0.011, math.sin(a) * 0.011, 0) for a in np.linspace(0, 6.283, 14, endpoint=False)], 0.0021, ch, cyclic=True, smooth_pts=False, res=3)
    q = []
    for j in range(24):
        for i in range(26):
            x, z = 0.52 + (i + 0.5 * (j % 2)) * 0.0185, 1.42 - j * 0.0165
            q.append(dup(ring, (x, 2.33 + 0.018 * math.sin(i * 0.9) * (j / 24), z), (62 if j % 2 else 118, 0, 0)))
    group("mail", q)
    bpy.data.objects.remove(ring)
    tube([(0.45, 2.33, 1.43), (1.1, 2.33, 1.43)], 0.012, wood(), smooth_pts=False)
    T(basket(0.17, 0.13), (0.85, 1.75, 0))
    T(bread(0.1, 2), (0.85, 1.75, 0.11))
    sun(32, -80, 8, "#ffdca6", 0.6)
    world("#5f6f88", 0.32)
    camera((0.05, -0.45, 1.0), (0.05, 1.9, 0.62), 37, (0.05, 1.55, 0.4), 5)
    return dict(fit="anvil mail basket", key=0.13, L=dict(fire="f"), fx=dict(ember=[0.163, 0.49, 16], dust=0.8, ray=[0.0, 0.02, 0.16, 1.4, [1, .82, .55]]))


@scene("savdoda-halollik")
def _():
    m = light("morning", key=0.19)
    yard()
    T(wallpiece(8, 2.8, mudplaster("#b89164", "#dcbf94"), [], n=50), (0, 3.6, 0))
    box(1.7, 0.7, 0.06, wood("#5c391d", "#a3713f", 1.4, "X", 0.5), 0.01, (0, 2.2, 0.62))
    for x in (-0.75, 0.75):
        box(0.09, 0.6, 0.6, wood("#5c391d", "#a3713f", 1.4, "Z", 0.5), 0.01, (x, 2.2, 0.3))
    T(scales(0, 1.35), (0.0, 2.2, 0.65))
    for i, (x, c) in enumerate(((-0.62, "#c9a35f"), (0.62, "#8a4a26"))):
        T(bowl(0.13, 0.09, "red"), (x, 2.15, 0.65))
        T(heap(0.115, 0.06, c, i + 1, 900), (x, 2.15, 0.715))
    for i, c in enumerate(("#d9b36a", "#b5763a", "#e4d6b0")):
        T(sack(0.62, 0.25, c=c, seed=i), (-1.25 + (i if i < 1 else i + 0.6) * 0.62 + (0.2 if i else 0), 2.95 - 0.1 * (i % 2), 0))
    aw = hanging("rido", striped2("#7c3527", "#efe0bf"), 3.0, 1.1, 3, 0.02)
    T(aw, (0, 3.4, 2.5), (-62, 0, 0))
    camera((0.0, -0.35, 1.3), (0, 2.6, 0.88), 34, (0, 2.2, 0.85), 6)
    return merge(m, fit="scales sack bowl", fx=dict(cloud=None, dust=0.7, wind=0.3))


def striped2(a, b, k=9.0):
    from sc_d import striped
    return striped(a, b, k)


@scene("savdoda-halollik#1")
def _():
    table("mat", sz=5)
    T(cloth_drape(1.0, 0.7, fabric("#d9c49a", None, 90, 0.8), 0.006, 4), (0, 0.1, 0.002))
    T(heap(0.27, 0.15, "#dfa043", 3, 6500, 0.0075, hole=(0.06, -0.09, 0.055, 0.07), c2="#5a4322"), (0.0, 0.1, 0.012))
    T(lathe(shell(spline([(0, 0), (0.05, 0), (0.06, 0.02), (0.062, 0.06)], 6), 0.004), wood("#5c391d", "#a3713f", 4, "Z", 0.5), 48, "cup"), (0.28, -0.08, 0.012), (0, 0, 0))
    spot((0.05, -0.35, 0.8), (0.06, 0.0, 0.1), 13, "#ffe2ac", 14, 0.8, 0.03, "noor")
    back_wall(1.0, mudplaster())
    gobo_sun(34, -52, 9, "#ffdca6", tgt=(0, 0.1, 0.05), dist=1.3, w=0.6, h=0.7)
    world("#b6bfc9", 0.36)
    camera((0.03, -0.7, 0.5), (0.02, 0.08, 0.06), 45, (0.05, 0.0, 0.08), 5)
    return dict(fit="heap cup", key=0.18, L=dict(noor=[0, 0.1, 0.4, 0.1, 0.6, 1, 0.9, 1, 1, 0.1]), T=10, fx=dict(dust=0.8))


@scene("savdoda-yumshoqlik")
def _():
    table("wood")
    cs = ["#7c3527", "#2f6650", "#c39b4f", "#2f4a78", "#efe4cb"]
    for i, c in enumerate(cs):
        T(folded(0.26, 0.19, 1, fabric(c, None, 300, 0.35, 0.7), 0.026, i), (-0.17, 0.12, i * 0.026), (0, 0, (i % 3 - 1) * 3))
    T(cloth_drape(0.3, 0.36, fabric("#efe4cb", "#c39b4f", 40), 0.01, 7), (0.13, 0.08, 0), (0, 0, -12))
    T(coins(8, 0.013, True, 0.032, 2, stack=4), (0.12, 0.02, 0.012))
    T(coins(5, 0.013, True, 0.024, 3, stack=2), (0.24, 0.0, 0.006))
    T(pouch(0.045), (0.02, -0.055, 0))
    T(rose("#f0a2ae", 0.02), (0.25, 0.13, 0.03), (36, 20, 0))
    back_wall(0.8, mudplaster())
    gobo_sun(32, -54, 12, "#ffdca6", tgt=(0.02, 0.05, 0.03), dist=1.1, w=0.42, h=0.55)
    world("#c2cad2", 0.42)
    camera((0.02, -0.54, 0.38), (0.01, 0.05, 0.04), 46, (0.02, 0.0, 0.04), 5)
    return dict(fit="folded coins pouch rose", key=0.19, fx=dict(dust=0.7))


@scene("ishchi-haqqi")
def _():
    m = light("asr", key=0.21)
    yard()
    T(wallpiece(5, 1.15, mudplaster("#b08a5c", "#d6b586"), [], n=40), (-1.4, 3.4, 0))
    mb = mudplaster("#a67c52", "#cfa97a", True, 3)
    r = random.Random(2)
    for j in range(4):
        for i in range(5 - j):
            T(rough_box(0.36, 0.2, 0.14, mb, amp=0.01, seed=i + j * 7, n=8, cr=0.02, taper=0), (0.75 + i * 0.38 + j * 0.19, 3.1, j * 0.142), (0, 0, r.uniform(-4, 4)))
    T(spade(1.15), (0.42, 3.05, 0.0), (-14, 9, 0))
    box(0.62, 0.42, 0.3, stone("#8d8070", "#c4b7a1", 1.6), 0.03, (-0.32, 2.35, 0.13))
    T(cloth_drape(0.44, 0.3, fabric("#efe4cb", None, 170), 0.006, 5), (-0.32, 2.33, 0.285))
    T(coins(12, 0.02, True, 0.06, 4, stack=5), (-0.36, 2.3, 0.295))
    T(cup(0.05, 0.1, "buff", fill="water"), (-0.12, 2.4, 0.29))
    T(waterskin(), (-1.0, 2.5, 0), (0, 0, 20))
    camera((0.0, 0.2, 1.1), (0.05, 3, 0.52), 37, (-0.3, 2.3, 0.3), 5)
    return merge(m, fit="spade coins cup waterskin", fx=dict(wind=0.6, water=0.6, cloud=None, dust=0.6))


# ── ilm ──────────────────────────────────────────────────────────
@scene("ilm-yoli")
def _():
    m = path_scene("morning", 0.2, sun=(16, 14, 6, "#ffd293", 0.8), warm=(6, "#ffd59a", 1.2, 7, 6))
    # kitoblardan zinapoya va nurli eshik
    cs = ["/cover1.png", "/cover2.png", "/cover3.png"]
    for i in range(6):
        for j in range(i + 1):
            T(book(0.62, 0.42, 0.095, tex=None, c=["#5a2414", "#1f5a43", "#2c3f63", "#6b4a1c"][(i + j) % 4]), (0.02 * ((i * 3 + j) % 3 - 1), 3.2 + i * 0.44, j * 0.096 + 0.02), (0, 0, 90 + (i * 7 + j * 5) % 7 - 3)) if False else None
    for i in range(6):
        h = 0.1 * (i + 1)
        for j in range(i + 1):
            c = ["#5a2414", "#1f5a43", "#2c3f63", "#6b4a1c"][(i + 2 * j) % 4]
            T(book(0.5, 1.05, 0.1, c), (0.0 + 0.012 * ((i * 3 + j * 2) % 5 - 2), 3.0 + i * 0.44, j * 0.1 + 0.03), (0, 0, 90 + ((i * 7 + j * 5) % 5 - 2) * 0.8))
    T(wallpiece(2.6, 3.4, lime("#e6d8bb", 1.4, 0.4), [(0, 0.6, 1.1, 2.3, 0.42)], t=0.5), (0, 6.0, 0))
    T(arch_frame(1.16, 2.34, 0.08, 0.06, plain("#caa052", 0.35, 0.75, bump=0.3, bs=80), 0.42), (0, 5.97, 0.6))
    area((0, 6.9, 1.9), (0, 3, 0.2), 1.0, 210, "#ffdc98", "noor", sy=2.0)
    area((0, 5.2, 2.6), (0, 6.0, 1.7), 0.8, 9, "#ffd89a", "noor")
    P(-2.8, 7.4, 5.4, 4, 3)
    P(2.9, 8.6, 6, 4, 6)
    camera((0.2, -0.6, 1.4), (0.0, 5, 1.35), 33, (0, 4, 0.9), 8)
    return merge(m, fit="book", L=dict(noor=PULSE), fx=dict(wind=0.8, ray=[0.5, 0.35, 0.3, 1.5, [1, .86, .56], "noor"], spark=[[0.5, 0.6, 0.12, 14, "255,230,160", PULSE, 0.4]]))


@scene("ilm-duosi")
def _():
    table("wood")
    T(openbook(texl=TEX + "/quran_l.png", texr=TEX + "/quran_r.png"), (0.0, 0.0, 0.0), (0, 0, 5), 1.05)
    T(book(tex=TEX + "/cover1.png"), (-0.3, 0.17, 0), (0, 0, 12))
    T(book(tex=TEX + "/cover2.png"), (-0.295, 0.17, 0.036), (0, 0, 4))
    T(inkset(), (0.24, 0.06, 0))
    T(lantern(0.25, power=8), (0.27, 0.24, 0))
    arabic("رَبِّ زِدْنِي عِلْمًا", 0, (0.0, 0.42, 0.25), width=0.52, depth=0.012, bev=0.0012)
    back_wall(0.45, lime("#c9b68e", 1.4, 0.5))
    noor((-0.05, -0.1, 0.95), (0, 0.3, 0.15), 11, 0.2, "#ffe2a8", "noor", 60)
    area((-1.1, -0.3, 1.1), (0, 0.1, 0.05), 0.4, 9, "#ffe3b8")
    world("#5f7090", 0.32)
    camera((0.0, -0.66, 0.5), (0, 0.14, 0.1), 45, (0, 0.05, 0.05), 6)
    return dict(fit="book inkset lantern", key=0.14, L=dict(fire="f", noor=PULSE), fx=dict(dust=0.7))


@scene("istixora")
def _():
    # ikki yo'l: biri yorishadi
    m = light("isha", key=0.055)
    f = lambda x, y: gz(x, y) * 0.5
    ground(120, 130, sand("#8f7048", "#b89463", 0.2, 0.8), fn=lambda x, y: f(x, y) - 0.1)
    rd = lambda x, y, s: np.exp(-((x - s * np.clip((y - 2.6), 0, 99) * 0.42) / 0.55) ** 2)
    T(grid(18, 16, 420, 420, lambda x, y: f(x, y + 7.4) + 0.12 - 0.12 * np.maximum(rd(x, y + 7.4, -1), rd(x, y + 7.4, 1)) + (fbm(x * 4, y * 4, 4, 5) - 0.5) * 0.04, sand("#8f7048", "#c9a26d", 0.12, 1.4)), (0, 7.4, -0.05))
    r = random.Random(4)
    gm = leaf("#6d7a35", "#a9a45a", 0.6, 0.3)
    cs = [(r.gauss(0, 0.5), r.uniform(4.6, 9)) for i in range(16)] + [(s * r.uniform(1.6, 3.2), r.uniform(1.6, 4)) for i in range(14) for s in (-1, 1)]
    grass(lambda q: (lambda c: (c[0] + q.gauss(0, 0.15), c[1] + q.gauss(0, 0.13)))(q.choice(cs)), 5000, 0.22, gm, w=0.004, zfn=lambda x, y: float(f(np.array([x]), np.array([y]))[0]) + 0.04)
    rocks(140, lambda q: (q.uniform(-4, 4), q.uniform(1, 10)), 0.015, 0.09, None, 4, lambda x, y: float(f(np.array([x]), np.array([y]))[0]) + 0.03)
    for i in range(5):
        y = 3.2 + i * 1.35
        x = (y - 2.6) * 0.42
        zz = gzv(x, y) * 0.5
        T(lantern(0.32, power=22, lit="n%d" % i), (x + 0.62, y, zz + 0.1))
        spot((x + 0.2, y - 0.5, 3.4), (x, y, 0), 60, "#ffdf9f", 48, 1.0, 0.1, "n%d" % i)
    P(-3.4, 7.5, 5, 5, 3)
    P(4.8, 11, 5.6, 4, 7)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.0, -0.8, 1.7), (0.15, 5, 0.75), 30, (0, 4, 0.2), 9)
    return merge(m, T=14, L={"n%d" % i: seq(5, i, 1, 0.0) for i in range(5)}, fx=dict(wind=0.4, spark=[[0.68, 0.5, 0.14, 14, "255,226,150", [0, 0, 0.5, 0, 0.8, 1, 0.93, 1, 1, 0], 0.4]]))


@scene("bosh-vaqt")
def _():
    table("wood")
    T(hourglass(0.2, 0.5), (0.0, 0.05, 0))
    T(apple("#7fa82e", "#c9d46a", 0.036), (0.15, 0.03, 0))
    T(apple("#a8322a", "#d96a4a", 0.034), (0.225, 0.075, 0))
    T(blossom_branch(0.24, 5), (-0.33, 0.0, 0.0), (0, 0, 14))
    T(book(tex=TEX + "/cover1.png"), (-0.2, 0.2, 0), (0, 0, 16))
    back_wall(0.8, lime("#dccba9", 1.4, 0.5))
    gobo_sun(30, 58, 12, "#ffdca6", tgt=(0, 0.05, 0.05), dist=1.1, w=0.42, h=0.55, g="sun")
    area((-0.42, -0.42, 0.34), (0, 0.05, 0.05), 0.25, 1.3, "#ffe7c6")
    world("#c2cad2", 0.42)
    camera((0.0, -0.52, 0.27), (0.0, 0.06, 0.085), 48, (0, 0.05, 0.08), 4)
    return dict(fit="hourglass apple", key=0.19, T=16, L=dict(sun=[0, 0.4, 0.5, 1.05, 1, 0.4]), fx=dict(dust=0.9))


@scene("kuchli-mumin")
def _():
    m = light("morning", key=0.19)
    yard()
    dunes(300, 300, 300, 10, 6, (0, 180, -7))
    st = stone("#6f665a", "#a69a87", 2)
    hd = plain("#3a2a1c", 0.8, bump=0.6, bs=60)
    for i, (x, y, s) in enumerate(((-0.55, 2.35, 0.21), (0.02, 2.2, 0.25), (0.66, 2.4, 0.3))):
        b = rock_like(s, None, (0, 0, 0), i + 2, st, 0.88)
        k = tube([(-s * 0.42, 0, s * 0.6), (-s * 0.36, 0, s * 1.15), (0, 0, s * 1.34), (s * 0.36, 0, s * 1.15), (s * 0.42, 0, s * 0.6)], s * 0.1, hd, res=8)
        T(group("weight", [b, k]), (x, y, s * 0.78), (0, 0, -12 + i * 14))
    T(rope_coil(), (-1.05, 2.0, 0.0))
    T(jug(0.4, "red"), (1.2, 2.5, 0))
    T(folded(0.3, 0.2, 2, fabric("#f7f2e6"), 0.02), (0.3, 1.72, 0.0), (0, 0, 14))
    P(-2.6, 5.4, 5.2, 5, 3)
    P(3.0, 7.5, 5.8, 4, 7)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.0, 0.1, 0.85), (0.05, 3, 0.62), 35, (0, 2.3, 0.3), 5)
    return merge(m, fit="weight coil jug", fx=dict(wind=1.0, birds=[0.16, 6, 0.8], dust=0.4))


def rope_coil(R0=0.17):
    return group("coil", [tube([(math.cos(a) * (R0 + 0.012 * math.sin(a * 0.37)), math.sin(a) * (R0 + 0.01 * math.cos(a * 0.6)), 0.02 + 0.033 * a / 6.283 * 0.8) for a in np.linspace(0, 6.283 * 4, 180)], 0.019, rope_mat(), smooth_pts=False, res=7)])


@scene("kuchli-mumin#1")
def _():
    m = light("asr", key=0.21)
    yard()
    dunes(300, 300, 300, 10, 6, (0, 180, -7))
    wd = wood("#4b2e18", "#8a5f37", 1, "Z", 0.7, 0.5)
    T(target(), (0.45, 4.6, 1.02), (82, 0, -7))
    for s in (-1, 1):
        tube([(0.45 + s * 0.5, 4.95, -0.1), (0.45 + s * 0.16, 4.72, 1.62)], 0.032, wd, res=5, smooth_pts=False)
    tube([(0.45, 5.6, -0.1), (0.45, 4.72, 1.6)], 0.03, wd, res=5, smooth_pts=False)
    for i, (dx, dz) in enumerate(((0.02, 0.01), (-0.12, 0.09), (0.1, -0.14))):
        T(arrow(0.72), (0.42 + dx - 0.02, 3.86, 1.03 + dz + 0.03), (0, 2, 84 + i * 2))
    T(bow(1.35), (-0.85, 2.7, 0.0), (0, 0, 10))
    q = lathe(shell(spline([(0, 0), (0.06, 0), (0.07, 0.05), (0.075, 0.55)], 6), 0.005), plain("#6a3a1e", 0.55, bump=0.6, bs=50, coat=0.15), 40)
    ar = [T(arrow(0.72), ((i % 3 - 1) * 0.03, (i // 3 - 1) * 0.026, 0.83), (0, 90 + (i % 3 - 1) * 3, i * 40)) for i in range(7)]
    T(group("quiver", [q] + ar), (-1.15, 2.85, 0.0), (6, -6, 0))
    P(3.2, 7.0, 5.4, 5, 3)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((-0.2, -0.3, 1.25), (0.0, 4, 1.0), 34, (0.3, 4.2, 1), 7)
    return merge(m, fit="target bow quiver", fx=dict(wind=0.9, birds=[0.14, 5, 0.7], dust=0.4))
