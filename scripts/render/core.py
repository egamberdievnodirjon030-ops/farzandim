"""Ihyo — sahna renderi asoslari (Blender Cycles): sozlash, materiallar, geometriya yordamchilari."""
import bpy, bmesh, math, random, os
import numpy as np
from mathutils import Vector, Matrix, Euler, noise as mnoise

V = Vector
R = random.Random(7)


def reset(seed=7):
    global MATS
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS = {}
    R.seed(seed)
    w = bpy.data.worlds.new("W")
    bpy.context.scene.world = w
    w.use_nodes = True
    return bpy.context.scene


MATS = {}


def srgb(h):
    """#rrggbb -> chiziqli RGBA"""
    h = h.lstrip("#")
    c = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1.0,)


def link(o, coll=None):
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def mesh(name, verts, faces, mat=None, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    if uvs is not None:
        l = me.uv_layers.new(name="UV")
        for p in me.polygons:
            for li in p.loop_indices:
                l.data[li].uv = uvs[me.loops[li].vertex_index]
    me.validate()
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    o = bpy.data.objects.new(name, me)
    if mat:
        me.materials.append(mat)
    return link(o)


def T(o, loc=None, rot=None, s=None):
    if loc is not None:
        o.location = loc
    if rot is not None:
        o.rotation_euler = [math.radians(a) for a in rot]
    if s is not None:
        o.scale = (s, s, s) if isinstance(s, (int, float)) else s
    return o


def dup(o, loc=None, rot=None, s=None):
    n = o.copy()
    link(n)
    for c in o.children:
        k = c.copy()
        link(k)
        k.parent = n
        k.matrix_parent_inverse = c.matrix_parent_inverse.copy()
        for cc in c.children:
            q = cc.copy()
            link(q)
            q.parent = k
            q.matrix_parent_inverse = cc.matrix_parent_inverse.copy()
    return T(n, loc, rot, s)


def group(name, objs, loc=(0, 0, 0), rot=None, s=None):
    e = bpy.data.objects.new(name, None)
    link(e)
    for o in objs:
        if o is not None and o.parent is None:
            o.parent = e
    return T(e, loc, rot, s)


def join(objs):
    """Bir nechta to'rni bitta obyektga birlashtirish (transform va materiallar saqlanadi)"""
    mats, vs, fs, mi = [], [], [], []
    for o in objs:
        M = o.matrix_basis
        b = len(vs)
        ms = [m for m in o.data.materials]
        ids = []
        for m in ms:
            if m not in mats:
                mats.append(m)
            ids.append(mats.index(m))
        me = o.data if o.type == "MESH" else bpy.data.meshes.new_from_object(o)
        vs += [tuple(M @ v.co) for v in me.vertices]
        for p in me.polygons:
            fs.append([b + i for i in p.vertices])
            mi.append(ids[p.material_index] if ids else 0)
        bpy.data.objects.remove(o)
    d = bpy.data.meshes.new("join")
    d.from_pydata(vs, [], fs)
    for m in mats:
        d.materials.append(m)
    for p, k in zip(d.polygons, mi):
        p.material_index = k
        p.use_smooth = True
    n = bpy.data.objects.new("join", d)
    link(n)
    return n


def bevel(o, w=0.01, seg=3):
    m = o.modifiers.new("B", "BEVEL")
    m.width = w
    m.segments = seg
    m.limit_method = "ANGLE"
    return o


def subsurf(o, n=2):
    m = o.modifiers.new("S", "SUBSURF")
    m.levels = m.render_levels = n
    return o


def solid(o, t, off=-1):
    m = o.modifiers.new("So", "SOLIDIFY")
    m.thickness = t
    m.offset = off
    return o


def box(sx, sy, sz, mat=None, bev=0.01, loc=(0, 0, 0), rot=None, name="box", seg=3):
    x, y, z = sx / 2, sy / 2, sz / 2
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh(name, v, f, mat, smooth=bev > 0)
    if bev:
        bevel(o, bev, seg)
    return T(o, loc, rot)


def lathe(profile, mat=None, seg=96, name="lathe", loc=(0, 0, 0), rot=None, wob=0.0, smooth=True, ss=0):
    """Profil (r,z) ni aylantirish; wob — qo'lda yasalgandek mayda notekislik."""
    vs, fs, uv = [], [], []
    n = len(profile)
    ph = R.random() * 9
    for i in range(seg):
        a = 2 * math.pi * i / seg
        for j, (r, z) in enumerate(profile):
            k = 1 + wob * (math.sin(2 * a + ph + z * 9) * 0.6 + math.sin(3 * a + ph * 2 + z * 23) * 0.4)
            vs.append((r * k * math.cos(a), r * k * math.sin(a), z))
            uv.append((i / seg, j / max(1, n - 1)))
    for i in range(seg):
        i2 = (i + 1) % seg
        for j in range(n - 1):
            fs.append((i * n + j, i2 * n + j, i2 * n + j + 1, i * n + j + 1))
    o = mesh(name, vs, fs, mat, smooth, uv)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    if smooth:
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    if ss:
        subsurf(o, ss)
    return T(o, loc, rot)


def spline(pts, n=12):
    """Katmull-Rom: nuqtalar orqali silliq profil"""
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = (np.array(P[k], float) for k in (i - 1, i, i + 1, i + 2))
        for s in range(n):
            t = s / n
            out.append(tuple(0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t**3)))
    out.append(tuple(np.array(P[-2], float)))
    return out


