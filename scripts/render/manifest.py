"""Sahna metama'lumotlarini bitta manifestga yig'adi: python3 scripts/render/manifest.py
scripts/render/meta/*.json  ->  src/live/manifest.json (dvigatel uchun), src/live/tint.json (surat yuklanguncha fon rangi)"""
import glob, json, os

R = os.path.dirname(os.path.abspath(__file__))
KNOWN = {"steam", "ray", "cloud", "stars", "hor", "water", "wind", "rain", "heat", "mist", "ring", "dust", "spark", "birds", "leaf", "drop", "ember", "rainbow", "bubble"}
KEEP = {"w", "h", "s", "c", "m", "n", "g", "cr", "fl", "L", "T", "cam", "fz", "fx0", "vig", "fx"}
out = {}
tint = {"m-mushaf-k": "3a120a"}  # mushaf kartochkasi: ilovaning o'zidan olingan kadr
for f in sorted(glob.glob(f"{R}/meta/*.json")):
    k = os.path.basename(f)[:-5]
    if k.endswith(".p"):  # 360° atrof ma'lumoti — pastda o'z sahnasiga qo'shiladi
        continue
    src = json.load(open(f))
    tint[k] = src["bg"].lstrip("#")
    m = {a: b for a, b in src.items() if a in KEEP}
    fx = {a: b for a, b in (m.get("fx") or {}).items() if a in KNOWN and b not in (None, 0, [], {})}
    if "mist" in fx and len(fx["mist"]) > 2 and isinstance(fx["mist"][2], list):
        fx["mist"] = [fx["mist"][0], fx["mist"][1], 0.1, fx["mist"][2]]
    if "steam" in fx:
        fx["steam"] = [s for s in fx["steam"] if s]
    m["fx"] = fx
    # faqat kerakli yorug'lik guruhlari
    gr = set(m["c"]) | set(m["m"])
    m["L"] = {a: b for a, b in (m.get("L") or {}).items() if a in gr}
    m["fl"] = [[round(x, 3) if isinstance(x, float) else x for x in q] for q in m["fl"]]
    pf = f"{R}/meta/{k}.p.json"
    a = f"{R}/../../public/art/{k.replace('#', '_')}"
    if os.path.exists(pf) and os.path.exists(a + ".p.avif") and os.path.exists(a + ".q.avif"):
        q = json.load(open(pf))
        m["v"] = [round(x, 4) for x in q["v"]]
        m["p"] = {"s": round(q["s"], 3), "g": q["g"], "n": q["n"], "l": q["l"], **({"b": q["b"]} if "b" in q else {})}
    out[k] = m
p = f"{R}/../../src/live/manifest.json"
json.dump(out, open(p, "w"), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
json.dump(tint, open(f"{R}/../../src/live/tint.json", "w"), separators=(",", ":"), sort_keys=True)
print(len(out), "sahna,", sum("p" in m for m in out.values()), "tasi 360°,", os.path.getsize(p) // 1024, "KB")
