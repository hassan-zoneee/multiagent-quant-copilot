from copilot import answer

ROWS = [
    {
        "company": "Apple Inc.",
        "section_name": "Risk Factors",
        "period": "2026-09-26",
        "text": "Tariffs may raise costs.",
    },
    {"company": "Apple Inc.", "section_name": "MD&A", "period": None, "text": "Revenue grew."},
]


def fake_chat_factory(reply, calls):
    def fake_chat(**kwargs):
        calls.append(kwargs)
        return {"message": {"content": reply}}

    return fake_chat


def test_cited_numbers_handles_groups():
    assert answer.cited_numbers("A [1]. B [2, 3]. C [1,4].") == [1, 2, 3, 4]


def test_check_citations_valid():
    checks = answer.check_citations("Rates hurt income [1][2].", 3)
    assert checks["cited"] == [1, 2] and checks["invalid"] == []
    assert not checks["refused"] and not checks["uncited"]


def test_check_citations_flags_nonexistent_source():
    checks = answer.check_citations("Costs rose [7].", 3)
    assert checks["invalid"] == [7] and checks["cited"] == []


def test_check_citations_refusal_with_curly_apostrophe():
    checks = answer.check_citations("I can\u2019t find this in the provided documents.", 3)
    assert checks["refused"] and not checks["uncited"]


def test_check_citations_flags_uncited_answer():
    assert answer.check_citations("Costs rose.", 3)["uncited"]


def test_build_context_numbers_and_labels_sources():
    context = answer.build_context(ROWS)
    assert context.startswith("[1] Apple Inc. | Risk Factors | period 2026-09-26")
    assert "[2] Apple Inc. | MD&A | period n/a" in context
    assert "Tariffs may raise costs." in context


def test_no_chunks_means_no_llm_call(monkeypatch):
    monkeypatch.setattr(answer, "retrieve", lambda *a, **kw: [])

    def must_not_be_called(**kwargs):
        raise AssertionError("the LLM was called")

    monkeypatch.setattr(answer.ollama, "chat", must_not_be_called)
    result = answer.answer_question("anything")
    assert result["answer"] == answer.NOT_FOUND
    assert result["sources"] == []
    assert result["checks"]["refused"]


def test_answer_is_built_from_sources_and_checked(monkeypatch):
    calls = []
    monkeypatch.setattr(answer, "retrieve", lambda *a, **kw: ROWS)
    monkeypatch.setattr(
        answer.ollama, "chat", fake_chat_factory("Tariffs may raise costs [1].", calls)
    )
    result = answer.answer_question("What are the risks?")
    assert result["answer"] == "Tariffs may raise costs [1]."
    assert result["checks"]["cited"] == [1]
    sent = calls[0]
    assert sent["messages"][0]["role"] == "system"
    assert "<sources>" in sent["messages"][1]["content"]
    assert "Tariffs may raise costs." in sent["messages"][1]["content"]
    assert sent["options"]["temperature"] == 0


def test_filters_reach_retrieval(monkeypatch):
    seen = {}

    def fake_retrieve(question, mode, k, **filters):
        seen.update(filters, mode=mode, k=k)
        return []

    monkeypatch.setattr(answer, "retrieve", fake_retrieve)
    answer.answer_question("q", mode="vector", k=3, ticker="AAPL", access_levels=("public",))
    assert seen["access_levels"] == ("public",)
    assert seen["ticker"] == "AAPL" and seen["mode"] == "vector" and seen["k"] == 3
