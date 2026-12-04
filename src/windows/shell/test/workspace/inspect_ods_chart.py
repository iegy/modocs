"""Inspect the embedded chart, pivot source and computed summary saved by Calc."""
import argparse
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def verify(path, expected_total):
    table = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
    chart = "{urn:oasis:names:tc:opendocument:xmlns:chart:1.0}"
    draw = "{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}"
    office = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
    with ZipFile(path) as archive:
        content = ET.fromstring(archive.read("content.xml"))
        source, summary = content.findall(".//" + table + "table")
        assert source.get(table + "name") == "ميزانية"
        embedded, = source.iter(draw + "object")
        href = embedded.attrib["{http://www.w3.org/1999/xlink}href"].removeprefix("./")
        graph = ET.fromstring(archive.read(href + "/content.xml"))
    series, = graph.iter(chart + "series")
    categories, = graph.iter(chart + "categories")
    assert series.get(chart + "class") == "chart:bar"
    assert series.get(chart + "values-cell-range-address") == "ميزانية.B2:ميزانية.B3"
    assert categories.get(table + "cell-range-address") == "ميزانية.A2:ميزانية.A3"
    pivot, = content.iter(table + "data-pilot-table")
    origin, = pivot.iter(table + "source-cell-range")
    assert origin.get(table + "cell-range-address") == "ميزانية.A1:ميزانية.B3"
    fields = [(f.get(table + "orientation"), f.get(table + "function"))
              for f in pivot.iter(table + "data-pilot-field")]
    assert ("row", "auto") in fields and ("data", "sum") in fields
    target = summary.get(table + "name")
    assert pivot.get(table + "target-range-address") == f"'{target}'.A1:'{target}'.B6"
    rows = summary.findall(table + "table-row")
    cells = rows[5].findall(table + "table-cell")
    assert cells[1].get(office + "value") == str(expected_total)
    print(f"PASS {path} column chart ranges, pivot source, SUM and total {expected_total}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook")
    parser.add_argument("--total", type=int, default=13)
    args = parser.parse_args()
    verify(args.workbook, args.total)
