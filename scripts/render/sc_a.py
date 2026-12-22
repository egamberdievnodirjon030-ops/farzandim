"""Uyg'onish, tong, tahajjud"""
from props import *


@scene("uygonish-duosi")
def _():
    room(3.6, 3.0, 2.6, right=[(1.5, 0.95, 0.85, 1.15, 0.35)], back=[(-0.9, 1.0, 0.4, 0.6, 0.4)])
    niche_fill(-0.9, 1.0, 3.0, 0.4, 0.6)
    window(1.8, 1.5, 0, 0.85, 1.15)
    window(1.98, 0.95, 1.5, 0.85, 1.15, side="right")
    T(bed(1.0, 1.9), (0.1, 1.55, 0.01), (0, 0, 82))
    T(mat_rug("kilim1", 1.6, 1.0), (0.2, 0.35, 0.01), (0, 0, 3))
    T(jug(0.24, "buff"), (-0.9, 3.1, 1.0))
    T(cup(fill="water"), (-1.15, 1.0, 0.01))
    sun(24, 93, 24, "#ffc27a", 0.6, "sun")
    area((1.7, 1.5, 1.6), (0, 1.5, 0.3), 0.8, 22, "#ffd9ac", "sun")
    world("#a4adba", 0.3)
    camera((-0.75, -1.35, 1.35), (0.05, 1.7, 0.55), 30, (0, 1.5, 0.3), 8)
    return dict(fit="bed", key=0.17, L=dict(sun=RISE), fx=dict(dust=1.0))


@scene("uygonish-poklik")
def _():
    table("stone")
    T(bowl(0.13, 0.075, "brown"), (-0.02, 0, 0))
    T(liquid(0.115, 0.046, "water"), (-0.02, 0, 0))
    st_ = stone("#8d8172", "#cdbfa9", 4)
    box(0.34, 0.2, 0.42, st_, 0.014, (-0.02, 0.32, 0.21))
    tarnov(-0.02, 0.23, 0.29, 0.17, 0.034, 0.29 - 0.047, st_, 0.0065)
    T(jug(0.26, "red"), (0.26, 0.1, 0.0), (0, 0, 205))
    drops(50, lambda r: (r.gauss(-0.02, 0.17), r.gauss(-0.02, 0.13)), 0, 0.0012, 0.005)
    puddle(0.07, 2).location = (-0.23, -0.1, 0.001)
    T(folded(0.2, 0.14, 2, fabric("#f7f2e6"), 0.012), (-0.3, 0.17, 0), (0, 0, 18))
    back_wall(0.9, mudplaster())
    gobo_sun(26, 62, 11, "#ffcf96", tgt=(0, 0.2, 0.0), dist=1.2)
    world("#c2cad2", 0.5)
    camera((-0.14, -0.95, 0.44), (0.04, 0.08, 0.13), 50, (0, 0, 0.06), 5)
    return dict(fit="jug bowl tarnov", key=0.2, fx=dict(water=1.0, drop=[[0.47, 0.42, 0.61, 1.9, 5]], ray=[0.98, 0.0, 0.12, 1.5]))


@scene("uygonish-poklik#1")
def _():
    win_wall(wx=0.42, wz=0.62, ww=0.72, wh=1.0, y=1.0)
    box(5, 2.4, 0.08, stone("#8b7f70", "#c2b5a1", 1.6), 0.01, (0, 0.2, 0.42))
    T(bowl(0.17, 0.1, m=metal("#b0713a", 0.3, 0.25, 0.5)), (-0.16, 0.12, 0.46))
    T(liquid(0.155, 0.07, "water"), (-0.16, 0.12, 0.46))
    drops(60, lambda r: (r.gauss(-0.16, 0.24), r.gauss(0.05, 0.16)), 0.46, 0.0014, 0.006)
    T(jug(0.27, "brown"), (0.3, 0.32, 0.46), (0, 0, 130))
    sun(20, -14, 17, "#ffc98a", 0.6, "sun")
    world("#c2cad2", 0.55)
    camera((-0.05, -1.0, 1.0), (0.08, 0.5, 0.72), 40, (-0.16, 0.12, 0.5), 4)
    return dict(fit="jug bowl", key=0.17, L=dict(sun=[0, 0.25, 0.5, 1, 0.85, 1, 1, 0.25]), T=12,
                fx=dict(water=1.0, drop=[[0.36, 0.42, 0.66, 1.5, 6], [0.31, 0.4, 0.67, 2.3, 5], [0.41, 0.4, 0.65, 3.1, 5]], ray=[0.66, 0.2, 0.2, 1.6, [1, .8, .55], "sun"],
                        steam=[[0.62, 0.62, 0.55, 0.7, [0.035, 0.03, 0.035], [0, 0.9, 0.25, 0.9, 0.55, 0, 1, 0]]]))


