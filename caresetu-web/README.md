# caresetu-web — CareSetu live book flow (Next.js)

Real-backend Next.js frontend for the CareSetu Voice demo. Browser talks
**only** to same-origin `/backend/...` (Next.js rewrites proxy to FastAPI);
never to Cal.com / Deepgram / Twilio directly.

## Run

```bash
npm install
# backend on localhost:8000 (local dev default)
npm run dev
# docker compose (service name `api`): BACKEND_URL=http://api:8000 npm run dev
```

Open `http://localhost:3000/book`: intake → slots → read-back → CONFIRM
(+ consent checkbox) → ref + 2s track poll → operator record view.
CANCEL path, photo upload, and demo reset included.

Env:

- `BACKEND_URL` (server): rewrite target, default `http://localhost:8000`.
  In compose set `BACKEND_URL=http://api:8000`.
- `NEXT_PUBLIC_API_WS` (browser): voice WS URL, default
  `ws://localhost:8000/ws/media` (rewrite-proxying of WS upgrades isn't
  guaranteed, so the recorder connects direct and falls back to a
  fixture transcript + tap-to-type input on any failure).
- `NEXT_PUBLIC_OPERATOR_TOKEN`: operator Bearer token, default
  `test-token` (mock-mode demo credential from FRONTEND-SPEC §9).

## Voice honesty note (Wispr Flow)

**Wispr Flow is a desktop dictation app and cannot run inside a browser —
we do NOT claim it does.** Voice in this demo = browser mic recording
(`MediaRecorder`, audio/webm) streamed over `WS /ws/media` to the
backend bridge (server-side Deepgram; mock mode replays the fixed Hindi
fixture transcript). Wispr Flow was used as a *build tool* while writing
this demo (dictating code/notes on the developer's desktop) — mention it
only here in the README/docs, never as an in-page feature.
