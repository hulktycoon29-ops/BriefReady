"""Final verification tests for OCR, DOCX, EML, Audio, Multilingual, Calibration, and Auth isolation."""

import io
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import docx
import fitz
from fastapi.testclient import TestClient

from app.config import Settings
from app.input_processor import (
    detect_and_normalize_language,
    extract_docx_text,
    extract_eml_text,
    extract_pdf_text,
    transcribe_audio_bytes,
)
from app.main import app


def test_pdf_text_extraction_and_scanned_ocr():
    # 1. Selectable text PDF
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Build a responsive e-commerce website with Stripe checkout.")
    pdf_bytes = doc.tobytes()
    extracted = extract_pdf_text(pdf_bytes)
    assert "e-commerce website" in extracted

    # 2. Scanned image-only PDF (no selectable text) -> triggers OCR
    scanned_doc = fitz.open()
    scanned_page = scanned_doc.new_page()
    # Draw a simple rectangle so it's a non-empty page with zero text
    scanned_page.draw_rect(fitz.Rect(50, 50, 200, 200), color=(0, 0, 0))
    scanned_bytes = scanned_doc.tobytes()

    mock_settings = Settings(groq_api_key="gsk_test_key")
    mock_resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="Scanned brief: Build CRM portal."))]
    )
    with patch("app.input_processor.Groq") as mock_groq:
        mock_groq.return_value.chat.completions.create.return_value = mock_resp
        ocr_text = extract_pdf_text(scanned_bytes, mock_settings)
        assert "Build CRM portal" in ocr_text


def test_docx_and_eml_extraction():
    # DOCX
    d = docx.Document()
    d.add_paragraph("Project: Client Portal")
    buf = io.BytesIO()
    d.save(buf)
    assert "Client Portal" in extract_docx_text(buf.getvalue())

    # EML
    eml_bytes = b"Subject: Website Redesign\nFrom: client@example.com\n\nNeed a 5-page marketing site."
    eml_text = extract_eml_text(eml_bytes)
    assert "Website Redesign" in eml_text
    assert "5-page marketing site" in eml_text


def test_audio_and_multilingual_mocked():
    mock_settings = Settings(groq_api_key="gsk_test_key")
    with patch("app.input_processor.Groq") as mock_groq:
        mock_groq.return_value.audio.transcriptions.create.return_value = "Need an inventory app"
        transcript = transcribe_audio_bytes(b"fake-wav", "call.wav", mock_settings)
        assert "inventory app" in transcript

        mock_groq.return_value.chat.completions.create.return_value = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content='{"language":"Hindi","normalizedText":"Build a school app","wasTranslated":true}'
                    )
                )
            ]
        )
        lang, norm, translated = detect_and_normalize_language("मुझे स्कूल ऐप चाहिए", mock_settings)
        assert lang == "Hindi"
        assert norm == "Build a school app"
        assert translated is True


def test_cross_user_isolation_and_calibration():
    with TestClient(app) as client_a, TestClient(app) as client_b:
        # Register/login User A
        r_a = client_a.post(
            "/api/auth/register",
            headers={"X-Requested-With": "BriefReady"},
            json={"name": "UserA", "email": "usera_final@example.com", "password": "Password123!"},
        )
        if r_a.status_code == 409:
            client_a.post(
                "/api/auth/login",
                headers={"X-Requested-With": "BriefReady"},
                json={"email": "usera_final@example.com", "password": "Password123!"},
            )

        # User A creates a project
        r_proj = client_a.post(
            "/api/projects",
            headers={"X-Requested-With": "BriefReady"},
            json={
                "title": "Private Project",
                "originalRequest": "Build a private internal dashboard.",
                "analysis": {"projectDomain": "Web Development"},
                "brief": {"projectOverview": "Private"},
                "deliverables": [],
            },
        )
        assert r_proj.status_code == 201
        proj_id = r_proj.json()["id"]

        # Register/login User B
        r_b = client_b.post(
            "/api/auth/register",
            headers={"X-Requested-With": "BriefReady"},
            json={"name": "UserB", "email": "userb_final@example.com", "password": "Password123!"},
        )
        if r_b.status_code == 409:
            client_b.post(
                "/api/auth/login",
                headers={"X-Requested-With": "BriefReady"},
                json={"email": "userb_final@example.com", "password": "Password123!"},
            )

        # User B cannot access User A's project
        r_forbid = client_b.get(f"/api/projects/{proj_id}")
        assert r_forbid.status_code == 403

        # Calibration with 0 completed projects -> available=False
        r_cal = client_b.get("/api/projects/historical-calibration?domain=Web%20Development")
        assert r_cal.status_code == 200
        assert r_cal.json()["available"] is False

        # Cleanup User A's project
        client_a.delete(f"/api/projects/{proj_id}", headers={"X-Requested-With": "BriefReady"})
