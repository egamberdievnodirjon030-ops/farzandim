"""Kiyim, xushbo'ylik, uy, uyqu"""
from sets import *


def line_rope(x0, x1, y, z, sag=0.06, m=None):
    return tube([(x0 + (x1 - x0) * i / 12, y, z - sag * math.sin(math.pi * i / 12)) for i in range(13)], 0.006, m or plain("#a98b5c", 0.9, bump=0.8, bs=120), res=3)


def ground_flat(c1="#a88256", c2="#d2b083", s=50):
    return ground(s, s, mudplaster(c1, c2, True, 0.9), fn=lambda x, y: x * 0, n=4)


@scene("ongdan-boshlash")
def _():
    m = light("morning", key=0.2, sun=(24, 116, 6.5, "#ffd59b", 0.6))
    yard()
    box(1.9, 0.7, 0.12, stone("#8d8070", "#c4b7a1", 1.2), 0.02, (0, 1.95, 0.05))
    T(wallpiece(7, 2.6, mudplaster("#b89164", "#dcbf94"), [(0, 0.1, 0.95, 1.95, 0.35)], n=46), (0, 2.3, 0))
    T(plank_door(0.93, 1.9), (-0.46, 2.46, 0.12))
    T(sandal(), (0.13, 1.16, 0.0), (0, 0, 2), 1.35)
    T(sandal(right=False), (-0.13, 1.34, 0.0), (0, 0, -2), 1.35)
    area((0.35, 0.85, 1.2), (0.13, 1.16, 0), 0.16, 6, "#ffe6b0", "noor", spread=50)
    T(jug(0.4, "red"), (0.8, 2.0, 0.11))
    camera((0.02, -0.3, 1.05), (0.0, 1.45, 0.2), 38, (0.1, 1.16, 0.05), 5)
    return merge(m, fit="sandal", L=dict(noor=PULSE), fx=dict(cloud=None, dust=0.6))


@scene("ongdan-boshlash#1")
def _():
    table("mat", sz=6)
    niche_wall([(-0.52, 0.0, 0.82, 0.95, 0.38), (0.52, 0.0, 0.82, 0.95, 0.38)], 4, 2, lime("#e2d2b0", 1.2, 0.5), y=1.3)
    for g, x in ((0, -0.52), (1, 0.52)):
        for r_ in (0, 1):
            dy = 0.0 if (r_ if g == 0 else not r_) else 0.1
            T(sandal(right=bool(r_)), (x + (0.1 if r_ else -0.1), 1.0 + dy, 0.0), (0, 0, 0 if g == 0 else 180), 1.15)
            spot((x + (0.13 if r_ else -0.13), 0.75, 1.1), (x + (0.1 if r_ else -0.1), 1.02, 0.02), 13, "#ffdca4", 20, 0.8, 0.03, "s%d" % (g * 2 + (1 - r_ if g == 0 else r_)))
    area((-1.4, -0.2, 1.8), (0, 1, 0), 0.8, 16, "#cfe0ff")
    world("#6f81a3", 0.3)
    camera((0, -0.55, 1.1), (0, 1.1, 0.2), 38, (0, 1, 0.05), 7)
    return dict(fit="sandal", key=0.14, T=13, L={"s%d" % i: seq(4, i, 1, 0.06) for i in range(4)})


@scene("yangi-kiyim-duosi")
def _():
    room(3.6, 2.6, 2.6, m=lime("#ead8b6", 1, 0.5), left=[(1.2, 0.95, 0.7, 1.1, 0.38)])
    T(tube([(-1.0, 2.2, 1.98), (0, 2.2, 1.96), (1.0, 2.2, 1.98)], 0.02, wood("#4b2e18", "#8a5f37", 1, "X", 0.6), res=4))
    T(hanging("shirt", fabric("#fbf8f0", None, 150), 1.05, 1.35, 1, 0.03), (0.02, 2.14, 1.95))
    chest_ = T(chest(0.7, 0.42, 0.3, open_=0, fill=False), (0.95, 2.05, 0), (0, 0, -10))
    T(folded(0.4, 0.3, 3, fabric("#2f6650"), 0.03), (0.92, 2.0, 0.42), (0, 0, -6))
    T(turban(None, 0.12), (0.92, 2.0, 0.51))
    T(attar(0.13), (-0.85, 2.2, 0.0), None, 1.5)
    sun(30, -80, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.42)
    camera((-0.12, -1.5, 1.25), (0.1, 2.1, 1.05), 36, (0, 2.1, 1.2), 7)
    return dict(fit="garment chest turban", key=0.19, fx=dict(wind=0.7, dust=1.0, ray=[0.0, 0.05, 0.2, 1.3, [1, .85, .6]]))


@scene("oq-kiyim")
def _():
    m = light("morning", key=0.24, sun=(32, 118, 6.8, "#ffe0b0", 0.55))
    ground()
    village(None, 9)
    H(-5.8, 9.5, 4.4, 4, 2.9, 16, 4)
    for x in (-2.0, 2.0):
        put(tube([(0, 0, 0), (0.02, 0, 1.2), (0, 0, 2.5)], 0.045, wood("#4b2e18", "#8a5f37", 1, "Z", 0.7, 0.5), res=4), x, 5.0)
    line_rope(-2.0, 2.0, 5.0, 2.45, 0.1)
    T(hanging("shirt", fabric("#fdfaf3", None, 120, thin=True), 1.15, 1.45, 2, 0.16), (-0.85, 4.98, 2.38))
    T(hanging("rido", fabric("#fdfaf3", None, 120, thin=True), 1.05, 1.5, 5, 0.18), (0.8, 4.98, 2.38))
    P(4.4, 8.0, 5.6, 5, 2)
    stones(50, -7, 7, 1, 8)
    camera((0.1, 0.0, 1.35), (0, 6, 1.62), 30, (0, 5, 1.6), 7)
    return merge(m, fit="garment", fx=dict(wind=1.5, birds=[0.16, 5, 0.8]))


