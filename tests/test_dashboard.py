"""Tests for the plain-English descriptions on the dashboard."""

import sys

import pytest

from etl.config import PROJECT_DIR
from ml.features import FEATURE_COLUMNS

sys.path.append(str(PROJECT_DIR / "dashboard"))
from labels import describe  # noqa: E402


@pytest.mark.parametrize("feature", FEATURE_COLUMNS)
def test_every_feature_has_a_description(feature):
    text = describe(feature, "1.00")
    assert feature not in text
    assert "{" not in text


@pytest.mark.parametrize("missing", [None, float("nan")])
def test_one_time_buyers_are_described_in_words(missing):
    assert describe("avg_gap_days", missing) == "Ordered on only one day, so no usual gap"
    assert "nan" not in describe("recency_vs_usual_gap", missing)
