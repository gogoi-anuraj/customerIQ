"""Tests for the churn rule, using a made-up customer. See conftest.py."""

import pytest

from etl.build_labels import label_cutoff

CUTOFF = "2000-05-31"


@pytest.fixture
def get_label(cursor):
    def get():
        label_cutoff(cursor, CUTOFF)
        cursor.execute("SELECT is_churn FROM churn_labels WHERE customer_id = 1")
        row = cursor.fetchone()
        return None if row is None else bool(row[0])

    return get


def test_no_later_order_is_churn(add_order, get_label):
    add_order("2000-05-01")
    assert get_label() is True


def test_order_on_day_90_is_not_churn(add_order, get_label):
    add_order("2000-05-01")
    add_order("2000-08-29")
    assert get_label() is False


def test_order_on_day_91_is_churn(add_order, get_label):
    add_order("2000-05-01")
    add_order("2000-08-30")
    assert get_label() is True


def test_cancellation_is_not_an_order(add_order, get_label):
    add_order("2000-05-01")
    add_order("2000-06-10", invoice_type="cancellation")
    assert get_label() is True


def test_order_on_the_cutoff_date_counts_as_before(add_order, get_label):
    add_order(CUTOFF)
    assert get_label() is True


def test_inactive_customer_gets_no_label(add_order, get_label):
    add_order("1999-11-01")
    assert get_label() is None
