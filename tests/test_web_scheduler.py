from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import datetime

from aiohttp.test_utils import TestClient, TestServer
from sqlalchemy import select

from lisanbot.models import JobRun, Outbox, Task
from lisanbot.scheduler import Scheduler
from lisanbot.services import integrations
from lisanbot.web import build_app


async def test_scheduler_runs_all_jobs_without_errors(ctx, team, monkeypatch):
    async def no_fx(session):
        return None

    monkeypatch.setattr(integrations, "update_fx", no_fx)
    sch = Scheduler(ctx)
    # 16:05 Toshkent (11:05 UTC) — kunlik reja; keyin ertasi 09:05 (04:05 UTC) — hisobot
    await sch.tick(datetime(2026, 12, 1, 11, 5))
    await sch.tick(datetime(2026, 12, 2, 4, 5))
    async with ctx.sessionmaker() as s:
        names = {j.name for j in await s.scalars(select(JobRun))}
        assert {"daily_plan", "daily_report", "backup", "payroll_close"} <= names
        assert await s.scalar(select(Task).where(Task.kind == "verify"))
        errors = [o.text for o in await s.scalars(select(Outbox)) if "xatosi" in o.text]
        assert not errors, errors
        report = [o for o in await s.scalars(select(Outbox)) if (o.dedup_key or "").startswith("report:")]
        assert report and "Kunlik hisobot" in report[0].text


async def test_web_endpoints(ctx):
    cfg = ctx.config.__class__(**{**ctx.config.__dict__, "zoom_webhook_secret": "zs", "stripe_webhook_secret": "whsec_x"})
    ctx.config = cfg
    client = TestClient(TestServer(build_app(ctx)))
    await client.start_server()
    try:
        r = await client.get("/health")
        assert r.status == 200 and (await r.json())["ok"]

        body = json.dumps({"event": "endpoint.url_validation", "payload": {"plainToken": "abc"}}).encode()
        ts = str(int(time.time()))
        sig = "v0=" + hmac.new(b"zs", f"v0:{ts}:{body.decode()}".encode(), hashlib.sha256).hexdigest()
        r = await client.post("/webhooks/zoom", data=body, headers={"x-zm-request-timestamp": ts, "x-zm-signature": sig})
        assert r.status == 200
        assert (await r.json())["encryptedToken"] == hmac.new(b"zs", b"abc", hashlib.sha256).hexdigest()
        r = await client.post("/webhooks/zoom", data=body, headers={"x-zm-request-timestamp": ts, "x-zm-signature": "v0=x"})
        assert r.status == 401
        r = await client.post("/webhooks/stripe", data=b"{}", headers={"Stripe-Signature": "t=1,v1=bad"})
        assert r.status == 400
    finally:
        await client.close()