@scene("miswak")
def _():
    table("dark")
    T(cloth_drape(0.44, 0.34, fabric("#e9e0cd", None, 220), 0.006, 3), (0.02, 0.0, 0), (0, 0, 8))
    T(miswak(0.17, 0.0072, 1), (-0.1, -0.03, 0.013), (0, 0, 18))
    T(miswak(0.15, 0.0062, 5), (-0.06, 0.05, 0.013), (0, 0, 8))
    T(cup(0.034, 0.07, "buff", fill="water"), (0.16, 0.1, 0.008))
    T(oil_lamp(power=7, s=1.0), (-0.21, 0.17, 0), (0, 0, -18))
    back_wall(0.9, mudplaster())
    gobo_sun(40, -60, 1.3, "#a9c4ff", tgt=(0.05, 0.05, 0), dist=1.1)
    night_amb(0.18, 1.2)
    camera((0.06, -0.52, 0.26), (0.0, 0.04, 0.03), 55, (0.0, 0.0, 0.015), 4)
    return dict(fit="lamp miswak cup", key=0.095, L=dict(fire="f"), fx=dict(dust=0.4))


@scene("miswak#1")
def _():
    table("stone")
    T(rock_like(0.17, None, (0, 0.03, 0.0), 3, stone("#a89b88", "#dcd0bb", 3), 0.32), (0, 0.03, -0.015))
    T(miswak(0.19, 0.0085, 2), (-0.095, -0.0, 0.041), (0, 0, 9))
    drops(70, lambda r: (r.gauss(0, 0.14), r.gauss(-0.06, 0.06)), 0.0, 0.0012, 0.005)
    arabic("مَطْهَرَةٌ لِلْفَمِ مَرْضَاةٌ لِلرَّبِّ", 0, (0.0, 0.42, 0.21), width=0.62, depth=0.01, bev=0.001, m=metal("#f2c873", 0.34, 0.04, 0.12, "#a9742c"))
    area((-0.28, 0.02, 0.44), (0.05, 0.44, 0.2), 0.22, 4.2, "#ffe6bd")
    area((0.3, -0.1, 0.5), (0, 0.44, 0.2), 0.3, 2.4, "#ffe6bd")
    back_wall(0.44, lime("#d8c9ac", 2, 0.5))
    noor((0.12, -0.15, 1.3), (0, 0.0, 0.03), 16, 0.16, "#ffe9bf", "noor", 34)
    area((-1.3, 0.1, 0.9), (0, 0.1, 0), 0.7, 14, "#ffd9a6")
    world("#b3bcc6", 0.32)
    camera((0.05, -0.62, 0.27), (0.0, 0.1, 0.1), 50, (0.02, 0.0, 0.05), 9)
    return dict(fit="miswak", key=0.16, L=dict(noor=PULSE), fx=dict(spark=[[0.5, 0.62, 0.35, 12, "255,226,160", PULSE, 0.5]]))


