"""Independently inspect synthetic Calc results with openpyxl."""
import argparse
from pathlib import Path
from openpyxl import load_workbook

folder = Path(__file__).parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--budget", type=Path, default=folder / "budget-from-template.xlsx")
parser.add_argument("--feature", type=Path, default=folder / "feature-output.xlsx")
parser.add_argument("--edited", action="store_true", help="Expect the native edit of B2 from 7 to 10")
args = parser.parse_args()
budget = load_workbook(args.budget)
assert budget.sheetnames == ["ميزانية"]
assert budget.active["A3"].value == "خدمات"
assert budget.active["B4"].value == "=SUM(B2:B3)"
assert budget.active["B4"].number_format == "0.00"
assert load_workbook(args.budget, data_only=True).active["B4"].value == 13
source = load_workbook(folder / "feature-input.xlsx")
saved = load_workbook(args.feature)
assert saved.sheetnames == source.sheetnames == ["ميزانية", "Reference"]
for book in (source, saved):
    sheet = book.active
    assert sheet["B4"].value == "=SUM(B2:B3)" and sheet["B4"].number_format == "0.00"
    assert sheet.freeze_panes == "B2" and sheet.auto_filter.ref == "A1:B3"
    rules = sheet.conditional_formatting["B2:B3"]
    assert len(rules) == 1 and rules[0].operator == "greaterThan" and rules[0].formula == ["6"]
    assert len(sheet._charts) == 1 and len(sheet._charts[0].series) == 1
    chart = sheet._charts[0]
    assert chart.__class__.__name__ == "BarChart" and chart.type == "col" and chart.grouping == "clustered"
    series = chart.series[0]
    categories = series.cat.strRef or series.cat.numRef
    for reference, address in ((categories.f, "$A$2:$A$3"), (series.val.numRef.f, "$B$2:$B$3"),
                               (series.tx.strRef.f, "B1")):
        assert reference in {f"ميزانية!{address}", f"'ميزانية'!{address}"}, reference
    assert book["Reference"].protection.sheet
if args.edited:
    assert source.active["B2"].value == 7
    source.active["B2"] = 10
for original, copy in zip(source, saved):
    assert list(original.values) == list(copy.values), original.title
assert dict(saved["Reference"].protection) == dict(source["Reference"].protection)
assert load_workbook(args.feature, data_only=True).active["B4"].value == (16 if args.edited else 13)
print("PASS formula and cached result, number format, worksheet names, filter range, freeze panes, conditional rule, chart type and source ranges, all worksheet values and sheet protection flags")
