"""Bosh lavhalar: Madina hayoti, kun vaqtiga qarab yoritilgan (tik kadr)"""
from props import *
from sc_c import palm_twig, spoon
from sc_d import cloth_heap, lid, petal, rose, striped, vase_flowers
from sc_f import desert, footprints

TOD6 = ("fajr", "morning", "noon", "asr", "maghrib", "isha")
LIT = {"fajr": 0.8, "morning": 0.0, "noon": 0.0, "asr": 0.0, "maghrib": 1.0, "isha": 1.0}
SIZE = (864, 1080)


def main(_id, tods=TOD6):
    """Lavha: tods bo'yicha har biri alohida kalit bilan ro'yxatga olinadi"""

    def deco(fn):
        for t in tods:
            k = "m-%s" % _id if len(tods) == 1 else "m-%s--%s" % (_id, t)

            def build(t=t):
                d = fn(t)
                d.setdefault("T", 16)
                d.setdefault("noframe", True)
                return d

            scene(k, size=SIZE, spp=18)(build)
        return fn

    return deco


def out(tod, **o):
    m = light(tod, **o)
    m["lit"] = LIT[tod]
    return m


def L_(tod, **o):
    d = {}
    if LIT[tod]:
        d["fire"] = "f"
    d.update(o)
    return d


def cam(x=0.0, y=-1.6, z=1.55, tx=0.0, up=0.15, lens=27, focus=(0, 5, 1), fs=8, dist=10):
    camera((x, y, z), (tx, y + dist, z + up * dist), lens, focus, fs)


def lit(tod, name="fire"):
    return name if LIT[tod] else None


def lamp_if(tod, loc, h=0.34, power=22, s=1.0):
    k = LIT[tod]
    return T(lantern(h, power=power * k if k else 0.001, lit="fire"), loc)


# ── tashqi lavhalar ──────────────────────────────────────────────
@main("dawn", ("fajr",))
def _(tod):
    m = light("fajr", warm=(4, "#ffab62", 1.5, 2, 9), key=0.135)
    ground()
    uhud((60, 900, -8), 1700, 460, 175, 4)
    village("fire", 3, mts=False)
    H(-3.8, 9.0, 4.4, 4, 3.0, 16, 4, windows=1, lit="fire", stairs=True)
    H(4.4, 12.5, 4.6, 4, 2.8, -12, 5, windows=2, lit="fire")
    P(-1.5, 11.5, 6.4, 5, 3)
    P(2.5, 7.4, 5.2, 6, 7)
    P(1.0, 19, 6.8, 4, 9)
    T(jug(0.6, "red"), (-1.35, 4.6, gzv(-1.35, 4.6)))
    T(jug(0.45, "buff"), (-0.8, 4.4, gzv(-0.8, 4.4)))
    stones(90, -7, 7, 0.6, 9)
    cam(0.1, -1.8, 1.6, 0.1, 0.17)
    return merge(m, L=dict(fire="f"), fx=dict(wind=0.6, birds=[0.3, 7, 0.7], mist=[0.6, 0.18, [0.62, 0.48, 0.44]]))


@main("day")
def _(tod):
    m = out(tod)
    ground()
    village("fire" if LIT[tod] else None, 5)
    H(-4.0, 7.4, 4.6, 4.2, 3.0, 18, 1, windows=1, lit=lit(tod), stairs=True)
    H(4.5, 9.4, 4.8, 4.2, 3.2, -14, 6, windows=2, lit=lit(tod))
    P(1.9, 5.6, 5.6, 7, 3)
    P(-1.2, 14, 6.8, 5, 8)
    P(5.6, 15, 6.4, 5, 11)
    tree(3.0, (-1.1, 10.5, gzv(-1.1, 10.5)), 0.9, 7)
    T(jug(0.62, "red"), (-1.5, 4.6, gzv(-1.5, 4.6)))
    T(basket(0.3, 0.22), (-0.8, 4.3, gzv(-0.8, 4.3)))
    bush(0.4, (2.6, 4.3, 0.2), 4)
    stones(90, -7, 7, 0.6, 9)
    cam(0.1, -1.7, 1.6, 0.05, 0.16)
    return merge(m, L=L_(tod), fx=dict(wind=1.0, birds=[0.24, 7, 0.8] if tod not in ("isha", "fajr") else None))


@main("dusk", ("maghrib",))
def _(tod):
    m = light("maghrib", key=0.135)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village("fire", 7, mts=False)
    H(4.0, 7.6, 4.8, 4.2, 3.0, -16, 1, windows=2, lit="fire")
    H(-4.8, 11, 4.8, 4.2, 3.2, 14, 3, windows=2, lit="fire")
    P(-2.2, 6.0, 5.6, 7, 5)
    P(-0.4, 15, 7.0, 5, 8)
    P(3.0, 13, 6.4, 5, 2)
    drape(mat_rug("rug1", 1.7, 1.1, 0.01), 0.2, 3.6, 8)
    T(plate(0.17, 0.034, "white"), (0.1, 3.6, gzv(0.1, 3.6) + 0.016))
    T(dates(10, 0.1, 4, layers=2), (0.1, 3.6, gzv(0.1, 3.6) + 0.026))
    T(jug(0.36, "red"), (0.55, 3.85, gzv(0.55, 3.85) + 0.014))
    T(cup(0.05, 0.1, "buff", fill="water"), (0.42, 3.45, gzv(0.42, 3.45) + 0.014))
    T(lantern(0.36, power=20), (-0.38, 3.8, gzv(-0.38, 3.8) + 0.014))
    stones(70, -7, 7, 0.6, 9)
    cam(0.0, -1.5, 1.6, 0.0, 0.15)
    return merge(m, L=dict(fire="f"), fx=dict(wind=0.6, birds=[0.22, 7, 0.8], stars=0.3, hor=0.5))


