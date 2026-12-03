"""Save a compound Writer editing fixture as real OOXML and inspect it independently."""
import sys
from pathlib import Path
from xml.etree import ElementTree as XML
from zipfile import ZipFile

import uno

from editor import (
    prop, writer_contents_update, writer_insert, writer_page, writer_picture, writer_style, writer_track,
)
from office_input import check_package

fixtures = Path(__file__).parent
source = fixtures.parents[4] / "tests/fixtures/windows-writer/bilingual.dotx"
output = Path(sys.argv[1]).resolve()
context = uno.getComponentContext()
resolver = context.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", context)
remote = resolver.resolve("uno:pipe,name=modocs_writer_ar;urp;StarOffice.ComponentContext")
manager = remote.ServiceManager
desktop = manager.createInstanceWithContext("com.sun.star.frame.Desktop", remote)
provider = manager.createInstanceWithContext("com.sun.star.graphic.GraphicProvider", remote)
protected = (
    prop("MacroExecutionMode", uno.getConstantByName("com.sun.star.document.MacroExecMode.NEVER_EXECUTE")),
    prop("UpdateDocMode", uno.getConstantByName("com.sun.star.document.UpdateDocMode.NO_UPDATE")),
)
check_package(source)
before = source.read_bytes()
doc = desktop.loadComponentFromURL(source.as_uri(), "_blank", 0, protected + (prop("AsTemplate", True),))
try:
    view = doc.CurrentController.getViewCursor()
    settings = {"undo_label": "تنسيق مستند"}
    for mode, text in (("landscape", None), ("header", "رأس الصفحة"), ("footer", "تذييل الصفحة")):
        view.gotoRange(doc.Text.getStart(), False)
        writer_page(doc, dict(settings, mode=mode))
        if text:
            view.String = text
    view.gotoRange(doc.Text.getStart(), False)
    writer_style(doc, dict(settings, style="h1"))
    writer_insert(doc, dict(settings, kind="comment", value="تعليق عربي"))
    view.gotoRange(doc.Text.getEnd(), False)
    view.String = "\n"
    view.gotoRange(doc.Text.getEnd(), False)
    writer_insert(doc, dict(settings, kind="table", rows=2, columns=2))
    table = doc.TextTables.getByIndex(0)
    table.getCellByName("A1").String = "خلية عربية"
    table.getCellByName("B2").String = "Bilingual cell"
    view.gotoRange(doc.Text.getEnd(), False)
    writer_picture(doc, dict(settings, path=str(fixtures / "picture.png")), provider)
    assert writer_track(doc, True)["enabled"]
    view.gotoRange(doc.Text.getEnd(), False)
    view.String = "\nمراجعة متعقبة"
    assert not writer_track(doc, False)["enabled"]
    view.gotoRange(doc.Text.getEnd(), False)
    view.String = "\n"
    view.gotoRange(doc.Text.getEnd(), False)
    writer_insert(doc, dict(settings, kind="contents", title="جدول المحتويات"))
    writer_contents_update(doc)
    doc.storeToURL(output.as_uri(), (prop("FilterName", "Office Open XML Text"), prop("Overwrite", False)))
finally:
    doc.setModified(False)
    doc.close(True)

word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
ns = {"w": word}
check_package(output)
assert before == source.read_bytes()
with ZipFile(output) as package:
    main = XML.fromstring(package.read("word/document.xml"))
    parts = package.namelist()

    def part_text(prefix):
        return "".join(
            "".join(XML.fromstring(package.read(part)).itertext())
            for part in parts if part.startswith("word/" + prefix) and part.endswith(".xml")
        )

    assert main.find(f".//w:pgSz[@{{{word}}}orient='landscape']", ns) is not None
    assert main.find(f".//w:pStyle[@{{{word}}}val='Heading1']", ns) is not None
    assert "خلية عربية" in "".join(main.find(".//w:tbl", ns).itertext())
    assert "مراجعة متعقبة" in "".join(
        "".join(insertion.itertext()) for insertion in main.findall(".//w:ins", ns)
    )
    assert "رأس الصفحة" in part_text("header") and "تذييل الصفحة" in part_text("footer")
    assert "تعليق عربي" in part_text("comments")
    assert any(package.read(part) == (fixtures / "picture.png").read_bytes()
               for part in parts if part.startswith("word/media/"))
    assert any("TOC" in code.text for code in main.findall(".//w:instrText", ns) if code.text)
    assert "جدول المحتويات" in "".join(main.itertext())
    assert "مُستند عربي تجريبي" in "".join(main.itertext())

reopened = desktop.loadComponentFromURL(output.as_uri(), "_blank", 0, protected)
try:
    assert reopened.TextTables.getByIndex(0).getCellByName("B2").String == "Bilingual cell"
    assert reopened.DocumentIndexes.getCount() == 1
finally:
    reopened.close(True)
print("PASS native DOCX and independent OOXML inspection for layout, headers/footers, heading, bilingual table,")
print("comment, tracked Arabic insertion, embedded PNG, editable table of contents and unchanged template")
