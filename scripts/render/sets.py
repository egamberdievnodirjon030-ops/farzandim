"""Muhitlar: xona, stol usti, masjid ichi, ko'cha, cho'l, bog', dengiz, tungi osmon va kun vaqtlari yorug'ligi"""
from things import *
from arch import *
from flora import *
from reg import scene

W_ = {}

# ── kun vaqtlari ─────────────────────────────────────────────────
# osmon: [(balandlik, rang)], kuch, atrof yorug'lik, shafaq; quyosh: balandlik, azimut, kuch, rang; tuman rangi
TODS = {
    "fajr": dict(sky=[(-0.1, "#a88a80"), (0.0, "#bd9883"), (0.045, "#9a8f9c"), (0.13, "#5f7aa0"), (0.36, "#2a4675"), (0.8, "#122347")], k=0.62, light=0.6, warm=(24, "#ffa25e", 0.75, 1, 16),
                 sun=None, haze=("#7f8298", 230, 0.5), key=0.115, fx=dict(stars=0.4, cloud=(0.4, 0.7, 1.0, [0.5, 0.36, 0.34], [0.13, 0.17, 0.28]))),
    "morning": dict(sky=[(-0.1, "#f0cfa4"), (0.0, "#f4d7ae"), (0.07, "#e6d6bd"), (0.24, "#a6c5d8"), (0.7, "#4b85b9")], k=1.0, light=0.95, warm=(58, "#ffbe72", 0.75, 5, 9),
                    sun=(15, 112, 6.4, "#ffc88c", 0.8), haze=("#e6cfae", 280, 0.45), key=0.21, fx=dict(cloud=(0.4, 0.9, 1.0, [1.3, 1.12, 0.92], [0.62, 0.62, 0.66]))),
    "noon": dict(sky=[(-0.1, "#dfe3dc"), (0.0, "#dbe5e6"), (0.1, "#a9cbe0"), (0.35, "#5f9fd2"), (0.8, "#2b6db4")], k=1.0, light=1.1, warm=None,
                 sun=(58, 122, 6.6, "#fff3df", 0.55), haze=("#d5dfe2", 380, 0.45), key=0.25, fx=dict(cloud=(0.44, 1.0, 1.0, [1.7, 1.66, 1.6], [0.72, 0.78, 0.86]), heat=0.5)),
    "asr": dict(sky=[(-0.1, "#eed3a0"), (0.0, "#f1d9ab"), (0.09, "#dfd3b8"), (0.28, "#8db2c9"), (0.75, "#3a74a8")], k=1.0, light=0.9, warm=(-60, "#ffd084", 0.7, 12, 7),
                sun=(25, -116, 7.0, "#ffd79e", 0.6), haze=("#e2d0ac", 300, 0.45), key=0.215, fx=dict(cloud=(0.4, 0.9, 1.0, [1.4, 1.26, 1.04], [0.66, 0.65, 0.68]))),
    "maghrib": dict(sky=[(-0.1, "#d9854a"), (0.0, "#eb9a55"), (0.05, "#dd9a6a"), (0.15, "#a48a90"), (0.38, "#506890"), (0.8, "#223765")], k=0.9, light=0.7, warm=(-22, "#ff9a3c", 1.5, 1, 18),
                    sun=(5, -84, 2.6, "#ff9c55", 1.2), haze=("#c08a68", 240, 0.5), key=0.14, fx=dict(stars=0.1, cloud=(0.5, 0.7, 1.0, [1.3, 0.62, 0.32], [0.3, 0.24, 0.32]))),
    "isha": dict(sky=[(-0.1, "#232f45"), (0.0, "#26344d"), (0.1, "#1a2740"), (0.3, "#0f1930"), (0.8, "#080f20")], k=0.4, light=0.85, warm=None,
                 sun=(38, -52, 0.36, "#b4ccff", 0.7), haze=("#1c2a40", 200, 0.6), key=0.052, fx=dict(stars=1.0, cloud=(0.3, 0.5, 1.0, [0.16, 0.2, 0.3], [0.05, 0.07, 0.12]))),
}


def light(tod="morning", **o):
    """Tashqi yorug'lik: osmon, quyosh/oy. Metama'lumot (haze, key, fx) qaytaradi."""
    p = dict(TODS[tod])
    p.update(o)
    gradsky(p["sky"], p["k"], p["light"], None, p["warm"])
    if p["sun"]:
        e, a, pw, c, an = p["sun"]
        sun(e, a, pw, c, an, p.get("sung"))
    fx = {k: (list(v) if isinstance(v, tuple) else v) for k, v in p["fx"].items()}
    h = p["haze"]
    return dict(haze=(h[0], h[1], h[2], False, p.get("hazek", 1.0 if tod not in ("isha", "fajr") else 0.55)), key=p["key"], fx=fx)


def merge(m, **o):
    fx = dict(m.get("fx", {}))
    fx.update(o.pop("fx", {}))
    m = {**m, **o}
    m["fx"] = fx
    return m


# ── tekisliklar ──────────────────────────────────────────────────
def horizon(cam):
    return cam


