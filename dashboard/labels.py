"""Colours and plain-English names used on every page."""

BLUE, ORANGE, RED, GREY = "#257de0", "#f47230", "#ec4647", "#c2c2c2"

SEGMENTS = ["Loyal, high value", "Good but cooling", "Recent, small", "Fading, low value"]
RISK_LEVELS = ["high", "medium", "low"]

# Feature name -> how to describe it, with {} for the value.
FEATURES = {
    "recency_days": "Last order {:,.0f} days ago",
    "tenure_days": "Customer for {:,.0f} days (counted up to 365)",
    "purchase_days_180d": "Days with an order in the last 180: {:,.0f}",
    "purchase_days_90d": "Days with an order in the last 90: {:,.0f}",
    "avg_gap_days": "Usually {:,.0f} days between orders",
    "recency_vs_usual_gap": "Current silence is {:.1f}x the usual gap",
    "net_spend_180d": "Spent £{:,.0f} in the last 180 days",
    "avg_order_value_180d": "Average order of £{:,.0f}",
    "avg_products_180d": "About {:,.0f} different products per order",
    "cancellations_180d": "Cancellations in the last 180 days: {:,.0f}",
}
MISSING = {
    "avg_gap_days": "Ordered on only one day, so no usual gap",
    "recency_vs_usual_gap": "No usual gap to compare with",
}


def describe(feature: str, value) -> str:
    if feature == "is_uk":
        return "Based in the UK" if float(value) == 1 else "Based outside the UK"
    if value is None or value != value:  # nan is the only value not equal to itself
        return MISSING.get(feature, feature)
    return FEATURES[feature].format(float(value))
