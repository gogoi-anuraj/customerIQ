"""Answer a business question.

Version A knows only the tables. Version B also searches the project documents
before it writes a query, and can answer questions about meaning.

Try it from the project folder:
  python -m assistant.assistant "Which month had the highest sales?"
"""

import sys
import time
from dataclasses import dataclass, field
from typing import Literal

import pandas as pd
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from assistant.followup import Turn, complete_question
from assistant.llm import LLMUnavailable, ask_json
from assistant.prompts import (
    ANSWER_INSTRUCTIONS, ANSWER_INSTRUCTIONS_B, PLAN_INSTRUCTIONS, PLAN_INSTRUCTIONS_B,
)
from assistant.search import Passage, find_passages, search
from assistant.sql_guard import UnsafeQuery
from assistant.sql_runner import QueryFailed, QueryTimeout, run_safely
from etl.config import get_engine

Version = Literal["A", "B"]
PASSAGES = 6
EXAMPLES = 2


class Plan(BaseModel):
    """How Gemini wants to answer the question."""

    route: Literal["sql", "docs", "both", "refused"]
    sql: str | None = None
    reason: str


class WrittenAnswer(BaseModel):
    answer: str


class AnswerWithSources(BaseModel):
    answer: str
    used_passages: list[int] = []


@dataclass
class Result:
    question: str
    route: str
    answer: str = ""
    sql: str | None = None
    rows: pd.DataFrame = field(default_factory=pd.DataFrame)
    status: str = "ok"   # ok, rejected, error or timeout
    passages: list[Passage] = field(default_factory=list)  # what search found
    sources: list[Passage] = field(default_factory=list)   # what the answer relied on


def number_passages(passages: list[Passage]) -> str:
    return "\n\n".join(
        f"[{number}] {p.heading}\n{p.text}" for number, p in enumerate(passages, 1)
    )


def plan_prompt(question: str, passages: list[Passage], examples: list[Passage]) -> str:
    if not passages:
        return f"Question: {question}"
    shown = "\n\n".join(f"Example: {e.heading}\n{e.text}" for e in examples)
    return (
        f"Passages from the project documents:\n\n{number_passages(passages)}\n\n"
        f"{shown}\n\nQuestion: {question}"
    )


def get_data(question: str, version: Version = "B") -> Result:
    """Plan the answer and run the query, without writing the final text."""
    passages, examples, instructions = [], [], PLAN_INSTRUCTIONS
    if version == "B":
        passages = find_passages(question, PASSAGES)
        examples = search(question, EXAMPLES, examples=True)
        instructions = PLAN_INSTRUCTIONS_B

    prompt = plan_prompt(question, passages, examples)
    plan = ask_json(instructions, prompt, Plan)

    for attempt in (1, 2):
        result = Result(question, plan.route, sql=plan.sql, passages=passages)
        if plan.route == "refused":
            result.answer, result.sql = plan.reason, None
            return result
        if plan.route == "docs":
            result.sql = None
            return result
        try:
            if not plan.sql:
                raise UnsafeQuery("No query was written.")
            result.sql, result.rows = run_safely(plan.sql)
            return result
        except UnsafeQuery as error:
            result.status, problem = "rejected", str(error)
        except QueryTimeout as error:
            result.status, problem = "timeout", str(error)
        except QueryFailed as error:
            result.status, problem = "error", str(error)
        if attempt == 1:
            # Show Gemini what went wrong, and let it try once more.
            plan = ask_json(
                instructions,
                f"{prompt}\n\nYour earlier query:\n{plan.sql}\n\n"
                f"It failed: {problem}\nWrite a corrected query.",
                Plan,
            )
    return result


def write_answer(result: Result, version: Version = "B") -> str:
    """Turn the rows and passages into a few sentences."""
    if result.status != "ok":
        return "I could not find a safe, working query for this question. Try asking it another way."
    if result.route == "refused":
        return result.answer

    material = f"Question: {result.question}"
    if result.route != "docs":
        material += (
            f"\n\nQuery used:\n{result.sql}\n\n"
            f"Result ({len(result.rows)} rows):\n{result.rows.to_csv(index=False)}"
        )
    if version == "A":
        if result.route == "docs":
            return "This needs the project documents, which version A cannot search."
        return ask_json(ANSWER_INSTRUCTIONS, material, WrittenAnswer).answer

    material += f"\n\nPassages:\n\n{number_passages(result.passages)}"
    written = ask_json(ANSWER_INSTRUCTIONS_B, material, AnswerWithSources)
    used = sorted({n for n in written.used_passages if 1 <= n <= len(result.passages)})
    result.sources = [result.passages[number - 1] for number in used]
    return written.answer


def save_log(result: Result, milliseconds: int) -> None:
    """Keep a record of every question. The main account writes it, not the assistant's."""
    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO assistant_query_log "
                "(question, route, generated_sql, status, row_count, latency_ms) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (result.question, result.route, result.sql, result.status,
                 len(result.rows), milliseconds),
            )
        connection.commit()
    finally:
        connection.close()


def ask(question: str, history: list[Turn] | None = None) -> Result:
    """Answer one question from start to finish, with version B.

    With a history, a follow-up is first turned into a complete question.
    result.question is the complete question that was answered.
    """
    start = time.perf_counter()
    result = get_data(complete_question(question, history or []))
    result.answer = write_answer(result)
    save_log(result, round((time.perf_counter() - start) * 1000))
    return result


def main() -> None:
    question = " ".join(sys.argv[1:]).strip()
    if not question:
        raise SystemExit('Add a question, such as: "Which month had the highest sales?"')
    try:
        result = ask(question)
    except LLMUnavailable as error:
        raise SystemExit(str(error))
    except SQLAlchemyError as error:
        raise SystemExit(f"Database problem: {error}")

    print(f"\n{result.answer}\n")
    if result.sources:
        print("Sources: " + "; ".join(f"{s.heading} ({s.document})" for s in result.sources) + "\n")
    if result.sql:
        print(f"Query used:\n{result.sql}\n")
    if len(result.rows):
        print(result.rows.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
