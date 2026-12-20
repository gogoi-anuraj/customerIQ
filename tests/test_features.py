"""Tests that features are correct and never use the future."""

import pandas as pd
import pytest

from ml.features import features_for_cutoff
from ml.splits import FINAL_TEST_CUTOFF, LABEL_DAYS, VALIDATION_CUTOFFS, split

CUTOFF = "2000-05-31"


@pytest.fixture
def history(add_order):
    add_order("2000-03-02", amount=100)
    add_order("2000-04-01", amount=200)                              # 30 days later
    add_order("2000-05-21", amount=300)                              # 50 days later
    add_order("2000-05-22", amount=50, invoice_type="cancellation")


def test_features_match_hand_calculation(cursor, history):
    row = features_for_cutoff(cursor, CUTOFF).iloc[0]
    assert row["recency_days"] == 10
    assert row["tenure_days"] == 90
    assert row["purchase_days_180d"] == 3
    assert row["avg_gap_days"] == 40
    assert row["recency_vs_usual_gap"] == 0.25
    assert row["net_spend_180d"] == 550
    assert row["avg_order_value_180d"] == 200
    assert row["cancellations_180d"] == 1
    assert row["is_uk"] == 0


def test_future_orders_do_not_change_features(cursor, history, add_order):
    before = features_for_cutoff(cursor, CUTOFF)
    add_order("2000-06-01", amount=9999)
    add_order("2000-06-15", amount=9999, invoice_type="cancellation")
    after = features_for_cutoff(cursor, CUTOFF)
    pd.testing.assert_frame_equal(before, after)


def test_manual_refund_reduces_spend_but_is_not_an_order(cursor, history, add_order):
    before = features_for_cutoff(cursor, CUTOFF).iloc[0]
    add_order("2000-05-25", amount=250, invoice_type="cancellation", stock_code="M")
    add_order("2000-05-26", amount=20, stock_code="M")
    after = features_for_cutoff(cursor, CUTOFF).iloc[0]
    assert after["net_spend_180d"] == before["net_spend_180d"] - 230
    for feature in ["recency_days", "purchase_days_180d", "cancellations_180d"]:
        assert after[feature] == before[feature]


def test_one_time_buyer_has_no_usual_gap(cursor, add_order):
    add_order("2000-05-01")
    row = features_for_cutoff(cursor, CUTOFF).iloc[0]
    assert pd.isna(row["avg_gap_days"])


@pytest.mark.parametrize("cutoff", VALIDATION_CUTOFFS + [FINAL_TEST_CUTOFF])
def test_training_labels_are_known_before_evaluation(cutoff):
    dates = pd.date_range("2010-05-31", "2011-08-31", freq="ME")
    train, evaluate = split(pd.DataFrame({"cutoff_date": dates}), cutoff)
    label_known = train["cutoff_date"].max() + pd.Timedelta(days=LABEL_DAYS)
    assert label_known <= pd.Timestamp(cutoff)
    assert evaluate["cutoff_date"].tolist() == [pd.Timestamp(cutoff)]
