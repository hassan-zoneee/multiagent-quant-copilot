CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id        TEXT PRIMARY KEY,
    ticker          TEXT NOT NULL,
    company         TEXT NOT NULL,
    cik             TEXT,
    form            TEXT,
    filing_date     DATE,
    period          DATE,
    accession       TEXT NOT NULL,
    section_item    TEXT,
    section_name    TEXT,
    chunk_index     INTEGER,
    access_level    TEXT NOT NULL DEFAULT 'public',
    text            TEXT NOT NULL,
    embedding       vector(384)
);

CREATE INDEX IF NOT EXISTS chunks_ticker_idx ON chunks (ticker);
CREATE INDEX IF NOT EXISTS chunks_section_idx ON chunks (section_name);
CREATE INDEX IF NOT EXISTS chunks_access_idx ON chunks (access_level);

ALTER TABLE chunks
    ADD COLUMN IF NOT EXISTS fts tsvector
    GENERATED ALWAYS AS (to_tsvector('english', text)) STORED;

CREATE INDEX IF NOT EXISTS chunks_fts_idx ON chunks using GIN (fts);
