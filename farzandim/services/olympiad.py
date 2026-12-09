"""Olimpiada darajasidagi fikrlash masalalari (Kenguru va Prezident maktablari imtihoni uslubida) — o'yin shaklida.

Har bir sinf uchun alohida kurs: rasmli masalalar oson / o'rtacha / qiyin darajada, 3–4-sinflar uchun haqiqiy
imtihonga o'xshash «Fikrlash testi» (10 oson + 5 o'rtacha + 5 qiyin).

Javoblar qo'lda yozilmaydi: har bir masala o'z sonlaridan **hisoblanadi** (rasm ham shu sonlardan chiziladi), shuning
uchun shart, rasm va javob doim bir-biriga mos. ``tests/test_olympiad.py`` hamma javobni boshqa usul bilan
(to'liq saralash) qayta tekshiradi.

    python -m farzandim olimpiada    # mavjud bazaga shu kurslarni qo'shish (bir marta)
"""
from __future__ import annotations

import itertools
import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
from functools import lru_cache

from . import grading as G
from . import olympiad_art as ART

log = logging.getLogger(__name__)
MARK = "olympiad_seeded"
WEEKDAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]
CW, CCW = "soat mili bo'yicha", "soat miliga teskari"


# =================================================================================== masala
@dataclass
class Q:
    key: str
    title: str
    kind: str                      # single | multiple | short | order | gaps
    answer: object                 # single: variant matni; multiple: variantlar ro'yxati; short: son/matn
    options: list = field(default_factory=list)
    level: int = 1                 # 1 oson · 2 o'rtacha · 3 qiyin
    topic: str = "mantiq"
    hint: str = ""
    explain: str = ""
    art: str | None = None         # SVG rasm
    extra: list = field(default_factory=list)  # tartiblash / bo'sh joy uchun chalg'ituvchi so'zlar

    def problems(self) -> list[str]:
        out = []
        opts = [str(o) for o in self.options]
        if self.kind in ("single", "multiple"):
            if len(set(opts)) != len(opts) or len(opts) < 2:
                out.append("variantlar takrorlangan yoki kam")
            need = [self.answer] if self.kind == "single" else list(self.answer)
            for a in need:
                if str(a) not in opts:
                    out.append(f"javob {a!r} variantlar ichida yo'q")
        if self.level not in G.LEVELS:
            out.append("qiyinlik noto'g'ri")
        if "\n" in self.title:
            out.append("savol bir qatorda bo'lishi kerak")
        return out

    def text(self) -> str:
        """«Matndan import» formatida (``grading.parse_tasks``)."""
        lines = [f"? {self.title}"]
        if self.kind == "single":
            lines.append(f"+ {self.answer}")
            lines += [f"- {o}" for o in self.options if str(o) != str(self.answer)]
        elif self.kind == "multiple":
            good = {str(a) for a in self.answer}
            lines += [f"{'+' if str(o) in good else '-'} {o}" for o in self.options]
        elif self.kind == "short":
            lines.append(f"= {self.answer}")
        elif self.kind == "order":
            lines.append(f"> {self.answer}")
        elif self.kind == "gaps":
            lines.append(f"~ {self.answer}")
        if self.extra:
            lines.append("! " + ", ".join(str(x) for x in self.extra))
        if self.explain:
            lines.append(f"* {self.explain}")
        lines += [f"@ {self.topic}", f"^ {G.LEVELS[self.level]}"]
        if self.hint:
            lines.append(f"% {self.hint}")
        return "\n".join(lines)


# =================================================================================== yechuvchilar
def count_numbers(digits: int, pred) -> list[int]:
    lo, hi = 10 ** (digits - 1), 10 ** digits
    return [n for n in range(lo, hi) if pred([int(ch) for ch in str(n)])]


def first_common(a: int, b: int) -> int:
    return next(k for k in range(1, a * b + 1) if k % a == 0 and k % b == 0)


def pyramid_rows(bottom: list[int]) -> list[list[int]]:
    rows = [list(bottom)]
    while len(rows[0]) > 1:
        rows.insert(0, [x + y for x, y in zip(rows[0], rows[0][1:])])
    return rows


def pyramid_solve(shown: list[list], limit: int = 60) -> int:
    """shown — yuqoridan pastga; son, "" yoki "?". Pastki qatordagi noma'lumlarni saralab, «?» ni topadi."""
    bottom = shown[-1]
    unknown = [i for i, v in enumerate(bottom) if not isinstance(v, int)]
    found = set()
    for vals in itertools.product(range(limit + 1), repeat=len(unknown)):
        b = list(bottom)
        for i, v in zip(unknown, vals):
            b[i] = v
        full = pyramid_rows(b)
        if all(not isinstance(s, int) or s == f for rs, rf in zip(shown, full) for s, f in zip(rs, rf)):
            found |= {f for rs, rf in zip(shown, full) for s, f in zip(rs, rf) if s == "?"}
    if len(found) != 1:
        raise ValueError(f"piramida javobi yagona emas: {found}")
    return found.pop()


def gear_turn(i: int) -> str:
    """1-g'ildirak soat mili bo'yicha; qo'shnilar teskari aylanadi."""
    return CW if i % 2 == 1 else CCW


def snail_day(depth: int, up: int, down: int) -> int:
    pos, day = 0, 0
    while True:
        day += 1
        pos += up
        if pos >= depth:
            return day
        pos -= down


def bottles_total(bought: int, need: int) -> int:
    drunk, full, empty = 0, bought, 0
    while full:
        drunk += full
        empty += full
        full, empty = divmod(empty, need)
    return drunk


def weigh_values(weights: list[int]) -> set[int]:
    """Toshlarni ikkala pallaga ham qo'yish mumkin: o'lchanadigan butun og'irliklar."""
    out = set()
    for signs in itertools.product((-1, 0, 1), repeat=len(weights)):
        v = sum(s * w for s, w in zip(signs, weights))
        if v > 0:
            out.add(v)
    return out


def coin_ways(total: int, coins: list[int]) -> int:
    ways = [1] + [0] * total
    for c in coins:
        for s in range(c, total + 1):
            ways[s] += ways[s - c]
    return ways[total]


def min_largest(total: int, kids: int) -> int:
    """``total`` ni ``kids`` ta har xil musbat songa bo'lganda eng kattasi kamida nechaga teng."""
    for top in range(kids, total + 1):
        if any(sum(c) == total for c in itertools.combinations(range(1, top + 1), kids) if max(c) == top):
            return top
    raise ValueError("bo'lib bo'lmaydi")


def nim_first(n: int, k: int, misere: bool = False) -> int | None:
    """1..k ta tosh olinadi; ``misere`` — oxirgi toshni olgan yutqazadi. Yutish uchun birinchi yurish (yoki None)."""
    @lru_cache(None)
    def wins(m: int) -> bool:  # navbatdagi o'yinchi yutadimi
        if m == 0:
            return misere  # oddiy o'yinda oldingi o'yinchi oxirgisini oldi — navbatdagi yutqazdi
        return any(not wins(m - t) for t in range(1, min(k, m) + 1))
    good = [t for t in range(1, min(k, n) + 1) if not wins(n - t)]
    return good[0] if len(good) == 1 else (None if not good else -1)


def tilings(n: int) -> int:
    a, b = 1, 1
    for _ in range(n - 1):
        a, b = b, a + b
    return b


def cubes_min(front: list[int], side: list[int]) -> int:
    assert max(front) == max(side)
    common = sum(v * min(front.count(v), side.count(v)) for v in set(front))
    return sum(front) + sum(side) - common


def cubes_max(front: list[int], side: list[int]) -> int:
    return sum(min(f, s) for f in front for s in side)


def bridge_time(times: list[int]) -> int:
    """Ko'prikdan fonar bilan o'tish: bir vaqtda 2 kishi, sekinrog'ining tezligida (Deykstra)."""
    import heapq
    n = len(times)
    start, goal = (frozenset(range(n)), 0), (frozenset(), 1)
    best = {start: 0}
    heap = [(0, 0, start)]
    seq = 0
    while heap:
        t, _, (left, side) = heapq.heappop(heap)
        if (left, side) == goal:
            return t
        if t > best.get((left, side), 1e9):
            continue
        here = left if side == 0 else frozenset(range(n)) - left
        for size in (1, 2):
            for grp in itertools.combinations(sorted(here), size):
                nl = left - set(grp) if side == 0 else left | set(grp)
                nt = t + max(times[i] for i in grp)
                key = (frozenset(nl), 1 - side)
                if nt < best.get(key, 1e9):
                    best[key] = nt
                    seq += 1
                    heapq.heappush(heap, (nt, seq, key))
    raise ValueError("o'tib bo'lmaydi")


def boat_trips(weights: list[int], limit: int) -> int:
    """Qayiqda ``limit`` kg gacha; har kim eshkak eshadi. Eng kam suzishlar (BFS)."""
    n = len(weights)
    start, goal = (frozenset(range(n)), 0), (frozenset(), 1)
    seen = {start: 0}
    dq = deque([start])
    while dq:
        left, side = dq.popleft()
        if (left, side) == goal:
            return seen[(left, side)]
        here = left if side == 0 else frozenset(range(n)) - left
        for size in range(1, n + 1):
            for grp in itertools.combinations(sorted(here), size):
                if sum(weights[i] for i in grp) > limit:
                    continue
                key = (frozenset(left - set(grp) if side == 0 else left | set(grp)), 1 - side)
                if key not in seen:
                    seen[key] = seen[(left, side)] + 1
                    dq.append(key)
    raise ValueError("o'tib bo'lmaydi")


def lattice_paths(cols: int, rows: int, blocked=()) -> int:
    ways = {}
    for x in range(cols + 1):
        for y in range(rows + 1):
            if (x, y) in blocked:
                ways[x, y] = 0
            elif x == 0 and y == 0:
                ways[x, y] = 1
            else:
                ways[x, y] = ways.get((x - 1, y), 0) + ways.get((x, y - 1), 0)
    return ways[cols, rows]


def count_squares(cols: int, rows: int) -> int:
    return sum((cols - k + 1) * (rows - k + 1) for k in range(1, min(cols, rows) + 1))


def count_rects(cols: int, rows: int) -> int:
    return (cols + 1) * cols // 2 * (rows + 1) * rows // 2


def area(pts: list[tuple[int, int]]) -> float:
    s = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))
    return abs(s) / 2


def sudoku_solutions(cells: list[list], box: tuple[int, int]) -> list[list[list[int]]]:
    n = len(cells)
    g = [[v if isinstance(v, int) else 0 for v in row] for row in cells]
    out = []

    def ok(r, c, v):
        if v in g[r] or any(g[i][c] == v for i in range(n)):
            return False
        br, bc = r - r % box[0], c - c % box[1]
        return all(g[i][j] != v for i in range(br, br + box[0]) for j in range(bc, bc + box[1]))

    def go(k):
        if len(out) > 1:
            return
        if k == n * n:
            out.append([row[:] for row in g])
            return
        r, c = divmod(k, n)
        if g[r][c]:
            return go(k + 1)
        for v in range(1, n + 1):
            if ok(r, c, v):
                g[r][c] = v
                go(k + 1)
                g[r][c] = 0
    go(0)
    return out


