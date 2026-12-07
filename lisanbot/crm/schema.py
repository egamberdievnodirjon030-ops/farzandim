"""amoCRM sxemasi (voronkalar, bosqichlar, maydonlar) va maydon qiymatlari bilan ishlash."""
from __future__ import annotations

import time
from typing import Any

from . import lisan_layout as L
from .db import Database
from .utils import (
    fmt_date,
    fmt_dt,
    jload,
    parse_local_date,
    parse_local_dt,
    to_input_date,
    to_input_dt,
)

DATE_TYPES = {"date", "birthday"}
DATETIME_TYPES = {"date_time"}
ENUM_TYPES = {"select", "radiobutton", "multiselect", "category"}
MULTI_TYPES = {"multiselect"}
READONLY_TYPES = {"tracking_data", "legal_entity", "items", "chained_list", "linked_entity", "file",
                  "smart_address", "monetary", "payer", "supplier"}


class Schema:
    """Bazadagi sxemani o'qiydi va 30 soniya keshlaydi."""

    def __init__(self, db: Database):
        self.db = db
        self._cache: dict[str, Any] = {}
        self._loaded_at = 0.0

    def invalidate(self) -> None:
        self._cache.clear()
        self._loaded_at = 0.0

    def _load(self) -> None:
        if self._cache and time.time() - self._loaded_at < 30:
            return
        pipelines = [dict(r) for r in self.db.all("SELECT * FROM pipelines ORDER BY sort, id")]
        statuses = [dict(r) for r in self.db.all("SELECT * FROM statuses ORDER BY sort, id")]
        for p in pipelines:
            p["statuses"] = [s for s in statuses if s["pipeline_id"] == p["id"]]
        fields: dict[str, list[dict]] = {}
        for r in self.db.all("SELECT * FROM fields ORDER BY sort, id"):
            f = dict(r)
            f["enums"] = jload(f["enums"], [])
            f["required"] = jload(f["required"], [])
            fields.setdefault(f["entity"], []).append(f)
        users = {r["id"]: dict(r) for r in self.db.all("SELECT * FROM users")}
        task_types = {r["id"]: dict(r) for r in self.db.all("SELECT * FROM task_types")}
        self._cache = {"pipelines": pipelines, "fields": fields, "users": users, "task_types": task_types}
        self._loaded_at = time.time()

    # -------------------------------------------------------- voronkalar
    def pipelines(self) -> list[dict]:
        self._load()
        return [p for p in self._cache["pipelines"] if not p["is_archive"]]

    def pipeline(self, pipeline_id: int) -> dict | None:
        self._load()
        return next((p for p in self._cache["pipelines"] if p["id"] == pipeline_id), None)

    def main_pipeline_id(self) -> int | None:
        ps = self.pipelines()
        main = next((p for p in ps if p["is_main"]), None)
        return (main or (ps[0] if ps else {})).get("id")

    def status(self, pipeline_id: int, status_id: int) -> dict | None:
        p = self.pipeline(pipeline_id)
        if not p:
            return None
        return next((s for s in p["statuses"] if s["id"] == status_id), None)

    def status_name(self, pipeline_id: int, status_id: int) -> str:
        s = self.status(pipeline_id, status_id)
        return s["name"] if s else str(status_id)

    # ------------------------------------------------------- maydonlar
    def fields(self, entity: str = "leads") -> list[dict]:
        self._load()
        return self._cache["fields"].get(entity, [])

    def field(self, field_id: int, entity: str = "leads") -> dict | None:
        return next((f for f in self.fields(entity) if f["id"] == int(field_id)), None)

    def users(self) -> dict[int, dict]:
        self._load()
        return self._cache["users"]

    def user_name(self, user_id: int | None) -> str:
        u = self.users().get(user_id or 0)
        return u["name"] if u else ""

    def task_types(self) -> dict[int, dict]:
        self._load()
        return self._cache["task_types"]

    def lead_sections(self) -> list[dict]:
        """Lid kartasini bo'limlarga ajratadi. amoCRM'dagi '*Nomi*' ko'rinishidagi matnli maydonlar
        bo'lim sarlavhasi hisoblanadi (Lisan'da '*Call-Center*' va '*Sotuv bo'limi*')."""
        sections: list[dict] = [{"title": L.FIRST_SECTION_TITLE, "fields": []}]
        tracking: list[dict] = []
        for f in self.fields("leads"):
            if f["type"] == "tracking_data":
                tracking.append(f)
                continue
            if is_header_field(f):
                sections.append({"title": f["name"].strip("* :"), "fields": []})
                continue
            sections[-1]["fields"].append(f)
        sections = [s for s in sections if s["fields"]]
        if tracking:
            sections.append({"title": "Reklama / UTM (faqat o'qish)", "fields": tracking, "readonly": True,
                             "collapsed": True})
        return sections

    def required_fields_for(self, pipeline_id: int, status_id: int) -> list[dict]:
        out = []
        for f in self.fields("leads"):
            for r in f["required"]:
                if int(r.get("pipeline_id", 0)) == int(pipeline_id) and int(r.get("status_id", 0)) == int(status_id):
                    out.append(f)
        return out


def is_header_field(f: dict) -> bool:
    name = (f.get("name") or "").strip()
    return f.get("type") == "text" and len(name) > 2 and name.startswith("*") and name.rstrip(":").endswith("*")


