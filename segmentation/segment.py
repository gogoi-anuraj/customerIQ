"""Step 8: group customers into four segments and save them in MySQL.

Safe to run more than once.

Run from the project folder:  python -m segmentation.segment
"""

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from etl.config import PROJECT_DIR, get_engine
from ml.features import FEATURES_FILE
from ml.models import shrink_large_values
from segmentation.rule_segments import assign_rule_segments

SEGMENT_FEATURES = ["recency_days", "purchase_days_180d", "net_spend_180d"]
FIT_CUTOFF = "2011-05-31"
MODEL_FILE = PROJECT_DIR / "models" / "segments_kmeans_v1.joblib"


def create_segment_model(clusters: int = 4, seed: int = 0) -> Pipeline:
    return Pipeline([
        ("shrink", FunctionTransformer(shrink_large_values)),
        ("scale", StandardScaler()),
        ("kmeans", KMeans(n_clusters=clusters, n_init=10, random_state=seed)),
    ])


def name_clusters(customers: pd.DataFrame, clusters: np.ndarray) -> dict[int, str]:
    """K-Means only returns numbers, so turn them into names using their profiles."""
    profile = customers.groupby(clusters)[SEGMENT_FEATURES].median()
    loyal = profile["net_spend_180d"].idxmax()
    fading = profile["recency_days"].idxmax()
    middle = profile.drop(index=[loyal, fading])["recency_days"]
    return {
        int(loyal): "Loyal, high value",
        int(fading): "Fading, low value",
        int(middle.idxmax()): "Good but cooling",
        int(middle.idxmin()): "Recent, small",
    }


def fit_segments(data: pd.DataFrame) -> dict:
    """Learn the segments from one date, so their meaning stays fixed."""
    customers = data[data["cutoff_date"] == FIT_CUTOFF]
    model = create_segment_model()
    clusters = model.fit_predict(customers[SEGMENT_FEATURES])
    return {"model": model, "names": name_clusters(customers, clusters)}


def assign_segments(saved: dict, customers: pd.DataFrame) -> pd.Series:
    clusters = saved["model"].predict(customers[SEGMENT_FEATURES])
    return pd.Series(clusters, index=customers.index).map(saved["names"])


def save_segments(data: pd.DataFrame, segments: pd.Series, version: str) -> None:
    rows = [
        (cutoff.date(), int(customer), version, name)
        for cutoff, customer, name in zip(
            data["cutoff_date"], data["customer_id"], segments
        )
    ]
    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO customer_segments "
                "(cutoff_date, customer_id, segment_version, segment_name) "
                "VALUES (%s, %s, %s, %s) "
                "ON DUPLICATE KEY UPDATE segment_name = VALUES(segment_name)",
                rows,
            )
        connection.commit()
    finally:
        connection.close()
    print(f"Saved {len(rows):,} rows as {version}")


def main() -> None:
    if not FEATURES_FILE.exists():
        raise SystemExit("Features not found. Run: python -m ml.features")
    data = pd.read_parquet(FEATURES_FILE)

    saved = fit_segments(data)
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(saved, MODEL_FILE)

    segments = assign_segments(saved, data)
    save_segments(data, segments, "kmeans_v1")
    save_segments(data, assign_rule_segments(data), "rules_v1")

    print(f"\nK-Means segments on {FIT_CUTOFF}")
    print(segments[data["cutoff_date"] == FIT_CUTOFF].value_counts().to_string())


if __name__ == "__main__":
    main()