def sudoku_cell(cells: list[list], box: tuple[int, int], r: int, c: int) -> int:
    sols = sudoku_solutions(cells, box)
    if len(sols) != 1:
        raise ValueError(f"jadvalning yechimi yagona emas: {len(sols)}")
    return sols[0][r][c]


def liars(n: int, statements) -> list[tuple[bool, ...]]:
    """Har biri yo rostgo'y (doim rost), yo yolg'onchi (doim yolg'on). statements[i](t) — i-chi aytgan gap."""
    return [t for t in itertools.product((True, False), repeat=n)
            if all(bool(statements[i](t)) == t[i] for i in range(n))]


def magic_squares() -> list[list[list[int]]]:
    """3 × 3 sehrli kvadratlarning hammasi (1..9): asosiysi va uning 7 ta burilishi/aksi."""
    base = [[2, 7, 6], [9, 5, 1], [4, 3, 8]]
    out = []
    m = base
    for _ in range(4):
        m = [list(r) for r in zip(*m[::-1])]
        out += [m, [r[::-1] for r in m]]
    return out


def cube_faces(cells: list[tuple[int, int]]) -> dict[tuple[int, int], str]:
    """Kub yoyilmasini «dumalatib» buklash: har bir katak kubning qaysi yog'i bo'lishi (D, U, N, S, E, W)."""
    cellset = set(cells)
    roll = {(1, 0): ("E", {"D": "E", "E": "U", "U": "W", "W": "D"}),
            (-1, 0): ("W", {"D": "W", "W": "U", "U": "E", "E": "D"}),
            (0, 1): ("S", {"D": "S", "S": "U", "U": "N", "N": "D"}),
            (0, -1): ("N", {"D": "N", "N": "U", "U": "S", "S": "D"})}
    # orient: yo'nalish → hozir u yerda turgan asl yoq
    start = cells[0]
    faces = {start: "D"}
    dq = deque([(start, {k: k for k in "DUNSEW"})])
    while dq:
        (x, y), orient = dq.popleft()
        for (dx, dy), (_, perm) in roll.items():
            nxt = (x + dx, y + dy)
            if nxt in cellset and nxt not in faces:
                new = dict(orient)
                for to, frm in perm.items():  # dumalaganda «frm» o'rnidagi yoq «to» o'rniga o'tadi
                    new[frm] = orient[to]
                faces[nxt] = new["D"]
                dq.append((nxt, new))
    if sorted(faces.values()) != sorted("DUNSEW"):
        raise ValueError("bu kub yoyilmasi emas")
    return faces


OPP = {"D": "U", "U": "D", "N": "S", "S": "N", "E": "W", "W": "E"}


def opposite(cells: list[tuple[int, int]], labels: dict, of) -> object:
    faces = cube_faces(cells)
    target = OPP[faces[next(c for c in cells if labels[c] == of)]]
    return labels[next(c for c in cells if faces[c] == target)]


def scale_order(heavier: list[tuple[str, str]]) -> list[str]:
    """(og'ir, yengil) juftliklaridan yagona tartib (yengilidan og'iriga)."""
    names = sorted({x for p in heavier for x in p})
    orders = [p for p in itertools.permutations(names)
              if all(p.index(h) > p.index(lt) for h, lt in heavier)]
    if len(orders) != 1:
        raise ValueError(f"tartib yagona emas: {orders}")
    return list(orders[0])


def flags(stripes: int, colors: int, adjacent_differ: bool = True, all_differ: bool = False) -> int:
    return sum(1 for f in itertools.product(range(colors), repeat=stripes)
               if (not adjacent_differ or all(a != b for a, b in zip(f, f[1:])))
               and (not all_differ or len(set(f)) == stripes))


def clock_add(h: int, m: int, add: int) -> str:
    t = (h * 60 + m + add) % (12 * 60)
    hh, mm = divmod(t, 60)
    return f"{hh or 12}:{mm:02d}"


def clock_angle(h: int, m: int) -> int:
    a = abs((h % 12) * 30 + m * 0.5 - m * 6)
    a = min(a, 360 - a)
    assert a == int(a)
    return int(a)


def bus_loads(ins: list[int], outs: list[int]) -> list[int]:
    load, out = 0, []
    for a, b in zip(ins, outs):
        load += a - b
        assert load >= 0
        out.append(load)
    return out


def balance_ratio(equal: list[tuple[dict, dict]], heavy: str, light: str, limit: int = 20) -> int:
    """Muvozanatdagi tarozilar (chap pallada {narsa: soni}, o'ngda ...) → ``heavy`` nechta ``light`` ga teng."""
    names = sorted({k for side in equal for d in side for k in d})
    ratios = set()
    for w in itertools.product(range(1, limit + 1), repeat=len(names)):
        wt = dict(zip(names, w))
        if all(sum(wt[k] * n for k, n in a.items()) == sum(wt[k] * n for k, n in b.items()) for a, b in equal):
            ratios.add(Fraction(wt[heavy], wt[light]))
    if len(ratios) != 1 or next(iter(ratios)).denominator != 1:
        raise ValueError(f"nisbat yagona butun son emas: {ratios}")
    return int(ratios.pop())


def cheapest(packs: dict[int, int]) -> int:
    """{daftarlar soni: narxi} → bitta daftar eng arzon tushadigan qadoq (yagona bo'lishi shart)."""
    best = min(price / n for n, price in packs.items())
    who = [n for n, price in packs.items() if price / n == best]
    assert len(who) == 1
    return who[0]


def money(v: int) -> str:
    return f"{v:,}".replace(",", " ") + " so'm"


def matches_for(number: str) -> int:
    return sum(len(ART.SEGMENTS[d]) for d in number)


def between(k: int) -> str:
    return f"{k}- va {k + 1}-bekat orasida"


# =================================================================================== 2-sinf
def grade2() -> list[dict]:
    seq = ["doira", "kvadrat", "uchburchak"]
    sq = [
        Q("g2-shakllar", "Shakllar shu tartibda takrorlanadi. 12-o'rinda qaysi shakl turadi?", "single",
          seq[(12 - 1) % 3], ["doira", "kvadrat", "uchburchak", "yulduz"], 1, "qonuniyat",
          "Shakllar 3 tadan takrorlanadi: 3, 6, 9, 12-o'rinlarda qaysi shakl turibdi?",
          "Har 3 ta shakldan keyin qator qaytadan boshlanadi. 12 soni 3 ga bo'linadi, demak 12-o'rinda uchinchi shakl — uchburchak.",
          ART.shape_row(seq * 2 + seq[:1], 12)),
        Q("g2-piramida", "Har bir g'ishtdagi son uning ostidagi ikki g'ishtdagi sonlar yig'indisiga teng. Eng yuqoridagi sariq g'ishtga qaysi son yoziladi?",
          "short", pyramid_solve([["?"], ["", ""], [3, 5, 2]]), [], 1, "hisoblash",
          "Avval o'rtadagi qatorni to'ldiring: 3 + 5 va 5 + 2.",
          "O'rta qator: 3 + 5 = 8 va 5 + 2 = 7. Eng yuqori: 8 + 7 = 15.",
          ART.pyramid([["?"], ["", ""], [3, 5, 2]])),
        Q("g2-tosiq", "To'siqning uzunligi 12 m. Ustunlar har 3 m da qo'yilgan, ikkala chetida ham ustun bor. Jami nechta ustun?",
          "single", 12 // 3 + 1, [4, 5, 6, 3], 1, "sanash",
          "Ustunlarni chizib ko'ring: 0 m, 3 m, 6 m, ...",
          "Ustunlar 0, 3, 6, 9 va 12 metrda turadi — 5 ta. Oraliqlar 4 ta, ustunlar bittaga ko'p.",
          ART.fence(12, 3)),
        Q("g2-gildirak", "Rasmdagi 4 ta g'ildirak bir-biri bilan tishlashgan. 1-g'ildirak strelka bo'yicha aylanmoqda. 4-g'ildirak qaysi tomonga aylanadi?",
          "single", gear_turn(4), [CW, CCW, "aylanmaydi"], 2, "mantiq",
          "Qo'shni g'ildiraklar doim qarama-qarshi tomonga aylanadi.",
          "1-g'ildirak soat mili bo'yicha, 2-si teskari, 3-si yana soat mili bo'yicha, 4-si — soat miliga teskari.",
          ART.gears(4)),
        Q("g2-tarozi", "Ikkala tarozi ham muvozanatda. Bitta kvadrat nechta uchburchakka teng?", "single",
          balance_ratio([({"uchburchak": 2}, {"doira": 1}), ({"doira": 2}, {"kvadrat": 1})], "kvadrat", "uchburchak"),
          [2, 3, 4, 6], 2, "mantiq",
          "Avval bitta doira nechta uchburchakka tengligini toping.",
          "1-tarozi: 1 doira = 2 uchburchak. 2-tarozi: 1 kvadrat = 2 doira = 2 + 2 = 4 uchburchak.",
          ART.scales([(["uchburchak", "uchburchak"], ["doira"], 0), (["doira", "doira"], ["kvadrat"], 0)])),
        Q("g2-raqamlar", "Raqamlarining yig'indisi 5 ga teng bo'lgan nechta ikki xonali son bor?", "single",
          len(count_numbers(2, lambda d: sum(d) == 5)), [3, 4, 5, 6], 3, "sanash",
          "O'nliklar raqami 1 dan boshlab yozing: 14, 23, ... 0 ni ham unutmang!",
          "14, 23, 32, 41 va 50 — jami 5 ta. 05 ikki xonali son emas.", None),
    ]
    sq2 = [
        Q("g2-kvadratlar", "Rasmda nechta kvadrat bor?", "single", count_squares(2, 2), [4, 5, 6, 8], 1, "geometriya",
          "Kichik kvadratlardan tashqari, butun rasm ham kvadrat emasmi?",
          "4 ta kichik kvadrat va 1 ta katta kvadrat — jami 5 ta.", ART.grid_lines(2, 2)),
        Q("g2-soat", "Soat rasmdagi vaqtni ko'rsatmoqda. 3 soatdan keyin soat necha bo'ladi?", "single",
          clock_add(9, 30, 180), ["12:30", "11:30", "12:00", "6:30"], 1, "vaqt",
          "Hozir 9:30. Soatlarni bittadan sanang: 10:30, ...",
          "Hozir 9:30. 10:30, 11:30, 12:30 — uch soatdan keyin 12:30 bo'ladi.", ART.clock(9, 30)),
        Q("g2-sakrash", "Quyon son o'qida 0 dan boshlab 2 tadan, kenguru 3 tadan sakraydi. 0 dan keyin ikkalasi ham tushadigan eng kichik son qaysi?",
          "single", first_common(2, 3), [5, 6, 12, 3], 2, "qonuniyat",
          "Quyonning sonlari: 2, 4, 6, ... Kengurunikilar: 3, 6, ...",
          "Quyon: 2, 4, 6. Kenguru: 3, 6. Birinchi umumiy son — 6.",
          ART.number_line(12, [(2, ART.ORANGE, "Quyon"), (3, ART.TEAL, "Kenguru")])),
        Q("g2-lenta", "Uzunligi 10 sm va 8 sm bo'lgan ikki lenta bir qismini ustma-ust qilib yopishtirildi. Lenta 15 sm bo'ldi. Ustma-ust qismi necha sm?",
          "single", 10 + 8 - 15, [2, 3, 5, 18], 2, "geometriya",
          "Ikki lenta uzunliklarini qo'shing va 15 bilan solishtiring.",
          "10 + 8 = 18 sm. Yopishgan lenta 15 sm, demak 18 − 15 = 3 sm ikki marta sanalgan.", ART.ribbons([10, 8], 15)),
        Q("g2-gugurt", "Gugurt cho'plaridan bitta qatorda 3 ta kvadrat yasaldi (rasmda). Xuddi shunday qilib 5 ta kvadrat yasash uchun nechta cho'p kerak?",
          "short", 3 * 5 + 1, [], 3, "qonuniyat",
          "Birinchi kvadratga 4 ta cho'p, keyingi har biriga nechta cho'p qo'shiladi?",
          "Birinchi kvadrat — 4 ta cho'p, keyingi har biri — 3 tadan: 4 + 3 + 3 + 3 + 3 = 16.", ART.match_row("kvadrat", 3)),
        Q("g2-zinapoya", "Uyning 1-qavatidan 2-qavatiga 10 ta zinapoya bor. 1-qavatdan 4-qavatga chiqish uchun nechta zinapoya bosib o'tiladi?",
          "single", (4 - 1) * 10, [40, 30, 35, 20], 3, "mantiq",
          "1-qavatdan 4-qavatga chiqqanda nechta «qavat oralig'i» o'tiladi?",
          "1→2, 2→3, 3→4 — uchta oraliq, har birida 10 ta zinapoya: 30 ta. 40 emas!", ART.building(4, 10)),
    ]
    return [
        {"title": "Rasmli masalalar: 1-qism", "video": "Olimpiada masalasini qanday o'qiymiz",
         "text": """Olimpiada masalalarida hisoblashdan ko'ra **o'ylash** muhim.

- Shartni ikki marta o'qing va rasmga diqqat bilan qarang
- Qonuniyatni toping: nima takrorlanmoqda?
- Qiyin bo'lsa — «💡 Yordam» tugmasi bor (lekin XP kamroq bo'ladi)""",
         "tip": "Har savol yonida qiyinlik belgisi bor: 🟢 oson, 🟡 o'rtacha, 🔴 qiyin. Qiyin savol ko'proq XP beradi!",
         "items": sq},
        {"title": "Rasmli masalalar: 2-qism", "video": "Sanash va qonuniyatlar",
         "text": """Bu darsda soat, son o'qi va gugurt cho'plari bilan ishlaymiz.

- Rasmni sanab chiqing — hech narsani tashlab ketmang
- Kichik misolda sinab ko'ring, keyin kattasiga o'ting""",
         "items": sq2},
    ]


