from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from copilot.db import get_connection
from copilot.embeddings import embed_query

SEARCH_SQL = """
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
            cur.execute(SEARCH_SQL, params)
            return cur.fetchall()
