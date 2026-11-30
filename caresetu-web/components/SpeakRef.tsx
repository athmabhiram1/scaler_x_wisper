'use client';

import { useCallback, useEffect, useRef, useState } from 'react';

const HI_DIGITS: Record<string, string> = {
  '0': 'shoonya',
  '1': 'ek',
  '2': 'do',
  '3': 'teen',
  '4': 'chaar',
  '5': 'paanch',
  '6': 'chhah',
  '7': 'saat',
  '8': 'aath',
  '9': 'nau',
};

const HI_HOURS: Record<number, string> = {
  1: 'ek',
  2: 'do',
  3: 'teen',
  4: 'chaar',
  5: 'paanch',
  6: 'chhah',
  7: 'saat',
  8: 'aath',
  9: 'nau',
  10: 'das',
  11: 'gyaarah',
  12: 'baarah',
};

/** Group a ref like "CS-38-E6-F2" so pauses fall between groups, not mid-group. */
export function groupedRefSpeech(ref: string): string {
  const groups = ref.split('-').filter((g) => g.length > 0);
  if (!groups.length) return ref;
  return groups
    .map((g) =>
      g
        .split('')
        .map((c) => HI_DIGITS[c] ?? c)
        .join(' '),
    )
    .join(', ');
}

/** "kal subah nau baje" style slot readout from a UTC ISO string. Best-effort. */
export function hindiSlotWords(slotUtc: string | null | undefined): string {
  if (!slotUtc) return '';
  try {
    const d = new Date(slotUtc);
    if (Number.isNaN(d.getTime())) return '';
    const fmt = (tz: string, opts: Intl.DateTimeFormatOptions) =>
      new Date(slotUtc).toLocaleString('en-IN', { timeZone: tz, ...opts });
    // Day word vs today (IST calendar days).
    const dayKey = (dt: Date) =>
      dt.toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
    const now = new Date();
    const dayOf = (base: Date, add: number) => {
      const t = new Date(base.getTime() + add * 86400000);
      return t.toLocaleDateString('en-CA', { timeZone: 'Asia/Kolkata' });
    };
    const slotDay = dayKey(d);
    let dayWord: string;
    if (slotDay === dayOf(now, 0)) dayWord = 'aaj';
    else if (slotDay === dayOf(now, 1)) dayWord = 'kal';
    else if (slotDay === dayOf(now, 2)) dayWord = 'parson';
    else {
      dayWord = fmt('Asia/Kolkata', { day: 'numeric', month: 'long' });
    }
    const parts = new Intl.DateTimeFormat('en-IN', {
      timeZone: 'Asia/Kolkata',
      hour: 'numeric',
      minute: '2-digit',
      hour12: true,
    }).formatToParts(d);
    const get = (t: string) => parts.find((p) => p.type === t)?.value ?? '';
    const h24raw = new Intl.DateTimeFormat('en-GB', {
      timeZone: 'Asia/Kolkata',
      hour: '2-digit',
      hour12: false,
    }).format(d);
    const h24 = parseInt(h24raw, 10);
    const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
    const period =
      h24 < 4 ? 'raat' : h24 < 12 ? 'subah' : h24 < 17 ? 'dopahar' : h24 < 21 ? 'shaam' : 'raat';
    const hourWord = HI_HOURS[h12] ?? String(h12);
    const mins = get('minute');
    const minWord = mins && mins !== '00' ? ` aur ${mins} minute` : '';
    return `${dayWord} ${period} ${hourWord} baje${minWord}`;
  } catch {
    return '';
  }
}

export function bookingUtteranceText(ref: string, slotUtc?: string | null): string {
  const grouped = groupedRefSpeech(ref);
  const slot = hindiSlotWords(slotUtc);
  const slotLine = slot ? ` Aapka slot ${slot} hai.` : '';
  return `Aapki booking pakki ho gayi hai. Reference ${grouped}.${slotLine} SMS bhej diya gaya hai, sambhaal kar rakhiye.`;
}

function pickHindiVoice(): SpeechSynthesisVoice | null {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return null;
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return null;
  return (
    voices.find((v) => v.lang === 'hi-IN') ??
    voices.find((v) => v.lang.startsWith('hi')) ??
    voices.find((v) => v.lang === 'en-IN') ??
    null
  );
}

