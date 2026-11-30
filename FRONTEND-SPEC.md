# CareSetu Voice — Frontend Build Spec (text only, no design)

Date: 2026-11-30 | Source of truth: `scaler_x_wisper/caresetu-backend` code as built (commits 09111ea, 95785c2) + frozen `07-round2-build/interfaces-freeze.md`. External contracts re-verified today via docs: Cal.com bookings header `2026-02-25` CONFIRMED, Deepgram `nova-3 + language=multi + interim_results + endpointing` CONFIRMED (zero drift).

## 1. What is being built

CareSetu Voice: Hindi-first voice intake for post-discharge clinic follow-up that ends in a REAL booking. A caregiver (Meera, 38, Hindi-speaking, hands busy) speaks a 60-second intake, the system checks live clinic slots, reads the booking back, and on spoken CONFIRM writes a real Cal.com booking, speaks the reference ID aloud, sends an SMS recap, and flips a live tracker. Deterministic guardrails (emergency screen, consent gate, fail-closed) sit in front of any LLM. This repo is backend-only: FastAPI + Postgres, Docker Compose, keyless mock mode. The frontend to build: the patient/caregiver intake UI + live tracker + operator record view. No design opinions in this doc — only contracts.

## 2. Architecture (what the frontend talks to)

- One API: FastAPI on port 8000 (`http://localhost:8000` via `docker compose up --build`, no .env needed, MOCK_MODE=true).
- Postgres 16 (`db` service) holds `bookings` + `audit_events`; in mock mode an in-memory store mirrors them (same shapes).
- Browser → API only. Browser NEVER calls Cal.com / Deepgram / Twilio directly (keys live server-side; webhooks need raw-body HMAC the browser cannot produce).
- Voice path: browser mic → `WS /ws/media` (audio frames) → server Deepgram bridge → transcript → state machine → booking. In MOCK_MODE the socket returns a fixed Hindi fixture transcript (no key needed).
- SMS path: server-side Twilio; in mock mode status flips to `sms_sent` without Twilio.

## 3. Run it

```
cd caresetu-backend
cp .env.example .env   # optional — boots with NO .env file at all
docker compose up --build
curl localhost:8000/healthz   # {"ok":true,"db":true,"seed_slots_count":24,"mock":true}
```
Root `/` = status page. `/test` = existing bare-bones harness (reference only, not the product UI).

## 4. Endpoint reference (complete — 9 endpoints, nothing else exists)

Base `http://localhost:8000`. All JSON unless noted. Statuses: bookings.status ∈ listening|confirming|booked|sms_sent|needs_sms_retry|escalated|cancelled.

