"""amoCRM REST API v4 mijozi (uzoq muddatli token bilan).

amoCRM cheklovi: bitta integratsiya uchun soniyasiga 7 tadan ko'p so'rov yuborilmaydi,
shuning uchun har bir so'rov orasida kamida ~0.16 soniya kutiladi va 429 javobida qayta urinadi.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterator
from typing import Any

import requests

log = logging.getLogger("lisan_crm.amo")


class AmoError(Exception):
    def __init__(self, message: str, status: int | None = None, body: Any = None):
        super().__init__(message)
        self.status = status
        self.body = body


class AmoAuthError(AmoError):
    """Token noto'g'ri, muddati o'tgan yoki bekor qilingan."""


class AmoClient:
    PAGE_LIMIT = 250

    def __init__(self, subdomain: str, token: str, domain: str = "amocrm.ru",
                 min_interval: float = 0.16, timeout: int = 30, session: requests.Session | None = None):
        if not token:
            raise AmoAuthError("AMO_TOKEN berilmagan (.env faylini tekshiring)")
        self.base_url = f"https://{subdomain}.{domain}"
        self.min_interval = min_interval
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "LisanAcademy-CRM/1.0",
        })
        self._lock = threading.Lock()
        self._last_call = 0.0

    # ------------------------------------------------------------------ asos
    def _throttle(self) -> None:
        with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last_call)
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()

    def request(self, method: str, path: str, params: dict | None = None,
                json: Any = None, retries: int = 4) -> Any:
        url = path if path.startswith("http") else self.base_url + path
        delay = 1.0
        for attempt in range(retries + 1):
            self._throttle()
            try:
                resp = self.session.request(method, url, params=params, json=json, timeout=self.timeout)
            except requests.RequestException as exc:
                if attempt >= retries:
                    raise AmoError(f"amoCRM bilan aloqa yo'q: {exc}") from exc
                time.sleep(delay)
                delay *= 2
                continue

            if resp.status_code == 204:
                return None
            if resp.status_code == 401:
                raise AmoAuthError("amoCRM tokeni qabul qilinmadi (401). Yangi uzoq muddatli token oling.",
                                   401, resp.text[:500])
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                log.warning("amoCRM %s javob berdi, %.1f s dan keyin qayta urinaman", resp.status_code, delay)
                time.sleep(delay)
                delay *= 2
                continue
            if resp.status_code == 404:
                return None
            if resp.status_code >= 400:
                try:
                    body = resp.json()
                except ValueError:
                    body = resp.text[:1000]
                raise AmoError(f"amoCRM xatosi {resp.status_code}: {_short(body)}", resp.status_code, body)
            try:
                return resp.json()
            except ValueError:
                return None
        raise AmoError("amoCRM javob bermadi")

    def get(self, path, params=None):
        return self.request("GET", path, params=params)

    def paginate(self, path: str, key: str, params: dict | None = None) -> Iterator[dict]:
        params = dict(params or {})
        params.setdefault("limit", self.PAGE_LIMIT)
        page = 1
        while True:
            params["page"] = page
            data = self.get(path, params)
            if not data:
                return
            items = (data.get("_embedded") or {}).get(key) or []
            yield from items
            if len(items) < params["limit"] or not (data.get("_links") or {}).get("next"):
                return
            page += 1

    # --------------------------------------------------------- akkaunt/sxema
    def get_account(self) -> dict:
        return self.get("/api/v4/account", {"with": "users_groups,task_types,datetime_settings"}) or {}

    def iter_users(self) -> Iterator[dict]:
        return self.paginate("/api/v4/users", "users")

    def get_pipelines(self) -> list[dict]:
        data = self.get("/api/v4/leads/pipelines") or {}
        return (data.get("_embedded") or {}).get("pipelines") or []

    def get_custom_fields(self, entity: str) -> list[dict]:
        return list(self.paginate(f"/api/v4/{entity}/custom_fields", "custom_fields"))

    # ---------------------------------------------------------------- lidlar
    def iter_leads(self, updated_from: int | None = None) -> Iterator[dict]:
        params = {"with": "contacts", "order[updated_at]": "asc"}
        if updated_from:
            params["filter[updated_at][from]"] = int(updated_from)
        return self.paginate("/api/v4/leads", "leads", params)

    def get_lead(self, lead_id: int) -> dict | None:
        return self.get(f"/api/v4/leads/{int(lead_id)}", {"with": "contacts"})

    def update_lead(self, lead_id: int, body: dict) -> dict:
        return self.request("PATCH", f"/api/v4/leads/{int(lead_id)}", json=body) or {}

    def create_leads_complex(self, items: list[dict]) -> list[dict]:
        return self.request("POST", "/api/v4/leads/complex", json=items) or []

    def get_lead_notes(self, lead_id: int) -> list[dict]:
        return list(self.paginate(f"/api/v4/leads/{int(lead_id)}/notes", "notes",
                                  {"order[updated_at]": "desc"}))

    def add_lead_note(self, lead_id: int, text: str) -> dict:
        data = self.request("POST", f"/api/v4/leads/{int(lead_id)}/notes",
                            json=[{"note_type": "common", "params": {"text": text}}]) or {}
        notes = (data.get("_embedded") or {}).get("notes") or []
        return notes[0] if notes else {}

    # ------------------------------------------------------------- kontaktlar
    def iter_contacts(self, updated_from: int | None = None) -> Iterator[dict]:
        params = {"order[updated_at]": "asc"}
        if updated_from:
            params["filter[updated_at][from]"] = int(updated_from)
        return self.paginate("/api/v4/contacts", "contacts", params)

    def get_contact(self, contact_id: int) -> dict | None:
        return self.get(f"/api/v4/contacts/{int(contact_id)}")

    def update_contact(self, contact_id: int, body: dict) -> dict:
        return self.request("PATCH", f"/api/v4/contacts/{int(contact_id)}", json=body) or {}

    # -------------------------------------------------------------- vazifalar
    def iter_tasks(self, updated_from: int | None = None) -> Iterator[dict]:
        params = {"order[updated_at]": "asc"}
        if updated_from:
            params["filter[updated_at][from]"] = int(updated_from)
        return self.paginate("/api/v4/tasks", "tasks", params)

    def create_task(self, task: dict) -> dict:
        data = self.request("POST", "/api/v4/tasks", json=[task]) or {}
        tasks = (data.get("_embedded") or {}).get("tasks") or []
        return tasks[0] if tasks else {}

    def update_task(self, task_id: int, body: dict) -> dict:
        return self.request("PATCH", f"/api/v4/tasks/{int(task_id)}", json=body) or {}

    # ------------------------------------------------------- o'chirilganlar
    def deleted_entity_ids(self, event_type: str, since: int) -> list[int]:
        """event_type: 'lead_deleted' yoki 'contact_deleted'."""
        params = {"filter[type]": event_type, "filter[created_at][from]": int(since)}
        ids = []
        for ev in self.paginate("/api/v4/events", "events", {**params, "limit": 100}):
            if ev.get("entity_id"):
                ids.append(int(ev["entity_id"]))
        return ids


class MissingTokenClient:
    """AMO_TOKEN berilmaganda ishlatiladi: platforma ishlayveradi, amoCRM'ga murojaat xato qaytaradi."""

    def __getattr__(self, name):
        def _fail(*args, **kwargs):
            raise AmoAuthError("AMO_TOKEN berilmagan — .env faylini to'ldiring (README, 2.2-bo'lim)")
        return _fail


def _short(body: Any) -> str:
    if isinstance(body, dict):
        title = body.get("title") or body.get("detail") or ""
        errs = body.get("validation-errors") or body.get("errors")
        return f"{title} {errs}".strip()[:400] if errs else str(title or body)[:400]
    return str(body)[:400]
