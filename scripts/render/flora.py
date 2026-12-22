"""O'simliklar: xurmo, daraxt, buta, gul, nihol, ot-o'lan"""
from core import *


def _blade(vs, fs, uv, p, d, up, L, w, droop, fold=0.35, n=4):
    """Bitta barg: V shaklida buklangan, uchi osilgan"""
    side = d.cross(up).normalized()
    b = len(vs)
    for i in range(n + 1):
        t = i / n
        c = p + d * (L * t) - V((0, 0, 1)) * (droop * L * t * t)
        ww = w * (0.35 + 0.65 * math.sin(math.pi * min(1, 0.15 + t * 0.95)) ** 0.8) * (1 - t**4)
        vs += [c - side * ww + up * (ww * fold), c, c + side * ww + up * (ww * fold)]
        uv += [(0, t), (0.5, t), (1, t)]
    for i in range(n):
        a = b + i * 3
        fs += [(a, a + 1, a + 4, a + 3), (a + 1, a + 2, a + 5, a + 4)]


def frond(L=2.6, pairs=46, dry=0.0, seed=0, bend=1.0):
    r = random.Random(seed)
    vs, fs, uv = [], [], []
    P = []
    for i in range(24):
        t = i / 23
        P.append(V((L * (t - 0.12 * bend * t * t), 0, L * bend * (0.36 * t - 0.62 * t * t) * (1 + dry))))
    for i in range(pairs):
        t = 0.13 + 0.87 * i / (pairs - 1)
        k = t * 23
        j = min(int(k), 22)
        p = P[j].lerp(P[j + 1], k - j)
        tan = (P[j + 1] - P[j]).normalized()
        upv = V((0, 1, 0)).cross(tan) * -1
        ll = L * 0.27 * (math.sin(math.pi * (0.12 + 0.86 * t)) ** 0.55) * r.uniform(0.86, 1.08)
        for s in (-1, 1):
            ang = math.radians(62 - 34 * t + r.uniform(-7, 7))
            lift = r.uniform(0.12, 0.42) * (1 - dry)
            d = (tan * math.cos(ang) + V((0, s, 0)) * math.sin(ang) + upv * lift).normalized()
            _blade(vs, fs, uv, p, d, upv, ll, 0.0145 * L / 2.6 * (1 - 0.35 * t), 0.18 + dry * 0.9 + r.uniform(0, 0.15), n=3)
    o = mesh("frond", vs, fs, leaf("#2c4d1c", "#66803a", 0.42, 0.32) if not dry else leaf("#7d5f36", "#b0905a", 0.75, 0.2), uvs=uv)
    st = tube([tuple(p) for p in P], 0.021 * L / 2.6, plain("#7f8a45" if not dry else "#94744a", 0.8, spec=0.1), radii=[1.5, 1.0, 0.7, 0.4, 0.15], res=2)
    st.parent = o
    o["frond"] = 1
    return o


