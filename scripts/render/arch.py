"""Me'morchilik va manzara: loy uy, masjid, devor, ravoq, eshik, Uhud, qumtepa, quduq, chodir"""
from core import *
from flora import *


def terrain(sx=60, sy=60, n=300, fn=None, m=None, loc=(0, 0, 0), name="ground"):
    f = fn or (lambda x, y: (fbm(x * 0.12, y * 0.12, 4, 3) - 0.5) * 0.7 + (fbm(x * 0.9, y * 0.9, 3, 9) - 0.5) * 0.06)
    return T(grid(sx, sy, n, n, f, m or sand(), name), loc)


def dunes(sx=400, sy=400, n=520, h=14, seed=2, loc=(0, 0, 0), m=None, flat=None):
    """Qumtepalar — o'tkir qirrali"""

    def f(x, y):
        a = x * 0.017 + (fbm(x * 0.012, y * 0.012, 3, seed) - 0.5) * 3.2
        b = y * 0.021 + (fbm(x * 0.01, y * 0.014, 3, seed + 5) - 0.5) * 3.6
        t = (a * 0.55 + b) % 1.0
        ridge = np.where(t < 0.68, (t / 0.68) ** 1.35, ((1 - t) / 0.32) ** 0.92)
        z = ridge * h * (0.35 + 0.9 * fbm(x * 0.008 + 5, y * 0.008, 3, seed + 9)) + fbm(x * 0.05, y * 0.05, 4, seed + 3) * h * 0.07
        if flat:
            r = np.hypot(x - flat[0], y - flat[1])
            k = np.clip((r - flat[2]) / flat[3], 0, 1)
            z = z * k * k * (3 - 2 * k)
        return z

    return T(grid(sx, sy, n, n, f, m or sand("#c08a50", "#dfb27a", 1.0, 0.6), "dunes"), loc)


def uhud(loc=(0, 900, -10), sx=1500, sy=420, h=150, seed=4, c1="#7c5a45", c2="#a98066", n=420, haze=None):
    """Uhud tog'i: qizg'ish qoyali tizma"""

    def f(x, y):
        e = np.clip(1 - (np.abs(y) / (sy * 0.5)) ** 1.6, 0, 1) * np.clip(1 - (np.abs(x) / (sx * 0.5)) ** 3.2, 0, 1)
        r = fbm(x * 0.0042, y * 0.0075, 7, seed, 0.46, ridged=True)
        s2 = fbm(x * 0.0022 + 7, y * 0.003, 4, seed + 11)
        b = 0.6 + 0.4 * fbm(x * 0.0035 + 3, y * 0.002, 3, seed + 3)
        return h * e**0.6 * (0.42 + 0.34 * r + 0.42 * s2) * b * 1.2 - 4

    return T(grid(sx, sy, n, int(n * 0.5), f, stone(c1, c2, 0.018, 0.95), "uhud"), loc)


