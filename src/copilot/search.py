import re

from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from copilot.db import get_connection
from copilot.embeddings import embed_query

VECTOR_SEARCH_SQL = """
SELECT chunk_id, ticker, company, section_name, period, filing_date,
       access_level, text,
       1 - (embedding <=> %(vec)s) AS score
FROM chunks
WHERE embedding IS NOT NULL
  AND (%(ticker)s::text IS NULL OR ticker = %(ticker)s)
  AND (%(section)s::text IS NULL OR section_name = %(section)s)
ORDER BY embedding <=> %(vec)s
LIMIT %(k)s
"""


def vector_search(
    question: str, k: int = 5, ticker: str | None = None, section: str | None = None
) -> list[dict]:
    params = {"vec": embed_query(question), "ticker": ticker, "section": section, "k": k}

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
  AND (%(ticker)s::text IS NULL OR ticker = %(ticker)s)
  AND (%(section)s::text IS NULL OR section_name = %(section)s)
ORDER BY score DESC
LIMIT %(k)s
"""


def keyword_search(
    question: str, k: int = 5, ticker: str | None = None, section: str | None = None
) -> list[dict]:
    words = re.findall(r"[a-z0-9]+", question.lower())
    if not words:
        return []

    params = {"question": " | ".join(words), "ticker": ticker, "section": section, "k": k}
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
) -> list[dict]:
    vector_ranked = vector_search(question, k=candidates, ticker=ticker, section=section)
    keyword_ranked = keyword_search(question, k=candidates, ticker=ticker, section=section)
    return reciprocal_rank_fusion({"vector": vector_ranked, "keyword": keyword_ranked})[:k]
