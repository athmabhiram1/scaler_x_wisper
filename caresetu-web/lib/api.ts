/**
 * CareSetu web API client — REAL backend only.
 *
 * Every function calls SAME-ORIGIN `/backend/...` (Next.js rewrites proxy to
 * the FastAPI service; never hardcode localhost or call Cal.com / Deepgram /
 * Twilio from the browser — keys and HMAC webhooks are server-side only).
 *
 * Shapes mirror FRONTEND-SPEC sections 4-6 exactly. Server `detail` is
 * surfaced verbatim (string as-is; object `message` as-is, other objects as JSON) via ApiError.
 */

const PREFIX = "/backend";

/** Mock-mode demo operator token (documented in FRONTEND-SPEC §9). Live uses OPERATOR_TOKEN. */
export function operatorToken(): string {
  return process.env.NEXT_PUBLIC_OPERATOR_TOKEN || "test-token";
}

export interface IntakeStartOut {
  record_id: string;
  state: string;
  prompt: string;
}

/** One browsable slot. SPEC §5 says a UTC-ISO string; the live mock returns
 *  objects {start_utc, clinic, eventTypeId} — accept both (live wins). */
export type Slot = string | { start_utc: string; clinic?: string; eventTypeId?: number };

export function slotStart(s: Slot): string {
  return typeof s === "string" ? s : s.start_utc;
}

export function slotClinic(s: Slot): string | undefined {
  return typeof s === "string" ? undefined : s.clinic;
}

export function slotEventTypeId(s: Slot): number | undefined {
  return typeof s === "string" ? undefined : s.eventTypeId;
}

export interface SlotsOut {
  slots: Slot[];
  count: number;
  mock: boolean;
}

export interface ConfirmOut {
  ok: boolean;
  booking_ref?: string;
  cal_uid?: string;
  status?: string;
  duplicate?: boolean;
  mock?: boolean;
  record_id?: string;
}

export interface TrackOut {
  status: string;
  slot_utc: string | null;
}

export interface TrackEventItem {
  ts: string;
  state: string;
  status: string;
  actor: string;
  guardrail_verdict: string;
}

export interface TrackEventsOut {
  ref: string;
  status: string;
  slot_utc: string | null;
  events: TrackEventItem[];
}

export interface RecordView {
  ok: boolean;
  record: Record<string, unknown> & {
    id?: string;
    record_id?: string;
    booking_ref?: string;
    transcript?: string | null;
    has_photo?: boolean;
    photo_ocr_status?: string;
    status?: string;
    slot_utc?: string | null;
  };
}

export interface PhotoOut {
  ok: boolean;
  photo_id: string;
  bytes: number;
  mime: string;
  ocr_status: string;
  fields_to_confirm: string[];
}

export class ApiError extends Error {
  status: number;
  /** Server `detail` verbatim (string as-is; objects JSON-encoded). */
  detail: string;
  /** Re-offer list when the server sends slot_not_browsed / slot_taken. */
  nearest: Slot[];

  constructor(status: number, detail: string, nearest: Slot[] = []) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.nearest = nearest;
  }
}

/** Extract server `detail` verbatim from a non-2xx JSON body.
 * String stays as-is; an object with a string `message` shows that message
 * verbatim (SPEC §7 re-offers); any other object is JSON-encoded. */