/** Same hi-IN voice path for autoplay + Replay. Best-effort, never throws. */
export function speakBookingRef(ref: string, slotUtc?: string | null): void {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
  const synth = window.speechSynthesis;
  try {
    synth.cancel();
    const u = new SpeechSynthesisUtterance(bookingUtteranceText(ref, slotUtc));
    u.lang = 'hi-IN';
    u.rate = 0.95;
    const voice = pickHindiVoice();
    if (voice) u.voice = voice;
    synth.speak(u);
  } catch {
    /* speech is best-effort; visible text remains the source of truth */
  }
}

function speechSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window;
}

export default function SpeakRef({
  bookingRef,
  slotUtc = null,
}: {
  bookingRef: string;
  slotUtc?: string | null;
}) {
  const [supported] = useState(speechSupported);
  const [speaking, setSpeaking] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const spokenFor = useRef<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPoll = useCallback(() => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = null;
  }, []);

  // Track the end of speech by polling (utterance callbacks live inside
  // speakBookingRef's path; polling keeps this component in sync without
  // changing the shared voice contract). No console noise on failure.
  const watchEnd = useCallback(() => {
    stopPoll();
    setSpeaking(true);
    setBlocked(false);
    pollRef.current = setInterval(() => {
      try {
        if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
          setSpeaking(false);
          setBlocked(true);
          stopPoll();
          return;
        }
        if (!window.speechSynthesis.speaking && !window.speechSynthesis.pending) {
          setSpeaking(false);
          stopPoll();
        }
      } catch {
        setSpeaking(false);
        stopPoll();
      }
    }, 400);
  }, [stopPoll]);

  const replay = useCallback(() => {
    if (!speechSupported()) {
      setBlocked(true);
      return;
    }
    try {
      speakBookingRef(bookingRef, slotUtc);
      watchEnd();
    } catch {
      setSpeaking(false);
      setBlocked(true);
    }
  }, [bookingRef, slotUtc, watchEnd]);

  // Auto-play once per booking ref when the success panel shows.
  // The CONFIRM click is the user gesture, so the autoplay policy is satisfied;
  // book/page.tsx also calls speakBookingRef directly in the Confirm handler
  // as the primary gesture-linked play — this effect is the backup.
  useEffect(() => {
    if (!supported || spokenFor.current === bookingRef) return;
    spokenFor.current = bookingRef;
    try {
      speakBookingRef(bookingRef, slotUtc);
      watchEnd();
    } catch {
      setBlocked(true);
    }
    return () => {
      stopPoll();
      try {
        if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
          window.speechSynthesis.cancel();
        }
      } catch {
        /* noop */
      }
    };
    // Play ONCE per ref: slotUtc updates (track poll) must not retrigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bookingRef, supported]);

  useEffect(() => stopPoll, [stopPoll]);

  if (!supported || blocked) {
    // Graceful fallback: large Devanagari-friendly ref text + tap to replay.
    // Never crashes; the ref text stays the source of truth.
    return (
      <div data-testid="speak-ref-fallback" style={{ textAlign: 'center', margin: '8px 0' }}>
        <p
          data-testid="speak-ref-large"
          aria-label={`Booking reference ${bookingRef}`}
          style={{ fontSize: '1.6rem', fontWeight: 800, letterSpacing: '0.04em', margin: '4px 0' }}
        >
          {bookingRef}
        </p>
        <p className="form-note" role="note" style={{ margin: '4px 0' }}>
          🔊 {bookingUtteranceText(bookingRef, slotUtc)}
          {!supported ? ' (audio not supported on this browser)' : ' (audio blocked — tap to retry)'}
        </p>
        <button
          className="btn btn-ghost btn-sm"
          type="button"
          onClick={replay}
          aria-label="Reference phir se suniye — tap to replay"
          data-testid="speak-replay"
        >
          🔊 Tap to replay
        </button>
      </div>
    );
  }

  return (
    <div data-testid="speak-ref" style={{ textAlign: 'center', margin: '8px 0' }}>
      <p
        data-testid="speak-status"
        role="status"
        aria-live="polite"
        className="form-note"
        style={{ margin: '4px 0' }}
      >
        {speaking ? '🔊 Reading out reference…' : `🔊 ${bookingUtteranceText(bookingRef, slotUtc)}`}
      </p>
      <p style={{ display: 'flex', gap: '8px', justifyContent: 'center', flexWrap: 'wrap', margin: 0 }}>
        <button
          className="btn btn-ghost btn-sm"
          type="button"
          onClick={replay}
          aria-label="Reference phir se suniye"
          data-testid="speak-replay"
        >
          🔊 Suniye (Replay)
        </button>
      </p>
    </div>
  );
}
