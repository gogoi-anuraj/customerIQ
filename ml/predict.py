"""Step 10: score the customers on 31 August 2011 and save the results in MySQL.

Saves each customer's probability, risk level and SHAP values.
Safe to run more than once: the old results for this model are replaced.

Run from the project folder:  python -m ml.predict
"""

import json

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

from etl.config import get_engine
from ml.seasonal import apply_shift, find_shift, last_year_rate
from ml.splits import FINAL_TEST_CUTOFF, load_development_data, load_final_test_data
from ml.train import MODEL_FILE

FEATURE_VERSION = "v1"
HIGH_SHARE = 0.20    # top 20% of scores
MEDIUM_SHARE = 0.30  # next 30%


def risk_levels(probability: pd.Series) -> pd.Series:
    """Use rank, not fixed limits, because churn rates change with the season."""
    position = probability.rank(method="first", ascending=False) / len(probability)
    levels = np.select(
        [position <= HIGH_SHARE, position <= HIGH_SHARE + MEDIUM_SHARE],
        ["high", "medium"],
        default="low",
    )
    return pd.Series(levels, index=probability.index)


def score_customers(saved: dict, customers: pd.DataFrame, target_rate: float) -> pd.DataFrame:
    """Add a churn probability and a risk level to each customer.

    The seasonal shift is kept with the model, so the API can use it too.
    """
    raw = saved["model"].predict_proba(customers[saved["features"]])[:, 1]
    scored = customers.copy()
    saved["seasonal_shift"] = float(find_shift(raw, target_rate))
    scored["churn_probability"] = apply_shift(raw, saved["seasonal_shift"])
    scored["risk_level"] = risk_levels(scored["churn_probability"])
    return scored


def explain_customers(saved: dict, customers: pd.DataFrame) -> pd.DataFrame:
    """SHAP value of each feature for each customer."""
    features = customers[saved["features"]]
    values = shap.TreeExplainer(saved["model"]).shap_values(features)
    return pd.DataFrame(values, columns=saved["features"], index=customers.index)


def save_results(saved: dict, scored: pd.DataFrame, explanations: pd.DataFrame) -> None:
    cutoff = scored["cutoff_date"].iloc[0].date()
    actual, probability = scored["is_churn"], scored["churn_probability"]
    metrics = {
        "test_cutoff": str(cutoff),
        "roc_auc": round(float(roc_auc_score(actual, probability)), 4),
        "pr_auc": round(float(average_precision_score(actual, probability)), 4),
        "brier": round(float(brier_score_loss(actual, probability)), 4),
    }
    # The lowest probability that counts as high risk.
    threshold = float(probability[scored["risk_level"] == "high"].min())

    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            # Remove this model's old results. Their SHAP rows are deleted with them.
            cursor.execute(
                "DELETE p FROM predictions p "
                "JOIN model_versions m ON m.model_version_id = p.model_version_id "
                "WHERE m.model_name = %s",
                (saved["name"],),
            )
            cursor.execute("DELETE FROM model_versions WHERE model_name = %s", (saved["name"],))

            cursor.execute(
                "INSERT INTO model_versions "
                "(model_name, feature_version, last_train_cutoff, threshold, metrics) "
                "VALUES (%s, %s, %s, %s, %s)",
                (saved["name"], FEATURE_VERSION, saved["last_train_cutoff"].date(),
                 threshold, json.dumps(metrics)),
            )
            version_id = cursor.lastrowid

            cursor.executemany(
                "INSERT INTO predictions "
                "(model_version_id, customer_id, cutoff_date, churn_probability, risk_level) "
                "VALUES (%s, %s, %s, %s, %s)",
                [(version_id, int(row.customer_id), cutoff,
                  float(row.churn_probability), row.risk_level)
                 for row in scored.itertuples()],
            )

            cursor.execute(
                "SELECT customer_id, prediction_id FROM predictions WHERE model_version_id = %s",
                (version_id,),
            )
            prediction_ids = dict(cursor.fetchall())
            rows = []
            for index, customer_id in scored["customer_id"].items():
                for feature in saved["features"]:
                    value = scored.at[index, feature]
                    rows.append((
                        prediction_ids[customer_id],
                        feature,
                        None if pd.isna(value) else f"{value:.2f}",
                        float(explanations.at[index, feature]),
                    ))
            cursor.executemany(
                "INSERT INTO prediction_explanations "
                "(prediction_id, feature_name, feature_value, shap_value) "
                "VALUES (%s, %s, %s, %s)",
                rows,
            )
        connection.commit()
    finally:
        connection.close()
    print(f"Saved {len(scored):,} predictions and {len(rows):,} SHAP values")


def main() -> None:
    if not MODEL_FILE.exists():
        raise SystemExit("Model not found. Run: python -m ml.train")
    saved = joblib.load(MODEL_FILE)
    customers = load_final_test_data()
    target_rate = last_year_rate(load_development_data(), FINAL_TEST_CUTOFF)

    scored = score_customers(saved, customers, target_rate)
    save_results(saved, scored, explain_customers(saved, customers))
    joblib.dump(saved, MODEL_FILE)
    print(scored["risk_level"].value_counts().to_string())


if __name__ == "__main__":
    main()
