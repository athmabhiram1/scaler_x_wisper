"""Photo-slip OCR (Tesseract, offline, keyless).

extract(image_bytes) -> dict with:
  {text, confidence, fields{name?, slot_hint?, clinic?, phone_hint?},
   engine:"tesseract"}

Rules: stdlib + pillow + pytesseract only (no torch, no network, no secrets).
NEVER invent values — fields only on regex/keyword evidence in OCR text.
Any failure (missing binary, missing import, bad bytes, any exception)
-> {unavailable: True} so the caller falls back to the honest stub and the
build NEVER breaks.
"""

from __future__ import annotations

import io
import re
from typing import Any, Dict, List

ENGINE = "tesseract"
OCR_LANGS = "hin+eng"
OCR_TIMEOUT_S = 20

CLINICS = ["Seed Clinic A", "Seed Clinic B", "Seed Clinic C"]

_PHONE_RE = re.compile(r"(\+?91[\s\-]?)?([6-9]\d[\s\-]?\d{4}[\s\-]?\d{4})")
_DIGITS_RE = re.compile(r"\d")
_DATE_RE = re.compile(
    r"\b(\d{1,2}[/\-.]\d{1,2}([/\-.]\d{2,4})?|\d{1,2}:\d{2}"
    r"|20\d{2}-\d{2}-\d{2}|\d{4}-\d{2}-\d{2})\b"
)
_SLOT_WORD_RE = re.compile(
    r"(?i)\b(morning|evening|afternoon|tomorrow|today|slot|appointment|"
    r"subah|shaam|kal|aaj)\b"
)
_NAME_RE = re.compile(r"\b([A-Z][a-z]{2,}(?:\s+[A-Z][a-z]{2,})+)\b")


def _mean_conf(data: Dict[str, List[Any]]) -> float:
    try:
        confs: List[float] = []
        for c in data.get("conf", []):
            try:
                f = float(c)
            except Exception:
                continue
            if f >= 0:  # tesseract uses -1 for non-text blocks
                confs.append(f)
        if not confs:
            return 0.0
        return round(sum(confs) / len(confs) / 100.0, 3)  # 0..1
    except Exception:
        return 0.0


def extract(image_bytes: Any) -> Dict[str, Any]:
    """Run Tesseract OCR. Never raises; unavailable on any failure."""
    try:
        if not image_bytes or not isinstance(image_bytes, (bytes, bytearray)):
            return {"unavailable": True, "engine": ENGINE}
        from PIL import Image  # type: ignore

        import pytesseract  # type: ignore

        img = Image.open(io.BytesIO(bytes(image_bytes)))
        # Normalise mode for tesseract; keep it simple (no heavy preprocessing).
        try:
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
        except Exception:
            pass

        text = str(
            pytesseract.image_to_string(img, lang=OCR_LANGS,
                                        timeout=OCR_TIMEOUT_S) or ""
        ).strip()
        try:
            data = pytesseract.image_to_data(
                img, lang=OCR_LANGS, timeout=OCR_TIMEOUT_S,
                output_type=pytesseract.Output.DICT)
            confidence = _mean_conf(data if isinstance(data, dict) else {})
        except Exception:
            confidence = 0.0

        if not text:
            return {"text": "", "confidence": 0.0, "fields": {},
                    "engine": ENGINE}

        fields: Dict[str, Any] = {}

        # Clinic: fixed allow-list, case-insensitive substring match only.
        low = text.lower()
        for clinic in CLINICS:
            if clinic.lower() in low:
                fields["clinic"] = clinic
                break

        # Phone-like digits (evidence only, digits stripped).
        m = _PHONE_RE.search(text.replace("(", " ").replace(")", " "))
        if m:
            digits = re.sub(r"\D", "", m.group(0))
            if digits.startswith("91") and len(digits) == 12:
                digits = digits[2:]
            if len(digits) == 10 and digits[0] in "6789":
                fields["phone_hint"] = digits

        # Date/time-like tokens -> slot_hint (verbatim token only).
        dm = _DATE_RE.search(text)
        if dm:
            fields["slot_hint"] = dm.group(1) or dm.group(0)
        else:
            wm = _SLOT_WORD_RE.search(text)
            if wm:
                fields["slot_hint"] = wm.group(0)

        # Name: 2+ consecutive Capitalized words on ONE line only (never join
        # across line breaks — that invents values like "Asha Kumar Seed
        # Clinic" which are not substrings of the OCR text).
        for line in text.splitlines():
            for nm in _NAME_RE.findall(line):
                cand = " ".join(str(nm).split())
                if len(cand) < 4:
                    continue
                if any(cand.lower() in c.lower() or c.lower() in cand.lower()
                       for c in CLINICS):
                    continue
                # Skip candidates that are just the clinic words ("Seed Clinic").
                if cand.lower().rstrip(" abc") in ("seed clinic",):
                    continue
                fields["name"] = cand
                break
            if "name" in fields:
                break

        return {"text": text, "confidence": float(confidence or 0.0),
                "fields": fields, "engine": ENGINE}
    except Exception:
        # Binary missing (TesseractNotFoundError), no PIL, bad bytes, etc.
        return {"unavailable": True, "engine": ENGINE}
