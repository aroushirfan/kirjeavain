"""Web app. Letters are read in memory and never stored or logged."""
from __future__ import annotations

import io
from datetime import date
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from . import llm
from .explain import explain
from .reader import read

HERE = Path(__file__).parent
MAX_CHARS, MAX_BYTES = 20_000, 2_000_000
app = FastAPI(title="Kirjeavain", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")


class Letter(BaseModel):
    text: str = Field(min_length=20, max_length=MAX_CHARS)
    sent: date | None = None
    delivery: Literal["post", "electronic"] | None = None
    use_model: bool = False


@app.middleware("http")
async def headers(request: Request, call_next):
    res = await call_next(request)
    res.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    res.headers["X-Content-Type-Options"] = "nosniff"
    res.headers["Referrer-Policy"] = "no-referrer"
    res.headers["Cache-Control"] = "no-store"
    return res


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    samples = [{"name": p.stem.split("_", 1)[1].replace("_", " "), "text": p.read_text(encoding="utf-8")}
               for p in sorted((HERE.parent / "samples").glob("*.txt"))]
    cfg = llm.settings()
    return templates.TemplateResponse(request, "index.html", {"samples": samples, "model": cfg and {"name": cfg["model"], "local": cfg["local"]}})


@app.post("/api/read")
def read_letter(letter: Letter):
    r = read(letter.text, letter.sent, letter.delivery)
    suggestion, model_error = None, None
    if letter.use_model and llm.settings() and not r.key_date and r.unread_dates:
        try:
            suggestion = llm.point_at_date(r)
        except (httpx.HTTPError, KeyError, ValueError):
            model_error = True  # the rule-based answer still stands
    result = explain(r, suggestion)
    if model_error:
        result["model_error"] = True
    return result


@app.post("/api/pdf")
async def pdf_text(file: UploadFile):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 2 MB.")
    if not data.startswith(b"%PDF"):
        raise HTTPException(415, "That is not a PDF file.")
    try:
        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((p.extract_text() or "") for p in reader.pages[:10]).strip()
    except (PdfReadError, ValueError, KeyError, RecursionError):
        raise HTTPException(422, "This PDF could not be read.") from None
    if len(text) < 20:
        raise HTTPException(422, "This PDF has no text in it. It is probably a scan or a photo. Type or paste the text instead.")
    return {"text": text[:MAX_CHARS]}


@app.get("/health")
def health():
    return JSONResponse({"ok": True})