# =================================================================================== 3-sinf
def grade3() -> list[dict]:
    packs = {3: 4200, 5: 6500, 8: 10000, 10: 13000}
    animals = scale_order([("Mushuk", "Quyon"), ("Echki", "Kuchuk"), ("Kuchuk", "Mushuk")])
    sud = [[1, 2, "", 4], ["", "", 1, ""], ["", 1, "", ""], [4, "", "", 1]]
    a = [
        Q("g3-kopaytma", "Raqamlarining ko'paytmasi 16 ga teng bo'lgan nechta ikki xonali son bor?", "single",
          len(count_numbers(2, lambda d: d[0] * d[1] == 16)), [2, 3, 4, 5], 1, "sanash",
          "16 ni ikki raqamning ko'paytmasi qilib yozing: 2 × 8, 4 × 4 ...",
          "16 = 2 × 8 = 4 × 4. Sonlar: 28, 82 va 44 — jami 3 ta (44 bitta son).", None),
        Q("g3-kitob", "Kitob ochilganda ko'ringan chap va o'ng sahifalar raqamlarining yig'indisi 57 ga teng. Chap sahifaning raqami nechaga teng?",
          "single", (57 - 1) // 2, [27, 28, 29, 30], 1, "mantiq",
          "Yonma-yon sahifalar raqami ketma-ket keladi: chapdagi bittaga kichik.",
          "Ketma-ket ikki son: 28 + 29 = 57. Chap sahifa — 28, o'ng sahifa — 29.", ART.book("?", "?", "yig'indisi 57")),
        Q("g3-gildiraklar", "6 ta tishli g'ildirak ketma-ket tishlashgan. 1-g'ildirak strelka bo'yicha (soat mili yo'nalishida) aylantirildi. Qaysi g'ildiraklar soat mili yo'nalishida aylanadi? Hammasini belgilang.",
          "multiple", [str(i) for i in range(1, 7) if gear_turn(i) == CW], [str(i) for i in range(1, 7)], 1, "mantiq",
          "Qo'shni g'ildiraklar qarama-qarshi aylanadi.",
          "1-soat mili bo'yicha, 2-teskari, 3-soat mili bo'yicha... Toq raqamlilar: 1, 3, 5.", ART.gears(6)),
        Q("g3-sudoku", "Har bir qatorda, har bir ustunda va qalin chiziqli har bir 2 × 2 kvadratda 1, 2, 3, 4 sonlari bir martadan uchraydi. Yulduzcha o'rniga qaysi son yoziladi?",
          "short", sudoku_cell(sud, (2, 2), 2, 2), [], 2, "mantiq",
          "Avval faqat bitta son yetishmayotgan qator yoki kvadratni toping.",
          "Jadvalni to'ldirsak: 1 2 3 4 / 3 4 1 2 / 2 1 4 3 / 4 3 2 1. Yulduzcha o'rnida — 4.",
          ART.grid(sud, (2, 2), (2, 2))),
        Q("g3-bayroq", "Bayroqning 3 ta yo'lagi qizil, sariq yoki ko'k rangga bo'yaladi. Qo'shni yo'laklar har xil rangda bo'lishi kerak (bir rangni ikki marta ishlatish mumkin). Nechta turli bayroq chizish mumkin?",
          "single", flags(3, 3), [6, 9, 12, 27], 2, "kombinatorika",
          "Yuqori yo'lakka 3 xil rang. O'rtadagisiga nechta rang qoladi? Pastkisiga-chi?",
          "Yuqori — 3 xil, o'rta — yuqoridagidan boshqa 2 xil, pastki — o'rtadagidan boshqa 2 xil: 3 × 2 × 2 = 12.",
          ART.flag(3, ["qizil", "sariq", "ko'k"])),
        Q("g3-shilliqqurt", "Shilliqqurt chuqurligi 12 m bo'lgan quduq tubida. U har kuni kunduzi 4 m ko'tariladi, kechasi esa 3 m pastga tushadi. Shilliqqurt nechanchi kuni quduqdan chiqadi?",
          "single", f"{snail_day(12, 4, 3)}-kuni", ["12-kuni", "9-kuni", "8-kuni", "10-kuni"], 3, "harakat",
          "Oxirgi kuni u kechasi sirpanib tushmaydi — chiqib bo'ladi!",
          "Har sutkada 1 m ko'tariladi. 8 kundan keyin 8 m da. 9-kuni kunduzi 8 + 4 = 12 m — chiqdi.", ART.well(12, 4, 3)),
    ]
    b = [
        Q("g3-kvadratlar", "Rasmda jami nechta kvadrat bor?", "single", count_squares(3, 2), [6, 7, 8, 9], 1, "geometriya",
          "Kichik kvadratlarni, keyin 2 × 2 kattaliklarni sanang.",
          "1 × 1 kvadratlar — 6 ta, 2 × 2 kvadratlar — 2 ta. Jami 8 ta.", ART.grid_lines(3, 2)),
        Q("g3-avtobus", "Avtobus bo'sh holda yo'lga chiqdi. Jadvalda har bir bekatda chiqqan va tushgan yo'lovchilar soni. Avtobusda eng ko'p yo'lovchi qaysi bekatlar orasida bo'lgan?",
          "single", between(1 + max(range(4), key=lambda i: bus_loads([8, 5, 6, 2, 0], [0, 3, 2, 7, 9])[i])),
          [between(k) for k in range(1, 5)], 1, "jadval",
          "Har bekatdan keyin avtobusda nechta odam qolganini yozib boring.",
          "1-bekatdan keyin 8, 2-dan keyin 10, 3-dan keyin 14, 4-dan keyin 9 kishi. Eng ko'pi — 3- va 4-bekat orasida.",
          ART.table(["Bekat", "1", "2", "3", "4", "5"], [["Chiqdi", 8, 5, 6, 2, 0], ["Tushdi", 0, 3, 2, 7, 9]],
                    [110, 70, 70, 70, 70, 70])),
        Q("g3-tarozi", "Tarozilarga qarang: og'irrog'i pastga tushadi. Hayvonlarni yengilidan og'iriga qarab tartiblang.",
          "order", " ".join(animals), [], 2, "mantiq",
          "Avval eng yengilini toping: u hech bir tarozida pastga tushmagan.",
          "Quyon mushukdan yengil, mushuk kuchukdan yengil, kuchuk echkidan yengil: Quyon, Mushuk, Kuchuk, Echki.",
          ART.scales([(["Mushuk"], ["Quyon"], -1), (["Kuchuk"], ["Echki"], 1), (["Kuchuk"], ["Mushuk"], -1)])),
        Q("g3-daftar", "Do'konda daftarlar to'rt xil qadoqda sotiladi (jadvalda). Bitta daftar qaysi qadoqda eng arzonga tushadi?",
          "single", f"{cheapest(packs)} talik qadoqda", [f"{n} talik qadoqda" for n in packs], 2, "jadval",
          "Har qadoqda bitta daftar narxini toping: narxni daftarlar soniga bo'ling.",
          "3 talik: 1400, 5 talik: 1300, 8 talik: 1250, 10 talik: 1300 so'm. Eng arzoni — 8 talik qadoq.",
          ART.table(["Qadoq", "Narxi"], [[f"{n} ta daftar", money(v)] for n, v in packs.items()], [170, 170])),
        Q("g3-olmalar", "18 ta olma 4 ta bolaga bo'lib berildi: har biri kamida 1 ta oldi va hech qaysi ikkitasi teng olmadi. Eng ko'p olgan bola kamida nechta olma olgan?",
          "single", min_largest(18, 4), [5, 6, 7, 8], 3, "mantiq",
          "Qolgan uch bolaga iloji boricha ko'p bering, lekin hammasi eng kattasidan kichik va har xil bo'lsin.",
          "Agar eng kattasi 5 bo'lsa, eng ko'pi bilan 5 + 4 + 3 + 2 = 14 ta. 6 bo'lsa: 6 + 5 + 4 + 3 = 18 — yetadi. Javob: 6.", None),
        Q("g3-toshlar", "Stolda 11 ta tosh bor. Ikki o'yinchi navbat bilan 1, 2 yoki 3 ta tosh oladi. Oxirgi toshni olgan yutadi. Birinchi o'yinchi albatta yutishi uchun birinchi yurishda nechta tosh olishi kerak?",
          "single", f"{nim_first(11, 3)} ta", ["1 ta", "2 ta", "3 ta", "albatta yuta olmaydi"], 3, "o'yinlar",
          "Raqibingizga 4 ta tosh qoldirsangiz, nima bo'ladi?",
          "Raqibga doim 4 ga karrali tosh qoldiring: 11 − 3 = 8. Raqib nechta olsa, siz shuncha olib yana 4 tani qoldirasiz.",
          ART.stones(11)),
    ]
    star = ["yulduz", "doira", "doira"]
    test = [
        Q("g3t-shakllar", "Shakllar shu tartibda takrorlanadi. 20-o'rinda qaysi shakl turadi?", "single",
          star[(20 - 1) % 3], ["yulduz", "doira", "kvadrat", "uchburchak"], 1, "qonuniyat",
          "Qator har 3 ta shakldan keyin qaytadan boshlanadi.",
          "18-o'rinda 3-shakl (doira) turadi, 19 — yulduz, 20 — doira.", ART.shape_row(star * 2 + star[:1], 20)),
        Q("g3t-lenta", "Uzunligi 40 sm va 35 sm bo'lgan ikki lenta bir qismini ustma-ust qilib yopishtirildi. Lenta 60 sm bo'ldi. Ustma-ust qismi necha sm?",
          "single", 40 + 35 - 60, [5, 10, 15, 25], 1, "geometriya", "Ikki lenta yig'indisidan hosil bo'lgan lentani ayiring.",
          "40 + 35 = 75 sm; 75 − 60 = 15 sm.", ART.ribbons([40, 35], 60)),
        Q("g3t-soat", "Soat rasmdagi vaqtni ko'rsatmoqda. 25 minutdan keyin soat necha bo'ladi?", "single",
          clock_add(7, 45, 25), ["8:10", "8:20", "8:00", "9:10"], 1, "vaqt",
          "7:45 dan 8:00 gacha necha minut?",
          "7:45 dan 8:00 gacha 15 minut, yana 10 minut — 8:10.", ART.clock(7, 45)),
        Q("g3t-raqamlar", "Raqamlarining yig'indisi 4 ga teng bo'lgan nechta ikki xonali son bor?", "single",
          len(count_numbers(2, lambda d: sum(d) == 4)), [3, 4, 5, 6], 1, "sanash", "40 ni unutmang!",
          "13, 22, 31 va 40 — jami 4 ta.", None),
        Q("g3t-sakrash", "Qurbaqa 0 dan boshlab 2 tadan, chigirtka 5 tadan sakraydi. 0 dan keyin ikkalasi ham tushadigan eng kichik son qaysi?",
          "single", first_common(2, 5), [7, 10, 15, 20], 1, "qonuniyat", "Chigirtkaning sonlari: 5, 10, ... Qaysi biri juft?",
          "Chigirtka: 5, 10. Qurbaqa faqat juft sonlarga tushadi. Birinchi umumiy — 10.",
          ART.number_line(20, [(2, ART.GREEN, "Qurbaqa"), (5, ART.ORANGE, "Chigirtka")])),
        Q("g3t-piramida", "Sonlar piramidasida har bir son ostidagi ikki son yig'indisiga teng. Sariq g'ishtga qaysi son yoziladi?",
          "short", pyramid_solve([[21], ["", ""], [4, "?", 3]]), [], 2, "hisoblash",
          "O'rtadagi son eng yuqoriga ikki marta qo'shiladi.",
          "O'rta qator: 4 + ? va ? + 3. Yuqori: 4 + ? + ? + 3 = 21, demak ? + ? = 14, ? = 7.",
          ART.pyramid([[21], ["", ""], [4, "?", 3]])),
        Q("g3t-shisha", "Aksiya: 4 ta bo'sh shishani topshirsangiz, 1 ta to'la sharbat berishadi. Ali 12 ta sharbat sotib oldi. U jami eng ko'pi bilan nechta sharbat icha oladi?",
          "single", bottles_total(12, 4), [13, 14, 15, 16], 2, "mantiq", "Yangi olingan sharbat ichilgach, u ham bo'sh shishaga aylanadi.",
          "12 ta ichdi → 12 bo'sh → 3 ta yangi. Ularni ichdi → 3 bo'sh (4 ta emas). Jami 12 + 3 = 15.", None),
        Q("g3t-tarozi", "Pallali tarozida faqat 2 kg li va 5 kg li toshlar bor. Toshlarni istalgan pallaga qo'yish mumkin. Bir marta tortib nechta turli butun kilogrammli og'irlikni o'lchash mumkin?",
          "single", len(weigh_values([2, 5])), [2, 3, 4, 5], 2, "mantiq", "Toshni mahsulot yoniga qo'ysangiz, u ayiriladi: 5 − 2.",
          "2 kg, 5 kg, 2 + 5 = 7 kg va 5 − 2 = 3 kg — jami 4 xil.",
          ART.scales([(["2 kg", "5 kg"], ["?"], 0), (["5 kg"], ["2 kg", "?"], 0)])),
        Q("g3t-tangalar", "Faqat 100, 200 va 500 so'mlik tangalar bilan 700 so'mni necha xil usulda to'lash mumkin?", "single",
          coin_ways(7, [1, 2, 5]), [5, 6, 7, 8], 3, "kombinatorika", "Avval 500 so'mlik tanga ishlatilgan usullarni, keyin ishlatilmaganlarini sanang.",
          "500 + 200, 500 + 100 + 100 (2 usul); 500 siz: 200 × 3 + 100, 200 × 2 + 100 × 3, 200 + 100 × 5, 100 × 7 (4 usul). Jami 6.",
          ART.coins([100, 200, 500])),
        Q("g3t-turnir", "Futbol turnirida 5 ta jamoa qatnashdi. Har bir jamoa qolgan har bir jamoa bilan bir martadan o'ynadi. Jami nechta o'yin bo'ldi?",
          "single", 5 * 4 // 2, [10, 15, 20, 25], 3, "kombinatorika", "Rasmdagi jamoalarni chiziqlar bilan tutashtirib chiqing.",
          "1-jamoa 4 ta o'yin, 2-si yana 3 ta yangi, 3-si 2 ta, 4-si 1 ta: 4 + 3 + 2 + 1 = 10.", ART.round_robin(5, edges=False)),
    ]
    return [
        {"title": "Rasmli olimpiada masalalari", "video": "Rasmli masalalarni yechish sirlari",
         "text": """Kenguru va Prezident maktablari testlarida ko'p savol **rasm** bilan beriladi.

- Rasmdagi hamma narsani sanang va yozib qo'ying
- Qo'shni g'ildiraklar teskari aylanadi, piramidada son ostidagilar yig'indisi
- Qiyin savolda kichik misol bilan sinab ko'ring""",
         "tip": "Savollar qiyinlik bo'yicha: 🟢 oson +10 XP, 🟡 o'rtacha +15 XP, 🔴 qiyin +20 XP.", "items": a},
        {"title": "Mantiq va jadvallar", "video": "Jadval o'qish va mantiqiy o'yinlar",
         "text": """Bu darsda jadvallar, tarozilar va o'yin masalalari.

- Jadvalda har qatorni alohida hisoblang
- O'yin masalasida oxiridan boshlab o'ylang: qaysi holatda yutqazasiz?""", "items": b},
        {"title": "Fikrlash testi · 3-sinf", "video": "Test oldidan qisqa yo'riqnoma",
         "text": "10 ta savol: 5 ta oson, 3 ta o'rtacha, 2 ta qiyin. Vaqt — 20 minut. O'tish bali — 60%.",
         "mode": "exam", "time": 20, "attempts": None, "pass": 60,
         "description": "Haqiqiy test kabi: savollar orasida erkin yurish mumkin, natija oxirida chiqadi.", "items": test},
    ]


