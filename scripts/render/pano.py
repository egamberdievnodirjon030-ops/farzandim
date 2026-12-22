"""360° atrof renderi: sahna kamerasi turgan joydan to'liq panorama.

  python pano.py [--prev] nom1 nom2 ...
Natija: <nom>.p.avif (rang, ekvidistant proyeksiya), <nom>.q.avif (masofa/shamol/osmon + chiroqlar ulushi), meta/<nom>.p.json
Yorqinligi asosiy lavhaning o'ziga (avif qatlamlari) tenglashtiriladi — chegarasi bilinmaydi."""
import importlib, math
import run
from run import *
import surround

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../public/art")
RMETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "meta")
LIT = {"fajr": "fire", "maghrib": "fire", "isha": "fire"}


def view(cam, W, H):
    """Asosiy kameraning proyeksiyasi: burilish (pitch), yarim burchak tangenslari va linza siljishi"""
    m = cam.matrix_world.to_3x3()
    f = m @ C.V((0, 0, -1))
    r = m @ C.V((1, 0, 0))
    t = 18 / cam.data.lens
    big = max(W, H)
    return dict(az=math.atan2(f.x, f.y), pitch=math.asin(max(-1, min(1, f.z))), roll=math.asin(max(-1, min(1, r.z))), tw=t * W / big, th=t * H / big, sx=cam.data.shift_x * 2 * t, sy=cam.data.shift_y * 2 * t)


def rays(v, u, w):
    """Asosiy lavhaning (0..1) nuqtalaridan panorama yo'nalishlariga (x o'ng, y oldinga, z tepa)"""
    x = (2 * u - 1) * v["tw"] + v["sx"]
    y = (1 - 2 * w) * v["th"] + v["sy"]
    c, s = math.cos(v["pitch"]), math.sin(v["pitch"])
    d = np.stack([x, c - s * y, s + c * y], -1)
    return d / np.linalg.norm(d, axis=-1, keepdims=True)


def puv(d):
    return np.arctan2(d[..., 0], d[..., 1]) / (2 * math.pi) + 0.5, 0.5 - np.arcsin(np.clip(d[..., 2], -1, 1)) / math.pi


