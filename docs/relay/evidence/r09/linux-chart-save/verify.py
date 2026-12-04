"""Exercise chart save, dirty queries, a failed publication and a subsequent edit on live Calc."""
import argparse
from pathlib import Path

from editor import Editor, TabEvents

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("pipe")
parser.add_argument("output", type=Path)
args = parser.parse_args()
output = args.output.resolve()
if output.exists():
    parser.error("Choose an unused .xlsx output path")
source = Path(__file__).resolve().parents[1] / "linux-calc-baseline" / "feature-input.xlsx"
editor = Editor(None, output.parent, shared_pipe=args.pipe)
doc = editor.desktop.loadComponentFromURL(source.as_uri(), "_blank", 0, ())
try:
    events = TabEvents(1, ".xlsx")
    doc.addModifyListener(events)
    editor.tabs[1] = (doc, doc.CurrentController.Frame, events, ".xlsx", output.parent, None)
    cell = doc.Sheets.getByIndex(0).getCellRangeByName("B2")
    def dirty():
        return editor.dispatch({"tab": 1, "cmd": "dirty"})["dirty"]

    cell.Value = 10
    assert dirty()
    editor.dispatch({"tab": 1, "cmd": "save", "path": str(output)})
    assert not dirty()
    cell.Value = 11
    assert dirty()
    try:
        editor.dispatch({"tab": 1, "cmd": "save", "path": str(output)})
    except ValueError:
        assert dirty()
    else:
        raise AssertionError("Expected protected destination refusal")
finally:
    doc.close(True)
print("PASS successful chart save, clean close state, later edit and failed save protection")
