"""«Bir kun» o'yinida qo'lga olinadigan buyumlar: shaffof fonli, ilova sahnalari bilan bir xil yorug'lik va ton.

  python items.py [nom ...]      → $ITEMS_OUT/<nom>.webp (aylanadigan ko'za: koza-NN)
"""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import bpy
import core as C
from props import *
from sc_d import broom
from run import setup, read_exr, pick, tonemap, Oidn

OUT = os.environ.get("ITEMS_OUT", "/tmp/items")
os.makedirs(OUT, exist_ok=True)
IT = {}


def item(name, w=640, h=640, **k):
    def d(f):
        IT[name] = (f, w, h, k)
        return f

    return d


def lights(p=1.0):
    """Derazadan tushgan iliq nur, xonaning yumshoq aksi va orqadan chiziqli yorug'lik"""
    area((-0.9, -0.9, 1.15), (0, 0, 0.12), 0.75, 34 * p, "#ffe1b4")
    area((1.1, -0.7, 0.5), (0, 0, 0.1), 1.0, 7 * p, "#d8c3a4")
    area((0.5, 1.0, 0.9), (0, 0, 0.12), 0.5, 20 * p, "#ffd9a6")
    world("#8a7a66", 0.42)


@item("koza", 720, 720, key=0.15)
def _():
    T(jug(0.28, "red"), (0, 0, 0), (0, 0, 180))
    lights()
    camera((0.0, -1.35, 0.3), (0.0, 0, 0.142), 78)


def crack(m0, ang=0):
    """Ko'zaning yonidagi darz: ingichka tarmoqlangan chiziq"""
    r = random.Random(11)
    d = plain("#1c0f09", 0.95)
    o = []

    def prof(z):
        P = spline([(0.0, 0), (0.05, 0.0), (0.062, 0.006), (0.098, 0.065), (0.104, 0.11), (0.084, 0.165), (0.046, 0.2), (0.036, 0.228), (0.043, 0.26), (0.05, 0.28)], 8)
        P = [p for p in P if p[0] > 0.02]
        return float(np.interp(z, [p[1] for p in P[1:]], [p[0] for p in P[1:]]))

    def line(a, z, da, dz, n, w):
        pts = []
        for i in range(n):
            q = prof(z) + 0.0002
            pts.append((math.cos(a) * q, math.sin(a) * q, z))
            if w > 0.0008 and i in (3, 5, 8):
                line(a, z, da * r.choice((-1.6, 1.9)), dz * r.uniform(0.1, 0.6), 4, w * 0.6)
            a += da + r.gauss(0, 0.035)
            z += dz * r.uniform(0.5, 1.4)
        o.append(tube(pts, w, d, radii=[0.35] + [1 - 0.06 * i for i in range(n - 2)] + [0.15], res=2, smooth_pts=False))

    line(ang, 0.158, 0.035, -0.0095, 12, 0.0012)
    return o


for i in range(24):
    def _f(i=i):
        g = group("t", [jug(0.28, "buff")] + crack(None, 1.9))
        T(g, (0, 0, 0), (0, 0, 90 + i * 15))
        lights()
        camera((0.0, -1.35, 0.36), (0.0, 0, 0.14), 82)

    IT[f"darz-{i:02d}"] = (_f, 440, 440, dict(q=80))


@item("miswak", 900, 260)
def _():
    T(miswak(0.17, 0.0068), (0, 0, 0.02), (0, 0, 4))
    lights(0.8)
    camera((0.0, -0.62, 0.36), (0.0, 0, 0.018), 100)


@item("xurmo", 420, 420, key=0.05)
def _():
    T(date_mesh(2), (0, 0, 0.012), (0, 0, 62), 1.0)
    lights(0.9)
    camera((0.0, -0.3, 0.2), (0.0, 0, 0.011), 105)


def pit():
    m = plain("#8a5a36", 0.62, bump=0.5, bs=220)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=48, radius=1)
    for v in bm.verts:
        x, y, z = v.co
        t = 1 - 0.18 * abs(x) ** 3
        gr = 0.42 * math.exp(-((y / 0.16) ** 2)) * (1 - abs(x) ** 4) if z > 0 else 0
        v.co = V((x * 0.0115, y * 0.0040 * t, z * 0.0038 * t * (1 - gr)))
    me = bpy.data.meshes.new("pit")
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m)
    return link(bpy.data.objects.new("pit", me))


@item("danak", 420, 240, key=0.1)
def _():
    T(pit(), (0, 0, 0.004), (0, 0, 16), 1.6)
    lights(0.9)
    camera((0.0, -0.26, 0.24), (0.0, 0, 0.004), 118)


@item("xalta", 520, 600, key=0.12)
def _():
    T(pouch(0.07, coins_=False), (0, 0, 0))
    lights()
    camera((0.0, -0.95, 0.42), (0.0, 0, 0.062), 105)


