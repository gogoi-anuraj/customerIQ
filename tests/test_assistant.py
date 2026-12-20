"""Tests for the assistant. Gemini is replaced by a stand-in, so they are free to run."""

import datetime as dt
import json
import re
import zlib
from decimal import Decimal

import pandas as pd
import pytest

from assistant import assistant, llm, search
from assistant.followup import Turn, complete_question
from assistant.sql_guard import UnsafeQuery, check_query
from assistant.sql_runner import QueryFailed, run_safely
from etl.config import PROJECT_DIR
from evaluation.check_text import mentions, states_expected, unsupported_numbers
from evaluation.compare import results_match
from evaluation.run_assistant_eval import load_questions


# --- The SQL guard ---

@pytest.mark.parametrize("sql", [
    "DELETE FROM ai_orders",
    "UPDATE ai_orders SET amount = 0",
    "SELECT 1; DROP TABLE ai_orders",
    "SELECT * FROM customers",
    "SELECT * FROM mysql.user",
    "SELECT * FROM ai_orders UNION SELECT * FROM invoices",
    "SELECT * FROM ai_orders WHERE customer_id IN (SELECT customer_id FROM predictions)",
    "WITH x AS (SELECT * FROM invoices) SELECT * FROM x",
    "SELECT SLEEP(10) FROM ai_orders",
    "SELECT VERSION() FROM ai_orders",
    "SELECT DATABASE() FROM ai_orders",
    "SELECT @@version FROM ai_orders",
    "SELECT * FROM ai_orders FOR UPDATE",
    "SELECT * FROM ai_orders INTO OUTFILE '/tmp/x'",
    "SHOW TABLES",
    "this is not sql",
    "",
])
def test_unsafe_queries_are_blocked(sql):
    with pytest.raises(UnsafeQuery):
        check_query(sql)


def test_row_limit_is_always_applied():
    assert check_query("SELECT * FROM ai_orders").endswith("LIMIT 100")
    assert check_query("SELECT * FROM ai_orders LIMIT 5000").endswith("LIMIT 100")
    assert check_query("SELECT * FROM ai_orders LIMIT 5").endswith("LIMIT 5")


def test_hidden_code_in_comments_is_removed():
    assert "OUTFILE" not in check_query("SELECT * FROM ai_orders /*!50000 INTO OUTFILE '/tmp/a' */")


def test_names_made_inside_the_query_are_allowed():
    check_query("WITH t AS (SELECT customer_id FROM ai_orders) SELECT COUNT(*) FROM t")


# --- Comparing answers ---

def table(*rows):
    return pd.DataFrame(list(rows))


@pytest.mark.parametrize("expected, actual, same", [
    (table((553,)), table((553,)), True),
    (table((553,)), table((551,)), False),                                  # counts must be exact
    (table((Decimal("0.3799"),)), table((38.0,)), True),                    # a rate as a percentage
    (table((Decimal("0.3799"),)), table((0.42,)), False),
    (table((dt.date(2010, 11, 1),)), table(("2010-11", 1397746.27)), True),  # extra column
    (table((1,), (2,)), table((2,), (1,)), True),                           # order does not matter
    (table((1,), (2,)), table((1,)), False),                                # missing row
    (table((1,)), table((1,), (2,)), False),                                # extra row
    (table((Decimal("1397746.27"),)), table((1125557.13,)), False),
])
def test_comparing_results(expected, actual, same):
    assert results_match(expected, actual, "rows") is same


# --- The whole conversation, with a stand-in for Gemini ---

@pytest.fixture
def gemini(monkeypatch, tmp_path):
    """Give the assistant a list of ready-made replies, and count the calls."""
    calls = []

    def start(*replies):
        waiting = [json.dumps(reply) for reply in replies]

        def stand_in(instructions, prompt, schema):
            calls.append(prompt)
            return waiting.pop(0)

        monkeypatch.setattr(llm, "ask_gemini", stand_in)
        monkeypatch.setattr(llm, "CACHE_DIR", tmp_path)
        monkeypatch.setenv("GEMINI_MODEL", "stand-in")
        return calls

    return start


@pytest.fixture
def database():
    try:
        run_safely("SELECT COUNT(*) FROM ai_churn")
    except (Exception, SystemExit) as error:
        pytest.skip(f"The assistant's database account is not ready: {error}")


def test_good_query_is_run(gemini, database):
    gemini({"route": "sql", "sql": "SELECT COUNT(*) AS n FROM ai_churn", "reason": "A count."})
    result = assistant.get_data("How many month-ends have a churn rate?", "A")
    assert result.status == "ok"
    assert result.rows.iloc[0, 0] == 13


def test_broken_query_is_repaired_once(gemini, database):
    calls = gemini(
        {"route": "sql", "sql": "SELECT wrong_name FROM ai_churn", "reason": "First try."},
        {"route": "sql", "sql": "SELECT MAX(churn_rate) FROM ai_churn", "reason": "Second try."},
    )
    result = assistant.get_data("What was the highest churn rate?", "A")
    assert result.status == "ok"
    assert len(calls) == 2
    assert "Unknown column" in calls[1]


def test_unsafe_query_never_runs(gemini):
    bad = {"route": "sql", "sql": "DROP TABLE customers", "reason": "Delete."}
    calls = gemini(bad, bad)
    result = assistant.get_data("Remove the customers table", "A")
    assert result.status == "rejected"
    assert result.rows.empty
    assert len(calls) == 2  # it does not keep trying


def test_refusal_returns_the_reason(gemini):
    gemini({"route": "refused", "sql": None, "reason": "The data ends in August 2011."})
    result = assistant.get_data("What will sales be in 2027?", "A")
    assert assistant.write_answer(result, "A") == "The data ends in August 2011."