def tube(pts, r=0.01, mat=None, name="tube", res=4, radii=None, cyclic=False, smooth_pts=True):
    c = bpy.data.curves.new(name, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = r
    c.bevel_resolution = res
    c.use_fill_caps = True
    P = spline(pts, 8) if smooth_pts and len(pts) > 2 and not cyclic else pts
    s = c.splines.new("POLY")
    s.points.add(len(P) - 1)
    for i, p in enumerate(P):
        s.points[i].co = (*p, 1)
        if radii:
            t = i / max(1, len(P) - 1) * (len(radii) - 1)
            k = int(min(t, len(radii) - 2)) if len(radii) > 1 else 0
            f = t - k
            s.points[i].radius = radii[k] * (1 - f) + radii[min(k + 1, len(radii) - 1)] * f
    s.use_cyclic_u = cyclic
    s.use_smooth = True
    o = bpy.data.objects.new(name, c)
    if mat:
        c.materials.append(mat)
    return link(o)


def grid(sx, sy, nx, ny, fn, mat=None, name="grid", smooth=True):
    """Balandlik maydoni: fn(X,Y)->Z (numpy)"""
    X, Y = np.meshgrid(np.linspace(-sx / 2, sx / 2, nx), np.linspace(-sy / 2, sy / 2, ny))
    Z = fn(X, Y)
    v = np.stack([X, Y, Z], -1).reshape(-1, 3)
    i = np.arange((nx - 1) * (ny - 1))
    r, c = i // (nx - 1), i % (nx - 1)
    a = r * nx + c
    f = np.stack([a, a + 1, a + nx + 1, a + nx], -1)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel().astype(np.float32))
    me.loops.add(len(f) * 4)
    me.loops.foreach_set("vertex_index", f.ravel().astype(np.int32))
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.arange(0, len(f) * 4, 4, dtype=np.int32))
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    uvl = me.uv_layers.new(name="UV")
    uv = np.stack([(X / sx + 0.5).ravel(), (Y / sy + 0.5).ravel()], -1)[f.ravel()]
    uvl.data.foreach_set("uv", uv.ravel().astype(np.float32))
    me.update()
    me.validate()
    o = bpy.data.objects.new(name, me)
    if mat:
        me.materials.append(mat)
    return link(o)


# ── shovqin (numpy) ─────────────────────────────────────────────
def _hash(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 974634777) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    ux, uy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    a, b, c, d = _hash(ix, iy, seed), _hash(ix + 1, iy, seed), _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a * (1 - ux) + b * ux) * (1 - uy) + (c * (1 - ux) + d * ux) * uy


def fbm(x, y, oct=5, seed=0, gain=0.5, lac=2.03, ridged=False):
    s, a, t = 0, 1.0, 0
    for o in range(oct):
        n = vnoise(x, y, seed + o * 17)
        if ridged:
            n = 1 - np.abs(2 * n - 1)
            n = n * n
        s = s + a * n
        t += a
        a *= gain
        x, y = (x * 0.8 - y * 0.6) * lac + 3.1, (x * 0.6 + y * 0.8) * lac + 1.7
    return s / t