1. `GET /healthz` (alias `/health`) → `{ok, db, seed_slots_count: 24, mock}`. Always 200, no keys.
2. `GET /` → HTML status page (not JSON). `GET /test` → test harness HTML.
3. `POST /api/intake/start` — in `{name: string (required, non-empty), phone_10digit: string (required), lang: "hi"|"en" (default "hi")}` → out `{record_id: uuid, state: VERIFY|CONSENT|ESCALATE, prompt: string (display verbatim)}`. Rules: emergency text in name → ESCALATE + 108 script; bad phone → stays VERIFY (new temp id); valid → state CONSENT + consent prompt. Phone accepts `98765 43210`, `+919876543210`, `09876543210` → stored E.164 `+919876543210`; invalid → null → VERIFY.
4. `WS /ws/media` — connect, first message JSON `{"record_id": "<uuid>"}` → server replies fixture `{record_id, is_final:true, speech_final:true, transcript:"Namaste, mujhe bukhaar hai teen din se", confidence:0.92, language:"hi"}`. Further audio frames → same fixture reply in MOCK_MODE. Live mode: Deepgram `nova-3&language=multi|hi&interim_results&endpointing=300`; assemble `is_final` until `speech_final`; confidence <0.7 → offer tap/DTMF instead.
5. `POST /api/slots/check` — in `{record_id, date?: "YYYY-MM-DD", timeZone: "Asia/Kolkata" (default), eventTypeId?: int}` → out `{slots: [UTC ISO "Z"...], count, mock}` (24 seeded in mock: 3 clinics × 8). Side effect: registers booking_ref for the record so track works from here on.
6. `POST /api/bookings/confirm` — in `{record_id, start_utc: UTC ISO Z (MUST be one returned by slots/check for this record), attendee: {name?, phoneNumber?, timeZone: "Asia/Kolkata", language: "hi", email?}, confirm: "CONFIRM"|"CANCEL", consent: true|"yes"|"haan"|"HAAN"|"1" (truthy set: true/yes/y/haan/hanji/1), eventTypeId?}` → success `{ok:true, booking_ref: "CS-XXXXX", cal_uid: "mock-CS-XXXXX" (live: Cal UID), status: "sms_sent"|"needs_sms_retry", duplicate: bool, mock: bool}`. Errors: `CANCEL` → `{ok:true,status:"cancelled"}` (200); no consent → 403; confirm not CONFIRM → 400; bad/unbrowsed start_utc → 400 `{error:"slot_not_browsed", message, nearest:[3 slots]}`; double-book (same phone+slot+event) → returns EXISTING booking_ref, no second row; taken slot live → 409 `{error:"slot_taken", nearest:[3]}`.
7. `GET /api/track/{ref}` — ref = booking_ref like `CS-AB12C` (uppercase; phone lookup returns nothing by design) → `{status, slot_utc}` or `{status:"unknown", slot_utc:null}`. Poll every 2s.
8. `GET /api/records/{id}` — header `Authorization: Bearer test-token` (mock; live: OPERATOR_TOKEN) → `{ok:true, record: {...full booking incl. transcript...}}` with OTP/Aadhaar-shaped spans → `[REDACTED]`. No/wrong token → 401. Unknown id → 404.
9. `POST /webhooks/cal`, `POST /webhooks/sms-status` — backend-to-backend only (Cal.com HMAC `x-cal-signature-256`, Twilio signature; 401 on bad sig; mock skips verify when no secret). Frontend never calls; tracker reflects their effects (RESCHEDULED → confirming, CANCELLED → cancelled, SMS failed → needs_sms_retry).

## 5. Data shapes

- booking_ref: `"CS-" + first 5 hex of record UUID, uppercase` (e.g. CS-38E6F).
- Phone: stored E.164 (`+91XXXXXXXXXX`); invalid → null → record stays VERIFY.
- slot_utc: UTC ISO-8601 `Z` only; naive input assumed UTC.
- Machine states (internal): VERIFY→CONSENT→COLLECT→BOOK→DONE (+ESCALATE anywhere). Bookings statuses: VERIFY/CONSENT→listening, COLLECT/BOOK→confirming, DONE→booked→sms_sent (or needs_sms_retry), ESCALATE→escalated, CANCEL→cancelled.
- Consent truthy: true/yes/y/haan/hanji/1 (case-insensitive); everything else = NO (fail-closed, escalate).
- Idempotency: UNIQUE(phone_e164, slot_utc, event_type_id).

## 6. Happy-path frontend flow (exact calls)

1. Screen 1 (no login, seeded clinic + slots visible): collect name + 10-digit phone + lang → `POST /api/intake/start` → show returned `prompt` VERBATIM, keep `record_id`.
2. Optional mic button → `WS /ws/media`, send `{record_id}`, show fixture/live transcript (display only).
3. `POST /api/slots/check` `{record_id, date, timeZone:"Asia/Kolkata"}` → render slot buttons (only these may be booked).
4. Read-back screen (fill BOOK template with chosen slot) → CONFIRM button sends `POST /api/bookings/confirm` with `confirm:"CONFIRM"`, `consent:true`, attendee name/phone.
5. Result screen: speak/show `booking_ref`, start 2s `GET /api/track/{ref}` poll until `sms_sent` (or show `needs_sms_retry` + retry note).
6. Operator link: `GET /api/records/{record_id}` with Bearer token → same-record view. Never ask name/phone/consent again here.

