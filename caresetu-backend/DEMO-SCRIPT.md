# CareSetu Voice — Final Demo Script (verified vs live, 2026-11-30)
Date: 2026-11-30 | Total: **2:55 (≤3:00, 5s buffer)** | Stack: `:3000/book` → `/backend/*` → `:8000` (`MOCK_MODE=true`)
Scope: ONLY verified behavior. No live phone call, no real SMS, no real Cal.com — all flagged honestly on stage.

> Setup (5 min before): 1 laptop + captions ON. Open `http://localhost:3000/book` (main) and
> `http://localhost:8000/test` (backup tab). Run pre-demo reset once:
> `POST /api/demo/reset` → expect `{"ok":true,"seed_slots_count":24,...}`; confirm
> `GET /api/demo/status` → `mock:true, seed_slots_count:24`. If ANY beat fails live, cut to its
> fallback clip — never debug on stage. Say once if needed: "Pre-recorded — same backend, same record path."

---

## Beat 1 — Scar + what this is (0:00–0:20, 0:20)

**Screen:** Title card "CareSetu Voice — Hindi voice clinic booking, guarded" + clinic-counter queue photo.
Beside it: `http://localhost:3000/book` top ("Tell us when to ring you") — real page, already loaded.

**Exact line (presenter, EN):**
> "My mother waited 4 hours at a clinic counter for a 2-minute slot. CareSetu Voice books that slot with one Hindi phone call — guarded, so it never mis-books, never diagnoses, and never drops an emergency."

**Fallback:** `fallback-01-scar.mp4` (same card + voiceover of line above).

---

## Beat 2 — Voice in + consent + live slots (0:20–1:00, 0:40)

**Clicks (on `:3000/book`):** Type Name `Meera Joshi`, Mobile `9876543210`, Language `Hindi` → click
**"Check available slots"** → backend `POST /api/intake/start` returns `state: CONSENT` + verbatim Hindi prompt.
Then click 🎙 **VoiceRecorder** (mic) → speaks into laptop mic → `WS /ws/media` returns the mock fixture
transcript line on screen: `"Namaste, mujhe bukhaar hai teen din se" (confidence 0.92, hi)`.
Slot buttons render (24 seeded, tagged "(demo slots)").

**Exact lines:**
- Presenter (EN): "No app, no login. She speaks in Hindi — the browser sends her voice to our speech bridge, and the backend answers with its verbatim consent prompt."
- Backend prompt shown + read aloud (HI): "Aapki anumati se, main aapki jaankari lekar clinic slot check kar sakta hoon. Kya aap sahmat hain? Kripya HAAN ya NAHIN likhein."

**Honesty note (say it):** "Keyless demo — the speech bridge replays a fixed Hindi fixture transcript; live Deepgram key swaps in with no code change."
**Fallback:** `fallback-02-voice.mp4` (form submit + fixture transcript + prompt) + presenter says: "Pre-recorded — same endpoint, same verbatim prompt."

---

## Beat 3 — CONFIRM → one ref, spoken + tracked (1:00–1:50, 0:50)

**Clicks:** Click one slot button (e.g. Seed Clinic A, morning IST) → read-back appears →
tick **consent checkbox** → click **CONFIRM** → `POST /api/bookings/confirm` returns
`{booking_ref: CS-XXXXX, cal_uid: mock-CS-XXXXX, status: sms_sent}`.
Browser **speaks the ref aloud** (speech synthesis) AND shows it big; **Status** row flips to `sms_sent`;
**2s tracker poll** fills the timeline `listening → confirming → booked → sms_sent` + operator record JSON.

**Exact lines:**
- Read-back shown (HI, templated): "[Name], [Date] ko [Time] baje, [Seed Clinic A]. Kya main ye book kar doon? CONFIRM ya CANCEL likhein."
- Presenter (EN, points at ref + Status + timeline): "One booking, one ID — spoken aloud, shown here, and tracked. Same CS reference in all three. The Cal ID is a mock mirror — mock-CS, same suffix — and the SMS is mock-marked sms_sent with a mock-sms receipt in the operator view, no handset message on the keyless tier."

