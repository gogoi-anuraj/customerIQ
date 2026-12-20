"""Make a prediction for feature values sent to the API."""

from functools import lru_cache

import joblib
import pandas as pd
import shap

from api.database import get_risk_limits
from api.schemas import CustomerFeatures
from ml.seasonal import apply_shift
from ml.train import MODEL_FILE


class ModelNotReady(Exception):
    """The trained model is missing or incomplete."""


@lru_cache
def load_model() -> dict:
    if not MODEL_FILE.exists():
        raise ModelNotReady("Model not found. Run: python -m ml.train")
    saved = joblib.load(MODEL_FILE)
    if "seasonal_shift" not in saved:
        raise ModelNotReady("Model is incomplete. Run: python -m ml.predict")
    return saved


def predict_one(customer: CustomerFeatures) -> dict:
    saved = load_model()
    values = customer.model_dump()
    gap = values["avg_gap_days"]
    values["recency_vs_usual_gap"] = values["recency_days"] / gap if gap else None
    row = pd.DataFrame([values])[saved["features"]].astype(float)

    raw = saved["model"].predict_proba(row)[:, 1]
    probability = float(apply_shift(raw, saved["seasonal_shift"])[0])

    limits = get_risk_limits()
    if probability >= limits["high"]:
        risk_level = "high"
    elif probability >= limits["medium"]:
        risk_level = "medium"
    else:
        risk_level = "low"

    contributions = shap.TreeExplainer(saved["model"]).shap_values(row)[0]
    explanation = sorted(
        ({"feature_name": name, "shap_value": float(value)}
         for name, value in zip(saved["features"], contributions)),
        key=lambda item: abs(item["shap_value"]),
        reverse=True,
    )
    return {
        "churn_probability": round(probability, 4),
        "risk_level": risk_level,
        "explanation": explanation,
    }