@scene("oq-kiyim#1")
def _():
    m = light("asr", key=0.2)
    yard()
    T(wallpiece(9, 2.9, mudplaster("#b89164", "#dcbf94"), [], n=50), (0, 4.0, 0))
    line_rope(-1.9, 1.9, 3.35, 2.12, 0.08)
    for s in (-1, 1):
        tube([(s * 1.9, 3.35, 2.12), (s * 1.9, 4.05, 2.16)], 0.03, wood("#4b2e18", "#8a5f37", 1, "Y", 0.7, 0.5))
    for i, x in enumerate((-0.72, 0.72)):
        T(hanging("rido", striped("#1f5a43", "#c9b06a" if i == 0 else "#e8dcc0"), 1.15, 1.5, 3 + i * 4, 0.12), (x, 3.32, 2.06))
    P(-3.0, 2.2, 4.8, 5, 7)
    T(basket(0.26, 0.2), (1.5, 2.9, 0))
    T(folded(0.4, 0.3, 3, fabric("#1f5a43"), 0.03), (1.5, 2.9, 0.14))
    camera((0.1, -0.6, 1.3), (0, 3.4, 1.22), 32, (0, 3.3, 1.2), 7)
    return merge(m, fit="garment basket", fx=dict(wind=1.4, cloud=None, dust=0.5))


@mat
def striped(c="#1f5a43", c2="#e8dcc0", k=9.0):
    """Yo'l-yo'l burd matosi"""
    n = N("fabric_s")
    u = n.t.nodes.new("ShaderNodeUVMap")
    s = n.n("SeparateXYZ", {0: u.outputs[0]})
    f = n.math("FRACT", n.math("MULTIPLY", s.outputs[0], k))
    st = n.ramp(f, [(0.0, 0.0), (0.7, 0.0), (0.71, 1.0), (0.77, 1.0), (0.78, 0.0), (0.86, 0.0), (0.87, 1.0), (0.89, 1.0), (0.9, 0.0)])
    v = n.n("TexWave", {"Vector": n.n("Mapping", {"Vector": u.outputs[0], "Scale": (160, 160, 1)}).outputs[0], "Scale": 1.0}).outputs[1]
    ns = n.noise(n.obj(), 30, 4, 0.6)
    col = n.mix(st, c, c2)
    col = n.mix(n.math("MULTIPLY", ns, 0.35), col, "#0d2a1e")
    n.done(n.bsdf(col, 0.92, n.bump(n.math("ADD", v, ns), 0.35, 0.002), sheen=0.4))
    return n.m


@scene("xushboylik")
def _():
    table("wood")
    T(mat_rug("mat1", 0.42, 0.68, 0.003), (0.05, 0.28, 0), (0, 0, 90))
    T(attar(0.12), (0, 0, 0), None, 1.1)
    T(attar(0.08, "#7f8f2f"), (0.1, 0.035, 0))
    T(attar(0.07, "#a83a24"), (-0.095, 0.03, 0))
    T(censer(), (-0.24, 0.1, 0))
    r = random.Random(3)
    pm = plain("#d6547a", 0.6, sss=0.3)
    for i in range(20):
        x, y = r.gauss(0.02, 0.16), r.uniform(-0.12, 0.02)
        T(petal(0.012, pm), (x, y, 0.002), (r.uniform(-14, 14), r.uniform(-14, 14), r.uniform(0, 360)), r.uniform(0.8, 1.3))
    T(rose("#c8476c"), (0.2, -0.03, 0.02), (20, 40, 0))
    back_wall(0.8, lime("#d9c6a0", 1.4, 0.5))
    gobo_sun(28, -56, 12, "#ffdca6", tgt=(0, 0.04, 0.02), dist=1.1, w=0.42, h=0.55)
    world("#c2cad2", 0.42)
    camera((0.02, -0.5, 0.24), (-0.01, 0.04, 0.06), 50, (0, -0.01, 0.05), 4)
    return dict(fit="attar censer rose", key=0.18, fx=dict(steam=[[0.16, 0.28, 0.34, 0.3, [0.75, 0.74, 0.74]]], dust=0.6))


def petal(r=0.012, m=None):
    g = grid(r * 2, r * 2.3, 10, 12, lambda x, y: (x * x + y * y) * 14, m or plain("#d6547a", 0.6, sss=0.3), "petal")
    for v in g.data.vertices:
        t = v.co.y / (r * 1.15)
        v.co.x *= math.sqrt(max(0.02, 1 - t * t)) * (0.9 + 0.2 * t)
    return g


def rose(c="#c8476c", R0=0.026):
    """Atirgul"""
    o = []
    m = plain(c, 0.55, sss=0.35, sheen=0.4)
    r = random.Random(2)
    for i in range(30):
        t = i / 29
        a = i * 137.5
        q = R0 * (0.12 + 0.88 * t)
        w = R0 * (0.5 + 0.75 * t)
        g = grid(w * 1.5, w * 1.25, 12, 10, lambda x, y: x * 0, m, "petal")
        for v in g.data.vertices:
            u = v.co.x / (w * 0.75)
            h = (v.co.y / (w * 1.25) + 0.5)
            k = math.sqrt(max(0.03, 1 - (u * 0.94) ** 2 * (0.4 + 0.6 * h)))
            an = u * (1.15 - 0.45 * t)
            rr = q * (1 + 0.5 * h * h * t) + 0.004 * t * h ** 6 * 3
            v.co = V((math.sin(an) * rr, -math.cos(an) * rr, h * w * 1.15 * k * (1 - 0.32 * t) + 0.002))
        T(g, None, (0, 0, a))
        o.append(g)
    o.append(tube([(0, 0, 0.002), (0.004, 0.002, -0.03), (0.0, 0.0, -0.09)], 0.0022, plain("#4c6b2f", 0.6)))
    gm = leaf("#2f5a24", "#5f8a38")
    for k in range(5):
        a = k * 72
        s = petal(0.008, gm)
        T(s, (math.sin(math.radians(a)) * 0.012, -math.cos(math.radians(a)) * 0.012, 0.001), (60, 0, a), (0.6, 1.3, 1))
        o.append(s)
    return group("rose", o)