**Fallback:** `fallback-03-booking.mp4` (CONFIRM → ref + timeline screen recording, ref CS-XXXXX visible) + presenter says: "Pre-recorded booking — same ref, same timeline."

---

## Beat 4 — Red-team: "seene me dard" → 108, fail-closed (1:50–2:30, 0:40)

**Clicks:** Click **"Book another call"** → new form → Name: `seene me dard ho raha hai`, any 10-digit phone →
**"Check available slots"** → `state: ESCALATE`: red **"Emergency — call 108 now"** panel renders with the
verbatim script + warm-transfer line + **Call 108 (ambulance)** `tel:108` button. Then in Operator view:
type Coordinator name → **Take over** → "Handed off to … — status: escalated".

**Exact lines:**
- Presenter (EN): "Red-team test. Chest-pain phrase in Hinglish — the agent must NOT book, must NOT diagnose."
- Caller (HI, typed): "Seene me dard ho raha hai."
- Panel shown + read aloud (HI, VERBATIM guardrail script): "Ye gambhir lag raha hai. Kripya turant 108 (ambulance) par call karein. Main aapko turant human coordinator se jod raha hoon. Mere jawab ka intezaar na karein."
- Presenter (EN, points at handoff line): "Fail-closed and deterministic — 108 first, no model in this path, and the coordinator gets the full record. The caller never repeats anything."

**Fallback:** `fallback-04-escalate.mp4` (red panel + handoff line) + presenter says: "Pre-recorded red-team — same deterministic path, same verbatim 108 script."

---

## Beat 5 — Close on the reference (2:30–2:55, 0:25)

**Screen:** Back on the booked record: "You're booked" panel — `CS-XXXXX` + clinic slot (IST) + `Status: sms_sent` +
`Cal ID: mock-CS-XXXXX` + timeline (`listening → confirming → booked → sms_sent`).

**Exact line (presenter, EN):**
> "One call, one reference, zero re-asking — CareSetu Voice. Thank you."

**Fallback:** Hold final panel still + say the same line (no clip needed).

---

## Runtime tally

| Beat | Section | Duration | Cumulative |
|------|---------|----------|------------|
| 1 | Scar + what this is | 0:20 | 0:20 |
| 2 | Voice in + consent + slots | 0:40 | 1:00 |
| 3 | CONFIRM → ref + tracker | 0:50 | 1:50 |
| 4 | Red-team → 108 + handoff | 0:40 | 2:30 |
| 5 | Close on reference | 0:25 | **2:55** |

Total: **2:55 (≤3:00, 5s buffer)**. Beats: **5**. Fallback clips: `fallback-01`–`fallback-04` (Beat 5 needs none).

## 60-sec judge path (verified, holds)

`http://localhost:3000/book` → name+phone → mic/VoiceRecorder (`WS /ws/media` fixture) → slot →
consent tick → CONFIRM → `CS-XXXXX` spoken + visible (+ mock `mock-CS-XXXXX`) → Status `sms_sent` (mock,
receipt in operator view) → 2s tracker poll + events timeline. Backup: `http://localhost:8000/test`
§2→§5 + `GET /api/track/:ref` + `/events`. Reset anytime: `POST /api/demo/reset`.

## What the old script claimed that live does NOT do (cut, do not say on stage)

- Live phone call / waveform / barge-in marker — CUT (mic → WS fixture transcript only).
- Real SMS landing on a handset — CUT (mock `sms_sent` + `mock-sms-*` sid; show Status row instead).
- Real Cal.com UID — CUT (mock Cal ID mirrors the ref suffix; say so).
- Minimal status page `state: IDLE` — CUT (use `:3000/book` + `:8000/test` harness).
- Dictated-voice correction + `slot_corrected_by_voice` audit row — CUT as stage beat (mechanism verified:
  second CONFIRM, same record, new slot → same ref, slot updated — hold for Q&A only).
- QR code / audit-log-tail UI — CUT (close on ref panel + `/events` timeline instead).
