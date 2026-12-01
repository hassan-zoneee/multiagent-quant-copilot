from copilot.chunking import build_chunks, chunk_text, split_sections

SAMPLE = (
    "Table of contents\n"
    "Item 1. | Business | 3\n"
    "Item 1A. | Risk Factors | 9\n"
    "Item 7. | MD&A | 40\n\n"
    "Item 1. Business\n" + "We make phones. " * 40 + "\n"
    "Item 1A. Risk Factors\n" + "Rates may rise. " * 40 + "\n"
    "Item 7. Management's Discussion\n" + "Revenue grew. " * 40
)

SAMPLE_META = {
    "ticker": "AAPL",
    "company": "Apple Inc.",
    "cik": "0000320193",
    "form": "10-K",
    "filing_date": "2025-10-31",
    "period": "2025-09-27",
    "accession": "0000320193-25-000079",
}


def test_split_sections_ignores_table_of_contents():
    sections = split_sections(SAMPLE)
    assert [s["item"] for s in sections] == ["1", "1A", "7"]
    assert sections[1]["name"] == "Risk Factors"
    assert "Rates may rise" in sections[1]["body"]


def test_split_sections_falls_back_to_full_text():
    sections = split_sections("Just some text with no headings.")
    assert len(sections) == 1
    assert sections[0]["name"] == "Full text"


def test_chunk_text_splits_one_huge_line():
    chunks = chunk_text("word. " * 1000, max_chars=300, overlap=0)
    assert len(chunks) > 1
    assert all(len(c) <= 300 for c in chunks)


def test_chunk_text_empty():
    assert chunk_text("") == []


def test_build_chunks_adds_metadata():
    chunks = build_chunks(SAMPLE, SAMPLE_META)
    assert {c["section_item"] for c in chunks} == {"1", "1A", "7"}
    assert all(c["ticker"] == "AAPL" and c["access_level"] == "public" for c in chunks)
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)
    risk = [c for c in chunks if c["section_name"] == "Risk Factors"]
    assert "Rates may rise" in risk[0]["text"]


def test_split_sections_merges_repeated_page_headers():
    page = "Item 7\n" + "Revenue grew. " * 40 + "\n"
    text = "Item 1. Business\n" + "We make phones. " * 40 + "\n" + page * 3
    sections = split_sections(text)
    mdna = next(s for s in sections if s["item"] == "7")
    assert mdna["body"].count("Revenue grew.") >= 120