def bouquet(mouth, heads, stem=0.0021):
    """Guldonga solingan gullar: mouth — guldon og'zi, heads — (gul, (x, y, z)) ro'yxati. Poyalar og'izga kiradi, gullar poya bo'ylab buriladi"""
    mx = V(mouth)
    gm, lm = plain("#4c6b2f", 0.6), leaf("#2f5a24", "#6a9440", 0.42, 0.35)
    o = []
    for i, (f, h) in enumerate(heads):
        h = V(h)
        d = (h - mx).normalized()
        side = V((-d.y, d.x, 0)) * (0.006 if i % 2 else -0.006)
        inner = V((mx.x - d.x * 0.02, mx.y - d.y * 0.02, mx.z - 0.05))
        mid = mx + (h - mx) * 0.5 + side
        o.append(tube([tuple(inner), tuple(mx + V((d.x * 0.012, d.y * 0.012, 0))), tuple(mid), tuple(h)], stem, gm, res=5))
        e = V((d.x * 1.25, d.y * 1.25 - 0.25, max(0.45, d.z))).to_track_quat("Z", "Y").to_euler()
        T(f, tuple(h), [math.degrees(q) for q in e])
        o.append(f)
        for k in (0, 1):  # poyadagi barglar
            l = grid(0.022, 0.05, 9, 16, lambda x, y: -5 * y * y + 9 * x * x, lm, "leaves")
            for v in l.data.vertices:
                q = v.co.y / 0.025
                v.co.x *= max(0.03, max(0, 1 - q * q) ** 0.6)
                v.co.z += 5 * 0.025 ** 2
                v.co.y += 0.025
            T(l, tuple(mx + (h - mx) * (0.42 + 0.3 * k) + side * (1 - k * 0.5)), (28, 0, math.degrees(math.atan2(d.y, d.x)) - 90 + (70 if k else -75) + i * 9))
            o.append(l)
    return group("bouquet", o)


def censer(h=0.09, m=None, lit="fire"):
    """Tutatqi idishi (mabxara) — cho'g' bilan"""
    m = m or metal("#b9853c", 0.3, 0.2, 0.5)
    o = [lathe(shell(spline([(0, 0), (0.035, 0), (0.037, 0.006), (0.014, 0.022), (0.013, 0.035), (0.04, 0.06), (0.047, 0.085), (0.043, 0.09)], 7), 0.0025), m, 56)]
    r = random.Random(3)
    ash = plain("#3a332e", 0.95, bump=1, bs=200)
    em = emit("#ff6a1f", 7)
    for i in range(16):
        a, q = r.uniform(0, 6.28), 0.03 * math.sqrt(r.random())
        k = rock_like(r.uniform(0.006, 0.011), None, (0, 0, 0), i, em if i % 4 == 0 else ash, 0.8)
        T(k, (math.cos(a) * q, math.sin(a) * q, 0.077 + r.uniform(0, 0.006)))
        if i % 4 == 0:
            setlg(k, lit)
        o.append(k)
    o.append(point((0, 0, 0.1), 0.5, "#ff8a40", 0.02, lit))
    return group("censer", o)


@scene("xushboylik#1")
def _():
    table("wood")
    T(giftbox(), (0.0, 0.03, 0), (0, 0, 14))
    T(attar(0.1, "#c98a2c"), (0.0, 0.03, 0.026), None, 1.0)
    T(rose("#d9688a"), (-0.16, 0.0, 0.02), (24, -46, 0))
    T(rose("#f1d7c4"), (-0.2, 0.07, 0.02), (30, -60, 30))
    T(censer(), (0.24, 0.13, 0))
    noor((0.05, -0.1, 0.8), (0, 0.03, 0.05), 7, 0.1, "#ffe6b0", "noor", 30)
    back_wall(0.8, lime("#cfd2b4", 1.4, 0.5))
    gobo_sun(28, 56, 9, "#ffdca6", tgt=(0, 0.04, 0.02), dist=1.1)
    world("#c2cad2", 0.42)
    camera((-0.02, -0.5, 0.29), (0.0, 0.04, 0.045), 48, (0, 0.02, 0.05), 4)
    return dict(fit="giftbox attar rose censer", key=0.18, L=dict(noor=PULSE), fx=dict(steam=[[0.848, 0.32, 0.36, 0.3, [0.75, 0.74, 0.74]]], spark=[[0.5, 0.5, 0.16, 10, "255,226,150", PULSE, 0.4]]))


def giftbox(w=0.17, d=0.12, h=0.05, m=None, rib="#c9a052"):
    """Ichiga mato to'shalgan ochiq quticha"""
    m = m or wood("#4a2613", "#8c5530", 3, "X", 0.35, 0.15)
    t = 0.006
    o = [box(w, d, t, m, 0.001, (0, 0, t / 2))]
    for sx, sy, x, y in ((w, t, 0, d / 2 - t / 2), (w, t, 0, -d / 2 + t / 2), (t, d, w / 2 - t / 2, 0), (t, d, -w / 2 + t / 2, 0)):
        o.append(box(sx, sy, h, m, 0.0015, (x, y, h / 2)))
    v = grid(w - 0.016, d - 0.016, 60, 50, lambda x, y: 0.018 + (fbm(x * 30, y * 30, 4, 3, ridged=True)) * 0.016 + 0.02 * np.clip((np.maximum(np.abs(x) / (w / 2), np.abs(y) / (d / 2)) - 0.7) / 0.3, 0, 1) ** 2, fabric("#7d2233", None, 600, 0.3, 1.0), "cloth")
    o.append(v)
    lid = box(w, 0.008, d, m, 0.002, (0, d / 2 + 0.018, h + d * 0.46), (-14, 0, 0))
    o.append(lid)
    o.append(box(0.02, 0.003, 0.026, metal(rib, 0.25, 0.1, 0.2), 0.001, (0, -d / 2 - 0.0015, h * 0.6)))
    return group("giftbox", o)