def table(kind="wood", c=None, sz=3.0, z=0.0, rot=0):
    if kind == "wood":
        o = box(sz, sz, 0.08, wood("#4e3019", "#93653a", 1.1, "X", 0.5, 0.25), 0.004, (0, 0, -0.04))
    elif kind == "dark":
        o = box(sz, sz, 0.08, wood("#23150c", "#51341f", 1.0, "X", 0.42, 0.25), 0.004, (0, 0, -0.04))
    elif kind == "lime":
        o = box(sz, sz, 0.08, lime(c or "#e9dfcc", 4), 0, (0, 0, -0.04))
    elif kind == "stone":
        o = box(sz, sz, 0.08, stone("#8b7f70", "#c2b5a1", 1.6), 0, (0, 0, -0.04))
    elif kind == "clay":
        o = box(sz, sz, 0.08, mudplaster("#a67c52", "#cfa97a"), 0, (0, 0, -0.04))
    elif kind == "sand":
        o = T(grid(sz, sz, 260, 260, lambda x, y: (fbm(x * 3, y * 3, 4, 3) - 0.5) * 0.035 + (fbm(x * 14, y * 14, 3, 5) - 0.5) * 0.006, sand("#bd8e58", "#e0ba84", 0.5, 6)), (0, 0, 0))
    elif kind == "mat":
        o = T(grid(sz, sz, 2, 2, lambda x, y: x * 0, palm_mat()), (0, 0, 0))
    else:
        o = T(cloth_drape(min(sz, 1.7), min(sz, 1.4), fabric(c or "#efe6d3", None, 170), 0.006, 3), (0, 0.1, 0.0))
    if z or rot:
        T(o, (o.location.x, o.location.y, o.location.z + z), (0, 0, rot))
    return o


@mat
def palm_mat(c1="#a9834d", c2="#d9b97f", k=26):
    """Xurmo bargidan to'qilgan bo'yra: diagonal to'qima"""
    n = N("palmmat")
    v = n.obj()
    s = n.n("SeparateXYZ", {0: v})
    x, y = s.outputs[0], s.outputs[1]
    a = n.math("MULTIPLY", n.math("ADD", x, y), k)
    b = n.math("MULTIPLY", n.math("SUBTRACT", x, y), k)
    fa, fb = n.math("FRACT", a), n.math("FRACT", b)
    ch = n.math("MODULO", n.math("ADD", n.math("FLOOR", a), n.math("FLOOR", b)), 2.0)
    ch = n.math("ABSOLUTE", ch)
    ra = n.math("SINE", n.math("MULTIPLY", fa, math.pi))
    rb = n.math("SINE", n.math("MULTIPLY", fb, math.pi))
    h = n.math("ADD", n.math("MULTIPLY", ra, ch), n.math("MULTIPLY", rb, n.math("SUBTRACT", 1.0, ch)))
    ns = n.noise(v, 60, 4, 0.6)
    ns2 = n.noise(v, 2.2, 3, 0.5)
    col = n.mix(n.math("ADD", n.math("MULTIPLY", ns, 0.55), n.math("MULTIPLY", ns2, 0.5)), c1, c2)
    col = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", 1.0, h), 0.55), col, "#6d4e27")
    n.done(n.bsdf(col, 0.62, n.bump(n.math("ADD", h, n.math("MULTIPLY", ns, 0.35)), 0.55, 0.01)))
    return n.m


# ── xona ─────────────────────────────────────────────────────────
def holes(w, cuts):
    """cuts: [(x, z, kenglik, balandlik, o'tkirlik)] — devor old yuzasi y=0, ichkariga +y"""
    out = []
    for x, z, cw, ch, pt in cuts:
        c = prism(archshape(cw, ch, 1.2, pt), 1.2, None, "cut", (x, 0.0, z))
        cutter(w, c)
        out.append(c)
    return out


def wallpiece(w, h, m, cuts=(), t=0.4, seed=1, n=36):
    """Devor: old yuzasi y=0, markazi x=0"""
    b = rough_box(w, t, h, m, (0, t / 2, 0), amp=0.028, seed=seed, n=n, taper=0, cr=0.02)
    c = holes(b, cuts) if cuts else []
    return group("wall", [b] + c)


def beams(w, d, h, m=None, along="y", step=0.55, palm_=True):
    wd = m or wood("#3d2616", "#74502f", 1.0, "Y" if along == "y" else "X", 0.75, 0.5)
    o = []
    r = random.Random(4)
    k = int((w if along == "y" else d) / step)
    for i in range(k + 1):
        q = i * step + r.uniform(-0.03, 0.03)
        a = (-w / 2 + q, -0.6, h) if along == "y" else (-w / 2, q, h)
        b = (-w / 2 + q, d + 0.1, h) if along == "y" else (w / 2, q, h)
        mid = tuple((a[j] + b[j]) / 2 + r.uniform(-0.015, 0.015) for j in range(3))
        o.append(tube([a, mid, b], 0.06 * r.uniform(0.85, 1.15), wd, res=4))
    if palm_:
        o.append(box(w, d + 0.8, 0.04, palm_mat("#7d6038", "#a98a58", 14), 0, (0, d / 2 - 0.3, h + 0.09)))
    return group("beams", o)