@scene("miswak#2")
def _():
    table("lime", "#ddd0b8")
    T(mat_rug("mat1", 0.62, 0.98, 0.004), (0, 0.1, 0.0), (0, 0, 90))
    cols = ["#7f9cff", "#fff2d6", "#ffd08a", "#ff9254", "#7d8dff"]
    for i in range(5):
        a = -34 + 17 * i
        x = math.sin(math.radians(a)) * 0.5
        y = math.cos(math.radians(a)) * 0.5 - 0.43
        T(miswak(0.16, 0.0075, i + 1), (x * 0.68, y - 0.06, 0.014), (0, 0, 90 - a))
        spot((x * 1.15, y + 0.12, 0.62), (x * 0.86, y + 0.02, 0.0), 5.4, cols[i], 27, 0.8, 0.04, "p%d" % i)
    area((-1.2, 0.2, 1.1), (0, 0.1, 0), 0.8, 3.2, "#ffe7c6")
    world("#6f81a3", 0.2)
    camera((0, -0.5, 0.62), (0, 0.075, 0.0), 45, (0, 0.05, 0.01), 7)
    return dict(fit="miswak", key=0.13, T=15, L={"p%d" % i: seq(5, i, 1, 0.06) for i in range(5)})


@scene("niyat")
def _():
    room(3.4, 2.4, 2.6, back=[(0.0, 0.62, 0.95, 1.05, 0.4)])
    niche_fill(0.0, 0.62, 2.4, 0.95, 1.05, lime("#e2cfa9", 1, 0.5))
    T(oil_lamp(power=16, s=1.7), (0.0, 2.5, 0.62), (0, 0, 205))
    arabic("إِنَّمَا الْأَعْمَالُ بِالنِّيَّاتِ", 0, (0.0, 2.6, 1.2), width=0.72, depth=0.012, bev=0.0012)
    T(mat_rug("mat4", 0.8, 1.2), (0, 1.35, 0.004), (0, 0, 0))
    area((-1.4, -0.4, 2.2), (0, 2, 0.8), 1.0, 9, "#8fb0ea")
    world("#33456b", 0.32)
    camera((0.0, 0.5, 1.0), (0, 2.5, 0.98), 42, (0, 2.5, 0.9), 5.6)
    return dict(fit="lamp", key=0.12, L=dict(fire=dict(k=[0, 0.0, 0.18, 0.0, 0.3, 1, 0.9, 1, 1, 0], f=0.8)), T=13, fx=dict(dust=0.5))


@scene("tong-zikrlari")
def _():
    win_wall(wx=-0.42, wz=0.55, ww=0.78, wh=1.1, y=1.1)
    box(5, 2.6, 0.08, wood("#4e3019", "#93653a", 1.1, "X", 0.5, 0.25), 0.006, (0, 0.2, 0.36))
    T(mushaf_on_rehal(1.0, TEX + "/muavvizat.png", TEX + "/quran_l.png"), (-0.05, 0.12, 0.4), (0, 0, 8))
    for i, (x, y) in enumerate(((0.24, 0.3), (0.36, 0.16), (0.44, -0.02))):
        T(oil_lamp(power=4.2, s=0.8, lit="k%d" % i), (x, y, 0.4), (0, 0, 190 + i * 14))
    T(beads(loop(0.06, 0.042)), (-0.32, -0.03, 0.402), (0, 0, 30))
    sun(16, -24, 9, "#ffb877", 0.7)
    world("#8398bf", 0.42)
    camera((0.06, -0.78, 0.98), (0.05, 0.25, 0.55), 42, (0, 0.1, 0.5), 5)
    return dict(fit="mushaf lamp", key=0.145, T=12, L={"k%d" % i: dict(k=seq(3, i, 1, 0.0), f=0.7) for i in range(3)}, fx=dict(dust=0.6))


