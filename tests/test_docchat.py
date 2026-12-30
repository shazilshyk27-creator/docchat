"""These tests use a fake embedder and a fake LLM, so they need no key or download."""
import re
import uuid
import zlib

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.answer import NOT_FOUND, answer_question
from app.ingest import chunk_pages, read_pages
from app.main import app, get_llm, get_store
from app.store import Store


def fake_embed(texts):
    """Count words into buckets, so texts that share words end up close together."""
    vectors = []
    for text in texts:
        vector = [0.001] * 512
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 512] += 1
        vectors.append(vector)
    return vectors


def make_pdf(*pages):
    doc = pymupdf.open()
    for text in pages:
        doc.new_page().insert_text((72, 72), text)
    return doc.tobytes()


@pytest.fixture
def client():
    store = Store(path=None, embed_fn=fake_embed, name=f"test-{uuid.uuid4().hex}")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_llm] = lambda: lambda system, user: "It is a tree [1]."
    yield TestClient(app)
    app.dependency_overrides.clear()


def upload(client, data, name="notes.pdf"):
    return client.post("/api/documents", files={"file": (name, data, "application/pdf")})


def test_chunks_overlap_and_keep_their_page():
    chunks = chunk_pages(["a b c d e", "", "f"], size=3, overlap=1)
    assert [(c.text, c.page) for c in chunks] == [("a b c", 1), ("c d e", 1), ("f", 3)]


def test_bad_overlap_is_rejected():
    with pytest.raises(ValueError):
        chunk_pages(["a"], size=3, overlap=3)


def test_non_pdf_is_rejected():
    with pytest.raises(ValueError):
        read_pages(b"this is not a pdf")


def test_no_documents_means_not_found():
    assert answer_question("Anything?", [])["answer"] == NOT_FOUND


def test_only_real_citations_become_sources():
    hits = [{"text": "x", "file": "a.pdf", "page": 1, "score": 1}]
    result = answer_question("Q?", hits, llm=lambda s, u: "Yes [1], and also [9].")
    assert [s["id"] for s in result["sources"]] == [1]


def test_upload_then_ask_cites_the_right_page(client):
    pdf = make_pdf("Photosynthesis happens in leaves", "A binary heap is a complete tree")
    assert upload(client, pdf).json() == {"file": "notes.pdf", "pages": 2, "chunks": 2}
    result = client.post("/api/ask", json={"question": "What is a binary heap?"}).json()
    assert result["sources"][0]["page"] == 2


def test_same_file_is_replaced_and_can_be_deleted(client):
    upload(client, make_pdf("one", "two"))
    upload(client, make_pdf("three"))
    assert client.get("/api/documents").json() == {"files": ["notes.pdf"]}
    assert client.delete("/api/documents", params={"file": "notes.pdf"}).json() == {"files": []}


def test_pdf_without_text_gives_a_clear_error(client):
    response = upload(client, make_pdf(""))
    assert response.status_code == 422
    assert "OCR" in response.json()["detail"]


def test_missing_model_setting_gives_a_clear_error(client, monkeypatch):
    from app.answer import ask_llm

    monkeypatch.delenv("LLM_MODEL", raising=False)
    app.dependency_overrides[get_llm] = lambda: ask_llm
    upload(client, make_pdf("hello"))
    response = client.post("/api/ask", json={"question": "hello"})
    assert response.status_code == 503
    assert "LLM_MODEL" in response.json()["detail"]