def room(w=4.2, d=3.2, h=2.7, m=None, back=(), left=(), right=(), floor="mat", ceil=True, m2=None, open_front=True):
    """Loy/oq suvoqli xona. Kamera y<0 tomonda. back/left/right: teshiklar [(x|y, z, w, h, ptd)]"""
    m = m or lime("#e9d9ba", 1.0, 0.5)
    o = [T(wallpiece(w + 0.8, h + 0.25, m, back, seed=2), (0, d, 0))]
    o.append(T(wallpiece(d + 1.6, h + 0.25, m2 or m, [(-(y - d / 2 + 0.3), z, a, b, p) for y, z, a, b, p in left], seed=3), (-w / 2, d / 2 - 0.3, 0), (0, 0, 90)))
    o.append(T(wallpiece(d + 1.6, h + 0.25, m2 or m, [((y - d / 2 + 0.3), z, a, b, p) for y, z, a, b, p in right], seed=4), (w / 2, d / 2 - 0.3, 0), (0, 0, -90)))
    fm = {"mat": lambda: palm_mat(), "clay": lambda: mudplaster("#9a734b", "#c39e70"), "wood": lambda: wood("#4b2e18", "#8a5f37", 0.9, "Y", 0.45), "lime": lambda: lime("#d8cbb3", 2), "stone": lambda: stone("#9d9181", "#cbbfac", 1.2)}[floor]()
    o.append(box(w + 0.8, d + 2.6, 0.1, fm, 0, (0, d / 2 - 0.9, -0.05)))
    if ceil:
        o.append(beams(w + 0.2, d, h))
    return o


def niche_fill(x, z, y, w=0.5, h=0.7, m=None):
    """Tokcha orqasi (devor teshigi berkitiladi)"""
    return box(w + 0.2, 0.04, h + 0.2, m or lime("#dccfb8", 1.0, 0.5), 0, (x, y + 0.22, z + h / 2))


def window(x, z, y, w, h, kind="lattice", side=None, glass_=False):
    """Deraza panjarasi (back devor uchun)"""
    wd = wood("#3b2413", "#6e4a2b", 1.0, "Z", 0.6)
    if kind == "lattice":
        la = lattice(w, h, wd, k=6, t=0.018)
    else:
        la = shutters(w, h, wd, 78)
    if side == "left":
        return T(la, (x, y, z), (0, 0, 90))
    if side == "right":
        return T(la, (x, y, z), (0, 0, -90))
    return T(la, (x, y + 0.14, z))


def shutters(w, h, m, ang=80):
    o = []
    for s in (-1, 1):
        g = []
        for k in range(3):
            g.append(box(w / 2 / 3 - 0.004, 0.02, h - 0.01, m, 0.003, ((k + 0.5) * w / 6 * -s, 0, h / 2)))
        for z in (0.16, 0.84):
            g.append(box(w / 2 - 0.02, 0.03, 0.045, m, 0.004, (-s * w / 4, -0.012, h * z)))
        q = group("sh", g)
        T(q, (s * w / 2, -0.1, 0), (0, 0, -s * ang))
        o.append(q)
    return group("shutters", o)


def outside(tod="morning", y=60, palms=True):
    """Deraza ortidagi yorug' manzara"""
    if palms:
        palm(5, 24, (-1.8, y * 0.16, -0.6), 4, 1, seed=8)
    return None


def sunbeam(elev, azim, power, color, g=None, ang=0.5):
    return sun(elev, azim, power, color, ang, g)


# ── masjid ichi ──────────────────────────────────────────────────
def column(h=2.6, r=0.17, m=None, cap=True):
    m = m or lime("#eee4d0", 2, 0.25)
    p = [(0, 0), (r * 1.45, 0), (r * 1.45, 0.1), (r * 1.3, 0.13), (r * 1.3, 0.2), (r * 1.05, 0.25), (r, 0.3), (r * 0.94, h - 0.36), (r * 1.02, h - 0.33), (r * 1.02, h - 0.3), (r * 0.98, h - 0.28), (r * 1.2, h - 0.16), (r * 1.5, h - 0.06), (r * 1.55, h), (0, h)]
    return lathe(p, m, 48)


