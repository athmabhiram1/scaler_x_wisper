"""Photo-slip attach + serve (Pass 2, 2026-11-30).

Endpoints (backend only):
- POST /api/records/{id}/photo — multipart file OR JSON {image_base64, mime}
- GET  /api/records/{id}/photo — raw image bytes

OCR is an HONEST STUB: ocr_status is always "pending-manual-confirm" and no
extracted values are ever invented. The UI tap-confirms name/slot/clinic.
Real extraction is Pass 3 / finale work.

Rules: stdlib only (no new pip deps), never crash on bad bytes (400 + reason),
2MB cap, mime in jpeg/png/webp, MOCK_MODE works keyless (local disk).
Record linkage: bytes on disk (app/static/uploads/{record_id}.bin), metadata
in services.booking store via upsert_record — which also surfaces `has_photo`
in the existing GET /api/records/:id view for free (view = dict(rec)).
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import uuid
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import Response

from app.routes.booking import _audit, _check_operator
from app.services import booking as booking_svc

router = APIRouter(tags=["photo"])

MAX_BYTES = 2 * 1024 * 1024  # 2MB cap
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}
# Common client aliases normalised before the allow-list check.
MIME_ALIASES = {
    "image/jpg": "image/jpeg",
    "image/x-png": "image/png",
    "image/pjpeg": "image/jpeg",
}
OCR_STATUS = "pending-manual-confirm"
FIELDS_TO_CONFIRM = ["name", "slot", "clinic"]

_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._-]")


def _upload_dir() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    d = os.path.join(os.path.dirname(here), "static", "uploads")
    os.makedirs(d, exist_ok=True)
    return d


def _safe_name(record_id: str) -> str:
    name = _SAFE_CHARS.sub("_", str(record_id or ""))[:128]
    if not name or name in (".", ".."):
        raise HTTPException(status_code=400,
                            detail="bad record id for photo storage")
    return name


def _photo_path(record_id: str) -> str:
    return os.path.join(_upload_dir(), f"{_safe_name(record_id)}.bin")


def _norm_mime(raw: Any) -> Optional[str]:
    if not raw:
        return None
    m = str(raw).strip().lower().split(";")[0].strip()
    return MIME_ALIASES.get(m, m)


def _guess_mime_from_filename(name: Optional[str]) -> Optional[str]:
    if not name:
        return None
    low = str(name).lower()
    if low.endswith((".jpg", ".jpeg")):
        return "image/jpeg"
    if low.endswith(".png"):
        return "image/png"
    if low.endswith(".webp"):
        return "image/webp"
    return None


def _find_record(record_id: str) -> Optional[Dict[str, Any]]:
    """Booking store first; fall back to Lane B intake memory store."""
    rec = booking_svc.get_record(record_id)
    if rec is not None:
        return rec
    try:
        from app.routes import intake as intake_mod  # type: ignore
        store = getattr(intake_mod, "RECORDS", None)
        if isinstance(store, dict) and str(record_id) in store:
            return dict(store[str(record_id)])
    except Exception:
        pass
    return None


async def _parse_multipart(request: Request) -> Tuple[bytes, Optional[str]]:
    """Return (data, mime) from a multipart form. Never raises raw errors."""
    try:
        form = await request.form()
    except Exception as exc:
        raise HTTPException(status_code=400,
                            detail=f"unreadable multipart body: {exc}")
    # Accept file/photo/image field names, else first file-like part.
    candidates = []
    for key in ("file", "photo", "image"):
        part = form.get(key)
        if part is not None:
            candidates.append(part)
    if not candidates:
        for _key, part in form.items():
            if hasattr(part, "read"):
                candidates.append(part)
                break
    if not candidates:
        raise HTTPException(status_code=400,
                            detail="multipart form has no file part "
                                   "(use field name 'file')")
    up = candidates[0]
    try:
        data = await up.read()
    except Exception as exc:
        raise HTTPException(status_code=400,
                            detail=f"unreadable upload stream: {exc}")
    if isinstance(data, str):
        data = data.encode("utf-8", "replace")
    mime = _norm_mime(getattr(up, "content_type", None))
    if mime is None:
        mime = _guess_mime_from_filename(getattr(up, "filename", None))
    return bytes(data or b""), mime


def _parse_json_body(raw: bytes) -> Tuple[bytes, Optional[str]]:
    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="body is not valid JSON")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="JSON body must be an object")
    b64 = body.get("image_base64", body.get("imageBase64", body.get("data")))
    if not b64 or not isinstance(b64, str):
        raise HTTPException(status_code=400,
                            detail="JSON needs {image_base64, mime}")
    # Tolerate data-URL prefix ("data:image/jpeg;base64,....").
    if "," in b64 and ";base64" in b64[:64]:
        b64 = b64.split(",", 1)[1]
    try:
        data = base64.b64decode(b64.strip(), validate=True)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="image_base64 is not valid base64")
    except Exception:
        raise HTTPException(status_code=400, detail="image_base64 undecodable")
    return data, _norm_mime(body.get("mime", body.get("contentType",
                                                      body.get("content_type"))))


# --------------------------------------------------------------------------
# POST /api/records/{id}/photo
# --------------------------------------------------------------------------
@router.post("/api/records/{record_id}/photo")
async def upload_photo(record_id: str, request: Request,
                       authorization: Optional[str] = Header(default=None)
                       ) -> Dict[str, Any]:
    _check_operator(authorization)

    ctype = (request.headers.get("content-type") or "").lower()
    try:
        if "multipart/form-data" in ctype:
            data, mime = await _parse_multipart(request)
        else:
            # JSON path (also the fallback when content-type is missing but
            # the body looks like JSON — never crash on bad bytes).
            raw = await request.body()
            if not raw:
                raise HTTPException(
                    status_code=400,
                    detail="empty body: send multipart file or "
                           "JSON {image_base64, mime}")
            if "multipart/form-data" not in ctype and (
                    ctype.startswith("application/json") or
                    raw.lstrip()[:1] in (b"{",)):
                data, mime = _parse_json_body(raw)
            else:
                raise HTTPException(
                    status_code=400,
                    detail="unsupported content-type: send multipart file "
                           "or JSON {image_base64, mime}")
    except HTTPException:
        raise
    except Exception as exc:  # never 500 on hostile bytes
        raise HTTPException(status_code=400, detail=f"unreadable upload: {exc}")

    if not data:
        raise HTTPException(status_code=400, detail="empty image (0 bytes)")
    if len(data) > MAX_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"image too large: {len(data)} bytes > "
                   f"{MAX_BYTES} bytes (2MB cap)")
    if mime is None:
        raise HTTPException(
            status_code=400,
            detail="unknown mime: declare image/jpeg, image/png or image/webp")
    if mime not in ALLOWED_MIMES:
        raise HTTPException(
            status_code=400,
            detail=f"unsupported mime '{mime}': use image/jpeg, "
                   f"image/png or image/webp")

    existing = _find_record(record_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="record not found")

    photo_id = f"ph-{uuid.uuid4().hex[:8]}"
    try:
        path = _photo_path(record_id)
        with open(path, "wb") as fh:
            fh.write(data)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400,
                            detail=f"could not store photo: {exc}")

    # Linkage: metadata into the booking store (upsert mirrors into the
    # operator record view, so GET /api/records/:id shows has_photo=True).
    # Real OCR (Tesseract, offline): on success with text ->
    # ocr_status "extracted-needs-confirm" + ocr_text/confidence/fields.
    # On unavailable/empty -> EXACT stub behavior below (never invent).
    ocr_text: Optional[str] = None
    ocr_conf: float = 0.0
    ocr_fields: Dict[str, Any] = {}
    ocr_status = OCR_STATUS
    ocr_engine: Optional[str] = None
    try:
        from app.services import ocr as ocr_svc  # type: ignore
        res = ocr_svc.extract(data)
        if not res.get("unavailable"):
            txt = str(res.get("text") or "").strip()
            if txt:
                ocr_status = "extracted-needs-confirm"
                ocr_text = txt[:500]
                try:
                    ocr_conf = float(res.get("confidence") or 0.0)
                except Exception:
                    ocr_conf = 0.0
                flds = res.get("fields")
                ocr_fields = dict(flds) if isinstance(flds, dict) else {}
                ocr_engine = str(res.get("engine") or "tesseract")
    except Exception:
        ocr_status = OCR_STATUS
    # The transcript note is metadata only — NEVER invented OCR values.
    note = (f"[photo {photo_id} {mime} {len(data)}B "
            f"ocr={ocr_status}]")
    prior_transcript = str((existing or {}).get("transcript") or "")
    transcript = f"{prior_transcript} {note}".strip() if prior_transcript \
        else note
    try:
        booking_svc.upsert_record(
            record_id, has_photo=True, photo_id=photo_id,
            photo_mime=mime, photo_bytes=len(data),
            photo_ocr_status=ocr_status, transcript=transcript,
            **({"photo_ocr_text": ocr_text,
                "photo_ocr_confidence": ocr_conf,
                "photo_ocr_fields": dict(ocr_fields),
                "photo_ocr_engine": ocr_engine} if ocr_text else {}))
    except Exception as exc:
        # Bytes are already on disk; linkage failure must not strand silently.
        raise HTTPException(status_code=400,
                            detail=f"photo stored but not linked: {exc}")

    try:
        _audit("photo_attach", record_id, photo_id=photo_id,
               mime=mime, bytes=len(data))
    except Exception:
        pass

    if ocr_text:
        return {"ok": True, "photo_id": photo_id, "bytes": len(data),
                "mime": mime, "ocr_status": ocr_status,
                "fields_to_confirm": list(FIELDS_TO_CONFIRM),
                "ocr_text": ocr_text, "ocr_confidence": ocr_conf,
                "ocr_fields": dict(ocr_fields),
                "ocr_engine": ocr_engine or "tesseract"}
    return {"ok": True, "photo_id": photo_id, "bytes": len(data),
            "mime": mime, "ocr_status": OCR_STATUS,
            "fields_to_confirm": list(FIELDS_TO_CONFIRM)}


# --------------------------------------------------------------------------
# GET /api/records/{id}/photo
# --------------------------------------------------------------------------
@router.get("/api/records/{record_id}/photo")
def get_photo(record_id: str,
              authorization: Optional[str] = Header(default=None)) -> Response:
    _check_operator(authorization)

    rec = _find_record(record_id)
    if rec is None:
        raise HTTPException(status_code=404, detail="record not found")
    try:
        path = _photo_path(record_id)
    except HTTPException:
        raise HTTPException(status_code=404, detail="no photo for record")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="no photo for record")
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except Exception:
        raise HTTPException(status_code=404, detail="no photo for record")
    if not data:
        raise HTTPException(status_code=404, detail="no photo for record")
    mime = _norm_mime(rec.get("photo_mime")) or "application/octet-stream"
    if mime not in ALLOWED_MIMES:
        mime = "application/octet-stream"
    return Response(content=data, media_type=mime)
