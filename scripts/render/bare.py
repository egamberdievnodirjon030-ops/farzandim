"""Buyumi olingan sahna: xuddi shu kadr, lekin buyum (soyasi bilan) yo'q.

    python bare.py            hammasi
    python bare.py qoshni-haqqi

Natija: $ART_OUT/<nom>.b1.avif, .b1.d.avif va .b1.webp (kovushlar uchun .b2 ham). Shkalalar asl sahnaniki, shuning uchun
dvigatel faqat teksturani almashtiradi. Buyum va uning soyasidan boshqa joylar public/art dagi asl fayldan olinadi —
almashganda kadr titramaydi.
"""
import glob, importlib, json, os, sys

import numpy as np

import run
from run import C, bpy

HERE = os.path.dirname(os.path.abspath(__file__))
for m in sorted(glob.glob(f"{HERE}/sc_*.py")):
    importlib.import_module(os.path.basename(m)[:-3])

# har bosqichda yashiriladigan buyumlar: (nom boshi, dunyodagi x, y, radius)
BARE = {
    "luqma-va-barmoq": [[("", 0.12, -0.045, 0.012)]],
    "ongdan-boshlash": [[("", 0.13, 1.16, 0.03)], [("", 0.13, 1.16, 0.03), ("", -0.13, 1.34, 0.03)]],
    "yoldan-ozor-olish": [[("thorn", 1.05, 2.9, 0.05)]],
    "uy-yumushiga-yordam": [[("", 1.45, 2.65, 0.03)]],
    "qoshni-haqqi": [[("bowl", 0.0, 1.9, 0.02), ("liquid", 0.0, 1.9, 0.02), ("water", 0.0, 1.9, 0.02), ("soup", 0.0, 1.9, 0.02)]],
}
got, hide = {}, []
fit0 = run.fit


def fit(cam, *a, **k):
    r = fit0(cam, *a, **k)
    n = 0
    for o in list(bpy.data.objects):
        if o.parent or o.type in ("CAMERA", "LIGHT"):
            continue
        p = o.matrix_world.translation
        for nm, x, y, rad in hide:
            if o.name.startswith(nm) and abs(p.x - x) < rad and abs(p.y - y) < rad:
                for q in [o, *o.children_recursive]:
                    q.hide_render = True
                print("  yashirildi:", o.name, [round(v, 3) for v in p], flush=True)
                n += 1
    if hide and not n:
        print("BUYUM TOPILMADI", [(o.name, [round(v, 2) for v in o.matrix_world.translation]) for o in bpy.data.objects if not o.parent], flush=True)
    return r


def keep(*k, **_):
    got["k"] = k
    return 0


run.fit = fit
encode = run.encode
run.encode = keep


def soft(m, r):
    for _ in range(3):
        m = run.blur(m, r)
    return m


for key in sys.argv[1:] or list(BARE):
    hide[:] = []
    run.render(key)
    a = got["k"]
    like = json.load(open(f"{HERE}/meta/{key}.json"))
    for n, h in enumerate(BARE[key], 1):
        hide[:] = h
        run.render(key)
        b = got["k"]
        A, B = a[4], b[4]
        lum = lambda v: v @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        ka, kb = lum(a[6]), lum(b[6])
        s = float(np.median(ka / np.maximum(kb, 1e-5)))
        # har bir yorug'likning o'z soyasi bor: farq hamma qatlam bo'yicha alohida qaraladi
        d = np.max([np.abs(run.tonemap(p) - run.tonemap(q * s)).max(-1) for p, q in [(a[6], b[6]), (A, B)] + [(a[5][q], b[5][q]) for q in a[5]]], 0)
        g = (np.abs(a[7] - b[7]) > 0.004 * np.minimum(a[7], 100)).astype(np.float32)
        m = np.clip(soft((soft(d, 2.0) > 0.018).astype(np.float32) + soft(g, 1.0), 4.0) * 4, 0, 1)
        m3 = m[..., None]
        mix = lambda x, y: x * (1 - m3) + y * s * m3
        base = mix(A, B)
        L = {q: mix(a[5][q], b[5][q]) for q in a[5]}
        full = mix(a[6], b[6])
        hard = m > 0.5
        Z, sky, IX = (np.where(hard, b[i], a[i]) for i in (7, 8, 9))
        fk = f"{a[1]}.b{n}"
        sz = []
        for e, new, q, sub in zip(("", ".d"), encode(key, fk, a[2], a[3], base, L, full, Z, sky, IX, a[10], a[11], dict(a[12]), [], False, like), (68, 80), ("4:2:0", "4:4:4")):
            old = np.asarray(run.Image.open(f"{HERE}/../../public/art/{a[1]}{e}.avif").convert("RGB"), np.float32) / 255
            h = a[3] if not e else a[3] // 2
            mm = m if not e else run.dn(m, 2)
            out = []
            for i in range(0, len(old), h):
                o, w = old[i : i + h], new[i : i + h]
                # yangi parcha yoniga aynan moslanadi: atrofdagi farq silliq davom ettiriladi
                k = 1 - np.clip(mm * 3, 0, 1)
                wt = soft(k, 14) + 1e-4
                dif = np.stack([soft((o[..., c] - w[..., c]) * k, 14) / wt for c in range(3)], -1)
                out.append(o + (w + dif - o) * mm[..., None])
            im = np.clip(np.concatenate(out, 0), 0, 1)
            run.Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(f"{run.OUT}/{fk}{e}.avif", quality=q, speed=4, subsampling=sub)
            sz.append(os.path.getsize(f"{run.OUT}/{fk}{e}.avif") // 1024)
        # poster: asl surat ustiga faqat o'zgargan joy
        old = np.asarray(run.Image.open(f"{HERE}/../../public/art/{a[1]}.webp").convert("RGB"), np.float32) / 255
        size = old.shape[1::-1]
        rs = lambda v: np.stack([np.asarray(run.Image.fromarray(v[..., c].astype(np.float32)).resize(size, run.Image.LANCZOS)) for c in range(v.shape[2])], -1)
        w, mm = rs(run.tonemap(full)), np.clip(rs(m3), 0, 1)[..., 0]
        k = 1 - np.clip(mm * 3, 0, 1)
        wt = soft(k, 8) + 1e-4
        dif = np.stack([soft((old[..., c] - w[..., c]) * k, 8) / wt for c in range(3)], -1)
        pst = np.clip(old + (w + dif - old) * mm[..., None], 0, 1)
        run.Image.fromarray((pst * 255 + 0.5).astype(np.uint8)).save(f"{run.OUT}/{fk}.webp", quality=82, method=6)
        run.Image.fromarray((np.concatenate([run.tonemap(a[6]), run.tonemap(full), np.repeat(m3, 3, 2)], 1) * 255).astype(np.uint8)).save(f"{run.OUT}/{fk}.png")
        print(f"{fk}: {sum(sz)} KB, nur nisbati {s:.4f}, o'zgargan joy {m.mean():.3f}", flush=True)
