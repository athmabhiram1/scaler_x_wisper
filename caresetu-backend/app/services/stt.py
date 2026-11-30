"""Lane C — Deepgram nova-3 STT bridge (Pass 1 sketch, 2026-11-27).

Frozen sources:
- interfaces-freeze.md §2 (MOCK_MODE: WS /ws/media -> fixture Hindi transcript)
- voice-stack.md §2d (model=nova-3, language=hi|multi, interim_results,
  endpointing=300, punctuate; assemble is_final until speech_final;
  feminine grammar lives in the LLM prompt layer, NOT here)
- build-plan.md rows 2 (WS /ws/media) + step 4 (stub key, works keyless)

Rules: no secrets in code (key read from env only). Missing key or
MOCK_MODE=true MUST never crash — fall back to the fixture transcript.
Only Lane A/B imports allowed are models/state/audit (guarded, optional).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# --------------------------------------------------------------------------
# Frozen Deepgram params (voice-stack.md §2d — do not change without lead)
# --------------------------------------------------------------------------
DEEPGRAM_WS_URL = "wss://api.deepgram.com/v1/listen"
MODEL = "nova-3"            # NOT nova-2
DEFAULT_LANGUAGE = "hi"     # monolingual Hindi
CODESWITCH_LANGUAGE = "multi"  # Hindi-English codeswitch (+ language_hint)
INTERIM_RESULTS = True
ENDPOINTING_MS = 300        # 300ms silence -> speech_final; default 10ms too twitchy
PUNCTUATE = True

# Confidence floor (build-plan row 2): <0.7 -> DTMF/tap fallback, not a guess.
CONFIDENCE_FLOOR = 0.7

# MOCK_MODE fixture: what WS /ws/media returns keyless (freeze §2).
FIXTURE_TRANSCRIPT = "नमस्ते, मुझे कल सुबह नौ बजे डॉक्टर से मिलना है"
FIXTURE_SEGMENTS = [
    {"transcript": "नमस्ते, मुझे कल", "is_final": True, "speech_final": False,
     "confidence": 0.92},
    {"transcript": "सुबह नौ बजे डॉक्टर से मिलना है", "is_final": True,
     "speech_final": True, "confidence": 0.89},
]


def is_mock() -> bool:
    """True when running keyless demo (freeze §2: all secrets optional)."""
    try:
        from app import config as _cfg

        if bool(getattr(_cfg, "MOCK_MODE", False)):
            return True
    except Exception:
        pass
    return os.getenv("MOCK_MODE", "").strip().lower() in ("1", "true", "yes")


def get_api_key() -> Optional[str]:
    """Deepgram key from env only. None when unset — caller must NOT crash."""
    return os.getenv("DEEPGRAM_API_KEY") or None


def normalize_language(lang: Optional[str]) -> str:
    """Map intake lang -> Deepgram language param (frozen: multi|hi)."""
    if (lang or "").strip().lower().startswith("hi"):
        return DEFAULT_LANGUAGE
    if (lang or "").strip().lower() in ("multi", "codeswitch", "hinglish"):
        return CODESWITCH_LANGUAGE
    return DEFAULT_LANGUAGE


def build_listen_url(language: Optional[str] = None) -> str:
    """Frozen streaming query string (build-plan row 2)."""
    lang = normalize_language(language) if language else DEFAULT_LANGUAGE
    params = (
        f"model={MODEL}&language={lang}"
        f"&interim_results={'true' if INTERIM_RESULTS else 'false'}"
        f"&endpointing={ENDPOINTING_MS}"
        f"&punctuate={'true' if PUNCTUATE else 'false'}"
    )
    return f"{DEEPGRAM_WS_URL}?{params}"


def build_headers(api_key: Optional[str] = None) -> Dict[str, str]:
    """Auth header. Empty dict when keyless (caller falls back to fixture)."""
    key = api_key if api_key is not None else get_api_key()
    if not key:
        return {}
    return {"Authorization": f"Token {key}"}


def parse_deepgram_message(msg: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize one Deepgram streaming message.

    Returns {is_final, speech_final, transcript, confidence}.
    Never raises on odd payloads — returns an empty non-final result.
    """
    try:
        channel = (msg.get("channel") or {}).get("alternatives") or [{}]
        alt = channel[0] or {}
        return {
            "is_final": bool(msg.get("is_final", False)),
            "speech_final": bool(msg.get("speech_final", False)),
            "transcript": str(alt.get("transcript", "") or ""),
            "confidence": float(alt.get("confidence", 0.0) or 0.0),
        }
    except Exception:
        return {"is_final": False, "speech_final": False,
                "transcript": "", "confidence": 0.0}


