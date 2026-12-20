"""Simple checks on written answers. They need no AI, so they give the same result every time.

They are rough: read the answers yourself as well.
"""

import datetime as dt
import re

import pandas as pd

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def mentions(answer: str, groups: list[list[str]]) -> bool:
    """Each group lists different ways to say one thing. At least one must appear."""
    text = answer.lower().replace(",", "")
    return all(any(option.lower().replace(",", "") in text for option in group) for group in groups)


def read_numbers(text: str) -> list[tuple[float, int]]:
    """Every number in a text, with how many decimals it was written with."""
    found = []
    for match in NUMBER.findall(text):
        plain = match.replace(",", "")
        decimals = len(plain.split(".")[1]) if "." in plain else 0
        found.append((float(plain), decimals))
    return found


def unsupported_numbers(answer: str, material: str) -> list[float]:
    """Numbers in the answer that are not in the material, allowing for rounding and percentages."""
    known = [value for value, _ in read_numbers(material)]
    missing = []
    for value, decimals in read_numbers(answer):
        allowed = 0.5 * 10 ** -decimals + 1e-9
        if not any(abs(value - k) <= allowed or abs(value - k * 100) <= allowed
                   or abs(value - (1 - k) * 100) <= allowed for k in known):
            missing.append(value)
    return missing


def states_expected(answer: str, expected: pd.DataFrame) -> bool:
    """Does the written answer contain every expected value?

    Some values, such as a fair comparison date, are also in the documents, so a
    correct answer does not always need a query.
    """
    text = answer.lower()
    for value in (v for row in expected.itertuples(index=False) for v in row):
        if isinstance(value, dt.date):
            found = any(option.lower() in text for option in (
                value.isoformat(), f"{value.day} {value:%B %Y}", f"{value:%B} {value.day}, {value:%Y}"))
        elif isinstance(value, str):
            found = value.lower() in text
        else:
            found = not unsupported_numbers(str(value), answer)
        if not found:
            return False
    return True