def palm(h=5.0, n=30, loc=(0, 0, 0), lean=4, s=1.0, dates=True, seed=1, dry=8):
    r = random.Random(seed)
    objs = []
    # tana: barg o'rinlaridan qolgan tangachalar
    bend = V((math.cos(seed * 2.1), math.sin(seed * 2.1), 0)) * h * math.tan(math.radians(lean))
    axis = lambda t: bend * (t * t) + V((0, 0, h * t))
    rad = lambda t: 0.17 * (1.25 - 0.35 * min(1, t * 3) - 0.08 * t) + (0.05 if t > 0.93 else 0)
    vs, fs = [], []
    seg = 18
    M = 60
    for i in range(M + 1):
        t = i / M
        c = axis(t)
        for k in range(seg):
            a = 2 * math.pi * k / seg
            vs.append(c + V((math.cos(a), math.sin(a), 0)) * rad(t) * 0.86)
    for i in range(M):
        for k in range(seg):
            k2 = (k + 1) % seg
            fs.append((i * seg + k, i * seg + k2, (i + 1) * seg + k2, (i + 1) * seg + k))
    bark = plain("#6b5138", 0.95, bump=0.9, bs=26, spec=0.1)
    objs.append(mesh("trunk", vs, fs, bark))
    sv, sf = [], []
    count = int(h * 34)
    for i in range(count):
        t = i / count
        a = i * 2.39996
        c = axis(t)
        rr = rad(t)
        out = V((math.cos(a), math.sin(a), 0))
        si = V((-math.sin(a), math.cos(a), 0))
        w, hh, d = rr * 0.52 * r.uniform(0.8, 1.15), 0.115 * r.uniform(0.8, 1.2), 0.05 * r.uniform(0.7, 1.5)
        b = len(sv)
        p0 = c + out * rr * 0.72
        sv += [p0 - si * w, p0 + si * w, p0 + si * w * 0.6 + V((0, 0, hh)) + out * d, p0 - si * w * 0.6 + V((0, 0, hh)) + out * d,
               p0 - si * w * 0.55 + V((0, 0, hh * 1.05)), p0 + si * w * 0.55 + V((0, 0, hh * 1.05))]
        sf += [(b, b + 1, b + 2, b + 3), (b + 3, b + 2, b + 5, b + 4), (b, b + 3, b + 4), (b + 1, b + 5, b + 2)]
    objs.append(bevel(mesh("scales", sv, sf, plain("#7d6245", 0.95, bump=0.9, bs=30, spec=0.1), smooth=False), 0.006, 1))
    top = axis(1.0)
    fr = [frond(r.uniform(2.3, 2.9), 44, 0, seed * 10 + k, r.uniform(0.8, 1.15)) for k in range(4)]
    dr = [frond(2.2, 34, 0.6, seed * 10 + 9, 1.2)] if dry else []
    ga = 2.39996
    for i in range(n):
        t = i / n
        el = 78 - 98 * t**0.9 + r.uniform(-6, 6)
        o = dup(fr[i % 4], top + V((0, 0, 0.12 * (1 - t))), (r.uniform(-14, 14), -el, math.degrees(i * ga)), r.uniform(0.9, 1.08))
        objs.append(o)
    for i in range(dry):
        objs.append(dup(dr[0], top - V((0, 0, 0.12)), (r.uniform(-20, 20), 48 + r.uniform(-12, 14), i * 360 / dry + r.uniform(-15, 15)), r.uniform(0.75, 1.0)))
    for o in fr + dr:
        for c in list(o.children):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(o)
    if dates:
        dm = plain("#a8641f", 0.35, spec=0.5)
        ds = lathe([(0, -0.02), (0.011, -0.015), (0.014, 0), (0.011, 0.015), (0, 0.02)], dm, 10)
        for i in range(5):
            a = i * 1.3 + seed
            b0 = top + V((math.cos(a) * 0.2, math.sin(a) * 0.2, 0.05))
            b1 = b0 + V((math.cos(a) * 0.42, math.sin(a) * 0.42, -0.12))
            objs.append(tube([b0, b0.lerp(b1, 0.6) + V((0, 0, 0.1)), b1], 0.014, plain("#c98d2f", 0.6)))
            for k in range(130):
                u = V((r.gauss(0, 0.085), r.gauss(0, 0.085), -abs(r.gauss(0, 0.2)) - 0.03))
                objs.append(dup(ds, b1 + u, (r.uniform(-30, 30), r.uniform(-30, 30), 0), r.uniform(0.9, 1.3)))
        bpy.data.objects.remove(ds)
    g = group("palm", objs, loc, (0, 0, seed * 47 % 360), s)
    return g


