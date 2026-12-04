"""Independently compare release-matched Calc conversions using openpyxl and csv."""
import csv
from pathlib import Path

from openpyxl import load_workbook

folder = Path(__file__).resolve().parent
fixtures = folder.parents[4] / "tests/fixtures/windows-sheets"


def workbook_signature(path):
    book = load_workbook(path)
    sheet = book["ميزانية"]
    chart, = sheet._charts
    series, = chart.series
    categories = series.cat.strRef or series.cat.numRef
    rule, = sheet.conditional_formatting["B2:B3"]
    return (tuple(book.sheetnames), [list(s.values) for s in book], sheet["B4"].number_format,
            load_workbook(path, data_only=True).active["B4"].value, sheet.freeze_panes,
            sheet.auto_filter.ref, rule.operator, rule.formula, chart.type, chart.grouping,
            categories.f, series.val.numRef.f, series.tx.strRef.f, dict(book["Reference"].protection))


for extension in ("xls", "ods"):
    before = workbook_signature(folder / f"before-{extension}.xlsx")
    after = workbook_signature(folder / f"after-{extension}.xlsx")
    assert before == after, extension
    assert before[0] == ("ميزانية", "Reference") and before[3] == 13
    assert before[4:10] == (None, "A1:B3", "greaterThan", ["6"], "col", "clustered")
    for stage in ("in", "same"):
        sheet = load_workbook(folder / f"pivot-{stage}-{extension}.xlsx", data_only=True)["Summary"]
        assert len(sheet._pivots) == 1 and sheet["B4"].value == 16
        assert sheet["A4"].value == "Total Result", "Revisit the raw-filter caption loss"
        assert sheet._pivots[0].grandTotalCaption is None
    print(extension, "same-format feature properties match; raw pivot export loses the Arabic caption")

for extension, delimiter in (("csv", ","), ("tsv", "\t")):
    def rows(path):
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.reader(stream, delimiter=delimiter))
    expected = rows(fixtures / ("literal." + extension))
    expected[0][0] = "Edited"
    assert rows(folder / ("restored." + extension)) == expected
    print(extension, "all fields and five original row widths verified")

chart_sheet = load_workbook(folder / "column.xlsx").active
chart, = chart_sheet._charts
assert chart.type == "col" and chart.series[0].val.numRef.f.endswith("!$B$2:$B$3")
pivot_sheet = load_workbook(folder / "created-pivot.xlsx", data_only=True)["Summary"]
assert len(pivot_sheet._pivots) == 1 and any(row[1] == 17 for row in pivot_sheet.values)
print("native creation controls retain a column chart and an independently readable pivot total of 17")
