"""Qo'shimcha buyumlar"""
from sets import *


def tongue(loc, h, w, seed=0, g="fire"):
    """Egilgan alanga tili: tagi ko'kimtir-shaffof, o'rtasi yorug', uchi ingichka va so'nuvchi"""
    r = random.Random(seed * 7 + 3)
    n = N("flame")
    z = n.n("SeparateXYZ", {"Vector": n.co.outputs["UV"]}).outputs[1]
    lw = n.n("LayerWeight", {"Blend": 0.42}).outputs[1]
    v = n.obj((1, 1, 0.35))
    ns = n.noise(v, 30, 3, 0.55, 0.8)
    col = n.ramp(z, [(0.0, "#c43a10"), (0.18, "#ff7a1c"), (0.5, "#ffc061"), (1.0, "#ff6a14")])
    st = n.math("MULTIPLY", n.math("MULTIPLY", n.ramp(z, [(0.0, 0.05), (0.2, 0.55), (0.45, 1.0), (1.0, 0.18)]), n.ramp(ns, [(0.3, 0.35), (0.65, 1.0)])), 17.0)
    e = n.n("Emission", {"Color": col, "Strength": st})
    op = n.math("MINIMUM", n.math("ADD", n.math("POWER", lw, 0.8), n.ramp(z, [(0.0, 0.7), (0.2, 0.0), (0.7, 0.1), (1.0, 0.8)])), 1.0)
    n.done(n.n("MixShader", {0: op, 1: e.outputs[0], 2: n.n("BsdfTransparent").outputs[0]}))
    N_, S = 44, 20
    p1, p2, tw, b1, b2 = r.uniform(0, 6.28), r.uniform(0, 6.28), r.uniform(2, 4), r.uniform(0.05, 0.13), r.uniform(0.03, 0.09)
    vs, uv, fs = [], [], []
    for j in range(N_ + 1):
        t = j / N_
        rad = w * (math.sin(math.pi * min(1, t * 1.5 + 0.12) ** 0.75) ** 0.9 if t < 0.4 else 1.0 * (1 - (t - 0.4) / 0.6) ** 1.35) * (1 + 0.13 * math.sin(t * 11 + p1))
        rad = max(rad, 0.0004)
        cx = h * t ** 1.4 * (b1 * math.sin(t * 5.2 + p1) + b2 * math.sin(t * 11 + p2))
        cy = h * t ** 1.4 * (b1 * math.cos(t * 4.6 + p2) * 0.7)
        for i in range(S):
            a = 2 * math.pi * i / S
            k = rad * (1 + 0.2 * math.sin(2 * a + tw * t * 3 + p1))
            vs.append((cx + math.cos(a) * k, cy + math.sin(a) * k * 0.7, t * h))
            uv.append((i / S, t))
    for j in range(N_):
        for i in range(S):
            fs.append((j * S + i, j * S + (i + 1) % S, (j + 1) * S + (i + 1) % S, (j + 1) * S + i))
    o = T(mesh("flame", vs, fs, n.m, uvs=uv), loc)
    o.visible_shadow = o.visible_diffuse = False
    return setlg(o, g)


def campfire(s=1.0, g="fire", power=120, n=7, flames=3, embers=True):
    """Gulxan: o'tin, cho'g', alanga tillari"""
    r = random.Random(5)
    o = []
    bark = plain("#3c2a1c", 0.95, bump=1.0, bs=40)
    for i in range(n):
        a = i * 2 * math.pi / n + r.uniform(-0.15, 0.15)
        o.append(tube([(math.cos(a) * 0.24, math.sin(a) * 0.24, 0.02), (math.cos(a) * 0.11, math.sin(a) * 0.11, 0.085), (math.cos(a) * 0.01, math.sin(a) * 0.01, 0.15 + 0.01 * i)], 0.026, bark, radii=[1, 0.9, 0.75], res=5))
    em = [emit("#ff5a14", 9), emit("#ff8a2a", 14), plain("#1a1512", 0.95, bump=1, bs=100)]
    if embers:
        for i in range(60):
            a, q = r.uniform(0, 6.28), 0.12 * math.sqrt(r.random())
            k = rock_like(r.uniform(0.01, 0.024), None, (0, 0, 0), i, em[i % 3], 0.7)
            T(k, (math.cos(a) * q, math.sin(a) * q, 0.012))
            if i % 3 < 2:
                setlg(k, g)
            o.append(k)
    st = stone("#6f6458", "#a19482", 3)
    for i in range(11):
        a = i * 2 * math.pi / 11
        o.append(T(rock_like(r.uniform(0.05, 0.075), None, (0, 0, 0), i, st, 0.8), (math.cos(a) * 0.33, math.sin(a) * 0.33, 0.03)))
    for i in range(flames):
        k = [7.4, 5.4, 4.6, 3.8][i % 4]
        x, y = [(0, 0), (0.05, 0.02), (-0.05, -0.02), (0.01, -0.05)][i % 4]
        f = flame((x, y, 0.03), k, g, power / flames, "#ffa050")
        for q in f:
            if q.type == "MESH":  # konus emas: o'rniga pastdagi egilgan tillar
                q.hide_render = True
        o += f
    h0 = 0.043 * 7.4 * (0.8 + 0.07 * flames)
    for i in range(5 + 3 * flames):
        a, q = r.uniform(0, 6.28), 0.085 * math.sqrt(r.random())
        o.append(tongue((math.cos(a) * q, math.sin(a) * q, 0.035 + r.uniform(0, 0.02)), h0 * (1.15 - 6.5 * q) * r.uniform(0.7, 1.15), r.uniform(0.024, 0.04), i, g))
    return group("campfire", o, s=s)