def rough_box(sx, sy, sz, m, loc=(0, 0, 0), rot=None, amp=0.03, seed=1, taper=0.03, n=26, cr=0.07):
    """Qo'lda suvalgan loy devor: yumaloq burchak, to'lqinli yuza"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    k = max(1, n)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=k, use_grid_fill=True)
    off = seed * 13.7
    for v in bm.verts:
        p = V((v.co.x * sx, v.co.y * sy, (v.co.z + 0.5) * sz))
        # burchaklarni yumaloqlash
        for ax, S in ((0, sx), (1, sy)):
            pass
        ex, ey, ez = max(0, abs(p.x) - (sx / 2 - cr)), max(0, abs(p.y) - (sy / 2 - cr)), max(0, p.z - (sz - cr))
        d = math.sqrt(ex * ex + ey * ey + ez * ez)
        if d > cr:
            f = cr / d
            if ex: p.x = math.copysign(sx / 2 - cr + ex * f, p.x)
            if ey: p.y = math.copysign(sy / 2 - cr + ey * f, p.y)
            if ez: p.z = sz - cr + ez * f
        t = 1 - taper * p.z
        p.x *= t
        p.y *= t
        q = p * 1.1 + V((off, off * 0.7, 0))
        nz = mnoise.noise(q) * 1.0 + mnoise.noise(q * 3.1) * 0.4
        dv = V((p.x / sx, p.y / sy, 0))
        dv = dv.normalized() if dv.length > 1e-4 else V((0, 0, 0))
        p += dv * nz * amp
        if p.z > sz * 0.9:
            p.z += mnoise.noise(q * 1.7) * amp * 1.4
        v.co = p
    me = bpy.data.meshes.new("rbox")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m)
    o = link(bpy.data.objects.new("rbox", me))
    return T(o, loc, rot)


def cutter(o, tool):
    m = o.modifiers.new("Cut", "BOOLEAN")
    m.object = tool
    m.operation = "DIFFERENCE"
    m.solver = "EXACT"
    tool.hide_render = True
    tool.hide_viewport = True
    tool.display_type = "WIRE"
    return o


def archshape(w, h, d, pointed=0.35, seg=18, base=0.0):
    """Ravoq (uchli) shaklidagi prizma: markazi pastda, y bo'ylab d qalinlikda"""
    r = w / 2
    pts = [(-r, base)]
    hh = h - r * (1 + pointed)
    pts.append((-r, hh))
    R0 = r * (1 + pointed * 1.6)
    # ikki markazli ravoq
    cx = R0 - r
    top = math.sqrt(max(0, R0 * R0 - cx * cx))
    k = (h - hh) / top
    a1 = math.pi
    a2 = math.pi - math.acos(cx / R0)
    for i in range(1, seg + 1):
        a = a1 + (a2 - a1) * i / seg
        pts.append((cx + R0 * math.cos(a), hh + R0 * math.sin(a) * k))
    right = [(-x, z) for x, z in reversed(pts[:-1])]
    pts = pts + right
    return pts


def prism(pts, d, m=None, name="prism", loc=(0, 0, 0), rot=None, smooth=False):
    n = len(pts)
    v = [(x, -d / 2, z) for x, z in pts] + [(x, d / 2, z) for x, z in pts]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [((i + 1) % n, i, n + i, n + (i + 1) % n) for i in range(n)]
    o = mesh(name, v, f, m, smooth)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return T(o, loc, rot)


def arch_frame(w, h, t, d, m, pointed=0.35, loc=(0, 0, 0), rot=None):
    """Ravoq ramkasi (hoshiya)"""
    a = archshape(w, h, d, pointed)
    b = archshape(w + 2 * t, h + t * 1.25, d, pointed)
    n = len(a)
    v = [(x, -d / 2, z) for x, z in a] + [(x, -d / 2, z) for x, z in b] + [(x, d / 2, z) for x, z in a] + [(x, d / 2, z) for x, z in b]
    f = []
    for i in range(n - 1):
        f += [(i, i + 1, n + i + 1, n + i), (2 * n + i + 1, 2 * n + i, 3 * n + i, 3 * n + i + 1), (i + 1, i, 2 * n + i, 2 * n + i + 1), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i)]
    o = mesh("frame", v, f, m, False)
    bevel(o, min(t, d) * 0.12, 3)
    return T(o, loc, rot)


