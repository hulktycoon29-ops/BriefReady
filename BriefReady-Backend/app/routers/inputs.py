"""Multipart file/audio/text input processing endpoint."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ..config import get_settings
from ..input_processor import (
    AUDIO_EXTENSIONS,
    DOCUMENT_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    detect_and_normalize_language,
    extract_docx_text,
    extract_eml_text,
    extract_pdf_text,
    transcribe_audio_bytes,
)

router = APIRouter(prefix="/api/inputs", tags=["inputs"])


@router.post("/process")
async def process_input(
    file: UploadFile | None = File(default=None),
    text: str | None = Form(default=None),
):
    """Extract text from PDF/DOCX/EML/Audio or raw text, then detect & normalize language."""
    cfg = get_settings()

    if file is None and (not text or not text.strip()):
        raise HTTPException(status_code=400, detail="Please provide text or upload a supported file.")

    extracted = ""
    input_type = "text"

    if file is not None:
        filename = file.filename or "upload"
        ext = Path(filename).suffix.lower()
        if ext not in DOCUMENT_EXTENSIONS and ext not in AUDIO_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type '{ext}'. Supported: PDF, DOCX, EML, TXT, MP3, WAV, M4A, OGG, WEBM, MP4, MPEG, FLAC.",
            )

        data = await file.read()
        if len(data) == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds the 25 MB upload limit.")

        try:
            if ext == ".pdf":
                input_type = "pdf"
                extracted = extract_pdf_text(data, cfg)
            elif ext == ".docx":
                input_type = "docx"
                extracted = extract_docx_text(data)
            elif ext == ".eml":
                input_type = "eml"
                extracted = extract_eml_text(data)
            elif ext == ".txt":
                input_type = "text"
                extracted = data.decode("utf-8", errors="replace").strip()
            else:
                input_type = "audio"
                extracted = transcribe_audio_bytes(data, filename, cfg)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    else:
        extracted = text.strip() if text else ""

    if len(extracted) < 20:
        raise HTTPException(
            status_code=400,
            detail="Extracted content is too short (minimum 20 characters required).",
        )

    language, normalized_text, was_translated = detect_and_normalize_language(extracted, cfg)

    return {
        "inputType": input_type,
        "originalText": extracted,
        "normalizedText": normalized_text,
        "detectedLanguage": language,
        "wasTranslated": was_translated,
    }