def tree(h=3.0, loc=(0, 0, 0), s=1.0, seed=1, depth=5, leaves=9, leafm=None, lsize=0.075, bark=None, spread=33, fruit=None, nfruit=0, narrow=0.38, blossom=None):
    """Shoxlanuvchi daraxt"""
    r = random.Random(seed)
    bark = bark or plain("#5c4835", 0.95, bump=0.9, bs=24, spec=0.1)
    leafm = leafm or leaf("#33501f", "#70883e", 0.42, 0.3)
    segs, tips = [], []

    def grow(p, d, L, rad, k):
        pts = [p]
        q = p.copy()
        dd = d.copy()
        for i in range(4):
            dd = (dd + V((r.gauss(0, 0.13), r.gauss(0, 0.13), r.gauss(0.05, 0.08)))).normalized()
            q = q + dd * L / 4
            pts.append(q.copy())
        segs.append((pts, rad, k))
        if k >= 2:
            for q2 in pts[1:]:
                tips.append((q2, dd, k))
        if k < depth:
            m = 3 if k < 2 else r.choice([2, 2, 3])
            a0 = r.uniform(0, 6.28)
            for i in range(m):
                a = a0 + i * 6.283 / m + r.uniform(-0.4, 0.4)
                sp = math.radians(spread * r.uniform(0.7, 1.35))
                ax = dd.orthogonal().normalized()
                ax.rotate(Matrix.Rotation(a, 3, dd))
                nd = (dd * math.cos(sp) + ax * math.sin(sp)).normalized()
                grow(q, nd, L * r.uniform(0.66, 0.84), rad * 0.62, k + 1)

    grow(V((0, 0, -0.05)), V((r.uniform(-0.1, 0.1), r.uniform(-0.1, 0.1), 1)).normalized(), h * 0.3, h * 0.034, 0)
    objs = []
    for pts, rad, k in segs:
        objs.append(tube([tuple(p) for p in pts], rad, bark, radii=[1.0, 0.86, 0.78, 0.7, 0.62], res=3 if k < 3 else 1))
    vs, fs, uv = [], [], []
    for p, d, k in tips:
        for _ in range(int(leaves * (0.5 if k < depth - 1 else 1))):
            dv = V((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0.15, 0.8))).normalized()
            up = dv.orthogonal().normalized()
            up.rotate(Matrix.Rotation(r.uniform(0, 6.28), 3, dv))
            pp = p + V((r.gauss(0, 0.06), r.gauss(0, 0.06), r.gauss(0, 0.05))) * h * 0.33
            _blade(vs, fs, uv, pp, dv, up, lsize * r.uniform(0.7, 1.25), lsize * narrow * 0.5, 0.2, 0.25, 2)
    if vs:
        objs.append(mesh("leaves", vs, fs, leafm, uvs=uv))
    if blossom:
        vs, fs, uv = [], [], []
        for p, d, k in r.sample(tips, min(len(tips), blossom[1] if len(blossom) < 6 else 260)):
            for _ in range(3):
                c = p + V((r.gauss(0, 0.05), r.gauss(0, 0.05), r.gauss(0, 0.05))) * h * 0.4
                nrm = V((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0.5, 0.7))).normalized()
                a0 = nrm.orthogonal().normalized()
                for i in range(5):
                    dv = a0.copy()
                    dv.rotate(Matrix.Rotation(i * 1.2566, 3, nrm))
                    _blade(vs, fs, uv, c, (dv + nrm * 0.35).normalized(), nrm, 0.02 * blossom[2], 0.009 * blossom[2], -0.2, 0.2, 2)
        objs.append(mesh("blossom", vs, fs, plain(blossom[0], 0.6, sss=0.2), uvs=uv))
    if fruit:
        f = fruit() if not isinstance(fruit, bpy.types.Material) else lathe([(0.0005, -0.036 * h / 3)] + [(0.036 * h / 3 * math.sin(math.pi * i / 12), -0.034 * h / 3 * math.cos(math.pi * i / 12)) for i in range(1, 12)] + [(0.0005, 0.032 * h / 3)], fruit, 20)
        for p, d, k in r.sample([t for t in tips if t[2] >= depth - 1], min(nfruit, len(tips))):
            objs.append(dup(f, p + V((0, 0, -0.04 * h)), (r.uniform(-15, 15), r.uniform(-15, 15), r.uniform(0, 360)), r.uniform(0.8, 1.1)))
        for c in list(f.children):
            bpy.data.objects.remove(c)
        bpy.data.objects.remove(f)
    return group("tree", objs, loc, (0, 0, seed * 71 % 360), s)


def grass(area_fn, n=4000, h=0.09, mat_=None, seed=3, w=0.0022, zfn=None, bend=0.6):
    """area_fn(r)->(x,y); zfn(x,y)->z"""
    r = random.Random(seed)
    vs, fs, uv = [], [], []
    for _ in range(n):
        x, y = area_fn(r)
        z = zfn(x, y) if zfn else 0
        a = r.uniform(0, 6.28)
        d = V((math.cos(a) * bend * r.random(), math.sin(a) * bend * r.random(), 1)).normalized()
        _blade(vs, fs, uv, V((x, y, z)), d, V((math.sin(a), -math.cos(a), 0)), h * r.uniform(0.45, 1.25), w * r.uniform(0.7, 1.4), r.uniform(-0.1, 0.5), 0.3, 3)
    return mesh("grass", vs, fs, mat_ or leaf("#3f6424", "#8aa046", 0.5, 0.4), uvs=uv)


