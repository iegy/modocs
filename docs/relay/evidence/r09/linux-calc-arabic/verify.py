"""Exercise the shell's cell selection adapter against a live, isolated Calc process."""
import argparse
from pathlib import Path
from types import SimpleNamespace

import uno
from com.sun.star.beans import PropertyValue
from arabic_tools import edit_cell, prepare_cell

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("pipe")
parser.add_argument("output", type=Path)
args = parser.parse_args()
if args.output.exists():
    parser.error("Choose a fresh output workbook")
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
remote = resolver.resolve("uno:pipe,name=" + args.pipe + ";urp;StarOffice.ComponentContext")
desktop = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
doc = desktop.loadComponentFromURL("private:factory/scalc", "_blank", 0, ())
try:
    sheet = doc.Sheets.getByIndex(0)
    sheet.Name = "اختبار"
    cell = sheet.getCellRangeByName("A1")
    original = "A🟦 مُهَنْدِس ۖ سَ"
    cell.String = original
    cursor = cell.createTextCursor()
    cursor.gotoStart(False)
    cursor.goRight(1, True)
    cursor.CharColor = 0x157030
    events = SimpleNamespace(generation=0)
    doc.CurrentController.select(cell)
    assert prepare_cell(doc, events)["text"] == original
    start = len("A🟦 ".encode("utf-16-le")) // 2
    end = start + len("مُهَنْدِس")
    preview = edit_cell(doc, events, dict(action="cell_preview", start=start, end=end))
    assert preview["count"] == 4 and preview["sample"] == "مهندس" and cell.String == original
    assert edit_cell(doc, events, dict(action="cell_clear"))["state"] == "ok"
    cleared = "A🟦 مهندس ۖ سَ"
    assert cell.String == cleared
    doc.UndoManager.undo()
    assert cell.String == original
    doc.UndoManager.redo()
    assert cell.String == cleared
    assert prepare_cell(doc, events)["state"] == "cell"
    assert edit_cell(doc, events, dict(action="cell_insert", start=start+1, end=start+1, character="ُ"))["state"] == "ok"
    expected = "A🟦 مُهندس ۖ سَ"
    assert cell.String == expected
    cursor = cell.createTextCursor()
    cursor.gotoStart(False)
    cursor.goRight(1, True)
    assert cursor.CharColor == 0x157030
    # The dialog's snapshot expires if the active cell changes.
    assert prepare_cell(doc, events)["state"] == "cell"
    other = sheet.getCellRangeByName("B1")
    other.String = expected
    doc.CurrentController.select(other)
    assert edit_cell(doc, events, dict(action="cell_insert", start=0, end=0, character="أ"))["state"] == "changed"
    other.Formula = "=1+2"
    assert prepare_cell(doc, events)["state"] == "context" and other.Value == 3
    doc.CurrentController.select(cell)
    sheet.protect("fixture")
    assert prepare_cell(doc, events)["state"] == "context"
    sheet.unprotect("fixture")
    options = (PropertyValue("FilterName", 0, "Calc MS Excel 2007 XML", 0), PropertyValue("Overwrite", 0, False, 0))
    doc.storeToURL(args.output.resolve().as_uri(), options)
finally:
    doc.close(True)
print("PASS native cell insertion, selected mark removal, undo, redo, formatting, changed selection and protected cells")