@scene("sayyidul-istigfor")
def _():
    m = light("morning", warm=(4, "#ffd79a", 0.5, 8, 6), sun=(34, -128, 6, "#ffe0b0", 0.6))
    meadow(y0=4.9, y1=15, x=4.5, n=16000, h=0.2, flowers=60)
    T(grid(12, 7.2, 300, 200, lambda x, y: (fbm(x * 1.2, y * 1.2, 4, 3) - 0.5) * 0.06 + 0.02, sand("#9c7648", "#cda775", 0.12, 1.6)), (0, 1.1, 0.03))
    w = wallpiece(16, 3.2, mudplaster(), [(0, 0.0, 1.9, 2.55, 0.42)], t=0.55, n=60)
    T(w, (0, 4, -0.1))
    T(arch_frame(1.98, 2.6, 0.12, 0.1, stone("#a99a83", "#d9ccb5", 2), 0.42), (0, 3.98, -0.1))
    wd = wood("#3f2716", "#74502f", 1, "Z", 0.6, 0.4)
    for s in (-1, 1):
        T(plank_door(0.95, 2.3, wd), (s * 0.95, 4.5, 0.0), (0, 0, 82 if s < 0 else 98))
    tree(3.0, (-1.0, 9, 0), 1.1, 3, fruit=plain("#d9861e", 0.4, sss=0.3), nfruit=46)
    tree(3.2, (1.7, 11, 0), 1.2, 6, blossom=("#f6dfe2", 260, 1.5))
    palm(6, 28, (0.4, 16, 0), 3, 1, seed=4)
    area((-1.5, 7.5, 3.6), (0, 6, 0.0), 2.2, 160, "#ffe2a8", "noor", spread=100)
    stones(70, -4, 4, 0, 3.6, 0.01, 0.05)
    for sx in (-1, 1):
        bush(0.42, (sx * 1.75, 3.55, 0.2), 3 + sx, n=1500)
    camera((0.35, -0.6, 1.45), (0.0, 5, 1.42), 32, (0, 4.4, 1.3), 8)
    return merge(m, key=0.2, L=dict(noor=PULSE), fx=dict(wind=0.8, birds=[0.16, 5, 0.8], ray=[0.5, 0.28, 0.32, 1.7, [1, .85, .55], "noor"], spark=[[0.5, 0.72, 0.18, 14, "255,228,160", PULSE, 0.45]]))


@scene("bismillahillaziy")
def _():
    table("clay", sz=4)
    T(shield(0.26), (-0.17, 0.06, 0.255), (72, 0, 22))
    T(oil_lamp(power=10, s=1.3), (0.16, 0.12, 0), (0, 0, 215))
    arabic("بِسْمِ اللهِ", 0, (0.36, 0.585, 0.4), width=0.4, depth=0.012, bev=0.0012)
    back_wall(0.6, mudplaster("#9b7449", "#c6a173"))
    night_amb(0.25, 6, "#7f9fd0", (-1.8, -0.6, 1.4))
    camera((0.12, -1.05, 0.42), (0.04, 0.12, 0.23), 46, (0.05, 0.1, 0.15), 5)
    return dict(fit="shield lamp", key=0.1, L=dict(fire="f"), fx=dict(dust=0.4, leaf=[7, "rgba(120,88,52,.8)"], mist=[0.42, 0.86, 0.22, [0.2, 0.15, 0.1]]))


@scene("tahlil-100")
def _():
    table("wood")
    pts = []
    for i in range(46):
        t = i / 45
        a = t * 4.3 * math.pi + 0.6
        q = 0.05 + 0.135 * t
        pts.append((math.cos(a) * q * 1.18, math.sin(a) * q * 0.86, 0))
    beads(pts, 100, 0.0066, plain("#7a4420", 0.24, bump=0.4, bs=160, coat=0.7), closed=False, split=(33, 66, 99), m2=metal("#d6a549", 0.22, 0.02, 0.1))
    arabic("لا إله إلا الله", 0, (0.0, 0.445, 0.115), width=0.46, depth=0.012, bev=0.0012)
    back_wall(0.46, lime("#dccba9", 1.4, 0.5))
    gobo_sun(30, 70, 13, "#ffd59b", tgt=(0, 0.02, 0), dist=1.2, w=0.4, h=0.55, g="sun")
    area((-1.2, -0.6, 1.2), (0, 0, 0), 0.8, 6, "#ffe9cc")
    world("#bfc8d0", 0.34)
    camera((0.0, -0.58, 0.46), (0, 0.06, 0.03), 46, (0, 0.0, 0.01), 6)
    return dict(fit="beads", key=0.18, L=dict(sun=[0, 0.4, 0.4, 1, 0.8, 1, 1, 0.4]), fx=dict(dust=0.8, spark=[[0.5, 0.6, 0.6, 16, "255,220,150", [0, 0.2, 0.5, 1, 1, 0.2], 0.4]]))


