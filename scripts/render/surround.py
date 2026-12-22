"""360° ko'rinish uchun sahnaning orqa va yon tomonlari.

Asosiy sahna (kamera oldidagi) o'zgarmaydi: yorug'lik bog'lash (light linking) tufayli atrofdagi yangi devor va
uylar unga soya ham, aks ham tushirmaydi. Atrofning o'zi esa o'sha chiroqlarning nusxasi bilan to'liq yoritiladi."""
import bmesh
from sets import *
import sets as S

OLD = set()


def begin():
    S.CALLS.clear()


def calls(name):
    return [c for c in S.CALLS if c[0] == name]


def _arg(c, i, k, d):
    return c[2].get(k, c[1][i] if len(c[1]) > i else d)


def ring(fn, m, cam, half, r0=0.02, r1=140, na=300, nr=130, up=-0.03, dz=None):
    """Kamera atrofidagi yer. Sahnaning o'z yeridan sal pastda yotadi: faqat o'sha yer tugagan joyda ko'rinadi"""
    cx, cy = cam.location.x, cam.location.y
    a = np.radians(np.linspace(0, 360, na))
    r = r0 * (r1 / r0) ** np.linspace(0, 1, nr)
    A, Q = np.meshgrid(a, r)
    x, y = cx + np.sin(A) * Q, cy + np.cos(A) * Q
    z = np.asarray(fn(x, y)) + up
    if dz:
        z = z + dz(x, y)
    vs = np.stack([x, y, z], -1).reshape(-1, 3)
    f = [(j * na + i, j * na + i + 1, (j + 1) * na + i + 1, (j + 1) * na + i) for j in range(nr - 1) for i in range(na - 1)]
    # dog'-naqsh sahnaning o'z yeri bilan bir xil davom etishi uchun boshlang'ich nuqtasi ham o'shaniki
    p = V((0, 0, 0))
    G = [q for q in OLD if q.type == "MESH" and min(q.dimensions.x, q.dimensions.y) > 5 and q.dimensions.z < 0.3 * min(q.dimensions.x, q.dimensions.y) and all(span(q)[0][i] < cam.location[i] < span(q)[1][i] for i in (0, 1))]
    if G:
        p = min(G, key=lambda q: q.dimensions.x * q.dimensions.y).matrix_world.translation.copy()
    o = mesh("ringground", vs - np.array(p), f, m)
    o.location = p
    return o


def conform(fn, cam, old, width=2.4):
    """Sahna yeri tugagan joyda atrof yeri xuddi o'sha balandlikdan boshlanib, asta o'z sathiga tushadi"""
    pl = []
    dg = bpy.context.evaluated_depsgraph_get()
    cx, cy = cam.location.x, cam.location.y
    for o in old:
        if o.type != "MESH" or not o.visible_camera or o.name.startswith("grass"):
            continue
        d = o.dimensions
        if min(d.x, d.y) < 3 or d.z > 0.5 * min(d.x, d.y):
            continue
        a, b = span(o)
        if np.hypot(cx - np.clip(cx, a[0], b[0]), cy - np.clip(cy, a[1], b[1])) > 4 or a[2] > cam.location.z:
            continue
        M = o.matrix_world.inverted()
        pl.append((a, b, o.evaluated_get(dg), M, (M.to_3x3() @ V((0, 0, -1))).normalized(), o.matrix_world.copy()))
    if not pl:
        return fn
    pl.sort(key=lambda q: -(q[1][0] - q[0][0]) * (q[1][1] - q[0][1]))  # kattasi asosiy, kichik bo'lak undan tashqaridagina hisobga olinadi

    def f(x, y):
        z = np.array(fn(x, y), dtype=float) * np.ones_like(x)
        best, zz = np.zeros_like(z), z.copy()
        yop = np.zeros(z.shape, bool)
        for a, b, t, M, dn_, W in pl:
            # ichkarida yarim metrdan keyin pastda yotadi, chetda esa asta ko'tarilib sathni yopadi: orada soyali tirqish qolmaydi
            ins = np.minimum.reduce([x - a[0], b[0] - x, y - a[1], b[1] - y])
            lift = np.where(yop, 0.0, 0.033 * np.clip((0.55 - ins) / 0.5, 0, 1))
            yop = yop | (ins > 0.2)
            qx, qy = np.clip(x, a[0] + 0.03, b[0] - 0.03), np.clip(y, a[1] + 0.03, b[1] - 0.03)
            w = np.exp(-((np.hypot(x - qx, y - qy) / width) ** 2))
            for i in np.argwhere(w > 0.01):
                i = tuple(i)
                ok, h, _, _ = t.ray_cast(M @ V((float(qx[i]), float(qy[i]), cam.location.z + 0.2)), dn_)
                if not ok:
                    continue
                h = (W @ h).z + lift[i]
                if w[i] > best[i] + 1e-6:
                    best[i], zz[i] = w[i], h
        return z + (zz - z) * best

    return f


def outside(cam, w):
    """0 = kadr ichida, 1 = undan tashqarida; oraliq silliq (w: dunyo nuqtalari Nx3)"""
    fr = np.array([tuple(q) for q in cam.data.view_frame(scene=bpy.context.scene)])
    fr = fr / -fr[:, 2:3]
    C_ = np.array(cam.matrix_world.inverted())
    q = w @ C_[:3, :3].T + C_[:3, 3]
    z = np.maximum(-q[:, 2], 1e-3)
    cx_, cy_ = (fr[:, 0].min() + fr[:, 0].max()) / 2, (fr[:, 1].min() + fr[:, 1].max()) / 2
    hx, hy = (fr[:, 0].max() - fr[:, 0].min()) / 2, (fr[:, 1].max() - fr[:, 1].min()) / 2
    o = np.maximum(np.abs(q[:, 0] / z - cx_) / hx, np.abs(q[:, 1] / z - cy_) / hy)
    return np.where(q[:, 2] > -0.05, 1, np.clip((o - 1.06) / 0.22, 0, 1))


