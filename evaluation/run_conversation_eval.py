"""Score follow-up questions, with and without the conversation.

Run from the project folder:  python -m evaluation.run_conversation_eval

The earlier answers are fixed, so this tests only whether a follow-up is
understood. Question 8 changes the subject, and question 10 must be refused.
"""

import json

import pandas as pd

from assistant.followup import Turn, complete_question
from assistant.llm import LLMUnavailable
from etl.config import PROJECT_DIR
from evaluation.run_assistant_eval import RESULTS_DIR, score

CONVERSATIONS_FILE = PROJECT_DIR / "evaluation" / "conversations.json"


def is_right(row: dict, expected_type: str) -> bool:
    """The answer itself must be right. Other questions may take any valid route."""
    if expected_type == "refused":
        return row["route"] == "refused"
    checks = [row[name] for name in ("data_correct", "explained") if row[name] is not None]
    return all(checks)


def main() -> None:
    conversations = json.loads(CONVERSATIONS_FILE.read_text(encoding="utf-8"))
    rows = []
    try:
        for item in conversations:
            history = [Turn(**turn) for turn in item["turns"]]
            understood = complete_question(item["question"], history)
            with_context = score({**item, "question": understood}, "B")
            without = score(item, "B")
            rows.append({
                "id": item["id"], "question": item["question"], "understood_as": understood,
                "with_context": is_right(with_context, item["type"]),
                "without_context": is_right(without, item["type"]),
                "sql": with_context["sql"],
            })
            print(f"{'ok   ' if rows[-1]['with_context'] else 'WRONG'} {item['question']}\n"
                  f"      -> {understood}")
    except LLMUnavailable as error:
        raise SystemExit(f"\nStopped after {len(rows)} of {len(conversations)}. {error}")

    results = pd.DataFrame(rows)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_DIR / "conversations.csv", index=False)
    print(f"\nRight with the conversation:     {results['with_context'].sum()} of {len(results)}")
    print(f"Right without the conversation:  {results['without_context'].sum()} of {len(results)}")


if __name__ == "__main__":
    main()
