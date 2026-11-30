"""O'zbekiston hududlari: 12 viloyat, Qoraqalpog'iston Respublikasi va Toshkent shahri — tuman va shaharlar.

Ma'lumot `taxi_bot/data/uz_places.json` da (markaz koordinatalari bilan). Shaharlararo yo'nalishlar va narx
shu markazlar orasidagi yo'l bo'yicha hisoblanadi.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .geo import haversine_m

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "uz_places.json"

_APOS = re.compile(r"[‘’ʻʼ`´'\"]")


def normalize(text: str) -> str:
    """Qidiruv uchun: kichik harf, apostroflarsiz (o‘ / o' / oʻ bir xil), ortiqcha bo'shliqsiz."""
    text = _APOS.sub("", text.lower()).replace("ё", "е")
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True, slots=True)
class Place:
    id: str  # "andijon/asaka"
    name: str  # "Asaka tumani"
    kind: str  # tuman | shahar
    center: str  # markaz aholi punkti ("Asaka")
    lat: float
    lon: float
    region_id: str
    region_name: str
    region_short: str
    alt: tuple[str, ...] = ()

    @property
    def label(self) -> str:
        """Ekranda: «Asaka tumani, Andijon» / «Toshkent shahri»."""
        if self.name == self.region_name:
            return self.name
        return f"{self.name}, {self.region_short}"


@dataclass(frozen=True, slots=True)
class Region:
    id: str
    name: str
    short: str
    capital: str
    places: tuple[Place, ...]


class Places:
    def __init__(self, data: dict) -> None:
        self.regions: list[Region] = []
        self._by_id: dict[str, Place] = {}
        self._region_by_id: dict[str, Region] = {}
        for r in data["regions"]:
            places = tuple(
                Place(
                    id=p["id"], name=p["name"], kind=p["kind"], center=p["center"],
                    lat=float(p["lat"]), lon=float(p["lon"]),
                    region_id=r["id"], region_name=r["name"], region_short=r["short"],
                    alt=tuple(p.get("alt") or ()),
                )
                for p in r["places"]
            )
            region = Region(r["id"], r["name"], r["short"], r["capital"], places)
            self.regions.append(region)
            self._region_by_id[region.id] = region
            for p in places:
                self._by_id[p.id] = p
        self._search_keys = {
            p.id: [normalize(x) for x in (p.name, p.center, *p.alt)] for p in self._by_id.values()
        }
        self._public: dict | None = None

    @classmethod
    def load(cls, path: Path = DATA_FILE) -> Places:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def __len__(self) -> int:
        return len(self._by_id)

    def get(self, place_id: str | None) -> Place | None:
        return self._by_id.get(place_id or "")

    def region(self, region_id: str | None) -> Region | None:
        return self._region_by_id.get(region_id or "")

    def search(self, query: str, limit: int = 12) -> list[Place]:
        """Nom yoki markaz bo'yicha («Ibrat» → Buvayda tumani). Avval boshidan mos kelganlar."""
        q = normalize(query)
        if not q:
            return []
        starts: list[Place] = []
        contains: list[Place] = []
        for pid, keys in self._search_keys.items():
            if any(k.startswith(q) or f" {q}" in k for k in keys):
                starts.append(self._by_id[pid])
            elif any(q in k for k in keys) or q in normalize(self._by_id[pid].region_name):
                contains.append(self._by_id[pid])
        return (starts + contains)[:limit]

    def nearest(self, lat: float, lon: float) -> Place:
        """GPS bo'yicha eng yaqin tuman/shahar markazi (yo'lovchi «Qayerdan» ni tanlamasa)."""
        return min(self._by_id.values(), key=lambda p: haversine_m(lat, lon, p.lat, p.lon))

    def public(self) -> dict:
        """Ilova uchun ixcham ko'rinish (bir marta yuklanadi va keshlanadi)."""
        if self._public is None:
            self._public = {
                "regions": [
                    {
                        "id": r.id,
                        "name": r.name,
                        "short": r.short,
                        "capital": r.capital,
                        "places": [
                            {"id": p.id, "name": p.name, "kind": p.kind, "center": p.center,
                             "lat": p.lat, "lon": p.lon, **({"alt": list(p.alt)} if p.alt else {})}
                            for p in r.places
                        ],
                    }
                    for r in self.regions
                ]
            }
        return self._public


@lru_cache(maxsize=1)
def uz_places() -> Places:
    return Places.load()


__all__ = ["Place", "Places", "Region", "normalize", "uz_places"]
