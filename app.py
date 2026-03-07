"""FastAPI service: ingest a CV PDF and answer questions via HTTP."""

import logging
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from cv_rag import CVRAGService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="CV Analysis RAG",
    description="Upload a CV PDF and ask questions about it.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# One in-memory service per process (override by uploading a new PDF)
_service: CVRAGService | None = None


@app.exception_handler(Exception)
async def unhandled_exception_handler(request, exc: Exception):
    """Ensure every unhandled error returns JSON with a 'detail' message for the frontend."""
    if isinstance(exc, HTTPException):
        raise exc
    logger.exception("Request failed: %s", exc)
    msg = str(exc).strip() or "An unexpected error occurred."
    return JSONResponse(status_code=500, content={"detail": msg})


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    answer: str


def _error_detail(e: Exception, default: str) -> str:
    """Safe short message for JSON response."""
    msg = (str(e).strip() or default)[:500]
    return msg


def _json_error(status: int, detail: str):
    """Return a JSON error response with explicit Content-Type so it never looks like an image."""
    return JSONResponse(
        status_code=status,
        content={"detail": detail},
        media_type="application/json",
    )


@app.post("/ingest")
async def ingest(cv: UploadFile = File(..., description="CV PDF file")):
    """Upload a CV PDF. It will be loaded and indexed for RAG."""
    global _service
    path = None
    try:
        if not cv.filename or not cv.filename.lower().endswith(".pdf"):
            raise HTTPException(400, "File must be a PDF.")
        contents = await cv.read()
        if not contents:
            raise HTTPException(400, "Empty file.")
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(contents)
            path = Path(f.name)

        # Run load in steps so we can return a clear JSON error at each step
        try:
            _service = CVRAGService(path)
        except FileNotFoundError as e:
            raise HTTPException(400, _error_detail(e, "File not found."))

        try:
            _service.load()
        except ValueError as e:
            logger.warning("Ingest validation failed: %s", e)
            return _json_error(500, _error_detail(e, "PDF invalid or empty."))
        except Exception as e:
            logger.exception("Ingest failed during load: %s", e)
            return _json_error(500, "Ingest failed: " + _error_detail(e, "Check backend terminal."))

        return JSONResponse(
            status_code=200,
            content={"status": "ok", "message": "CV ingested and ready for questions."},
            media_type="application/json",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Ingest failed: %s", e)
        return _json_error(500, "Ingest failed: " + _error_detail(e, "Check backend terminal."))
    finally:
        if path is not None and path.exists():
            path.unlink(missing_ok=True)


@app.post("/query", response_model=QueryResponse)
async def query(req: QueryRequest) -> QueryResponse:
    """Ask a question about the ingested CV."""
    if _service is None:
        raise HTTPException(400, "No CV ingested yet. POST a PDF to /ingest first.")
    try:
        answer = _service.query(req.question)
        return QueryResponse(answer=answer)
    except Exception as e:
        raise HTTPException(500, str(e).strip() or "Query failed.")


@app.get("/")
async def root():
    """Root: API info and links to health and docs."""
    return {
        "service": "CV Analysis RAG API",
        "health": "/health",
        "docs": "/docs",
        "openapi": "/openapi.json",
    }


@app.get("/health")
async def health() -> dict:
    """Liveness check: returns 200 if the backend is running."""
    return {"status": "ok"}


@app.post("/ingest/validate")
async def validate_pdf(cv: UploadFile = File(..., description="CV PDF file")):
    """
    Lightweight check: only load and parse the PDF (no embeddings, no model).
    Use this to confirm the PDF is readable before full ingest.
    """
    if not cv.filename or not cv.filename.lower().endswith(".pdf"):
        return _json_error(400, "File must be a PDF.")
    contents = await cv.read()
    if not contents:
        return _json_error(400, "Empty file.")
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(contents)
            path = Path(f.name)
        from langchain_community.document_loaders import PyPDFLoader
        loader = PyPDFLoader(str(path))
        docs = loader.load()
        if not docs:
            return _json_error(400, "PDF has no extractable text. Use a text-based PDF (not only images).")
        total_chars = sum(len(d.page_content) for d in docs)
        return JSONResponse(
            status_code=200,
            content={
                "status": "ok",
                "pages": len(docs),
                "total_characters": total_chars,
                "message": "PDF is readable. You can run full ingest now.",
            },
            media_type="application/json",
        )
    except Exception as e:
        logger.exception("Validate failed: %s", e)
        return _json_error(500, "Validate failed: " + _error_detail(e, "See backend terminal."))
    finally:
        if path is not None and path.exists():
            path.unlink(missing_ok=True)
