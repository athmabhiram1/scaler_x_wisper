# PLACEHOLDERS — must be replaced before submit

Everything below is demo/seed content that is NOT submission-ready.
Rule: nothing invented — replace with real partner data or delete the section.

## 1. Demo doctors (fictional) — `app/doctors/page.tsx`
- Dr. Ananya Sharma (Cardiologist), Dr. Rohan Mehta (Orthopaedic Surgeon),
  Dr. Priya Nair (General Physician), Dr. Arjun Patel (Paediatrician),
  Dr. Kavitha Reddy (Obstetrician & Gynaecologist), Dr. Sameer Khan (Neurologist)
- Replace with real partner doctors (name, specialty, hospital, years,
  languages) or remove the page + footer link.

## 2. Demo hospitals/clinics — `app/page.tsx`, `app/book/page.tsx`
- City Care Hospital, Sunrise Multispeciality, Lakeside Clinic,
  Rosewood Women's Hospital, Little Steps Children's Hospital,
  Ashoka Health Network (marquee + booking dropdown).
- Independent of the backend mock seeds (Seed Clinic A/B/C, 24 slots).
- Replace with real partner clinics before submit.

## 3. Contact details (fictional) — `components/SiteFooter.tsx`, `app/help/page.tsx`
- Toll-free **1800 102 4356**, **care@caresetu.health**, **+91 98450 12345**,
  "Mon–Sat, 9 AM – 7 PM". All invented. Replace with real helpline/email/hours.
- Footer disclaimer already admits "names, numbers and figures are illustrative" —
  delete that line once real data lands.

## 4. Marketing figures (invented) — `app/page.tsx`
- Stats: 38,000+ calls, 92%, 11,500+ bookings, 4.8/5 rating.
- Testimonials: "Ramesh K. — Pune", "Anita S. — Delhi", "Meera J. — Bengaluru".
- How-it-works "Sample call" script + hero captions ("Dr. Sharma … Friday 11 AM").
- Replace with measured numbers / consented quotes, or remove.

## 5. Seeded vs real Cal.com — backend mock, surfaced in UI copy
- Mock (current): 24 seeded slots, `mock: true`, fake `cal_uid mock-<REF>`,
  any `eventTypeId` echoed through. Live needs `CAL_API_KEY`,
  `CAL_EVENT_TYPE_ID`, `CAL_WEBHOOK_SECRET` + a real Cal.com event type;
  slots/bookings shapes are identical, only `mock` flips to false.
- Do NOT submit claiming real bookings while `mock: true`.

## 6. Voice read-back (TTS) — not implemented
- The booking ref is SHOWN and polled, never SPOKEN: no browser
  `speechSynthesis` and no server TTS anywhere in the code.
- Before claiming "speaks the reference ID aloud", add one (browser
  SpeechSynthesis on the result screen is the cheapest honest option).

## 7. Photo OCR stub — `lib/api.ts`, backend `/api/records/{id}/photo`
- `ocr_status` is ALWAYS `pending-manual-confirm`; `fields_to_confirm` is the
  static list `[name, slot, clinic]`. No values are ever extracted (by design).
- Either wire a real OCR provider or keep the manual-confirm flow and say so.

## 8. Voice input honesty — `components/VoiceRecorder.tsx`, backend `WS /ws/media`
- Mock replays the fixed Hindi fixture ("Namaste, mujhe bukhaar hai teen din
  se", confidence 0.92). Live path needs `DEEPGRAM_API_KEY` (nova-3).
- The "Demo transcript (voice unavailable)" fallback label must stay until the
  live bridge is keyed. Wispr Flow is a desktop dictation build tool, never an
  in-page feature (see web README).

## 9. Operator credential — `lib/api.ts`
- Default `Bearer test-token` is a documented MOCK-MODE demo credential.
  Live must set `NEXT_PUBLIC_OPERATOR_TOKEN` = real `OPERATOR_TOKEN`.

## 10. No demo video link exists
- No YouTube/Vimeo/`<video>` embed was found anywhere in `caresetu-web/`.
  If the submission needs a demo video, add a real URL (nothing to replace yet).

## 11. External font CDN — `app/layout.tsx`
- Google Fonts (Figtree + Fraunces). Fine online; needs a system-font fallback
  note if judged fully offline.
