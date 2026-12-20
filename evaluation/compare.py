"""Decide whether a query result gives the same answer as the expected one.

Two correct queries can look different: other column names, an extra column, a
rate of 0.38 or 38, a month as 2010-11-01 or 2010-11. These are all accepted.
A wrong number, a missing row or an extra row is not.
"""

import datetime as dt
import math
from decimal import Decimal

import pandas as pd


def is_whole(value) -> bool:
    """Counts and customer IDs, as opposed to money and rates."""
    if isinstance(value, Decimal):
        return value.as_tuple().exponent >= 0
    return isinstance(value, int)


def same_number(expected, actual: float) -> bool:
    if is_whole(expected):
        return float(expected) == actual
    expected = float(expected)
    if abs(expected) <= 1:
        # A rate, rounded to a whole percent or better, as 0.38 or as 38.
        return abs(expected - actual) <= 0.005 or abs(expected * 100 - actual) <= 0.5
    # Money, rounded to the nearest pound or better.
    return math.isclose(expected, actual, abs_tol=0.51)


def same_value(expected, actual) -> bool:
    if actual is None or actual is pd.NaT:
        return False
    if isinstance(expected, dt.date):
        text = str(actual).strip()
        options = {expected.isoformat(), f"{expected:%Y-%m}", f"{expected:%B %Y}", f"{expected:%b %Y}"}
        return text in options or text.startswith(expected.isoformat())
    if isinstance(expected, (int, float, Decimal)):
        try:
            return same_number(expected, float(actual))
        except (TypeError, ValueError):
            return False
    return str(expected).strip().lower() == str(actual).strip().lower()


def row_matches(expected: tuple, actual: tuple) -> bool:
    """Every expected value must appear somewhere in the row."""
    return all(any(same_value(e, a) for a in actual) for e in expected)


def results_match(expected: pd.DataFrame, actual: pd.DataFrame, match: str) -> bool:
    wanted = list(expected.itertuples(index=False, name=None))
    found = list(actual.itertuples(index=False, name=None))

    if match == "contains":
        everything = tuple(value for row in found for value in row)
        return all(row_matches(row, everything) for row in wanted)

    if len(wanted) != len(found):
        return False
    remaining = list(found)
    for row in wanted:
        hit = next((i for i, other in enumerate(remaining) if row_matches(row, other)), None)
        if hit is None:
            return False
        remaining.pop(hit)
    return True
