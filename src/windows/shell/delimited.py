"""Literal UTF-8 spreadsheet interchange with bounded rows and private publication."""
from array import array
import csv
from itertools import zip_longest

SEPARATORS = {".csv": ",", ".tsv": "\t"}


def bounded_lines(stream):
    while True:
        line = stream.readline(2 * 1024**2 + 1)
        if len(line) > 2 * 1024**2:
            raise ValueError("Delimited line exceeds import memory budget")
        if not line:
            return
        yield line


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(bounded_lines(stream), delimiter=SEPARATORS[path.suffix.lower()], strict=True)
        for number, row in enumerate(reader, 1):
            if number > 1048576 or len(row) > 16384:
                raise ValueError("Table exceeds spreadsheet dimensions")
            for value in row:
                if (len(value.encode("utf-16-le")) > 65534 or
                        any(ord(char) < 32 and char not in "\t\r\n" for char in value)):
                    raise ValueError("Field cannot be represented in a spreadsheet cell")
            yield row


def import_rows(path, sheet):
    widths = array("H")
    batch = []
    characters = 0

    def publish():
        if not batch or not batch[0]:
            return
        last = len(widths) - 1
        area = sheet.getCellRangeByPosition(0, last - len(batch) + 1, len(batch[0]) - 1, last)
        values = tuple(batch)
        area.setDataArray(values)
        if area.getDataArray() != values:
            raise ValueError("Calc could not retain literal field values")

    for row in read_rows(path):
        size = sum(map(len, row))
        if batch and (len(row) != len(batch[0]) or len(batch) >= 128 or
                      len(row) * (len(batch) + 1) > 8192 or characters + size > 262144):
            publish()
            batch.clear()
            characters = 0
        widths.append(len(row))
        batch.append(tuple(row))
        characters += size
    publish()
    return widths


def copy_display_values(rendered, target, widths, maximum):
    # A worksheet is rectangular. Restore the original per-row widths where
    # an imported table included trailing empty fields or empty records.
    with target.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter=SEPARATORS[target.suffix], lineterminator="\r\n")
        for row, width in zip_longest(read_rows(rendered), widths):
            if width is not None:
                row = row or []
                while len(row) > width and not row[-1]:
                    row.pop()
                row.extend([""] * (width - len(row)))
            writer.writerow(row)
            if stream.tell() > maximum:
                raise ValueError("Delimited output exceeds size budget")