def anvil(s=1.0):
    m = metal("#4c4a48", 0.42, 0.35, 0.5, "#211f1d")
    b = box(0.34, 0.12, 0.07, m, 0.008, (0, 0, 0.235))
    h = lathe(spline([(0.052, 0), (0.05, 0.05), (0.036, 0.14), (0.0, 0.2)], 6), m, 32)
    T(h, (0.16, 0, 0.238), (0, 90, 0), (0.62, 1.05, 1))
    w = box(0.12, 0.09, 0.1, m, 0.012, (0, 0, 0.155))
    f = box(0.24, 0.13, 0.055, m, 0.01, (0, 0, 0.09))
    st = lathe([(0, 0), (0.17, 0), (0.165, 0.065), (0, 0.065)], wood("#3d2616", "#7a5230", 1.4, "Z", 0.8, 0.6), 40, wob=0.03)
    return group("anvil", [b, h, w, f, st], s=s)


def hammer(L=0.34):
    m = metal("#5a5856", 0.36, 0.25, 0.4, "#2a2826")
    return group("hammer", [box(0.12, 0.042, 0.042, m, 0.006, (0, 0, 0.022)), tube([(0, 0.0, 0.022), (0, -L * 0.5, 0.02), (0, -L, 0.016)], 0.0125, wood("#6b4324", "#a87445", 4, "Y", 0.5), radii=[0.85, 1.0, 1.15], res=6)])


def mortar(h=0.1, m=None):
    m = m or metal("#b9853c", 0.3, 0.25, 0.45)
    b = lathe(shell(spline([(0, 0), (0.036, 0), (0.038, 0.008), (0.026, 0.018), (0.034, 0.034), (0.052, 0.07), (0.056, h), (0.06, h + 0.004)], 8), 0.005), m, 64)
    p = lathe([(0, 0), (0.012, 0.002), (0.016, 0.012), (0.009, 0.026), (0.0075, 0.1), (0.011, 0.13), (0.013, 0.14), (0.0, 0.15)], m, 32)
    T(p, (0.012, 0, 0.03), (0, 22, 25))
    return group("mortar", [b, p])


def herbs(n=30, L=0.13, c=("#4c7a34", "#93ad58"), flowers="#c9b6e8", seed=2):
    """Bog'langan dorivor o't dastasi (x bo'ylab yotadi)"""
    r = random.Random(seed)
    lm = leaf(*c)
    sm = plain("#7a7f45", 0.7)
    o = []
    vs, fs, uv = [], [], []
    fv, ff, fu = [], [], []
    for i in range(n):
        a = r.gauss(0, 0.16)
        z = r.uniform(0.003, 0.018)
        e = V((L * r.uniform(0.75, 1.1), math.sin(a) * L * 0.6, z + r.uniform(0, 0.012)))
        o.append(tube([(-0.05, a * 0.02, z * 0.7), (0, 0, z), tuple(e)], 0.0009, sm, res=1))
        for k in range(9):
            p = e * (0.3 + 0.7 * k / 9)
            d = V((0.6, r.choice([-1, 1]) * r.uniform(0.4, 1), r.uniform(-0.1, 0.5))).normalized()
            _bl(vs, fs, uv, p, d, 0.017, 0.0032)
        if flowers and i % 2:
            for k in range(10):
                p = e + V((r.gauss(0, 0.005), r.gauss(0, 0.004), r.gauss(0, 0.003)))
                _bl(fv, ff, fu, p, V((r.gauss(0.4, 0.6), r.gauss(0, 1), r.gauss(0.4, 0.5))).normalized(), 0.0065, 0.0022)
    o.append(mesh("leaves", vs, fs, lm, uvs=uv))
    if fv:
        o.append(mesh("fl", fv, ff, plain(flowers, 0.6, sss=0.2), uvs=fu))
    o.append(tube([(0, math.cos(a) * 0.013, 0.01 + math.sin(a) * 0.011) for a in np.linspace(0, 6.283 * 2, 40)], 0.0011, plain("#d9c08a", 0.9), res=1))
    return group("herbs", o)


def _bl(vs, fs, uv, p, d, L, w):
    from flora import _blade
    _blade(vs, fs, uv, p, d, V((0, 0, 1)), L, w, 0.2, 0.3, 2)


def honeycomb(nx=9, ny=6, r=0.0075, h=0.02):
    """Asal mumi: olti burchak katakchalar"""
    m = plain("#d98a1c", 0.28, sss=0.5, coat=0.6, ssss=0.02, bump=0.2, bs=200)
    hm = plain("#b55f08", 0.03, coat=1.0, sss=0.4)
    o = []
    vs, fs = [], []
    r2 = random.Random(3)
    for j in range(ny):
        for i in range(nx):
            if (i in (0, nx - 1) or j in (0, ny - 1)) and r2.random() < 0.3:
                continue
            cx = (i + 0.5 * (j % 2)) * r * 1.732 - nx * r * 0.866
            cy = j * r * 1.5 - ny * r * 0.75
            b = len(vs)
            hh = h * r2.uniform(0.94, 1.04)
            for q, z in ((1.0, 0), (1.0, hh), (0.84, hh), (0.82, hh * 0.35)):
                for k in range(6):
                    a = math.pi / 6 + k * math.pi / 3
                    vs.append((cx + math.cos(a) * r * q, cy + math.sin(a) * r * q, z))
            for l in range(3):
                for k in range(6):
                    fs.append((b + l * 6 + k, b + l * 6 + (k + 1) % 6, b + (l + 1) * 6 + (k + 1) % 6, b + (l + 1) * 6 + k))
            if r2.random() < 0.72:
                o.append(T(lathe([(0, 0), (r * 0.6, 0), (r * 0.8, 0.0008)], hm, 6), (cx, cy, hh * r2.uniform(0.7, 0.95)), (0, 0, 30)))
    o.append(mesh("comb", vs, fs, m, smooth=False))
    return group("mum", o)