def plank_door(w=0.95, h=1.95, m=None, pointed=0.0, studs=True, t=0.05, planks=6):
    """Taxta eshik: temir mixlar, halqa. Oshiq-moshiq — chap chetda (x=0)"""
    m = m or wood("#3d2413", "#7a4d28", 1.0, "Z", 0.6, 0.5)
    ir = metal("#5a5148", 0.5, 0.1, 0.6, "#1d1712")
    objs = []
    pw = w / planks
    shape = archshape(w, h, t, pointed) if pointed else None
    for i in range(planks):
        x = (i + 0.5) * pw
        hh = h - R.uniform(0, 0.006)
        if shape:
            xs = abs(x - w / 2) + pw * 0.1
            zz = [z for (px, z) in shape if px <= -xs + 1e-6 or False]
            cand = [z for (px, z) in shape if abs(px) >= xs]
            hh = max(cand) if cand else h
        objs.append(box(pw * 0.985, t * R.uniform(0.92, 1.06), hh, m, 0.005, (x, 0, hh / 2)))
    for z in (h * 0.18, h * 0.62):
        objs.append(box(w * 0.98, t * 0.5, 0.11, m, 0.008, (w / 2, -t * 0.62, z)))
        if studs:
            for i in range(planks):
                for dx in (-0.25, 0.25):
                    objs.append(T(lathe([(0, 0.012), (0.009, 0.009), (0.014, 0.0)], ir, 12), ((i + 0.5 + dx) * pw, -t * 0.88, z), (90, 0, 0)))
    ring = [(0.05 * math.cos(a), 0, 0.05 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)]
    objs.append(T(tube(ring, 0.007, ir, cyclic=True, smooth_pts=False), (w * 0.86, -t * 0.75 - 0.012, h * 0.48), (12, 0, 0)))
    objs.append(T(lathe([(0, 0.02), (0.02, 0.014), (0.036, 0)], ir, 20), (w * 0.86, -t * 0.55, h * 0.48 + 0.055), (90, 0, 0)))
    return group("door", objs)


def lattice(w=0.6, h=0.8, m=None, k=7, t=0.02):
    """Yog'och panjara (mashrabiya)"""
    m = m or wood("#3a2212", "#6d4424", 1.0, "Z", 0.6)
    o = []
    n = int(k * h / w)
    for i in range(k + 1):
        o.append(box(t * 0.7, t, h, m, 0.003, (-w / 2 + w * i / k, 0, h / 2)))
    for i in range(n + 1):
        o.append(box(w, t * 0.9, t * 0.7, m, 0.003, (0, 0.004, h * i / n)))
    for (a, b, c, d) in ((-w / 2, h / 2, t * 2.2, h), (w / 2, h / 2, t * 2.2, h)):
        o.append(box(c, t * 2.4, d + t * 2, m, 0.005, (a, 0, b)))
    for z in (0, h):
        o.append(box(w + t * 3, t * 2.4, t * 2.2, m, 0.005, (0, 0, z)))
    return group("lattice", o)


