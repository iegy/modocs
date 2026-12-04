"""Independently inspect synthetic Calc results with openpyxl."""
from pathlib import Path
from openpyxl import load_workbook

folder = Path(__file__).parent
budget = load_workbook(folder / "budget-from-template.xlsx")
assert budget.sheetnames == ["ميزانية"]
assert budget.active["A3"].value == "خدمات"
assert budget.active["B4"].value == "=SUM(B2:B3)"
assert budget.active["B4"].number_format == "0.00"
assert load_workbook(folder / "budget-from-template.xlsx", data_only=True).active["B4"].value == 13
source = load_workbook(folder / "feature-input.xlsx")
saved = load_workbook(folder / "feature-output.xlsx")
assert saved.sheetnames == source.sheetnames == ["ميزانية", "Reference"]
for book in (source, saved):
    sheet = book.active
    assert sheet["B4"].value == "=SUM(B2:B3)" and sheet["B4"].number_format == "0.00"
    assert sheet.freeze_panes == "B2" and sheet.auto_filter.ref == "A1:B3"
    rules = sheet.conditional_formatting["B2:B3"]
    assert len(rules) == 1 and rules[0].operator == "greaterThan" and rules[0].formula == ["6"]
    assert len(sheet._charts) == 1 and len(sheet._charts[0].series) == 1
    assert book["Reference"].protection.sheet
assert dict(saved["Reference"].protection) == dict(source["Reference"].protection)
assert load_workbook(folder / "feature-output.xlsx", data_only=True).active["B4"].value == 13
print("PASS formula and cached result, number format, worksheet names, filter range, freeze panes, conditional rule, chart series count and sheet protection flags")