def jar(h=0.12, r=0.045, c="#c9780f", lv=0.75, lid_=False):
    """Shisha idishdagi asal"""
    p = spline([(0, 0), (r * 0.8, 0), (r, 0.008), (r, h * 0.7), (r * 0.76, h * 0.86), (r * 0.8, h)], 8)
    o = [lathe(shell(p, 0.0022), glass("#fbfff8", 0.0), 72)]
    hp = spline([(0, 0.0), (r * 0.78, 0.0005), (r * 0.94, 0.009), (r * 0.945, h * lv)], 6) + [(0, h * lv)]
    n = N("honey")
    b = n.bsdf(c, 0.0, trans=0.75, ior=1.48, sss=0.0)
    lp = n.n("LightPath")
    b = n.n("MixShader", {0: lp.outputs["Is Shadow Ray"], 1: b.outputs[0], 2: n.n("BsdfTransparent", {"Color": srgb(c)}).outputs[0]})
    n.done(b)
    o.append(T(lathe(hp, n.m, 72), (0, 0, 0.003)))
    if lid_:
        o.append(T(lid(r * 0.85, wood("#5c391d", "#a3713f", 6, "X", 0.5)), (0, 0, h)))
    return group("jar", o)


def dipper(L=0.16):
    m = wood("#7a4f2b", "#c08d57", 5, "Z", 0.45, 0.2)
    p = [(0, 0), (0.007, 0.001)]
    for i in range(6):
        z = 0.004 + i * 0.0062
        q = 0.0125 * math.sin(math.pi * (i + 1) / 7.5) + 0.002
        p += [(q, z), (q, z + 0.0032), (0.0062, z + 0.0036), (0.0062, z + 0.0058)]
    p += [(0.0042, 0.044), (0.0036, L * 0.7), (0.005, L * 0.96), (0, L)]
    return lathe(p, m, 32, "dipper", smooth=True)


def inkset():
    """Siyohdon va qamish qalam"""
    b = metal("#b9853c", 0.3, 0.2, 0.4)
    o = [lathe(shell(spline([(0, 0), (0.03, 0), (0.034, 0.006), (0.03, 0.03), (0.018, 0.036), (0.02, 0.046)], 7), 0.0025), b, 48), T(lathe([(0, 0), (0.0165, 0)], plain("#0b0b10", 0.05, coat=1), 32), (0, 0, 0.038))]
    q = plain("#c79a58", 0.45, bump=0.4, bs=120, coat=0.3)
    pen = tube([(0, 0, 0), (0.07, 0, 0.0), (0.17, 0, 0.0)], 0.0038, q, radii=[0.35, 1, 1.05], res=8)
    T(pen, (0.0, 0.0, 0.034), (0, -52, 24))
    p2 = tube([(0, 0, 0), (0.02, 0, 0), (0.17, 0, 0)], 0.0038, q, radii=[0.3, 1, 1.05], res=8)
    T(p2, (0.05, -0.05, 0.004), (0, 0, 32))
    return group("inkset", [o[0], o[1], pen, p2])


def apple(c1="#7fa82e", c2="#c9d46a", r=0.036):
    n = N("apple")
    v = n.obj()
    a = n.noise(n.obj((1, 1, 0.2)), 60, 4, 0.6)
    col = n.mix(n.ramp(a, [(0.35, 0.0), (0.7, 1.0)]), c1, c2)
    sp = n.ramp(n.noise(v, 260, 2, 0.4), [(0.7, 0.0), (0.76, 0.7)])
    col = n.mix(sp, col, "#e9ecb8")
    n.done(n.bsdf(col, 0.34, coat=0.12, sss=0.06, ssss=0.006))
    b = lathe(spline([(0.0005, -0.72 * r), (0.35 * r, -0.86 * r), (0.86 * r, -0.5 * r), (1.0 * r, 0.12 * r), (0.72 * r, 0.76 * r), (0.32 * r, 0.8 * r), (0.0005, 0.52 * r)], 8), n.m, 56, wob=0.02)
    st = tube([(0, 0, 0.5 * r), (0.003, 0, 0.9 * r), (0.009, 0.002, 1.2 * r)], 0.0012, plain("#5a4022", 0.8))
    g = group("apple", [b, st])
    T(g, (0, 0, 0.84 * r))  # tubi stol ustida
    return group("apple", [g])


def egg(r=0.022, c="#f1e3cf"):
    m = plain(c, 0.45, sss=0.35, bump=0.1, bs=600)
    return lathe([(0.0004, 0)] + [(r * math.sin(math.pi * i / 24) * (1 + 0.12 * math.cos(math.pi * i / 24)), r * 1.32 * (1 - math.cos(math.pi * i / 24))) for i in range(1, 24)] + [(0.0004, r * 2.64)], m, 48, "egg")


