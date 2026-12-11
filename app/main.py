"""FastAPI app.

POST /ask        the graded endpoint: {"question"} -> {"answer", "sources"}
POST /api/chat   same pipeline, plus timings, token cost, the calculation and
                 image links for the web page
GET  /           the web page
GET  /health     is the index loaded, is an LLM key configured
POST /reindex    rebuild the index from an uploaded PDF (or the default one)
"""

from __future__ import annotations

import logging
import shutil
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.answer import Answerer
from app.config import ROOT, settings
from app.highlight import find_marks
from app.index import BookIndex
from app.llm import LLMError, make_llm

log = logging.getLogger("pdfbot")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

STATIC = ROOT / "app" / "static"
CROPS = Path(settings.index_dir).parent / "crops"


class State:
    index: BookIndex | None = None
    answerer: Answerer | None = None
    llm = None
    error: str | None = None          # why the index is not available
    llm_error: str | None = None      # why the LLM is not available
    lock = threading.Lock()


state = State()


def _load_index(rebuild: bool = False, pdf_path: str | None = None) -> None:
    """Load the saved index, or build it from the PDF. On failure the
    previous index (if any) stays in service and the error is reported."""
    from scripts.build_index import build
    try:
        if rebuild or not BookIndex.is_current(settings.index_dir):
            log.info("building index from %s", pdf_path or settings.pdf_path)
            index = build(pdf_path)
        else:
            index = BookIndex.load(settings.index_dir)
    except Exception as exc:
        msg = f"Could not load the book: {exc}"
        log.error(msg)
        if state.index is None:
            state.error = msg
        raise
    state.index, state.error = index, None
    log.info("index ready: %d chunks", len(index.chunks))


def _load_llm() -> None:
    try:
        state.llm, state.llm_error = make_llm(), None
    except LLMError as exc:
        state.llm, state.llm_error = None, str(exc)
        log.warning("LLM not configured: %s", exc)


def _refresh_answerer() -> None:
    state.answerer = Answerer(state.index, state.llm) if state.index and state.llm else None


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        _load_index()
    except Exception:
        pass  # keep the server up so /health can explain what is wrong
    _load_llm()
    _refresh_answerer()
    yield


app = FastAPI(title="Machine Learning Essentials - PDF chatbot", version="1.0", lifespan=lifespan)


# ------------------------------------------------------------------ schemas

class AskRequest(BaseModel):
    question: str = Field(..., description="A question about the book")

    @field_validator("question")
    @classmethod
    def check_question(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("question must not be empty")
        if len(v) > settings.max_question_chars:
            raise ValueError(f"question is too long (max {settings.max_question_chars} characters)")
        if not any(ch.isalnum() for ch in v):
            raise ValueError("question must contain some words")
        return v


class Source(BaseModel):
    section: str
    page: int
    type: str
    label: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    msgs = []
    for e in exc.errors():
        msg = e.get("msg", "invalid input").removeprefix("Value error, ")
        loc = ".".join(str(x) for x in e.get("loc", []) if x != "body")
        msgs.append(f"{loc}: {msg}" if loc else msg)
    return JSONResponse(status_code=422, content={"detail": "; ".join(msgs) or "invalid request"})


def _run(question: str):
    if state.index is None:
        raise HTTPException(503, state.error or "The book index is not loaded yet.")
    if state.answerer is None:
        raise HTTPException(503, f"No language model available: {state.llm_error}. Set the key in .env and restart.")
    try:
        return state.answerer.ask(question)
    except LLMError as exc:
        log.error("LLM failure: %s", exc)
        raise HTTPException(503, f"The language model failed, please try again in a moment. ({exc})")


# ------------------------------------------------------------------ routes

@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    r = _run(req.question)
    return {"answer": r.answer, "sources": r.sources}


@app.post("/api/chat")
def chat(req: AskRequest):
    r = _run(req.question)
    # what the answer used, with boxes on the exact rows / labels (app.highlight)
    hint = r.answer + "\n" + "\n".join((r.calculation or {}).get("steps", []))

    def evidence(c):
        return {**c.source(), "image": f"/crops/{c.image}" if c.image else "", "excerpt": c.text[:1200],
                "marks": find_marks(c, r.highlights, hint) if c.image else []}

    used = [evidence(c) for c in r.used_chunks]
    # tool-only sources (no retrieved chunk) still get a figure image if we have one
    if r.calculation:
        for s in r.sources:
            c = state.index.get(s["label"]) if s["label"] else None
            if c is not None and not any(u["label"] == s["label"] for u in used):
                used.append(evidence(c))
    return {
        "answer": r.answer,
        "sources": r.sources,
        "decision": r.decision,
        "evidence": used,
        "calculation": r.calculation,
        "timings": r.timings,
        "usage": r.usage,
    }


@app.get("/health")
def health():
    return {
        "status": "ok" if state.answerer else "degraded",
        "index": {"loaded": state.index is not None, "chunks": len(state.index.chunks) if state.index else 0, "error": state.error},
        "llm": {"provider": settings.llm_provider, "ready": state.llm is not None, "error": state.llm_error},
    }


@app.get("/api/outline")
def outline():
    """Sections, tables and figures, for the sidebar of the web page."""
    if state.index is None:
        raise HTTPException(503, state.error or "index not loaded")
    items = []
    for c in state.index.chunks:
        if c.label and c.type in ("table", "figure"):
            caption = c.text.split("\n", 1)[0]
            items.append({"label": c.label, "type": c.type, "page": c.page, "section": c.section,
                          "caption": caption, "image": f"/crops/{c.image}" if c.image else ""})
    return {"items": items}


@app.post("/reindex")
async def reindex(file: UploadFile | None = File(default=None)):
    """Rebuild the index. With no file, re-reads the configured PDF."""
    path = None
    if file is not None:
        head = await file.read(5)
        if head != b"%PDF-":
            raise HTTPException(400, "That file is not a PDF.")
        tmp = Path(tempfile.mkdtemp()) / "upload.pdf"
        with open(tmp, "wb") as out:
            out.write(head)
            shutil.copyfileobj(file.file, out)
        path = str(tmp)
    with state.lock:
        try:
            _load_index(rebuild=True, pdf_path=path)
        except Exception as exc:
            raise HTTPException(400, f"Could not read the PDF: {exc}")
        _refresh_answerer()
    return {"status": "ok", "chunks": len(state.index.chunks)}


CROPS.mkdir(parents=True, exist_ok=True)
app.mount("/crops", StaticFiles(directory=CROPS), name="crops")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def home():
    # no-cache so a changed page (and its ?v= asset links) is picked up on reload
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})
