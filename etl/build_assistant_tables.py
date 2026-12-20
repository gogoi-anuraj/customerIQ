"""Step 11: build the tables and views the assistant may read.

Safe to run more than once. Run it after python -m ml.predict.

Run from the project folder:  python -m etl.build_assistant_tables
"""

from etl.config import PROJECT_DIR, get_engine
from etl.load import run_sql_file

SQL_FILE = PROJECT_DIR / "database" / "assistant_tables.sql"
NAMES = [
    "ai_orders", "ai_monthly_sales", "ai_product_sales", "ai_churn",
    "ai_churn_by_segment", "ai_customer_scores", "ai_score_reasons",
]


def main() -> None:
    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            run_sql_file(cursor, SQL_FILE)
            connection.commit()
            for name in NAMES:
                cursor.execute(f"SELECT COUNT(*) FROM {name}")
                print(f"{name:<22}{cursor.fetchone()[0]:>9,} rows")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
