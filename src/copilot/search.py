import re

from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from copilot.db import get_connection
from copilot.embeddings import embed_query
from copilot.rerank import rerank

VECTOR_SEARCH_SQL = """
SELECT chunk_id, ticker, company, section_name, period, filing_date,
       access_level, text,
       1 - (embedding <=> %(vec)s) AS score
FROM chunks
WHERE embedding IS NOT NULL
    AND access_level = ANY(%(levels)s::text[])
    AND (%(ticker)s::text IS NULL OR ticker = %(ticker)s)
    AND (%(section)s::text IS NULL OR section_name = %(section)s)
    AND (NOT %(latest)s OR filing_date IS NULL
        OR (ticker, filing_date) IN (SELECT ticker, max(filing_date) FROM chunks WHERE access_level = ANY(%(levels)s::text[]) GROUP BY ticker))
ORDER BY embedding <=> %(vec)s
LIMIT %(k)s
"""


def vector_search(
    question: str,
    k: int = 5,
    ticker: str | None = None,
    section: str | None = None,
    latest_only: bool = False,
    access_levels: tuple[str, ...] = ("public",),
) -> list[dict]:
    params = {
        "vec": embed_query(question),
        "ticker": ticker,
        "section": section,
        "latest": latest_only,
        "k": k,
        "levels": list(access_levels),
    }

    with get_connection() as conn:
        register_vector(conn)
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(VECTOR_SEARCH_SQL, params)
            return cur.fetchall()


# -----------------------------------

KEYWORD_SQL = """
SELECT chunk_id, ticker, company, section_name, period, filing_date,
       access_level, text,
       ts_rank(fts, query) AS score
FROM chunks, to_tsquery('english', %(question)s) AS query
WHERE fts @@ query
    AND access_level = ANY(%(levels)s::text[])
    AND (%(ticker)s::text IS NULL OR ticker = %(ticker)s)
    AND (%(section)s::text IS NULL OR section_name = %(section)s)
    AND (NOT %(latest)s OR filing_date IS NULL
       OR (ticker, filing_date) IN (SELECT ticker, max(filing_date) FROM chunks WHERE access_level = ANY(%(levels)s::text[]) GROUP BY ticker))
ORDER BY score DESC
LIMIT %(k)s
"""


def keyword_search(
    question: str,
    k: int = 5,
    ticker: str | None = None,
    section: str | None = None,
    latest_only: bool = False,
    access_levels: tuple[str, ...] = ("public",),
) -> list[dict]:
    words = re.findall(r"[a-z0-9]+", question.lower())
    if not words:
        return []

    params = {
        "question": " | ".join(words),
        "ticker": ticker,
        "section": section,
        "latest": latest_only,
        "k": k,
        "levels": list(access_levels),
    }
    with get_connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(KEYWORD_SQL, params)
        return cur.fetchall()


# -----------------------
RRF_K = 60


def reciprocal_rank_fusion(ranked_lists: dict[str, list[dict]], rrf_k: int = RRF_K) -> list[dict]:
    fused: dict[str, dict] = {}
    for name, results in ranked_lists.items():
        for rank, row in enumerate(results, start=1):
            if row["chunk_id"] not in fused:
                clean = {key: value for key, value in row.items() if key != "score"}
                fused[row["chunk_id"]] = {**clean, "rrf_score": 0.0}
            entry = fused[row["chunk_id"]]
            entry["rrf_score"] += 1.0 / (rrf_k + rank)
            entry[f"{name}_rank"] = rank
    return sorted(fused.values(), key=lambda r: r["rrf_score"], reverse=True)


def hybrid_search(
    question: str,
    k: int = 5,
    candidates: int = 20,
    ticker: str | None = None,
    section: str | None = None,
    latest_only: bool = False,
    access_levels: tuple[str, ...] = ("public",),
) -> list[dict]:
    vec = vector_search(
        question,
        k=candidates,
        ticker=ticker,
        section=section,
        latest_only=latest_only,
        access_levels=access_levels,
    )
    kw = keyword_search(
        question,
        k=candidates,
        ticker=ticker,
        section=section,
        latest_only=latest_only,
        access_levels=access_levels,
    )
    return reciprocal_rank_fusion({"vector": vec, "keyword": kw})[:k]


# ----------------------------------

MODES = ("vector", "hybrid", "vector-rerank", "hybrid-rerank")


def retrieve(
    question: str,
    mode: str = "vector-rerank",
    k: int = 5,
    pool: int = 20,
    ticker: str | None = None,
    section: str | None = None,
    latest_only: bool = False,
    access_levels: tuple[str, ...] = ("public",),
) -> list[dict]:
    """One entry point for every search mode."""
    opts = {
        "ticker": ticker,
        "section": section,
        "latest_only": latest_only,
        "access_levels": access_levels,
    }
    if mode == "vector":
        return vector_search(question, k=k, **opts)
    if mode == "hybrid":
        return hybrid_search(question, k=k, **opts)
    if mode == "vector-rerank":
        return rerank(question, vector_search(question, k=pool, **opts), k=k)
    if mode == "hybrid-rerank":
        return rerank(question, hybrid_search(question, k=pool, candidates=pool, **opts), k=k)
    raise ValueError(f"Unknown mode: {mode}")