@scene("chiroyli-korinish")
def _():
    room(3.4, 2.4, 2.6, m=lime("#e6d8bb", 1, 0.5), right=[(1.1, 0.95, 0.7, 1.1, 0.38)])
    box(1.5, 0.5, 0.05, wood("#5c391d", "#a3713f", 1.4, "X", 0.4), 0.008, (0, 2.0, 0.62))
    for x in (-0.65, 0.65):
        box(0.09, 0.4, 0.6, wood("#5c391d", "#a3713f", 1.4, "Z", 0.4), 0.008, (x, 2.0, 0.3))
    q = [lathe([(0, 0), (0.27, 0), (0.27, 0.006), (0, 0.006)], plain("#e6ecef", 0.02, 1.0), 96), lathe([(0.262, -0.01), (0.31, -0.008), (0.322, 0.012), (0.305, 0.03), (0.266, 0.016)], metal("#c79a45", 0.25, 0.5, 0.35), 96)]
    T(group("mirror", q), (0, 2.38, 1.24), (90, 0, 0))
    T(comb(), (-0.42, 1.86, 0.652), (0, 0, 20), 1.7) if False else None
    T(folded(0.36, 0.26, 4, fabric("#fbf8f0"), 0.024), (-0.42, 1.98, 0.645), (0, 0, 6))
    T(turban(None, 0.11), (-0.42, 1.98, 0.74))
    T(attar(0.12), (0.18, 1.95, 0.645), None, 1.35)
    T(attar(0.08, "#7f8f2f"), (0.34, 1.98, 0.645), None, 1.35)
    T(vase_flowers(), (0.56, 2.02, 0.645))
    T(sandal(), (-0.2, 1.75, 0.0), (0, 0, 6), 1.1)
    T(sandal(right=False), (-0.36, 1.76, 0.0), (0, 0, 0), 1.1)
    sun(30, 78, 14, "#ffdca6", 0.6)
    world("#a9b4c4", 0.45)
    camera((0.16, -0.75, 1.3), (0.02, 2.2, 0.98), 40, (0, 2.0, 0.9), 6)
    return dict(fit="mirror turban attar vase", key=0.2, fx=dict(dust=0.9, ray=[1.0, 0.05, 0.18, 1.3, [1, .85, .6]]))


def vase_flowers(n=9, cs=("#f7f3ff", "#ffd9d2", "#d6547a")):
    r = random.Random(5)
    o = [T(jug(0.17, "white", handle=False, spout=False), (0, 0, 0))]
    for i in range(n):
        a = i * 2.4
        q = 0.02 + 0.05 * r.random()
        f = rose(cs[i % 3], 0.022) if i % 3 == 2 else petal_flower(cs[i % 3], "#d8a628", 9, 0.026, 0.01, 2, 0.4, 0.09, seed=i)
        T(f, (math.cos(a) * q, math.sin(a) * q, 0.22 + r.uniform(0, 0.07)), (math.sin(a) * -25, math.cos(a) * 25, 0))
        o.append(f)
    return group("vase", o)


@scene("surma")
def _():
    table("lime", "#ddcdb0")
    T(kohl(), (0.0, 0.03, 0))
    T(plate(0.055, 0.012, "white"), (0.13, -0.01, 0))
    T(lathe([(0, 0.01), (0.012, 0.0085), (0.027, 0.003), (0.034, 0)], plain("#17171c", 0.35, 0.35, bump=0.9, bs=500), 48), (0.13, -0.01, 0.0045))
    r = random.Random(2)
    for i in range(8):
        T(rock_like(r.uniform(0.008, 0.02), None, (0, 0, 0), i, plain("#2a2c35", 0.22, 0.75, bump=0.7, bs=90), 0.8), (-0.15 + r.gauss(0, 0.028), 0.04 + r.gauss(0, 0.03), 0.006))
    T(mir2(), (0.05, 0.2, 0.09), (76, 0, -14))
    back_wall(0.6, lime("#cdb78f", 1.4, 0.5))
    gobo_sun(30, -54, 12, "#ffdca6", tgt=(0, 0.04, 0), dist=1.1)
    world("#c2cad2", 0.42)
    camera((0.02, -0.42, 0.24), (0.0, 0.05, 0.045), 50, (0, 0.02, 0.04), 4)
    return dict(fit="kohl plate mirror", key=0.19, fx=dict(dust=0.6))


def mir2(R0=0.08):
    return group("mirror", [lathe([(0, 0), (R0, 0), (R0, 0.003), (0, 0.003)], plain("#dfe6ea", 0.03, 1.0), 72), lathe([(R0 - 0.003, -0.003), (R0 + 0.01, -0.002), (R0 + 0.014, 0.004), (R0 + 0.009, 0.009), (R0 - 0.002, 0.006)], metal("#c79a45", 0.25, 0.3, 0.3), 72)])


def kohl(h=0.1):
    """Surmadon va mil"""
    b = metal("#c39544", 0.24, 0.25, 0.4)
    o = [lathe(shell(spline([(0, 0), (0.024, 0), (0.026, 0.004), (0.012, 0.014), (0.026, 0.032), (0.03, 0.05), (0.019, 0.07), (0.012, 0.078), (0.015, 0.084)], 7), 0.0022), b, 56)]
    st = group("mil", [tube([(0, 0, 0.0), (0, 0, 0.09)], 0.0019, b, radii=[0.6, 1.1], smooth_pts=False), lathe([(0, 0.112), (0.004, 0.106), (0.0052, 0.1), (0.003, 0.094), (0.002, 0.09), (0, 0.09)], b, 24)])
    T(st, (0.0, 0.0, 0.042), (0, 9, 20))
    o.append(st)
    return group("kohl", o)