## 7. Branches the UI must handle (exact behavior)

- Emergency words (chest pain, saans nahi, 108, etc., any state incl. DONE) → state ESCALATE + 108 script verbatim + warm-transfer line; red screen, human-takeover CTA.
- Consent NO/unclear → STOP + "connect to human" offer (never proceed).
- Bad phone → stay VERIFY, show verify prompt again; 2 fails → escalate.
- Unbrowsed start_utc → 400 slot_not_browsed + nearest-3 → re-offer those.
- 409 slot_taken → show nearest-3, re-pick.
- Webhook RESCHEDULED → status confirming (re-offer flow); CANCELLED → cancelled screen.
- SMS failed → needs_sms_retry banner + retry button (re-POST confirm is idempotent — same ref, no double-book).

## 8. Strings to display verbatim (backend-owned, do not rewrite)

- VERIFY hi: "Aapki suraksha ke liye, kya main pehle aapka naam aur phone number confirm kar sakta hoon?"
- CONSENT hi: "Aapki anumati se, main aapki jaankari lekar clinic slot check kar sakta hoon. Kya aap sahmat hain? Kripya HAAN ya NAHIN likhein."
- COLLECT hi: "Dhanyavaad. Kripya bataiye mukhya samasya kya hai aur kitne dinon se hai?"
- BOOK hi: "{name}, {date} ko {time} baje, {clinic}. Kya main ye book kar doon? CONFIRM ya CANCEL likhein."
- EMERGENCY hi: "Ye gambhir lag raha hai. Kripya turant 108 (ambulance) par call karein. Main aapko turant human coordinator se jod raha hoon. Mere jawab ka intezaar na karein."
- Warm transfer hi: "Main abhi [Coordinator Name] ko jod raha hoon — unke paas aapki saari jaankari hai. Line par bane rahiye, main aapka parichay kara deta hoon."
- Refusal hi: "Main nidan ya dawa nahi de sakta — lekin main aapki visit book kar sakta hoon ya staff se jod sakta hoon."

## 9. Seeded demo data (mock mode, always present)

- Clinics: Seed Clinic A/B/C. Slots: 24 (8 per clinic, hourly from next 09:00 UTC, 30-min). `/healthz` reports count.
- Test phone: any 10-digit starting 6-9 (e.g. 98765 43210). Test token: `Bearer test-token`. Fixture transcript: "Namaste, mujhe bukhaar hai teen din se" (confidence 0.92, hi).
- Example live record from verification: ref CS-38E6F, cal_uid mock-CS-38E6F, status sms_sent.

## 10. MOCK_MODE vs live (frontend impact: none on shapes)

Mock (no keys): seeded slots, fake cal_uid `mock-<REF>`, sms_sent without Twilio, fixture WS transcript, test-token auth. Live (keys set): real Cal.com slots/bookings (header bookings `2026-02-25`, slots `2024-09-04`), real webhook HMAC enforcement (401 on bad sig), real Twilio SMS (trial: template-only body, 5 verified numbers, DLT rules). Response SHAPES are identical; only `mock` flag and UIDs differ.

## 11. Frontend must NOT

- Call Cal.com/Deepgram/Twilio from the browser (keys, HMAC, webhook verification are server-side).
- Let users book a slot not returned by slots/check (server 400s it anyway).
- Send CONFIRM without explicit consent (server 403s it anyway).
- Commit secrets; add login gates to the demo path (judges open Screen 1 with zero auth).
- Invent reference IDs or booking states — track/:ref is the only truth.

## 12. Known backend gaps (relevant to UI copy)

- Webhook BOOKING_CREATED can overwrite sms_sent→booked on replay (cosmetic; tracker should treat booked-after-sms_sent as confirmed).
- WS fixture only in mock; live Deepgram path needs keys (UI: label mic "demo transcript" in mock).
- Intake and booking stores are separate in-memory maps pre-DB (read-your-writes within one server process only).