def house(w=4.2, d=3.6, h=2.9, loc=(0, 0, 0), rot=0, seed=1, door=True, windows=2, lit=None, m=None, stairs=False, open_=0, doorx=None, wingl=None, roofstuff=True, n=30):
    """Loy g'ishtli uy: to'sinlar, eshik, panjarali deraza. lit — ichki yorug'lik guruhi"""
    r = random.Random(seed)
    m = m or mudplaster(*r.choice([("#b08659", "#d6b385"), ("#a87d52", "#cda878"), ("#b8926a", "#dcc098")]))
    objs = []
    body = rough_box(w, d, h, m, amp=0.045, seed=seed, n=n, taper=0.014)
    objs.append(body)
    yf = -d / 2
    wd = wood("#4a2e19", "#80552f", 1.0, "Y", 0.75, 0.5)
    # tom to'sinlari
    k = int(w / 0.55)
    for i in range(k):
        x = -w / 2 + (i + 0.6) * w / k
        objs.append(T(tube([(0, -0.24 - r.uniform(0, 0.12), 0), (0, 0.4, 0)], 0.055 * r.uniform(0.85, 1.15), wd, res=3), (x, yf, h * 0.875 + r.uniform(-0.015, 0.015)), (0, 0, r.uniform(-3, 3))))
    dx = doorx if doorx is not None else (-w * 0.22 if windows else 0)
    if door:
        dw, dh = 0.92, 1.86
        c = prism(archshape(dw, dh, 0.7, 0.05), 0.75, None, "cut", (dx, yf, 0.02))
        cutter(body, c)
        objs.append(c)
        dr = plank_door(dw - 0.03, dh - 0.03)
        T(dr, (dx - dw / 2 + 0.015, yf + 0.2, 0.03), (0, 0, open_))
        objs.append(dr)
        objs.append(box(dw + 0.35, 0.16, 0.13, wood("#4a2e19", "#7c5230", 1.0, "X", 0.7, 0.5), 0.015, (dx, yf + 0.0, dh + 0.1)))
        objs.append(box(dw + 0.3, 0.42, 0.09, stone(), 0.025, (dx, yf - 0.05, 0.04)))
        if open_ and lit:
            objs.append(T(mesh("glow", [(-dw / 2, 0, 0), (dw / 2, 0, 0), (dw / 2, 0, dh), (-dw / 2, 0, dh)], [(0, 1, 2, 3)], emit("#ff9d45", 3.0)), (dx, yf + 0.33, 0.03)))
            setlg(objs[-1], lit)
    for i in range(windows):
        wx = w * (0.18 + 0.27 * i) if windows > 1 else w * 0.24
        ww, wh, wz = 0.44, 0.62, h * 0.46 + r.uniform(-0.05, 0.05)
        c = prism(archshape(ww, wh, 0.5, 0.25), 0.44, None, "cut", (wx, yf, wz))
        cutter(body, c)
        objs.append(c)
        la = T(lattice(ww, wh, k=5, t=0.016), (wx, yf + 0.1, wz))
        objs.append(la)
        em = mesh("wglow", [(-ww / 2, 0, 0), (ww / 2, 0, 0), (ww / 2, 0, wh), (-ww / 2, 0, wh)], [(0, 1, 2, 3)], emit("#ffab58", 4.0) if lit else plain("#1a120b", 0.9))
        T(em, (wx, yf + 0.19, wz))
        if lit:
            setlg(em, (wingl[i] if wingl else lit))
            objs.append(point((wx, yf - 0.22, wz + 0.25), 2.2, "#ffab5e", 0.12, (wingl[i] if wingl else lit)))
        objs.append(em)
    # tomda parapet
    if roofstuff:
        for i in range(r.randint(0, 2)):
            objs.append(T(jug_small(r.randint(0, 99)), (r.uniform(-w * 0.3, w * 0.3), yf + 0.25, h - 0.02)))
    if stairs:
        k2 = 9
        pr = [(0, 0)]
        for i in range(k2):
            pr += [(0.27 * i, (h - 0.12) * (i + 1) / k2), (0.27 * (i + 1), (h - 0.12) * (i + 1) / k2)]
        pr.append((0.27 * k2, 0))
        st = prism([(w / 2 + 0.27 * k2 - 0.04 - x, z) for x, z in pr][::-1], 0.8, m, "stairs", (0, yf + 0.42, 0))
        bevel(st, 0.03, 3)
        objs.append(st)
    return group("house", objs, loc, (0, 0, rot))


def jug_small(seed=0):
    r = random.Random(seed)
    p = spline([(0, 0), (0.09, 0), (0.17, 0.12), (0.18, 0.22), (0.1, 0.36), (0.065, 0.42), (0.085, 0.47)], 6)
    return T(lathe(p, clay(), 40, wob=0.02), s=r.uniform(0.8, 1.15))


