"""Tests for the API. Most need the real data, and are skipped without it."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from api import database, routes
from api.main import app
from assistant.assistant import Result
from assistant.llm import LLMQuotaReached

client = TestClient(app)

EXAMPLE = {
    "recency_days": 40, "tenure_days": 300, "purchase_days_180d": 3, "purchase_days_90d": 1,
    "avg_gap_days": 45, "net_spend_180d": 900, "avg_order_value_180d": 300, "avg_products_180d": 15,
}


@pytest.fixture(scope="module")
def ready():
    try:
        database.engine()
    except SystemExit as error:
        pytest.skip(str(error))
    response = client.get("/health")
    if response.status_code != 200:
        pytest.skip(response.json()["detail"])


def test_customer_and_prediction(ready):
    customer = client.get("/customers/12347").json()
    assert customer["country"] == "Iceland"
    assert all(order["order_date"] <= database.AS_OF for order in customer["orders"])

    prediction = client.get("/customers/12347/prediction").json()
    assert 0 < prediction["churn_probability"] < 1
    assert len(prediction["explanation"]) == 11


def test_unknown_customer_returns_404(ready):
    assert client.get("/customers/99999").status_code == 404
    assert client.get("/customers/99999/prediction").status_code == 404


def test_filters_work_together(ready):
    rows = client.get("/customers", params={"risk_level": "high", "search": "12"}).json()
    assert rows
    assert all(row["risk_level"] == "high" for row in rows)
    assert all(str(row["customer_id"]).startswith("12") for row in rows)


def test_api_prediction_matches_saved_prediction(ready):
    """The same customer must get the same answer from both routes."""
    saved = client.get("/customers/12347/prediction").json()
    values = {row["feature_name"]: float(row["feature_value"]) for row in saved["explanation"]}
    values.pop("recency_vs_usual_gap")
    values["is_uk"] = bool(values["is_uk"])
    new = client.post("/predict", json=values).json()
    assert new["churn_probability"] == pytest.approx(float(saved["churn_probability"]), abs=0.005)
    assert new["risk_level"] == saved["risk_level"]


def test_plan_respects_limit_and_segment(ready):
    plan = client.post(
        "/retention/plan", json={"max_contacts": 25, "segment": "Good but cooling"}
    ).json()
    assert plan["contacts"] == 25
    assert {row["segment_name"] for row in plan["customers"]} == {"Good but cooling"}


def test_nothing_after_the_as_of_date_is_shown(ready):
    assert max(row["month_start"] for row in client.get("/analytics/sales").json()) == "2011-08-01"
    assert max(row["cutoff_date"] for row in client.get("/analytics/churn").json()) == "2011-05-31"


@pytest.mark.parametrize("change", [
    {"recency_days": -1},
    {"recency_days": 100, "tenure_days": 50},
    {"purchase_days_90d": 5},
    {"net_spend_180d": "lots"},
])
def test_bad_features_are_rejected(change):
    assert client.post("/predict", json=EXAMPLE | change).status_code == 422


def test_bad_search_is_rejected():
    assert client.get("/customers", params={"search": "1 OR 1=1"}).status_code == 422


def test_database_failure_gives_a_clear_message(monkeypatch):
    def broken(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("secret host details"))

    monkeypatch.setattr(database, "run_query", broken)
    response = client.get("/analytics/sales")
    assert response.status_code == 503
    assert "secret" not in response.text


@pytest.fixture
def question_limit():
    routes.recent_questions.clear()
    yield
    routes.recent_questions.clear()


def test_assistant_endpoint(monkeypatch, question_limit):
    monkeypatch.setattr(routes, "ask", lambda question, history: Result(question, "docs", answer="Hello"))
    reply = client.post("/assistant/ask", json={"question": "What is churn?"}).json()
    assert reply["answer"] == "Hello"
    assert reply["rows"] == []
    assert reply["understood_as"] is None


def test_assistant_question_limit(monkeypatch, question_limit):
    monkeypatch.setattr(routes, "ask", lambda question, history: Result(question, "docs", answer="Hello"))
    codes = [client.post("/assistant/ask", json={"question": "What is churn?"}).status_code
             for _ in range(routes.QUESTIONS_PER_MINUTE + 1)]
    assert codes[-1] == 429
    assert set(codes[:-1]) == {200}


@pytest.mark.parametrize("error, code", [
    (LLMQuotaReached("limit reached"), 429),
    (SystemExit("GEMINI_API_KEY is missing"), 503),
])
def test_assistant_problems_give_a_clear_message(monkeypatch, question_limit, error, code):
    def fail(question, history):
        raise error

    monkeypatch.setattr(routes, "ask", fail)
    response = client.post("/assistant/ask", json={"question": "What is churn?"})
    assert response.status_code == code
    assert response.json()["detail"] == str(error)


def test_follow_up_shows_how_it_was_understood(monkeypatch, question_limit):
    def stand_in(question, history):
        assert history[0].question == "How many orders were placed in 2010?"
        return Result("How many orders were placed in Germany in 2010?", "sql", answer="321")

    monkeypatch.setattr(routes, "ask", stand_in)
    reply = client.post("/assistant/ask", json={
        "question": "And in Germany?",
        "history": [{"question": "How many orders were placed in 2010?", "answer": "18,089"}],
    }).json()
    assert reply["understood_as"] == "How many orders were placed in Germany in 2010?"


def test_long_history_is_rejected():
    turn = {"question": "What is churn?", "answer": "Going quiet."}
    body = {"question": "And then?", "history": [turn] * 4}
    assert client.post("/assistant/ask", json=body).status_code == 422
