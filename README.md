# CareSetu Voice — Hindi voice intake → real clinic booking

Voice-first post-discharge follow-up for Hindi-speaking caregivers: speak a 60-second intake,
hold a live Cal.com slot, hear the reference ID spoken aloud, get an SMS recap, track it live.
Built for Build for Bharat (Scaler × Wispr), Healthcare access theme.

## Repos in one minute

| What | Where | Start |
|---|---|---|
| Backend API (FastAPI + Postgres, keyless demo) | `caresetu-backend/` | `cd caresetu-backend && docker compose up --build` → http://localhost:8000 (`/`, `/healthz`, `/test`) |
| Web app (Next.js) | `caresetu-web/` | see `caresetu-web/README.md` |
| Frontend build spec (no-design contract) | `FRONTEND-SPEC.md` | full endpoint + data-shape reference |

Backend needs **no secret keys**: boots with no `.env` file (`MOCK_MODE=true`, 24 seeded slots).
Copy `.env.example` → `.env` only to add real Cal.com / Deepgram / Twilio keys.

## Demo in 60 seconds

1. `POST /api/intake/start` (Hindi name + 10-digit phone) → machine speaks consent.
2. `POST /api/slots/check` → 24 seeded slots.
3. `POST /api/bookings/confirm` (CONFIRM + consent) → booking ref `CS-XXXXX`, spoken aloud.
4. `GET /api/track/CS-XXXXX` → `sms_sent` + slot. Photo-slip + emergency 108 screen included.

## Docs

- `FRONTEND-SPEC.md` — every endpoint, verbatim Hindi strings, happy-path + branches.
- `caresetu-backend/README.md` — backend quickstart, endpoints, env table, AI-eval checklist.