def hall(nx=3, ny=5, bx=2.9, by=2.7, h=1.95, m=None, carpet="rug1", mihrab=True, lamps=True, lit="fire", trim="#cfa963", y0=0.0, lamp_power=30):
    """Ravoqli masjid zali: ustunlar, ravoqlar, gilam saflari, mehrob, osma chiroqlar"""
    m = m or lime("#efe6d5", 1.6, 0.25)
    o = []
    col = column(h, 0.16, m)
    span = []
    for j in range(ny):
        y = y0 + j * by
        for i in range(nx + 1):
            x = -nx * bx / 2 + i * bx
            o.append(dup(col, (x, y, 0)))
            if i < nx:
                span.append((x + bx / 2, y))
    a = archwall(bx, 2.16, 0.34, bx - 0.4, 1.94, m)
    for x, y in span:
        o.append(dup(a, (x, y, h)))
    ab = archwall(by, 2.16, 0.3, by - 0.4, 1.8, m)
    for j in range(ny - 1):
        for i in range(nx + 1):
            o.append(dup(ab, (-nx * bx / 2 + i * bx, y0 + (j + 0.5) * by, h), (0, 0, 90)))
    for q in (a, ab, col):
        T(q, (0, 0, -80))
    D = ny * by
    o.append(box(nx * bx + 3, D + 4, 0.1, m, 0, (0, y0 + D / 2 - 1, h + 2.2)))
    yb = y0 + (ny - 1) * by + 1.9
    W = nx * bx + 0.8
    if mihrab:
        mw = wallpiece(W, h + 2.24, m, [(0, 0.0, 1.15, 2.35, 0.42)], t=0.5, seed=3)
        T(mw, (0, yb, 0))
        o.append(mw)
        nb = lathe([(0.56, 0), (0.56, 1.7), (0.5, 1.95), (0.36, 2.2), (0.0, 2.42)], lime("#d9ccb2", 2, 0.25), 48)
        T(nb, (0, yb + 0.12, 0))
        o.append(nb)
        fr = arch_frame(1.24, 2.45, 0.1, 0.05, plain(trim, 0.35, 0.8, bump=0.3, bs=90), 0.42)
        T(fr, (0, yb - 0.02, 0))
        o.append(fr)
    else:
        o.append(T(wallpiece(W, h + 2.24, m, [], t=0.4, seed=3), (0, yb, 0)))
    for s in (-1, 1):
        o.append(T(wallpiece(D + 3, h + 2.24, m, [((j - ny / 2 + 0.55) * by, 0.9, 0.95, 1.75, 0.42) for j in range(ny)], t=0.45, seed=4), (s * (W / 2), y0 + D / 2 - 0.8, 0), (0, 0, -90 * s)))
    # gilam
    cm = carpet_rows()
    o.append(T(grid(W, D + 4, 2, 2, lambda x, y: x * 0, cm), (0, y0 + D / 2 - 1.2, 0.004)))
    if lamps:
        for j in range(ny - 1):
            for i in range(nx):
                q = mosque_lamp(lit if j < 3 else None, power=lamp_power)
                T(q, (-nx * bx / 2 + (i + 0.5) * bx, y0 + (j + 0.5) * by, 2.2))
                o.append(q)
    return o


@mat
def carpet_rows(c1="#1f5a43", c2="#17452f", gold="#c9a55a", step=1.24):
    """Saf-saf gilam: chiziqlar va mayda naqsh"""
    n = N("carpet")
    v = n.obj()
    s = n.n("SeparateXYZ", {0: v})
    x, y = s.outputs[0], s.outputs[1]
    f = n.math("FRACT", n.math("DIVIDE", y, step))
    line = n.ramp(f, [(0.0, 1.0), (0.028, 1.0), (0.03, 0.0), (0.045, 0.0), (0.047, 1.0), (0.056, 1.0), (0.058, 0.0), (0.94, 0.0), (0.942, 1.0), (0.952, 1.0), (0.954, 0.0), (0.97, 0.0), (0.972, 1.0), (1.0, 1.0)])
    u = n.math("FRACT", n.math("MULTIPLY", x, 1.9))
    w = n.math("FRACT", n.math("MULTIPLY", y, 1.9 * 1.24 / step * 0.8 + 0.8))
    d = n.math("ADD", n.math("ABSOLUTE", n.math("SUBTRACT", u, 0.5)), n.math("ABSOLUTE", n.math("SUBTRACT", w, 0.5)))
    dia = n.ramp(d, [(0.0, 1.0), (0.06, 1.0), (0.075, 0.0), (0.2, 0.0), (0.215, 1.0), (0.245, 1.0), (0.26, 0.0), (1.0, 0.0)])
    ns = n.noise(v, 420, 2, 0.5)
    big = n.noise(v, 2.0, 3, 0.5)
    col = n.mix(big, c1, c2)
    col = n.mix(n.math("MULTIPLY", dia, 0.62), col, gold)
    col = n.mix(n.math("MULTIPLY", line, 0.85), col, gold)
    col = n.mix(n.math("MULTIPLY", ns, 0.35), col, "#0c2418")
    n.done(n.bsdf(col, 0.95, n.bump(ns, 0.7, 0.004), sheen=0.5))
    return n.m


def archwall(w, h, t, aw, ah, m, pointed=0.42):
    """Ravoqli devor bo'lagi: pastki markazi (0,0,0)"""
    b = box(w, t, h, m, 0)
    T(b, (0, 0, h / 2))
    c = prism([(x, z) for x, z in archshape(aw, ah, 1.0, pointed)], 1.2, None, "cut", (0, 0, -0.01))
    cutter(b, c)
    return bake_(b, [c])


def bake_(o, rm=()):
    """Modifikatorlarni qo'llash (ko'paytirish arzon bo'lishi uchun)"""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear()
    o.data = me
    for c in rm:
        bpy.data.objects.remove(c)
    return o


