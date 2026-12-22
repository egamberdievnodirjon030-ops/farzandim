"""Tahorat, azon, masjid va namoz"""
from props import *


def ariq(y0=0.6, w=0.5, m=None):
    """Ariq: toshlar orasidan oqayotgan suv"""
    o = box(3, w, 0.02, water("#9fcfc4", 0.22, 9, 1.5), 0, (0, y0, -0.03))
    box(3, w + 0.3, 0.1, stone("#5d5446", "#93866f", 3), 0, (0, y0, -0.17))
    return o


@scene("sunnatga-muvofiq-tahorat")
def _():
    m = light("morning", key=0.2)
    yard()
    T(wallpiece(9, 2.8, mudplaster("#b89164", "#dcbf94"), [], n=50), (0, 3.2, 0))
    box(1.5, 0.62, 0.34, stone("#988b78", "#cdbfa8", 1.4), 0.03, (0, 2.55, 0.17))
    T(bowl(0.24, 0.13, m=metal("#b8783c", 0.28, 0.25, 0.5)), (-0.12, 2.45, 0.34))
    T(liquid(0.222, 0.092, "water"), (-0.12, 2.45, 0.34))
    st_ = stone("#8d8172", "#cdbfa9", 2.2)
    box(0.62, 0.16, 0.62, st_, 0.02, (-0.12, 3.12, 0.92))
    tarnov(-0.12, 3.05, 0.94, 0.44, 0.062, 0.94 - 0.434, st_, 0.0115)
    T(jug(0.44, "red"), (0.42, 2.6, 0.34), (0, 0, 205))
    drops(60, lambda r: (r.gauss(-0.1, 0.32), r.uniform(2.27, 2.7)), 0.342, 0.002, 0.007)
    T(folded(0.34, 0.24, 3, fabric("#f7f2e6"), 0.018), (-0.56, 2.52, 0.34), (0, 0, 8))
    P(-2.6, 1.6, 4.4, 5, 5, 28)
    bush(0.35, (1.35, 2.7, 0.15), 3)
    camera((-0.1, 0.35, 1.05), (0.02, 2.5, 0.58), 40, (0, 2.45, 0.5), 5)
    return merge(m, fit="jug bowl tarnov", fx=dict(water=1, wind=0.9, drop=[[0.43, 0.607, 0.607, 1.3, 5], [0.43, 0.607, 0.607, 1.8, 4]], cloud=None))


@scene("sunnatga-muvofiq-tahorat#1")
def _():
    m = light("morning", key=0.2)
    grid_ = T(grid(6, 6, 200, 200, lambda x, y: (fbm(x * 1.5, y * 1.5, 4, 3) - 0.5) * 0.1 - 0.16 * np.exp(-((y + 0.6 + 0.25 * np.sin(x * 1.6)) / 0.32) ** 2), stone("#6e624f", "#a3967d", 4)), (0, 1.6, 0.02))
    T(grid(6, 1.6, 40, 40, lambda x, y: x * 0, water("#a9d8cc", 0.25, 7, 1.2)), (0, 1.05, -0.055))
    r = random.Random(3)
    ms = [stone("#7f7363", "#b7a992", 3), stone("#8f7f66", "#cbb996", 3), stone("#5e574c", "#978b79", 3)]
    for i in range(70):
        x = r.uniform(-1.5, 1.5)
        y = 1.0 - 0.25 * math.sin(x * 1.6) + r.gauss(0, 0.26)
        s = r.uniform(0.05, 0.15)
        T(rock_like(s, None, (0, 0, 0), i, r.choice(ms), 0.62), (x, y, -0.09 + s * 0.1), (0, 0, r.uniform(0, 360)))
    grass(lambda q: (q.uniform(-2.6, 2.6), q.choice([1.55 + 2.6 * q.random() ** 1.3, 1.55 + 2.6 * q.random() ** 1.3, q.uniform(0.1, 0.45)])), 26000, 0.15, leaf("#3f6a22", "#8fae48", 0.5, 0.45), w=0.004)
    for i in range(26):
        x, y = r.uniform(-1.7, 1.7), r.uniform(1.7, 3.0)
        T(petal_flower(r.choice(["#f7f3ff", "#ffe79a", "#cfd6ff"]), "#d8a628", 7, 0.03, 0.013, stem=0.16, seed=i), (x, y, 0.02))
    camera((-0.1, -0.35, 0.86), (0.0, 1.35, -0.12), 38, (0, 1.0, 0), 4.5)
    return merge(m, fx=dict(water=1.4, wind=1.0, cloud=None, spark=[[0.5, 0.75, 0.8, 14, "255,250,230", [0, 1], 0.12]]))


@scene("suvni-tejash")
def _():
    table("clay")
    T(jug(0.2, "red"), (-0.17, 0.1, 0))
    for i, k in enumerate((1.0, 0.86)):
        T(bowl(0.06 * k, 0.05 * k, "brown"), (0.06 + i * 0.14, 0.03 + i * 0.02, 0))
        T(liquid(0.052 * k, 0.032 * k, "water"), (0.06 + i * 0.14, 0.03 + i * 0.02, 0))
    stream((-0.0, 0.0, 0.17), (0.0, 0.0, 0.17), 0.001)
    T(cup(0.03, 0.062, "white", fill="water"), (-0.02, -0.07, 0))
    drops(18, lambda r: (r.gauss(0.05, 0.14), r.gauss(-0.05, 0.06)), 0, 0.0012, 0.004)
    back_wall(0.7, lime("#d9c6a2", 1.4, 0.5))
    gobo_sun(32, 58, 12, "#ffdba6", tgt=(0, 0.08, 0), dist=1.1)
    world("#c2cad2", 0.42)
    camera((0.02, -0.64, 0.33), (0.0, 0.04, 0.06), 50, (0.05, 0.0, 0.04), 4.5)
    return dict(fit="jug bowl cup", key=0.2, fx=dict(water=1, drop=[[0.565, 0.16, 0.6, 3.4, 5]], dust=0.5))