def thorn_branch(L=1.1, seed=3):
    """Tikanli quruq shox"""
    r = random.Random(seed)
    m = plain("#5e4630", 0.85, bump=0.8, bs=60)
    tm = plain("#d9c39a", 0.6)
    o = []

    def br(p, d, L, w, k):
        pts = [p]
        q = p.copy()
        for i in range(6):
            d = (d + V((r.gauss(0, 0.16), r.gauss(0, 0.16), r.gauss(0, 0.1)))).normalized()
            q = q + d * L / 6
            q.z = max(0.012, q.z)
            pts.append(q.copy())
        o.append(tube([tuple(x) for x in pts], w, m, radii=[1, 0.95, 0.85, 0.75, 0.62, 0.5, 0.3], res=4))
        for i in range(1, 7):
            for _ in range(2):
                e = V((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0.6, 0.8))).normalized()
                b = pts[i - 1].lerp(pts[i], r.random())
                o.append(tube([tuple(b), tuple(b + e * r.uniform(0.03, 0.065))], 0.0028, tm, radii=[1, 0.05], res=2, smooth_pts=False))
        if k:
            for i in (2, 3, 4, 5):
                e = (d + V((r.gauss(0, 0.8), r.gauss(0, 0.8), r.gauss(0.3, 0.3)))).normalized()
                br(pts[i], e, L * 0.48, w * 0.6, k - 1)

    br(V((-L / 2, 0, 0.05)), V((1, 0.1, 0.06)), L, 0.016, 2)
    return group("thorn", o)


def cradle(w=0.44, l=0.8, m=None):
    """Yog'och beshik"""
    m = m or wood("#6b4324", "#b98450", 2, "X", 0.45, 0.2)
    o = []
    for s in (-1, 1):
        e = prism([(-w / 2 * 0.8, 0.14), (w / 2 * 0.8, 0.14), (w / 2 * 1.06, 0.44), (w * 0.28, 0.6), (0, 0.66), (-w * 0.28, 0.6), (-w / 2 * 1.06, 0.44)], 0.022, m, "ce", (0, s * l / 2, 0))
        o.append(bevel(e, 0.005, 2))
        o.append(tube([(math.sin(a) * w * 0.72, s * l / 2, 0.36 - math.cos(a) * 0.345) for a in np.linspace(-0.95, 0.95, 24)], 0.017, m, res=4, smooth_pts=False))
        for q in (-1, 1):
            o.append(tube([(q * w * 0.36, s * l / 2, 0.16), (q * w * 0.4, s * l / 2, 0.06)], 0.016, m, res=4, smooth_pts=False))
    for s in (-1, 1):
        for z, k in ((0.17, 0.82), (0.43, 1.05)):
            o.append(tube([(s * w / 2 * k, -l / 2, z), (s * w / 2 * k, l / 2, z)], 0.013, m, res=4, smooth_pts=False))
        for i in range(9):
            y = -l / 2 + l * (i + 0.5) / 9
            o.append(tube([(s * w / 2 * 0.82, y, 0.17), (s * w / 2 * 1.05, y, 0.43)], 0.0075, m, res=4, smooth_pts=False))
    o.append(box(w * 0.8, l * 0.98, 0.015, m, 0.002, (0, 0, 0.16)))
    b = T(pillow(w * 0.86, l * 0.94, 0.12, fabric("#f7efe0")), (0, 0, 0.165))
    c = grid(w * 1.02, l * 0.62, 90, 90, lambda x, y: 0.1 * np.sqrt(np.clip(1 - np.abs(x / (w * 0.51)) ** 3, 0, 1)) + (fbm(x * 8, y * 6, 4, 3, ridged=True)) * 0.045, fabric("#8fb7a2", None, 200, 0.4), "cloth")
    solid(c, 0.006)
    T(c, (0, -l * 0.14, 0.2))
    p = T(pillow(w * 0.62, 0.2, 0.075, fabric("#fffaf0")), (0, l * 0.32, 0.26))
    o += [b, c, p]
    return group("cradle", o)


def wood_blocks():
    """Bolalar yog'och o'yinchoqlari: kubiklar, aravacha"""
    c = [wood("#b98450", "#dcb27f", 8, "X", 0.5, 0.2), plain("#2f7a5c", 0.5, coat=0.2), plain("#c9543a", 0.5, coat=0.2), plain("#d9a63c", 0.5, coat=0.2)]
    o = [box(0.05, 0.05, 0.05, c[0], 0.004, (0, 0, 0.025), (0, 0, 14)), box(0.05, 0.05, 0.05, c[1], 0.004, (0.062, 0.006, 0.025), (0, 0, -8)), box(0.05, 0.05, 0.05, c[2], 0.004, (0.03, 0.0, 0.0755), (0, 0, 24)),
         box(0.05, 0.05, 0.05, c[3], 0.004, (-0.08, 0.05, 0.025), (0, 0, 40))]
    b = [box(0.15, 0.07, 0.014, c[0], 0.004, (0, 0, 0.036)), box(0.07, 0.066, 0.04, c[1], 0.006, (-0.03, 0, 0.064)), box(0.05, 0.05, 0.024, c[3], 0.004, (0.04, 0, 0.056))]
    for x in (-0.05, 0.05):
        for y in (-0.042, 0.042):
            b.append(T(lathe([(0, -0.006), (0.021, -0.006), (0.024, -0.003), (0.024, 0.003), (0.021, 0.006), (0, 0.006)], c[2], 32), (x, y, 0.024), (90, 0, 0)))
    g = group("cart", b)
    T(g, (0.02, -0.12, 0), (0, 0, -24))
    b2 = lathe([(0.0004, 0)] + [(0.034 * math.sin(math.pi * i / 20), 0.034 * (1 - math.cos(math.pi * i / 20))) for i in range(1, 20)] + [(0.0004, 0.068)], plain("#7a3527", 0.7, bump=0.5, bs=60), 40)
    T(b2, (-0.15, -0.05, 0))
    return group("toys", o + [g, b2])