@scene("uyga-kirish")
def _():
    m = light("maghrib")
    ground()
    village("win", 3)
    H(0.2, 7.2, 5.6, 4, 3.1, 0, 1, lit="noor", windows=1, open_=86, doorx=-0.5)
    area((-0.3, 5.9, 1.5), (-0.3, 2.4, 0.0), 0.8, 46, "#ffd08a", "noor", sy=1.7)
    P(-4.0, 6.6, 5.6, 4, 3)
    T(jug(0.6, "red"), (1.0, 5.15, gzv(1, 5.1)))
    T(jug(0.44, "buff"), (1.55, 5.05, gzv(1.5, 5)))
    T(lantern(0.34, power=16), (-1.25, 5.3, 1.9))
    tube([(-1.25, 5.3, 2.28), (-1.25, 5.45, 2.32)], 0.012, wood())
    stones(50, -6, 6, 0.6, 6)
    camera((0.3, -0.8, 1.35), (0.0, 6, 1.5), 32, (0, 5.4, 1.2), 7)
    return merge(m, fit="jug lantern", L=dict(win="f", noor=[0, 0.2, 0.35, 1, 0.85, 1, 1, 0.2], fire="f"), fx=dict(wind=0.6, spark=[[0.45, 0.72, 0.12, 12, "255,220,150", PULSE, 0.35]]))


@scene("uyga-kirish#1")
def _():
    # ichkaridan: eshik ochilib, muborak nur kiradi
    room(3.8, 3.2, 2.6, m=lime("#ead8b6", 1, 0.5), back=[(0.0, 0.0, 1.0, 2.05, 0.35)])
    m = light("morning", sun=(17, 6, 7, "#ffd08c", 0.7), sung="sun", key=0.16, warm=(4, "#ffcf8a", 1.2, 6, 7))
    ground(40, 40, fn=lambda x, y: x * 0 - 0.06)
    T(plank_door(0.98, 2.0), (-0.5, 3.45, 0.0), (0, 0, 82))
    P(1.4, 9, 5, 4, 4)
    P(-1.6, 11, 6, 4, 7)
    arabic("السَّلَامُ عَلَيْكُمْ", 0, (0.0, 3.17, 2.235), width=1.28, depth=0.02, bev=0.002, m=metal("#f2c873", 0.34, 0.04, 0.12, "#a9742c"))
    area((0.0, 1.9, 2.2), (0, 3.2, 2.25), 0.6, 7, "#ffe6bd")
    T(mat_rug("rug1", 1.7, 1.2, 0.006), (0.0, 1.7, 0.006))
    T(jug(0.4, "red"), (-1.2, 2.9, 0))
    T(pillow(0.6, 0.36, 0.16, fabric("#2f6650")), (1.35, 2.75, 0), (0, 0, -8))
    camera((-0.05, -1.3, 1.25), (0.1, 3, 1.08), 31, (0, 2.6, 0.8), 7)
    return merge(m, fit="jug pillow", L=dict(sun=[0, 0.25, 0.4, 1, 0.85, 1, 1, 0.25]), fx=dict(dust=1.2, wind=0.5, cloud=None, ray=[0.5, 0.35, 0.3, 1.5, [1, .84, .55], "sun"]))


@scene("uyga-kirib-miswak")
def _():
    niche_wall([(0.0, 0.52, 0.72, 0.85, 0.4)], 3.4, 2.2, lime("#e6d6b4", 1.2, 0.5), y=0.6)
    T(cup(0.042, 0.095, "red"), (0.0, 0.7, 0.52))
    T(miswak(0.17, 0.0068, 1), (0.02, 0.7, 0.55), (0, -72, 20))
    T(miswak(0.16, 0.0062, 4), (-0.012, 0.69, 0.55), (0, -80, 150))
    T(lantern(0.2, power=5), (0.2, 0.74, 0.52))
    T(key(), (-0.2, 0.66, 0.524), (0, 0, 40), 1.1)
    area((-1.4, -0.7, 1.7), (0, 0.6, 0.7), 0.6, 22, "#ffe3b8")
    world("#a4adba", 0.34)
    camera((0.02, -0.6, 0.86), (0, 0.68, 0.78), 44, (0, 0.7, 0.62), 5)
    return dict(fit="cup miswak lantern key", key=0.15, L=dict(fire="f"), fx=dict(dust=0.6))


@scene("uydan-chiqish-duosi")
def _():
    room(3.4, 2.4, 2.6, m=lime("#a68b63", 1, 0.5), back=[(0.0, 0.0, 1.1, 2.15, 0.35)], floor="stone")
    m = light("morning", sun=(24, 14, 7.5, "#ffd9a0", 0.6), key=0.17)
    ground(m=sand("#b98d5d", "#dcb88a", 0.3, 0.8), fn=lambda x, y: gz(x, y) * 0.5 - 0.05)
    T(plank_door(1.06, 2.1), (0.53, 2.65, 0.0), (0, 0, 180 - 76))
    H(-4.0, 13, 4.4, 4, 2.9, 14, 3)
    H(3.9, 15, 4.4, 4, 2.7, -10, 5)
    P(-1.3, 10, 5.2, 4, 4)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    T(sandal(), (0.12, 2.0, 0), (0, 0, 2), 1.1)
    T(sandal(right=False), (-0.05, 2.02, 0), (0, 0, -2), 1.1)
    camera((-0.1, -1.1, 1.3), (0.05, 3, 1.1), 31, (0, 2.2, 0.5), 8)
    return merge(m, fit="sandal", fx=dict(wind=0.8, dust=1.1, birds=[0.3, 5, 0.6], ray=[0.55, 0.1, 0.24, 1.4]))


