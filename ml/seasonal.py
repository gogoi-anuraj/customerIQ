"""Correct churn probabilities for the time of year.

The model ranks customers well in every season, but its average prediction can
be too high or too low. We shift every prediction by the same amount, so that
the average matches the churn rate in the same month last year. The order of
the customers does not change.
"""

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.special import expit, logit


def last_year_rate(data: pd.DataFrame, cutoff) -> float:
    """Churn rate for the same month-end one year earlier."""
    earlier = pd.Timestamp(cutoff) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)
    rows = data[data["cutoff_date"] == earlier]
    if rows.empty:
        raise ValueError(f"No labels for {earlier:%Y-%m-%d}")
    return float(rows["is_churn"].mean())


def apply_shift(probabilities, shift: float) -> np.ndarray:
    """Move every probability by the same amount, on the log-odds scale."""
    return expit(logit(np.clip(probabilities, 1e-6, 1 - 1e-6)) + shift)


def find_shift(probabilities, target_rate: float) -> float:
    """The shift that makes the average probability equal target_rate."""
    return brentq(
        lambda shift: apply_shift(probabilities, shift).mean() - target_rate, -20, 20
    )


def adjust(probabilities, target_rate: float) -> np.ndarray:
    """Shift the probabilities so that their average equals target_rate."""
    return apply_shift(probabilities, find_shift(probabilities, target_rate))
