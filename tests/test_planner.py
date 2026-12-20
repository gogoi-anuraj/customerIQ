"""Tests for the seasonal adjustment, risk levels and retention planner."""

import numpy as np
import pandas as pd
import pytest

from ml.predict import risk_levels
from ml.seasonal import adjust, last_year_rate
from retention.planner import Assumptions, make_plan


def test_adjust_matches_target_and_keeps_order():
    before = np.array([0.1, 0.4, 0.5, 0.9])
    after = adjust(before, 0.3)
    assert after.mean() == pytest.approx(0.3)
    assert list(np.argsort(after)) == list(np.argsort(before))


def test_last_year_rate_uses_same_month_end():
    data = pd.DataFrame({
        "cutoff_date": pd.to_datetime(["2010-08-31", "2010-08-31", "2010-09-30"]),
        "is_churn": [1, 0, 1],
    })
    assert last_year_rate(data, "2011-08-31") == 0.5
    with pytest.raises(ValueError):
        last_year_rate(data, "2011-05-31")


def test_risk_levels_have_the_right_sizes():
    levels = risk_levels(pd.Series(np.linspace(0, 1, 100)))
    assert levels.value_counts().to_dict() == {"low": 50, "medium": 30, "high": 20}
    assert levels.iloc[-1] == "high"


@pytest.fixture
def customers():
    return pd.DataFrame({
        "customer_id": [1, 2, 3, 4],
        "churn_probability": [0.9, 0.5, 0.1, 0.9],
        "net_spend_180d": [1000.0, 4000.0, 4000.0, 10.0],
    })


def test_plan_combines_risk_and_value(customers):
    plan = make_plan(customers, max_contacts=10)
    assert plan["customer_id"].tolist() == [2, 1, 3]  # customer 4 is not worth the cost


def test_expected_value_by_hand(customers):
    no_cost = Assumptions(contact_cost=0, success_rate=0.1, gross_margin=0.4)
    plan = make_plan(customers, 10, no_cost).set_index("customer_id")
    assert plan.loc[1, "value_90d"] == pytest.approx(200)      # 1000 / 2 * 0.4
    assert plan.loc[1, "expected_value"] == pytest.approx(18)  # 0.9 * 0.1 * 200


def test_plan_respects_the_contact_limit(customers):
    assert len(make_plan(customers, max_contacts=2)) == 2