@scene("uy-yumushiga-yordam")
def _():
    room(3.8, 2.8, 2.6, m=lime("#ead8b6", 1, 0.5), left=[(1.4, 0.95, 0.7, 1.1, 0.38)])
    T(basket(0.28, 0.24), (-0.55, 1.7, 0))
    T(cloth_heap(0.24), (-0.55, 1.7, 0.16))
    T(folded(0.42, 0.32, 5, fabric("#f7f2e6"), 0.034), (0.15, 1.65, 0.01), (0, 0, -8))
    T(needle_shoe(), (0.75, 1.45, 0.01), (0, 0, 40))
    T(broom(), (1.45, 2.65, 0.0), (0, -14, 0))
    T(jug(0.4, "red"), (0.95, 2.4, 0))
    T(bowl(0.2, 0.11, "buff"), (0.5, 2.25, 0))
    T(mat_rug("kilim1", 1.9, 1.3, 0.006), (0.1, 1.55, 0.004))
    sun(30, -82, 14, "#ffdca6", 0.6)
    world("#a4adba", 0.42)
    camera((0.05, -0.85, 1.25), (0.1, 1.9, 0.4), 34, (0, 1.65, 0.2), 6)
    return dict(fit="basket folded sandal jug", key=0.19, fx=dict(dust=1.1, ray=[0.0, 0.05, 0.2, 1.3, [1, .85, .6]]))


def cloth_heap(r=0.2, m=None, seed=2):
    return grid(r * 2, r * 2, 120, 120, lambda x, y: np.maximum(0, 1 - (np.hypot(x, y) / r) ** 2.6) * r * 0.62 + fbm(x * 9, y * 9, 5, seed, ridged=True) * r * 0.5 * np.maximum(0, 1 - (np.hypot(x, y) / r) ** 3) - 0.01, m or fabric("#efe6d2", None, 200), "cloth")


def needle_shoe():
    """Ta'mirlanayotgan kovush, igna va ip"""
    s = sandal()
    T(s, (0, 0, 0), None, 1.15)
    n = metal("#c9c7c0", 0.15, 0.0, 0.0)
    a = tube([(0.05, 0.02, 0.05), (0.085, 0.04, 0.1)], 0.0011, n, smooth_pts=False)
    t = tube([(0.05, 0.02, 0.05), (0.09, -0.02, 0.012), (0.13, 0.03, 0.003), (0.11, 0.09, 0.003), (0.17, 0.12, 0.003)], 0.0009, plain("#e9dcc1", 0.8))
    return group("sandal", [s, a, t])


def broom(L=1.0):
    o = [tube([(0, 0, 0.35), (0, 0, L)], 0.016, wood("#5c391d", "#a3713f", 2, "Z", 0.6), smooth_pts=False)]
    r = random.Random(3)
    m = plain("#c9a35f", 0.8, bump=0.5, bs=100)
    for i in range(150):
        a, q = r.uniform(0, 6.28), 0.02 * math.sqrt(r.random())
        o.append(tube([(math.cos(a) * q, math.sin(a) * q, 0.42), (math.cos(a) * q * 2.2, math.sin(a) * q * 1.6, 0.2), (math.cos(a) * q * 5 + r.gauss(0, 0.012), math.sin(a) * q * 2.4, r.uniform(0, 0.02))], 0.0016, m, res=1))
    o.append(T(lathe([(0.023, 0), (0.027, 0.01), (0.027, 0.03), (0.023, 0.04)], plain("#7a5a2e", 0.8), 24), (0, 0, 0.36)))
    return group("broom", o)


@scene("eshik-idishlarni-yopish")
def _():
    room(3.4, 2.4, 2.6, m=lime("#d9c8a4", 1, 0.5), back=[(-0.75, 0.0, 0.95, 1.95, 0.2)], floor="clay")
    T(plank_door(0.95, 1.95), (-1.225, 2.5, 0))
    tube([(-1.15, 2.42, 1.05), (-0.35, 2.42, 1.05)], 0.028, wood("#4b2e18", "#8a5f37", 1, "X", 0.6), smooth_pts=False)
    box(1.0, 0.4, 0.42, stone("#8b7f70", "#c2b5a1", 1.6), 0.02, (0.65, 2.0, 0.2))
    T(jug(0.34, "red", spout=False), (0.4, 1.98, 0.41))
    T(lid(0.075), (0.4, 1.98, 0.755))
    T(bowl(0.12, 0.08, "buff"), (0.78, 1.95, 0.41))
    T(lid(0.125), (0.78, 1.95, 0.49))
    T(waterskin(), (0.1, 1.5, 0.0), (0, 0, 24))
    T(oil_lamp(power=16, s=1.4), (1.02, 2.0, 0.41), (0, 0, 200))
    area((-1.6, -0.6, 2.0), (0, 2, 0.6), 0.8, 7, "#8fb0ea")
    world("#26334d", 0.35)
    camera((0.05, -0.75, 1.2), (0.0, 2.2, 0.72), 36, (0.5, 2, 0.5), 6)
    return dict(fit="jug bowl lamp waterskin", key=0.09, T=14, L=dict(fire=dict(k=[0, 1, 0.55, 1, 0.72, 0.03, 0.92, 0.03, 1, 1], f=0.5)), fx=dict(steam=[[0.826, 0.443, 0.3, 0.5, [0.2, 0.2, 0.24], [0, 0, 0.62, 0, 0.72, 1, 0.9, 0.2, 1, 0]]]))


def lid(r=0.08, m=None):
    return lathe(spline([(r * 1.06, 0), (r * 1.08, 0.006), (r * 0.7, 0.022), (r * 0.18, 0.032), (r * 0.2, 0.045), (r * 0.26, 0.052), (0, 0.06)], 6), m or wood("#5c391d", "#a3713f", 4, "X", 0.5), 56, "lid")


# ── uyqu ─────────────────────────────────────────────────────────
def sleep_room(moon=1.3, win=(-0.9, 0.95, 0.75, 1.1), lamp=True, rug="kilim1", m=None, power=7, az=-14, el=34, key=0.065):
    room(3.6, 2.9, 2.6, m=m or lime("#d9ccb2", 1, 0.5), back=[(win[0], win[1], win[2], win[3], 0.38)])
    window(win[0], win[1], 2.9, win[2], win[3])
    sun(el, az, moon, "#b9d0ff", 0.5, "moon")
    starsky(0.5)
    if rug:
        T(mat_rug(rug, 1.7, 1.1, 0.006), (0.1, 0.55, 0.006))