def masjid(loc=(0, 0, 0), rot=0, bays=6, lit=None, s=1.0, detail=True):
    """Ilk Masjidi Nabaviy: xurmo tanasidan ustunlar, xurmo shoxidan tom, loy devor"""
    m = mudplaster("#b58c60", "#dab98e")
    objs = []
    W, D, H = bays * 2.4, 7.0, 3.1
    objs.append(rough_box(W + 0.8, 0.5, H + 0.25, m, (0, D / 2, 0), amp=0.04, seed=3, n=40))
    for sx in (-1, 1):
        objs.append(rough_box(0.5, D, H + 0.25, m, (sx * (W / 2 + 0.4), 0, 0), amp=0.04, seed=5 + sx, n=30))
    bark = plain("#6a4f36", 0.95, bump=1.0, bs=18, spec=0.1)
    prof = []
    for i in range(27):
        z = H * i / 26
        prof += [(0.165, z), (0.195 if i % 2 else 0.185, z + H / 26 * 0.6)]
    col = lathe(prof[:-1], bark, 22, wob=0.02)
    for j in range(3):
        for i in range(bays + 1):
            objs.append(dup(col, (-W / 2 + i * 2.4, -D / 2 + 0.3 + j * 2.6, 0), (R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(0, 360))))
    bpy.data.objects.remove(col)
    wd = wood("#4a2f1a", "#84593a", 1.0, "X", 0.8, 0.5)
    for j in range(3):
        objs.append(tube([(-W / 2 - 0.3, -D / 2 + 0.3 + j * 2.6, H + 0.06), (W / 2 + 0.3, -D / 2 + 0.3 + j * 2.6, H + 0.06)], 0.1, wd, res=3))
    for i in range(int(W / 0.6)):
        objs.append(tube([(-W / 2 + i * 0.6, -D / 2 - 0.45, H + 0.18), (-W / 2 + i * 0.6, D / 2, H + 0.2)], 0.045, wood("#4a2f1a", "#84593a", 1.0, "Y", 0.8, 0.5), res=2))
    fr = [frond(2.2, 30, 0.5, k + 40, 0.35) for k in range(3)]
    n = int(W * (9 if detail else 5))
    for i in range(n):
        objs.append(dup(fr[i % 3], (R.uniform(-W / 2 - 0.1, W / 2), R.uniform(-D / 2 - 0.2, D / 2 - 1), H + 0.27 + R.uniform(0, 0.09)), (R.uniform(-25, 25), R.uniform(-3, 5), R.choice([-90, 90, -84, 96]) + R.uniform(-16, 16)), R.uniform(0.8, 1.05)))
    for o in fr:
        for c in list(o.children):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(o)
    objs.append(box(W, D, 0.03, plain("#8b6b42", 0.95, bump=0.8), 0, (0, 0.1, H + 0.24)))
    if lit:
        for i in range(3):
            objs.append(point((-W / 3 + i * W / 3, 0.3, H - 0.6), 60, "#ff9440", 0.08, lit))
    return group("masjid", objs, loc, (0, 0, rot), s)


def well(loc=(0, 0, 0), s=1.0, rope=True, bucket=True):
    """Quduq: tosh halqa, yog'och ustun va arqon"""
    objs = []
    st = [stone("#8f7d68", "#c1ad92"), stone("#7d6d5b", "#ad9a80"), stone("#a08c74", "#cdbba0")]
    r = random.Random(5)
    for k in range(5):
        n = 13
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * (k % 2)) / n
            b = rough_box(0.42 * r.uniform(0.9, 1.05), 0.25, 0.168, r.choice(st), amp=0.02, seed=k * 20 + i, n=6, cr=0.045, taper=0)
            T(b, (math.cos(a) * 0.82, math.sin(a) * 0.82, k * 0.166), (0, 0, math.degrees(a) + 90))
            objs.append(b)
    wm = water("#6fa39a", 0.05, 6, 1.0)
    objs.append(T(lathe([(0, 0), (0.7, 0)], wm, 48), (0, 0, 0.52)))
    objs.append(T(lathe([(0.71, 0), (0.71, 0.8)], plain("#2b241c", 0.9), 48), (0, 0, -0.1)))
    wd = wood("#4f321c", "#8a5f38", 1.0, "Z", 0.7, 0.5)
    for sx in (-1, 1):
        objs.append(tube([(sx * 1.02, 0, 0), (sx * 0.99, 0.01, 1.2), (sx * 1.0, 0, 2.15)], 0.06, wd, res=4, radii=[1.15, 1, 0.9]))
    objs.append(tube([(-1.15, 0, 2.08), (1.15, 0, 2.1)], 0.055, wood("#4f321c", "#8a5f38", 1.0, "X", 0.7, 0.5), res=4))
    rp = plain("#b89a68", 0.95, bump=0.8, bs=90)
    if rope:
        objs.append(T(lathe([(0.0, -0.09), (0.12, -0.09), (0.12, -0.075), (0.085, -0.06), (0.085, 0.06), (0.12, 0.075), (0.12, 0.09), (0, 0.09)], wd, 32), (0, 0, 2.0), (0, 90, 0)))
        objs.append(tube([(0, -0.09, 2.0), (0.0, -0.09, 1.3)], 0.011, rp, res=3))
        objs.append(tube([(0, 0.088, 2.0), (0.02, 0.25, 1.5), (0.1, 0.5, 0.95)], 0.011, rp, res=3))
    if bucket:
        objs.append(T(bucket_leather(), (0, -0.09, 1.0)))
    return group("well", objs, loc, None, s)