def spade(L=1.1):
    b = grid(0.2, 0.27, 24, 30, lambda x, y: -(x * x) * 2.4 + 0.0, metal("#6a6866", 0.4, 0.3, 0.5, "#3a2c20"), "blade")
    for v in b.data.vertices:
        t = (v.co.y + 0.135) / 0.27
        v.co.x *= min(1, 0.25 + 1.4 * max(0, t) ** 0.6) if t < 0.5 else 1
    solid(b, 0.004)
    T(b, (0, 0, 0.13), (90, 0, 0))
    h = tube([(0, 0, 0.22), (0, 0.02, 0.6), (0, 0, L)], 0.016, wood("#6b4324", "#a87445", 2, "Z", 0.6), res=6)
    return group("spade", [b, h])


def bow(L=1.35):
    """Kamon (tik turgan)"""
    m = wood("#4a2613", "#8c5530", 3, "Z", 0.35, 0.2)
    p = []
    for i in range(33):
        t = i / 32 * 2 - 1
        x = 0.2 * (1 - abs(t) ** 1.7) - 0.055 * max(0, abs(t) - 0.8) / 0.2
        p.append((x, 0, (t + 1) / 2 * L))
    rr = [0.55 + 0.6 * (1 - abs(i / 32 * 2 - 1)) ** 0.7 for i in range(33)]
    o = [tube(p, 0.0135, m, radii=rr, res=6, smooth_pts=False)]
    o.append(tube([p[1], p[-2]], 0.0016, plain("#e9dcc1", 0.7), smooth_pts=False))
    o.append(tube([p[15], p[17]], 0.0215, plain("#5a2e18", 0.7, bump=0.8, bs=90), smooth_pts=False, res=8))
    return group("bow", o)


def arrow(L=0.75, c="#f1e7d6"):
    """O'q: x bo'ylab, uchi +x"""
    o = [tube([(0, 0, 0), (L, 0, 0)], 0.0042, wood("#8a5f37", "#c79a63", 4, "X", 0.5), smooth_pts=False, res=6)]
    o.append(T(lathe([(0.0062, 0), (0.0066, 0.014), (0.0001, 0.045)], metal("#8d8a86", 0.25, 0.1, 0.2), 16), (L, 0, 0), (0, 90, 0)))
    for k in range(3):
        a = k * 2.094
        f = mesh("feather", [(0.02, 0, 0.004), (0.13, 0, 0.004), (0.115, 0, 0.02), (0.0, 0, 0.026)], [(0, 1, 2, 3)], plain(c if k else "#a5402c", 0.8, bump=0.6, bs=200), smooth=False)
        T(f, None, (math.degrees(a), 0, 0))
        solid(f, 0.0008)
        o.append(f)
    return group("arrow", o)


def target(R0=0.42):
    """Nishon: somon to'qima doira"""
    n = N("target")
    s = n.n("SeparateXYZ", {0: n.obj()})
    x, y = s.outputs[0], s.outputs[1]
    d = n.math("SQRT", n.math("ADD", n.math("MULTIPLY", x, x), n.math("MULTIPLY", y, y)))
    d2 = n.math("DIVIDE", d, R0)
    ns = n.noise(n.obj(), 40, 5, 0.65)
    col = n.ramp(d2, [(0.0, "#a5372a"), (0.16, "#a5372a"), (0.17, "#eadcbd"), (0.4, "#eadcbd"), (0.41, "#2a4d7c"), (0.6, "#2a4d7c"), (0.61, "#eadcbd"), (0.82, "#eadcbd"), (0.83, "#c9a35f"), (1.0, "#c9a35f")])
    col = n.mix(n.math("MULTIPLY", ns, 0.4), col, "#8a6a3e")
    w = n.math("SINE", n.math("MULTIPLY", d, 260))
    n.done(n.bsdf(col, 0.92, n.bump(n.math("ADD", w, ns), 0.5, 0.006)))
    b = lathe([(0, 0.12), (R0 * 0.96, 0.12), (R0, 0.09), (R0, 0.0), (0, 0)], n.m, 96)
    return group("target", [b])


def rope_knot(m=None, r=0.02):
    """Mustahkam tugun (aloqa ramzi): to'g'ri tugun"""
    m = m or rope_mat()
    A = [(-0.6, 0.012, 0), (-0.3, 0.014, 0.0), (-0.12, 0.05, 0.022), (0.02, 0.06, -0.022), (0.09, 0.01, -0.02), (0.02, -0.05, 0.022), (-0.1, -0.045, -0.02), (-0.3, -0.03, -0.004), (-0.42, -0.05, -0.02)]
    B = [(-x, -y if False else y, -z) for x, y, z in A]
    B = [(x, -y, z) for x, y, z in B]
    return group("knot", [tube(A, r, m, res=8), tube(B, r, m, res=8)])


