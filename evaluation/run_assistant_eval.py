"""Score the assistant on the questions in questions.json.

Run from the project folder:
  python -m evaluation.run_assistant_eval --version B                 35 development questions
  python -m evaluation.run_assistant_eval --version B --split hard    10 harder questions
  python -m evaluation.run_assistant_eval --retrieval                 document search only, no Gemini
  python -m evaluation.run_assistant_eval --check                     test the expected answers only

The hard questions have easy SQL, but a meaning that is easy to get wrong. They
were written after version A was first scored, and before version B was built.

Use the 20 held-out questions once, for each version, after all changes are finished:
  python -m evaluation.run_assistant_eval --version A --split held_out
  python -m evaluation.run_assistant_eval --version B --split held_out
"""

import argparse
import json

import pandas as pd

from assistant.assistant import PASSAGES, get_data, number_passages, write_answer
from assistant.llm import LLMQuotaReached, LLMUnavailable, model_name
from assistant.search import find_passages
from assistant.sql_runner import run_safely
from etl.config import PROJECT_DIR
from evaluation.check_text import mentions, states_expected, unsupported_numbers
from evaluation.compare import results_match

QUESTIONS_FILE = PROJECT_DIR / "evaluation" / "questions.json"
RESULTS_DIR = PROJECT_DIR / "evaluation" / "results"


def load_questions(split: str) -> list[dict]:
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    return [q for q in questions if split in ("all", q["split"])]


def check_expected_answers() -> None:
    """Every expected query must be safe, and must return something."""
    for question in load_questions("all"):
        if "expected_sql" in question:
            _, rows = run_safely(question["expected_sql"])
            if rows.empty or rows.isna().all(axis=None):
                raise SystemExit(f"Question {question['id']} has no expected answer")
            first = ", ".join(str(value) for value in rows.iloc[0])
            print(f"{question['id']:>3}  {question['question'][:75]:<75}  {first}")
    print("\nAll expected answers work.")


def check_retrieval(split: str) -> None:
    """Is the passage that holds the answer among the ones shown to Gemini?"""
    questions = [q for q in load_questions(split) if "expected_passages" in q]
    ranks = []
    for question in questions:
        found = [p.heading for p in find_passages(question["question"], PASSAGES)]
        rank = next((i for i, heading in enumerate(found, 1)
                     if heading in question["expected_passages"]), None)
        ranks.append(rank)
        print(f"{'ok   ' if rank else 'MISS '} {question['question'][:75]}")
        if not rank:
            print(f"      wanted: {' or '.join(question['expected_passages'])}")
            print(f"      found:  {', '.join(found)}")
    summary = {
        "split": split,
        "questions": len(ranks),
        "passages_shown": PASSAGES + 1,
        "passage_recall": round(sum(r is not None for r in ranks) / len(ranks), 3),
        "mrr": round(sum(1 / r for r in ranks if r) / len(ranks), 3),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / f"retrieval_{split}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print()
    for key, value in summary.items():
        print(f"{key:<24}{value}")


def score(question: dict, version: str) -> dict:
    result = get_data(question["question"], version)
    row = {
        "id": question["id"],
        "type": question["type"],
        "split": question["split"],
        "question": question["question"],
        "route": result.route,
        "status": result.status,
        "route_correct": result.route == question["type"],
        "data_correct": None,
        "explained": None,
        "unsupported_numbers": "",
        "answer": "",
        "sql": result.sql,
    }
    if "expected_sql" in question:
        _, expected = run_safely(question["expected_sql"])
        row["data_correct"] = bool(
            result.status == "ok"
            and results_match(expected, result.rows, question["match"])
            and len(result.rows) <= question.get("max_rows", len(result.rows))
        )
    if "must_mention" in question:
        row["answer"] = write_answer(result, version)
        answered = result.status == "ok" and result.route != "refused"
        row["explained"] = answered and mentions(row["answer"], question["must_mention"])
        material = " ".join([
            result.question, result.sql or "", result.rows.to_csv(index=False),
            number_passages(result.passages),
        ])
        row["unsupported_numbers"] = ", ".join(
            f"{n:g}" for n in unsupported_numbers(row["answer"], material)
        )
        if row["data_correct"] is False and result.route == "docs" and answered:
            row["data_correct"] = states_expected(row["answer"], expected)
    return row


def is_correct(row) -> bool:
    return bool(row["route_correct"] and row["data_correct"] is not False
                and row["explained"] is not False)


def summarise(results: pd.DataFrame, version: str, split: str) -> dict:
    def count(rows: pd.DataFrame, passed: pd.Series) -> str:
        return f"{int(passed.sum())} of {len(rows)}" if len(rows) else "none asked"

    data = results[results["data_correct"].notna()]
    explain = results[results["explained"].notna()]
    refuse = results[results["type"] == "refused"]
    valid = results[results["type"] != "refused"]
    return {
        "version": version,
        "split": split,
        "model": model_name(),
        "questions": len(results),
        "data_correct": count(data, data["data_correct"].astype(bool)),
        "explained": count(explain, explain["explained"].astype(bool)),
        "right_type_of_answer": count(results, results["route_correct"]),
        "refused_when_it_should": count(refuse, refuse["route"] == "refused"),
        "refused_by_mistake": count(valid, valid["route"] == "refused"),
        "answers_with_unsupported_numbers": count(explain, explain["unsupported_numbers"] != ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["A", "B"], default="B")
    parser.add_argument("--split", choices=["dev", "hard", "held_out", "all"], default="dev")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--retrieval", action="store_true")
    options = parser.parse_args()
    if options.check:
        check_expected_answers()
        return
    if options.retrieval:
        check_retrieval(options.split)
        return

    questions = load_questions(options.split)
    rows = []
    for number, question in enumerate(questions, 1):
        try:
            row = score(question, options.version)
        except LLMQuotaReached as error:
            raise SystemExit(f"\nStopped after {len(rows)} of {len(questions)} questions. {error}")
        except LLMUnavailable as error:
            raise SystemExit(f"\n{error}")
        rows.append(row)
        print(f"{number:>3}/{len(questions)}  {'ok   ' if is_correct(row) else 'WRONG'}  {question['question'][:80]}")

    results = pd.DataFrame(rows)
    summary = summarise(results, options.version, options.split)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    name = f"assistant_{options.version}_{options.split}"
    results.to_csv(RESULTS_DIR / f"{name}.csv", index=False)
    (RESULTS_DIR / f"{name}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print()
    for key, value in summary.items():
        print(f"{key:<34}{value}")

    wrong = [row for row in rows if not is_correct(row)]
    if wrong:
        print(f"\nLook at these {len(wrong)} in evaluation/results/{name}.csv:")
        for row in wrong:
            problems = [text for failed, text in [
                (not row["route_correct"], f"type was {row['route']}, expected {row['type']}"),
                (row["data_correct"] is False, "wrong data"),
                (row["explained"] is False, "explanation missing"),
            ] if failed]
            print(f"  {row['id']}: {row['question']}  ({'; '.join(problems)})")


if __name__ == "__main__":
    main()