@main("night", ("isha",))
def _(tod):
    m = light("isha", key=0.056)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village("fire", 2, mts=False)
    masjid((0.3, 15.5, -0.3), 0, 5, lit="fire", s=0.95)
    H(-5.4, 8.4, 4.4, 4, 2.9, 20, 1, windows=1, lit="fire")
    H(5.6, 9.4, 4.4, 4, 2.8, -20, 4, windows=1, lit="fire")
    P(-2.4, 7.2, 5.8, 6, 5)
    P(3.0, 11, 6.2, 5, 8)
    moonball((17.0, 80, 60.5), 3.3, (0.55, 0.62, 0.1), 9, "moon")  # bosh sahifada matn chapda — oy o'ng tepada
    drape(mat_rug("mat3", 0.9, 1.4, 0.01), 0.5, 3.4, -6)
    T(lantern(0.36, power=18), (-0.35, 3.7, 0.05))
    stones(70, -7, 7, 0.6, 9)
    cam(0.0, -1.7, 1.6, 0.0, 0.18)
    return merge(m, L=dict(fire="f", moon=[0, 0.75, 0.5, 1.05, 1, 0.75]), fx=dict(wind=0.4, stars=1.25, hor=0.46, milky=0.7))


@main("water")
def _(tod):
    m = out(tod)
    ground()
    village(lit(tod), 4)
    well((0.0, 5.2, gzv(0, 5.2)), 1.2)
    T(jug(0.62, "red"), (-1.35, 4.3, gzv(-1.35, 4.3)))
    T(jug(0.48, "buff"), (-1.0, 3.85, gzv(-1.0, 3.85)))
    T(bowl(0.2, 0.1, "red"), (1.15, 3.95, gzv(1.15, 3.95)))
    T(liquid(0.18, 0.075, "water"), (1.15, 3.95, gzv(1.15, 3.95)))
    T(waterskin(), (1.55, 4.5, gzv(1.55, 4.5)), (0, 0, 20))
    P(-2.6, 7.4, 5.8, 6, 3)
    P(2.9, 8.6, 6.2, 5, 7)
    P(0.8, 14, 6.6, 5, 9)
    H(-5.2, 13, 4.8, 4, 3.0, 12, 4, windows=1, lit=lit(tod))
    lamp_if(tod, (-0.55, 4.0, gzv(-0.55, 4.0)))
    drops(60, lambda r: (r.gauss(0.9, 0.3), r.gauss(3.9, 0.2)), 0.05, 0.003, 0.008)
    r = random.Random(2)
    gm = leaf("#4c7a2c", "#93b055", 0.5, 0.4)
    grass(lambda q: (lambda a, d: (math.cos(a) * d, 5.2 + math.sin(a) * d))(q.uniform(0, 6.28), q.uniform(1.0, 1.6)), 1300, 0.16, gm, w=0.004, zfn=gzv)
    stones(70, -7, 7, 0.6, 9)
    cam(0.05, -1.5, 1.65, 0.0, 0.145)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, water=1, birds=[0.22, 6, 0.8] if tod not in ("isha", "fajr") else None))


@main("masjid")
def _(tod):
    m = out(tod)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village(lit(tod), 6, mts=False)
    masjid((0.0, 11.2, -0.12), 0, 6, lit=lit(tod), s=1.12)
    P(-4.4, 8.2, 6.4, 5, 3)
    P(4.5, 8.8, 6.8, 5, 7)
    P(-7.4, 14, 7.0, 4, 5)
    P(6.8, 15, 7.2, 4, 8)
    T(jug(0.6, "red"), (1.75, 4.6, gzv(1.75, 4.6)))
    T(jug(0.45, "buff"), (2.2, 4.4, gzv(2.2, 4.4)))
    box(0.9, 0.5, 0.36, stone("#8d8070", "#c4b7a1", 1.6), 0.04, (-1.7, 4.9, gzv(-1.7, 4.9) + 0.12))
    if LIT[tod]:
        T(lantern(0.36, power=22 * LIT[tod]), (-1.7, 4.85, gzv(-1.7, 4.9) + 0.3))
    stones(90, -7, 7, 0.6, 9)
    cam(0.0, -2.0, 1.7, 0.0, 0.16, 26)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, birds=[0.2, 8, 0.8] if tod != "isha" else None))


@main("home")
def _(tod):
    m = out(tod)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village(lit(tod), 8, mts=False)
    H(0.35, 8.0, 5.6, 4.2, 3.2, 0, 1, windows=1, lit=lit(tod), open_=70 if LIT[tod] else 24, doorx=-0.7)
    if LIT[tod]:
        area((-0.4, 6.4, 1.5), (-0.4, 2.6, 0.0), 0.8, 34 * LIT[tod], "#ffd08a", "fire", sy=1.7)
    P(-3.3, 6.2, 5.8, 6, 3)
    P(4.4, 9.4, 6.4, 5, 7)
    T(jug(0.6, "red"), (1.2, 5.35, gzv(1.2, 5.3)))
    T(jug(0.44, "buff"), (1.7, 5.2, gzv(1.7, 5.2)))
    T(basket(0.27, 0.2), (0.6, 5.0, gzv(0.6, 5.0)))
    T(sandal(), (-0.45, 4.9, gzv(-0.45, 4.9) + 0.02), (0, 0, 6), 1.2)
    T(sandal(right=False), (-0.66, 4.92, gzv(-0.66, 4.92) + 0.02), (0, 0, -3), 1.2)
    bush(0.42, (-1.9, 5.2, 0.22), 4)
    stones(80, -7, 7, 0.6, 7)
    cam(0.1, -1.8, 1.6, 0.05, 0.14)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, birds=[0.18, 6, 0.8] if tod not in ("isha", "fajr") else None))


@main("journey")
def _(tod):
    m = desert(tod)
    tent((-2.5, 9.4, -0.1), 24, 1.0, lit=lit(tod))
    if tod in ("isha", "fajr", "maghrib"):
        T(campfire(1.05, power=80 * LIT[tod], flames=4), (0.5, 7.4, 0.0))
    footprints([(0.7 + 0.9 * math.sin(i * 0.22) + i * 0.05, 1.6 + i * 0.75) for i in range(26)])
    T(saddle(1.0), (-1.15, 4.5, 0.0), (0, 0, 40))
    T(waterskin(), (-0.35, 4.2, 0.02), (0, 0, -20))
    P(3.2, 12, 6.0, 6, 5)
    P(4.6, 14, 6.6, 5, 8)
    cam(0.1, -1.6, 1.6, 0.1, 0.16)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, dust=0.6, ember=[0.543, 0.745, 10] if LIT[tod] else None, birds=[0.2, 7, 0.7] if not LIT[tod] else None))