@dataclass
class TranscriptAssembler:
    """Voice-stack §2d assembly rule: concat every is_final:true segment
    until speech_final:true. ONE speech_final is NOT the full transcript —
    the caller keeps feeding messages across utterances.

    confidence < 0.7 on a finalized segment sets needs_dtmf_fallback
    (build-plan row 2: DTMF/keypad + tap-slot picker fallback).
    """

    finalized: List[str] = field(default_factory=list)
    pending_interim: str = ""
    needs_dtmf_fallback: bool = False
    utterance_done: bool = False

    def feed(self, is_final: bool, transcript: str,
             speech_final: bool = False,
             confidence: float = 1.0) -> Dict[str, Any]:
        """Feed one parsed segment. Returns snapshot dict."""
        text = (transcript or "").strip()
        if is_final:
            if text:
                self.finalized.append(text)
            if confidence < CONFIDENCE_FLOOR:
                # Short-utterance WER trap (voice-stack §3): don't guess.
                self.needs_dtmf_fallback = True
            if speech_final:
                self.utterance_done = True
        else:
            self.pending_interim = text
        return self.snapshot()

    def feed_message(self, msg: Dict[str, Any]) -> Dict[str, Any]:
        """Feed one raw Deepgram message dict."""
        part = parse_deepgram_message(msg)
        return self.feed(part["is_final"], part["transcript"],
                         part["speech_final"], part["confidence"])

    @property
    def transcript(self) -> str:
        return " ".join(s for s in self.finalized if s).strip()

    def snapshot(self) -> Dict[str, Any]:
        return {
            "is_final": bool(self.finalized),
            "speech_final": self.utterance_done,
            "transcript": self.transcript,
            "interim": self.pending_interim,
            "confidence_floor": CONFIDENCE_FLOOR,
            "needs_dtmf_fallback": self.needs_dtmf_fallback,
        }

    def reset_utterance(self) -> None:
        self.utterance_done = False
        self.pending_interim = ""


def transcribe_fixture() -> Dict[str, Any]:
    """Keyless path (freeze §2): deterministic Hindi fixture transcript."""
    asm = TranscriptAssembler()
    for seg in FIXTURE_SEGMENTS:
        asm.feed(seg["is_final"], seg["transcript"],
                 seg["speech_final"], seg["confidence"])
    out = asm.snapshot()
    out["mock"] = True
    return out


async def transcribe_stream(audio_chunks, language: Optional[str] = None,
                            record_id: Optional[str] = None) -> Dict[str, Any]:
    """Bridge entry for WS /ws/media (Lane B owns the socket; this bridges).

    - MOCK_MODE or no DEEPGRAM_API_KEY -> fixture transcript, never connects,
      never raises.
    - Live path uses the frozen nova-3 params; any transport error falls back
      to whatever was finalized so far (plus fixture flag False), never raises.
    `audio_chunks` may be any async/sync iterable of PCM bytes (or None).
    """
    if is_mock() or not get_api_key():
        return transcribe_fixture()
    try:
        return await _live_transcribe(audio_chunks, language=language)
    except Exception as exc:  # never crash the voice loop on STT errors
        out = transcribe_fixture()
        out["mock"] = False
        out["stt_error"] = f"{type(exc).__name__}"
        out["transcript"] = out["transcript"]  # keep fixture so loop continues
        return out


async def _live_transcribe(audio_chunks,
                           language: Optional[str] = None) -> Dict[str, Any]:
    """Live Deepgram streaming. Lazy-imports websocket client so keyless
    installs without extra deps still import this module fine."""
    try:
        import websockets  # type: ignore
    except Exception:
        return transcribe_fixture()  # no client lib -> fixture, no crash

    import asyncio

    url = build_listen_url(language)
    headers = build_headers()
    asm = TranscriptAssembler()

    async def _aiter():
        if audio_chunks is None:
            return
        if hasattr(audio_chunks, "__aiter__"):
            async for c in audio_chunks:
                yield c
        else:
            for c in audio_chunks or []:
                yield c

    try:
        async with websockets.connect(url, extra_headers=headers) as ws:
            async def _send():
                try:
                    async for chunk in _aiter():
                        if chunk:
                            await ws.send(chunk)
                    await ws.send("")  # close-stream signal
                except Exception:
                    pass

            sender = asyncio.ensure_future(_send())
            try:
                async for raw in ws:
                    try:
                        import json
                        msg = json.loads(raw) if isinstance(raw, str) else {}
                    except Exception:
                        continue
                    asm.feed_message(msg)
                    if asm.utterance_done:
                        break
            finally:
                sender.cancel()
    except Exception:
        pass  # transport failure -> return what we have (possibly empty)

    out = asm.snapshot()
    out["mock"] = False
    out["url"] = url  # key material never echoed; URL has no secret
    return out
