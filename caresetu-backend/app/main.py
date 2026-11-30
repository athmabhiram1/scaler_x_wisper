"""Lane A: FastAPI app, lifespan, raw-body webhook mount, route wiring, /healthz.

Freeze §4: /webhooks/* raw bytes are captured BEFORE any JSON parsing so
Lane C HMAC verification (Cal x-cal-signature-256, Twilio X-Twilio-Signature)
sees the exact wire bytes. Lane B/C routers are wired lazily — this file must
boot green even when those lanes have not landed yet.
"""
import importlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from . import config
from .db.seed import SEED_SLOT_COUNT, ensure_tables_and_seed, get_seed_slots

log = logging.getLogger("caresetu")
_engine = None
_db_ok = False


async def _get_engine():
    global _engine
    if _engine is not None:
        return _engine
    try:
        from sqlalchemy.ext.asyncio import create_async_engine

        url = config.DATABASE_URL
        # asyncpg driver for postgres:// URLs.
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        _engine = create_async_engine(url, pool_pre_ping=True)
    except Exception as exc:  # never crash boot on missing driver/URL
        log.warning("db engine unavailable: %s", exc)
        _engine = None
    return _engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _db_ok
    # Tables + seed on boot; failure degrades to mock, never crashes.
    try:
        engine = await _get_engine()
        if engine is not None:
            seeded = await ensure_tables_and_seed(engine)
            _db_ok = seeded == SEED_SLOT_COUNT
            if not _db_ok:
                _db_ok = bool(config.MOCK_MODE)
        else:
            _db_ok = bool(config.MOCK_MODE)
    except Exception as exc:
        log.warning("lifespan db init failed (mock continues): %s", exc)
        _db_ok = bool(config.MOCK_MODE)
    app.state.seed_slots = get_seed_slots()
    yield
    try:
        if _engine is not None:
            await _engine.dispose()
    except Exception:
        pass


app = FastAPI(title="CareSetu", lifespan=lifespan)


@app.middleware("http")
async def capture_webhook_raw_body(request: Request, call_next):
    """Freeze §4: preserve raw bytes for /webhooks/* BEFORE JSON parsing."""
    if request.url.path.startswith("/webhooks/"):
        body = await request.body()

        async def _receive():
            return {"type": "http.request", "body": body, "more_body": False}

        request._receive = _receive  # type: ignore[attr-defined]
        request.state.raw_body = body
    return await call_next(request)


def _try_include(module_path: str, attr: str = "router"):
    """Wire a Lane B/C router if it exists; skip silently otherwise."""
    try:
        module = importlib.import_module(module_path)
        router = getattr(module, attr, None)
        if router is not None:
            app.include_router(router)
            log.info("wired %s", module_path)
    except ImportError:
        pass  # lane not landed yet — Lane A boots standalone
    except Exception as exc:
        log.warning("router %s skipped: %s", module_path, exc)


# Lane B (owned by Lane B — do not define here, only wire when present).
_try_include("app.routes.intake")
_try_include("app.routes.demo")
# Lane C (owned by Lane C — do not define here, only wire when present).
_try_include("app.routes.booking")
_try_include("app.routes.takeover")
_try_include("app.routes.photo")
_try_include("app.routes.webhooks")


def _health_payload() -> dict:
    slots = getattr(app.state, "seed_slots", None) or get_seed_slots()
    return {
        "ok": True,
        "db": _db_ok or bool(config.MOCK_MODE),
        "seed_slots_count": len(slots),
        "mock": bool(config.MOCK_MODE),
    }


@app.get("/healthz")
async def healthz():
    return JSONResponse(_health_payload())


# Compose healthcheck alias (same payload).
@app.get("/health")
async def health():
    return JSONResponse(_health_payload())


@app.get("/test")
async def test_page():
    """Dev-only backend test harness (single static file, no framework)."""
    import os as _os

    p = _os.path.join(_os.path.dirname(__file__), "static", "test.html")
    return FileResponse(p, media_type="text/html")


@app.get("/", response_class=HTMLResponse)
async def index():
    """Root status page (Lane A): neat server-rendered HTML, zero keys needed."""
    payload = _health_payload()
    mock_badge = (
        '<span style="background:#fef3c7;color:#92400e;padding:2px 10px;'
        'border-radius:999px;font-weight:bold;">MOCK_MODE=true (keyless demo)</span>'
        if payload["mock"]
        else '<span style="background:#d1fae5;color:#065f46;padding:2px 10px;'
        'border-radius:999px;font-weight:bold;">MOCK_MODE=false (live keys)</span>'
    )
    slots = getattr(app.state, "seed_slots", None) or get_seed_slots()
    clinics = sorted({s["clinic"] for s in slots})
    clinic_items = "".join(
        f"<li>{c} — {sum(1 for s in slots if s['clinic'] == c)} slots</li>"
        for c in clinics
    )
    slot_rows = "".join(
        f"<li><code>{s['start_utc']}</code> · {s['clinic']}</li>"
        for s in slots[:8]
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<link rel="icon" href="data:,">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CareSetu Voice — status</title></head>
<body style="font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;">
<h1>CareSetu Voice</h1>
<p>Hindi voice intake + clinic slot booking over a phone call: verify, consent, collect, book — with fail-closed emergency screening.</p>
<p>{mock_badge}</p>
<h2>Live endpoints</h2>
<ul>
<li><a href="/healthz">GET /healthz</a> — health JSON {payload}</li>
<li><code>POST /api/slots/check</code> — e.g. <code>{{"record_id":"&lt;uuid&gt;","date":"2026-12-01","timeZone":"Asia/Kolkata"}}</code> (Lane C; mock returns the 24 seeded slots)</li>
<li><a href="/api/track/CS-XXXXX">GET /api/track/CS-XXXXX</a> — booking tracker demo (Lane B; replace CS-XXXXX with a real booking_ref)</li>
</ul>
<h2>Seeded clinics ({len(clinics)} clinics, {len(slots)} slots)</h2>
<ul>{clinic_items}</ul>
<h3>First 8 slots (UTC)</h3>
<ul>{slot_rows}</ul>
<p><small>CareSetu backend · Lane A scaffold · Round 2 · 2026-11-27</small></p>
</body></html>"""
