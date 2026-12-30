"""API routes. Start with: uvicorn app.main:app --reload"""
import logging
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from openai import OpenAIError
from pydantic import BaseModel, Field

from .answer import answer_question, ask_llm
from .ingest import chunk_pages, read_pages
from .store import Store

load_dotenv()
log = logging.getLogger("docchat")
MAX_BYTES = 25 * 1024 * 1024
FRONTEND = Path(__file__).parent.parent / "frontend"

app = FastAPI(title="DocChat")


@lru_cache(maxsize=1)
def get_store() -> Store:
    return Store()


def get_llm():
    return ask_llm


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/api/documents")
def list_documents(store: Store = Depends(get_store)):
    return {"files": store.files()}


@app.post("/api/documents")
def upload_document(file: UploadFile, store: Store = Depends(get_store)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Files can be at most 25 MB.")
    try:
        pages = read_pages(data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    chunks = chunk_pages(pages)
    if not chunks:
        raise HTTPException(422, "No text found. Scanned PDFs need OCR first.")
    name = file.filename or "document.pdf"
    store.add(name, chunks)
    return {"file": name, "pages": len(pages), "chunks": len(chunks)}


@app.delete("/api/documents")
def delete_document(file: str, store: Store = Depends(get_store)):
    store.delete(file)
    return {"files": store.files()}


@app.post("/api/ask")
def ask(body: Question, store: Store = Depends(get_store), llm=Depends(get_llm)):
    hits = store.search(body.question)
    try:
        return answer_question(body.question, hits, llm)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except OpenAIError as exc:
        log.warning("LLM request failed: %s", exc)
        raise HTTPException(
            502, "The LLM request failed. Check your .env settings and the server log."
        ) from exc


# Keep this last, so that it does not hide the API routes above.
app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
