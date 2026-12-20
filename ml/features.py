"""Step 6: build one row of features per customer for each cutoff date.

Run from the project folder:  python -m ml.features
"""

import pandas as pd

from etl.build_labels import month_ends
from etl.config import PROCESSED_DIR, PROJECT_DIR, get_engine
from etl.load import run_sql_file

FEATURES_SQL = PROJECT_DIR / "database" / "features.sql"
FEATURES_FILE = PROCESSED_DIR / "features.parquet"

FEATURE_COLUMNS = [
    "recency_days",
    "tenure_days",
    "purchase_days_180d",
    "purchase_days_90d",
    "avg_gap_days",
    "recency_vs_usual_gap",
    "net_spend_180d",
    "avg_order_value_180d",
    "avg_products_180d",
    "cancellations_180d",
    "is_uk",
]


def features_for_cutoff(cursor, cutoff: str) -> pd.DataFrame:
    """Run features.sql for one cutoff date."""
    cursor.execute("SET @cutoff = DATE(%s)", (cutoff,))
    run_sql_file(cursor, FEATURES_SQL)
    columns = [column[0] for column in cursor.description]
    table = pd.DataFrame(cursor.fetchall(), columns=columns)
    table[FEATURE_COLUMNS] = table[FEATURE_COLUMNS].astype(float)
    table.insert(0, "cutoff_date", pd.Timestamp(cutoff))
    return table


def main() -> None:
    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            parts = []
            for cutoff in month_ends():
                parts.append(features_for_cutoff(cursor, cutoff))
                print(f"{cutoff}  {len(parts[-1]):>6,} customers")
            cursor.execute("SELECT cutoff_date, customer_id, is_churn FROM churn_labels")
            labels = pd.DataFrame(
                cursor.fetchall(), columns=["cutoff_date", "customer_id", "is_churn"]
            )
    finally:
        connection.close()

    if labels.empty:
        raise SystemExit("No labels found. Run: python -m etl.build_labels")

    labels["cutoff_date"] = pd.to_datetime(labels["cutoff_date"])
    features = pd.concat(parts, ignore_index=True)
    data = features.merge(
        labels, on=["cutoff_date", "customer_id"], how="outer",
        validate="one_to_one", indicator=True,
    )
    unmatched = (data["_merge"] != "both").sum()
    if unmatched:
        raise SystemExit(f"{unmatched} rows have features or a label, but not both.")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    data.drop(columns="_merge").to_parquet(FEATURES_FILE, index=False)
    print(f"\nSaved {len(data):,} rows with {len(FEATURE_COLUMNS)} features.")


if __name__ == "__main__":
    main()
