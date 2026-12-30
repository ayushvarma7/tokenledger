"""Recalculate the workbook's SUMIFS formulas in Python and check that the bridge closes."""
import re
from pathlib import Path

import pytest
from openpyxl import load_workbook

PATH = Path(__file__).resolve().parents[1] / "finance" / "month_end_pack.xlsx"
pytestmark = pytest.mark.skipif(not PATH.exists(), reason="workbook not built")


def sumifs(book, home, formula):
    """Evaluate =SUMIFS(Sheet!range, Sheet!range, cell or "text", ...)."""
    args = re.match(r"=SUMIFS\((.*)\)$", formula).group(1).split(",")

    def column(ref):
        sheet, cells = ref.replace("$", "").split("!")
        return [c[0].value for c in book[sheet][cells]]

    total = column(args[0])
    keep = [True] * len(total)
    for rng, want in zip(args[1::2], args[2::2], strict=True):
        value = want.strip('"') if want.startswith('"') else home[want.replace("$", "")].value
        keep = [k and v == value for k, v in zip(keep, column(rng), strict=True)]
    return sum(t for t, k in zip(total, keep, strict=True) if k)


def test_bridge_explains_every_invoice_difference():
    book = load_workbook(PATH)
    ws = book["Bridge"]
    checked = 0
    for row in range(2, ws.max_row):
        invoice, metered, copied, held, price = (
            sumifs(book, ws, ws.cell(row, c).value) for c in (2, 3, 5, 6, 7))
        assert invoice > 0 and metered > 0
        assert invoice - metered == pytest.approx(copied + held + price, abs=0.005)
        checked += 1
    assert checked >= 4


def test_chargeback_covers_every_team():
    book = load_workbook(PATH)
    ws = book["Chargeback"]
    month = ws["B1"].value
    parts = sum(sumifs(book, ws, ws.cell(r, 3).value) for r in range(4, ws.max_row))
    whole = sum(r[7] for r in book["Charges"].iter_rows(min_row=2, values_only=True) if r[0] == month)
    assert parts == pytest.approx(whole, abs=1e-6) and whole > 0
