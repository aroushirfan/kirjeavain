import io

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from app.main import app

client = TestClient(app)
LETTER = "Verohallinto\n7.1.2027\n\nVero 245,60 euroa on maksettava viimeistään 1.2.2027."


def pdf(lines):
    buf = io.BytesIO(); c = canvas.Canvas(buf)
    for i, line in enumerate(lines): c.drawString(72, 780 - 20 * i, line)
    c.showPage(); c.save(); return buf.getvalue()


def test_home_and_headers():
    res = client.get("/")
    assert res.status_code == 200 and "Kirjeavain" in res.text
    assert "default-src 'self'" in res.headers["content-security-policy"] and res.headers["cache-control"] == "no-store"


def test_read():
    data = client.post("/api/read", json={"text": LETTER}).json()
    assert next(c for c in data["cards"] if c["section"] == "date")["iso"] == "2027-02-01"


@pytest.mark.parametrize("body", [{}, {"text": "x"}, {"text": "a" * 20001}, {"text": LETTER, "sent": "tomorrow"}, {"text": LETTER, "delivery": "pigeon"}])
def test_bad_input(body):
    assert client.post("/api/read", json=body).status_code == 422


def test_pdf():
    res = client.post("/api/pdf", files={"file": ("a.pdf", pdf(LETTER.split("\n")))})
    assert res.status_code == 200 and "1.2.2027" in res.json()["text"]


def test_pdf_problems():
    assert client.post("/api/pdf", files={"file": ("a.pdf", b"hello")}).status_code == 415
    assert client.post("/api/pdf", files={"file": ("a.pdf", b"%PDF" + b"0" * 2_000_000)}).status_code == 413
    assert client.post("/api/pdf", files={"file": ("a.pdf", pdf([]))}).status_code == 422
    assert client.post("/api/pdf", files={"file": ("a.pdf", b"%PDF-1.4 broken")}).status_code == 422


def test_model_failure_keeps_the_rule_answer(monkeypatch):
    monkeypatch.setenv("KIRJE_LLM_URL", "http://127.0.0.1:9/v1")
    text = "HUS\n25.1.2027\n\nMagneettikuvauksesi on tiistaina 2.3.2027 klo 7.45. Älä syö kahteen tuntiin ennen tutkimusta."
    data = client.post("/api/read", json={"text": text, "use_model": True}).json()
    assert data["ok"] and data["model_error"]
