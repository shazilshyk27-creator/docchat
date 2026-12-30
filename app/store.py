"""Store chunks and find the ones closest in meaning to a question."""
from functools import lru_cache

import chromadb

from .ingest import Chunk

MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _model():
    # Imported here because it is slow to load and the tests do not need it.
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def embed(texts: list[str]) -> list[list[float]]:
    return _model().encode(texts, normalize_embeddings=True).tolist()


class Store:
    def __init__(self, path: str | None = "data", embed_fn=embed, name: str = "chunks"):
        """`path=None` keeps everything in memory, which the tests and eval use."""
        settings = chromadb.Settings(anonymized_telemetry=False)
        if path:
            client = chromadb.PersistentClient(path=path, settings=settings)
        else:
            client = chromadb.EphemeralClient(settings=settings)
        self._embed = embed_fn
        self._chunks = client.get_or_create_collection(
            name, metadata={"hnsw:space": "cosine"}
        )

    def add(self, file: str, chunks: list[Chunk]) -> None:
        """Save a file's chunks, replacing any older version of the same file."""
        vectors = self._embed([c.text for c in chunks])
        self.delete(file)
        for i in range(0, len(chunks), 1000):  # Chroma limits the batch size
            batch = chunks[i:i + 1000]
            self._chunks.add(
                ids=[f"{file}:{i + n}" for n in range(len(batch))],
                documents=[c.text for c in batch],
                embeddings=vectors[i:i + 1000],
                metadatas=[{"file": file, "page": c.page} for c in batch],
            )

    def search(self, question: str, k: int = 5) -> list[dict]:
        """Return up to `k` chunks, best match first."""
        total = self._chunks.count()
        if total == 0:
            return []
        found = self._chunks.query(
            query_embeddings=self._embed([question]), n_results=min(k, total)
        )
        return [
            {"text": text, "file": meta["file"], "page": meta["page"],
             "score": round(1 - distance, 3)}
            for text, meta, distance in zip(
                found["documents"][0], found["metadatas"][0], found["distances"][0]
            )
        ]

    def files(self) -> list[str]:
        rows = self._chunks.get(include=["metadatas"])["metadatas"]
        return sorted({row["file"] for row in rows})

    def delete(self, file: str) -> None:
        self._chunks.delete(where={"file": file})
