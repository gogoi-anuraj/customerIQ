"""Step 7: compare the models on three validation dates.

Run from the project folder:  python -m ml.validate
"""

import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from etl.config import PROJECT_DIR
from ml.features import FEATURE_COLUMNS
from ml.models import MODELS
from ml.splits import VALIDATION_CUTOFFS, load_development_data, split

RESULTS_FILE = PROJECT_DIR / "evaluation" / "results" / "week3_validation.csv"
TOP_CUSTOMERS = 200


def score(actual: pd.Series, predicted: pd.Series, is_probability: bool) -> dict:
    """Measure how good one set of predictions is."""
    top = predicted.sort_values(ascending=False, kind="stable").index[:TOP_CUSTOMERS]
    result = {
        "actual_churn": actual.mean(),
        "roc_auc": roc_auc_score(actual, predicted),
        "pr_auc": average_precision_score(actual, predicted),
        "precision_top_200": actual.loc[top].mean(),
    }
    if is_probability:
        result["average_prediction"] = predicted.mean()
        result["brier_score"] = brier_score_loss(actual, predicted)
    return result


def validate(data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cutoff in VALIDATION_CUTOFFS:
        train, evaluate = split(data, cutoff)
        actual = evaluate["is_churn"]

        # The simple rule: the longer since the last order, the higher the risk.
        rule = score(actual, evaluate["recency_days"], is_probability=False)
        rows.append({"cutoff": cutoff, "model": "Simple rule", **rule})

        for name, create_model in MODELS.items():
            model = create_model()
            model.fit(train[FEATURE_COLUMNS], train["is_churn"])
            predicted = pd.Series(
                model.predict_proba(evaluate[FEATURE_COLUMNS])[:, 1],
                index=evaluate.index,
            )
            result = score(actual, predicted, is_probability=True)
            rows.append({"cutoff": cutoff, "model": name, **result})
        print(f"Validated {cutoff}: trained on {len(train):,} rows")
    return pd.DataFrame(rows)


def main() -> None:
    results = validate(load_development_data())
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_FILE, index=False)

    columns = ["roc_auc", "pr_auc", "precision_top_200", "brier_score"]
    average = results.groupby("model")[columns].mean().sort_values("roc_auc")
    print("\nAverage over the three validation dates")
    print(average.round(3).to_string(na_rep="-"))
    print(f"\nSaved: {RESULTS_FILE.relative_to(PROJECT_DIR)}")


if __name__ == "__main__":
    main()
