# CareSetu Voice — Multilingual voice intake → real clinic booking

Voice-first post-discharge follow-up for caregivers speaking Hindi today — Tamil, Telugu, Marathi, Bengali, Kannada port as prompt packs with per-turn auto-detect, no architecture change: speak a 60-second intake,
hold a live clinic slot, hear the reference ID spoken aloud, get an SMS recap, track it live —
with deterministic emergency screening before any AI step.
Built for Build for Bharat (Scaler × Wispr Flow), Healthcare access theme. Solo entry.

## Problem and solution

Missed follow-up visits kill: a caregiver leaves the hospital with a paper slip and the instruction
"come back with reports," then faces a 20-field English portal she cannot type. The visit never
happens, the illness relapses, the clinic slot goes waste. CareSetu replaces the form with one
Hindi phone-style call: verify → consent → collect → live slot check → spoken read-back → CONFIRM →
real booking + spoken reference ID + SMS recap + live tracker. One booking, one ID — spoken aloud,
shown on screen, tracked. Emergency phrases ("seene me dard") never book: the agent freezes to a
verbatim 108 script and warm-transfers the full record to a coordinator.

## Users

Primary: Hindi-speaking family caregivers (e.g. Meera, 38, Patna — caring for her father, paper
slip in hand, no English typing). Secondary: clinic coordinators who take over the same record
without re-asking. Scale: ~100,000 discharges/day nationally; 17–27% lost to follow-up; ASHAs miss
30–40% of high-risk newborns. Even 1% kept in follow-up ≈ 1,000 extra kept reviews/day.

## Run it (judges: start here)

```bash
git clone <this-repo>
cd scaler_x_wisper
docker compose up --build
```

No `.env` needed — the app boots keyless in `MOCK_MODE=true` (24 seeded slots, fixture Hindi
transcript, mock SMS marked `sms_sent`). Copy `caresetu-backend/.env.example` → `.env` only to
add real Cal.com / Deepgram / Twilio keys.

| Opens | Shows |
|---|---|
| http://localhost:3000 | Web app — `/book` voice booking flow (no login) |
| http://localhost:8000 | API status page (mock badge, slots, live links) |
| http://localhost:8000/test | Backend test harness (all 9 endpoints clickable) |
| http://localhost:8000/healthz | `{"ok":true,"db":true,"seed_slots_count":24,"mock":true}` |

## What it depends on (and what happens without it)

| Depends on | Live behavior | Keyless fallback (this demo) |
|---|---|---|
| Cal.com v2 (slots → book → webhook HMAC) | Real holds + bookings, 409 → nearest-3 | Seeded 24 slots, `mock-<REF>` Cal IDs, same ref format |
| Deepgram nova-3 streaming (`multi`, interim, endpointing 300) | Real Hindi STT + barge-in | Fixture transcript over the same WS path |
| Twilio SMS (trial: template-only, 5 verified numbers) | Real SMS + delivery callbacks | `sms_sent` status + mock receipt, no handset message |
| Postgres 16 | Persistent bookings + audit | In-memory mirror, same shapes; reseed on boot |

Keyless tier never crashes, never invents values: unbrowsed slots 400, no consent 403, bad signature
401. OCR of the discharge slip runs fully offline (Tesseract, Apache-2.0) with tap-confirm — extracted
values are never trusted without user confirmation.

## 60-second judge path

`/book` → name + 10-digit phone → mic (fixture transcript in mock) → pick a slot → tick consent →
CONFIRM → `CS-XXXXX` spoken aloud + visible + `sms_sent` → 2s tracker poll fills
`listening → confirming → booked → sms_sent`. Red-team: type `seene me dard` → red 108 panel,
no booking, warm transfer. Reset anytime: `POST /api/demo/reset`.

## Repo map

| Path | What |
|---|---|
| `caresetu-backend/` | FastAPI + Postgres API (own code ~2,400+ lines, verified no-secrets) |
| `caresetu-web/` | Next.js web app (`/book` flow + pages, see its README) |
| `FRONTEND-SPEC.md` | No-design build contract: every endpoint, verbatim Hindi strings, branches |
| `caresetu-backend/DEMO-SCRIPT.md` | 2:55 demo script, 5 beats, verbatim lines + fallback clips |
| `docker-compose.yml` (inside each service) | One-command start per service |

## Launch plan

Pilot with 1 Hindi-belt clinic (100 connected calls: booking ≥25%, show ≥60%, ID-error ≤20% or kill);
ASHA network for follow-up reach; coordinator dashboard on the same record from day one. Finale:
real PSTN leg (needs Twilio number + DLT registration) + Deepgram live key + measured red-team pass.

## Team

Solo: Athmabhiram S J — add college/company line before submitting.
