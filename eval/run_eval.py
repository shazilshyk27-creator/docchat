"""Measure how often search finds the right page, for several chunk sizes.

1. Put your PDFs in eval/pdfs/
2. Copy eval/questions.example.json to eval/questions.json and write about 20 questions
3. Run: python -m eval.run_eval

This tests the search step only, so it needs no API key.
"""
import json
from pathlib import Path

from app.ingest import chunk_pages, read_pages
from app.store import Store

HERE = Path(__file__).parent
SETTINGS = [(80, 20), (180, 40), (300, 60)]  # (words per chunk, overlap)
TOP_K = 5


def score(store, questions) -> tuple[int, int]:
    """Count the questions whose page came first, and came in the top results."""
    first = top = 0
    for q in questions:
        hits = [(h["file"], h["page"]) for h in store.search(q["question"], TOP_K)]
        target = (q["file"], q["page"])
        first += hits[:1] == [target]
        top += target in hits
    return first, top


def main():
    questions_file = HERE / "questions.json"
    if not questions_file.exists():
        raise SystemExit("Create eval/questions.json first. See the top of this script.")
    questions = json.loads(questions_file.read_text(encoding="utf-8"))
    pdfs = {p.name: read_pages(p.read_bytes()) for p in (HERE / "pdfs").glob("*.pdf")}
    missing = {q["file"] for q in questions} - pdfs.keys()
    if missing:
        raise SystemExit(f"Not found in eval/pdfs/: {', '.join(sorted(missing))}")

    total = len(questions)
    print(f"| Chunk size | Overlap | Right page first | Right page in top {TOP_K} |")
    print("|---|---|---|---|")
    for size, overlap in SETTINGS:
        store = Store(path=None, name=f"eval-{size}-{overlap}")
        for name, pages in pdfs.items():
            chunks = chunk_pages(pages, size, overlap)
            if chunks:
                store.add(name, chunks)
        first, top = score(store, questions)
        print(f"| {size} | {overlap} | {first}/{total} | {top}/{total} |")


if __name__ == "__main__":
    main()
