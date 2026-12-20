"""Customer segments from simple rules, with no machine learning.

We use these to check whether K-Means is worth having.
"""

import numpy as np
import pandas as pd

RECENT_DAYS = 45
QUIET_DAYS = 60
GOOD_SPEND = 1_000
LOW_SPEND = 500
REGULAR_DAYS = 4


def assign_rule_segments(customers: pd.DataFrame) -> pd.Series:
    recency = customers["recency_days"]
    spend = customers["net_spend_180d"]
    orders = customers["purchase_days_180d"]

    # The first rule that matches wins.
    rules = [
        (recency <= RECENT_DAYS) & (spend >= GOOD_SPEND) & (orders >= REGULAR_DAYS),
        (recency > QUIET_DAYS) & (spend < LOW_SPEND),
        (recency <= RECENT_DAYS) & (spend < GOOD_SPEND),
    ]
    names = ["Loyal, high value", "Fading, low value", "Recent, small"]
    segments = np.select(rules, names, default="Good but cooling")
    return pd.Series(segments, index=customers.index)
