"""Replay selected Mo Arabic operations against the four actual Writer filters."""
import sys
from pathlib import Path
from types import SimpleNamespace

import uno

from arabic_tools import edit
from editor import prop, writer_search
from office_input import check_package
from writer_input import check_doc, check_odt, check_rtf

fixtures = Path(__file__).parent
destination = Path(sys.argv[1]).resolve()
context = uno.getComponentContext()
resolver = context.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", context)
remote = resolver.resolve("uno:pipe,name=modocs_writer_ar;urp;StarOffice.ComponentContext")
desktop = remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
protected = (
    prop("MacroExecutionMode", uno.getConstantByName("com.sun.star.document.MacroExecMode.NEVER_EXECUTE")),
    prop("UpdateDocMode", uno.getConstantByName("com.sun.star.document.UpdateDocMode.NO_UPDATE")),
)
find = {"match_case": True, "undo_label": "بحث"}
marked = "مُستند"
cleaned = "مستند"
unrelated = "عَرَبيّ\u0653"

for extension, native_filter, preflight in (
    ("docx", "Office Open XML Text", check_package),
    ("odt", "writer8", check_odt),
    ("doc", "MS Word 97", check_doc),
    ("rtf", "Rich Text Format", check_rtf),
):
    source = fixtures / "native" / f"bilingual.{extension}"
    if extension == "docx":
        source = fixtures.parents[4] / "tests/fixtures/windows-writer/bilingual.dotx"
        preflight(source)
    before = source.read_bytes()
    output = destination / f"mo-arabic.{extension}"
    doc = desktop.loadComponentFromURL(source.as_uri(), "_blank", 0, protected + (
        prop("AsTemplate", extension == "docx"),
    ))
    try:
        view = doc.CurrentController.getViewCursor()
        view.gotoRange(doc.Text.getEnd(), False)
        view.String = "\n" + unrelated + "\n"
        assert writer_search(doc, dict(find, query=marked))["state"] == "found"
        events = SimpleNamespace(preview=None)
        assert edit(doc, events, {"action": "preview"})["count"] == 1
        assert edit(doc, events, {"action": "clear"})["state"] == "ok"
        assert cleaned in doc.Text.String and unrelated in doc.Text.String
        assert edit(doc, events, {"action": "undo"})["state"] == "ok"
        assert marked in doc.Text.String
        assert edit(doc, events, {"action": "redo"})["state"] == "ok"
        assert cleaned in doc.Text.String and marked not in doc.Text.String
        view.gotoRange(doc.Text.getEnd(), False)
        view.String = "نص"
        view.gotoRange(doc.Text.getEnd(), False)
        assert edit(doc, events, {"action": "insert", "character": "ّ"})["state"] == "ok"
        doc.storeToURL(output.as_uri(), (prop("FilterName", native_filter), prop("Overwrite", False)))
        doc.storeToURL((destination / f"mo-arabic-{extension}.pdf").as_uri(), (
            prop("FilterName", "writer_pdf_Export"), prop("Overwrite", False),
        ))
    finally:
        doc.setModified(False)
        doc.close(True)
    assert source.read_bytes() == before
    preflight(output)
    readback = desktop.loadComponentFromURL(output.as_uri(), "_blank", 0, protected)
    try:
        text = readback.Text.String
        assert cleaned in text and marked not in text and unrelated in text and "نصّ" in text, repr(text)
    finally:
        readback.close(True)
    print("PASS", extension, "selection-only clear, unrelated marks, undo/redo, caret insertion and save/reopen")
