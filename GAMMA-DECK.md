# GAMMA PROMPT FILE — paste everything below the line into Gamma (Paste text / Import markdown)
# Settings in Gamma: theme minimal light, 16:9, font large, language English with Hindi quotes kept as-is.
# After generate: export PDF (≤10 MB), check every Hindi line renders, then submit.

---

# CareSetu Voice
## Multilingual voice intake → real clinic booking, guarded end to end

Solo entry · Build for Bharat Round 2 · Healthcare access · Hindi live today, Hinglish in; same loop ports per language

> Speaker note (30s): "My mother waited 4 hours at a clinic counter for a 2-minute slot. CareSetu books that slot with one Hindi phone call — and proves it with a booking ID the judges can check live."

_Image: split screen — paper discharge slip photo vs phone call screen_

---

# 1. The problem

- Post-discharge patients get a paper slip and "come back with reports" — then face a 20-field English portal they cannot type.
- The visit never happens: 17–27% lost to follow-up; ASHA home visits miss 30–40% of high-risk newborns; OPD no-show runs 15–30% per clinic.
- SMS reminders alone stall: read rates 10–20%, and reviews show only modest lift — booked does not mean attended.

_Image: clinic counter queue photo_

---

# 2. Who it is for

- **Meera, 38, Patna** — Hindi-speaking mother of two, caring for her 65-year-old father, paper slip in hand, no English typing, baby on her hip.
- **Clinic coordinators** — take over the same record without re-asking, via an operator view with full audit trail.
- Scale: ~100,000 discharges/day nationally; 528M Hindi mother-tongue speakers inside a far larger low-literacy caregiver base. Even 1% kept in follow-up ≈ 1,000 extra kept reviews/day.
- Hindi is the live language pack (verbatim scripts + Hinglish + Devanagari/Roman mix); Tamil, Telugu, Marathi, Bengali, Kannada ship as translated prompt packs with per-turn auto-detect — no architecture change.

_Image: caregiver with phone + elderly parent illustration_

---

# 3. The 60-second loop

1. Caller taps mic, speaks Hinglish: "papa kal discharge hue, bukhar tha, follow-up chahiye."
2. Agent verifies identity, takes spoken consent, checks live Cal.com slots.
3. Slot picked → read-back spoken aloud → caller says CONFIRM.
4. Booking written + reference ID spoken digit by digit + SMS recap + live tracker flips to `sms_sent`.
5. Photo of the discharge slip attaches mid-call to the same record (tap-confirm, never auto-trusted).

_Image: 4-panel flow — mic → slots → CONFIRM → ref ID + tracker_

---

# 4. Multilingual by design

- One loop, many language packs: Hindi pack live (verbatim scripts + Hinglish code-switch + Devanagari/Roman mix); Tamil, Telugu, Marathi, Bengali, Kannada ship as translated prompt packs with per-turn auto-detect — no architecture change.
- What carries over: barge-in rules, backchannel handling, digit/number formats, tap-confirm thresholds. Only the verbatim strings swap.
- Why it wins: the same 60-second loop in Patna, Madurai, and Pune — Bharat's language spread is the moat, not a checkbox.

_Image: language packs row — HI live badge + Tamil, Telugu, Marathi, Bengali, Kannada queued_

---

# 5. Live proof, not slides

- One booking, one ID across three surfaces: spoken aloud, `CS-XXXXX` on screen, same UID in the tracker and the Cal.com dashboard.
- Tracker timeline per booking: `listening → confirming → booked → sms_sent`, polled every 2 seconds.
- Public repo boots keyless: `docker compose up` → 24 seeded slots, fixture Hindi transcript, mock SMS — same endpoints as live keys.

_Image: screenshot — booked panel with ref ID + sms_sent + timeline_

---

# 6. What Florence / CareLine / Practo lack

- Spoken reference repeated aloud for low-literacy confirmation — they show text, we speak it.
- Deterministic emergency screen BEFORE any AI: "seene me dard" → verbatim 108 script + warm transfer, LLM never in that path.
- Fail-closed consent: unclear = NO. Unbrowsed slot = 400, never silent-booked. Idempotent re-CONFIRM returns the same ref.
- Per-turn audit log with OTP/Aadhaar redaction; same-record operator takeover.

_Image: red 108 panel screenshot + audit log excerpt_

---

# 7. Safety is the architecture

- State machine VERIFY → CONSENT → COLLECT → BOOK → DONE, ESCALATE reachable from any state.
- No diagnosis, no prescription, no payment collection — ever. Refusals are verbatim Hindi scripts.
- Every turn logged: state, guardrail verdict, consent, handoff. Passes AND blocks are logged, not just passes.
- Photo-slip OCR runs fully offline and its output is tap-confirm only — extracted values are never trusted blindly.

_Image: state-machine diagram (5 boxes + ESCALATE arrow)_

---

# 8. What it depends on — honestly

| Depends on | Live behavior | Keyless fallback (this demo) |
|---|---|---|
| Cal.com v2 (slots-first, HMAC webhooks) | Real holds + bookings, 409 → nearest-3 | 24 seeded slots, `mock-<REF>` IDs |
| Deepgram nova-3 (`multi`, interim, endpointing 300) | Real Hindi STT + barge-in | Fixture transcript over the same WS path |
| Twilio trial (100 SMS, 75 voice-min, 5 verified numbers) | Real SMS + delivery callbacks | `sms_sent` status + mock receipt |
| Postgres 16 | Persistent bookings + audit | In-memory mirror, same shapes |

Trial traps named in-repo: short-utterance WER spike, error 21219 on unverified numbers, DLT registration needed for India SMS.

_Image: dependency table as shown_

---

# 9. Launch plan + how we measure

1. Public repo + keyless `docker compose up` demo (today).
2. Paid Twilio IN number + DLT registration + prod Postgres.
3. Single-clinic pilot: 100 connected calls — booking rate ≥25%, show rate ≥60%, ID-error ≤20%. One tripwire breach pauses, two kills it.
4. Expand via ASHA network with T-48h voice + T-24h WhatsApp loop; measure attended care, never bookings alone.

_Image: pilot scorecard table_

---

# 10. The ask

- For the finale: (1) a real PSTN number + DLT support so judges' own phones ring live; (2) one pilot clinic partner for a ≥50-patient trial measured on attended care; (3) sponsor-API tracing credit.
- Kill clause, stated upfront: if attended-care rate does not beat baseline, we kill the impact claim. Bookings alone prove nothing.

_Image: closing — booked panel + "One call, one reference, zero re-asking."_

---

# Appendix (keep in PDF, judges read words): links

- Code (public, keyless): https://github.com/athmabhiram1/scaler_x_wisper
- API status + test harness + health: linked in repo README (`:8000/`, `:8000/test`, `:8000/healthz`)
- Stack: FastAPI + Postgres + Docker Compose · own backend code ~2,400+ lines · no secrets in repo