def mosque_lamp(lit="fire", s=1.0, power=30):
    """Osma shisha qandil"""
    br = metal("#c89a4a", 0.25, 0.1, 0.3)
    o = []
    g = lathe(shell(spline([(0, 0), (0.03, 0.0), (0.035, 0.02), (0.02, 0.035), (0.06, 0.07), (0.1, 0.13), (0.085, 0.19), (0.05, 0.22), (0.075, 0.27), (0.1, 0.3)], 6), 0.003), glass("#fff0d2", 0.18), 48)
    g.visible_shadow = False
    o.append(g)
    o.append(lathe([(0.101, 0.298), (0.106, 0.3), (0.104, 0.31), (0.098, 0.308)], br, 48))
    o.append(lathe([(0.102, 0.122), (0.106, 0.13), (0.102, 0.138)], br, 48))
    for k in range(3):
        a = k * 2.094
        o.append(tube([(math.cos(a) * 0.1, math.sin(a) * 0.1, 0.3), (0, 0, 0.62)], 0.0022, br, res=2, smooth_pts=False))
    o.append(tube([(0, 0, 0.62), (0, 0, 2.2)], 0.003, br, res=2, smooth_pts=False))
    if lit:
        o += flame((0, 0, 0.13), 1.5, lit, power, "#ffb066")
    return group("qandil", o, s=s)


# ── tashqi muhit ─────────────────────────────────────────────────
gz = lambda x, y: (fbm(np.asarray(x) * 0.12, np.asarray(y) * 0.12, 4, 3) - 0.5) * 0.35 + (fbm(np.asarray(x) * 0.9, np.asarray(y) * 0.9, 3, 9) - 0.5) * 0.05


def gzv(x, y):
    return float(gz(np.array([x]), np.array([y]))[0])


def ground(sx=120, sy=130, m=None, n=360, y=None, fn=None):
    y = y if y is not None else (50 if sy >= 100 else sy / 2 - 5)
    return terrain(sx, sy, n, lambda x, yy: (fn or gz)(x, yy + y), m or sand("#b98d5d", "#dcb88a", 0.25, 0.8), (0, y, 0))


def put(o, x, y, dz=0.0, rot=None):
    return T(o, (x, y, gzv(x, y) + dz), rot)


def yard(c1="#a07a4c", c2="#d0ab78", seed=3, grass_=True, mud=False):
    """Hovli: tekislangan tuproq-qum, mayda toshlar, izlar, quruq o't"""
    m = mudplaster(c1, c2, True, 1.6) if mud else sand(c1, c2, 0.12, 1.6)
    f = lambda x, y: (fbm(x * 0.9, y * 0.9, 4, seed) - 0.5) * 0.07 + (fbm(x * 5, y * 5, 4, seed + 4) - 0.5) * 0.028
    T(grid(14, 14, 420, 420, f, m), (0, 4.4, -0.006))
    T(grid(120, 120, 60, 60, lambda x, y: (fbm(x * 0.1, y * 0.1, 3, 3) - 0.5) * 0.2, m), (0, 58, -0.12))
    rocks(230, lambda r: (r.uniform(-5, 5), r.uniform(-0.5, 9)), 0.004, 0.026, stone("#8f7f68", "#c9b797", 3), seed + 2, lambda x, y: 0.0)
    rocks(26, lambda r: (r.choice([-1, 1]) * r.uniform(1.2, 4.5), r.uniform(0.6, 9)), 0.03, 0.075, stone("#83745f", "#b8a68a", 3), seed + 5, lambda x, y: -0.006)
    if grass_:
        gm = leaf("#8a7a3e", "#b9a35c", 0.7, 0.2)
        r = random.Random(seed)
        cs = [(r.choice([-1, 1]) * r.uniform(1.1, 3.6), r.uniform(1.5, 6)) for _ in range(9)]
        grass(lambda q: (lambda c: (c[0] + q.gauss(0, 0.07), c[1] + q.gauss(0, 0.06)))(q.choice(cs)), 900, 0.13, gm, w=0.003)


def drape(o, x, y, rz=0, lift=0.004, f=None):
    """To'shamani (guruh) notekis yerga yotqizish: har nuqtasi yer balandligiga ergashadi"""
    f = f or gz
    c, s = math.cos(math.radians(rz)), math.sin(math.radians(rz))
    for q in o.children:
        if q.type == "MESH":
            a = np.empty(len(q.data.vertices) * 3, np.float32)
            q.data.vertices.foreach_get("co", a)
            a = a.reshape(-1, 3)
            a[:, 2] += f(x + a[:, 0] * c - a[:, 1] * s, y + a[:, 0] * s + a[:, 1] * c) + lift
            q.data.vertices.foreach_set("co", a.ravel())
            q.data.update()
        else:
            for sp in q.data.splines:
                for p in (sp.bezier_points if sp.type == "BEZIER" else sp.points):
                    p.co.z += float(np.asarray(f(np.array([x + p.co.x * c - p.co.y * s]), np.array([y + p.co.x * s + p.co.y * c]))).ravel()[0]) + lift
    return T(o, (x, y, 0), (0, 0, rz))