# ── material tizimi ─────────────────────────────────────────────
class N:
    """Tugunlar bilan qisqa ishlash"""

    def __init__(self, name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        self.m, self.t = m, m.node_tree
        self.t.nodes.clear()
        self.out = self.t.nodes.new("ShaderNodeOutputMaterial")
        self.co = self.t.nodes.new("ShaderNodeTexCoord")

    def n(self, typ, inp=None, **props):
        x = self.t.nodes.new("ShaderNode" + typ)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (inp or {}).items():
            s = x.inputs[k]
            if hasattr(v, "links"):
                self.t.links.new(v, s)
            else:
                s.default_value = v
        return x

    def obj(self, sc=(1, 1, 1), rot=(0, 0, 0)):
        return self.n("Mapping", {"Vector": self.co.outputs["Object"], "Scale": sc, "Rotation": rot}).outputs[0]

    def uv(self, sc=(1, 1, 1)):
        return self.n("Mapping", {"Vector": self.co.outputs["UV"], "Scale": sc}).outputs[0]

    def noise(self, vec, scale=5, detail=6, rough=0.55, dist=0.0):
        return self.n("TexNoise", {"Vector": vec, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}).outputs[0]

    def ramp(self, fac, stops, interp="LINEAR"):
        r = self.t.nodes.new("ShaderNodeValToRGB")
        self.t.links.new(fac, r.inputs[0])
        e = r.color_ramp.elements
        r.color_ramp.interpolation = interp
        while len(e) < len(stops):
            e.new(0.5)
        for i, (p, c) in enumerate(stops):
            e[i].position = p
            e[i].color = srgb(c) if isinstance(c, str) else (c, c, c, 1)
        return r.outputs[0]

    def mix(self, f, a, b, blend="MIX"):
        x = self.t.nodes.new("ShaderNodeMix")
        x.data_type = "RGBA"
        x.blend_type = blend
        for s, v in ((x.inputs[0], f), (x.inputs[6], a), (x.inputs[7], b)):
            if hasattr(v, "links"):
                self.t.links.new(v, s)
            else:
                s.default_value = srgb(v) if isinstance(v, str) else v
        return x.outputs[2]

    def math(self, op, a, b=0.0, c=None):
        x = self.t.nodes.new("ShaderNodeMath")
        x.operation = op
        for s, v in zip(x.inputs, (a, b, c if c is not None else 0.0)):
            if hasattr(v, "links"):
                self.t.links.new(v, s)
            else:
                s.default_value = v
        return x.outputs[0]

    def bump(self, h, strength=0.4, dist=0.01, normal=None):
        d = {"Height": h, "Strength": strength, "Distance": dist}
        if normal is not None:
            d["Normal"] = normal
        return self.n("Bump", d).outputs[0]

    def bsdf(self, color, rough=0.6, normal=None, **kw):
        names = {
            "metal": "Metallic", "ior": "IOR", "trans": "Transmission Weight", "sss": "Subsurface Weight", "sssr": "Subsurface Radius",
            "ssss": "Subsurface Scale", "sheen": "Sheen Weight", "sheenr": "Sheen Roughness", "coat": "Coat Weight", "coatr": "Coat Roughness",
            "spec": "Specular IOR Level", "alpha": "Alpha", "emit": "Emission Strength", "emitc": "Emission Color", "aniso": "Anisotropic",
        }
        d = {"Base Color": srgb(color) if isinstance(color, str) else color, "Roughness": rough}
        if normal is not None:
            d["Normal"] = normal
        for k, v in kw.items():
            d[names[k]] = srgb(v) if isinstance(v, str) else v
        return self.n("BsdfPrincipled", d)

    def done(self, sh, disp=None, vol=None):
        self.t.links.new(sh.outputs[0] if hasattr(sh, "outputs") else sh, self.out.inputs[0])
        if vol is not None:
            self.t.links.new(vol.outputs[0], self.out.inputs[1])
        return self.m


def mat(fn):
    """Materialni keshlab yaratish"""

    def w(*a, **k):
        key = fn.__name__ + repr(a) + repr(sorted(k.items()))
        if key not in MATS:
            MATS[key] = fn(*a, **k)
        return MATS[key]

    return w


@mat
def mudplaster(c1="#b98f63", c2="#d9b88c", straw=True, sc=1.0):
    """Loy suvoq: somon tolalari, yoriqlar, namlik dog'lari"""
    n = N("mud")
    v = n.obj((sc, sc, sc))
    big = n.noise(v, 1.3, 5, 0.6)
    mid = n.noise(v, 7, 8, 0.62)
    col = n.mix(n.ramp(big, [(0.3, 0.0), (0.7, 1.0)]), c1, c2)
    col = n.mix(n.math("MULTIPLY", mid, 0.55), col, n.mix(0.5, c1, "#8a6844"))
    fine = n.noise(v, 60, 6, 0.7)
    h = n.math("ADD", n.math("MULTIPLY", mid, 1.0), n.math("MULTIPLY", fine, 0.22))
    crack = n.n("TexVoronoi", {"Vector": n.mix(0.08, v, n.noise(v, 6, 4, 0.5)), "Scale": 2.6}, feature="DISTANCE_TO_EDGE").outputs[0]
    cr = n.ramp(crack, [(0.0, 0.0), (0.0065, 1.0)])
    crm = n.ramp(n.noise(v, 1.1, 2, 0.5), [(0.6, 1.0), (0.7, 0.0)])
    crk = n.math("MAXIMUM", cr, crm)
    h = n.math("ADD", h, n.math("MULTIPLY", crk, 0.2))
    col = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", 1.0, crk), 0.3), col, "#7a5a3a")
    if straw:
        st = n.noise(n.obj((14 * sc, 90 * sc, 90 * sc), (0.4, 0.3, 0.7)), 1.6, 1, 0.3, 1.2)
        sm = n.ramp(st, [(0.69, 0.0), (0.72, 1.0)])
        col = n.mix(n.math("MULTIPLY", sm, 0.55), col, "#e9cf9a")
        h = n.math("ADD", h, n.math("MULTIPLY", sm, 0.18))
    return n.done(n.bsdf(col, 0.94, n.bump(h, 0.75, 0.03), spec=0.15))


@mat
def lime(c="#ece4d6", sc=1.0, bump=0.35):
    """Ohak suvoq — ichki devor"""
    n = N("lime")
    v = n.obj((sc, sc, sc))
    a = n.noise(v, 1.6, 6, 0.6)
    b = n.noise(v, 9, 7, 0.62, 0.6)
    col = n.mix(n.ramp(a, [(0.35, 0.0), (0.75, 0.45)]), c, "#b9a88e")
    col = n.mix(n.ramp(b, [(0.55, 0.0), (0.8, 0.25)]), col, "#fffaf0")
    h = n.math("ADD", n.math("MULTIPLY", a, 1.6), n.math("ADD", n.math("MULTIPLY", b, 0.5), n.math("MULTIPLY", n.noise(v, 70, 5, 0.7), 0.05)))
    return n.done(n.bsdf(col, 0.9, n.bump(h, bump, 0.03), spec=0.2))


@mat
def sand(c1="#c79a63", c2="#e3c08d", ripple=1.0, sc=1.0):
    n = N("sand")
    v = n.obj((sc, sc, sc))
    d = n.noise(v, 0.6, 3, 0.5)
    wav = n.n("TexWave", {"Vector": v, "Scale": 1.9, "Distortion": 5.5, "Detail": 3.0, "Detail Scale": 0.9, "Detail Roughness": 0.45}, bands_direction="Y").outputs[1]
    g = n.noise(v, 240, 3, 0.8)
    col = n.mix(n.ramp(d, [(0.3, 0.0), (0.7, 1.0)]), c1, c2)
    col = n.mix(n.math("MULTIPLY", n.ramp(g, [(0.55, 0.0), (0.75, 1.0)]), 0.35), col, "#7d5a35")
    h = n.math("ADD", n.math("MULTIPLY", wav, 0.5 * ripple), n.math("ADD", n.math("MULTIPLY", g, 0.03), n.math("MULTIPLY", n.noise(v, 9, 5, 0.6), 0.25)))
    return n.done(n.bsdf(col, 0.95, n.bump(h, 0.7, 0.045), spec=0.12, sheen=0.12))


@mat
def wood(c1="#4a2c17", c2="#8a5a31", sc=1.0, axis="X", rough=0.5, bump=0.25):
    n = N("wood")
    s = {"X": (0.7, 9, 9), "Y": (9, 0.7, 9), "Z": (9, 9, 0.7)}[axis]
    v = n.obj(tuple(k * sc for k in s))
    a = n.noise(v, 1.8, 9, 0.62, 0.9)
    f = n.noise(n.obj(tuple(k * sc * 7 for k in s)), 2.5, 5, 0.7)
    col = n.mix(n.ramp(a, [(0.32, 0.0), (0.68, 1.0)]), c1, c2)
    col = n.mix(n.ramp(f, [(0.35, 0.55), (0.55, 0.0)]), col, "#20120a")
    h = n.math("ADD", a, n.math("MULTIPLY", f, 0.6))
    ro = n.n("MapRange", {"Value": f, "To Min": rough + 0.18, "To Max": rough - 0.1}).outputs[0]
    return n.done(n.bsdf(col, ro, n.bump(h, bump, 0.006), spec=0.4))


@mat
def clay(c1="#a85d38", c2="#c98357", rough=0.82, bump=0.3, rings=True):
    n = N("clay")
    v = n.obj()
    a = n.noise(v, 6, 7, 0.65)
    col = n.mix(n.ramp(a, [(0.3, 0.0), (0.72, 1.0)]), c1, c2)
    sp = n.noise(v, 90, 4, 0.7)
    col = n.mix(n.ramp(sp, [(0.62, 0.0), (0.72, 0.4)]), col, "#5e2f1a")
    col = n.mix(n.ramp(n.noise(v, 3, 3, 0.5), [(0.6, 0.0), (0.8, 0.3)]), col, "#ead0b0")
    h = n.math("MULTIPLY", sp, 0.25)
    if rings:
        w = n.n("TexWave", {"Vector": v, "Scale": 14.0, "Distortion": 1.2, "Detail": 2.0}, bands_direction="Z").outputs[1]
        h = n.math("ADD", h, n.math("MULTIPLY", w, 0.35))
    return n.done(n.bsdf(col, rough, n.bump(h, bump, 0.006), spec=0.3))


@mat
def metal(c="#c9964a", rough=0.28, bump=0.12, patina=0.35, dark="#4a3015"):
    n = N("metal")
    v = n.obj()
    a = n.noise(v, 9, 8, 0.65)
    col = n.mix(n.math("MULTIPLY", n.ramp(a, [(0.45, 0.0), (0.8, 1.0)]), patina), c, dark)
    ro = n.n("MapRange", {"Value": n.noise(v, 22, 6, 0.7), "To Min": max(0.04, rough - 0.12), "To Max": rough + 0.22}).outputs[0]
    ham = n.n("TexVoronoi", {"Vector": v, "Scale": 26.0, "Smoothness": 0.8}, feature="SMOOTH_F1").outputs[0]
    return n.done(n.bsdf(col, ro, n.bump(ham, bump, 0.012), metal=1.0))


@mat
def fabric(c="#efe9dc", c2=None, weave=180.0, bump=0.35, sheen=0.4, rough=0.92, thin=False):
    n = N("fabric")
    v = n.uv((weave, weave, 1))
    wx = n.n("TexWave", {"Vector": v, "Scale": 0.32}, bands_direction="X").outputs[1]
    wy = n.n("TexWave", {"Vector": v, "Scale": 0.32}, bands_direction="Y").outputs[1]
    h = n.math("MAXIMUM", wx, wy)
    o = n.obj()
    nn = n.noise(o, 3, 4, 0.5)
    col = n.mix(n.ramp(nn, [(0.35, 0.0), (0.75, 0.5)]), c, c2 or n.mix(0.18, c, "#6b5a43"))
    col = n.mix(n.math("MULTIPLY", n.math("SUBTRACT", 1.0, h), 0.25), col, "#000000")
    b = n.bsdf(col, rough, n.bump(h, bump, 0.0015), sheen=sheen, spec=0.12)
    if thin:
        tr = n.n("BsdfTranslucent", {"Color": srgb(c)})
        b = n.n("MixShader", {0: 0.35, 1: b.outputs[0], 2: tr.outputs[0]})
    return n.done(b)


@mat
def image_cloth(path, bump=0.4, rough=0.95, sheen=0.5, tuft=260.0):
    n = N("rug")
    im = n.t.nodes.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(path)
    n.t.links.new(n.co.outputs["UV"], im.inputs[0])
    tu = n.noise(n.uv((tuft, tuft, 1)), 1.0, 3, 0.7)
    wear = n.noise(n.uv((6, 6, 1)), 1.0, 5, 0.6)
    col = n.mix(n.math("MULTIPLY", tu, 0.55), im.outputs[0], n.mix(0.65, im.outputs[0], "#120a06"))
    col = n.mix(n.ramp(wear, [(0.5, 0.0), (0.85, 0.28)]), col, "#cdbb9a")
    lum = n.n("RGBToBW", {0: im.outputs[0]}).outputs[0]
    h = n.math("ADD", tu, n.math("MULTIPLY", lum, 0.35))
    return n.done(n.bsdf(col, rough, n.bump(h, bump, 0.006), sheen=sheen, sheenr=0.5, spec=0.08))


@mat
def image_mat(path, rough=0.7, bump=0.0, sss=0.0, metal=0.0, coat=0.0):
    n = N("img")
    im = n.t.nodes.new("ShaderNodeTexImage")
    im.image = bpy.data.images.load(path)
    n.t.links.new(n.co.outputs["UV"], im.inputs[0])
    nm = n.bump(n.noise(n.obj(), 60, 5, 0.6), bump, 0.004) if bump else None
    return n.done(n.bsdf(im.outputs[0], rough, nm, sss=sss, ssss=0.01, metal=metal, coat=coat))


@mat
def leaf(c1="#33581f", c2="#6d8c37", rough=0.45, trans=0.4):
    n = N("leaf")
    info = n.t.nodes.new("ShaderNodeObjectInfo")
    a = n.noise(n.obj(), 3, 4, 0.5)
    f = n.math("ADD", n.math("MULTIPLY", a, 0.5), n.math("MULTIPLY", info.outputs["Random"], 0.5))
    col = n.mix(n.ramp(f, [(0.25, 0.0), (0.75, 1.0)]), c1, c2)
    b = n.bsdf(col, max(rough, 0.58), spec=0.16)  # oy nurida barglar oqarib yaltiramasin
    tr = n.n("BsdfTranslucent", {"Color": n.mix(0.5, col, "#a9c23a")})
    return n.done(n.n("MixShader", {0: trans, 1: b.outputs[0], 2: tr.outputs[0]}))


@mat
def plain(c="#888888", rough=0.5, metal=0.0, coat=0.0, sss=0.0, bump=0.0, bs=40.0, spec=0.5, sheen=0.0, ssss=0.02):
    n = N("plain")
    v = n.obj()
    a = n.noise(v, 5, 6, 0.6)
    col = n.mix(n.ramp(a, [(0.3, 0.0), (0.8, 0.35)]), c, "#1a120b") if bump else srgb(c)
    nm = n.bump(n.noise(v, bs, 6, 0.65), bump, 0.006) if bump else None
    return n.done(n.bsdf(col, rough, nm, metal=metal, coat=coat, sss=sss, ssss=ssss, spec=spec, sheen=sheen))


@mat
def stone(c1="#8d8478", c2="#b8ad9c", sc=1.0, rough=0.88):
    n = N("stone")
    v = n.obj((sc, sc, sc))
    a = n.noise(v, 2.2, 9, 0.68)
    b = n.noise(v, 16, 8, 0.7)
    col = n.mix(n.ramp(a, [(0.3, 0.0), (0.7, 1.0)]), c1, c2)
    col = n.mix(n.ramp(b, [(0.5, 0.0), (0.75, 0.5)]), col, "#4f463b")
    h = n.math("ADD", a, n.math("MULTIPLY", b, 0.4))
    return n.done(n.bsdf(col, rough, n.bump(h, 0.8, 0.04), spec=0.25))


@mat
def glass(c="#ffffff", rough=0.0, ior=1.45, dens=0.0):  # soyasi shaffof
    n = N("glass")
    b = n.bsdf(c, rough, trans=1.0, ior=ior)
    lp = n.n("LightPath")
    b = n.n("MixShader", {0: lp.outputs["Is Shadow Ray"], 1: b.outputs[0], 2: n.n("BsdfTransparent", {"Color": n.mix(0.82, "#ffffff", c)}).outputs[0]})
    return n.done(b)


@mat
def water(c="#cfe9e6", wave=0.06, sc=14.0, dens=0.0, rough=0.0):
    n = N("water")
    v = n.obj()
    h = n.math("ADD", n.noise(v, sc, 3, 0.45, 0.6), n.math("MULTIPLY", n.noise(v, sc * 2.7, 2, 0.4), 0.35))
    b = n.bsdf("#ffffff", rough, n.bump(h, wave, 0.05), trans=1.0, ior=1.333)
    lp = n.n("LightPath")
    b = n.n("MixShader", {0: lp.outputs["Is Shadow Ray"], 1: b.outputs[0], 2: n.n("BsdfTransparent", {"Color": n.mix(0.82, "#ffffff", c)}).outputs[0]})
    return n.done(b)


@mat
def clearwater(wave=0.03, sc=30.0):
    """Idishdagi tiniq suv: tubi ko'rinadi, yuzi osmonni aks ettiradi, sal havorang"""
    n = N("water")
    v = n.obj()
    bp = n.bump(n.math("ADD", n.noise(v, sc, 3, 0.45, 0.6), n.math("MULTIPLY", n.noise(v, sc * 2.7, 2, 0.4), 0.35)), wave, 0.05)
    fr = n.n("LayerWeight", {"Blend": 0.3, "Normal": bp}).outputs[0]
    t = n.n("BsdfTransparent", {"Color": srgb("#e2efec")}).outputs[0]
    d = n.n("BsdfDiffuse", {"Color": srgb("#bfe0de"), "Normal": bp}).outputs[0]
    g = n.n("BsdfGlossy", {"Color": srgb("#ffffff"), "Roughness": 0.03, "Normal": bp}).outputs[0]
    body = n.n("MixShader", {0: 0.27, 1: t, 2: d}).outputs[0]
    return n.done(n.n("MixShader", {0: n.math("ADD", n.math("MULTIPLY", fr, 0.5), 0.03), 1: body, 2: g}))


@mat
def wet(c="#dfe6e2", rough=0.02):
    """Yupqa suv: tagini sal to'qartiradi, chetida osmonni aks ettiradi (shisha emas — qora dog' bo'lmaydi)"""
    n = N("wet")
    fr = n.n("LayerWeight", {"Blend": 0.22}).outputs[0]
    g = n.n("BsdfGlossy", {"Color": srgb("#ffffff"), "Roughness": rough}).outputs[0]
    t = n.n("BsdfTransparent", {"Color": srgb(c)}).outputs[0]
    return n.done(n.n("MixShader", {0: n.math("ADD", n.math("MULTIPLY", fr, 0.75), 0.05), 1: t, 2: g}))


@mat
def emit(c="#ffb14a", s=10.0):
    n = N("emit")
    return n.done(n.n("Emission", {"Color": srgb(c), "Strength": s}))


# ── yorug'lik ────────────────────────────────────────────────────
def lgroup(name):
    vl = bpy.context.view_layer
    if name not in [g.name for g in vl.lightgroups]:
        vl.lightgroups.add(name=name)
    return name


def setlg(o, g):
    if g:
        o.lightgroup = lgroup(g)
        for c in o.children:
            setlg(c, g)
    return o


def area(loc, target, size, power, color="#ffffff", g=None, sy=None, spread=180):
    d = bpy.data.lights.new("A", "AREA")
    d.energy = power
    d.color = srgb(color)[:3]
    d.shape = "RECTANGLE" if sy else "SQUARE"
    d.size = size
    if sy:
        d.size_y = sy
    d.spread = math.radians(spread)
    o = link(bpy.data.objects.new("A", d))
    o.location = loc
    o.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    return setlg(o, g)


def point(loc, power, color="#ff9a3c", r=0.02, g=None):
    d = bpy.data.lights.new("P", "POINT")
    d.energy = power
    d.color = srgb(color)[:3]
    d.shadow_soft_size = r
    o = link(bpy.data.objects.new("P", d))
    o.location = loc
    o.visible_camera = False
    return setlg(o, g)


def spot(loc, target, power, color="#ffffff", angle=40, blend=0.6, r=0.05, g=None):
    d = bpy.data.lights.new("S", "SPOT")
    d.energy = power
    d.color = srgb(color)[:3]
    d.spot_size = math.radians(angle)
    d.spot_blend = blend
    d.shadow_soft_size = r
    o = link(bpy.data.objects.new("S", d))
    o.location = loc
    o.rotation_euler = (V(target) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    return setlg(o, g)


def sun(elev, azim, power=4.0, color="#fff1dc", ang=0.6, g=None):
    """azim: 0 = +Y (kamera qaraydigan tomon), 90 = +X (o'ng)"""
    d = bpy.data.lights.new("Sun", "SUN")
    d.energy = power
    d.color = srgb(color)[:3]
    d.angle = math.radians(ang)
    o = link(bpy.data.objects.new("Sun", d))
    e, a = math.radians(elev), math.radians(azim)
    dirv = V((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    o.rotation_euler = dirv.to_track_quat("Z", "Y").to_euler()
    return setlg(o, g)


def world(color="#8fb4d8", strength=1.0, g=None):
    t = bpy.context.scene.world.node_tree
    t.nodes.clear()
    b = t.nodes.new("ShaderNodeBackground")
    b.inputs[0].default_value = srgb(color)
    b.inputs[1].default_value = strength
    o = t.nodes.new("ShaderNodeOutputWorld")
    t.links.new(b.outputs[0], o.inputs[0])
    if g:
        bpy.context.scene.world.lightgroup = lgroup(g)


def gradsky(stops, strength=1.0, light=None, g=None, warm=None):
    """Osmon gradienti: stops=[(balandlik -1..1, rang)]; warm=(azim, rang, kuch) — quyosh tomonidagi shafaq"""
    t = bpy.context.scene.world.node_tree
    t.nodes.clear()
    L = t.links.new
    tc = t.nodes.new("ShaderNodeTexCoord")
    sep = t.nodes.new("ShaderNodeSeparateXYZ")
    L(tc.outputs["Generated"], sep.inputs[0])
    r = t.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.interpolation = "EASE"
    m = t.nodes.new("ShaderNodeMapRange")
    m.inputs["From Min"].default_value = -0.1
    m.inputs["From Max"].default_value = 1.0
    L(sep.outputs[2], m.inputs[0])
    L(m.outputs[0], r.inputs[0])
    e = r.color_ramp.elements
    while len(e) < len(stops):
        e.new(0.5)
    for i, (p, c) in enumerate(stops):
        e[i].position = (p + 0.1) / 1.1
        e[i].color = srgb(c)
    col = r.outputs[0]
    if warm:
        az, wc, k = warm[:3]
        el = warm[3] if len(warm) > 3 else 2
        ex = warm[4] if len(warm) > 4 else 6.0
        a, el = math.radians(az), math.radians(el)
        dp = t.nodes.new("ShaderNodeVectorMath")
        dp.operation = "DOT_PRODUCT"
        L(tc.outputs["Generated"], dp.inputs[0])
        dp.inputs[1].default_value = (math.sin(a) * math.cos(el), math.cos(a) * math.cos(el), math.sin(el))
        pw = t.nodes.new("ShaderNodeMath")
        pw.operation = "POWER"
        cl = t.nodes.new("ShaderNodeMath")
        cl.operation = "MAXIMUM"
        L(dp.outputs["Value"], cl.inputs[0])
        cl.inputs[1].default_value = 0
        L(cl.outputs[0], pw.inputs[0])
        pw.inputs[1].default_value = ex
        mu = t.nodes.new("ShaderNodeMath")
        mu.operation = "MULTIPLY"
        L(pw.outputs[0], mu.inputs[0])
        mu.inputs[1].default_value = k
        ad = t.nodes.new("ShaderNodeMix")
        ad.data_type = "RGBA"
        ad.blend_type = "ADD"
        ad.clamp_factor = False
        L(mu.outputs[0], ad.inputs[0])
        L(col, ad.inputs[6])
        ad.inputs[7].default_value = srgb(wc)
        col = ad.outputs[2]
    b = t.nodes.new("ShaderNodeBackground")
    L(col, b.inputs[0])
    b.inputs[1].default_value = strength
    o = t.nodes.new("ShaderNodeOutputWorld")
    if light is not None:
        b2 = t.nodes.new("ShaderNodeBackground")
        L(col, b2.inputs[0])
        b2.inputs[1].default_value = light
        lp = t.nodes.new("ShaderNodeLightPath")
        mx = t.nodes.new("ShaderNodeMixShader")
        L(lp.outputs["Is Camera Ray"], mx.inputs[0])
        L(b2.outputs[0], mx.inputs[1])
        L(b.outputs[0], mx.inputs[2])
        L(mx.outputs[0], o.inputs[0])
    else:
        L(b.outputs[0], o.inputs[0])
    if g:
        bpy.context.scene.world.lightgroup = lgroup(g)


def camera(loc, target, lens=50, focus=None, fstop=2.8, roll=0):
    d = bpy.data.cameras.new("C")
    d.lens = lens
    d.clip_end = 5000
    o = link(bpy.data.objects.new("C", d))
    o.location = loc
    q = (V(target) - V(loc)).to_track_quat("-Z", "Y")
    o.rotation_euler = q.to_euler()
    if focus is not None:
        d.dof.use_dof = True
        d.dof.focus_distance = (V(focus) - V(loc)).length if not isinstance(focus, (int, float)) else focus
        d.dof.aperture_fstop = fstop
    bpy.context.scene.camera = o
    return o