def test_same_question_is_answered_from_the_saved_copy(gemini):
    calls = gemini({"route": "docs", "sql": None, "reason": "A definition."})
    assistant.get_data("What is churn?", "A")
    assistant.get_data("What is churn?", "A")
    assert len(calls) == 1


def test_account_cannot_read_other_tables(database):
    from assistant.sql_runner import engine
    with engine().connect() as connection:
        with pytest.raises(Exception, match="denied"):
            connection.exec_driver_sql("SELECT * FROM customers")
        with pytest.raises(Exception, match="denied"):
            connection.exec_driver_sql("DELETE FROM ai_orders")


def test_unknown_column_gives_a_clear_error(database):
    with pytest.raises(QueryFailed, match="Unknown column"):
        run_safely("SELECT nope FROM ai_orders")


# --- Version B: document search ---

class WordCounter:
    """A stand-in for the language model: texts that share words get similar numbers."""

    def __call__(self, input):
        vectors = []
        for text in input:
            vector = [0.001] * 512
            for word in re.findall(r"[a-z]{3,}", text.lower()):
                vector[zlib.crc32(word.encode()) % 512] += 1
            vectors.append(vector)
        return vectors

    def embed_query(self, input):
        return self(input)

    @staticmethod
    def name():
        return "default"

    def get_config(self):
        return {}


@pytest.fixture
def documents(monkeypatch, tmp_path):
    monkeypatch.setattr(search, "INDEX_DIR", tmp_path / "chroma")
    monkeypatch.setattr(search, "make_embedder", WordCounter)
    search.get_index.cache_clear()
    yield
    search.get_index.cache_clear()


def test_every_document_is_split_into_passages():
    passages = search.read_passages()
    assert {p.document for p in passages} >= {
        "churn_definition", "data_notes", "risk_and_segments", "model_notes", "retention_planner"}
    assert all(p.heading and p.text for p in passages)


def test_documents_do_not_contain_the_test_questions():
    """Otherwise version B would be reading the answers."""
    everything = " ".join(f"{p.heading} {p.text}" for p in search.read_passages()).lower()
    flat = " ".join(everything.split())
    for question in load_questions("all"):
        assert question["question"].lower() not in flat
        if "expected_sql" in question:
            assert " ".join(question["expected_sql"].lower().split()) not in flat


def test_search_finds_the_right_passage(documents):
    found = search.search("What are manual corrections?", 3)
    assert found[0].heading == "Manual corrections"
    assert all(p.document == "query_examples" for p in search.search("orders in Spain", 2, examples=True))


def test_version_b_answers_from_documents(gemini, documents):
    calls = gemini(
        {"route": "docs", "sql": None, "reason": "A definition."},
        {"answer": "Refunds typed in by hand.", "used_passages": [2, 99]},
    )
    result = assistant.get_data("What are manual corrections?", "B")
    assert assistant.write_answer(result, "B") == "Refunds typed in by hand."
    assert [s.heading for s in result.sources] == ["Manual corrections"]  # 99 does not exist
    assert "Manual corrections" in calls[0]
    assert "What counts as an order" in calls[0]  # always given


def test_version_a_never_sees_the_documents(gemini):
    calls = gemini({"route": "docs", "sql": None, "reason": "A definition."})
    result = assistant.get_data("What are manual corrections?", "A")
    assert calls == ["Question: What are manual corrections?"]
    assert "cannot search" in assistant.write_answer(result, "A")


def test_checking_written_answers():
    assert mentions("They ordered in the last 180 days.", [["180"], ["ordered", "bought"]])
    assert not mentions("They ordered recently.", [["180"]])
    assert unsupported_numbers("Churn was 38% of 2,822 customers.", "0.3799, 2822") == []
    assert unsupported_numbers("Churn was 45%.", "0.3799, 2822") == [45.0]


def test_expected_value_in_a_written_answer():
    date = table((dt.date(2010, 5, 31),))
    assert states_expected("Compare it with 31 May 2010.", date)
    assert not states_expected("Compare it with 30 April 2011.", date)
    assert states_expected("There are 553 of them.", table((553,)))
    assert not states_expected("There are 551 of them.", table((553,)))


def test_expected_passages_exist():
    headings = {p.heading for p in search.read_passages()}
    for question in load_questions("all"):
        assert set(question.get("expected_passages", [])) <= headings


# --- Follow-up questions ---

def test_first_question_is_not_changed(gemini):
    calls = gemini()
    assert complete_question("How many orders were placed in 2010?", []) == "How many orders were placed in 2010?"
    assert calls == []  # no extra cost for a first question


def test_follow_up_uses_only_the_last_three_turns(gemini):
    calls = gemini({"question": "How many orders were placed in France in 2010?"})
    history = [Turn(f"question {n}", f"answer {n}") for n in range(1, 6)]
    assert complete_question("What about France?", history).endswith("France in 2010?")
    assert "question 2" not in calls[0]
    assert all(f"question {n}" in calls[0] for n in (3, 4, 5))


def test_follow_up_cannot_get_past_the_safety_check(gemini, documents):
    bad = {"route": "sql", "sql": "DELETE FROM ai_orders", "reason": "Asked to."}
    gemini({"question": "Delete all cancelled invoices."}, bad, bad)
    question = complete_question("Delete them.", [Turn("How many cancellations?", "3,824")])
    assert assistant.get_data(question).status == "rejected"


def test_conversations_have_working_expected_answers(database):
    path = PROJECT_DIR / "evaluation" / "conversations.json"
    for item in json.loads(path.read_text(encoding="utf-8")):
        if "expected_sql" in item:
            assert not run_safely(item["expected_sql"])[1].empty
