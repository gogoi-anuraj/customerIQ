"""Run approved queries with the read-only account."""

from functools import lru_cache

import pandas as pd
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from assistant.sql_guard import check_query
from etl.config import get_assistant_engine

TIME_LIMIT_MS = 5_000
TIMEOUT_CODES = {1317, 3024}


class QueryFailed(Exception):
    """The query was allowed, but MySQL could not run it."""


class QueryTimeout(QueryFailed):
    """The query took too long."""


@lru_cache
def engine() -> Engine:
    return get_assistant_engine()


def run_safely(sql: str) -> tuple[str, pd.DataFrame]:
    """Check the query, run it, and return the query that ran with its result."""
    safe_sql = check_query(sql)
    try:
        with engine().connect() as connection:
            connection.execute(text(f"SET SESSION max_execution_time = {TIME_LIMIT_MS}"))
            # Send the query exactly as it is, so that % and : are not treated as placeholders.
            result = connection.execution_options(no_parameters=True).exec_driver_sql(safe_sql)
            return safe_sql, pd.DataFrame(result.fetchall(), columns=list(result.keys()))
    except SQLAlchemyError as error:
        original = getattr(error, "orig", None)
        code = original.args[0] if original is not None and original.args else None
        message = str(original.args[1]) if code and len(original.args) > 1 else "Unknown error"
        if code in TIMEOUT_CODES:
            raise QueryTimeout("The query took longer than 5 seconds.") from error
        raise QueryFailed(message) from error
