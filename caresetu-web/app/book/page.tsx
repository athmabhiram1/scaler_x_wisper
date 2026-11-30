'use client';

/**
 * app/book — Lane 1 shell/markup + Lane 2 live-backend wiring.
 * Shell, classes and copy above the flow are Lane 1's (unchanged);
 * everything below is logic: intake/start (verbatim prompt) → slots
 * buttons (only browsed slots may be booked) → read-back → CONFIRM +
 * consent checkbox → booking_ref + 2s track poll → record view.
 * CANCEL path, photo upload, demo reset included.
 */
import { useEffect, useRef, useState } from 'react';
import {
  ApiError,
  checkSlots,
  confirmBooking,
  demoReset,
  getRecord,
  intakeStart,
  slotClinic,
  slotEventTypeId,
  slotStart,
  takeoverRecord,
  trackEvents,
  trackStatus,
  uploadPhoto,
  type Slot,
  type TrackEventItem,
} from '../../lib/api';
import VoiceRecorder from '../../components/VoiceRecorder';
import SpeakRef, { speakBookingRef } from '../../components/SpeakRef';

const SLOTS = [
  { value: 'Morning (9 AM – 12 PM)', label: 'Morning', sub: '9 AM – 12 PM' },
  { value: 'Afternoon (12 PM – 4 PM)', label: 'Afternoon', sub: '12 PM – 4 PM' },
  { value: 'Evening (4 PM – 7 PM)', label: 'Evening', sub: '4 PM – 7 PM' },
];

const HOSPITALS = [
  'City Care Hospital',
  'Sunrise Multispeciality',
  'Lakeside Clinic',
  "Rosewood Women's Hospital",
  "Little Steps Children's Hospital",
  'Other / not sure',
];

const LANGUAGES = ['English', 'Hindi', 'Tamil', 'Telugu', 'Marathi', 'Bengali', 'Kannada', 'Malayalam'];

const EMERGENCY_HI =
  'Ye gambhir lag raha hai. Kripya turant 108 (ambulance) par call karein. Main aapko turant human coordinator se jod raha hoon. Mere jawab ka intezaar na karein.';
const WARM_TRANSFER_HI =
  'Main abhi [Coordinator Name] ko jod raha hoon — unke paas aapki saari jaankari hai. Line par bane rahiye, main aapka parichay kara deta hoon.';

type Step = 'intake' | 'slots' | 'readback' | 'done' | 'cancelled';

// SPEC §12: webhook BOOKING_CREATED replay can flip sms_sent→booked —
// treat booked as settled/confirmed so the 2s poll stops instead of spinning.
const TERMINAL = new Set(['booked', 'sms_sent', 'needs_sms_retry', 'cancelled', 'escalated']);

function langCode(l: string): 'hi' | 'en' {
  return l.toLowerCase().startsWith('hin') || l.toLowerCase() === 'hindi' ? 'hi' : 'en';
}

function ist(slotUtc: string): string {
  try {
    return new Date(slotUtc).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });
  } catch {
    return slotUtc;
  }
}

const errStyle: React.CSSProperties = { color: '#B91C1C', fontWeight: 600 };
const promptStyle: React.CSSProperties = {
  background: '#f8fafc',
  borderLeft: '4px solid #106B5F',
  padding: '10px 12px',
  borderRadius: '0 10px 10px 0',
  margin: '12px 0',
};
const emergencyStyle: React.CSSProperties = {
  background: '#FEF2F2',
  border: '2px solid #B91C1C',
  borderRadius: '14px',
  padding: '18px',
  marginTop: '12px',
};

