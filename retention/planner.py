"""Choose which customers to contact, by combining churn risk with value."""

from dataclasses import dataclass

import pandas as pd


@dataclass
class Assumptions:
    """Business guesses, not facts from the data. Change them to suit."""

    contact_cost: float = 5.0    # pounds per customer contacted
    success_rate: float = 0.10   # share of churning customers won back by contact
    gross_margin: float = 0.40   # profit as a share of sales


def capped_spend(net_spend: pd.Series) -> pd.Series:
    """Limit extreme customers, so one huge buyer does not decide everything."""
    return net_spend.clip(lower=0, upper=net_spend.quantile(0.99))


def make_plan(
    customers: pd.DataFrame,
    max_contacts: int,
    assumptions: Assumptions | None = None,
) -> pd.DataFrame:
    """Rank customers by expected value and return the best ones to contact.

    Needs the columns customer_id, churn_probability and net_spend_180d.
    Customers who are expected to cost more than they bring are left out.
    """
    assumptions = assumptions or Assumptions()
    plan = customers.copy()

    # Half of 180 days of spend is about 90 days, the period we predict.
    plan["value_90d"] = capped_spend(plan["net_spend_180d"]) / 2 * assumptions.gross_margin
    plan["expected_value"] = (
        plan["churn_probability"] * assumptions.success_rate * plan["value_90d"]
        - assumptions.contact_cost
    )
    worthwhile = plan[plan["expected_value"] > 0]
    return worthwhile.sort_values("expected_value", ascending=False).head(max_contacts)
