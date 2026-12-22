"""Sahnalarni render qilish va ilova uchun qadoqlash.

Har sahna bir marta yo'l-kuzatish (path tracing) bilan hisoblanadi, lekin yorug'lik guruhlarga ajratib olinadi:
asos (tabiiy yorug'lik) + jonlanadigan qatlamlar (chiroq, tong nuri, darvozalar...). Ilova ularni real vaqtda
chiziqli fazoda qo'shadi — chiroq yonishi yoki quyosh chiqishi fizik jihatdan to'g'ri ko'rinadi.

  python run.py [--prev] [-j] nom1 nom2 ...      (--prev: kichik, tez ko'rinish)
Natija: $ART_OUT/<nom>.avif (rang qatlamlari), <nom>.d.avif (chuqurlik/niqoblar), <nom>.webp (poster), <nom>.json
"""
import sys, time, json, os, ctypes, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import bpy
import core as C
import things as TH

OUT = os.environ.get("ART_OUT", "/tmp/art")
os.makedirs(OUT, exist_ok=True)
MO = os.environ.get("META_OUT", OUT)
os.makedirs(MO, exist_ok=True)


# ── OIDN (Blender bilan birga keladi) ───────────────────────────
class Oidn:
    def __init__(self):
        d = next(p for p in (os.path.join(q, "bpy", "lib") for q in sys.path) if os.path.isdir(p))
        L = ctypes.CDLL(sorted(glob.glob(d + "/libOpenImageDenoise.so*"))[0])
        vp, cp, sz = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t
        L.oidnNewDevice.restype = vp
        L.oidnNewDevice.argtypes = [ctypes.c_int]
        L.oidnCommitDevice.argtypes = [vp]
        L.oidnNewFilter.restype = vp
        L.oidnNewFilter.argtypes = [vp, cp]
        L.oidnSetSharedFilterImage.argtypes = [vp, cp, vp, ctypes.c_int, sz, sz, sz, sz, sz]
        for n, t in (("Bool", ctypes.c_bool), ("Int", ctypes.c_int)):
            f = getattr(L, "oidnSetFilter" + n)
            f.argtypes = [vp, cp, t]
        for n in ("oidnCommitFilter", "oidnExecuteFilter", "oidnReleaseFilter"):
            getattr(L, n).argtypes = [vp]
        L.oidnGetDeviceError.argtypes = [vp, ctypes.POINTER(cp)]
        self.L, self.d = L, L.oidnNewDevice(1)
        L.oidnCommitDevice(self.d)

    def __call__(self, col, alb=None, nor=None, clean=False):
        h, w = col.shape[:2]
        L = self.L
        f = L.oidnNewFilter(self.d, b"RT")
        out = np.zeros((h, w, 3), np.float32)
        keep = []

        def img(n, a):
            a = np.ascontiguousarray(a, np.float32)
            keep.append(a)
            L.oidnSetSharedFilterImage(f, n, a.ctypes.data, 3, w, h, 0, 0, 0)

        img(b"color", np.maximum(col, 0))
        if alb is not None:
            img(b"albedo", np.clip(alb, 0, 1))
            if nor is not None:
                img(b"normal", nor)
        L.oidnSetSharedFilterImage(f, b"output", out.ctypes.data, 3, w, h, 0, 0, 0)
        L.oidnSetFilterBool(f, b"hdr", True)
        L.oidnSetFilterBool(f, b"cleanAux", clean)
        L.oidnCommitFilter(f)
        L.oidnExecuteFilter(f)
        e = ctypes.c_char_p()
        if L.oidnGetDeviceError(self.d, ctypes.byref(e)):
            print("OIDN:", e.value)
        L.oidnReleaseFilter(f)
        return out


# ── ton egri chizig'i (ilovadagi shader bilan bir xil) ──────────
A1 = np.array([[0.842479062253094, 0.0784335999999992, 0.0792237451477643], [0.0423282422610123, 0.878468636469772, 0.0791661274605434], [0.0423756549057051, 0.0784336, 0.879142973793104]])
A2 = np.array([[1.19687900512017, -0.0980208811401368, -0.0990297440797205], [-0.0528968517574562, 1.15190312990417, -0.0989611768448433], [-0.0529716355144438, -0.0980434501171241, 1.15107367264116]])


