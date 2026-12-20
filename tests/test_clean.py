"""Tests for the cleaning rules. Run with:  pytest"""

import pandas as pd
import pytest

from etl.clean import build_tables


def make_sheet(rows):
    columns = [
        "invoice_no", "stock_code", "description", "quantity",
        "invoiced_at", "unit_price", "customer_id", "country",
    ]
    sheet = pd.DataFrame(rows, columns=columns)
    sheet["invoiced_at"] = pd.to_datetime(sheet["invoiced_at"])
    return sheet


@pytest.fixture
def tables():
    earlier = make_sheet([
        ["489434", "85123a", "HEART HOLDER", 6, "2009-12-01 07:45", 2.55, 1001, "France"],
        ["489434", "85123A", "HEART HOLDER", 6, "2009-12-01 07:45", 2.55, 1001, "France"],
        ["489435", "POST", "POSTAGE", 1, "2009-12-02 09:00", 18.0, None, "France"],
        # This invoice is also in the later sheet.
        ["536365", "22423", "CAKESTAND", 1, "2010-12-01 08:26", 12.75, 1002, "Spain"],
    ])
    later = make_sheet([
        ["536365", "22423", "CAKESTAND", 1, "2010-12-01 08:26", 12.75, 1002, "Spain"],
        ["C536400", "85123A", "wrong text", -2, "2010-12-03 10:00", 2.55, 1001, "Germany"],
        ["A563185", "B", "Adjust bad debt", 1, "2011-08-12 14:50", 11062.06, None, "Spain"],
    ])
    return build_tables([earlier, later])


def test_overlapping_days_are_counted_once(tables):
    lines = tables["invoice_lines"]
    assert (lines["invoice_no"] == "536365").sum() == 1
    assert len(lines) == 6


def test_stock_codes_ignore_case(tables):
    codes = tables["products"]["stock_code"].tolist()
    assert codes.count("85123A") == 1
    assert "85123a" not in codes


def test_most_common_description_is_used(tables):
    products = tables["products"].set_index("stock_code")
    assert products.loc["85123A", "description"] == "HEART HOLDER"


def test_fees_are_not_products(tables):
    products = tables["products"].set_index("stock_code")
    assert products.loc["22423", "is_product"]
    assert not products.loc["POST", "is_product"]


def test_invoice_types(tables):
    types = tables["invoices"].set_index("invoice_no")["invoice_type"]
    assert types["489434"] == "sale"
    assert types["C536400"] == "cancellation"
    assert types["A563185"] == "adjustment"


def test_missing_customers_stay_missing(tables):
    customers = tables["invoices"].set_index("invoice_no")["customer_id"]
    assert pd.isna(customers["489435"])
    assert len(tables["customers"]) == 2


def test_latest_country_is_used(tables):
    customers = tables["customers"].set_index("customer_id")
    assert customers.loc[1001, "country"] == "Germany"


def test_repeated_lines_are_kept_and_numbered(tables):
    lines = tables["invoice_lines"]
    assert lines.loc[lines["invoice_no"] == "489434", "line_no"].tolist() == [1, 2]
