"""The models we compare. Each function returns a fresh, untrained model."""

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from xgboost import XGBClassifier


def fill_missing() -> SimpleImputer:
    """One-time buyers have no usual gap between orders.

    Fill the blank with the median, and add a column that says it was blank.
    """
    return SimpleImputer(strategy="median", add_indicator=True)


def shrink_large_values(values):
    """Reduce the pull of very large numbers. Net spend below zero becomes zero."""
    return np.log1p(np.clip(values, 0, None))


def logistic_regression():
    return make_pipeline(
        fill_missing(),
        FunctionTransformer(shrink_large_values),
        StandardScaler(),
        LogisticRegression(alpha=3.3, max_iter=2000),
    )


def random_forest():
    return make_pipeline(
        fill_missing(),
        RandomForestClassifier(
            n_estimators=400, min_samples_leaf=20, n_jobs=-1, random_state=0
        ),
    )


def xgboost():
    # XGBoost handles missing values by itself.
    return XGBClassifier(
        n_estimators=250,
        max_depth=3,
        learning_rate=0.04,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=10,
        random_state=0,
    )


MODELS = {
    "Logistic Regression": logistic_regression,
    "Random Forest": random_forest,
    "XGBoost": xgboost,
}