def petal_flower(c="#f3f0ff", center="#d8a628", n=6, L=0.03, w=0.012, layers=1, cup=0.5, stem=0.12, tip=None, leaves=True, seed=1):
    r = random.Random(seed)
    objs = []
    pm = N("petal" + c)
    g = pm.t.nodes.new("ShaderNodeSeparateXYZ")
    pm.t.links.new(pm.co.outputs["UV"], g.inputs[0])
    col = pm.mix(pm.ramp(g.outputs[1], [(0.05, 0.0), (0.9, 1.0)]), c, tip or c)
    b = pm.bsdf(col, 0.55, sss=0.25, ssss=0.01, spec=0.3)
    tr = pm.n("BsdfTranslucent", {"Color": col})
    pm.done(pm.n("MixShader", {0: 0.3, 1: b.outputs[0], 2: tr.outputs[0]}))
    for l in range(layers):
        k = 1 - l * 0.2
        for i in range(n):
            a = 2 * math.pi * (i + l * 0.5) / n
            vs, uv = [], []
            for iy in range(9):
                t = iy / 8
                ww = w * k * math.sin(math.pi * (0.08 + 0.88 * t)) ** 0.7
                for ix in range(7):
                    u = ix / 6 * 2 - 1
                    rr = L * k * t
                    el = cup * (0.25 + 0.9 * t) * (1 + l * 0.6)
                    x, z = rr * math.cos(el * 0.9), rr * math.sin(el) * 0.75 + abs(u) ** 2 * w * 0.35 * k + math.sin(u * 5 + t * 6 + i) * w * 0.05
                    vs.append((x, u * ww, z))
                    uv.append((ix / 6, t))
            fs = [(y * 7 + x, y * 7 + x + 1, y * 7 + x + 8, y * 7 + x + 7) for y in range(8) for x in range(6)]
            o = mesh("petal", vs, fs, pm.m, uvs=uv)
            solid(o, 0.0004)
            subsurf(o, 1)
            T(o, (0, 0, l * 0.001), (r.uniform(-4, 4), r.uniform(-5, 5), math.degrees(a)))
            objs.append(o)
    cm = plain(center, 0.7)
    for i in range(34):
        a, rr = i * 2.4, 0.0011 * math.sqrt(i) * L / 0.03
        objs.append(T(lathe([(0, 0), (0.0009, 0.0006), (0.0011, 0.004), (0, 0.0052)], cm, 8), (math.cos(a) * rr, math.sin(a) * rr, 0.001), (math.sin(a) * -18 * rr / 0.005, math.cos(a) * 18 * rr / 0.005, 0), L / 0.03))
    if stem:
        gm = plain("#5d7d3a", 0.55)
        objs.append(tube([(0, 0, 0), (0.004, 0.002, -stem * 0.5), (0, 0, -stem)], 0.0013 * L / 0.03, gm))
        if leaves:
            vs, fs, uv = [], [], []
            for i in range(5):
                a = i * 2.4
                _blade(vs, fs, uv, V((0.002, 0, -stem * (0.25 + 0.15 * i))), V((math.cos(a), math.sin(a), 0.5)).normalized(), V((0, 0, 1)), stem * 0.35, stem * 0.03, 0.4, n=4)
            objs.append(mesh("fl", vs, fs, leaf(), uvs=uv))
    return group("flower", objs)


def bush(r0=0.35, loc=(0, 0, 0), seed=2, leafm=None, n=1700, ls=0.05, zs=0.75):
    r = random.Random(seed)
    vs, fs, uv = [], [], []
    for _ in range(n):
        d = V((r.gauss(0, 1), r.gauss(0, 1), abs(r.gauss(0, 1)))).normalized()
        p = d * r0 * r.uniform(0.6, 1.05)
        p.z *= zs
        dv = (d + V((r.gauss(0, 0.6), r.gauss(0, 0.6), r.gauss(0.2, 0.5)))).normalized()
        _blade(vs, fs, uv, p, dv, dv.orthogonal().normalized(), ls * r.uniform(0.6, 1.3), ls * 0.2, 0.2, n=2)
    o = [mesh("bush", vs, fs, leafm or leaf("#4c6330", "#93a35e", 0.6, 0.3), uvs=uv)]
    bk = plain("#6e5840", 0.9)
    for i in range(16):
        a = r.uniform(0, 6.28)
        q = V((math.cos(a) * r0 * 0.7, math.sin(a) * r0 * 0.7, r0 * zs * r.uniform(0.5, 0.95)))
        o.append(tube([(0, 0, 0), tuple(q * 0.5 + V((0, 0, 0.03))), tuple(q)], 0.006 * r0 / 0.35, bk, radii=[1, 0.6, 0.3], res=1))
    return group("bush", o, loc)
