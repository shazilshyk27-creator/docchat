# DocChat

A study assistant that answers questions from your own PDFs and shows the page each answer came from.

<!-- Add a screenshot or GIF here -->

## Features

- Upload lecture notes, books or past papers as PDFs
- Get answers with clickable citations: file, page and original text
- Told to say "I couldn't find this in your documents" when the sources don't have the answer
- Works with any OpenAI-compatible API, or a local model through Ollama

## How it works

```mermaid
flowchart LR
  A[PDF] --> B[Text by page] --> C[Chunks] --> D[Embeddings] --> E[(Chroma)]
  Q[Question] --> E --> F[5 closest chunks] --> G[LLM] --> H[Answer with citations]
```

Chunks never cross a page boundary, so each citation points to one exact page. Embeddings run on the CPU, so no GPU is needed.

## Setup

You need Python 3.10 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Mac or Linux
pip install -r requirements.txt
copy .env.example .env          # use cp on Mac or Linux
```

Fill in `.env` with your API key, base URL and model name, then run:

```bash
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. The first upload is slow because it downloads the embedding model.

## Tests

```bash
python -m pytest
```

The tests use a fake embedder and a fake LLM, so they need no API key.

## Evaluation

`python -m eval.run_eval` measures how often search finds the right page, for three chunk sizes. The steps are at the top of `eval/run_eval.py`.

Results: not measured yet.

## Limits

- Scanned PDFs need OCR first
- Each question is answered on its own, without chat history
- There are no user accounts, so run it on your own computer
- PDFs are stored locally, but the matching chunks are sent to the LLM provider you choose

## Tech

Python, FastAPI, PyMuPDF, sentence-transformers, Chroma, and plain HTML, CSS and JavaScript.
