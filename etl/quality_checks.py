"""Step 4: check that the loaded data is correct.

Run from the project folder:  python -m etl.quality_checks
"""

from sqlalchemy import text

from etl.config import get_engine

# Each query counts problems, so every result should be 0.
PROBLEM_QUERIES = {
    "Sales with a cancellation number": """
        SELECT COUNT(*) FROM invoices
        WHERE invoice_type = 'sale' AND invoice_no LIKE 'C%'
    """,
    "Invoices with no lines": """
        SELECT COUNT(*) FROM invoices i
        LEFT JOIN invoice_lines l ON l.invoice_no = i.invoice_no
        WHERE l.invoice_no IS NULL
    """,
    "Invoices outside the expected dates": """
        SELECT COUNT(*) FROM invoices
        WHERE invoiced_at < '2009-12-01' OR invoiced_at >= '2011-12-10'
    """,
    "Customer sales with a negative price": """
        SELECT COUNT(*) FROM invoice_lines l
        JOIN invoices i ON i.invoice_no = l.invoice_no
        WHERE i.invoice_type = 'sale'
          AND i.customer_id IS NOT NULL
          AND l.unit_price < 0
    """,
}

# Values measured when the project was planned.
EXPECTED_VALUES = {
    "Customers": ("SELECT COUNT(*) FROM customers", 5_942),
    "Products and fee codes": ("SELECT COUNT(*) FROM products", 5_131),
    "Invoices": ("SELECT COUNT(*) FROM invoices", 53_628),
    "Invoice lines": ("SELECT COUNT(*) FROM invoice_lines", 1_044_848),
    "Net sales to known customers (GBP)": (
        "SELECT ROUND(SUM(amount)) FROM v_customer_orders",
        16_213_806,
    ),
}


def main() -> None:
    failures = 0

    with get_engine().connect() as connection:
        print("Problems found (should all be 0)")
        for name, query in PROBLEM_QUERIES.items():
            count = connection.execute(text(query)).scalar()
            passed = count == 0
            failures += not passed
            print(f"  {'PASS' if passed else 'FAIL'}  {name}: {count:,}")

        print("\nTotals compared with the project plan")
        for name, (query, expected) in EXPECTED_VALUES.items():
            actual = int(connection.execute(text(query)).scalar() or 0)
            passed = actual == expected
            failures += not passed
            note = "" if passed else f" (expected {expected:,})"
            print(f"  {'PASS' if passed else 'FAIL'}  {name}: {actual:,}{note}")

    if failures:
        raise SystemExit(f"\n{failures} check(s) failed.")
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
