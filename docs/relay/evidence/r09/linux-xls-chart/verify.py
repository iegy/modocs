"""Inspect a protected BIFF8 chart edit through its reopened rich copy."""
import argparse
from pathlib import Path

from openpyxl import load_workbook

folder = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("workbook", type=Path, nargs="?", default=folder / "reopened.xlsx")
path = parser.parse_args().workbook
before = load_workbook(folder.parent / "linux-calc-controls" / "after-xls.xlsx")
after = load_workbook(path)
assert before.sheetnames == after.sheetnames == ["ميزانية", "Reference"]
before.worksheets[0]["B2"] = 10
for original, saved in zip(before, after):
    assert list(original.values) == list(saved.values)
    assert dict(original.protection) == dict(saved.protection)
sheet = after.worksheets[0]
assert sheet.auto_filter.ref == "A1:B3" and sheet["B4"].value == "=SUM(B2:B3)"
assert load_workbook(path, data_only=True).worksheets[0]["B4"].value == 16
rule, = sheet.conditional_formatting["B2:B3"]
assert rule.operator == "greaterThan" and rule.formula == ["6"]
chart, = sheet._charts
series, = chart.series
assert chart.type == "col" and chart.grouping == "clustered"
assert series.val.numRef.f.endswith("!$B$2:$B$3") and series.cat.strRef.f.endswith("!$A$2:$A$3")
assert [point.v for point in series.val.numRef.numCache.pt] == [10, 6]
print("PASS reopened XLS chart range, cached series, formula, filter, rule, protection and both sheets")