@scene("tahorat-duosi")
def _():
    m = light("morning", warm=(2, "#ffdda4", 0.4, 10, 5), sun=(30, -128, 6, "#ffe0b0", 0.7), key=0.2)
    ground(70, 70, stone("#b9ab92", "#e2d7c2", 0.8), fn=lambda x, y: x * 0 - 0.16)
    box(15, 11, 0.14, tiles(), 0.01, (0, 0.0, -0.07))
    meadow(y0=5.8, y1=14, x=8, n=9000, h=0.25, flowers=40)
    for i in range(8):
        tree(2.7, (-5.4 + i * 1.55, 8 + (i % 3) * 1.1, 0), 1.0, i + 2, fruit=plain("#d9861e", 0.4, sss=0.3), nfruit=30)
    r = random.Random(2)
    for i in range(8):
        x = -4.55 + i * 1.3
        T(wallpiece(1.3, 3.0, lime("#eadcc0", 1.4, 0.35), [(0, 0.0, 0.8, 2.1, 0.42)], t=0.4, seed=i, n=22), (x, 5.2, 0))
        T(arch_frame(0.86, 2.14, 0.07, 0.06, plain("#caa052", 0.35, 0.75, bump=0.3, bs=80), 0.42), (x, 5.18, 0))
        d = plank_door(0.8, 1.9, wood("#4a2d18", "#7f5733", 1, "Z", 0.6, 0.4))
        T(d, (x - 0.4, 5.6, 0), (0, 0, 78))
        area((x, 6.4, 2.6), (x, 4.6, 0.3), 0.7, 60, "#ffe3a8", "d%d" % (i % 4))
    T(bowl(0.27, 0.15, "white"), (0.0, 1.7, 0.0))
    T(liquid(0.25, 0.11, "water"), (0.0, 1.7, 0.0))
    drops(26, lambda q: (q.gauss(0, 0.3), q.gauss(1.5, 0.2)), 0, 0.003, 0.009)
    for s in (-1, 1):
        P(s * 5.2, 8.5, 6, 3, 4 + s)
    camera((0, -2.9, 1.3), (0, 5, 1.3), 27, (0, 4, 1), 9)
    return merge(m, fit="bowl", T=15, L={"d%d" % i: seq(4, i, 1, 0.12) for i in range(4)}, fx=dict(water=0.8, birds=[0.12, 5, 0.7]))


@scene("tahiyyatul-vuzu")
def _():
    m = light("morning", key=0.2, sun=(22, 118, 6.5, "#ffd59b", 0.6))
    table("clay", sz=8)
    T(mat_rug("mat4", 0.8, 1.3, 0.008), (0.35, 1.5, 0.004), (0, 0, -6))
    T(sandal(), (-0.42, 0.85, 0), (0, 0, 14))
    T(sandal(right=False), (-0.57, 0.88, 0), (0, 0, 8))
    T(jug(0.34, "red"), (-0.75, 1.65, 0))
    drops(40, lambda q: (q.gauss(-0.45, 0.22), q.gauss(1.15, 0.2)), 0, 0.002, 0.007)
    # nam qadam izlari
    dm = mudplaster("#5f452b", "#7d5d3c")
    for i in range(5):
        for s in (0,):
            x, y = -0.35 + i * 0.14, 1.0 + i * 0.1 + (0.05 if i % 2 else -0.05)
            e = lathe([(0, 0.0022), (0.055, 0.0018), (0.062, 0.0)], dm, 32)
            T(e, (x, y, 0), (0, 0, -52), (0.72, 1.7, 1))
    T(wallpiece(9, 2.8, mudplaster("#b89164", "#dcbf94"), [], n=50), (0, 3.0, 0))
    P(2.3, 0.9, 4.0, 5, 5, 28)
    camera((-0.15, -0.55, 1.05), (0.0, 1.4, 0.2), 36, (-0.3, 1.0, 0.1), 5.6)
    return merge(m, fit="rug sandal jug", fx=dict(wind=1, cloud=None))


