"use client";

/**
 * VoiceRecorder — mic button → MediaRecorder (audio/webm) → WS /ws/media.
 *
 * The browser records and streams audio frames to the backend WS bridge
 * (server-side Deepgram; mock mode replays a fixed Hindi fixture transcript).
 * This component never performs speech recognition itself.
 *
 * On ANY failure (no mic, WS refused, decode error) it falls back to a
 * demo-fixture transcript + tap-to-type input — never a dead end.
 *
 * NOTE (honesty): Wispr Flow is a desktop dictation app and cannot run in a
 * browser — it is NOT used here. See README for the build-tool note.
 */
import { useEffect, useRef, useState } from "react";

export const FIXTURE_TRANSCRIPT = "Namaste, mujhe bukhaar hai teen din se";
export const FIXTURE_CONFIDENCE = 0.92;

function wsUrl(): string {
  const override = process.env.NEXT_PUBLIC_API_WS;
  if (override) return override;
  if (typeof window !== "undefined") {
    // Local dev default: backend on :8000 (rewrite-proxying of WS upgrades
    // isn't guaranteed, so connect direct by default).
    if (window.location.port === "3000") return "ws://localhost:8000/ws/media";
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    return `${proto}://${window.location.host}/ws/media`;
  }
  return "ws://localhost:8000/ws/media";
}

interface Props {
  recordId: string | null;
  onTranscript?: (text: string, confidence: number | null, typed: boolean) => void;
}

const errStyle: React.CSSProperties = { color: "#B91C1C", fontWeight: 600 };

export default function VoiceRecorder({ recordId, onTranscript }: Props) {
  const [recording, setRecording] = useState(false);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [confidence, setConfidence] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [typed, setTyped] = useState("");
  const wsRef = useRef<WebSocket | null>(null);
  const recRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const gotFinal = useRef(false);

  const cleanup = () => {
    try {
      recRef.current?.stop();
    } catch {
      /* noop */
    }
    recRef.current = null;
    try {
      wsRef.current?.close();
    } catch {
      /* noop */
    }
    wsRef.current = null;
    streamRef.current?.getTracks().forEach((t) => {
      try {
        t.stop();
      } catch {
        /* noop */
      }
    });
    streamRef.current = null;
  };

  useEffect(() => cleanup, []);

  const failSoft = (msg: string) => {
    cleanup();
    setRecording(false);
    setError(msg);
    // Fallback: show the fixture transcript text so the demo can continue,
    // plus a tap-to-type box below. Never a dead end.
    setTranscript(FIXTURE_TRANSCRIPT);
    setConfidence(null);
  };

  const start = async () => {
    if (recording) return;
    setError(null);
    setTranscript(null);
    setConfidence(null);
    gotFinal.current = false;

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      failSoft("Mic unavailable — type instead, or use the demo transcript below.");
      return;
    }
    streamRef.current = stream;

    let ws: WebSocket;
    try {
      ws = new WebSocket(wsUrl());
    } catch {
      failSoft("Voice socket unavailable — type instead, or use the demo transcript below.");
      return;
    }
    wsRef.current = ws;

    let rec: MediaRecorder;
    try {
      rec = new MediaRecorder(stream, { mimeType: "audio/webm" });
    } catch {
      try {
        rec = new MediaRecorder(stream);
      } catch {
        failSoft("Recorder unavailable — type instead, or use the demo transcript below.");
        return;
      }
    }
    recRef.current = rec;
    let opened = false;

    ws.onopen = () => {
      opened = true;
      try {
        ws.send(JSON.stringify({ record_id: recordId ?? "" }));
      } catch {
        /* ignore */
      }
      try {
        rec.start(250);
      } catch {
        failSoft("Recorder failed to start — type instead, or use the demo transcript below.");
        return;
      }
      setRecording(true);
    };
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (typeof msg.transcript === "string" && msg.transcript) {
          gotFinal.current = Boolean(msg.is_final ?? msg.speech_final ?? true);
          setTranscript(msg.transcript);
          setConfidence(typeof msg.confidence === "number" ? msg.confidence : null);
          onTranscript?.(msg.transcript, typeof msg.confidence === "number" ? msg.confidence : null, false);
        }
      } catch {
        /* ignore non-JSON frames */
      }
    };
    ws.onerror = () => {
      if (!opened || !gotFinal.current) {
        failSoft("Voice socket failed — type instead, or use the demo transcript below.");
      }
    };
    ws.onclose = () => {
      if (!gotFinal.current) {
        // Closed before any transcript: fall back so the flow can continue.
        failSoft("Voice socket closed — type instead, or use the demo transcript below.");
        return;
      }
      cleanup();
      setRecording(false);
    };
    // Watchdog: socket opened but the bridge never transcribed (e.g. the
    // running backend's WS fixture branch is off) — fail soft, don't hang.
    setTimeout(() => {
      if (!gotFinal.current && wsRef.current === ws) {
        failSoft("Voice service sent no transcript — type instead, or use the demo transcript below.");
      }
    }, 15000);
    rec.ondataavailable = (e) => {
      if (e.data && e.data.size > 0 && ws.readyState === WebSocket.OPEN) {
        try {
          ws.send(e.data);
        } catch {
          /* ignore */
        }
      }
    };
    rec.onerror = () => failSoft("Recording error — type instead, or use the demo transcript below.");

    // If the socket never opens, fail soft instead of hanging.
    setTimeout(() => {
      if (!opened && wsRef.current === ws) {
        failSoft("Voice socket timed out — type instead, or use the demo transcript below.");
      }
    }, 6000);
  };

  const stop = () => {
    if (!gotFinal.current) {
      // Stopped with nothing transcribed — show the fallback, not a blank.
      failSoft("Stopped with no transcript — type instead, or use the demo transcript below.");
      return;
    }
    cleanup();
    setRecording(false);
  };

  return (
    <div className="field">
      {!recording ? (
        <button type="button" className="btn btn-ghost btn-sm" onClick={start}>
          🎙 Tap to speak (mic)
        </button>
      ) : (
        <button type="button" className="btn btn-ghost btn-sm" onClick={stop}>
          ⏹ Stop recording
        </button>
      )}
      {recording && <p className="form-note">Recording… speak now, then tap Stop.</p>}
      {transcript && (
        <div>
          <p style={{ fontStyle: "italic" }}>“{transcript}”</p>
          {confidence !== null ? (
            <p className="form-note">Confidence {(confidence * 100).toFixed(0)}% · demo transcript</p>
          ) : (
            <p className="form-note">Demo transcript (voice unavailable)</p>
          )}
        </div>
      )}
      {error && (
        <div>
          <p style={errStyle}>{error}</p>
          <label className="flabel" htmlFor="voiceTyped">Or type what you would say</label>
          <input
            id="voiceTyped"
            type="text"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder="e.g. Namaste, mujhe bukhaar hai teen din se"
          />
          <p style={{ marginTop: "8px" }}>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              disabled={!typed.trim()}
              onClick={() => {
                setTranscript(typed.trim());
                setConfidence(null);
                onTranscript?.(typed.trim(), null, true);
                setError(null);
              }}
            >
              Use typed text
            </button>
          </p>
        </div>
      )}
    </div>
  );
}
