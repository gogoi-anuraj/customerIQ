"""Step 3: create the MySQL tables and load the cleaned data.

Safe to run more than once: existing rows are updated, not duplicated.

Run from the project folder:  python -m etl.load
"""

import pandas as pd

from etl.config import PROCESSED_DIR, PROJECT_DIR, TABLES, get_engine

SCHEMA_FILE = PROJECT_DIR / "database" / "schema.sql"
BATCH_SIZE = 10_000


def run_sql_file(cursor, path) -> None:
    """Run each statement in a .sql file."""
    text = path.read_text(encoding="utf-8")
    without_comments = "\n".join(line.split("--")[0] for line in text.splitlines())
    for statement in without_comments.split(";"):
        if statement.strip():
            cursor.execute(statement)


def insert_statement(table: str, columns: list[str]) -> str:
    """Insert new rows, and update any row whose primary key already exists."""
    names = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    updates = ", ".join(f"{column} = VALUES({column})" for column in columns)
    return (
        f"INSERT INTO {table} ({names}) VALUES ({placeholders}) "
        f"ON DUPLICATE KEY UPDATE {updates}"
    )


def load_table(cursor, table: str) -> None:
    data = pd.read_parquet(PROCESSED_DIR / f"{table}.parquet")
    # MySQL needs None for missing values, not NaN or NA.
    data = data.astype(object).where(data.notna(), None)
    statement = insert_statement(table, list(data.columns))

    for start in range(0, len(data), BATCH_SIZE):
        batch = data.iloc[start : start + BATCH_SIZE]
        cursor.executemany(statement, batch.values.tolist())
        print(f"\r{table:<14} {start + len(batch):>10,} rows", end="", flush=True)
    print()


def main() -> None:
    missing = [t for t in TABLES if not (PROCESSED_DIR / f"{t}.parquet").exists()]
    if missing:
        raise SystemExit("Cleaned data not found. Run: python -m etl.clean")

    connection = get_engine().raw_connection()
    try:
        with connection.cursor() as cursor:
            run_sql_file(cursor, SCHEMA_FILE)
            for table in TABLES:
                load_table(cursor, table)
        # Nothing is saved until every table has loaded without an error.
        connection.commit()
    finally:
        connection.close()
    print("Load complete.")


if __name__ == "__main__":
    main()