def tonemap(x, power=1.18, sat=1.22):
    v = np.maximum(x @ A1.T, 1e-10)
    v = np.clip((np.log2(v) + 12.47393) / (4.026069 + 12.47393), 0, 1)
    v2 = v * v
    v4 = v2 * v2
    v = 15.5 * v4 * v2 - 40.14 * v4 * v + 31.96 * v4 - 6.868 * v2 * v + 0.4298 * v2 + 0.1191 * v - 0.00232
    v = np.maximum(v, 0) ** power
    l = (v @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    v = l + (v - l) * sat
    return np.clip(v @ A2.T, 0, 1)


def blur(a, s):
    """Tez Gauss (ajraladigan)"""
    from numpy.lib.stride_tricks import sliding_window_view as sw
    r = max(1, int(s * 2.6))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k = (k / k.sum()).astype(np.float32)
    for ax in (0, 1):
        p = [(0, 0)] * a.ndim
        p[ax] = (r, r)
        b = np.pad(a, p, mode="edge")
        c = np.zeros_like(a)
        for i, w in enumerate(k):
            c += w * (b[i : i + a.shape[0]] if ax == 0 else b[:, i : i + a.shape[1]])
        a = c
    return a


def dn(a, f):
    h, w = a.shape[0] // f * f, a.shape[1] // f * f
    a = a[:h, :w]
    return a.reshape(h // f, f, w // f, f, *a.shape[2:]).mean((1, 3))


def up(a, h, w):
    im = [np.asarray(Image.fromarray(a[..., i]).resize((w, h), Image.BICUBIC)) for i in range(a.shape[2])]
    return np.stack(im, -1)


def bloom(a, k=0.045):
    """Linza nuri: yorqin joylar atrofida yumshoq shu'la"""
    h, w = a.shape[:2]
    s = dn(np.minimum(a, 40), 4)
    g = blur(s, w / 4 * 0.012) * 0.6 + blur(s, w / 4 * 0.05) * 0.4
    return a * (1 - k) + np.maximum(up(g, h, w), 0) * k


def setup(w, h, spp):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = False
    c.max_bounces = 7
    c.diffuse_bounces = 3
    c.glossy_bounces = 3
    c.transmission_bounces = 7
    c.transparent_max_bounces = 8
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    c.blur_glossy = 1.0
    r = s.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    vl = bpy.context.view_layer
    vl.use_pass_z = True
    vl.use_pass_object_index = True
    vl.cycles.denoising_store_passes = True
    im = r.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format = "OPEN_EXR_MULTILAYER"
    im.color_depth = "16"
    im.exr_codec = "ZIP"
    return s


def read_exr(p):
    import OpenEXR
    f = OpenEXR.File(p, separate_channels=True)
    d = {}
    for i, part in enumerate(f.parts):
        nm = (part.name() if callable(part.name) else part.name) or ""
        nm = nm.split(".", 1)[-1] if "." in nm else nm
        for k, v in f.channels(i).items():
            k = k.replace("ViewLayer.", "")
            d[k if "." in k else f"{nm}.{k}"] = np.asarray(v.pixels, np.float32)
    return d


def pick(d, name, comps="RGB"):
    for c in (comps, "XYZ"):
        if f"{name}.{c[1]}" in d:
            return np.stack([d[f"{name}.{q}"] for q in c], -1)
    for c in ("V", "Z", "X", "R"):
        if f"{name}.{c}" in d:
            return d[f"{name}.{c}"]
    raise KeyError(name + " / " + " ".join(sorted(d)))


from reg import SC

oidn = None


def render(key, prev=False):
    global oidn
    fk = key.replace("#", "_")  # fayl nomida # bo'lmasin
    t0 = time.time()
    fn, meta = SC[key]
    meta = dict(meta)
    W, H = meta.pop("size", (960, 640))
    spp = meta.pop("spp", 20)
    if prev:
        q = 480 / max(W, H)
        W, H, spp = int(W * q) // 4 * 4, int(H * q) // 4 * 4, max(10, spp // 3)
    C.reset(meta.pop("seed", 7))
    TH.FLAMES.clear()
    s = setup(W, H, spp)
    ret = fn() or {}
    meta.update(ret)
    haze = meta.pop("haze", None)  # (rang, masofa, kuch)
    ev = meta.pop("ev", 0.0)
    keyv = meta.pop("key", 0.17)
    blm = meta.pop("bloom", 0.05)
    cam = s.camera
    fit(cam, meta.pop("fit", ""), meta.pop("pad", 0.06))
    vl = bpy.context.view_layer
    groups = [g.name for g in vl.lightgroups]
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or o.pass_index:
            continue
        n = [m.name for m in o.data.materials if m]
        if o.name.startswith("garment") or o.name.startswith("curtain"):
            o.pass_index = 3
        elif any(x.startswith(("leaf", "grass", "petal", "frond")) for x in n):
            o.pass_index = 1
        elif any(x.startswith("water") for x in n):
            o.pass_index = 2
    tmp = f"{OUT}/{key}.tmp.exr"
    s.render.filepath = tmp
    tb = time.time()
    bpy.ops.render.render(write_still=True)
    tr = time.time()
    d = read_exr(tmp)
    os.remove(tmp)
    oidn = oidn or Oidn()
    alb, nor = pick(d, "Denoising Albedo"), pick(d, "Denoising Normal")
    Z = pick(d, "Depth")
    IX = pick(d, "Object Index") if any("Object Index" in k for k in d) else pick(d, "IndexOB")
    L = {g: pick(d, f"Combined_{g}") for g in groups}
    base = pick(d, "Combined") - sum(L.values()) if L else pick(d, "Combined")
    base = oidn(np.maximum(base, 0), alb, nor)
    L = {g: oidn(np.maximum(v, 0), alb, nor) for g, v in L.items()}
    sky = Z > 1e6
    if haze:
        hc, dist, k = haze[:3]
        zz = np.where(sky, 1e9, Z)
        f = (k * (1 - np.exp(-zz / dist)))[..., None].astype(np.float32)
        if len(haze) > 3 and not haze[3]:
            f = np.where(sky[..., None], 0, f)
        base = base * (1 - f) + np.array(C.srgb(hc)[:3], np.float32) * (haze[4] if len(haze) > 4 else 1.0) * f
        for g in L:
            L[g] = L[g] * (1 - f)
    base = bloom(base, blm)
    L = {g: bloom(v, blm) for g, v in L.items()}

    # yorug'lik holati: poster uchun kuchlar
    kf = meta.get("L", {})
    pv = meta.get("poster", {})
    amp = {g: pv.get(g, 1.0) for g in groups}
    full = base + sum((L[g] * amp[g] for g in groups), np.zeros_like(base))
    lum = full @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    avg = float(np.exp(np.mean(np.log(np.clip(lum, 1e-4, 8) + 1e-4))))
    ex = keyv / avg * 2**ev
    base = base * ex
    L = {g: v * ex for g, v in L.items()}
    full = full * ex

    fl = [TH_project(cam, p.matrix_world.translation, p.matrix_world.to_scale().z) + [round(sz * p.matrix_world.to_scale().z, 2), g] for p, sz, g in TH.FLAMES]
    k = (key, fk, W, H, base, L, full, Z, sky, IX, groups, keyv, meta, fl, prev)
    if os.environ.get("RAW_OUT"):
        import pickle

        f16 = lambda a: a.astype(np.float16) if a.dtype == np.float32 else a
        pickle.dump([f16(x) if isinstance(x, np.ndarray) else {g: f16(v) for g, v in x.items()} if x is L else x for x in k], open(f"{os.environ['RAW_OUT']}/{fk}.pkl", "wb"))
    sz = encode(*k)
    print(f"{key}: qurish {tb - t0:.1f}s render {tr - tb:.1f}s ishlov {time.time() - tr:.1f}s, {sz} KB, guruh {groups}", flush=True)


def encode(key, fk, W, H, base, L, full, Z, sky, IX, groups, keyv, meta, fl, prev, like=None):
    """Yorug'lik qatlamlari, chuqurlik va posterni fayllarga yozadi.
    like — asl sahna ma'lumoti: shkalalar undan olinadi, fayl yozilmaydi, qatlamlar qaytariladi (bare.py)"""
    # ranglarni kodlash
    # G=3: 8 bitda ham qorong'i joylar rangi dog'siz chiqadi; shkala mayda yorug' nuqtani (hilol, chiroq)
    # kesmaydigan, lekin ton egri chizig'i oqqa chiqadigan joydan (12) oshmaydigan qilib olinadi
    G = like.get("g", 2.4) if like else 3.0  # eski 175 sahna 2.4 bilan yozilgan
    top = lambda a, lo: max(lo, min(12.0, float(np.percentile(a, 99.997))))

    def enc(a):
        sc = like["s"][len(lay)] if like else top(a.max(-1), 0.25)
        return np.clip(a / sc, 0, 1) ** (1 / G), round(sc, 4)

    lay = []
    lay.append(enc(base))
    names = []
    color = meta.pop("color", None)
    if color is None:
        color = [g for g in groups if g in ("fire", "sun", "sky")][:2]
        # bo'sh joyga eng kuchli guruhlar: ular ham to'liq o'lchamda va rangda saqlanadi
        color += sorted((g for g in groups if g not in color), key=lambda g: (g != "moon", -float(L[g].mean())))[: 2 - len(color)]
    mono = [g for g in groups if g not in color]
    for g in color:
        lay.append(enc(L[g]))
        names.append(g)
    stack = np.concatenate([a for a, _ in lay], 0)
    if not like:
        Image.fromarray((stack * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{fk}.avif", quality=meta.pop("q", 66 if keyv < 0.12 else 60), speed=4, subsampling="4:2:0")

    # ma'lumot qatlami
    fin = np.where(sky, np.nan, Z)
    zn = float(np.nanpercentile(fin, 0.4)) if np.isfinite(fin).any() else 1.0
    zf = min(float(np.nanpercentile(fin, 99.5)) if np.isfinite(fin).any() else 2.0, zn * 60)
    zz = np.clip(np.where(sky, 1e9, Z), zn, 1e9)
    if like:
        zn, zf = like["zn"], like["zf"]
        zz = np.maximum(zz, zn)
    disp = np.clip((1 / zz - 1 / zf) / max(1e-6, (1 / zn - 1 / zf)), 0, 1)

    def dil(m, r=2):
        for _ in range(r):
            p = np.pad(m, 1, mode="edge")
            m = np.max([p[1:-1, 1:-1], p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]], 0)
        return m

    f2 = lambda m, r=2, b=0.8: blur(dil(dn(m.astype(np.float32), 2), r), b)
    wind = np.where(IX == 1, 1.0, np.where(IX == 3, 0.5, 0.0))
    wat = (IX == 2).astype(np.float32)
    rows = [np.stack([f2(disp, 1, 1.0), f2(wind, 3, 2.0), blur(dn(sky.astype(np.float32), 2), 0.7)], -1)]
    chans = []
    mi = {}
    if wat.any():
        chans.append(blur(dn(wat, 2), 0.8))
    else:
        chans.append(np.zeros_like(rows[0][..., 0]))
    W3 = np.array([0.3, 0.5, 0.2], np.float32)
    if mono:
        # mono yorug'liklarning umumiy rangi (buyum rangi bilan) — alohida qatorda
        tot = sum(L[g] for g in mono)
        at = np.maximum(tot @ W3, 0)[..., None]
        avg = (tot * at).sum((0, 1)) / max(1e-6, float((at * at).sum()))
        hue = np.clip((tot + 0.003 * avg) / (at + 0.003), 0, 3)
    for g in mono:
        a = np.maximum(L[g] @ W3, 0)
        sc = like["m"][g][1] if like else top(a, 0.05)
        # guruh rangining umumiy rangga nisbati
        w8 = a[..., None]
        tint = (L[g] * w8).sum((0, 1)) / np.maximum(1e-6, (w8 * w8 * hue).sum((0, 1)))
        mi[g] = [len(chans), round(sc, 4), [round(float(t), 3) for t in tint]]
        chans.append(dn(np.clip(a / sc, 0, 1), 2) ** (1 / G))
    while len(chans) % 3:
        chans.append(np.zeros_like(chans[0]))
    if wat.any() or mono:
        for i in range(0, len(chans), 3):
            rows.append(np.stack(chans[i : i + 3], -1))
    if mono:
        cr = len(rows)
        rows.append(np.sqrt(dn(hue, 2) / 3))
    dat = np.clip(np.concatenate(rows, 0), 0, 1)
    if like:
        return stack, dat
    Image.fromarray((dat * 255 + 0.5).astype(np.uint8)).save(f"{OUT}/{fk}.d.avif", quality=72, speed=5, subsampling="4:4:4")

    img = tonemap(full)
    pim = Image.fromarray((img * 255 + 0.5).astype(np.uint8))
    pim.save(f"{OUT}/{key}.png") if prev else None
    pim.resize((W * 540 // W, H * 540 // W), Image.LANCZOS).save(f"{OUT}/{fk}.webp", quality=80, method=6)
    fl = [f for f in fl if -0.05 < f[0] < 1.05 and -0.05 < f[1] < 1.05 and f[2] > 0]
    for f in fl:
        if f[3] * f[4] < 0.004:
            f[4] = 0
    fl = [f for f in fl if f[4]]
    small = Image.fromarray((img * 255).astype(np.uint8)).resize((1, 1), Image.BOX).getpixel((0, 0))
    info = {"w": W, "h": H, "s": [q for _, q in lay], "c": names, "m": mi, "n": len(rows), "g": G, **({"cr": cr} if mono else {}), "fl": fl, "zn": round(zn, 3), "zf": round(zf, 3),
            "bg": "#%02x%02x%02x" % small, "lum": round(float(img.mean()), 3), **{k: v for k, v in meta.items() if k != "poster"}}
    json.dump(info, open(f"{MO}/{key}.json", "w"), ensure_ascii=False)
    sz = sum(os.path.getsize(f"{OUT}/{fk}{e}") for e in (".avif", ".d.avif", ".webp")) // 1024
    return sz


def fit(cam, names, pad=0.06):
    """Asosiy buyum va yozuvlar kadrga to'liq sig'sin: kamera kerak bo'lsa ortga suriladi va linza siljiydi"""
    names = tuple(names.split()) if isinstance(names, str) else tuple(names)
    names += tuple({"rug": "rugg", "openbook": "book"}.get(n, n) for n in names)
    bpy.context.view_layer.update()
    pts = []

    def add(o):
        if o.type in ("MESH", "CURVE") and not o.hide_render:
            for c in o.bound_box:
                pts.append(o.matrix_world @ C.V(c))
        for c in o.children:
            add(c)

    for o in list(bpy.data.objects):
        if o.parent:
            continue
        n = o.name.split(".")[0]
        if n in names or (n == "cal" and "-text" not in names and o.scale.x > 0):
            add(o)
    if not pts:
        return
    from bpy_extras.object_utils import world_to_camera_view as wv
    S = bpy.context.scene
    f0 = cam.data.dof.focus_distance
    for _ in range(40):
        bpy.context.view_layer.update()
        q = [wv(S, cam, p) for p in pts]
        x0, x1 = min(v.x for v in q), max(v.x for v in q)
        y0, y1 = min(v.y for v in q), max(v.y for v in q)
        if x1 - x0 > 1 - 2 * pad or y1 - y0 > 1 - 2 * pad or min(v.z for v in q) < 0.02:
            b = cam.matrix_world.to_quaternion() @ C.V((0, 0, 1))
            d = max(0.02, f0) * 0.05
            cam.location += b * d
            cam.data.dof.focus_distance += d
            continue
        asp = S.render.resolution_y / S.render.resolution_x
        dx = min(0, x0 - pad) + max(0, x1 - 1 + pad)
        dy = min(0, y0 - pad) + max(0, y1 - 1 + pad)
        if abs(dx) < 0.002 and abs(dy) < 0.002:
            break
        cam.data.shift_x += dx
        cam.data.shift_y += dy * asp


def TH_project(cam, p, k=1):
    from bpy_extras.object_utils import world_to_camera_view
    v = world_to_camera_view(bpy.context.scene, cam, p)
    # balandlikda 1 m qancha ulush egallaydi (alanga o'lchami uchun)
    v2 = world_to_camera_view(bpy.context.scene, cam, p + C.V((0, 0, 0.043)))
    return [round(v.x, 4), round(1 - v.y, 4), round(v.z, 3), round(abs(v2.y - v.y), 4)]


if __name__ == "__main__":
    import importlib
    a = sys.argv[1:]
    prev = "--prev" in a
    a = [x for x in a if not x.startswith("--")]
    for m in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_*.py"))):
        importlib.import_module(os.path.basename(m)[:-3])
    keys = [k for k in SC if any(k == x or (x.endswith("*") and k.startswith(x[:-1])) for x in a)] if a != ["all"] else list(SC)
    for k in keys:
        if a == ["all"] and os.path.exists(f"{OUT}/{k}.json"):
            continue
        try:
            render(k, prev)
        except Exception as e:
            import traceback
            print("XATO", k, e)
            traceback.print_exc()