@scene("erta-boshlash")
def _():
    m = light("fajr")
    sun(7, 62, 5.4, "#ffae66", 1.0, "sun")
    ground()
    village("win")
    H(-3.2, 8, 4.6, 4, 3.0, 14, 1, open_=80, lit="win", windows=1)
    H(4.6, 12, 4.6, 3.6, 2.8, -12, 4, lit="win")
    P(2.6, 7.4, 5.6, 4, 2)
    for i, (x, y) in enumerate(((-0.6, 5.2), (0.1, 5.5), (-0.2, 4.6))):
        put(T(basket(0.24, 0.2), None, None), x, y, 0.0)
    put(dates(60, 0.19, 3, layers=3), -0.6, 5.2, 0.13)
    put(T(jug(0.6, "red")), 0.75, 5.3)
    put(T(jug(0.5, "buff")), 1.15, 5.0)
    put(T(folded(0.6, 0.45, 5, fabric("#8a3b2c"), 0.05)), -1.4, 4.7, 0, (0, 0, 14))
    stones(90, -8, 8, 0.6, 11)
    camera((0.3, -0.7, 1.35), (0.1, 8, 1.75), 31, (0, 5.5, 0.6), 8)
    return merge(m, fit="jug basket", key=0.17, T=16, L=dict(win=[0, 1, 0.35, 1, 0.65, 0.12, 0.85, 0.12, 1, 1], sun=[0, 0, 0.2, 0, 0.62, 1, 0.86, 1, 1, 0]), fx=dict(birds=[0.2, 6, 0.8], wind=0.7))


@scene("bomdoddan-keyin-otirish")
def _():
    hall(3, 4)
    sun(15, 74, 21, "#ffbd78", 0.7, "sun")
    world("#a9b4c4", 0.5)
    T(mushaf_on_rehal(1.4), (0.55, 2.0, 0.01), (0, 0, -20))
    T(beads(loop(0.1, 0.07), r=0.008), (0.05, 1.75, 0.01))
    camera((-0.75, 0.5, 0.85), (0.35, 5, 1.1), 27, (0.4, 2.1, 0.4), 7)
    return dict(fit="mushaf", key=0.15, T=18, L=dict(fire="f", sun=[0, 0, 0.5, 1, 0.85, 1, 1, 0]), fx=dict(dust=1, ray=[1.0, 0.2, 0.22, 1.2, [1, .78, .5], "sun"]))


@scene("zuho-namozi")
def _():
    m = light("morning", sun=(38, 122, 6.8, "#ffe3b6", 0.5), key=0.24)
    yard()
    T(wallpiece(14, 2.7, mudplaster("#c09a6c", "#e2c69b"), [(-1.55, 0.95, 0.5, 0.75, 0.35)], n=60), (0, 5.6, 0))
    window(-1.55, 0.95, 5.6, 0.5, 0.75)
    P(4.3, 3.2, 4.6, 6, 5, 30)
    T(mat_rug("mat1", 1.0, 1.6, 0.008), (0.25, 3.0, 0.012), (0, 0, 5))
    T(sandal(), (-0.55, 2.15, 0.0), (0, 0, 8), 1.05)
    T(sandal(right=False), (-0.7, 2.17, 0.0), (0, 0, 3), 1.05)
    T(jug(0.5, "red"), (-2.4, 4.9, 0))
    T(jug(0.36, "buff"), (-1.95, 4.75, 0))
    camera((0.1, -0.5, 1.6), (0.1, 4, 0.95), 31, (0.2, 3, 0.2), 9)
    return merge(m, fit="rug sandal", fx=dict(wind=1.0, leaf=[3, "rgba(150,140,70,.8)"]))


