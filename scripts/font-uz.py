"""Literata shriftida o'zbekcha belgilar (ʻ U+02BB, ʼ U+02BC) oldingi harfga yopishib qoladi:
"gʻ" da belgi g ning quloqchasi ustiga tushadi. Shu ikki belgi atrofidagi bo'shliqni kengaytiramiz.
  python3 scripts/font-uz.py   (fonttools va brotli kerak)"""
import copy

from fontTools.ttLib import TTFont

SRC = "node_modules/@fontsource-variable/literata/files/literata-latin-opsz-normal.woff2"
OUT = "src/fonts/literata-uz.woff2"
f = TTFont(SRC)
cmap, glyf, hmtx = f.getBestCmap(), f["glyf"], f["hmtx"]
upm = f["head"].unitsPerEm
_ = f["gvar"].variations, f["HVAR"].table if "HVAR" in f else None  # yangi glif qo'shishdan oldin to'liq o'qib olinadi
# tutuq belgisi tirnoq bilan bitta glifdan foydalanishi mumkin — nusxasini ajratamiz
for cp in (0x02BB, 0x02BC):
    # U+02BB shriftda eni 0 qilib chizilgan (harf ustiga tushadi) — shakli bir xil bo'lgan ‘ (U+2018) dan olamiz
    old = cmap[0x2018 if cp == 0x02BB else cp]
    new = f"uz{cp:04X}"
    glyf.glyphs[new] = copy.deepcopy(glyf[old])
    f.setGlyphOrder(f.getGlyphOrder() + [new])
    glyf.glyphOrder = f.getGlyphOrder()
    if "gvar" in f:
        f["gvar"].variations[new] = copy.deepcopy(f["gvar"].variations.get(old, []))
    adv, lsb = hmtx[old]
    g = glyf[new]
    dx, extra = (round(upm * 0.02), round(upm * 0.02))
    if g.isComposite():
        for c in g.components:
            c.x += dx
    else:
        g.coordinates.translate((dx, 0))
    g.recalcBounds(glyf)
    hmtx[new] = (adv + dx + extra, lsb + dx)
    if "HVAR" in f and f["HVAR"].table.AdvWidthMap:
        m = f["HVAR"].table.AdvWidthMap.mapping
        m[new] = m[old]
    for t in f["cmap"].tables:
        if cp in t.cmap:
            t.cmap[cp] = new
    print(f"U+{cp:04X}: {old} -> {new}, eni {adv} -> {adv + dx + extra} (upm {upm})")
for t in ("vmtx", "vhea", "VVAR"):  # vertikal yozuv jadvallari kerak emas
    if t in f:
        del f[t]
f.flavor = "woff2"
f.save(OUT)
