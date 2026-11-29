import logging
import os
import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import chromadb
import httpx
from fastembed.rerank.cross_encoder import TextCrossEncoder
from rank_bm25 import BM25Okapi

from app.ingest import Chunk

log = logging.getLogger(__name__)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
EMBED_MODEL = "bge-m3"
EMBED_BATCH = 32
RERANK_MODEL = "BAAI/bge-reranker-v2-m3-int8"  # multilingual, ONNX, no torch
MODEL_DIR = Path("data/models")
# Per document: this many candidates come from vector search and from BM25 each, the fused top this many
# go to the reranker, and the reranker's top k go to the model. Reranking costs ~0.12 s per chunk on CPU:
# 20 candidates took ~10 s per question with four documents, 10 take ~5 s.
CANDIDATES = 10

Embedder = Callable[[list[str]], list[list[float]]]
Reranker = Callable[[str, list[str]], list[float]]


def ollama_embed(texts: list[str]) -> list[list[float]]:
    r = httpx.post(f"{OLLAMA_URL}/api/embed", json={"model": EMBED_MODEL, "input": texts}, timeout=300)
    r.raise_for_status()
    return r.json()["embeddings"]


@cache
def _cross_encoder() -> TextCrossEncoder:
    return TextCrossEncoder(RERANK_MODEL, cache_dir=str(MODEL_DIR))


def cross_encoder_rerank(question: str, texts: list[str]) -> list[float]:
    return list(_cross_encoder().rerank(question, texts))


def tokenize(text: str) -> list[str]:
    # shortcut: no stemming, so Hungarian inflected forms do not match their stem; fine for names and English.
    return re.findall(r"\w+", text.lower())


def rrf(*rankings: list[str], k: int = 60) -> list[str]:
    """Reciprocal rank fusion: merge ranked id lists, rewarding ids ranked high in any of them."""
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, cid in enumerate(ranking):
            scores[cid] += 1 / (k + rank + 1)
    return sorted(scores, key=lambda cid: scores[cid], reverse=True)


@dataclass
class Hit:
    chunk: Chunk
    score: float  # reranker relevance score (raw logit), higher is better


class Store:
    def __init__(self, path: Path, embed: Embedder = ollama_embed, rerank: Reranker = cross_encoder_rerank):
        client = chromadb.PersistentClient(path=str(path))
        self.col = client.get_or_create_collection(
            "chunks", embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
        )
        self.embed = embed
        self.rerank = rerank

    def add(self, chunks: list[Chunk]) -> bool:
        """Index the chunks of one document. Returns False if the document was already indexed."""
        if self.col.get(where={"doc_id": chunks[0].doc_id}, limit=1)["ids"]:
            return False
        for i in range(0, len(chunks), EMBED_BATCH):
            batch = chunks[i : i + EMBED_BATCH]
            self.col.add(
                ids=[c.id for c in batch],
                embeddings=self.embed([c.text for c in batch]),
                documents=[c.text for c in batch],
                metadatas=[{"doc_id": c.doc_id, "document": c.document, "page": c.page} for c in batch],
            )
        return True

    def documents(self) -> list[dict]:
        docs: dict[str, dict] = {}
        for m in self.col.get(include=["metadatas"])["metadatas"]:
            d = docs.setdefault(m["doc_id"], {"document": m["document"], "pages": 0, "chunks": 0})
            d["chunks"] += 1
            d["pages"] = max(d["pages"], m["page"])
        return [{"doc_id": k, **v} for k, v in docs.items()]

    def texts(self) -> list[str]:
        return self.col.get(include=["documents"])["documents"]

    def search(self, question: str, k: int = 5) -> list[Hit]:
        """Top k chunks from every document, so evidence from each work is visible to the model.
        Candidates come from vector search (meaning, works across languages) and BM25 (exact words such as
        names), fused with RRF, then a cross-encoder reranks them against the question."""
        query = self.embed([question])[0]
        terms = tokenize(question)
        hits = []
        for doc in self.documents():
            where = {"doc_id": doc["doc_id"]}
            got = self.col.get(where=where, include=["documents", "metadatas"])
            chunks = {
                cid: Chunk(cid, m["doc_id"], m["document"], m["page"], text)
                for cid, text, m in zip(got["ids"], got["documents"], got["metadatas"], strict=True)
            }
            ids = list(chunks)
            n = min(CANDIDATES, len(ids))
            by_vector = self.col.query(query_embeddings=[query], n_results=n, where=where)["ids"][0]
            bm25 = BM25Okapi([tokenize(chunks[cid].text) for cid in ids]).get_scores(terms)
            by_words = [ids[i] for i in sorted(range(len(ids)), key=lambda i: -bm25[i])[:n] if bm25[i] > 0]
            candidates = [chunks[cid] for cid in rrf(by_vector, by_words)[:n]]
            scores = self.rerank(question, [c.text for c in candidates])
            ranked = sorted(zip(scores, candidates, strict=True), key=lambda x: x[0], reverse=True)[:k]
            hits += [Hit(c, s) for s, c in ranked]
        hits.sort(key=lambda h: h.score, reverse=True)
        for h in hits:
            log.info("hit %.3f %s p.%d: %.80s", h.score, h.chunk.document, h.chunk.page, h.chunk.text)
        return hits