@scene("hojatxona-odobi")
def _():
    m = light("asr", key=0.17)
    yard()
    T(wallpiece(9, 2.6, mudplaster("#b58c5e", "#d9b98b"), [(-0.3, 0, 0.92, 1.95, 0.1)], n=55), (0, 3.4, 0))
    box(2, 0.05, 2.2, plain("#0d0a08", 1.0), 0, (-0.3, 4.1, 1.1))
    T(plank_door(0.9, 1.92, wood("#4a2d18", "#7f5733", 1, "Z", 0.65, 0.5)), (-0.75, 3.5, 0), (0, 0, -34))
    box(1.35, 0.5, 0.1, stone(), 0.02, (-0.3, 3.2, 0.05))
    T(jug(0.4, "red"), (0.62, 3.05, 0))
    T(jug(0.3, "buff"), (0.98, 2.98, 0))
    T(sandal(right=False), (-0.55, 2.55, 0), (0, 0, 180 + 4), 1.05)
    T(sandal(), (-0.38, 2.72, 0), (0, 0, 180 - 3), 1.05)
    T(oil_lamp(power=10, s=1.5), (0.62, 3.3, 1.35))
    box(0.4, 0.2, 0.04, wood(), 0.005, (0.62, 3.3, 1.33))
    P(-3.2, 2.2, 5, 4, 6)
    camera((0.25, -0.8, 1.35), (0.1, 3.3, 0.92), 34, (-0.3, 3.2, 0.7), 7)
    return merge(m, fit="jug sandal", L=dict(fire="f"), fx=dict(wind=1, cloud=None))


@scene("hojatxona-odobi#1")
def _():
    m = light("morning", key=0.23, sun=(30, 24, 7, "#ffe0b0", 0.6))
    ground(60, 60)
    T(wallpiece(6, 3, lime("#8d7a5f", 1, 0.6), [(0, 0, 1.05, 2.1, 0.42)], t=0.5, n=40), (0, 1.8, 0))
    box(4, 3.4, 0.06, stone("#7d7060", "#ab9c86", 1.6), 0, (0, 0.55, -0.02))
    wd = wood("#4a2d18", "#7f5733", 1, "Z", 0.65, 0.5)
    T(plank_door(1.0, 2.05, wd), (0.5, 1.72, 0.0), (0, 0, 180 + 82))
    P(-1.5, 8, 5.5, 4, 2)
    P(2.2, 11, 6, 4, 6)
    H(3.2, 13, 4.4, 4, 2.9, -12, 3)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    for i in range(14):
        r = random.Random(i)
        bush(r.uniform(0.15, 0.3), (r.uniform(-3, 3), r.uniform(4, 9), 0.1), i, n=400)
    camera((-0.12, -1.7, 1.35), (0.02, 3, 1.18), 29, (0, 2, 1.2), 8)
    return merge(m, fx=dict(wind=0.9, birds=[0.2, 5, 0.8], ray=[0.62, 0.05, 0.3, 1.3], dust=0.8, mist=[0.0, 0.5, 0.1]))


def scissors(m=None):
    m = m or metal("#a9a49a", 0.22, 0.05, 0.2, "#4a4844")
    o = []
    for s in (-1, 1):
        q = [mesh("blade", [(0, 0, 0), (0.0075 * s, 0.004, 0), (0.004 * s, 0.075, 0), (-0.0012 * s, 0.078, 0)], [(0, 1, 2, 3)], m, smooth=False)]
        solid(q[0], 0.0018)
        q.append(tube([(0, 0, 0), (-0.006 * s, -0.02, 0), (-0.012 * s, -0.04, 0)], 0.0026, m))
        q.append(T(tube([(math.cos(a) * 0.0135, math.sin(a) * 0.018, 0) for a in np.linspace(0, 6.283, 28, endpoint=False)], 0.0026, m, cyclic=True, smooth_pts=False), (-0.02 * s, -0.056, 0)))
        g = group("half", q)
        T(g, (0, 0, 0.003 + (0.002 if s > 0 else 0)), (0, 0, -13 * s))
        o.append(g)
    o.append(lathe([(0, 0.0065), (0.0032, 0.006), (0.0034, 0.0)], m, 20))
    return group("scissors", o)


@scene("fitrat")
def _():
    table("wood")
    T(cloth_drape(0.52, 0.36, fabric("#f3ecdc", None, 220), 0.006, 6), (0, 0.01, 0), (0, 0, -6))
    T(scissors(), (-0.02, -0.02, 0.012), (0, 0, 52), 1.25)
    T(miswak(0.15, 0.0065, 3), (-0.2, 0.09, 0.012), (0, 0, -6))
    T(attar(0.095), (0.17, 0.09, 0.009))
    T(bowl(0.062, 0.042, m=metal("#b8783c", 0.28, 0.2, 0.4)), (-0.155, -0.055, 0.01))
    T(liquid(0.054, 0.027, "water"), (-0.155, -0.055, 0.01))
    T(comb(), (0.12, -0.06, 0.013), (0, 0, 24))
    back_wall(0.75, mudplaster())
    gobo_sun(33, -58, 12, "#ffdca8", tgt=(0, 0.05, 0), dist=1.1)
    world("#c2cad2", 0.42)
    camera((0.03, -0.5, 0.36), (0, 0.015, 0.01), 48, (0, -0.02, 0.015), 5)
    return dict(key=0.2, fx=dict(water=0.8, dust=0.6))


def comb(m=None, L=0.11):
    """Yog'och taroq"""
    m = m or wood("#6b3f1f", "#b07a45", 6, "X", 0.4, 0.2)
    o = [box(L, 0.018, 0.005, m, 0.002, (0, 0.012, 0))]
    n = 34
    for i in range(n):
        x = -L / 2 + 0.006 + (L - 0.012) * i / (n - 1)
        o.append(tube([(x, 0.006, 0), (x, -0.03, 0)], 0.0011, m, radii=[1.1, 0.55], res=2, smooth_pts=False))
    for s in (-1, 1):
        o.append(box(0.006, 0.05, 0.005, m, 0.002, (s * (L / 2 - 0.002), -0.007, 0)))
    return group("comb", o)