@mat
def rope_mat(c1="#9c7a48", c2="#d9bd85"):
    n = N("rope")
    v = n.obj()
    s = n.n("SeparateXYZ", {0: v})
    w = n.math("SINE", n.math("ADD", n.math("MULTIPLY", s.outputs[0], 260), n.math("MULTIPLY", n.math("ADD", s.outputs[1], s.outputs[2]), 200)))
    ns = n.noise(v, 150, 4, 0.6)
    col = n.mix(n.math("ADD", n.math("MULTIPLY", w, 0.3), n.math("MULTIPLY", ns, 0.7)), c1, c2)
    n.done(n.bsdf(col, 0.92, n.bump(n.math("ADD", w, ns), 0.8, 0.004)))
    return n.m


def saddle(s=1.0):
    """Egar: charm o'rindiq, uzangi, yopinchiq"""
    lm = plain("#6a3a1e", 0.42, bump=0.5, bs=50, coat=0.25)

    def f(x, y):
        return 0.0 * x

    g = grid(0.5, 0.62, 60, 70, f, lm, "seat")
    for v in g.data.vertices:
        u, t = v.co.x / 0.25, v.co.y / 0.31
        z = 0.17 * abs(t) ** 3.2 * (1.25 if t > 0 else 0.95) * (1 - 0.35 * u * u) - 0.17 * u * u - 0.05 * u ** 4
        v.co.x *= 0.92 - 0.1 * abs(t)
        v.co.z = z
    solid(g, 0.022, 0)
    subsurf(g, 1)
    T(g, (0, 0, 1.03))
    bl = mat_rug("kilim1", 0.78, 0.9, 0.004, fringe=True)
    for c in bl.children:
        for v in c.data.vertices if c.type == "MESH" else []:
            a = v.co.x / 0.3
            v.co.z += 0.985 - 0.13 * a * a if abs(a) < 1 else 0.985 - 0.13 - (abs(a) - 1) * 0.42
            v.co.x = math.copysign(min(abs(v.co.x), 0.3 + (abs(v.co.x) - 0.3) * 0.25), v.co.x)
    wd = wood("#5c391d", "#a3713f", 1.4, "Y", 0.6, 0.4)
    o = [g, bl, tube([(0, -0.55, 0.86), (0, 0.55, 0.86)], 0.1, wd, res=6, smooth_pts=False)]
    for sy in (-1, 1):
        for sx in (-1, 1):
            o.append(tube([(0, sy * 0.42, 0.86), (sx * 0.32, sy * 0.5, 0.0)], 0.032, wd, res=5, smooth_pts=False))
    ir = metal("#a9a49a", 0.28, 0.15, 0.3, "#4a4844")
    for sx in (-1, 1):
        o.append(tube([(sx * 0.235, 0.0, 0.9), (sx * 0.325, -0.02, 0.62), (sx * 0.33, -0.02, 0.5)], 0.0105, lm, res=3))
        o.append(tube([(sx * 0.33, -0.02 + math.sin(a) * 0.065, 0.435 - math.cos(a) * 0.065) for a in np.linspace(0.5, 5.78, 30)] , 0.0085, ir, res=5, smooth_pts=False, cyclic=True))
    return group("saddle", o, s=s)


def staff(L=1.35, m=None):
    m = m or wood("#5c391d", "#9a6a3c", 1.6, "Z", 0.55, 0.4)
    p = [(0, 0, 0), (0.012, 0.0, 0.5), (0, 0.01, 1.05), (0.01, 0, L - 0.1), (0.05, 0, L), (0.1, 0, L - 0.02), (0.115, 0, L - 0.09)]
    return group("staff", [tube(p, 0.015, m, radii=[0.8, 0.95, 1, 1.1, 1.1, 1.05, 0.9], res=6)])


def pouch(r=0.06, m=None, open_=True, coins_=True):
    """Tanga to'la charm hamyon"""
    m = m or plain("#7a4a28", 0.6, bump=0.6, bs=50, coat=0.1)
    b = lathe(shell(spline([(0, 0), (r * 0.7, 0.002), (r * 1.05, r * 0.45), (r * 0.9, r * 1.05), (r * 0.5, r * 1.42), (r * 0.74, r * 1.75)], 8), 0.003), m, 120)
    for v in b.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        k = max(0, (v.co.z / r - 0.7)) * 0.13
        q = 1 + k * math.sin(a * 11) + 0.03 * math.sin(a * 3 + 1)
        v.co.x *= q
        v.co.y *= q
    o = [b, tube([(math.cos(a) * r * 0.53, math.sin(a) * r * 0.53, r * 1.41) for a in np.linspace(0, 6.283, 36, endpoint=False)], 0.0026, plain("#d9bd85", 0.9), cyclic=True, smooth_pts=False)]
    if coins_:
        o.append(T(coins(12, 0.0115, True, r * 0.36, 4), (0, 0, r * 1.5)))
    return group("pouch", o)


def sack(h=0.62, r=0.24, m=None, fill="grain", seed=1, c="#c9a35f"):
    """Ochiq qop va don"""
    m = m or fabric("#b89a6c", None, 90, 0.8)
    b = lathe(shell(spline([(0, 0), (r * 0.8, 0.0), (r * 1.08, h * 0.2), (r * 1.02, h * 0.62), (r * 0.9, h * 0.86), (r * 1.02, h * 0.95), (r * 1.1, h * 0.9)], 8), 0.012), m, 90)
    for v in b.data.vertices:
        a = math.atan2(v.co.y, v.co.x)
        q = 1 + 0.035 * math.sin(a * 5 + seed) + 0.03 * math.sin(a * 9 + v.co.z * 14)
        v.co.x *= q
        v.co.y *= q
    o = [b]
    if fill:
        o.append(T(heap(r * 0.93, r * 0.36, c, seed, 1500), (0, 0, h * 0.8)))
    return group("sack", o)


