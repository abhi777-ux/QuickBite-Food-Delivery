"""Build docs/Test_Cases.xlsx from the pytest suite and the latest pytest run.

Usage (from the project root):
    python -m pytest --junitxml=docs/pytest_results.xml
    python tools/generate_test_sheet.py

Each test's docstring supplies the scenario (first line) and the expected result
(the text after 'Expected:'); the JUnit XML supplies Pass / Fail and timing.
"""
import ast
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
JUNIT = ROOT / "docs" / "pytest_results.xml"
OUT = ROOT / "docs" / "Test_Cases.xlsx"

MODULES = {
    "test_fr01_accounts": ("FR1", "Register, log in, manage profile & addresses"),
    "test_fr02_browse": ("FR2", "Search & browse restaurants and menus"),
    "test_fr03_cart": ("FR3", "Cart: add, change quantity, remove"),
    "test_fr04_pricing": ("FR4", "Delivery fee, ETA and total before checkout"),
    "test_fr05_payment": ("FR5", "Payment: UPI, card, cash on delivery"),
    "test_fr06_menu": ("FR6", "Restaurant: manage menu, prices, availability"),
    "test_fr07_order_handling": ("FR7", "Restaurant: accept/reject, preparation status"),
    "test_fr08_delivery": ("FR8", "Delivery partner: tasks, navigate, deliver"),
    "test_fr09_tracking": ("FR9", "Order tracking & notifications"),
    "test_fr10_admin": ("FR10", "Admin: users, restaurants, complaints"),
    "test_system_integration": ("SYS", "System / integration (DB, frontend wiring, E2E)"),
}

MANUAL = [
    ("MTC1", "FR3, FR4, FR5, FR7, FR8, FR9",
     "Live order tracking across three browser sessions",
     "Run 'python run.py'. Open three separate browser windows (normal, incognito, another browser). "
     "Window A: log in as customer@food.com, order 1 Burger + 1 Fries from Burger Point, pay by UPI riya@okaxis. "
     "Window B: log in as burger@food.com, Accept -> Start preparing -> Mark ready. "
     "Window C: log in as delivery@food.com, Available tasks -> Accept -> Mark picked up -> Mark delivered. "
     "Keep Window A on 'My Orders' without refreshing.",
     "Within about 20 seconds of each action, Window A's tracker moves to the next step by itself, the bell "
     "count increases, and the final status reads 'Delivered' with payment PAID. Rider earnings show Rs 30."),
    ("MTC2", "NFR Usability, FR2-FR5",
     "Mobile layout and 'checkout in 5 taps or fewer'",
     "Open Chrome DevTools (F12) -> Toggle device toolbar -> iPhone 12 Pro (390 px wide). Log in as the customer. "
     "From the home page count the taps: open a restaurant, Add an item, tap Cart, tap Place order (COD).",
     "No horizontal scrolling or overlapping text on any page; buttons are easy to tap; an order is placed in "
     "5 taps or fewer from the home page (NFR: Usability)."),
    ("MTC3", "FR8",
     "Navigate button opens the correct route in Google Maps",
     "As delivery@food.com accept a task (place and accept an order first if none is available). "
     "On 'My tasks' click 'Navigate'.",
     "A new tab opens Google Maps directions from the restaurant address (pickup) to the customer's delivery "
     "address shown on the task card."),
]

ARIAL = "Arial"
HEAD_FILL = PatternFill("solid", start_color="2B2118")
HEAD_FONT = Font(name=ARIAL, bold=True, color="FFFFFF", size=10)
BODY = Font(name=ARIAL, size=10)
BOLD = Font(name=ARIAL, size=10, bold=True)
PASS_FILL = PatternFill("solid", start_color="E3F3E8")
FAIL_FILL = PatternFill("solid", start_color="FBE4E2")
INPUT_FILL = PatternFill("solid", start_color="FFFF00")
THIN = Side(style="thin", color="D9CFC4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")