def verts(o):
    n = len(o.data.vertices)
    co = np.empty(n * 3, np.float32)
    o.data.vertices.foreach_get("co", co)
    M = np.array(o.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def plain(x, y):
    """Sahrodagi atrof sathi: sahna turgan joy bilan bir balandlikda, uzoqda yumshoq to'lqinlar"""
    return gz(x, y) * 0.6 - 0.16


def level(cam, old):
    """Sahro: uzoq qumtepalarning kadrdan tashqaridagi yaqin qismi sahna sathiga tenglashadi (jarlik bo'lib qolmaydi)"""
    for o in old:
        if o.type != "MESH" or not o.name.startswith("dunes"):
            continue
        w = verts(o)
        r = np.hypot(w[:, 0] - cam.location.x, w[:, 1] - cam.location.y)
        k = outside(cam, w) * (1 - np.clip((r - 34) / 60, 0, 1)) ** 2
        z = w[:, 2] + (plain(w[:, 0], w[:, 1]) - 0.03 - w[:, 2]) * k
        M = np.array(o.matrix_world)
        w[:, 2] = z
        c = (w - M[:3, 3]) @ np.linalg.inv(M[:3, :3]).T
        o.data.vertices.foreach_set("co", c.astype(np.float32).ravel())
        o.data.update()
    bpy.context.view_layer.update()


def sink(cam, old):
    """Old plandagi yer bo'lagi asosiy yerdan baland bo'lsa, cheti (kadrdan tashqarida) unga silliq tushib ketadi"""
    G = [o for o in old if o.type == "MESH" and o.visible_camera and o.pass_index != 2 and min(o.dimensions.x, o.dimensions.y) > 2.5 and o.dimensions.z < 0.3 * min(o.dimensions.x, o.dimensions.y) and len(o.data.polygons) > 900 and not o.name.startswith("grass")]
    big = [o for o in G if min(o.dimensions.x, o.dimensions.y) > 40]
    if not big:
        return
    dg = bpy.context.evaluated_depsgraph_get()
    for o in G:
        if o in big or max(o.dimensions) > 40:
            continue
        a, b = span(o)

        def ust(q):
            c, d = span(q)
            return max(0, min(b[0], d[0]) - max(a[0], c[0])) * max(0, min(b[1], d[1]) - max(a[1], c[1]))
        b0 = max(big, key=ust)  # aynan shu bo'lak ostidagi yer
        if ust(b0) <= 0:
            continue
        be, Mi, W0 = b0.evaluated_get(dg), b0.matrix_world.inverted(), b0.matrix_world.copy()
        dn_ = (Mi.to_3x3() @ V((0, 0, -1))).normalized()
        ba, bb = span(b0)
        n = len(o.data.vertices)
        co = np.empty(n * 3, np.float32)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world)
        w = co @ M[:3, :3].T + M[:3, 3]
        # asosiy yer davom etmaydigan tomonda chet tushirilmaydi (u yerda atrof yeri tutashadi)
        ch = [q for q, bor in ((w[:, 0] - a[0], ba[0] < a[0] - 0.3), (b[0] - w[:, 0], bb[0] > b[0] + 0.3), (w[:, 1] - a[1], ba[1] < a[1] - 0.3), (b[1] - w[:, 1], bb[1] > b[1] + 0.3)) if bor]
        if not ch:
            continue
        d = np.minimum.reduce(ch)
        e = np.clip(1 - d / min(3.6, 0.3 * min(o.dimensions.x, o.dimensions.y)), 0, 1)
        e = e * e * (3 - 2 * e)
        k = e * outside(cam, w)
        dz = np.zeros(n)
        er = np.zeros(n)  # eriydigan joy: faqat ostidagi yerga tegay deb qolgan chet (aks holda ostida soya ko'rinadi)
        for i in np.nonzero(k > 0.003)[0]:
            ok, h, _, _ = be.ray_cast(Mi @ V((float(np.clip(w[i, 0], ba[0] + 0.05, bb[0] - 0.05)), float(np.clip(w[i, 1], ba[1] + 0.05, bb[1] - 0.05)), cam.location.z + 0.2)), dn_)
            if ok:
                g = (W0 @ h).z
                dz[i] = min(0.0, g - 0.025 - w[i, 2]) * k[i]
                er[i] = k[i] * min(1.0, max(0.0, 1 - (w[i, 2] + dz[i] - g) / 0.16))
        co += np.outer(dz, np.linalg.inv(M[:3, :3])[:, 2]).astype(np.float32)
        o.data.vertices.foreach_set("co", co.ravel())
        o.data.update()
        melt(o, er, k)
        # ustidagi mayda toshlar ham yer bilan birga tushadi
        nx = len(np.unique(np.round(w[:, 0], 3)))
        if nx * len(np.unique(np.round(w[:, 1], 3))) != n:
            continue
        Z = dz.reshape(-1, nx)
        for q in old:
            x, y = q.location.x, q.location.y
            if q.type == "MESH" and q.name.startswith("rock") and a[0] < x < b[0] and a[1] < y < b[1]:
                q.location.z += float(Z[int((y - a[1]) / (b[1] - a[1]) * (Z.shape[0] - 1) + 0.5), int((x - a[0]) / (b[0] - a[0]) * (nx - 1) + 0.5)])
    bpy.context.view_layer.update()


def melt(o, k, ks):
    """Yer bo'lagining cheti ostidagi yerga donador o'tib, ko'zga ko'rinmay eriydi (k: 0 = to'liq, 1 = yo'q)"""
    at = o.data.attributes.new("chet", "FLOAT", "POINT")
    at.data.foreach_set("value", np.asarray(k, np.float32))
    at = o.data.attributes.new("soyasiz", "FLOAT", "POINT")  # pasayayotgan chet soya tashlamaydi
    at.data.foreach_set("value", np.clip(np.asarray(ks, np.float32) * 8, 0, 1))
    for s in o.material_slots:
        if not s.material:
            continue
        m = s.material.copy()
        s.link = "OBJECT"
        s.material = m
        t = m.node_tree
        out = next(q for q in t.nodes if q.type == "OUTPUT_MATERIAL" and q.is_active_output)
        src = out.inputs[0].links[0].from_socket
        a = t.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "chet"
        tc = t.nodes.new("ShaderNodeNewGeometry")
        nz = t.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 3.2
        nz.inputs["Detail"].default_value = 9
        nz.inputs["Roughness"].default_value = 0.72
        t.links.new(tc.outputs["Position"], nz.inputs["Vector"])
        ad = t.nodes.new("ShaderNodeMath")
        ad.operation = "ADD"
        t.links.new(a.outputs["Fac"], ad.inputs[0])
        t.links.new(nz.outputs[0], ad.inputs[1])
        mr = t.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs["From Min"].default_value = 0.72
        mr.inputs["From Max"].default_value = 1.12
        t.links.new(ad.outputs[0], mr.inputs[0])
        tr = t.nodes.new("ShaderNodeBsdfTransparent")
        mx = t.nodes.new("ShaderNodeMixShader")
        a2 = t.nodes.new("ShaderNodeAttribute")
        a2.attribute_name = "soyasiz"
        lp = t.nodes.new("ShaderNodeLightPath")
        q1, q2 = t.nodes.new("ShaderNodeMath"), t.nodes.new("ShaderNodeMath")
        q1.operation, q2.operation = "MULTIPLY", "MAXIMUM"
        t.links.new(a2.outputs["Fac"], q1.inputs[0])
        t.links.new(lp.outputs["Is Shadow Ray"], q1.inputs[1])
        t.links.new(q1.outputs[0], q2.inputs[0])
        t.links.new(mr.outputs[0], q2.inputs[1])
        t.links.new(q2.outputs[0], mx.inputs[0])
        t.links.new(src, mx.inputs[1])
        t.links.new(tr.outputs[0], mx.inputs[2])
        t.links.new(mx.outputs[0], out.inputs[0])


NOSUN = []