def meadow(water_=False, seed=2, y0=0.0, y1=13, x=6, n=15000, h=0.15, flowers=30, keep=None, flat=None):
    """Yashil maysazor va gullar (bog', jannat ramzi)"""
    m = sand("#4f5f2c", "#7a8a45", 0.0, 1.5)
    # flat=(x, y, r): shu joy atrofida yer tekis — to'shalgan narsa muallaq turmasin
    w = (lambda a, b: np.clip(1.6 - np.hypot(a - flat[0], b + 28 - flat[1]) / flat[2], 0, 1)) if flat else (lambda a, b: 0.0)
    T(grid(60, 60, 400, 400, lambda a, b: (fbm(a * 0.2, b * 0.2, 4, seed) - 0.5) * 0.25 * (1 - w(a, b)) + 0.056 * w(a, b), m), (0, 28, -0.06))
    T(grid(3600, 1500, 3, 3, lambda a, b: a * 0, m), (0, 795, -0.32))  # ufqqacha maysazor — tog' etagida osmon ko'rinib qolmasin
    ok = keep or (lambda a, b: True)

    def ar(q):
        for _ in range(20):
            a, b = q.uniform(-x, x), y0 + (y1 - y0) * q.random() ** 1.5
            if ok(a, b):
                return a, b
        return 99, 0

    grass(ar, n, h, leaf("#3f6a22", "#8fae48", 0.5, 0.45), w=0.0045)
    r = random.Random(seed)
    for i in range(flowers):
        a, b = ar(r)
        T(petal_flower(r.choice(["#f7f3ff", "#ffd9d2", "#ffe79a", "#cfd6ff", "#e98aa0"]), "#d8a628", 7, 0.045, 0.018, stem=0.2, seed=i), (a, b, 0.0), (r.uniform(-14, 14), r.uniform(-14, 14), 0), r.uniform(0.7, 1.2))


def H(x, y, w=4.2, d=3.6, h=2.9, rot=0, seed=1, **k):
    k.setdefault("doorx", None)
    return house(w, d, h + 0.25, (x, y, min(gzv(x, y), gzv(x - w * 0.4, y - d * 0.5), gzv(x + w * 0.4, y - d * 0.5)) - 0.1), rot, seed, **k)


def P(x, y, h=5.0, lean=4, seed=1, n=28, s=1.0, **k):
    return palm(h, n, (x, y, gzv(x, y) - 0.12), lean, s, seed=seed, **k)


def stones(n, x0, x1, y0, y1, a=0.02, b=0.12, seed=2, m=None):
    return rocks(n, lambda r: (r.uniform(x0, x1), r.uniform(y0, y1)), a, b, m, seed, gzv)


def village(lit=None, seed=0, back=True, mts=True):
    """Madina mahallasi: orqa fon uylari, xurmolar va Uhud"""
    if mts:
        uhud((60, 900, -8), 1700, 460, 165, 4)
    if back:
        r = random.Random(seed + 5)
        for i in range(9):
            x = -34 + i * 8.4 + r.uniform(-2, 2)
            y = 34 + r.uniform(-4, 12)
            H(x, y, r.uniform(4, 7), 4, r.uniform(2.6, 4.2), r.uniform(-14, 14), 20 + i + seed, windows=r.randint(0, 2), lit=lit if i % 2 else None, n=12)
            if r.random() > 0.35:
                P(x + r.uniform(-4, 4), y - r.uniform(2, 6), r.uniform(4.5, 7.5), 4, seed=i + 3, n=22, dates=False)


def starsky(strength=0.42):
    p = TODS["isha"]
    gradsky(p["sky"], strength, 0.8)


def niche_wall(cuts=((0, 0.5, 0.7, 1.0, 0.4),), w=4, h=4.0, m=None, y=0.0, back=True):
    m = m or lime("#e2d5bd", 1.2, 0.5)
    w, h = 9, max(h, 4.0)
    q = wallpiece(w, h, m, cuts, t=0.36, n=60)
    T(q, (0, y, 0))
    if back:
        box(w, 0.05, h, m, 0, (0, y + 0.3, h / 2))
    return q


def arabic(text, size, loc, rot=(90, 0, 0), m=None, depth=0.012, bev=0.0015, g=None, width=None, line=1):
    """Fazoda turgan 3D yozuv"""
    o = calligraphy(text, size, depth, m or gold(), bev=bev, width=width, line=line)
    T(o, loc, rot)
    return o


def gold(r=0.24):
    return metal("#d6a549", r, 0.04, 0.12, "#8a5a1c")


def brass():
    return metal("#b98f4d", 0.32, 0.12, 0.4)


def glowtext(text, size, loc, rot=(90, 0, 0), color="#ffc46a", k=6.0, g="text", depth=0.004, width=None):
    o = calligraphy(text, size, depth, emit(color, k), width=width)
    T(o, loc, rot)
    setlg(o, g)
    return o


def noor(loc, target, power, size=0.6, color="#ffe3b0", g="noor", spread=60):
    return area(loc, target, size, power, color, g, spread=spread)


def soft(key=(-1.5, -0.6, 1.7), kp=40, kc="#fff0da", fp=6, amb=("#cfd8e4", 0.35), size=0.8, tgt=(0, 0, 0)):
    """Buyum surati uchun yorug'lik: katta yumshoq asosiy + to'ldiruvchi"""
    area(key, tgt, size, kp, kc)
    if fp:
        area((-key[0], key[1] - 0.3, key[2] * 0.8), tgt, size * 1.6, fp, "#cfe0ff")
    world(*amb)


def back_wall(y=1.2, m=None, w=6, h=3, blur=True):
    o = box(w, 0.1, h, m or lime("#d9c9ad", 1.0, 0.5), 0, (0, y + 0.05, h / 2 - 0.2))
    o.visible_shadow = False
    return o


