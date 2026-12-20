"""Step 5: build churn labels for 16 month-end cutoff dates.

Safe to run more than once.

Run from the project folder:  python -m etl.build_labels
"""

import pandas as pd

from etl.config import PROJECT_DIR, get_engine
from etl.load import run_sql_file

DATABASE_DIR = PROJECT_DIR / "database"

# Earlier dates lack 180 days of history. Later dates lack 90 days of outcome.
FIRST_CUTOFF = "2010-05-31"
LAST_CUTOFF = "2011-08-31"

# Active customers and churn rate measured when the project was planned.
EXPECTED = {
    "2010-05-31": (2652, 0.500),
    "2010-08-31": (2822, 0.380),
    "2010-11-30": (3465, 0.620),
    "2011-02-28": (3338, 0.576),
    "2011-05-31": (2658, 0.500),
    "2011-08-31": (2768, 0.393),
}


def month_ends() -> list[str]:
    dates = pd.date_range(FIRST_CUTOFF, LAST_CUTOFF, freq="ME")
    return [date.strftime("%Y-%m-%d") for date in dates]


def label_cutoff(cursor, cutoff: str) -> None:
    """Fill churn_labels for one cutoff date."""
    cursor.execute("SET @cutoff = DATE(%s)", (cutoff,))
    run_sql_file(cursor, DATABASE_DIR / "churn_labels.sql")


def main() -> None:
    failures = 0
    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            run_sql_file(cursor, DATABASE_DIR / "views.sql")
            for cutoff in month_ends():
                label_cutoff(cursor, cutoff)
                print(f"Labelled {cutoff}")
            connection.commit()

            cursor.execute(
                "SELECT cutoff_date, active_customers, churn_rate "
                "FROM v_churn_by_month ORDER BY cutoff_date"
            )
            print(f"\n{'Cutoff':<12}{'Active':>8}{'Churn':>8}   Matches plan")
            for cutoff, active, rate in cursor.fetchall():
                expected = EXPECTED.get(str(cutoff))
                note = ""
                if expected:
                    matches = active == expected[0] and abs(float(rate) - expected[1]) < 0.001
                    failures += not matches
                    note = "yes" if matches else f"NO, expected {expected}"
                print(f"{cutoff!s:<12}{active:>8,}{float(rate):>8.1%}   {note}")
    finally:
        connection.close()

    if failures:
        raise SystemExit(f"\n{failures} cutoff(s) do not match the plan.")
    print("\nLabels complete.")


if __name__ == "__main__":
    main()
