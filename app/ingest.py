"""Read PDFs and split them into overlapping chunks that remember their page."""
from dataclasses import dataclass

import pymupdf


@dataclass
class Chunk:
    text: str
    page: int  # starts at 1, like the page numbers in a PDF viewer


def read_pages(pdf_bytes: bytes) -> list[str]:
    """Return the text of each page. Raises ValueError if the PDF is unusable."""
    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as exc:
        raise ValueError("This file could not be opened as a PDF.") from exc
    with doc:
        if doc.needs_pass:
            raise ValueError("This PDF is password protected.")
        return [page.get_text() for page in doc]


def chunk_pages(pages: list[str], size: int = 180, overlap: int = 40) -> list[Chunk]:
    """Split each page into chunks of `size` words that share `overlap` words.

    Chunks never cross a page boundary, so every citation has one exact page.
    The default size is small because the embedding model only reads the
    first 256 tokens of its input.
    """
    if not 0 <= overlap < size:
        raise ValueError("overlap must be at least 0 and smaller than size")
    chunks = []
    for number, text in enumerate(pages, start=1):
        words = text.split()
        start = 0
        while start < len(words):
            chunks.append(Chunk(" ".join(words[start:start + size]), number))
            if start + size >= len(words):
                break
            start += size - overlap
    return chunks