# ------------------------------------------------------------ qiymatlar
def first_value(values: list | None) -> Any:
    if not values:
        return None
    v = values[0]
    return v.get("value") if isinstance(v, dict) else v


def enum_ids(values: list | None) -> list[int]:
    return [int(v["enum_id"]) for v in (values or []) if isinstance(v, dict) and v.get("enum_id")]


def enum_text(field: dict, enum_id: int | None) -> str:
    for e in field.get("enums") or []:
        if int(e["id"]) == int(enum_id or 0):
            return e["value"]
    return ""


def display_value(field: dict | None, values: list | None) -> str:
    if not values:
        return ""
    ftype = (field or {}).get("type", "text")
    if ftype in ENUM_TYPES:
        names = []
        for v in values:
            if isinstance(v, dict):
                names.append(v.get("value") or enum_text(field, v.get("enum_id")))
        return ", ".join(n for n in names if n)
    if ftype in DATETIME_TYPES:
        return fmt_dt(_to_int(first_value(values)))
    if ftype in DATE_TYPES:
        return fmt_date(_to_int(first_value(values)))
    if ftype == "checkbox":
        return "Ha" if first_value(values) in (True, 1, "1", "true") else "Yo'q"
    if ftype == "multitext":
        return ", ".join(str(v.get("value")) for v in values if isinstance(v, dict) and v.get("value"))
    v = first_value(values)
    return "" if v is None else str(v)


def input_value(field: dict, values: list | None) -> Any:
    """HTML input uchun qiymat."""
    ftype = field["type"]
    if ftype in MULTI_TYPES:
        return enum_ids(values)
    if ftype in ENUM_TYPES:
        ids = enum_ids(values)
        return ids[0] if ids else ""
    if ftype in DATETIME_TYPES:
        return to_input_dt(_to_int(first_value(values)))
    if ftype in DATE_TYPES:
        return to_input_date(_to_int(first_value(values)))
    if ftype == "checkbox":
        return first_value(values) in (True, 1, "1", "true")
    if ftype == "multitext":
        return "\n".join(str(v.get("value")) for v in values or [] if isinstance(v, dict) and v.get("value"))
    v = first_value(values)
    return "" if v is None else v


def values_from_input(field: dict, raw: Any) -> list | None:
    """Formadan kelgan qiymatni amoCRM 'values' ko'rinishiga aylantiradi. Bo'sh bo'lsa None."""
    ftype = field["type"]
    if ftype in READONLY_TYPES:
        raise ValueError(f"'{field['name']}' maydonini o'zgartirib bo'lmaydi")
    if ftype in MULTI_TYPES:
        ids = [int(x) for x in (raw or []) if str(x).strip()]
        return [{"enum_id": i, "value": enum_text(field, i)} for i in ids] or None
    if ftype in ENUM_TYPES:
        if raw in (None, "", "0"):
            return None
        i = int(raw)
        if not enum_text(field, i):
            raise ValueError(f"'{field['name']}' uchun noto'g'ri tanlov")
        return [{"enum_id": i, "value": enum_text(field, i)}]
    if ftype in DATETIME_TYPES:
        ts = parse_local_dt(raw) if isinstance(raw, str) else raw
        return [{"value": int(ts)}] if ts else None
    if ftype in DATE_TYPES:
        ts = parse_local_date(raw) if isinstance(raw, str) else raw
        return [{"value": int(ts)}] if ts else None
    if ftype == "checkbox":
        return [{"value": bool(raw) and str(raw).lower() not in ("0", "false", "off", "")}]
    if ftype == "numeric":
        s = str(raw or "").strip().replace(",", ".").replace(" ", "")
        if not s:
            return None
        float(s)  # tekshiruv
        return [{"value": s}]
    if ftype == "multitext":
        lines = [ln.strip() for ln in str(raw or "").splitlines() if ln.strip()]
        code = "MOB" if field.get("code") == "PHONE" else "WORK"
        return [{"value": ln, "enum_code": code} for ln in lines] or None
    s = str(raw or "").strip()
    if ftype == "url" and s and not s.lower().startswith(("http://", "https://", "tg://")):
        if s.startswith("@"):
            s = "https://t.me/" + s[1:]
        elif "." in s:
            s = "https://" + s
    return [{"value": s}] if s else None


def api_values(field: dict, values: list | None) -> list | None:
    """amoCRM'ga yuborish uchun tozalangan qiymat."""
    if not values:
        return None
    if field["type"] in ENUM_TYPES:
        return [{"enum_id": int(v["enum_id"])} for v in values if v.get("enum_id")]
    if field["type"] == "multitext":
        return [{"value": v["value"], "enum_code": v.get("enum_code") or "WORK"} for v in values]
    return [{"value": v.get("value")} for v in values]


def normalize(values: list | None) -> tuple:
    """Ikki qiymatni solishtirish uchun yagona ko'rinish."""
    if not values:
        return ()
    out = []
    for v in values:
        if not isinstance(v, dict):
            out.append(str(v))
        elif v.get("enum_id"):
            out.append(f"e{int(v['enum_id'])}")
        else:
            val = v.get("value")
            out.append(str(val).strip() if val is not None else "")
    return tuple(sorted(x for x in out if x != ""))


def _to_int(v) -> int | None:
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None