def split_walls(cam, half):
    """Yon devorlarning kadrda ko'rinmaydigan qismi alohida bo'ladi: u yerga quyosh sizib kirmaydi"""
    for c in calls("wallpiece"):
        o = next((q for q in [c[3]] + list(c[3].children) if q.type == "MESH" and q.visible_camera), None) if c[3] else None
        if o is None:
            continue
        a, b = span(o)
        if b[0] - a[0] > 0.9 or b[1] - a[1] < 1.4:
            continue
        yc = cam.location.y + max(0.2, abs((a[0] + b[0]) / 2 - cam.location.x) - 0.3) / math.tan(math.radians(half)) - 0.3
        if yc >= b[1]:
            NOSUN.append(o)
            continue
        if yc <= a[1] + 0.05:
            continue
        q = o.copy()
        q.data = o.data.copy()
        bpy.context.scene.collection.objects.link(q)
        for t, keep in ((o, 1), (q, -1)):
            bm = bmesh.new()
            bm.from_mesh(t.data)
            Mi = t.matrix_world.inverted()
            g_ = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Mi @ V((0, yc, 0)), plane_no=(Mi.to_3x3() @ V((0, 1, 0))), clear_inner=keep > 0, clear_outer=keep < 0)
            ed = [e for e in g_["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if ed:
                bmesh.ops.edgeloop_fill(bm, edges=ed)
            bm.to_mesh(t.data)
            bm.free()
        NOSUN.append(q)


def side(cam, half, r):
    """Ko'rinishdan tashqaridagi tasodifiy burchak (radian, 0 = oldinga)"""
    return math.radians(r.uniform(half + 16, 360 - half - 16))


def door(x, y, z0, h=1.95, w=0.95, rot=0):
    d = plank_door(w, h)
    fr = arch_frame(w + 0.06, h + 0.06, 0.09, 0.12, wood("#3a2413", "#6b482a", 1.0, "Z", 0.6), 0.0)
    return group("sdoor", [d, fr], (x, y, z0), (0, 0, rot))


def shelf(w=1.1, kind="kitob", seed=1):
    """Devordagi yog'och tokcha, ustida buyumlar"""
    r = random.Random(seed)
    wd = wood("#4a2e19", "#85592f", 1.0, "X", 0.5)
    o = [box(w, 0.24, 0.035, wd, 0.004, (0, 0, 0))]
    for s in (-1, 1):
        o.append(box(0.03, 0.18, 0.14, wd, 0.004, (s * w * 0.4, 0.01, -0.08)))
    x = -w / 2 + 0.12
    while x < w / 2 - 0.1:
        q = r.random()
        if kind == "kitob" and q < 0.7:
            c = r.choice(["#5a2414", "#1f4636", "#3a2a50", "#6b4a1e", "#23405a"])
            o.append(T(book(0.15, 0.21, 0.035, c, seed=int(q * 99)), (x, 0, 0.0195 + 0.105), (90, 0, 90)))
            x += 0.045
        else:
            j = jug(r.uniform(0.16, 0.24), r.choice(["red", "buff"]), seed=int(q * 50)) if q > 0.35 else bowl(0.08, 0.05, "red")
            o.append(T(j, (x + 0.07, 0, 0.018)))
            x += 0.26
    return group("shelf", o)


def cushions(x, y, z, rot, seed=0):
    c = ["#2f6650", "#7c3527", "#c39b4f", "#e6d8bc", "#23405a"]
    o = [T(mat_rug(random.Random(seed).choice(["mat1", "mat2", "mat3"]), 1.0, 1.7), (0, 0, 0.0))]
    for k in range(3):
        o.append(T(pillow(0.5, 0.34, 0.14, fabric(c[(k + seed) % 5], None, 150), seed=k + seed), ((k - 1) * 0.56, 0.72, 0.09), (18, 0, random.Random(k + seed).uniform(-6, 6))))
    return group("cush", o, (x, y, z), (0, 0, rot))


YARD = []


def skylum():
    """Osmonning o'rtacha yorqinligi — tashqaridagi quyosh shunga mos bo'ladi"""
    t = bpy.context.scene.world.node_tree
    b = next((q for q in t.nodes if q.type == "BACKGROUND"), None)
    if b is None:
        return 0.3
    r = next((q for q in t.nodes if q.type == "VALTORGB"), None)
    c = [tuple(e.color)[:3] for e in r.color_ramp.elements] if r else [tuple(b.inputs[0].default_value)[:3]]
    return float(b.inputs[1].default_value) * float(np.mean([0.21 * x + 0.72 * y + 0.07 * z for x, y, z in c]))


def backyard(xd, xw, yb, z0, cy, dark, seed):
    """Orqa eshik va derazadan ko'rinadigan hovli: yer, qo'shni uy, xurmo, ko'zalar"""
    o = []
    if not (calls("ground") or calls("yard") or calls("dunes") or calls("meadow") or calls("village")):
        o.append(T(grid(90, 60, 240, 160, lambda x, y: gz(x, y) * 0.5 - 0.06, sand("#a97f4f", "#d6b07c", 0.12, 1.4)), (0, yb - 30.05, z0)))
    t = lambda x, d: (x * (1 + d / (cy - yb)), yb - d)  # kameradan teshik orqali qaralgan nuqta
    x, y = t(xd - 0.25, 8.5)
    o.append(H(x, y, 4.6, 3.8, 2.9, 180 + 8, seed + 3, windows=1, lit=None))
    x, y = t(xw + 0.12, 7.0)
    o.append(P(x, y, 5.2, 5, seed=seed, n=26))
    x, y = t(xw - 0.4, 15.0)
    o.append(H(x, y, 5.0, 3.8, 2.7, 180 - 10, seed + 5, windows=2, lit=None))
    x, y = t(xd - 0.3, 5.2)
    for i in range(3):
        o.append(T(jug(0.6 - 0.1 * i, ("red", "buff", "red")[i], seed=seed + i), (x + 0.42 * i, y - 0.15 * (i % 2), z0 - 0.02)))
    if dark:  # oy yorug'i
        sun(46, 34, 11 * skylum(), "#c3d2f4", 1.0)["hovli"] = 1
    else:
        sun(38, 28, 14 * skylum(), "#ffe6c0", 0.6)["hovli"] = 1
    for q in list(o):
        YARD.append(q)
        YARD.extend(q.children_recursive)
    return o


def shell_room(cam, half, x0, x1, yf, z0, h, m, fl, dark=False, front=False, yb=None, seed=1, ceil=True, sides_from=None, floor_from=None, roof_from=None):
    """Xonaning ko'rinmagan qismi: orqa devor (eshik, tokcha), yon devorlar, pol va shift. yf — oldingi devor"""
    r = random.Random(seed)
    cy = cam.location.y
    yb = yb if yb is not None else cy - 2.6
    w = x1 - x0
    xc = (x0 + x1) / 2
    o = []
    th = 0.3
    # orqa devor — eshik va derazacha o'rni ochiq
    dx = w * 0.16
    cuts = [(-dx, 0.0, 0.98, 2.0, 0.0), (w * 0.24, 1.15, 0.62, 0.86, 0.38)]
    b = wallpiece(w + 1.0, h + 0.3, m, cuts, t=th, seed=seed + 4)
    T(b, (xc, yb, z0), (0, 0, 180))
    o.append(b)
    o.append(door(xc + dx, yb - 0.12, z0, rot=180))
    la = lattice(0.62, 0.86, wood("#3b2413", "#6e4a2b", 1.0, "Z", 0.6), k=6, t=0.018)
    o.append(T(la, (xc - w * 0.24, yb - 0.14, z0 + 1.15), (0, 0, 180)))
    # yon devorlar
    ys = sides_from if sides_from is not None else yf + 0.2
    L = ys - yb + 0.2
    for s in (-1, 1):
        q = wallpiece(L, h + 0.3, m, [(0.0, 1.0, 0.55, 0.8, 0.4)] if L > 2.4 else [], t=th, seed=seed + 7 + s)
        T(q, (x1 if s > 0 else x0, (ys + yb) / 2, z0), (0, 0, -90 * s))
        o.append(q)
        if L > 2.4:
            o.append(box(0.04, 0.8, 1.1, m, 0, ((x1 + 0.24) if s > 0 else (x0 - 0.24), (ys + yb) / 2, z0 + 1.4)))
            o.append(T(jug(0.3, "red" if s > 0 else "buff", seed=seed + s), ((x1 + 0.1) if s > 0 else (x0 - 0.1), (ys + yb) / 2, z0 + 1.0)))
    yfl = floor_from if floor_from is not None else yf
    o.append(box(w + 0.6, yfl - yb + 0.3, 0.08, fl, 0, (xc, (yfl + yb) / 2, z0 - 0.04)))
    if ceil:
        yr = roof_from if roof_from is not None else yf
        q = beams(w + 0.2, yr - yb, h)
        T(q, (xc, yb, z0))
        o.append(q)
        o.append(box(w + 0.7, yf - yb + 0.6, 0.1, m, 0, (xc, (yf + yb) / 2, z0 + h + 0.32)))  # tom: eski va yangi shift orasidan osmon ko'rinmaydi
    o += backyard(xc + dx, xc - w * 0.24, yb, z0, cy, dark, seed)
    # yorug'lik: tunda sandiq ustidagi fonus va osma qandil, kunduzi derazadan tushgan kun nuri
    if dark:
        o.append(T(lantern(0.3, power=14, lit="fire"), (x1 - 0.42, yb + 0.62, z0 + 0.36)))
        o.append(T(mosque_lamp("fire", power=16), (xc, (cy + yb) / 2, z0 + h - 0.95)))
    else:
        area((xc - w * 0.24, yb - 0.05, z0 + 1.6), (xc, yf, z0 + 0.4), 0.7, 52, "#e6edf5")
        area((xc, (cy + yb) / 2, z0 + h - 0.25), (xc, (cy + yb) / 2, z0), 1.6, 34, "#ffeacb")
    # jihoz
    o.append(cushions(x0 + 0.75, min(cy - 0.2, (ys + yb) / 2 - 0.2), z0 + 0.004, 90, seed))
    o.append(T(shelf(1.2, "kitob", seed), (x1 - 0.17, (ys + yb) / 2 - 1.15, z0 + 1.42), (0, 0, -90)))
    o.append(T(chest(0.72, 0.42, 0.34, 0, False), (x1 - 0.42, yb + 1.0, z0), (0, 0, -90)))
    o.append(T(folded(0.42, 0.3, 4, seed=seed), (x1 - 0.42, yb + 1.0, z0 + 0.5), (0, 0, -90)))
    o.append(T(jug(0.52, "red", seed=seed), (xc + dx + 0.95, yb + 0.38, z0)))
    o.append(T(jug(0.36, "buff", seed=seed + 1), (xc + dx + 1.3, yb + 0.34, z0)))
    o.append(T(basket(0.2, 0.17), (xc - w * 0.24, yb + 0.42, z0)))
    o.append(T(mat_rug("mat2", 0.9, 1.5), (xc + dx * 0.4, yb + 1.25, z0 + 0.004), (0, 0, 90)))
    return o


def indoor(cam, half, seed, dark):
    """Xona yoki stol usti: nimaga qurilganiga qarab yetishmagan devorlarni to'ldiradi"""
    rm = calls("room")
    if rm:
        c = rm[-1]
        w, d, h = _arg(c, 0, "w", 4.2), _arg(c, 1, "d", 3.2), _arg(c, 2, "h", 2.7)
        m = _arg(c, 3, "m", None) or lime("#e9d9ba", 1.0, 0.5)
        fk = c[2].get("floor", "mat")
        fm = {"mat": lambda: palm_mat(), "clay": lambda: mudplaster("#9a734b", "#c39e70"), "wood": lambda: wood("#4b2e18", "#8a5f37", 0.9, "Y", 0.45), "lime": lambda: lime("#d8cbb3", 2), "stone": lambda: stone("#9d9181", "#cbbfac", 1.2)}[fk]()
        yb = min(cam.location.y - 1.5, -2.6)
        split_walls(cam, half)
        for q in bpy.context.scene.objects:  # shiftga quyosh tushmaydi
            if q.type == "MESH" and max(q.dimensions.x, q.dimensions.y) > 2 and span(q)[0][2] > h - 0.25:
                NOSUN.append(q)
        return shell_room(cam, half, -w / 2, w / 2, d, 0.0, h + 0.05, m, fm, yb=yb, seed=seed, dark=dark, ceil=c[2].get("ceil", True), sides_from=-0.95, floor_from=-2.35, roof_from=-0.5)
    # devor bormi
    yf, W, H_, m, z0 = 1.25, 6.0, 2.8, None, None
    for n in ("back_wall", "win_wall", "niche_wall"):
        for c in calls(n):
            if n == "back_wall":
                yf, m, W = _arg(c, 0, "y", 1.2), _arg(c, 1, "m", None), _arg(c, 2, "w", 6)
            elif n == "win_wall":
                yf, m, W = c[2].get("y", 0.0), c[2].get("m"), _arg(c, 1, "w", 5)
            else:
                yf, m, W = c[2].get("y", 0.0), _arg(c, 3, "m", None) or c[2].get("m"), 5.4
    tb = calls("table")
    floorlike = (not tb) or _arg(tb[-1], 0, "kind", "wood") in ("mat", "sand", "clay", "stone")
    if tb:
        z0 = 0.0 if _arg(tb[-1], 0, "kind", "wood") == "mat" else -0.7
    else:
        z0 = min(0.0, cam.location.z - 1.15) if cam.location.z < 0.9 else 0.0
    m = m or lime("#d9c9ad", 1.0, 0.5)
    W = max(4.4, min(6.0, W))
    H_ = 2.8
    if tb and z0 < -0.5 and _arg(tb[-1], 0, "kind", "wood") in ("wood", "dark", "lime"):
        # stol tomoshabinning oldida tugaydi: pastga qaralsa cheti, narida pol ko'rinadi
        t = tb[-1][3]
        for q in t.data.vertices:
            w = t.matrix_world @ q.co
            if w.y < -0.4:
                w.y = min(-0.35, cam.location.y - 0.06)
            w.x = max(-1.25, min(1.25, w.x))
            q.co = t.matrix_world.inverted() @ w
        lg = wood("#2e1c10", "#5c3b22", 1.0, "Z", 0.5)
        ye = min(-0.35, cam.location.y - 0.06)
        for sx in (-1.12, 1.12):
            for yy in (ye + 0.14, yf - 0.15):
                o_leg = box(0.09, 0.09, 0.64, lg, 0.008, (sx, yy, -0.4))
    for q in [q for q in bpy.context.scene.objects if q.type == "MESH" and not tb and q.dimensions.x >= 4.5 and q.dimensions.y > 1 and q.dimensions.z < 0.14 and q.location.z > 0.2]:
        a, b = span(q)  # devordan devorga supa: osti g'isht-suvoq bilan to'la
        box(b[0] - a[0], b[1] - a[1] - 0.08, a[2] - z0, m, 0, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.03, (a[2] + z0) / 2))
    o = shell_room(cam, half, -W / 2, W / 2, yf, z0 - (0.004 if z0 == 0 else 0), H_, m, palm_mat(), yb=min(cam.location.y - 1.7, -2.6), seed=seed, dark=dark, sides_from=yf + 0.1)
    # oldingi devorning ko'rinmay qolgan qismi
    if calls("back_wall") or calls("win_wall") or calls("niche_wall"):
        o.append(box(W + 0.8, 0.1, max(0.05, 0.6 + (0 - z0)), m, 0, (0, yf + 0.12, z0 + (0.6 - z0) / 2 - 0.3)))
    else:
        o.append(T(wallpiece(W + 0.8, H_ + 0.3, m, [], seed=seed), (0, yf, z0)))
    return o


def facade(a, r0, cam, seed, lit=None, **k):
    """Kamera atrofida a burchakda (radian) turgan, kameraga qaragan uy"""
    x, y = cam.location.x + math.sin(a) * r0, cam.location.y + math.cos(a) * r0
    r = random.Random(seed)
    return H(x, y, r.uniform(4.0, 5.4), 3.8, r.uniform(2.6, 3.3), -math.degrees(a) + r.uniform(-14, 14), seed, windows=k.pop("windows", r.randint(1, 2)), lit=lit, **k)


def clone(o, M, parent=None):
    """Obyektni bolalari bilan nusxalaydi (to'r umumiy qoladi)"""
    q = o.copy()
    bpy.context.scene.collection.objects.link(q)
    if parent is None:
        q.parent = None
        q.matrix_world = M @ o.matrix_world
    else:
        q.parent = parent
        q.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        q.matrix_basis = o.matrix_basis.copy()
    for c in o.children:
        clone(c, M, q)
    return q


def span(o):
    """Obyekt (bolalari bilan) ning dunyodagi chegarasi"""
    P_ = []
    for x in [o] + list(o.children_recursive):
        if x.type in ("MESH", "CURVE"):
            P_ += [x.matrix_world @ V(c) for c in x.bound_box]
    if not P_:
        return None
    a = np.array(P_)
    return a.min(0), a.max(0)


def mirror(cam, keep, x0=None):
    """Ko'cha, ariq kabi cho'zilgan sahnalar: oldingi tomon kamera atrofida 180° burilib, orqada davom etadi"""
    c = cam.matrix_world.translation.copy()
    c.x = c.x if x0 is None else x0
    M = Matrix.Translation((c.x, c.y, 0)) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Translation((-c.x, -c.y, 0))
    n = 0
    for o in [q for q in bpy.context.scene.objects if q.parent is None and q.type in ("MESH", "CURVE", "EMPTY") and not q.hide_render]:
        b = span(o)
        if b is None or max(b[1] - b[0]) > 40 or not keep(o, *b):
            continue
        clone(o, M)
        n += 1
    return n


MIRROR = {
    "m-road": lambda o, a, b: b[1] < 32,
    "m-market": lambda o, a, b: b[1] < 13,
    "m-garden": lambda o, a, b: b[1] < 32 and not (b[1] - a[1] < 1 and a[1] < 4.2),
}


def outdoors(cam, half, seed, lit, kind, key="", old=()):
    r = random.Random(seed)
    o = []
    cx, cy = cam.location.x, cam.location.y
    pol = lambda a, d: (cx + math.sin(a) * d, cy + math.cos(a) * d)
    mir = MIRROR.get(key.split("--")[0])
    if kind == "sahro":
        level(cam, old)
    if not mir:
        sink(cam, old)
    if mir:
        mirror(cam, mir, 0.2 if "garden" in key else None)
    gm_ = calls("ground")[-1][2].get("m") or (calls("ground")[-1][1][2] if len(calls("ground")[-1][1]) > 2 else None) if calls("ground") else None
    gfn = calls("ground")[-1][2].get("fn") if calls("ground") else None
    if kind == "maysa":
        ms = calls("meadow")[-1][2].get("seed", 2) if calls("meadow") else 2
        ariq = lambda x: -0.34 * np.exp(-(((x - 0.2) / 0.62) ** 6)) if mir else x * 0
        for g_ in [q for q in bpy.data.objects if q.type == "MESH" and 50 < q.dimensions.x < 70 and mir]:
            for q in g_.data.vertices:  # ariq ostida maysa bo'rtib chiqmasin
                if abs(q.co.x - 0.2) < 1.2:
                    q.co.z += float(ariq(np.float64(q.co.x)))
        o.append(ring(lambda x, y: -0.03 + (fbm(x * 0.2, (y - 28) * 0.2, 4, ms) - 0.5) * 0.25 * np.clip(1.6 - np.hypot(x, y) / 60, 0, 1), sand("#4f5f2c", "#7a8a45", 0.0, 1.5), cam, half, r1=500, dz=lambda x, y: ariq(x) - 0.5 * np.clip((y + 1.9) / 0.4, 0, 1)))
        gm = leaf("#3f6a22", "#8fae48", 0.5, 0.45)
        ban = (lambda x: abs(x - 0.2) < 0.66) if mir else (lambda x: False)

        def gar(q):
            while True:
                a = pol(math.radians(q.uniform(half + 6, 354 - half)), 0.5 + 9 * q.random() ** 1.6)
                if not ban(a[0]):
                    return a

        o.append(grass(gar, 9000 if mir else 14000, 0.15, gm, w=0.0045))
        for i in range(26):
            a = side(cam, half, r)
            x, y = pol(a, r.uniform(1.2, 6))
            if ban(x):
                continue
            o.append(T(petal_flower(r.choice(["#f7f3ff", "#ffd9d2", "#ffe79a", "#cfd6ff", "#e98aa0"]), "#d8a628", 7, 0.045, 0.018, stem=0.2, seed=i), (x, y, 0.0), (r.uniform(-14, 14), r.uniform(-14, 14), 0), r.uniform(0.8, 1.2)))
    elif kind == "hovli":
        c = calls("yard")[-1]
        o.append(ring(conform(lambda x, y: (fbm(x * 0.9, y * 0.9, 4, 3) - 0.5) * 0.07, cam, old), (mudplaster if c[2].get("mud") else (lambda a, b, *_: sand(a, b, 0.12, 1.6)))(_arg(c, 0, "c1", "#a07a4c"), _arg(c, 1, "c2", "#d0ab78"), True, 1.6), cam, half, r1=200))
    elif kind == "sahro":
        o.append(ring(conform(lambda x, y: plain(x, y) + (fbm(x * 0.02, y * 0.02, 3, 5) - 0.45) * 5 * np.clip((np.hypot(x - cx, y - cy) - 24) / 70, 0, 1), cam, old, 5.0), sand("#b98d5d", "#dcb88a", 0.45, 1.2), cam, half, r1=600))
    else:
        if "rain" in key:  # hovli va ko'lmaklar atrofda ham davom etadi
            ich = lambda x, y: np.clip(np.minimum(7.7 - np.abs(x), np.minimum(y + 1.7, 17.6 - y)) / 0.3, 0, 1)
            uz = lambda x, y: np.clip((np.hypot(x, y) - 26) / 12, 0, 1)
            gfn = lambda x, y: ((fbm(x * 0.9, y * 0.9, 5, 3) - 0.5) * 0.24 + 0.03) * (1 - uz(x, y)) + (gz(x, y) * 0.4 - 0.4) * uz(x, y) - 0.1 * ich(x, y)
            wm = next(q for q in old if q.type == "MESH" and q.dimensions.x > 15 and q.data.materials and q.data.materials[0].name.startswith("water")).data.materials[0]
            for x0, x1, y0, y1 in ((-34, 34, -34, -2.0), (-34, -8.0, -2.0, 34), (8.0, 34, -2.0, 34)):
                o.append(box(x1 - x0, y1 - y0, 0.02, wm, 0, ((x0 + x1) / 2, (y0 + y1) / 2, -0.03)))
        o.append(ring((gfn or gz) if mir or "rain" in key else conform(gfn or gz, cam, old), gm_ or sand("#b98d5d", "#dcb88a", 0.25, 0.8), cam, half))
    # tog' halqasi
    for k, a in enumerate((78, 150, 222, 292)):
        q = math.radians(a)
        t = uhud((0, 0, 0), 1500, 420, r.uniform(90, 150), 5 + k + seed % 7)
        T(t, (cx + math.sin(q) * 900, cy + math.cos(q) * 900, -10), (0, 0, -a))
        o.append(t)
    if kind in ("kocha", "hovli"):
        near = {"kocha": (9.5, 13), "hovli": (7.0, 9.0)}[kind]
        n = 5 if kind == "kocha" else 5
        yon = mir  # cho'zilgan ko'chada uylar faqat ikki yonda
        sn = [q.matrix_world.to_3x3() @ V((0, 0, 1)) for q in old if q.type == "LIGHT" and q.data.type == "SUN"]
        saz = math.atan2(sn[0].x, sn[0].y) if sn else 9
        qut = lambda a: abs((a - saz + math.pi) % (2 * math.pi) - math.pi) < math.radians(30) and sn[0].z < 0.62
        for i in range(4 if yon else n):
            a = math.radians((62, 112, 248, 298)[i] if yon else half + 30 + (300 - 2 * half) * (i + 0.5) / n + r.uniform(-7, 7))
            o.append(facade(a, r.uniform(*near) * (2.1 if sn and qut(a) and not yon else 1), cam, seed * 7 + i, lit if i % 2 == 0 else None, stairs=i == 2))
        for i in range(9):
            a = math.radians(half + 22 + (316 - 2 * half) * (i + 0.5) / 9 + r.uniform(-9, 9))
            o.append(facade(a, r.uniform(26, 44), cam, seed * 11 + i + 60, lit if i % 3 == 0 else None, n=12))
    np_ = {"kocha": 7, "hovli": 5, "maysa": 9, "sahro": 3}[kind]
    for i in range(2 if mir and kind == "maysa" else 0 if mir else np_):
        a = math.radians(half + 24 + (312 - 2 * half) * (i + 0.5) / np_ + r.uniform(-10, 10))
        x, y = pol(a, r.uniform(5.5, 9) if i % 2 == 0 else r.uniform(13, 24))
        if kind == "maysa" and i % 3 == 0:
            o.append(tree(3.2, (x, y, 0), 1.0, seed=i + 3))
        else:
            o.append(P(x, y, r.uniform(4.8, 6.8), 5, seed=i + seed, n=26))
    if kind != "maysa":

        def ar(q):
            return pol(math.radians(q.uniform(half + 8, 352 - half)), 1.2 + 10 * q.random() ** 1.4)
        o.append(rocks(120, ar, 0.02, 0.11, None, seed + 2, gzv if kind in ("kocha", "sahro") else (lambda x, y: 0.0)))
    if kind == "kocha" and not mir:
        a = math.radians(180 + r.uniform(-24, 24))
        x, y = pol(a, 5.2)
        o.append(well((x, y, gzv(x, y)), 0.95))
        for k in range(3):
            x2, y2 = x + 1.0 + k * 0.42, y + 0.5 + 0.2 * (k % 2)
            o.append(T(jug(0.55 - 0.1 * k, ("red", "buff", "red")[k], seed=k), (x2, y2, gzv(x2, y2) - 0.01)))
    if kind == "hovli":
        a = math.radians(180 + r.uniform(-30, 30))
        x, y = pol(a, 4.2)
        for k in range(4):
            o.append(T(jug(0.6 - 0.09 * k, ("red", "buff")[k % 2], seed=k), (x + k * 0.45, y - 0.2 * (k % 2), 0.0)))
        o.append(T(basket(0.24, 0.2), (x - 0.6, y, 0.0)))
    if kind == "sahro":
        a = math.radians(180 + r.uniform(-28, 28))
        x, y = pol(a, 11)
        o.append(tent((x, y, gzv(x, y)), math.degrees(-a) + 180, 1.0))
    return o


def mosque(cam, half, seed):
    """Masjid zali kamera orqasida ham davom etadi: ustunlar, gilam, orqa devor va eshik"""
    c = calls("hall")[-1]
    a, k = c[1], c[2]
    g = lambda i, n, d: k.get(n, a[i] if len(a) > i else d)
    nx, bx, by, h, y0 = g(0, "nx", 3), g(2, "bx", 2.9), g(3, "by", 2.7), g(4, "h", 1.95), g(10, "y0", 0.0)
    m = g(5, "m", None) or lime("#efe6d5", 1.6, 0.25)
    need = max(2, int(math.ceil((y0 - (cam.location.y - 5.5)) / by)))
    n0 = len(bpy.data.objects)
    ny = need
    o = []
    col = column(h, 0.16, m)
    A = archwall(bx, 2.16, 0.34, bx - 0.4, 1.94, m)
    B = archwall(by, 2.16, 0.3, by - 0.4, 1.8, m)
    for j in range(1, ny + 1):
        y = y0 - j * by
        for i in range(nx + 1):
            x = -nx * bx / 2 + i * bx
            o.append(dup(col, (x, y, 0)))
            if i < nx:
                o.append(dup(A, (x + bx / 2, y, h)))
            o.append(dup(B, (x, y + by / 2, h), (0, 0, 90)))
    for q in (A, B, col):
        T(q, (0, 0, -80))
    yb = y0 - ny * by - 1.6
    W = nx * bx + 0.8
    D = y0 - yb
    o.append(box(nx * bx + 3, D - 2.95 + 0.6, 0.1, m, 0, (0, y0 - 2.85 - (D - 2.95) / 2, h + 2.215)))
    o.append(T(wallpiece(W, h + 2.24, m, [(0, 0.0, 1.7, 2.6, 0.4)] + [(s * bx, 0.9, 0.95, 1.75, 0.42) for s in (-1, 1)], t=0.45, seed=8), (0, yb, 0), (0, 0, 180)))
    o.append(door(0, yb - 0.2, 0.0, 2.5, 1.62, 180))
    for s in (-1, 1):
        L = D - 1.0
        o.append(T(wallpiece(L, h + 2.24, m, [((j + 0.5) * by - L / 2, 0.9, 0.95, 1.75, 0.42) for j in range(int(L / by))], t=0.45, seed=9), (s * (W / 2), y0 - 2.2 - L / 2 + 0.4, 0), (0, 0, -90 * s)))
    o.append(T(grid(W, D, 2, 2, lambda x, y: x * 0, S.carpet_rows.__wrapped__() if hasattr(S.carpet_rows, "__wrapped__") else carpet_rows()), (0, y0 - D / 2 - 1.0, 0.003)))
    lt = k.get("lit", "fire") if g(8, "lamps", True) else None
    for j in range(min(ny, 3)):
        for i in range(nx):
            o.append(T(mosque_lamp(lt, power=k.get("lamp_power", 30) * 0.8), (-nx * bx / 2 + (i + 0.5) * bx, y0 - (j + 0.5) * by, 2.2)))
    if lt:
        for j in range(min(ny, 3)):
            for i in range(nx):  # gilamdan qaytgan nur ravoq va shiftni ichidan yoritadi
                x, y = -nx * bx / 2 + (i + 0.5) * bx, y0 - (j + 0.5) * by
                area((x, y, 0.06), (x, y, 3), 1.9, k.get("lamp_power", 30) * 0.8, "#ffc384")
    o.append(T(shelf(1.3, "kitob", seed), (-W / 2 + 0.17, y0 - 0.9 * by, 1.0), (0, 0, 90)))
    return o


def shore(cam, half, seed, lit, key, old):
    """Dengiz bo'yi: suv ikki yonga cho'ziladi, orqada qum tepaliklari va xurmolar"""
    r = random.Random(seed)
    cx, cy = cam.location.x, cam.location.y
    tosh = key.startswith("gam")
    m = stone("#4d463d", "#877b6a", 1.4) if tosh else sand("#94734a", "#cda975", 0.12, 1.6) if key.startswith("sub") else sand("#a98453", "#d9b684", 0.2, 2)
    fn = lambda x, y: (fbm(x * 0.5, y * 0.5, 5, 3) - 0.5) * (0.5 if tosh else 0.14) + 0.05 + (fbm(x * 0.05, y * 0.05, 4, 9) + 0.1) * 5 * np.clip((-y - 4) / 40, 0, 1) ** 1.2 - 0.09 * np.clip(y, 0, 60)
    o = [ring(conform(fn, cam, old, 1.6), m, cam, half, r1=700, na=360, nr=170)]
    sea = max([q for q in old if q.type == "MESH" and q.pass_index == 2], key=lambda q: q.dimensions.x)
    for sx in (-1, 1):  # suv ufqqacha
        w = grid(1900, 1500, 3, 3, lambda x, y: x * 0, sea.data.materials[0], "suv")
        o.append(T(w, (sx * (950 + sea.dimensions.x / 2 - 0.5), 747 + span(sea)[0][1], span(sea)[0][2] + 0.5 * sea.dimensions.z)))
    w = grid(3800, 1400, 3, 3, lambda x, y: x * 0, sea.data.materials[0], "suv")
    o.append(T(w, (0, 699 + span(sea)[1][1], span(sea)[0][2] + 0.5 * sea.dimensions.z)))
    for i, a in enumerate((128, 163, 196, 238)):
        a, d = math.radians(a + r.uniform(-8, 8)), r.uniform(6, 15)
        x, y = cx + math.sin(a) * d, cy + math.cos(a) * d
        o.append(P(x, y, r.uniform(4.8, 6.6), 5, seed=i + seed, n=26))
        o[-1].location.z += float(fn(np.array([x]), np.array([y]))[0]) - gzv(x, y)
    for k, a in enumerate((140, 205)):
        q = math.radians(a)
        o.append(T(uhud((0, 0, 0), 1500, 420, r.uniform(80, 130), 5 + k), (cx + math.sin(q) * 900, cy + math.cos(q) * 900, -10), (0, 0, -a)))
    fv = lambda x, y: float(fn(np.array([x]), np.array([y]))[0]) - 0.02
    o.append(rocks(160 if tosh else 70, lambda q: (cx + q.gauss(0, 6), cy - 1.2 - 9 * q.random() ** 1.5), 0.03, 0.34 if tosh else 0.1, stone("#4d463d", "#877b6a", 2) if tosh else None, seed + 2, fv))
    return o


def stream(cam, half, seed, old):
    """Soy bo'yi: oqim ikki yonga davom etadi, atrofi maysazor va daraxtlar"""
    r = random.Random(seed)
    cx, cy = cam.location.x, cam.location.y
    fn = lambda x, y: (fbm(x * 1.5, (y - 1.6) * 1.5, 4, 3) - 0.5) * 0.1 - 0.16 * np.exp(-((y - 1.0 + 0.25 * np.sin(x * 1.6)) / 0.32) ** 2) + 0.02 + (fbm(x * 0.1, y * 0.1, 3, 4) - 0.5) * 1.6 * np.clip((np.abs(y - 1) - 3) / 14, 0, 1)
    st, gr = stone("#6e624f", "#a3967d", 4), sand("#4f5f2c", "#7a8a45", 0.0, 1.5)
    o = [ring(conform(fn, cam, old, 0.8), gr, cam, half, r1=400)]
    fv = lambda x, y: float(fn(np.array([x]), np.array([y]))[0])
    wt = [q for q in old if q.type == "MESH" and abs(q.dimensions.y - 1.6) < 0.05 and abs(q.dimensions.x - 6) < 0.05][0]
    for k in (-3, -2, -1, 1, 2, 3):
        o.append(clone(wt, Matrix.Translation((k * 5.99, 0, 0))))
    bank = lambda q, s: (q.uniform(-14, 14), 1.0 + s * (0.5 + 5 * q.random() ** 2))
    gm = leaf("#3f6a22", "#8fae48", 0.5, 0.45)

    def ar(q):
        while True:
            x, y = q.gauss(0, 5.5), cy - 0.2 - 7 * q.random() ** 1.7 if q.random() < 0.6 else 1.0 + q.choice((-1, 1)) * (0.45 + 4 * q.random() ** 2)
            if math.hypot(x - cx, y - cy) > 0.45 and abs(y - 1.0 + 0.25 * math.sin(x * 1.6)) > 0.42 and (abs(x) > 2.4 or y < 0):
                return x, y

    o.append(grass(ar, 26000, 0.15, gm, w=0.004))

    def yaqin(q):
        while True:
            x, y = (q.uniform(-3.4, 3.4), q.uniform(-2.6, 0.2)) if q.random() < 0.72 else (q.choice((-1, 1)) * q.uniform(1.9, 4.2), 1.0 + q.choice((-1, 1)) * q.uniform(0.5, 1.6))
            if math.hypot(x - cx, y - cy) > 0.3 and (abs(x) > 1.9 or y < 0.12):
                return x, y

    o.append(grass(yaqin, 42000, 0.13, gm, w=0.004))
    for i in range(34):
        x, y = ar(r)
        o.append(T(petal_flower(r.choice(["#f7f3ff", "#ffe79a", "#cfd6ff", "#ffd9d2"]), "#d8a628", 7, 0.032, 0.014, stem=0.17, seed=i), (x, y, fv(x, y))))
    ms = [stone("#7f7363", "#b7a992", 3), stone("#8f7f66", "#cbb996", 3)]
    for i in range(60):
        x = r.choice((-1, 1)) * r.uniform(1.6, 10)
        q = r.uniform(0.06, 0.2)
        o.append(T(rock_like(q, None, (0, 0, 0), i, ms[i % 2], 0.62), (x, 1.0 - 0.25 * math.sin(x * 1.6) + r.gauss(0, 0.28), -0.09), (0, 0, r.uniform(0, 360))))
    for i, a in enumerate((62, 104, 150, 186, 222, 262, 300)):
        a, d = math.radians(a + r.uniform(-8, 8)), r.uniform(4.5, 11)
        x, y = cx + math.sin(a) * d, cy + math.cos(a) * d
        o.append(tree(3.2, (x, y, fv(x, y) - 0.03), 1.0, seed=i + 3) if i % 2 == 0 else P(x, y, r.uniform(4.6, 6.2), 5, seed=i + seed, n=26))
    for k, a in enumerate((60, 150, 222, 300)):
        q = math.radians(a)
        o.append(T(uhud((0, 0, 0), 1500, 420, r.uniform(90, 140), 5 + k), (cx + math.sin(q) * 900, cy + math.cos(q) * 900, -10), (0, 0, -a)))
    return o


def cave(cam, half, seed, old):
    """G'or: tosh gumbaz, orqada og'zi — tashqarining ko'kimtir nuri"""
    r = random.Random(seed)
    st = stone("#6d5f50", "#a3917b", 0.9)
    cx, cy = 0.0, 0.1
    na, nb = 760, 330
    vs, f = [], []
    A, B = np.meshgrid(np.linspace(-math.pi, math.pi, na), np.linspace(-0.25, math.pi / 2, nb))
    dx, dy, dz = np.sin(A) * np.cos(B), np.cos(A) * np.cos(B), np.sin(B)
    n = fbm(A * 2.2 + dz * 1.7, B * 2.6, 6, 7, ridged=True) + 0.5 * fbm(A * 6, B * 6, 4, 3)
    # chetlari (A = ±pi) bir xil bo'lsin
    e = np.clip((np.abs(A) - 2.7) / (math.pi - 2.7), 0, 1)
    n = n * (1 - e) + n[:, :1] * e
    R = np.where(dy > 0.55, 3.9, 3.5) - n * 0.75
    x, y, z = cx + dx * R * 1.05, cy + dy * R, np.maximum(dz * R * 0.86, -0.15)
    v = np.stack([x, y, z], -1).reshape(-1, 3)
    og = lambda a, b: ((abs(a) - math.pi) / 0.36) ** 2 + ((b - 0.24) / 0.42) ** 2 < 1 + 0.25 * math.sin(a * 23 + b * 9)
    for j in range(nb - 1):
        for i in range(na - 1):
            if og(A[j, i], B[j, i]):
                continue
            k = j * na + i
            f.append((k, k + na, k + na + 1, k + 1))
    o = [mesh("gor", v, f, st)]
    for k_, (x_, y_) in enumerate(((-2.4, -9.0), (1.9, -12.5), (5.0, -16))):
        o.append(P(x_, y_, 4.6 + 0.6 * k_, 5, seed=k_ + 3, n=26))
    o.append(T(uhud((0, 0, 0), 900, 300, 95, 6), (0, -520, -8), (0, 0, 180)))
    fn = lambda x, y: (fbm(x * 1.4, (y - 2.6) * 1.4, 5, 3) - 0.5) * 0.08
    o.append(ring(conform(fn, cam, old, 0.6), sand("#8a6a48", "#bb9567", 0.1, 1.6), cam, half, r1=60))
    for i in range(46):
        a = side(cam, half, r)
        d = r.uniform(2.3, 3.1)
        o.append(T(rock_like(r.uniform(0.12, 0.5), None, (0, 0, 0), i + 30, st, 0.8), (cx + math.sin(a) * d, cy + math.cos(a) * d, 0.04), (0, 0, r.uniform(0, 360))))
    o.append(rocks(90, lambda q: (q.gauss(0, 1.5), cam.location.y - 0.4 - 2 * q.random()), 0.01, 0.05, st, seed, lambda x, y: 0.0))
    area((0, -3.9, 1.6), (0, 0.5, 0.2), 1.5, 110, "#b8cdf0")
    area((0, -0.2, 0.05), (0, 0.4, 3), 2.2, 26, "#ffcf9a")
    o.append(T(lantern(0.3, power=20, lit="fire"), (-1.75, -1.5, 0.0)))
    o.append(T(jug(0.5, "red", seed=4), (1.7, -1.6, 0.0)))
    o.append(T(jug(0.34, "buff", seed=5), (1.35, -1.95, 0.0)))
    o.append(T(mat_rug("mat3", 0.8, 1.4, 0.01), (-0.9, -1.9, 0.02), (0, 0, 24)))
    return o


def seabed(cam, half, seed, old):
    """Dengiz tubi: qum to'lqinlari, toshlar va suv o'tlari hamma tomonda"""
    r = random.Random(seed)
    cx, cy = cam.location.x, cam.location.y
    zf = lambda x, y: (fbm(x * 0.14, (y - 22) * 0.14, 5, 3) - 0.5) * 3.6 - 3.4
    fv = lambda x, y: float(zf(np.array([x]), np.array([y]))[0])
    o = [ring(zf, sand("#1f4a4c", "#3f6f69", 0.2, 0.8), cam, half, r1=120)]
    pol = lambda q, a, b: (lambda t, d: (cx + math.sin(t) * d, cy + math.cos(t) * d))(math.radians(q.uniform(half + 14, 346 - half)), q.uniform(a, b))
    o.append(rocks(150, lambda q: pol(q, 2.5, 20), 0.12, 0.9, stone("#1f3c40", "#43686a", 1.6), 4, lambda x, y: fv(x, y)))
    km = leaf("#1f5a3a", "#5a9a5c", 0.4, 0.5)
    for i in range(44):
        x, y = pol(r, 2.2, 13)
        L0, lean = r.uniform(0.9, 2.5), r.uniform(-0.25, 0.25)
        for k in range(r.randint(5, 8)):
            L, W, p1, p2, sp = L0 * r.uniform(0.45, 1.0), r.uniform(0.05, 0.1), r.uniform(0, 6.3), r.uniform(0, 6.3), r.uniform(-0.35, 0.35)
            q = grid(1, 1, 7, 40, lambda u, v: u * 0, km, "leaves")
            for v in q.data.vertices:
                u, t = v.co.x * 2, v.co.y + 0.5
                w = W * (0.35 + 0.65 * math.sin(math.pi * min(1, t * 1.6 + 0.06) / 2)) * (1 - t ** 3.2)
                v.co = V((u * w + (lean + sp) * L * t ** 1.5 + 0.09 * L * t * math.sin(t * 5.5 + p1), 0.05 * abs(u) * math.sin(t * 34 + p2 + (2 if u > 0 else 0)) + 0.10 * L * t * math.sin(t * 4 + p2), t * L * (1 - 0.12 * abs(lean + sp))))
            o.append(T(q, (x + r.uniform(-0.08, 0.08), y + r.uniform(-0.08, 0.08), fv(x, y) - 0.05), (0, 0, r.uniform(-55, 55) - math.degrees(math.atan2(x - cx, y - cy)))))
    area((cx, cy - 8, 15), (cx, cy - 8, 0), 14, 2100, "#4fb3b8")
    return o


KIND = {
    "gam-tashvish-duosi": "qirgoq",
    "oq-kunlar": "qirgoq",
    "subhanallohi-va-bihamdihi": "qirgoq",
    "sunnatga-muvofiq-tahorat#1": "soy",
    "la-havla": "gor",
    "yunus-duosi": "dengiz",
}


def env():
    n = [c[0] for c in S.CALLS]
    if "hall" in n:
        return "masjid"
    if "win_wall" in n:  # derazasidan tashqari ko'rinadigan xona
        return "xona"
    if "room" in n:
        return "xona"
    if "meadow" in n:
        return "maysa"
    if "dunes" in n:
        return "sahro"
    if "ground" in n or "village" in n:
        return "kocha"
    if "yard" in n:
        return "hovli"
    return "xona"


def ao(mats):
    """Atrof materiallariga burchak soyasi (tutash joylar to'qroq)"""
    for m in mats:
        nt = m.node_tree
        if not nt:
            continue
        for p in [q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"]:
            s = p.inputs["Base Color"]
            a = nt.nodes.new("ShaderNodeAmbientOcclusion")
            a.samples = 4
            a.inputs["Distance"].default_value = 0.9
            mr = nt.nodes.new("ShaderNodeMapRange")
            mr.inputs["To Min"].default_value = 0.3
            nt.links.new(a.outputs["AO"], mr.inputs[0])
            mx = nt.nodes.new("ShaderNodeVectorMath")
            mx.operation = "SCALE"
            if s.is_linked:
                nt.links.new(s.links[0].from_socket, mx.inputs[0])
            else:
                mx.inputs[0].default_value = tuple(s.default_value)[:3]
            nt.links.new(mr.outputs[0], mx.inputs["Scale"])
            nt.links.new(mx.outputs[0], s)


def build(key, cam, half, lit=None, kind=None, dark=False):
    """Atrofni quradi va yorug'likni ajratadi. Qaytaradi: muhit nomi"""
    k = kind or KIND.get(key) or env()
    NOSUN.clear()
    YARD.clear()
    old = set(bpy.data.objects)
    OLD.clear()
    OLD.update(old)
    import things as TH

    fl = list(TH.FLAMES)
    seed = sum(map(ord, key.split("--")[0])) % 89 + 1  # kun vaqti o'zgarsa ham joy bir xil qoladi
    if k == "masjid":
        mosque(cam, half, seed)
    elif k == "xona":
        indoor(cam, half, seed, dark)
    elif k != "yoq":
        {
            "qirgoq": lambda: shore(cam, half, seed, lit, key, old),
            "soy": lambda: stream(cam, half, seed, old),
            "gor": lambda: cave(cam, half, seed, old),
            "dengiz": lambda: seabed(cam, half, seed, old),
        }.get(k, lambda: outdoors(cam, half, seed, lit, k, key, old))()
    TH.FLAMES[:] = fl
    bpy.context.view_layer.update()
    old |= set(NOSUN)
    new = [o for o in bpy.data.objects if o not in old]
    lights = [o for o in old if o.type == "LIGHT"]
    sc = bpy.context.scene
    A = bpy.data.collections.new("asosiy")
    B = bpy.data.collections.new("atrof")
    AB = bpy.data.collections.new("hammasi")
    GA = bpy.data.collections.new("asosiy_soya")
    for o in old:
        if o.type in ("MESH", "CURVE"):
            A.objects.link(o)
            GA.objects.link(o)
            AB.objects.link(o)
    rep = {}
    for o in new:
        if o.type in ("MESH", "CURVE"):
            B.objects.link(o)
            AB.objects.link(o)
            o.visible_diffuse = False
            for s in o.material_slots:
                if s.material:
                    q = s.material
                    if q.name not in rep:
                        rep[q.name] = q.copy()
                    q = rep[q.name]
                    s.link = "OBJECT"
                    s.material = q
    ao([m for m in rep.values() if not m.name.startswith("sand")])
    # sahnaning katta yer sathi atrof soyalarini ham qabul qiladi
    if k not in ("xona", "masjid", "gor"):
        for o in list(A.objects):
            if o.type == "MESH" and min(o.dimensions.x, o.dimensions.y) > 9:
                B.objects.link(o)
                A.objects.unlink(o)
    # kadrdan tashqaridagi soya to'siqlari (gobo) faqat asosiy sahnaga tegishli
    AV = bpy.data.collections.new("kozga_korinadigan")
    for o in AB.objects:
        if o.visible_camera:
            AV.objects.link(o)
    if NOSUN:
        AS = bpy.data.collections.new("quyosh_tushadigan")
        for o in A.objects:
            if o not in NOSUN:
                AS.objects.link(o)
    for o in list(B.objects):  # yondagi suv faqat osmonni aks ettiradi
        if o.name.startswith("suv") or (key.startswith(("gam-", "oq-kunlar")) and o.pass_index == 2):
            B.objects.unlink(o)
    for l in lights:
        if k == "gor" and l.data.type == "AREA":
            l.light_linking.receiver_collection = A
            l.light_linking.blocker_collection = GA
            continue
        if l.data.type == "SUN" and k == "xona":
            l.light_linking.receiver_collection = AS if NOSUN else A
            l.light_linking.blocker_collection = GA
            continue
        q = l.copy()
        sc.collection.objects.link(q)
        if key == "m-rain" and l.data.type == "AREA":  # atrofga bulut yorug'i balanddan, bir tekis tushadi
            q.data = l.data.copy()
            q.location = (-6, 2, 40)
            q.data.size, q.data.energy = 26, l.data.energy * (40 / 9) ** 2 * 0.8
            q.visible_glossy = False
            q.data.cycles.use_multiple_importance_sampling = False
        q.light_linking.receiver_collection = B
        q.light_linking.blocker_collection = AV
        l.light_linking.receiver_collection = A
        l.light_linking.blocker_collection = GA
        l.visible_camera = q.visible_camera = False
    # yangi chiroqlar katta sathlarni ham (devor, stol, pol) yoritadi — mayda buyumlar tasdiqlangan ko'rinishida qoladi
    BX = bpy.data.collections.new("atrof_keng")
    for o in B.objects:
        BX.objects.link(o)
    for o in A.objects:
        if max(o.dimensions) > 1.7:
            BX.objects.link(o)
    YC = bpy.data.collections.new("orqa_hovli")
    for o in YARD:
        if o.type in ("MESH", "CURVE"):
            YC.objects.link(o)
    for l in new:
        if l.type == "LIGHT" and l.get("hovli"):
            l.light_linking.receiver_collection = YC
            l.light_linking.blocker_collection = AV
            l.visible_camera = False
        elif l.type == "LIGHT":
            l.light_linking.receiver_collection = BX
            l.light_linking.blocker_collection = AV
            l.visible_camera = False
    return k
