"""Buyumlar: chiroq, ko'za, taom, mushaf, joynamoz, tasbeh, miswak, atir, tarozi, kalit va h.k."""
from core import *
from flora import *
from arch import *

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex")
CLAYS = {"red": ("#a4562f", "#c77d50"), "buff": ("#b98d5f", "#d9b88b"), "dark": ("#5b3524", "#8a5638"), "white": ("#cfc0a6", "#ebe0cb"), "brown": ("#7a4a2e", "#a87448")}


def shell(p, t):
    """Yopiq profil → devor qalinligi bor idish profili"""
    inner = [(max(0, r - t), z + (t if i == 0 or r < 1e-4 else 0)) for i, (r, z) in enumerate(p)]
    r, z = p[-1]
    lip = [(r - t * 0.15, z + t * 0.45), (r - t * 0.5, z + t * 0.6), (r - t * 0.85, z + t * 0.45)]
    return p + lip + inner[::-1]


def jug(h=0.28, kind="red", handle=True, spout=True, m=None, neck=1.0, seed=0):
    k = h / 0.28
    p = spline([(0.0, 0), (0.05, 0.0), (0.062, 0.006), (0.098, 0.065), (0.104, 0.11), (0.084, 0.165), (0.046 * neck, 0.2), (0.036 * neck, 0.228), (0.043 * neck, 0.26), (0.05 * neck, 0.28)], 8)
    m = m or clay(*CLAYS[kind])
    o = [lathe(shell(p, 0.006), m, 96, wob=0.008)]
    if spout:
        for v in o[0].data.vertices:
            if v.co.z > 0.245 and v.co.x > 0:
                f = (v.co.z - 0.245) / 0.035
                a = abs(math.atan2(v.co.y, v.co.x))
                if a < 0.75:
                    q = math.cos(a / 0.75 * math.pi / 2)
                    v.co.x += 0.026 * f * q
                    v.co.y *= 1 - 0.35 * f * q
                    v.co.z += 0.006 * f * q
    if handle:
        o.append(tube([(-0.04 * neck, 0, 0.255), (-0.085, 0, 0.268), (-0.125, 0, 0.225), (-0.122, 0, 0.165), (-0.088, 0, 0.128)], 0.0085, m, radii=[1.15, 0.95, 0.9, 0.95, 1.3], res=6))
    for z, r in ((0.171, 0.0815), (0.177, 0.076)):
        o.append(T(tube([(r * math.cos(a), r * math.sin(a), 0) for a in np.linspace(0, 6.283, 64, endpoint=False)], 0.0014, m, cyclic=True, smooth_pts=False), (0, 0, z)))
    return group("jug", o, s=k)


def bowl(r=0.09, h=0.055, kind="red", m=None, t=0.005, foot=True, seg=96):
    p = spline([(0, 0.004), (r * 0.36, 0.004), (r * 0.42, 0.0), (r * 0.46, 0.006), (r * 0.74, h * 0.3), (r * 0.94, h * 0.72), (r, h)], 8)
    return lathe(shell(p, t), m or clay(*CLAYS[kind]), seg, "bowl", wob=0.006)


def plate(r=0.15, h=0.024, kind="red", m=None, t=0.006):
    p = spline([(0, 0.0), (r * 0.6, 0.0), (r * 0.68, 0.003), (r * 0.86, h * 0.55), (r, h)], 8)
    return lathe(shell(p, t), m or clay(*CLAYS[kind]), 128, "plate", wob=0.004)


def cup(r=0.036, h=0.075, kind="red", m=None, fill=None, lv=0.75):
    p = spline([(0, 0), (r * 0.72, 0), (r * 0.8, h * 0.05), (r * 0.94, h * 0.45), (r, h)], 8)
    o = [lathe(shell(p, 0.0035), m or clay(*CLAYS[kind]), 80, "cup", wob=0.006)]
    if fill:
        o.append(liquid(r * 0.93, h * lv, fill))
    return group("cup", o)


def liquid(r, z, kind="water", ripple=0.0):
    m = {"water": lambda: water("#bfe0dc", 0.02, 30, 6.0), "milk": lambda: plain("#fbf6ea", 0.12, sss=0.5, ssss=0.02, coat=0.3), "honey": lambda: plain("#a85a08", 0.05, coat=1.0, sss=0.4),
         "soup": lambda: plain("#a4622a", 0.12, bump=0.4, bs=60, coat=0.6), "nabiz": lambda: plain("#5a1c14", 0.06, coat=1.0)}[kind]()
    # menisk
    o = lathe([(0, 0), (r * 0.6, 0), (r * 0.93, 0.0002), (r, 0.0016)], m, 80, "liquid")
    if kind == "water":
        solid(o, 0.012)
    for v in o.data.vertices:
        v.co.z += z
    return o


def date_mesh(seed=0, c="#3d1a0c", gloss=0.24):
    """Ajva/xurmo — burishgan yaltiroq po'st"""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=48, radius=1)
    off = V((seed * 7.7, seed * 3.1, 0))
    for v in bm.verts:
        p = v.co.copy()
        a = math.atan2(p.y, p.x)
        w = mnoise.noise(V((math.cos(a) * 2.6, math.sin(a) * 2.6, p.z * 0.55)) + off)
        w2 = mnoise.noise(V((math.cos(a) * 6, math.sin(a) * 6, p.z * 1.1)) + off)
        rid = (1 - abs(w) * 2.2) * 0.1 + (1 - abs(w2) * 2) * 0.05
        env = (1 - abs(p.z) ** 6)
        k = 1 + (rid - 0.08) * env
        v.co = V((p.x * 0.0098 * k, p.y * 0.0098 * k, p.z * 0.0185 * (1 + 0.04 * w)))
    me = bpy.data.meshes.new("date")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    n = N("datem%d" % seed)
    v = n.obj()
    a = n.noise(v, 120, 5, 0.6)
    b = n.noise(v, 45, 4, 0.6)
    col = n.mix(n.ramp(b, [(0.35, 0.0), (0.7, 1.0)]), c, "#7a3a14")
    col = n.mix(n.ramp(a, [(0.58, 0.0), (0.75, 0.4)]), col, "#c89a63")
    ro = n.n("MapRange", {"Value": a, "To Min": gloss - 0.08, "To Max": gloss + 0.3}).outputs[0]
    n.done(n.bsdf(col, ro, n.bump(a, 0.25, 0.0008), coat=0.35, coatr=0.18, sss=0.12, ssss=0.004))
    me.materials.append(n.m)
    o = link(bpy.data.objects.new("date", me))
    cap = lathe([(0, 0.0203), (0.0024, 0.0197), (0.0042, 0.0172), (0.0036, 0.0165)], plain("#b98c4c", 0.8), 12)
    return group("dateg", [o, cap])


def dates(n=9, r=0.05, seed=1, c="#3d1a0c", layers=2, lay=True):
    """Bir hovuch xurmo uyumi"""
    rn = random.Random(seed)
    base = [date_mesh(k, c) for k in range(4)]
    o = []
    i = 0
    left = n
    for l in range(layers):
        m = left if l == layers - 1 else int(math.ceil(left * 0.68))
        for k in range(m):
            a = k * 2.399 + l
            q = r * (1 - l * 0.34) * math.sqrt((k + 0.4) / max(1, m))
            o.append(dup(base[i % 4], (math.cos(a) * q, math.sin(a) * q, 0.0086 + l * 0.0135), (90 + rn.uniform(-9, 9), rn.uniform(0, 360), rn.uniform(0, 360)), rn.uniform(0.93, 1.1)))
            i += 1
        left -= m
        if left <= 0:
            break
    for b in base:
        for c2 in list(b.children):
            bpy.data.objects.remove(c2)
        bpy.data.objects.remove(b)
    return group("dates", o)