def heap(r=0.1, h=0.05, c="#c9a35f", seed=1, n=1600, size=None, base=True, hole=None, c2=None):
    """Don uyumi: yuzasi haqiqiy donlardan"""
    rn = random.Random(seed)
    size = size or r * 0.035
    f = lambda q: h * (1 - (q / r) ** 1.7)
    o = [T(grid(r * 2, r * 2, 60, 60, lambda x, y: np.maximum(-0.002, h * (1 - (np.hypot(x, y) / r) ** 1.7)) - size * 0.6 - (0 if not hole else hole[2] * np.exp(-((x - hole[0]) ** 2 + (y - hole[1]) ** 2) / hole[3] ** 2)), plain(c, 0.8, bump=0.6, bs=300)), (0, 0, 0))]
    ms = [plain(c, 0.5, sss=0.15)] + ([plain(c2, 0.2, coat=0.4)] if c2 else [])
    bs = [lathe([(0.0001, -size * 1.5), (size * 0.6, -size * 0.9), (size * 0.78, 0), (size * 0.55, size), (0.0001, size * 1.5)], m, 9) for m in ms]
    for i in range(n):
        a, q = rn.uniform(0, 6.28), r * math.sqrt(rn.random())
        x, y = math.cos(a) * q, math.sin(a) * q
        z = max(0, f(q))
        b = bs[0]
        if hole:
            d2 = ((x - hole[0]) ** 2 + (y - hole[1]) ** 2) / hole[3] ** 2
            z -= hole[2] * math.exp(-d2)
            if d2 < 1.1 and c2:
                b = bs[1]
        o.append(dup(b, (x, y, z), (rn.uniform(50, 130), 0, rn.uniform(0, 360)), rn.uniform(0.85, 1.15)))
    for b in bs:
        bpy.data.objects.remove(b)
    return group("heap", o)


def cheese_milk():
    pass


def wall_lantern(x, y, z, lit="fire", power=14, h=0.3):
    T(lantern(h, power=power, lit=lit), (x, y - 0.22, z))
    k = h / 0.26
    tube([(x, y - 0.22, z + 0.268 * k), (x, y - 0.2, z + 0.34 * k), (x, y + 0.05, z + 0.34 * k)], 0.009, metal("#3a322a", 0.5, 0.3, 0.3))


def whale(L=9.0):
    """Ko'k kit: cho'zinchoq gavda, tomoq burmalari, ko'krak suzgichlari va keng dum. Boshi -x tomonda"""
    tt = [0, .012, .04, .09, .16, .25, .35, .5, .65, .78, .88, .95, 1.0]
    ww = [.002, .017, .031, .046, .058, .066, .068, .062, .046, .028, .015, .008, .006]
    up = [.000, .006, .013, .022, .034, .045, .051, .052, .044, .032, .023, .017, .013]
    dn = [.004, .018, .036, .055, .072, .081, .079, .062, .043, .030, .022, .016, .012]
    n, k = 170, 150
    bend = lambda t: 0.03 * math.sin(t * 3.4 - 0.5) + 0.10 * max(0, t - 0.55) ** 1.6
    vs, fs = [], []
    for i in range(n + 1):
        t = (i / n) ** 1.25
        w, u, d = (1.32 * float(np.interp(t, tt, q)) for q in (ww, up, dn))
        for j in range(k):
            a = 2 * math.pi * j / k
            c, q = math.cos(a), math.sin(a)
            g = 1.0
            if q < 0.12 and 0.02 < t < 0.56:  # tomoq burmalari
                g -= 0.028 * (0.5 + 0.5 * math.cos(a * 46)) * min(1, (0.12 - q) * 3) * min(1, (t - 0.02) * 25) * min(1, (0.56 - t) * 9)
            sh = 1 - 0.16 * max(0, q) * abs(c)
            vs.append(((t - 0.5) * L, c * w * L * g * sh, (bend(t) + q * (u if q > 0 else d) * g) * L))
    for i in range(n):
        for j in range(k):
            fs.append((i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j))
    nn = N("whale")
    v = nn.obj((1, 1, 1))
    z = nn.n("SeparateXYZ", {"Vector": nn.n("NewGeometry").outputs["Normal"]}).outputs[2]
    c = nn.mix(nn.ramp(nn.noise(v, 7 / L * 6, 8, 0.7), [(0.42, 0.0), (0.66, 1.0)]), "#142c38", "#3f606a")
    c = nn.mix(nn.ramp(z, [(0.0, 1.0), (0.42, 0.0)]), c, "#86a4a6")
    b = nn.n("BsdfPrincipled", {"Base Color": c, "Roughness": 0.42, "Specular IOR Level": 0.4})
    m = nn.done(b)
    o = [mesh("kit", vs, fs, m)]

    def foil(name, le, ch, pos, U, V=18, th=0.010):
        """Yupqa qanotsimon sirt: le(u) — old qirra, ch(u) — eni, pos(u) — o'rni"""
        for sg in (1, -1):
            a, f = [], []
            for i in range(U + 1):
                q = i / U
                for j in range(V + 1):
                    r = j / V
                    x = le(q) + ch(q) * r
                    y, z0 = pos(q)
                    a.append((x * L, y * L, (z0 + sg * th * ch(q) / 0.07 * math.sin(math.pi * r ** 0.6)) * L))
            for i in range(U):
                for j in range(V):
                    p = i * (V + 1) + j
                    f.append((p, p + 1, p + V + 2, p + V + 1) if sg > 0 else (p, p + V + 1, p + V + 2, p + 1))
            o.append(mesh(name, a, f, m))

    e = bend(1.0)
    foil("fluke", lambda q: 0.452 + 0.105 * abs(2 * q - 1) ** 1.25, lambda q: 0.0008 + (0.078 - 0.022 * math.exp(-((2 * q - 1) / 0.12) ** 2)) * max(0, 1 - abs(2 * q - 1)) ** 0.55,
         lambda q: ((2 * q - 1) * 0.135, e + 0.012 + 0.03 * abs(2 * q - 1) ** 1.6), 60)
    for s in (-1, 1):
        foil("fin", lambda q: -0.262 + 0.115 * q ** 1.15, lambda q: 0.0008 + 0.058 * max(0, 1 - q ** 2.4) ** 0.6,
             lambda q, s=s: (s * (0.066 + 0.17 * q), bend(0.25) - 0.055 - 0.06 * q), 30)
    foil2 = [((0.262 + 0.05 * r + 0.018 * q) * L, 0.0025 * L * (1 - q) * math.sin(math.pi * r) * sg, (bend(0.8) + 0.034 + 0.022 * q * (1 - r) ** 0.5) * L) for sg in (1, -1) for q in (0, 0.33, 0.66, 1) for r in (0, 0.25, 0.5, 0.75, 1)]
    o.append(mesh("dorsal", foil2, [(g + i * 5 + j, g + i * 5 + j + 1, g + i * 5 + j + 6, g + i * 5 + j + 5) for g in (0, 20) for i in range(3) for j in range(4)], m))
    return group("whale", o)


