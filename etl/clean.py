"""Step 2: clean the Excel file and split it into four tables.

Run from the project folder:  python -m etl.clean
"""

import pandas as pd

from etl.config import PROCESSED_DIR, RAW_FILE

COLUMN_NAMES = {
    "Invoice": "invoice_no",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoiced_at",
    "Price": "unit_price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def read_sheets(path) -> list[pd.DataFrame]:
    """Read every sheet, keeping codes as text."""
    sheets = pd.read_excel(
        path,
        sheet_name=None,
        engine="calamine",
        dtype={"Invoice": str, "StockCode": str, "Description": str},
    )
    return [sheet.rename(columns=COLUMN_NAMES) for sheet in sheets.values()]


def combine_sheets(sheets: list[pd.DataFrame]) -> pd.DataFrame:
    """Join the two sheets without counting the overlapping days twice.

    Both sheets contain 1 to 9 December 2010. We keep the later sheet's copy
    and drop those days from the earlier sheet.
    """
    earlier, later = sorted(sheets, key=lambda sheet: sheet["invoiced_at"].min())
    later_start = later["invoiced_at"].min().normalize()
    overlap = earlier["invoiced_at"] >= later_start
    print(f"Overlapping rows dropped: {overlap.sum():,}")
    return pd.concat([earlier[~overlap], later], ignore_index=True)


def standardise(rows: pd.DataFrame) -> pd.DataFrame:
    """Fix text formats and column types."""
    rows = rows.copy()
    rows["invoice_no"] = rows["invoice_no"].str.strip().str.upper()
    # 85123A and 85123a are the same product, so use upper case everywhere.
    rows["stock_code"] = rows["stock_code"].str.strip().str.upper()
    rows["description"] = rows["description"].str.strip()
    rows["country"] = rows["country"].str.strip()
    rows["quantity"] = rows["quantity"].astype(int)
    # Int64 (capital I) allows missing values. Plain int does not.
    rows["customer_id"] = rows["customer_id"].astype("Int64")
    return rows


def build_customers(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per customer, using their most recent country."""
    known = rows.dropna(subset=["customer_id"]).sort_values("invoiced_at", kind="stable")
    return known.groupby("customer_id", as_index=False)["country"].last()


def most_common(values: pd.Series):
    """The most frequent value, or None when every value is missing."""
    counts = values.mode()
    return counts.iloc[0] if len(counts) else None


def build_products(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per stock code, using its most common description."""
    products = rows.groupby("stock_code", as_index=False)["description"].agg(most_common)
    # Real products start with five digits. Postage, fees and samples do not.
    products["is_product"] = products["stock_code"].str.match(r"^\d{5}")
    return products


def build_invoices(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per invoice."""
    invoices = rows.groupby("invoice_no", as_index=False).agg(
        customer_id=("customer_id", "first"),
        invoiced_at=("invoiced_at", "min"),
    )
    types = {"C": "cancellation", "A": "adjustment"}
    invoices["invoice_type"] = invoices["invoice_no"].str[0].map(types).fillna("sale")
    return invoices


def build_invoice_lines(rows: pd.DataFrame) -> pd.DataFrame:
    """One row per item, numbered 1, 2, 3... within each invoice."""
    lines = rows[["invoice_no", "stock_code", "quantity", "unit_price"]].copy()
    lines.insert(1, "line_no", lines.groupby("invoice_no").cumcount() + 1)
    return lines


def build_tables(sheets: list[pd.DataFrame]) -> dict[str, pd.DataFrame]:
    rows = standardise(combine_sheets(sheets))
    return {
        "customers": build_customers(rows),
        "products": build_products(rows),
        "invoices": build_invoices(rows),
        "invoice_lines": build_invoice_lines(rows),
    }


def main() -> None:
    if not RAW_FILE.exists():
        raise SystemExit("Excel file not found. Run: python -m etl.download")

    print("Reading the Excel file. This can take a minute...")
    sheets = read_sheets(RAW_FILE)
    print(f"Rows in the source file: {sum(len(sheet) for sheet in sheets):,}")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    for name, table in build_tables(sheets).items():
        table.to_parquet(PROCESSED_DIR / f"{name}.parquet", index=False)
        print(f"{name:<14} {len(table):>10,} rows")


if __name__ == "__main__":
    main()