@scene("zuho-namozi#1")
def _():
    niche_wall([(-0.78, 0.5, 0.6, 0.95, 0.4), (0, 0.5, 0.6, 0.95, 0.4), (0.78, 0.5, 0.6, 0.95, 0.4)], 4.4, 2.4, y=0.6)
    T(plate(0.15, 0.03, "white"), (-0.78, 0.72, 0.5))
    T(dates(12, 0.075, 2, layers=3), (-0.78, 0.72, 0.506), None, 1.15)
    T(cup(0.042, 0.095, "buff", fill="water"), (-0.62, 0.66, 0.5))
    T(mat_rug("mat3", 0.5, 0.86, 0.004), (0.0, 0.82, 0.93), (82, 0, 0))
    moonball((0.78, 0.86, 1.13), 0.085, (0.78, 0.5, 0.36), 2.4, "n2")
    T(oil_lamp(power=5, lit="n2", s=1.15), (0.78, 0.72, 0.5), (0, 0, 215))
    for i, (x, c) in enumerate(((-0.78, "#ffdca8"), (0.0, "#ffd08a"))):
        spot((x + 0.06, 0.1, 1.72), (x, 0.78, 0.62), 22, c, 34, 0.7, 0.05, "n%d" % i)
    area((-1.6, -1.0, 2.0), (0, 0.6, 0.9), 1.0, 11, "#a9c0ea")
    world("#465b85", 0.3)
    camera((0, -1.55, 1.05), (0, 0.7, 0.95), 42, (0, 0.65, 0.8), 7)
    return dict(fit="plate cup lamp", key=0.115, T=13, L={"n%d" % i: seq(3, i, 1, 0.05) for i in range(3)}, fx=dict(dust=0.3))


@scene("tahajjud")
def _():
    room(3.6, 3.0, 2.6, m=lime("#d9ccb2", 1, 0.5), back=[(-0.35, 0.9, 0.95, 1.3, 0.38)])
    window(-0.35, 0.9, 3.0, 0.95, 1.3)
    T(mat_rug("mat1", 0.95, 1.5, 0.008), (0.1, 1.25, 0.01), (0, 0, 6))
    T(beads(loop(0.09, 0.06), r=0.0075), (0.72, 1.1, 0.01))
    T(mushaf_on_rehal(1.1), (-0.95, 1.55, 0.0), (0, 0, 24))
    sun(36, -10, 1.15, "#b9d0ff", 0.5, "moon")
    starsky(0.5)
    T(oil_lamp(power=2.4, s=1.1), (0.95, 2.1, 0.0), (0, 0, 200))
    camera((0.35, -1.0, 1.15), (0.0, 2.6, 0.95), 29, (0, 1.5, 0.3), 7)
    return dict(fit="mushaf lamp", key=0.062, T=18, L=dict(moon=[0, 0.5, 0.4, 1, 0.75, 1, 1, 0.5], fire="f"), fx=dict(stars=1.0, hor=0.9, dust=0.7, ray=[0.42, 0.1, 0.05, 1.6, [.6, .75, 1], "moon"]))


@scene("tahajjud#1")
def _():
    m = light("isha")
    ground()
    village(None, 3)
    H(0.4, 9.5, 4.4, 4, 3.0, -4, 1, lit="win", windows=1)
    H(-6.2, 12, 4.4, 4, 2.7, 14, 4)
    H(6.8, 13, 4.4, 4, 3.1, -12, 7)
    P(-2.9, 8.2, 6.2, 4, 3)
    P(4.2, 10.6, 5.2, 5, 8)
    spot((0.6, 7.0, 14), (0.9, 7.2, 0), 2600, "#dfe9ff", 26, 1.0, 0.5, "noor")
    stones(70, -8, 8, 1, 10)
    camera((0.6, -2.0, 1.4), (0.8, 9, 3.0), 28, (0, 9, 1.5), 8)
    return merge(m, key=0.05, T=16, L=dict(win="f", noor=[0, 0.05, 0.4, 1, 0.75, 1, 1, 0.05]), fx=dict(wind=0.4, ray=[0.55, -0.25, 0.32, 0.9, [.75, .85, 1], "noor"], spark=[[0.62, 0.6, 0.05, 14, "255,214,140", [0, 1], 0.5]]))