def bucket_leather():
    lm = plain("#6b4426", 0.6, bump=0.7, bs=30, coat=0.1)
    b = lathe(spline([(0, 0), (0.1, 0.005), (0.15, 0.08), (0.145, 0.2), (0.16, 0.26)], 6), lm, 48, wob=0.05)
    solid(b, 0.008)
    h = tube([(-0.155, 0, 0.25), (-0.1, 0, 0.36), (0, 0, 0.4), (0.1, 0, 0.36), (0.155, 0, 0.25)], 0.007, plain("#b89a68", 0.95, bump=0.8, bs=90))
    return group("bucket", [b, h])


def tent(loc=(0, 0, 0), rot=0, s=1.0, c="#3b2d22", lit=None, open_=True):
    """Yungli badaviy chodir"""
    m = fabric(c, "#5c4836", 160, 0.5, 0.5, 0.95)
    W, D = 5.2, 3.4

    def f(x, y):
        ax = np.abs(x) / (W / 2)
        poles = np.maximum(0, 1 - np.minimum(np.abs(x + 1.3), np.abs(x - 1.3)) / 1.9)
        z = 1.05 + 1.15 * np.clip(1 - np.abs(y) / (D / 2), 0, 1) ** 0.8 * (0.62 + 0.38 * poles) - 0.35 * ax**2.2
        z -= 0.05 * np.sin(x * 5) * np.clip(np.abs(y) / (D / 2), 0, 1)
        return z

    roof = grid(W, D, 90, 60, f, m)
    solid(roof, 0.012)
    objs = [roof]
    X = np.linspace(-W / 2, W / 2, 60)

    def curtain(pts, zt, zb=0.02):
        vs, fs, uv = [], [], []
        n = len(pts)
        for i, (x, y) in enumerate(pts):
            for j in range(12):
                t = j / 11
                w = math.sin(i * 0.9) * 0.05 * (1 - t) + math.sin(i * 0.37 + 1) * 0.05 * (1 - t)
                vs.append((x + w * 0.3, y + w, zb + (zt[i] - zb) * t))
                uv.append((i / n * 3, t))
        for i in range(n - 1):
            for j in range(11):
                a = i * 12 + j
                fs.append((a, a + 12, a + 13, a + 1))
        return mesh("curt", vs, fs, m, uvs=uv)

    top = lambda x, y: float(f(np.array([x]), np.array([y]))[0])
    objs.append(curtain([(x, D / 2) for x in X], [top(x, D / 2) for x in X]))
    ys = np.linspace(-D / 2, D / 2, 40)
    for sx in (-1, 1):
        objs.append(curtain([(sx * W / 2, y) for y in ys], [top(sx * W / 2, y) for y in ys]))
    if open_:
        for a, b in ((-W / 2, -0.75), (0.75, W / 2)):
            xs = np.linspace(a, b, 26)
            objs.append(curtain([(x, -D / 2) for x in xs], [top(x, -D / 2) for x in xs]))
    pm = wood("#5a3c22", "#94683f", 1.0, "Z", 0.7)
    for x in (-1.3, 1.3):
        objs.append(tube([(x, 0, 0), (x, 0, top(x, 0) + 0.12)], 0.035, pm))
    rp = plain("#c2a878", 0.95)
    for x in (-W / 2, -1.3, 1.3, W / 2):
        for sy in (-1, 1):
            objs.append(tube([(x, sy * D / 2, top(x, sy * D / 2)), (x * 1.18, sy * (D / 2 + 1.5), 0)], 0.009, rp, res=2))
            objs.append(tube([(x * 1.18, sy * (D / 2 + 1.5), 0.12), (x * 1.18, sy * (D / 2 + 1.55), -0.05)], 0.018, pm, res=2))
    if lit:
        objs.append(point((0, 0.2, 1.1), 90, "#ff9038", 0.08, lit))
    return group("tent", objs, loc, (0, 0, rot), s)