def hero(key):
    d = json.load(open(f"{RMETA}/{key}.json"))
    a = np.asarray(Image.open(f"{REPO}/{key.replace('#', '_')}.avif").convert("RGB"), np.float32) / 255
    h = a.shape[0] // len(d["s"])
    G = d.get("g", 2.4)
    full = sum(a[i * h : (i + 1) * h] ** G * s for i, s in enumerate(d["s"]))
    if d["m"]:
        b = np.asarray(Image.open(f"{REPO}/{key.replace('#', '_')}.d.avif").convert("RGB"), np.float32) / 255
        q = b.shape[0] // d["n"]
        f = lambda x: np.asarray(Image.fromarray(x.copy()).resize((a.shape[1], h), Image.BILINEAR))
        hue = np.stack([f(b[d["cr"] * q : (d["cr"] + 1) * q, :, i]) for i in range(3)], -1) ** 2 * 3
        for c, s, t in d["m"].values():
            full = full + (f(b[(1 + c // 3) * q : (2 + c // 3) * q, :, c % 3]) ** G * s)[..., None] * np.array(t, np.float32) * hue
    return d, full


def seam(full, hf, v):
    """Chegarani yo'qotish: asosiy kadr chetidagi rang farqi atrofga asta so'nib yoyiladi (~35°)"""
    H, W = full.shape[:2]
    h, w = 128, 256
    n = 34
    t = (np.arange(n) + 0.5) / n
    e = 0.03
    u = np.concatenate([t, t, np.full(n, e), np.full(n, 1 - e)])
    q = np.concatenate([np.full(n, e), np.full(n, 1 - e), t, t])
    d = rays(v, u, q)
    a, b = puv(d)
    # chet bo'ylab o'rtacha ranglar
    k = 5
    fb = blur(dn(full, max(1, W // 1024)), k * 0.8)
    hb = blur(hf, hf.shape[1] * 0.02)
    P = fb[np.clip((b * fb.shape[0]).astype(int), 0, fb.shape[0] - 1), np.clip((a * fb.shape[1]).astype(int), 0, fb.shape[1] - 1)]
    Q = hb[np.clip((q * hb.shape[0]).astype(int), 0, hb.shape[0] - 1), np.clip((u * hb.shape[1]).astype(int), 0, hb.shape[1] - 1)]
    lr = np.clip(np.log((Q + 2e-3) / (P + 2e-3)), -1.3, 1.3)
    x, y = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    az, el = (x - 0.5) * 2 * math.pi, (0.5 - y) * math.pi
    D = np.stack([np.sin(az) * np.cos(el), np.cos(az) * np.cos(el), np.sin(el)], -1)
    ang = np.arccos(np.clip(np.einsum("hwc,nc->hwn", D, d), -1, 1))
    wt = 1 / (ang**2 + 0.0025) ** 1.5
    f = np.einsum("hwn,nc->hwc", wt, lr) / wt.sum(-1, keepdims=True)
    m = np.clip(1 - ang.min(-1) / math.radians(38), 0, 1)
    f = f * (m * m * (3 - 2 * m))[..., None]
    return full * np.exp(up(f.astype(np.float32), H, W)), float(np.median(np.abs(lr)))


def luminary(full, sky, suns, moon, lsky):
    """Osmonda yorug'lik manbaining o'zi: kunduzi quyosh (gardishi va shu'lasi), tunda oy"""
    if not suns:
        return full
    H, W = full.shape[:2]
    en, d, c = max(suns)
    if d[2] < 0.02 or en < 0.3:
        return full
    day = lsky > 0.05
    if not day and moon:
        return full
    az, el = math.atan2(d[0], d[1]), math.asin(min(1, d[2]))
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    a, b = ((x + 0.5) / W - 0.5) * 2 * math.pi, (0.5 - (y + 0.5) / H) * math.pi
    cs = np.cos(b) * math.cos(el) * np.cos(a - az) + np.sin(b) * math.sin(el)
    g = np.degrees(np.arccos(np.clip(cs, -1, 1)))
    s = blur(sky.astype(np.float32), W / 4096 * 1.5)
    col = np.array(c, np.float32) ** 1.2
    out = full.copy()
    if day:
        k = 0.5 + 0.5 * min(1, el / 0.5)
        disc = np.clip((1.25 - g) / 0.25, 0, 1) * s
        glow = 1.1 * np.exp(-((g / 3.2) ** 1.3)) + 0.34 * np.exp(-g / 11) + 0.1 * np.exp(-g / 30)
        out += glow[..., None] * col * k * (0.35 + 0.65 * s[..., None])
        out = out * (1 - disc[..., None]) + disc[..., None] * (col * 0.5 + 0.5) * 7
    else:
        R = 1.25
        u = np.degrees((a - az) * math.cos(el)) / R
        w = np.degrees(b - el) / R
        r2 = u * u + w * w
        z = np.sqrt(np.clip(1 - r2, 0, 1))
        lit = np.clip((u * 0.62 + w * 0.3 + z * 0.72) * 2.2, 0, 1)
        mare = 1 - 0.34 * np.clip(np.sin(u * 4.1 + 1.3) * np.cos(w * 3.7 - 0.6) + 0.4 * np.sin(u * 9 + w * 7), 0, 1)
        disc = np.clip((1 - np.sqrt(r2)) * R / 0.09, 0, 1) * s * (np.abs(u) < 2)
        out += (0.055 * np.exp(-g / 2.6) + 0.02 * np.exp(-g / 9))[..., None] * np.array([0.8, 0.9, 1.1], np.float32) * s[..., None]
        out = out * (1 - disc[..., None]) + (disc * lit * mare * 1.6)[..., None] * np.array([1.0, 0.95, 0.86], np.float32)
    return out


def pano(key, prev=False):
    fk = key.replace("#", "_")
    t0 = time.time()
    fn, meta = SC[key]
    meta = dict(meta)
    W, H = meta.pop("size", (960, 640))
    C.reset(meta.pop("seed", 7))
    TH.FLAMES.clear()
    surround.begin()
    s = setup(W, H, 8)
    meta.update(fn() or {})
    haze = meta.get("haze")
    cam = s.camera
    run.fit(cam, meta.get("fit", ""), meta.get("pad", 0.06))
    bpy.context.view_layer.update()
    v = view(cam, W, H)
    hd, hf = hero(key)
    lm = {g: 1 for g in ()}
    groups = [g.name for g in bpy.context.view_layer.lightgroups]
    lit = "fire" if key.split("--")[-1] in LIT or "fire" in groups else None
    kind = surround.build(key, cam, math.degrees(math.atan(v["tw"] + abs(v["sx"]))), lit if meta.get("key", 0.17) < 0.17 else None, meta.get("env"), "fire" in groups or meta.get("key", 0.17) < 0.15)
    groups = [g.name for g in bpy.context.view_layer.lightgroups]
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or o.pass_index:
            continue
        n = [m.material.name for m in o.material_slots if m.material]
        if o.name.startswith(("garment", "curtain")):
            o.pass_index = 3
        elif any(x.startswith(("leaf", "grass", "petal", "frond")) for x in n):
            o.pass_index = 1
        elif any(x.startswith("water") for x in n):
            o.pass_index = 2
    suns = []
    for o in bpy.context.scene.objects:
        if o.type == "LIGHT" and o.data.type == "SUN" and o.light_linking.receiver_collection and o.light_linking.receiver_collection.name.startswith("asosiy"):
            e_ = o.matrix_world.to_3x3() @ C.V((0, 0, 1))
            suns.append((o.data.energy, tuple(e_), tuple(o.data.color)))
    # osmondagi shafaq dog'i: kadrda ko'rinmasa quyosh turgan tomonga buriladi, kadrda bo'lsa quyosh gardishi chizilmaydi
    dn_ = [q for q in s.world.node_tree.nodes if q.type == "VECT_MATH" and q.operation == "DOT_PRODUCT"]
    if dn_ and suns:
        w_ = np.array(dn_[0].inputs[1].default_value)
        f_ = np.array((math.sin(v["az"]) * math.cos(v["pitch"]), math.cos(v["az"]) * math.cos(v["pitch"]), math.sin(v["pitch"])))
        if math.degrees(math.acos(max(-1, min(1, float(w_ @ f_ / np.linalg.norm(w_)))))) > math.degrees(math.atan(math.hypot(v["tw"], v["th"]))) + 14:
            dn_[0].inputs[1].default_value = max(suns)[1]
        elif math.degrees(math.acos(max(-1, min(1, float(np.dot(w_ / np.linalg.norm(w_), max(suns)[1])))))) > 25:
            suns = []
    # panorama kamerasi: gorizontal, asosiy ko'rinish tomonga qaragan
    PW = 1024 if prev else 4096
    PH = PW // 2
    s.render.resolution_x, s.render.resolution_y = PW, PH
    # xona ichida mayda barg-shox yo'q: namuna soni kamroq bo'lsa ham tiniq chiqadi
    s.cycles.samples = int(os.environ.get("SPP", 6 if prev else 2 if kind in ("xona", "masjid", "gor") else 3))
    s.cycles.adaptive_threshold = 0.06 if prev else 0.04
    loc = cam.matrix_world.translation.copy()
    cam.data.type = "PANO"
    cam.data.panorama_type = "EQUIRECTANGULAR"
    cam.data.shift_x = cam.data.shift_y = 0
    cam.location = loc
    if cam.data.dof.use_dof:
        cam.data.dof.aperture_fstop *= 2.2  # atrof ham ko'rinadigan darajada tiniq
    cam.rotation_euler = (math.pi / 2, 0, -v["az"])
    tmp = f"{OUT}/{fk}.tmp.exr"
    s.render.filepath = tmp
    tb = time.time()
    bpy.ops.render.render(write_still=True)
    tr = time.time()
    d = read_exr(tmp)
    os.remove(tmp)
    run.oidn = run.oidn or Oidn()
    alb, nor = pick(d, "Denoising Albedo"), pick(d, "Denoising Normal")
    Z = pick(d, "Depth")
    IX = pick(d, "Object Index") if any("Object Index" in k for k in d) else pick(d, "IndexOB")
    L = {g: pick(d, f"Combined_{g}") for g in groups}
    base = pick(d, "Combined") - sum(L.values()) if L else pick(d, "Combined")
    base = run.oidn(np.maximum(base, 0), alb, nor)
    L = {g: run.oidn(np.maximum(x, 0), alb, nor) for g, x in L.items()}
    sky = Z > 1e6
    if haze:
        hc, dist, k = haze[:3]
        f = (k * (1 - np.exp(-np.where(sky, 1e9, Z) / dist)))[..., None].astype(np.float32)
        if len(haze) > 3 and not haze[3]:
            f = np.where(sky[..., None], 0, f)
        base = base * (1 - f) + np.array(C.srgb(hc)[:3], np.float32) * (haze[4] if len(haze) > 4 else 1.0) * f
        L = {g: x * (1 - f) for g, x in L.items()}
    full = base + sum(L.values(), np.zeros_like(base))
    # yorqinlikni asosiy lavhaga tenglash
    gw, gh = 160, 100
    uu, ww = np.meshgrid((np.arange(gw) + 0.5) / gw, (np.arange(gh) + 0.5) / gh)
    a, b = puv(rays(v, uu, ww))
    smp = lambda q, x, y: q[np.clip((y * q.shape[0]).astype(int), 0, q.shape[0] - 1), np.clip((x * q.shape[1]).astype(int), 0, q.shape[1] - 1)]
    P, Q = smp(full, a, b), smp(hf, uu, ww)
    W3 = np.array([0.3, 0.5, 0.2], np.float32)
    ratio = (Q @ W3 + 1e-4) / (P @ W3 + 1e-5)
    ex = float(np.exp(np.median(np.log(ratio))))
    full *= ex
    full, err = seam(full, hf, v)
    if kind not in ("xona", "masjid", "yoq", "gor", "dengiz"):
        full = luminary(full, sky, suns, "moon" in groups or bool(surround.calls("moonball")), float(np.median((full @ W3)[: PH // 3])))
    F = np.minimum(full, 12)
    l3 = np.maximum(full @ W3, 1e-5)
    G = 3.0
    sc = max(0.25, min(12.0, float(np.percentile(F.max(-1), 99.99))))
    img = (np.clip(F / sc, 0, 1) ** (1 / G) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(img).save(f"{OUT}/{fk}.p.avif", quality=52, speed=5, subsampling="4:2:0")
    # ma'lumot: asosiy lavhaning masofa shkalasida
    zz = np.clip(np.where(sky, 1e9, Z), hd["zn"], 1e9)
    disp = np.clip((1 / zz - 1 / hd["zf"]) / max(1e-6, 1 / hd["zn"] - 1 / hd["zf"]), 0, 1)
    k = 1 if prev else 4
    m = lambda q: dn(q.astype(np.float32), k)
    wind = np.where(IX == 1, 1.0, np.where(IX == 3, 0.5, 0.0))
    rows = [np.stack([blur(m(disp), 1.0), blur(m(wind), 1.6), blur(m(sky), 0.6)], -1)]
    order = [g for g in list(hd["c"]) + list(hd["m"]) if g in L] + [g for g in L if g not in hd["c"] and g not in hd["m"]]
    ch = [blur(m(IX == 2), 0.8)] + [m((L[g] * ex) @ W3 / l3) for g in order[:5]]
    while len(ch) % 3:
        ch.append(np.zeros_like(ch[0]))
    if len(order) or (IX == 2).any():
        rows += [np.stack(ch[i : i + 3], -1) for i in range(0, len(ch), 3)]
    if order:  # chiroqlar o'chganda qoladigan yorug'lik (oy, osmon): eng katta kanal — ulushning kub ildizi, nisbati — tusi
        bb = blur(m(np.maximum(base, 0)), 0.8) + 1e-7
        tt = blur(m(np.maximum(base + sum(L.values()), 0)), 0.8) + 1e-7
        rr = np.clip((bb @ W3) / (tt @ W3), 0, 1) ** (1 / 3)
        rows.append(np.clip(bb / bb.max(-1, keepdims=True) * rr[..., None], 0, 1))
    dat = np.clip(np.concatenate(rows, 0), 0, 1)
    Image.fromarray((dat * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{fk}.q.avif", quality=60, speed=5, subsampling="4:4:4")
    info = {"s": round(sc, 4), "g": G, "n": len(rows), "l": order[:5], **({"b": len(rows) - 1} if order else {}), "v": [round(v[q], 5) for q in ("pitch", "tw", "th", "sx", "sy", "roll")]}
    os.makedirs(f"{MO}", exist_ok=True)
    json.dump(info, open(f"{MO}/{key}.p.json", "w"))
    im = tonemap(full)
    if prev or os.environ.get("PNG"):
        Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{fk}.p.png")
    sz = sum(os.path.getsize(f"{OUT}/{fk}{e}") for e in (".p.avif", ".q.avif")) // 1024
    print(f"{key}: {kind} qurish {tb - t0:.1f}s render {tr - tb:.1f}s ishlov {time.time() - tr:.1f}s, {sz} KB, yorqinlik x{ex:.2f}, chet farqi {err:.2f}", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]
    prev = "--prev" in a
    a = [x for x in a if not x.startswith("--")]
    for m in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_*.py"))):
        importlib.import_module(os.path.basename(m)[:-3])
    for k in [k for k in SC if any(k == x or (x.endswith("*") and k.startswith(x[:-1])) for x in a)]:
        try:
            pano(k, prev)
        except Exception as e:
            import traceback
            print("XATO", k, e)
            traceback.print_exc()