@item("tikan", 900, 620, key=0.12)
def _():
    T(thorn_branch(0.8, 3), (-0.32, 0, 0.0), (0, 0, 0))
    lights(1.3)
    camera((0.0, -1.7, 1.15), (0.0, 0, 0.06), 62)


@item("kosa", 640, 440, key=0.13)
def _():
    bowl(0.1, 0.062, "buff")
    T(lathe([(0, 0), (0.06, 0), (0.083, 0.0002), (0.0885, 0.0016)], plain("#8a4a1c", 0.1, coat=1.0, sss=0.15), 96), (0, 0, 0.047))
    r = random.Random(5)
    oil, hb = plain("#d08a2c", 0.05, coat=1.0), plain("#4f7a2c", 0.5)
    for i in range(26):  # yog' ko'zchalari
        a, q = r.uniform(0, 6.28), 0.078 * math.sqrt(r.random())
        T(lathe([(0, 0.0006), (0.7, 0.0005), (1, 0)], oil, 28), (math.cos(a) * q, math.sin(a) * q, 0.0474), None, r.uniform(0.0016, 0.0058))
    for i in range(34):  # ko'kat
        a, q = r.uniform(0, 6.28), 0.074 * math.sqrt(r.random())
        T(box(0.0045, 0.0022, 0.0004, hb, 0.0001), (math.cos(a) * q, math.sin(a) * q, 0.0482), (r.uniform(-9, 9), r.uniform(-9, 9), r.uniform(0, 180)), r.uniform(0.6, 1.4))
    lights(0.95)
    camera((0.0, -0.75, 0.5), (0.0, 0, 0.028), 100)


@item("supurgi", 300, 960, key=0.15)
def _():
    T(broom(1.0), (0, 0, 0), (0, 0, 20))
    lights(1.8)
    camera((0.0, -3.4, 0.72), (0.0, 0, 0.5), 92)


@item("mato", 720, 560, key=0.42)
def _():
    T(folded(0.3, 0.2, 3, fabric("#f4efe4", None, 600), 0.016), (0, 0, 0), (0, 0, -12))
    lights(0.8)
    camera((0.0, -0.95, 0.62), (0.0, 0, 0.02), 88)


def fitcam(cam, W, H, pad=0.05):
    """Buyum kadrni to'ldirib tursin"""
    from bpy_extras.object_utils import world_to_camera_view as wv
    s = bpy.context.scene
    bpy.context.view_layer.update()
    P = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE") or o.hide_render:
            continue
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        n = len(me.vertices)
        st = max(1, n // 600)
        P += [o.matrix_world @ me.vertices[i].co for i in range(0, n, st)]
        e.to_mesh_clear()
    q = [wv(s, cam, p) for p in P]
    x0, x1 = min(p.x for p in q), max(p.x for p in q)
    y0, y1 = min(p.y for p in q), max(p.y for p in q)
    k = max(x1 - x0, y1 - y0) / (1 - 2 * pad)
    asp = max(W, H)
    d = cam.data
    d.shift_x += ((x0 + x1) / 2 - 0.5) * W / asp
    d.shift_y += ((y0 + y1) / 2 - 0.5) * H / asp
    d.lens /= k
    d.shift_x /= k
    d.shift_y /= k


oidn = None


def make(name):
    global oidn
    f, W, H, k = IT[name]
    C.reset(7)
    s = setup(W, H, k.get("spp", 40))
    s.render.film_transparent = True
    f()
    if name.startswith("darz"):
        # aylanganda kadr joyidan siljimasin
        s.camera.data.lens = 132
    else:
        fitcam(s.camera, W, H)
    tmp = f"{OUT}/{name}.tmp.exr"
    s.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    d = read_exr(tmp)
    os.remove(tmp)
    c = pick(d, "Combined")
    a = d[next(q for q in d if q.endswith("Combined.A"))]
    oidn = oidn or Oidn()
    c = oidn(np.maximum(c, 0), pick(d, "Denoising Albedo"), pick(d, "Denoising Normal"))
    al = np.clip(a, 0, 1)
    rgb = c / np.maximum(al, 0.02)[..., None]
    lum = (rgb @ np.array([0.2126, 0.7152, 0.0722]))[al > 0.9]
    rgb = tonemap(rgb * k.get("key", 0.2) / float(np.exp(np.mean(np.log(np.maximum(lum, 1e-3))))) if not name.startswith("darz") else rgb * 0.62)
    im = np.concatenate([rgb, al[..., None]], -1)
    Image.fromarray((np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA").save(f"{OUT}/{name}.webp", quality=k.get("q", 88), method=6)
    print(name, os.path.getsize(f"{OUT}/{name}.webp") // 1024, "KB", flush=True)


if __name__ == "__main__":
    for n in sys.argv[1:] or list(IT):
        make(n)