def night_amb(k=0.22, moon=5, mc="#7f9fd0", loc=(-1.6, -0.8, 1.8)):
    if moon:
        area(loc, (0, 0.2, 0), 0.7, moon, mc)
    world("#26334d", k)


def gobo_sun(elev, azim, power, color="#ffd9a0", w=0.34, h=0.5, dist=1.6, tgt=(0, 0, 0), ang=0.35, g=None, kind="lattice"):
    """Panjarali derazadan tushgan nur (soya naqshi): devor bo'lagi + panjara kadrdan tashqarida"""
    e, a = math.radians(elev), math.radians(azim)
    d = V((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    c = V(tgt) + d * dist
    blk = plain("#241a12", 0.95)
    q = []
    S = 2.4
    pts = archshape(w, h, 0.1, 0.35)
    fr = [(-S, -S), (S, -S), (S, S), (-S, S)]
    b = box(S * 2, 0.04, S * 2, blk, 0)
    cc = prism([(x, z - h / 2) for x, z in pts], 0.6, None, "cut", (0, 0, 0))
    cutter(b, cc)
    q += [b, cc]
    if kind == "lattice":
        q.append(T(lattice(w, h, blk, k=5, t=0.03 * w), (0, 0, -h / 2)))
    gq = group("gobo", q)
    gq.location = c
    gq.rotation_euler = (V((d.x, d.y, 0))).to_track_quat("-Y", "Z").to_euler() if abs(d.z) < 0.999 else (0, 0, 0)
    gq.rotation_euler = d.to_track_quat("Y", "Z").to_euler()
    for x in q:
        x.visible_camera = False
        x.visible_glossy = False
        x.visible_diffuse = False
        for y in x.children:
            y.visible_camera = False
    sun(elev, azim, power, color, ang, g)
    return gq


# ── tayyor kichik kompozitsiyalar ────────────────────────────────
def bed(w=1.0, l=1.9, c="#efe4cd", c2="#3d6b58", z=0.0, rumple=0.02, rug=None, seed=2, back=0.0):
    """Yerga solingan to'shak: yumshoq ko'rpacha, yostiq, yopinchiq (bosh tomoni +y)"""

    def soft_slab(x, y, hw, hl, h, e):
        dx = np.clip((np.abs(x) - (hw - e)) / e, 0, 1)
        dy = np.clip((np.abs(y) - (hl - e)) / e, 0, 1)
        d = np.clip(np.sqrt(dx * dx + dy * dy), 0, 1)
        return h * np.sqrt(np.clip(1 - d ** 2.4, 0, 1))

    def m1(x, y):
        q = soft_slab(x, y, w / 2, l / 2, 0.1, 0.07)
        k = np.abs(np.sin(x * math.pi / (w / 5))) * np.abs(np.sin(y * math.pi / (l / 9)))
        return q * (0.86 + 0.14 * k ** 0.4) + (fbm(x * 3, y * 3, 4, 5) - 0.5) * 0.01

    o = [grid(w, l, 150, 240, m1, fabric(c, None, 170), "cloth")]
    p = pillow(0.6, 0.36, 0.13, fabric("#fbf6ec", None, 200), 2)
    T(p, (0.02, l / 2 - 0.27, 0.085), (7, 0, 4))
    o.append(p)

    def f(x, y):
        q = soft_slab(x, y + l * 0.17, w / 2 + 0.035, l / 2 * 1.2, 0.13, 0.12)
        u = x * 7 + (fbm(x * 2.2, y * 2.2, 3, seed) - 0.5) * 8 + y * 2.4
        r_ = fbm(x * 2.6 + 2, y * 2.2, 5, seed + 4, ridged=True)
        big = fbm(x * 1.6, y * 1.4, 3, seed + 9)
        edge = np.clip((np.abs(x) - (w / 2 - 0.05)) / 0.12, 0, 1)
        return q + (np.sin(u) * 0.35 + r_ * 1.6 + big * 2.2) * rumple * (1 - 0.5 * edge) - 0.012

    L = l * 0.66
    g = grid(w + 0.24, L, 210, 210, f, fabric(c2, None, 120, 0.5), "cloth")
    solid(g, 0.01)
    T(g, (0, -l * 0.17, 0.0))
    o.append(g)
    # qaytarilgan yuqori hoshiya
    fold = grid(w + 0.2, 0.24, 120, 40, lambda x, y: soft_slab(x, y, w / 2 + 0.1, 0.12, 0.165, 0.05) + (fbm(x * 3, y * 5, 4, 7) - 0.4) * 0.03, fabric("#efe6d2", None, 150), "cloth")
    solid(fold, 0.008)
    T(fold, (0, l * 0.16 - 0.04, 0.004))
    o.append(fold)
    return group("bed", o, (0, 0, z))


def stream(p0, p1, r=0.005, m=None, seed=1):
    """Oqayotgan suv iplari"""
    p0, p1 = V(p0), V(p1)
    pts = []
    for i in range(12):
        t = i / 11
        q = p0.lerp(p1, t)
        q.z = p0.z + (p1.z - p0.z) * (0.25 * t + 0.75 * t * t)
        pts.append(tuple(q))
    rn = random.Random(seed)
    o = tube(pts, r, m or water("#e8f6f4", 0.2, 60), radii=[1.25 - 0.55 * (i / 11) + rn.uniform(-0.12, 0.12) for i in range(12)], res=8)
    o.pass_index = 2
    return o


def drops(n, area_, z=0.0, a=0.001, b=0.004, seed=3, flat=0.55):
    """Yuzadagi suv tomchilari"""
    r = random.Random(seed)
    m = wet("#e9efec")
    base = lathe([(0, 0), (1, 0), (0.93, 0.36), (0.68, 0.72), (0.35, 0.95), (0, 1.0)], m, 24)
    o = []
    for i in range(n):
        x, y = area_(r)
        s = a + (b - a) * r.random() ** 3
        o.append(dup(base, (x, y, z), (0, 0, r.uniform(0, 360)), (s * r.uniform(0.85, 1.2), s, s * flat)))
    bpy.data.objects.remove(base)
    return group("drops", o)


def puddle(r=0.1, seed=1, z=0.001, sq=0.7):
    pts = [(math.cos(a) * r * (0.8 + 0.4 * float(vnoise(np.array([math.cos(a) * 1.4 + seed]), np.array([math.sin(a) * 1.4]))[0])), math.sin(a) * r * sq * (0.8 + 0.4 * float(vnoise(np.array([math.cos(a) * 1.7]), np.array([math.sin(a) * 1.7 + seed]))[0]))) for a in np.linspace(0, 6.283, 60, endpoint=False)]
    vs = [(x, y, 0) for x, y in pts] + [(x * 0.94, y * 0.94, 0.0016) for x, y in pts] + [(0, 0, 0.0018)]
    n = len(pts)
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)]
    return T(mesh("puddle", vs, fs, wet("#e0ded6", 0.03)), (0, 0, z))


