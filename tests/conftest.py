"""Shared setup for tests that need MySQL.

The made-up orders are dated in the year 2000, far from the real data, and are
undone after each test. Nothing is saved.
"""

import pytest

from etl.config import get_engine


@pytest.fixture
def cursor():
    try:
        connection = get_engine().raw_connection()
    except (Exception, SystemExit) as error:
        pytest.skip(f"MySQL is not available: {error}")
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO products (stock_code, description, is_product) "
                "VALUES ('00000TEST', 'Test product', TRUE)"
            )
            # Manual corrections use the code M. It already exists in the real data.
            cursor.execute(
                "INSERT IGNORE INTO products (stock_code, description, is_product) "
                "VALUES ('M', 'Manual', FALSE)"
            )
            cursor.execute(
                "INSERT INTO customers (customer_id, country) VALUES (1, 'Testland')"
            )
            yield cursor
    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def add_order(cursor):
    """Give test customer 1 an order worth the given amount."""
    added = []

    def add(date, amount=5, invoice_type="sale", stock_code="00000TEST"):
        invoice_no = f"T{len(added)}"
        added.append(invoice_no)
        quantity = -1 if invoice_type == "cancellation" else 1
        cursor.execute(
            "INSERT INTO invoices (invoice_no, customer_id, invoiced_at, invoice_type) "
            "VALUES (%s, 1, %s, %s)",
            (invoice_no, date, invoice_type),
        )
        cursor.execute(
            "INSERT INTO invoice_lines (invoice_no, line_no, stock_code, quantity, unit_price) "
            "VALUES (%s, 1, %s, %s, %s)",
            (invoice_no, stock_code, quantity, amount),
        )

    return add
