"""Every database query the API uses."""

from functools import lru_cache

import pandas as pd
from sqlalchemy import Engine, text

from etl.config import get_engine

# The app shows the business as it looked on this date.
AS_OF = "2011-08-31"
LAST_YEAR = "2010-08-31"
# The latest cutoff whose 90-day outcome was already known on AS_OF.
LAST_KNOWN_CUTOFF = "2011-05-31"


@lru_cache
def engine() -> Engine:
    """One shared connection pool for the whole API."""
    return get_engine()


def run_query(sql: str, **values) -> pd.DataFrame:
    """Run a query. Values are sent separately from the SQL, which prevents SQL injection."""
    with engine().connect() as connection:
        return pd.read_sql(text(sql), connection, params=values)


def to_records(table: pd.DataFrame) -> list[dict]:
    """Turn a table into a list of rows, with None for missing values."""
    return table.astype(object).where(table.notna(), None).to_dict("records")


def get_customers(search: str | None, risk_level: str | None, segment: str | None,
                  limit: int) -> pd.DataFrame:
    return run_query(
        """
        SELECT customer_id, country, segment_name, risk_level,
               churn_probability, net_spend_180d
        FROM v_scored_customers
        WHERE (:search IS NULL OR CAST(customer_id AS CHAR) LIKE CONCAT(:search, '%'))
          AND (:risk_level IS NULL OR risk_level = :risk_level)
          AND (:segment IS NULL OR segment_name = :segment)
        ORDER BY churn_probability DESC, customer_id
        LIMIT :limit
        """,
        search=search, risk_level=risk_level, segment=segment, limit=limit,
    )


def get_customer(customer_id: int) -> dict | None:
    rows = run_query(
        """
        SELECT c.customer_id, c.country,
               MIN(o.order_date) AS first_order, MAX(o.order_date) AS last_order,
               COUNT(DISTINCT o.order_date) AS days_with_orders
        FROM customers c
        JOIN v_customer_orders o ON o.customer_id = c.customer_id
        WHERE c.customer_id = :customer_id
          AND o.invoice_type = 'sale'
          AND o.order_date <= :as_of
        GROUP BY c.customer_id, c.country
        """,
        customer_id=customer_id, as_of=AS_OF,
    )
    return to_records(rows)[0] if len(rows) else None


def get_orders(customer_id: int) -> pd.DataFrame:
    return run_query(
        """
        SELECT order_date, invoice_no, invoice_type, amount, n_products
        FROM v_customer_orders
        WHERE customer_id = :customer_id AND order_date <= :as_of
        ORDER BY order_date DESC, invoice_no DESC
        """,
        customer_id=customer_id, as_of=AS_OF,
    )


def get_prediction(customer_id: int) -> dict | None:
    rows = run_query(
        "SELECT * FROM v_scored_customers WHERE customer_id = :customer_id",
        customer_id=customer_id,
    )
    return to_records(rows)[0] if len(rows) else None


def get_explanation(prediction_id: int) -> pd.DataFrame:
    return run_query(
        """
        SELECT feature_name, feature_value, shap_value
        FROM prediction_explanations
        WHERE prediction_id = :prediction_id
        ORDER BY ABS(shap_value) DESC
        """,
        prediction_id=prediction_id,
    )


def get_risk_limits() -> dict:
    """The lowest probability in the high and medium groups."""
    rows = run_query(
        "SELECT risk_level, MIN(churn_probability) AS lowest "
        "FROM v_scored_customers GROUP BY risk_level"
    )
    return dict(zip(rows["risk_level"], rows["lowest"].astype(float)))


def get_monthly_sales() -> pd.DataFrame:
    return run_query(
        """
        SELECT month_start, net_sales_all AS net_sales, known_customers
        FROM v_monthly_sales
        WHERE month_start <= :as_of
        ORDER BY month_start
        """,
        as_of=AS_OF,
    )


def get_monthly_churn() -> pd.DataFrame:
    return run_query(
        """
        SELECT cutoff_date, active_customers, churned_customers, churn_rate
        FROM v_churn_by_month
        WHERE cutoff_date <= :last_known
        ORDER BY cutoff_date
        """,
        last_known=LAST_KNOWN_CUTOFF,
    )


def get_segments() -> pd.DataFrame:
    return run_query(
        """
        SELECT segment_name,
               COUNT(*)                   AS customers,
               SUM(net_spend_180d)        AS net_spend_180d,
               AVG(churn_probability)     AS average_churn_probability,
               SUM(risk_level = 'high')   AS high_risk_customers
        FROM v_scored_customers
        GROUP BY segment_name
        ORDER BY net_spend_180d DESC
        """
    )


def get_active_customers() -> dict:
    rows = run_query(
        """
        SELECT cutoff_date, COUNT(*) AS customers
        FROM customer_segments
        WHERE segment_version = 'kmeans_v1' AND cutoff_date IN (:now, :last_year)
        GROUP BY cutoff_date
        """,
        now=AS_OF, last_year=LAST_YEAR,
    )
    counts = {str(date): int(n) for date, n in zip(rows["cutoff_date"], rows["customers"])}
    return {"now": counts.get(AS_OF, 0), "last_year": counts.get(LAST_YEAR, 0)}


def get_planning_data() -> pd.DataFrame:
    """All scored customers, with what happened to them afterwards."""
    rows = run_query(
        """
        SELECT v.customer_id, v.country, v.segment_name, v.risk_level,
               v.churn_probability, v.net_spend_180d, l.is_churn
        FROM v_scored_customers v
        JOIN churn_labels l ON l.customer_id = v.customer_id
                           AND l.cutoff_date = v.cutoff_date
        """
    )
    columns = ["churn_probability", "net_spend_180d", "is_churn"]
    rows[columns] = rows[columns].astype(float)
    return rows