def bread(r=0.11, seed=1, bite=0.0, torn=False):
    """Tandir noni — chekkasi ko'tarilgan, kuygan dog'lar"""
    def f(x, y):
        a = np.arctan2(y, x)
        R0 = r * (1 + 0.03 * np.sin(3 * a + seed) + 0.018 * np.sin(5 * a + 2 * seed))
        q = np.hypot(x, y) / R0
        edge = np.exp(-(((q - 0.86) / 0.1) ** 2)) * 0.012
        body = 0.013 * np.clip(1 - q**7, 0, 1) ** 0.5
        bub = (fbm(x * 42, y * 42, 4, seed) - 0.45) * 0.0075 * np.clip(1 - q**6, 0, 1)
        pr = 0
        for k in range(18):
            for rr in (0.25, 0.48):
                aa = k * 2 * math.pi / (9 if rr < 0.3 else 18)
                pr = pr + np.exp(-(((x - math.cos(aa) * rr * r) ** 2 + (y - math.sin(aa) * rr * r) ** 2) / (0.0019**2))) * 0.005
        return np.where(q < 1.0, body + edge * np.clip(1 - q**9, 0, 1) + bub - pr, -0.004)

    n = N("bread%d" % seed)
    v = n.obj()
    a, b = n.noise(v, 26, 6, 0.6), n.noise(v, 70, 5, 0.7)
    g = n.t.nodes.new("ShaderNodeSeparateXYZ")
    n.t.links.new(n.co.outputs["Object"], g.inputs[0])
    hz = n.n("MapRange", {"Value": g.outputs[2], "From Min": 0.008, "From Max": 0.03}).outputs[0]
    col = n.mix(n.math("ADD", hz, n.math("MULTIPLY", n.math("SUBTRACT", a, 0.5), 1.3)), "#e6c390", "#a65f24")
    col = n.mix(n.ramp(a, [(0.6, 0.0), (0.72, 0.85)]), col, "#4f2810")
    col = n.mix(n.ramp(b, [(0.62, 0.0), (0.8, 0.5)]), col, "#f6e6c6")
    n.done(n.bsdf(col, 0.72, n.bump(b, 0.35, 0.002), sss=0.15, ssss=0.006, spec=0.3))
    o = grid(r * 2.3, r * 2.3, 200, 200, f, n.m, "bread")
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    kill = [v2 for v2 in bm.verts if v2.co.z <= -0.0039 or (torn and v2.co.x > r * (0.25 + 0.12 * math.sin(v2.co.y * 90) + 0.08 * math.sin(v2.co.y * 210)))]
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    solid(o, 0.007, -1)
    return o


def seeds(n=400, r=0.03, c="#0e0c0d", size=0.0013, seed=2, heap=0.012, loc=(0, 0, 0)):
    rn = random.Random(seed)
    m = plain(c, 0.45, bump=0.4, bs=900, coat=0.1)
    b = lathe([(0, -1.4), (0.55, -0.95), (0.9, -0.1), (0.6, 0.9), (0, 1.5)], m, 7, smooth=False)
    o = []
    for _ in range(n):
        q = r * math.sqrt(rn.random())
        a = rn.uniform(0, 6.283)
        z = heap * max(0, 1 - (q / r) ** 1.5) * rn.random() ** 0.3 + size
        o.append(dup(b, (math.cos(a) * q, math.sin(a) * q, z), (rn.uniform(0, 360), rn.uniform(0, 360), 0), size * rn.uniform(0.85, 1.2)))
    core = lathe([(0, heap * 0.94), (r * 0.4, heap * 0.72), (r * 0.8, heap * 0.24), (r * 0.98, 0.0002)], m, 40)
    bpy.data.objects.remove(b)
    return group("seeds", o + [core], loc)


def flame(loc=(0, 0, 0), s=1.0, g="fire", power=9, color="#ffb06a", vis=True):
    """Alanga: nurlanuvchi tomchi + nuqtaviy yorug'lik. Ko'rinadigan alangani ilovada shader chizadi (joyi manifestga yoziladi)."""
    o = []
    x, y, z = loc
    if vis:
        n = N("flame")
        sep = n.t.nodes.new("ShaderNodeSeparateXYZ")
        n.t.links.new(n.co.outputs["Generated"], sep.inputs[0])
        lw = n.n("LayerWeight", {"Blend": 0.35}).outputs[1]
        col = n.ramp(sep.outputs[2], [(0.0, "#2b4cff"), (0.13, "#ff7a1c"), (0.45, "#ffd27a"), (1.0, "#ff8a24")])
        st = n.math("MULTIPLY", n.ramp(sep.outputs[2], [(0.0, 0.05), (0.25, 0.9), (0.6, 1.0), (1.0, 0.25)]), 42.0)
        e = n.n("Emission", {"Color": col, "Strength": st})
        tr = n.n("BsdfTransparent")
        n.done(n.n("MixShader", {0: n.math("POWER", lw, 0.7), 1: e.outputs[0], 2: tr.outputs[0]}))
        f = lathe(spline([(0, 0), (0.0045, 0.004), (0.0062, 0.012), (0.0046, 0.024), (0.0018, 0.035), (0, 0.043)], 6), n.m, 24, "flame", wob=0.05)
        T(f, loc, None, s)
        f.visible_shadow = False
        f.visible_diffuse = False
        setlg(f, g)
        o.append(f)
    p = point((x, y, z + 0.022 * s), power, color, 0.012 * s, g)
    o.append(p)
    if vis:
        FLAMES.append((p, s, g))
    return o


FLAMES = []


def oil_lamp(m=None, lit="fire", s=1.0, power=9):
    """Moy chiroq (siroj) — sopol, jo'mrakli"""
    m = m or clay("#9a5a36", "#c08457", 0.7)
    body = lathe(shell(spline([(0, 0), (0.028, 0), (0.033, 0.004), (0.052, 0.018), (0.05, 0.032), (0.026, 0.041), (0.014, 0.043)], 8), 0.003), m, 80, wob=0.01)
    for v in body.data.vertices:
        if v.co.x > 0.02 and v.co.z > 0.004:
            a = abs(math.atan2(v.co.y, v.co.x))
            if a < 0.7:
                q = math.cos(a / 0.7 * math.pi / 2) ** 1.6
                v.co.x += 0.042 * q * (v.co.x / 0.05)
                v.co.z += 0.007 * q
    nz = lathe([(0.0055, 0), (0.0095, 0.001), (0.0098, 0.005), (0.0056, 0.0058), (0.005, 0.0)], m, 32, loc=(0.0835, 0, 0.0335))
    hd = tube([(-0.043, 0, 0.034), (-0.066, 0, 0.044), (-0.077, 0, 0.03), (-0.062, 0, 0.014), (-0.047, 0, 0.014)], 0.0048, m, res=5)
    wk = tube([(0.066, 0, 0.034), (0.08, 0, 0.039), (0.085, 0, 0.0455)], 0.0021, plain("#1c1410", 0.95), res=3)
    o = [body, nz, hd, wk]
    if lit:
        o += flame((0.0855, 0, 0.0465), 0.85, lit, power)
    return group("lamp", o, s=s)


def lantern(h=0.26, m=None, lit="fire", power=10, glassc="#ffe9c4", ring=True):
    """Misdan ishlangan fonus: o'yma panjara, gumbaz"""
    m = m or metal("#b9853c", 0.3, 0.16, 0.5)
    k = h / 0.26
    o = []
    o.append(lathe(spline([(0, 0), (0.062, 0), (0.066, 0.006), (0.058, 0.014), (0.05, 0.024)], 5) + [(0, 0.024)], m, 64))
    ns = 8
    for i in range(ns):
        a = 2 * math.pi * i / ns
        ca, sa = math.cos(a), math.sin(a)
        o.append(tube([(ca * 0.05, sa * 0.05, 0.02), (ca * 0.053, sa * 0.053, 0.08), (ca * 0.05, sa * 0.05, 0.145)], 0.0027, m, res=4))
        # panjara naqshi
        a2 = a + math.pi / ns
        w = 0.05 * math.sin(math.pi / ns)
        cx, cy = math.cos(a2) * 0.05 * math.cos(math.pi / ns), math.sin(a2) * 0.05 * math.cos(math.pi / ns)
        tx, ty = -math.sin(a2), math.cos(a2)
        for z in (0.045, 0.083, 0.121):
            pts = []
            for q in range(4):
                an = q * math.pi / 2
                pts.append((cx + tx * math.cos(an) * w * 0.95, cy + ty * math.cos(an) * w * 0.95, z + math.sin(an) * 0.018))
            o.append(tube(pts, 0.0011, m, res=2, cyclic=True, smooth_pts=False))
            o.append(tube([(cx + tx * math.cos(q) * w * 0.4, cy + ty * math.cos(q) * w * 0.4, z + math.sin(q) * w * 0.4) for q in np.linspace(0, 6.283, 20, endpoint=False)], 0.0009, m, res=2, cyclic=True, smooth_pts=False))
    gl = lathe([(0.0452, 0.024), (0.0475, 0.08), (0.0452, 0.143)], glass(glassc, 0.12), 48)
    solid(gl, 0.0012)
    gl.visible_shadow = False
    o.append(gl)
    o.append(lathe(spline([(0.056, 0.142), (0.06, 0.147), (0.057, 0.153), (0.053, 0.166), (0.036, 0.19), (0.016, 0.207), (0.012, 0.214), (0.017, 0.221), (0.01, 0.23), (0.0, 0.234)], 5), m, 64))
    for i in range(10):
        a = 2 * math.pi * i / 10
        o.append(T(lathe([(0, 0.0025), (0.0035, 0.0)], m, 12), (math.cos(a) * 0.0495, math.sin(a) * 0.0495, 0.172), (0, 55, math.degrees(a))))
    if ring:
        o.append(T(tube([(0.018 * math.cos(a), 0, 0.018 * math.sin(a)) for a in np.linspace(0, 6.283, 30, endpoint=False)], 0.0021, m, cyclic=True, smooth_pts=False), (0, 0, 0.25)))
    if lit:
        o.append(lathe([(0, 0), (0.018, 0), (0.018, 0.03), (0.015, 0.032), (0, 0.03)], plain("#f2e4c6", 0.5, sss=0.5), 32, loc=(0, 0, 0.024)))
        o += flame((0, 0, 0.056), 1.0, lit, power)
    return group("lantern", o, s=k)