def docstrings() -> dict:
    """{(module, function): (scenario, expected)} parsed from the test files."""
    out = {}
    for path in sorted(TESTS.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                doc = " ".join((ast.get_docstring(node) or "").split())
                scenario, _, expected = doc.partition("Expected:")
                out[(path.stem, node.name)] = (scenario.strip(), expected.strip())
    return out


def results() -> list:
    """List of dicts from the JUnit XML in execution order."""
    root = ET.parse(JUNIT).getroot()
    rows = []
    for tc in root.iter("testcase"):
        module = tc.get("classname").split(".")[-1]
        name = tc.get("name")
        failure = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
        skipped = tc.find("skipped") is not None
        rows.append({
            "module": module, "name": name, "base": name.split("[")[0],
            "param": name[len(name.split("[")[0]):].strip("[]"),
            "time": float(tc.get("time", 0)),
            "status": "Fail" if failure is not None else ("Skipped" if skipped else "Pass"),
            "message": (failure.get("message") or "")[:300] if failure is not None else "",
        })
    return rows


def style_header(ws, row, headers, widths):
    for col, (h, w) in enumerate(zip(headers, widths), start=1):
        c = ws.cell(row=row, column=col, value=h)
        c.font, c.fill, c.border = HEAD_FONT, HEAD_FILL, BORDER
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(col)].width = w
    ws.row_dimensions[row].height = 30