def seq(n, i, on=1.0, off=0.03, hold=0.86, end=True):
    """Navbat bilan yonish egri chizig'i: n tadan i-chisi"""
    a = 0.06 + (hold - 0.14) * i / n
    b = a + 0.8 * (hold - 0.14) / n * 0.8
    r = [0, off, a, off, b, on]
    if end:
        r += [0.93, on, 1, off]
    return [round(x, 3) for x in r]


RISE = [0, 0.1, 0.42, 1, 0.84, 1, 1, 0.1]
PULSE = [0, 0.45, 0.3, 1, 0.55, 0.5, 0.8, 1, 1, 0.45]


def win_wall(tod="morning", w=5, h=2.8, wx=0.0, wz=0.9, ww=0.8, wh=1.2, m=None, lat=True, y=0.0):
    m = m or lime("#e6d6b8", 1.0, 0.5)
    T(wallpiece(w, h, m, [(wx, wz, ww, wh, 0.38)]), (0, y, 0))
    if lat:
        window(wx, wz, y, ww, wh)


def fire(o, k=1.0):
    return o


def scat(objs):
    return objs


@mat
def tiles(c1="#cfc3ac", c2="#b7a98f", k=1.7, gap="#8a7d68"):
    """Tosh plitkali hovli"""
    n = N("stone_t")
    v = n.obj()
    s = n.n("SeparateXYZ", {0: v})
    a, b = n.math("MULTIPLY", s.outputs[0], k), n.math("MULTIPLY", s.outputs[1], k)
    fa, fb = n.math("FRACT", a), n.math("FRACT", b)
    e = n.math("MINIMUM", n.math("MINIMUM", fa, n.math("SUBTRACT", 1.0, fa)), n.math("MINIMUM", fb, n.math("SUBTRACT", 1.0, fb)))
    g = n.ramp(e, [(0.0, 0.0), (0.012, 0.0), (0.026, 1.0)])
    cell = n.n("CombineXYZ", {0: n.math("FLOOR", a), 1: n.math("FLOOR", b)}).outputs[0]
    rn_ = n.n("TexWhiteNoise", {"Vector": cell}).outputs[0]
    ns = n.noise(v, 6, 8, 0.65)
    col = n.mix(n.math("ADD", n.math("MULTIPLY", rn_, 0.6), n.math("MULTIPLY", ns, 0.4)), c1, c2)
    col = n.mix(g, gap, col)
    n.done(n.bsdf(col, n.math("ADD", 0.42, n.math("MULTIPLY", ns, 0.3)), n.bump(n.math("ADD", g, n.math("MULTIPLY", ns, 0.3)), 0.5, 0.006), spec=0.35))
    return n.m


# ── 360° uchun: sahna qaysi muhitda qurilganini eslab qoladi (surround.py shunga qarab orqa tomonni quradi) ──
CALLS = []


def _rec(name, f):
    import functools

    @functools.wraps(f)
    def w(*a, **k):
        r = f(*a, **k)
        CALLS.append((name, a, k, r))
        return r

    return w


for _n in ("hall", "room", "table", "ground", "yard", "meadow", "village", "back_wall", "win_wall", "niche_wall", "wallpiece", "dunes", "light", "soft", "night_amb", "moonball"):
    globals()[_n] = _rec(_n, globals()[_n])