def book(w=0.15, h=0.21, t=0.035, c="#5a2414", gold=True, seed=1, tex=None):
    """Teri muqovali yopiq kitob (tekis yotgan). tex — muqova rasmi"""
    lm = image_mat(tex, 0.5, 0.35, coat=0.12) if tex else plain(c, 0.5, bump=0.5, bs=120, coat=0.12)
    pg = N("pagesedge")
    v = pg.obj((1, 1, 1))
    st = pg.n("TexWave", {"Vector": v, "Scale": 420.0, "Distortion": 1.2, "Detail": 2.0}, bands_direction="Z").outputs[1]
    pg.done(pg.bsdf(pg.mix(st, "#c9b48c", "#efe2c4"), 0.85, pg.bump(st, 0.4, 0.0005)))
    o = [box(w - 0.007, h - 0.008, t - 0.007, pg.m, 0.0015, (0.001, 0, t / 2))]

    def cover(z):
        b = box(w, h, 0.0035, lm, 0.0012, (0, 0, z))
        if tex:
            uvb(b, w, h)
        return b

    o += [cover(0.00175), cover(t - 0.00175)]
    sp = [(-w / 2 - 0.004 * math.sin(math.pi * i / 10) - 0.0003, t * i / 10) for i in range(11)]
    vs = [(x, y, z) for y in np.linspace(-h / 2, h / 2, 2) for x, z in sp]
    sm = mesh("spine", vs, [(i, i + 1, i + 12, i + 11) for i in range(10)], plain(c, 0.5, bump=0.5, bs=120, coat=0.12))
    solid(sm, 0.003, 0)
    o.append(sm)
    gm = metal("#c79a45", 0.35, 0.05, 0.25)
    for y in (-0.36, -0.12, 0.12, 0.36):
        o.append(tube([(x * 1.0 - 0.0012, y * h, z) for x, z in sp], 0.0018, plain(c, 0.45, bump=0.4, coat=0.2), res=3))
    if gold and not tex:
        z = t + 0.0002
        for ins in (0.012, 0.017):
            a, b = w / 2 - ins, h / 2 - ins
            o.append(tube([(-a, -b, z), (a, -b, z), (a, b, z), (-a, b, z)], 0.00045, gm, res=1, cyclic=True, smooth_pts=False))
        for q in range(8):
            an = q * math.pi / 4
            o.append(tube([(math.cos(an) * 0.03, math.sin(an) * 0.03, z), (math.cos(an + 0.39) * 0.016, math.sin(an + 0.39) * 0.016, z), (math.cos(an + 0.785) * 0.03, math.sin(an + 0.785) * 0.03, z)], 0.0005, gm, res=1, smooth_pts=False))
    return group("book", o)


def uvb(o, w, h):
    """Quti yuzasiga XY bo'yicha UV"""
    me = o.data
    l = me.uv_layers.new(name="UV") if not me.uv_layers else me.uv_layers[0]
    for p in me.polygons:
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            l.data[li].uv = (c.x / w + 0.5, c.y / h + 0.5)


def openbook(w=0.15, h=0.215, texl=None, texr=None, t=0.017, c="#4a1f12", curl=1.0):
    """Ochiq mushaf: egilgan sahifalar, haqiqiy matn (tex/*.png)"""
    texl = texl or f"{TEX}/quran_l.png"
    texr = texr or f"{TEX}/quran_r.png"
    o = []
    for sx, tx in ((-1, texl), (1, texr)):
        nx, ny = 40, 10
        for layer in range(5):
            vs, uv = [], []
            k = 1 - layer * 0.17
            for i in range(nx + 1):
                u = i / nx
                x = u * w * (1 - 0.012 * layer)
                z = t * k * (math.sin(min(1, u * 5.2) * math.pi / 2) * 1.0) * (1 - 0.32 * u**1.5) + 0.0035 * math.sin(u * math.pi) * curl
                for j in range(ny + 1):
                    vs.append((sx * x, (j / ny - 0.5) * h, z + 0.004))
                    uv.append((u if sx > 0 else 1 - u, j / ny))
            fs = [(a, a + 1, a + ny + 2, a + ny + 1) if sx < 0 else (a, a + ny + 1, a + ny + 2, a + 1) for i in range(nx) for j in range(ny) for a in [i * (ny + 1) + j]]
            pm = image_mat(tx, 0.82, 0.06, 0.05) if layer == 0 else plain("#e9dabb", 0.85)
            pp = mesh("page", vs, fs, pm, uvs=uv)
            solid(pp, 0.0022 if layer else 0.0004)
            o.append(pp)
    lm = plain(c, 0.5, bump=0.5, bs=120, coat=0.12)
    for sx in (-1, 1):
        o.append(box(w + 0.007, h + 0.01, 0.0035, lm, 0.0012, (sx * (w / 2 + 0.003), 0, 0.0018)))
    return group("openbook", o)


def rehal(w=0.34, d=0.24, m=None, ang=32):
    """Lavh (rahl) — o'yma yog'och, X shaklida; ustiga ochiq kitob"""
    m = m or wood("#4a2914", "#8b5a31", 1.6, "X", 0.42, 0.25)
    objs = []
    L = w * 0.62
    for sg in (-1, 1):
        p = []
        for i in range(21):  # tepa qirrasi ravoqli
            u = i / 20
            p.append(((u - 0.5) * d, L * 0.5 + 0.02 * math.sin(math.pi * u) + 0.006 * math.sin(3 * math.pi * u) ** 2))
        p += [(d / 2, 0.0), (d * 0.43, -L * 0.14), (d / 2, -L * 0.42), (d * 0.3, -L * 0.42), (d * 0.18, -L * 0.24), (0, -L * 0.19), (-d * 0.18, -L * 0.24), (-d * 0.3, -L * 0.42), (-d / 2, -L * 0.42), (-d * 0.43, -L * 0.14), (-d / 2, 0.0)]
        b = prism(p, 0.011, m)
        bevel(b, 0.0015, 2)
        # o'yma naqsh
        for (cx, cz, rr) in ((0, L * 0.27, 0.036), (-d * 0.3, L * 0.27, 0.02), (d * 0.3, L * 0.27, 0.02)):
            o2 = []
            for q in range(8):
                an = q * math.pi / 4
                o2.append(tube([(cx + math.cos(an) * rr, 0, cz + math.sin(an) * rr), (cx + math.cos(an + 0.39) * rr * 0.5, 0, cz + math.sin(an + 0.39) * rr * 0.5), (cx + math.cos(an + 0.785) * rr, 0, cz + math.sin(an + 0.785) * rr)], 0.0016, m, res=2, smooth_pts=False))
            for x in o2:
                x.location.y = sg * 0.0055
                x.parent = b
        h = group("leafx", [b], (0, 0, L * 0.42 * math.cos(math.radians(ang)) + 0.006))
        h.rotation_euler = Euler((0, 0, 0))
        h.rotation_euler = (Matrix.Rotation(math.radians(sg * ang * 1.72), 4, "Y") @ Matrix.Rotation(math.radians(90), 4, "Z")).to_euler()
        objs.append(h)
    return group("rehal", objs), L, ang


def mushaf_on_rehal(s=1.0, texl=None, texr=None):
    r, L, ang = rehal()
    z0 = L * 0.42 * math.cos(math.radians(ang)) + 0.006
    # sahifalar lavh yuzasiga suyanadi
    a = math.radians(90 - ang * 1.72)
    b = openbook(texl=texl, texr=texr)
    for ch in b.children:
        pass
    o = []
    for ch in list(b.children):
        me = ch.data
        if ch.type != "MESH":
            continue
        mw = ch.matrix_basis.copy()
        for v in me.vertices:
            q = mw @ v.co
            sx = 1 if q.x >= 0 else -1
            ax = abs(q.x)
            nx = ax * math.cos(a) - q.z * math.sin(a) * min(1, ax / 0.02)
            nz = ax * math.sin(a) + q.z * math.cos(a)
            v.co = V((sx * nx, q.y, nz))
        ch.matrix_basis = Matrix()
        me.update()
    T(b, (0, 0, z0 + 0.011))
    return group("mushaf", [r, b], s=s)