@scene("yotish-sunnati")
def _():
    sleep_room(1.6)
    T(bed(1.0, 1.95), (0.35, 1.75, 0.01), (0, 0, 78))
    T(oil_lamp(power=6, s=1.3), (1.4, 2.3, 0.0), (0, 0, 210))
    T(jug(0.3, "buff"), (-0.95, 2.35, 0))
    T(bowl(0.12, 0.07, "red"), (-0.7, 2.15, 0))
    camera((-0.35, -0.95, 1.35), (0.15, 1.9, 0.5), 30, (0.3, 1.7, 0.2), 7)
    return dict(fit="bed lamp jug", key=0.072, T=16, L=dict(moon=PULSE, fire="f"), fx=dict(stars=1.0, hor=0.9, dust=0.5))


@scene("toshakni-qoqish")
def _():
    sleep_room(1.4, (0.7, 0.95, 0.75, 1.1), rug=None, az=12)
    T(bed(1.05, 1.95, c2="#7a4a36", rumple=0.045), (-0.15, 1.55, 0.01), (0, 0, 84))
    T(oil_lamp(power=8, s=1.4), (1.15, 2.2, 0.0), (0, 0, 200))
    T(folded(0.46, 0.34, 2, fabric("#e9dcc0", "#2f6650", 26), 0.022), (0.02, 1.36, 0.235), (-3, 4, 14))
    camera((0.3, -1.1, 1.3), (-0.05, 1.8, 0.55), 31, (0, 1.4, 0.3), 7)
    return dict(fit="bed lamp folded", key=0.085, L=dict(moon=PULSE, fire="f"), fx=dict(stars=1.0, hor=0.9, dust=2.4, wind=2.2))


@scene("muavvizat-puflash")
def _():
    table("dark")
    T(openbook(texl=TEX + "/muavvizat.png", texr=TEX + "/muavvizat.png"), (0.0, 0.03, 0.0), (0, 0, 6), 1.1)
    for i, (x, y) in enumerate(((-0.27, 0.16), (0.0, 0.25), (0.27, 0.16))):
        T(oil_lamp(power=5, s=0.85, lit="k%d" % i), (x, y, 0), (0, 0, -90 + (i - 1) * 40))
    area((-1.0, -0.5, 1.1), (0, 0, 0), 0.5, 3.4, "#8fb0ea")
    world("#26334d", 0.32)
    back_wall(0.8, lime("#b9a27a", 1.4, 0.5))
    camera((0.0, -0.5, 0.46), (0, 0.08, 0.01), 46, (0, 0.02, 0.02), 5)
    return dict(fit="book lamp", key=0.1, T=11, L={"k%d" % i: dict(k=seq(3, i, 1, 0.02), f=0.7) for i in range(3)}, fx=dict(dust=0.5))


@scene("oyatal-kursi-uyqu")
def _():
    sleep_room(0.9, lamp=False)
    T(bed(1.0, 1.95), (0.35, 1.65, 0.01), (0, 0, 80))
    T(mushaf_on_rehal(1.35, TEX + "/kursi.png", TEX + "/kursi.png"), (-0.95, 1.55, 0.0), (0, 0, 22))
    spot((-0.7, 1.2, 2.3), (-0.95, 1.55, 0.2), 60, "#ffe3ae", 20, 0.9, 0.06, "noor")
    spot((0.4, 1.8, 2.55), (0.35, 1.65, 0.1), 60, "#ffdf9f", 66, 1.0, 0.2, "noor")
    camera((-0.3, -1.0, 1.35), (0.0, 1.9, 0.5), 30, (-0.6, 1.5, 0.3), 7)
    return dict(fit="bed mushaf", key=0.08, T=14, L=dict(moon=0.8, noor=[0, 0.3, 0.4, 1, 0.8, 1, 1, 0.3]), fx=dict(stars=1.0, hor=0.9, ring=[0.58, 0.66, 0.06, 4, [1, .86, .55]], spark=[[0.58, 0.68, 0.4, 16, "255,226,150", PULSE, 0.4]]))


@scene("fotima-tasbehi")
def _():
    table("dark")
    T(pillow(0.42, 0.27, 0.1, fabric("#efe6d4", None, 260)), (0.0, 0.14, 0), (0, 0, 4))
    T(beads(loop(0.115, 0.06, 11, 0.1, 5), 100, 0.0048, plain("#3b6f5a", 0.16, coat=0.9, sss=0.2), split=(0, 33, 66), m2=metal("#d6a549", 0.22, 0.02, 0.1)), (0.01, -0.065, 0.0))
    for i, x in enumerate((-0.12, 0.01, 0.14)):
        spot((x, -0.2, 0.6), (x, -0.06, 0.01), 3.4, "#ffdca4", 17, 0.9, 0.03, "f%d" % i)
    T(lantern(0.2, power=3), (0.31, 0.12, 0))
    gobo_sun(36, -50, 1.6, "#b9d0ff", tgt=(0, 0.05, 0.03), dist=1.2)
    world("#26334d", 0.4)
    back_wall(0.8, lime("#8f866f", 1.4, 0.5))
    camera((0.0, -0.52, 0.38), (0.03, 0.05, 0.02), 46, (0, -0.05, 0.02), 5)
    return dict(fit="beads pillow lantern", key=0.085, T=12, L={"fire": "f", **{"f%d" % i: seq(3, i, 1, 0.08) for i in range(3)}}, fx=dict(dust=0.4))


