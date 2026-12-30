"""Month-end pack for finance: an Excel workbook built from the published tables.

Totals and variances are live formulas, so a reviewer can trace every figure to the data sheets.
"""
from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as col

from warehouse import cursor, query

BOLD, HEAD = Font(bold=True), PatternFill("solid", fgColor="E8EEF7")
USD, INT, PCT = '#,##0.00;[Red]-#,##0.00', "#,##0", "0.0%"
QUERIES = {
    "charges": """select posting_month, team, model, token_direction, coalesce(charge_class, 'Usage')
        as charge_type, cast(sum(requests) as bigint) as requests, cast(sum(tokens) as bigint) as tokens,
        cast(sum(cost_usd) as double) as cost_usd from ${published}.fct_charge
        group by all order by 1, 2, 3, 4, 5""",
    "invoice": """select billing_month, model, token_direction, cast(invoice_usd as double) as invoice_usd,
        cast(metered_usd as double) as metered_usd, cast(copied_days_usd as double) as copied_days_usd,
        cast(held_usd + unreadable_usd as double) as held_or_unreadable_usd,
        cast(old_price_usd as double) as old_price_usd from ${published}.recon_invoice order by 1, 2, 3""",
    "teams": """select cost_center, team, cast(monthly_budget_usd as double) as monthly_budget_usd
        from ${published}.dim_team order by 1""",
}


def fetch(item):
    with cursor() as cur:
        return item[0], query(cur, item[1])


def sheet(book: Workbook, name: str, header: list[str], widths: list[int], row: int = 1):
    ws = book.create_sheet(name)
    for i, (title, width) in enumerate(zip(header, widths, strict=True), 1):
        cell = ws.cell(row, i, title)
        cell.font, cell.fill = BOLD, HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions[col(i)].width = width
    ws.freeze_panes = ws.cell(row + 1, 1)
    return ws


def main() -> None:
    with ThreadPoolExecutor(3) as pool:
        got = {k: v.to_pylist() for k, v in pool.map(fetch, QUERIES.items())}
    book = Workbook()
    notes = book.active
    notes.title = "Read me"
    for line in ("TokenLedger month-end pack",
                 "Usage is real (BurstGPT). Prices are published list prices, not what was paid.",
                 "The invoice, teams, cost centres and budgets are generated for demonstration.",
                 "Bridge: why the invoice differs from metered cost, by month.",
                 "Chargeback: cost per team for the month in cell B1. Change it to see another month.",
                 "Charges and Invoice hold the data; the other sheets are formulas on them."):
        notes.append([line])
    notes["A1"].font = Font(bold=True, size=14)
    notes.column_dimensions["A"].width = 95

    charges = got["charges"]
    end = len(charges) + 1
    months = sorted({r["billing_month"] for r in got["invoice"]})

    bridge = sheet(book, "Bridge", ["Billing month", "Invoice", "Metered cost", "Difference", "Copied days",
        "Held or unreadable", "Old price charged", "Unexplained"], [14, 14, 14, 14, 14, 14, 14, 14])
    last = len(got["invoice"]) + 1
    for i, month in enumerate(months, 2):
        bridge.cell(i, 1, month).number_format = "mmm yyyy"
        for c, source in ((2, "D"), (3, "E"), (5, "F"), (6, "G"), (7, "H")):
            bridge.cell(i, c, f"=SUMIFS(Invoice!${source}$2:${source}${last},Invoice!$A$2:$A${last},$A{i})")
        bridge.cell(i, 4, f"=B{i}-C{i}")
        bridge.cell(i, 8, f"=ROUND(D{i}-E{i}-F{i}-G{i},2)")
    total = len(months) + 2
    bridge.cell(total, 1, "Total").font = BOLD
    for c in range(2, 9):
        bridge.cell(total, c, f"=SUM({col(c)}2:{col(c)}{total - 1})").font = BOLD
    for row in bridge.iter_rows(min_row=2, min_col=2, max_row=total, max_col=8):
        for cell in row:
            cell.number_format = USD

    back = sheet(book, "Chargeback", ["Cost centre", "Team", "Cost", "Of which late corrections", "Budget",
        "Over budget", "Share of cost"], [14, 20, 14, 16, 14, 14, 12], row=3)
    back["A1"], back["B1"] = "Month", months[-1]
    back["A1"].font, back["B1"].number_format = BOLD, "mmm yyyy"
    first, stop = 4, 3 + len(got["teams"])
    for i, team in enumerate(got["teams"], first):
        back.cell(i, 1, team["cost_center"])
        back.cell(i, 2, team["team"])
        match = f"Charges!$A$2:$A${end},$B$1,Charges!$B$2:$B${end},$B{i}"
        back.cell(i, 3, f"=SUMIFS(Charges!$H$2:$H${end},{match})")
        back.cell(i, 4, f'=SUMIFS(Charges!$H$2:$H${end},{match},Charges!$E$2:$E${end},"Correction")')
        back.cell(i, 5, team["monthly_budget_usd"])
        back.cell(i, 6, f"=C{i}-E{i}")
        back.cell(i, 7, f"=IF($C${stop + 1}=0,0,C{i}/$C${stop + 1})")
    back.cell(stop + 1, 1, "Total").font = BOLD
    for c in range(3, 8):
        back.cell(stop + 1, c, f"=SUM({col(c)}{first}:{col(c)}{stop})").font = BOLD
    for row in back.iter_rows(min_row=first, min_col=3, max_row=stop + 1, max_col=7):
        for cell in row:
            cell.number_format = PCT if cell.column == 7 else USD

    for name, rows, widths in (("Charges", charges, [14, 20, 16, 14, 12, 12, 16, 14]),
                               ("Invoice", got["invoice"], [14, 16, 14, 14, 14, 14, 16, 14])):
        ws = sheet(book, name, [k.replace("_", " ") for k in rows[0]], widths)
        for r in rows:
            ws.append(list(r.values()))
        ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if cell.column == 1:
                    cell.number_format = "mmm yyyy"
                elif isinstance(cell.value, float):
                    cell.number_format = USD
                elif isinstance(cell.value, int):
                    cell.number_format = INT
    out = ROOT / "finance" / "month_end_pack.xlsx"
    book.save(out)
    print(out.name, len(charges), "charge rows")


if __name__ == "__main__":
    main()