def tarnov(x, y, z, L=0.3, r=0.05, fall=0.4, m=None, st=0.011, seed=1):
    """Devordan chiqqan tosh novdan oqib tushayotgan suv. (x, y, z) — novning devordagi o'rta nuqtasi, uchi -y tomonda; fall — suv tushadigan balandlik"""
    m = m or stone("#8d8172", "#c9bba6", 5)
    a = [math.pi + math.pi * i / 16 for i in range(17)]
    ring = [(math.cos(q) * r, math.sin(q) * r) for q in a] + [(math.cos(q) * r * 0.72, math.sin(q) * r * 0.72) for q in reversed(a)]
    vs, fs, K, n = [], [], 14, len(ring)
    for j in range(K + 1):
        t = j / K
        k = 1.0 + 0.16 * (1 - t) ** 2 + (0.07 if j == K else 0)
        for u, v in ring:
            w = 1 + 0.02 * mnoise.noise(V((u * 40, t * 9, v * 40 + seed)))
            vs.append((x + u * k * w, y - L * t, z + v * k * w - 0.035 * t))
    for j in range(K):
        for i in range(n):
            fs.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
    fs += [tuple(range(n))[::-1], tuple(K * n + i for i in range(n))]
    o = [mesh("tarnov", vs, fs, m)]
    # nov ichidagi suv
    wz, ww = z - r * 0.34, r * 0.66
    pv = [(x + ww * (2 * i / 6 - 1), y - (L + 0.004) * j / 12, wz - 0.035 * j / 12 - (0.0035 if j == 12 else 0)) for j in range(13) for i in range(7)]
    pf = [(j * 7 + i, j * 7 + i + 1, j * 7 + i + 8, j * 7 + i + 7) for j in range(12) for i in range(6)]
    w = mesh("suv", pv, pf, water("#dff1ee", 0.12, 40))
    w.pass_index = 2
    o.append(w)
    # sharsharacha: parabola bo'ylab, pastga ingichkalashadi
    rn = random.Random(seed)
    z0, y0, N_ = wz - 0.035, y - L + 0.006, 26
    for q in range(3):
        dx, ph = (0, -0.5, 0.45)[q] * st, rn.uniform(0, 6)
        pts, rad = [], []
        for i in range(N_ + 1):
            t = i / N_
            pts.append((x + dx * (1 - 0.6 * t) + 0.0012 * math.sin(t * 17 + ph), y0 - 0.075 * math.sqrt(t) * (fall / 0.4) ** 0.5, z0 - (fall - (z - z0) + 0.0) * t))
            rad.append((1.5 - 0.95 * t ** 0.6) * (1 + 0.16 * math.sin(t * 31 + ph) * t) * (1, 0.62, 0.55)[q])
        s_ = tube(pts, st, water("#eaf7f5", 0.25, 90), radii=rad, res=6)
        s_.pass_index = 2
        o.append(s_)
    # ko'pik halqasi
    fy = y0 - 0.075 * (fall / 0.4) ** 0.5
    fm = plain("#eef6f4", 0.25, coat=0.4)
    for i in range(46):
        q, d = rn.uniform(0, 6.283), abs(rn.gauss(0, st * 1.7)) + st * 0.7
        b = lathe([(0, 0), (1, 0.0), (0.9, 0.35), (0.5, 0.75), (0, 0.85)], fm if i % 3 else wet(), 14)
        T(b, (x + math.cos(q) * d, fy + math.sin(q) * d, z - fall), (0, 0, 0), rn.uniform(0.0012, 0.0034))
        o.append(b)
    return group("tarnov", o)
