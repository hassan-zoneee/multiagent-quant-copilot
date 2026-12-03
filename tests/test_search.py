from datetime import date
from pathlib import Path

import numpy as np
import psycopg
import pytest
from pgvector.psycopg import register_vector

from copilot import config, search

TEST_DB = "copilot_test"
SCHEMA = Path(__file__).resolve().parent.parent / "db" / "schema.sql"


def vec(i: int) -> np.ndarray:
    """A 384-number vector with a single 1 at position i."""
    v = np.zeros(384, dtype=np.float32)
    v[i] = 1.0
    return v


@pytest.fixture
def test_db(monkeypatch):
    monkeypatch.setenv("POSTGRES_DB", TEST_DB)
    config.get_settings.cache_clear()
    s = config.get_settings()
    server = {
        "host": s.postgres_host,
        "port": s.postgres_port,
        "user": s.postgres_user,
        "password": s.postgres_password,
        "connect_timeout": 3,
    }
    try:
        admin = psycopg.connect(dbname="postgres", autocommit=True, **server)
    except psycopg.OperationalError:
        pytest.skip("Postgres is not available")

    admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
    admin.execute(f"CREATE DATABASE {TEST_DB}")
    with psycopg.connect(dbname=TEST_DB, **server) as conn:
        conn.execute(SCHEMA.read_text())
        register_vector(conn)
        insert = (
            "INSERT INTO chunks (chunk_id, ticker, company, accession, section_name, text, embedding) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)"
        )
        for chunk_id, ticker, v in [
            ("a", "AAA", vec(0)),
            ("b", "BBB", vec(1)),
            ("c", "AAA", vec(2)),
        ]:
            conn.execute(
                insert,
                (
                    chunk_id,
                    ticker,
                    f"{ticker} Inc",
                    f"acc-{chunk_id}",
                    "Risk Factors",
                    f"text {chunk_id}",
                    v,
                ),
            )
        conn.execute(
            "INSERT INTO chunks (chunk_id, ticker, company, accession, section_name, text) "
            "VALUES ('d', 'AAA', 'AAA Inc', 'acc-d', 'Risk Factors', 'no vector yet')"
        )

    yield

    admin.execute(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)")
    admin.close()
    config.get_settings.cache_clear()


def test_search_orders_by_similarity(test_db, monkeypatch):
    monkeypatch.setattr(search, "embed_query", lambda question: vec(0))
    results = search.vector_search("anything", k=3)
    assert results[0]["chunk_id"] == "a"
    assert results[0]["score"] == pytest.approx(1.0, abs=1e-4)


def test_search_ignores_chunks_without_embedding(test_db, monkeypatch):
    monkeypatch.setattr(search, "embed_query", lambda question: vec(0))
    ids = {r["chunk_id"] for r in search.vector_search("anything", k=10)}
    assert ids == {"a", "b", "c"}


def test_search_ticker_filter(test_db, monkeypatch):
    monkeypatch.setattr(search, "embed_query", lambda question: vec(0))
    results = search.vector_search("anything", k=10, ticker="AAA")
    assert {r["chunk_id"] for r in results} == {"a", "c"}


def test_rrf_rank_chunks_found_by_both():
    vec = [{"chunk_id": "a", "score": 0.9}, {"chunk_id": "b", "score": 0.8}]
    kw = [{"chunk_id": "c", "score": 0.5}, {"chunk_id": "b", "score": 0.4}]
    merged = search.reciprocal_rank_fusion({"vector": vec, "keyword": kw})
    assert merged[0]["chunk_id"] == "b"
    assert merged[0]["vector_rank"] == 2 and merged[0]["keyword_rank"] == 2
    assert {r["chunk_id"] for r in merged} == {"a", "b", "c"}


def test_latest_only_keeps_newest_filing(test_db, monkeypatch):
    monkeypatch.setattr(search, "embed_query", lambda question: vec(0))
    with search.get_connection() as conn:
        register_vector(conn)
        for chunk_id, filed in [("old", date(2023, 1, 1)), ("new", date(2025, 1, 1))]:
            conn.execute(
                "INSERT INTO chunks (chunk_id, ticker, company, accession, filing_date, "
                "section_name, text, embedding) "
                "VALUES (%s, 'ZZZ', 'ZZZ Inc', %s, %s, 'Risk Factors', 'x', %s)",
                (chunk_id, f"acc-{chunk_id}", filed, vec(3)),
            )
    everything = search.vector_search("q", k=20, ticker="ZZZ")
    newest = search.vector_search("q", k=20, ticker="ZZZ", latest_only=True)
    undated = search.vector_search("q", k=20, ticker="AAA", latest_only=True)
    assert {r["chunk_id"] for r in everything} == {"old", "new"}
    assert {r["chunk_id"] for r in newest} == {"new"}
    assert {r["chunk_id"] for r in undated} == {"a", "c"}


def test_retrieve_unknown_mode():
    with pytest.raises(ValueError):
        search.retrieve("q", mode="nope")


def test_retrieve_rerank_modes_use_a_bigger_pool(monkeypatch):
    seen = {}

    def fake_vector(question, k, ticker, section, latest_only):
        seen["k"] = k
        return [{"chunk_id": "a", "text": "t"}]

    monkeypatch.setattr(search, "vector_search", fake_vector)
    monkeypatch.setattr(search, "rerank", lambda question, rows, k: rows[:k])
    out = search.retrieve("q", mode="vector-rerank", k=3, pool=20)
    assert seen["k"] == 20
    assert out == [{"chunk_id": "a", "text": "t"}]
