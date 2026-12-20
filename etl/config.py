"""Shared settings: folder locations and the database connection."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
RAW_FILE = RAW_DIR / "online_retail_II.xlsx"

# Tables in loading order. A table must come after the tables it refers to.
TABLES = ["customers", "products", "invoices", "invoice_lines"]


def setting(name: str, default: str | None = None) -> str:
    """Read one value from .env, or stop with a clear message."""
    load_dotenv(PROJECT_DIR / ".env")
    value = os.getenv(name) or default
    if not value:
        raise SystemExit(f"{name} is missing. Copy .env.example to .env and fill it in.")
    return value


def connect(username: str, password: str) -> Engine:

    url = URL.create(
        drivername="mysql+pymysql",
        username=username,
        password=password,
        host=setting("DB_HOST", "127.0.0.1"),
        port=int(setting("DB_PORT", "3306")),
        database=setting("DB_NAME", "customeriq"),
        query={"charset": "utf8mb4"},
    )
    return create_engine(url)


def get_engine() -> Engine:
    """The main account, which can read and write the customeriq database."""
    return connect(setting("DB_USER", "customeriq_app"), setting("DB_PASSWORD"))


def get_assistant_engine() -> Engine:
    """The assistant's account, which can only read a few approved tables."""
    return connect(
        setting("DB_ASSISTANT_USER", "customeriq_assistant"),
        setting("DB_ASSISTANT_PASSWORD"),
    )