function useReveal() {
  useEffect(() => {
    const els = Array.from(document.querySelectorAll('.reveal,.stagger'));
    if (!('IntersectionObserver' in window)) {
      els.forEach((el) => el.classList.add('in-view'));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) {
            e.target.classList.add('in-view');
            io.unobserve(e.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: '0px 0px -6% 0px' }
    );
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);
}

export default function BookPage() {
  useReveal();
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [hospital, setHospital] = useState(HOSPITALS[0]);
  const [date, setDate] = useState('');
  const [language, setLanguage] = useState(LANGUAGES[0]);
  const [slot, setSlot] = useState(SLOTS[0].value);
  const [errors, setErrors] = useState<{ name?: boolean; phone?: boolean }>({});

  // Live-backend state (Lane 2)
  const [step, setStep] = useState<Step>('intake');
  const [recordId, setRecordId] = useState<string | null>(null);
  const [machineState, setMachineState] = useState<string | null>(null);
  const [prompt, setPrompt] = useState<string | null>(null);
  const [verifyFails, setVerifyFails] = useState(0);
  const [slots, setSlots] = useState<Slot[]>([]);
  const [slotsMock, setSlotsMock] = useState(false);
  const [selected, setSelected] = useState<Slot | null>(null);
  const [nearest, setNearest] = useState<Slot[]>([]);
  const [consent, setConsent] = useState(false);
  const [bookingRef, setBookingRef] = useState('CS-00000');
  const [calUid, setCalUid] = useState<string | null>(null);
  const [trackState, setTrackState] = useState<string | null>(null);
  const [slotUtc, setSlotUtc] = useState<string | null>(null);
  const [events, setEvents] = useState<TrackEventItem[]>([]);
  const [recordJson, setRecordJson] = useState<string | null>(null);
  const [photoNote, setPhotoNote] = useState<string | null>(null);
  const [coordinator, setCoordinator] = useState('Coordinator');
  const [handoffTo, setHandoffTo] = useState<string | null>(null);
  const [serverErr, setServerErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fail = (e: unknown) => {
    if (e instanceof ApiError) {
      setServerErr(e.detail); // server `detail` verbatim
      if (e.nearest.length) setNearest(e.nearest);
    } else {
      setServerErr(e instanceof Error ? e.message : 'request failed');
    }
  };

  // 2s track poll once we hold a booking_ref (SPEC §6 step 5).
  useEffect(() => {
    if (step !== 'done' || !bookingRef || bookingRef === 'CS-00000') return;
    const tick = async () => {
      try {
        const t = await trackStatus(bookingRef);
        setTrackState(t.status);
        setSlotUtc(t.slot_utc);
        try {
          const ev = await trackEvents(bookingRef);
          setEvents(ev.events);
        } catch {
          /* timeline is best-effort */
        }
        // Treat booked-after-sms_sent as confirmed (known backend replay gap).
        if (t.status && TERMINAL.has(t.status)) {
          if (pollRef.current) clearInterval(pollRef.current);
          pollRef.current = null;
        }
      } catch {
        /* keep polling through transient errors */
      }
    };
    void tick();
    pollRef.current = setInterval(tick, 2000);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
      pollRef.current = null;
    };
  }, [step, bookingRef]);

  const loadSlots = async (rid: string) => {
    const out = await checkSlots(rid, date || undefined, 'Asia/Kolkata');
    setSlots(out.slots);
    setSlotsMock(out.mock);
    setStep('slots');
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const errs = {
      name: !name.trim(),
      phone: !/^[+\d][\d\s-]{7,}$/.test(phone.trim()),
    };
    setErrors(errs);
    if (errs.name || errs.phone) return;
    setBusy(true);
    setServerErr(null);
    setNearest([]);
    try {
      const out = await intakeStart(name.trim(), phone.trim(), langCode(language));
      setRecordId(out.record_id);
      setMachineState(out.state);
      setPrompt(out.prompt); // backend `prompt` verbatim
      if (out.state === 'ESCALATE') {
        setStep('intake'); // red emergency panel renders off machineState
      } else if (out.state === 'VERIFY') {
        setVerifyFails((n) => n + 1);
      } else {
        await loadSlots(out.record_id);
      }
    } catch (e2) {
      fail(e2);
    } finally {
      setBusy(false);
    }
  };

  const doConfirm = async (word: 'CONFIRM' | 'CANCEL') => {
    if (!recordId || !selected) return;
    if (word === 'CONFIRM' && !consent) {
      setServerErr('Please tick the consent checkbox before CONFIRM (the server would 403 without it).');
      return;
    }
    setBusy(true);
    setServerErr(null);
    setNearest([]);
    try {
      const out = await confirmBooking({
        record_id: recordId,
        start_utc: slotStart(selected),
        attendee: {
          name: name.trim() || undefined,
          phoneNumber: phone.trim() || undefined,
          timeZone: 'Asia/Kolkata',
          language: langCode(language),
        },
        confirm: word,
        consent: 'yes',
        eventTypeId: slotEventTypeId(selected),
      });
      if (word === 'CANCEL' || out.status === 'cancelled') {
        setStep('cancelled');
        return;
      }
      if (out.booking_ref) setBookingRef(out.booking_ref);
      if (out.cal_uid) setCalUid(out.cal_uid);
      if (out.status) setTrackState(out.status);
      setStep('done');
      // Spoken reference readout: play ONCE from this Confirm click handler
      // (user gesture → autoplay policy satisfied; success = 2xx + booking_ref).
      // SpeakRef's own once-per-ref effect is the backup if this is skipped.
      if (out.booking_ref) {
        try {
          speakBookingRef(out.booking_ref, slotStart(selected));
        } catch {
          /* speech is best-effort; visible ref text is the source of truth */
        }
      }
      try {
        const rec = await getRecord(recordId);
        setRecordJson(JSON.stringify(rec.record, null, 2));
        setSlotUtc(typeof rec.record.slot_utc === 'string' ? rec.record.slot_utc : slotStart(selected));
      } catch {
        /* record view is supplementary */
      }
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const onPhoto = async (f: File | undefined) => {
    if (!f || !recordId) return;
    setBusy(true);
    setServerErr(null);
    try {
      const out = await uploadPhoto(recordId, f);
      setPhotoNote(`Photo attached (${out.photo_id}, ${out.bytes}B ${out.mime}). OCR: ${out.ocr_status} — please tap-confirm name/slot/clinic with staff.`);
      try {
        const rec = await getRecord(recordId);
        setRecordJson(JSON.stringify(rec.record, null, 2));
      } catch {
        /* noop */
      }
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const doTakeover = async () => {
    if (!recordId) return;
    setBusy(true);
    setServerErr(null);
    try {
      const out = await takeoverRecord(recordId, coordinator.trim() || 'Coordinator');
      setHandoffTo(out.handoff_to);
      setTrackState(out.status);
      try {
        const rec = await getRecord(recordId);
        setRecordJson(JSON.stringify(rec.record, null, 2));
      } catch {
        /* record view is supplementary */
      }
      try {
        const ev = await trackEvents(bookingRef);
        setEvents(ev.events);
      } catch {
        /* timeline is best-effort */
      }
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const bookAgain = () => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = null;
    setStep('intake');
    setRecordId(null);
    setMachineState(null);
    setPrompt(null);
    setVerifyFails(0);
    setSlots([]);
    setSelected(null);
    setNearest([]);
    setConsent(false);
    setBookingRef('CS-00000');
    setCalUid(null);
    setTrackState(null);
    setSlotUtc(null);
    setEvents([]);
    setRecordJson(null);
    setPhotoNote(null);
    setCoordinator('Coordinator');
    setHandoffTo(null);
    setServerErr(null);
    setName('');
    setPhone('');
    setHospital(HOSPITALS[0]);
    setDate('');
    setLanguage(LANGUAGES[0]);
    setSlot(SLOTS[0].value);
    setErrors({});
  };

  const firstName = name.trim().split(/\s+/)[0] || '';
  const escalated = machineState === 'ESCALATE';
  const submitted = step === 'done';

  return (
    <div className="page">
      <div className="page-hero">
        <div className="container">
          <p className="eyebrow">Book a call</p>
          <h1 className="h1--sm">Tell us when to ring you.</h1>
          <p className="lead">
            Takes about a minute. After that we handle everything, and confirm
            every detail by SMS.
          </p>
        </div>
      </div>

      <section className="section pt0">
        <div className="container book-grid">
          <div className="book-side reveal">
            <div className="asure">
              <div className="asure-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M19.5 13.57 12 21l-7.5-7.43A5 5 0 1 1 12 6a5 5 0 1 1 7.5 7.57Z" />
                  <path d="M12 6v3l-1.5 1.5L12 12l-1.5 1.5L12 15" />
                </svg>
              </div>
              <div>
                <h3>Free for patients</h3>
                <p>Hospitals pay for the service so you never have to. No charges, no subscriptions, no hidden fees.</p>
              </div>
            </div>
            <div className="asure">
              <div className="asure-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6A19.79 19.79 0 0 1 2.12 4.18 2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92Z" />
                </svg>
              </div>
              <div>
                <h3>Any phone works</h3>
                <p>No smartphone, no app, no login. If you can answer a call, you can use CareSetu.</p>
              </div>
            </div>
            <div className="asure">
              <div className="asure-ico">
                <svg className="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M12 22s8-3.6 8-10V5.5L12 2 4 5.5V12c0 6.4 8 10 8 10Z" />
                  <path d="m9 11.5 2 2 4-4.5" />
                </svg>
              </div>
              <div>
                <h3>Private by default</h3>
                <p>Your details are used only for your care, shared only with your care team, and deleted whenever you ask.</p>
              </div>
            </div>
            <div className="help-card">
              Prefer to talk right now?
              <br />
              Call us toll-free at <strong>1800 102 4356</strong>
              <br />
              Mon–Sat, 9 AM – 7 PM
            </div>
          </div>

          <div className="form-card reveal">
            {escalated ? (
              <div style={emergencyStyle} role="alert">
                <h3>Emergency — call 108 now</h3>
                <p>{prompt ?? EMERGENCY_HI}</p>
                <p>{WARM_TRANSFER_HI}</p>
                <p>
                  <a className="btn btn-primary" href="tel:108">Call 108 (ambulance)</a>
                </p>
                <button className="btn btn-ghost btn-sm" type="button" onClick={bookAgain}>Start over</button>
              </div>
            ) : (
              <>
                {(step === 'intake' || step === 'slots' || step === 'readback') && !submitted && (
                  <form id="intake-form" noValidate onSubmit={submit}>
                    <div className="field-2">
                      <div className="field">
                        <label className="flabel" htmlFor="bfName">
                          Full name
                        </label>
                        <input
                          id="bfName"
                          name="name"
                          type="text"
                          placeholder="e.g. Meera Joshi"
                          autoComplete="name"
                          value={name}
                          onChange={(e) => setName(e.target.value)}
                          className={errors.name ? 'err' : undefined}
                        />
                      </div>
                      <div className="field">
                        <label className="flabel" htmlFor="bfPhone">
                          Mobile number
                        </label>
                        <input
                          id="bfPhone"
                          name="phone"
                          type="tel"
                          placeholder="e.g. 98450 12345"
                          autoComplete="tel"
                          value={phone}
                          onChange={(e) => setPhone(e.target.value)}
                          className={errors.phone ? 'err' : undefined}
                        />
                      </div>
                    </div>
                    <div className="field-2">
                      <div className="field">
                        <label className="flabel" htmlFor="bfHosp">
                          Hospital
                        </label>
                        <select
                          id="bfHosp"
                          name="hospital"
                          value={hospital}
                          onChange={(e) => setHospital(e.target.value)}
                        >
                          {HOSPITALS.map((h) => (
                            <option key={h}>{h}</option>
                          ))}
                        </select>
                      </div>
                      <div className="field">
                        <label className="flabel" htmlFor="bfDate">
                          Date of discharge{' '}
                          <small style={{ fontWeight: 500, color: 'var(--muted)' }}>(optional)</small>
                        </label>
                        <input
                          id="bfDate"
                          name="date"
                          type="date"
                          value={date}
                          onChange={(e) => setDate(e.target.value)}
                        />
                      </div>
                    </div>
                    <div className="field">
                      <label className="flabel" htmlFor="bfLang">
                        Language for the call
                      </label>
                      <select
                        id="bfLang"
                        name="language"
                        value={language}
                        onChange={(e) => setLanguage(e.target.value)}
                      >
                        {LANGUAGES.map((l) => (
                          <option key={l}>{l}</option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <span className="flabel">When should we call you?</span>
                      <div className="slot-row" id="slot-list">
                        {SLOTS.map((s) => (
                          <label className="slot" key={s.value}>
                            <input
                              type="radio"
                              name="slot"
                              value={s.value}
                              checked={slot === s.value}
                              onChange={() => setSlot(s.value)}
                            />
                            <span>
                              {s.label}
                              <small>{s.sub}</small>
                            </span>
                          </label>
                        ))}
                      </div>
                    </div>
                    {prompt && step === 'intake' && <p style={promptStyle}>{prompt}</p>}
                    {machineState === 'VERIFY' && verifyFails >= 2 && (
                      <p style={errStyle}>We couldn&apos;t verify your details twice — connecting you to a human coordinator instead.</p>
                    )}
                    {serverErr && step === 'intake' && <p style={errStyle}>{serverErr}</p>}
                    {step === 'intake' && (
                      <button className="btn btn-primary btn-block" id="confirm-btn" type="submit" disabled={busy}>
                        {busy ? 'Checking…' : 'Check available slots'}{' '}
                        <svg className="i i-arr" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                          <path d="M5 12h14M13 6l6 6-6 6" />
                        </svg>
                      </button>
                    )}
                  </form>
                )}

                {(step === 'slots' || step === 'readback') && (
                  <div id="live-slots">
                    {prompt && <p style={promptStyle}>{prompt}</p>}
                    <VoiceRecorder recordId={recordId} />
                    <div className="field">
                      <span className="flabel">Pick a clinic slot{slotsMock ? ' (demo slots)' : ''}</span>
                      <div className="slot-row" id="live-slot-list">
                        {slots.map((s) => {
                          const key = slotStart(s);
                          const clinic = slotClinic(s);
                          return (
                            <label className="slot" key={`${clinic ?? ''}-${key}`}>
                              <input
                                type="radio"
                                name="live-slot"
                                value={key}
                                checked={selected !== null && slotStart(selected) === key}
                                onChange={() => {
                                  setSelected(s);
                                  setStep('readback');
                                  setServerErr(null);
                                }}
                              />
                              <span>
                                {ist(key)}
                                <small>{clinic ?? key}</small>
                              </span>
                            </label>
                          );
                        })}
                      </div>
                    </div>
                    {nearest.length > 0 && (
                      <div className="field">
                        <span className="flabel">That slot wasn&apos;t available — nearest options:</span>
                        <div className="slot-row">
                          {nearest.map((s) => {
                            const key = slotStart(s);
                            return (
                              <label className="slot" key={`near-${slotClinic(s) ?? ''}-${key}`}>
                                <input
                                  type="radio"
                                  name="near-slot"
                                  value={key}
                                  checked={false}
                                  onChange={() => {
                                    setSelected(s);
                                    setNearest([]);
                                    setStep('readback');
                                    setServerErr(null);
                                  }}
                                />
                                <span>
                                  {ist(key)}
                                  <small>{slotClinic(s) ?? key}</small>
                                </span>
                              </label>
                            );
                          })}
                        </div>
                      </div>
                    )}
                    {step === 'readback' && selected && (
                      <div id="readback">
                        <p>
                          {name.trim() || 'Guest'}, {ist(slotStart(selected))} (IST)
                          {slotClinic(selected) ? `, ${slotClinic(selected)}` : ''}. Kya main ye book kar doon?
                          CONFIRM ya CANCEL likhein.
                        </p>
                        <div className="field">
                          <label className="flabel" style={{ display: 'flex', gap: '8px', alignItems: 'flex-start' }}>
                            <input
                              type="checkbox"
                              checked={consent}
                              onChange={(e) => setConsent(e.target.checked)}
                            />
                            <span>I agree to share my details for this clinic slot booking (required for CONFIRM).</span>
                          </label>
                        </div>
                        <div className="field">
                          <label className="flabel" htmlFor="bkPhoto">Prescription / slip photo (optional)</label>
                          <input
                            id="bkPhoto"
                            type="file"
                            accept="image/jpeg,image/png,image/webp"
                            onChange={(e) => onPhoto(e.target.files?.[0] ?? undefined)}
                          />
                          {photoNote && <p className="form-note">{photoNote}</p>}
                        </div>
                        {serverErr && <p style={errStyle}>{serverErr}</p>}
                        <p style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                          <button className="btn btn-primary" type="button" onClick={() => doConfirm('CONFIRM')} disabled={busy || !consent}>
                            {busy ? 'Booking…' : 'CONFIRM'}
                          </button>
                          <button className="btn btn-ghost" type="button" onClick={() => doConfirm('CANCEL')} disabled={busy}>
                            CANCEL
                          </button>
                        </p>
                      </div>
                    )}
                    {serverErr && step === 'slots' && <p style={errStyle}>{serverErr}</p>}
                  </div>
                )}

                {step === 'cancelled' && (
                  <div id="cancel-view">
                    <h3>Booking cancelled</h3>
                    <p>No slot was booked. You can pick another slot or start over.</p>
                    <p style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                      <button className="btn btn-ghost btn-sm" type="button" onClick={() => { setStep('slots'); setSelected(null); }}>Pick another slot</button>
                      <button className="btn btn-ghost btn-sm" type="button" onClick={bookAgain}>Start over</button>
                    </p>
                  </div>
                )}

                <div className={`book-success${submitted ? ' show' : ''}`} id="track-view">
                  <svg className="check-anim" viewBox="0 0 64 64" aria-hidden="true" style={{ marginInline: 'auto' }}>
                    <circle cx="32" cy="32" r="28" pathLength="100" />
                    <path d="M21 33.5 29 41.5 44 25" pathLength="100" />
                  </svg>
                  <h3>
                    You&apos;re booked{submitted && firstName ? `, ${firstName}` : ''}!
                  </h3>
                  <p>Your CareSetu call is confirmed. Keep this reference handy:</p>
                  <div className="ref-code" id="ref-code">
                    {bookingRef}
                  </div>
                  {submitted && <SpeakRef bookingRef={bookingRef} slotUtc={slotUtc} />}
                  <div className="sum">
                    <div className="sum-row">
                      <span>Phone</span>
                      <strong id="sumPhone">{phone.trim() || '—'}</strong>
                    </div>
                    <div className="sum-row">
                      <span>We&apos;ll call in the</span>
                      <strong id="sumSlot">{slot}</strong>
                    </div>
                    <div className="sum-row">
                      <span>Language</span>
                      <strong id="sumLang">{language}</strong>
                    </div>
                    {slotUtc && (
                      <div className="sum-row">
                        <span>Clinic slot (IST)</span>
                        <strong>{ist(slotUtc)}</strong>
                      </div>
                    )}
                    <div className="sum-row">
                      <span>Status</span>
                      <strong id="track-status">{trackState ?? '…'}</strong>
                    </div>
                    {calUid && (
                      <div className="sum-row">
                        <span>Cal ID</span>
                        <strong>{calUid}</strong>
                      </div>
                    )}
                  </div>
                  {trackState === 'needs_sms_retry' && (
                    <p style={errStyle}>
                      SMS failed to send — your slot is still booked.{' '}
                      <button className="btn btn-ghost btn-sm" type="button" onClick={() => doConfirm('CONFIRM')} disabled={busy}>
                        Retry SMS (idempotent)
                      </button>
                    </p>
                  )}
                  {photoNote && <p className="form-note">{photoNote}</p>}
                  {(events.length > 0 || recordJson) && (
                    <details data-testid="operator-view" style={{ textAlign: 'left', marginTop: '12px' }}>
                      <summary>Operator view (demo)</summary>
                      <p style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center', marginTop: '8px' }}>
                        <label className="flabel" htmlFor="opCoord" style={{ margin: 0 }}>Coordinator</label>
                        <input
                          id="opCoord"
                          type="text"
                          value={coordinator}
                          onChange={(e) => setCoordinator(e.target.value)}
                          placeholder="Coordinator"
                          style={{ maxWidth: '180px' }}
                        />
                        <button className="btn btn-ghost btn-sm" type="button" onClick={doTakeover} disabled={busy || !recordId}>
                          {busy ? 'Handing off…' : 'Take over'}
                        </button>
                      </p>
                      {handoffTo && (
                        <p className="form-note" data-testid="handoff-state">
                          Handed off to {handoffTo} — status: {trackState ?? 'escalated'}
                        </p>
                      )}
                      {events.length > 0 && (
                        <ol style={{ fontSize: '.85rem', textAlign: 'left' }}>
                          {events.map((ev, i) => (
                            <li key={i}><code>{ev.status}</code> · {ev.state} · {ev.actor} · {ev.ts || '—'}</li>
                          ))}
                        </ol>
                      )}
                      {recordJson && (
                        <pre style={{ fontSize: '.75rem', overflow: 'auto' }}>{recordJson}</pre>
                      )}
                    </details>
                  )}
                  {serverErr && <p style={errStyle}>{serverErr}</p>}
                  <p style={{ display: 'flex', gap: '8px', justifyContent: 'center', flexWrap: 'wrap' }}>
                    <button className="btn btn-ghost btn-sm" id="bookAgain" type="button" onClick={bookAgain}>
                      Book another call
                    </button>
                    <button
                      className="btn btn-ghost btn-sm"
                      type="button"
                      onClick={async () => {
                        try {
                          await demoReset();
                          bookAgain();
                        } catch (e) {
                          fail(e);
                        }
                      }}
                    >
                      Reset demo
                    </button>
                  </p>
                </div>
              </>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
