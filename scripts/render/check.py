"""Jonli qatlamlar asl renderga mosligini tekshiradi: python3 scripts/render/check.py [kalit ...]

Ilova posterni emas, yorug'lik qatlamlaridan (avif) yig'ilgan jonli tasvirni ko'rsatadi. Bu yerda shader
hisobi aynan takrorlanadi va poster bilan solishtiriladi: rang xatosi (97-foizlik) va yo'qolgan yorug' nuqta."""
import glob, json, os, re, sys
from multiprocessing import Pool

import numpy as np
from PIL import Image

R = os.path.dirname(os.path.abspath(__file__))
ART = os.environ.get("ART_OUT", f"{R}/../../public/art")
META = os.environ.get("META_OUT", f"{R}/meta")
src = open(f"{R}/run.py", encoding="utf8").read()
ns = {"np": np}
exec("\n".join(re.findall(r"(?m)^A[12] = .*$", src)) + "\n" + re.search(r"(?ms)^def tonemap\(.*?(?=^def )", src).group(0), ns)
im = lambda p: np.asarray(Image.open(p).convert("RGB"), np.float32) / 255


def live(k):
    """Shader bilan bir xil yig'ish (hamma yorug'lik to'liq yongan holat)"""
    d = json.load(open(f"{META}/{k}.json"))
    f = k.replace("#", "_")
    G = d.get("g", 2.4)
    a = im(f"{ART}/{f}.avif")
    H = a.shape[0] // len(d["s"])
    W = a.shape[1]
    full = sum(a[i * H : (i + 1) * H] ** G * s for i, s in enumerate(d["s"]))
    if d["m"]:
        b = im(f"{ART}/{f}.d.avif")
        h = b.shape[0] // d["n"]
        up = lambda x: np.asarray(Image.fromarray(x.copy()).resize((W, H), Image.BILINEAR))
        hue = np.stack([up(b[d["cr"] * h : (d["cr"] + 1) * h, :, i]) for i in range(3)], -1) ** 2 * 3 if "cr" in d else 1
        for c, s, t in d["m"].values():
            full = full + (up(b[(1 + c // 3) * h : (2 + c // 3) * h, :, c % 3]) ** G * s)[..., None] * np.array(t, np.float32) * hue
    return ns["tonemap"](full.astype(np.float32)) * 255, np.asarray(Image.open(f"{ART}/{f}.webp").convert("RGB").resize((W, H)), np.float32)


def score(k):
    a, p = live(k)
    h, w = a.shape[:2]
    f = lambda z: np.asarray(Image.fromarray(z.astype(np.uint8)).resize((w // 6, h // 6), Image.BOX), np.float32)
    D = f(a) - f(p)
    c = np.abs(D - D.mean(-1, keepdims=True)).max(-1)
    return k, round(float(np.percentile(c, 97)), 1), round(float(np.sort(-D.min(-1).ravel())[-4]))


if __name__ == "__main__":
    ks = sys.argv[1:] or sorted(os.path.basename(p)[:-5] for p in glob.glob(f"{META}/*.json"))
    with Pool(max(1, (os.cpu_count() or 2) // 2)) as P:
        o = sorted(P.map(score, ks), key=lambda x: -x[1] - x[2] / 6)
    for k, c, m in o:
        if c > 7 or m > 36:
            print(f"{k}: rang {c}, yo'qolgan yorug'lik {m}")
    print(len(o), "sahna, o'rtacha rang xatosi", round(float(np.mean([x[1] for x in o])), 2))