def build():
    docs, runs = docstrings(), results()
    wb = Workbook()

    # ---------------- Automated sheet ----------------
    auto = wb.active
    auto.title = "Automated Test Cases"
    headers = ["TC ID", "Requirement", "Module", "Test function (pytest)", "Test scenario / steps",
               "Test data / parameters", "Expected result", "Actual result", "Status", "Time (s)"]
    style_header(auto, 1, headers, [9, 11, 28, 34, 52, 26, 52, 30, 9, 9])
    for i, r in enumerate(runs, start=1):
        fr, module_name = MODULES.get(r["module"], ("-", r["module"]))
        scenario, expected = docs.get((r["module"], r["base"]), ("", ""))
        actual = "As expected" if r["status"] == "Pass" else r["message"]
        values = [f"TC{i:03d}", fr, module_name, f"{r['module']}.py::{r['base']}", scenario,
                  r["param"] or "-", expected, actual, r["status"], round(r["time"], 3)]
        for col, v in enumerate(values, start=1):
            c = auto.cell(row=i + 1, column=col, value=v)
            c.font, c.border, c.alignment = BODY, BORDER, WRAP
        st = auto.cell(row=i + 1, column=9)
        st.font = BOLD
        st.fill = PASS_FILL if r["status"] == "Pass" else FAIL_FILL
    auto.freeze_panes = "A2"
    auto.auto_filter.ref = f"A1:J{len(runs) + 1}"
    last_auto = len(runs) + 1

    # ---------------- Manual sheet ----------------
    man = wb.create_sheet("Manual Test Cases")
    man["A1"] = "Manual test cases: to be executed by the tester"
    man["A1"].font = Font(name=ARIAL, size=13, bold=True)
    man["A2"] = ("How to fill in: run each test, then type into the yellow cells only: Actual result, "
                 "Status (choose Pass / Fail from the drop-down), Tested by and Date. "
                 "Demo password for every account: password123.")
    man["A2"].font = Font(name=ARIAL, size=10, italic=True)
    man.merge_cells("A2:J2")
    man["A2"].alignment = WRAP
    man.row_dimensions[2].height = 32
    mh = ["TC ID", "Requirement", "Title", "Pre-condition", "Steps", "Expected result",
          "Actual result", "Status", "Tested by", "Date"]
    style_header(man, 4, mh, [8, 16, 26, 22, 60, 50, 32, 10, 14, 12])
    dv = DataValidation(type="list", formula1='"Pass,Fail,Blocked,Not run"', allow_blank=True)
    man.add_data_validation(dv)
    for i, (tid, fr, title, steps, expected) in enumerate(MANUAL, start=5):
        vals = [tid, fr, title, "Server running (python run.py) with demo data loaded", steps, expected,
                None, "Not run", None, None]
        for col, v in enumerate(vals, start=1):
            c = man.cell(row=i, column=col, value=v)
            c.font, c.border, c.alignment = BODY, BORDER, WRAP
        for col in (7, 8, 9, 10):
            man.cell(row=i, column=col).fill = INPUT_FILL
        dv.add(f"H{i}")
        man.cell(row=i, column=10).number_format = "DD-MM-YYYY"
        man.row_dimensions[i].height = 150
    man.freeze_panes = "A5"
    first_m, last_m = 5, 4 + len(MANUAL)

    # ---------------- Summary sheet ----------------
    summ = wb.create_sheet("Summary", 0)
    summ["A1"] = "QuickBite Food Delivery App: Test Summary"
    summ["A1"].font = Font(name=ARIAL, size=14, bold=True)
    summ["A2"] = (f"Automated suite: pytest (FastAPI TestClient + fresh SQLite DB per test). "
                  f"Last automated run: {datetime.fromtimestamp(JUNIT.stat().st_mtime):%d-%m-%Y %H:%M}. "
                  f"Python {sys.version.split()[0]}.")
    summ["A2"].font = Font(name=ARIAL, size=10, italic=True)
    summ.merge_cells("A2:F2")

    style_header(summ, 4, ["Requirement", "Description", "Automated tests", "Passed", "Failed", "Pass rate"],
                 [13, 50, 16, 10, 10, 11])
    A = "'Automated Test Cases'"
    row = 5
    for _, (fr, desc) in MODULES.items():
        summ.cell(row=row, column=1, value=fr)
        summ.cell(row=row, column=2, value=desc)
        summ.cell(row=row, column=3, value=f'=COUNTIF({A}!$B$2:$B${last_auto},A{row})')
        summ.cell(row=row, column=4, value=f'=COUNTIFS({A}!$B$2:$B${last_auto},A{row},{A}!$I$2:$I${last_auto},"Pass")')
        summ.cell(row=row, column=5, value=f'=COUNTIFS({A}!$B$2:$B${last_auto},A{row},{A}!$I$2:$I${last_auto},"Fail")')
        summ.cell(row=row, column=6, value=f"=IF(C{row}=0,0,D{row}/C{row})")
        row += 1
    total = row
    summ.cell(row=total, column=1, value="Total")
    summ.cell(row=total, column=2, value="All automated tests")
    for col in (3, 4, 5):
        L = get_column_letter(col)
        summ.cell(row=total, column=col, value=f"=SUM({L}5:{L}{total - 1})")
    summ.cell(row=total, column=6, value=f"=IF(C{total}=0,0,D{total}/C{total})")
    for r in range(5, total + 1):
        for col in range(1, 7):
            c = summ.cell(row=r, column=col)
            c.font = BOLD if r == total else BODY
            c.border = BORDER
        summ.cell(row=r, column=6).number_format = "0.0%"

    mrow = total + 2
    summ.cell(row=mrow, column=1, value="Manual tests").font = Font(name=ARIAL, size=11, bold=True)
    M = "'Manual Test Cases'"
    labels = [("Total manual tests", f"=COUNTA({M}!$A${first_m}:$A${last_m})"),
              ("Passed", f'=COUNTIF({M}!$H${first_m}:$H${last_m},"Pass")'),
              ("Failed", f'=COUNTIF({M}!$H${first_m}:$H${last_m},"Fail")'),
              ("Not run yet", f'=COUNTIF({M}!$H${first_m}:$H${last_m},"Not run")')]
    for i, (lbl, f) in enumerate(labels, start=mrow + 1):
        summ.cell(row=i, column=1, value=lbl).font = BODY
        summ.cell(row=i, column=3, value=f).font = BODY
        summ.cell(row=i, column=1).border = summ.cell(row=i, column=3).border = BORDER
    summ.merge_cells(start_row=mrow + 6, start_column=1, end_row=mrow + 6, end_column=6)
    note = summ.cell(row=mrow + 6, column=1,
                     value="Counts are formulas: they update when Status cells on the other sheets change.")
    note.font = Font(name=ARIAL, size=9, italic=True, color="7A6A5C")

    OUT.parent.mkdir(exist_ok=True)
    wb.save(OUT)
    print(f"Wrote {OUT} ({len(runs)} automated, {len(MANUAL)} manual)")


if __name__ == "__main__":
    build()
