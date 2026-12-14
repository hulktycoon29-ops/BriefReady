"""Document, audio, and multilingual input processing for BriefReady."""

from __future__ import annotations

import base64
import email
import io
import json
import os
import tempfile
from email import policy
from pathlib import Path
from typing import Tuple

import docx
import fitz  # pymupdf
from groq import Groq
from pypdf import PdfReader

from .config import Settings

MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB

DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".eml", ".txt"}
AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".webm", ".mp4", ".mpeg", ".flac"}


def _ocr_scanned_pdf(data: bytes, settings: Settings | None) -> str:
    """Render scanned PDF pages to PNG via pymupdf and transcribe with Groq Vision."""
    if not settings or not settings.groq_api_key or settings.groq_api_key == "your_groq_api_key_here":
        raise ValueError(
            "This PDF appears to be scanned/image-based, and GROQ_API_KEY is not configured for OCR."
        )

    doc = fitz.open(stream=data, filetype="pdf")
    if len(doc) == 0:
        raise ValueError("The PDF file contains no pages.")

    client = Groq(api_key=settings.groq_api_key, timeout=settings.ai_timeout_seconds)
    page_texts: list[str] = []
    max_pages = min(len(doc), 10)

    for idx in range(max_pages):
        pix = doc[idx].get_pixmap(dpi=150)
        png_bytes = pix.tobytes("png")
        b64 = base64.b64encode(png_bytes).decode("ascii")
        try:
            completion = client.chat.completions.create(
                model="meta-llama/llama-4-scout-17b-16e-instruct",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Transcribe all readable text from this scanned document page verbatim in reading order. Return only the transcribed text.",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{b64}"},
                            },
                        ],
                    }
                ],
                temperature=0.0,
            )
            txt = (completion.choices[0].message.content or "").strip()
            if txt:
                page_texts.append(txt)
        except Exception as exc:
            raise ValueError(f"OCR failed on page {idx + 1}: {exc}") from exc

    combined = "\n\n".join(page_texts).strip()
    if not combined:
        raise ValueError("OCR could not extract any readable text from this scanned PDF.")
    return combined


def extract_pdf_text(data: bytes, settings: Settings | None = None) -> str:
    """Extract selectable text from PDF, falling back to Vision OCR for scanned PDFs."""
    text_parts: list[str] = []
    try:
        reader = PdfReader(io.BytesIO(data))
        for page in reader.pages:
            t = page.extract_text() or ""
            if t.strip():
                text_parts.append(t.strip())
    except Exception:
        text_parts = []

    if not text_parts:
        try:
            doc = fitz.open(stream=data, filetype="pdf")
            for page in doc:
                t = page.get_text("text") or ""
                if t.strip():
                    text_parts.append(t.strip())
        except Exception as exc:
            raise ValueError(f"Could not read PDF file: {exc}") from exc

    combined = "\n\n".join(text_parts).strip()
    if not combined:
        return _ocr_scanned_pdf(data, settings)
    return combined


def extract_docx_text(data: bytes) -> str:
    """Extract paragraphs and tables from a .docx document."""
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ValueError(f"Could not read DOCX file: {exc}") from exc

    parts: list[str] = []
    for p in document.paragraphs:
        if p.text.strip():
            parts.append(p.text.strip())

    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    combined = "\n".join(parts).strip()
    if not combined:
        raise ValueError("The DOCX document appears to be empty.")
    return combined


def extract_eml_text(data: bytes) -> str:
    """Extract subject, sender, and body from an .eml email file."""
    try:
        msg = email.message_from_bytes(data, policy=policy.default)
    except Exception as exc:
        raise ValueError(f"Could not parse EML file: {exc}") from exc

    subject = str(msg.get("subject") or "").strip()
    sender = str(msg.get("from") or "").strip()

    body_text = ""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                try:
                    body_text = part.get_content()
                    break
                except Exception:
                    continue
    else:
        try:
            body_text = msg.get_content()
        except Exception:
            body_text = ""

    lines = []
    if subject:
        lines.append(f"Subject: {subject}")
    if sender:
        lines.append(f"From: {sender}")
    if body_text and str(body_text).strip():
        lines.append(str(body_text).strip())

    combined = "\n\n".join(lines).strip()
    if not combined:
        raise ValueError("No readable text content found in this EML file.")
    return combined


def transcribe_audio_bytes(data: bytes, filename: str, settings: Settings) -> str:
    """Transcribe audio bytes using Groq Whisper."""
    if not settings.groq_api_key or settings.groq_api_key == "your_groq_api_key_here":
        raise RuntimeError("GROQ_API_KEY is not configured for audio transcription.")

    suffix = Path(filename).suffix.lower() or ".wav"
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(data)
            tmp_path = tmp.name

        client = Groq(api_key=settings.groq_api_key, timeout=settings.ai_timeout_seconds)
        with open(tmp_path, "rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                file=(filename, audio_file.read()),
                model="whisper-large-v3-turbo",
                response_format="text",
            )
        text = str(transcription).strip()
        if not text:
            raise ValueError("Audio transcription returned empty text.")
        return text
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def detect_and_normalize_language(
    text: str, settings: Settings
) -> Tuple[str, str, bool]:
    """
    Detect language (English, Hindi, Marathi, Hinglish, Romanized Hindi/Marathi)
    and normalize to clear English for analysis while preserving original text.
    Returns: (detected_language, normalized_text, was_translated)
    """
    if not settings.groq_api_key or settings.groq_api_key == "your_groq_api_key_here":
        return ("unknown", text, False)

    client = Groq(api_key=settings.groq_api_key, timeout=settings.ai_timeout_seconds)
    prompt = (
        "Detect the language of the following project request "
        "(e.g., English, Hindi, Marathi, Hinglish, Romanized Hindi, Romanized Marathi). "
        "If it is already clear English, return it unchanged with wasTranslated=false. "
        "If it is Hindi, Marathi, Hinglish, or Romanized Hindi/Marathi, translate/normalize it "
        "into clear English while preserving every requirement, number, deadline, and detail. "
        "Return STRICT JSON: "
        '{"language": "string", "normalizedText": "string", "wasTranslated": boolean}'
    )

    try:
        completion = client.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text[:20000]},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
        )
        raw = completion.choices[0].message.content or "{}"
        parsed = json.loads(raw)
        lang = str(parsed.get("language") or "unknown").strip()
        norm = str(parsed.get("normalizedText") or text).strip()
        translated = bool(parsed.get("wasTranslated", False))
        return (lang, norm or text, translated)
    except Exception:
        # Transparent fallback: never mislabel untranslated text as English
        return ("unknown", text, False)