@main("garden")
def _(tod):
    m = out(tod)
    meadow(y0=0.4, y1=15, x=7, n=20000, flowers=46, h=0.15, keep=lambda a, b: abs(a - 0.2) > 0.62)
    T(grid(1.5, 26, 80, 500, lambda x, y: -0.1 * np.exp(-(x / 0.36) ** 4) + (fbm(x * 4, y * 4, 4, 3) - 0.5) * 0.05 + 0.08, sand("#6d5232", "#a98254", 0.05, 2)), (0.2, 11, 0))
    box(0.72, 25, 0.02, water("#9fc8c0", 0.08, 8, 0), 0, (0.2, 11, 0.045))
    for i in range(6):
        for s in (-1, 1):
            P(0.2 + s * (2.1 + 0.12 * i), 4.4 + i * 3.0, 5.2 + 0.4 * ((i + (s > 0)) % 3), 5, i * 2 + (s > 0), 28)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    T(basket(0.3, 0.24), (-0.95, 3.6, 0.06))
    T(dates(26, 0.2, 5, layers=3), (-0.95, 3.6, 0.17))
    lamp_if(tod, (1.15, 3.7, 0.08), 0.36, 26)
    cam(0.05, -1.5, 1.55, 0.1, 0.14)
    return merge(m, L=L_(tod), fx=dict(wind=1.0, water=1.4, birds=[0.24, 6, 0.8] if tod not in ("isha", "fajr") else None, ray=[0.1, -0.02, 0.16, 1.2, [1, .88, .62]] if tod in ("morning", "asr") else None))


@main("market")
def _(tod):
    m = out(tod)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    H(-4.6, 6.4, 5.4, 4.2, 3.1, 80, 1, windows=1, lit=lit(tod))
    H(4.7, 7.2, 5.4, 4.2, 3.0, -80, 4, windows=1, lit=lit(tod))
    H(-1.6, 17, 5.0, 4, 3.2, 6, 6, windows=2, lit=lit(tod))
    H(4.0, 19, 5.0, 4, 2.9, -6, 7, windows=1, lit=lit(tod))
    wd = wood("#4b2e18", "#8a5f37", 1, "Z", 0.7, 0.5)
    gs = ["#d9b36a", "#b5763a", "#e4d6b0", "#8a4a26", "#c98a3c"]
    for k, (sx, y0, c) in enumerate(((-1, 4.3, "#7c3527"), (1, 5.2, "#2f6650"), (-1, 8.2, "#c39b4f"), (1, 9.2, "#7c3527"))):
        x = sx * 2.0
        for a in (-0.9, 0.9):
            tube([(x - sx * 0.55, y0 + a, 0), (x - sx * 0.55, y0 + a, 2.0)], 0.035, wd, res=5, smooth_pts=False)
        aw = hanging("rido", striped(c, "#efe0bf", 7), 2.1, 1.5, k + 3, 0.03)
        T(aw, (x - sx * 0.62, y0, 1.98), (-68, 0, sx * -90 + 180))
        box(0.75, 1.75, 0.06, wood("#5c391d", "#a3713f", 1.4, "Y", 0.5), 0.01, (x, y0, 0.62))
        for a in (-0.7, 0.7):
            box(0.6, 0.08, 0.6, wood("#5c391d", "#a3713f", 1.4, "Z", 0.5), 0.01, (x, y0 + a, 0.3))
        for i in range(3):
            if k % 2:
                T(basket(0.2, 0.16), (x, y0 - 0.55 + i * 0.55, 0.65))
                T(heap(0.17, 0.08, gs[(i + k) % 5], i + 1, 500), (x, y0 - 0.55 + i * 0.55, 0.76))
            else:
                T(bowl(0.19, 0.12, "red"), (x, y0 - 0.55 + i * 0.55, 0.65))
                T(heap(0.165, 0.09, gs[(i + k + 2) % 5], i + 1, 500), (x, y0 - 0.55 + i * 0.55, 0.735))
        T(sack(0.6, 0.23, c=gs[k], seed=k), (x - sx * 0.75, y0 - 0.5, 0.0))
    T(scales(0, 1.1), (-1.72, 4.9, 0.65), (0, 0, 60))
    if LIT[tod]:
        for sx, y in ((-1, 4.3), (1, 5.2), (-1, 8.2)):
            T(lantern(0.32, power=26 * LIT[tod]), (sx * 1.6, y, 1.45))
    P(0.6, 14, 6.6, 5, 3)
    stones(70, -4, 4, 0.6, 9)
    cam(0.0, -1.4, 1.65, 0.0, 0.12, 26)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, dust=0.5, birds=[0.16, 6, 0.8] if tod not in ("isha", "fajr") else None))


@main("road")
def _(tod):
    m = out(tod)
    ground()
    T(grid(3.4, 30, 180, 560, lambda x, y: (fbm(x * 4, y * 4, 4, 5) - 0.5) * 0.04 + 0.05, sand("#a57f50", "#d3ae7b", 0.1, 1.5)), (0, 13, 0))
    for i, (s, y, h, w) in enumerate(((-1, 4.6, 2.9, 1), (1, 6.0, 3.3, 2), (-1, 9.8, 3.4, 2), (1, 11.6, 2.9, 1), (-1, 15.4, 3.0, 1), (1, 17.4, 3.4, 2))):
        H(s * 4.05, y, 5.2, 4.4, h, -s * (89 - i), i + 1, windows=w, lit=lit(tod), stairs=(i == 2))
    uhud((60, 900, -8), 1700, 460, 165, 4)
    P(0.9, 20, 6.8, 5, 3)
    P(-0.9, 25, 7.0, 4, 8)
    P(1.45, 8.6, 6.0, 6, 5)
    T(jug(0.5, "red"), (-1.5, 3.3, 0.06))
    T(jug(0.4, "buff"), (-1.55, 3.9, 0.06))
    T(basket(0.24, 0.18), (1.5, 4.1, 0.06))
    bush(0.35, (1.6, 5.2, 0.2), 5)
    if LIT[tod]:
        for s, y in ((-1, 5.2), (1, 7.6), (-1, 10.4)):
            tube([(s * 1.86, y, 1.95), (s * 1.5, y, 1.98)], 0.02, wood("#3d2616", "#7a5230"), smooth_pts=False)
            T(lantern(0.34, power=34 * LIT[tod]), (s * 1.52, y, 1.58))
    stones(60, -1.7, 1.7, 0.6, 9, 0.01, 0.05)
    cam(0.0, -1.7, 1.6, 0.0, 0.14, 26)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, birds=[0.18, 6, 0.8] if tod not in ("isha", "fajr") else None))


