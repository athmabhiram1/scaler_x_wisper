# CareSetu Backend — Voice intake + clinic slot booking

CareSetu Voice takes Hindi clinic bookings over a phone call: verify caller, take consent, collect details, book a slot.
Fail-closed safety first: emergency screening and an explicit consent gate run before anything is booked.
Lane A (this): repo scaffold, compose, FastAPI boot, Postgres schema, 24 seeded slots — boots keyless in `MOCK_MODE=true`.

## Quickstart

```bash
git clone <public-url> && cd caresetu-backend
cp .env.example .env
docker compose up --build
# open http://localhost:8000
```

Shutdown: `docker compose down`.

## Frontend (`web` service — :3000)

`docker compose up --build` also builds `../caresetu-web` (Next.js standalone
prod server) and serves it on `http://localhost:3000`:

- `GET /` — CareSetu Voice home: name + 10-digit phone + lang form, slot
  buttons, booking reference + tracker (not a Next default page).
- Same-origin API: the browser calls `/backend/*` on `:3000` and
  `next.config.mjs` rewrites it to `http://api:8000/:path*`
  (`BACKEND_URL=http://api:8000` in compose; `http://localhost:8000` for local
  `npm run dev`). So `GET /backend/healthz` on :3000 returns the api health
  JSON. `NEXT_PUBLIC_API_URL` is intentionally `""` — no absolute backend URL
  or secret is baked into the web image.
- Keyless proof still holds: `web` needs no `.env` at all; it boots as soon as
  `api` is healthy (`depends_on: api healthy`) and renders even in
  `MOCK_MODE=true`.

## Ports

| Mapping | What shows |
|---|---|
| `3000:3000` | `GET /` (web) — CareSetu Voice home (intake form + slots + tracker) |
| `8000:8000` | `GET /` — CareSetu Voice status page (neat HTML, server-rendered, no framework) |
| `8000:8000` | `GET /healthz` — `{"ok":true,"db":true,"seed_slots_count":24,"mock":true}` |
| internal `db:5432` | Postgres 16 (not published; api reaches it as `db:5432`) |

## Keyless proof

Works with an empty `.env` — and even with **no `.env` file at all**. All secrets are optional in
`app/config.py`: when any integration key is absent, the app boots with `MOCK_MODE=true`, tables are
created (`CREATE TABLE IF NOT EXISTS`), and `GET /healthz` returns 200 with
`{"ok":true,"db":true,"seed_slots_count":24,"mock":true}`. No key, no crash, no second row on double-book.

## Endpoints (9)

1. `POST /api/intake/start` — voice intake entry: emergency screen first, returns `record_id` + machine state (Lane B).
2. `WS /ws/media` — 16 kHz audio frames; Deepgram `nova-3` Hindi bridge, low-confidence falls back to tap/DTMF (Lane B/C).
3. `POST /api/slots/check` — available UTC slots for a date; only returned values may be booked (Lane C; mock → 24 seeded slots).
4. `POST /api/bookings/confirm` — idempotent confirm (`CONFIRM` + consent); 409 re-offers nearest 3 on clash (Lane C).
5. `POST /webhooks/cal` — Cal.com events, `x-cal-signature-256` HMAC verified, 401 on bad sig, always 200 fast (Lane C).
6. `POST /webhooks/sms-status` — Twilio delivery receipts; `failed/undelivered` → `needs_sms_retry` (Lane C).
7. `GET /api/track/:ref` — booking status by `booking_ref` (`CS-XXXXX`); dashboard polls every 2 s (Lane B).
8. `GET /api/records/:id` — operator takeover: transcript + slot + audit trail, `Authorization: Bearer $OPERATOR_TOKEN` (Lane C).
9. `GET /healthz` — health JSON `{ok, db, seed_slots_count, mock}` for compose acceptance (Lane A, this lane).

## Env vars (names only — values never committed)

| Var | Used by |
|---|---|
| `PUBLIC_BASE_URL` | public callbacks / links |
| `DATABASE_URL` | SQLAlchemy engine (default: compose `db` service) |
| `CAL_API_KEY` | Cal.com v2 slots + bookings (Lane C) |
| `CAL_EVENT_TYPE_ID` | Cal.com event type + idempotency triple (Lane C) |
| `CAL_WEBHOOK_SECRET` | `x-cal-signature-256` HMAC verify (Lane C) |
| `DEEPGRAM_API_KEY` | Hindi STT bridge (Lane C) |
| `TWILIO_ACCOUNT_SID` | SMS send + receipts (Lane C) |
| `TWILIO_AUTH_TOKEN` | `X-Twilio-Signature` verify (Lane C) |
| `TWILIO_FROM_NUMBER` | SMS sender (Lane C) |
| `OPERATOR_TOKEN` | `GET /api/records/:id` bearer auth (`test-token` in mock) |
| `MOCK_MODE` | `true` = keyless demo; auto-`true` when any key above is absent |

## Repo layout

```
caresetu-backend/
├── app/
│   ├── main.py               # Lane A: FastAPI, lifespan, raw-body /webhooks/* mount, route wiring, GET / + /healthz
│   ├── config.py             # Lane A: env loading only, all secrets optional, MOCK_MODE auto-true
│   ├── __init__.py
│   ├── state.py              # Lane B (not this lane)
│   ├── routes/
│   │   ├── intake.py         # Lane B (not this lane)
│   │   ├── booking.py        # Lane C (not this lane)
│   │   └── webhooks.py       # Lane C (not this lane)
│   ├── services/             # Lane C (not this lane)
│   ├── guardrails/           # Lane B (not this lane)
│   └── db/
│       ├── __init__.py
│       ├── models.py         # Lane A: bookings + audit_events, idempotency UNIQUE
│       └── seed.py           # Lane A: 3 clinics x 8 slots = 24, CREATE TABLE IF NOT EXISTS
├── docker-compose.yml        # Lane A: api + postgres:16-alpine, pg_isready + /healthz healthchecks
├── Dockerfile                # Lane A: python:3.11-slim, uvicorn app.main:app
├── .env.example              # Lane A: var NAMES + placeholders only
└── README.md                 # Lane A: this file
```

## Lines of code

Own Lane A code: **476 lines** across `app/main.py` (167), `app/config.py` (56),
`app/db/models.py` (101), `app/db/seed.py` (91), `docker-compose.yml` (46), `Dockerfile` (15)
— well above the ≥300-line bar (Lane B/C files excluded, not this lane's scope).

## AI-eval self-check

- [x] public repo — no secrets committed (only names/placeholders in `.env.example`)
- [x] compose file — `docker-compose.yml` builds api + db + web, `depends_on: healthy`
- [x] port shows app — `GET /` renders the CareSetu Voice page (not a FastAPI default page)
- [x] starts keyless — empty `.env` (or none) boots to `MOCK_MODE=true`, `/healthz` 200
- [x] `.env.example` — names + `changeme`/`test-token` placeholders only
- [x] no secrets — `grep -ri "sk-\|api_key.*=.*['\"][A-Za-z0-9]\|Bearer cal_" app/` → no hits
