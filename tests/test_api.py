"""API behaviour with a fake LLM, so these run without a key or network.

What we check is our own code around the model: input validation, the
/ask response shape, routing to the calculator, the "I don't know" path and
what happens when the model fails."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.answer import NOT_IN_BOOK, Answerer
from app.llm import LLMError, LLMReply


class FakeLLM:
    def __init__(self, data=None, fail=False):
        self.data = data or {}
        self.fail = fail
        self.calls = 0

    def complete_json(self, system, user):
        self.calls += 1
        if self.fail:
            raise LLMError("quota exceeded")
        return LLMReply(data=self.data, model="fake", input_tokens=10, output_tokens=5, seconds=0.01)


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as c:
        assert main.state.index is not None, main.state.error
        yield c


def use(llm):
    main.state.answerer = Answerer(main.state.index, llm)
    return llm


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "    "}, {"question": "???"},
                                  {"question": "x" * 1001}, {"question": None}])
def test_bad_input_is_rejected(client, body):
    use(FakeLLM())
    r = client.post("/ask", json=body)
    assert r.status_code == 422
    assert "detail" in r.json()


def test_answer_shape(client):
    use(FakeLLM({"decision": "answer", "answer": "No, only lasso does.", "used_excerpts": [1]}))
    r = client.post("/ask", json={"question": "Does ridge regression set weights to exactly zero?"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "sources"}
    assert body["answer"] == "No, only lasso does."
    s = body["sources"][0]
    assert set(s) == {"section", "page", "type", "label"}
    assert s["type"] in {"text", "table", "figure", "formula"}
    assert 1 <= s["page"] <= 48


def test_calculation_goes_through_python(client):
    use(FakeLLM({"decision": "calculate", "tool": "house_price",
                 "args": {"area_m2": 70, "age_years": 5}, "used_excerpts": [1]}))
    body = client.post("/ask", json={"question": "House-price model: 70 m2, 5 years old. Price?"}).json()
    assert "$179,500" in body["answer"]
    assert "40 + 2.1 × 70 − 1.5 × 5" in body["answer"]
    assert {"section": "3.2 Fitting by Least Squares", "page": 16, "type": "text", "label": ""} in body["sources"]


def test_figure_question_cites_the_figure(client):
    use(FakeLLM({"decision": "calculate", "tool": "loan_tree",
                 "args": {"income_above_40k": True, "debt_ratio": 0.5}, "used_excerpts": [1]}))
    body = client.post("/ask", json={"question": "Loan tree: income above 40k, debt ratio 0.5. Approve?"}).json()
    assert body["answer"].startswith("No")
    assert body["sources"][0] == {"section": "7.1 Decision Trees", "page": 33, "type": "figure", "label": "Figure 7.1.1"}


def test_not_in_book_has_no_sources(client):
    use(FakeLLM({"decision": "not_in_book", "answer": "", "used_excerpts": []}))
    body = client.post("/ask", json={"question": "What is reinforcement learning from human feedback?"}).json()
    assert body == {"answer": NOT_IN_BOOK, "sources": []}


def test_far_off_topic_skips_the_llm(client):
    llm = use(FakeLLM({"decision": "answer", "answer": "Paris", "used_excerpts": [1]}))
    body = client.post("/ask", json={"question": "What is the capital of France?"}).json()
    assert body["sources"] == [] and llm.calls == 0


def test_llm_failure_is_a_503(client):
    use(FakeLLM(fail=True))
    r = client.post("/ask", json={"question": "What is overfitting?"})
    assert r.status_code == 503
    assert "language model" in r.json()["detail"]


def test_missing_calculator_input_asks_for_it(client):
    use(FakeLLM({"decision": "calculate", "tool": "house_price", "args": {"area_m2": 70}, "used_excerpts": []}))
    body = client.post("/ask", json={"question": "What would a 70 m2 house cost?"}).json()
    assert "age of the house" in body["answer"]


def test_no_llm_configured_is_a_503(client):
    main.state.answerer = None
    r = client.post("/ask", json={"question": "What is overfitting?"})
    assert r.status_code == 503


def test_health_and_outline(client):
    assert client.get("/health").status_code == 200
    items = client.get("/api/outline").json()["items"]
    assert len(items) == 33


def test_reindex_rejects_non_pdf(client):
    r = client.post("/reindex", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400


def test_reindex_rejects_unreadable_pdf_and_keeps_serving(client):
    before = main.state.index
    r = client.post("/reindex", files={"file": ("broken.pdf", b"%PDF-1.5\nthis is not really a pdf", "application/pdf")})
    assert r.status_code == 400
    assert "Could not read the PDF" in r.json()["detail"]
    assert main.state.index is before
    assert client.get("/health").json()["index"]["loaded"] is True


def test_wrong_table_number_in_answer_is_corrected(client):
    # the real model once wrote "Table 5.3.1" when it had read Table A.1.1
    use(FakeLLM({"decision": "answer", "answer": "Random forest. According to Table 5.3.1, it has medium interpretability.",
                 "used_excerpts": [1]}))
    body = client.post("/ask", json={"question": "Which is more interpretable, random forest or gradient boosting?"}).json()
    assert "Table 5.3.1" not in body["answer"]