@main("rain", ("noon",))
def _(tod):
    from sc_f import rainlight
    rainlight()
    T(grid(16, 20, 520, 640, lambda x, y: (fbm(x * 0.9, y * 0.9, 5, 3) - 0.5) * 0.24, sand("#4d3825", "#7b5e40", 0.05, 2)), (0, 8, 0.0))
    ground(120, 130, sand("#5d462f", "#8a6b4a", 0.1, 0.8), fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    box(16, 20, 0.02, water("#8fa9a4", 0.08, 9, 0), 0, (0, 8, -0.03))
    masjid((0.2, 12.6, -0.2), 0, 5, lit="fire", s=1.05)
    P(-3.6, 8.0, 6.2, 7, 3)
    P(3.9, 9.2, 6.6, 7, 8)
    H(-6.0, 13, 4.6, 4, 2.9, 14, 1, lit="fire", windows=1)
    r = random.Random(3)
    gm = leaf("#3f7a2a", "#8fc255", 0.35, 0.5)
    grass(lambda q: (q.gauss(1.5, 0.4), q.gauss(3.6, 0.5)), 1500, 0.15, gm, w=0.005)
    T(jug(0.55, "red"), (-1.3, 4.3, 0.02))
    T(bowl(0.24, 0.12, "buff"), (-0.7, 3.9, 0.02))
    T(liquid(0.22, 0.095, "water"), (-0.7, 3.9, 0.02))
    cam(0.0, -1.7, 1.6, 0.0, 0.15)
    return dict(key=0.14, haze=("#95a2ae", 120, 0.6, False, 1.0), L=dict(fire="f"), fx=dict(rain=1.0, water=2.2, wind=1.3, mist=[0.52, 0.3, [0.6, 0.65, 0.7]], drop=[[0.18, 0.885, 0.885, 1.1, 2.6], [0.41, 0.9, 0.9, 1.4, 2.8], [0.34, 0.862, 0.862, 0.9, 2.2], [0.565, 0.894, 0.894, 1.7, 2.4], [0.1, 0.93, 0.93, 1.3, 2.8], [0.377, 0.822, 0.822, 1.6, 1.1], [0.53, 0.935, 0.935, 1.9, 2.6]]))


@main("moon", ("maghrib",))
def _(tod):
    m = light("maghrib", key=0.1)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village("fire", 3, mts=False)
    masjid((1.4, 16, -0.3), -4, 5, lit="fire", s=0.95)
    H(-4.0, 8.0, 4.6, 4, 2.9, 16, 1, windows=1, lit="fire", stairs=True)
    P(2.9, 7.4, 5.8, 7, 3)
    P(-1.4, 13, 6.2, 5, 8)
    moonball((-6.0, 80, 59), 4.2, (0.78, 0.5, 0.36), 12, "moon")
    stones(70, -8, 8, 1, 9)
    cam(0.1, -1.7, 1.6, 0.1, 0.19)
    return merge(m, L=dict(fire="f", moon=[0, 0.7, 0.5, 1, 1, 0.7]), fx=dict(wind=0.5, stars=0.7, hor=0.45))


@main("sport")
def _(tod):
    m = out(tod)
    yard()
    dunes(300, 300, 300, 10, 6, (0, 180, -7))
    uhud((60, 900, -8), 1700, 460, 165, 4)
    wd = wood("#4b2e18", "#8a5f37", 1, "Z", 0.7, 0.5)
    T(target(0.5), (0.35, 6.4, 1.15), (82, 0, -4))
    for s in (-1, 1):
        tube([(0.35 + s * 0.58, 6.8, -0.1), (0.35 + s * 0.18, 6.52, 1.85)], 0.036, wd, res=5, smooth_pts=False)
    tube([(0.35, 7.5, -0.1), (0.35, 6.52, 1.82)], 0.034, wd, res=5, smooth_pts=False)
    for i, (dx, dz) in enumerate(((0.02, 0.01), (-0.12, 0.09), (0.1, -0.14))):
        T(arrow(0.72), (0.33 + dx, 5.66, 1.17 + dz + 0.03), (0, 2, 86 + i * 2))
    box(1.2, 0.5, 0.42, stone("#8d8070", "#c4b7a1", 1.6), 0.04, (-1.0, 4.2, 0.18))
    q = lathe(shell(spline([(0, 0), (0.06, 0), (0.07, 0.05), (0.075, 0.55)], 6), 0.005), plain("#6a3a1e", 0.55, bump=0.6, bs=50, coat=0.15), 40)
    ar = [T(arrow(0.72), ((i % 3 - 1) * 0.03, (i // 3 - 1) * 0.026, 0.83), (0, 90 + (i % 3 - 1) * 3, i * 40)) for i in range(7)]
    T(group("quiver", [q] + ar), (-0.75, 3.95, 0.4), (4, 6, 0))
    T(bow(1.5), (-1.45, 3.8, 0.0), (0, 0, 12))
    T(jug(0.34, "red"), (-1.25, 4.2, 0.4))
    P(3.4, 8.4, 6.0, 6, 3)
    P(-3.6, 9.4, 6.4, 5, 7)
    lamp_if(tod, (-0.25, 4.2, 0.02))
    cam(-0.05, -1.5, 1.55, -0.05, 0.13)
    return merge(m, L=L_(tod), fx=dict(wind=0.9, dust=0.4, birds=[0.2, 6, 0.8] if tod not in ("isha", "fajr") else None))


@main("animals")
def _(tod):
    m = out(tod)
    yard()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village(lit(tod), 9, mts=False)
    well((-1.45, 7.2, 0.0), 1.05)
    st = stone("#8d8070", "#c4b7a1", 1.6)
    t = box(1.5, 0.56, 0.34, st, 0.04, (0.55, 4.6, 0.15))
    c = box(1.28, 0.38, 0.3, st, 0.02, (0.55, 4.6, 0.25))
    b = t.modifiers.new("b", "BOOLEAN")
    b.object = c
    b.operation = "DIFFERENCE"
    b.solver = "EXACT"
    c.hide_render = True
    box(1.29, 0.39, 0.01, water("#a9d5cd", 0.06, 14, 1), 0, (0.55, 4.6, 0.26))
    dm = sand("#7d5a36", "#a47e50", 0.0, 5)
    r = random.Random(3)
    for i in range(20):
        x, y = -0.9 + i * 0.085 + r.gauss(0, 0.02), 3.2 + 0.04 * i + (0.1 if i % 2 else 0)
        for dx, dy, q in ((0, 0, 0.024), (-0.02, 0.03, 0.01), (0, 0.037, 0.01), (0.02, 0.03, 0.01)):
            T(lathe([(0, 0.0006), (q * 0.8, 0.0012), (q * 1.1, 0.005), (q * 1.4, 0.0)], dm, 14), (x + dy, y - dx, 0.013))
    T(bowl(0.17, 0.07, "red"), (-0.75, 4.0, 0.0))
    T(heap(0.15, 0.03, "#c9a35f", 2, 700), (-0.75, 4.0, 0.03))
    # hashak
    hm = leaf("#a98a3c", "#dcc06e", 0.6, 0.4)
    grass(lambda q: (q.gauss(1.75, 0.22), q.gauss(4.9, 0.16)), 2600, 0.24, hm, w=0.004, zfn=lambda x, y: 0.16 * math.exp(-((x - 1.75) ** 2 / 0.1 + (y - 4.9) ** 2 / 0.06)))
    P(2.6, 7.6, 5.8, 6, 3)
    P(-3.6, 9.6, 6.2, 5, 7)
    lamp_if(tod, (1.35, 4.2, 0.02))
    cam(0.0, -1.5, 1.6, 0.0, 0.14)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, water=1.2, birds=[0.2, 9, 0.7] if tod not in ("isha", "fajr") else None))


@main("miswak")
def _(tod):
    m = out(tod)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    lm = leaf("#5d7f33", "#a3bd5f", 0.45, 0.4)
    tree(3.7, (0.55, 7.6, gzv(0.55, 7.6)), 1.25, 9, leaves=24, leafm=lm, spread=44)
    tree(2.6, (-3.4, 11.5, gzv(-3.4, 11.5)), 1.1, 4, leaves=18, leafm=lm, spread=44)
    st = rough_box(1.5, 0.75, 0.5, stone("#8a7d6b", "#c9bca5", 1.6), amp=0.04, seed=3, n=20, cr=0.06, taper=0.05)
    T(st, (-0.35, 3.9, 0.0))
    T(cloth_drape(0.8, 0.5, fabric("#efe4cb", None, 170), 0.006, 5), (-0.35, 3.88, 0.505), (0, 0, 6))
    for i in range(6):
        T(miswak(0.34, 0.0135, i), (-0.5 + 0.02 * (i % 3), 3.8 + 0.035 * i, 0.525 + (0.022 if i > 3 else 0)), (0, 0, 8 + (i % 3) * 4))
    T(cup(0.065, 0.14, "red", fill="water"), (0.08, 3.95, 0.51))
    lamp_if(tod, (-0.85, 4.0, 0.5), 0.3)
    P(3.8, 13, 6.2, 5, 7)
    bush(0.4, (1.7, 4.6, 0.2), 5, leafm=lm)
    stones(110, -7, 7, 0.6, 10)
    cam(0.0, -1.0, 1.6, 0.05, 0.12)
    return merge(m, L=L_(tod), fx=dict(wind=1.1, birds=[0.2, 5, 0.7] if tod not in ("isha", "fajr") else None))


@main("clothing")
def _(tod):
    m = out(tod)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village(lit(tod), 4, mts=False)
    H(-5.0, 9.6, 4.8, 4, 3.0, 20, 4, windows=1, lit=lit(tod))
    wd = wood("#4b2e18", "#8a5f37", 1, "Z", 0.7, 0.5)
    for x in (-1.75, 1.75):
        put(tube([(0, 0, 0), (0.02, 0, 1.3), (0, 0, 2.75)], 0.045, wd, res=4), x, 5.2)
    tube([(-1.75 + 3.5 * i / 12, 5.2, 2.72 - 0.08 * math.sin(math.pi * i / 12)) for i in range(13)], 0.007, plain("#a98b5c", 0.9, bump=0.8, bs=120), res=3)
    T(hanging("shirt", fabric("#fdfaf3", None, 120, thin=True), 1.15, 1.45, 2, 0.14), (-0.82, 5.18, 2.66))
    T(hanging("rido", striped("#1f5a43", "#c9b06a"), 1.05, 1.55, 5, 0.15), (0.72, 5.18, 2.66))
    T(basket(0.3, 0.24), (0.35, 4.3, gzv(0.35, 4.3)))
    T(folded(0.42, 0.32, 4, fabric("#fbf8f0"), 0.035), (0.35, 4.3, gzv(0.35, 4.3) + 0.18))
    T(jug(0.5, "red"), (-1.1, 4.5, gzv(-1.1, 4.5)))
    lamp_if(tod, (1.15, 4.4, gzv(1.15, 4.4)))
    P(3.2, 8.2, 6.0, 6, 3)
    P(-1.8, 14, 6.6, 5, 7)
    stones(70, -7, 7, 0.6, 9)
    cam(0.0, -1.3, 1.6, 0.0, 0.14)
    return merge(m, L=L_(tod), fx=dict(wind=1.6, birds=[0.18, 6, 0.8] if tod not in ("isha", "fajr") else None))


# ── ichki lavhalar ───────────────────────────────────────────────
RKEY = dict(fajr=0.09, morning=0.18, noon=0.2, asr=0.17, maghrib=0.12, isha=0.075)


def inside(tod, wx=-0.05, wz=0.95, ww=0.95, wh=1.35, d=3.6, w=3.9, side="left", lamp=(1.05, 2.9, 1.7), wall="#ead8b6"):
    """Xona: orqa deraza (osmon ko'rinadi), yon tomondan quyosh nuri, kechqurun osma chiroq"""
    az = {"left": -72, "right": 72}[side]
    sn = dict(morning=(24, az, 13, "#ffd09a", 0.6), noon=(48, az, 13, "#fff0d8", 0.5), asr=(28, az, 13, "#ffd094", 0.6), maghrib=(9, az, 6, "#ff9850", 1.0), isha=(34, az * 0.24, 1.0, "#b9d0ff", 0.5), fajr=None)[tod]
    m = light(tod, sun=sn, key=RKEY[tod])
    hole = [(2.0, 0.95, 0.8, 1.2, 0.38)]
    room(w, d, 2.95, m=lime(wall, 1, 0.5), back=[(wx, wz, ww, wh, 0.38)], left=hole if side == "left" else (), right=hole if side == "right" else ())
    window(wx, wz, d, ww, wh)
    T(lattice(0.8, 1.2, wood("#3b2413", "#6e4a2b", 1.0, "Z", 0.6), k=5, t=0.018), (-w / 2 - 0.2 if side == "left" else w / 2 + 0.2, 2.0, 0.95), (0, 0, 90))
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    P(wx + 0.8, d + 5.0, 4.6, 6, 4)
    P(wx - 1.6, d + 9.0, 5.4, 5, 8)
    k = LIT[tod]
    if lamp and k:
        T(mosque_lamp("fire", 0.95, 40 * k), lamp)
    fill = dict(fajr=5, morning=26, noon=34, asr=22, maghrib=7, isha=2.4)[tod]
    area((1.2 if side == "left" else -1.2, -2.2, 2.2), (0, 2, 0.9), 1.6, fill, {"fajr": "#8fa8d8", "isha": "#7f98cc", "maghrib": "#ffb27a"}.get(tod, "#ffe8c8"))
    fx = dict(dust=0.9, wind=0.5)
    if sn and tod not in ("isha",):
        fx["ray"] = [0.0 if side == "left" else 1.0, 0.3, 0.2, 1.3, [1, 0.62, 0.34] if tod == "maghrib" else [1, 0.87, 0.62]]
    if tod == "isha":
        fx["stars"] = 1.0
        fx["hor"] = 0.7
    fx["cloud"] = None
    m["fx"] = {}
    return merge(m, fx=fx)


def icam(z=1.45, tz=1.0, lens=27, y=-2.1, x=0.0, focus=(0, 1.8, 0.3)):
    camera((x, y, z), (0, 2.6, tz), lens, focus, 7)


@main("meal")
def _(tod):
    m = inside(tod)
    T(mat_rug("rug1", 2.7, 2.0, 0.006), (0.0, 1.75, 0.005))
    T(cloth_drape(1.35, 0.95, fabric("#f1e6cf", None, 160), 0.005, 4), (0.0, 1.6, 0.016))
    y = 1.62
    if tod in ("fajr", "maghrib"):
        T(plate(0.2, 0.038, "white"), (0, y, 0.022))
        T(dates(14, 0.12, 4, layers=2), (0, y, 0.032))
        T(jug(0.34, "red"), (0.42, y + 0.18, 0.022), (0, 0, 20))
        T(bread(0.15, 3), (-0.42, y, 0.024), (0, 0, 20))
        T(bowl(0.11, 0.07, "buff"), (-0.2, y - 0.3, 0.022))
        T(liquid(0.1, 0.05, "milk" if tod == "fajr" else "soup"), (-0.2, y - 0.3, 0.022))
    elif tod == "morning":
        T(plate(0.18, 0.032, "white"), (-0.05, y, 0.022))
        T(bread(0.14, 2), (-0.05, y, 0.036))
        T(bowl(0.09, 0.055, "white"), (0.27, y - 0.12, 0.022))
        T(liquid(0.082, 0.04, "honey"), (0.27, y - 0.12, 0.022))
        T(jug(0.3, "white"), (0.42, y + 0.2, 0.022), (0, 0, 20))
        T(plate(0.11, 0.025, "red"), (-0.42, y - 0.1, 0.022))
        T(dates(8, 0.065, 4, layers=2), (-0.42, y - 0.1, 0.03))
    else:
        from sc_c import ricemeat
        T(plate(0.27, 0.045, "red"), (0, y, 0.022))
        T(ricemeat(0.19), (0, y, 0.034))
        T(bread(0.13, 3), (-0.45, y + 0.05, 0.024), (0, 0, 20))
        T(bread(0.13, 5), (0.45, y - 0.12, 0.024), (0, 0, 60))
        T(jug(0.34, "buff"), (0.44, y + 0.24, 0.022), (0, 0, 20))
    for i, (a, b) in enumerate(((-0.3, 0.26), (0.24, -0.32), (-0.42, -0.28))):
        T(cup(0.045, 0.09, "buff", fill="milk" if i % 2 else "water"), (a, y + b, 0.022))
    for i, (a, b, r_) in enumerate(((-1.15, 1.65, 90), (1.15, 1.65, 90), (-0.42, 2.45, 0), (0.42, 2.45, 0))):
        T(pillow(0.62, 0.5, 0.15, fabric(["#7c3527", "#2f6650", "#c39b4f", "#2f6650"][i])), (a, b, 0.012), (0, 0, r_))
    T(jug(0.5, "red"), (-1.55, 3.2, 0))
    icam(1.5, 0.93)
    return merge(m, L=L_(tod), fx=dict(steam=[[0.5, 0.692, 0.2, 0.2, [0.7, 0.66, 0.6]]] if tod in ("noon", "asr", "isha") else None))


@main("family")
def _(tod):
    m = inside(tod, side="right", lamp=(0.0, 2.3, 1.85), wall="#efdcbc")
    T(mat_rug("rug2", 2.7, 2.1, 0.006), (0.0, 1.8, 0.005))
    for i, (a, b, r_, c) in enumerate(((-1.2, 1.9, 90, "#7c3527"), (1.2, 1.9, 90, "#2f6650"), (0.0, 2.75, 0, "#c39b4f"))):
        T(pillow(0.8, 0.62, 0.18, fabric(c)), (a, b, 0.012), (0, 0, r_))
        T(pillow(0.7, 0.38, 0.17, fabric("#e4d3ae")), (a * 1.27, b + (0.33 if i == 2 else 0), 0.2), (54, 0, [90, -90, 0][i]))
    box(0.8, 0.5, 0.2, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.012, (0, 1.85, 0.11))
    T(plate(0.13, 0.03, "white"), (0.0, 1.85, 0.21))
    for i in range(4):
        T(apple(*(("#a8322a", "#d96a4a") if i % 2 else ("#7fa82e", "#c9d46a")), r=0.042), (math.cos(i * 1.57) * 0.052, 1.85 + math.sin(i * 1.57) * 0.052, 0.225))
    for a in (-0.27, 0.27):
        T(cup(0.045, 0.075, "white", fill="milk"), (a, 1.8, 0.21))
    T(wood_blocks(), (-0.5, 1.15, 0.012), None, 1.6)
    T(cradle(), (1.15, 3.05, 0.0), (0, 0, 80), 0.95)
    T(vase_flowers(), (-1.5, 3.25, 0.0), None, 1.7)
    icam(1.5, 0.95)
    return merge(m, L=L_(tod))


@main("drink")
def _(tod):
    win_wall(wx=0.0, wz=0.62, ww=1.0, wh=1.75, y=1.25, h=3.2, lat=False)
    m = light(tod, sun=dict(morning=(26, 118, 7, "#ffd09a", 0.6), noon=(52, 122, 7, "#fff0d8", 0.5), asr=(28, -118, 7, "#ffd094", 0.6), maghrib=(6, -70, 3, "#ff9850", 1.0), isha=(38, -30, 0.7, "#b9d0ff", 0.5), fajr=None)[tod], key=dict(fajr=0.1, morning=0.2, noon=0.23, asr=0.2, maghrib=0.13, isha=0.07)[tod])
    box(5, 2.2, 0.08, wood("#4e3019", "#93653a", 1.1, "X", 0.5, 0.25), 0.006, (0, 0.55, 0.42))
    T(cloth_drape(0.62, 0.42, fabric("#efe4cb", None, 210), 0.005, 4), (0.02, 0.28, 0.462), (0, 0, 4))
    T(jug(0.34, "red"), (-0.15, 0.42, 0.466), (0, 0, 16))
    T(cup(0.05, 0.11, "buff", fill="water", lv=0.84), (0.12, 0.24, 0.466))
    T(cup(0.042, 0.085, "red", fill="milk"), (0.02, 0.12, 0.466))
    T(plate(0.075, 0.02, "white"), (0.25, 0.38, 0.466))
    T(dates(6, 0.045, 4, layers=2), (0.25, 0.38, 0.472))
    drops(40, lambda r: (r.gauss(0.1, 0.12), r.gauss(0.12, 0.05)), 0.4665, 0.0012, 0.004)
    lamp_if(tod, (0.36, 0.62, 0.46), 0.3, 10)
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    P(-0.9, 8, 5.6, 6, 4)
    P(1.1, 11, 6.2, 5, 8)
    H(3.0, 16, 4.6, 4, 2.9, -10, 3, windows=1, lit=lit(tod))
    area((-1.3, -0.9, 1.9), (0, 0.4, 0.6), 0.6, dict(fajr=3, morning=20, noon=24, asr=18, maghrib=6, isha=2)[tod], "#ffe2ba" if tod not in ("isha", "fajr") else "#9db4e4")
    camera((0.02, -0.95, 1.02), (0.02, 0.7, 0.86), 33, (0, 0.25, 0.55), 5.5)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, dust=0.5, water=0.5, stars=1.0 if tod == "isha" else None, hor=0.6))


@main("health")
def _(tod):
    from sc_f import jar as _j
    win_wall(wx=-0.05, wz=0.66, ww=0.95, wh=1.7, y=1.25, h=3.2, lat=False, m=lime("#e2d6b8", 1, 0.5))
    m = light(tod, sun=dict(morning=(26, 118, 7, "#ffd09a", 0.6), noon=(52, 122, 7, "#fff0d8", 0.5), asr=(28, -118, 7, "#ffd094", 0.6), maghrib=(6, -70, 3, "#ff9850", 1.0), isha=(38, -30, 0.7, "#b9d0ff", 0.5), fajr=None)[tod], key=dict(fajr=0.1, morning=0.2, noon=0.23, asr=0.2, maghrib=0.13, isha=0.07)[tod])
    box(5, 2.2, 0.08, wood("#4e3019", "#93653a", 1.1, "X", 0.5, 0.25), 0.006, (0, 0.55, 0.42))
    T(jar(0.17, 0.06), (-0.2, 0.42, 0.46))
    T(plate(0.09, 0.02, "white"), (0.02, 0.22, 0.46))
    T(honeycomb(), (0.02, 0.22, 0.472), (0, 0, 20))
    T(mortar(0.12), (0.2, 0.42, 0.46))
    T(herbs(), (-0.33, 0.18, 0.46), (0, 0, 30))
    T(bowl(0.055, 0.032, "white"), (0.27, 0.2, 0.46))
    T(heap(0.046, 0.022, "#1d1a18", 2, 320), (0.27, 0.2, 0.473))
    T(attar(0.12, "#7f8f2f"), (0.02, 0.55, 0.46))
    T(attar(0.1, "#8a3a1a"), (0.34, 0.5, 0.46))
    T(vase_flowers(), (-0.42, 0.66, 0.46), None, 0.9)
    lamp_if(tod, (0.42, 0.72, 0.46), 0.3, 10)
    ground(120, 130, fn=lambda x, y: gz(x, y) * 0.4 - 0.4)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    tree(3.4, (0.9, 8, 0), 1.0, 6)
    P(-1.2, 10, 6.0, 5, 8)
    area((-1.3, -0.9, 1.9), (0, 0.4, 0.6), 0.6, dict(fajr=3, morning=20, noon=24, asr=18, maghrib=6, isha=2)[tod], "#ffe2ba" if tod not in ("isha", "fajr") else "#9db4e4")
    camera((0.02, -0.95, 1.05), (0.0, 0.7, 0.86), 33, (0, 0.3, 0.52), 5.5)
    return merge(m, L=L_(tod), fx=dict(wind=0.8, dust=0.5, stars=1.0 if tod == "isha" else None, hor=0.6))


@main("study")
def _(tod):
    m = out(tod)
    ground()
    uhud((60, 900, -8), 1700, 460, 165, 4)
    village(lit(tod), 3, mts=False)
    # Suffa: xurmo tomli soyabon
    pm = plain("#6b4c30", 0.95, bump=1.0, bs=26)
    for x in (-1.75, 1.75):
        for y in (3.6, 7.4):
            tube([(x, y, -0.1), (x + 0.02, y, 1.4), (x, y, 2.75)], 0.11, pm, res=6)
    b = beams(4.4, 4.4, 2.8, along="x", step=0.62)
    T(b, (0, 3.3, 0))
    T(wallpiece(4.6, 1.5, mudplaster(), [], n=40), (0, 7.8, 0))
    T(grid(4.6, 5.4, 60, 60, lambda x, y: x * 0 + 0.045, palm_mat()), (0, 5.4, 0.0))
    T(mat_rug("rug2", 2.6, 2.0, 0.01), (0.0, 5.0, 0.06))
    T(mushaf_on_rehal(1.8), (0.0, 4.9, 0.075))
    for i, (x, y) in enumerate(((-1.0, 5.1), (1.0, 5.1), (-0.55, 6.1), (0.55, 6.1))):
        T(pillow(0.6, 0.5, 0.15, fabric(["#7c3527", "#2f6650", "#c39b4f", "#e4d3ae"][i])), (x, y, 0.07), (0, 0, 90 if i < 2 else 0))
    for i in range(4):
        T(book(c=["#5a2414", "#1f5a43", "#2c3f63", "#6b4a1c"][i]), (0.75, 4.25, 0.07 + i * 0.036 * 1.7), (0, 0, 10 + 9 * i), 1.7)
    T(inkset(), (0.42, 4.25, 0.07), None, 1.7)
    T(scroll_(), (-0.65, 4.2, 0.07), (0, 0, 12), 1.6)
    if LIT[tod]:
        T(mosque_lamp("fire", 1.0, 40 * LIT[tod]), (0.0, 5.6, 1.7))
    P(3.4, 8.8, 6.4, 5, 7)
    P(-3.6, 9.6, 6.0, 5, 3)
    stones(60, -7, 7, 0.6, 3.2)
    cam(0.0, -0.9, 1.6, 0.0, 0.06, 26)
    return merge(m, L=L_(tod), fx=dict(wind=0.6, dust=0.7, birds=[0.12, 5, 0.6] if tod not in ("isha", "fajr") else None))


def scroll_():
    from sc_e import scroll_roll
    return scroll_roll(0.26)


@main("friday", ("noon",))
def _(tod):
    hall(3, 6, carpet="rug2", lit="fire", lamp_power=16, h=2.15)
    wd = wood("#4a2613", "#8c5530", 1.4, "X", 0.4, 0.2)
    o = []
    for i in range(3):
        o.append(box(0.72, 0.38, 0.26 * (i + 1), wd, 0.012, (0, i * 0.38, 0.13 * (i + 1))))
    for s in (-1, 1):
        o.append(tube([(s * 0.38, -0.1, 0.0), (s * 0.38, -0.1, 0.72)], 0.03, wd, res=6, smooth_pts=False))
        o.append(tube([(s * 0.38, 1.0, 0.7), (s * 0.38, 1.0, 1.7)], 0.03, wd, res=6, smooth_pts=False))
        o.append(tube([(s * 0.38, -0.1, 0.72), (s * 0.38, 1.0, 1.55)], 0.024, wd, res=6, smooth_pts=False))
    T(group("minbar", o), (0.95, 6.4, 0.0))
    T(mushaf_on_rehal(1.4), (-0.75, 3.0, 0.02), (0, 0, 16))
    sun(36, -72, 20, "#ffe2b4", 0.5, "sun")
    world("#c2c6c8", 0.55)
    camera((0.0, -0.9, 1.6), (0.0, 6, 1.75), 25, (0, 4, 1), 9)
    return dict(key=0.19, L=dict(sun=[0, 0.75, 0.5, 1.08, 1, 0.75], fire="f"), fx=dict(dust=1.1, ray=[0.0, 0.25, 0.16, 1.3, [1, .88, .64], "sun"]))


@main("quran", ("isha",))
def _(tod):
    m = inside("isha", wx=0.0, lamp=None, wall="#cdbb98")
    T(mat_rug("rug1", 2.4, 1.7, 0.006), (0.0, 1.7, 0.005))
    T(mushaf_on_rehal(2.2), (0.0, 1.55, 0.012))
    spot((0.0, 1.0, 2.6), (0, 1.55, 0.35), 34, "#ffe0a8", 24, 1.0, 0.06, "noor")
    T(lantern(0.42, power=26), (0.72, 1.75, 0.012))
    T(lantern(0.32, power=12), (-0.82, 2.05, 0.012))
    T(beads(loop(0.13, 0.1), 99, 0.0075), (-0.45, 1.15, 0.014))
    T(pillow(0.7, 0.5, 0.16, fabric("#2f6650")), (-1.2, 2.5, 0.01), (0, 0, 20))
    camera((0.0, -1.35, 1.35), (0, 2.6, 0.95), 29, (0, 1.55, 0.35), 5)
    return merge(m, key=0.082, L=dict(fire="f", noor=[0, 0.75, 0.5, 1.05, 1, 0.75]), fx=dict(dust=0.6, stars=1.0, hor=0.7, spark=[[0.5, 0.58, 0.2, 12, "255,226,160", [0, 1], 0.3]]))


@main("sleep", ("isha",))
def _(tod):
    m = inside("isha", wx=0.1, lamp=None, wall="#cfc2a8", side="right")
    T(mat_rug("kilim1", 2.3, 1.3, 0.006), (0.0, 1.0, 0.005))
    T(bed(1.15, 2.05), (0.0, 2.2, 0.01), (0, 0, 82))
    T(oil_lamp(power=7, s=1.8), (1.35, 2.7, 0.0), (0, 0, 210))
    T(jug(0.36, "red"), (-1.5, 2.9, 0))
    T(sandal(), (0.5, 1.0, 0.014), (0, 0, 30), 1.2)
    T(sandal(right=False), (0.32, 0.95, 0.014), (0, 0, 24), 1.2)
    camera((-0.1, -1.7, 1.45), (0, 2.6, 1.0), 28, (0, 2.0, 0.3), 7)
    return merge(m, key=0.072, L=dict(fire="f"), fx=dict(dust=0.4, stars=1.1, hor=0.8))
