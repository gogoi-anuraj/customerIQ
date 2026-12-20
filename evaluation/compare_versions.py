"""Show versions A and B side by side, and every question whose result changed.

Run from the project folder, after scoring both versions:
  python -m evaluation.compare_versions
"""

import json

import pandas as pd

from evaluation.run_assistant_eval import RESULTS_DIR

SPLITS = ["dev", "hard", "held_out"]
MEASURES = {"data_correct": "Data answers correct", "explained": "Explanations given",
            "refused_when_it_should": "Refused when it should", "refused_by_mistake": "Refused by mistake"}


def main() -> None:
    rows, changes = [], []
    for split in SPLITS:
        files = {v: RESULTS_DIR / f"assistant_{v}_{split}" for v in ("A", "B")}
        if not all(path.with_suffix(".json").exists() for path in files.values()):
            print(f"Skipped {split}: score both versions first.")
            continue
        summary = {v: json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
                   for v, p in files.items()}
        for key, label in MEASURES.items():
            rows.append({"questions": split, "measure": label,
                         "version A": summary["A"][key], "version B": summary["B"][key]})

        a, b = (pd.read_csv(p.with_suffix(".csv")).set_index("id") for p in files.values())
        for column, label in [("data_correct", "data"), ("explained", "explanation")]:
            for number in a.index[a[column].notna()]:
                before, after = bool(a.at[number, column]), bool(b.at[number, column])
                if before != after:
                    changes.append(f"  {'BETTER' if after else 'WORSE '}  {number}: "
                                   f"{a.at[number, 'question']} ({label})")
    if not rows:
        raise SystemExit("Nothing to compare yet.")
    table = pd.DataFrame(rows)
    table.to_csv(RESULTS_DIR / "assistant_comparison.csv", index=False)
    print("\n" + table.to_string(index=False))
    print("\nChanged from A to B:\n" + ("\n".join(changes) or "  nothing"))


if __name__ == "__main__":
    main()