def beads(pts, n=33, r=0.0052, m=None, big=None, tassel=True, m2=None, split=None, zfn=None, closed=True, lg=None):
    """Tasbeh: egri chiziq bo'ylab teng munchoqlar"""
    m = m or plain("#6b3a1c", 0.28, bump=0.5, bs=160, coat=0.5)
    P = [V(p) for p in spline(list(pts) + ([pts[0]] if closed else []), 24)]
    d = [0]
    for a, b in zip(P, P[1:]):
        d.append(d[-1] + (b - a).length)
    tot = d[-1]
    o = []
    prof = [(0.0007, -r * 0.96)] + [(r * math.sin(math.pi * i / 14), -r * math.cos(math.pi * i / 14)) for i in range(2, 13)] + [(0.0007, r * 0.96)]
    base = {}
    pos = []
    j = 0
    for i in range(n):
        q = tot * (i + 0.5) / n
        while d[j + 1] < q:
            j += 1
        f = (q - d[j]) / (d[j + 1] - d[j])
        p = P[j].lerp(P[j + 1], f)
        dr = (P[j + 1] - P[j]).normalized()
        pos.append((p, dr))
        mm = m2 if (split and any(i == k for k in split)) else m
        key = mm.name
        if key not in base:
            base[key] = lathe(prof, mm, 28)
        k = 1.25 if (split and i in split) else 1
        b = dup(base[key], p + V((0, 0, r)), None, k)
        b.rotation_euler = dr.to_track_quat("Z", "Y").to_euler()
        if lg:
            g = lg(i)
            if g:
                setlg(b, g)
        o.append(b)
    for b in base.values():
        bpy.data.objects.remove(b)
    o.append(T(tube([tuple(p) for p in P[:: max(1, len(P) // 160)]], 0.0007, plain("#c9b07a", 0.9), res=1, cyclic=closed, smooth_pts=False), (0, 0, r)))
    if tassel:
        p, dr = pos[0]
        side = (P[0] - sum(P, V((0, 0, 0))) / len(P)).normalized()
        q = P[0] + side * r * 1.2
        im = lathe(spline([(0.0008, 0), (r * 0.9, r * 0.5), (r * 0.8, r * 2.4), (r * 0.4, r * 3.6), (0.0008, r * 4)], 5), m, 24)
        im.location = q + V((0, 0, r))
        im.rotation_euler = side.to_track_quat("Z", "Y").to_euler()
        o.append(im)
        rn = random.Random(4)
        tm = plain("#1d5b46", 0.7, sheen=0.8)
        for i in range(70):
            e = q + side * (r * 4)
            s2 = side.cross(V((0, 0, 1)))
            w = rn.gauss(0, 1)
            o.append(tube([tuple(e + V((0, 0, r))), tuple(e + side * 0.014 + s2 * w * 0.002 + V((0, 0, r * 0.9))), tuple(e + side * rn.uniform(0.033, 0.042) + s2 * w * 0.0055 + V((0, 0, 0.0008)))], 0.00036, tm, res=1))
    return group("beads", o)


def loop(rx=0.075, ry=0.05, n=9, wob=0.16, seed=1, z=0.0):
    r = random.Random(seed)
    return [(math.cos(2 * math.pi * i / n) * rx * (1 + r.uniform(-wob, wob)), math.sin(2 * math.pi * i / n) * ry * (1 + r.uniform(-wob, wob)), z) for i in range(n)]


def miswak(L=0.17, r=0.0062, seed=1):
    """Miswak: po'stloqli arok shoxi, uchi tolalarga ajralgan"""
    rn = random.Random(seed)
    bk = N("arok%d" % seed)
    v = bk.obj((1, 1, 1))
    a = bk.noise(bk.obj((60, 420, 420)), 1.0, 6, 0.6, 0.5)
    b = bk.noise(v, 140, 5, 0.6)
    col = bk.mix(bk.ramp(a, [(0.35, 0.0), (0.65, 1.0)]), "#8a6b48", "#bfa077")
    col = bk.mix(bk.ramp(b, [(0.62, 0.0), (0.75, 0.6)]), col, "#4b3825")
    bk.done(bk.bsdf(col, 0.85, bk.bump(bk.math("ADD", a, b), 0.7, 0.0012), spec=0.25))
    pts = [(i / 7 * L, rn.uniform(-1, 1) * 0.0018, rn.uniform(-1, 1) * 0.0012 + r) for i in range(8)]
    o = [tube(pts, r, bk.m, radii=[rn.uniform(0.92, 1.06) for _ in range(8)], res=8)]
    wm = plain("#efe0bd", 0.75, bump=0.5, bs=500)
    p1 = V(pts[-1])
    d = (p1 - V(pts[-2])).normalized()
    o.append(tube([tuple(p1 - d * 0.004), tuple(p1 + d * 0.008)], r * 0.86, wm, res=6))
    for i in range(170):
        a, q = i * 2.4, r * 0.84 * math.sqrt(i / 170)
        u = V((0, math.cos(a) * q, math.sin(a) * q))
        sp = rn.uniform(1.05, 1.5)
        e = p1 + d * rn.uniform(0.015, 0.0205) + u * sp + V((0, rn.gauss(0, 0.0007), rn.gauss(0, 0.0007)))
        o.append(tube([tuple(p1 + d * 0.005 + u), tuple((p1 + u * 1.1 + d * 0.012)), tuple(e)], 0.00034, wm, res=1))
    p0 = V(pts[0])
    o.append(tube([tuple(p0 - V((0.0012, 0, 0))), tuple(p0 + V((0.001, 0, 0)))], r * 0.9, wm, res=6))
    return group("miswak", o)


def mat_rug(tex="mat1", w=0.7, h=1.12, bumps=0.006, seed=2, fringe=True, thick=0.008, roll=0.0, curl=0.0):
    """Joynamoz: gilam to'qimasi, popuk"""
    m = image_cloth(f"{TEX}/{tex}.png")

    def f(x, y):
        z = (fbm(x * 3.2, y * 3.2, 3, seed) - 0.5) * bumps * 2
        if curl:
            z = z + curl * np.clip((x / (w / 2) + y / (h / 2) - 1.45) / 0.55, 0, 1) ** 2
        return z + thick

    g = grid(w, h, 90, 140, f, m, "rug")
    solid(g, thick)
    o = [g]
    if fringe:
        rn = random.Random(seed)
        fm = plain("#e6dabf", 0.95, sheen=0.5)
        for sy in (-1, 1):
            for i in range(int(w / 0.0085)):
                x = -w / 2 + 0.004 + i * 0.0085
                a = rn.gauss(0, 0.007)
                o.append(tube([(x, sy * (h / 2 - 0.002), thick * 0.7), (x + a * 0.4, sy * (h / 2 + 0.016), 0.004), (x + a, sy * (h / 2 + rn.uniform(0.03, 0.042)), 0.0022)], 0.0013, fm, res=1))
    return group("rugg", o)


def cloth_drape(w=0.5, h=0.5, m=None, fold=0.012, seed=1, nx=150, edge=0.0, freq=9.0, thick=0.0016, dirx=0.4):
    """Tekis yozilgan mato — tabiiy burmalar"""
    def f(x, y):
        u = x * freq + (fbm(x * 4, y * 4, 3, seed) - 0.5) * 5 + y * freq * dirx
        r = fbm(x * 5 + 2, y * 5, 4, seed + 4, ridged=True)
        z = (np.sin(u) * 0.35 + r * 1.1) * fold
        return z - z.min() + thick

    g = grid(w, h, nx, nx, f, m or fabric("#f3ecdf"), "cloth")
    solid(g, thick)
    return g


def folded(w=0.26, d=0.2, n=4, m=None, t=0.013, seed=1):
    """Taxlangan kiyim/mato"""
    m = m or fabric("#f7f3ea")
    o = []
    r = random.Random(seed)
    for i in range(n):
        z0 = i * t
        prof = []
        k = 14
        for j in range(k + 1):
            a = -math.pi / 2 + math.pi * j / k
            prof.append((w / 2 + math.cos(a) * t * 0.5, z0 + t / 2 + math.sin(a) * t * 0.47))
        top = [(-w / 2 + 0.003 * r.random(), z0 + t * 0.95), ]
        bot = [(-w / 2 + 0.003 * r.random(), z0 + t * 0.04)]
        line = [bot[0]] + [(-w / 2 + w * q / 16, z0 + t * 0.05 + math.sin(q * 1.1 + i) * 0.0006) for q in range(1, 17)] + prof[1:-1] + [(w / 2 - w * q / 16, z0 + t * 0.95 + math.sin(q * 0.8 + i * 2) * 0.0011 * (1 + i * 0.2)) for q in range(0, 16)] + top
        ny = 24
        vs, uv = [], []
        for a in range(ny + 1):
            y = (a / ny - 0.5) * (d - 0.004 * r.random())
            for q, (x, z) in enumerate(line):
                sag = 0.004 * (abs(a / ny - 0.5) * 2) ** 3 * (i + 1) / n
                vs.append((x + math.sin(a * 0.7 + i) * 0.0008, y, z - sag))
                uv.append((q / len(line) * 2, a / ny))
        L = len(line)
        fs = [(a * L + q, a * L + q + 1, (a + 1) * L + q + 1, (a + 1) * L + q) for a in range(ny) for q in range(L - 1)]
        g = mesh("fold", vs, fs, m, uvs=uv)
        solid(g, 0.0014, 0)
        o.append(g)
    return group("folded", o)


def hanging(kind="shirt", m=None, w=0.62, h=0.95, seed=1, wind=0.05):
    """Arqonda ilingan kiyim (ko'ylak/rido) — yuqori qirrasi z=0. Ko'ylak: old va orqa bo'lak, yenglar, yoqa hoshiyasi"""
    m = m or fabric("#f8f5ee", thin=True)
    full = w * 0.82 if kind == "shirt" else w / 2  # yarim kenglik
    vs, uv, fs = [], [], []

    def fold(x, t):
        u = x / full
        return (math.sin(u * 13 + seed + t * 1.5) * 0.02 * (0.35 + t) + math.sin(u * 27 + seed * 3) * 0.006 * (0.3 + t)
                + wind * t * t * math.sin(u * 2.2 + seed) + wind * t * 0.6)

    def sheet(nx, ny, f):
        """f(p, q) -> (x, t, dy): p kenglik, q balandlik bo'ylab 0..1"""
        k = len(vs)
        for j in range(ny + 1):
            for i in range(nx + 1):
                x, t, dy = f(i / nx, j / ny)
                vs.append((x * (1 - 0.03 * t), fold(x, t) + dy, -t * h - 0.004 * math.sin(x / full * 6 + seed)))
                uv.append((x / full / 2 + 0.5, 1 - t))
        for j in range(ny):
            for i in range(nx):
                c = k + j * (nx + 1) + i
                fs.append((c, c + 1, c + nx + 2, c + nx + 1))

    if kind == "shirt":
        rn = 0.17 * full  # yoqa yarim kengligi
        edge = lambda t: full * (0.5 + 0.03 * math.cos(min(1, t / 0.3) * math.pi) + 0.2 * t)  # yon chok

        def neck(x, d):
            q = min(1.0, abs(x) / rn)
            return d * math.sqrt(1 - q * q) if q < 1 else 0.0

        def body(d, dy):
            def f(p, q):
                u = p * 2 - 1
                x = u * edge(0)
                t = neck(x, d) + (1 - neck(x, d)) * q
                hem = 0.003 * math.exp(-(((t - 0.975) / 0.006) ** 2))
                return u * edge(t), t, dy(u, t) - hem
            return f

        puff = lambda u, t: 0.03 * (1 - u * u) ** 0.5 * min(1, t * 6)
        sheet(150, 130, body(0.075, lambda u, t: -puff(u, t)))
        sheet(80, 60, body(0.016, lambda u, t: puff(u, t) + 0.004))
        for sg in (1, -1):
            for back in (0, 1):
                def f(p, q, sg=sg, back=back):
                    d = 0.235 + 0.075 * (1 - p) ** 5  # qo'ltiq yumaloqlanib tushadi
                    t = q * d
                    x = edge(t) + p * (full - edge(t))
                    pf = 0.022 * math.sin(math.pi * q) * p
                    cuff = 0.003 * math.exp(-(((p - 0.95) / 0.012) ** 2))
                    return sg * x, t, (pf + 0.004) if back else (-pf - cuff)
                sheet(60, 44, f)
        # yoqa hoshiyasi
        k, n = len(vs), 40
        for i in range(n + 1):
            a = math.pi * i / n
            cx, ct = -math.cos(a) * rn, 0.075 * math.sin(a)
            nx_, nz_ = math.cos(a) * 0.5, math.sin(a)
            for g in range(6):
                b_ = g * math.pi / 3
                r = 0.0065 * w
                off = math.cos(b_) * r
                vs.append((cx - nx_ * off, fold(cx, ct) - math.sin(b_) * r * 0.8 - 0.03 * min(1, ct * 6), -ct * h - nz_ * off))
                uv.append((cx / full / 2 + 0.5, 1 - ct))
        for i in range(n):
            for g in range(6):
                c, d_ = k + i * 6 + g, k + i * 6 + (g + 1) % 6
                fs.append((c, d_, d_ + 6, c + 6))
    else:
        sheet(110, 110, lambda p, q: ((p * 2 - 1) * full, q, -0.003 * math.exp(-(((q - 0.97) / 0.006) ** 2))))
    o = mesh("garment", vs, fs, m, uvs=uv)
    solid(o, 0.0025, 0)
    return o


def turban(m=None, r=0.1):
    """O'ralgan salla"""
    m = m or fabric("#fbf8f1")
    o = []
    rn = random.Random(3)
    for i in range(15):
        a0 = rn.uniform(0, 6.28)
        tilt = rn.uniform(-15, 15)
        z = 0.02 + 0.075 * i / 15
        rr = r * (1.0 - 0.3 * abs(i / 14 - 0.35) ** 1.6)
        pts = [(math.cos(a) * rr * (1 + 0.05 * math.sin(2 * a + i)), math.sin(a) * rr * 0.94, z + math.sin(a + a0) * 0.013) for a in np.linspace(0, 6.283, 40, endpoint=False)]
        c = tube(pts, 0.0165, m, cyclic=True, smooth_pts=False, res=4, radii=[1, 1.15, 0.9, 1.1, 1])
        T(c, None, (tilt * 0.4, tilt * 0.3, 0), (1, 1, 0.9))
        o.append(c)
    o.append(lathe(spline([(r * 0.86, 0.03), (r * 0.8, 0.075), (r * 0.45, 0.108), (0, 0.118)], 6), m, 48))
    return group("turban", o)


def sandal(m=None, L=0.27, right=True):
    """Charm kovush (na'l) — ikki tasmali"""
    m = m or plain("#6a3f22", 0.55, bump=0.6, bs=60, coat=0.12)
    out = []
    sg = 1 if right else -1
    n = 60
    for i in range(n):
        a = 2 * math.pi * i / n
        y = math.sin(a) * L / 2
        t = y / L + 0.5
        w = 0.046 * (0.72 + 0.42 * math.sin(math.pi * min(1, max(0, t)) ** 1.35) - 0.12 * math.exp(-(((t - 0.42) / 0.12) ** 2)))
        x = math.cos(a) * w + sg * (0.014 * math.sin(t * 3.0) - 0.007)
        out.append((x, y))
    vs = [(x, y, z) for z in (0, 0.012) for x, y in out]
    fs = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    sole = bevel(mesh("sole", vs, fs, m), 0.003, 3)
    stm = plain("#c9a676", 0.9)
    o = [sole]
    for i in range(0, n):
        x, y = out[i]
        x2, y2 = out[(i + 1) % n]
        if i % 1 == 0:
            o.append(tube([(x * 0.86, y * 0.95, 0.0128), ((x + x2) / 2 * 0.86, (y + y2) / 2 * 0.95, 0.0128)], 0.0007, stm, res=1, smooth_pts=False))

    def strap(y, wd, hz, sk):
        vs, uv = [], []
        ww = 0.05
        for i in range(25):
            a = math.pi * i / 24
            for j, dy in enumerate((-wd / 2, 0, wd / 2)):
                vs.append((math.cos(a) * ww, y + dy + sk * math.cos(a), 0.008 + math.sin(a) ** 0.8 * hz + (0.0015 if j == 1 else 0)))
        fs = [(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3) for i in range(24) for j in range(2)]
        s = mesh("strap", vs, fs, m)
        solid(s, 0.003, 0)
        bevel(s, 0.001, 2)
        return s

    o += [strap(0.055, 0.03, 0.045, 0.008 * sg), strap(0.012, 0.024, 0.055, -0.01 * sg)]
    return group("sandal", o)


def attar(h=0.1, c="#c98a2c", m2=None, lv=0.6):
    """Atir shishasi: qalin shisha, mis tiqin"""
    k = h / 0.1
    p = spline([(0, 0), (0.02, 0), (0.0275, 0.004), (0.031, 0.02), (0.026, 0.038), (0.012, 0.051), (0.0075, 0.058), (0.0075, 0.069), (0.011, 0.073)], 8)
    g = lathe(shell(p, 0.0026), glass("#fdf7ea"), 96)
    zl = 0.05 * lv
    pi = [(max(0, r - 0.0027), z + 0.0027) for r, z in p if z + 0.0027 < zl]
    liq = lathe([(0, pi[0][1])] + pi[1:] + [(pi[-1][0], zl), (0, zl)], glass(c, 0.0, 1.36, 60.0), 96)
    m2 = m2 or metal("#c79a45", 0.25, 0.08, 0.3)
    st = lathe(spline([(0.0, 0.068), (0.0072, 0.068), (0.012, 0.074), (0.0065, 0.079), (0.0105, 0.088), (0.006, 0.097), (0, 0.1)], 6), m2, 48)
    o = [g, liq, st]
    for i in range(10):
        a = i * 2 * math.pi / 10
        o.append(tube([(math.cos(a) * r * 1.01, math.sin(a) * r * 1.01, z) for r, z in p[6:36:3]], 0.0007, m2, res=2))
    return group("attar", o, s=k)


def coins(n=7, r=0.0125, gold=True, spread=0.04, seed=1, stack=0):
    m = metal("#d9a63c" if gold else "#c9c7c0", 0.24, 0.0, 0.3, "#5e3c10" if gold else "#4a4844")
    rn = random.Random(seed)
    base = lathe([(0, 0), (r * 0.98, 0), (r, 0.0003), (r, 0.0014), (r * 0.98, 0.0017), (r * 0.88, 0.0017), (r * 0.86, 0.0013), (0, 0.0013)], m, 64)
    rel = [base]
    txt = calligraphy("لا إله\nإلا الله", 0, 0.0005, m, width=r * 1.25)
    if txt:
        txt.location.z = 0.0013
        txt.parent = base
    o = []
    for i in range(stack):
        o.append(dup(base, (rn.gauss(0, r * 0.05), rn.gauss(0, r * 0.05), i * 0.00172), (0, 0, rn.uniform(0, 360))))
    for i in range(n - stack):
        a = i * 2.4 + rn.random()
        q = spread * math.sqrt((i + 0.6) / max(1, n - stack)) + (r * 1.2 if stack else 0)
        tl = rn.uniform(0, 1) > 0.55
        o.append(dup(base, (math.cos(a) * q, math.sin(a) * q, 0.0 if not tl else 0.0022), (rn.uniform(5, 13) if tl else 0, 0, rn.uniform(0, 360))))
    for c in list(base.children):
        bpy.data.objects.remove(c)
    bpy.data.objects.remove(base)
    return group("coins", o)


def key(L=0.11, m=None):
    m = m or metal("#c9953a", 0.26, 0.1, 0.4)
    o = [tube([(0, 0, 0), (L * 0.72, 0, 0)], 0.0036, m, res=6, smooth_pts=False)]
    for x, r in ((0.0, 0.0062), (L * 0.06, 0.0052), (L * 0.6, 0.005)):
        o.append(T(lathe(spline([(0, -0.003), (r, -0.0015), (r, 0.0015), (0, 0.003)], 5), m, 32), (x, 0, 0), (0, 90, 0)))
    for i in range(6):
        a = i * math.pi / 3
        cx, cy = -0.017 + math.cos(a) * 0.0105, math.sin(a) * 0.0105
        o.append(tube([(cx + 0.0055 * math.cos(q), cy + 0.0055 * math.sin(q), 0) for q in np.linspace(0, 6.283, 24, endpoint=False)], 0.0015, m, cyclic=True, smooth_pts=False))
    o.append(tube([(-0.017 + 0.0175 * math.cos(q), 0.0175 * math.sin(q), 0) for q in np.linspace(0, 6.283, 40, endpoint=False)], 0.0024, m, cyclic=True, smooth_pts=False))
    for x, hh in ((L * 0.62, 0.016), (L * 0.665, 0.011), (L * 0.71, 0.018)):
        o.append(box(L * 0.03, hh, 0.003, m, 0.0008, (x, -hh / 2 - 0.002, 0)))
    o.append(box(L * 0.115, 0.004, 0.003, m, 0.0006, (L * 0.665, -0.007, 0)))
    return group("key", o)


def chest(w=0.3, d=0.18, h=0.12, open_=68, fill=True, lit=None, m=None):
    """O'yma sandiq, temir hoshiyali"""
    m = m or wood("#43230f", "#7f4e29", 1.4, "X", 0.45, 0.3)
    br = metal("#b98a3f", 0.32, 0.1, 0.5)
    t = 0.012
    o = [box(w, d, t, m, 0.002, (0, 0, t / 2))]
    for sy in (-1, 1):
        o.append(box(w, t, h, m, 0.002, (0, sy * (d / 2 - t / 2), h / 2)))
    for sx in (-1, 1):
        o.append(box(t, d, h, m, 0.002, (sx * (w / 2 - t / 2), 0, h / 2)))
    for x in (-w * 0.33, w * 0.33):
        o.append(box(0.018, d + 0.004, h * 0.98, br, 0.001, (x, 0, h / 2)))
        o[-1].scale = (1, 1, 1)
    # qopqoq (yarim silindr)
    n = 24
    pts = [(math.cos(math.pi * i / n) * d / 2, math.sin(math.pi * i / n) * d * 0.3) for i in range(n + 1)]
    inn = [(x * (1 - 2 * t / d), z * (1 - 2 * t / d)) for x, z in pts[::-1]]
    lid = prism(pts + inn, w, m)
    lid.rotation_euler = (0, 0, math.radians(90))
    lo = [lid]
    for sx in (-1, 1):
        lo.append(T(prism(pts, t, m), (sx * (w / 2 - t / 2), 0, 0), (0, 0, 90)))
    for x in (-w * 0.33, w * 0.33):
        lo.append(tube([(x, a * 1.012, b * 1.02) for a, b in pts], 0.0016, br, res=2, smooth_pts=False))
        lo.append(T(prism([(a * 1.01, b * 1.02) for a, b in pts] + [(a * 0.985, b * 0.97) for a, b in pts[::-1]], 0.018, br), (x, 0, 0), (0, 0, 90)))
    e = group("lid", lo)
    piv = group("piv", [e], (0, d / 2, h), (-open_, 0, 0))
    e.location = (0, -d / 2, 0)
    o.append(piv)
    o.append(box(0.036, 0.004, 0.045, br, 0.0015, (0, -d / 2 - 0.002, h * 0.72)))
    o.append(T(lathe([(0, 0.004), (0.004, 0.003), (0.005, 0)], plain("#120b06", 0.6), 16), (0, -d / 2 - 0.004, h * 0.72), (90, 0, 0)))
    if fill:
        c = coins(1)
        cc = c.children[0]
        rn = random.Random(9)
        for i in range(260):
            x, y = rn.uniform(-w * 0.42, w * 0.42), rn.uniform(-d * 0.38, d * 0.38)
            z = h * 0.72 + 0.03 * (1 - (x / (w * 0.45)) ** 2 - (y / (d * 0.42)) ** 2) + rn.uniform(-0.004, 0.004)
            k = dup(cc, (x, y, z), (rn.gauss(0, 24), rn.gauss(0, 24), rn.uniform(0, 360)), 1.15)
            k.parent = None
            o.append(k)
        for q in list(cc.children):
            bpy.data.objects.remove(q)
        bpy.data.objects.remove(cc)
        bpy.data.objects.remove(c)
        o.append(box(w - 2.2 * t, d - 2.2 * t, h * 0.66, plain("#5e3c10", 0.6), 0, (0, 0, h * 0.36)))
    if lit:
        o.append(area((0, 0, h * 0.86), (0, 0.02, 1), w * 0.5, 3.2, "#ffd27a", lit, d * 0.5))
        o.append(point((0, 0, h + 0.05), 1.2, "#ffd27a", 0.04, lit))
    return group("chest", o)


def scales(tilt=0.0, s=1.0, pans=(None, None), m=None, H=0.42, arm=0.19):
    """Mizon — mis tarozi. tilt>0 — o'ng palla og'ir"""
    m = m or metal("#bf8c3c", 0.25, 0.1, 0.4)
    o = [lathe(spline([(0, 0), (0.075, 0), (0.078, 0.007), (0.05, 0.016), (0.02, 0.026), (0.009, 0.045), (0.0075, 0.12), (0.012, 0.135), (0.0075, 0.15), (0.006, H - 0.07), (0.011, H - 0.05), (0.007, H - 0.03), (0.0065, H)], 6), m, 64)]
    o.append(T(lathe(spline([(0, -0.012), (0.012, 0), (0.006, 0.014), (0.0, 0.03)], 6), m, 32), (0, 0, H + 0.01)))
    a = math.radians(tilt)
    beam = []
    pts = []
    for i in range(21):
        u = i / 10 - 1
        pts.append((u * arm, 0, 0.012 * (1 - u * u) + 0.004 * math.cos(u * 9)))
    beam.append(tube(pts, 0.004, m, radii=[0.6, 1.0, 1.5, 1.0, 0.6], res=5))
    b = group("beam", beam, (0, 0, H), (0, tilt, 0))
    o.append(b)
    for sx, content in zip((-1, 1), pans):
        ex = V((sx * arm * math.cos(a), 0, H - sx * arm * math.sin(a)))
        pz = ex.z - 0.2
        r = 0.062
        pan = lathe(shell(spline([(0, 0), (r * 0.5, 0.003), (r * 0.85, 0.009), (r, 0.018)], 6), 0.0016), m, 64, loc=(ex.x, 0, pz))
        o.append(pan)
        for q in range(3):
            an = q * 2.0944 + 0.5
            e = V((ex.x + math.cos(an) * r * 0.97, math.sin(an) * r * 0.97, pz + 0.018))
            n = 26
            for k in range(n):
                p = ex.lerp(e, (k + 0.5) / n)
                lk = tube([(0.0026 * math.cos(z), 0, 0.0044 * math.sin(z)) for z in np.linspace(0, 6.283, 10, endpoint=False)], 0.00065, m, res=1, cyclic=True, smooth_pts=False)
                lk.location = p
                lk.rotation_euler = (e - ex).to_track_quat("Z", "Y").to_euler()
                lk.rotation_euler.rotate_axis("Z", math.radians(90 * (k % 2)))
                o.append(lk)
        if content:
            content.location = (ex.x, 0, pz + 0.004)
            o.append(content)
    return group("scales", o, s=s)


def hourglass(h=0.17, fill=0.55, m=None):
    m = m or wood("#4a2612", "#8a5429", 2.0, "Z", 0.35, 0.15)
    R0, H = 0.036, h - 0.026
    p = spline([(0.031, 0.0), (0.035, H * 0.12), (0.033, H * 0.3), (0.013, H * 0.45), (0.0036, H * 0.5), (0.013, H * 0.55), (0.033, H * 0.7), (0.035, H * 0.88), (0.031, H)], 10)
    g = lathe(shell(p, 0.0014), glass("#ffffff"), 96, loc=(0, 0, 0.013))
    sm = sand("#c98f4e", "#e8bf85", 0.0, 40)
    o = [g]
    # pastki uyum va yuqori qoldiq
    lo = [(r - 0.0007, z) for r, z in p if z < H * 0.2]  # qum shishaga tegib turadi (orada qora halqa bo'lmasin)
    o.append(lathe([(0, 0.0012)] + [(r, max(z, 0.0012)) for r, z in lo] + [(0.02, H * 0.27), (0.0, H * 0.36)], sm, 64, loc=(0, 0, 0.013)))
    up = [(max(0.0004, r - 0.0007), z) for r, z in p if H * 0.51 < z < H * (0.52 + 0.2 * fill)]
    o.append(lathe([(0, H * 0.505)] + up + [(up[-1][0] * 0.5, up[-1][1] - 0.004), (0, up[-1][1] - 0.012)], sm, 64, loc=(0, 0, 0.013)))
    o.append(tube([(0, 0, 0.013 + H * 0.34), (0, 0, 0.013 + H * 0.52)], 0.0007, sm, res=2, smooth_pts=False))
    for z in (0, h - 0.013):
        o.append(lathe(spline([(0, 0), (0.046, 0), (0.049, 0.004), (0.046, 0.009), (0.049, 0.013)], 4) + [(0, 0.013)], m, 64, loc=(0, 0, z)))
    for i in range(4):
        a = i * math.pi / 2 + 0.4
        o.append(T(lathe(spline([(0.0034, 0), (0.0052, h * 0.2), (0.003, h * 0.35), (0.0058, h * 0.5), (0.003, h * 0.65), (0.0052, h * 0.8), (0.0034, h - 0.013)], 6), m, 20), (math.cos(a) * 0.041, math.sin(a) * 0.041, 0.006)))
    return group("hourglass", o)


def basket(r=0.1, h=0.07, m=None, rows=11):
    """Xurmo bargidan to'qilgan savat"""
    m = m or plain("#b98f55", 0.85, bump=0.6, bs=120)
    o = []
    n = 64
    for k in range(rows):
        t = k / (rows - 1)
        rr = r * (0.8 + 0.2 * t**0.7)
        o.append(T(tube([(math.cos(a) * rr * (1 + 0.012 * math.sin(n / 2 * a + k * math.pi)), math.sin(a) * rr * (1 + 0.012 * math.sin(n / 2 * a + k * math.pi)), 0) for a in np.linspace(0, 6.283, n * 4, endpoint=False)], h / rows * 0.56, m, cyclic=True, smooth_pts=False, res=2), (0, 0, h * (t * 0.95 + 0.04))))
    o.append(lathe([(0, 0.001), (r * 0.8, 0.001)], m, 48))
    o.append(T(tube([(math.cos(a) * r * 1.01, math.sin(a) * r * 1.01, 0) for a in np.linspace(0, 6.283, 80, endpoint=False)], h / rows * 0.95, m, cyclic=True, smooth_pts=False), (0, 0, h)))
    return group("basket", o)


def pot(r=0.13, h=0.15, m=None, fill="soup", lid=False):
    """Qozon"""
    m = m or metal("#7a5638", 0.42, 0.2, 0.7, "#1d130c")
    p = spline([(0, 0), (r * 0.5, 0.004), (r * 0.9, h * 0.28), (r, h * 0.55), (r * 0.9, h * 0.86), (r * 0.94, h)], 8)
    o = [lathe(shell(p, 0.005), m, 96)]
    for sx in (-1, 1):
        o.append(tube([(sx * r * 0.93, -0.03, h * 0.8), (sx * r * 1.18, -0.022, h * 0.86), (sx * r * 1.18, 0.022, h * 0.86), (sx * r * 0.93, 0.03, h * 0.8)], 0.006, m, res=4))
    if fill:
        o.append(liquid(r * 0.93, h * 0.68, fill))
        if fill == "soup":
            rn = random.Random(5)
            for i in range(12):
                q, a = rn.random() ** 0.5 * r * 0.72, rn.uniform(0, 6.28)
                o.append(rock_like(rn.uniform(0.012, 0.02), rn.choice(["#8a4a24", "#c9772c", "#d9b36b"]), (math.cos(a) * q, math.sin(a) * q, h * 0.68), i))
    if lid:
        o.append(lathe(spline([(0, h * 1.28), (0.012, h * 1.27), (0.014, h * 1.2), (0.01, h * 1.16), (r * 0.5, h * 1.11), (r * 0.98, h * 1.01), (r * 1.0, h * 0.99)], 6), m, 96))
    return group("pot", o)


def rock_like(r, c, loc, seed=0, m=None, z=0.7):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=r)
    for v in bm.verts:
        q = v.co / r
        v.co *= 1 + 0.3 * mnoise.noise(q * 1.2 + V((seed * 5.1, 0, 0))) + 0.08 * mnoise.noise(q * 4)
        v.co.z *= z
    me = bpy.data.meshes.new("rk")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m or plain(c, 0.35, bump=0.4, bs=200, coat=0.25))
    return T(link(bpy.data.objects.new("rk", me)), loc)


def waterskin(m=None, L=0.42):
    """Mesh — suv saqlanadigan teri idish"""
    m = m or plain("#5a3820", 0.6, bump=0.9, bs=22, coat=0.12)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=80, v_segments=60, radius=1)
    for v in bm.verts:
        p = v.co
        t = (p.x + 1) / 2
        w = 0.13 * (0.35 + 0.85 * math.sin(math.pi * min(1, t * 1.05)) ** 0.7)
        n = mnoise.noise(p * 2.2) * 0.1 + mnoise.noise(p * 6) * 0.035
        v.co = V((p.x * L / 2, p.y * w * (1 + n) * 1.25, max(-0.055, p.z * w * (1 + n)) * 0.85))
    me = bpy.data.meshes.new("skin")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m)
    b = link(bpy.data.objects.new("skin", me))
    nk = T(lathe(spline([(0.05, 0), (0.026, 0.04), (0.02, 0.06), (0.026, 0.08), (0.034, 0.1)], 6), m, 32, wob=0.08), (L / 2 - 0.03, 0, 0.0), (0, 78, 0))
    solid(nk, 0.003)
    rp = plain("#c2a56f", 0.95, bump=0.8, bs=90)
    o = [b, nk]
    for k in range(4):
        o.append(T(tube([(0.0215 * math.cos(a), 0.0215 * math.sin(a), 0) for a in np.linspace(0, 6.283, 24, endpoint=False)], 0.0028, rp, cyclic=True, smooth_pts=False), (L / 2 + 0.025 + k * 0.0052, 0, 0.0125 + k * 0.001), (0, 78, 0)))
    o.append(tube([(L / 2 + 0.03, 0.02, 0.012), (L / 2 + 0.02, 0.09, -0.03), (L / 2 - 0.08, 0.17, -0.052)], 0.0028, rp))
    return group("waterskin", o, (0, 0, 0.055))


def pillow(w=0.42, d=0.28, h=0.1, m=None, seed=1):
    m = m or fabric("#efe6d4")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=40, use_grid_fill=True)
    uvl = bm.loops.layers.uv.new("UV")
    for v in bm.verts:
        x, y, z = v.co
        e = (1 - abs(x) ** 5) * (1 - abs(y) ** 5)
        n = mnoise.noise(V((x * 2, y * 2, seed))) * 0.18 + mnoise.noise(V((x * 6, y * 6, seed * 3))) * 0.05
        cr = 0.06 * math.sin(math.atan2(y, x) * 14 + seed) * (max(abs(x), abs(y)) ** 6)
        zz = (1 if z > 0 else -1) * min(1, abs(z)) * max(0.02, e) ** 0.45 * (1 + n + cr)
        v.co = V((x * w / 2 * (1 - 0.06 * (1 - abs(y)) * abs(x) ** 3), y * d / 2 * (1 - 0.08 * (1 - abs(x)) * abs(y) ** 3), zz * h / 2 + h / 2 * 0.86))
    for f in bm.faces:
        for l in f.loops:
            l[uvl].uv = (l.vert.co.x / w + 0.5, l.vert.co.y / w + 0.5)
        f.smooth = True
    me = bpy.data.meshes.new("pillow")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    return link(bpy.data.objects.new("pillow", me))


def shield(r=0.34, m=None):
    """Teri qalqon, mis kindikli"""
    m = m or plain("#6b3f22", 0.5, bump=0.7, bs=16, coat=0.2)
    br = metal("#b98a3f", 0.3, 0.14, 0.5)
    o = [lathe(spline([(0, 0.075), (r * 0.4, 0.066), (r * 0.8, 0.032), (r, 0)], 10), m, 128)]
    solid(o[0], 0.01)
    o.append(lathe(spline([(0, 0.13), (0.02, 0.125), (0.05, 0.1), (0.075, 0.074), (0.088, 0.07)], 6), br, 64))
    o.append(tube([(math.cos(a) * r, math.sin(a) * r, 0) for a in np.linspace(0, 6.283, 90, endpoint=False)], 0.0095, br, cyclic=True, smooth_pts=False))
    for k in range(8):
        a = k * math.pi / 4
        o.append(T(lathe(spline([(0, 0.02), (0.012, 0.014), (0.017, 0)], 5), br, 24), (math.cos(a) * r * 0.62, math.sin(a) * r * 0.62, 0.046), (math.sin(a) * -8, math.cos(a) * 8, 0)))
        o.append(tube([(math.cos(a) * r * 0.27, math.sin(a) * r * 0.27, 0.074), (math.cos(a) * r * 0.62, math.sin(a) * r * 0.62, 0.052), (math.cos(a) * r * 0.97, math.sin(a) * r * 0.97, 0.008)], 0.003, br, res=3))
    return group("shield", o)


def scroll(w=0.2, h=0.3, tex=None, m=None, curl=0.022):
    """Ochilgan o'ram (pergament)"""
    pm = image_mat(tex, 0.85, 0.15, 0.05) if tex else plain("#e8d6ae", 0.85, bump=0.35, bs=30)
    pts = []
    for i in range(24):
        a = math.pi * 2.6 * (1 - i / 24)
        rr = curl * (0.55 + 0.45 * i / 24)
        pts.append((-h / 2 - math.sin(a) * rr * 1.0, curl - math.cos(a) * rr))
    pts.append((-h / 2, 0.0))
    for i in range(1, 16):
        u = i / 16
        pts.append((-h / 2 + h * u, 0.002 + 0.004 * math.sin(math.pi * u)))
    m2 = [(-y, z) for y, z in pts[:24]][::-1]
    pts += [(h / 2, 0.0)] + m2
    n = len(pts)
    vs, uv = [], []
    d = [0]
    for a, b in zip(pts, pts[1:]):
        d.append(d[-1] + math.hypot(a[0] - b[0], a[1] - b[1]))
    for j in range(9):
        x = (j / 8 - 0.5) * w
        for i, (y, z) in enumerate(pts):
            vs.append((x, y, z))
            uv.append((j / 8, (y / h + 0.5)))
    fs = [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(8) for i in range(n - 1)]
    o = mesh("scroll", vs, fs, pm, uvs=uv)
    solid(o, 0.0008)
    wd = wood("#4a2612", "#8a5429", 2.0, "X", 0.4, 0.2)
    ob = [o]
    for sy in (-1, 1):
        ob.append(T(tube([(-w / 2 - 0.022, 0, 0), (w / 2 + 0.022, 0, 0)], 0.0065, wd, smooth_pts=False), (0, sy * h / 2, curl)))
        for sx in (-1, 1):
            ob.append(T(lathe(spline([(0, -0.002), (0.0095, 0.002), (0.0095, 0.008), (0.004, 0.012), (0.007, 0.018), (0, 0.024)], 5), wd, 24), (sx * (w / 2 + 0.018), sy * h / 2, curl), (0, 90 * sx, 0)))
    return group("scroll", ob)


# ── arabcha xattotlik (hajmli) ───────────────────────────────────
_CAL = {}


def calligraphy(text, size=0.1, depth=0.01, m=None, font="amiri", line=1, bev=0.0, width=None):
    """Matnni HarfBuzz bilan shakllantirib, 3D harflarga aylantirish (markazi 0,0; XY tekisligida)"""
    import uharfbuzz as hb
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    fp = f"{TEX}/{font}.ttf"
    if fp not in _CAL:
        bl = hb.Blob.from_file_path(fp)
        _CAL[fp] = hb.Font(hb.Face(bl))
    f = _CAL[fp]
    words = text.split("\n") if "\n" in text else [text]
    polys = []
    y0 = 0
    for ln in words:
        buf = hb.Buffer()
        buf.add_str(ln)
        buf.guess_segment_properties()
        hb.shape(f, buf, {"kern": True, "liga": True})
        x = y = 0
        row = []
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            pen = _Pen()
            f.draw_glyph_with_pen(info.codepoint, pen)
            for c in pen.done():
                pts = [((px + x + pos.x_offset), (py + y + pos.y_offset + y0)) for px, py in c]
                if len(pts) > 3:
                    row.append(pts)
            x += pos.x_advance
            y += pos.y_advance
        row = [[(px - x / 2, py) for px, py in c] for c in row]
        polys.append(row)
        y0 -= 1500
    shapes = []
    for row in polys:
        for c in row:
            p = Polygon(c)
            if not p.is_valid:
                p = p.buffer(0)
            a = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(c, c[1:] + c[:1]))
            shapes.append((p, a))
    if not shapes:
        return None
    big = max(shapes, key=lambda q: abs(q[1]))[1]
    sg = 1 if big > 0 else -1
    pos_ = unary_union([p for p, a in shapes if a * sg > 0])
    neg = [p for p, a in shapes if a * sg < 0]
    if neg:
        pos_ = pos_.difference(unary_union(neg))
    pos_ = pos_.simplify(1.2)
    geoms = [pos_] if pos_.geom_type == "Polygon" else list(pos_.geoms)
    minx, miny, maxx, maxy = pos_.bounds
    k = size / 1000 if width is None else width / (maxx - minx)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    cu = bpy.data.curves.new("cal", "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = depth / 2
    if bev:
        cu.bevel_depth = bev
        cu.bevel_resolution = 2
    for gm in geoms:
        for ring in [gm.exterior] + list(gm.interiors):
            pts = list(ring.coords)[:-1]
            s = cu.splines.new("POLY")
            s.points.add(len(pts) - 1)
            for i, (px, py) in enumerate(pts):
                s.points[i].co = ((px - cx) * k, (py - cy) * k, 0, 1)
            s.use_cyclic_u = True
    o = link(bpy.data.objects.new("cal", cu))
    if m:
        cu.materials.append(m)
    o["w"] = (maxx - minx) * k
    o["h"] = (maxy - miny) * k
    return o


class _Pen:
    def __init__(self):
        self.c, self.cur = [], []

    def moveTo(self, p):
        if self.cur:
            self.c.append(self.cur)
        self.cur = [p]

    def lineTo(self, p):
        self.cur.append(p)

    def qCurveTo(self, *ps):
        p0 = self.cur[-1]
        ps = list(ps)
        on = []
        for i in range(len(ps) - 1):
            c = ps[i]
            e = ps[-1] if i == len(ps) - 2 else ((ps[i][0] + ps[i + 1][0]) / 2, (ps[i][1] + ps[i + 1][1]) / 2)
            for t in (0.2, 0.4, 0.6, 0.8, 1.0):
                on.append(((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * c[0] + t * t * e[0], (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * c[1] + t * t * e[1]))
            p0 = e
        self.cur += on

    def curveTo(self, a, b, c):
        p = self.cur[-1]
        for t in (0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1.0):
            u = 1 - t
            self.cur.append(tuple(u**3 * p[i] + 3 * u * u * t * a[i] + 3 * u * t * t * b[i] + t**3 * c[i] for i in (0, 1)))

    def closePath(self):
        if self.cur:
            self.c.append(self.cur)
        self.cur = []

    endPath = closePath

    def done(self):
        self.closePath()
        return self.c
