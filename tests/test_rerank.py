from copilot import rerank


class FakeReranker:
    def predict(self, pairs):
        return [1.0 if "inflation" in text else 0.0 for _, text in pairs]


def test_rerank_orders_by_score(monkeypatch):
    monkeypatch.setattr(rerank, "get_reranker", lambda: FakeReranker())
    rows = [
        {"chunk_id": "a", "text": "payments risk"},
        {"chunk_id": "b", "text": "inflation raises costs"},
    ]
    out = rerank.rerank("inflation costs", rows, k=1)
    assert [r["chunk_id"] for r in out] == ["b"]
    assert out[0]["rerank_score"] == 1.0


def test_rerank_empty():
    assert rerank.rerank("anything", []) == []