def rocks(n, area_fn, smin=0.03, smax=0.25, m=None, seed=4, zfn=None):
    r = random.Random(seed)
    base = []
    for k in range(4):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
        for v in bm.verts:
            q = v.co * 1.2 + V((k * 9, 0, 0))
            v.co *= 1 + 0.38 * mnoise.noise(q) + 0.12 * mnoise.noise(q * 3)
            v.co.z *= 0.62
        me = bpy.data.meshes.new("rock")
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(m or stone())
        base.append(me)
    o = []
    for i in range(n):
        x, y = area_fn(r)
        s = smin + (smax - smin) * r.random() ** 3
        ob = link(bpy.data.objects.new("rock", r.choice(base)))
        T(ob, (x, y, (zfn(x, y) if zfn else 0) + s * 0.12), (r.uniform(-20, 20), r.uniform(-20, 20), r.uniform(0, 360)), s)
        o.append(ob)
    return group("rocks", o)


def moonball(loc, r, phase=None, strength=6.0, g=None, img=None):
    """Oy — kraterli sirt, fazasi terminator bilan. phase: -1..1 (0 = to'la)"""
    n = N("moon")
    v = n.obj((1 / r,) * 3)
    a = n.noise(v, 1.6, 8, 0.62)
    b = n.noise(v, 5.5, 8, 0.65)
    cr = n.n("TexVoronoi", {"Vector": v, "Scale": 5.0}, feature="F1").outputs[0]
    col = n.mix(n.ramp(a, [(0.42, 0.0), (0.58, 1.0)]), "#8f8c86", "#f3efe4")
    col = n.mix(n.ramp(b, [(0.35, 0.35), (0.6, 0.0)]), col, "#77746e")
    col = n.mix(n.ramp(cr, [(0.0, 0.5), (0.13, 0.0)]), col, "#fffdf6")
    st = strength
    if phase is not None:
        g2 = n.n("NewGeometry")
        dp = n.n("VectorMath", {0: g2.outputs["Normal"], 1: phase}, operation="DOT_PRODUCT").outputs["Value"]
        lit = n.ramp(dp, [(0.0, 0.0), (0.16, 1.0)])
        st = n.math("MULTIPLY", lit, strength)
    # qorong'i tomoni osmon rangida qoladi (oy nuri havo ustiga qo'shiladi)
    bk = n.n("NewGeometry").outputs["Backfacing"]
    st = n.math("MULTIPLY", st, n.math("SUBTRACT", 1.0, bk))
    e = n.n("Emission", {"Color": col, "Strength": st})
    n.done(n.n("AddShader", {0: e.outputs[0], 1: n.n("BsdfTransparent").outputs[0]}))
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=64, radius=r)
    me = bpy.data.meshes.new("moon")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(n.m)
    o = link(bpy.data.objects.new("moon", me))
    o.visible_diffuse = o.visible_glossy = False
    o.visible_shadow = False
    return setlg(T(o, loc), g)