# =================================================================================== 4-sinf
def grade4() -> list[dict]:
    net = [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2), (3, 2)]
    net_labels = {c: str(i + 1) for i, c in enumerate(net)}
    poly4 = [(0, 0), (4, 0), (4, 2), (2, 4), (0, 4)]
    sud = [["", 4, "", ""], [1, "", "", 4], ["", "", 3, ""], [3, 2, "", ""]]
    say = [("A", "B yolg'onchi."), ("B", "C yolg'onchi."), ("C", "A ham, B ham yolg'onchi.")]
    truth = liars(3, [lambda t: not t[1], lambda t: not t[2], lambda t: not t[0] and not t[1]])
    who = ["Faqat " + "ABC"[i] for i in range(3) if truth[0][i]]
    a = [
        Q("g4-burchak", "To'g'ri to'rtburchak shaklidagi qog'ozning uchta burchagi rasmdagidek to'g'ri chiziq bo'ylab qirqib olindi. Qolgan bo'lakda nechta burchak bor?",
          "single", 4 + 3, [1, 4, 7, 8], 1, "geometriya", "Har bir qirqim bitta burchak o'rniga nechta yangi burchak hosil qiladi?",
          "Har qirqim 1 ta burchakni olib, 2 ta yangi burchak beradi: 4 − 3 + 6 = 7.", ART.cut_corners("to'rtburchak", [0, 1, 2])),
        Q("g4-kalendar", "Oyning 1-sanasi seshanba. Shu oyning 20-sanasi haftaning qaysi kuni?", "single",
          WEEKDAYS[(1 + 20 - 1) % 7], ["shanba", "yakshanba", "dushanba", "seshanba"], 1, "vaqt",
          "Bir xil hafta kunlari har 7 kunda takrorlanadi: 1, 8, 15, ...",
          "1, 8, 15-sanalar — seshanba. 15 + 5 = 20: chorshanba, payshanba, juma, shanba, yakshanba.",
          ART.calendar("Oyning birinchi haftasi", 1, 7)),
        Q("g4-yuza", "Rasmdagi har bir katak — 1 kv sm. Bo'yalgan shaklning yuzi necha kv sm?", "short",
          int(area(poly4)), [], 2, "geometriya", "Shaklni kvadratga to'ldiring va ortiqcha uchburchakni ayiring.",
          "4 × 4 kvadrat — 16 kv sm. Kesilgan uchburchak 2 × 2 kvadratning yarmi — 2 kv sm. 16 − 2 = 14.",
          ART.polygon_on_grid(6, 5, poly4, note="1 katak = 1 kv sm")),
        Q("g4-kub", "Rasmdagi yoyilmadan kub yasaldi. 1 soni yozilgan yoqning qarshisida qaysi son bo'ladi?", "single",
          opposite(net, net_labels, "1"), ["2", "3", "4", "5", "6"], 2, "geometriya",
          "Yonma-yon kataklar qarama-qarshi bo'lmaydi. «Z» shaklidagi to'rt katakning ikki chetiga qarang.",
          "1-2-3-4 kataklar «Z» shaklini hosil qiladi — uning chetlari (1 va 4) qarama-qarshi yoqlar. Xuddi shunday 2 va 5, 3 va 6.",
          ART.cube_net(net_labels)),
        Q("g4-kubiklar", "Stol ustidagi 3 × 3 taxtaga kubiklar qo'yildi (kubik taxtaga yoki boshqa kubik ustiga). Rasmda qurilmaning old va o'ng tomondan ko'rinishi. Qurilmada eng kamida nechta kubik bor?",
          "short", cubes_min([2, 3, 1], [3, 1, 2]), [], 3, "fazoviy tasavvur",
          "Har bir ustunning eng balandi bilan har bir qatorning eng balandini bitta minorada «birlashtirish» mumkin.",
          "Balandligi 3, 2 va 1 bo'lgan uchta minora ikkala ko'rinishni ham beradi: 3 + 2 + 1 = 6 ta kubik.",
          ART.views([2, 3, 1], [3, 1, 2])),
        Q("g4-koprik", "Qorong'i kechada 4 kishi ko'prikdan o'tishi kerak. Ko'prik bir vaqtda faqat 2 kishini ko'taradi, fonar bitta va har safar u bilan o'tiladi. Ular 1, 3, 4 va 8 minutda o'tadi; ikkalasi birga sekinrog'ining tezligida yuradi. Hammasi eng kamida necha minutda o'tadi?",
          "single", bridge_time([1, 3, 4, 8]), [16, 17, 18, 19], 3, "mantiq",
          "Fonarni har safar eng tez yuradigan kishi qaytarib olib kelsa-chi?",
          "1 va 8 o'tadi (8), 1 qaytadi (1), 1 va 4 o'tadi (4), 1 qaytadi (1), 1 va 3 o'tadi (3): 8 + 1 + 4 + 1 + 3 = 17.",
          ART.bridge([1, 3, 4, 8])),
    ]
    ins, outs = [12, 7, 4, 9, 3, 0], [0, 5, 8, 2, 10]
    pyr = [["?"], [20, ""], ["", 9, ""], [4, "", "", 3]]
    b = [
        Q("g4-avtobus", "Avtobus bo'sh holda yo'lga chiqdi va 6-bekatda hamma yo'lovchi tushdi. 6-bekatda nechta yo'lovchi tushgan?",
          "short", sum(ins) - sum(outs), [], 1, "jadval", "Jami chiqqanlar sonidan oldingi bekatlarda tushganlarni ayiring.",
          "Jami chiqdi: 12 + 7 + 4 + 9 + 3 = 35. 1–5-bekatlarda tushdi: 5 + 8 + 2 + 10 = 25. Qolgani 35 − 25 = 10.",
          ART.table(["Bekat", "1", "2", "3", "4", "5", "6"], [["Chiqdi", *ins], ["Tushdi", *outs, "?"]],
                    [100, 64, 64, 64, 64, 64, 64])),
        Q("g4-gugurt", "Raqamlar gugurt cho'plaridan rasmdagidek yasaladi. 2026 sonini yasash uchun nechta cho'p kerak?", "single",
          matches_for("2026"), [20, 22, 23, 24], 1, "sanash", "Har bir raqam uchun cho'plarni alohida sanang.",
          "2 — 5 ta, 0 — 6 ta, 2 — 5 ta, 6 — 6 ta: 5 + 6 + 5 + 6 = 22.", ART.match_digits()),
        Q("g4-piramida", "Sonlar piramidasida har bir son ostidagi ikki son yig'indisiga teng. Eng yuqoridagi sariq g'ishtga qaysi son yoziladi?",
          "short", pyramid_solve(pyr), [], 2, "hisoblash",
          "Pastki qatordagi noma'lum sonlarni ikkita shart bilan toping: 9 va 20.",
          "Pastda 4, 7, 2, 3 bo'ladi (7 + 2 = 9, 11 + 9 = 20). Keyingi qatorlar: 11, 9, 5 → 20, 14 → 34.", ART.pyramid(pyr)),
        Q("g4-yollar", "A dan B ga faqat o'ngga va yuqoriga yurib, ko'chalar bo'ylab necha xil yo'l bilan borish mumkin?", "single",
          lattice_paths(3, 3), [9, 12, 20, 27], 2, "kombinatorika",
          "Har bir chorrahaga nechta yo'l bilan kelish mumkinligini yozing: chapdan va pastdan kelganlar qo'shiladi.",
          "Har chorrahaga kelish yo'llari: chapdagi va pastdagi sonlar yig'indisi. B ga 20 ta yo'l keladi.", ART.lattice(3, 3)),
        Q("g4-rostgoy", "Uch bola — A, B, C. Har biri yo doim rost gapiradi, yo doim yolg'on. Ular rasmdagi gaplarni aytdi. Kim rostgo'y?",
          "single", who[0] if len(truth) == 1 and len(who) == 1 else "?", ["Faqat A", "Faqat B", "Faqat C", "A va C"], 3, "mantiq",
          "C rost gapirayotgan bo'lsa nima bo'ladi? Ziddiyat chiqadimi?",
          "Agar C rostgo'y bo'lsa, A va B yolg'onchi; unda A ning «B yolg'onchi» degani yolg'on, ya'ni B rostgo'y — ziddiyat. Demak C yolg'onchi, B ning gapi rost (B rostgo'y), A ning gapi yolg'on. Javob: faqat B.",
          ART.speakers(say)),
        Q("g4-domino", "2 × 5 taxtani 5 ta 1 × 2 domino bilan to'liq qoplash kerak (rasmda bitta usul). Jami necha xil usulda qoplash mumkin?",
          "single", tilings(5), [5, 6, 8, 10], 3, "kombinatorika",
          "Kichik taxtalardan boshlang: 2 × 1 — 1 usul, 2 × 2 — 2 usul, 2 × 3 — 3 usul. Qonuniyatni ko'ryapsizmi?",
          "Usullar soni: 1, 2, 3, 5, 8 — har biri oldingi ikkitasining yig'indisi. 2 × 5 uchun 8 usul.",
          ART.domino_board(5, [(0, 0, "v"), (0, 1, "h"), (1, 1, "h"), (0, 3, "v"), (0, 4, "v")])),
    ]
    tri_cut = 3 + 2
    packs = {2: 3000, 4: 5600, 5: 7500, 6: 8100}
    pyr_t = [[30], ["", ""], ["", "", ""], [2, "?", 5, 1]]
    test_ins, test_outs = [10, 6, 3, 9, 0], [0, 4, 9, 2, 13]
    loads = bus_loads(test_ins, test_outs)
    test = [
        # ---- oson
        Q("g4t-burchak", "Uchburchak shaklidagi qog'ozning ikkita burchagi rasmdagidek qirqib olindi. Qolgan bo'lakda nechta burchak bor?",
          "single", tri_cut, [1, 4, 5, 6], 1, "geometriya", "Bitta qirqim 1 burchakni olib, 2 ta yangisini beradi.",
          "3 − 2 + 4 = 5 ta burchak.", ART.cut_corners("uchburchak", [0, 1])),
        Q("g4t-raqamlar", "Raqamlarining yig'indisi 6 ga teng bo'lgan nechta ikki xonali son bor?", "single",
          len(count_numbers(2, lambda d: sum(d) == 6)), [4, 5, 6, 7], 1, "sanash", "15 dan boshlang va 60 ni unutmang.",
          "15, 24, 33, 42, 51, 60 — jami 6 ta.", None),
        Q("g4t-varaq", "Kitobdan bitta varaq tushib qoldi. Uning ikki tomonidagi sahifa raqamlarining yig'indisi 63. Kattaroq raqam qaysi?",
          "single", (63 + 1) // 2, [30, 31, 32, 33], 1, "mantiq", "Bir varaqning ikki tomonida ketma-ket ikki raqam bo'ladi.",
          "Ketma-ket ikki son: 31 + 32 = 63. Kattasi — 32.", ART.leaf("yig'indisi 63")),
        Q("g4t-lenta", "Uzunligi 25 sm dan bo'lgan uchta lenta rasmdagidek ikki joyda bir xil ustma-ust qilib yopishtirildi. Hosil bo'lgan lenta 67 sm. Har bir ustma-ust qism necha sm?",
          "single", (75 - 67) // 2, [2, 4, 8, 6], 1, "geometriya", "Uchta lenta jami necha sm? Ortiqcha qism nechta joyga bo'lingan?",
          "25 × 3 = 75 sm. 75 − 67 = 8 sm ikki joyga teng bo'lingan: 8 : 2 = 4 sm.", ART.ribbons([25, 25, 25], 67)),
        Q("g4t-qadoq", "Do'konda daftarlar to'rt xil qadoqda sotiladi (jadvalda). Bitta daftar qaysi qadoqda eng arzonga tushadi?",
          "single", f"{cheapest(packs)} talik qadoqda", [f"{n} talik qadoqda" for n in packs], 1, "jadval",
          "Har qadoqda bitta daftar narxini hisoblang.",
          "2 talik: 1500, 4 talik: 1400, 5 talik: 1500, 6 talik: 1350 so'm. Eng arzoni — 6 talik.",
          ART.table(["Qadoq", "Narxi"], [[f"{n} ta daftar", money(v)] for n, v in packs.items()], [170, 170])),
        Q("g4t-gildirak", "7 ta tishli g'ildirak ketma-ket tishlashgan. 1-g'ildirak soat mili yo'nalishida aylantirildi. 7-g'ildirak qaysi tomonga aylanadi?",
          "single", gear_turn(7), [CW, CCW, "aylanmaydi"], 1, "mantiq", "Toq raqamli g'ildiraklar 1-si bilan bir xil aylanadi.",
          "1, 3, 5, 7-g'ildiraklar soat mili bo'yicha, juftlari teskari. 7 — toq son.", ART.gears(7)),
        Q("g4t-sakrash", "Qurbaqa son o'qida 0 dan boshlab 4 tadan, chigirtka 6 tadan o'ngga sakraydi. 0 dan keyin ikkalasi ham tushadigan eng kichik son qaysi?",
          "single", first_common(4, 6), [10, 12, 18, 24], 1, "qonuniyat", "4, 8, 12, ... va 6, 12, ... — qaysi son ikkalasida bor?",
          "Qurbaqa: 4, 8, 12. Chigirtka: 6, 12. Eng kichik umumiy son — 12 (24 emas!).",
          ART.number_line(24, [(4, ART.GREEN, "Qurbaqa"), (6, ART.ORANGE, "Chigirtka")])),
        Q("g4t-avtobus", "Avtobus bo'sh holda yo'lga chiqdi. Jadvalda har bekatda chiqqan va tushgan yo'lovchilar. Avtobusda eng ko'p yo'lovchi qaysi bekatlar orasida bo'lgan?",
          "single", between(1 + loads.index(max(loads[:-1]))), [between(k) for k in range(1, 5)], 1, "jadval",
          "Har bekatdan keyin avtobusda nechta odam qolganini yozing.",
          "Bekatlardan keyin: 10, 12, 6, 13. Eng ko'pi — 4- va 5-bekat orasida (13 kishi).",
          ART.table(["Bekat", "1", "2", "3", "4", "5"], [["Chiqdi", *test_ins], ["Tushdi", *test_outs]],
                    [110, 70, 70, 70, 70, 70])),
        Q("g4t-soat", "Soat rasmdagi vaqtni ko'rsatmoqda. 1 soat 35 minutdan keyin soat necha bo'ladi?", "single",
          clock_add(8, 40, 95), ["9:15", "10:05", "10:15", "10:25"], 1, "vaqt", "Avval 1 soat qo'shing, keyin 35 minut.",
          "8:40 + 1 soat = 9:40. 9:40 + 20 minut = 10:00, yana 15 minut — 10:15.", ART.clock(8, 40)),
        Q("g4t-kvadratlar", "Rasmda jami nechta kvadrat bor?", "single", count_squares(3, 3), [9, 10, 13, 14], 1, "geometriya",
          "1 × 1, 2 × 2 va 3 × 3 kvadratlarni alohida sanang.", "1 × 1 — 9 ta, 2 × 2 — 4 ta, 3 × 3 — 1 ta. Jami 14.",
          ART.grid_lines(3, 3)),
        # ---- o'rtacha
        Q("g4t-shilliqqurt", "Shilliqqurt chuqurligi 15 m bo'lgan quduq tubida. U har kuni kunduzi 5 m ko'tariladi, kechasi 3 m pastga tushadi. U nechanchi kuni quduqdan chiqadi?",
          "single", f"{snail_day(15, 5, 3)}-kuni", ["5-kuni", "6-kuni", "7-kuni", "8-kuni"], 2, "harakat",
          "Oxirgi kuni kechasi sirpanish bo'lmaydi.", "Har sutkada 2 m. 5 kundan keyin 10 m da; 6-kuni kunduzi 10 + 5 = 15 m — chiqdi.",
          ART.well(15, 5, 3)),
        Q("g4t-piramida", "Sonlar piramidasida har bir son ostidagi ikki son yig'indisiga teng. Sariq g'ishtga qaysi son yoziladi?",
          "short", pyramid_solve(pyr_t), [], 2, "hisoblash",
          "Eng yuqoridagi son = birinchi + 3 × ikkinchi + 3 × uchinchi + to'rtinchi (pastki qatordan).",
          "Yuqori son: 2 + 3 × ? + 3 × 5 + 1 = 18 + 3 × ? = 30, demak ? = 4.", ART.pyramid(pyr_t)),
        Q("g4t-tarozi", "Sotuvchida pallali tarozi va 1 kg, 2 kg, 5 kg li uchta tosh bor. Toshlarni istalgan pallaga qo'yish mumkin. Bir marta tortib nechta turli butun kilogrammli og'irlikni o'lchash mumkin?",
          "single", len(weigh_values([1, 2, 5])), [6, 7, 8, 9], 2, "mantiq", "1 dan 8 gacha har bir sonni hosil qilib ko'ring: 4 = 5 − 1.",
          "1, 2, 3 = 1 + 2, 4 = 5 − 1, 5, 6 = 5 + 1, 7 = 5 + 2, 8 = 5 + 2 + 1 — jami 8 xil.",
          ART.scales([(["1 kg", "2 kg", "5 kg"], ["?"], 0), (["5 kg"], ["1 kg", "?"], 0)])),
        Q("g4t-idish", "Aksiya: 5 ta bo'sh idishni topshirsangiz, 1 ta to'la ayron berishadi. Vali 25 ta ayron sotib oldi. U jami eng ko'pi bilan nechta ayron icha oladi?",
          "single", bottles_total(25, 5), [29, 30, 31, 32], 2, "mantiq", "Yangi ayronlar ichilgach ham bo'sh idish qoladi.",
          "25 → 5 ta yangi → ularni ichsa yana 1 ta yangi. Jami 25 + 5 + 1 = 31.", None),
        Q("g4t-sudoku", "Har bir qatorda, ustunda va qalin chiziqli har bir 2 × 2 kvadratda 1, 2, 3, 4 bir martadan uchraydi. Yulduzcha o'rniga qaysi son yoziladi?",
          "short", sudoku_cell(sud, (2, 2), 3, 3), [], 2, "mantiq", "Chap-yuqori 2 × 2 kvadratdan boshlang.",
          "To'ldirilgan jadval: 2 4 1 3 / 1 3 2 4 / 4 1 3 2 / 3 2 4 1. Yulduzcha o'rnida — 1.", ART.grid(sud, (2, 2), (3, 3))),
        # ---- qiyin
        Q("g4t-qayiq", "Ota (80 kg), ona (80 kg), o'g'il (40 kg) va qiz (40 kg) daryodan o'tishi kerak. Qayiq ko'pi bilan 80 kg ko'taradi, uni har biri boshqara oladi. Qayiq eng kamida necha marta daryoni suzib o'tishi kerak?",
          "single", boat_trips([80, 80, 40, 40], 80), [5, 7, 9, 11], 3, "mantiq",
          "Bolalar birga o'tishi mumkin, kattalar esa faqat yolg'iz. Qayiqni kim qaytaradi?",
          "Har bir katta uchun 4 marta: bolalar o'tadi, biri qaytadi, katta o'tadi, ikkinchi bola qaytadi. 4 + 4 = 8, oxirida bolalar birga o'tadi: 9.",
          ART.boat_people([("Ota", 80), ("Ona", 80), ("O'g'il", 40), ("Qiz", 40)], 80)),
        Q("g4t-yongoq", "25 ta yong'oq 6 ta bolaga bo'lindi: har biri kamida 1 ta oldi va hech qaysi ikkitasi teng olmadi. Eng ko'p olgan bola kamida nechta yong'oq olgan?",
          "single", min_largest(25, 6), [6, 7, 8, 9], 3, "mantiq", "1 + 2 + 3 + 4 + 5 + 6 nechaga teng?",
          "1 + 2 + 3 + 4 + 5 + 6 = 21 < 25, demak eng kattasi 6 bo'la olmaydi. 7 bo'lsa: 1 + 2 + 4 + 5 + 6 + 7 = 25. Javob: 7.", None),
        Q("g4t-toshlar", "Stolda 15 ta tosh. Ikki o'yinchi navbat bilan 1, 2 yoki 3 ta tosh oladi. Oxirgi toshni olgan o'yinchi YUTQAZADI. Birinchi o'yinchi albatta yutishi uchun birinchi yurishda nechta tosh olishi kerak?",
          "single", f"{nim_first(15, 3, misere=True)} ta", ["1 ta", "2 ta", "3 ta", "albatta yuta olmaydi"], 3, "o'yinlar",
          "Raqibingizga 1 ta tosh qoldirsangiz, u yutqazadi. 5 ta qoldirsangiz-chi?",
          "Raqibga 13, 9, 5, 1 ta tosh qoldiring. 15 − 13 = 2 — birinchi yurishda 2 ta olish kerak.", ART.stones(15)),
        Q("g4t-domino", "2 × 6 taxtani 6 ta 1 × 2 domino bilan to'liq qoplash kerak. Jami necha xil usulda qoplash mumkin?", "single",
          tilings(6), [8, 11, 12, 13], 3, "kombinatorika", "2 × 4 — 5 usul, 2 × 5 — 8 usul. Keyingisi?",
          "Usullar soni: 1, 2, 3, 5, 8, 13 — har biri oldingi ikkitasining yig'indisi. Javob: 13.",
          ART.domino_board(6, [(0, 0, "h"), (1, 0, "h"), (0, 2, "v"), (0, 3, "v"), (0, 4, "h"), (1, 4, "h")])),
        Q("g4t-kubiklar", "3 × 3 taxtaga kubiklar qo'yildi (kubik taxtaga yoki boshqa kubik ustiga). Rasmda old va o'ng tomondan ko'rinishi. Qurilmada eng ko'pi bilan nechta kubik bo'lishi mumkin?",
          "single", cubes_max([2, 3, 3], [3, 1, 2]), [9, 15, 17, 27], 3, "fazoviy tasavvur",
          "Har bir katakka eng ko'pi bilan nechta kubik qo'yish mumkin: o'z ustuni va o'z qatoridagi eng kichik balandlik.",
          "Har katakda ustun va qator balandliklarining kichigi: 1-qatorda 2 + 3 + 3, 2-qatorda 1 + 1 + 1, 3-qatorda 2 + 2 + 2. Jami 8 + 3 + 6 = 17.",
          ART.views([2, 3, 3], [3, 1, 2])),
    ]
    return [
        {"title": "Rasmli olimpiada masalalari", "video": "Kenguru masalalari: rasmga qarab fikrlash",
         "text": """Prezident maktablari va Kenguru olimpiadasidagi kabi rasmli masalalar.

- Rasmdagi o'lchamlar va belgilarni diqqat bilan o'qing
- Shakllarni xayolan buklang, aylantiring, kesing
- Qiyin masalada eng oddiy holatni sinab ko'ring""",
         "tip": "🔴 qiyin savol +20 XP beradi. «💡 Yordam» olsangiz — yarmi.", "items": a},
        {"title": "Mantiq va hisob", "video": "Mantiqiy masalalar: rostgo'y va yolg'onchilar",
         "text": """Jadvallar, piramidalar, yo'llar va mantiqiy masalalar.

- Rostgo'y-yolg'onchi masalasida «agar u rost gapirsa...» deb tekshiring
- Yo'llar sonini har bir chorrahaga yozib boring""", "items": b},
        {"title": "Fikrlash testi · 4-sinf", "video": "Testni qanday yechamiz: vaqt va tartib",
         "text": """20 ta savol: 10 ta oson, 5 ta o'rtacha, 5 ta qiyin. Vaqt — 40 minut. O'tish bali — 60%.

Avval hamma oson savollarni yeching, keyin qiyinlariga qayting.""",
         "mode": "exam", "time": 40, "attempts": None, "pass": 60,
         "description": "Prezident maktabi testi kabi: vaqt cheklangan, javoblar oxirida tekshiriladi.", "items": test},
    ]


