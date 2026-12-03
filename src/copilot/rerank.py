from functools import lru_cache

RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


@lru_cache
def get_reranker():
    from sentence_transformers import CrossEncoder

    return CrossEncoder(RERANK_MODEL, device="cpu")


def rerank(question: str, rows: list[dict], k: int = 5) -> list[dict]:
    if not rows:
        return []

    scores = get_reranker().predict([(question, row["text"]) for row in rows])
    ranked = sorted(zip(rows, scores, strict=True), key=lambda pair: pair[1], reverse=True)

    return [{**row, "rerank_score": float(score)} for row, score in ranked[:k]]
