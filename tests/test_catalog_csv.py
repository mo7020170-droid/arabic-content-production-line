"""Validate sample_catalog.csv.

The catalog schema is ``url,product,price_egp``: ``url`` is the stable
per-row identifier and ``product`` is the product name.
"""

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

CATALOG_PATH = Path(__file__).resolve().parent.parent / "sample_catalog.csv"
REQUIRED_COLUMNS = ("url", "product", "price_egp")
ID_COLUMN = "url"
NAME_COLUMN = "product"
PRICE_COLUMN = "price_egp"


@pytest.fixture(scope="module")
def catalog():
    with CATALOG_PATH.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def test_required_columns_are_present(catalog):
    fieldnames, _ = catalog
    missing = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
    assert not missing, f"{CATALOG_PATH.name} is missing columns: {missing}"


def test_catalog_has_rows(catalog):
    _, rows = catalog
    assert rows, f"{CATALOG_PATH.name} has no data rows"


def test_every_row_has_id_and_name(catalog):
    _, rows = catalog
    problems = []
    for line_number, row in enumerate(rows, start=2):
        for column in (ID_COLUMN, NAME_COLUMN):
            if not (row.get(column) or "").strip():
                problems.append(f"line {line_number}: empty {column!r}")
    assert not problems, "rows missing an id or name: " + "; ".join(problems)


def test_every_price_parses_as_a_number(catalog):
    _, rows = catalog
    problems = []
    for line_number, row in enumerate(rows, start=2):
        raw = (row.get(PRICE_COLUMN) or "").strip()
        try:
            price = Decimal(raw)
        except InvalidOperation:
            problems.append(f"line {line_number}: {raw!r} is not a number")
            continue
        if not price.is_finite():
            problems.append(f"line {line_number}: {raw!r} is not a finite number")
    assert not problems, "invalid prices: " + "; ".join(problems)