function verbatimDetail(body: unknown, fallback: string): { detail: string; nearest: Slot[] } {
  let detail: unknown = fallback;
  let nearest: Slot[] = [];
  if (body !== null && typeof body === "object") {
    const d = (body as Record<string, unknown>).detail;
    if (d !== undefined) detail = d;
  }
  if (typeof detail === "object" && detail !== null) {
    const rec = detail as Record<string, unknown>;
    if (Array.isArray(rec.nearest)) {
      // Live shape: [{start_utc, clinic, eventTypeId}] — keep whole Slot objects.
      nearest = (rec.nearest as Slot[]).filter(
        (s) => typeof s === "string" || (s !== null && typeof s === "object" && typeof (s as { start_utc?: unknown }).start_utc === "string")
      );
    }
    if (typeof rec.message === "string" && rec.message) {
      return { detail: rec.message, nearest };
    }
  }
  return {
    detail: typeof detail === "string" ? detail : JSON.stringify(detail),
    nearest,
  };
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${PREFIX}${path}`, init);
  } catch (e) {
    throw new ApiError(0, e instanceof Error ? `network error: ${e.message}` : "network error");
  }
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    const { detail, nearest } = verbatimDetail(body, `request failed (${res.status})`);
    throw new ApiError(res.status, detail, nearest);
  }
  return body as T;
}

function json(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

/** POST /api/intake/start — name + 10-digit phone + lang → {record_id, state, prompt}. */
export async function intakeStart(name: string, phone_10digit: string, lang: "hi" | "en" = "hi"): Promise<IntakeStartOut> {
  return req<IntakeStartOut>("/api/intake/start", json({ name, phone_10digit, lang }));
}

/** POST /api/slots/check — browsed slots for this record (only these may be booked). */
export async function checkSlots(record_id: string, date?: string, timeZone = "Asia/Kolkata", eventTypeId?: number): Promise<SlotsOut> {
  return req<SlotsOut>("/api/slots/check", json({ record_id, date, timeZone, eventTypeId }));
}

export interface ConfirmArgs {
  record_id: string;
  start_utc: string;
  attendee: { name?: string; phoneNumber?: string; timeZone?: string; language?: string; email?: string };
  confirm: "CONFIRM" | "CANCEL";
  consent: true | "yes" | "haan" | "HAAN" | "1";
  eventTypeId?: number;
}

/** POST /api/bookings/confirm — slots-first + consent gates enforced server-side. */
export async function confirmBooking(args: ConfirmArgs): Promise<ConfirmOut> {
  return req<ConfirmOut>("/api/bookings/confirm", json(args));
}

/** GET /api/track/{ref} — booking_ref is the only truth. Poll every 2s. */
export async function trackStatus(ref: string): Promise<TrackOut> {
  return req<TrackOut>(`/api/track/${encodeURIComponent(ref)}`);
}

/** GET /api/track/{ref}/events — ordered tracker timeline. */
export async function trackEvents(ref: string): Promise<TrackEventsOut> {
  return req<TrackEventsOut>(`/api/track/${encodeURIComponent(ref)}/events`);
}

/** GET /api/records/{id} — operator view (Bearer token; mock accepts test-token). */
export async function getRecord(id: string, token?: string): Promise<RecordView> {
  return req<RecordView>(`/api/records/${encodeURIComponent(id)}`, {
    headers: { Authorization: `Bearer ${token ?? operatorToken()}` },
  });
}

/**
 * POST /api/records/{id}/photo — multipart upload; OCR is an honest stub
 * (ocr_status is always "pending-manual-confirm"). Requires operator token.
 *
 * Robustness: some backend installs lack `python-multipart`, in which case
 * multipart parsing 400s — then we retry as JSON {image_base64, mime},
 * which the same endpoint also accepts. Either way the response shape
 * (PhotoOut) is identical.
 */
export async function uploadPhoto(recordId: string, file: File, token?: string): Promise<PhotoOut> {
  const auth = { Authorization: `Bearer ${token ?? operatorToken()}` };
  const form = new FormData();
  form.append("file", file);
  let res: Response;
  try {
    res = await fetch(`${PREFIX}/api/records/${encodeURIComponent(recordId)}/photo`, {
      method: "POST",
      headers: auth,
      body: form,
    });
  } catch (e) {
    throw new ApiError(0, e instanceof Error ? `network error: ${e.message}` : "network error");
  }
  if (res.status === 400) {
    // Peek: missing-multipart-backend? Retry as JSON base64.
    let probe: unknown = null;
    try {
      probe = await res.json();
    } catch {
      probe = null;
    }
    const detailText = JSON.stringify(probe ?? "");
    if (/multipart/i.test(detailText)) {
      const b64 = await new Promise<string>((resolve, reject) => {
        const r = new FileReader();
        r.onload = () => {
          const s = String(r.result ?? "");
          resolve(s.includes(",") ? s.split(",")[1] : s);
        };
        r.onerror = () => reject(new Error("could not read file"));
        r.readAsDataURL(file);
      });
      return req<PhotoOut>(`/api/records/${encodeURIComponent(recordId)}/photo`, {
        method: "POST",
        headers: { ...auth, "Content-Type": "application/json" },
        body: JSON.stringify({ image_base64: b64, mime: file.type || "image/png" }),
      });
    }
    const { detail } = verbatimDetail(probe, `upload failed (${res.status})`);
    throw new ApiError(res.status, detail);
  }
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    body = null;
  }
  if (!res.ok) {
    const { detail } = verbatimDetail(body, `upload failed (${res.status})`);
    throw new ApiError(res.status, detail);
  }
  return body as PhotoOut;
}

/** POST /api/records/{id}/takeover — operator warm-transfer handoff (Bearer token; mock accepts test-token). */
export async function takeoverRecord(id: string, coordinator = "Coordinator", token?: string): Promise<{ ok: boolean; status: string; handoff_to: string }> {
  return req<{ ok: boolean; status: string; handoff_to: string }>(`/api/records/${encodeURIComponent(id)}/takeover`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token ?? operatorToken()}` },
    body: JSON.stringify({ coordinator }),
  });
}

/** POST /api/demo/reset — restore 24 seeded slots + clear mock stores (keyless demo helper). */
export async function demoReset(): Promise<{ ok: boolean; seed_slots_count: number; mock: boolean }> {
  return req("/api/demo/reset", json({}));
}
