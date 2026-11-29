VOCAB = ["alice", "rabbit", "holmes", "pipe", "whale", "ship"]


def keyword_embed(texts: list[str]) -> list[list[float]]:
    """Deterministic stand-in for Ollama: one dimension per vocabulary word, plus a constant."""
    return [[float(w in t.lower()) for w in VOCAB] + [0.1] for t in texts]


def keyword_rerank(question: str, texts: list[str]) -> list[float]:
    """Stand-in for the cross-encoder: shared vocabulary words, or -10 (clearly unrelated) if none."""
    q = {w for w in VOCAB if w in question.lower()}
    return [float(len(q & {w for w in VOCAB if w in t.lower()}) or -10) for t in texts]
