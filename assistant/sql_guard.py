"""Check every query the AI writes before it reaches the database.

This is the second layer of protection. The first is the database account,
which can only read the approved tables.
"""

import sqlglot
from sqlglot import exp

APPROVED_TABLES = {
    "ai_orders", "ai_monthly_sales", "ai_product_sales", "ai_churn",
    "ai_churn_by_segment", "ai_customer_scores", "ai_score_reasons",
}
MAX_ROWS = 100

# Functions that can waste time, read files or reveal details of the server.
BLOCKED_FUNCTIONS = {
    "sleep", "benchmark", "load_file", "get_lock", "release_lock", "version",
    "user", "current_user", "session_user", "system_user", "database", "schema",
    "connection_id", "master_pos_wait", "source_pos_wait",
}


class UnsafeQuery(Exception):
    """The query is not allowed. The message says why."""


def check_query(sql: str) -> str:
    """Return a safe version of the query, or raise UnsafeQuery."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="mysql") if s is not None]
    except sqlglot.errors.SqlglotError as error:
        raise UnsafeQuery("The query could not be understood.") from error

    if len(statements) != 1:
        raise UnsafeQuery("Only one statement is allowed.")
    query = statements[0]
    if not isinstance(query, (exp.Select, exp.SetOperation)):
        raise UnsafeQuery("Only SELECT queries are allowed.")
    if query.find(exp.Into, exp.Lock):
        raise UnsafeQuery("The query may only read data.")
    if query.find(exp.Parameter, exp.SessionParameter):
        raise UnsafeQuery("Variables are not allowed.")

    check_functions(query)
    check_tables(query)
    # Comments are removed, because MySQL can run code hidden in some of them.
    return limit_rows(query).sql(dialect="mysql", comments=False)


def check_functions(query: exp.Expression) -> None:
    for function in query.find_all(exp.Func):
        # Look at the name as MySQL will see it. VERSION() and DATABASE() are
        # renamed inside sqlglot, so checking its own names would miss them.
        name = function.sql(dialect="mysql").split("(")[0].strip().lower()
        if name in BLOCKED_FUNCTIONS:
            raise UnsafeQuery(f"The function {name.upper()} is not allowed.")


def check_tables(query: exp.Expression) -> None:
    # Names given inside the query itself, as in WITH totals AS (...).
    temporary = {cte.alias.lower() for cte in query.find_all(exp.CTE)}
    used = list(query.find_all(exp.Table))
    if not used:
        raise UnsafeQuery("The query does not read any table.")
    for table in used:
        if table.db or table.catalog:
            raise UnsafeQuery("Database names are not allowed in queries.")
        name = table.name.lower()
        if name not in APPROVED_TABLES and name not in temporary:
            raise UnsafeQuery(f"The table {table.name} is not available.")


def limit_rows(query: exp.Expression) -> exp.Expression:
    """Make sure the result can never be longer than MAX_ROWS."""
    limit = query.args.get("limit")
    if limit is not None and isinstance(limit.expression, exp.Literal):
        if int(limit.expression.this) <= MAX_ROWS:
            return query
    return query.limit(MAX_ROWS)