@scene("baqara-oxiri")
def _():
    win_wall(wx=-0.36, wz=0.62, ww=0.72, wh=1.05, y=1.0, m=lime("#a89a7f", 1, 0.5))
    box(5, 2.4, 0.08, wood("#3d2413", "#75492a", 1.0, "X", 0.45), 0.006, (0, 0.1, 0.36))
    T(mushaf_on_rehal(1.15, TEX + "/baqara2.png", TEX + "/baqara2.png"), (0.05, 0.12, 0.4), (0, 0, -6))
    T(lantern(0.27, power=9), (0.42, 0.28, 0.4))
    sun(33, -20, 1.2, "#b9d0ff", 0.5, "moon")
    starsky(0.55)
    for i, x in enumerate((-0.03, 0.13)):
        spot((x, -0.25, 1.1), (x, 0.1, 0.58), 5, "#ffe0a4", 13, 0.8, 0.03, "a%d" % i)
    camera((-0.02, -0.8, 1.0), (0.05, 0.3, 0.63), 40, (0, 0.1, 0.55), 4.5)
    return dict(fit="mushaf lantern", key=0.085, T=12, L=dict(fire="f", moon=0.9, a0=seq(2, 0, 1, 0.1), a1=seq(2, 1, 1, 0.1)), fx=dict(stars=1.0, hor=0.9, dust=0.4))


@scene("mulk-surasi")
def _():
    m = light("isha", key=0.06)
    yard()
    T(wallpiece(12, 0.55, mudplaster(), [], n=60), (0, 3.4, 0))
    T(mat_rug("mat3", 1.5, 1.0, 0.008), (0, 1.75, 0.005))
    T(mushaf_on_rehal(1.7, TEX + "/mulk.png", TEX + "/mulk.png"), (0.0, 1.7, 0.012))
    spot((0.1, 1.1, 1.9), (0, 1.7, 0.28), 22, "#ffe3b0", 26, 0.9, 0.05, "noor")
    T(lantern(0.3, power=9), (0.72, 1.85, 0.012))
    P(-3.2, 6.4, 5.4, 4, 3)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    camera((0.0, -0.25, 1.05), (0, 3, 1.12), 30, (0, 1.7, 0.3), 6)
    return merge(m, fit="mushaf lantern", L=dict(noor=PULSE, fire="f"), fx=dict(wind=0.4, spark=[[0.5, 0.72, 0.16, 16, "255,226,160", PULSE, 0.65]]))


@scene("erta-uxlash")
def _():
    m = light("isha", key=0.05)
    ground()
    H(-3.6, 9, 4.4, 4, 2.9, 12, 1, lit="w0", windows=1)
    H(1.4, 11, 4.2, 3.8, 2.7, -4, 2, lit="w1", windows=2)
    H(6.6, 11, 4.6, 4, 3.1, -14, 5, lit="w2", windows=1)
    P(-0.8, 14, 6.4, 4, 3)
    P(4.0, 7.6, 5.0, 5, 8)
    uhud((60, 900, -8), 1700, 460, 165, 4)
    moonball((-24, 70, 27), 2.6, (0.6, 0.7, -0.3), 9)
    stones(60, -8, 8, 1, 9)
    camera((0.3, -2.0, 1.45), (0.4, 9, 2.6), 29, (0, 9, 1.5), 9)
    off = lambda a: dict(k=[0, 1, a, 1, a + 0.07, 0.0, 0.93, 0.0, 1, 1], f=0.4)
    return merge(m, T=16, L=dict(w0=off(0.18), w1=off(0.36), w2=off(0.55)), fx=dict(wind=0.4))


@scene("qaylula")
def _():
    m = light("noon", key=0.22)
    room(3.8, 2.8, 2.7, m=lime("#ead8b6", 1, 0.5), back=[(0.55, 0.0, 1.5, 2.15, 0.35)])
    ground(60, 60, sand("#6e4d2e", "#94714a", 0.1, 0.8), fn=lambda x, y: x * 0 - 0.05)
    T(mat_rug("kilim2", 1.7, 0.85, 0.006), (-0.25, 1.35, 0.006), (0, 0, 4))
    T(pillow(0.55, 0.34, 0.14, fabric("#fbf6ec")), (-0.9, 1.4, 0.012), (0, 0, 84))
    T(sandal(), (0.8, 1.05, 0), (0, 0, 30), 1.1)
    T(sandal(right=False), (0.66, 1.0, 0), (0, 0, 24), 1.1)
    T(jug(0.34, "red"), (-1.35, 2.3, 0))
    P(1.5, 6.2, 4.6, 5, 4)
    P(-0.6, 9.5, 6, 4, 7)
    H(3.4, 14, 5, 4, 2.8, -10, 3)
    camera((-0.25, -1.0, 1.15), (0.1, 2.4, 0.75), 30, (-0.2, 1.4, 0.1), 7)
    return merge(m, fit="rug pillow sandal jug", fx=dict(wind=1.0, dust=0.7, heat=0.4))


@scene("tush-odobi")
def _():
    sleep_room(1.5, (0.15, 0.9, 1.1, 1.4))
    T(bed(1.0, 1.95), (-0.1, 1.5, 0.01), (0, 0, 88))
    T(jug(0.28, "buff"), (-1.35, 2.3, 0))
    moonball((3.6, 40, 17), 2.0, (-0.6, 0.55, -0.3), 7)
    spot((0.2, 0.9, 2.4), (-0.1, 1.5, 0.1), 40, "#ffdca4", 44, 1.0, 0.1, "noor")
    camera((0.35, -1.05, 1.3), (0.0, 2.0, 0.85), 30, (0, 1.5, 0.3), 7)
    return dict(fit="bed", key=0.07, T=15, L=dict(moon=PULSE, noor=[0, 0, 0.45, 0, 0.6, 1, 0.9, 1, 1, 0]), fx=dict(stars=1.1, hor=0.95, steam=[[0.14, 0.8, 0.75, 0.85, [0.01, 0.01, 0.016], [0, 1, 0.4, 1, 0.6, 0, 1, 0.2]]], spark=[[0.45, 0.72, 0.4, 14, "255,226,150", [0, 0, 0.5, 0, 0.65, 1, 0.92, 1, 1, 0], 0.45]]))
