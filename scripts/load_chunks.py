import json
from datetime import date
from pathlib import Path

from copilot.db import get_connection

CHUNKS_FILE = Path("data/chunks.jsonl")
BATCH = 500

INSERT_SQL = """
INSERT INTO chunks (chunk_id, ticker, company, cik, form, filing_date, period,
                    accession, section_item, section_name, chunk_index,
                    access_level, text)
VALUES (%(chunk_id)s, %(ticker)s, %(company)s, %(cik)s, %(form)s, %(filing_date)s,
        %(period)s, %(accession)s, %(section_item)s, %(section_name)s,
        %(chunk_index)s, %(access_level)s, %(text)s)
ON CONFLICT (chunk_id) DO UPDATE SET
    ticker = EXCLUDED.ticker,
    company = EXCLUDED.company,
    cik = EXCLUDED.cik,
    form = EXCLUDED.form,
    filing_date = EXCLUDED.filing_date,
    period = EXCLUDED.period,
    accession = EXCLUDED.accession,
    section_item = EXCLUDED.section_item,
    section_name = EXCLUDED.section_name,
    chunk_index = EXCLUDED.chunk_index,
    access_level = EXCLUDED.access_level,
    embedding = CASE WHEN chunks.text IS DISTINCT FROM EXCLUDED.text
                     THEN NULL ELSE chunks.embedding END,
    text = EXCLUDED.text
"""


def to_date(value: str) -> date | None:
    return date.fromisoformat(value) if value else None


def to_row(chunk: dict) -> dict:
    return {
        **chunk,
        "cik": chunk["cik"] or None,
        "filing_date": to_date(chunk["filing_date"]),
        "period": to_date(chunk["period"]),
        "text": chunk["text"].replace("\x00", ""),
    }


def main():
    with CHUNKS_FILE.open(encoding="utf-8") as file:
        rows = [to_row(json.loads(line)) for line in file]

    with get_connection() as conn, conn.cursor() as cur:
        for start in range(0, len(rows), BATCH):
            cur.executemany(INSERT_SQL, rows[start : start + BATCH])
            print(f"loaded {min(start + BATCH, len(rows))}/{len(rows)}")

        total = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        no_dates = conn.execute("SELECT count(*) FROM chunks WHERE filing_date IS NULL").fetchone()[
            0
        ]
        pending = conn.execute("SELECT count(*) FROM chunks WHERE embedding IS NULL").fetchone()[0]
        by_ticker = conn.execute(
            "SELECT ticker, count(*) FROM chunks GROUP BY ticker ORDER BY count(*) DESC"
        ).fetchall()

    print(f"\nRows in table: {total} | without filing date: {no_dates} | to embed: {pending}")
    for ticker, count in by_ticker:
        print(f"  {ticker:6} {count}")


if __name__ == "__main__":
    main()
