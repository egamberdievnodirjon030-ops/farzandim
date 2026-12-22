"""Rolli lavhalar foni: Qur'on o'qiladigan xontaxta — baxmal ustida mis shamdon va yonib turgan sham.

Kitobning o'zini ilova (src/mushaf) jonli chizadi; bu yerda uning ostidagi stol va yorug'lik manbai.
"""
from props import *


def candle(h=0.04, r=0.0165, power=5, lit="fire"):
    """Erigan sham: chuqurlashgan tepasi, oqib qotgan tomchilar, pilik va alanga"""
    wax = plain("#eadfc6", 0.38, sss=0.16, ssss=0.004, bump=0.12, bs=90, coat=0.25)
    prof = [(0, 0), (r * 1.02, 0), (r, h * 0.3), (r * 0.985, h * 0.8), (r * 0.97, h * 0.96), (r * 0.9, h * 1.0), (r * 0.8, h * 0.985), (r * 0.6, h * 0.9), (r * 0.25, h * 0.86), (0, h * 0.86)]
    o = [lathe(spline(prof, 7), wax, 96, "wax", wob=0.02)]
    pool = lathe([(0, h * 0.9), (r * 0.62, h * 0.9)], glass("#ffe7b8", 0.02), 48, "pool")
    pool.visible_shadow = False
    o.append(pool)
    rn = random.Random(7)
    for i in range(9):
        a = i / 9 * 6.283 + rn.uniform(-0.25, 0.25)
        l = rn.uniform(0.25, 0.85) * h
        q = rn.uniform(0.0011, 0.0021)
        P = [(math.cos(a + 0.05 * math.sin(j)) * (r * (0.93 if j == 0 else 1.0)), math.sin(a + 0.05 * math.sin(j)) * (r * (0.93 if j == 0 else 1.0)), h * 0.985 - l * j / 5) for j in range(6)]
        o.append(tube(P, q, wax, res=5, radii=[0.8, 0.75, 0.75, 0.85, 1.15, 1.0]))
    o.append(tube([(0, 0, h * 0.84), (0.0006, 0, h * 0.95), (0.0022, 0, h * 1.07)], 0.00085, plain("#15100c", 0.95), res=4))
    o += flame((0.0018, 0, h * 1.02), 0.9, lit, power, "#ffc286")
    return group("candle", o)


def shamdon(power=5):
    """Mis shamdon: keng tarelka, tishli gardish, halqa dasta"""
    m = metal("#c08a3e", 0.24, 0.1, 0.35)
    o = [lathe(shell(spline([(0, 0.0016), (0.02, 0.0016), (0.034, 0.003), (0.041, 0.0075), (0.045, 0.0105), (0.0475, 0.0108)], 7), 0.0013), m, 128, "tray")]
    o.append(lathe(spline([(0.0475, 0.0098), (0.0488, 0.0112), (0.0475, 0.0126), (0.0462, 0.0112)], 5), m, 128))
    b = lathe([(0.0013 * math.sin(math.pi * i / 8), -0.0013 * math.cos(math.pi * i / 8)) for i in range(9)], m, 14)
    for i in range(48):  # gardishdagi munchoqlar
        a = i / 48 * 6.283
        o.append(dup(b, (math.cos(a) * 0.0425, math.sin(a) * 0.0425, 0.0098)))
    o.append(lathe(shell(spline([(0.0135, 0.003), (0.0185, 0.004), (0.0172, 0.008), (0.0186, 0.013), (0.0205, 0.0155)], 6), 0.0011), m, 96))
    ring = [(0.0475 + 0.0125 + 0.0125 * math.cos(t), 0, 0.0125 + 0.0105 * math.sin(t)) for t in np.linspace(0, 6.283, 28, endpoint=False)]
    o.append(tube(ring, 0.0019, m, res=5, cyclic=True, smooth_pts=False))
    o.append(T(candle(power=power), (0, 0, 0.0035)))
    return group("lamp", o)


def stol(lamp, tas, w=0.62, d=0.9, y=0.0):
    table("dark", sz=3.0)
    v = fabric("#330105", "#470409", 900, 0.4, 0.04, 0.95)
    c = cloth_drape(w, d, v, 0.0034, 5, nx=260, freq=7.0)
    T(c, (0, y, 0.0005))
    g = metal("#c9983f", 0.4, 0.25, 0.2)
    for q in (0.0, 0.007):  # zar jiyak
        e = 0.012 + q
        P = [(-w / 2 + e, y - d / 2 + e, 0.0042), (w / 2 - e, y - d / 2 + e, 0.0042), (w / 2 - e, y + d / 2 - e, 0.0042), (-w / 2 + e, y + d / 2 - e, 0.0042)]
        L = []
        for a, b in zip(P, P[1:] + P[:1]):
            L += [tuple(V(a).lerp(V(b), i / 60)) for i in range(60)]
        tube([(x + 0.0004 * math.sin(i * 1.9), yy + 0.0004 * math.cos(i * 1.7), z + 0.0004 * math.sin(i * 0.9)) for i, (x, yy, z) in enumerate(L)], 0.0011 if q else 0.0018, g, res=3, cyclic=True, smooth_pts=False)
    T(shamdon(), lamp, (0, 0, 24))
    T(beads(loop(0.05, 0.034), 33, 0.0046, plain("#2a0c05", 0.16, coat=0.8)), tas[:3], (0, 0, tas[3]))
    world("#1c2a44", 0.3)
    area((-0.9, 0.9, 1.0), (0, 0, 0), 0.7, 0.5, "#8fb0ea")


@scene("m-mushaf", size=(1080, 1560), spp=22)
def _():
    stol((0.0, 0.565, 0.003), (-0.125, 0.6, 0.004, 24), w=0.6, d=1.1, y=0.18)
    a = math.radians(50)
    h = 0.42
    camera((0, 0, h), (0, math.cos(a), h - math.sin(a)), 36 / (2 * 0.404), (0, 0.55, 0.03), 11)
    return dict(fit="", key=0.022, noframe=True, T=16, L=dict(fire="f"), fx=dict(dust=0.35))


@scene("m-mushaf-w", size=(1600, 1000), spp=22)
def _():
    stol((-0.315, 0.56, 0.003), (0.37, 0.55, 0.004, -30), w=1.05, d=0.8, y=0.3)
    a = math.radians(50)
    h = 0.5
    camera((0, 0, h), (0, math.cos(a), h - math.sin(a)), 36 / (2 * 0.62), (-0.36, 0.5, 0.03), 11)
    return dict(fit="", key=0.022, noframe=True, T=16, L=dict(fire="f"), fx=dict(dust=0.35))