@scene("fitrat#1")
def _():
    # qirq kecha: qirqta munchoq halqasi navbat bilan yonadi, o'rtada qaychi
    table("dark")
    T(cloth_drape(0.75, 0.6, fabric("#23483b", None, 200), 0.006, 2), (0, 0.03, 0))
    pts = [(math.cos(a) * 0.185, math.sin(a) * 0.135 + 0.02, 0.008) for a in np.linspace(math.pi / 2, math.pi / 2 - 6.283, 40, endpoint=False)]
    base = lathe([(0.0005, 0)] + [(0.0085 * math.sin(math.pi * i / 14), 0.0085 - 0.0085 * math.cos(math.pi * i / 14)) for i in range(1, 14)] + [(0.0005, 0.017)], plain("#efe3cb", 0.25, coat=0.7, sss=0.3), 28)
    for i, p in enumerate(pts):
        dup(base, p)
        point((p[0] * 1.0, p[1] * 1.0, p[2] + 0.034), 0.032, "#ffd9a0", 0.012, "w%d" % (i // 8))
    bpy.data.objects.remove(base)
    T(scissors(), (0.0, 0.03, 0.012), (0, 0, 40), 1.3)
    area((-0.9, 0.5, 1.1), (0, 0, 0), 0.5, 2.6, "#a9c4ff")
    world("#2a3857", 0.3)
    camera((0, -0.47, 0.5), (0, 0.015, 0.0), 47, (0, 0.0, 0.01), 7)
    return dict(fit="scissors", key=0.085, T=16, L={"w%d" % i: seq(5, i, 1, 0.0) for i in range(5)}, fx=dict(dust=0.3))


@scene("soqol")
def _():
    table("wood")
    box(0.9, 0.36, 0.02, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.006, (0, 0.05, 0.01))
    T(comb(L=0.14), (-0.08, -0.01, 0.026), (0, 0, 14), 1.1)
    T(attar(0.11, "#b5651d"), (0.14, 0.09, 0.02))
    T(attar(0.075, "#7f8f2f"), (0.215, 0.04, 0.02))
    mir = [lathe([(0, 0), (0.085, 0), (0.085, 0.003), (0, 0.003)], plain("#dfe6ea", 0.03, 1.0), 72), lathe([(0.083, -0.003), (0.095, -0.002), (0.099, 0.004), (0.094, 0.009), (0.084, 0.006)], metal("#c79a45", 0.25, 0.3, 0.3), 72)]
    T(group("mirror", mir), (-0.12, 0.2, 0.115), (74, 0, 12))
    T(folded(0.18, 0.13, 3, fabric("#fbf7ee"), 0.012), (0.03, 0.185, 0.02), (0, 0, -8))
    back_wall(0.55, lime("#dcc9a5", 1.4, 0.5))
    gobo_sun(30, 60, 12, "#ffd9a2", tgt=(0, 0.1, 0), dist=1.1)
    world("#c2cad2", 0.42)
    camera((0.0, -0.55, 0.32), (0.0, 0.08, 0.06), 48, (0, 0.05, 0.04), 5)
    return dict(fit="comb attar mirror folded", key=0.2, fx=dict(dust=0.7))


def minaret_house(x=0, y=10, h=4.2):
    """Azon aytiladigan baland tom"""
    H(x, y, 4.0, 4, h, 0, 1, windows=2, stairs=True)


@scene("azonga-javob")
def _():
    m = light("maghrib")
    ground()
    village("win", 1)
    masjid((-0.8, 12, gzv(0, 12) - 0.05), 4, 4, "fire", 1.0)
    P(4.6, 9.2, 6.2, 4, 3)
    P(-6.4, 10, 5.4, 4, 7)
    H(6.4, 14, 4.2, 4, 3.4, -14, 5, lit="win")
    stones(60, -8, 8, 1, 9)
    camera((0.5, -2.2, 1.5), (0.2, 10, 2.55), 31, (0, 10, 1.6), 9)
    return merge(m, L=dict(win="f", fire="f"), fx=dict(wind=0.7, birds=[0.24, 7, 0.8], ring=[0.45, 0.5, 0.1, 3.4, [1, .74, .42]]))


@scene("azonga-javob#1")
def _():
    m = light("fajr")
    ground()
    village("win", 2)
    H(-3.5, 9, 4.0, 4, 4.4, 10, 1, lit="win", windows=1, stairs=True)
    H(3.7, 9.6, 4.4, 4, 2.7, -10, 4, lit="home", windows=2)
    P(0.7, 14, 6.0, 4, 3)
    P(6.8, 8, 5.2, 4, 5)
    stones(70, -8, 8, 1, 9)
    camera((0.2, -2.0, 1.5), (0.1, 9, 2.3), 29, (0, 9, 1.5), 9)
    return merge(m, T=9, L=dict(win=[0, 0.4, 0.2, 1, 0.45, 0.4, 1, 0.4], home=[0, 0.3, 0.5, 0.3, 0.7, 1.1, 0.95, 0.3, 1, 0.3]), fx=dict(wind=0.6, ring=[0.24, 0.36, 0.13, 3.0, [1, .78, .5], [0, 0.2, 0.2, 1, 0.5, 0, 1, 0]]))


@scene("azon-iqoma-orasi")
def _():
    hall(3, 4, lamp_power=22)
    world("#a9b4c4", 0.32)
    spot((0.2, 1.0, 3.6), (0.15, 2.6, 0.0), 900, "#ffe6b4", 30, 1.0, 0.25, "noor")
    T(mat_rug("mat2", 0.8, 1.3, 0.008), (0.1, 2.4, 0.012), (0, 0, 4))
    T(beads(loop(0.09, 0.06), r=0.0085), (0.68, 2.0, 0.01))
    camera((-0.9, 0.2, 1.05), (0.2, 4.4, 1.1), 27, (0.1, 2.4, 0.2), 7)
    return dict(fit="rug beads", key=0.13, L=dict(fire="f", noor=PULSE), fx=dict(dust=0.8, ray=[0.55, -0.12, 0.24, 1.0, [1, .86, .58], "noor"], spark=[[0.5, 0.72, 0.2, 16, "255,224,150", PULSE, 0.6]]))


@scene("masjidga-piyoda")
def _():
    m = light("fajr", key=0.13)
    sun(9, 40, 2.6, "#ffb06c", 1.0)
    f = lambda x, y: gz(x, y) * 0.4
    ground(fn=f, m=sand("#a97f50", "#d2ab78", 0.4, 0.8))
    village("win", 4)
    masjid((0.9, 15, 0), -3, 4, "fire", 1.0)
    # loy devorlar va yo'l
    for s, q in ((-1, 6), (1, -8)):
        T(wallpiece(9, 1.7, mudplaster("#a67c52", "#cfa97a"), [], n=50), (s * 3.0, 6.5, -0.05), (0, 0, 90 * -s + q))
    dm = sand("#7d5a36", "#9b7347", 0.2, 6)
    for i in range(13):
        s = -1 if i % 2 else 1
        y = 0.9 + i * 0.66
        x = 0.12 + 0.05 * i + s * 0.12
        z = float(f(np.array([x]), np.array([y]))[0])
        e = lathe([(0, 0.004), (0.045, 0.002), (0.06, 0.014), (0.075, 0.0)], dm, 28)
        T(e, (x, y, z + 0.002), (0, 0, -4), (0.8, 1.9, 1))
    P(-4.4, 11, 6, 4, 3)
    P(4.6, 12, 5.2, 4, 6)
    camera((0.1, -1.1, 1.5), (0.55, 9, 1.35), 32, (0.3, 6, 0.4), 9)
    return merge(m, L=dict(win="f", fire="f"), fx=dict(wind=0.6, birds=[0.18, 5, 0.8]))


@scene("namozga-xotirjam")
def _():
    room(4.2, 3.4, 2.8, back=[(0.25, 0.0, 1.25, 2.25, 0.42)], floor="stone")
    m = light("asr", sun=(27, 12, 8, "#ffd596", 0.6), key=0.17)
    ground(40, 40, fn=lambda x, y: x * 0 - 0.03)
    T(sandal(), (0.36, 2.7, 0.0), (0, 0, 2), 1.1)
    T(sandal(right=False), (0.2, 2.7, 0.0), (0, 0, -2), 1.1)
    T(jug(0.45, "red"), (-0.85, 3.05, 0))
    P(-0.7, 8.5, 5, 4, 3)
    P(1.9, 11, 6, 4, 7)
    masjid((0.6, 20, 0), 0, 5, None, 1.0)
    camera((0.1, -1.0, 1.15), (0.22, 3.4, 0.95), 31, (0.28, 2.7, 0.1), 7)
    return merge(m, fit="sandal", fx=dict(dust=1.1, wind=0.6, ray=[0.55, 0.1, 0.2, 1.2], birds=[0.4, 0, 1]))


@scene("masjidga-kirish")
def _():
    hall(3, 4, lamp_power=36)
    w = wallpiece(8, 4.2, lime("#cdb995", 1, 0.5), [(0, 0, 1.7, 2.7, 0.42)], t=0.5, n=50)
    T(w, (0, -1.6, 0))
    T(arch_frame(1.76, 2.74, 0.1, 0.06, plain("#c9a052", 0.35, 0.8, bump=0.3, bs=90), 0.42), (0, -1.63, 0))
    for s in (-1, 1):
        T(plank_door(0.84, 2.35, wood("#4a2d18", "#86592f", 1, "Z", 0.5, 0.4)), (s * 0.86, -1.1, 0), (0, 0, 80 if s < 0 else 100))
    box(8, 3.6, 0.07, tiles(), 0, (0, -3.42, 0.0))
    T(sandal(), (0.5, -2.05, 0), (0, 0, 8), 1.1)
    T(sandal(right=False), (0.34, -2.04, 0), (0, 0, 2), 1.1)
    sun(28, -100, 16, "#ffdca8", 0.6)
    area((-2, -4, 3.4), (0, -1.6, 1), 1.5, 40, "#a9c0ea")
    world("#7f95bd", 0.35)
    area((0, 1.6, 3.3), (0, -1.6, 0.2), 1.2, 120, "#ffdf9f", "noor")
    camera((0.1, -4.4, 1.35), (0, 0, 1.4), 32, (0, -1.6, 1), 8)
    return dict(fit="sandal", key=0.13, L=dict(fire="f", noor=PULSE), fx=dict(dust=0.7, ray=[0.5, 0.3, 0.2, 1.6, [1, .85, .55], "noor"]))


@scene("tahiyyatul-masjid")
def _():
    hall(3, 5, lit=None, lamps=True)
    T(mat_rug("mat1", 0.85, 1.4, 0.008), (0.0, 2.35, 0.012))
    T(mushaf_on_rehal(1.3), (1.05, 2.9, 0.01), (0, 0, -28))
    sun(33, -76, 19, "#ffe0b0", 0.5, "sun")
    world("#b9c2cc", 0.55)
    camera((0.0, -0.1, 1.55), (0.0, 6, 1.35), 24, (0, 2.6, 0.5), 9)
    return dict(fit="rug mushaf", key=0.18, T=20, L=dict(sun=[0, 0.7, 0.5, 1.1, 1, 0.7]), fx=dict(dust=1.0, ray=[0.0, 0.3, 0.14, 1.2, [1, .86, .6], "sun"]))


@scene("jamoat-bomdod-xufton")
def _():
    hall(3, 5, lamp_power=34)
    world("#273a63", 0.3)
    r = random.Random(1)
    for j in range(4):
        for i in range(8):
            T(sandal(right=i % 2 == 0), (-2.6 + (i // 2) * 0.42 + (i % 2) * 0.13, 0.55, 0.01), (0, 0, r.uniform(-7, 7))) if j == 0 else None
    camera((1.0, -0.6, 1.5), (-0.2, 6, 1.45), 25, (0, 4, 0.8), 9)
    return dict(key=0.12, L=dict(fire=dict(k=[0, 0.35, 0.3, 1, 0.85, 1, 1, 0.35], f=0.5)), T=16, fx=dict(dust=0.6))


@scene("sunnat-ratiba")
def _():
    # jannatdagi uy: bog' va suvga aks etgan oq uy
    m = light("morning", warm=(0, "#ffe0ac", 0.3, 12, 5), sun=(32, -130, 6.5, "#ffe2b8", 0.6), key=0.23)
    meadow(y0=0.2, y1=13, x=7, n=20000, h=0.16, flowers=60, keep=lambda a, b: abs(a) > 1.75)
    box(2.9, 24, 0.12, tiles(), 0, (0, 0.5, 0.0))
    box(2.6, 22, 0.05, water("#9fcfc9", 0.05, 3, 0.4), 0, (0, 0.5, 0.1))
    for s in (-1, 1):
        box(0.3, 24, 0.2, lime("#efe5d2", 2), 0.02, (s * 1.45, 0.5, 0.06))
    w = lime("#f5ecda", 1.4, 0.25)
    for i in range(3):
        T(wallpiece(2.3, 3.5, w, [(0, 0, 1.3, 2.6, 0.42)], t=0.45, seed=i, n=26), (-2.3 + 2.3 * i, 12, 0))
        T(arch_frame(1.36, 2.64, 0.09, 0.06, plain("#c9a052", 0.35, 0.8), 0.42), (-2.3 + 2.3 * i, 11.97, 0))
    box(7.0, 5, 3.5, w, 0.03, (0, 15.2, 1.75))
    d = lathe(spline([(1.55, 0), (1.62, 0.3), (1.5, 0.9), (0.95, 1.6), (0.3, 2.0), (0, 2.3)], 8), plain("#2f7f64", 0.35, bump=0.2, bs=30, coat=0.5), 72)
    T(d, (0, 14.6, 3.5))
    area((0, 13.0, 2.4), (0, 10, 0.4), 2.0, 160, "#ffd58f", "noor")
    for i in range(7):
        for s in (-1, 1):
            y = 2.6 + i * 1.35
            if i % 2:
                T(tree(1.9, (0, 0, 0), 0.8, i + 3, fruit=plain("#d9861e", 0.4, sss=0.3), nfruit=26), (s * 2.6, y, 0))
            else:
                bush(0.34, (s * 2.3, y, 0.14), i, n=900)
    camera((0, -1.6, 1.5), (0, 10, 1.85), 34, (0, 9, 1.5), 9)
    return merge(m, L=dict(noor=PULSE), fx=dict(water=0.7, wind=0.9, birds=[0.14, 5, 0.7], spark=[[0.5, 0.6, 0.5, 14, "255,232,170", PULSE, 0.4]]))


@scene("sunnat-ratiba#1")
def _():
    table("wood")
    pts = []
    grp = [2, 4, 2, 2, 2]
    T(cloth_drape(0.8, 0.4, fabric("#efe5d0", None, 200), 0.004, 4), (0, 0.04, 0))
    x = -0.27
    base = lathe([(0.0005, 0)] + [(0.0135 * math.sin(math.pi * i / 14), 0.0135 - 0.0135 * math.cos(math.pi * i / 14)) for i in range(1, 14)] + [(0.0005, 0.027)], plain("#1f6a50", 0.12, coat=1.0, sss=0.15), 40)
    cs = ["#8fa6ff", "#fff0cf", "#fff0cf", "#ff9e5e", "#7f8fff"]
    tray = box(0.68, 0.075, 0.018, wood("#3f2616", "#7a4f2b", 1.4, "X", 0.4), 0.006, (0, 0.03, 0.012))
    for g, n in enumerate(grp):
        x0 = x
        for i in range(n):
            dup(base, (x, 0.03, 0.021))
            x += 0.034
        spot(((x0 + x) / 2 - 0.017, -0.05, 0.5), ((x0 + x) / 2 - 0.017, 0.03, 0.02), 1.6 + n * 0.35, cs[g], 9 + n * 3.2, 0.7, 0.03, "r%d" % g)
        x += 0.034
    bpy.data.objects.remove(base)
    T(mat_rug("mat1", 0.4, 0.64, 0.003), (0.0, 0.3, 0.0), (0, 0, 90))
    area((-1.0, 0.4, 1.0), (0, 0, 0), 0.6, 4, "#ffe7c8")
    world("#6b7ea6", 0.25)
    camera((0, -0.5, 0.33), (0, 0.06, 0.015), 44, (0, 0.03, 0.03), 6)
    return dict(key=0.12, T=15, L={"r%d" % i: seq(5, i, 1, 0.03) for i in range(5)})


@scene("bomdod-sunnati")
def _():
    m = light("fajr", key=0.17, warm=(6, "#ffa862", 1.3, 1, 12))
    sun(4, 10, 3, "#ffb070", 1.0, "sun")
    yard()
    T(wallpiece(12, 0.75, mudplaster(), [], n=60), (0, 4.4, 0))
    T(mat_rug("mat1", 0.95, 1.5, 0.01), (0, 2.45, 0.005), (0, 0, 0))
    T(coins(34, 0.036, True, 0.2, 2, stack=6), (1.12, 2.72, 0.035))
    T(chest(0.5, 0.3, 0.22, fill=True), (1.45, 3.25, 0), (0, 0, -24))
    T(lantern(0.3, power=13), (0.8, 2.15, 0.005))
    dunes(400, 400, 340, 13, 2, (0, 230, -9))
    P(-3.4, 6.2, 5.6, 4, 3)
    camera((0.3, -0.6, 1.55), (0.3, 5, 0.42), 31, (0, 2.6, 0.2), 8)
    return merge(m, fit="chest coins", T=18, L=dict(fire="f", sun=[0, 0, 0.5, 1, 0.85, 1, 1, 0]), fx=dict(wind=0.6, birds=[0.2, 6, 0.8]))


@scene("bomdod-sunnati#1")
def _():
    # yetti tong: yetti ravoq ortida ketma-ket yorishadi
    m = light("fajr", key=0.11)
    ground(50, 50, stone("#8d8070", "#bdb09a", 1.0), fn=lambda x, y: x * 0 - 0.1)
    box(16, 14, 0.1, tiles(), 0, (0, 3, -0.05))
    lm = lime("#d9c7a4", 1.3, 0.4)
    for i in range(7):
        x = (i - 3) * 1.12
        T(wallpiece(1.13, 2.7, lm, [(0, 0.0, 0.74, 1.95, 0.42)], t=0.45, seed=i + 1, n=22), (x, 3.6, 0))
        area((x, 5.2, 0.9), (x, 1.6, 0.1), 0.66, 40, "#ffb469", "t%d" % (i % 6) if i < 6 else "t5", sy=1.2, spread=70)
        T(mat_rug("mat1", 0.44, 0.72, 0.003), (x, 2.55, 0.004))
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0, -1.9, 1.4), (0, 4, 1.05), 28, (0, 3, 1), 9)
    return merge(m, T=17, L={"t%d" % i: seq(6, i, 1, 0.02) for i in range(6)}, fx=dict(dust=0.4))


@scene("namozdan-keyingi-zikr")
def _():
    table("lime", "#d9ccb2", 3)
    T(mat_rug("mat1", 0.75, 1.15, 0.005), (0.0, 0.18, 0.0), (0, 0, 74))
    cs = [plain("#e7d6b4", 0.2, coat=0.8, sss=0.2), plain("#1f6a50", 0.18, coat=0.9, sss=0.1), plain("#8a3f22", 0.22, coat=0.7)]
    lp = loop(0.2, 0.125, 11, 0.1, 4, 0.006)
    P_ = beads(lp, 99, 0.0056, cs[1], split=(0, 33, 66), m2=metal("#d6a549", 0.22, 0.02, 0.1))
    T(P_, (0, 0.05, 0.004), (0, 0, 0))
    for i, (x, y) in enumerate(((-0.15, 0.02), (0.02, 0.15), (0.16, -0.01))):
        spot((x, y - 0.15, 0.55), (x, y + 0.02, 0.01), 5.2, "#ffd9a0", 26, 0.9, 0.03, "z%d" % i)
    area((-1.1, 0.5, 1.0), (0, 0, 0), 0.6, 4.5, "#cfe0ff")
    world("#6f81a3", 0.22)
    camera((0.03, -0.44, 0.42), (0, 0.055, 0.0), 45, (0, 0.03, 0.01), 5.6)
    return dict(fit="beads", key=0.13, T=12, L={"z%d" % i: seq(3, i, 1, 0.08) for i in range(3)}, fx=dict(dust=0.5))


@scene("namozdan-keyingi-zikr#1")
def _():
    niche_wall([(0, 0.42, 1.15, 1.7, 0.42)], 4.4, 2.7, lime("#e6d8bb", 1.2, 0.5), y=0.8)
    arabic("السَّلَامُ", 0, (0, 0.98, 1.24), width=0.66, depth=0.03, bev=0.003, m=gold(0.2))
    T(mosque_lamp("fire", 0.7, 16), (0, 0.82, 1.62))
    T(beads(loop(0.1, 0.045), r=0.008), (0, 0.72, 0.425))
    area((0, 0.5, 2.0), (0, 1.0, 1.2), 0.5, 26, "#fff0cf", "noor")
    area((-1.7, -1.0, 2.2), (0, 0.8, 1), 1.0, 14, "#b4c8ee")
    world("#54688f", 0.32)
    camera((0.1, -1.5, 1.15), (0, 0.8, 1.18), 40, (0, 0.9, 1.2), 7)
    return dict(fit="beads", key=0.14, L=dict(fire="f", noor=PULSE), fx=dict(ring=[0.5, 0.5, 0.05, 4.0, [1, .86, .6]], dust=0.6))


@scene("oyatal-kursi-namozdan-keyin")
def _():
    niche_wall([(0, 0.0, 1.1, 1.75, 0.42)], 4.4, 2.6, lime("#d9c8a4", 1.2, 0.5), y=1.2)
    table("mat", sz=5)
    T(mushaf_on_rehal(1.7, TEX + "/kursi.png", TEX + "/kursi.png"), (0, 0.55, 0.0))
    area((0, 1.4, 1.75), (0, 0.4, 0.1), 0.4, 60, "#ffe2a4", "noor")
    spot((0.1, -0.1, 2.2), (0, 0.5, 0.25), 90, "#ffe9c0", 22, 0.9, 0.06, "noor")
    T(mosque_lamp("fire", 0.8, 16), (0.75, 0.75, 0.95))
    area((-1.6, -0.8, 1.8), (0, 0.5, 0.3), 0.8, 8, "#a9c0ea")
    world("#3f5380", 0.3)
    camera((0.03, -0.95, 0.95), (0, 0.65, 0.42), 42, (0, 0.5, 0.25), 6)
    return dict(fit="mushaf", key=0.12, L=dict(noor=PULSE, fire="f"), fx=dict(dust=0.5, spark=[[0.5, 0.6, 0.35, 16, "255,224,150", PULSE, 0.55]], ray=[0.5, 0.2, 0.1, 2.0, [1, .86, .55], "noor"]))


@scene("sunnatni-uyda")
def _():
    room(4.0, 3.0, 2.6, m=lime("#ead8b6", 1, 0.5), back=[(-1.05, 0.95, 0.6, 0.9, 0.38), (0.95, 0.9, 0.5, 0.75, 0.4)])
    niche_fill(0.95, 0.9, 3.0, 0.5, 0.75)
    window(-1.05, 0.95, 3.0, 0.6, 0.9)
    T(mat_rug("mat2", 0.85, 1.35, 0.008), (0.05, 1.7, 0.01), (0, 0, 0))
    T(oil_lamp(power=16, s=1.5), (0.95, 3.12, 0.9), (0, 0, 210))
    T(book(tex=TEX + "/cover1.png"), (0.82, 3.12, 0.9), (0, 0, 14), 0.8)
    T(pillow(0.6, 0.34, 0.16, fabric("#7c3527")), (-1.35, 2.55, 0.01), (0, 0, 12))
    T(pillow(0.55, 0.34, 0.15, fabric("#2f6650")), (-0.95, 2.62, 0.01), (0, 0, -6))
    T(jug(0.36, "red"), (1.5, 2.65, 0.0))
    sun(22, -28, 7, "#ffbf80", 0.6)
    world("#5f79aa", 0.35)
    camera((0.1, -1.4, 1.25), (0, 2.5, 0.9), 29, (0, 2, 0.4), 8)
    return dict(fit="rug lamp pillow", key=0.14, L=dict(fire="f"), fx=dict(dust=0.8))


@scene("vitr")
def _():
    m = light("isha", key=0.055)
    yard()
    T(wallpiece(12, 0.62, mudplaster(), [], n=60), (0, 4.0, 0))
    T(mat_rug("mat3", 0.95, 1.5, 0.01), (0.1, 2.3, 0.005), (0, 0, -5))
    T(lantern(0.34, power=18), (1.0, 2.75, 0))
    moonball((-26, 60, 23), 3.0, (0.7, 0.62, -0.3), 9)
    P(3.4, 7.0, 5.4, 4, 3)
    H(-6.5, 12, 4, 4, 2.6, 12, 5, lit="win")
    H(6.0, 14, 4, 4, 2.4, -8, 6, lit=None)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.1, -0.9, 1.4), (0, 5, 1.55), 28, (0.3, 2.5, 0.3), 8)
    return merge(m, fit="rug lantern moon", L=dict(win="f", fire="f"), fx=dict(wind=0.4))


@scene("sajdada-duo")
def _():
    hall(3, 4, lamp_power=14)
    T(mat_rug("mat1", 0.95, 1.5, 0.012), (0.0, 1.55, 0.012))
    spot((0.0, 1.95, 3.7), (0, 1.95, 0), 900, "#fff0cf", 17, 0.9, 0.12, "noor")
    world("#33456b", 0.3)
    camera((0.55, 0.0, 0.62), (0.0, 2.1, 0.28), 30, (0, 1.95, 0.0), 5)
    return dict(fit="rug", key=0.105, L=dict(fire="f", noor=PULSE), fx=dict(dust=0.8, ray=[0.5, -0.1, 0.24, 1.2, [1, .88, .62], "noor"], spark=[[0.48, 0.62, 0.16, 18, "255,230,170", PULSE, 0.62]]))
