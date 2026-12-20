"""Step 9: train the final model on all development data and save it.

Run from the project folder:  python -m ml.train
"""

import joblib
import pandas as pd
from xgboost import XGBClassifier

from etl.config import PROJECT_DIR
from ml.features import FEATURE_COLUMNS
from ml.splits import load_development_data

MODEL_NAME = "churn_v1"
MODEL_FILE = PROJECT_DIR / "models" / f"{MODEL_NAME}.joblib"

# Best settings from the random search in notebook 05.
FINAL_SETTINGS = {
    "n_estimators": 300,
    "max_depth": 3,
    "learning_rate": 0.02,
    "subsample": 0.8,
    "colsample_bytree": 0.6,
    "min_child_weight": 1,
    "reg_lambda": 5,
    "random_state": 42,
}


def create_final_model() -> XGBClassifier:
    return XGBClassifier(**FINAL_SETTINGS)


def train_final_model(data: pd.DataFrame) -> dict:
    model = create_final_model()
    model.fit(data[FEATURE_COLUMNS], data["is_churn"])
    return {
        "name": MODEL_NAME,
        "features": FEATURE_COLUMNS,
        "last_train_cutoff": data["cutoff_date"].max(),
        "model": model,
    }


def main() -> None:
    data = load_development_data()
    MODEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(train_final_model(data), MODEL_FILE)
    print(f"Trained on {len(data):,} rows. Saved: models/{MODEL_FILE.name}")


if __name__ == "__main__":
    main()