# =================================================================================== 5-sinf
def grade5() -> list[dict]:
    jan1 = date(2027, 1, 1).weekday()
    say = [("A", "Oramizda aynan 1 ta rostgo'y bor."), ("B", "Oramizda aynan 2 ta rostgo'y bor."),
           ("C", "Oramizda aynan 3 ta rostgo'y bor."), ("D", "Hammamiz yolg'onchimiz.")]
    sols = liars(4, [lambda t: sum(t) == 1, lambda t: sum(t) == 2, lambda t: sum(t) == 3, lambda t: sum(t) == 0])
    counts = {sum(t) for t in sols}
    magic = [["", 7, ""], [9, "", ""], ["", "", ""]]
    fits = [m for m in magic_squares() if m[0][1] == 7 and m[1][0] == 9]
    a = [
        Q("g5-ulush", "Doira teng bo'laklarga bo'lingan. Uning qanday qismi bo'yalgan?", "single", "3/8",
          ["3/8", "3/5", "5/8", "1/3"], 1, "kasrlar", "Jami bo'laklar soni — maxraj, bo'yalganlari — surat.",
          "Doira 8 ta teng bo'lakka bo'lingan, 3 tasi bo'yalgan: 3/8.", ART.pie(8, {0, 1, 2})),
        Q("g5-soat", "Soat 4:00 ni ko'rsatmoqda. Soat va minut millari orasidagi (kichik) burchak necha gradus?", "single",
          f"{clock_angle(4, 0)}°", ["90°", "100°", "120°", "140°"], 1, "geometriya",
          "Siferblatdagi qo'shni ikki raqam orasi necha gradus? 360 : 12.",
          "Qo'shni raqamlar orasi 360° : 12 = 30°. 12 dan 4 gacha 4 ta oraliq: 4 × 30° = 120°.", ART.clock(4, 0)),
        Q("g5-yollar", "A dan B ga faqat o'ngga va yuqoriga yurib boriladi. Qizil belgili chorrahadan o'tib bo'lmaydi. Nechta yo'l bor?",
          "short", lattice_paths(4, 3, {(2, 1)}), [], 2, "kombinatorika",
          "Har bir chorrahaga kelish yo'llari sonini yozing; yopiq chorrahaga 0 yozing.",
          "Yopiq chorrahasiz 35 ta yo'l. Undan o'tadiganlar: A dan unga 3 ta, undan B ga 6 ta — 18 ta. 35 − 18 = 17.",
          ART.lattice(4, 3, [(2, 1)])),
        Q("g5-buklash", "Kvadrat qog'oz rasmdagidek 3 marta ikki buklandi va o'rtasidan bitta teshik ochildi. Qog'oz ochilganda nechta teshik bo'ladi?",
          "single", 2 ** 3, [3, 6, 8, 9], 2, "fazoviy tasavvur", "Har bir buklash qatlamlar sonini nechta marta oshiradi?",
          "Har buklash qatlamlarni 2 marta ko'paytiradi: 2 × 2 × 2 = 8 qatlam — 8 ta teshik.", ART.paper_folds(3)),
        Q("g5-rostgoy", "To'rt bola — A, B, C, D. Har biri yo doim rost gapiradi, yo doim yolg'on. Ular rasmdagi gaplarni aytdi. Oralarida nechta rostgo'y bor?",
          "single", str(counts.pop()) if len(counts) == 1 else "?", ["0", "1", "2", "3"], 3, "mantiq",
          "Bolalar bir-biriga zid gaplarni aytmoqda — ko'pi bilan nechtasi rost bo'lishi mumkin?",
          "Gaplar bir-biriga zid, demak ko'pi bilan bittasi rost. Agar hammasi yolg'onchi bo'lsa, D rost gapirgan bo'lardi — ziddiyat. Demak aynan 1 ta: A rostgo'y.",
          ART.speakers(say)),
        Q("g5-turnir", "Shaxmat turnirida har bir ishtirokchi qolgan har biri bilan bir martadan o'ynadi va jami 21 ta o'yin bo'ldi. Turnirda nechta ishtirokchi bo'lgan?",
          "single", next(n for n in range(2, 30) if n * (n - 1) // 2 == 21), [6, 7, 8, 21], 3, "kombinatorika",
          "Rasmda 5 ishtirokchi — 10 ta o'yin. 6 tasida nechta bo'ladi?",
          "n ishtirokchida n × (n − 1) : 2 o'yin. 7 × 6 : 2 = 21. Javob: 7.", ART.round_robin(5, note="5 ishtirokchi — 10 ta o'yin")),
    ]
    b = [
        Q("g5-gugurt", "Gugurt cho'plaridan bir qatorda 3 ta uchburchak yasaldi (rasmda 7 ta cho'p). Xuddi shunday qilib 10 ta uchburchak uchun nechta cho'p kerak?",
          "short", 2 * 10 + 1, [], 1, "qonuniyat", "Birinchi uchburchakka 3 ta, keyingi har biriga nechta cho'p qo'shiladi?",
          "Birinchisiga 3 ta, qolgan 9 tasining har biriga 2 tadan: 3 + 9 × 2 = 21.", ART.match_row("uchburchak", 3)),
        Q("g5-kalendar", "2027-yilning 1-yanvari — juma. 2027-yilning 1-fevrali haftaning qaysi kuni?", "single",
          WEEKDAYS[(jan1 + 31) % 7], ["juma", "dushanba", "shanba", "yakshanba"], 1, "vaqt",
          "Yanvarda 31 kun. 31 kunda nechta to'liq hafta va yana necha kun bor?",
          "31 = 4 × 7 + 3. Jumadan 3 kun keyin — dushanba.", ART.calendar("2027-yil, yanvar", jan1, 7)),
        Q("g5-pullar", "500, 1000 va 2000 so'mlik pullar bilan 5000 so'mni necha xil usulda to'lash mumkin?", "single",
          coin_ways(10, [1, 2, 4]), [10, 11, 12, 13], 2, "kombinatorika", "2000 so'mlikdan 0, 1 yoki 2 ta ishlatish mumkin. Har holatni alohida sanang.",
          "2000 lik 2 ta: 2 usul; 1 ta: 4 usul; 0 ta: 6 usul (1000 likdan 0–5 ta). Jami 12.", ART.coins([500, 1000, 2000])),
        Q("g5-fibonachchi", "Qatordagi har bir son oldingi ikki sonning yig'indisi. Bo'sh joylarni to'ldiring", "gaps",
          "1, 1, 2, 3, 5, 8, [13], [21], 34", [], 2, "qonuniyat", "5 + 8 = ?", "8 + 5 = 13, 13 + 8 = 21, 21 + 13 = 34.",
          None, extra=[11, 16, 24]),
        Q("g5-kubiklar", "3 × 3 taxtaga kubiklar qo'yildi (kubik taxtaga yoki boshqa kubik ustiga). Rasmda old va o'ng tomondan ko'rinishi. Qurilmada eng kamida nechta kubik bor?",
          "short", cubes_min([3, 2, 2], [2, 3, 2]), [], 3, "fazoviy tasavvur",
          "Bir xil balandlikdagi ustun va qatorni bitta minora bilan «yopish» mumkin.",
          "3 li minora ham ustun, ham qatorni beradi; 2 lik ikkita minora qolgan ikki ustun va ikki qatorni beradi: 3 + 2 + 2 = 7.",
          ART.views([3, 2, 2], [2, 3, 2])),
        Q("g5-sehrli", "1 dan 9 gacha sonlar kataklarga bir martadan yozildi: har bir qator, ustun va ikkala diagonaldagi sonlar yig'indisi bir xil. Yulduzcha o'rnida qaysi son?",
          "short", fits[0][2][2] if len(fits) == 1 else "?", [], 3, "mantiq",
          "Bunday kvadratda har qator yig'indisi 15, markazda esa doim 5 turadi.",
          "1 + 2 + ... + 9 = 45, har qatorda 15, markazda 5. 9, 5 va 1 bir qatorda; 7, 5 va 3 bir ustunda. Burchaklarga juft sonlar qoladi: 2 7 6 / 9 5 1 / 4 3 8. Javob: 8.",
          ART.grid(magic, star=(2, 2))),
    ]
    return [
        {"title": "Olimpiada: geometriya va mantiq", "video": "Burchaklar, ulushlar va mantiqiy zanjir",
         "text": """5-sinf olimpiadalari va Prezident maktablari testidagi masalalar.

- Kasrda: jami teng bo'laklar — maxraj
- Soat millari orasidagi har bir «soat» — 30°
- Mantiqiy masalada ziddiyat izlang""", "items": a},
        {"title": "Olimpiada: qonuniyat va kombinatorika", "video": "Qonuniyatni topish va sanash usullari",
         "text": """Qatorlar, kalendar, pullar va sehrli kvadrat.

- Sanash masalasida holatlarni tartib bilan yozing — birortasi ham tushib qolmasin
- Qonuniyatda birinchi 3–4 hadni hisoblab ko'ring""", "items": b},
    ]


# =================================================================================== 6-sinf
def grade6() -> list[dict]:
    poly6 = [(0, 0), (6, 0), (6, 3), (3, 5), (0, 3)]
    two = [n for n in range(10, 100) if (n // 10 + n % 10) == 9 and (n % 10) * 10 + n // 10 - n == 27]
    a = [
        Q("g6-chegirma", "Ko'ylak narxi 80 000 so'm edi. Unga 25% chegirma qilindi. Ko'ylak endi necha so'm turadi?", "single",
          money(80000 * (100 - 25) // 100), ["20 000 so'm", "55 000 so'm", "60 000 so'm", "64 000 so'm"], 1, "foizlar",
          "25% — bu chorak qism. 80 000 ning choragi qancha?",
          "80 000 ning 25% i = 80 000 : 4 = 20 000. Yangi narx: 80 000 − 20 000 = 60 000 so'm.", ART.price_tag("80 000", "−25%")),
        Q("g6-raqamlar", "Raqamlarining yig'indisi 3 ga teng bo'lgan nechta uch xonali son bor?", "single",
          len(count_numbers(3, lambda d: sum(d) == 3)), [4, 5, 6, 10], 1, "sanash", "Birinchi raqam 1, 2 yoki 3 bo'lishi mumkin.",
          "102, 111, 120, 201, 210, 300 — jami 6 ta.", None),
        Q("g6-soat", "Soat 9:30 ni ko'rsatmoqda. Soat va minut millari orasidagi (kichik) burchak necha gradus?", "single",
          f"{clock_angle(9, 30)}°", ["90°", "100°", "105°", "120°"], 2, "geometriya",
          "Soat mili ham yurganini unutmang: 30 minutda u ikki raqam orasining yarmiga siljiydi.",
          "Minut mili 6 da. Soat mili 9 bilan 10 ning o'rtasida. 6 dan 9 gacha 90°, yana yarim oraliq 15°: 105°.", ART.clock(9, 30)),
        Q("g6-nisbat", "Sinfda o'g'il va qizlar soni nisbati 3 : 4. Qizlar o'g'illardan 3 ta ko'p. Sinfda nechta o'quvchi bor?",
          "short", next(3 * k + 4 * k for k in range(1, 20) if 4 * k - 3 * k == 3), [], 2, "nisbat",
          "Bitta «ulush» nechta o'quvchiga teng?", "Farq 4 − 3 = 1 ulush = 3 o'quvchi. Jami 7 ulush = 21 o'quvchi.", None),
        Q("g6-koprik", "Qorong'i kechada 4 kishi ko'prikdan o'tishi kerak. Ko'prik bir vaqtda 2 kishini ko'taradi, fonar bitta va u bilan o'tiladi. Ular 2, 3, 5 va 8 minutda o'tadi; ikkalasi birga sekinrog'ining tezligida yuradi. Hammasi eng kamida necha minutda o'tadi?",
          "single", bridge_time([2, 3, 5, 8]), [18, 19, 20, 21], 3, "mantiq",
          "Ikki eng sekin kishini birga o'tkazsangiz, ular vaqtni bir marta sarflaydi.",
          "2 va 3 o'tadi (3), 2 qaytadi (2), 5 va 8 o'tadi (8), 3 qaytadi (3), 2 va 3 o'tadi (3): 3 + 2 + 8 + 3 + 3 = 19.",
          ART.bridge([2, 3, 5, 8])),
        Q("g6-oxirgi", "3 sonini 2026 marta o'ziga ko'paytirdik: 3 × 3 × ... × 3. Natijaning oxirgi raqami qaysi?", "single",
          str(pow(3, 2026, 10)), ["1", "3", "7", "9"], 3, "qonuniyat",
          "3, 9, 27, 81, 243, ... oxirgi raqamlarga qarang: qonuniyat bormi?",
          "Oxirgi raqamlar 3, 9, 7, 1 bo'lib takrorlanadi (4 tadan). 2026 = 4 × 506 + 2, demak ikkinchisi — 9.", None),
    ]
    b = [
        Q("g6-yuza", "Rasmdagi har bir katak — 1 kv sm. Bo'yalgan shaklning yuzi necha kv sm?", "short", int(area(poly6)), [], 1,
          "geometriya", "Shaklni to'g'ri to'rtburchak va uchburchakka bo'ling.",
          "Pastki to'g'ri to'rtburchak 6 × 3 = 18, ustidagi uchburchak 6 × 2 : 2 = 6. Jami 24 kv sm.",
          ART.polygon_on_grid(7, 6, poly6, note="1 katak = 1 kv sm")),
        Q("g6-ulush", "Sinfda 28 o'quvchi bor. Ularning 3/4 qismi olimpiadada qatnashdi. Nechta o'quvchi qatnashgan?", "short",
          28 * 3 // 4, [], 1, "kasrlar", "Avval 1/4 qismini toping.", "28 : 4 = 7, 7 × 3 = 21 o'quvchi.", ART.pie(4, {0, 1, 2})),
        Q("g6-ortacha", "To'rt sonning o'rta arifmetigi 15 ga teng. Ularga yana bitta son qo'shilganda o'rta arifmetik 16 bo'ldi. Qanday son qo'shilgan?",
          "short", 5 * 16 - 4 * 15, [], 2, "hisoblash", "O'rta arifmetik × sonlar soni = yig'indi.",
          "Avval yig'indi 4 × 15 = 60, keyin 5 × 16 = 80. Qo'shilgan son: 80 − 60 = 20.", None),
        Q("g6-teskari", "Ikki xonali sonning raqamlari yig'indisi 9 ga teng. Raqamlari o'rnini almashtirsak, son 27 ga ortadi. Bu qaysi son?",
          "short", two[0] if len(two) == 1 else "?", [], 2, "sonlar", "Raqamlar almashtirilganda son 9 × (raqamlar farqi) ga o'zgaradi.",
          "27 : 9 = 3 — raqamlar farqi 3, yig'indisi 9: 3 va 6. Son — 36 (teskarisi 63 = 36 + 27).", None),
        Q("g6-tortburchak", "Rasmda jami nechta to'g'ri to'rtburchak bor (kvadratlar ham hisoblanadi)?", "single",
          count_rects(4, 2), [20, 24, 30, 36], 3, "kombinatorika",
          "To'g'ri to'rtburchak 2 ta vertikal va 2 ta gorizontal chiziq bilan aniqlanadi.",
          "Vertikal chiziqlar 5 ta — ulardan 2 tasini 10 xil, gorizontal 3 ta — 3 xil tanlash mumkin: 10 × 3 = 30.",
          ART.grid_lines(4, 2)),
        Q("g6-qator", "Qatorda har bir keyingi son = oldingi son × 2 − 1. Bo'sh joylarni to'ldiring", "gaps",
          "2, 3, 5, 9, 17, [33], [65]", [], 3, "qonuniyat", "17 × 2 − 1 = ?", "17 × 2 − 1 = 33, 33 × 2 − 1 = 65.", None,
          extra=[31, 34, 64]),
    ]
    return [
        {"title": "Olimpiada: hisob va mantiq", "video": "Foiz, nisbat va mantiqiy masalalar",
         "text": """6-sinf olimpiadasi va ixtisoslashtirilgan maktablar testidagi masalalar.

- Foizda: 25% = 1/4, 50% = 1/2, 10% = 1/10
- Nisbatda bitta «ulush»ni toping
- Katta darajalarda oxirgi raqam takrorlanadi""", "items": a},
        {"title": "Olimpiada: geometriya va qonuniyatlar", "video": "Yuza, sanash va ketma-ketliklar",
         "text": """Yuzalar, o'rta arifmetik, raqamlar va sanash.

- Murakkab shaklni oddiy bo'laklarga ajrating
- To'g'ri to'rtburchaklarni chiziqlar juftligi bilan sanang""", "items": b},
    ]


# =================================================================================== kurslar
GRADES = {2: grade2, 3: grade3, 4: grade4, 5: grade5, 6: grade6}
SHORT = {2: "Zukko bolajon: rasmli mantiqiy masalalar — oson, o'rtacha, qiyin",
         3: "Kenguru uslubidagi rasmli masalalar va «Fikrlash testi»",
         4: "Prezident maktabi testi darajasida: rasmli masalalar va 20 savollik «Fikrlash testi»",
         5: "Olimpiada masalalari: geometriya, mantiq, kombinatorika",
         6: "Olimpiada masalalari: foiz, nisbat, qonuniyatlar va sanash"}


def courses() -> list[dict]:
    return [{"title": f"Olimpiada masalalari · {g}-sinf", "subject": "logic", "grade": g, "short": SHORT[g],
             "lessons": make()} for g, make in GRADES.items()]


def all_questions() -> list[Q]:
    return [q for c in courses() for x in c["lessons"] for q in x["items"]]


def problems() -> list[str]:
    out, keys = [], set()
    for q in all_questions():
        if q.key in keys:
            out.append(f"{q.key}: kalit takrorlangan")
        keys.add(q.key)
        out += [f"{q.key}: {p}" for p in q.problems()]
        parsed, errors = G.parse_tasks(q.text())
        out += [f"{q.key}: {e}" for e in errors]
        if not errors and len(parsed) != 1:
            out.append(f"{q.key}: import {len(parsed)} ta topshiriq berdi")
    return out


async def seed_olympiad(session, cfg=None, author=None, video_id: int | None = None) -> int:
    """Olimpiada kurslarini bir marta qo'shadi (``Setting`` belgisi bilan). Qaytaradi: qo'shilgan savollar soni."""
    from sqlalchemy import select

    from ..models import Module, Role, Setting, User
    from . import lms as L
    from . import media as MEDIA

    if await session.scalar(select(Setting.key).where(Setting.key == MARK)):
        return 0
    if bad := problems():
        raise RuntimeError("Olimpiada masalalarida xato: " + "; ".join(bad[:5]))
    if author is None:
        author = await session.scalar(select(User).where(User.role.in_((Role.ADMIN, Role.TEACHER)), User.is_active.is_(True))
                                      .order_by(User.role != Role.TEACHER, User.id))
        if author is None:
            raise RuntimeError("Avval administrator yarating: python -m farzandim admin <tel> <parol>")
    added = 0
    for spec in courses():
        c = await L.create_course(session, author, spec["title"], {
            "subject": spec["subject"], "grade": spec["grade"], "short": spec["short"], "status": "published",
            "free_lessons": 2})
        m = await session.scalar(select(Module).where(Module.course_id == c.id))
        m.title = "Fikrlash olimpiadasi"
        for xs in spec["lessons"]:
            x = await L.create_lesson(session, author, m, xs["title"])
            if video_id:
                await L.create_block(session, author, x, "video", data={
                    "title": xs.get("video", ""), "media_id": video_id,
                    "caption": "Namuna video. O'qituvchi o'z videosini admin paneldan yuklaydi."})
            await L.create_block(session, author, x, "text", data={"html": G.text_to_html(xs["text"])})
            if xs.get("tip"):
                await L.create_block(session, author, x, "message", data={
                    "author": "Maslahat", "html": G.text_to_html(xs["tip"]), "tone": "tip"})
            fields = {"status": "published", "p_enabled": True}
            if xs.get("mode") == "exam":
                fields.update(p_mode="exam", p_time_min=xs["time"], p_attempts=xs.get("attempts"), p_pass=xs["pass"],
                              p_hearts=0, p_shuffle_tasks=False, p_description=xs.get("description", ""))
            await L.update_lesson(session, author, x, fields)
            for q in xs["items"]:
                (p,), _ = G.parse_tasks(q.text())
                media_id = None
                if q.art and cfg is not None:
                    rel = f"olimpiada/{q.key}.svg"
                    out = MEDIA.root(cfg) / rel
                    out.parent.mkdir(parents=True, exist_ok=True)
                    data = q.art.encode()
                    out.write_bytes(data)
                    media_id = (await MEDIA.register(session, author, rel, f"{q.key}.svg", "image/svg+xml", len(data),
                                                     title=f"Olimpiada: {q.key}")).id
                await L.create_task(session, author, x, p["type"], title=p["title"], data=p["data"], points=p["points"],
                                    explanation=p["explanation"], tags=p["tags"], level=p["level"], hint=p["hint"],
                                    media_id=media_id)
                added += 1
    session.add(Setting(key=MARK, value=True))
    await session.flush()
    return added
